"""Translate original 2025.002.000 DM state into 2026 DriverMonitoringState.

The 2025 attention/lockout policy is authoritative. This module only maps the
old policy's completed events to the modern cereal message. It must not modify
the 2025 awareness timers or lockout thresholds. Kept inactive until the old
model and event logic are ported and tested on actual Comma 3X hardware.
"""
from __future__ import annotations

from collections.abc import Collection

_RED = {"driverDistracted", "driverUnresponsive"}
_ORANGE = {"promptDriverDistracted", "promptDriverUnresponsive"}
_GREEN = {"preDriverDistracted", "preDriverUnresponsive"}
_LOCKOUT = "tooDistracted"
_KNOWN = _RED | _ORANGE | _GREEN | {_LOCKOUT}

def _percent(fraction: float) -> int:
  return int(max(0, min(100, round(100 * fraction))))

def translate_legacy_2025(dm, events: Collection[str]) -> dict:
  """Return a 2026 schema-shaped mapping, with explicit 2025 alert semantics.

  Events are old 2025 identifiers, e.g. 'promptDriverDistracted'; they are
  NEVER confused with modern cereal Enum values.
  """
  events = set(events)
  unknown = events - _KNOWN
  if unknown:
    raise ValueError(f"Unrecognized historical DM events: {sorted(unknown)!r}")
  if events & _RED:
    level = 3
  elif events & _ORANGE:
    level = 2
  elif events & _GREEN:
    level = 1
  else:
    level = 0
  # Preserve historical 2025 terminal-alert lockouts. A missing lockout is
  # not inferred from alertLevel; it comes from the actual 2025 state.
  lockout = bool(dm.too_distracted)
  always_on_lockout = bool(dm.always_on and dm.awareness <= dm.threshold_prompt)
  if _LOCKOUT in events and not (lockout or always_on_lockout):
    raise ValueError("2025 tooDistracted event without matching policy lockout state")
  if level == 3 and dm.awareness > 0:
    raise ValueError("2025 terminal alert without zero awareness")
  active = bool(dm.active_monitoring_mode)
  # The shared transport selects the UI warning label via activePolicy.
  # During an alert, carry the ORIGINAL 2025 event's distracted/unresponsive
  # classification exactly, instead of letting 2026 infer it from policy mode.
  legacy_distracted = any(x.endswith("Distracted") for x in events)
  legacy_unresponsive = any(x.endswith("Unresponsive") for x in events)
  if legacy_distracted and legacy_unresponsive:
    raise ValueError("Contradictory original 2025 distracted/unresponsive alerts")
  alert_transport_policy = 0 if legacy_unresponsive else (1 if legacy_distracted else (1 if active else 0))
  step = float(dm.step_change)
  pose_stats = dm.pose
  wheel_stats = dm.wheelpos_learner.filtered_stat

  return {
    "lockout": lockout,
    "lockoutCount": min(127, int(dm.terminal_alert_cnt)),
    "lockoutMinutesRemaining": 0,  # 2025 resets on ignition, not timed 2026 lockout
    "alert3Count": min(127, int(dm.terminal_alert_cnt)),
    "noResponseCount": 0,
    # This wire-format field has no equivalent in the original 2025 policy.
    # Do not invent any 2026-specific red-alert timing or deceleration rule.
    # The original 2025 red events still require disengagement, and original
    # terminal_time / terminal_alert_cnt continue to govern 2025 lockouts.
    "noResponseForceDecel": False,
    "alwaysOn": bool(dm.always_on),
    "alwaysOnLockout": always_on_lockout,
    "alertLevel": level,
    "activePolicy": alert_transport_policy,  # transport labels the ORIGINAL 2025 warning type
    "isRHD": bool(dm.wheel_on_right),
    "rhdCalibration": {
      "calibratedPercent": _percent(wheel_stats.n / max(1, dm.settings._WHEELPOS_FILTER_MIN_COUNT)),
      "offset": float(wheel_stats.M),
    },
    "visionPolicyState": {
      "awarenessPercent": _percent(dm.awareness_active),
      "awarenessStep": step if active else 0.,
      "isDistracted": bool(dm.driver_distracted),
      "distractedTypes": {
        "pose": 1 in dm.distracted_types,
        "eye": 2 in dm.distracted_types,
        "phone": False,  # 2025 model uses generic E2E; do not invent phone scores
        "sleep": False,
      },
      "faceDetected": bool(dm.face_detected),
      "pose": {
        "pitch": float(pose_stats.pitch),
        "yaw": float(pose_stats.yaw),
        "calibrated": bool(pose_stats.calibrated),
        "pitchCalib": {
          "calibratedPercent": _percent(pose_stats.pitch_offseter.filtered_stat.n / max(1, dm.settings._POSE_OFFSET_MIN_COUNT)),
          "offset": float(pose_stats.pitch_offseter.filtered_stat.M),
        },
        "yawCalib": {
          "calibratedPercent": _percent(pose_stats.yaw_offseter.filtered_stat.n / max(1, dm.settings._POSE_OFFSET_MIN_COUNT)),
          "offset": float(pose_stats.yaw_offseter.filtered_stat.M),
        },
        "uncertainty": max(float(pose_stats.pitch_std), float(pose_stats.yaw_std)),
      },
      "wheeltouchFallbackPercent": _percent(dm.hi_stds / max(1, dm.settings._HI_STD_FALLBACK_TIME)),
      "uncertainOffroadAlertPercent": 0,  # 2025 has no corresponding cumulative uncertainty alert
    },
    "wheeltouchPolicyState": {
      "awarenessPercent": _percent(dm.awareness_passive),
      "awarenessStep": step if not active else 0.,
      "driverInteracting": False,  # 2025 doesn't publish this state
    },
  }
