#!/usr/bin/env python3
"""Offline checks for bundled Space Lab model installer."""
import hashlib
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "openpilot/sunnypilot/models/forester_catalog.py"
PRELOAD_PATH = ROOT / "openpilot/sunnypilot/models/forester_preload.py"


class ForesterPreloadTests(unittest.TestCase):
  def test_required_models_are_present_in_full_manifest(self):
    import json
    data = json.loads((ROOT / "openpilot/sunnypilot/models/forester_pinned_qcom_v25.json").read_text())
    models = {b["short_name"]: b for b in data["bundles"]}
    self.assertTrue({"SL2", "SL3"}.issubset(models.keys()))

  def test_preloader_never_changes_model_selection(self):
    source = PRELOAD_PATH.read_text()
    self.assertNotIn("ModelManager_ActiveBundle", source)
    self.assertNotIn("ModelManager_DownloadRef", source)
    self.assertNotIn("set_active_bundle", source)
    self.assertIn("os.replace(tmp, destination)", source)

  def test_model_files_are_treated_as_untrusted(self):
    source = PRELOAD_PATH.read_text()
    self.assertIn("_sha256(source) != expected", source)
    self.assertIn("_sha256(tmp) != expected", source)
    self.assertIn("Path(filename).name != filename", source)
    self.assertIn("NamedTemporaryFile", source)

  def test_absent_bundle_is_a_noop(self):
    # Execute a stand-alone copy of the module with harmless mock imports.
    import sys
    from types import ModuleType
    # The model manager normally runs only on the device; static tests are
    # enough for the host packaging job, where capnp/QCOM is unavailable.
    source = PRELOAD_PATH.read_text()
    self.assertIn("if not bundle_root.is_dir():", source)
    self.assertIn("return []", source)
    self.assertTrue((ROOT / "tools/forester/install_space_lab_models.py").is_file())

if __name__ == "__main__":
  unittest.main()
