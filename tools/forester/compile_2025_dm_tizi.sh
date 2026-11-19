#!/usr/bin/env bash
# Compile the archived ORIGINAL 2025.002.000 DM network on Qualcomm/TIZI.
# Standalone, offroad only. Compiles only the original 2025 neural model.
# Runs on a real Comma 3X, or a self-hosted TICI-compatible QCOM build runner.
#
# Usage on parked device/build runner after installing the private source:
#   bash tools/forester/compile_2025_dm_tizi.sh --offroad-confirmed
#
# Output is a separate 2025 out-of-band TinyJit bundle, never installed in
# the active process before bench validation.
set -euo pipefail

if [[ "${1:-}" != "--offroad-confirmed" || $# -ne 1 ]]; then
  echo "Usage: $0 --offroad-confirmed"
  echo "This must be run on parked TIZI/QCOM hardware, not while driving."
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MODEL="$ROOT/integration/2025dm/models/dmonitoring_model.onnx"
OUT_DIR="$ROOT/integration/2025dm/compiled"
PKL="$OUT_DIR/dmonitoring_model_2025_tizi_tinygrad.pkl"
COMPILER="$ROOT/tinygrad_repo/examples/openpilot/compile_onnx.py"

if [[ "$(uname -m)" != "aarch64" ]]; then
  echo "QCOM compile blocked: requires aarch64 TIZI/QCOM hardware."
  exit 2
fi
if [[ ! -e /dev/kgsl-3d0 ]]; then
  echo "QCOM compile blocked: the Qualcomm Adreno GPU is not present."
  exit 2
fi
if [[ ! -f "$ROOT/prebuilt" ]] || ! grep -q 'AGNOS_VERSION="19.9"' "$ROOT/launch_env.sh"; then
  echo "Wrong prebuilt or AGNOS version (expected AGNOS 19.9)."
  exit 2
fi
if ! grep -q '^from openpilot.selfdrive.monitoring.forester_2025_policy import DriverMonitoring
if [[ ! -s "$COMPILER" || ! -s "$MODEL" ]]; then
  echo "Missing vendored tinygrad compiler or original 2025 neural network."
  exit 2
fi

python3 - "$MODEL" <<'PY'
import hashlib
import sys
from pathlib import Path
model = Path(sys.argv[1])
expected = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"
if model.stat().st_size != 7196502 or hashlib.sha256(model.read_bytes()).hexdigest() != expected:
  raise SystemExit("Original Sunnypilot 2025.002.000 ONNX checksum mismatch: refusing compile")
print("Source verified: original 2025.002.000 DM ONNX (SHA256 confirmed)")
PY

if [[ -e "$PKL" ]]; then
  echo "Experimental compiled model exists; not overwriting: $PKL"
  exit 2
fi

mkdir -p "$OUT_DIR"
export PYTHONPATH="$ROOT/tinygrad_repo:$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export DEV=QCOM IMAGE=1 FLOAT16=1 NOLOCALS=1 JIT_BATCH_SIZE=0 OPENPILOT_HACKS=1

echo "Compiling original 2025 model using pinned tinygrad QCOM compiler..."
python3 "$COMPILER" "$MODEL" "$PKL" --out-of-band --benchmark-runs 1

python3 - "$PKL" <<'PY'
from pathlib import Path
import sys
from examples.openpilot.helpers import load_pickle

pkl = Path(sys.argv[1])
if not pkl.is_file():
  raise SystemExit("Tinygrad failed to produce a driver-monitoring model")
artifact = load_pickle(pkl, out_of_band=True)
inputs, outputs = artifact["input_specs"], artifact["output_specs"]
if set(inputs) != {"input_img", "calib"} or set(outputs) != {"outputs"}:
  raise SystemExit(f"Incorrect original 2025 compiled neural interface: {inputs}, {outputs}")
if tuple(inputs["input_img"][0]) != (1, 1382400) or tuple(inputs["calib"][0]) != (1, 3):
  raise SystemExit(f"Original 2025 input tensor dimensions changed: {inputs}")
if tuple(outputs["outputs"][0]) != (1, 596):
  raise SystemExit(f"Original 2025 output must be 596 values: {outputs}")
print("Compiled QCOM output shape validated: (1, 596)")
print("Experimental model:", pkl)
PY

echo "COMPILATION SUCCESS — artifact not yet activated or verified against real cabin frames."
echo "Run the separate 2025-only QCOM smoke test before packaging."
 "$ROOT/openpilot/selfdrive/monitoring/dmonitoringd.py"; then
  echo "Original 2025 monitoring policy not selected. Refusing to compile on wrong source."
  exit 2
fi
if [[ -e "$ROOT/openpilot/selfdrive/monitoring/policy.py" || -e "$ROOT/openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl" ]]; then
  echo "2026 driver-monitoring code found. This branch must contain ONLY 2025 DM."
  exit 2
fi
if [[ ! -s "$COMPILER" || ! -s "$MODEL" ]]; then
  echo "Missing vendored tinygrad compiler or original 2025 neural network."
  exit 2
fi

python3 - "$MODEL" <<'PY'
import hashlib
import sys
from pathlib import Path
model = Path(sys.argv[1])
expected = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"
if model.stat().st_size != 7196502 or hashlib.sha256(model.read_bytes()).hexdigest() != expected:
  raise SystemExit("Original Sunnypilot 2025.002.000 ONNX checksum mismatch: refusing compile")
print("Source verified: original 2025.002.000 DM ONNX (SHA256 confirmed)")
PY

if [[ -e "$PKL" ]]; then
  echo "Experimental compiled model exists; not overwriting: $PKL"
  exit 2
fi

mkdir -p "$OUT_DIR"
export PYTHONPATH="$ROOT/tinygrad_repo:$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export DEV=QCOM IMAGE=1 FLOAT16=1 NOLOCALS=1 JIT_BATCH_SIZE=0 OPENPILOT_HACKS=1

echo "Compiling original 2025 model with the vendored 2026 tinygrad QCOM compiler..."
python3 "$COMPILER" "$MODEL" "$PKL" --out-of-band --benchmark-runs 1

python3 - "$PKL" <<'PY'
from pathlib import Path
import sys
from tinygrad_repo.examples.openpilot.helpers import load_pickle

pkl = Path(sys.argv[1])
if not pkl.is_file():
  raise SystemExit("Tinygrad failed to produce a driver-monitoring model")
artifact = load_pickle(pkl, out_of_band=True)
inputs, outputs = artifact["input_specs"], artifact["output_specs"]
if set(inputs) != {"input_img", "calib"} or set(outputs) != {"outputs"}:
  raise SystemExit(f"Incorrect original 2025 compiled neural interface: {inputs}, {outputs}")
if tuple(inputs["input_img"][0]) != (1, 1382400) or tuple(inputs["calib"][0]) != (1, 3):
  raise SystemExit(f"Original 2025 input tensor dimensions changed: {inputs}")
if tuple(outputs["outputs"][0]) != (1, 596):
  raise SystemExit(f"Original 2025 output must be 596 values: {outputs}")
print("Compiled QCOM output shape validated: (1, 596)")
print("Experimental model:", pkl)
PY

echo "COMPILATION SUCCESS — artifact still INACTIVE."
echo "Do NOT overwrite stock dmonitoring_model_tinygrad.pkl or switch driver monitoring yet."
