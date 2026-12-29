"""Unit tests for tools/input/extract_steaminput_manifest.py.

Run with:
  python -m unittest discover -s tools/input -p "test_*.py"
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import extract_steaminput_manifest as ex  # noqa: E402


def find_cache_dir() -> Path | None:
    candidates = []
    env = os.environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.append(Path(r"C:\dgps4-cache\original"))
    candidates.append(REPO_ROOT.parent / "dgps4-cache" / "original")
    for root in candidates:
        for sub in (
            root / ex.STEAMINPUT_SUBPATH,
            root / "Config" / "SteamInput",
            root,
        ):
            if (sub / ex.MANIFEST_FILENAME).is_file():
                return sub
    return None


class KeyValuesParserTests(unittest.TestCase):
    def test_parses_nested_comments_escapes_and_duplicate_keys(self):
        text = """
        // leading comment
        "root"
        {
            "single" "value"
            "escaped" "line\\nquote\\"back\\\\slash"
            "dup" "first"
            "dup" "second"
            "child"
            {
                "nested" "1"
            }
        }
        """
        node = ex.parse_kv(text)
        root = node.require("root")
        self.assertEqual(root.get("single"), "value")
        self.assertEqual(root.get("escaped"), 'line\nquote"back\\slash')
        self.assertEqual(root.getall("dup"), ["first", "second"])
        self.assertEqual(root.get("child").get("nested"), "1")

    def test_parse_errors(self):
        with self.assertRaises(ex.VdfError):
            ex.parse_kv('"root" { "unterminated }')
        with self.assertRaises(ex.VdfError):
            ex.parse_kv('"root" { "a" "1"')
        with self.assertRaises(ex.VdfError):
            ex.parse_kv('"root" { { } }')

    def test_require_reports_missing_key(self):
        node = ex.parse_kv('"root" { "a" "1" }')
        with self.assertRaises(ex.VdfError) as ctx:
            node.require("root").require("missing")
        self.assertIn("missing", str(ctx.exception))

    def test_parse_game_action_binding(self):
        self.assertEqual(
            ex.parse_game_action_binding("game_action GameControls Interact"),
            ("GameControls", "Interact"),
        )
        self.assertIsNone(ex.parse_game_action_binding("mouse_button LEFT"))
        self.assertIsNone(ex.parse_game_action_binding("game_action TooShort"))
        self.assertIsNone(ex.parse_game_action_binding("other A B"))

    def test_cpp_string_escaping_is_hex_safe(self):
        escaped = ex.cpp_str('a"b\\c\nゲームZ')
        self.assertIn('\\"', escaped)
        self.assertIn("\\\\", escaped)
        self.assertIn("\\n", escaped)
        # "ゲーム" UTF-8 bytes: e3 82 b2 e3 83 bc e3 83 a0; each non-ASCII char
        # closes/reopens the literal so no following hex digit is swallowed.
        self.assertIn(
            '\\xe3\\x82\\xb2" "\\xe3\\x83\\xbc" "\\xe3\\x83\\xa0" "Z"', escaped
        )
        # Every non-ASCII byte run is followed by a literal break/reopen so the
        # next ASCII hex digit cannot be swallowed into the \x escape.
        self.assertIn('" "', escaped)
        # Ordinary string literals stay const char* in both C++17 and C++20.
        self.assertNotIn("u8", escaped)
        self.assertTrue(escaped.endswith('Z"'))
        self.assertEqual(ex.cpp_str("Game"), '"Game"')


class SyntheticControllerTests(unittest.TestCase):
    CONTROLLER = """
    "controller_mappings"
    {
        "version" "3"
        "revision" "3"
        "title" "Test Pad"
        "controller_type" "controller_test"
        "group"
        {
            "id" "0"
            "mode" "four_buttons"
            "inputs"
            {
                "button_a"
                {
                    "activators"
                    {
                        "Full_Press"
                        {
                            "bindings" { "binding" "game_action GameControls Interact" }
                        }
                    }
                }
            }
        }
        "group"
        {
            "id" "1"
            "mode" "joystick_move"
            "inputs" { }
            "gameactions" { "GameControls" "Camera" }
        }
        "group"
        {
            "id" "2"
            "mode" "dpad"
            "inputs"
            {
                "dpad_north"
                {
                    "activators"
                    {
                        "Full_Press"
                        {
                            "bindings" { "binding" "game_action SearchControls Search_Up" }
                        }
                    }
                }
            }
        }
        "preset"
        {
            "id" "0"
            "name" "GameControls"
            "group_source_bindings"
            {
                "0" "button_diamond active"
                "1" "right_joystick active"
                "2" "joystick active"
            }
        }
    }
    """

    def test_extract_bindings_from_synthetic_controller(self):
        parsed = ex.parse_controller_text(self.CONTROLLER, "test.vdf")
        self.assertEqual(parsed["title"], "Test Pad")
        self.assertEqual(parsed["controller_type"], "controller_test")
        canonical, extras = ex.extract_bindings(parsed)
        self.assertEqual(extras, [])
        simplified = [
            (b["preset"], b["source"], b["kind"], b["direction"], b["set"], b["action"])
            for b in canonical
        ]
        self.assertIn(
            ("GameControls", "button_a", "button", "none", "GameControls", "Interact"),
            simplified,
        )
        self.assertIn(
            ("GameControls", "right_stick", "stick_analog", "none", "GameControls", "Camera"),
            simplified,
        )
        # A "joystick" source feeding a dpad-mode group becomes stick_digital.
        self.assertIn(
            ("GameControls", "left_stick", "stick_digital", "up", "SearchControls", "Search_Up"),
            simplified,
        )
        self.assertEqual(len(canonical), 3)


class RealCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steaminput_dir = find_cache_dir()
        if cls.steaminput_dir is None:
            raise unittest.SkipTest(
                "original cache unavailable; run bin/ps4-fetch.py ensure to enable cache checks"
            )
        cls.manifest = ex.extract(cls.steaminput_dir)

    def test_manifest_facts(self):
        m = self.manifest
        self.assertEqual(m["schema"], ex.SCHEMA)
        self.assertEqual(m["source"]["manifest_file"], "game_actions_4150720.vdf")
        self.assertEqual(m["source"]["manifest_bytes"], 2961)
        self.assertEqual(
            m["source"]["manifest_sha256"],
            "008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4",
        )
        self.assertEqual(m["source"]["controller_count"], 9)
        self.assertEqual([s["name"] for s in m["action_sets"]], ["GameControls", "SearchControls"])
        self.assertEqual(len(m["action_sets"][0]["actions"]), 10)
        self.assertEqual(len(m["action_sets"][1]["actions"]), 11)
        self.assertEqual(len(m["canonical_bindings"]), 25)
        self.assertEqual(len(m["controller_files"]), 9)

        ps4 = [c for c in m["controller_files"] if c["file"] == "ps4_controller.vdf"]
        self.assertEqual(len(ps4), 1)
        self.assertEqual(ps4[0]["controller_type"], "controller_ps4")
        self.assertEqual(ps4[0]["title"], "DUALSHOCK 4")
        self.assertEqual(
            ps4[0]["sha256"],
            "5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17",
        )

        # Search-only actions must be bound in the SearchControls preset only.
        game_bindings = [b for b in m["canonical_bindings"] if b["preset"] == "GameControls"]
        search_bindings = [b for b in m["canonical_bindings"] if b["preset"] == "SearchControls"]
        self.assertEqual(len(game_bindings), 14)
        self.assertEqual(len(search_bindings), 11)
        self.assertEqual(
            {b["action"] for b in game_bindings},
            {
                "Camera",
                "Up",
                "Down",
                "Left",
                "Right",
                "Interact",
                "Back",
                "Menu",
                "TabLeft",
                "TabRight",
            },
        )
        self.assertEqual(
            {b["action"] for b in search_bindings},
            {
                "Move",
                "Search_Camera",
                "Search_Up",
                "Search_Down",
                "Search_Left",
                "Search_Right",
                "Search_Interact",
                "Search_Back",
                "Search_Menu",
                "Search_TabLeft",
                "Search_TabRight",
            },
        )

        # Steam Deck and Steam Controller 2026 add right trackpad -> mouse click.
        extras_by_file = {
            c["file"]: c["extra_bindings"] for c in m["controller_mappings"]
        }
        self.assertEqual(len(extras_by_file["steam_deck_controller.vdf"]), 2)
        self.assertEqual(len(extras_by_file["steam_controller_2026.vdf"]), 2)
        self.assertEqual(len(extras_by_file["ps4_controller.vdf"]), 0)

    def test_rendering_is_deterministic_and_committed_files_are_current(self):
        again = ex.extract(self.steaminput_dir)
        self.assertEqual(ex.render_json(self.manifest), ex.render_json(again))
        self.assertEqual(ex.render_header(self.manifest), ex.render_header(again))

        json_path = REPO_ROOT / "data" / "input" / "steaminput_manifest.json"
        header_path = REPO_ROOT / "src" / "input" / "steaminput_manifest_generated.hpp"
        self.assertTrue(json_path.is_file(), f"missing {json_path}")
        self.assertTrue(header_path.is_file(), f"missing {header_path}")
        self.assertEqual(
            json_path.read_text(encoding="utf-8").replace("\r\n", "\n"),
            ex.render_json(self.manifest),
            "data/input/steaminput_manifest.json is stale; rerun extractor",
        )
        self.assertEqual(
            header_path.read_text(encoding="utf-8").replace("\r\n", "\n"),
            ex.render_header(self.manifest),
            "src/input/steaminput_manifest_generated.hpp is stale; rerun extractor",
        )

    def test_cli_check_mode_passes(self):
        rc = ex.main(
            [
                "--steaminput-dir",
                str(self.steaminput_dir),
                "--json-out",
                str(REPO_ROOT / "data" / "input" / "steaminput_manifest.json"),
                "--header-out",
                str(REPO_ROOT / "src" / "input" / "steaminput_manifest_generated.hpp"),
                "--check",
            ]
        )
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
