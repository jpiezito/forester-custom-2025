# Owning the entire Sunnypilot 2025 source tree

## Objective

Build a **self-contained private copy** of the exact pinned Sunnypilot 2025 release rather than depending on upstream Git repositories for submodules. This is the first step toward an independently maintained custom Comma 3X fork.

### One-time import action

The [Import complete Sunnypilot 2025 source](https://github.com/jpiezito/forester-custom-2025/actions/workflows/import-full-2025-source.yml) workflow is committed to this repository's **main** branch. Click **Run workflow** on `main` once. It creates a **new branch named `standalone-2025`**; the existing `main` and `development` work are left unchanged.

The workflow:
1. Clones the exact Sunnypilot release `v2025.002.000` at commit `4962753e47d58f6c86fc284710b6a444ae45788f`.
2. Fetches all seven first-level submodules and any nested submodules at the revisions recorded by that release (no moving branch tips).
3. Downloads the Git LFS files (models, binaries and assets), then stages them for ownership under this private repository's own Git LFS storage.
4. Replaces Git submodule links with normal files, including sources for **OpenDBC, Panda, msgq, rednose, teleoprtc, tinygrad, and Sunnypilot neural-network data**.
5. Preserves upstream licenses and commit/submodule provenance. Original upstream CI workflow files are archived under `docs/upstream-provenance` instead of being enabled inadvertently.
6. Publishes source to the new `standalone-2025` branch **only if validation, asset import, and Git LFS upload succeed**.

### The three branches

- `main`: Our controlled automation and integration entry point.
- `development`: Subaru source integration, tests, and 2025/Qt/SnG porting work.
- `standalone-2025`: Full historical application + seven pinned submodule trees converted to normal tracked files. Starts unmodified by donor overlays so we retain a recoverable baseline.

After the import is green, the next task is to apply the tested changes from `development` to a new working branch **based on `standalone-2025`**, verify Panda/safety and SnG, and design the device-compatible prebuilt build and installation distribution.

### Scope and limitations

The imported *Git source code* and LFS assets will be in your own private repository rather than referenced as Git submodules from external GitHub projects. This does **not** make the build completely offline: pinned Python packages, operating-system toolchains, and possibly services used by the app still require their own dependency management. Source-repository independence and reproducible builds are separate steps.

Git LFS storage and bandwidth can incur GitHub usage charges depending on account limits and imported data size. The workflow uses the original source commit and checks for missing submodules and untracked large blobs before publishing a branch.

A passing source import is **not a prebuilt installation** and does not establish real-car safety behavior.
