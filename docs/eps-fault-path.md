# EPS fault recovery trace — 2019 Subaru Forester

**Status: source analysis and staging only. Not validated for vehicle use.**

## Pinned references
- Sunnypilot 2025: `sunnypilot/sunnypilot@4962753e47d58f6c86fc284710b6a444ae45788f`.
- Historical OpenDBC: `sunnypilot/opendbc@c7126f8ba620eb06fe345013081e97503331bbe1`.
- mpurnell1 OpenDBC donor snapshot: `mpurnell1/opendbc@c08d4d86d81048447ce0e2dbe1f50745adce096e`.
- mpurnell1 Sunnypilot `subaru-quiet`: `957f5ec85520e874cf318a55a6e88181caa35beb`.
- The donor OpenDBC snapshot is a confirmed branch commit, **not yet verified as the gitlink pinned by the matching subaru-quiet parent commit**.

## Source-level steering sequence

1. `opendbc/car/subaru/values.py` marks `SUBARU_FORESTER` (2019–21) with `SubaruFlags.STEER_RATE_LIMITED`.
2. `opendbc/car/subaru/carstate.py` reads VDC steering angle from `Brake_Pressure_L_R` and speed from `Brake_Pedal`. At speed below 50 km/h, angle at or beyond 88° and torque below 120 trigger `high_angle_cut`. The latch clears below 84° or once speed is outside that gate. A real EPS `Steer_Warning` is still reported independently.
3. `CarState.steerFaultTemporary` becomes true for a real EPS warning **or** that high-angle cut.
4. Both 2025 and newer `controlsd.py` compute `CC.latActive` with `not CS.steerFaultTemporary` and `not CS.steerFaultPermanent`; the 2025 code resets its lateral controller when inactive.
5. The donor `carcontroller.py` has the *same Git blob* as historical 2025 OpenDBC. Its existing 25°/s steering-rate check and seven-frame request-avoidance remain, alongside driver-torque limits. The newer high-angle behavior comes primarily from the **vehicle-state/safety integration**, not a new controller implementation.
6. `opendbc/safety/modes/subaru.h` retains Panda-side steering request and torque safety checks. Safety source and generated firmware must match and pass their tests.
7. `openpilot/selfdrive/controls/lib/desire_helper.py` in mpurnell1's newer fork preserves the turn-signal state during a temporary fault to avoid re-arming a lane change during steering handback. The minimal corresponding change is staged against `2025/selfdrive/controls/lib/desire_helper.py`.

## Other Subaru dependencies

The donor differs from historical 2025 in `carstate.py`, `interface.py`, `values.py`, `fingerprints.py`, `subarucan.py`, `subarucan_ext.py`, Panda safety headers, and tests. Four Subaru DBC generator files also differ and are included in the pinned donor staging set, including `_subaru_global.dbc`. The VDC angle signal exists in both generations, but other signals changed.

## Files and verification

- `integration/donor/`: pinned source snapshots for review, **not active install paths**.
- `integration/legacy-overlay/selfdrive/controls/lib/desire_helper.py`: 2025-layout handback adaptation.
- `integration/sources.json`: immutable source commit and Git blob SHA metadata.
- `tools/prepare_2025_subaru_tree.py`: dry-run-first, commit-checking source assembler. Requires a **clean 2025 Git checkout with the pinned 2025 OpenDBC submodule populated**.
- `tests/test_integration_sources.py` and `.github/workflows/source-integrity.yml`: syntax/integrity checks only.

Local review of the source ZIPs confirms donor Python parses and the steering guard/handback expressions are present. Full project imports, CAN DBC generation, Panda safety tests, 2025 compatibility, driving replay, and on-device behavior are **not yet validated**. GitHub Actions execution status is not yet confirmed.

## Next gate

Obtain full historical checkout/submodules, run the assembly tool in dry-run mode, apply to an expendable Git worktree, verify DBC generation and Python imports, and run unit/Panda safety tests. Keep the 2025 monitoring code and models unmodified. Do not deploy or label a prebuilt as ready until controller-to-safety consistency and actual integration tests pass.
