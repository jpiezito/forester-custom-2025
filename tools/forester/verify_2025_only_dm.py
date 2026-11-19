#!/usr/bin/env python3
"""Release gate: a Forester TIZI build may contain ONLY 2025.002.000 DM.

This checks the active neural and monitoring daemon entrypoints and proves
the 2026 DM classifier and policy have been REMOVED, not merely unselected.
It never deletes warning events or disengagement/lockout handling in
selfdrived, which continue to render ORIGINAL 2025 DM events.

Source gate can pass before QCOM compilation. --require-qcom-smoke is the
artifact gate and refuses to build without a verified real-device binary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "integration/2025dm/models/dmonitoring_model.onnx"
COMPILED = ROOT / "integration/2025dm/compiled/dmonitoring_model_2025_tizi_tinygrad.pkl"
SMOKE = ROOT / "integration/2025dm/compiled/forester_2025_qcom_smoke.json"
SHA_2025 = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"


def sha256(path: Path) -> str:
  digest = hashlib.sha256()
  with path.open("rb") as fh:
    for data in iter(lambda: fh.read(1024 * 1024), b""):
      digest.update(data)
  return digest.hexdigest()


def verify_2025_only(*, require_qcom_smoke: bool = False, root: Path = ROOT) -> dict:
  monitor = root / "openpilot/selfdrive/monitoring/dmonitoringd.py"
  modeld = root / "openpilot/selfdrive/modeld/dmonitoringmodeld.py"
  old_policy = root / "openpilot/selfdrive/monitoring/forester_2025_policy.py"
  old_model_runner = root / "openpilot/selfdrive/modeld/forester_2025_tizi_runtime.py"
  source = root / "integration/2025dm/models/dmonitoring_model.onnx"
  current_policy = root / "openpilot/selfdrive/monitoring/policy.py"
  current_network = root / "openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl"
  model_binary = root / "integration/2025dm/compiled/dmonitoring_model_2025_tizi_tinygrad.pkl"
  smoke_report = root / "integration/2025dm/compiled/forester_2025_qcom_smoke.json"

  if current_policy.exists() or current_network.exists():
    raise ValueError("2026 DM policy or neural model still present: NOT a 2025-only build")
  if (root / "openpilot/selfdrive/monitoring/test_monitoring.py").exists():
    raise ValueError("Retired 2026 DM policy tests were restored into the exclusive branch")
  # Audit executable monitoring entrypoints and their original-policy adapter.
  # The 2026 cereal/UI transport is retained only to deliver 2025 events;
  # it is not allowed to make independent monitoring policy decisions.
  forbidden_active = (
    "from openpilot.selfdrive.monitoring.policy import",
    "selfdrive.monitoring.policy.DriverMonitoring",
    "_VISION_POLICY_ALERT_3_TIMEOUT",
    "_WHEELTOUCH_POLICY_ALERT_3_TIMEOUT",
    "forester_red_streak_frames",
  )
  for file in (monitor, modeld, old_policy,
               root / "openpilot/selfdrive/monitoring/forester_2025_schema_adapter.py"):
    src = file.read_text()
    for token in forbidden_active:
      if token in src:
        raise ValueError(f"2026 DM implementation reference in {file.relative_to(root)}: {token}")
  adapter_src = (root / "openpilot/selfdrive/monitoring/forester_2025_schema_adapter.py").read_text()
  if '"noResponseForceDecel": False,' not in adapter_src:
    raise ValueError("2026 deceleration policy was reintroduced in the original 2025 adapter")
  if not monitor.is_file() or not modeld.is_file():
    raise ValueError("Original 2025 monitor/model entrypoints are missing")

  monitor_code = monitor.read_text()
  modeld_code = modeld.read_text()
  if "from openpilot.selfdrive.monitoring.forester_2025_policy import DriverMonitoring" not in monitor_code:
    raise ValueError("Active monitoring daemon does NOT use original 2025 policy")
  if "from openpilot.selfdrive.modeld.forester_2025_tizi_runtime import Original2025DMModelState" not in modeld_code:
    raise ValueError("Active model daemon does NOT use original 2025 neural runtime")
  for content in (monitor_code, modeld_code):
    if "from openpilot.selfdrive.monitoring.policy import DriverMonitoring" in content:
      raise ValueError("Stock 2026 monitoring policy import detected")
    if "from openpilot.selfdrive.modeld.dmonitoringmodeld" in content:
      raise ValueError("Stock 2026 monitoring model import detected")
  if not old_policy.is_file() or not old_model_runner.is_file():
    raise ValueError("Preserved original 2025 monitoring implementation is missing")
  if not source.is_file() or source.stat().st_size != 7196502 or sha256(source) != SHA_2025:
    raise ValueError("Original 2025 ONNX is absent or fails provenance check")
  if 'AGNOS_VERSION="19.9"' not in (root / "launch_env.sh").read_text():
    raise ValueError("This 2025-only branch must target AGNOS 19.9")

  report = {
    "device": "tizi",
    "agnos": "19.9",
    "active_monitoring_policy": "Sunnypilot v2025.002.000",
    "active_monitoring_model": "Original Sunnypilot 2025 ONNX, separately compiled for QCOM",
    "original_2025_onnx_sha256": SHA_2025,
    "2026_monitoring_policy_removed": True,
    "2026_monitoring_model_removed": True,
    "2026_monitoring_tests_removed": True,
    "2026_red_alert_timer_absent": True,
    "2025_model_compiled_and_smoke_tested": False,
  }

  if require_qcom_smoke:
    if not model_binary.is_file() or model_binary.stat().st_size < 1000:
      raise ValueError("Original 2025 TIZI-compiled neural model missing; blocking release")
    if not smoke_report.is_file():
      raise ValueError("Original 2025 QCOM model smoke report missing; blocking release")
    result = json.loads(smoke_report.read_text())
    actual_sha = sha256(model_binary)
    if (result.get("device") != "tizi" or
        result.get("agnos") != "19.9" or
        result.get("original_model_sha256") != SHA_2025 or
        result.get("qcom_compiled_sha256") != actual_sha or
        len(result.get("synthetic_qcom_results", [])) != 3 or
        not all(x.get("modern_driver_state_compatible") is True and
                x.get("output_count") == 596 for x in result["synthetic_qcom_results"])):
      raise ValueError("Original 2025 QCOM smoke report does not match compiled binary")
    report["2025_model_compiled_and_smoke_tested"] = True
    report["qcom_compiled_sha256"] = actual_sha
  return report


def main():
  parser = argparse.ArgumentParser()
  parser.add_argument("--require-qcom-smoke", action="store_true")
  args = parser.parse_args()
  print(json.dumps(verify_2025_only(require_qcom_smoke=args.require_qcom_smoke), indent=2))


if __name__ == "__main__":
  main()
