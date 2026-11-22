"""Isolated Subaru SnG regression tests using the actual pinned donor classes.

Uses AST extraction to execute the unmodified SnG class/function bodies with fake CAN
dependencies. Validates control-flow/flags but not firmware, DBC compilation or car behavior.
"""
import ast
import copy
import enum
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "integration/donor/opendbc/sunnypilot/car/subaru/stop_and_go.py"
INTERFACE = ROOT / "integration/legacy-overlay/opendbc_repo/opendbc/sunnypilot/car/interfaces.py"
SAFETY = ROOT / "integration/donor/opendbc/safety/modes/subaru.h"
SAFETY_COMMON = ROOT / "integration/donor/opendbc/safety/modes/subaru_common.h"
CONTROLLER = ROOT / "integration/donor/opendbc/car/subaru/carcontroller.py"
CARSTATE = ROOT / "integration/donor/opendbc/car/subaru/carstate.py"


class SubaruFlags(enum.IntFlag):
    GLOBAL_GEN2 = 4
    PREGLOBAL = 16
    HYBRID = 32


class SubaruFlagsSP(enum.IntFlag):
    STOP_AND_GO = 1
    STOP_AND_GO_MANUAL_PARKING_BRAKE = 2


class SubaruSafetyFlagsSP:
    STOP_AND_GO = 1


class FakeSender:
    @staticmethod
    def create_throttle(packer, CP, throttle_msg, resume):
        return ("throttle", bool(resume))

    @staticmethod
    def create_brake_pedal(packer, CP, brake_msg, resume):
        return ("brake", bool(resume))


class Bus(enum.StrEnum):
    pt = "pt"


def load_classes():
    tree = ast.parse(SOURCE.read_text())
    names = {"SnGCarController", "SnGCarState"}
    nodes = [
        node for node in tree.body
        if (isinstance(node, ast.ClassDef) and node.name in names)
        or (isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id in {"_SNG_ACC_MIN_DIST", "_SNG_ACC_MAX_DIST"}
                    for t in node.targets))
    ]
    assert len(nodes) == 4, "Unexpected SnG source layout"
    namespace = {
        "structs": SimpleNamespace(CarParams=object, CarParamsSP=object,
                                   CarControl=object, CarState=object),
        "CarStateBase": object, "CanData": tuple, "Bus": Bus,
        "CANParser": object, "StrEnum": enum.StrEnum, "SubaruFlags": SubaruFlags,
        "SubaruFlagsSP": SubaruFlagsSP, "subarucan_ext": FakeSender(),
        "DT_CTRL": 0.01, "copy": copy,
    }
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), namespace)
    return namespace["SnGCarController"], namespace["SnGCarState"]


def load_legacy_init():
    tree = ast.parse(INTERFACE.read_text())
    functions = [n for n in tree.body
                 if isinstance(n, ast.FunctionDef) and n.name == "_initialize_stop_and_go"]
    assert len(functions) == 1, "Missing legacy SnG parameter initializer"
    namespace = {
        "structs": SimpleNamespace(CarParams=object, CarParamsSP=object),
        "SubaruFlags": SubaruFlags, "SubaruFlagsSP": SubaruFlagsSP,
        "SubaruSafetyFlagsSP": SubaruSafetyFlagsSP,
    }
    exec(compile(ast.fix_missing_locations(ast.Module(body=functions, type_ignores=[])),
                 str(INTERFACE), "exec"), namespace)
    return namespace["_initialize_stop_and_go"]


Controller, State = load_classes()
initialize_sng = load_legacy_init()


def controller(enabled=True, manual=False):
    cp = SimpleNamespace(flags=0)
    flag = (SubaruFlagsSP.STOP_AND_GO_MANUAL_PARKING_BRAKE
            if manual else SubaruFlagsSP.STOP_AND_GO)
    cp_sp = SimpleNamespace(flags=flag if enabled else 0)
    return Controller(cp, cp_sp)


def inputs(distance=3.5, lead=True, standstill=True, enabled=True):
    cc = SimpleNamespace(enabled=enabled,
                         hudControl=SimpleNamespace(leadVisible=lead))
    cs = SimpleNamespace(es_distance_msg={"Close_Distance": distance},
                         out=SimpleNamespace(standstill=standstill),
                         throttle_msg={}, brake_pedal_msg={})
    return cc, cs


