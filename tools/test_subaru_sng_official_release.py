#!/usr/bin/env python3
"""Verify the EXACT Sunnypilot v2025.002.000 Subaru SnG implementation.

Official release tag: sunnypilot/sunnypilot@4962753e47d58f6c86fc284710b6a444ae45788f
Tag's opendbc submodule: sunnypilot/opendbc@c7126f8ba620eb06fe345013081e97503331bbe1

This checks bytes of source files. It cannot verify the device firmware, run-
time command path, or whether Subaru EyeSight accepts transmitted resume.
"""
from pathlib import Path
import hashlib
import unittest

ROOT = Path(__file__).resolve().parents[1]
PINNED = {
    # Pinned opendbc submodule from the historical release
    "opendbc_repo/opendbc/sunnypilot/car/subaru/stop_and_go.py": "299bff05f17b2f5709a796a7edf47f14affa2653",
    "opendbc_repo/opendbc/sunnypilot/car/subaru/subarucan_ext.py": "ffe9bf06b6bde946c19a1e25c2b2515fc1b99024",
    "opendbc_repo/opendbc/car/subaru/carcontroller.py": "fbc55f082e99700b180bd2b23bcac3d120197229",
    "opendbc_repo/opendbc/sunnypilot/car/interfaces.py": "c0d9df6838b3320ca85309451fda11bf8ad0f414",
    "opendbc_repo/opendbc/car/subaru/interface.py": "0a27f46ddd0eb9892821f05504c204ae4d1a7ed1",
    "opendbc_repo/opendbc/safety/modes/subaru.h": "1bbeaabaf6cc76266ac2a0c039a6189cbcf17864",
    "opendbc_repo/opendbc/safety/modes/subaru_common.h": "1bab15508f83d75709c198e7b259ff260e9ca3cc",
    # Control and safety wiring from the historical Sunnypilot release
    "selfdrive/controls/controlsd.py": "b381879a7aa0cf22837c467eed277472c04c405a",
    "selfdrive/car/card.py": "6758432b681cf6f4b6a1c44eeaee6922010da93a",
    "selfdrive/pandad/panda_safety.cc": "29e96032bf98fd60ce0764219af6e484086107d4",
    "sunnypilot/selfdrive/car/interfaces.py": "2cfbd1eec8ee4b8b7797f796384dfb2965007155",
    "common/params_keys.h": "df53261eb2b3bb7f8bf1dc6dd85f13fc1fcdba7f",
}


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()


class OfficialSngParity(unittest.TestCase):
    def test_official_release_bytes(self):
        for path, expected in PINNED.items():
            with self.subTest(path=path):
                file = ROOT / path
                self.assertTrue(file.is_file(), f"Missing {path}")
                self.assertEqual(git_blob_sha(file.read_bytes()), expected,
                                 f"Not the exact v2025.002.000 implementation: {path}")

    def test_steering_patch_remains_separate(self):
        custom = (ROOT / "opendbc_repo/opendbc/car/subaru/carstate.py").read_text()
        self.assertIn("HIGH_ANGLE_CUT_DEG = 88", custom)
        self.assertIn("SnGCarState.update(self, ret, can_parsers)", custom)
        self.assertIn("cp_es_distance.vl[\"ES_Distance\"]", custom)


if __name__ == "__main__":
    unittest.main(verbosity=2)
