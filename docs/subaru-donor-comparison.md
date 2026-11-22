# Subaru donor comparison — 2026-11-18

## Verified references

- Sunnypilot 2025 tag commit: `4962753e47d58f6c86fc284710b6a444ae45788f`
- OpenDBC gitlink seen in that commit: `c7126f8ba620eb06fe345013081e97503331bbe1` in `sunnypilot/opendbc`.
- mpurnell1 Sunnypilot `subaru-quiet` branch commit inspected: `957f5ec85520e874cf318a55a6e88181caa35beb`.
- mpurnell1 OpenDBC donor branch: `mpurnell1/opendbc`, `subaru`; **pinned gitlink commit not yet established**. The copied files represent the branch state retrieved during this inspection.

## Exact blob comparisons against 2025 OpenDBC

| Path under OpenDBC | 2025 blob | Donor blob | Result |
|---|---|---|---|
| `opendbc/car/subaru/carcontroller.py` | `fbc55f082e99700b180bd2b23bcac3d120197229` | same | Identical |
| `opendbc/sunnypilot/car/subaru/stop_and_go.py` | `299bff05f17b2f5709a796a7edf47f14affa2653` | same | Identical |
| `opendbc/car/subaru/carstate.py` | `e33e60e1b28128230f2080345cab9a0ec1857977` | `8ec3d4cb3a9d89bc318fe4f9843cb9e81ae28a63` | Changed |
| `opendbc/car/subaru/interface.py` | `0a27f46ddd0eb9892821f05504c204ae4d1a7ed1` | `03a7efd5349de7d5272386e103294addcb20f3f6` | Changed |
| `opendbc/car/subaru/values.py` | `a702d39430f3f69c04ec31d4b15a72fcb838b97a` | `305008cf1f1c9ee901aa1794e28f12c99fd96fc6` | Changed |
| `opendbc/safety/modes/subaru.h` | `1bbeaabaf6cc76266ac2a0c039a6189cbcf17864` | `dae67ed0fbf4eaeae3e85a535b845f306d0351e5` | Changed |

Copies of the four changed donor files are stored under `integration/donor/` on the development branch. These are **read-only references**, not files used by a vehicle build.

## What is still needed

1. Determine the actual OpenDBC gitlink for mpurnell1's Sunnypilot `subaru-quiet` revision.
2. Inspect other Subaru modules, the donor's custom fault/handback control flow, and Panda safety interactions; compare all related tests.
3. Build an old-layout integration and validate imports/schemas/compilation.
4. Run unit, Panda safety, replay, and stationary integration tests with attention monitoring intact before vehicle deployment.

**No build artifact is validated or installable.**