class TestSubaruSnG(unittest.TestCase):
    def test_controller_and_carstate_call_sng(self):
        self.assertIn("SnGCarController.__init__", CONTROLLER.read_text())
        self.assertIn("SnGCarController.create_stop_and_go", CONTROLLER.read_text())
        self.assertIn("SnGCarState.update", CARSTATE.read_text())

    def test_unset_flags_emit_no_sng_can(self):
        ctrl = controller(enabled=False)
        cc, cs = inputs()
        self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 0), [])

    def test_epb_resume_only_when_lead_gap_increases(self):
        ctrl = controller()
        cc, cs = inputs(distance=2.5)
        self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 0),
                         [("throttle", False), ("brake", False)])
        cs.es_distance_msg["Close_Distance"] = 3.5
        self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 1),
                         [("throttle", True)])
        for frame in range(2, 16):
            self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, frame)[0],
                             ("throttle", True))
        self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 16)[0],
                         ("throttle", False))

    def test_no_resume_without_visible_lead_or_enabled_control(self):
        for lead, enabled in ((False, True), (True, False)):
            with self.subTest(lead=lead, enabled=enabled):
                ctrl = controller()
                cc, cs = inputs(2.5, lead=lead, enabled=enabled)
                ctrl.create_stop_and_go(None, cc, cs, 0)
                cs.es_distance_msg["Close_Distance"] = 3.5
                self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 1)[0],
                                 ("throttle", False))

    def test_manual_brake_hold_and_preglobal_threshold(self):
        for preglobal, first_active in ((False, 52), (True, 78)):
            with self.subTest(preglobal=preglobal):
                ctrl = controller(manual=True)
                if preglobal:
                    ctrl.CP.flags = SubaruFlags.PREGLOBAL
                cc, cs = inputs()
                self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, 0)[-1],
                                 ("brake", False))
                self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, first_active)[-1],
                                 ("brake", True))
                cs.out.standstill = False
                self.assertEqual(ctrl.create_stop_and_go(None, cc, cs, first_active + 2)[-1],
                                 ("brake", False))

    def test_2025_initializer_defaults_and_safety_flag(self):
        cp = SimpleNamespace(brand="subaru", flags=0)
        sp = SimpleNamespace(flags=0, safetyParam=0)
        initialize_sng(cp, sp, {})
        self.assertEqual(sp.flags, 0)
        self.assertEqual(sp.safetyParam, 0)
        initialize_sng(cp, sp, {"SubaruStopAndGo": "1"})
        self.assertTrue(sp.flags & SubaruFlagsSP.STOP_AND_GO)
        self.assertTrue(sp.safetyParam & SubaruSafetyFlagsSP.STOP_AND_GO)

    def test_manual_flag_and_gen2_exclusion(self):
        cp = SimpleNamespace(brand="subaru", flags=0)
        sp = SimpleNamespace(flags=0, safetyParam=0)
        initialize_sng(cp, sp, {"SubaruStopAndGoManualParkingBrake": "1"})
        self.assertTrue(sp.flags & SubaruFlagsSP.STOP_AND_GO_MANUAL_PARKING_BRAKE)
        self.assertTrue(sp.safetyParam & SubaruSafetyFlagsSP.STOP_AND_GO)
        gen2 = SimpleNamespace(brand="subaru", flags=SubaruFlags.GLOBAL_GEN2)
        gen2_sp = SimpleNamespace(flags=0, safetyParam=0)
        initialize_sng(gen2, gen2_sp, {"SubaruStopAndGo": "1"})
        self.assertEqual(gen2_sp.flags, 0)

    def test_donor_safety_has_sng_allowlist_and_safety_param(self):
        self.assertIn("SUBARU_STOP_AND_GO_TX_MSGS", SAFETY.read_text())
        self.assertIn("subaru_stop_and_go_tx_msgs", SAFETY.read_text())
        self.assertIn("GET_FLAG(current_safety_param_sp, SUBARU_PARAM_SP_STOP_AND_GO)",
                      SAFETY_COMMON.read_text())


if __name__ == "__main__":
    unittest.main()
