"""Map authentic 2025 cabin-model predictions to the 2026 capnp DriverStateV2.

Source network: pinned Sunnypilot v2025.002.000 ONNX, SHA256
50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb.

2026 log.capnp stores historic readyProb / notReadyProb / occludedProb and
poorVisionProb inside *deprecated :group* structs. Direct assignments to
DriverData.readyProb are not valid for the new schema; use .deprecated.

This module is standalone and intentionally NOT imported by the active
dmonitoringmodeld, dmonitoringd, or selfdrived. It is for offline protocol
tests and a later Qualcomm-compiled model, after on-device verification.
"""
from __future__ import annotations

from collections.abc import Sequence

from openpilot.selfdrive.modeld.forester_2025_output import decode_original_2025_model


_CURRENT_DATA_FIELDS = (
  "faceOrientation", "faceOrientationStd", "facePosition",
  "facePositionStd", "faceProb", "leftEyeProb", "rightEyeProb",
  "leftBlinkProb", "rightBlinkProb", "sunglassesProb",
)
_DEPRECATED_DATA_FIELDS = ("occludedProb", "readyProb", "notReadyProb")


def _write_original_driver_data(builder, decoded: dict) -> None:
  """Write all and only the original 2025 prediction fields.

  The original model does not output the 2026 phoneProb/sleepProb logits.
  These remain untouched, not faked or inferred.
  """
  for field in _CURRENT_DATA_FIELDS:
    setattr(builder, field, decoded[field])
  legacy = builder.deprecated
  for field in _DEPRECATED_DATA_FIELDS:
    setattr(legacy, field, decoded[field])


def fill_2026_driver_state_from_original_2025(
  builder,
  original_model_output: Sequence[float],
  *,
  frame_id: int,
  execution_time: float,
  gpu_execution_time: float,
) -> None:
  """Populate a 2026 DriverStateV2 capnp builder with authentic 2025 results.

  Caller must supply already computed original ONNX outputs, NOT output from
  the stock 2026 neural network. Reject non-finite or wrong-sized network
  results through the decoder. No model activation or vehicle control here.
  """
  parsed = decode_original_2025_model(original_model_output)
  builder.frameId = frame_id
  builder.modelExecutionTime = execution_time
  builder.gpuExecutionTime = gpu_execution_time
  builder.wheelOnRightProb = parsed["wheelOnRightProb"]
  builder.deprecated.poorVisionProb = parsed["poorVisionProb"]
  _write_original_driver_data(builder.leftDriverData, parsed["leftDriverData"])
  _write_original_driver_data(builder.rightDriverData, parsed["rightDriverData"])


def historical_readiness(driver_data) -> tuple[list[float], list[float]]:
  """Get original readiness signals from the actual 2026 Cap'n Proto group.

  Refuses absent/empty model predictions. No substituted 2026 phone/sleep
  estimates; 2025 policy receives precisely the outputs it was trained for.
  """
  try:
    ready = list(driver_data.deprecated.readyProb)
    not_ready = list(driver_data.deprecated.notReadyProb)
  except (AttributeError, TypeError) as exc:
    raise ValueError("Original 2025 model readiness fields are missing from modern driver data") from exc
  if len(ready) != 4 or len(not_ready) != 2:
    raise ValueError(
      "Original 2025 driver monitoring requires 4 readyProb and "
      "2 notReadyProb values from the actual historical network"
    )
  return ready, not_ready
