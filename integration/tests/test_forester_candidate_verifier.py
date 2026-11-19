#!/usr/bin/env python3
"""Test the actual TIZI tarball integrity verifier using synthetic binaries."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
source = ROOT / "tools/forester/verify_candidate.py"
spec = importlib.util.spec_from_file_location("forester_archive_verifier", source)
assert spec and spec.loader
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class CandidateVerifierTests(unittest.TestCase):
  def setUp(self):
    self.temp = TemporaryDirectory()
    self.addCleanup(self.temp.cleanup)
    self.tarball = Path(self.temp.name) / "candidate.tar.gz"
    self.original_dm = "integration/2025dm/models/dmonitoring_model.onnx"
    self.sl2 = "forester_models/driving_space_lab_2_july_26_2025_tinygrad.pkl"
    self.sl3 = "forester_models/driving_space_lab_3_august_08_2025_tinygrad.pkl"
    self.native_path = "openpilot/system/camerad/camerad"
    self.synthetic_elf = b"\x7fELF\x02\x01" + (b"\0" * 12) + b"\xb7\x00" + b"fake payload"
    self.models = {self.sl2: b"synthetic SL2 payload", self.sl3: b"synthetic SL3 payload",
                   self.original_dm: b"synthetic 2025 original DM network"}
    self.hashes = {name: hashlib.sha256(data).hexdigest() for name, data in self.models.items()}
    manifest = {
      "type": "forester-tizi-prebuilt-candidate",
      "device": "tizi",
      "agnos_version": "19.9",
      "historical_2025_monitoring_port_active": False,
      "verified_onroad": False,
      "original_2025_dm_model": {
        "path": self.original_dm, "sha256": self.hashes[self.original_dm],
        "size_bytes": 7196502, "compiled_for_tizi": False,
      },
      "required_models": {
        "SL2": {"file_name": Path(self.sl2).name, "sha256": self.hashes[self.sl2]},
        "SL3": {"file_name": Path(self.sl3).name, "sha256": self.hashes[self.sl3]},
      },
    }
    self.files = {
      "prebuilt": b"",
      "launch_env.sh": b'AGNOS_VERSION="19.9"\n',
      "openpilot/selfdrive/monitoring/dmonitoringd.py":
        b"from openpilot.selfdrive.monitoring.policy import DriverMonitoring",
      "FORESTER-PREBUILT-STATUS.txt": b"UNTESTED CANDIDATE",
      "FORESTER-BUILD-MANIFEST.json": json.dumps(manifest).encode(),
      self.native_path: self.synthetic_elf,
      **self.models,
    }
    self.p1 = patch.object(verifier, "REQUIRED", set(self.files))
    self.p2 = patch.object(verifier, "ELF64_AARCH64", {self.native_path})
    self.p3 = patch.object(verifier, "MODEL_SHA256", dict(self.hashes))
    for p in (self.p1, self.p2, self.p3):
      p.start()
      self.addCleanup(p.stop)

  def make_archive(self, *, extra_links=None):
    with tarfile.open(self.tarball, "w:gz") as tar:
      for name, data in self.files.items():
        obj = tarfile.TarInfo(name="./" + name)
        obj.size = len(data)
        tar.addfile(obj, io.BytesIO(data))
      for name, link in (extra_links or []):
        obj = tarfile.TarInfo(name=name)
        obj.type = tarfile.SYMTYPE
        obj.linkname = link
        tar.addfile(obj)

  def test_complete_valid_candidate_passes(self):
    self.make_archive()
    verifier.verify_archive(self.tarball)

  def test_wrong_model_sha_fails(self):
    self.files[self.sl2] = b"tampered compiled model"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
      verifier.verify_archive(self.tarball)

  def test_wrong_original_driver_monitoring_model_sha_fails(self):
    self.files[self.original_dm] = b"not the original 2025 model"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
      verifier.verify_archive(self.tarball)

  def test_unverified_claim_of_compiled_2025_dm_model_fails(self):
    obj = json.loads(self.files["FORESTER-BUILD-MANIFEST.json"])
    obj["original_2025_dm_model"]["compiled_for_tizi"] = True
    self.files["FORESTER-BUILD-MANIFEST.json"] = json.dumps(obj).encode()
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "compilation status mismatch"):
      verifier.verify_archive(self.tarball)

  def test_wrong_cpu_architecture_fails(self):
    self.files[self.native_path] = b"not ARM64"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "AArch64"):
      verifier.verify_archive(self.tarball)

  def test_missing_required_binary_fails(self):
    del self.files[self.native_path]
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "missing"):
      verifier.verify_archive(self.tarball)

  def test_old_dm_cannot_be_activated_accidentally(self):
    self.files["openpilot/selfdrive/monitoring/dmonitoringd.py"] = b"from forester_2025_policy import DriverMonitoring"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "active DM policy"):
      verifier.verify_archive(self.tarball)

  def test_mismatched_agnos_manifest_fails(self):
    obj = json.loads(self.files["FORESTER-BUILD-MANIFEST.json"])
    obj["agnos_version"] = "18.4"
    self.files["FORESTER-BUILD-MANIFEST.json"] = json.dumps(obj).encode()
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "Wrong or unexpectedly activated"):
      verifier.verify_archive(self.tarball)

  def test_unsafe_symlink_fails(self):
    self.make_archive(extra_links=[("./test_unsafe_link", "../../../../etc/shadow")])
    with self.assertRaisesRegex(ValueError, "Unsafe archive link"):
      verifier.verify_archive(self.tarball)


if __name__ == "__main__":
  unittest.main()
