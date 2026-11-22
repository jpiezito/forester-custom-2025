#!/usr/bin/env bash
set -euo pipefail

# Run on a parked, known-good Comma 3X with AGNOS 13.1.
# Captures compiled software and verified model assets, not user data.
SRC=/data/openpilot
DEST=/data/forester2025-portable
MODEL_ROOT=/data/media/0/models

[[ "$(cat /VERSION 2>/dev/null || true)" == "13.1" ]] || { echo "ERROR: Requires AGNOS 13.1"; exit 1; }
[[ -x "$SRC/launch_openpilot.sh" ]] || { echo "ERROR: No installed software"; exit 1; }
[[ -f "$SRC/prebuilt" ]] || { echo "ERROR: prebuilt marker missing"; exit 1; }
[[ -f "$SRC/build.json" ]] || { echo "ERROR: build metadata missing"; exit 1; }

python3 - <<'PY'
import json
from pathlib import Path
p=Path('/data/openpilot/system/manager/process_config.py').read_text()
assert 'PythonProcess("updated", "system.updated.updated", only_offroad, enabled=False)' in p, 'Updater freeze not applied yet'
assert 'PythonProcess("models_manager", "sunnypilot.models.manager", only_offroad)' in p, 'Model manager missing'
b=json.loads(Path('/data/openpilot/build.json').read_text())
assert b['openpilot']['version']=='2025.002.000', b['openpilot']['version']
print('Packaging source commit:',b['openpilot']['git_commit'])
PY

mkdir -p "$DEST"

python3 - <<'PY'
import hashlib,json,urllib.request
from pathlib import Path
url='https://raw.githubusercontent.com/sunnypilot/sunnypilot-models/gh-pages/docs/driving_models_v8.json'
with urllib.request.urlopen(url,timeout=30) as response: catalog=json.load(response)
root=Path('/data/media/0/models')
out=Path('/data/forester2025-portable')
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
    if short_name=='SL2' and not valid:
        raise SystemExit('ERROR: Space Lab 2 must be fully cached first')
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
  --exclude='./.git' --exclude='./.git/*' \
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
