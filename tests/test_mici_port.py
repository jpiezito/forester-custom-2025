#!/usr/bin/env python3
"""Regression checks for future Comma four MICI support, separate from TIZI."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/frozen"))
from platform_targets import PRODUCTS, check_native_identity, parse_model
from check_mici_port import evaluate, REQUIRED_GATES


class CommaFourPortTests(unittest.TestCase):
    def test_hardware_names(self):
        self.assertEqual(PRODUCTS["tici"], "comma three")
        self.assertEqual(PRODUCTS["tizi"], "comma 3X")
        self.assertEqual(PRODUCTS["mici"], "comma four")
        self.assertEqual(parse_model("comma mici\x00"), "mici")
        self.assertEqual(parse_model("comma tizi\x00"), "tizi")
        self.assertEqual(parse_model("comma tici\x00"), "tici")
        self.assertEqual(parse_model("comma mizi\x00"), "")
        self.assertEqual(parse_model("Hosted Linux"), "")

    def test_mici_identity_requires_exact_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            model = base / "model"
            version = base / "VERSION"
            markers = (base / "TICI", base / "AGNOS")
            for marker in markers:
                marker.touch()
            model.write_bytes(b"comma mici\x00")
            version.write_text("14.0")
            result = check_native_identity("mici", model_path=model,
                                           version_path=version,
                                           marker_paths=markers, machine="aarch64")
            self.assertEqual((result.codename, result.agnos), ("mici", "14.0"))
            # This is a simulated version, NOT a supported MICI AGNOS pin.
            with self.assertRaisesRegex(RuntimeError, "Wrong hardware"):
                check_native_identity("tizi", model_path=model,
                                      version_path=version,
                                      marker_paths=markers, machine="aarch64")
            with self.assertRaisesRegex(RuntimeError, "hosted Linux"):
                check_native_identity("mici", model_path=model,
                                      version_path=version,
                                      marker_paths=markers, machine="x86_64")
            markers[0].unlink()
            with self.assertRaisesRegex(RuntimeError, "hardware markers"):
                check_native_identity("mici", model_path=model,
                                      version_path=version,
                                      marker_paths=markers, machine="aarch64")

    def test_mici_compatibility_explicitly_not_finished(self):
        pending = evaluate(ROOT)
        self.assertEqual(set(pending), set(REQUIRED_GATES))

    def test_cannot_turn_on_mici_release_by_editing_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "docs"
            dst.mkdir(parents=True)
            frozen = (ROOT / "docs/forester-frozen-source.json").read_text()
            (dst / "forester-frozen-source.json").write_text(frozen)
            matrix = json.loads((ROOT / "docs/device-compatibility.json").read_text())
            matrix["targets"]["mici"]["installable"] = True
            (dst / "device-compatibility.json").write_text(json.dumps(matrix))
            with self.assertRaisesRegex(ValueError, "readiness flag"):
                evaluate(Path(tmp))
            for key in REQUIRED_GATES:
                matrix["targets"]["mici"]["checks"][key] = "passed"
            (dst / "device-compatibility.json").write_text(json.dumps(matrix))
            with self.assertRaisesRegex(ValueError, "unported TIZI"):
                evaluate(Path(tmp))


if __name__ == "__main__":
    unittest.main()
