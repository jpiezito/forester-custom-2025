import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from stage_candidate import stage

class StagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root / "candidate.tar.gz"
        self.out = self.root / "out"

    def archive_with(self, extra=None, version="19.9"):
        files = {"FORESTER-BUILD-MANIFEST.json": b"{}", "prebuilt": b"",
                 "launch_env.sh": f'export AGNOS_VERSION="{version}"\n'.encode()}
        files.update(extra or {})
        with tarfile.open(self.archive, "w:gz") as tf:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_extract(self):
        self.assertEqual(stage(self.archive, self.out, self.archive_with()), self.out)
        self.assertTrue((self.out / "FORESTER-BUILD-MANIFEST.json").is_file())

    def test_digest_rejection(self):
        self.archive_with()
        with self.assertRaises(ValueError):
            stage(self.archive, self.out, "0"*64)
        self.assertFalse(self.out.exists())

    def test_no_overwrite(self):
        self.out.mkdir()
        keep = self.out / "keep"
        keep.write_text("original")
        with self.assertRaises(ValueError):
            stage(self.archive, self.out, self.archive_with())
        self.assertEqual(keep.read_text(), "original")

    def test_wrong_version(self):
        with self.assertRaises(ValueError):
            stage(self.archive, self.out, self.archive_with(version="13.1"))
        self.assertFalse(self.out.exists())

    def test_path_traversal(self):
        sha = self.archive_with({"../../escape": b"bad"})
        with self.assertRaises(tarfile.FilterError):
            stage(self.archive, self.out, sha)
        self.assertFalse(self.out.exists())
        self.assertFalse((self.root / "escape").exists())

if __name__ == "__main__":
    unittest.main()
