#!/usr/bin/env python3
"""Prepare an experimental Sunnypilot 2025 source checkout with mpurnell1 Subaru overlays.

Default is read-only. --apply writes *source files* into a local clean 2025 checkout.
This does not build firmware, install to a comma device, or validate vehicle safety.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "integration" / "sources.json"
DONOR = ROOT / "integration" / "donor"
LEGACY_OVERLAY = ROOT / "integration" / "legacy-overlay"


def git_blob_sha(blob: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest()


def checked_head(directory: Path) -> str:
    return subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()


def checked_clean(directory: Path) -> None:
    dirty = subprocess.check_output(["git", "-C", str(directory), "status", "--porcelain"], text=True).strip()
    if dirty:
        raise ValueError(f"Refusing to modify dirty checkout: {directory}")


def plan(target: Path, manifest: dict) -> list[tuple[Path, Path]]:
    # The donor is the complete snapshot of selected Subaru changes. Other 2025
    # OpenDBC source and the 2025 driver monitoring are deliberately preserved.
    entries = []
    for relative, expected in manifest["snapshot_files"].items():
        source = DONOR / relative
        if not source.is_file():
            raise ValueError(f"Missing donor source: {source}")
        if git_blob_sha(source.read_bytes()) != expected:
            raise ValueError(f"Donor source differs from pinned manifest: {relative}")
        entries.append((source, target / "opendbc_repo" / relative))

    # Small application-level port of mpurnell1's EPS/lane-change handback fix.
    for source in LEGACY_OVERLAY.rglob("*"):
        if source.is_file():
            entries.append((source, target / source.relative_to(LEGACY_OVERLAY)))
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Clean Git checkout of Sunnypilot v2025.002.000 with initialized submodules")
    parser.add_argument("--apply", action="store_true", help="Copy pinned donor sources to checkout; default only prints plan")
    args = parser.parse_args()

    target = args.checkout.resolve()
    manifest = json.loads(MANIFEST.read_text())
    base = manifest["legacy_base"]
    if not (target / "selfdrive" / "controls" / "lib" / "desire_helper.py").is_file():
        raise ValueError("This is not a populated legacy Sunnypilot checkout")
    if not (target / "opendbc_repo" / "opendbc" / "car" / "subaru" / "carstate.py").is_file():
        raise ValueError("opendbc_repo is missing. Initialize the pinned 2025 git submodule first.")

    if checked_head(target) != base["commit"]:
        raise ValueError("Sunnypilot commit mismatch: expected v2025.002.000")
    if checked_head(target / "opendbc_repo") != base["opendbc_commit"]:
        raise ValueError("OpenDBC submodule commit mismatch: expected pinned 2025 revision")
    if args.apply:
        checked_clean(target)
        checked_clean(target / "opendbc_repo")

    entries = plan(target, manifest)
    helper = target / "selfdrive" / "controls" / "lib" / "desire_helper.py"
    old_helper_blob = "16908fa3e3df0d8c5096e2e4ef65ab43dd6712fa"
    if git_blob_sha(helper.read_bytes()) != old_helper_blob:
        raise ValueError("Legacy desire_helper.py no longer matches 2025 baseline")

    for source, destination in entries:
        print(f'{"COPY" if args.apply else "PLAN"} {source.relative_to(ROOT)} -> {destination.relative_to(target)}')
        if args.apply:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    print(f"Prepared {len(entries)} overlay files; apply={args.apply}. NOT a verified vehicle build.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
