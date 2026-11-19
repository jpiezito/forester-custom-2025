#!/usr/bin/env python3
"""Host-side checks for the non-publishing 2025 Qualcomm smoke test."""
import ast
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/forester/smoke_2025_dm_qcom.py"
COMPILER = ROOT / "tools/forester/compile_2025_dm_tizi.sh"


class Original2025QcomSmokeContracts(unittest.TestCase):
  def test_original_2025_compiler_bash_syntax(self):
    subprocess.run(["bash", "-n", str(COMPILER)], check=True)

  def test_smoke_script_parses(self):
    ast.parse(SCRIPT.read_text(), filename=str(SCRIPT))

  def test_offroad_confirmation_required(self):
    p = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    self.assertNotEqual(p.returncode, 0)
    self.assertIn("--offroad-confirmed", p.stderr)

  def test_host_cannot_execute_qcom_gpu_path(self):
    p = subprocess.run([sys.executable, str(SCRIPT), "--offroad-confirmed"],
                       capture_output=True, text=True)
    self.assertNotEqual(p.returncode, 0)
    self.assertIn("requires real TIZI/QCOM hardware", p.stderr)

  def test_original_network_is_verified_and_compiled_model_separated(self):
    s = SCRIPT.read_text()
    self.assertIn('dmonitoring_model_2025_tizi_tinygrad.pkl', s)
    self.assertIn('AGNOS_VERSION="19.9"', s)
    self.assertIn('50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb', s)
    self.assertIn('compiled/forester_2025_qcom_smoke.json', s)
    self.assertIn('validate_compiled_2025_specs(jits)', s)

  def test_never_reads_camera_or_publishes_live_dm_messages(self):
    s = SCRIPT.read_text()
    for token in ("VisionIpcClient", "PubMaster(", "pm.send(", "managerState",
                  "selfdriveState", "carControl", "DoReboot", "DriverTooDistracted"):
      with self.subTest(token=token):
        self.assertNotIn(token, s)
    self.assertNotIn("from openpilot.selfdrive.monitoring import dmonitoringd", s)
    self.assertIn('np.full((1, 1382400), brightness, dtype=np.uint8)', s)
    self.assertIn('np.zeros((1, 3), dtype=np.float32)', s)

  def test_qcom_smoke_validates_original_readiness(self):
    s = SCRIPT.read_text()
    self.assertIn('historical_readiness(data)', s)
    self.assertIn('fill_2026_driver_state_from_original_2025(', s)
    self.assertIn('"real_cabin_camera_verified": False', s)
    self.assertIn('"onroad_tested": False', s)


if __name__ == "__main__":
  unittest.main()
