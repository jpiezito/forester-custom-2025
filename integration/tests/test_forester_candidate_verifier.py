#!/usr/bin/env python3
"""Exercise the actual prebuilt streaming verifier on synthetic tarballs."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "tools/forester/verify_candidate.py"
spec = importlib.util.spec_from_file_location("forester_archive_verifier", path)
assert spec and spec.loader
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class CandidateVerifierTests(unittest.TestCase):
  def setUp(self):
    self.temp = TemporaryDirectory()
    self.addCleanup(self.temp.cleanup)
    self.tarball = Path(self.temp.name) / "candidate.tar.gz"
    self.model_path = "forester_models/test_sl2.pkl"
    self.native_path = "openpilot/system/camerad/camerad"
    self.synthetic_elf = b"\x7fELF\x02\x01" + (b"\0" * 12) + b"\xb7\x00" + b"fake payload"
    self.model = b"synthetic model bytes for SHA256 test"
    self.files = {
      "prebuilt": b"",
      "launch_env.sh": b'AGNOS_VERSION="19.9"\n',
      "openpilot/selfdrive/monitoring/dmonitoringd.py":
        b"from openpilot.selfdrive.monitoring.policy import DriverMonitoring",
      "FORESTER-PREBUILT-STATUS.txt": b"UNTESTED CANDIDATE",
      self.model_path: self.model,
      self.native_path: self.synthetic_elf,
    }
    self.p1 = patch.object(verifier, "REQUIRED", set(self.files))
    self.p2 = patch.object(verifier, "ELF64_AARCH64", {self.native_path})
    self.p3 = patch.object(verifier, "MODEL_SHA256", {self.model_path: hashlib.sha256(self.model).hexdigest()})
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
    self.files[self.model_path] = b"tampered compiled model"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
      verifier.verify_archive(self.tarball)

  def test_wrong_cpu_architecture_fails(self):
    self.files[self.native_path] = b"not ARM64"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "AArch64"):
      verifier.verify_archive(self.tarball)

  def test_missing_required_binary_fails(self):
    del self.files[self.native_path]
    self.make_archive()
    with patch.object(verifier, "REQUIRED", set(self.files) | {self.native_path}):
      with self.assertRaisesRegex(ValueError, "missing"):
        verifier.verify_archive(self.tarball)

  def test_old_dm_cannot_be_activated_accidentally(self):
    self.files["openpilot/selfdrive/monitoring/dmonitoringd.py"] = b"from forester_2025_policy import DriverMonitoring"
    self.make_archive()
    with self.assertRaisesRegex(ValueError, "active DM policy"):
      verifier.verify_archive(self.tarball)

  def test_unsafe_symlink_fails(self):
    self.make_archive(extra_links=[("./test_unsafe_link", "../../../../etc/shadow")])
    with self.assertRaisesRegex(ValueError, "Unsafe archive link"):
      verifier.verify_archive(self.tarball)


if __name__ == "__main__":
  unittest.main()
