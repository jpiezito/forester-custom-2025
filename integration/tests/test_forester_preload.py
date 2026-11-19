#!/usr/bin/env python3
"""Run the actual offline Space Lab model installer using temporary files.

No comma device, capnp, live driving process, or Qualcomm GPU is needed.
"""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpilot.sunnypilot.models import forester_preload as preload

ROOT = Path(__file__).resolve().parents[2]


class ForesterPreloadTests(unittest.TestCase):
  def setUp(self):
    self.temp = TemporaryDirectory()
    self.addCleanup(self.temp.cleanup)
    self.root = Path(self.temp.name)
    self.bundle = self.root / "forester_models"
    self.cache = self.root / "device_model_cache"
    self.bundle.mkdir()

    self.sl2 = b"dummy test Space Lab 2 bytes, not a real model"
    self.sl3 = b"dummy test Space Lab 3 bytes, not a real model"
    self.filename2 = "sl2_tinygrad.pkl"
    self.filename3 = "sl3_tinygrad.pkl"
    self.checksums = {
      "SL2": ("sl2-immutable-ref", hashlib.sha256(self.sl2).hexdigest()),
      "SL3": ("sl3-immutable-ref", hashlib.sha256(self.sl3).hexdigest()),
    }
    self.manifest = {"bundles": [
      {"short_name": "SL2", "models": [{"artifact": {"file_name": self.filename2}}]},
      {"short_name": "SL3", "models": [{"artifact": {"file_name": self.filename3}}]},
    ]}

    self.p1 = patch.object(preload, "REQUIRED_MODELS", self.checksums)
    self.p2 = patch.object(preload, "read_pinned_catalog", return_value=self.manifest)
    self.p1.start()
    self.p2.start()
    self.addCleanup(self.p1.stop)
    self.addCleanup(self.p2.stop)

  def run_copy(self):
    return preload.install_bundled_models(bundle_root=self.bundle, model_root=self.cache)

  def test_absent_bundle_does_not_write_anything(self):
    self.bundle.rmdir()
    self.assertEqual(self.run_copy(), [])
    self.assertFalse(self.cache.exists())

  def test_both_verified_models_copy_to_device_cache(self):
    (self.bundle / self.filename2).write_bytes(self.sl2)
    (self.bundle / self.filename3).write_bytes(self.sl3)
    self.assertEqual(self.run_copy(), ["SL2", "SL3"])
    self.assertEqual((self.cache / self.filename2).read_bytes(), self.sl2)
    self.assertEqual((self.cache / self.filename3).read_bytes(), self.sl3)

  def test_existing_verified_model_is_left_untouched(self):
    (self.bundle / self.filename2).write_bytes(self.sl2)
    self.cache.mkdir()
    path = self.cache / self.filename2
    path.write_bytes(self.sl2)
    self.assertEqual(self.run_copy(), [])
    self.assertEqual(path.read_bytes(), self.sl2)

  def test_wrong_sha_rejected_before_any_installation(self):
    (self.bundle / self.filename2).write_bytes(b"not the pinned Space Lab file")
    with self.assertRaises(ValueError):
      self.run_copy()
    self.assertFalse((self.cache / self.filename2).exists())

  def test_unverified_cache_file_is_atomically_replaced(self):
    (self.bundle / self.filename2).write_bytes(self.sl2)
    self.cache.mkdir()
    (self.cache / self.filename2).write_bytes(b"corrupted old download")
    self.assertEqual(self.run_copy(), ["SL2"])
    self.assertEqual((self.cache / self.filename2).read_bytes(), self.sl2)
    self.assertEqual(list(self.cache.glob("*.tmp")), [])

  def test_missing_one_source_does_not_prevent_other_model(self):
    (self.bundle / self.filename3).write_bytes(self.sl3)
    self.assertEqual(self.run_copy(), ["SL3"])
    self.assertFalse((self.cache / self.filename2).exists())

  def test_no_model_activation_or_downgrade(self):
    source = (ROOT / "openpilot/sunnypilot/models/forester_preload.py").read_text()
    self.assertNotIn("ModelManager_ActiveBundle", source)
    self.assertNotIn("ModelManager_DownloadRef", source)
    self.assertIn("os.replace(tmp, destination)", source)
    self.assertTrue((ROOT / "tools/forester/install_space_lab_models.py").is_file())


if __name__ == "__main__":
  unittest.main()
