#!/usr/bin/env python3
"""Integrate pinned Subaru sources into an independent Sunnypilot 2025 checkout.

Dry-run by default. --apply changes only the supplied checkout, never the user device.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from prepare_2025_subaru_tree import ROOT, MANIFEST, plan, git_blob_sha

UPSTREAM_SHA = "4962753e47d58f6c86fc284710b6a444ae45788f"
BASE_SHA = {
    "uv.lock": "b871cc8da48009bd44e594195852f1e88ea0730e",
    "pyproject.toml": "2d4505c744c6d9ee28e1ed53303a04b69c6c5287",
    "selfdrive/controls/lib/desire_helper.py": "16908fa3e3df0d8c5096e2e4ef65ab43dd6712fa",
    "system/manager/process_config.py": "6e52635a64b99dca62b94b5cd2b0355bb39ecceb",
}
MODULES = ("panda", "opendbc_repo", "msgq_repo", "rednose_repo", "teleoprtc_repo", "tinygrad_repo", "sunnypilot/neural_network_data")
UPDATER = '  PythonProcess("updated", "system.updated.updated", only_offroad, enabled=not PC),'
FROZEN = ('  # FORESTER_FROZEN: automatic application and OS OTA updates disabled.\n'
          '  # Future fixes must be manually installed and validated.\n'
          '  PythonProcess("updated", "system.updated.updated", only_offroad, enabled=False),')


def verify(target):
    provenance = target / "docs/upstream-provenance/README.md"
    if not provenance.is_file() or UPSTREAM_SHA not in provenance.read_text():
        raise ValueError("Not the pinned standalone 2025 source")
    if (target / ".gitmodules").exists() or (target / ".lfsconfig").exists():
        raise ValueError("External Git submodule or LFS links remain")
    for mod in MODULES:
        if not (target / mod).is_dir():
            raise ValueError(f"Missing owned source module: {mod}")
    for relative, sha in BASE_SHA.items():
        path = target / relative
        if not path.is_file() or git_blob_sha(path.read_bytes()) != sha:
            raise ValueError(f"Historical source baseline mismatch: {relative}")
    gitlinks = subprocess.check_output(["git", "-C", str(target), "ls-files", "-s"], text=True)
    if any(row.startswith("160000 ") for row in gitlinks.splitlines()):
        raise ValueError("A Git submodule gitlink remains in standalone source")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    target = args.checkout.resolve()
    verify(target)
    manifest = json.loads(MANIFEST.read_text())
    if manifest["legacy_base"]["commit"] != UPSTREAM_SHA:
        raise ValueError("Pinned manifest mismatch")
    entries = plan(target, manifest)
    updater = target / "system/manager/process_config.py"
    current = updater.read_text()
    if current.count(UPDATER) != 1:
        raise ValueError("Unexpected updater definition; refuse blind modification")
    print(f"Owned 2025 baseline verified; {len(entries)} Subaru overlays")
    for source, destination in entries:
        print(f'{"COPY" if args.apply else "PLAN"} {source.relative_to(ROOT)} -> {destination.relative_to(target)}')
        if args.apply:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    if args.apply:
        updater.write_text(current.replace(UPDATER, FROZEN))
        manifest_out = target / "docs/forester-frozen-source.json"
        manifest_out.parent.mkdir(exist_ok=True)
        manifest_out.write_text(json.dumps({
            "status": "source-candidate-not-device-ready",
            "sunnypilot_commit": UPSTREAM_SHA,
            "opendbc_2025_commit": manifest["legacy_base"]["opendbc_commit"],
            "donor_opendbc_commit": manifest["donor"]["opendbc_snapshot_commit"],
            "driver_monitoring": "2025 retained",
            "panda_safety": "2025 retained",
            "automatic_application_updater": False,
            "installable_prebuilt": False,
            "agnos_required": "13.1",
            "device_agnos_verified": False
        }, indent=2) + "\n")
    print("Candidate source only; not an installable device build.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
