#!/usr/bin/env bash
# Stage a complete candidate offroad. Never changes the active boot target.
# The caller transfers one vetted source bundle to /data first.
set -euo pipefail

if (( $# != 1 )) || [[ "$1" != "--offroad-confirmed" ]]; then
  echo "Usage: bash tools/forester/prepare_onevisit_candidate.sh --offroad-confirmed"
  exit 2
fi
SOURCE=/data/forester-2025dm-v1
PAYLOAD=/data/forester-2025-repair-payload
CANDIDATE=/data/forester-2025dm-v2-candidate
BUILDING=/data/forester-2025dm-v2-candidate.building
LOG=/data/forester-2025-repair.log
exec > >(tee "$LOG") 2>&1

echo "Forester comma 3X: preparing isolated candidate without changing current boot."
echo "Source: $SOURCE"
echo "Candidate: $CANDIDATE"
[[ "$(uname -m)" == "aarch64" && -e /dev/kgsl-3d0 ]] || { echo "ERROR: Qualcomm TIZI device required"; exit 2; }
[[ -d "$SOURCE" && -f "$SOURCE/launch_env.sh" && -e "$SOURCE/prebuilt" ]] || { echo "ERROR: active installation path or prebuilt marker absent"; exit 2; }
grep -q 'AGNOS_VERSION="19.9"' "$SOURCE/launch_env.sh" || { echo "ERROR: expected AGNOS 19.9"; exit 2; }
[[ -f "$PAYLOAD/openpilot/selfdrive/modeld/dmonitoringmodeld.py" &&
   -f "$PAYLOAD/tools/forester/verify_2025_only_dm.py" ]] || { echo "ERROR: incomplete repair payload"; exit 2; }
[[ ! -e "$CANDIDATE" && ! -e "$BUILDING" ]] || { echo "ERROR: candidate already exists; refusing overwrite"; exit 2; }
command -v rsync >/dev/null || { echo "ERROR: rsync unavailable"; exit 2; }

# Do not start a repair during an on-road session.
(
  cd "$SOURCE"
  export PYTHONPATH="$SOURCE:$SOURCE/msgq_repo:$SOURCE/opendbc_repo:$SOURCE/rednose_repo:$SOURCE/tinygrad_repo"
  /usr/local/venv/bin/python - <<'PY'
from openpilot.common.params import Params
if not Params().get_bool("IsOffroad"):
  raise SystemExit("ERROR: device reports onroad; stopped without modifications")
print("PASS: parked/offroad device")
PY
)

# Build in a separate directory. Any failure leaves the active installation intact.
cleanup() {
  result=$?
  if [[ "$result" -ne 0 ]]; then
    echo "FAILED SAFE: current install and boot launcher were not modified."
    echo "Local diagnostics: $LOG"
    rm -rf -- "$BUILDING"
  fi
}
trap cleanup EXIT
mkdir "$BUILDING"
rsync -a --exclude=.git --exclude=.overlay_init "$SOURCE/" "$BUILDING/"
rsync -a "$PAYLOAD/" "$BUILDING/"
# Overlaying source does NOT remove obsolete files from the old installation.
# Remove 2026 DM policy/binary ONLY in the isolated candidate; never in SOURCE.
for obsolete in \
  openpilot/selfdrive/monitoring/policy.py \
  openpilot/selfdrive/monitoring/test_monitoring.py \
  openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl; do
  rm -f -- "$BUILDING/$obsolete"
done
cd "$BUILDING"
export PATH="/usr/local/venv/bin:$PATH"
export PYTHONPATH="$BUILDING:$BUILDING/msgq_repo:$BUILDING/opendbc_repo:$BUILDING/rednose_repo:$BUILDING/tinygrad_repo"

# Static source gates, no steering/actuation and no live DM publisher.
python3 -m py_compile \
  openpilot/selfdrive/modeld/dmonitoringmodeld.py \
  openpilot/selfdrive/modeld/forester_2025_tizi_runtime.py \
  openpilot/system/manager/process_config.py \
  tools/forester/test_small_model_catalog.py
python3 tools/forester/verify_2025_only_dm.py
python3 tools/forester/test_2025_gpu_runtime.py
python3 tools/forester/test_small_model_catalog.py
python3 tools/forester/test_mpurnell1_steering_gate.py

# Qualcomm compile/synthetic inference is parked-only and may fail. If it fails
# this candidate is NOT installed and the existing boot configuration is untouched.
bash tools/forester/parked_2025_dm_preflight.sh --offroad-confirmed
python3 tools/forester/verify_2025_only_dm.py --require-qcom-smoke

cat > FORESTER-CANDIDATE-STATUS.txt <<'STATUS'
2025 DM Qualcomm synthetic tests passed on device.
Candidate only: not installed and NOT approved for real-world automated steering.
Live cabin model inference, driver-attention enforcement, and Subaru steering
behavior remain to be verified separately. Existing /data/continue.sh unchanged.
STATUS
mv "$BUILDING" "$CANDIDATE"
echo "PASS: candidate staged at $CANDIDATE; active boot target unchanged."
echo "Local diagnostics: $LOG"
echo "NOT ROAD-READY: a synthetic GPU test is not a live DM safety validation."
