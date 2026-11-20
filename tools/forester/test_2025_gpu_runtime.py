#!/usr/bin/env python3
"""Static regression: 2025 DM must not wrap CPU VisionIPC pointers as QCOM GPU buffers.

This is a source integrity gate. Real driver monitoring requires cabin-camera
hardware validation on TIZI and cannot be proven by this test.
"""
from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parents[2]
runtime = ROOT / "openpilot/selfdrive/modeld/forester_2025_tizi_runtime.py"
modeld = ROOT / "openpilot/selfdrive/modeld/dmonitoringmodeld.py"
src = runtime.read_text()
ast.parse(src, filename=str(runtime))
assert "Tensor.from_blob(" not in src, "Unsafe CPU-pointer wrapping of Qualcomm tensor"
for code in (
    'self.frame_device = Tensor(self.frame_host, device=self.device).realize()',
    'self.frame_device._buffer().copy_from(self.frame_host_buffer)',
    'self.warp_inputs = {"transform": Tensor(self.warp_inputs_np["transform"], device=self.device).realize()}',
    'self.warp_inputs["transform"]._buffer().copy_from(self.warp_transform_host)',
    'input_frame=self.frame_device',
    'M_inv=self.warp_inputs["transform"]',
    'self.image_warp.captured._linear = lower_and_compile(',
    'self.run_model.captured._linear = lower_and_compile(',
):
    assert code in src, f"Original 2025 GPU path missing: {code}"
model_src = modeld.read_text()
ast.parse(model_src, filename=str(modeld))
assert 'from msgq.visionipc import VisionIpcClient\nfrom openpilot.cereal.visionipc import VisionStreamType' in model_src, "2025 DM VisionStreamType must come from openpilot.cereal.visionipc"
assert 'Original2025DMModelState' in model_src
assert 'pm.send("driverStateV2", msg)' in model_src
print("PASS: original 2025 DM GPU memory path and output publishing wired")
