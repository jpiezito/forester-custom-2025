#!/usr/bin/env python3
"""Offline source-compatibility checks: 2026 TIZI base vs mpurnell1 Subaru.

These tests compare parsed code instead of requiring any car, CAN bus, or
installation. They are NOT a substitute for Panda/H7 safety or on-car tests.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SUBARU = ROOT / "opendbc_repo/opendbc/car/subaru"
SUNNY_SUBARU = ROOT / "opendbc_repo/opendbc/sunnypilot/car/subaru"
REFERENCE = ROOT / "integration/mpurnell1-subaru"

def load(path):
  assert path.is_file(), f"Source is missing: {path}"
  return path.read_text()

class SubaruCompatibilityTests(unittest.TestCase):
  def test_controller_logic_matches_mpurnell(self):
    # Upstream and current differ only by a blank line: same AST and behavior.
    actual = ast.parse(load(SUBARU / "carcontroller.py"))
    reference = ast.parse(load(REFERENCE / "carcontroller.py"))
    self.assertEqual(ast.dump(actual, include_attributes=False),
                     ast.dump(reference, include_attributes=False))

  def test_sng_source_matches_mpurnell_exactly(self):
    self.assertEqual(load(SUNNY_SUBARU / "stop_and_go.py"),
                     load(REFERENCE / "stop_and_go.py"))

  def test_steering_fault_handback_still_present(self):
    source = load(SUBARU / "carcontroller.py")
    for token in ("common_fault_avoidance(", "MAX_STEER_RATE_FRAMES",
                  "MAX_STEER_RATE", "STEER_RATE_LIMITED", "apply_steer_req"):
      with self.subTest(token=token):
        self.assertIn(token, source)

  def test_current_subaru_bsm_layout_is_preserved(self):
    # Newer 2026 car data uses the SubaruFlags.HAS_BSM bit instead of
    # the retired enableBsm flag from mpurnell's historical source.
    self.assertIn("SubaruFlags.HAS_BSM", load(SUBARU / "carstate.py"))
    self.assertIn("SubaruFlags.HAS_BSM", load(SUBARU / "interface.py"))
    self.assertIn("HAS_BSM", load(SUBARU / "values.py"))

  def test_do_not_restore_unsupported_subaru_longitudinal(self):
    # The 2026 base intentionally disables alpha longitudinal pending
    # speed-dependent limits. Keep this while porting steering/SnG.
    self.assertIn("ret.alphaLongitudinalAvailable = False",
                  load(SUBARU / "interface.py"))

if __name__ == "__main__":
  unittest.main()
