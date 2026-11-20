"""Offline regression tests for comma 3X original-2025 DM CPU binding."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import sys

from openpilot.common.forester_dm_realtime import select_permitted_cores, configure_2025_dm_realtime

ROOT = Path(__file__).resolve().parents[2]


class DmAffinityTests(TestCase):
  def test_neural_daemon_respects_core_7_when_available(self):
    self.assertEqual(select_permitted_cores([7], [0, 1, 4, 7], single=True), [7])

  def test_neural_daemon_recovers_from_tizi_core_7_restriction(self):
    self.assertEqual(select_permitted_cores([7], [0, 1, 2, 3], single=True), [3])

  def test_policy_daemon_intersects_requested_and_allowed_cpus(self):
    self.assertEqual(select_permitted_cores([0, 1, 2, 3], [2, 3, 6]), [2, 3])

  def test_policy_daemon_falls_back_to_allowed_cpus(self):
    self.assertEqual(select_permitted_cores([0, 1, 2, 3], [4, 5, 6]), [4, 5, 6])

  def test_empty_cpuset_refuses_to_start(self):
    with self.assertRaisesRegex(RuntimeError, "no CPU cores"):
      select_permitted_cores([7], [], single=True)

  def test_model_realtime_config_preserves_priority(self):
    calls = []
    fake = SimpleNamespace(config_realtime_process=lambda cores, priority: calls.append((cores, priority)))
    with patch.dict(sys.modules, {"openpilot.common.realtime": fake}):
      with patch("openpilot.common.forester_dm_realtime.os.sched_getaffinity", return_value={0, 1, 3}):
        selected = configure_2025_dm_realtime([7], single=True)
    self.assertEqual(selected, [3])
    self.assertEqual(calls, [([3], 5)])

  def test_both_daemons_use_same_helper_without_dm_bypass(self):
    model = (ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py").read_text()
    policy = (ROOT / "openpilot/selfdrive/monitoring/dmonitoringd.py").read_text()
    self.assertIn("configure_2025_dm_realtime([7], single=True)", model)
    self.assertIn("configure_2025_dm_realtime([0, 1, 2, 3])", policy)
    self.assertIn('pm.send("driverStateV2", msg)', model)
    self.assertIn('pm.send("driverMonitoringState", dm.get_state_packet(valid=valid))', policy)
    self.assertNotIn("config_realtime_process(7, 5)", model)
    self.assertNotIn("config_realtime_process([0, 1, 2, 3], 5)", policy)


if __name__ == "__main__":
  main()
