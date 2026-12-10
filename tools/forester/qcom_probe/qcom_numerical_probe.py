#!/usr/bin/env python3
"""Isolated Qualcomm numerical probe; synthetic inputs, JSON metrics only.

Run on a standalone development bench with the pinned Tinygrad runtime.
Never starts an openpilot process, opens a vehicle interface, or exports
compiled models. Do not run concurrently with driving software.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

MODEL_SHA = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"
ATOL, RTOL = 0.01, 0.001

def cases(np):
    yield "dark", np.zeros((1, 1382400), dtype=np.uint8), np.zeros((1, 3), dtype=np.float32)
    yield "bright", np.full((1, 1382400), 255, dtype=np.uint8), np.zeros((1, 3), dtype=np.float32)
    yield "gradient", (np.arange(1382400, dtype=np.int32) % 256).astype(np.uint8).reshape(1, -1), np.array([[0.01, -0.02, 0.03]], dtype=np.float32)
    yield "noise", np.random.default_rng(2025).integers(0, 256, (1, 1382400), dtype=np.uint8), np.array([[-0.04, 0.02, 0.01]], dtype=np.float32)

def metrics(np, expected, observed):
    expected, observed = np.asarray(expected), np.asarray(observed)
    if expected.shape != (1, 596) or observed.shape != expected.shape:
        raise ValueError("Unexpected output shape")
    if not (np.isfinite(expected).all() and np.isfinite(observed).all()):
        raise ValueError("Non-finite inference outputs")
    delta = np.abs(expected - observed)
    bad = ~np.isclose(observed, expected, atol=ATOL, rtol=RTOL)
    return {"outputs": int(delta.size), "mismatches": int(bad.sum()),
            "max_abs_error": float(delta.max()), "mean_abs_error": float(delta.mean())}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--bench-confirmed", action="store_true", required=True)
    args = p.parse_args()
    report = {"synthetic_only": True, "camera_validated": False, "onroad_tested": False,
              "cases": [], "atol": ATOL, "rtol": RTOL, "status": "failed"}
    try:
        report["architecture"] = platform.machine()
        report["os_version"] = Path("/VERSION").read_text().strip()
        if report["architecture"] != "aarch64" or not Path("/dev/kgsl-3d0").exists():
            raise RuntimeError("Qualcomm ARM64 GPU unavailable")
        if report["os_version"] != "19.9":
            raise RuntimeError("Expected AGNOS 19.9")
        if args.model.stat().st_size != 7196502 or hashlib.sha256(args.model.read_bytes()).hexdigest() != MODEL_SHA:
            raise RuntimeError("Model provenance mismatch")
        os.environ["DEV"] = "QCOM"
        import numpy as np
        import onnxruntime as ort
        from tinygrad import Device
        from tinygrad.nn.onnx import OnnxRunner
        report["backend"] = str(Device.DEFAULT)
        if not report["backend"].startswith("QCOM"):
            raise RuntimeError("Tinygrad did not select QCOM")
        cpu = ort.InferenceSession(str(args.model), providers=["CPUExecutionProvider"])
        gpu = OnnxRunner(args.model)
        for label, image, calib in cases(np):
            inputs = {"input_img": image, "calib": calib}
            expected = cpu.run(None, inputs)[0].astype(np.float32)
            started = time.perf_counter()
            result = gpu(inputs)["outputs"]
            if not str(result.device).startswith("QCOM"):
                raise RuntimeError("Unexpected inference tensor device")
            actual = result.numpy().astype(np.float32)
            row = metrics(np, expected, actual)
            row.update(case=label, elapsed_ms=round((time.perf_counter()-started)*1000, 3))
            report["cases"].append(row)
        report["status"] = "passed" if all(r["mismatches"] == 0 for r in report["cases"]) else "parity_failed"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    with args.report.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1

if __name__ == "__main__":
    sys.exit(main())
