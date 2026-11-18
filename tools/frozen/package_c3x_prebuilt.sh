#!/usr/bin/env bash
# Package only a successfully compiled Comma 3X/TIZI build.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT/_forester_device_output}"
cd "$ROOT"

# A /TICI marker denotes the shared hardware family. The device-tree model
# must be 'comma tizi' for Comma 3X; reject comma three (tici), four (mici),
# and generic Linux ARM64 devices.
python3 tools/frozen/check_tizi_target.py
python3 tools/validate_frozen_runtime.py .
test -f docs/forester-frozen-source.json
test -f forester-frozen.lock
test ! -e .gitmodules
test ! -e .lfsconfig

for binary in selfdrive/ui/ui system/camerad/camerad system/loggerd/loggerd; do
  if [ ! -s "$binary" ]; then
    echo "REFUSE: compiled binary missing: $binary" >&2
    exit 1
  fi
  if [ "$(head -c 4 "$binary" | od -An -tx1 | tr -d ' \n')" != "7f454c46" ]; then
    echo "REFUSE: expected compiled ELF executable: $binary" >&2
    exit 1
  fi
  if ! readelf -h "$binary" | grep -Eq 'Machine:[[:space:]]+AArch64'; then
    echo "REFUSE: compiled binary is not native AArch64: $binary" >&2
    exit 1
  fi
done

if git ls-files -s | awk '$1 == "160000" { found=1 } END { exit found ? 0 : 1 }'; then
  echo "REFUSE: foreign Git submodules still present" >&2
  exit 1
fi

while IFS= read -r model; do
  if head -c 40 "$model" | grep -q 'version https://git-lfs.github.com/spec/v1'; then
    echo "REFUSE: model is still LFS pointer: $model" >&2
    exit 1
  fi
done < <(find selfdrive/modeld sunnypilot/modeld sunnypilot/modeld_v2 -type f -name '*.onnx' 2>/dev/null)

# Stage outside the owned source checkout. The staging tool filters file
# names BEFORE copying, so explicit --files-from paths cannot bypass exclusion
# of private Panda signing certificates or intermediate build artifacts.
OUT="$(realpath -m "$OUT")"
if [[ "$OUT" == "$ROOT" || "$OUT" == "$ROOT/"* ]]; then
  echo "REFUSE: package output must be outside the source checkout" >&2
  exit 1
fi
mkdir -p "$OUT"
STAGE="$OUT/stage"
rm -rf "$STAGE"
python3 tools/frozen/stage_tizi_runtime.py --source "$ROOT" --stage "$STAGE"
touch "$STAGE/prebuilt"
python3 tools/frozen/audit_tizi_package.py "$STAGE"

cat > "$STAGE/FORESTER-FROZEN-BUILD.txt" <<EOF
Forester 2025 frozen Comma 3X (TIZI) candidate
Source commit: $(git rev-parse HEAD)
Required AGNOS: 13.1
Native TIZI device-tree model + AGNOS 13.1: VERIFIED
Installed and test driven on user's vehicle: NO
Release status: DEVICE-BUILT TEST CANDIDATE (NOT ROAD VALIDATED)
Automatic application/AGNOS OTA updates: disabled
EOF

ARCHIVE="$OUT/forester-2025-frozen-tizi-c3x-test-candidate.tar.gz"
tar -C "$STAGE" -czf "$ARCHIVE" .
# Write a relative checksum so the two downloaded files remain verifiable
# from any folder; never embed this build runner's temporary absolute path.
(
  cd "$OUT"
  sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256"
)
echo "Produced Comma 3X TIZI device-built archive: $ARCHIVE"
echo "Installation, CAN replay, Panda safety, and vehicle tests are still required."
