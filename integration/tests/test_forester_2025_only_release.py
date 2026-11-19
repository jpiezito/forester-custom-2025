#!/usr/bin/env python3
"""Final branch: 2025.002.000 monitoring only, no 2026 DM red-alert logic."""
import ast
from pathlib import Path
import unittest

from tools.forester.verify_2025_only_dm import verify_2025_only

ROOT = Path(__file__).resolve().parents[2]


class Original2025OnlyReleaseTests(unittest.TestCase):
  def test_final_source_has_no_2026_monitoring_policy_or_network(self):
    r = verify_2025_only()
    self.assertEqual(r["active_monitoring_policy"], "Sunnypilot v2025.002.000")
    self.assertTrue(r["2026_monitoring_policy_removed"])
    self.assertTrue(r["2026_monitoring_model_removed"])
    self.assertFalse(r["2025_model_compiled_and_smoke_tested"])

  def test_exact_2025_attention_red_warning_and_lockout_logic_remains(self):
    original = (ROOT / "integration/2025dm/helpers.py").read_text()
    adapted = (ROOT / "openpilot/selfdrive/monitoring/forester_2025_policy.py").read_text()
    for key in ("self.terminal_time += 1",
                "self.terminal_alert_cnt += 1",
                "self.settings._MAX_TERMINAL_ALERTS",
                "self.settings._MAX_TERMINAL_DURATION",
                "EventName.driverDistracted", "EventName.driverUnresponsive",
                "EventName.promptDriverDistracted", "EventName.promptDriverUnresponsive"):
      with self.subTest(key=key):
        self.assertIn(key, original)
        self.assertIn(key, adapted)

  def test_final_2025_only_launch_entrypoints_are_valid_python(self):
    for p in ("openpilot/selfdrive/monitoring/dmonitoringd.py",
              "openpilot/selfdrive/modeld/dmonitoringmodeld.py",
              "tools/forester/verify_2025_only_dm.py"):
      with self.subTest(p=p):
        ast.parse((ROOT / p).read_text(), filename=p)

  def test_final_candidate_rejects_release_without_compiled_qcom_model(self):
    with self.assertRaisesRegex(ValueError, "compiled neural model missing"):
      verify_2025_only(require_qcom_smoke=True)

  def test_2026_display_may_render_events_but_does_not_make_dm_decisions(self):
    # selfdrived still needs normal safety-warning notification transport to
    # display original 2025 distractions and block engagement on lockout.
    displays = (ROOT / "openpilot/selfdrive/selfdrived/selfdrived.py").read_text()
    self.assertIn("EventName.driverDistracted3", displays)
    self.assertIn("EventName.tooDistracted", displays)
    self.assertIn("self.sm['driverMonitoringState'].lockout", displays)
    self.assertFalse((ROOT / "openpilot/selfdrive/monitoring/policy.py").exists())


if __name__ == "__main__":
  unittest.main()
