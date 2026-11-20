#!/usr/bin/env python3
"""Exclusive Sunnypilot 2025.002.000 driver-monitoring policy entrypoint.

The original 2025 monitoring thresholds, red warning conditions, duration
accounting and ignition-cycle lockout rules live in forester_2025_policy.py.
The 2026 Cap'n Proto driverMonitoringState transport only carries these
historical alerts to the existing display and disengagement machinery.

NEVER import or fall back to 2026 monitoring.policy.DriverMonitoring.
The independent original-2025 neural model must publish driverStateV2 first.
Do not install this branch until full TIZI on-device validation is complete.
"""
import openpilot.cereal.messaging as messaging
from openpilot.common.params import Params
from openpilot.common.forester_dm_realtime import configure_2025_dm_realtime
from openpilot.selfdrive.monitoring.forester_2025_policy import DriverMonitoring


def dmonitoringd_thread():
  # Preserve real-time priority while respecting the active AGNOS CPU cpuset.
  configure_2025_dm_realtime([0, 1, 2, 3])

  params = Params()
  pm = messaging.PubMaster(["driverMonitoringState"])
  sm = messaging.SubMaster([
    "driverStateV2", "extrinsicsCalibration", "carState", "selfdriveState",
    "modelV2", "carControl",
  ], poll="driverStateV2")

  dm = DriverMonitoring(rhd_saved=params.get_bool("IsRhdDetected"),
                        always_on=params.get_bool("AlwaysOnDM"))

  while True:
    sm.update()
    if not sm.updated["driverStateV2"]:
      continue

    # Historical 2025 does not consume the newer 2026 phone/sleep models.
    # Invalid original neural output must never be accepted as good DM data.
    valid = sm.all_checks()
    if valid:
      dm.run_step(sm)

    pm.send("driverMonitoringState", dm.get_state_packet(valid=valid))

    if sm["driverStateV2"].frameId % 40 == 1:
      dm.always_on = params.get_bool("AlwaysOnDM")

    if (sm["driverStateV2"].frameId % 6000 == 0 and
        dm.wheelpos_learner.filtered_stat.n > dm.settings._WHEELPOS_FILTER_MIN_COUNT and
        dm.wheel_on_right == (dm.wheelpos_learner.filtered_stat.M > dm.settings._WHEELPOS_THRESHOLD)):
      params.put_bool("IsRhdDetected", dm.wheel_on_right)


def main():
  dmonitoringd_thread()


if __name__ == "__main__":
  main()
