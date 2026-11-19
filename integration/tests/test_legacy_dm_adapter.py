#!/usr/bin/env python3
"""Unit checks for the standalone 2025->2026 monitoring message adapter."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "openpilot/selfdrive/monitoring/forester_2025_schema_adapter.py"
spec = importlib.util.spec_from_file_location("legacy_dm_adapter", ADAPTER)
assert spec and spec.loader
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)

def stat(n=40, m=0.2):
  return SimpleNamespace(n=n, M=m)

def mock_dm():
  p = SimpleNamespace(pitch=0.3, yaw=0.1, pitch_std=0.02, yaw_std=0.04,
                      calibrated=True, pitch_offseter=SimpleNamespace(filtered_stat=stat()),
                      yaw_offseter=SimpleNamespace(filtered_stat=stat()))
  return SimpleNamespace(
    too_distracted=False, always_on=False, awareness=1., threshold_prompt=.5,
    active_monitoring_mode=True, step_change=.005, terminal_alert_cnt=0,
    terminal_time=0, wheel_on_right=False, wheelpos_learner=SimpleNamespace(filtered_stat=stat()),
    pose=p, driver_distracted=False, distracted_types=[], face_detected=True,
    awareness_active=1., awareness_passive=1., hi_stds=0,
    settings=SimpleNamespace(_DT_DMON=.05, _WHEELPOS_FILTER_MIN_COUNT=15,
                              _POSE_OFFSET_MIN_COUNT=40, _HI_STD_FALLBACK_TIME=200))

class LegacyDMAdapterTests(unittest.TestCase):
  def test_attentive_has_no_alert(self):
    packet = legacy.translate_legacy_2025(mock_dm(), [])
    self.assertEqual(packet['alertLevel'], 0)
    self.assertFalse(packet['lockout'])
    self.assertEqual(packet['activePolicy'], 1)
    self.assertEqual(packet['visionPolicyState']['awarenessPercent'], 100)

  def test_2025_warning_levels_are_mapped_in_order(self):
    dm = mock_dm()
    self.assertEqual(legacy.translate_legacy_2025(dm, ['preDriverDistracted'])['alertLevel'], 1)
    self.assertEqual(legacy.translate_legacy_2025(dm, ['promptDriverDistracted'])['alertLevel'], 2)
    dm.awareness = 0.
    self.assertEqual(legacy.translate_legacy_2025(dm, ['driverDistracted'])['alertLevel'], 3)
    self.assertEqual(legacy.translate_legacy_2025(dm, ['driverUnresponsive'])['alertLevel'], 3)

  def test_original_2025_warning_type_is_preserved_by_transport(self):
    dm = mock_dm()
    # The original 2025 policy is responsible for classifying the event.
    # The newer UI message is only a carrier; no inference or 2026 DM policy.
    for event, level, transport in (
      ("preDriverDistracted", 1, 1),
      ("promptDriverDistracted", 2, 1),
      ("driverDistracted", 3, 1),
      ("preDriverUnresponsive", 1, 0),
      ("promptDriverUnresponsive", 2, 0),
      ("driverUnresponsive", 3, 0),
    ):
      with self.subTest(event=event):
        dm.awareness = 0.0 if level == 3 else 0.5
        packet = legacy.translate_legacy_2025(dm, [event])
        self.assertEqual(packet["alertLevel"], level)
        self.assertEqual(packet["activePolicy"], transport)
    with self.assertRaisesRegex(ValueError, "Contradictory"):
      legacy.translate_legacy_2025(dm, ["preDriverDistracted", "preDriverUnresponsive"])

  def test_no_terminal_warning_without_zero_awareness(self):
    with self.assertRaises(ValueError):
      legacy.translate_legacy_2025(mock_dm(), ['driverDistracted'])

  def test_2025_lockout_survives_schema_conversion(self):
    dm = mock_dm()
    dm.too_distracted = True
    dm.terminal_alert_cnt = 3
    p = legacy.translate_legacy_2025(dm, ['tooDistracted'])
    self.assertTrue(p['lockout'])
    self.assertEqual(p['alert3Count'], 3)

  def test_missing_lockout_state_raises(self):
    with self.assertRaises(ValueError):
      legacy.translate_legacy_2025(mock_dm(), ['tooDistracted'])

  def test_always_on_lockout_is_preserved(self):
    dm = mock_dm()
    dm.always_on = True
    dm.awareness = 0.2
    self.assertTrue(legacy.translate_legacy_2025(dm, ['tooDistracted'])['alwaysOnLockout'])

  def test_2025_alerts_and_lockout_never_use_a_new_2026_red_timer(self):
    dm = mock_dm()
    dm.awareness = 0.0
    dm.terminal_time = int(30 / dm.settings._DT_DMON)
    p = legacy.translate_legacy_2025(dm, ["driverDistracted"])
    self.assertEqual(p["alertLevel"], 3)
    self.assertFalse(p["lockout"])
    self.assertFalse(p["noResponseForceDecel"])
    dm.too_distracted = True
    dm.terminal_alert_cnt = 3
    locked = legacy.translate_legacy_2025(dm, ["driverDistracted", "tooDistracted"])
    self.assertEqual(locked["alertLevel"], 3)
    self.assertTrue(locked["lockout"])
    self.assertEqual(locked["alert3Count"], 3)
    self.assertFalse(locked["noResponseForceDecel"])

  def test_no_2026_specific_red_streak_field_exists(self):
    src = ADAPTER.read_text()
    self.assertNotIn("forester_red_streak_frames", src)
    self.assertNotIn("continuous red", src)
    self.assertIn('"noResponseForceDecel": False,', src)

  def test_reference_and_active_adapters_cannot_diverge(self):
    reference = (ROOT / "integration/2025dm/schema_adapter.py").read_bytes()
    active = ADAPTER.read_bytes()
    self.assertEqual(reference, active)

  def test_unknown_events_raise_rather_than_silently_drop(self):
    with self.assertRaises(ValueError):
      legacy.translate_legacy_2025(mock_dm(), ['invalidEvent'])

  def test_2025_distraction_categories_are_not_conflated(self):
    dm = mock_dm()
    dm.distracted_types = [1,2,4]
    dm.driver_distracted = True
    p = legacy.translate_legacy_2025(dm, [])
    kinds = p['visionPolicyState']['distractedTypes']
    self.assertTrue(kinds['pose'] and kinds['eye'])
    self.assertFalse(kinds['phone'] or kinds['sleep'])

if __name__ == "__main__":
  unittest.main()
