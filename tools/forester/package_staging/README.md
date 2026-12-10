# AGNOS 19.9 candidate staging (development computer only)

This stages the existing 19.9 packaging candidate for offline inspection. It is not a device installer or boot selector. It does not change firmware, the running application, or monitoring. The candidate has not been validated for driving.

Download the pinned archive from the [existing release](https://github.com/jpiezito/forester-custom-2025/releases/tag/forester-tizi-agnos19.9-prebuilt-candidate-v1). On a development computer with Python 3.12 or later, run:

```sh
python tools/forester/package_staging/stage_candidate.py forester-tizi-agnos19.9-prebuilt-candidate.tar.gz candidate-19.9
```

The output directory must not already exist. The script checks the pinned SHA-256, expanded size, archive paths, expected files and AGNOS target. Failed extraction is discarded. No software is activated.
