#!/usr/bin/env python3
"""Explicit diagnostic-only probe; never auto-started by the driving stack.

Run only in an isolated, stationary diagnostic session with exclusive access
to the diagnostic adapter. Uses Panda's existing ELM327 diagnostic mode,
not a modification to its safety firmware or Subaru control messages.
"""
import argparse
import json
import time
from pathlib import Path

from openpilot.selfdrive.car.forester_diagnostics import (
  TPMS, CVT, DEFINITIONS, read_query, record, publish,
)


def ensure_isolated():
  # This is a fail-closed precondition, not a way to stop driving processes.
  names = {"manager", "manager.py", "system.manager.manager", "pandad",
           "selfdrive.pandad.pandad", "_pandad", "card", "selfdrive.car.card",
           "controlsd", "selfdrive.controls.controlsd", "selfdrived",
           "selfdrive.selfdrived.selfdrived", "launch_openpilot.sh",
           "launch_chffrplus.sh", "forester_diagnostics"}
  for proc in Path("/proc").glob("[0-9]*/cmdline"):
    try:
      args = proc.read_bytes().decode(errors="replace").split("\0")
    except (FileNotFoundError, ProcessLookupError):
      continue
    if any(a.rsplit("/", 1)[-1] in names for a in args):
      raise RuntimeError("Normal vehicle stack is running; diagnostic probe refused")


def query_adapter(panda, bus, iso_cls, can_data, guard):
  allowed = {(addr, bytes((0x22, did >> 8, did & 255))) for addr, did in DEFINITIONS}

  def recv(wait_for_one=False):
    frames = panda.can_recv()
    if wait_for_one and not frames:
      time.sleep(0.005)
    return [[can_data(a, bytes(d), b) for a, d, b in frames]]

  def query(address, request, response):
    if (address, request) not in allowed or response != b'\x62' + request[1:]:
      raise ValueError("Unsupported request")
    guard()

    def send(frames):
      guard()
      for frame in frames:
        # Both expected replies fit a single ISO-TP frame. Do not allow
        # other requests, ECU writes, session changes, or arbitrary frames.
        if (frame.address != address or frame.src != bus or len(frame.dat) != 8
            or frame.dat[:4] != b'\x03' + request):
          raise ValueError("Unexpected transmit frame")
      panda.can_send_many([(f.address, f.dat, f.src) for f in frames])

    iso = iso_cls(send, recv, bus, [address], [request], [response])
    return iso.get_data(0.25, total_timeout=0.75).get((address, None))

  return query


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--isolated-parked", action="store_true",
                      help="Confirm vehicle is stationary and normal stack is not running")
  parser.add_argument("--seconds", type=int, default=15, choices=range(1, 61),
                      metavar="1..60")
  args = parser.parse_args()
  if not args.isolated_parked:
    parser.error("Requires an explicitly isolated, parked diagnostic session")
  ensure_isolated()

  from panda import Panda
  from opendbc.car.structs import CarParams
  from opendbc.car.can_definitions import CanData
  from opendbc.car.isotp_parallel_query import IsoTpParallelQuery

  modes = CarParams.SafetyModel
  with Panda(disable_checks=False, cli=False) as panda:
    health = panda.health()
    # Do not take over a vehicle-control mode, even if currently disengaged.
    if health["controls_allowed"] or health["safety_mode"] not in (modes.silent, modes.noOutput, modes.elm327):
      raise RuntimeError("Adapter is not in an isolated diagnostic-compatible mode")
    try:
      # The existing Subaru firmware queries use the OBD-multiplexed bus.
      panda.set_safety_mode(modes.elm327, 0)
      panda.send_heartbeat(False, False)

      def guard():
        ensure_isolated()
        health = panda.health()
        if health["controls_allowed"] or health["safety_mode"] != modes.elm327:
          raise RuntimeError("Diagnostic mode lost")
        panda.send_heartbeat(False, False)

      query = query_adapter(panda, 1, IsoTpParallelQuery, CanData, guard)
      end = time.monotonic() + args.seconds
      next_tpms = 0.0
      state = {}
      publish(state)
      while time.monotonic() < end:
        if time.monotonic() >= next_tpms:
          result = read_query(query, TPMS)
          if result is not None:
            state.pop("tpms_error", None)
            record(state, result, time.monotonic())
          else:
            state.pop("tpms", None)
            state["tpms_error"] = "No valid response"
          next_tpms = time.monotonic() + 15.0
        result = read_query(query, CVT)
        if result is not None:
          state.pop("cvt_error", None)
          record(state, result, time.monotonic())
        else:
          state.pop("cvt", None)
          state["cvt_error"] = "No valid response"
        publish(state)
        print(json.dumps(state), flush=True)
        time.sleep(1.0)
    finally:
      # Leave transmit-disabled mode; normal startup configures its own mode.
      try:
        panda.set_safety_mode(modes.noOutput)
      finally:
        publish({})


if __name__ == "__main__":
  main()
