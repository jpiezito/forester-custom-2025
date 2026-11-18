#!/usr/bin/env python3
"""Strict hardware codename detection for a future Comma four (MICI) port.

The original 2025 Sunnypilot implementation reads the device-tree model.
The current Comma four hardware codename is MICI, not MIZI. Hardware identity
is necessary but does NOT establish software, OS, driver or model compatibility.
"""
from dataclasses import dataclass
import platform
from pathlib import Path

PRODUCTS = {
    "tici": "comma three",
    "tizi": "comma 3X",
    "mici": "comma four",
}
MODEL_PATH = Path("/sys/firmware/devicetree/base/model")
AGN0S_PATH = Path("/VERSION")
FAMILY_MARKERS = (Path("/TICI"), Path("/AGNOS"))


def parse_model(text: str) -> str:
    model = text.rstrip("\x00 \n\r\t").lower()
    if not model.startswith("comma "):
        return ""
    codename = model[len("comma "):]
    return codename if codename in PRODUCTS else ""


@dataclass(frozen=True)
class Identity:
    codename: str
    product: str
    agnos: str
    architecture: str


def check_native_identity(expected_codename: str, *,
                          model_path: Path = MODEL_PATH,
                          version_path: Path = AGN0S_PATH,
                          marker_paths=FAMILY_MARKERS,
                          machine: str | None = None) -> Identity:
    if expected_codename not in PRODUCTS:
        raise ValueError("Unknown hardware target: " + expected_codename)
    arch = machine if machine is not None else platform.machine()
    if arch != "aarch64":
        raise RuntimeError("Expected native aarch64 comma hardware, not hosted Linux")
    if any(not marker.is_file() for marker in marker_paths):
        raise RuntimeError("Missing AGNOS comma hardware markers")
    try:
        model = model_path.read_bytes().decode("utf-8", "replace")
        version = version_path.read_text().strip()
    except FileNotFoundError as exc:
        raise RuntimeError("Missing native device-tree or AGNOS version") from exc
    codename = parse_model(model)
    if codename != expected_codename:
        raise RuntimeError(
            f"Wrong hardware: {codename or model.strip()!r}; expected "
            f"{expected_codename} ({PRODUCTS[expected_codename]})"
        )
    if not version:
        raise RuntimeError("AGNOS version cannot be read")
    return Identity(codename, PRODUCTS[codename], version, arch)
