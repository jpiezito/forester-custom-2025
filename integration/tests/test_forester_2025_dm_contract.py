#!/usr/bin/env python3
"""Pin the inspected 2025.002.000 neural network's TIZI integration contract.

This checks the historical inputs and readiness-dependent policy remain
explicit requirements. It never enables driver monitoring in a car.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs/FORESTER-2025-DM-ONNX-CONTRACT.json"
PORT = ROOT / "openpilot/selfdrive/monitoring/forester_2025_policy.py"
ORIGINAL_RUNNER = ROOT / "integration/2025dm/dmonitoringmodeld.py"
CURRENT_RUNNER = ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py"


class HistoricalDMContractTests(unittest.TestCase):
  def test_original_neural_model_geometry(self):
    data = json.loads(CONTRACT.read_text())
    self.assertEqual(data["onnx_ir_version"], 7)
    self.assertEqual(data["onnx_opsets"]["ai.onnx"], 14)
    self.assertEqual(data["inputs"][0]["shape"], [1, 1382400])
    self.assertEqual(data["inputs"][0]["data_type_name"], "UINT8")
    self.assertEqual(data["inputs"][1]["shape"], [1, 3])
    self.assertEqual(data["inputs"][1]["data_type_name"], "FLOAT32")
    self.assertEqual(data["outputs"][0]["shape"], [1, 596])
    self.assertEqual(data["outputs"][0]["data_type_name"], "FLOAT16")
    self.assertEqual(data["original_model_bytes"], 7196502)

  def test_2025_runner_struct_exactly_matches_output_length(self):
    source = ORIGINAL_RUNNER.read_text()
    self.assertIn("OUTPUT_SIZE = 84 + FEATURE_LEN", source)
    self.assertIn("FEATURE_LEN = 512", source)
    self.assertIn('"ready_prob", ctypes.c_float*4', source)
    self.assertIn('"not_ready_prob", ctypes.c_float*2', source)

  def test_compiled_tizi_neural_runtime_still_required(self):
    data = json.loads(CONTRACT.read_text())
    self.assertEqual(data["target"]["integration_status"],
                     "original ONNX archived; TIZI compiled runtime not yet available")
    self.assertIn("notReadyProb", ORIGINAL_RUNNER.read_text())
    self.assertNotIn("notReadyProb", CURRENT_RUNNER.read_text())
    self.assertIn("readyProb/notReadyProb model outputs missing", PORT.read_text())

  def test_tizi_camera_selected_without_changing_2025_thresholds(self):
    src = PORT.read_text()
    self.assertIn('DEVICE_CAMERAS[("tizi", "ar0231")]', src)
    self.assertIn('self._MAX_TERMINAL_ALERTS = 3', src)
    self.assertIn('self._DISTRACTED_TIME = 11.', src)


if __name__ == "__main__":
  unittest.main()
