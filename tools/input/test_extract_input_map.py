"""Tests for tools/input/extract_input_map.py and analysis/input/input_map.json.

Run with:
  python -m unittest discover -s tools/input -p "test_*.py" -v

The structural tests always run against the committed JSON. The cache-backed
regeneration tests run only when the original Steam Input cache and extracted
UE5 cache are present on the host (same cache contract as the extractor).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import extract_input_map as ex  # noqa: E402

INPUT_MAP_PATH = REPO_ROOT / "analysis" / "input" / "input_map.json"


def find_original_cache() -> Path | None:
    try:
        return ex.find_steaminput_dir(None)
    except FileNotFoundError:
        return None


def find_extracted_cache() -> Path | None:
    try:
        return ex.find_extracted_root(None)
    except FileNotFoundError:
        return None


class HelperTests(unittest.TestCase):
    def test_parse_vector_text(self):
        self.assertEqual(
            ex.parse_vector_text("X=2.000 Y=70.000 Z=1.000"),
            {"x": 2.0, "y": 70.0, "z": 1.0},
        )
        self.assertEqual(ex.parse_vector_text("X=-0.25"), {"x": -0.25})
        self.assertIsNone(ex.parse_vector_text(""))
        self.assertIsNone(ex.parse_vector_text(None))

    def test_parse_ini_document_preserves_order_duplicates_and_operators(self):
        text = (
            "; comment\n"
            "\n"
            "[/Script/Test]\n"
            "Plain=Value\n"
            "+Array=One\n"
            "-Array=Old\n"
            ".Array=Dot\n"
            "Plain=Second\n"
            "[Other]\n"
            "Flag=True\n"
        )
        sections = ex.parse_ini_document(text)
        self.assertEqual([s["name"] for s in sections], ["/Script/Test", "Other"])
        entries = sections[0]["entries"]
        self.assertEqual([e["key"] for e in entries], ["Plain", "Array", "Array", "Array", "Plain"])
        self.assertEqual([e["op"] for e in entries], ["", "+", "-", ".", ""])
        self.assertEqual([e["value"] for e in entries], ["Value", "One", "Old", "Dot", "Second"])
        self.assertEqual([e["line"] for e in entries], [4, 5, 6, 7, 8])
        flat = ex.flatten_ini(sections)
        self.assertEqual(len(flat), 6)
        self.assertEqual(ex.find_section(sections, "Other")[0]["value"], "True")
        self.assertEqual(ex.section_entries(sections)["Other"][0]["key"], "Flag")

    def test_parse_axis_config(self):
        parsed = ex.parse_axis_config(
            '(AxisKeyName="Gamepad_RightX",AxisProperties=(DeadZone=0.25,Sensitivity=1.0,'
            "Exponent=1.0,bInvert=False))"
        )
        self.assertEqual(parsed["axis_key_name"], "Gamepad_RightX")
        self.assertEqual(
            parsed["properties"],
            {"DeadZone": 0.25, "Sensitivity": 1.0, "Exponent": 1.0, "bInvert": False},
        )
        self.assertIsNone(ex.parse_axis_config("not an axis"))

    def test_typed_ini_value(self):
        self.assertIs(ex.typed_ini_value("True"), True)
        self.assertIs(ex.typed_ini_value("False"), False)
        self.assertEqual(ex.typed_ini_value("-10"), -10)
        self.assertEqual(ex.typed_ini_value("0.011110"), 0.011110)
        self.assertEqual(ex.typed_ini_value("/Script/EnhancedInput"), "/Script/EnhancedInput")

    def test_parse_ref(self):
        info = ex.parse_ref(
            "InputModifierNegate'/Game/Bacchus/Gameplay/Input/IMC_MainGame.IMC_MainGame:InputModifierNegate_0'"
        )
        self.assertEqual(info["class"], "InputModifierNegate")
        self.assertEqual(info["package"], "/Game/Bacchus/Gameplay/Input/IMC_MainGame")
        self.assertEqual(info["object"], "IMC_MainGame")
        self.assertEqual(info["subobject"], "InputModifierNegate_0")
        none_info = ex.parse_ref("None")
        self.assertIsNone(none_info["class"])
        self.assertEqual(none_info["object"], "None")

    def test_modifier_effective_defaults_and_serialized_overrides(self):
        eff, note, conf = ex.modifier_effective("InputModifierNegate", {"bX": False, "bZ": False})
        self.assertEqual(eff, {"bX": False, "bY": True, "bZ": False})
        self.assertEqual(conf, "engine_default")
        self.assertIsNotNone(note)

        eff, _note, conf = ex.modifier_effective("InputModifierNegate", {})
        self.assertEqual(eff, {"bX": True, "bY": True, "bZ": True})
        self.assertEqual(conf, "engine_default")

        eff, _note, conf = ex.modifier_effective("InputModifierSwizzleAxis", {})
        self.assertEqual(eff, {"order": "YXZ"})
        self.assertEqual(conf, "engine_default")

        eff, _note, conf = ex.modifier_effective("InputModifierDeadZone", {})
        self.assertEqual(eff, {"lower_threshold": 0.2, "upper_threshold": 1.0, "type": "Radial"})
        self.assertEqual(conf, "engine_default")

        eff, _note, conf = ex.modifier_effective("InputModifierScalar", {})
        self.assertEqual(eff, {"scalar": {"x": 1.0, "y": 1.0, "z": 1.0}})
        self.assertEqual(conf, "engine_default")
        eff, note, conf = ex.modifier_effective("InputModifierScalar", {"Scalar": "X=90.000 Y=70.000 Z=1.000"})
        self.assertEqual(eff, {"scalar": {"x": 90.0, "y": 70.0, "z": 1.0}})
        self.assertIsNone(note)
        self.assertEqual(conf, "confirmed")

        eff, _note, conf = ex.modifier_effective(
            "InputModifierResponseCurveExponential", {"CurveExponent": "X=2.000 Y=2.000 Z=2.000"}
        )
        self.assertEqual(eff, {"curve_exponent": {"x": 2.0, "y": 2.0, "z": 2.0}})
        self.assertEqual(conf, "confirmed")

        eff, note, conf = ex.modifier_effective("BCS_InputModifier_LookSettings", {})
        self.assertEqual(eff, {"device": "EBCS_LookInputDevice::Mouse"})
        self.assertEqual(conf, "inferred_default")
        self.assertIn("Mouse=0, Gamepad=1", note)
        eff, _note, conf = ex.modifier_effective(
            "BCS_InputModifier_LookSettings", {"Device": "EBCS_LookInputDevice::Gamepad"}
        )
        self.assertEqual(eff, {"device": "EBCS_LookInputDevice::Gamepad"})
        self.assertEqual(conf, "confirmed")

        eff, note, conf = ex.modifier_effective("InputModifierSmooth", {})
        self.assertEqual(eff, {})
        self.assertEqual(conf, "confirmed_no_serialized_parameters")
        self.assertIn("zero reflected properties", note)

    def test_legacy_relative_for(self):
        self.assertEqual(
            ex.legacy_relative_for("Bacchus/Gameplay/Input/IMC_Menu.uasset"),
            "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Input/IMC_Menu.uasset",
        )
        self.assertEqual(
            ex.legacy_relative_for("Plugins/UINavigation/Content/Input/IMC_Menu.uasset"),
            "PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/Content/Input/IMC_Menu.uasset",
        )

    def test_render_json_bytes_is_deterministic_utf8_lf(self):
        document = {"schema": ex.SCHEMA, "japanese": "ゲーム", "values": [1, 2, 3]}
        first = ex.render_json_bytes(document)
        second = ex.render_json_bytes(document)
        self.assertEqual(first, second)
        self.assertTrue(first.endswith(b"\n"))
        self.assertNotIn(b"\r\n", first)
        self.assertIn("ゲーム".encode("utf-8"), first)
        self.assertEqual(json.loads(first.decode("utf-8")), document)

    def test_scan_lookup(self):
        rows = [{"quoted_pattern": "layers", "total_matches": 0}, {"quoted_pattern": "gyro", "total_matches": 0}]
        self.assertEqual(ex.scan_lookup(rows, "GYRO")["total_matches"], 0)
        with self.assertRaises(ValueError):
            ex.scan_lookup(rows, "touchpad")

    def test_collect_exe_messages(self):
        synthetic = {
            "reflected_region": {
                "strings": [{"offset": i, "text": msg} for i, msg in enumerate(ex.EXPECTED_EXE_MESSAGES)]
            }
        }
        collected = ex.collect_exe_messages(synthetic)
        self.assertEqual(len(collected), len(ex.EXPECTED_EXE_MESSAGES))
        self.assertTrue(all(item["matches"] for item in collected))
        with self.assertRaises(ValueError):
            ex.collect_exe_messages({"reflected_region": {"strings": []}})


class CommittedInputMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = INPUT_MAP_PATH
        cls.raw = cls.path.read_bytes()
        cls.text = cls.raw.decode("utf-8")
        cls.doc = json.loads(cls.text)

    def test_metadata_encoding_and_portability(self):
        self.assertTrue(self.raw.endswith(b"\n"))
        self.assertNotIn(b"\r\n", self.raw)
        doc = self.doc
        self.assertEqual(doc["schema"], "dgps4-input-map-v1")
        self.assertEqual(doc["task"], "b07")
        self.assertEqual(doc["agent"], "agent-39")
        self.assertEqual(doc["generated_by"], "tools/input/extract_input_map.py")
        for key in (
            "summary",
            "provenance",
            "steam_input",
            "bridge_plugin",
            "native_enhanced_input",
            "logical_actions",
            "camera_gyro_touchpad",
            "steam_vs_native",
            "ps4_implementation",
            "cooked_references",
            "script_classes",
            "open_questions_blockers",
        ):
            self.assertIn(key, doc)
        for level in ("confirmed", "engine_default", "hypothesis", "unverified_blocker"):
            self.assertIn(level, doc["confidence_legend"])
        # Portable derived data: no host absolute cache paths or secrets.
        self.assertNotIn("dgps4-cache", self.text)
        self.assertNotIn("C:\\\\", self.text)
        self.assertNotIn("PROJECT_TOKEN", self.text)
        summary = doc["summary"]
        self.assertEqual(summary["steam_input_action_sets"], 2)
        self.assertEqual(summary["steam_input_actions"], 21)
        self.assertEqual(summary["steam_input_controllers"], 9)
        self.assertEqual(summary["steam_canonical_bindings_per_controller"], 25)
        self.assertEqual(summary["bridge_digital_mappings"], 18)
        self.assertEqual(summary["bridge_analog_mappings"], 3)
        self.assertEqual(summary["bridge_mapped_vdf_actions"], 21)
        self.assertEqual(summary["native_input_actions"], 21)
        self.assertEqual(summary["native_input_mapping_contexts"], 7)
        self.assertEqual(summary["native_mappings"], 83)
        self.assertEqual(summary["logical_actions"], 15)
        self.assertEqual(summary["cooked_input_assets"], 31)
        self.assertEqual(summary["ps4_layout_fields"], 16)

    def test_provenance_hashes_match_committed_files(self):
        for key, entry in self.doc["provenance"]["committed_derived_inputs"].items():
            path = REPO_ROOT / entry["file"]
            self.assertTrue(path.is_file(), f"{key}: missing {path}")
            raw = path.read_bytes()
            self.assertEqual(len(raw), entry["bytes"], key)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"], key)
        for entry in self.doc["provenance"]["staged_configs"]:
            self.assertEqual(len(entry["sha256"]), 64)
            self.assertGreater(entry["bytes"], 0)
        self.assertEqual(len(self.doc["provenance"]["steaminput"]["controller_vdfs"]), 9)

    def test_steam_input_manifest_and_controller_vdfs(self):
        steam = self.doc["steam_input"]
        manifest = steam["manifest"]
        self.assertEqual(manifest["source"]["manifest_sha256"], "008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4")
        self.assertEqual([s["name"] for s in manifest["action_sets"]], ["GameControls", "SearchControls"])
        self.assertEqual([len(s["actions"]) for s in manifest["action_sets"]], [10, 11])
        self.assertEqual(len(manifest["canonical_bindings"]), 25)
        self.assertEqual(manifest["localization"]["japanese"]["Set_Game"], "ゲーム")
        self.assertEqual(manifest["localization"]["japanese"]["Action_Interact"], "インタラクト / 決定")
        self.assertEqual(manifest["action_sets"][0]["title_english"], "Game")
        self.assertEqual(manifest["action_sets"][1]["title_english"], "Exploration")
        controllers = steam["controllers"]
        self.assertEqual(len(controllers), 9)
        self.assertEqual([c["file"] for c in controllers], sorted(c["file"] for c in controllers))
        for controller in controllers:
            self.assertEqual(controller["version"], "3")
            self.assertEqual(controller["revision"], "3")
            self.assertEqual(controller["preset_names"], ["GameControls", "SearchControls"])
            self.assertEqual(controller["canonical_binding_count"], 25)
            if controller["file"] in ("steam_controller_2026.vdf", "steam_deck_controller.vdf"):
                self.assertEqual(controller["activator_names"], ["Full_Press", "Soft_Press"])
            else:
                self.assertEqual(controller["activator_names"], ["Full_Press"])
        extras = [c for c in controllers if c["extra_bindings"]]
        self.assertEqual(
            sorted(c["file"] for c in extras),
            ["steam_controller_2026.vdf", "steam_deck_controller.vdf"],
        )
        for controller in extras:
            self.assertEqual(len(controller["extra_bindings"]), 2)
            self.assertEqual(
                sorted(e["preset"] for e in controller["extra_bindings"]),
                ["GameControls", "SearchControls"],
            )
            for extra in controller["extra_bindings"]:
                self.assertEqual(extra["source"], "right_trackpad")
                self.assertEqual(extra["binding"], "mouse_button LEFT")
                self.assertEqual(extra["activator"], "Soft_Press")
                self.assertEqual(extra["mode"], "absolute_mouse")
                self.assertEqual(extra["group"], "10" if extra["preset"] == "GameControls" else "11")

        tokens = {row["quoted_pattern"]: row for row in steam["vdf_token_scan"]}
        for feature in ("layers", "gyro", "touchpad", "touch_menu", "flickstick", "radial_menu"):
            self.assertEqual(tokens[feature]["total_matches"], 0, feature)
        self.assertEqual(tokens["Full_Press"]["total_matches"], 198)
        self.assertEqual(tokens["Soft_Press"]["total_matches"], 4)
        self.assertEqual(sorted(tokens["Soft_Press"]["files"]), ["steam_controller_2026.vdf", "steam_deck_controller.vdf"])
        self.assertEqual(sorted(tokens["absolute_mouse"]["files"]), ["steam_controller_2026.vdf", "steam_deck_controller.vdf"])
        self.assertEqual(tokens["absolute_mouse"]["total_matches"], 4)
        self.assertEqual(tokens["button_x"]["total_matches"], 0)
        self.assertEqual(tokens["button_y"]["total_matches"], 0)
        self.assertEqual(tokens["button_back"]["total_matches"], 0)

    def test_ps4_dualshock4_section(self):
        ps4 = self.doc["steam_input"]["ps4_dualshock4"]
        self.assertEqual(ps4["controller_type"], "controller_ps4")
        self.assertEqual(ps4["title"], "DUALSHOCK 4")
        self.assertEqual(ps4["file"], "ps4_controller.vdf")
        self.assertEqual(ps4["bytes"], 7989)
        self.assertEqual(ps4["sha256"], "5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17")
        self.assertEqual(ps4["binding_count"], 25)
        self.assertEqual(len(ps4["bindings"]), 25)
        self.assertEqual(ps4["extra_bindings"], [])
        self.assertEqual(ps4["activator_names"], ["Full_Press"])

        groups = {g["id"]: g for g in ps4["groups"]}
        self.assertEqual(groups["1"]["mode"], "dpad")
        self.assertEqual(groups["1"]["settings"], {"requires_click": "0"})
        self.assertEqual(groups["3"]["mode"], "dpad")
        self.assertEqual(groups["3"]["settings"], {"requires_click": "0"})
        self.assertEqual(groups["8"]["mode"], "dpad")
        self.assertEqual(groups["8"]["settings"], {"requires_click": "0"})
        self.assertEqual(groups["2"]["mode"], "joystick_move")
        self.assertEqual(groups["2"]["gameactions"], [{"set": "GameControls", "action": "Camera"}])
        self.assertEqual(groups["6"]["gameactions"], [{"set": "SearchControls", "action": "Move"}])
        self.assertEqual(groups["7"]["gameactions"], [{"set": "SearchControls", "action": "Search_Camera"}])
        for gid, expected in (
            ("4", [("Menu", "button_escape"), ("TabLeft", "left_bumper"), ("TabRight", "right_bumper")]),
            (
                "9",
                [
                    ("Search_Menu", "button_escape"),
                    ("Search_TabLeft", "left_bumper"),
                    ("Search_TabRight", "right_bumper"),
                ],
            ),
        ):
            self.assertEqual(groups[gid]["mode"], "switches")
            self.assertEqual(groups[gid]["gameactions"], [])
            emitted = sorted(
                (b["action"], b["source"]) for b in ps4["bindings"] if b["group"] == gid
            )
            self.assertEqual(emitted, sorted(expected))

        def binding(preset, source, action=None, kind=None):
            rows = [
                b
                for b in ps4["bindings"]
                if b["preset"] == preset
                and b["source"] == source
                and (kind is None or b["kind"] == kind)
                and (action is None or b["action"] == action)
            ]
            self.assertEqual(len(rows), 1, (preset, source, action, kind))
            return rows[0]

        expectations = [
            ("button_a", "Interact", "Search_Interact", "cross", "CROSS", "0x00004000"),
            ("button_b", "Back", "Search_Back", "circle", "CIRCLE", "0x00002000"),
            ("button_escape", "Menu", "Search_Menu", "options", "OPTIONS", "0x00000008"),
            ("left_bumper", "TabLeft", "Search_TabLeft", "l1", "L1", "0x00000400"),
            ("right_bumper", "TabRight", "Search_TabRight", "r1", "R1", "0x00000800"),
        ]
        for source, game_action, search_action, field, sdk, mask in expectations:
            for preset, action in (("GameControls", game_action), ("SearchControls", search_action)):
                row = binding(preset, source, action)
                self.assertEqual(row["kind"], "button")
                self.assertEqual(row["activator"], "Full_Press")
                self.assertEqual(row["ps4"]["layout_field"], field)
                self.assertEqual(row["ps4"]["sdk_button"], sdk)
                self.assertEqual(row["ps4"]["mask"], mask)

        for direction, dpad_input, preset_action, search_action, field, mask in (
            ("up", "dpad_north", "Up", "Search_Up", "up", "0x00000010"),
            ("down", "dpad_south", "Down", "Search_Down", "down", "0x00000040"),
            ("left", "dpad_west", "Left", "Search_Left", "left", "0x00000080"),
            ("right", "dpad_east", "Right", "Search_Right", "right", "0x00000020"),
        ):
            game_row = binding("GameControls", dpad_input, preset_action)
            search_dpad = binding("SearchControls", dpad_input, search_action)
            self.assertEqual(game_row["ps4"]["layout_field"], field)
            self.assertEqual(game_row["ps4"]["mask"], mask)
            self.assertEqual(search_dpad["ps4"]["layout_field"], field)
            stick_row = binding("GameControls", "left_stick", preset_action, kind="stick_digital")
            self.assertEqual(stick_row["direction"], direction)
            self.assertEqual(stick_row["ps4"]["physical"], f"Left Stick {direction.capitalize()}")

        move = binding("SearchControls", "left_stick", "Move", kind="stick_analog")
        self.assertEqual(move["mode"], "joystick_move")
        camera_game = binding("GameControls", "right_stick", "Camera", kind="stick_analog")
        camera_search = binding("SearchControls", "right_stick", "Search_Camera", kind="stick_analog")
        self.assertEqual(camera_game["ps4"]["physical"], "Right Stick (analog)")
        self.assertEqual(camera_search["ps4"]["physical"], "Right Stick (analog)")

        unbound = [u["layout_field"] for u in ps4["unbound_layout_controls"]]
        self.assertEqual(unbound, ["square", "triangle", "l2", "r2", "l3", "r3", "touchpad"])
        layout = ps4["layout"]
        self.assertEqual(layout["masks"]["cross"], 0x00004000)
        self.assertEqual(layout["masks"]["options"], 0x00000008)
        self.assertEqual(layout["masks"]["touchpad"], 0x00100000)
        self.assertEqual(layout["confidence"], "hypothesis")

    def test_bridge_plugin_and_exe_evidence(self):
        bridge = self.doc["bridge_plugin"]
        up = bridge["plugin_uplugin"]
        self.assertEqual(up["bytes"], 1108)
        self.assertEqual(up["content"]["SupportedTargetPlatforms"], ["Win64"])
        self.assertEqual(up["module_names"], ["SteamInputBridge"])
        self.assertEqual(up["dependency_plugins"], ["OnlineSubsystemSteam", "EnhancedInput", "GameplayAbilities"])
        sib = bridge["settings_ini"]["values"]
        self.assertEqual(sib["InGameActionSetName"], "GameControls")
        self.assertEqual(sib["MenuActionSetName"], "GameControls")
        self.assertEqual(sib["SearchActionSetName"], "SearchControls")
        self.assertEqual(
            sib["DefaultActionMappings"],
            "/Game/Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.DA_SteamInputMappings_Player",
        )
        da = bridge["default_action_mappings_asset"]
        self.assertEqual(da["action_set_names"], ["GameControls", "SearchControls"])
        self.assertEqual(da["digital_mapping_count"], 18)
        self.assertEqual(da["analog_mapping_count"], 3)
        self.assertEqual(da["digital_mapping_count"] + da["analog_mapping_count"], 21)
        digital_actions = {m["steam_action_name"] for m in da["digital_mappings"]}
        analog_actions = {m["steam_action_name"] for m in da["analog_mappings"]}
        self.assertEqual(digital_actions & analog_actions, set())
        self.assertEqual(len(digital_actions | analog_actions), 21)
        for item in da["analog_mappings"]:
            self.assertEqual(item["dead_zone"], 0.05)
            self.assertTrue(item["emulated_key_x"].startswith("Gamepad_"))
            self.assertTrue(item["emulated_key_y"].startswith("Gamepad_"))
        camera = next(m for m in da["analog_mappings"] if m["steam_action_name"] == "Camera")
        self.assertTrue(camera["invert_y"])
        self.assertEqual((camera["emulated_key_x"], camera["emulated_key_y"]), ("Gamepad_RightX", "Gamepad_RightY"))
        move = next(m for m in da["analog_mappings"] if m["steam_action_name"] == "Move")
        self.assertFalse(move["invert_y"])
        self.assertEqual((move["emulated_key_x"], move["emulated_key_y"]), ("Gamepad_LeftX", "Gamepad_LeftY"))

        exe = bridge["exe_string_evidence"]
        self.assertEqual(exe["bytes"], 151393064)
        self.assertTrue(exe["sha256"].startswith("9c657b7870bdf0cb"))
        self.assertEqual(exe["reflected_region"]["anchor_utf16le_offset"], 125916440)
        groups = {name: {row["token"]: row for row in rows} for name, rows in exe["token_groups"].items()}
        self.assertEqual(groups["steam_input_bridge_objects"]["/Script/SteamInputBridge"]["utf16le_count"], 1)
        self.assertEqual(groups["subsystem_methods"]["ActivateActionSet"]["utf8_count"], 1)
        self.assertEqual(groups["subsystem_methods"]["HandleControllerChanged"]["utf8_count"], 2)
        self.assertEqual(groups["steamworks_interface"]["SteamInput006"]["utf8_count"], 2)
        for prop in ("bEnableSteamInput", "ExplicitAppId", "ActionManifestRelativePath", "DefaultActionMappings"):
            self.assertIn(prop, groups["settings_properties"])
        self.assertIn("SIB.SteamInput.TestInjectKey", groups["injection_and_trace"])

        redirects = " ".join(e["raw"] for e in bridge["engine_redirects_and_evidence"])
        for token in (
            "BCS_SteamInputSubsystem",
            "SIB_SteamInputSubsystem",
            "BCS_SteamInputActionMappings",
            "BCS_SteamNativeInputBridge",
            "BCS_SteamDigitalMapping",
            "BCS_SteamAnalogMapping",
        ):
            self.assertIn(token, redirects)
        script_tokens = {row["token"]: row["count"] for row in bridge["scriptobjects_evidence"]["tokens"]}
        self.assertEqual(script_tokens["SIB_SteamInputSubsystem"], 2)
        self.assertEqual(script_tokens["BCS_InputConfig"], 2)
        self.assertEqual(script_tokens["UINavEnhancedInputActions"], 2)
        self.assertEqual(bridge["scriptobjects_evidence"]["bytes"], 3485858)

    def test_default_configs(self):
        native = self.doc["native_enhanced_input"]
        di = native["default_input_ini"]
        self.assertEqual(di["bytes"], 8954)
        self.assertEqual(di["sha256"], "846ec0925e84ef78b0e1390b87b846c2efa2fd1401c3e84da4890765b107b1cb")
        self.assertEqual(di["axis_configs"]["removed_count"], 7)
        self.assertEqual(di["axis_configs"]["added_count"], 52)
        self.assertEqual(di["axis_configs"]["effective_modified_count"], 7)
        self.assertEqual(di["axis_configs"]["unparsed"], [])
        settings = di["settings"]
        self.assertIs(settings["bEnableMotionControls"], True)
        self.assertIs(settings["bEnableLegacyInputScales"], True)
        self.assertIs(settings["bUseMouseForTouch"], False)
        self.assertEqual(settings["DefaultTouchInterface"], "None")
        self.assertEqual(settings["DefaultPlayerInputClass"], "/Script/EnhancedInput.EnhancedPlayerInput")
        self.assertEqual(settings["DefaultInputComponentClass"], "/Script/EnhancedInput.EnhancedInputComponent")
        self.assertEqual(settings["DefaultViewportMouseCaptureMode"], "CapturePermanently_IncludingInitialMouseDown")
        self.assertEqual(di["console_keys"], {"removed": ["Tilde"], "added": ["Tilde"]})

        ui = native["default_ui_nav_settings_ini"]
        self.assertEqual(ui["bytes"], 194)
        self.assertEqual(ui["sha256"], "caaceb01e1b06acef0345d18dd6a331e73b48da835a472bf17ea1627a9a6a817")
        self.assertEqual(
            ui["values"]["EnhancedInputContext"],
            "/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu",
        )
        self.assertEqual(ui["values"]["MoveMouseToButtonPosition"], "Position_Center")

        dg = native["default_game_evidence"]
        self.assertEqual(dg["bytes"], 52843)
        self.assertEqual(dg["sha256"], "186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881")
        sib = dg["steam_input_bridge_settings"]["values"]
        self.assertEqual(sib["InGameActionSetName"], "GameControls")
        self.assertEqual(sib["MenuActionSetName"], "GameControls")
        self.assertEqual(sib["SearchActionSetName"], "SearchControls")
        user = {e["key"]: e["value"] for e in dg["evidence"] if e["section"] == "/Script/Bacchus.BCS_DeveloperSettings_UserSettings"}
        self.assertEqual(user["OpenSettingMenuMappingPriority"], "-10")
        self.assertEqual(user["DebugMappingPriority"], "100")
        self.assertEqual(user["DebugMappingContext"], "/Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug")
        self.assertEqual(dg["common_ui_settings"]["entries"][0]["value"], "TriggerClick")

        de = native["default_engine_evidence"]
        self.assertEqual(de["bytes"], 31594)
        self.assertEqual(de["sha256"], "ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8")
        engine_raw = " ".join(e["raw"] for e in de["evidence"])
        self.assertIn("UINavGameViewportClient", engine_raw)
        self.assertIn("CommonInput.EnableGamepadPlatformCursor = 1", engine_raw)
        self.assertIn("SteamDevAppId = 4150720", engine_raw)

    def test_native_assets_contexts_and_mappings(self):
        native = self.doc["native_enhanced_input"]
        summary = native["summary"]
        self.assertEqual(summary["asset_count"], 31)
        self.assertEqual(
            summary["class_counts"],
            {
                "BCS_InputConfig": 1,
                "InputAction": 21,
                "InputMappingContext": 7,
                "SIB_SteamInputActionMappings": 1,
                "UINavEnhancedInputActions": 1,
            },
        )
        self.assertEqual(summary["input_actions"]["gameplay"], 13)
        self.assertEqual(summary["input_actions"]["uinavigation"], 8)
        self.assertEqual(summary["input_actions"]["total"], 21)
        self.assertEqual(
            summary["mapping_contexts"]["mapping_counts"],
            {
                "IMC_Common": 20,
                "IMC_MainGame": 6,
                "IMC_Search": 15,
                "IMC_Menu": 18,
                "IC_UINav": 18,
                "IMC_SettingMenu": 3,
                "IMC_Debug": 3,
            },
        )
        self.assertEqual(summary["mapping_contexts"]["mapping_total"], 83)
        self.assertTrue(summary["mapping_contexts"]["ic_uinav_equals_imc_menu"])

        contexts = {ctx["name"]: ctx for ctx in native["mapping_contexts"]}
        self.assertEqual(len(contexts), 7)

        def rows(context, action=None, key=None):
            return [
                m
                for m in contexts[context]["mappings"]
                if (action is None or m["action"] == action) and (key is None or m["key"] == key)
            ]

        common = contexts["IMC_Common"]
        self.assertEqual(common["domain"], "gameplay")
        select_up = rows("IMC_Common", "IA_Select_Up")
        self.assertEqual(sorted(m["key"] for m in select_up), ["Gamepad_DPad_Up", "Gamepad_LeftStick_Up", "W"])
        self.assertNotIn("Up", [m["key"] for m in select_up])
        for action, arrow in (("IA_Select_Down", "Down"), ("IA_Select_Left", "Left"), ("IA_Select_Right", "Right")):
            keys = [m["key"] for m in rows("IMC_Common", action)]
            self.assertIn(arrow, keys)
            self.assertIn("Gamepad_DPad_" + action.rsplit("_", 1)[1], keys)
            self.assertIn("Gamepad_LeftStick_" + action.rsplit("_", 1)[1], keys)
        self.assertEqual(sorted(m["key"] for m in rows("IMC_Common", "IA_Common_Next")),
                         ["Enter", "Gamepad_FaceButton_Bottom", "LeftMouseButton", "SpaceBar"])
        self.assertEqual([m["key"] for m in rows("IMC_Common", "IA_MouseMove")], ["Mouse2D"])

        main = contexts["IMC_MainGame"]
        self.assertEqual(main["mapping_count"], 6)
        interact_keys = sorted(m["key"] for m in rows("IMC_MainGame", "IA_Interact"))
        self.assertEqual(interact_keys, ["Enter", "Gamepad_FaceButton_Bottom", "SpaceBar"])
        right_rows = [m for m in main["mappings"] if m["key"] == "Gamepad_Right2D"]
        self.assertEqual(sorted(m["action"] for m in right_rows), ["IA_Look", "IA_LookGamepad"])
        look_gamepad = next(m for m in right_rows if m["action"] == "IA_LookGamepad")
        self.assertEqual(
            [mod["class"] for mod in look_gamepad["modifiers"]],
            ["InputModifierDeadZone", "InputModifierResponseCurveExponential", "InputModifierScalar"],
        )
        self.assertEqual(look_gamepad["modifiers"][0]["effective_confidence"], "engine_default")
        self.assertEqual(
            look_gamepad["modifiers"][1]["effective"]["curve_exponent"], {"x": 2.0, "y": 2.0, "z": 2.0}
        )
        self.assertEqual(
            look_gamepad["modifiers"][2]["effective"]["scalar"], {"x": 90.0, "y": 70.0, "z": 1.0}
        )
        look_alt = next(m for m in right_rows if m["action"] == "IA_Look")
        self.assertEqual([mod["class"] for mod in look_alt["modifiers"]], ["InputModifierNegate", "InputModifierDeadZone"])
        self.assertEqual(look_alt["modifiers"][0]["effective"], {"bX": False, "bY": True, "bZ": False})
        look_mouse = rows("IMC_MainGame", "IA_Look", "Mouse2D")
        self.assertEqual(len(look_mouse), 1)
        self.assertEqual(look_mouse[0]["modifiers"], [])

        search = contexts["IMC_Search"]
        self.assertEqual(search["mapping_count"], 15)
        move_mappings = rows("IMC_Search", "IA_Move")
        self.assertEqual(len(move_mappings), 9)
        self.assertEqual(
            sorted(m["key"] for m in move_mappings),
            ["A", "D", "Down", "Gamepad_Left2D", "Left", "Right", "S", "Up", "W"],
        )
        move_by_key = {m["key"]: m for m in move_mappings}
        self.assertEqual([mod["class"] for mod in move_by_key["W"]["modifiers"]], ["InputModifierSwizzleAxis"])
        self.assertEqual(
            [mod["class"] for mod in move_by_key["S"]["modifiers"]],
            ["InputModifierSwizzleAxis", "InputModifierNegate"],
        )
        self.assertEqual([mod["class"] for mod in move_by_key["A"]["modifiers"]], ["InputModifierNegate"])
        self.assertEqual(move_by_key["D"]["modifiers"], [])
        self.assertEqual(
            [mod["class"] for mod in move_by_key["Gamepad_Left2D"]["modifiers"]],
            ["InputModifierDeadZone", "InputModifierScalar"],
        )
        self.assertEqual(move_by_key["Gamepad_Left2D"]["modifiers"][0]["effective_confidence"], "engine_default")
        search_interact = sorted(m["key"] for m in rows("IMC_Search", "IA_Interact"))
        self.assertEqual(search_interact, ["E", "Enter", "Gamepad_FaceButton_Bottom", "SpaceBar"])
        mouse_look = rows("IMC_Search", "IA_Look", "Mouse2D")[0]
        self.assertEqual([mod["class"] for mod in mouse_look["modifiers"]], ["BCS_InputModifier_LookSettings"])
        self.assertEqual(
            mouse_look["modifiers"][0]["effective"], {"device": "EBCS_LookInputDevice::Mouse"}
        )
        self.assertEqual(mouse_look["modifiers"][0]["effective_confidence"], "inferred_default")
        pad_look = rows("IMC_Search", "IA_Look", "Gamepad_Right2D")[0]
        self.assertEqual(
            [mod["class"] for mod in pad_look["modifiers"]],
            ["InputModifierNegate", "InputModifierDeadZone", "BCS_InputModifier_LookSettings"],
        )
        self.assertEqual(
            pad_look["modifiers"][2]["effective"], {"device": "EBCS_LookInputDevice::Gamepad"}
        )
        self.assertEqual(pad_look["modifiers"][2]["effective_confidence"], "confirmed")

        menu = contexts["IMC_Menu"]
        uinav = contexts["IC_UINav"]
        self.assertEqual(uinav["domain"], "uinavigation")
        self.assertEqual(
            [(m["key"], m["action"], [x["class"] for x in m["modifiers"]], [x["class"] for x in m["triggers"]]) for m in menu["mappings"]],
            [(m["key"], m["action"], [x["class"] for x in m["modifiers"]], [x["class"] for x in m["triggers"]]) for m in uinav["mappings"]],
        )
        self.assertEqual(
            sorted(m["key"] for m in rows("IMC_Menu", "IA_MenuSelect")),
            ["Enter", "Gamepad_FaceButton_Bottom", "SpaceBar"],
        )
        self.assertEqual(
            sorted(m["key"] for m in rows("IMC_Menu", "IA_MenuReturn")),
            ["Escape", "Gamepad_FaceButton_Right", "Tab"],
        )
        self.assertEqual(sorted(m["key"] for m in rows("IMC_Menu", "IA_MenuNext")), ["E", "Gamepad_RightShoulder"])
        self.assertEqual(sorted(m["key"] for m in rows("IMC_Menu", "IA_MenuPrevious")), ["Gamepad_LeftShoulder", "Q"])
        for direction, keys in (
            ("Up", ["Gamepad_DPad_Up", "W"]),
            ("Down", ["Gamepad_DPad_Down", "S"]),
            ("Left", ["A", "Gamepad_DPad_Left"]),
            ("Right", ["D", "Gamepad_DPad_Right"]),
        ):
            self.assertEqual(sorted(m["key"] for m in rows("IMC_Menu", "IA_Menu" + direction)), keys)

        setting = contexts["IMC_SettingMenu"]
        self.assertEqual(setting["mapping_count"], 3)
        self.assertEqual({m["action"] for m in setting["mappings"]}, {"IA_OpenSettingMenu"})
        self.assertEqual(sorted(m["key"] for m in setting["mappings"]), ["Escape", "Gamepad_Special_Right", "O"])

        debug = contexts["IMC_Debug"]
        self.assertEqual(debug["mapping_count"], 3)
        trigger_row = rows("IMC_Debug", "IA_ToggleDebugMenu_Trigger")[0]
        self.assertEqual(trigger_row["key"], "Enter")
        self.assertEqual(
            [t["class"] for t in trigger_row["triggers"]],
            ["InputTriggerChordAction", "InputTriggerPressed"],
        )
        self.assertEqual(trigger_row["triggers"][0]["chord_action"], "IA_ToggleDebugMenu_Hold")
        hold_rows = rows("IMC_Debug", "IA_ToggleDebugMenu_Hold")
        self.assertEqual(sorted(m["key"] for m in hold_rows), ["LeftShift", "RightShift"])
        for row in hold_rows:
            self.assertEqual([t["class"] for t in row["triggers"]], ["InputTriggerHold"])
            self.assertEqual(row["triggers"][0]["serialized_properties"]["HoldTimeThreshold"], 0.0)

        actions = {a["name"]: a for a in native["input_actions"]}
        self.assertEqual(len(actions), 21)
        self.assertEqual([t["class"] for t in actions["IA_Common_Next"]["triggers"]], ["InputTriggerDown"])
        self.assertEqual(actions["IA_Common_Next"]["value_type_effective"], "Boolean")
        self.assertEqual(actions["IA_Common_Next"]["value_type_confidence"], "engine_default")
        self.assertEqual([m["class"] for m in actions["IA_LookGamepad"]["modifiers"]], ["InputModifierSmooth"])
        self.assertEqual(actions["IA_Look"]["value_type_serialized"], "EInputActionValueType::Axis2D")
        for name in ("IA_Move", "IA_Look", "IA_LookGamepad", "IA_MouseMove"):
            self.assertEqual(actions[name]["value_type_effective"], "EInputActionValueType::Axis2D")
        for name in ("IA_MenuUp", "IA_MenuDown", "IA_MenuLeft", "IA_MenuRight"):
            self.assertEqual([t["class"] for t in actions[name]["triggers"]], ["InputTriggerDown"])
            self.assertEqual(actions[name]["triggers"][0]["subobject"], "InputTriggerDown_0")
        for name in ("IA_MenuSelect", "IA_MenuReturn", "IA_MenuNext", "IA_MenuPrevious"):
            self.assertEqual([t["class"] for t in actions[name]["triggers"]], ["InputTriggerDown"])
            self.assertEqual(actions[name]["triggers"][0]["subobject"], "InputTriggerDown_1")
            self.assertIs(actions[name]["serialized_properties"]["bTriggerWhenPaused"], True)
            self.assertIs(actions[name]["serialized_properties"]["bConsumeInput"], False)

        ui_actions = native["uinav_enhanced_input_actions"]
        self.assertEqual(ui_actions["reference_count"], 8)
        self.assertEqual(
            sorted(r["action"] for r in ui_actions["references"]),
            sorted(ex.EXPECTED_UINAV_ACTIONS),
        )
        input_config = native["data_input_config_player"]
        self.assertEqual(input_config["class"], "BCS_InputConfig")
        self.assertEqual(input_config["ability_input_action_count"], 1)
        self.assertEqual(input_config["ability_input_actions"][0]["tag"], "Bacchus")
        self.assertEqual(input_config["ability_input_actions"][0]["value"], "None")
        self.assertEqual(len(native["asset_manifest"]), 31)
        for entry in native["asset_manifest"]:
            self.assertTrue(entry["legacy_file"].startswith("PUKEY_GODDESS_SHOT_TRICK/"))
            self.assertEqual(len(entry["legacy_sha256"]), 64)

    def test_logical_actions_crosswalk(self):
        section = self.doc["logical_actions"]
        summary = section["summary"]
        self.assertEqual(summary["logical_action_count"], 15)
        self.assertEqual(summary["core_vdf_logical_actions"], 11)
        self.assertEqual(summary["vdf_actions_covered"], 21)
        self.assertEqual(summary["native_mapping_assignments"], 83)
        self.assertEqual(summary["bridge_mapped_vdf_actions"], 21)
        self.assertEqual(summary["vdf_actions_missing_from_bridge"], [])
        self.assertEqual(sum(summary["native_mapping_assignment_counts"].values()), 83)
        actions = {a["id"]: a for a in section["actions"]}
        self.assertEqual(len(actions), 15)
        expected_ids = [
            "up", "down", "left", "right", "interact", "back", "menu",
            "tab_previous", "tab_next", "camera", "move",
            "ui_common_next", "ui_menu_select", "ui_mouse_move", "debug_toggle_menu",
        ]
        self.assertEqual([a["id"] for a in section["actions"]], expected_ids)
        covered = []
        for action in section["actions"]:
            self.assertTrue(action["summary"])
            self.assertTrue(action["ps4_dualshock4"]["behavior"])
            self.assertTrue(action["evidence"])
            for steam in action["steam_input"]["actions"]:
                covered.append((steam["action_set"], steam["action"]))
                self.assertIn(steam["title_japanese"] is not None, [True])
                self.assertTrue(steam["bindings"])
                self.assertTrue(steam["ps4_bindings"])
        self.assertEqual(len(covered), 21)
        self.assertEqual(len(set(covered)), 21)
        self.assertEqual(summary["native_mapping_assignment_counts"]["move"], 9)
        self.assertEqual(summary["native_mapping_assignment_counts"]["camera"], 5)
        self.assertIn("W", summary["keyboard_mouse_keys_used"])
        self.assertIn("Mouse2D", summary["keyboard_mouse_keys_used"])
        self.assertIn("Gamepad_Right2D", summary["gamepad_keys_used"])

        def controls(action_id):
            return {c["physical"]: c for c in actions[action_id]["ps4_dualshock4"]["controls"]}

        self.assertIn("D-pad Up", controls("up"))
        self.assertIn("Left Stick Up", controls("up"))
        self.assertEqual(controls("interact")["Cross"]["mask"], "0x00004000")
        self.assertEqual(controls("back")["Circle"]["mask"], "0x00002000")
        self.assertEqual(controls("menu")["Options"]["mask"], "0x00000008")
        self.assertEqual(controls("tab_previous")["L1"]["mask"], "0x00000400")
        self.assertEqual(controls("tab_next")["R1"]["mask"], "0x00000800")
        self.assertIn("Right Stick (analog)", controls("camera"))
        self.assertIn("Left Stick (analog)", controls("move"))
        self.assertEqual(actions["move"]["steam_input"]["bridge_emulated_keys"], ["Gamepad_LeftX", "Gamepad_LeftY"])
        self.assertEqual(
            actions["camera"]["steam_input"]["bridge_emulated_keys"],
            ["Gamepad_RightX", "Gamepad_RightY"],
        )
        arrow = section["asymmetries"][0]
        self.assertEqual(arrow["action"], "IMC_Common/IA_Select_Up")
        self.assertEqual(arrow["missing_arrow_key"], "Up")
        self.assertNotIn("Up", arrow["comparison"]["IA_Select_Up"])
        self.assertIn("Down", arrow["comparison"]["IA_Select_Down"])
        self.assertIn("Left", arrow["comparison"]["IA_Select_Left"])
        self.assertIn("Right", arrow["comparison"]["IA_Select_Right"])

    def test_camera_gyro_touchpad_layers_and_steam_vs_native(self):
        cam = self.doc["camera_gyro_touchpad"]
        self.assertEqual(cam["gyro"]["vdf_quoted_evidence"]["total_matches"], 0)
        self.assertEqual(cam["touchpad"]["vdf_quoted_evidence"]["touchpad"]["total_matches"], 0)
        self.assertEqual(cam["touchpad"]["vdf_quoted_evidence"]["touch_menu"]["total_matches"], 0)
        self.assertIs(cam["gyro"]["legacy_setting"]["value"], True)
        self.assertEqual(len(cam["camera"]["native_chain"]), 5)
        chain = {(r["context"], r["action"], r["key"]): r for r in cam["camera"]["native_chain"]}
        main_gp = chain[("IMC_MainGame", "IA_LookGamepad", "Gamepad_Right2D")]
        self.assertEqual(
            [(m["class"], m["effective_confidence"]) for m in main_gp["modifiers"]],
            [
                ("InputModifierDeadZone", "engine_default"),
                ("InputModifierResponseCurveExponential", "confirmed"),
                ("InputModifierScalar", "confirmed"),
            ],
        )
        search_mouse = chain[("IMC_Search", "IA_Look", "Mouse2D")]
        self.assertEqual(search_mouse["modifiers"][0]["effective_confidence"], "inferred_default")
        trace = cam["camera"]["consumer_trace_b19"]
        self.assertEqual(trace["status"], "narrowed")
        self.assertIn("zero consumers", trace["summary"])
        self.assertIn("AddControllerYawInput", " ".join(trace["details"]))
        self.assertNotIn("open_question", cam["camera"])
        self.assertEqual(cam["camera"]["action_asset_modifiers"][0]["modifiers"][0]["effective_confidence"],
                         "confirmed_no_serialized_parameters")
        axes = {
            "removed": {a["axis_key_name"]: a["properties"] for a in cam["camera"]["legacy_axis_config"]["removed"]},
            "added": {a["axis_key_name"]: a["properties"] for a in cam["camera"]["legacy_axis_config"]["added"]},
        }
        self.assertEqual(axes["added"]["Gamepad_RightX"]["DeadZone"], 0.25)
        self.assertIs(axes["added"]["Gamepad_RightY"]["bInvert"], False)
        self.assertEqual(axes["added"]["MouseX"]["Sensitivity"], 0.07)
        self.assertEqual(axes["removed"]["Mouse2D"]["DeadZone"], 0.0)

        svn = self.doc["steam_vs_native"]
        table = svn["bridge_emulation_table"]
        self.assertEqual(len(table), 21)
        by_action = {(r["action_set"], r["action"]): r for r in table}
        self.assertEqual(
            by_action[("GameControls", "Camera")]["native_consumers"][0]["native_key"],
            "Gamepad_Right2D",
        )
        self.assertEqual(
            by_action[("GameControls", "Camera")]["native_consumers"][0]["emulated_keys"],
            ["Gamepad_RightX", "Gamepad_RightY"],
        )
        self.assertIn(
            "IMC_MainGame",
            {c["context"] for c in by_action[("GameControls", "Camera")]["native_consumers"][0]["consumers"]},
        )
        interact_consumers = {
            (c["context"], c["action"])
            for key in by_action[("GameControls", "Interact")]["native_consumers"]
            for c in key["consumers"]
        }
        self.assertEqual(
            interact_consumers,
            {
                ("IMC_Common", "IA_Common_Next"),
                ("IMC_MainGame", "IA_Interact"),
                ("IMC_Search", "IA_Interact"),
                ("IMC_Menu", "IA_MenuSelect"),
                ("IC_UINav", "IA_MenuSelect"),
            },
        )
        self.assertEqual(
            by_action[("SearchControls", "Move")]["native_consumers"][0]["native_key"],
            "Gamepad_Left2D",
        )
        for row in table:
            self.assertTrue(row["bridge_mappings"])
            self.assertTrue(row["native_consumers"])

        layers = svn["layers_and_activators"]
        self.assertEqual(layers["vdf_layers_scan"]["total_matches"], 0)
        self.assertEqual(layers["vdf_activator_counts"]["Full_Press"], 198)
        self.assertEqual(layers["vdf_activator_counts"]["Soft_Press"], 4)
        self.assertEqual(layers["native_trigger_counts"], {"InputTriggerChordAction": 1, "InputTriggerHold": 2, "InputTriggerPressed": 1})
        self.assertEqual(layers["native_action_asset_trigger_counts"], {"InputTriggerDown": 9})
        self.assertEqual(layers["action_set_selection"]["InGameActionSetName"], "GameControls")
        self.assertEqual(layers["action_set_selection"]["MenuActionSetName"], "GameControls")
        self.assertEqual(layers["action_set_selection"]["SearchActionSetName"], "SearchControls")
        self.assertEqual(len(svn["fallback_messages_from_exe"]), 9)
        self.assertTrue(all(m["matches"] for m in svn["fallback_messages_from_exe"]))
        self.assertFalse(svn["host_clean_room_policy"]["is_original_game_data"])
        self.assertGreaterEqual(len(svn["host_clean_room_policy"]["diff_vs_extracted_native"]), 6)

    def test_cooked_refs_script_classes_and_blockers(self):
        refs = self.doc["cooked_references"]
        self.assertEqual(refs["scanned_files"], 8403)
        self.assertEqual(refs["scanned_bytes"], 936735172)
        counts = {n["needle"]: n["count"] for n in refs["needles"]}
        self.assertEqual(counts["DA_SteamInputMappings_Player"], 3)
        self.assertEqual(counts["Data_InputConfig_Player"], 2)
        self.assertEqual(counts["IMC_MainGame"], 2)
        self.assertEqual(counts["IMC_Search"], 2)
        self.assertEqual(counts["IMC_Common"], 2)
        self.assertEqual(counts["IMC_Menu"], 1)
        self.assertEqual(counts["IMC_SettingMenu"], 1)
        self.assertEqual(counts["IMC_Debug"], 1)
        self.assertEqual(counts["IC_UINav"], 1)
        self.assertEqual(counts["IA_Common_Next"], 4)
        self.assertEqual(counts["IA_Interact"], 5)
        self.assertEqual(counts["IA_Look"], 5)
        self.assertEqual(counts["IA_Move"], 3)
        self.assertEqual(counts["IA_MenuUp"], 4)
        self.assertEqual(counts["UINavEnhancedInputActions"], 2)
        self.assertEqual(counts["SteamInputBridge"], 9)
        self.assertEqual(counts["SIB_Steam"], 9)
        for needle in refs["needles"]:
            self.assertEqual(len(needle["files"]), needle["count"])
            self.assertTrue(
                all(
                    f == "scriptobjects.bin" or f.startswith("PUKEY_GODDESS_SHOT_TRICK/")
                    for f in needle["files"]
                ),
                needle["needle"],
            )

        sc = self.doc["script_classes"]
        tokens = {row["token"]: row["count"] for row in sc["scriptobjects_scan"]["tokens"]}
        self.assertEqual(sc["scriptobjects_scan"]["tokens_scanned"], len(ex.SCRIPT_OBJECT_TOKENS))
        self.assertEqual(tokens["SIB_SteamInputSubsystem"], 2)
        self.assertEqual(tokens["SIB_SteamInputActionMappings"], 2)
        self.assertEqual(tokens["BCS_InputModifier_LookSettings"], 2)
        self.assertEqual(tokens["BCS_ButtonGuideLibrary"], 2)
        self.assertEqual(tokens["FindAbilityInputActionForTag"], 1)
        self.assertNotIn("SIB_SlateInputObserver", tokens)
        self.assertIn("SIB_SlateInputObserver", sc["absent_tokens"])

        open_q = self.doc["open_questions_blockers"]
        self.assertEqual(
            open_q["counts"],
            {
                "total": 11,
                "resolved": 5,
                "narrowed": 3,
                "blocker": 1,
                "blocker_for_windows_steam_path_only": 1,
                "limitation": 1,
                "open_question": 0,
            },
        )
        self.assertEqual(len(open_q["items"]), 11)
        expected_statuses = {
            "ps4_sdk_toolchain_hardware_absent": "blocker",
            "ue_engine_default_modifier_values": "narrowed",
            "bcs_looksettings_mouse_device_assumption": "resolved",
            "camera_consumer_dual_mappings": "narrowed",
            "ic_uinav_vs_imc_menu_runtime": "resolved",
            "steamworks_runtime_not_tested": "blocker_for_windows_steam_path_only",
            "menu_action_set_and_layer_semantics": "resolved",
            "input_config_ability_tag_binding": "resolved",
            "glyph_assets_and_selection": "narrowed",
            "docs_stale_input_architecture": "resolved",
            "substring_reference_scan_limitations": "limitation",
        }
        self.assertEqual(
            {item["id"]: item["status"] for item in open_q["items"]},
            expected_statuses,
        )
        for item in open_q["items"]:
            for field in (
                "id",
                "status",
                "confidence",
                "summary",
                "detail",
                "next_step",
                "resolution",
            ):
                self.assertTrue(item[field], (item["id"], field))
            self.assertIsInstance(item["evidence"], list, item["id"])
            self.assertTrue(item["evidence"], item["id"])
            self.assertTrue(all(isinstance(e, str) and e for e in item["evidence"]), item["id"])
        blocker = next(i for i in open_q["items"] if i["status"] == "blocker")
        self.assertEqual(blocker["id"], "ps4_sdk_toolchain_hardware_absent")
        by_id = {item["id"]: item for item in open_q["items"]}
        self.assertIn("Mouse", by_id["bcs_looksettings_mouse_device_assumption"]["resolution"])
        self.assertIn("IA_LookGamepad", by_id["camera_consumer_dual_mappings"]["resolution"])
        self.assertIn("IMC_Menu", by_id["ic_uinav_vs_imc_menu_runtime"]["resolution"])
        self.assertIn("zero reflected properties", by_id["camera_consumer_dual_mappings"]["detail"])
        self.assertNotIn("C:", json.dumps(open_q, ensure_ascii=False))

    def test_b19_reflection_schema_and_glyph_plan(self):
        native = self.doc["native_enhanced_input"]
        schema = native["reflection_schema"]
        classes = schema["classes"]
        enums = schema["enums"]
        self.assertEqual(classes["InputModifierSmooth"]["properties"], [])
        self.assertEqual(
            classes["BCS_InputModifier_LookSettings"]["properties"],
            [{"name": "Device", "type": "EnumProperty", "enum": "EBCS_LookInputDevice"}],
        )
        self.assertEqual(enums["EBCS_LookInputDevice"], {"Mouse": 0, "Gamepad": 1, "EBCS_MAX": 2})
        self.assertEqual(enums["EInputAxisSwizzle"]["YXZ"], 0)
        self.assertEqual(enums["EInputAxisSwizzle"]["ZXY"], 4)
        self.assertEqual(
            enums["EDeadZoneType"],
            {"Axial": 0, "Radial": 1, "UnscaledRadial": 2, "EDeadZoneType_MAX": 3},
        )
        self.assertEqual(
            enums["EInputActionValueType"],
            {"Boolean": 0, "Axis1D": 1, "Axis2D": 2, "Axis3D": 3, "EInputActionValueType_MAX": 4},
        )
        self.assertEqual(len(classes["InputAction"]["properties"]), 11)
        self.assertEqual(len(classes["InputMappingContext"]["properties"]), 7)
        self.assertEqual(classes["UINavSettings"]["property_count"], 24)
        self.assertEqual(
            [p["name"] for p in classes["UINavSettings"]["relevant_properties"]],
            ["EnhancedInputContext", "EnhancedInputActions"],
        )
        self.assertEqual(classes["SIB_SteamInputActionMappings"]["properties"],
                         ["ActionSetNames", "DigitalMappings", "AnalogMappings"])
        self.assertEqual(classes["BCS_ButtonGuideGlyph"]["properties"][0]["enum"], "EBCS_ButtonGuideAction")
        self.assertEqual(enums["EBCS_ButtonGuideAction"]["Back"], 5)
        self.assertEqual(enums["EBCS_ButtonGuideDeviceFamily"]["PlayStation"], 2)
        self.assertTrue(
            any("InputModifierSmooth" in a for a in native["engine_default_assumptions"])
        )

        glyph = self.doc["ps4_implementation"]["glyph_plan"]
        self.assertEqual(glyph["font_asset"]["bytes"], 255836)
        self.assertEqual(
            glyph["font_asset"]["sha256"],
            "c406acfe19d2a4f3cf802b3df1dadf12cf581274b6cd4cc5707e8cfe5bfe7117",
        )
        self.assertEqual(glyph["font_asset"]["mapped_codepoints"], 1339)
        self.assertEqual(glyph["widget_references"]["count"], 13)
        self.assertEqual(len(glyph["widget_references"]["packages"]), 13)
        self.assertIn("Narrowed in b19", glyph["runtime_logic_status"])
        self.assertIn("BCS_DeveloperSettings_ButtonGuide", glyph["script_classes_seen"])
        self.assertEqual(self.doc["updated_by"].split(":")[0], "b19 (agent-55)")

    def test_ps4_implementation_section(self):
        impl = self.doc["ps4_implementation"]
        self.assertEqual(len(impl["control_map"]), 15)
        disposition = impl["ds4_physical_disposition"]
        self.assertEqual(len(disposition), 16)
        self.assertEqual([d["layout_field"] for d in disposition], [f for f, _l, _s in ex.PS4_LAYOUT_FIELDS])
        status = {d["layout_field"]: d["status"] for d in disposition}
        self.assertEqual(
            sorted(k for k, v in status.items() if v == "bound"),
            ["circle", "cross", "down", "l1", "left", "options", "r1", "right", "up"],
        )
        self.assertEqual(
            sorted(k for k, v in status.items() if v == "unbound"),
            ["l2", "l3", "r2", "r3", "square", "touchpad", "triangle"],
        )
        for field in status:
            if status[field] == "unbound":
                self.assertEqual(disposition[[d["layout_field"] for d in disposition].index(field)]["vdf_bindings"], [])
                self.assertEqual(disposition[[d["layout_field"] for d in disposition].index(field)]["native_bindings"], [])
        self.assertEqual(len(impl["sticks"]), 2)
        self.assertEqual(len(impl["native_context_state_machine"]), 7)
        self.assertEqual(len(impl["implementation_steps"]), 9)
        self.assertEqual([step["step"] for step in impl["implementation_steps"]], list(range(1, 10)))
        self.assertEqual(len(impl["docs_supersession"]), 2)
        docs = {d["doc"]: d for d in impl["docs_supersession"]}
        self.assertIn("docs/input_architecture.md", docs)
        self.assertIn("docs/input_ps4_hookup.md", docs)
        self.assertEqual(docs["docs/input_architecture.md"]["status"], "updated_by_b19")
        self.assertEqual(docs["docs/input_ps4_hookup.md"]["status"], "still_valid_boundary_sketch")
        self.assertEqual(impl["glyph_plan"]["ps4_glyph_labels"]["confirm"], "Cross")


class CacheRegenerationTests(unittest.TestCase):
    def test_regeneration_matches_committed_output(self):
        cache = find_original_cache()
        extracted = find_extracted_cache()
        if cache is None or extracted is None:
            self.skipTest("original/extracted input cache not present")
        committed = INPUT_MAP_PATH.read_bytes().replace(b"\r\n", b"\n")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "input_map.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(HERE / "extract_input_map.py"),
                    "--cache",
                    str(cache),
                    "--extracted",
                    str(extracted),
                    "--output",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("Counts: vdf_sets=2 vdf_actions=21", proc.stdout)
            generated = out.read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(generated).hexdigest(), hashlib.sha256(committed).hexdigest())
            self.assertEqual(generated, committed)

    def test_check_mode_accepts_committed_output(self):
        cache = find_original_cache()
        extracted = find_extracted_cache()
        if cache is None or extracted is None:
            self.skipTest("original/extracted input cache not present")
        proc = subprocess.run(
            [
                sys.executable,
                str(HERE / "extract_input_map.py"),
                "--cache",
                str(cache),
                "--extracted",
                str(extracted),
                "--check",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OK:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
