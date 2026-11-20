#!/usr/bin/env python3
"""Stdlib-only regression gate for mpurnell1 Subaru EPS high-angle handback.

Run: python3 tools/forester/test_mpurnell1_steering_gate.py

This executes the steering-gate AST lifted directly from the installed source,
with synthetic CAN values; it is NOT a hardware, panda, or vehicle actuation test.
"""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "opendbc_repo/opendbc/car/subaru/carstate.py"
EVENTS = ROOT / "openpilot/selfdrive/car/car_events.py"
DESIRE = ROOT / "openpilot/selfdrive/controls/lib/desire_helper.py"
CONTROLLER = ROOT / "opendbc_repo/opendbc/car/subaru/carcontroller.py"


def require(test: bool, message: str):
    if not test:
        raise AssertionError(message)


def get_gate():
    state_src = STATE.read_text()
    tree = ast.parse(state_src, filename=str(STATE))
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith("HIGH_ANGLE_"):
                    constants[target.id] = ast.literal_eval(node.value)
    require(constants.get("HIGH_ANGLE_CUT_DEG") == 88, "88-degree cut missing")
    require(constants.get("HIGH_ANGLE_RESTORE_DEG") == 84, "84-degree restore missing")
    require(constants.get("HIGH_ANGLE_GATE_SPEED_KPH") == 50, "50-km/h speed gate missing")
    require(constants.get("HIGH_ANGLE_HANDS_ON_TORQUE") == 120, "120-torque hands-on threshold missing")

    gates = [n for n in ast.walk(tree) if isinstance(n, ast.If)
             and ast.unparse(n.test) == "self.CP.flags & SubaruFlags.STEER_RATE_LIMITED"
             and "self.high_angle_cut" in ast.unparse(n)]
    require(len(gates) == 1, "Exactly one high-angle EPS gate required")
    fault_assigns = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)
                     and any(ast.unparse(t) == "ret.steerFaultTemporary" for t in n.targets)]
    require(len(fault_assigns) == 1 and
            ast.unparse(fault_assigns[0].value).endswith("or self.high_angle_cut"),
            "Predicted EPS cut must appear as temporary steering unavailability")

    # Evaluate the actual Python AST statements without importing GPU, QCOM, or cereal.
    # The only mocked input is the CAN parser mapping; logic is from the source file.
    fn = ast.FunctionDef(
        name="run_gate",
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg="self"), ast.arg(arg="cp"),
                                                 ast.arg(arg="ret")],
                           vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=[gates[0], fault_assigns[0]],
        decorator_list=[],
    )
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    namespace = {"SubaruFlags": SimpleNamespace(STEER_RATE_LIMITED=1), **constants}
    exec(compile(module, str(STATE), "exec"), namespace)
    return namespace["run_gate"]


def run():
    fn = get_gate()
    state = SimpleNamespace(CP=SimpleNamespace(flags=1), high_angle_cut=False)

    def frame(angle, speed=15, torque=0, warning=0, flags=1):
        state.CP.flags = flags
        cp = SimpleNamespace(vl={
            "Brake_Pressure_L_R": {"Steering_Angle": angle},
            "Brake_Pedal": {"Speed": speed},
            "Steering_Torque": {"Steer_Warning": warning},
        })
        ret = SimpleNamespace(steeringTorque=torque, steerFaultTemporary=False)
        fn(state, cp, ret)
        return state.high_angle_cut, ret.steerFaultTemporary

    require(frame(0) == (False, False), "Cut at straight ahead")
    require(frame(87) == (False, False), "Premature cut below 88 degrees")
    require(frame(88) == (True, True), "Must cut on entering 88 degrees")
    require(frame(100) == (True, True), "Must remain cut at high angle")
    require(frame(85) == (True, True), "Must hold cut through hysteresis")
    require(frame(84) == (True, True), "Must stay cut at 84; restore below 84")
    require(frame(83) == (False, False), "Must restore after unwinding below 84")
    require(frame(-90) == (True, True), "Cut must work for negative wheel angle")
    require(frame(20) == (False, False), "Must restore after unwinding")
    require(frame(95, speed=51) == (False, False), "Must not cut above 50 km/h")
    require(frame(90, speed=15, torque=120) == (False, False), "Hands-on exception broken")
    require(frame(95, speed=15, torque=0) == (True, True), "Cut not re-armed")
    require(frame(95, speed=55) == (False, False), "Speed exit must clear latched cut")
    require(frame(20, warning=1) == (False, True), "Physical EPS warning must be retained")
    require(frame(95, flags=0) == (False, False), "Gate must not apply without STEER_RATE_LIMITED")

    event_src = EVENTS.read_text()
    desire_src = DESIRE.read_text()
    controller_src = CONTROLLER.read_text()
    require("def expected_steer_cut(" in event_src, "mpurnell1 quiet fault classification missing")
    require("SUBARU_CUT_FADE_FRAMES = int(0.5 / DT_CTRL)" in event_src,
            "Quiet fault fade window missing")
    require("self.steer_fault_frames > SUBARU_CUT_FADE_FRAMES" in event_src,
            "Quiet fault temporal filter missing")
    require("events.add(EventName.steerUnavailable)" in event_src,
            "Permanent EPS-fault alert must not be suppressed")
    require("one_blinker and (lateral_active or carstate.steerFaultTemporary)" in desire_src,
            "Steering handback blinker guard missing")
    require("SnGCarController.create_stop_and_go" in controller_src,
            "Subaru stop-and-go integration lost")
    require("common_fault_avoidance(" in controller_src,
            "Steering-rate limiter lost")
    print("PASS: 15 synthetic EPS gate transitions and cross-module steering/SnG invariants")
    print("LIMITATION: No CAN replay, panda safety test, steering rack, or road-test verification")


if __name__ == "__main__":
    run()
