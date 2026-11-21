#!/usr/bin/env python3
"""No-dependency, synthetic behavioral checks of mpurnell's Subaru guard port.

Runs on a hosted Python interpreter without CAN hardware or vehicle libraries.
Never claims to validate device-side controls or actual Subaru EPS behavior.
"""
import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "opendbc_repo/opendbc/car/subaru/carstate.py"
EVENTS = ROOT / "selfdrive/car/car_specific.py"


def cls_method(path, cls_name, method_name):
  tree = ast.parse(path.read_text())
  klass = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == cls_name)
  return next(node for node in klass.body if isinstance(node, ast.FunctionDef) and node.name == method_name)


def stock_sha(path):
  data = (ROOT / path).read_bytes()
  return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\\0" + data).hexdigest()


def compile_snippet(name, args, statements, symbols):
  func = ast.FunctionDef(name=name,
                         args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=a) for a in args],
                                            kwonlyargs=[], kw_defaults=[], defaults=[], vararg=None, kwarg=None),
                         body=statements, decorator_list=[])
  module = ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[]))
  exec(compile(module, "<subaru quiet guarded snippet>", "exec"), symbols)
  return symbols[name]


class FakeEvents:
  def __init__(self):
    self.names = set()

  def add(self, name):
    self.names.add(name)


