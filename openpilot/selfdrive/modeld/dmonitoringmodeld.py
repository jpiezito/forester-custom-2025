#!/usr/bin/env python3
"""Exclusive original Sunnypilot 2025.002.000 driver-monitoring neural model.

Runs the original archived 2025 neural network compiled for QCOM/TIZI and
publishes its authentic 596 predictions into the 2026 transport schema.
No 2026 neural driver-monitoring model, phone/sleep classifier, new 2026
warning policy, or fallback is used.

AGNOS 19.9 cabin-camera transport and the existing tinygrad warp remain
necessary device interfaces, not substitutes for the 2025 monitoring model.

INCOMPLETE DEVICE GATE: until original 2025 ONNX is compiled for real TIZI
hardware and this loop passes parked-camera tests, DO NOT install the branch.
"""
import os
import time

# Keep the 2025 Qualcomm model's flags inside its monitoring process.
# Do not change the road-model tinygrad environment globally.
for _k, _v in {"DEV": "QCOM", "IMAGE": "0", "FLOAT16": "0", "NOLOCALS": "1", "OPENPILOT_HACKS": "1"}.items():
  os.environ[_k] = _v

import numpy as np
from msgq.visionipc import VisionIpcClient
from openpilot.cereal.visionipc import VisionStreamType

from openpilot.cereal.messaging import PubMaster, SubMaster
from openpilot.common.realtime import config_realtime_process
from openpilot.common.swaglog import cloudlog
from openpilot.common.transformations.camera import _ar_ox_fisheye, _os_fisheye
from openpilot.common.transformations.model import dmonitoringmodel_intrinsics
from openpilot.selfdrive.modeld.forester_2025_tizi_runtime import Original2025DMModelState


def main():
  # AGNOS may restrict this process to a subset of CPUs. Requesting an
  # unavailable core makes sched_setaffinity fail with EINVAL before DM starts.
  # Preserve the original core 7 when permitted, otherwise use the highest
  # available core, and retain the original SCHED_FIFO priority.
  available_cores = os.sched_getaffinity(0)
  if not available_cores:
    raise RuntimeError("2025 driver monitoring has no permitted CPU cores")
  dm_core = 7 if 7 in available_cores else max(available_cores)
  if dm_core != 7:
    cloudlog.warning("2025 DM: CPU 7 unavailable; selecting CPU %d from %s",
                     dm_core, sorted(available_cores))
  config_realtime_process(dm_core, 5)

  cloudlog.warning("connecting original 2025 driver monitoring to cabin stream")
  client = VisionIpcClient("camerad", VisionStreamType.VISION_STREAM_CABIN, True)
  while not client.connect(False):
    time.sleep(0.1)

  # Original 2025 QCOM binary is required. Constructor rejects missing binary,
  # wrong input/output specs and incompatible QCOM runtime; no stock fallback.
  model = Original2025DMModelState(client.width, client.height)

  sm = SubMaster(["extrinsicsCalibration"])
  pm = PubMaster(["driverStateV2"])
  calib = np.zeros(3, dtype=np.float32)
  model_transform = None

  while True:
    buf = client.recv()
    if buf is None:
      continue

    if model_transform is None:
      cam = _os_fisheye if buf.width == _os_fisheye.width else _ar_ox_fisheye
      model_transform = np.linalg.inv(
        np.dot(dmonitoringmodel_intrinsics, np.linalg.inv(cam.intrinsics))
      ).astype(np.float32)

    sm.update(0)
    if sm.updated["extrinsicsCalibration"]:
      calib[:] = np.array(sm["extrinsicsCalibration"].rpyCalib, dtype=np.float32)

    start = time.perf_counter()
    raw, gpu_time = model.run(buf, calib, model_transform)
    msg = model.make_packet(raw, client.frame_id, time.perf_counter() - start, gpu_time)
    pm.send("driverStateV2", msg)


if __name__ == "__main__":
  try:
    main()
  except KeyboardInterrupt:
    cloudlog.warning("original 2025 monitoring stopped")
