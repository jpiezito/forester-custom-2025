"""Experimental 2025.002.000 DM model runner using the AGNOS 19.9 image warp.

Not registered in the 2026 process manager, and never publishes driverStateV2
by itself. Only instantiate after building the original 2025 ONNX on a real
Qualcomm TIZI device. This is a narrow adapter to existing 2026 GPU plumbing,
not a second running monitoring process.

The 2026 cabin-camera input uses NV12 frames and the pinned 2026 tinygrad
dm_warp_<camera-size> artifact to warp luma into the original model's
[1, 1382400] uint8 input. Original 2025 model must be separately compiled
from its verified original ONNX, not the stock 2026 DM model.
"""
from __future__ import annotations

import pickle
import time
from pathlib import Path

import numpy as np
from tinygrad.tensor import Tensor
from tinygrad.engine.realize import lower_and_compile

from openpilot.cereal import messaging
from openpilot.selfdrive.modeld.forester_2025_wire import fill_2026_driver_state_from_original_2025
from openpilot.selfdrive.modeld.helpers import MODELS_DIR, load_oob
from openpilot.system.camerad.cameras.nv12_info import get_nv12_info

ROOT = Path(__file__).resolve().parents[3]
EXPERIMENTAL_MODEL = ROOT / "integration/2025dm/compiled/dmonitoring_model_2025_tizi_tinygrad.pkl"


def validate_compiled_2025_specs(jits: dict) -> None:
  """Reject stock-2026 or other incompatible JIT model artifacts."""
  input_specs = jits["input_specs"]
  output_specs = jits["output_specs"]
  if set(input_specs) != {"input_img", "calib"} or set(output_specs) != {"outputs"}:
    raise ValueError("Not an original 2025 driver monitoring model (input/output names mismatch)")
  if tuple(input_specs["input_img"][0]) != (1, 1382400) or input_specs["input_img"][1] != "uint8":
    raise ValueError("Original 2025 camera tensor must be [1,1382400] uint8")
  if tuple(input_specs["calib"][0]) != (1, 3) or input_specs["calib"][1] != "float32":
    raise ValueError("Original 2025 calibration tensor must be [1,3] float32")
  if tuple(output_specs["outputs"][0]) != (1, 596) or output_specs["outputs"][1] not in ("float16", "float32"):
    raise ValueError("Original 2025 neural output must be [1,596] float16 or float32")


class Original2025DMModelState:
  """Frame/warp and prediction adapter for a separately compiled original model."""

  def __init__(self, cam_w: int, cam_h: int, *, compiled_path: Path = EXPERIMENTAL_MODEL):
    if not compiled_path.is_file():
      raise FileNotFoundError(f"Original 2025 TIZI DM binary not compiled: {compiled_path}")
    jits = load_oob(compiled_path)
    validate_compiled_2025_specs(jits)

    self.device = jits["input_specs"]["input_img"][2]
    if not str(self.device).startswith("QCOM"):
      raise ValueError(f"Original 2025 model is not a Qualcomm artifact: {self.device!s}")

    self.numpy_inputs = {"calib": np.zeros((1, 3), dtype=np.float32)}
    self.tensor_inputs = {"calib": Tensor(self.numpy_inputs["calib"], device=self.device).realize()}
    self.calib_host = Tensor(self.numpy_inputs["calib"], device="NPY")._buffer()

    self.warp_inputs_np = {"transform": np.zeros((3, 3), dtype=np.float32)}
    self.warp_inputs = {"transform": Tensor(self.warp_inputs_np["transform"], device="NPY").realize()}
    # Archived 2025 DM warp JIT expects the transform on NPY, while the image is on QCOM.
    self.warp_transform_host = Tensor(self.warp_inputs_np["transform"], device="NPY")._buffer()
    self.frame_buf_params = get_nv12_info(cam_w, cam_h)
    stride, y_height, uv_height, frame_buffer_size = self.frame_buf_params
    self.frame_copy_size = stride * (y_height + uv_height)
    # VisionIPC buffers are CPU pointers. Copy into a real GPU allocation.
    self.frame_host = np.zeros((frame_buffer_size,), dtype=np.uint8)
    self.frame_host_buffer = Tensor(self.frame_host, device="NPY")._buffer()
    self.frame_device = Tensor(self.frame_host, device=self.device).realize()

    self.run_model = jits["run"]
    self.outputs = {
      name: Tensor(np.zeros(shape, dtype=dtype), device=device).realize()
      for name, (shape, dtype, device) in jits["output_specs"].items()
    }

    # Reuse exactly the native 2026 cabin warp. Do not restore the old
    # OpenCL MonitoringModelFrame; it predates AGNOS 19.9 camera plumbing.
    warp = MODELS_DIR / f"dm_warp_{cam_w}x{cam_h}_tinygrad.pkl"
    if not warp.is_file():
      raise FileNotFoundError(f"2026 TIZI cabin warp absent: {warp}")
    with warp.open("rb") as f:
      self.image_warp = pickle.load(f)["run"]
    # Match the native model runner's kernel setup.
    self.image_warp.captured._linear = lower_and_compile(self.image_warp.captured._linear)
    self.run_model.captured._linear = lower_and_compile(self.run_model.captured._linear)

  def run(self, buf, calib: np.ndarray, transform: np.ndarray) -> tuple[np.ndarray, float]:
    if np.shape(calib) != (3,) or np.shape(transform) != (3, 3):
      raise ValueError("Invalid 2025 cabin calibration/transform dimensions")
    self.numpy_inputs["calib"][0, :] = calib
    start = time.perf_counter()
    self.tensor_inputs["calib"]._buffer().copy_from(self.calib_host)

    np.copyto(self.frame_host[:self.frame_copy_size],
              np.frombuffer(buf.data, dtype=np.uint8, count=self.frame_copy_size))
    self.frame_device._buffer().copy_from(self.frame_host_buffer)
    self.warp_inputs_np["transform"][:] = transform
    self.warp_inputs["transform"]._buffer().copy_from(self.warp_transform_host)
    self.tensor_inputs["input_img"] = self.image_warp(
      input_frame=self.frame_device,
      M_inv=self.warp_inputs["transform"],
    )
    # Compiled historical ONNX supplies authentic ready/notReady predictions.
    self.run_model(output_buffers=self.outputs, **self.tensor_inputs)
    raw = self.outputs["outputs"].numpy().astype(np.float32).reshape(-1)
    if raw.size != 596 or not np.all(np.isfinite(raw)) or not np.any(raw != 0):
      raise ValueError("Original 2025 DM returned invalid or all-zero predictions")
    return raw, time.perf_counter() - start

  @staticmethod
  def make_packet(raw: np.ndarray, frame_id: int, execution_time: float, gpu_execution_time: float):
    msg = messaging.new_message("driverStateV2", valid=True)
    fill_2026_driver_state_from_original_2025(
      msg.driverStateV2,
      raw,
      frame_id=frame_id,
      execution_time=execution_time,
      gpu_execution_time=gpu_execution_time,
    )
    return msg
