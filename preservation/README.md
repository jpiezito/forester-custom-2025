# Ultimate Optimized offline preservation

Separate private branch; do not merge into the road-tested driving branch. Original public staging remains unchanged.

Pinned catalog source: https://raw.githubusercontent.com/sunnypilot/sunnypilot-models/8f3dc68ceed4c328b2f0345eb19e82360a675196/docs/driving_models_v8.json

The archived catalog preserves original artifact SHA-256 values; it does not contain model binaries. Required: export exact working TIZI prebuilt tree and cached SL2 (optional SL3), verify model hashes against this local catalog, archive both tarballs plus SHA-256 manifests in owner-controlled storage and a second offline copy. Archive official AGNOS 13.1 recovery images and recovery tooling separately, with checksums and licensing review. Record OS dependencies and device hardware. Verify recovery using an isolated spare device already on 13.1 before claiming offline reinstallability. Do not flash or alter the working device. No public release until clean-install verification. No binaries or OS images have been archived by this commit.
