#!/usr/bin/env python3
"""Audit the independent comma four MICI port without claiming deployment readiness.

No current TIZI native prebuilt, 2025 AGNOS pin, or 2025 Qt renderer may be
silently reused on MICI. This verifier can be run before any future MICI build.
"""
import argparse
import json
from pathlib import Path
import sys

from platform_targets import check_native_identity

REQUIRED_GATES = (
    "native_mici_hardware", "OS_and_runtime_API", "UI_renderer",
    "camera_inference_models", "Panda_firmware_and_safety", "Subaru_stop_and_go",
    "driver_monitoring", "complete_native_prebuilt", "supported_installation",
)


def evaluate(root: Path):
    matrix = json.loads((root / "docs/device-compatibility.json").read_text())
    mici = matrix["targets"]["mici"]
    if mici["hardware_codename"] != "mici" or mici["product"] != "comma four":
        raise ValueError("Invalid comma four MICI target configuration")
    if matrix["targets"]["tizi"]["hardware_codename"] != "tizi":
        raise ValueError("TIZI Comma 3X target must remain independent")
    checks = mici["checks"]
    if set(checks) != set(REQUIRED_GATES):
        raise ValueError("MICI compatibility checklist is incomplete")
    unmet = [name for name in REQUIRED_GATES if checks[name] != "passed"]
    if (not unmet) != bool(mici["installable"]):
        raise ValueError("MICI release readiness flag conflicts with compatibility gates")
    # This branch is still based on the historical TIZI-specific 2025 runtime.
    # Even if someone edits the JSON to claim success, that alone cannot
    # establish a verified MICI port.
    frozen = json.loads((root / "docs/forester-frozen-source.json").read_text())
    if frozen["device_target"] != "tizi" or frozen["agnos_required"] != "13.1":
        raise ValueError("Baseline TIZI source was unexpectedly reclassified as MICI")
    if mici["installable"]:
        raise ValueError("MICI cannot be released from the unported TIZI 2025 baseline")
    return unmet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--probe-native-mici", action="store_true")
    parser.add_argument("--require-installable", action="store_true")
    args = parser.parse_args()
    try:
        unmet = evaluate(args.source)
        print("Comma four MICI target recognized; port NOT yet installable")
        for item in unmet:
            print("PENDING:", item)
        if args.probe_native_mici:
            device = check_native_identity("mici")
            print(f"Native hardware: {device.product}, AGNOS {device.agnos}")
            print("Identity verified; software compatibility remains unverified")
        if args.require_installable and unmet:
            raise ValueError("MICI release blocked until all independent compatibility gates pass")
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print(f"MICI compatibility check failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
