#!/usr/bin/env python3
"""Extract the pinned 19.9 candidate on a development computer, without activation."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tarfile
import tempfile

EXPECTED_SHA256 = "0bd385321e7d1396bd017073a755714a760a71400430cb44d27ce3ed02bc8912"
MAX_EXPANDED = 8 * 1024**3

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def stage(archive, destination, expected=EXPECTED_SHA256):
    archive = Path(archive).resolve(strict=True)
    destination = Path(destination).absolute()
    if Path("/VERSION").exists() and Path("/data").is_dir():
        raise ValueError("Use a development computer, not the Comma device")
    if destination.exists() or destination.is_symlink():
        raise ValueError("Destination already exists; refusing overwrite")
    if not destination.parent.is_dir():
        raise ValueError("Destination parent must exist")
    if digest(archive) != expected:
        raise ValueError("Archive SHA-256 mismatch")
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        expanded = sum(m.size for m in members if m.isfile())
        if expanded > MAX_EXPANDED:
            raise ValueError("Expanded archive exceeds staging limit")
        if shutil.disk_usage(destination.parent).free < expanded + 64 * 1024**2:
            raise ValueError("Insufficient staging storage")
        names = {m.name.removeprefix("./") for m in members if m.isfile()}
        required = {"FORESTER-BUILD-MANIFEST.json", "launch_env.sh", "prebuilt"}
        if not required.issubset(names):
            raise ValueError("Required candidate files absent")
        with tempfile.TemporaryDirectory(prefix=".forester-stage-", dir=destination.parent) as tmp:
            output = Path(tmp) / "candidate"
            output.mkdir()
            tf.extractall(output, members=members, filter="data")
            env = (output / "launch_env.sh").read_text()
            if 'AGNOS_VERSION="19.9"' not in env:
                raise ValueError("Unexpected AGNOS target")
            if destination.exists() or destination.is_symlink():
                raise ValueError("Destination appeared during staging")
            os.rename(output, destination)
    return destination

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        result = stage(args.archive, args.destination)
    except (OSError, ValueError, tarfile.TarError) as exc:
        parser.exit(1, f"Staging failed: {exc}\n")
    print(f"Verified candidate extracted to {result}; no runtime activated")

if __name__ == "__main__":
    main()
