# Future Comma Four (MICI) migration — separate from Comma 3X

**Hardware codenames:** `tici` = comma three, `tizi` = comma 3X, `mici` = comma four. (The name is MICI, not MIZI.) The historical Sunnypilot source already recognizes these device-tree strings in `system/hardware/tici/hardware.py`, but merely recognizing `comma mici` does **not** make the 2025 runtime installable there.

## Branches and invariant

- `forester-frozen-candidate` remains the independently owned **TIZI / Comma 3X** candidate on AGNOS 13.1.
- `forester-mici-port` is a separate source branch holding an **incomplete future MICI port**. It keeps the user's pinned Subaru controller/SnG logic and original historical DM implementation for reference. Its current application binaries, Qt UI, AGNOS pin, camera/inference interfaces and Panda firmware **must not** be installed on a Comma four.
- `docs/device-compatibility.json` records independent, auditable port gates. The validator `tools/frozen/check_mici_port.py` reports the unfulfilled gates. `--require-installable` fails until **all** are validated and this branch is no longer an unported TIZI baseline.
- `tools/frozen/platform_targets.py` correctly distinguishes MICI from TIZI and TICI by actual device-tree model, but hardware identity alone is not enough to publish a prebuilt.

## What would make it genuinely compatible with MICI

1. **Own and freeze a MICI-capable Sunnypilot/openpilot hardware runtime**, including the exact device-specific OS/AGNOS, camera and compute drivers, model inference runtime, model weights, and correct Panda firmware. Pin and vendor dependencies to this private repository; do not use moving upstream submodules.
2. **Port the user's 2025 behavior, not assumptions about its UI.** The historical Sunnypilot 2025 Qt UI differs from the MICI-oriented UI implementation. Adapt controls and settings to a tested MICI rendering path while retaining preferred DM behavior and safety constraints. Do not suppress driver-monitoring warnings or bypass attention requirements.
3. **Port pinned Subaru vehicle logic** (including mean-relevant EPS/high-angle steering handback and optional SnG modes) into the MICI-capable OpenDBC/Panda safety API. Re-run the complete Panda safety matrix; do not transplant whole old safety headers blindly.
4. **Verify actual native MICI AGNOS version and build ABI** on a Comma four before pinning it. AGNOS 13.1 is the *historical TIZI* requirement here, not a MICI specification.
5. **Build separate TIZI and MICI prebuilt artifacts**, with independent target metadata and checksums; reject attempted cross-installation. Maintain the frozen no-auto-update policy only after MICI OTA and OS compatibility have been reviewed.
6. **Run native MICI tests** for startup, cameras, model inference, DM, fingerprint, steering, SnG, Panda TX/RX, UI, and power/thermal handling before publishing any Comma four test installation.

There is **no verified MICI native prebuilt** at present. Do not rename the working TIZI test archive to MICI or run the Comma three/3X device-builder on a Comma four.

## Verification

Run the `MICI future port compatibility gate` CI workflow on this branch. It tests device codenames, mocked hardware identity checks, all listed compatibility gates and release refusal. Passing this preparatory check means **port architecture is staged**, not that the Comma four driving stack has been validated.
