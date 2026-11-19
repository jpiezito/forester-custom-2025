#!/usr/bin/env python3
"""Test 2025 neural outputs can be written to the modern driverStateV2 groups.

This host-only test uses a stand-in Cap'n Proto builder and fixed logits;
the separate ONNX smoke test uses the actual pinned 2025 neural network.
"""
from pathlib import Path
from types import SimpleNamespace
import unittest

from openpilot.selfdrive.modeld.forester_2025_wire import (
  fill_2026_driver_state_from_original_2025, historical_readiness,
)

ROOT = Path(__file__).resolve().parents[2]


def make_driver():
  return SimpleNamespace(deprecated=SimpleNamespace())


def make_builder():
  return SimpleNamespace(
    deprecated=SimpleNamespace(),
    leftDriverData=make_driver(),
    rightDriverData=make_driver(),
  )


class Historical2025WireTests(unittest.TestCase):
  def test_original_predictions_are_written_to_deprecated_schema_groups(self):
    raw = [0.] * 596
    raw[12] = 3.
    raw[35:39] = [0., 1., 2., -1.]
    raw[39:41] = [-2., 3.]
    raw[41+35:41+39] = [4., 3., 2., 1.]
    raw[41+39:41+41] = [1., -3.]
    b = make_builder()
    fill_2026_driver_state_from_original_2025(
      b, raw, frame_id=17, execution_time=.014, gpu_execution_time=.009,
    )
    self.assertEqual(b.frameId, 17)
    self.assertEqual(b.modelExecutionTime, .014)
    self.assertEqual(len(b.leftDriverData.deprecated.readyProb), 4)
    self.assertEqual(len(b.leftDriverData.deprecated.notReadyProb), 2)
    self.assertEqual(len(b.rightDriverData.deprecated.notReadyProb), 2)
    self.assertEqual(
      historical_readiness(b.leftDriverData),
      (b.leftDriverData.deprecated.readyProb, b.leftDriverData.deprecated.notReadyProb),
    )
    self.assertNotEqual(b.leftDriverData.deprecated.readyProb,
                        b.rightDriverData.deprecated.readyProb)
    self.assertNotIn("phoneProb", b.leftDriverData.__dict__)
    self.assertNotIn("sleepProb", b.leftDriverData.__dict__)

  def test_invalid_network_results_fail_before_any_builder_writes(self):
    b = make_builder()
    with self.assertRaises(ValueError):
      fill_2026_driver_state_from_original_2025(
        b, [0.] * 595, frame_id=3, execution_time=0.0, gpu_execution_time=0.0,
      )
    self.assertNotIn("frameId", b.__dict__)

  def test_2025_readiness_never_inferred_from_modern_phone_or_sleep_fields(self):
    b = make_driver()
    b.phoneProb = 0.
    b.sleepProb = 0.
    with self.assertRaises(ValueError):
      historical_readiness(b)
    b.deprecated.readyProb = [0., 1., 0., 1.]
    b.deprecated.notReadyProb = []
    with self.assertRaises(ValueError):
      historical_readiness(b)

  def test_actual_log_schema_contains_old_fields_under_deprecated(self):
    s = (ROOT / "openpilot/cereal/log.capnp").read_text()
    start = s.index("struct DriverStateV2")
    end = s.index("struct DriverMonitoringStateDEPRECATED", start)
    data = s[start:end]
    self.assertIn("deprecated :group {", data)
    self.assertIn("notReadyProb @12 :List(Float32);", data)
    self.assertIn("readyProb @11 :List(Float32);", data)
    self.assertIn("poorVisionProb @4 :Float32;", data)
    self.assertIn("struct DriverData", data)


if __name__ == "__main__":
  unittest.main()
