#!/usr/bin/env python3
"""Prove 2025 policy rules remain unchanged in isolated AGNOS 19.9 port."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = (ROOT / "integration/2025dm/helpers.py").read_text()
PORTED = (ROOT / "openpilot/selfdrive/monitoring/forester_2025_policy.py").read_text()

def find_class_method(source, name):
  tree = ast.parse(source)
  cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DriverMonitoring")
  return next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)

def assert_same_method(test, old, new, method):
  test.assertEqual(ast.dump(find_class_method(old, method), include_attributes=False),
                   ast.dump(find_class_method(new, method), include_attributes=False))

class HistoricalPolicyPortTests(unittest.TestCase):
  def test_original_policy_thresholds_identical(self):
    def settings_init(source):
      tree = ast.parse(source)
      cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DRIVER_MONITOR_SETTINGS")
      return next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    self.assertEqual(ast.dump(settings_init(ORIGINAL), include_attributes=False),
                     ast.dump(settings_init(PORTED), include_attributes=False))

  def test_alert_and_lockout_decisions_are_identical(self):
    # The modern Params library uses the synchronous put_bool equivalent.
    assert_same_method(self, ORIGINAL.replace("put_bool_nonblocking(", "put_bool("),
                       PORTED, "_update_events")

  def test_original_pose_and_blink_decisions_unchanged(self):
    for method in ("_get_distracted_types", "_set_policy", "_set_timers", "_reset_awareness"):
      with self.subTest(method=method):
        assert_same_method(self, ORIGINAL, PORTED, method)

  def test_model_state_math_unchanged_except_fail_closed_compatibility(self):
    old = ORIGINAL.replace(
      '                                    driver_data.readyProb, driver_data.notReadyProb)):\n      return',
      '                                    driver_data.readyProb, driver_data.notReadyProb)):\n'
      '      raise RuntimeError("FORESTER 2025 DM: original readyProb/notReadyProb model outputs missing; refusing incompatible 2026 DM model")',
    )
    # In 2026 Cap'n Proto these old fields moved under DriverData.deprecated.
    # Only the namespace changes; no original policy math or thresholds change.
    old = old.replace("driver_data.readyProb", "driver_data.deprecated.readyProb")
    old = old.replace("driver_data.notReadyProb", "driver_data.deprecated.notReadyProb")
    assert_same_method(self, old, PORTED, "_update_states")

  def test_original_2025_run_step_kept_with_isolated_red_streak_counter(self):
    # Check the entire original policy followed by exactly the two
    # compatibility statements, including the continuous-alert reset.
    original = find_class_method(ORIGINAL.replace(
      "sm['liveCalibration'].rpyCalib", "sm['extrinsicsCalibration'].rpyCalib"), "run_step")
    port = find_class_method(PORTED, "run_step")
    suffix = ast.parse(
      'red = {"driverDistracted", "driverUnresponsive"}\n'
      'self.forester_red_streak_frames = (\n'
      '  self.forester_red_streak_frames + 1 if self.current_events.names & red else 0\n'
      ')\n'
    ).body
    self.assertEqual(
      [ast.dump(n, include_attributes=False) for n in original.body + suffix],
      [ast.dump(n, include_attributes=False) for n in port.body],
    )

  def test_no_duplicate_2026_policy_or_unsafe_disabling(self):
    self.assertIn("class DriverMonitoring:", PORTED)
    self.assertIn("translate_legacy_2025(self, self.current_events.names)", PORTED)
    self.assertIn("original readyProb/notReadyProb model outputs missing", PORTED)
    self.assertIn("driver_data.deprecated.readyProb", PORTED)
    self.assertIn("driver_data.deprecated.notReadyProb", PORTED)
    self.assertNotIn("from openpilot.selfdrive.monitoring.policy import DriverMonitoring", PORTED)

  def test_original_2025_driving_model_is_not_compatible_yet(self):
    current_model = (ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py").read_text()
    old_model = (ROOT / "integration/2025dm/dmonitoringmodeld.py").read_text()
    self.assertIn("msg.notReadyProb =", old_model)
    self.assertIn("msg.readyProb =", old_model)
    self.assertNotIn("notReadyProb", current_model)
    self.assertNotIn("readyProb", current_model)

if __name__ == "__main__":
  unittest.main()
