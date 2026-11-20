#!/usr/bin/env python3
"""Validate the pinned 2025-2026 Qualcomm small-model catalog (offline, stdlib only)."""
from datetime import date, datetime
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
models = ROOT / "openpilot/sunnypilot/models"
data = json.loads((models / "forester_pinned_qcom_v25.json").read_text(encoding="utf-8"))
bundles = data["bundles"]
assert len(bundles) == 72, f"Expected 72 small models, found {len(bundles)}"
assert len({b["ref"] for b in bundles}) == 72, "Duplicate model refs"
# Official source reuses PM and OPM; identity is the unique model ref, not the short code.

for b in bundles:
  match = re.search(r"\(([A-Za-z]+) (\d{2}), (202[56])\)$", b["display_name"])
  assert match, f"Missing dated model label: {b['display_name']}"
  model_date = datetime.strptime(" ".join(match.groups()), "%B %d %Y").date()
  assert date(2025, 1, 1) <= model_date <= date(2026, 11, 19), b["display_name"]
  assert b["runner"] == "tinygrad" and b["is_big"] is False, b["short_name"]
  assert b["minimum_selector_version"] == "21", b["short_name"]
  assert len(b["models"]) == 1, b["short_name"]
  uri = b["models"][0]["artifact"]["download_uri"]
  assert re.fullmatch(r"[0-9a-f]{64}", uri["sha256"]), b["short_name"]
  assert uri["url"].startswith("https://huggingface.co/datasets/sunnypilot/"), b["short_name"]

expected = {
  "SL2": "d3a0378ae601f61307a53d1173c251ee36c56317",
  "SL3": "659898d553eb68c981036811e1b92f6557d4e494",
  "SC": "da491579b8ea8be37c8f14e79beb1d87ead5dbb6",
}
for short_name, ref in expected.items():
  matches = [b for b in bundles if b["short_name"] == short_name]
  assert len(matches) == 1 and matches[0]["ref"] == ref, short_name

fetcher = (models / "fetcher.py").read_text()
assert "merge_model_catalog(response.json(), source)" in fetcher
assert "cached_data = merge_model_catalog(cached_data, source)" in fetcher
assert "from openpilot.sunnypilot.models.forester_catalog import merge_model_catalog" in fetcher

process_config = (ROOT / "openpilot/system/manager/process_config.py").read_text()
manager_line = next(line for line in process_config.splitlines() if 'PythonProcess("models_manager",' in line)
assert "enabled=True" in manager_line
print("PASS: 72 dated small QCOM models including SL2 and SL3, pinned offline metadata, and local manager")
