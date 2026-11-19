#!/usr/bin/env python3
"""Isolate original-2025 monitoring ONNX inference from TinyJit and output buffers.

One-time offroad Qualcomm diagnosis. Does not publish driverState, alter
policy, activate controls, or write a compiled model.
"""
from pathlib import Path
import argparse
import hashlib
import platform
import numpy as np
from tinygrad import Tensor, Device
from tinygrad.nn.onnx import OnnxRunner

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "integration/2025dm/models/dmonitoring_model.onnx"
SOURCE_SHA = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"

def main():
  parser = argparse.ArgumentParser()
  parser.add_argument("--offroad-confirmed", action="store_true", required=True)
  args = parser.parse_args()
  if not args.offroad_confirmed or platform.machine() != "aarch64" or not Path("/dev/kgsl-3d0").exists():
    raise SystemExit("Parked TIZI/QCOM hardware required")
  if Device.DEFAULT != "QCOM":
    raise SystemExit(f"DEV=QCOM required, detected {Device.DEFAULT!r}")
  if hashlib.sha256(MODEL.read_bytes()).hexdigest() != SOURCE_SHA:
    raise SystemExit("Original 2025 monitoring model checksum mismatch")
  runner = OnnxRunner(MODEL)
  print("FORESTER 2025: direct ONNX runner, no TinyJit and no output-buffer assignment", flush=True)
  previous = None
  for seed in (42, 43):
    rng = np.random.default_rng(seed)
    img = rng.integers(0, 256, (1, 1382400), dtype=np.uint8)
    calib = rng.standard_normal((1, 3)).astype(np.float32)
    outputs = runner({
      "input_img": Tensor(img, device=Device.DEFAULT).realize(),
      "calib": Tensor(calib, device=Device.DEFAULT).realize(),
    })
    raw = outputs["outputs"].numpy().astype(np.float32).reshape(-1)
    finite = bool(np.all(np.isfinite(raw)))
    print(f"seed={seed} shape={raw.shape} finite={finite} nonzero={np.count_nonzero(raw)} "
          f"min={np.min(raw)} max={np.max(raw)} mean={np.mean(raw)}", flush=True)
    if not finite or raw.shape != (596,):
      raise SystemExit("FAIL: original 2025 direct-model inference is invalid")
    if previous is not None:
      print(f"DIFFERING_VALUES={np.count_nonzero(raw != previous)} "
            f"MAX_ABS_DIFF={np.max(np.abs(raw - previous))}", flush=True)
    previous = raw
  print("DIAGNOSIS ONLY: no compiled artifact saved, monitoring not activated.", flush=True)

if __name__ == "__main__":
  main()
