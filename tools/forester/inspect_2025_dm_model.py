#!/usr/bin/env python3
"""Read-only inspection of pinned Sunnypilot v2025.002.000 driver monitor ONNX.

Compares original model tensor geometry to the original ctypes model runner.
Does not compile, load into a car, or weaken any attention/lockout behavior.
"""
import argparse
import hashlib
import json
from pathlib import Path

PINNED_SHA256 = "50efe6451a3fb3fa04b6bb0e846544533329bd46ecefe9e657e91214dee2aaeb"
LEGACY_OUTPUT_FLOATS = 84 + 512


def _shape(type_proto) -> list[int | str | None] | None:
  if not type_proto.HasField("tensor_type") or not type_proto.tensor_type.HasField("shape"):
    return None
  dims = []
  for d in type_proto.tensor_type.shape.dim:
    if d.HasField("dim_value"):
      dims.append(d.dim_value)
    elif d.HasField("dim_param"):
      dims.append(d.dim_param)
    else:
      dims.append(None)
  return dims


def inspect_model(model_file: Path) -> dict:
  import onnx

  buf_hash = hashlib.file_digest(model_file.open("rb"), "sha256").hexdigest()
  if buf_hash != PINNED_SHA256:
    raise ValueError(f"Unexpected historical 2025 driver monitor ONNX checksum: {buf_hash}")

  # Verify exact ONNX protobuf first. No pickle deserialization is performed.
  onnx.checker.check_model(str(model_file), full_check=False)
  m = onnx.load(str(model_file), load_external_data=False)
  input_specs = [
    {"name": v.name, "shape": _shape(v.type), "data_type": v.type.tensor_type.elem_type if v.type.HasField("tensor_type") else None}
    for v in m.graph.input
  ]
  output_specs = [
    {"name": v.name, "shape": _shape(v.type), "data_type": v.type.tensor_type.elem_type if v.type.HasField("tensor_type") else None}
    for v in m.graph.output
  ]
  meta = {prop.key: prop.value for prop in m.metadata_props}
  # Keep only metadata names and digests to avoid untrusted text and binary
  # payloads cluttering CI logs.
  metadata_summary = {key: {"length": len(value), "sha256": hashlib.sha256(value.encode()).hexdigest()}
                      for key, value in meta.items()}
  report = {
    "source": "sunnypilot v2025.002.000 original",
    "sha256": buf_hash,
    "size_bytes": model_file.stat().st_size,
    "onnx_ir_version": m.ir_version,
    "onnx_opsets": {op.domain or "ai.onnx": op.version for op in m.opset_import},
    "original_ctypes_runner_expected_floats": LEGACY_OUTPUT_FLOATS,
    "original_ctypes_runner_requires_ready_probabilities": True,
    "compiled_qcom_tizi_runner_available": False,
    "model_inputs": input_specs,
    "model_outputs": output_specs,
    "metadata": metadata_summary,
  }
  return report


if __name__ == "__main__":
  parser = argparse.ArgumentParser()
  parser.add_argument("--onnx", type=Path, required=True)
  parser.add_argument("--output", type=Path, required=True)
  args = parser.parse_args()
  report = inspect_model(args.onnx)
  args.output.parent.mkdir(parents=True, exist_ok=True)
  args.output.write_text(json.dumps(report, indent=2) + "\n")
  print(json.dumps(report, indent=2))