class Test2025SubaruGuard(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    node = cls_method(STATE, "CarState", "update")
    init = cls_method(STATE, "CarState", "__init__")
    cls.asserts = []
    state_src = STATE.read_text()
    assert "HIGH_ANGLE_CUT_DEG = 88" in state_src
    assert "HIGH_ANGLE_RESTORE_DEG = 84" in state_src
    assert "HIGH_ANGLE_GATE_SPEED_KPH = 50" in state_src
    assert "HIGH_ANGLE_HANDS_ON_TORQUE = 120" in state_src
    assert "self.high_angle_cut = False" in ast.get_source_segment(state_src, init)
    branch = next(n for n in ast.walk(node) if isinstance(n, ast.If) and
                  ast.unparse(n.test) == "self.CP.flags & SubaruFlags.STEER_RATE_LIMITED")
    synthetic = next(n for n in ast.walk(node) if isinstance(n, ast.Assign) and
                     any(ast.unparse(t) == "ret.steerFaultTemporary" for t in n.targets))
    cls.probe = staticmethod(compile_snippet("probe", ["self", "cp", "ret"], [branch, synthetic], {
      "SubaruFlags": SimpleNamespace(STEER_RATE_LIMITED=1),
      "HIGH_ANGLE_CUT_DEG": 88, "HIGH_ANGLE_RESTORE_DEG": 84,
      "HIGH_ANGLE_GATE_SPEED_KPH": 50, "HIGH_ANGLE_HANDS_ON_TORQUE": 120,
    }))

  def setUp(self):
    self.state = SimpleNamespace(CP=SimpleNamespace(flags=1), high_angle_cut=False)

  def step(self, angle, speed=0, torque=0, warning=0):
    vl = {"Brake_Pressure_L_R": {"Steering_Angle": angle},
          "Brake_Pedal": {"Speed": speed},
          "Steering_Torque": {"Steer_Warning": warning}}
    ret = SimpleNamespace(steeringTorque=torque, steerFaultTemporary=False)
    self.probe(self.state, SimpleNamespace(vl=vl), ret)
    return ret.steerFaultTemporary

  def test_cut_hysteresis_both_directions(self):
    self.assertFalse(self.step(87))
    self.assertTrue(self.step(89))
    self.assertTrue(self.step(85))
    self.assertFalse(self.step(83))
    self.assertTrue(self.step(-95))
    self.assertFalse(self.step(-83))

  def test_speed_and_hand_on_gate(self):
    self.assertFalse(self.step(100, speed=55))
    self.assertFalse(self.step(100, torque=120))
    self.assertTrue(self.step(100, speed=30))
    self.assertTrue(self.step(100, torque=150))
    self.assertFalse(self.step(100, speed=55))

  def test_only_rate_limited_subaru(self):
    self.state.CP.flags = 0
    self.assertFalse(self.step(100))
    self.assertTrue(self.step(100, warning=1))

  def test_real_steering_warning_always_preserved(self):
    self.assertTrue(self.step(0, warning=1))
    self.assertFalse(self.step(0, warning=0))


class Test2025SubaruAlerts(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    node = cls_method(EVENTS, "CarSpecificEvents", "create_common_events")
    expected = cls_method(EVENTS, "CarSpecificEvents", "expected_steer_cut")
    text = EVENTS.read_text()
    stmts = node.body
    start = next(i for i, n in enumerate(stmts) if "self.steering_unpressed =" in (ast.get_source_segment(text, n) or ""))
    stop = next(i for i in range(start, len(stmts)) if "if CS.steerFaultPermanent:" in (ast.get_source_segment(text, stmts[i]) or ""))
    env = {
      "DT_CTRL": .01,
      "SUBARU_CUT_FADE_FRAMES": 50,
      "SUBARU_CUT_ANGLE_DEG": 55,
      "SUBARU_CUT_HOLD_TORQUE": 40,
      "HIGH_ANGLE_GATE_SPEED_KPH": 50,
      "CV": SimpleNamespace(KPH_TO_MS=1. / 3.6),
      "EventName": SimpleNamespace(steerTempUnavailableSilent="quiet-warning",
                                   steerTempUnavailable="stock-warning",
                                   steerUnavailable="permanent-fault"),
    }
    cls.expected = staticmethod(compile_snippet("expected", ["self", "CS"], expected.body, env))
    cls.probe = staticmethod(compile_snippet("probe", ["self", "CS", "CS_prev", "events"], stmts[start:stop+1], env))

  def setUp(self):
    self.context = SimpleNamespace(CP=SimpleNamespace(brand="subaru"), steering_unpressed=0,
                                   steering_unheld=0, steer_fault_frames=0, no_steer_warning=False,
                                   silent_steer_warning=True)
    self.context.expected_steer_cut = lambda CS: self.expected(self.context, CS)

  def step(self, *, fault=True, speed=5., angle=65., torque=60., pressed=False,
           standstill=False, permanent=False, prev_fault=False):
    current = SimpleNamespace(steerFaultTemporary=fault, steerFaultPermanent=permanent,
                              steeringTorque=torque, steeringPressed=pressed,
                              steeringAngleDeg=angle, vEgo=speed, standstill=standstill)
    previous = SimpleNamespace(steerFaultTemporary=prev_fault)
    events = FakeEvents()
    self.probe(self.context, current, previous, events)
    return events.names

  def test_light_hand_inside_expected_guard_stays_quiet(self):
    for _ in range(250):
      self.assertEqual(self.step(), set())

  def test_empty_wheel_gets_warning_after_fade(self):
    for _ in range(149):
      self.assertEqual(self.step(torque=0), set())
    self.assertIn("quiet-warning", self.step(torque=0))

  def test_real_fault_outside_guard_keeps_stock_path(self):
    self.assertTrue(self.step(angle=10., speed=25.) & {"quiet-warning", "stock-warning"})
    self.context.CP.brand = "toyota"
    self.assertTrue(self.step(angle=65., speed=5.) & {"quiet-warning", "stock-warning"})

  def test_permanent_fault_is_never_suppressed(self):
    self.assertIn("permanent-fault", self.step(permanent=True))

  def test_restoring_fault_resets_tracking(self):
    self.step(fault=True)
    self.step(fault=False)
    self.assertEqual(self.context.steer_fault_frames, 0)


class TestStock2025Unmodified(unittest.TestCase):
  def test_original_driver_monitoring_untouched(self):
    self.assertEqual(stock_sha("selfdrive/monitoring/dmonitoringd.py"), "71733f99fc093b13397cbc94ba901e88e072a7d1")
    self.assertEqual(stock_sha("selfdrive/modeld/dmonitoringmodeld.py"), "215056e6e65835f7221418da89c0c238cc9cf7a3")

  def test_original_agnos13_1_firmware_manifest_untouched(self):
    self.assertEqual(stock_sha("launch_env.sh"), "67dd5ee7954acf03a435d98fb45858e50a8f1f3e")
    self.assertEqual(stock_sha("system/hardware/tici/agnos.json"), "d93963cf2c043acdc8f5350e7be2a734985c4dd1")

  def test_original_model_selector_untouched(self):
    self.assertEqual(stock_sha("sunnypilot/models/fetcher.py"), "8c9c4eac71cbae90c20009b04ada34711f4dd2c0")
    self.assertIn('CURRENT_SELECTOR_VERSION = 10', (ROOT / "sunnypilot/models/helpers.py").read_text())

  def test_original_2025_sng_unchanged(self):
    self.assertEqual(stock_sha("opendbc_repo/opendbc/sunnypilot/car/subaru/stop_and_go.py"),
                     "299bff05f17b2f5709a796a7edf47f14affa2653")


if __name__ == "__main__":
  unittest.main(verbosity=2)
