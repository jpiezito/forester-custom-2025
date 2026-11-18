#!/usr/bin/env python3
"""Comma 3X TIZI hardware target regression checks. No physical device needed."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "frozen"))
from check_tizi_target import parse_device_type, REQUIRED_DEVICE, REQUIRED_OS_VERSION


class DeviceTargetTests(unittest.TestCase):
    def test_comma3x_is_tizi(self):
        self.assertEqual(parse_device_type("comma tizi\x00"), "tizi")
        self.assertEqual(REQUIRED_DEVICE, "tizi")

    def test_original_comma3_is_not_3x(self):
        self.assertEqual(parse_device_type("comma tici\x00"), "tici")
        self.assertNotEqual(parse_device_type("comma tici\x00"), REQUIRED_DEVICE)

    def test_comma4_not_3x(self):
        self.assertEqual(parse_device_type("comma mici\x00"), "mici")
        self.assertNotEqual(parse_device_type("comma mici\x00"), REQUIRED_DEVICE)

    def test_bad_or_unexpected_model_denied(self):
        for value in ("", "some Linux PC", "TICI", "comma tizi2", "\x00"):
            with self.subTest(value=value):
                self.assertNotEqual(parse_device_type(value), REQUIRED_DEVICE)

    def test_agnos_version_is_pinned(self):
        self.assertEqual(REQUIRED_OS_VERSION, "13.1")


if __name__ == "__main__":
    unittest.main()
