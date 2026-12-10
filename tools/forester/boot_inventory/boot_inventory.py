#!/usr/bin/env python3
"""Read-only AGNOS boot inventory and screen preview. Does not switch slots."""
import argparse
import html
import json
import re
from pathlib import Path

def read_text(path):
    try:
        return Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return ""

def collect(cmdline, version, mountinfo):
    m = re.search(r"(?:^|\s)androidboot\.slot_suffix=(_[ab])(?:\s|$)", cmdline)
    slot = m.group(1) if m else None
    if not slot:
        m = re.search(r"(?:^|\s)androidboot\.slot=([ab])(?:\s|$)", cmdline)
        slot = "_" + m.group(1) if m else None
    version = version.strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):
        version = None
    mount = None
    for line in mountinfo.splitlines():
        fields = line.split()
        if len(fields) >= 10 and fields[4] == "/data" and "-" in fields:
            separator = fields.index("-")
            if separator + 2 < len(fields):
                mount = {"device": fields[2], "filesystem": fields[separator+1],
                         "source": fields[separator+2]}
                break
    return {"active_slot": slot, "active_os": version, "data_mount": mount,
            "inactive_os": None, "independent_app_storage_verified": False,
            "slot_switch_enabled": False}

def launcher_inventory(version, root="/data"):
    """Inspect shared application paths without executing any launcher."""
    base = Path(root)
    app = base / "openpilot"
    env = read_text(app / "launch_env.sh")
    matches = sorted(set(re.findall(r'AGNOS_VERSION=["\x27]([0-9]+(?:\.[0-9]+)+)["\x27]', env)))
    required = matches[0] if len(matches) == 1 else None
    launcher = read_text(app / "launch_chffrplus.sh")
    link = base / "pythonpath"
    return {
        "application_present": app.is_dir(),
        "required_agnos": required,
        "version_mismatch": None if not version or not required else version != required,
        "launcher_contains_agnos_update": bool("AGNOS_VERSION" in launcher and "agnos.py" in launcher),
        "shared_staging_present": (base / "safe_staging").exists(),
        "pythonpath_target": str(link.resolve()) if link.is_symlink() else None,
        "boot_switch_performed": False,
    }

def screen(report):
    slot = html.escape(report["active_slot"] or "Unknown")
    os_version = html.escape(report["active_os"] or "Unknown")
    data = html.escape(json.dumps(report["data_mount"], ensure_ascii=True))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Forester Boot Inventory</title>
<style>
body{{background:#11151c;color:#e8edf4;font:20px system-ui,sans-serif;margin:24px}}
main{{max-width:760px;margin:auto}} section{{padding:18px;margin:14px 0;border:1px solid #536174;border-radius:14px;background:#202936}}
small{{color:#a7b3c4}} h1{{font-size:26px}} h2{{font-size:22px}} code{{overflow-wrap:anywhere}}
</style></head><body><main><h1>FORESTER · Boot inventory</h1>
<small>Read-only screen prototype — no boot actions</small>
<section><h2>Current operating environment</h2>AGNOS {os_version} · Slot {slot}</section>
<section><h2>Other boot slot</h2>Operating system not independently verified</section>
<section><h2>Storage</h2><code>{data}</code><p>Independent application storage not verified.</p></section>
<small>No partition, boot flag, launcher, or application files are changed.</small></main></body></html>"""

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--html", action="store_true", help="print a screen preview to stdout")
    args = p.parse_args()
    report = collect(read_text("/proc/cmdline"), read_text("/VERSION"), read_text("/proc/self/mountinfo"))
    report["launcher"] = launcher_inventory(report["active_os"])
    print(screen(report) if args.html else json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
