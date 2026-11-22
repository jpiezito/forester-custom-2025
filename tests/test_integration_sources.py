"""Static-only checks for the 2025/Forester migration source snapshots.

This does not execute vehicle code or validate safety behavior at runtime.
"""
import ast
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / "integration" / "donor"
HELPER = ROOT / "integration" / "legacy-overlay" / "selfdrive" / "controls" / "lib" / "desire_helper.py"


def git_blob_sha(content: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()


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


    def test_legacy_safety_framework_is_not_overwritten(self):
        # Verify the actual assembly plan, rather than merely searching text.
        script_path = ROOT / "tools" / "prepare_2025_subaru_tree.py"
        spec = importlib.util.spec_from_file_location("forester_assembler", script_path)
        assembler = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(assembler)
        manifest = dict(self.manifest)
        preserved = {}
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir)
            for relative in self.manifest["legacy_preserved_safety"]:
                legacy = target / "opendbc_repo" / relative
                legacy.parent.mkdir(parents=True, exist_ok=True)
                legacy.write_text("2025 pinned safety placeholder: " + relative)
                preserved[relative] = assembler.git_blob_sha(legacy.read_bytes())
            manifest["legacy_preserved_safety"] = preserved
            changes = assembler.plan(target, manifest)
            overwritten = {
                str(destination.relative_to(target / "opendbc_repo"))
                for _, destination in changes
                if destination.is_relative_to(target / "opendbc_repo")
            }
            self.assertFalse(overwritten.intersection(preserved),
                             "Do not transplant donor Panda safety sources into 2025")
            for source, destination in changes:
                self.assertTrue(source.is_file())
            # Fail closed if historical safety code deviates from the pinned baseline.
            changed = target / "opendbc_repo" / next(iter(preserved))
            changed.write_text("different safety code")
            with self.assertRaisesRegex(ValueError, "Legacy Panda safety baseline changed"):
                assembler.plan(target, manifest)


if __name__ == "__main__":
    unittest.main()
