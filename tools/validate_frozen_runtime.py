#!/usr/bin/env python3
"""Offline static verification of frozen Forester runtime invariants."""
import argparse
import json
from pathlib import Path
import sys

def check(root: Path):
    errors = []
    manifest = root / "docs/forester-frozen-source.json"
    if not manifest.is_file():
        errors.append("Missing frozen source manifest")
    else:
        m = json.loads(manifest.read_text())
        if m.get("automatic_application_updater") is not False:
            errors.append("Source manifest must disable automatic updater")
        if m.get("installable_prebuilt") is not False:
            errors.append("Candidate must not claim installation readiness")
    launch_env = (root / "launch_env.sh").read_text()
    if m.get("agnos_required") != "13.1" or 'AGNOS_VERSION="13.1"' not in launch_env:
        errors.append("Frozen AGNOS requirement must match source-pinned 13.1")
    if m.get("device_agnos_verified") is not False:
        errors.append("Do not declare device compatibility before hardware validation")
    if m.get("device_target") != "tizi":
        errors.append("Frozen release must target Comma 3X TIZI, not TICI")
    if m.get("device_model_verified") is not False:
        errors.append("TIZI device model is not yet independently validated on the user's device")
    config = (root / "system/manager/process_config.py").read_text()
    for item in (
        'PythonProcess("updated", "system.updated.updated", only_offroad, enabled=False)',
        'PythonProcess("dmonitoringd",',
        'PythonProcess("dmonitoringmodeld",',
        'PythonProcess("pandad",',
        'PythonProcess("controlsd",'
    ):
        if item not in config:
            errors.append(f"Missing runtime process: {item}")
    launch = (root / "launch_chffrplus.sh").read_text()
    if 'if [ "$(< /VERSION)" != "$AGNOS_VERSION" ]; then' not in launch:
        errors.append("Missing AGNOS compatibility guard")
    if 'Automatic OS flashing is disabled' not in launch:
        errors.append("Missing explicit no-flash error path")
    if 'system/hardware/tici/updater $AGNOS_PY $MANIFEST' in launch:
        errors.append("Automatic AGNOS flashing still configured")
    if '[ ! -f "${DIR}/forester-frozen.lock" ]' not in launch:
        errors.append("Staged automatic update not gated by frozen marker")
    if not (root / "forester-frozen.lock").is_file():
        errors.append("Frozen marker missing")
    if (root / ".gitmodules").exists() or (root / ".lfsconfig").exists():
        errors.append("An external Git submodule or LFS URL remains")
    for path in ("panda", "opendbc_repo", "msgq_repo", "rednose_repo",
                 "teleoprtc_repo", "tinygrad_repo", "sunnypilot/neural_network_data"):
        if not (root / path).is_dir():
            errors.append(f"Owned module missing: {path}")
    if errors:
        raise ValueError("\n".join(errors))
    print("PASS: owned source, frozen updater, AGNOS mismatch block, driver-monitoring processes")
    print("This is not device-level validation.")


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("source", nargs="?", type=Path, default=Path("."))
        args = parser.parse_args()
        check(args.source.resolve())
    except (ValueError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
