#!/usr/bin/env python3
"""Correct one stale dependency classification in upstream Sunnypilot 2025 uv.lock.

The historical lock incorrectly places dearpygui (a desktop GUI tool)
among mandatory driving dependencies even though pyproject.toml makes it
optional in the 'tools' extra. Preserve all package versions and hashes.
"""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "uv.lock"
PYPROJECT = ROOT / "pyproject.toml"
BASE_SHA = "b871cc8da48009bd44e594195852f1e88ea0730e"
OLD_DEP = '    { name = "dearpygui" },\n'
NEW_EXTRA = 'tools = [\n    { name = "dearpygui" },\n'
OLD_EXTRA = 'tools = [\n    { name = "metadrive-simulator",'
OLD_META = '    { name = "dearpygui", specifier = ">=2.1.0" },'
NEW_META = '    { name = "dearpygui", marker = "extra == \'tools\'", specifier = ">=2.1.0" },'


def blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def main():
    project = PYPROJECT.read_text()
    if '"dearpygui>=2.1.0"' not in project or "[project.optional-dependencies]" not in project:
        raise ValueError("pyproject.toml no longer matches expected 2025 optional-tools declaration")
    raw = LOCK.read_bytes()
    content = raw.decode()
    if NEW_META in content and NEW_EXTRA in content:
        print("PASS: frozen lock metadata already corrected")
        return
    if blob_sha(raw) != BASE_SHA:
        raise ValueError("Refusing to change an unknown or partially modified uv.lock")
    if content.count(OLD_DEP) != 1 or content.count(OLD_EXTRA) != 1 or content.count(OLD_META) != 1:
        raise ValueError("Unexpected 2025 lock structure; review before modifying")
    content = content.replace(OLD_DEP, "", 1)
    content = content.replace(OLD_EXTRA, NEW_EXTRA + '    { name = "metadrive-simulator",', 1)
    content = content.replace(OLD_META, NEW_META, 1)
    LOCK.write_text(content)
    print("PASS: legacy dearpygui moved to optional tools; no versions/hashes changed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
