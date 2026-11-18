#!/usr/bin/env python3
"""Ensure runtime packaging never leaks Panda private signing assets or build files."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "frozen"))
from stage_tizi_runtime import retain_file, stage_tree


class RuntimeStagingTests(unittest.TestCase):
    def test_signing_keys_never_included(self):
        for path in (
            "panda/certs/debug", "panda/certs/release",
            "panda/crypto/sign.py", "panda/crypto/rsa.c",
            ".git/config", ".github/workflows/build.yml",
            ".venv/lib/secret", "panda/board/obj/panda_h7/main.o",
            "panda/board/obj/panda_jungle_h7.bin.signed",
            "selfdrive/ui/main.o", "selfdrive/ui/__pycache__/test.pyc",
            "release/build_release.sh", "tests/test.py",
            "docs/upstream-provenance/README.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(retain_file(path))
        self.assertTrue(retain_file("panda/board/obj/panda_h7.bin.signed"))
        self.assertTrue(retain_file("panda/board/obj/bootstub.panda_h7.bin"))
        self.assertTrue(retain_file("docs/forester-frozen-source.json"))
        self.assertTrue(retain_file("selfdrive/ui/ui"))
        self.assertTrue(retain_file("selfdrive/modeld/models/driving_vision.onnx"))

    def test_staging_filters_signing_material_before_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            target = Path(tmp) / "output"
            candidates = [
                "panda/certs/debug", "panda/crypto/sign.py",
                "panda/board/obj/panda_h7.bin.signed",
                "panda/board/obj/bootstub.panda_h7.bin",
                "selfdrive/ui/ui",
                "docs/forester-frozen-source.json",
            ]
            for path in candidates:
                f = source / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(path)
            files, size = stage_tree(source, target, candidates)
            self.assertEqual(files, 4)
            self.assertGreater(size, 0)
            self.assertFalse((target / "panda/certs").exists())
            self.assertFalse((target / "panda/crypto").exists())
            self.assertTrue((target / "panda/board/obj/panda_h7.bin.signed").exists())
            self.assertTrue((target / "selfdrive/ui/ui").exists())

    def test_refuse_recursive_package_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            with self.assertRaisesRegex(ValueError, "OUTSIDE"):
                stage_tree(source, source / "out", [])

    def test_refuse_symlink_to_external_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            outside = Path(tmp) / "external-model.onnx"
            source.mkdir()
            outside.write_text("not owned by our repo")
            f = source / "selfdrive/modeld/models/driving_vision.onnx"
            f.parent.mkdir(parents=True)
            f.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "External file"):
                stage_tree(source, Path(tmp) / "out", ["selfdrive/modeld/models/driving_vision.onnx"])

    def test_path_traversal_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            retain_file("../../outside.txt")


if __name__ == "__main__":
    unittest.main()
