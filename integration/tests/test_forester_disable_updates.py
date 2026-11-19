#!/usr/bin/env python3
"""Check Forester's visible Software-tab update switch and updater wiring.

Static source contract tests run on Ubuntu Actions without a Comma UI or raylib.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOFTWARE = ROOT / "openpilot/selfdrive/ui/sunnypilot/layouts/settings/software.py"
SETTINGS = ROOT / "openpilot/selfdrive/ui/sunnypilot/layouts/settings/settings.py"
UPDATER = ROOT / "openpilot/system/updated/updated.py"
PARAMS = ROOT / "openpilot/common/params_keys.h"


class DisableUpdatesSoftwareTabTests(unittest.TestCase):
  def test_software_tab_uses_the_custom_sunnypilot_panel(self):
    src = SETTINGS.read_text()
    self.assertIn("from openpilot.selfdrive.ui.sunnypilot.layouts.settings.software import SoftwareLayoutSP", src)
    self.assertIn('OP.PanelType.SOFTWARE: PanelInfo(tr_noop("Software"), SoftwareLayoutSP()', src)

  def test_toggle_is_visible_even_without_advanced_controls(self):
    src = SOFTWARE.read_text()
    tree = ast.parse(src)
    panel = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "SoftwareLayoutSP")
    update = next(f for f in panel.body if isinstance(f, ast.FunctionDef) and f.name == "_update_state")
    lines = ast.get_source_segment(src, update)
    self.assertIsNotNone(lines)
    self.assertIn("self.disable_updates_toggle.set_visible(True)", lines)
    self.assertNotIn('ShowAdvancedControls', lines)

  def test_toggle_uses_updater_parameter_and_reboot(self):
    src = SOFTWARE.read_text()
    for snippet in (
      'lambda: tr("Disable Updates")',
      'initial_state=ui_state.params.get_bool("DisableUpdates")',
      'callback=self._on_disable_updates_toggled',
      'self.disable_updates_toggle.action_item.set_enabled(ui_state.is_offroad())',
      'ui_state.params.put_bool("DisableUpdates", self.disable_updates_toggle.action_item.get_state())',
      'ui_state.params.put_bool("DoReboot", True)',
      'self.disable_updates_toggle.action_item.set_state(ui_state.params.get_bool("DisableUpdates"))',
    ):
      with self.subTest(snippet=snippet):
        self.assertIn(snippet, src)

  def test_disable_updates_is_persistent_and_enabled_by_default(self):
    params = PARAMS.read_text()
    self.assertIn('{"DisableUpdates", {PERSISTENT | BACKUP, BOOL, "1"}}', params)

  def test_private_upload_defaults_and_gates(self):
    params = PARAMS.read_text()
    manager = (ROOT / "openpilot/system/manager/process_config.py").read_text()
    for value in (
      '{"ForesterAllowUploads", {PERSISTENT | BACKUP, BOOL, "0"}}',
      '{"OnroadUploads", {PERSISTENT | BACKUP, BOOL, "0"}}',
      '{"RecordFront", {PERSISTENT | BACKUP, BOOL, "0"}}',
      '{"RecordAudio", {PERSISTENT | BACKUP, BOOL, "0"}}',
    ):
      self.assertIn(value, params)
    self.assertIn('if not params.get_bool("ForesterAllowUploads"):', manager)
    self.assertIn('return params.get_bool("ForesterAllowUploads") and use_sunnylink_uploader(params)', manager)

  def test_private_test_mode_blocks_known_network_daemons(self):
    params = PARAMS.read_text()
    manager = (ROOT / "openpilot/system/manager/process_config.py").read_text()
    registration = (ROOT / "openpilot/system/athena/registration.py").read_text()
    self.assertIn('{"ForesterPrivateTestMode", {PERSISTENT | BACKUP, BOOL, "1"}}', params)
    self.assertIn("FORESTER_PRIVATE_TEST_MODE = True", manager)
    for name in ("manage_athenad", "manage_sunnylinkd", "sunnylink_registration_manager",
                 "sunnylink_uploader", "uploader", "updated", "models_manager", "mapd_manager"):
      self.assertIn(name, manager)
    self.assertIn("if FORESTER_PRIVATE_TEST_MODE:", registration)
    self.assertIn("return dongle_id", registration)

  def test_updater_exits_early_when_disabled(self):
    src = UPDATER.read_text()
    tree = ast.parse(src)
    main = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "main")
    main_source = ast.get_source_segment(src, main)
    self.assertIsNotNone(main_source)
    self.assertIn('if params.get_bool("DisableUpdates"):', main_source)
    self.assertIn('exit(0)', main_source)

if __name__ == "__main__":
  unittest.main()
