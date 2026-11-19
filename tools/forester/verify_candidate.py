#!/usr/bin/env python3
"""Inspect a TIZI/AGNOS19.9 prebuilt candidate without extracting/installing it.

Checks the bundled model checksums, required Qualcomm ELF architecture, stock
active DM safety wiring and minimum release assets. It intentionally does
NOT infer onroad safety or compatibility from a packaging-only validation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import tarfile

MODEL_SHA256 = {
  # Source-only network: verified 2025 ONNX, not yet compiled for TIZI/AGNOS19.
  "integration/2025dm/models/dmonitoring_model.onnx":
      "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb",
  "forester_models/driving_space_lab_2_july_26_2025_tinygrad.pkl":
      "385faef1e43537bb39fc7d880ebd469747841968b280e3cbb1a728edf64e624e",
  "forester_models/driving_space_lab_3_august_08_2025_tinygrad.pkl":
      "19fb4cb7238bb98c5262c71f62b968cac34b4bc7632c4502d027ecf6511b3711",
}
ELF64_AARCH64 = {
  "openpilot/system/camerad/camerad",
  "openpilot/selfdrive/pandad/pandad",
  "msgq_repo/msgq/ipc_pyx.so",
  "openpilot/common/libparams_c.so",
}
REQUIRED = set(MODEL_SHA256) | ELF64_AARCH64 | {
  "prebuilt", "launch_env.sh", "FORESTER-PREBUILT-STATUS.txt", "FORESTER-BUILD-MANIFEST.json",
  "openpilot/selfdrive/monitoring/dmonitoringd.py",
  "openpilot/sunnypilot/models/forester_pinned_qcom_v25.json",
  "openpilot/sunnypilot/models/forester_preload.py",
  "tools/forester/install_space_lab_models.py",
  "openpilot/selfdrive/modeld/models/driving_tinygrad.pkl",
  "openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl",
  "panda/board/obj/panda_h7/main.bin",
}


def _verify_elf(header: bytes, filename: str) -> None:
  # ELF64 little-endian machine 183 (AArch64), not an x86 Linux binary.
  if (len(header) < 20 or header[:4] != b"\x7fELF" or
      header[4] != 2 or header[5] != 1 or
      int.from_bytes(header[18:20], "little") != 183):
    raise ValueError(f"Not a 64-bit AArch64 ELF: {filename}")


def verify_archive(archive_path: Path) -> None:
  seen = set()
  with tarfile.open(archive_path, mode="r|gz") as tar:
    for member in tar:
      path = member.name.removeprefix("./")
      if not path or path == ".":
        continue
      parts = Path(path).parts
      if path.startswith("/") or ".." in parts:
        raise ValueError(f"Unsafe archive path: {path}")
      if member.issym() or member.islnk():
        # Preserve legitimate release symlinks, but reject links escaping the
        # archive's root and links replacing any required native asset.
        if path in REQUIRED:
          raise ValueError(f"Required binary cannot be a symlink: {path}")
        target = member.linkname
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target)) if member.issym() else posixpath.normpath(target)
        if target.startswith("/") or resolved == ".." or resolved.startswith("../"):
          raise ValueError(f"Unsafe archive link: {path} -> {target}")
        continue

      if not member.isfile() or path not in REQUIRED:
        continue

      seen.add(path)
      stream = tar.extractfile(member)
      if stream is None:
        raise ValueError(f"Unable to read archive member: {path}")

      if path in ELF64_AARCH64:
        _verify_elf(stream.read(20), path)
      elif path in MODEL_SHA256:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != MODEL_SHA256[path]:
          raise ValueError(f"Bundled model SHA-256 mismatch: {path}")
      elif path == "prebuilt":
        if member.size != 0:
          raise ValueError("Unexpected nonempty prebuilt marker")
      elif path == "launch_env.sh":
        if b'AGNOS_VERSION="19.9"' not in stream.read(15000):
          raise ValueError("Candidate does not target AGNOS 19.9")
      elif path == "openpilot/selfdrive/monitoring/dmonitoringd.py":
        if b"from openpilot.selfdrive.monitoring.policy import DriverMonitoring" not in stream.read(20000):
          raise ValueError("Unexpected active DM policy: 2025 policy not yet cleared for deployment")
      elif path == "FORESTER-BUILD-MANIFEST.json":
        manifest = json.loads(stream.read(100000))
        if (manifest.get("type") != "forester-tizi-prebuilt-candidate" or
            manifest.get("device") != "tizi" or
            manifest.get("agnos_version") != "19.9" or
            manifest.get("historical_2025_monitoring_port_active") is not False or
            manifest.get("verified_onroad") is not False):
          raise ValueError("Wrong or unexpectedly activated Forester prebuilt manifest")
        historical = manifest.get("original_2025_dm_model", {})
        if (historical.get("path") != "integration/2025dm/models/dmonitoring_model.onnx" or
            historical.get("sha256") != MODEL_SHA256["integration/2025dm/models/dmonitoring_model.onnx"] or
            historical.get("size_bytes") != 7196502 or
            historical.get("compiled_for_tizi") is not False):
          raise ValueError("Original 2025 monitoring model provenance/compilation status mismatch")
        for name, path_model in (("SL2", "forester_models/driving_space_lab_2_july_26_2025_tinygrad.pkl"),
                                 ("SL3", "forester_models/driving_space_lab_3_august_08_2025_tinygrad.pkl")):
          item = manifest.get("required_models", {}).get(name, {})
          if item.get("sha256") != MODEL_SHA256[path_model] or item.get("file_name") != Path(path_model).name:
            raise ValueError(f"Inconsistent required Space Lab model manifest entry: {name}")
      elif path == "FORESTER-PREBUILT-STATUS.txt":
        if b"CANDIDATE" not in stream.read(20000):
          raise ValueError("Candidate status marker absent")

      print(f"VERIFIED: {path}")

  missing = REQUIRED - seen
  if missing:
    raise ValueError("Incomplete prebuilt: missing " + ", ".join(sorted(missing)))
  print(f"PASS: {len(REQUIRED)} required files validated, including both Space Lab models.")


def main():
  parser = argparse.ArgumentParser()
  parser.add_argument("--archive", type=Path, required=True)
  args = parser.parse_args()
  verify_archive(args.archive)


if __name__ == "__main__":
  main()
