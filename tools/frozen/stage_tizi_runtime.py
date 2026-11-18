#!/usr/bin/env python3
"""Copy only frozen runtime files into a TIZI release staging directory.

Unlike rsync --files-from, which can include explicitly listed sensitive
paths despite --exclude flags, paths are filtered BEFORE any copying.
The source checkout is not modified.
"""
import argparse
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys

H7_RUNTIME_FIRMWARE = frozenset({
    "panda/board/obj/panda_h7.bin.signed",
    "panda/board/obj/bootstub.panda_h7.bin",
})
KEEP_DOCS = frozenset({"docs/forester-frozen-source.json"})
NEVER_COPY_COMPONENTS = frozenset({
    ".git", ".github", ".venv", ".run", ".idea",
    "__pycache__", ".pytest_cache", ".sconsign.dblite",
})
BUILD_SUFFIXES = frozenset({".o", ".os", ".a", ".pyc"})
SKIP_ROOTS = frozenset({"release", "tests", "_hosted_arm64_report"})
SKIP_SUBTREES = ("panda/certs/", "panda/crypto/", "panda/board/obj/")


def retain_file(name: str) -> bool:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError(f"Unsafe source-relative path: {name}")
    if any(part in NEVER_COPY_COMPONENTS for part in p.parts):
        return False
    if p.parts[0] in SKIP_ROOTS:
        return False
    if p.parts[0] == "docs" and name not in KEEP_DOCS:
        return False
    if any(name.startswith(prefix) for prefix in SKIP_SUBTREES):
        return name in H7_RUNTIME_FIRMWARE
    if p.suffix in BUILD_SUFFIXES:
        return False
    if any(part in ("x86_64", "Darwin") for part in p.parts):
        return False
    return True


def stage_tree(source: Path, destination: Path, names: list[str]) -> tuple[int, int]:
    source = source.resolve()
    destination = destination.resolve()
    if destination == source or source in destination.parents:
        raise ValueError("Staging must be OUTSIDE the source checkout to prevent recursive packaging")
    destination.mkdir(parents=True, exist_ok=True)
    copied = total_bytes = 0
    for name in sorted(set(names)):
        if not retain_file(name):
            continue
        src = source / name
        resolved = src.resolve(strict=True)
        if source not in resolved.parents:
            raise ValueError(f"External file/symlink would make release non-self-contained: {name}")
        if not resolved.is_file():
            continue
        dst = destination / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(resolved, dst)
        copied += 1
        total_bytes += dst.stat().st_size
    return copied, total_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    files = subprocess.check_output(
        [sys.executable, str(root / "release/release_files.py")],
        cwd=root, text=True,
    ).splitlines()
    count, size = stage_tree(root, args.stage, files)
    print(f"Staged {count} runtime files ({size:,} bytes), excluding Panda signing material.")
    print("Panda H7 signed firmware is required by the release audit.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"REFUSE RELEASE STAGING: {error}", file=sys.stderr)
        sys.exit(1)
