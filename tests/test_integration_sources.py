"""Static-only checks for the 2025/Forester migration source snapshots.

This does not execute vehicle code or validate safety behavior at runtime.
"""
import ast
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / "integration" / "donor"
HELPER = ROOT / "integration" / "legacy-overlay" / "selfdrive" / "controls" / "lib" / "desire_helper.py"


def git_blob_sha(content: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\\0" + content).hexdigest()


class TestIntegrationSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "integration" / "sources.json").read_text())

    def test_donor_sources_match_pinned_snapshot(self):
        for relative, expected_sha in self.manifest["snapshot_files"].items():
            with self.subTest(relative=relative):
                source = DONOR / relative
                self.assertTrue(source.is_file(), f"Missing donor file: {source}")
                self.assertEqual(git_blob_sha(source.read_bytes()), expected_sha)

    def test_python_files_are_syntactically_valid(self):
        for path in list(DONOR.rglob("*.py")) + [HELPER]:
            with self.subTest(path=str(path)):
                ast.parse(path.read_text(), filename=str(path))

    def test_eps_guard_and_real_warning_are_retained(self):
        code = (DONOR / "opendbc/car/subaru/carstate.py").read_text()
        self.assertIn("HIGH_ANGLE_CUT_DEG = 88", code)
        self.assertIn("HIGH_ANGLE_RESTORE_DEG = 84", code)
        self.assertIn('cp.vl["Brake_Pressure_L_R"]["Steering_Angle"]', code)
        self.assertIn('cp.vl["Steering_Torque"]["Steer_Warning"] == 1 or self.high_angle_cut', code)

    def test_2025_lane_change_handback_adjustment(self):
        text = HELPER.read_text()
        self.assertIn("self.prev_one_blinker = one_blinker and (lateral_active or carstate.steerFaultTemporary)", text)

    def test_no_driver_monitoring_replacement(self):
        paths = [str(p).lower() for p in (ROOT / "integration" / "legacy-overlay").rglob("*") if p.is_file()]
        self.assertFalse(any("monitoring/" in p or "dmonitoring" in p for p in paths),
                         "Legacy driver-monitoring files should be preserved, not overwritten")


if __name__ == "__main__":
    unittest.main()
