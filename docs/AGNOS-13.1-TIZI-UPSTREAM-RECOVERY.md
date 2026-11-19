# Historical AGNOS 13.1 provenance and recovery investigation (TIZI only)

Status: **source provenance verified; historical image availability, integrity of downloaded images, QDL recovery, and on-device installation NOT YET verified**. Do not flash based on this document.

## Exact source and hardware target

- Frozen source branch: `forester-frozen-candidate`
- Historical upstream openpilot commit: `5164555c4f4d6ba2cc6e7c12be785c58f7671087`
- Official upstream path: `system/hardware/tici/agnos.json`
- Local frozen path: `system/hardware/tici/agnos.json`
- Git blob SHA both copies: `d93963cf2c043acdc8f5350e7be2a734985c4dd1`
- Historical upstream `launch_env.sh` requires `AGNOS_VERSION=13.1`.
- Both comma 3 and comma 3X use the historical `tici` filesystem source path. This does *not* remove the obligation to establish TIZI-specific compatibility. The separate MICI port must not be conflated with this image.
- Image URLs are from `https://commadist.azureedge.net/agnosupdate/` and have per-partition hashes and sizes in the pinned manifest.

## Upstream recovery software

Official `commaai/agnos-builder` documents QDL flashing of comma 3/3X and provides `scripts/download-from-manifest.py`.

The downloader supports `--manifest` pointing to a **local manifest** and `--partitions` filtering; its implementation streams/decompresses each `.img.xz` and compares the decompressed SHA256 against the partition manifest's `hash`, writing to `output/<partition>.img`. This is a download tool, **not** proof that the resulting images are safely flashable on every hardware/bootloader combination.

Do **not** invoke the downloader without an explicit pinned manifest: its current default references `release-mici`, which is not our target.

Relevant upstream files:
- https://github.com/commaai/agnos-builder/blob/master/scripts/download-from-manifest.py
- https://github.com/commaai/agnos-builder/blob/master/flash_all.sh
- https://github.com/commaai/agnos-builder/blob/master/README.md

The current `flash_all.sh` uses `tools/qdl`, sets slot A, and writes both bootloader slots plus boot/system images, so it must **not** be run speculatively on a device currently in service. It references local `firmware/*.img` and `output/*.img`, which require an independent matching-image audit.

## CI gates

The main-branch workflow `.github/workflows/verify-historical-agnos13-tizi.yml` compares the local manifest to pinned upstream and HEAD/range-probes the image CDN. An accessible URL **does not establish image integrity**; a successful full-image download must separately validate every partition hash. The manifest uses both sparse and non-sparse images, and downstream flashing must respect actual partition semantics.

The native build workflow `.github/workflows/device-c3x-frozen-build.yml` requires real TIZI AGNOS 13.1 hardware, builds native AArch64 apps and historical Panda H7 firmware, runs safety and packaging gates, and creates only a private **draft** candidate. An image download does not substitute for native compilation or an install test.

## Outstanding gates before authorizing a device flash

1. Obtain GitHub Actions execution result and logs for historical CDN verification.
2. Download the complete exact historical image set on a suitable trusted environment and validate **every** published uncompressed/raw hash and size.
3. Establish verified 2025-era AGNOS 13.1 TIZI bootloader/partition compatibility and a documented rollback procedure using comma's official QDL tooling.
4. Validate the 2025 app against real TIZI hardware and Subaru-specific safety; do not infer driving safety from packaging.
5. Prove a private authenticated distribution and installation procedure before asking user to uninstall staging or flash AGNOS.

The user's PC runs Windows. Recovery instructions must be Windows-compatible and must not assume SSH familiarity.
