#!/usr/bin/env bash
set -euo pipefail

# Install-branch root launcher. Download exact prebuilt assets and then
# atomically replace the tiny installer checkout with the verified 2025 image.
# This is a preparation artifact, NOT yet a public/live installation URL.
INSTALL_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
RELEASE='https://github.com/jpiezito/openpilot/releases/download/forester-2025.002.000-tizi-r1'
WORK=/data/forester2025-install-stage
PREVIOUS=/data/forester2025-installer-previous
LOG=/data/forester2025-installer.log

exec > >(tee -a "$LOG") 2>&1
echo '=== FORESTER 2025.002.000 COMMA 3X PREBUILT INSTALLER ==='

[[ "$(cat /VERSION 2>/dev/null || true)" == '13.1' ]] || {
  echo 'Requires AGNOS 13.1. No files have been replaced.'
  echo 'Current AGNOS:'; cat /VERSION || true
  exec sleep infinity
}
[[ "$(tr -d '\0' < /sys/firmware/devicetree/base/model)" == 'comma tizi' ]] || {
  echo 'Requires comma 3X (tizi). No files have been replaced.'
  exec sleep infinity
}
for config in forester-2025-sha256.txt model-bundle-SL2.json catalog-v8.json; do
  [[ -s "$INSTALL_DIR/$config" ]] || { echo "Missing installer manifest: $config"; exit 1; }
done

rm -rf "$WORK"
mkdir -p "$WORK/assets" "$WORK/new-openpilot"
cd "$WORK/assets"

for name in forester-2025-core.tar.gz forester-2025-models.tar.gz; do
  echo "Fetching prebuilt asset: $name"
  curl --fail --location --retry 3 --connect-timeout 30 \
    "$RELEASE/$name" -o "$name"
done
cp "$INSTALL_DIR/forester-2025-sha256.txt" .
sha256sum -c forester-2025-sha256.txt

echo 'Extracting verified prebuilt software...'
tar -xzf forester-2025-core.tar.gz -C "$WORK/new-openpilot"
[[ -f "$WORK/new-openpilot/prebuilt" ]] || { echo 'Not a prebuilt snapshot'; exit 1; }
[[ -x "$WORK/new-openpilot/launch_openpilot.sh" ]] || { echo 'Missing new launcher'; exit 1; }
[[ -f "$WORK/new-openpilot/build.json" ]] || { echo 'Missing build metadata'; exit 1; }

echo 'Extracting verified Space Lab models...'
mkdir -p /data/media/0/models
tar -xzf forester-2025-models.tar.gz -C /data/media/0/models

[[ ! -e "$PREVIOUS" ]] || { echo "Existing install backup at $PREVIOUS. Refusing overwrite."; exit 1; }

echo 'Activating prebuilt installation...'
cd /data
mv openpilot "$PREVIOUS"
mv "$WORK/new-openpilot" openpilot

cd /data/openpilot
if ! PYTHONPATH=/data/openpilot python3 - "$PREVIOUS" <<'PY'
import json,pathlib,sys
from cereal import custom
from openpilot.common.params import Params
from sunnypilot.models.fetcher import ModelCache,ModelParser
p=Params()
folder=pathlib.Path(sys.argv[1])
catalog=json.loads((folder/'catalog-v8.json').read_text())
sl2=json.loads((folder/'model-bundle-SL2.json').read_text())
bundle=ModelParser._parse_bundle(sl2)
bundle.status=custom.ModelManagerSP.DownloadStatus.downloaded
ModelCache(p).set(catalog)
p.put('ModelManager_ActiveBundle',bundle.to_dict())
p.put_bool('DisableUpdates',True)
print('Selected driving model:',bundle.displayName)
PY
then
  echo 'Failed configuring default model. Restoring installer bootstrap.'
  mv /data/openpilot "$WORK/failed-openpilot"
  mv "$PREVIOUS" /data/openpilot
  exit 1
fi

echo '=== FORESTER PREBUILT INSTALLED. LAUNCHING ==='
exec ./launch_openpilot.sh
