#!/usr/bin/env python3
"""Offline 2019-21 Forester EyeSight standstill clearance regression check.

This is an acceptance check, NOT a braking controller or a runtime setting.
Uses factory ES_Distance (0x221) on camera bus 2, not the vision lead estimate.
Close_Distance is capped at 5 m; actual bumper clearance needs independent verification.
"""
import argparse
import math
from collections import deque

MIN_STOP_CLEARANCE_M = 4.5


def classify(gaps, minimum=MIN_STOP_CLEARANCE_M):
  if not gaps:
    return 2, None
  observed = min(gaps)
  return int(observed < minimum), observed


def clearance_samples(events, start=0.0, end=60.0):
  origin = None
  speed = standstill = hold = None
  car_time = hold_time = None
  for event in events:
    kind = event.which()
    now = event.logMonoTime / 1e9
    if kind == "carState":
      if origin is None:
        origin = now
      if event.valid and event.carState.canValid:
        speed = event.carState.vEgo
        standstill = event.carState.standstill
        car_time = now
      else:
        speed = standstill = None
    if origin is None or kind != "can" or not event.valid:
      continue
    t = now - origin
    # Do not reuse stale vehicle or hold state across CAN dropouts.
    for frame in event.can:
      if frame.src != 2 or len(frame.dat) != 8:
        continue
      d = bytes(frame.dat)
      if frame.address == 0x222:
        hold = bool(d[3] & 0x80)
        hold_time = now
      elif frame.address == 0x221 and start <= t <= end:
        if (car_time is None or hold_time is None or
            not 0 <= now - car_time <= 0.2 or not 0 <= now - hold_time <= 0.2):
          continue
        if speed is not None and d[4] & 1:
          yield t, d[5] * 0.019607, speed, bool(standstill and abs(speed) < 0.1 and hold)


def evaluate_stops(samples, minimum=MIN_STOP_CLEARANCE_M):
  """Assess a stop and its preceding five seconds; never issue vehicle commands."""
  history = deque()
  stops = []
  previous_hold = False
  for t, gap, speed, hold in samples:
    history.append((t, gap, speed))
    while history and history[0][0] < t - 5.0:
      history.popleft()
    if hold and not previous_hold:
      approach = [(ts, g, v) for ts, g, v in history if 0.1 < v <= 1.34112]
      violations = [(ts, g, v) for ts, g, v in approach if g < minimum]
      stops.append({"hold_time": t, "hold_gap": gap,
                    "approach_min_gap": min((g for _, g, _ in approach), default=None),
                    "creep_samples": len(violations),
                    "passed": gap >= minimum and not violations})
    previous_hold = hold
  return stops


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("rlog", help="Local full-rate rlog file for a Forester segment")
  parser.add_argument("--start", type=float, default=0)
  parser.add_argument("--end", type=float, default=60)
  parser.add_argument("--minimum", type=float, default=MIN_STOP_CLEARANCE_M)
  args = parser.parse_args()
  if not math.isfinite(args.minimum) or not 0 < args.minimum <= 4.99:
    parser.error("minimum must be above 0 and at most 4.99 m (signal range)")
  if not 0 <= args.start < args.end:
    parser.error("invalid time window")
  from openpilot.tools.lib.logreader import LogReader
  samples = list(clearance_samples(LogReader(args.rlog), args.start, args.end))
  stops = evaluate_stops(samples, args.minimum)
  if not stops:
    print("INCONCLUSIVE: no fresh factory hold transitions with a tracked lead")
    return 2
  for stop in stops:
    print(stop)
  return int(not all(stop["passed"] for stop in stops))


if __name__ == "__main__":
  raise SystemExit(main())
