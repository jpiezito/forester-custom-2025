#!/usr/bin/env python3
"""OFFROAD, synthetic-input Qualcomm test for the ORIGINAL 2025 DM model.

This runs ONLY the experimental compiled model in a one-shot process. It does
not access the cabin camera, publish driverStateV2, modify params, disable
monitoring, or activate vehicle controls. It validates ONLY original 2025 DM.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
# Load bundled module roots explicitly; the standalone script does not run
# through the usual launcher's Python path configuration.
# No external downloads or package installations are needed.
for module_root in ("msgq_repo", "opendbc_repo", "rednose_repo", "tinygrad_repo"):
  sys.path.insert(0, str(ROOT / module_root))
SOURCE_ONNX = ROOT / "integration/2025dm/models/dmonitoring_model.onnx"
COMPILED = ROOT / "integration/2025dm/compiled/dmonitoring_model_2025_tizi_tinygrad.pkl"
REPORT = ROOT / "integration/2025dm/compiled/forester_2025_qcom_smoke.json"
SOURCE_SHA = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"


def assert_offroad_target() -> None:
  if platform.machine() != "aarch64" or not Path("/dev/kgsl-3d0").exists():
    raise RuntimeError("This isolated test requires real TIZI/QCOM hardware")
  if not (ROOT / "prebuilt").is_file() or 'AGNOS_VERSION="19.9"' not in (ROOT / "launch_env.sh").read_text():
    raise RuntimeError("This is not the AGNOS 19.9 prebuilt source")
  # Read the monitoring entrypoint as text. Do NOT import or start the
  # active monitoring daemon during this isolated GPU test.
  active_source = (ROOT / "openpilot/selfdrive/monitoring/dmonitoringd.py").read_text()
  if "from openpilot.selfdrive.monitoring.forester_2025_policy import DriverMonitoring" not in active_source:
    raise RuntimeError("Original 2025 exclusive driver monitoring is not selected")
  if (ROOT / "openpilot/selfdrive/monitoring/policy.py").exists():
    raise RuntimeError("2026 DM policy unexpectedly restored")
  if (SOURCE_ONNX.stat().st_size != 7196502 or
      hashlib.sha256(SOURCE_ONNX.read_bytes()).hexdigest() != SOURCE_SHA):
    raise RuntimeError("Historical 2025 ONNX provenance check failed")
  if not COMPILED.is_file() or COMPILED.stat().st_size == 0:
    raise RuntimeError("2025 Qualcomm model is not compiled yet")


def run() -> dict:
  import numpy as np
  from tinygrad.tensor import Tensor
  from openpilot.selfdrive.modeld.helpers import load_oob
  from openpilot.selfdrive.modeld.forester_2025_tizi_runtime import validate_compiled_2025_specs
  from openpilot.selfdrive.modeld.forester_2025_wire import fill_2026_driver_state_from_original_2025, historical_readiness
  from openpilot.cereal import messaging

  jits = load_oob(COMPILED)
  validate_compiled_2025_specs(jits)
  device = jits["input_specs"]["input_img"][2]
  if not str(device).startswith("QCOM"):
    raise RuntimeError("Compiled monitoring model is not a Qualcomm build")

  report = {
    "device": "tizi",
    "agnos": "19.9",
    "original_model_sha256": SOURCE_SHA,
    "qcom_compiled_sha256": hashlib.sha256(COMPILED.read_bytes()).hexdigest(),
    "synthetic_qcom_results": [],
    "source_2025_network": True,
    "real_cabin_camera_verified": False,
    "onroad_tested": False,
  }

  previous_raw = None
  # CPU-generated solid luminance frames are intentionally synthetic and
  # are NOT sufficient to characterize driver-monitoring accuracy.
  for frame_id, brightness in enumerate((0, 127, 255), start=1):
    img = Tensor(np.full((1, 1382400), brightness, dtype=np.uint8), device=device).realize()
    calib = Tensor(np.zeros((1, 3), dtype=np.float32), device=device).realize()
    output_buffers = {
      name: Tensor(np.zeros(shape, dtype=dtype), device=where).realize()
      for name, (shape, dtype, where) in jits["output_specs"].items()
    }
    started = time.perf_counter()
    jits["run"](output_buffers=output_buffers, input_img=img, calib=calib)
    raw = output_buffers["outputs"].numpy().astype(np.float32).reshape(-1)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
    if raw.size != 596 or not np.all(np.isfinite(raw)) or not np.any(raw != 0):
      raise RuntimeError("Compiled original 2025 Qualcomm model returned invalid or all-zero predictions")
    if previous_raw is not None and not np.any(raw != previous_raw):
      raise RuntimeError("Compiled original 2025 Qualcomm model did not respond to different frames")
    previous_raw = raw.copy()

    msg = messaging.new_message("driverStateV2", valid=True)
    fill_2026_driver_state_from_original_2025(
      msg.driverStateV2, raw,
      frame_id=frame_id,
      execution_time=elapsed_ms / 1000,
      gpu_execution_time=elapsed_ms / 1000,
    )
    for data in (msg.driverStateV2.leftDriverData, msg.driverStateV2.rightDriverData):
      ready, not_ready = historical_readiness(data)
      if len(ready) != 4 or len(not_ready) != 2:
        raise RuntimeError("Original 2025 driver readiness not preserved in 2026 message")

    report["synthetic_qcom_results"].append({
      "solid_luminance": brightness,
      "runtime_ms": elapsed_ms,
      "output_count": int(raw.size),
      "modern_driver_state_compatible": True,
    })
  return report


def main() -> None:
  parser = argparse.ArgumentParser()
  parser.add_argument("--offroad-confirmed", action="store_true", required=True)
  args = parser.parse_args()
  if not args.offroad_confirmed:
    parser.error("Offroad confirmation is required")
  assert_offroad_target()
  report = run()
  REPORT.parent.mkdir(parents=True, exist_ok=True)
  REPORT.write_text(json.dumps(report, indent=2) + "\n")
  print(json.dumps(report, indent=2))
  print("OFFROAD original 2025 QCOM synthetic test passed. No live DM daemon or vehicle controls were started.")


if __name__ == "__main__":
  try:
    main()
  except Exception as exc:
    print(f"OFFROAD 2025 DM Qualcomm test FAILED: {exc}", file=sys.stderr)
    sys.exit(1)
