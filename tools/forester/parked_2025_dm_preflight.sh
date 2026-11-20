#!/usr/bin/env bash
# Parked-device preflight for the original 2025 DM on comma 3X (TIZI).
# This DOES NOT enable steering, engage controls, or certify road readiness.
set -euo pipefail

if [[ "${1:-}" != "--offroad-confirmed" || $# -ne 1 ]]; then
  echo "Usage: bash tools/forester/parked_2025_dm_preflight.sh --offroad-confirmed"
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
REPORT_DIR="$ROOT/integration/2025dm/compiled"
mkdir -p "$REPORT_DIR"
LOG="$REPORT_DIR/parked_2025_dm_preflight.log"
# Retain a local diagnostic log. Nothing in this script uploads it.
exec > >(tee "$LOG") 2>&1

echo "=== ORIGINAL 2025 DRIVER MONITORING: PARKED QCOM PREFLIGHT ==="
echo "This script is NOT permission to drive with the custom build."
echo "UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "Architecture: $(uname -m)"

if [[ "$(uname -m)" != "aarch64" || ! -e /dev/kgsl-3d0 ]]; then
  echo "BLOCKED: a real Qualcomm TIZI device is required."
  exit 2
fi
if [[ ! -f prebuilt ]] || ! grep -q 'AGNOS_VERSION="19.9"' launch_env.sh; then
  echo "BLOCKED: this is not the expected AGNOS 19.9 prebuilt source."
  exit 2
fi

# Fail closed if the target is already on-road.
export PYTHONPATH="$ROOT/msgq_repo:$ROOT/opendbc_repo:$ROOT/rednose_repo:$ROOT/tinygrad_repo:$ROOT${PYTHONPATH:+:$PYTHONPATH}"
python3 - <<'PY'
from openpilot.common.params import Params
p = Params()
if not p.get_bool("IsOffroad"):
  raise SystemExit("BLOCKED: device does not report IsOffroad=True")
print("PASS: device reports offroad")
PY

python3 tools/forester/verify_2025_only_dm.py

# Check privacy switches at the process-manager level; these do not prove
# the entire device has no other outbound network paths.
python3 - <<'PY'
from pathlib import Path
p = Path("openpilot/system/manager/process_config.py").read_text()
must_contain = [
    "FORESTER_PRIVATE_TEST_MODE = True",
    'DaemonProcess("manage_athenad"',
    'PythonProcess("uploader"',
    'DaemonProcess("manage_sunnylinkd"',
    'PythonProcess("sunnylink_uploader"',
    'enabled=not FORESTER_PRIVATE_TEST_MODE',
]
for phrase in must_contain:
  if phrase not in p:
    raise SystemExit(f"BLOCKED: private process configuration missing: {phrase}")
print("PASS: private-build uploader/Athena/Sunnylink daemon exclusions present in source")
PY

MODEL="$REPORT_DIR/dmonitoring_model_2025_tizi_tinygrad.pkl"
if [[ -e "$MODEL" ]]; then
  echo "QCOM artifact already exists; checking against the expected 2025 specification."
else
  echo "Compiling original 2025 DM on parked Qualcomm hardware."
  bash tools/forester/compile_2025_dm_tizi.sh --offroad-confirmed
fi

echo "Running Qualcomm synthetic inference and event-schema smoke test."
python3 tools/forester/smoke_2025_dm_qcom.py --offroad-confirmed
echo "Checking compiled model hash and matched smoke report."
python3 tools/forester/verify_2025_only_dm.py --require-qcom-smoke

echo "PASS: parked synthetic Qualcomm preflight completed."
echo "NOT YET VERIFIED: live cabin frames, live warning/lockout behavior, steering, stop-and-go, or network-level upload blocking."
echo "Do not road-test until those checks have been performed and passed."
echo "Local log: $LOG"
