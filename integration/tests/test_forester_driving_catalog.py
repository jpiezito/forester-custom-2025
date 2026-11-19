#!/usr/bin/env python3
"""Offline tests for pinned SL2/SL3 and 2026 QCOM driving model catalogue."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "openpilot/sunnypilot/models/forester_catalog.py"
FETCHER = ROOT / "openpilot/sunnypilot/models/fetcher.py"
spec = importlib.util.spec_from_file_location("forester_catalog", MODULE)
assert spec and spec.loader
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)

class ForesterModelCatalogTests(unittest.TestCase):
  def test_mandatory_space_lab_models_are_pinned(self):
    m = catalog.read_pinned_catalog()["bundles"]
    models = {b["short_name"]: b for b in m}
    for name in ("SL2", "SL3"):
      with self.subTest(name=name):
        self.assertIn(name, models)
        bundle = models[name]
        self.assertEqual(bundle["runner"], "tinygrad")
        self.assertTrue(bundle["is_20hz"])
        self.assertFalse(bundle["is_big"])
        self.assertEqual(bundle["minimum_selector_version"], "21")
        artifact = bundle["models"][0]["artifact"]
        self.assertTrue(artifact["file_name"].endswith("_tinygrad.pkl"))
        self.assertEqual(len(artifact["download_uri"]["sha256"]), 64)
        self.assertTrue(artifact["download_uri"]["url"].startswith("https://huggingface.co/"))

  def test_offline_catalog_has_every_2026_snapshot(self):
    m = catalog.merge_model_catalog({}, "qcom")["bundles"]
    self.assertEqual(len(m), 33)
    self.assertEqual(sum("2026" in b["display_name"] for b in m), 31)
    self.assertEqual(len({b["ref"] for b in m}), 33)

  def test_online_catalog_cannot_remove_required_models(self):
    remote = {"bundles": [
      {"short_name":"SL2", "ref":"different_ref", "models":[], "index":100},
      {"short_name":"SL3", "ref":"also_different_ref", "models":[], "index":101},
    ]}
    all_models = catalog.merge_model_catalog(remote, "qcom")["bundles"]
    found = {b["short_name"]: b for b in all_models}
    self.assertEqual(len(all_models), 33)
    for key, (ref, sha) in catalog.REQUIRED_MODELS.items():
      self.assertEqual(found[key]["ref"], ref)
      self.assertEqual(found[key]["models"][0]["artifact"]["download_uri"]["sha256"], sha)

  def test_live_new_2026_models_are_appended(self):
    remote = {"bundles": [
      {"short_name":"NOV2026", "display_name":"Future 2026 Model",
       "ref":"test-new-2026-ref", "index":10, "is_big":False,
       "generation":"12", "environment":"development", "runner":"tinygrad",
       "minimum_selector_version":"21", "is_20hz":True,
       "overrides":{"folder":"2026 Deep RL Models"},
       "models":[{"type":"chunked","artifact":{"file_name":"future_tinygrad.pkl",
         "download_uri":{"url":"https://example.com/model.pkl","sha256":"0"*64}}}]},
    ]}
    result = catalog.merge_model_catalog(remote, "qcom")["bundles"]
    self.assertEqual(len(result), 34)
    self.assertTrue(any(b["short_name"]=="NOV2026" for b in result))
    self.assertEqual(len({b["index"] for b in result}), 34)

  def test_chestnut_catalog_is_not_affected(self):
    remote = {"bundles":[{"short_name":"CHESTNUT","is_big":True}]}
    self.assertEqual(catalog.merge_model_catalog(remote, "chestnut"), remote)

  def test_main_model_fetcher_uses_local_catalog(self):
    src = FETCHER.read_text()
    self.assertIn("from openpilot.sunnypilot.models.forester_catalog import merge_model_catalog", src)
    self.assertIn("merge_model_catalog(response.json(), source)", src)
    self.assertIn("merge_model_catalog(cached_data, source)", src)
    self.assertIn('merge_model_catalog(params.get(f"ModelManager_ModelsCache{suffix}"), source)', src)

if __name__ == "__main__":
  unittest.main()
