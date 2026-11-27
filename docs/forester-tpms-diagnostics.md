# Forester TPMS diagnostics

Development only; do not install as a validated release.
Base: forester-ultimate-offline-preservation. No changes to driving controls or CAN transmission.

## Data contract
Subaru TSB 05-78-20: https://static.nhtsa.gov/odi/tsbs/2020/MC-10182214-0001.pdf
Decode only a verified per-sensor status byte. The masks are 0x80 low battery, 0x40 malfunction, 0x20 LF response, 0x10 position flag, 0x08 rotation, 0x07 operating mode. Do not interpret the position flag as a wheel identifier. Record registered ID separately from confirmed physical wheel location. Missing, invalid, stale or unmapped data is unknown, not healthy. No percentage battery estimates.

## Transport discovery
Use an existing locally recorded CAN log and compare with dashboard pressures and a Subaru-capable scan tool's per-sensor values, status bytes and IDs. Verify bus/address, payload, scaling, freshness and wheel mapping before wiring a passive decoder. Do not assume SSM diagnostic responses are broadcast. If unavailable passively, investigate supported diagnostic access while parked separately; do not change panda safety rules or transmit during driving.

## Release gates
- Compile UI on intended 2025/AGNOS 13.1 target.
- Verify all decoder masks against known status samples.
- Test missing/stale data and unconfirmed wheel positions.
- Compare actual low battery and malfunction flags with scan tool.
- Confirm normal driving stack unchanged; keep recovery installer and branch untouched.
- Do not label live telemetry supported before validation.

Current state: UI scaffold and compile-time decoder assertions committed; no vehicle transport, no live data, no target compilation verified.

Integration: road-tested source branch receives the diagnostics UI and a read-only peripheralState.voltage subscriber (mV / 1000). TPMS and CVT still lack a validated live source. Voltage UI and device build remain untested. Original source preserved on forester-roadtested-pre-diagnostics.
