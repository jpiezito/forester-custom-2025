"""Pinned Forester / TIZI Qualcomm driving models, with live catalog extras.

This snapshot preserves Space Lab 2, Space Lab 3 and verified 2026 small
driving models even if Sunnypilot changes its upstream model list. It does
NOT contain model binaries. The existing ModelManager downloads and hashes
the selected compiled tinygrad artifact as before.
"""
from copy import deepcopy
import json
from pathlib import Path

PINNED_MANIFEST = Path(__file__).with_name("forester_pinned_qcom_v25.json")
REQUIRED_MODELS = {
  "SL2": ("d3a0378ae601f61307a53d1173c251ee36c56317",
          "385faef1e43537bb39fc7d880ebd469747841968b280e3cbb1a728edf64e624e"),
  "SL3": ("659898d553eb68c981036811e1b92f6557d4e494",
          "19fb4cb7238bb98c5262c71f62b968cac34b4bc7632c4502d027ecf6511b3711"),
}

def read_pinned_catalog() -> dict:
  """Raise rather than silently dropping a required driving model."""
  with PINNED_MANIFEST.open(encoding="utf-8") as handle:
    data = json.load(handle)
  bundles = data.get("bundles", [])
  for key, (ref, checksum) in REQUIRED_MODELS.items():
    candidates = [b for b in bundles if b.get("short_name") == key]
    if len(candidates) != 1:
      raise ValueError(f"Required Forester driving model {key} absent or duplicated")
    model = candidates[0]
    files = model.get("models", [])
    if (model.get("ref") != ref or model.get("runner") != "tinygrad" or
        model.get("is_big") is not False or model.get("minimum_selector_version") != "21" or
        len(files) != 1 or files[0].get("artifact", {}).get("download_uri", {}).get("sha256") != checksum):
      raise ValueError(f"Required Forester driving model {key} has been modified")
  return data


def merge_model_catalog(remote_data: dict | None, source: str) -> dict:
  """Immutable 72 dated 2025-2026 pins plus any new official models; unaffected Chestnut list.

  Local pins are authoritative if an upstream entry reuses a model ref or
  short name. A network-less Comma 3X can still *list* the pinned models;
  obtaining uncached binaries continues to require a download.
  """
  if source != "qcom":
    return remote_data if isinstance(remote_data, dict) else {}

  pins = read_pinned_catalog()
  remote = remote_data if isinstance(remote_data, dict) else {}
  pinned_entries = deepcopy(pins["bundles"])
  seen_refs = {b["ref"] for b in pinned_entries}
  seen_names = {b["short_name"] for b in pinned_entries}
  max_index = max(b["index"] for b in pinned_entries)
  for item in remote.get("bundles", []):
    if not isinstance(item, dict):
      continue
    if (item.get("ref") in seen_refs or
        item.get("short_name") in seen_names or
        item.get("is_big") is True):
      continue
    item = deepcopy(item)
    max_index += 1
    item["index"] = max_index
    pinned_entries.append(item)
    seen_refs.add(item["ref"])
    seen_names.add(item["short_name"])
  return {"tinygrad_ref": pins["tinygrad_ref"], "bundles": pinned_entries}
