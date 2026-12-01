#!/usr/bin/env python3
"""Read-only Forester diagnostic decoder and CAN observation backend.

Sources:
https://pelican.clutch.engineering/cars/subaru/forester/parameters
https://www.scangauge.com/x-gauge-commands/subaru-forester/
TPMS coverage includes 2019-21; CVT response needs vehicle-specific validation.
No CAN transmission, safety changes, or control-loop dependencies here.
"""
import json
import os
import time
from pathlib import Path

STATE = Path("/tmp/forester_diagnostics_live.json")
TPMS = (0x753, 0x1022)
CVT = (0x7E1, 0x1017)
DEFINITIONS = (TPMS, CVT)


def decode(definition, data):
  if definition == TPMS and len(data) == 4:
    # Wire order FL, FR, RR, RL; UI order FL, FR, RL, RR.
    return {"psi": [data[i] / 5.0 for i in (0, 1, 3, 2)]}
  if definition == CVT and len(data) == 1:
    # ScanGauge: F = raw * 9/5 - 58, equivalent to C = raw - 50.
    celsius = data[0] - 50
    return {"raw": data[0], "celsius": celsius,
            "fahrenheit": celsius * 9 / 5 + 32}
  return None


def decode_uds(address, payload):
  for definition in DEFINITIONS:
    tx, did = definition
    prefix = bytes((0x62, did >> 8, did & 255))
    if address == tx + 8 and payload.startswith(prefix):
      value = decode(definition, payload[3:])
      if value is not None:
        return definition, value
  return None


def decode_can(bus, address, frame):
  # Only receive frames from physical CAN buses; ignore sent/rejected echoes.
  if bus not in (0, 1, 2) or not frame or frame[0] >> 4 != 0:
    return None
  length = frame[0] & 15
  if not 4 <= length <= 7 or len(frame) < length + 1:
    return None
  return decode_uds(address, frame[1:1 + length])


def read_query(query, definition):
  """Use an existing supported isolated diagnostic transport.
  query(tx, request, expected_prefix) returns response bytes sans prefix or None.
  This function never changes the hardware mode or opens a CAN publisher.
  """
  if definition not in DEFINITIONS:
    raise ValueError("Unsupported diagnostic definition")
  address, did = definition
  suffix = bytes((did >> 8, did & 255))
  response = query(address, b'\x22' + suffix, b'\x62' + suffix)
  if response is None:
    return None
  value = decode(definition, response)
  return None if value is None else (definition, value)


def record(state, result, now):
  definition, value = result
  name = "tpms" if definition == TPMS else "cvt"
  state[name] = {**value, "sample_monotonic": now,
                 "source": "%03X/%04X" % definition}


def publish(state):
  temporary = STATE.with_suffix(".tmp")
  temporary.write_text(json.dumps(state, allow_nan=False))
  os.replace(temporary, STATE)


def passive_main():
  import cereal.messaging as messaging
  state = {}
  publish(state)
  sock = messaging.sub_sock("can", timeout=100)
  next_publish = 0.0
  while True:
    for event in messaging.drain_sock(sock, wait_for_one=True):
      if not event.valid:
        continue
      for msg in event.can:
        result = decode_can(msg.src, msg.address, bytes(msg.dat))
        if result is not None:
          record(state, result, time.monotonic())
    now = time.monotonic()
    if now >= next_publish:
      publish(state)
      next_publish = now + 1.0


def main():
  passive_main()


if __name__ == "__main__":
  main()
