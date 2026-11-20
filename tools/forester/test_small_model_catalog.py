#!/usr/bin/env python3
"""Validate frozen, offline-compatible 2025-2026 Qualcomm model catalog."""
from datetime import datetime, date
from pathlib import Path
import json
import re
ROOT=Path(__file__).resolve().parents[2]
models=ROOT/'openpilot/sunnypilot/models'
data=json.loads((models/'forester_pinned_qcom_v25.json').read_text())
bundles=data['bundles']
assert len(bundles)==72, f'Expected all 72 official small models, got {len(bundles)}'
assert len({b['ref'] for b in bundles})==72, 'Duplicate model refs'
for b in bundles:
  m=re.search(r'\((\w+) (\d\d), (202[56])\)
  assert m, b['display_name']
  d=datetime.strptime(' '.join(m.groups()),'%B %d %Y').date()
  assert date(2025,1,1)<=d<=date(2026,11,19), b['display_name']
  assert b['runner']=='tinygrad' and b['is_big'] is False
  assert b['minimum_selector_version']=='21'
  assert len(b['models'])==1
  u=b['models'][0]['artifact']['download_uri']
  assert re.fullmatch('[0-9a-f]{64}',u['sha256'])
  assert u['url'].startswith('https://huggingface.co/datasets/sunnypilot/')
expect={'SL2':'d3a0378ae601f61307a53d1173c251ee36c56317',
        'SL3':'659898d553eb68c981036811e1b92f6557d4e494',
        'SC':'da491579b8ea8be37c8f14e79beb1d87ead5dbb6'}
for name,ref in expect.items():
  found=[b for b in bundles if b['short_name']==name]
  assert len(found)==1 and found[0]['ref']==ref, name
f=(models/'fetcher.py').read_text()
assert 'merge_model_catalog(response.json(), source)' in f
assert 'cached_data = merge_model_catalog(cached_data, source)' in f
assert 'from openpilot.sunnypilot.models.forester_catalog import merge_model_catalog' in f
p=(ROOT/'openpilot/system/manager/process_config.py').read_text()
manager_line=next(x for x in p.splitlines() if 'PythonProcess("models_manager",' in x)
assert 'enabled=True' in manager_line
print('PASS: all 72 QCOM models (2025-01-01..2026-11-19), offline catalog, local manager')
,b['display_name'])
  assert m, b['display_name']
  d=datetime.strptime(' '.join(m.groups()),'%B %d %Y').date()
  assert date(2025,1,1)<=d<=date(2026,11,19), b['display_name']
  assert b['runner']=='tinygrad' and b['is_big'] is False
  assert b['minimum_selector_version']=='21'
  assert len(b['models'])==1
  u=b['models'][0]['artifact']['download_uri']
  assert re.fullmatch('[0-9a-f]{64}',u['sha256'])
  assert u['url'].startswith('https://huggingface.co/datasets/sunnypilot/')
expect={'SL2':'d3a0378ae601f61307a53d1173c251ee36c56317',
        'SL3':'659898d553eb68c981036811e1b92f6557d4e494',
        'SC':'da491579b8ea8be37c8f14e79beb1d87ead5dbb6'}
for name,ref in expect.items():
  found=[b for b in bundles if b['short_name']==name]
  assert len(found)==1 and found[0]['ref']==ref, name
f=(models/'fetcher.py').read_text()
assert 'merge_model_catalog(response.json(), source)' in f
assert 'cached_data = merge_model_catalog(cached_data, source)' in f
assert 'from openpilot.sunnypilot.models.forester_catalog import merge_model_catalog' in f
p=(ROOT/'openpilot/system/manager/process_config.py').read_text()
manager_line=next(x for x in p.splitlines() if 'PythonProcess("models_manager",' in x)
assert 'enabled=True' in manager_line
print('PASS: all 72 QCOM models (2025-01-01..2026-11-19), offline catalog, local manager')
