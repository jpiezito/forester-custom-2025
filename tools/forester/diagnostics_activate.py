#!/usr/bin/env python3
"""Activate a successfully staged Diagnostics UI while parked; no automatic reboot."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path("/data/openpilot")
REL = Path("selfdrive/ui/sunnypilot/qt/offroad/settings/settings.cc")
HDR = REL.with_name("forester_tpms_status.h")
UI = Path("selfdrive/ui/ui")
FILES = (REL, HDR, UI)
BASE = "c712442df3cb4d61931f39f1eec2ba6e2b9dc039"
PREVIOUS = "ef69e156c79ae96ab4d7a6b4e3370a0fae2be4b9"
TARGET = "da041c48589216e1c3a82d48e3d81a2beb110b98"
HEADER_HASH = "cf98213d6ee0f0b3410cce36c853239473f66576"

def git_hash(p):
    data = p.read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def parked():
    if Path("/data/params/d/IsOffroad").read_bytes().strip() != b"1":
        raise RuntimeError("Ignition must be off and vehicle parked.")

def safe_path(root, rel):
    p = root / rel
    if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise RuntimeError("Unsafe path: " + str(p))
    return p

def copy_atomic(src, dst):
    fd, name = tempfile.mkstemp(prefix=".diagnostics-", dir=dst.parent)
    os.close(fd)
    try:
        shutil.copy2(src, name)
        os.replace(name, dst)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def restore(backup):
    parked()
    if not (backup / "backup-complete").is_file():
        raise RuntimeError("Incomplete backup")
    for rel in FILES:
        src, dst = safe_path(backup, rel), safe_path(ROOT, rel)
        if src.is_file():
            copy_atomic(src, dst)
        elif rel == HDR and (backup / "header-was-absent").is_file():
            dst.unlink(missing_ok=True)
        else:
            raise RuntimeError("Missing backup: " + str(src))
    print("ROLLBACK_OK. Reboot while parked.")

def activate(stage):
    parked()
    stage = stage.resolve()
    if stage.parent != Path("/data") or not stage.name.startswith("forester-diagnostics-"):
        raise RuntimeError("Expected a diagnostics staging directory directly under /data.")
    tree = stage / "source"
    if tree.is_symlink():
        raise RuntimeError("Unexpected source symlink")
    if git_hash(safe_path(ROOT, REL)) not in (BASE, PREVIOUS):
        raise RuntimeError("Active source is not the expected baseline.")
    if git_hash(safe_path(tree, REL)) != TARGET or git_hash(safe_path(tree, HDR)) != HEADER_HASH:
        raise RuntimeError("Staged source does not match committed Diagnostics.")
    candidate = safe_path(tree, UI)
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise RuntimeError("Candidate UI missing or not executable.")
    with candidate.open("rb") as f:
        if f.read(4) != b"\x7fELF":
            raise RuntimeError("Candidate is not ELF")
    data = candidate.read_bytes()
    if b"Battery Voltage" not in data or b"CVT Fluid Temperature" not in data:
        raise RuntimeError("Diagnostics strings not present in candidate")
    check = subprocess.run(["ldd", str(candidate)], capture_output=True, text=True)
    if check.returncode or "not found" in check.stdout + check.stderr or str(stage) in check.stdout:
        raise RuntimeError("Candidate library check failed: " + check.stdout + check.stderr)
    backup = Path(tempfile.mkdtemp(prefix="forester-ui-backup-", dir="/data"))
    for rel in FILES:
        src, dst = safe_path(ROOT, rel), safe_path(backup, rel)
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        elif rel == HDR:
            (backup / "header-was-absent").touch()
        else:
            raise RuntimeError("Missing active file: " + str(src))
    (backup / "backup-complete").touch()
    print("BACKUP:", backup, flush=True)
    try:
        parked()
        for rel in FILES:
            copy_atomic(safe_path(tree, rel), safe_path(ROOT, rel))
        os.sync()
    except Exception:
        restore(backup)
        raise
    print("DIAGNOSTICS_ACTIVATION_OK")
    print("Rollback: python3 " + str(Path(__file__).resolve()) + " --rollback " + str(backup))
    print("Reboot manually while parked. Test Settings > Diagnostics before driving.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--stage", type=Path)
    group.add_argument("--rollback", type=Path)
    args = parser.parse_args()
    if args.rollback:
        b = args.rollback.resolve()
        if b.parent != Path("/data") or not b.name.startswith("forester-ui-backup-"):
            raise RuntimeError("Invalid backup path")
        restore(b)
    else:
        activate(args.stage)
