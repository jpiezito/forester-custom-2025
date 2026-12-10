# AGNOS 19.9 / TIZI — installer readiness
Updated 2026-12-10. Status: NOT READY. Offline research only.

## Verified evidence
- Original 2025 model SHA-256: 50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb.
- Reference source copied from Optimized at commit b8a30608d3408b7ebb9875f2f5d03322d76663f8; copies are not active runtime code.
- Integration-contract job passed: https://github.com/jpiezito/forester-custom-2025/actions/runs/48514668768
- Original-engine repeatability run: https://github.com/jpiezito/forester-custom-2025/actions/runs/48515006871
- Repeatability: exact on all four synthetic inputs. Independent reference comparison: 3 of 4 cases passed, 5 values outside unchanged tolerance in gradient case. Overall result FAILED. These are numerical tests, not measured false-positive rates.

## Release blockers
- No validated active camera/GPU integration on target hardware.
- Existing hardware-gated packaging workflow on main requires forester-original-2025-tizi-qcom-v1; release lookup returned 404. No target GPU smoke evidence.
- No measured attention detection performance or false-positive rate on representative labeled footage.
- No confirmed target-specific installation and rollback test.

## Release disposition
Do not publish or redirect a device installer to this branch. Retain the existing Optimized recovery branch and use maintained upstream software with working driver monitoring for actual driving. No claim of unsupervised capability. Keep offline tests separate from device activation. Any future release requires independent hardware validation and supervised safety review.
