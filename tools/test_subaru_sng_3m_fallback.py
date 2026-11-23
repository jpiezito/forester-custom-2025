#!/usr/bin/env python3
"""Offline synthetic regression checks for 2019 Forester 3.0 m SNG lead fallback.

Loads the actual update_stop_and_go method from our modified source through AST.
No CAN sends, no device access and no production imports.
"""
import ast
from enum import IntFlag
from pathlib import Path
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "opendbc_repo/opendbc/sunnypilot/car/subaru/stop_and_go.py"

class SubaruFlags(IntFlag):
  PREGLOBAL = 16

class SubaruFlagsSP(IntFlag):
  STOP_AND_GO = 1
  STOP_AND_GO_MANUAL_PARKING_BRAKE = 2

def controller_type():
  tree = ast.parse(SOURCE.read_text(), filename=str(SOURCE))
  cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SnGCarController")
  # Preserve the actual production method body while stripping runtime typing.
  methods = []
  for node in cls.body:
    if not isinstance(node, ast.FunctionDef) or node.name not in ("__init__", "update_epb_resume_sequence", "update_stop_and_go"):
      continue
    node.returns = None
    for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
      arg.annotation = None
    methods.append(node)
  klass = ast.ClassDef(name="SnGCarController", bases=[], keywords=[], body=methods, decorator_list=[])
  mod = ast.fix_missing_locations(ast.Module(body=[klass], type_ignores=[]))
  constants = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
               if isinstance(node, ast.Assign) and len(node.targets) == 1
               and isinstance(node.targets[0], ast.Name)
               and node.targets[0].id in ("_SNG_ACC_MIN_DIST", "_SNG_ACC_MAX_DIST")}
  assert constants == {"_SNG_ACC_MIN_DIST": 3.0, "_SNG_ACC_MAX_DIST": 4.0}, constants
  globals_ = {"SubaruFlagsSP": SubaruFlagsSP, "SubaruFlags": SubaruFlags,
              "CAR": SimpleNamespace(SUBARU_FORESTER="SUBARU_FORESTER"), "DT_CTRL": 0.01, **constants}
  exec(compile(mod, str(SOURCE), "exec"), globals_)
  return globals_["SnGCarController"]

def make_case(eyesight_lead=True, model_lead=False, enabled=True, standstill=True):
  Control = controller_type()
  c = Control(SimpleNamespace(flags=0, carFingerprint="SUBARU_FORESTER"), SimpleNamespace(flags=SubaruFlagsSP.STOP_AND_GO))
  cc = SimpleNamespace(enabled=enabled, hudControl=SimpleNamespace(leadVisible=model_lead))
  cs = SimpleNamespace(es_distance_msg={"Car_Follow": int(eyesight_lead), "Close_Distance": 2.95},
                       out=SimpleNamespace(standstill=standstill))
  return c, cc, cs

class TestSng3mFallback(unittest.TestCase):
  def test_eyesight_lead_fallback_resumes_after_three_meters(self):
    c, cc, cs = make_case(eyesight_lead=True, model_lead=False)
    self.assertFalse(c.update_stop_and_go(cc, cs, 100))
    cs.es_distance_msg["Close_Distance"] = 3.0
    self.assertTrue(c.update_stop_and_go(cc, cs, 101))  # resume threshold is 3.0 m, inclusive
    cs.es_distance_msg["Close_Distance"] = 3.019607
    self.assertTrue(c.update_stop_and_go(cc, cs, 102))
    self.assertTrue(c.update_stop_and_go(cc, cs, 103))

  def test_no_lead_suppresses_resume(self):
    c, cc, cs = make_case(eyesight_lead=False, model_lead=False)
    self.assertFalse(c.update_stop_and_go(cc, cs, 100))
    cs.es_distance_msg["Close_Distance"] = 3.5
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_original_model_lead_path_preserved(self):
    c, cc, cs = make_case(eyesight_lead=False, model_lead=True)
    self.assertFalse(c.update_stop_and_go(cc, cs, 100))
    cs.es_distance_msg["Close_Distance"] = 3.5
    self.assertTrue(c.update_stop_and_go(cc, cs, 101))

  def test_disengaged_never_resumes(self):
    c, cc, cs = make_case(enabled=False)
    c.update_stop_and_go(cc, cs, 100)
    cs.es_distance_msg["Close_Distance"] = 3.5
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_distance_must_increase(self):
    c, cc, cs = make_case()
    cs.es_distance_msg["Close_Distance"] = 3.2
    c.update_stop_and_go(cc, cs, 100)
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))
    cs.es_distance_msg["Close_Distance"] = 3.1
    self.assertFalse(c.update_stop_and_go(cc, cs, 102))

  def test_exact_4m_upper_boundary(self):
    c, cc, cs = make_case()
    self.assertFalse(c.update_stop_and_go(cc, cs, 100))
    cs.es_distance_msg["Close_Distance"] = 4.0
    self.assertTrue(c.update_stop_and_go(cc, cs, 101))

  def test_above_4m_never_starts_resume(self):
    for distance in (4.00001, 4.5, 5.0):
      with self.subTest(distance=distance):
        c, cc, cs = make_case()
        self.assertFalse(c.update_stop_and_go(cc, cs, 100))
        cs.es_distance_msg["Close_Distance"] = distance
        self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_below_3m_never_starts_resume(self):
    for distance in (2.98, 2.999):
      with self.subTest(distance=distance):
        c, cc, cs = make_case()
        cs.es_distance_msg["Close_Distance"] = 2.5
        self.assertFalse(c.update_stop_and_go(cc, cs, 100))
        cs.es_distance_msg["Close_Distance"] = distance
        self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_first_sample_cannot_fake_lead_movement(self):
    c, cc, cs = make_case()
    cs.es_distance_msg["Close_Distance"] = 3.5
    self.assertFalse(c.update_stop_and_go(cc, cs, 100))
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))
    cs.es_distance_msg["Close_Distance"] = 3.52
    self.assertTrue(c.update_stop_and_go(cc, cs, 102))

  def test_no_trigger_when_moving(self):
    c, cc, cs = make_case(standstill=False)
    c.update_stop_and_go(cc, cs, 100)
    cs.es_distance_msg["Close_Distance"] = 3.2
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_eyesight_fallback_is_forester_only(self):
    c, cc, cs = make_case(eyesight_lead=True, model_lead=False)
    c.CP.carFingerprint = "SUBARU_IMPREZA_2020"
    c.update_stop_and_go(cc, cs, 100)
    cs.es_distance_msg["Close_Distance"] = 3.1
    self.assertFalse(c.update_stop_and_go(cc, cs, 101))

  def test_manual_brake_option_unchanged(self):
    Control = controller_type()
    c = Control(SimpleNamespace(flags=0, carFingerprint="SUBARU_FORESTER"), SimpleNamespace(flags=SubaruFlagsSP.STOP_AND_GO_MANUAL_PARKING_BRAKE))
    self.assertTrue(c.manual_parking_brake)

if __name__ == "__main__":
  unittest.main(verbosity=2)
