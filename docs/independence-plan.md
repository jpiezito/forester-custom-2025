# Independence design: self-contained Forester 2025 fork

## Exact objective

The private `jpiezito/forester-custom-2025` repository must retain the complete 2025 Sunnypilot source and its compile/runtime inputs so that upstream repositories changing or disappearing do not break our pinned version. **A stored source snapshot is not yet a complete offline toolchain or independent network service.**

## 1. Git source and proprietary-independent assets

The manually launched `import-full-2025-source.yml` pipeline imports `sunnypilot/sunnypilot@4962753e47d58f6c86fc284710b6a444ae45788f` and its exact pinned first-level and nested Git submodules to a single `standalone-2025` private branch with *no gitlink dependencies*.

It also hydrates tracked Git LFS model assets and pushes them to your **own private Git LFS**. Original licenses, commit provenance, and upstream Git modules configuration are retained.

**Must verify:** the resulting `standalone-2025` branch exists, imports contain no Gitlink mode `160000`, no LFS pointers remain without corresponding assets, and the complete pinned source satisfies size/quota limits.

## 2. Frozen Python packages

The **original 2025 repository** contains both `pyproject.toml` and a `uv.lock` (>590 KB) with resolved versions and hashes. The historical `tools/install_python_dependencies.sh` nevertheless downloads the `uv` package manager and then installs packages from external sources.

The manually launched `mirror-python-dependencies.yml` workflow reads the imported `standalone-2025` branch, exports its frozen Python requirements, downloads or builds wheels for both Linux x86-64 and aarch64 on real matching runners, and performs a Python **`--no-index`** offline install against those wheels. It records SHA-256 hashes and uploads the archives into **private GitHub release assets** tagged `deps-2025-linux-x86_64` and `deps-2025-linux-aarch64`.

This is a proposed automated validation path, **not a claim that the workflow has succeeded**. If a wheel cannot be built or a dependency relies on a direct Git URL, the workflow must fail rather than silently skip it. The resulting archives must be verified as complete before any release build uses them.

## 3. Linux system packages, compiler and Qt UI

The 2025 source includes `tools/install_ubuntu_dependencies.sh` and `Dockerfile.openpilot_base`. These install system packages from Ubuntu repositories (C/C++ toolchains, SCons dependencies, Qt5, OpenCL, capnproto, audio/video libraries, Panda firmware tools, etc.), and the Dockerfile downloads third-party Intel OpenCL components.

An ordinary Git source import **does not** store these binary system dependencies. We must produce and retain a **private container image**, pinned by immutable digest in a private GitHub Container Registry, plus a dependency inventory/SBOM and a rebuild instruction. A container image can preserve the build environment without future dependency repository lookups, provided it stays stored and accessible.

The Linux image alone **does not** replace the device firmware, AGNOS drivers/kernel, Panda safety MCU firmware, Qualcomm hardware interfaces or other Comma 3X-specific services. These require a device-compatible build/test path; a Linux container cannot be installed as a Comma 3X OS image.

## 4. Runtime online services

A self-owned source/build does not automatically remove requirements for network APIs or hosted endpoints. Any current API/OTA/authentication dependencies must be identified and either made optional, replaced with services you control where legally and technically feasible, or documented as remaining external features. **Do not disable driver monitoring, steering safety or necessary safety updates merely for offline independence.**

## 5. Work sequence and gates

1. Run and verify full source import into `standalone-2025`.
2. Run and verify **both** private Python wheel mirrors.
3. Preserve and verify a private versioned Ubuntu build-container image and packages; separately account for AGNOS/runtime-specific binaries.
4. Apply tested mpurnell1 Subaru high-angle/handback and SnG integration to a working branch based on `standalone-2025`, preserving the 2025 Qt UI/driver monitoring and matched Panda safety.
5. Build/test and produce a Comma 3X-compatible prebuilt release. Never call it installable until integration, controller/Panda safety, and device-level checks pass.

### Independence definition

- **From upstream GitHub repositories:** yes, once the Git-source/LFS import succeeds.
- **From PyPI or outside Python package hosts:** yes for the mirrored, verified package set and matching architecture after mirror succeeds.
- **From upstream Ubuntu package repositories:** yes for a preserved private binary build image (rebuilding/updating that image may still need package archives).
- **From GitHub itself:** no, while this private GitHub repository, Git LFS, GHCR and GitHub releases are the chosen storage/distribution platform. For independence from GitHub too, keep a separate offline clone and verified package/image backups.
- **From the device hardware vendor/OS ecosystem and hosted APIs:** not automatically, and some components may not be independently replaceable.
