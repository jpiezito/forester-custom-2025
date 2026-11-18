#!/usr/bin/env python3
"""TIZI release archive staging smoke tests. Pure fixtures; no hardware needed."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "frozen"))
from audit_tizi_package import audit, NATIVE_BINARIES, PANDA_H7_FIRMWARE, REQUIRED


def fixture(root: Path):
    for name in REQUIRED + NATIVE_BINARIES + PANDA_H7_FIRMWARE:
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"" if name == "prebuilt" else b"ok")
    for name in NATIVE_BINARIES:
        elf = bytearray(64)
        elf[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", elf, 18, 183)
        (root / name).write_bytes(elf)
    (root / "docs/forester-frozen-source.json").write_text(json.dumps({
        "device_target": "tizi",
        "agnos_required": "13.1",
        "automatic_application_updater": False,
    }))


class TiziPackageTests(unittest.TestCase):
    def test_valid_native_staging_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            audit(stage)

    def test_wrong_architecture_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            exe = stage / NATIVE_BINARIES[0]
            data = bytearray(exe.read_bytes())
            struct.pack_into("<H", data, 18, 62)  # x86_64, not aarch64
            exe.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "not a native AArch64 ELF"):
                audit(stage)

    def test_missing_panda_h7_signed_firmware_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            (stage / PANDA_H7_FIRMWARE[0]).unlink()
            with self.assertRaisesRegex(ValueError, "panda_h7.bin.signed"):
                audit(stage)

    def test_signing_material_not_permitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            secret = stage / "panda/certs/debug"
            secret.parent.mkdir(parents=True, exist_ok=True)
            secret.write_text("test key, not a real signing key")
            with self.assertRaisesRegex(ValueError, "signing directory leaked"):
                audit(stage)

    def test_unhydrated_lfs_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            model = stage / "selfdrive/modeld/models/driving_vision.onnx"
            model.parent.mkdir(parents=True, exist_ok=True)
            model.write_text("version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "Unhydrated Git LFS"):
                audit(stage)

    def test_cross_device_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            meta = stage / "docs/forester-frozen-source.json"
            j = json.loads(meta.read_text())
            j["device_target"] = "mici"
            meta.write_text(json.dumps(j))
            with self.assertRaisesRegex(ValueError, "comma 3X"):
                audit(stage)

    def test_unresolved_symlinks_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            fixture(stage)
            (stage / "subaru_source_link").symlink_to("../outside")
            with self.assertRaisesRegex(ValueError, "Unresolved symlink"):
                audit(stage)


if __name__ == "__main__":
    unittest.main()
