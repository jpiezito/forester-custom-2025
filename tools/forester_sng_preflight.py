#!/usr/bin/env python3
"""Read-only Subaru Stop-and-Go preflight by default.

Use --enable only on a parked 2019 Subaru Forester using the standard electric
parking brake. This sets Sunnypilot's STOCK Stop-and-Go toggle; it does not
modify CAN injection, driver monitoring, or steering limits.
"""
import argparse
from openpilot.common.params import Params
from opendbc.car.subaru.values import SubaruFlags
from opendbc.sunnypilot.car.subaru.values_ext import SubaruFlagsSP, SubaruSafetyFlagsSP


def inspect(params, enable=False):
  from cereal import car, custom

  car_data = params.get("CarParamsPersistent") or params.get("CarParams")
  if not car_data:
    raise RuntimeError("CarParams unavailable. Drive once then run this while parked.")

  # cereal's from_bytes is a context manager; the decoded values must be
  # inspected while it is open, rather than reading the context manager itself.
  with car.CarParams.from_bytes(car_data) as cp:
    if cp.brand != "subaru" or "FORESTER" not in cp.carFingerprint.upper():
      raise RuntimeError(f"Not a cached Subaru Forester: {cp.brand} / {cp.carFingerprint}")
    if cp.flags & (SubaruFlags.GLOBAL_GEN2 | SubaruFlags.HYBRID | SubaruFlags.PREGLOBAL):
      raise RuntimeError("This helper only supports the 2019-21 global Forester with EPB.")

    print("=== SUNNYPILOT 2025 FORESTER STOP-AND-GO PREFLIGHT ===")
    print("Detected vehicle:", cp.carFingerprint)
    print("Stop and Go setting:", params.get_bool("SubaruStopAndGo"))
    print("Manual parking brake setting:", params.get_bool("SubaruStopAndGoManualParkingBrake"))
    print("CarParams.autoResumeSng:", cp.autoResumeSng)
    print("CarParams.openpilotLongitudinalControl:", cp.openpilotLongitudinalControl)

  sp_data = params.get("CarParamsSP") or params.get("CarParamsSPCache")
  if sp_data:
    with custom.CarParamsSP.from_bytes(sp_data) as sp:
      print("Cached controller SNG enabled:", bool(sp.flags & SubaruFlagsSP.STOP_AND_GO))
      print("Cached manual-brake SNG enabled:", bool(sp.flags & SubaruFlagsSP.STOP_AND_GO_MANUAL_PARKING_BRAKE))
      print("Cached panda SNG safety flag:", bool(sp.safetyParam & SubaruSafetyFlagsSP.STOP_AND_GO))
  else:
    print("Cached controller parameters: currently unavailable; cannot verify active flags")

  if enable:
    params.put_bool("SubaruStopAndGo", True)
    params.put_bool("SubaruStopAndGoManualParkingBrake", False)
    print("Stock SubaruStopAndGo set ON, manual-parking-brake mode OFF.")
    print("Restart while parked to regenerate car parameters.")
    print("This does not verify on-road automatic resume.")
  elif not params.get_bool("SubaruStopAndGo"):
    print("DIAGNOSIS: SNG is disabled at the persistent configuration level.")
    print("Run with --enable (while parked) or turn on Settings > Vehicle > Stop and Go.")
  elif params.get_bool("SubaruStopAndGoManualParkingBrake"):
    print("DIAGNOSIS: Manual parking brake mode is selected for this EPB Forester.")
  else:
    print("SNG setting is ON. If it still does not resume, inspect runtime gating.")
    print("Gates: CC.enabled, hudControl.leadVisible, car standstill, Close_Distance")
    print("       between 3.0 and 4.5 meters AND rising. No CAN actuation modified.")


if __name__ == "__main__":
  parser = argparse.ArgumentParser()
  parser.add_argument("--enable", action="store_true", help="Enable stock SNG mode and turn off manual handbrake mode")
  args = parser.parse_args()
  inspect(Params(), enable=args.enable)
