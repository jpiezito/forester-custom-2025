#!/usr/bin/env bash
# Package only a successfully compiled Comma 3X/TICI build.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT/_forester_device_output}"
cd "$ROOT"

if [ ! -f /TICI ] || [ ! -f /AGNOS ] || [ "$(uname -m)" != "aarch64" ]; then
  echo "REFUSE: requires actual TICI/AGNOS aarch64, not hosted Ubuntu ARM" >&2
  exit 1
fi
if [ ! -f /VERSION ] || [ "$(< /VERSION)" != "13.1" ]; then
  echo "REFUSE: frozen build requires verified AGNOS 13.1" >&2
  exit 1
fi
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

mkdir -p "$OUT"
STAGE="$OUT/stage"
rm -rf "$STAGE"
mkdir -p "$STAGE"
python3 release/release_files.py | sort -u | rsync -rRl --files-from=- . "$STAGE/"
touch "$STAGE/prebuilt"

cat > "$STAGE/FORESTER-FROZEN-BUILD.txt" <<EOF
Forester 2025 frozen Comma 3X candidate
Source commit: $(git rev-parse HEAD)
Required AGNOS: 13.1
Native TICI compiler environment: YES
Installed and test driven on user's vehicle: NO
Release status: DEVICE-BUILT TEST CANDIDATE (NOT ROAD VALIDATED)
Automatic application/AGNOS OTA updates: disabled
EOF

ARCHIVE="$OUT/forester-2025-frozen-c3x-test-candidate.tar.gz"
tar -C "$STAGE" -czf "$ARCHIVE" .
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"
echo "Produced Comma 3X device-built archive: $ARCHIVE"
echo "Installation, CAN replay, Panda safety, and vehicle tests are still required."
