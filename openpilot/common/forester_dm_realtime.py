"""CPU-affinity selection shared by original 2025 driver-monitoring daemons.

The AGNOS process cpuset can exclude historically hardcoded core numbers.
Changing CPU affinity must never change the driver-monitoring model, its
warnings, or its disengagement/lockout enforcement.
"""
from __future__ import annotations

import os
from collections.abc import Iterable


def select_permitted_cores(preferred: Iterable[int], allowed: Iterable[int], *, single: bool = False) -> list[int]:
  allowed_set = set(allowed)
  if not allowed_set:
    raise RuntimeError("2025 DM: no CPU cores permitted by the OS")
  selected = sorted(set(preferred) & allowed_set)
  if not selected:
    # For model inference the original preferred core is 7; use the highest
    # remaining one instead of asking Linux to schedule an invalid CPU.
    selected = [max(allowed_set)] if single else sorted(allowed_set)
  if single:
    return [selected[-1]]
  return selected


def configure_2025_dm_realtime(preferred: Iterable[int], *, single: bool = False, priority: int = 5) -> list[int]:
  from openpilot.common.realtime import config_realtime_process

  requested = list(preferred)
  permitted = os.sched_getaffinity(0)
  selected = select_permitted_cores(requested, permitted, single=single)
  # Keep the exact original FIFO scheduling priority and use a valid cpuset.
  config_realtime_process(selected, priority)
  return selected
