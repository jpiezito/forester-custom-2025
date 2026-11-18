# Subaru Stop-and-Go verification — November 18, 2026

## Conclusion

**Preserved in source; operational behavior on the 2019 Forester not yet verified.** The complete pinned `stop_and_go.py` implementation in `mpurnell1/opendbc@c08d4d86d81048447ce0e2dbe1f50745adce096e` has the exact same Git blob `299bff05f17b2f5709a796a7edf47f14affa2653` as the historical 2025 OpenDBC `c7126f8ba620eb06fe345013081e97503331bbe1`. The Subaru controller is also unchanged and explicitly invokes `SnGCarController.create_stop_and_go`. The donor `carstate.py` still invokes `SnGCarState.update`.

## Resume behavior retained

- When disabled, `create_stop_and_go` emits no additional CAN messages.
- Electric parking brake mode detects increasing lead-car distance inside a configured distance band and produces a bounded sequence of synthetic resume pulses.
- Manual-parking-brake mode uses a timed standstill-hold interval; pre-global timing is different from global timing.
- Resume initiation requires controls enabled and a visible lead.
- The 2025 Qt interface already exposes both toggles, `SubaruStopAndGo` and `SubaruStopAndGoManualParkingBrake`.
- Donor `SubaruFlagsSP` includes both flags; `SubaruSafetyFlagsSP.STOP_AND_GO` enables the matching Panda safety-parameter bit.
- Donor `safety/modes/subaru.h` contains SnG-specific TX-message allowlists. This was inspected statically, **not tested by executing Panda safety firmware**.

## Compatibility adjustment

The 2025 `opendbc/sunnypilot/car/interfaces.py` implementation required both SnG parameter keys to exist. The overlay under `integration/legacy-overlay/opendbc_repo/` updates just those two reads to donor-style `params_dict.get(..., 0)`; when a key is absent, SnG remains disabled rather than raising `KeyError`. All other 2025 interface logic is preserved.

## Regression coverage

`tests/test_subaru_sng.py` executes the **actual pinned** SnG controller class bodies with stub CAN dependencies. It covers disabled behavior, EPB lead-distance trigger and pulse reset, missing lead/disabled controls, manual brake and pre-global timing, initializer defaults/flag propagation, and static wiring/allowlist checks.

A smaller five-case version of the isolated behavioral tests passed locally on the uploaded donor source archive. GitHub Actions now includes the expanded suite, but **a successful remote CI run has not yet been verified**.

## Next integration step

`.github/workflows/assemble-legacy-source.yml` clones the exact 2025 Sunnypilot tag into a disposable runner workspace, initializes its pinned OpenDBC submodule, runs the regression suite, applies the donor overlays using `tools/prepare_2025_subaru_tree.py`, and emits reviewable 2025-app and OpenDBC patches if the checks pass.

**Not a car-ready release.** Remaining gates include DBC generation, Panda safety tests with SnG on/off, simulated or replayed CAN traffic, driver-monitoring checks, and on-device stationary testing before road use.
