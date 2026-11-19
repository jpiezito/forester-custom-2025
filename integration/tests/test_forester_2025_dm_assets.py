#!/usr/bin/env python3
"""Prove the original 2025.002.000 driver-monitoring source and ONNX are present.

This is a source / binary provenance test, not a GPU compatibility or driving
safety test. It intentionally confirms the historical neural net cannot yet
be substituted for the live 2026 monitoring model.
"""
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "integration/2025dm"
MODEL = ORIGINAL / "models/dmonitoring_model.onnx"

SOURCE_GIT_OBJECTS = {
  "helpers.py": "9649df9a2bbf42e9204625dc4fd1b11082848dd3",
  "dmonitoringd.py": "71733f99fc093b13397cbc94ba901e88e072a7d1",
  "dmonitoringmodeld.py": "215056e6e65835f7221418da89c0c238cc9cf7a3",
}
MODEL_SHA256 = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"
MODEL_SIZE = 7_196_502


def git_blob_id(content: bytes) -> str:
  return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


class Historical2025DMAssets(unittest.TestCase):
  def test_exact_original_source_blobs(self):
    for name, sha in SOURCE_GIT_OBJECTS.items():
      with self.subTest(name=name):
        file = ORIGINAL / name
        self.assertTrue(file.is_file(), name)
        self.assertEqual(git_blob_id(file.read_bytes()), sha)

  def test_original_onnx_is_the_full_verified_binary_not_an_lfs_pointer(self):
    self.assertTrue(MODEL.is_file(), str(MODEL))
    self.assertEqual(MODEL.stat().st_size, MODEL_SIZE)
    hash_state = hashlib.sha256()
    with MODEL.open("rb") as handle:
      for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        hash_state.update(chunk)
    self.assertEqual(hash_state.hexdigest(), MODEL_SHA256)

  def test_original_model_required_classification_outputs_were_preserved(self):
    source = (ORIGINAL / "dmonitoringmodeld.py").read_text()
    self.assertIn('("ready_prob", ctypes.c_float*4)', source)
    self.assertIn('("not_ready_prob", ctypes.c_float*2)', source)
    self.assertIn('msg.readyProb =', source)
    self.assertIn('msg.notReadyProb =', source)
    self.assertIn('OUTPUT_SIZE = 84 + FEATURE_LEN', source)

  def test_live_2026_dm_is_not_accidentally_overwritten(self):
    active = (ROOT / "openpilot/selfdrive/monitoring/dmonitoringd.py").read_text()
    self.assertIn("from openpilot.selfdrive.monitoring.policy import DriverMonitoring", active)
    self.assertNotIn("from openpilot.selfdrive.monitoring.forester_2025_policy import DriverMonitoring", active)
    modern_runner = (ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py").read_text()
    self.assertNotIn("msg.readyProb =", modern_runner)
    self.assertNotIn("msg.notReadyProb =", modern_runner)

  def test_new_schema_retains_old_ready_prob_fields_but_marks_them_deprecated(self):
    schema = (ROOT / "openpilot/cereal/log.capnp").read_text()
    self.assertIn("struct DriverStateV2 {", schema)
    self.assertIn("notReadyProb @12 :List(Float32)", schema)
    self.assertIn("readyProb @11 :List(Float32)", schema)
    self.assertIn("deprecated :group", schema)

if __name__ == "__main__":
  unittest.main()
