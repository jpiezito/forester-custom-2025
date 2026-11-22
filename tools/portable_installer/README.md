# Portable, prebuilt Forester 2019 Comma 3X installer (preparation)

**Status: installer components prepared; no public install URL is live yet.**

The current user-private source repository is `jpiezito/forester-custom-2025`. The standard Comma installer expects a publicly accessible GitHub `<owner>/openpilot` repository and a named branch, for example:

```
https://installer.comma.ai/jpiezito/forester-2025-tizi
```

**Do not enter that URL into a device yet.** It is a target URL, not a verified live installer.

## Files in this directory

- `export.sh`: Run on a parked, verified, currently working comma 3X running AGNOS 13.1. Produces a snapshot from /data/openpilot (including compiled native binaries and prebuilt marker), and only checked Space Lab 2/3 model files. It never collects /data/params, SSH keys, vehicle calibration, route logs, or videos. It refuses if the software updater has not been frozen.
- `launch_openpilot.sh`: Public installation branch's root bootstrap launcher. Downloads pinned release assets, verifies checksums, restores the known-good software, registers Space Lab 2 as active, and launches the restored build. Rejects incorrect device/AGNOS.

## One-time packaging and publishing (not yet executed)

1. Finish a real-world validation on the installed Forester before labeling the snapshot production-ready.
2. SSH into the Comma 3X. Copy `export.sh` to the device and run it. Output is under `/data/forester2025-portable`.
3. Create a **separate public GitHub repository named `jpiezito/openpilot`**. This cannot be automated via current GitHub integration. Do not change the private project's visibility unnecessarily.
4. Create tag/release `forester-2025.002.000-tizi-r1`. Upload the two snapshot archives as release assets:
   - `forester-2025-core.tar.gz`
   - `forester-2025-models.tar.gz`
5. Make public branch `forester-2025-tizi` with its root `launch_openpilot.sh` from this folder and three files from snapshot output: `forester-2025-sha256.txt`, `model-bundle-SL2.json`, `catalog-v8.json`.
6. Validate the release URLs and verify digest matches published SHA-256, then first test on a spare comma 3X with **AGNOS 13.1 already installed**.

## Critical compatibility boundary

The current bootstrap does **not** downgrade a fresh device from AGNOS 19.9 or later to 13.1. On a device with newer firmware it stops before touching software. To deliver a genuinely one-link reset-to-install experience on *any* freshly flashed comma 3X, separate AGNOS downgrade provisioning must be designed, installed, and tested. We must not pretend the existing installer provides this.

This setup is for **comma 3X/TIZI**, not comma 3/TICI or comma 4/MIZI. It is independent of the Forester's VIN: any vehicle-specific settings, safety checks, and calibration are created on the actual target hardware.

## What a customer sees after release validation

1. Install AGNOS 13.1 if not already installed.
2. On a fresh comma 3X installation screen, choose Custom Software.
3. Enter `installer.comma.ai/jpiezito/forester-2025-tizi`.
4. Installer fetches and checks prebuilt release artifacts and launches Sunnypilot 2025.002.000 with Space Lab 2 selected.
