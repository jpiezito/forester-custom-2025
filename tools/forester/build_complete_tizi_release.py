#!/usr/bin/env python3
"""Build a complete, offline Forester/TIZI test release from known-good staging.

No changes to the working /data/openpilot tree or existing staging backup.
The startup wrapper attempts the new release once, then falls back to staging
on a subsequent boot unless manually accepted.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

DATA = Path("/data")
STAGING = DATA / "openpilot"
CUSTOM = DATA / "forester-release-v2"
BUILDING = DATA / "forester-complete-v3.building"
DEST = DATA / "forester-complete-v3"
BOOT = DATA / "continue.sh"
PENDING = DATA / "forester-v3-pending"
ATTEMPTED = DATA / "forester-v3-attempted"
ACCEPTED = DATA / "forester-v3-accepted"
ASSET_PATHS = (
    "openpilot/selfdrive/assets",
    "openpilot/sunnypilot/selfdrive/assets",
)
DENIED = (
    "openpilot/selfdrive/monitoring/policy.py",
    "openpilot/selfdrive/monitoring/test_monitoring.py",
    "openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl",
)
OFF_PROCS = (
    "manage_athenad", "manage_sunnylinkd", "updated", "uploader",
    "sunnylink_registration_manager", "statsd_sp",
    "backup_manager", "mapd_manager", "joystickd",
)


def run(*command: str, cwd: Path | None = None) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, check=True, cwd=cwd)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def check_assets(root: Path) -> None:
    asset_root = root / ASSET_PATHS[0]
    essential = (
        "fonts/Inter-Regular.ttf",
        "images/button_home.png",
        "icons_mici/wheel.png",
        "../../sunnypilot/selfdrive/assets/icons/clock.png",
    )
    problems = []
    for rel in essential:
        p = (asset_root / rel).resolve()
        if not p.is_file() or p.stat().st_size == 0:
            problems.append(rel + " (missing/empty)")
    # Verify *all* literal gui_app.texture references, not just the previous
    # icons. A nonliteral/dynamic texture path is not covered by this check.
    pattern = re.compile(r"""gui_app[.]texture[(]\s*(['"])(.*?)\1""")
    for py in (root / "openpilot/selfdrive/ui").rglob("*.py"):
        content = py.read_text(errors="replace")
        for match in pattern.finditer(content):
            rel = match.group(2)
            if "{" in rel or "}" in rel:
                continue
            path = (asset_root / rel).resolve()
            if not path.is_file() or path.stat().st_size == 0:
                problems.append(f"{py.relative_to(root)}: {rel}")
    require(not problems, "Unpackaged UI assets:\n" + "\n".join(sorted(set(problems))[:35]))
    for rel in ("images/button_home.png", "icons_mici/wheel.png"):
        p = asset_root / rel
        data = p.read_bytes()[:24]
        require(
            len(data) == 24 and data[:8] == bytes.fromhex("89504e470d0a1a0a")
            and int.from_bytes(data[16:20], "big") > 0
            and int.from_bytes(data[20:24], "big") > 0,
            f"Bad PNG image header/dimensions: {p}",
        )
    print("PASS: UI resources and literal texture references")


def validate(root: Path) -> None:
    require((root / "build.json").is_file(), "No build.json")
    metadata = json.loads((root / "build.json").read_text())
    require(metadata["channel"] == "forester-2025-dm-exclusive", "Wrong branch metadata")
    require(metadata["openpilot"]["git_origin"] == "local/forester-frozen", "Nonlocal Git origin")
    require((root / "prebuilt").exists(), "Missing prebuilt marker")
    require(os.access(root / "launch_chffrplus.sh", os.X_OK), "Launcher not executable")
    for rel in DENIED:
        require(not (root / rel).exists(), f"2026 monitoring file restored: {rel}")
    for rel in ("openpilot/selfdrive/ui/sunnypilot/layouts/sidebar.py",):
        content = (root / rel).read_text()
        require("_chestnut_green_img" not in content, "Chestnut UI dependency returned")
    check_assets(root)
    run("bash", "-n", "launch_chffrplus.sh", cwd=root)
    run(sys.executable, "-m", "py_compile",
        "openpilot/system/manager/process_config.py",
        "openpilot/selfdrive/ui/ui.py",
        "openpilot/selfdrive/modeld/dmonitoringmodeld.py",
        "openpilot/selfdrive/monitoring/dmonitoringd.py", cwd=root)
    run(sys.executable, "tools/forester/verify_2025_only_dm.py",
        "--require-qcom-smoke", cwd=root)
    # No Forester release passes without the mpurnell1 EPS fault regression.
    # This covers the high-angle cut/recovery behavior and quiet handback code.
    run(sys.executable, "tools/forester/test_mpurnell1_steering_gate.py", cwd=root)
    # Guard the original 2025 cabin camera/GPU transfer against regressions.
    run(sys.executable, "tools/forester/test_2025_gpu_runtime.py", cwd=root)
    run(sys.executable, "tools/forester/test_small_model_catalog.py", cwd=root)
    # Validate actual runtime process configuration, not just source-text flags.
    code = (
        "from openpilot.system.manager.process_config import managed_processes as p; "
        f"off={OFF_PROCS!r}; "
        "bad=[name for name in off if name not in p or p[name].enabled]; "
        "assert not bad, f'Privacy/vehicle-control processes enabled: {bad}'; "
        "assert p['ui'].enabled; "
        "assert all(name in p and p[name].enabled for name in ('controlsd', 'dmonitoringmodeld', 'dmonitoringd', 'models_manager')), 'Monitoring, lateral control or model selector disabled'; "
        "print('PASS: private mode, original 2025 monitoring and lateral control enabled')"
    )
    run(sys.executable, "-c", code, cwd=root)
    print("PASS: Complete TIZI build validation")


def build() -> None:
    require(STAGING.is_dir() and CUSTOM.is_dir(), "Staging or custom release missing")
    require((STAGING / "launch_openpilot.sh").is_file(), "Staging isn't a complete install")
    require((CUSTOM / "build.json").is_file(), "Custom metadata missing")
    require(not BUILDING.exists() and not DEST.exists(),
            "A v3 release already exists. Nothing was overwritten.")
    free = shutil.disk_usage(DATA).free
    require(free > 700 * 1024 * 1024,
            "Less than 700 MiB free: refusing to risk an incomplete copy")
    BUILDING.mkdir()
    print("Building from the complete working staging runtime", flush=True)
    run("rsync", "-a", "--exclude=.git", "--exclude=.overlay_init",
        "--exclude=/build.json", f"{STAGING}/", f"{BUILDING}/")
    print("Overlaying all custom Forester code, binaries and configuration", flush=True)
    run("rsync", "-a", "--exclude=.git", "--exclude=.overlay_init",
        "--exclude=/openpilot/selfdrive/assets/***",
        "--exclude=/openpilot/sunnypilot/selfdrive/assets/***",
        f"{CUSTOM}/", f"{BUILDING}/")
    for rel in ASSET_PATHS:
        src = CUSTOM / rel
        if src.is_dir():
            run("rsync", "-a", "--ignore-existing", "--exclude=*chestnut*",
                f"{src}/", f"{BUILDING / rel}/")
        for p in (BUILDING / rel).rglob("*chestnut*"):
            if p.is_file() or p.is_symlink():
                p.unlink()
    # A staging base must not silently reintroduce the 2026 neural network.
    for rel in DENIED:
        (BUILDING / rel).unlink(missing_ok=True)
    for link, target in (
        ("msgq", "msgq_repo/msgq"), ("opendbc", "opendbc_repo/opendbc"),
        ("rednose", "rednose_repo/rednose"), ("teleoprtc", "teleoprtc_repo/teleoprtc"),
        ("tinygrad", "tinygrad_repo/tinygrad"),
    ):
        p = BUILDING / link
        if p.is_symlink():
            p.unlink()
        elif p.exists():
            require(p.is_dir(), f"Unexpected dependency path: {p}")
            # A real directory is fine; never delete it.
            continue
        p.symlink_to(target)
    validate(BUILDING)
    BUILDING.rename(DEST)
    print(f"PASS: Complete, validated offline release at {DEST}")


def arm() -> None:
    # Never overwrite the user's working staging or original recovery backup.
    require(DEST.is_dir() and BOOT.is_file(), "Installable build or startup file missing")
    require((DATA / "continue.sh.staging-backup").is_file(),
            "Original staging launcher backup missing")
    script = """#!/usr/bin/env bash
set -e
if [ -f /data/forester-v3-accepted ]; then
  cd /data/forester-complete-v3
elif [ -f /data/forester-v3-pending ]; then
  mv /data/forester-v3-pending /data/forester-v3-attempted
  sync
  cd /data/forester-complete-v3
else
  cd /data/openpilot
fi
exec ./launch_openpilot.sh
"""
    Path("/data/continue.sh.before-v3").write_bytes(BOOT.read_bytes())
    tmp = DATA / "continue.sh.v3.new"
    tmp.write_text(script)
    tmp.chmod(0o755)
    run("bash", "-n", str(tmp))
    PENDING.write_text("One boot attempt; next boot falls back to staging unless accepted\n")
    ATTEMPTED.unlink(missing_ok=True)
    ACCEPTED.unlink(missing_ok=True)
    os.replace(tmp, BOOT)
    run("sync")
    print("ARMED: first boot = Forester v3; subsequent reboot = staging")
    print("If the screen works, persist using: touch /data/forester-v3-accepted")
    print("If not, a reboot falls back to staging; files remain untouched.")


if __name__ == "__main__":
    try:
        build()
        arm()
        print("READY: reboot once to test the complete v3 release.")
    except Exception as exc:
        print(f"FAILED SAFELY: {exc}", file=sys.stderr)
        print("Boot target was not switched unless all build checks passed.", file=sys.stderr)
        sys.exit(1)
