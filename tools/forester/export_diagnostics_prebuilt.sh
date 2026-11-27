#!/usr/bin/env bash
set -euo pipefail

# Run on parked, known-good Comma 3X with AGNOS 13.1. Export only; never installs anything.
# Captures compiled software and verified model assets, not user data.
SRC=/data/openpilot
DEST="$(mktemp -d /data/forester2025-portable-diagnostics-XXXXXXXX)"
export DEST
export PYTHONPATH=/data/openpilot
MODEL_ROOT=/data/media/0/models

[[ "$(cat /VERSION 2>/dev/null || true)" == "13.1" ]] || { echo "ERROR: Requires AGNOS 13.1"; exit 1; }
[[ -x "$SRC/launch_openpilot.sh" ]] || { echo "ERROR: No installed software"; exit 1; }
[[ -f "$SRC/prebuilt" ]] || { echo "ERROR: prebuilt marker missing"; exit 1; }
[[ -f "$SRC/build.json" ]] || { echo "ERROR: build metadata missing"; exit 1; }
[[ -f "$SRC/LICENSE" && -f "$SRC/LICENSE.md" ]] || { echo "ERROR: upstream licenses missing"; exit 1; }

python3 - <<'PY'
import hashlib, json
from pathlib import Path
from openpilot.common.params import Params
from cereal import car
params=Params()
assert params.get_bool('SubaruStopAndGo'), 'Stock Subaru Stop-and-Go is not enabled'
assert not params.get_bool('SubaruStopAndGoManualParkingBrake'), 'Manual parking brake SNG must be off for this Forester'
saved=params.get('CarParamsPersistent') or params.get('CarParams')
assert saved, 'No cached Forester CarParams available'
with car.CarParams.from_bytes(saved) as cp:
    assert cp.brand == 'subaru' and cp.carFingerprint == 'SUBARU_FORESTER', (
        'Wrong vehicle: ' + cp.brand + ' / ' + cp.carFingerprint
    )
path=Path('/data/openpilot/opendbc/sunnypilot/car/subaru/stop_and_go.py')
source=path.read_bytes()
sha=hashlib.sha1(b'blob '+str(len(source)).encode()+b'\0'+source).hexdigest()
expected='299bff05f17b2f5709a796a7edf47f14affa2653'
assert sha == expected, f'Refusing non-stock Stop-and-Go file: {sha}'
print('Verified original Sunnypilot 2025 Stop-and-Go:', sha)
p=Path('/data/openpilot/system/manager/process_config.py').read_text()
assert 'PythonProcess("updated", "system.updated.updated", only_offroad, enabled=False)' in p, 'Updater freeze not applied yet'
assert 'PythonProcess("models_manager", "sunnypilot.models.manager", only_offroad)' in p, 'Model manager missing'
b=json.loads(Path('/data/openpilot/build.json').read_text())
assert b['openpilot']['version'].lstrip('v')=='2025.002.000', b['openpilot']['version']
print('Packaging source commit:',b['openpilot']['git_commit'])
PY

# Confirm the exact device-tested Diagnostics source and executable before packaging.
python3 - <<'PYDIAG'
import hashlib
from pathlib import Path
root=Path('/data/openpilot')
for rel,expected in {
    'selfdrive/ui/sunnypilot/qt/offroad/settings/settings.cc':'da041c48589216e1c3a82d48e3d81a2beb110b98',
    'selfdrive/ui/sunnypilot/qt/offroad/settings/forester_tpms_status.h':'cf98213d6ee0f0b3410cce36c853239473f66576',
}.items():
    data=(root/rel).read_bytes()
    actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    assert actual==expected, (rel,actual)
ui=(root/'selfdrive/ui/ui').read_bytes()
assert ui.startswith(b'\x7fELF') and b'Battery Voltage' in ui and b'CVT Fluid Temperature' in ui
print('Verified Diagnostics source and executable markers; device runtime verification remains separate.')
PYDIAG
mkdir -p "$DEST"

python3 - <<'PY'
import hashlib,json,urllib.request
from pathlib import Path
url='https://raw.githubusercontent.com/sunnypilot/sunnypilot-models/gh-pages/docs/driving_models_v8.json'
with urllib.request.urlopen(url,timeout=30) as response: catalog=json.load(response)
root=Path('/data/media/0/models')
import os
out=Path(os.environ['DEST'])
required=[]
selected=[]
for short_name in ('SL2','SL3'):
    bundle=next(b for b in catalog['bundles'] if b['short_name']==short_name)
    paths=[]
    valid=True
    for model in bundle['models']:
        for key in ('metadata','artifact'):
            a=model[key]
            p=root/a['file_name']
            if not p.is_file():
                valid=False
                print('NOT CACHED:',p)
                continue
            h=hashlib.sha256()
            with p.open('rb') as f:
                for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
            if h.hexdigest().lower()!=a['download_uri']['sha256'].lower():
                raise SystemExit('ERROR: Invalid model SHA-256 for '+str(p))
            paths.append(a['file_name'])
            print('VERIFIED:',a['file_name'],flush=True)
    if not valid:
        raise SystemExit('ERROR: Required SL2/SL3 bundle must be fully cached first')
    if valid:
        selected.append(short_name)
        required.extend(paths)
(out/'files.txt').write_text(''.join(x+'\n' for x in required))
(out/'model-bundle-SL2.json').write_text(json.dumps(next(b for b in catalog['bundles'] if b['short_name']=='SL2'),indent=2)+'\n')
(out/'catalog-v8.json').write_text(json.dumps(catalog))
(out/'model-selection.json').write_text(json.dumps({'active':'SL2','cached':selected},indent=2)+'\n')
print('MODELS INCLUDED:',', '.join(selected))
PY

echo 'PACKAGING COMPILED SOFTWARE...'
tar -C "$SRC" \
  --exclude='./.git' --exclude='./.git/*' --exclude='./.ssh' --exclude='./.ssh/*' \
  --exclude='./.overlay_init' --exclude='./.overlay_consistent' \
  --exclude='*/__pycache__' --exclude='*/.pytest_cache' \
  --exclude='*.pyc' --exclude='./.sconsign.dblite' \
  -cf - . | gzip -1 > "$DEST/forester-2025-core.tar.gz"

echo 'PACKAGING VERIFIED MODELS...'
tar -C "$MODEL_ROOT" -cf - -T "$DEST/files.txt" | gzip -1 > "$DEST/forester-2025-models.tar.gz"

cd "$DEST"
sha256sum forester-2025-core.tar.gz forester-2025-models.tar.gz > forester-2025-sha256.txt
ls -lh forester-2025-core.tar.gz forester-2025-models.tar.gz
cat forester-2025-sha256.txt
printf '\nPREBUILT EXPORT COMPLETE: %s\n' "$DEST"
