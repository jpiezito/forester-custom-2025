#!/usr/bin/env python3
"""Inspect a staged frozen Comma 3X / TIZI prebuilt before distributing it.

This validates packaging integrity only. It does NOT certify steering safety
or compatibility with any individual vehicle or Comma device.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

NATIVE_AARCH64 = 183
NATIVE_BINARIES = (
    "selfdrive/ui/ui",
    "system/camerad/camerad",
    "system/loggerd/loggerd",
)
PANDA_H7_FIRMWARE = (
    "panda/board/obj/panda_h7.bin.signed",
    "panda/board/obj/bootstub.panda_h7.bin",
)
REQUIRED = (
    "prebuilt",
    "forester-frozen.lock",
    "launch_chffrplus.sh",
    "launch_env.sh",
    "system/manager/process_config.py",
    "docs/forester-frozen-source.json",
)
FORBIDDEN_TREE_PARTS = (
    ".git", ".gitmodules", ".lfsconfig", ".venv", ".github",
    "__pycache__", ".sconsign.dblite",
)
FORBIDDEN_DIRS = (
    "panda/certs", "panda/crypto", "release", "tools/frozen/_scratch",
)
FORBIDDEN_SUFFIXES = (".o", ".os", ".pyc")


def is_aarch64_elf(file: Path) -> bool:
    with file.open("rb") as stream:
        header = stream.read(20)
    return (
        len(header) == 20
        and header[:4] == b"\x7fELF"
        and header[5] == 1  # little-endian
        and struct.unpack_from("<H", header, 18)[0] == NATIVE_AARCH64
    )


def audit(stage: Path) -> None:
    problems = []
    stage = stage.resolve()
    if not stage.is_dir():
        raise ValueError(f"Missing package stage directory: {stage}")

    for relative in REQUIRED + NATIVE_BINARIES + PANDA_H7_FIRMWARE:
        file = stage / relative
        if not file.is_file():
            problems.append(f"Required release file is missing: {relative}")
        elif relative != "prebuilt" and file.stat().st_size == 0:
            problems.append(f"Required release file is empty: {relative}")

    for relative in NATIVE_BINARIES:
        file = stage / relative
        if file.is_file() and not is_aarch64_elf(file):
            problems.append(f"Executable is not a native AArch64 ELF: {relative}")

    metadata_path = stage / "docs/forester-frozen-source.json"
    if metadata_path.is_file():
        try:
            manifest = json.loads(metadata_path.read_text())
            if manifest.get("device_target") != "tizi":
                problems.append("Release must explicitly target comma 3X / tizi")
            if manifest.get("agnos_required") != "13.1":
                problems.append("Historical TIZI release must require AGNOS 13.1")
            if manifest.get("automatic_application_updater") is not False:
                problems.append("Frozen release must not enable automatic updates")
        except (json.JSONDecodeError, UnicodeError):
            problems.append("Invalid frozen release metadata")

    for directory in FORBIDDEN_DIRS:
        if (stage / directory).exists():
            problems.append(f"Development or signing directory leaked into archive: {directory}")

    for path in stage.rglob("*"):
        relative = path.relative_to(stage)
        if any(part in FORBIDDEN_TREE_PARTS for part in relative.parts):
            problems.append(f"Forbidden source/build metadata: {relative}")
        elif path.is_file() and path.suffix in FORBIDDEN_SUFFIXES:
            problems.append(f"Build intermediate leaked into archive: {relative}")
        if path.is_symlink():
            problems.append(f"Unresolved symlink inside installable release: {relative}")
        if path.is_file() and path.suffix in (".onnx", ".thneed", ".bin"):
            with path.open("rb") as stream:
                if stream.read(48).startswith(b"version https://git-lfs.github.com/spec/v1"):
                    problems.append(f"Unhydrated Git LFS model/binary: {relative}")

    if problems:
        raise ValueError("\n".join(problems[:35]) + (
            f"\n... {len(problems)-35} additional errors" if len(problems) > 35 else ""
        ))
    print("PASS: frozen TIZI package staging integrity")
    print("PASS: native AArch64 camera, UI and logger binaries; Panda H7 firmware; no signing keys")
    print("NOTE: device behavior, Subaru fingerprint and Panda/steering safety still need hardware validation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    args = parser.parse_args()
    try:
        audit(args.stage)
    except (OSError, ValueError) as error:
        print(f"REFUSE PACKAGE: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
