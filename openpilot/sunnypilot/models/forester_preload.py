"""Install SHA-256-verified, bundled Space Lab models into the model cache.

Packaged TIZI prebuilts may include a `forester_models/` directory containing
precompiled QCOM Space Lab 2 and 3 artifacts. Sunnypilot's model selector uses
/data/media/0/models, not the source checkout, so preload them atomically.

Without a bundled model, do nothing; the normal model-manager downloader works.
This module does not activate any model or modify the selected driver model.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import tempfile

from openpilot.sunnypilot.models.forester_catalog import read_pinned_catalog, REQUIRED_MODELS


def _sha256(path: Path) -> str:
  with path.open("rb") as f:
    return hashlib.file_digest(f, "sha256").hexdigest()


def install_bundled_models(*, bundle_root: Path | None = None, model_root: Path | None = None) -> list[str]:
  """Install verified SL2/SL3 artifacts. No network, root, or external runner.

  Raise on invalid bundles/files rather than silently accepting a wrong model.
  A caller may catch OSError and continue into the normal download workflow.
  """
  if bundle_root is None:
    bundle_root = Path(__file__).resolve().parents[3] / "forester_models"
  if model_root is None:
    model_root = Path("/data/media/0/models")  # Comma 3X / TIZI model cache; no platform imports
  if not bundle_root.is_dir():
    return []

  manifest = read_pinned_catalog()
  lookup = {b["short_name"]: b for b in manifest["bundles"]}
  copied: list[str] = []
  for short_name, (_, expected) in REQUIRED_MODELS.items():
    filename = lookup[short_name]["models"][0]["artifact"]["file_name"]
    if not filename or Path(filename).name != filename:
      raise ValueError(f"Invalid Forester model filename for {short_name}")
    source = bundle_root / filename
    if not source.is_file():
      continue  # other model may be installed or downloaded normally
    if _sha256(source) != expected:
      raise ValueError(f"Bundled {short_name} SHA-256 mismatch: {filename}")
    destination = model_root / filename
    model_root.mkdir(parents=True, exist_ok=True)
    if destination.exists() and _sha256(destination) == expected:
      continue

    # Write and verify the temp file before atomic rename. Avoid tearing a
    # currently selected model if the device reboots during preload.
    with tempfile.NamedTemporaryFile(prefix=f".{filename}.", suffix=".tmp",
                                     dir=model_root, delete=False) as tf:
      tmp = Path(tf.name)
      try:
        with source.open("rb") as inf:
          shutil.copyfileobj(inf, tf, length=1024 * 1024)
        tf.flush()
        os.fsync(tf.fileno())
      except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    try:
      if _sha256(tmp) != expected:
        raise ValueError(f"Model copied incorrectly: {filename}")
      os.replace(tmp, destination)
      copied.append(short_name)
    finally:
      tmp.unlink(missing_ok=True)
  return copied
