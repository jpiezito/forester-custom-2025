# Frozen 2025 Comma 3X (TIZI): native build and installation gate

Status: **not installable**. This is a preparation checklist, not a device flashing procedure.

## What has already passed
- Hosted Linux ARM64 SCons compilation and hosted TIZI packaging/identity smoke tests.
- Owned frozen source and pinned dependency archives are private.
- Hosted ARM64 output must never be labeled as native TIZI.

## Verified device OS observation (2026-11-18)

The owner successfully connected to the Comma 3X over SSH from Windows and read `/VERSION`: **AGNOS 19.9**. This is the OS version, distinct from Sunnypilot staging `2026.003.000` (`f94831f`). The frozen native gate requires AGNOS 13.1, so it will reject this device as currently configured. Do not flash to 13.1 before historical image availability, hash verification, TIZI compatibility and recovery are proven. The user is willing to change the device installation when ready.

## Live SSH hardware diagnostics (owner-confirmed, 2026-11-18)

Read-only commands executed on the Comma 3X by its owner produced:

- `uname -m` → `aarch64`
- device-tree model → `comma tizi`
- `command -v scons` → `/usr/local/venv/bin/scons`
- `command -v arm-none-eabi-gcc` → `/usr/local/venv/bin/arm-none-eabi-gcc`
- `df -h /data` → 89G total, 12G used, 73G available, 14% utilized
- OS from earlier SSH check → AGNOS 19.9

This confirms real TIZI hardware and two native build tools, **not** the historical 13.1 runtime. The existing `check_tizi_target.py` deliberately rejects AGNOS 19.9; do not weaken the strict production/native-release gate. If testing compilation on AGNOS 19.9, use a distinctly labeled **experimental, nonrelease** path in an independent working directory, without overwriting /data/openpilot or staging, and validate the ABI/runtime separately.

## Native runner prerequisites

The user can connect from Windows by SSH to their Comma 3X. A non-invasive identification procedure is documented in `docs/TIZI-WINDOWS-SSH-PREFLIGHT.md`; the frozen branch now also contains `tools/frozen/probe_tizi_readonly.sh`. Neither SSH access nor seeing the Sunnypilot staging version verifies the underlying AGNOS version.

The `.github/workflows/device-c3x-frozen-build.yml` workflow on **main** requires a **self-hosted runner with the label `tizi`**, on real Comma 3X hardware. It runs `tools/frozen/check_tizi_target.py`, which fails unless all of these are true:
- CPU architecture is `aarch64`.
- Both `/TICI` and `/AGNOS` are present.
- `/sys/firmware/devicetree/base/model` identifies `comma tizi`.
- `/VERSION` is exactly `13.1`.

The existing November 2026 Sunnypilot staging installation has **not** been verified to meet this AGNOS requirement. A stock reset or flash from flash.comma.ai does not prove that AGNOS 13.1 will be installed.

Do not register the daily-use Forester device as a runner, change AGNOS, install a custom fork, or flash Panda firmware without separate explicit authorization. A GitHub runner executes repository workflow commands with the runner machine's permissions.

## Work to finish before device access
1. Identify and checksum-verify a historical AGNOS 13.1 TIZI image and its original build dependencies; keep the archive private.
2. Validate the native toolchain and device resource requirements without assuming a generic hosted ARM64 VM is equivalent to TIZI.
3. **Implemented, awaiting native execution:** the workflow now explicitly builds and checks both `panda_h7.bin.signed` and `bootstub.panda_h7.bin` and separately compiles `libsafety.so`; no successful hardware run is recorded yet.
4. Confirm the historical Subaru Stop-and-Go safety tests execute against the frozen source and that EPS handback and driver-monitoring/Qt assets survive staging.
5. Design and verify a private authenticated transfer method and rollback procedure; a public Sunnypilot install URL is not a private repository installation method.
6. Run the workflow on an authorized native TIZI/AGNOS 13.1 runner; check all artifacts and SHA256; keep any release private and draft.
7. Only after explicit approval, conduct a parked-device installation and safety validation before considering vehicle testing.

## Current release boundary
A successful hosted ARM64 job, packaging smoke test, or private draft release is **not** an approved Comma 3X installer. Keep the separate Comma 4 MICI port out of the TIZI release.
