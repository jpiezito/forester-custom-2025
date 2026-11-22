# Frozen Forester 2025 — release contract

## Product goal

A single, self-contained **fixed-version** Comma 3X build for the 2019 Subaru Forester, combining the 2025 Sunnypilot Qt UI/driver monitoring with the tested Subaru steering fault-handback and SnG integration. The user does not want routine upstream maintenance or surprise changes.

**Never automatically update** means an intentionally immutable release, not a guarantee that old software, device hardware, firmware, certificates, or hosted services will work forever.

## Release requirements — all must pass

1. **Own the full source:** branch `standalone-2025` imports every first-level and nested Git submodule as ordinary files. No Git submodule links, unowned LFS objects, or floating Git references. Retain original licenses and commit provenance.
2. **Own binary dependencies:** private wheelhouse for required architecture with sha256 manifest, `--no-index` install verification, and a stored, digest-pinned toolchain/build image. Preserve a copy of exact runtime/device libraries and model assets; inventory external build tools and required services.
3. **Integrate exactly once:** create separate `forester-frozen-candidate` branch from the imported snapshot and apply pinned, reviewed Subaru, SnG, and handback changes. Preserve 2025 UI and driver-monitoring implementation. Match Panda safety hooks and firmware.
4. **Test before release:** 2025 source assembly, CAN DBC generation, controller/Panda safety tests, isolated and replayed SnG tests, user-interface/driver-monitoring checks, Comma 3X on-device compatibility tests.
5. **Protect runtime:** audit `system/updated/updated.py` and `system/manager/process_config.py` for network-triggered application updates. The historical process manager launches `updated` offroad; a fixed release must *not* silently fetch, activate or migrate to another Sunnypilot/git branch. Implement and test an explicit **local application-update lock** in the frozen candidate, while preserving safety-critical driver monitoring and steering constraints. Device OS/firmware updates are a separate, deliberately approved maintenance process.
6. **Release once:** create a versioned `forester-2025.1` release with immutable commit SHA, tagged source, exact build manifest/SBOM, SHA-256 checksums, and Comma 3X-compatible installable files only after all gates pass. Never attach unverified builds to that tag; use a new tag for any later deliberate fix.
7. **Recover without upstream:** make an independently stored offline backup of the repository bundle, source assets, wheelhouse, container image, model data and release files. Github alone does not satisfy independence from GitHub.

## Upgrade policy

- **No scheduled or automatic application updates.**
- **No floating `latest` tags, unpinned branches, `git pull` during installation, or dependency refreshes.**
- Changes after release only when the owner explicitly chooses a separately tested new build; do not silently overwrite existing install.
- Hardware failure, safety defects, certificate expiry, required service/API changes, or security issues can require intervention. The fixed build must not be represented as permanently supported.

## Current state

- Historical 2025 source and donor Subaru source are pinned.
- Development integration CI has produced a green assembled-source/Panda-SnG test workflow; on-car validation is outstanding.
- Full source import and mirrored dependency workflows exist, but their published artifacts must be individually verified.
- No validated private Comma 3X prebuilt yet.

This file defines the intended release properties. It is **not** proof that a finished frozen release exists.
