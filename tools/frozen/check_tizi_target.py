#!/usr/bin/env python3
"""Fail-closed Comma 3X (TIZI) and AGNOS 13.1 native build preflight.

The historical 2025 Sunnypilot hardware code reads the device-tree model
from /sys/firmware/devicetree/base/model and parses "comma tizi" as tizi.
A /TICI marker alone covers the entire hardware family and is insufficient
to prove that this is a comma 3X.
"""
import platform
from pathlib import Path
import sys

MODEL_FILE = Path("/sys/firmware/devicetree/base/model")
OS_VERSION_FILE = Path("/VERSION")
FAMILY_MARKERS = (Path("/TICI"), Path("/AGNOS"))
REQUIRED_DEVICE = "tizi"
REQUIRED_OS_VERSION = "13.1"


def parse_device_type(model: str) -> str:
    value = model.strip("\x00 \n\r\t")
    return value.split("comma ")[-1].lower() if "comma " in value else ""


def verify_tizi() -> str:
    if platform.machine() != "aarch64":
        raise RuntimeError("Requires aarch64 TIZI hardware, not a hosted Linux build")
    for marker in FAMILY_MARKERS:
        if not marker.is_file():
            raise RuntimeError(f"Missing AGNOS/TICI hardware family marker {marker}")
    if not MODEL_FILE.is_file():
        raise RuntimeError("Device-tree model is not available")
    device = parse_device_type(MODEL_FILE.read_bytes().decode("utf-8", "replace"))
    if device != REQUIRED_DEVICE:
        raise RuntimeError(f"Wrong comma device type: {device!r}; expected 'tizi' (comma 3X)")
    if not OS_VERSION_FILE.is_file():
        raise RuntimeError("Cannot verify AGNOS version")
    version = OS_VERSION_FILE.read_text().strip()
    if version != REQUIRED_OS_VERSION:
        raise RuntimeError(
            f"AGNOS {version!r} incompatible with frozen 2025; expected {REQUIRED_OS_VERSION}"
        )
    return device


def main():
    try:
        print(f"PASS: verified native Comma 3X ({verify_tizi().upper()}) on AGNOS {REQUIRED_OS_VERSION}")
    except (OSError, RuntimeError) as exc:
        print(f"REFUSE TIZI build: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
