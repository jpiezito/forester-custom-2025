import contextlib
import io
import unittest
from unittest.mock import patch
from pathlib import Path
import offline_install

class OfflineInstallTests(unittest.TestCase):
    def test_full_verified_staging(self):
        with patch("sys.argv", ["offline_install.py", "out", "--archive", "archive.tar.gz"]), \
             patch.object(offline_install, "digest", return_value=offline_install.EXPECTED_SHA256), \
             patch.object(offline_install, "verify_archive") as verify, \
             patch.object(offline_install, "stage", return_value=Path("out")) as stage, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(offline_install.main(), 0)
            verify.assert_called_once_with(Path("archive.tar.gz"))
            stage.assert_called_once_with(Path("archive.tar.gz"), Path("out"))

    def test_bad_hash_never_extracts(self):
        with patch("sys.argv", ["offline_install.py", "out", "--archive", "archive.tar.gz"]), \
             patch.object(offline_install, "digest", return_value="bad"), \
             patch.object(offline_install, "verify_archive") as verify, \
             patch.object(offline_install, "stage") as stage, \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(offline_install.main(), 1)
            verify.assert_not_called()
            stage.assert_not_called()

    def test_invalid_archive_never_extracts(self):
        with patch("sys.argv", ["offline_install.py", "out", "--archive", "archive.tar.gz"]), \
             patch.object(offline_install, "digest", return_value=offline_install.EXPECTED_SHA256), \
             patch.object(offline_install, "verify_archive", side_effect=ValueError("bad manifest")), \
             patch.object(offline_install, "stage") as stage, \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(offline_install.main(), 1)
            stage.assert_not_called()
