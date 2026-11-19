# Forester Comma 3X / AGNOS 19.9 prebuilt track

**Hardware:** comma 3X (TIZI). **Software baseline:** Sunnypilot staging 2026 commit
`f94831f5532925f9db3319e9a978cc08c09b65b1` (already Qualcomm-precompiled;
the upstream prebuilt has the `prebuilt` marker and working native binaries).

This repository does not need a fake x86-to-TIZI cross-build: it packages
the pinned, native TIZI prebuilt and our own Python changes.

## Included in the first candidate workflow

- Existing TIZI ARM64 runtime, panda firmware, AGNOS 19.9 launch target.
- mpurnell1-aligned Subaru EPS steering handback and Stop-and-Go.
- Independently pinned, verified **Space Lab 2** and **Space Lab 3** QCOM
  tinygrad driving models; model list also pins 31 catalog models dated 2026.
- Checksum-verified model cache installer (only copies binaries, never changes
  the active driving-model selection).
- Historical 2025.002.000 driver-monitoring source reference and isolated
  compatibility port. **The active driver-monitoring path remains original
  2026 until the historical neural model is compiled and tested for AGNOS 19.9.**
- Machine-readable `FORESTER-BUILD-MANIFEST.json` and archive verifier.
- A GitHub Actions artifact named
  `Forester-TIZI-AGNOS19-prebuilt-candidate`, containing a tarball and SHA-256.

## Build/run and readiness gates

- [x] Native AGNOS 19.9/TIZI baseline identified, no OS downgrade.
- [x] Space Lab 2/3 locked in model selector and binary download recipe.
- [x] Separate regression tests for original 2025 policy and Subaru behavior.
- [x] Host packaging workflow and tarball integrity verification committed.
- [ ] GitHub Actions workflow fully passes; archive downloaded and inspected.
- [ ] 2025 driver-monitoring neural-network/runtime port validated under 2026
  driverStateV2 and calibrated cabin camera.
- [ ] On-device offroad startup and parked functionality test passes.
- [ ] Vehicle testing confirms Subaru controls and DM events before relying
  on the build during driving.

**Do not install or drive on this candidate just because a tarball appears:**
the full historical DM requirement is not yet met and no in-vehicle validation
has been reported. It is a packaging and test artifact.

## GitHub workflow

Run `forester-tizi-prebuilt-candidate.yml` on the repository's default branch
(`main`). The job checks out `forester-2026-agnos19-working` for its exact
source. No device SSH is necessary to produce the archive.

The archive contains `FORESTER-BUILD-MANIFEST.json`,
`FORESTER-PREBUILT-STATUS.txt` and both required Space Lab model binaries.
A local read-only verification (after the archive is available) is:

```bash
python3 tools/forester/verify_candidate.py --archive /path/to/forester-tizi-agnos19.9-prebuilt-candidate.tar.gz
```

Future on-device deployment must use a separate controlled install path; a
GitHub Actions artifact is not itself a `flash.comma.ai` software URL.
