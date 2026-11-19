#!/usr/bin/env python3
"""Source checks for the no-activation Qualcomm compile recipe."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
COMPILER = ROOT / "tools/forester/compile_2025_dm_tizi.sh"
SOURCE = ROOT / "integration/2025dm/models/dmonitoring_model.onnx"
TINYGRAD = ROOT / "tinygrad_repo/examples/openpilot/compile_onnx.py"
ACTIVE = ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py"


class ForesterQcomCompilerContractTests(unittest.TestCase):
  def test_source_neural_weights_and_compiler_are_bundled(self):
    self.assertTrue(SOURCE.is_file())
    self.assertEqual(SOURCE.stat().st_size, 7_196_502)
    self.assertTrue(TINYGRAD.is_file())
    self.assertIn("--out-of-band", TINYGRAD.read_text())

  def test_compiler_refuses_non_tizi_or_unconfirmed_offroad(self):
    s = COMPILER.read_text()
    for anchor in (
      '--offroad-confirmed',
      'uname -m',
      '/dev/kgsl-3d0',
      'AGNOS_VERSION="19.9"',
      '50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb',
      'JIT_BATCH_SIZE=0',
      'IMAGE=0 FLOAT16=0',
      'OPENPILOT_HACKS=1',
      '--benchmark-runs 1',
    ):
      with self.subTest(anchor=anchor):
        self.assertIn(anchor, s)

  def test_compiler_only_builds_original_2025_model(self):
    s = COMPILER.read_text()
    self.assertIn('dmonitoring_model_2025_tizi_tinygrad.pkl', s)
    self.assertIn('integration/2025dm/compiled', s)
    self.assertIn('if [[ -e "$PKL" ]]', s)
    self.assertNotIn('cp "$PKL" "$ROOT/openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl"', s)
    self.assertNotIn('mv "$PKL" "$ROOT/openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl"', s)
    self.assertNotIn('Params().put_bool', s)
    self.assertIn("Original2025DMModelState", ACTIVE.read_text())
    self.assertNotIn("monitoring.policy import DriverMonitoring", s)
    self.assertIn("forester_2025_policy import DriverMonitoring", s)

  def test_model_tensor_sizes_are_validated_after_compilation(self):
    s = COMPILER.read_text()
    for literal in ('(1, 1382400)', '(1, 3)', '(1, 596)', 'load_pickle(pkl, out_of_band=True)'):
      self.assertIn(literal, s)


if __name__ == "__main__":
  unittest.main()
