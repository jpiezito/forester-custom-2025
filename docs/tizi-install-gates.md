# TIZI / Comma 3X release and installation gates

## Current status

**Not ready to install.** We have a complete private frozen source tree and passed hosted Linux ARM64 compilation, Subaru SnG/Panda smoke checks, TIZI hardware-identity tests, and private/offline dependency checks. These do not create a native AGNOS/TIZI prebuilt.

The independent `forester-frozen-candidate` branch is pinned to Sunnypilot `v2025.002.000` with the historical 2025 Qt/driver-monitoring behavior, donor Subaru steering/SnG integration, fixed native Python dependencies, and automatic software updates disabled.

## Device-specific build

`.github/workflows/device-c3x-frozen-build.yml` on `main` is a **manual** workflow requiring a self-hosted runner labeled `tizi`. The runner must be an actual Comma 3X, not merely ARM64 Linux and not the original Comma 3. `tools/frozen/check_tizi_target.py` verifies the device tree identifies `comma tizi`, checks AGNOS presence and requires AGNOS **13.1**.

The workflow compiles the application and Panda safety, runs the Subaru SnG safety gate, builds a prebuilt staging tree with no Git submodules, Git LFS pointers, signing keys or temporary build objects, and verifies native AArch64 UI/camera/logger binaries plus the signed H7 Panda firmware. If any check fails, it produces **no installable release**.

When a native build succeeds, a separate GitHub-hosted job checks the portable SHA-256 checksum and creates an **immutable private draft GitHub release** named for the exact source commit. Drafts are marked **not road-tested and not approved for installation**.

No connected native Comma 3X build has been verified, and no native archive exists yet. Hosted ARM64 success does not establish AGNOS/TIZI binary compatibility.

## Installation method

Sunnypilot offers a custom-fork URL format, `https://install.sunnypilot.ai/fork/{username}/{branch}`, for regular public GitHub forks. **Do not assume it can read a private repository** or accept a GitHub Actions ZIP/tarball. No working private-repo installer URL is established yet.

We must verify a distribution method for the user's actual Comma 3X, such as an authenticated private download and staged transfer, or a separately authorized, sanitized public install branch. Never publish source or binaries to a public repository without the owner's explicit approval. A Github release asset alone is not a proven Comma 3X installer.

## Tell the user “download and install for a test” only after

1. TIZI device identity and required AGNOS version have been independently confirmed.
2. Native TIZI compilation and Panda firmware/safety tests pass.
3. A SHA-256-verified frozen test archive exists, tied to an exact immutable commit, with all required model and runtime components.
4. A device-compatible installation and restoration path is established and verified.
5. The first power-on/parked smoke-test checklist is prepared. Road use is not assumed to have been validated.

After those gates, provide the exact immutable download, checksum and minimal install instructions. No SSH prerequisite should be imposed without explaining it in simple steps or providing an alternative.

## Keep frozen

- No automatic application or AGNOS OTA changes.
- Do not downgrade or flash AGNOS automatically merely to match this historical branch.
- No branch `latest` or floating upstream submodule retrieval.
- Never overwrite an existing release: create a new pinned candidate after deliberate testing.
- Preserve MIZI/MICI future development on its **separate** branch; this release targets only **TIZI**.
