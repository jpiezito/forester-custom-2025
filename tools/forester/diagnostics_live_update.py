#!/usr/bin/env python3
"""Stage, test, compile, and install the Forester diagnostics candidate.

Run from the comma while parked/ignition off. The only automatic runtime
addition is the receive-only observer. The separate diagnostic probe is
installed but never run here. No flash, Git checkout, or automatic reboot.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path("/data/openpilot").resolve()
UI = Path("selfdrive/ui/ui")
SETTINGS = Path("selfdrive/ui/sunnypilot/qt/offroad/settings/settings.cc")
HEADER = SETTINGS.with_name("forester_tpms_status.h")
MANAGER = Path("system/manager/process_config.py")
BACKEND = Path("selfdrive/car/forester_diagnostics.py")
PROBE = Path("selfdrive/car/forester_diagnostic_probe.py")
TEST = Path("selfdrive/car/tests/test_forester_diagnostics.py")

PAYLOAD = {
    SETTINGS: "85370f439232db63de27ebb57bc3128d338da603",
    HEADER: "cf98213d6ee0f0b3410cce36c853239473f66576",
    MANAGER: "681aecebb8a145f58f8442b8cf74928e5247a183",
    BACKEND: "bdd8ea58f836249e8ae5708e0de78085a876a516",
    PROBE: "f309eef00c6bcfbc28b24234686e772c1d9308f3",
    TEST: "71af90e1b75c2692aad174d38e33c7e3f3a9061f",
}
BASELINES = {
    SETTINGS: {"c712442df3cb4d61931f39f1eec2ba6e2b9dc039",
               "ef69e156c79ae96ab4d7a6b4e3370a0fae2be4b9",
               "da041c48589216e1c3a82d48e3d81a2beb110b98"},
    MANAGER: {"b04b8aad7313962f7deda4fa3e7fe660dd23c48b",
              "ed9b888ed11f3b42db4ad033e79cfbae7e45726e"},
    HEADER: {None, PAYLOAD[HEADER]},
    BACKEND: {None}, PROBE: {None}, TEST: {None},
}
FILES = tuple(PAYLOAD) + (UI,)


def blob_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parked():
    flag = Path("/data/params/d/IsOffroad")
    if not flag.is_file() or flag.read_bytes().strip() != b"1":
        raise RuntimeError("Vehicle must be parked with ignition off.")


def safe(root, rel):
    p = root / rel
    if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise RuntimeError("Unsafe path: " + str(p))
    return p


def atomic_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".forester-diag-", dir=dst.parent)
    os.close(fd)
    try:
        shutil.copy2(src, name)
        os.replace(name, dst)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def check_baseline():
    if not (ROOT / "SConstruct").is_file() or not safe(ROOT, UI).is_file():
        raise RuntimeError("Expected installed source and UI executable are missing")
    for rel, allowed in BASELINES.items():
        p = safe(ROOT, rel)
        actual = blob_hash(p.read_bytes()) if p.is_file() else None
        if actual not in allowed | {PAYLOAD[rel]}:
            raise RuntimeError("Unrecognized installed source: %s (%s)" % (rel, actual))


MANAGER_ENTRY = b'  PythonProcess("forester_diagnostics", "selfdrive.car.forester_diagnostics", always_run, enabled=not PC),'
MANAGER_ANCHOR = b'  PythonProcess("pandad", "selfdrive.pandad.pandad", always_run),'


def patch_local_manager(original):
    """Preserve all local bytes except the single receive-only process entry."""
    source = original.decode("utf-8")
    before = ast.parse(source)
    anchor = MANAGER_ANCHOR.decode()
    entry = MANAGER_ENTRY.decode()
    if source.count(anchor) != 1:
        raise RuntimeError("Expected exactly one normal pandad registration")
    if "forester_diagnostics" in source:
        raise RuntimeError("Diagnostics process already present or conflicting")
    separator = "\r\n" if "\r\n" in source else "\n"
    if source.count(anchor + separator) != 1:
        raise RuntimeError("Unexpected manager registration format")
    candidate = source.replace(anchor + separator, anchor + separator + entry + separator, 1)
    after = ast.parse(candidate)
    additions = 0
    for node in after.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.List):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "procs" for t in node.targets):
            continue
        expected = ast.parse(entry.strip().rstrip(",")).body[0].value
        matches = [i for i, e in enumerate(node.value.elts)
                   if ast.dump(e, include_attributes=False) == ast.dump(expected, include_attributes=False)]
        for index in reversed(matches):
            if index == 0:
                raise RuntimeError("Unexpected diagnostics process placement")
            prev = ast.parse(anchor.strip().rstrip(",")).body[0].value
            if ast.dump(node.value.elts[index - 1], include_attributes=False) != ast.dump(prev, include_attributes=False):
                raise RuntimeError("Unexpected diagnostics process placement")
            del node.value.elts[index]
            additions += 1
    if additions != 1 or ast.dump(before, include_attributes=False) != ast.dump(after, include_attributes=False):
        raise RuntimeError("Process manager patch changed more than the diagnostics entry")
    if candidate.replace(entry + separator, "", 1) != source:
        raise RuntimeError("Process manager byte preservation failed")
    return candidate.encode("utf-8")


def get_payload(repo, ref):
    commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", ref + "^{commit}"], text=True).strip()
    data = {}
    for rel, expected in PAYLOAD.items():
        value = subprocess.check_output(["git", "-C", str(repo), "show", commit + ":" + str(rel)])
        if blob_hash(value) != expected:
            raise RuntimeError("GitHub payload hash mismatch: " + str(rel))
        data[rel] = value
    print("PAYLOAD_VERIFIED:", commit, flush=True)
    return data


def backup_files():
    backup = Path(tempfile.mkdtemp(prefix="forester-diag-live-backup-", dir="/data"))
    manifest = {}
    for rel in FILES:
        src, dst = safe(ROOT, rel), safe(backup, rel)
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            manifest[str(rel)] = sha256(dst)
        elif rel in (UI, SETTINGS, MANAGER):
            raise RuntimeError("Required backup source missing: " + str(rel))
        else:
            manifest[str(rel)] = None
    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2))
    shutil.copy2(Path(__file__).resolve(), backup / "diagnostics_live_update.py")
    os.sync()
    return backup


def restore(backup):
    parked()
    backup = backup.resolve()
    if backup.parent != Path("/data") or not backup.name.startswith("forester-diag-live-backup-"):
        raise RuntimeError("Invalid backup path")
    manifest = json.loads((backup / "manifest.json").read_text())
    if set(manifest) != {str(rel) for rel in FILES}:
        raise RuntimeError("Incomplete backup manifest")
    for rel in FILES:
        expected = manifest[str(rel)]
        src = safe(backup, rel)
        if expected is not None and (not src.is_file() or sha256(src) != expected):
            raise RuntimeError("Backup failed integrity check: " + str(rel))
    for rel in FILES:
        dst = safe(ROOT, rel)
        if manifest[str(rel)] is None:
            dst.unlink(missing_ok=True)
        else:
            atomic_copy(safe(backup, rel), dst)
    os.sync()
    print("ROLLBACK_OK. Reboot while parked.", flush=True)


def install(repo, ref):
    parked()
    check_baseline()
    payload = get_payload(repo, ref)
    manager_original = safe(ROOT, MANAGER).read_bytes()
    manager_original_hash = blob_hash(manager_original)
    if manager_original_hash == PAYLOAD[MANAGER]:
        payload[MANAGER] = manager_original
    else:
        # The GitHub manager payload was independently hash-verified above.
        # Derive the installed version from the exact local baseline instead.
        payload[MANAGER] = patch_local_manager(manager_original)
    expected_installed = {rel: blob_hash(value) for rel, value in payload.items()}
    print("LOCAL_MANAGER_PRESERVED:", manager_original_hash, flush=True)
    print("MANAGER_CANDIDATE:", expected_installed[MANAGER], flush=True)
    scons = shutil.which("scons")
    if not scons:
        raise RuntimeError("SCons is unavailable")
    # No extra downloaded checkout. A temporary local copy isolates compilation.
    if shutil.disk_usage("/data").free < 8 * 1024**3:
        raise RuntimeError("At least 8 GiB free is required for local staging")
    stage = Path(tempfile.mkdtemp(prefix="forester-diag-live-stage-", dir="/data"))
    tree = stage / "source"
    log = stage / "build.log"
    print("STAGING:", stage, flush=True)
    try:
        subprocess.run(["cp", "-a", "--reflink=auto", str(ROOT), str(tree)], check=True)
        for p in tree.rglob("*"):
            if p.is_symlink():
                dest = p.resolve()
                if p == tree / "openpilot" and dest == ROOT:
                    p.unlink()
                    p.symlink_to(".", target_is_directory=True)
                elif not dest.is_relative_to(tree.resolve()):
                    raise RuntimeError("External staging symlink: " + str(p))
        for rel, value in payload.items():
            dst = safe(tree, rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(value)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(tree)
        subprocess.run([sys.executable, "-m", "py_compile", str(tree / BACKEND),
                        str(tree / PROBE), str(tree / MANAGER)], check=True, env=env)
        subprocess.run([sys.executable, str(tree / TEST), "-v"], check=True, env=env)
        print("DIAGNOSTICS_BACKEND_TEST_OK", flush=True)
        parked()
        safe(tree, UI).unlink()
        with log.open("w") as f:
            result = subprocess.run([scons, "-j2", str(UI)], cwd=tree, env=env,
                                    stdout=f, stderr=subprocess.STDOUT)
        candidate = safe(tree, UI)
        if result.returncode or not candidate.is_file() or not os.access(candidate, os.X_OK):
            print("\n".join(log.read_text(errors="replace").splitlines()[-60:]))
            raise RuntimeError("UI build failed")
        binary = candidate.read_bytes()
        if not binary.startswith(b"\x7fELF") or not all(x in binary for x in
                (b"Battery Voltage", b"CVT Fluid Temperature", b"No fresh TPMS diagnostic response")):
            raise RuntimeError("Candidate UI content check failed")
        check = subprocess.run(["ldd", str(candidate)], capture_output=True, text=True)
        if check.returncode or "not found" in check.stdout + check.stderr or str(stage) in check.stdout:
            raise RuntimeError("Candidate dependency check failed: " + check.stdout + check.stderr)
        print("DIAGNOSTICS_BUILD_OK", flush=True)
        parked()
        check_baseline()
        if safe(ROOT, MANAGER).read_bytes() != manager_original:
            raise RuntimeError("Active manager changed during staging")
        backup = backup_files()
        print("BACKUP:", backup, flush=True)
        try:
            parked()
            for rel in FILES:
                atomic_copy(safe(tree, rel), safe(ROOT, rel))
            for rel, expected in expected_installed.items():
                if blob_hash(safe(ROOT, rel).read_bytes()) != expected:
                    raise RuntimeError("Installed file hash mismatch: " + str(rel))
            if sha256(safe(ROOT, UI)) != sha256(candidate):
                raise RuntimeError("Installed UI hash mismatch")
            os.sync()
        except Exception:
            restore(backup)
            raise
        shutil.copy2(log, backup / "build.log")
        print("DIAGNOSTICS_LIVE_CANDIDATE_INSTALLED", flush=True)
        print("Rollback: python3 %s --rollback %s" % (backup / "diagnostics_live_update.py", backup))
        print("Reboot manually while parked. ECU responses remain unverified.")
    finally:
        # Keep the build log after a failure, not an entire temporary source tree.
        if tree.exists():
            shutil.rmtree(tree)
        if log.exists():
            print("BUILD LOG:", log, flush=True)
        else:
            stage.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--install", action="store_true")
    action.add_argument("--rollback", type=Path)
    parser.add_argument("--repo", type=Path, default=Path("/data/diagnostics-update"))
    parser.add_argument("--ref", default="FETCH_HEAD")
    args = parser.parse_args()
    if args.rollback:
        restore(args.rollback)
    else:
        install(args.repo, args.ref)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("STOPPED:", exc, file=sys.stderr)
        sys.exit(1)
