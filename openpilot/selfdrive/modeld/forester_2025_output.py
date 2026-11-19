"""Decode the unmodified 2025.002.000 cabin-camera network output.

The archived original ONNX returns a single 596-element float16 tensor.
Exactly as in v2025.002.000 dmonitoringmodeld.py, it contains two 41-float
driver records, two global logits, and 512 feature floats. This is PURE
DECODING ONLY: the live 2026 modeld and dmonitoringd still run unchanged.

Use this when a TIZI-compatible compiled 2025 runner is actually available;
never synthesize readyProb/notReadyProb from a newer network.
"""
from __future__ import annotations

from math import exp, isfinite
from typing import Sequence

DRIVER_FLOATS = 41
MODEL_FLOATS = 596
FEATURE_FLOATS = 512


def sigmoid(value: float) -> float:
  if value >= 0:
    return 1.0 / (1.0 + exp(-value))
  t = exp(value)
  return t / (1.0 + t)


def _read_driver(row: Sequence[float]) -> dict:
  """Match the historical CTypes DriverStateResult layout exactly."""
  if len(row) != DRIVER_FLOATS:
    raise ValueError(f"Expected {DRIVER_FLOATS} historical driver floats, received {len(row)}")
  return {
    "faceOrientation": list(row[0:3]),
    "facePosition": list(row[3:5]),
    "faceOrientationStd": [exp(x) for x in row[6:9]],
    "facePositionStd": [exp(x) for x in row[9:11]],
    "faceProb": sigmoid(row[12]),
    "leftEyeProb": sigmoid(row[21]),
    "rightEyeProb": sigmoid(row[30]),
    "leftBlinkProb": sigmoid(row[31]),
    "rightBlinkProb": sigmoid(row[32]),
    "sunglassesProb": sigmoid(row[33]),
    "occludedProb": sigmoid(row[34]),
    "readyProb": [sigmoid(x) for x in row[35:39]],
    "notReadyProb": [sigmoid(x) for x in row[39:41]],
  }


def decode_original_2025_model(output: Sequence[float]) -> dict:
  """Decode an already computed original ONNX result for driverStateV2.

  Input can be float16, float32 or a flat Python list. No network invocation
  happens here. Reject absent, invalid, or non-finite model data.
  """
  if len(output) != MODEL_FLOATS:
    raise ValueError(f"Original 2025 monitoring network must return {MODEL_FLOATS} floats; got {len(output)}")
  values = [float(x) for x in output]
  if not all(isfinite(x) for x in values):
    raise ValueError("Original 2025 monitoring network returned non-finite outputs")

  lhd = _read_driver(values[:DRIVER_FLOATS])
  rhd = _read_driver(values[DRIVER_FLOATS:2 * DRIVER_FLOATS])
  poor = sigmoid(values[2 * DRIVER_FLOATS])
  right = sigmoid(values[2 * DRIVER_FLOATS + 1])
  features = values[2 * DRIVER_FLOATS + 2:]
  if len(features) != FEATURE_FLOATS:
    raise ValueError("Original 2025 monitoring feature buffer is malformed")

  return {
    "leftDriverData": lhd,
    "rightDriverData": rhd,
    "poorVisionProb": poor,
    "wheelOnRightProb": right,
    "features": features,
  }
