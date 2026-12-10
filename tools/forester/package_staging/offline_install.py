#!/usr/bin/env python3
"""Verify and unpack the complete archived TIZI 19.9 candidate offline on a PC."""
import argparse
from pathlib import Path
import sys
import tarfile
from stage_candidate import stage, digest, EXPECTED_SHA256
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_candidate import verify_archive

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--archive", type=Path, default=Path(__file__).resolve().parent / "forester-tizi-agnos19.9-prebuilt-candidate.tar.gz")
    args = parser.parse_args()
    try:
        if Path("/VERSION").exists() and Path("/data").is_dir():
            raise ValueError("Development computer only; cannot activate vehicle software")
        if digest(args.archive) != EXPECTED_SHA256:
            raise ValueError("Archive SHA-256 mismatch")
        verify_archive(args.archive)
        result = stage(args.archive, args.destination)
    except (OSError, ValueError, RuntimeError, tarfile.TarError) as exc:
        print(f"Offline staging failed: {exc}", file=sys.stderr)
        return 1
    print(f"Complete 19.9 candidate extracted to {result}")
    print("2026 monitoring remains the archived active policy; 2025 port is inactive. No software launched.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
