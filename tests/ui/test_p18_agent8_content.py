#!/usr/bin/env python3
"""Integrity and determinism tests for the p18 agent-8 runtime-content evidence.

Run from the repository root:

  python tests/ui/test_p18_agent8_content.py -v
  python -m unittest discover -s tests/ui -p "test_p18_agent8_content.py" -v

Reads only committed repository files (analysis/ui/**, data/localization/**,
analysis/gameplay/**, tools/ui/p18_agent8_content_extract.py). No original game
files are needed: the read-only exe probe recorded in the artifact is historical
evidence, not re-run here.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
GENERATOR = REPO_ROOT / "tools" / "ui" / "p18_agent8_content_extract.py"
OUTPUT = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent8_content.json"

EXPECTED_SIZE = 177494
EXPECTED_SHA256 = "f45e917e63c37c280375a8266091167926fc9bfa2968a413a1abbb25fb751647"

SCHEMA = "dgps4.ui_runtime_content/1"

_cache = {}


def _doc():
    if "doc" not in _cache:
        with OUTPUT.open("r", encoding="utf-8") as fh:
            _cache["doc"] = json.load(fh)
    return _cache["doc"]


class P18Agent8ContentTests(unittest.TestCase):
    def test_output_pinned(self):
        data = OUTPUT.read_bytes()
        self.assertEqual(len(data), EXPECTED_SIZE)
        self.assertEqual(hashlib.sha256(data).hexdigest(), EXPECTED_SHA256)

    def test_generator_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(GENERATOR), "--root", str(REPO_ROOT), "--check", "--quiet"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_schema_and_checks_clean(self):
        doc = _doc()
        self.assertEqual(doc["schema"], SCHEMA)
        self.assertEqual(doc["generator"], "tools/ui/p18_agent8_content_extract.py")
        checks = doc["checks"]
        self.assertGreaterEqual(len(checks), 400)
        failed = [c for c in checks if not c["ok"]]
        self.assertEqual(failed, [])
        self.assertEqual(doc["summary"]["checks_failed"], 0)
        self.assertEqual(doc["summary"]["checks_total"], len(checks))

    def test_layout_expansion_counts(self):
        doc = _doc()
        layouts = doc["layouts"]
        self.assertEqual(layouts["WB_Setting"]["own_widgets"], 44)
        self.assertEqual(layouts["WB_Setting"]["expanded_nodes"], 191)
        self.assertEqual(layouts["WB_LanguageSelect"]["own_widgets"], 7)
        self.assertEqual(layouts["WB_LanguageSelect"]["expanded_nodes"], 9)
        self.assertEqual(layouts["WB_Setting_ChoiceButtonLang"]["expanded_nodes"], 5)
        self.assertEqual(layouts["WB_Setting_TabButton"]["expanded_nodes"], 5)
        self.assertEqual(layouts["WB_Setting_OptionRow"]["expanded_nodes"], 6)
        self.assertEqual(layouts["WB_Setting_VolumeRow"]["expanded_nodes"], 11)
        for name, info in layouts.items():
            self.assertEqual(info["expanded_nodes"] >= info["own_widgets"], True, name)
        self.assertEqual(doc["summary"]["settings_after_append_nodes"], 266)
        self.assertEqual(doc["summary"]["language_select_after_append_nodes"], 84)

    def test_rows_and_settings_items(self):
        doc = _doc()
        items = doc["setting_items"]
        self.assertEqual(len(items), 16)
        self.assertEqual([i["index"] for i in items], list(range(16)))
        no_row = [i["name"] for i in items if i["row_kind"] == "none"]
        self.assertEqual(no_row, ["Language"])
        rows = [i for i in items if i["row_kind"] != "none"]
        self.assertEqual(len(rows), 15)
        self.assertEqual(sum(1 for i in rows if i["row_kind"] == "option"), 8)
        self.assertEqual(sum(1 for i in rows if i["row_kind"] == "volume"), 7)
        self.assertTrue(all(i["row_path"] for i in rows))
        self.assertTrue(all(i["value_path"] for i in rows))
        by_name = {i["name"]: i for i in items}
        # volume/numeric range sources recorded on the artifact
        self.assertEqual(by_name["VolumeMaster"]["range"], {"source": "native_constant", "min": 0, "max": 100, "step": 1})
        self.assertEqual(by_name["LookSensitivity"]["range"], {"source": "native_constant", "min": 10, "max": 100, "step": 10})
        self.assertEqual(by_name["SearchMoveSpeed"]["range"], {"source": "extracted_row_default", "min": 50, "max": 130, "step": 10})
        self.assertEqual(by_name["SearchMoveSpeed"]["extracted_row_range"], {"MinValue": 50, "MaxValue": 130, "Interval": 10})
        self.assertEqual(by_name["SearchFieldOfView"]["extracted_row_range"], {"MinValue": 70, "MaxValue": 110, "Interval": None})
        # static option key orders verified against the exe probe
        self.assertEqual(
            [e["key"] for e in by_name["WindowMode"]["options"]["entries"]],
            ["SYS_05BTN_SET_078", "SYS_05BTN_SET_079", "SYS_05BTN_SET_080"],
        )
        self.assertEqual(
            [e["key"] for e in by_name["TextSpeed"]["options"]["entries"]],
            ["SYS_05BTN_SET_084", "SYS_05BTN_SET_085", "SYS_05BTN_SET_086", "SYS_05BTN_SET_087"],
        )
        self.assertEqual(
            [e["key"] for e in by_name["LookInvert"]["options"]["entries"]],
            ["SYS_05BTN_SET_038", "SYS_05BTN_SET_037"],
        )

    def test_tabs_and_languages(self):
        doc = _doc()
        tabs = doc["tabs"]
        self.assertEqual([t["name"] for t in tabs], ["TabBasic", "TabSound", "TabLanguage"])
        self.assertEqual([t["page"] for t in tabs], ["PageBasic", "PageSound", "PageLanguage"])
        self.assertEqual(tabs[0]["label_en"], "General Settings")
        self.assertEqual(tabs[1]["label_en"], "Sound Settings")
        self.assertEqual(tabs[2]["label_en"], "Language Settings")
        self.assertEqual(
            [t["description_en"] for t in tabs],
            ["Change general settings.", "Change sound settings.", "Change language settings."],
        )
        langs = doc["languages"]
        self.assertEqual(len(langs), 15)
        self.assertEqual(
            [l["culture_name"] for l in langs],
            ["en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de", "es-ES", "es-419",
             "it", "pt-BR", "pl", "tr", "th"],
        )
        self.assertEqual([l["child_name"] for l in langs], ["Lang_%03d" % (i * 10) for i in range(15)])
        self.assertTrue(all(l["display_name_same_in_all_15_locales"] for l in langs))
        self.assertEqual(langs[0]["display_name"], "English")
        self.assertEqual(langs[2]["display_name"], "简体中文")
        self.assertEqual(langs[14]["display_name"], "ไทย")

    def test_geometry_and_targets(self):
        doc = _doc()
        geom = doc["layout_geometry"]
        for key in ("WB_Setting.LanguageButtonPanel", "WB_LanguageSelect.LanguageButtonBox"):
            grid = geom[key]
            self.assertEqual(grid["panel_class"], "UniformGridPanel")
            self.assertEqual(grid["parent_size_override"], {"width": 1500.0, "height": 350.0})
            self.assertEqual(grid["slot_padding"], {"Left": 10.0, "Top": 10.0, "Right": 10.0, "Bottom": 10.0})
            self.assertEqual(grid["appended_button_count"], 15)
            self.assertEqual(grid["row_occupancy"], [4, 4, 4, 3])
        choice = geom["WB_Setting.ChoiceButtonLang"]
        self.assertEqual(choice["root_width_override"], 300.0)
        self.assertEqual(choice["root_height_override"], 56.0)
        self.assertEqual(choice["selected_image_default_visibility"], "ESlateVisibility::Collapsed")
        self.assertEqual(choice["selected_image_brush_texture"], "Base_Button_Hovered_")
        targets = doc["layout_targets"]
        self.assertTrue(all(t["found"] for t in targets))
        self.assertGreaterEqual(len(targets), 40)

    def test_native_evidence_and_conflicts(self):
        doc = _doc()
        native = doc["native_functions"]
        vm = {f["name"]: f for f in native["classes"]["BCS_ViewModel_Setting"]}
        self.assertEqual(len(vm), 26)
        self.assertEqual(vm["GetOptionTexts"]["analyzed_va"], "0x144e96200")
        self.assertEqual(vm["GetValueText"]["analyzed_va"], "0x144e96f30")
        self.assertEqual(vm["GetSelectedIndex"]["analyzed_va"], "0x144e96bf0")
        self.assertIn("0x144e96ce0", vm["StepSelectedIndex"]["direct_call_targets"])
        self.assertIn("0x144e96160", vm["StepSelectedIndex"]["direct_call_targets"])
        self.assertIn("%d%%", vm["GetValueText"]["strings"])
        probe = doc["native_exe_probe"]
        self.assertEqual(probe["GetValueText"]["va"], "0x144e96f30")
        self.assertEqual(probe["GetOptionTexts"]["va"], "0x144e96200")
        self.assertEqual(len(probe["GetOptionTexts"]["jump_targets"]), 14)
        self.assertEqual(probe["GetOptionTexts"]["quality_key_table_0x14874f7a0"][0]["key"], "SYS_05BTN_SET_075")
        option_lists = probe["option_list_functions"]
        self.assertEqual(
            [e["text"] for e in option_lists["GetTextSpeedOptions"]["entries"]],
            ["Slow", "Normal", "Fast", "MAX"],
        )
        self.assertEqual(option_lists["GetTextSpeedOptions"]["count"], 4)
        self.assertEqual(
            [e["text"] for e in option_lists["GetScreenResolutionOptions"]["entries"]],
            ["854x480", "1024x576", "1280x720", "1600x900", "1920x1080", "2560x1440", "3840x2160"],
        )
        self.assertEqual(
            [e["text"] for e in option_lists["GetWindowModeOptions"]["entries"]],
            ["WINDOWED", "BORDERLESS", "FULLSCREEN"],
        )
        self.assertEqual(
            [e["text"] for e in option_lists["GetFramerateOptions"]["entries"]],
            ["30FPS", "60FPS"],
        )
        unresolved = {c["id"] for c in doc["conflicts_and_unresolved"]}
        for expected in (
            "window_mode_order_conflict",
            "row_volume_master_item_omitted",
            "quality_level_count_runtime",
            "resolution_pair_lists_runtime",
            "keyboard_layout_list_runtime",
            "numeric_text_helper_role",
            "language_list_runtime",
        ):
            self.assertIn(expected, unresolved)

    def test_localization_coverage_direct_in_all_locales(self):
        doc = _doc()
        cov = doc["localization_coverage"]
        self.assertEqual(cov["supported_locales"], 15)
        self.assertEqual(cov["used_set_keys"], 38)
        self.assertEqual(cov["used_lng_keys"], 15)
        # Every consumed key is directly present in all 15 locales (no
        # English fallback needed), including the mixed-case pt-BR / zh-Hans /
        # zh-Hant locale keys that LocalizationStore normalises on load.
        self.assertEqual(cov["used_set_keys_direct_in_all_15_locales"], 38)
        self.assertEqual(cov["used_set_keys_with_locale_fallback"], [])
        self.assertEqual(cov["used_lng_keys_direct_in_all_15_locales"], 15)
        self.assertEqual(cov["used_lng_keys_with_locale_fallback"], [])
        names = {c["name"] for c in doc["checks"]}
        self.assertIn("localization.all_used_set_keys_direct_in_all_locales", names)
        self.assertIn("localization.all_used_lng_keys_direct_in_all_locales", names)

    def test_inputs_hashes_recomputed(self):
        doc = _doc()
        self.assertGreaterEqual(len(doc["inputs"]), 10)
        for item in doc["inputs"]:
            path = REPO_ROOT / item["path"]
            self.assertTrue(path.is_file(), item["path"])
            data = path.read_bytes()
            self.assertEqual(len(data), item["bytes"], item["path"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"], item["path"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
