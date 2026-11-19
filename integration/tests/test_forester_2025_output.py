#!/usr/bin/env python3
"""Original 2025 monitoring neural output layout compatibility tests."""
import ctypes
import math
from pathlib import Path
import unittest

from openpilot.selfdrive.modeld.forester_2025_output import decode_original_2025_model, MODEL_FLOATS

ROOT = Path(__file__).resolve().parents[2]


class LegacyDriverState(ctypes.Structure):
  _fields_ = [
    ("face_orientation", ctypes.c_float * 3),
    ("face_position", ctypes.c_float * 3),
    ("face_orientation_std", ctypes.c_float * 3),
    ("face_position_std", ctypes.c_float * 3),
    ("face_prob", ctypes.c_float),
    ("_unused_a", ctypes.c_float * 8),
    ("left_eye_prob", ctypes.c_float),
    ("_unused_b", ctypes.c_float * 8),
    ("right_eye_prob", ctypes.c_float),
    ("left_blink_prob", ctypes.c_float),
    ("right_blink_prob", ctypes.c_float),
    ("sunglasses_prob", ctypes.c_float),
    ("occluded_prob", ctypes.c_float),
    ("ready_prob", ctypes.c_float * 4),
    ("not_ready_prob", ctypes.c_float * 2),
  ]


class LegacyDMonitoringResult(ctypes.Structure):
  _fields_ = [
    ("driver_state_lhd", LegacyDriverState),
    ("driver_state_rhd", LegacyDriverState),
    ("poor_vision_prob", ctypes.c_float),
    ("wheel_on_right_prob", ctypes.c_float),
    ("features", ctypes.c_float * 512),
  ]


class Forester2025ModelOutputTests(unittest.TestCase):
  def test_historical_ctypes_layout_is_exactly_596_floats(self):
    self.assertEqual(ctypes.sizeof(LegacyDriverState), 41 * 4)
    self.assertEqual(ctypes.sizeof(LegacyDMonitoringResult), MODEL_FLOATS * 4)
    self.assertEqual(LegacyDriverState.ready_prob.offset, 35 * 4)
    self.assertEqual(LegacyDriverState.not_ready_prob.offset, 39 * 4)
    self.assertEqual(LegacyDMonitoringResult.features.offset, 84 * 4)

  def test_actual_historical_fields_decode_and_preserve_readiness(self):
    raw = [0.0] * MODEL_FLOATS
    raw[0:3] = [0.1, 0.2, 0.3]
    raw[3:5] = [0.4, 0.5]
    raw[6:9] = [math.log(.1), math.log(.2), math.log(.3)]
    raw[12] = 2.0
    raw[21] = -1.0
    raw[35:39] = [0.0, -1.0, 2.0, 4.0]
    raw[39:41] = [-3.0, 1.0]
    raw[41 + 35:41 + 39] = [1.0, 0.0, -2.0, 2.0]
    raw[82] = 1.0
    raw[83] = -2.0
    raw[84] = 7.0
    result = decode_original_2025_model(raw)
    lhd = result["leftDriverData"]
    self.assertEqual(lhd["faceOrientation"], [0.1, 0.2, 0.3])
    self.assertEqual(lhd["facePosition"], [0.4, 0.5])
    self.assertAlmostEqual(lhd["faceOrientationStd"][0], 0.1)
    self.assertAlmostEqual(lhd["faceProb"], 1.0 / (1.0 + math.exp(-2)))
    self.assertAlmostEqual(lhd["leftEyeProb"], 1.0 / (1.0 + math.exp(1)))
    self.assertEqual(len(lhd["readyProb"]), 4)
    self.assertEqual(len(lhd["notReadyProb"]), 2)
    self.assertAlmostEqual(lhd["readyProb"][2], 1.0 / (1.0 + math.exp(-2)))
    self.assertAlmostEqual(lhd["notReadyProb"][0], 1.0 / (1.0 + math.exp(3)))
    self.assertNotEqual(result["rightDriverData"]["readyProb"], lhd["readyProb"])
    self.assertAlmostEqual(result["poorVisionProb"], 1.0 / (1.0 + math.exp(-1)))
    self.assertAlmostEqual(result["wheelOnRightProb"], 1.0 / (1.0 + math.exp(2)))
    self.assertEqual(len(result["features"]), 512)
    self.assertEqual(result["features"][0], 7.0)

  def test_invalid_and_missing_predictions_are_rejected(self):
    for invalid in ([], [0.] * 595, [0.] * 597, [float("nan")] + [0.] * 595,
                    [float("inf")] + [0.] * 595):
      with self.subTest(length=len(invalid)):
        with self.assertRaises(ValueError):
          decode_original_2025_model(invalid)

  def test_no_ready_prob_synthesis_from_the_2026_network(self):
    decoder = (ROOT / "openpilot/selfdrive/modeld/forester_2025_output.py").read_text()
    self.assertNotIn("using_phone_prob", decoder)
    self.assertNotIn("sleep_prob", decoder)
    active = (ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py").read_text()
    self.assertNotIn("forester_2025_output", active)

if __name__ == "__main__":
  unittest.main()
