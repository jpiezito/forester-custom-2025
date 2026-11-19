#!/usr/bin/env python3
"""Host-only AGNOS19 TIZI original-DM model-runner interface contracts.

Validate the actual 2025 model specs with an extracted pure function, without
importing Qualcomm/Tinygrad GPU modules on the GitHub Ubuntu runner.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_PATH = ROOT / "openpilot/selfdrive/modeld/forester_2025_tizi_runtime.py"
MODERN_PATH = ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py"
ORIGINAL_PATH = ROOT / "integration/2025dm/dmonitoringmodeld.py"
COMPILER_PATH = ROOT / "tools/forester/compile_2025_dm_tizi.sh"

SRC = RUNTIME_PATH.read_text()
MODERN = MODERN_PATH.read_text()
ORIGINAL = ORIGINAL_PATH.read_text()


def load_pure_spec_validator():
  syntax = ast.parse(SRC)
  f = next(n for n in syntax.body if isinstance(n, ast.FunctionDef) and n.name == "validate_compiled_2025_specs")
  module = ast.fix_missing_locations(ast.Module(body=[f], type_ignores=[]))
  namespace = {"__builtins__": __builtins__}
  exec(compile(module, str(RUNTIME_PATH), "exec"), namespace)
  return namespace[f.name]


class Original2025QcomRunnerContracts(unittest.TestCase):
  def setUp(self):
    self.check = load_pure_spec_validator()
    self.good = {
      "input_specs": {
        "input_img": ((1, 1382400), "uint8", "QCOM"),
        "calib": ((1, 3), "float32", "QCOM"),
      },
      "output_specs": {
        "outputs": ((1, 596), "float16", "QCOM"),
      },
    }

  def test_original_2025_model_spec_is_accepted(self):
    self.assertIsNone(self.check(self.good))

  def test_stock_2026_model_or_wrong_shapes_are_rejected(self):
    from copy import deepcopy
    for part, name, shape in (
      ("input_specs", "input_img", (1, 1000)),
      ("input_specs", "calib", (1, 4)),
      ("output_specs", "outputs", (1, 72)),
    ):
      with self.subTest(part=part, name=name):
        changed = deepcopy(self.good)
        old = changed[part][name]
        changed[part][name] = (shape,) + old[1:]
        with self.assertRaises(ValueError):
          self.check(changed)

  def test_unsupported_tensor_types_are_rejected(self):
    from copy import deepcopy
    for part, name, dtype in (
      ("input_specs", "input_img", "float32"),
      ("input_specs", "calib", "float16"),
      ("output_specs", "outputs", "uint8"),
    ):
      with self.subTest(part=part, name=name):
        changed = deepcopy(self.good)
        old = changed[part][name]
        changed[part][name] = (old[0], dtype, old[2])
        with self.assertRaises(ValueError):
          self.check(changed)

  def test_2026_native_camera_warp_is_reused(self):
    for token in (
      "get_nv12_info(cam_w, cam_h)",
      'Tensor.from_blob(',
      'M_inv=self.warp_inputs["transform"]',
      'f"dm_warp_{cam_w}x{cam_h}_tinygrad.pkl"',
      'self.run_model(output_buffers=self.outputs, **self.tensor_inputs)',
    ):
      with self.subTest(token=token):
        self.assertIn(token, SRC)
        # Same camera/warp plumbing in the pinned original 2026 model runner.
        self.assertTrue(
          token.replace('"', "'") in MODERN or
          token == 'self.run_model(output_buffers=self.outputs, **self.tensor_inputs)'
        )

  def test_experimental_qcom_runner_does_not_activate_or_publish(self):
    self.assertIn('dmonitoring_model_2025_tizi_tinygrad.pkl', SRC)
    self.assertIn('integration/2025dm/compiled/', SRC)
    self.assertNotIn("PubMaster(", SRC)
    self.assertNotIn("ProcessConfig(", SRC)
    self.assertNotIn("pm.send(", SRC)
    self.assertNotIn("def main(", SRC)
    self.assertNotIn("forester_2025_tizi_runtime", MODERN)
    self.assertIn("from openpilot.selfdrive.modeld.forester_2025_wire import", SRC)

  def test_compiler_only_writes_a_separate_experimental_model(self):
    s = COMPILER_PATH.read_text()
    self.assertIn('dmonitoring_model_2025_tizi_tinygrad.pkl', s)
    self.assertIn('MODEL="$ROOT/integration/2025dm/models/dmonitoring_model.onnx"', s)
    self.assertNotIn('mv "$PKL"', s)
    self.assertNotIn('cp "$PKL"', s)

  def test_calibration_and_model_checks_fail_closed(self):
    self.assertIn('np.shape(calib) != (3,)', SRC)
    self.assertIn('np.shape(transform) != (3, 3)', SRC)
    self.assertIn('raw.size != 596 or not np.all(np.isfinite(raw))', SRC)
    self.assertIn('not str(self.device).startswith("QCOM")', SRC)
    self.assertIn("make_packet", SRC)
    self.assertIn("fill_2026_driver_state_from_original_2025(", SRC)


if __name__ == "__main__":
  unittest.main()
