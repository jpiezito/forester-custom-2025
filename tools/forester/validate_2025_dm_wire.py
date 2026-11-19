#!/usr/bin/env python3
"""CPU-only 2025 ONNX -> 2026 DriverStateV2 Cap'n Proto round-trip.

No comma device, camera, or vehicle control is started. All 2025 neural
weights stay identical; this validates the conversion boundary, not QCOM
inference or the real camera pipeline.

Requires host packages onnxruntime, pycapnp, numpy.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from openpilot.selfdrive.modeld.forester_2025_output import decode_original_2025_model
from openpilot.selfdrive.modeld.forester_2025_wire import (
  fill_2026_driver_state_from_original_2025,
  historical_readiness,
)


ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "integration/2025dm/models/dmonitoring_model.onnx"
SCHEMA = ROOT / "openpilot/cereal/log.capnp"
EXPECTED_SHA = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"


def run() -> dict:
  import capnp
  import onnxruntime as ort

  if hashlib.sha256(MODEL.read_bytes()).hexdigest() != EXPECTED_SHA:
    raise ValueError("The original 2025.002.000 neural model has changed")
  if MODEL.stat().st_size != 7196502:
    raise ValueError("The original 2025.002.000 neural model has wrong size")

  onnx = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
  inputs = {i.name: (i.shape, i.type) for i in onnx.get_inputs()}
  if inputs != {
    "input_img": ([1, 1382400], "tensor(uint8)"),
    "calib": ([1, 3], "tensor(float)"),
  }:
    raise ValueError(f"Unexpected original 2025 model inputs: {inputs!r}")

  # log.capnp imports /car.capnp from the vendored opendbc tree,
  # not from openpilot/cereal itself.
  log = capnp.load(
    str(SCHEMA),
    imports=[
      str(SCHEMA.parent),
      str(ROOT / "opendbc_repo/opendbc/car"),
      "/usr/include",
    ],
  )
  result = {
    "original_network_sha256": EXPECTED_SHA,
    "agnos": "19.9",
    "source_2025_neural_model_verified": True,
    "modern_driver_state_roundtrip_verified": False,
    "qcom_model_compiled": False,
    "live_cabin_camera_validated": False,
    "cases": [],
  }

  # Synthetic brightness patterns are protocol exercises, NOT real-world
  # calibration or performance benchmarks.
  for idx, brightness in enumerate((0, 96, 255)):
    frame = np.full((1, 1382400), brightness, dtype=np.uint8)
    calibration = np.zeros((1, 3), dtype=np.float32)
    predictions = onnx.run(None, {"input_img": frame, "calib": calibration})
    if len(predictions) != 1 or predictions[0].shape != (1, 596):
      raise ValueError(f"2025 network returned unexpected output {predictions!r}")
    original = predictions[0].reshape(-1)
    decoded = decode_original_2025_model(original)
    message = log.DriverStateV2.new_message()
    fill_2026_driver_state_from_original_2025(
      message, original,
      frame_id=idx + 1,
      execution_time=0.02,
      gpu_execution_time=0.0,  # CPU test; not a device timing measurement
    )
    raw_message = message.to_bytes()
    with log.DriverStateV2.from_bytes(raw_message) as restored:
      left_ready, left_not_ready = historical_readiness(restored.leftDriverData)
      right_ready, right_not_ready = historical_readiness(restored.rightDriverData)
      for side, ready, not_ready in [
        ("leftDriverData", left_ready, left_not_ready),
        ("rightDriverData", right_ready, right_not_ready),
      ]:
        expected = decoded[side]
        if not np.allclose(ready, expected["readyProb"], atol=1e-6, rtol=0):
          raise ValueError(f"Lost original 2025 readyProb for {side}")
        if not np.allclose(not_ready, expected["notReadyProb"], atol=1e-6, rtol=0):
          raise ValueError(f"Lost original 2025 notReadyProb for {side}")
      if restored.frameId != idx + 1:
        raise ValueError("2026 message lost its frame identifier")
      if not np.isclose(restored.deprecated.poorVisionProb, decoded["poorVisionProb"], atol=1e-6):
        raise ValueError("Original 2025 poorVisionProb was not preserved")
      result["cases"].append({
        "brightness": brightness,
        "serialized_bytes": len(raw_message),
        "left_ready_prob_count": len(left_ready),
        "left_not_ready_prob_count": len(left_not_ready),
        "right_ready_prob_count": len(right_ready),
        "right_not_ready_prob_count": len(right_not_ready),
      })

  result["modern_driver_state_roundtrip_verified"] = True
  return result


if __name__ == "__main__":
  report = run()
  destination = ROOT / "FORESTER-2025-DM-CAPNP-ROUNDTRIP.json"
  destination.write_text(json.dumps(report, indent=2) + "\n")
  print(json.dumps(report, indent=2))
