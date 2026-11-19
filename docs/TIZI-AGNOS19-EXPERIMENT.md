# AGNOS 19.9 compatibility experiment — Comma 3X (TIZI) only

**Status:** exploratory source branch, not installable or certified. The production frozen AGNOS 13.1 candidate remains unchanged on `forester-frozen-candidate`; MICI is separate.

## Actual device environment

Owner confirmed by SSH on 2026-11-18: `/VERSION = 19.9`, `uname -m = aarch64`, device-tree model `comma tizi`, `scons` and `arm-none-eabi-gcc` in `/usr/local/venv/bin`, and approximately 73 GB free on `/data`.

**Decision:** investigate maintaining current AGNOS 19.9 while compiling the historical 2025 Sunnypilot/openpilot application in an independent directory. Do not downgrade, replace staging, or flash Panda firmware while investigating.

## Frozen driver-monitoring components to preserve

The branch retains these verified historical source paths:

- `selfdrive/monitoring/dmonitoringd.py` — consumes `driverStateV2` and publishes `driverMonitoringState`; supports `AlwaysOnDM`.
- `selfdrive/monitoring/helpers.py` — distraction/awareness thresholds, alert timing, calibration, and driver camera geometry; leave safety-related thresholds unchanged.
- `selfdrive/modeld/dmonitoringmodeld.py` — 2025 driver-monitoring model, Tinygrad/OpenCL Qualcomm GPU interface, driver camera VisionIPC handling, and `driverStateV2` output.
- `selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl` — verify this binary is present and complete during the isolated build.
- `system/manager/process_config.py` — both `dmonitoringmodeld` and `dmonitoringd` remain enabled on TIZI when driver view is active.
- Retain original Qt UI source, Subaru EPS fault handback, SnG safety checks, and disabled automatic software/AGNOS flashing.

The old driver-monitoring implementation is **application-level source**, not an AGNOS OS image. AGNOS 19.9 compatibility is not yet established.

## Compatibility work that must precede any AGNOS 19.9 release

1. Independently compile frozen application on a real AGNOS 19.9 TIZI in a working directory outside `/data/openpilot`; confirm Python environment, GPU/OpenCL, camera interfaces, and `libc` compatibility.
2. Validate historical driver camera model initialization and output message schema against hardware and OS 19.9, including the Tinygrad model/Qualcomm OpenCL path. Static checks alone do not establish correct live driver monitoring.
3. Preserve historical steering EPS handback and Subaru SnG safety semantics, run Panda library safety tests, confirm H7 firmware build output; never flash until separately approved.
4. Audit Qt runtime/system dependencies and models; perform a complete TIZI runtime packaging audit and independent checksum verification.
5. Prove a private, recoverable installation method and parked-device functional checks. The original `forester-frozen-candidate` remains pinned to 13.1 and its strict native-release gate must not be weakened.

A separate AGNOS 19.9 candidate should be explicitly named and its metadata/launch checks aligned only **after** hardware compile and runtime compatibility testing. Do not simply replace `AGNOS_VERSION=13.1` with `19.9`, or treat a successful hosted AArch64 compile as a device-tested result.
