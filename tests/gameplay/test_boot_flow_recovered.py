#!/usr/bin/env python3
"""Tests for the recovered p03 boot/title flow model, schema, simulator and traces.

Run from the repository root:

  python -X utf8 tests/gameplay/test_boot_flow_recovered.py -v
  python -X utf8 -m unittest tests.gameplay.test_boot_flow_recovered -v

The tests are offline: they read only committed evidence under analysis/ and
data/assets (the p48-derived compact facts, the p03 PE probe JSON, layouts,
localized text tables, event scripts and the p02 trace projection).  The live
PE probe check runs only when the original shipping executable exists at the
fleet cache path or DGPS4_ORIGINAL_EXE is set; it is skipped otherwise.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
MODEL_TOOL = REPO_ROOT / "tools" / "rev" / "p03_boot_flow_model.py"
SIM_TOOL = REPO_ROOT / "tools" / "rev" / "p03_boot_flow_sim.py"
PROBE_TOOL = REPO_ROOT / "tools" / "rev" / "p03_boot_flow_probe.py"
MODEL_REL = "analysis/gameplay/boot_flow_recovered.json"
SCHEMA_REL = "schemas/gameplay/boot_flow_recovered.schema.json"
PROBE_REL = "analysis/rev/p03_exe_probe.json"
P48_REL = "analysis/rev/p03_p48_facts.json"
TRACE_DIR = REPO_ROOT / "tests" / "traces" / "p03_boot_flow"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_COUNTS = {
    "states": 17,
    "transitions": 38,
    "guards": 25,
    "timers": 18,
    "events": 26,
    "native_functions": 57,
    "strings": 28,
    "title_handlers": 16,
    "event_scripts": 4,
    "logo_matrix_rows": 15,
    "open_items": 9,
    "legacy_corrections": 10,
    "p02_screens": 6,
}

EXPECTED_FIXTURE_NAMES = [
    "01_first_run_en_natural_end",
    "02_first_run_ja_skip",
    "03_first_run_zh_hans",
    "04_zh_cn_alias_bypass",
    "05_zh_sg_alias_bypass",
    "06_zh_hant_falls_back_to_en",
    "07_gate_from_menu_case_insensitive",
    "08_played_flag_token_mismatch_direct_title",
    "09_token_match_replays_boot_flow",
    "10_no_language_select_config_bypass",
    "11_saved_language_bypass",
    "12_boot_notice_autoadvance",
    "13_language_timeout_open_p48_o4",
    "14_newgame_nosave_difficulty_newgame",
    "15_continue_blocked_no_save",
    "16_continue_save_ok_to_main_game",
    "17_newgame_with_save_confirm_cancel",
    "18_newgame_with_save_confirm_ok",
    "19_delete_save_confirm",
    "20_exit_confirm_quit",
    "21_exit_confirm_cancel",
    "22_challenge_nosave_start",
    "23_challenge_save_choice_continue",
    "24_challenge_save_choice_newgame_confirm",
    "25_challenge_choice_other_request_dismissed",
    "26_title_links_launchers",
    "27_title_settings_open",
    "28_title_credits_open",
]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


MODEL = _load_module("p03_boot_flow_model", MODEL_TOOL)
SIM = _load_module("p03_boot_flow_sim", SIM_TOOL)


class TestArtifactsAndProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((REPO_ROOT / MODEL_REL).read_text(encoding="utf-8"))
        cls.schema = json.loads((REPO_ROOT / SCHEMA_REL).read_text(encoding="utf-8"))
        cls.probe = json.loads((REPO_ROOT / PROBE_REL).read_text(encoding="utf-8"))
        cls.p48 = json.loads((REPO_ROOT / P48_REL).read_text(encoding="utf-8"))

    def test_model_schema_and_counts(self):
        self.assertEqual(self.model["schema"], "dgps4.gameplay.boot-flow-recovered/1")
        self.assertEqual(self.model["task"], "p03")
        self.assertEqual(self.model["agent"], "agent-10")
        for key, want in EXPECTED_COUNTS.items():
            self.assertEqual(self.model["counts"][key], want, f"counts.{key}")
            if key in ("native_functions_probe", "native_functions_probe_only", "native_functions_p48_only", "native_functions_overlap", "strings_probe"):
                continue
        self.assertEqual(len(self.model["states"]), EXPECTED_COUNTS["states"])
        self.assertEqual(len(self.model["transitions"]), EXPECTED_COUNTS["transitions"])
        self.assertEqual(len(self.model["guards"]), EXPECTED_COUNTS["guards"])
        self.assertEqual(len(self.model["timers"]), EXPECTED_COUNTS["timers"])
        self.assertEqual(len(self.model["events"]), EXPECTED_COUNTS["events"])
        self.assertEqual(len(self.model["native_functions"]), EXPECTED_COUNTS["native_functions"])
        self.assertEqual(len(self.model["strings"]), EXPECTED_COUNTS["strings"])
        self.assertEqual(len(self.model["title_handlers"]), EXPECTED_COUNTS["title_handlers"])
        self.assertEqual(len(self.model["event_scripts"]), 5)  # header + 4 scripts
        self.assertEqual(len(self.model["logo_selection"]["language_matrix"]), 15)
        self.assertEqual(len(self.model["open_items"]), EXPECTED_COUNTS["open_items"])
        self.assertEqual(len(self.model["legacy_corrections"]), EXPECTED_COUNTS["legacy_corrections"])
        self.assertEqual(len(self.model["runtime_trace_p02"]["events"]), EXPECTED_COUNTS["p02_screens"])

    def test_builder_is_deterministic_and_json_matches_committed(self):
        rebuilt = MODEL.build_model()
        self.assertEqual(MODEL.serialize(rebuilt), (REPO_ROOT / MODEL_REL).read_text(encoding="utf-8"))
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(MODEL_TOOL), "--check", "--jsonschema"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK: boot_flow_recovered.json deterministic + schema-valid", proc.stdout)

    def test_schema_validators_accept_model(self):
        builtin = MODEL.validate_with_builtin(self.model, self.schema)
        self.assertEqual(builtin, [])
        js = MODEL.validate_with_jsonschema(self.model, self.schema)
        if js is None:
            self.skipTest("jsonschema package not installed")
        self.assertEqual(js, [])

    def test_schema_rejects_malformed_model(self):
        bad = copy.deepcopy(self.model)
        bad["schema"] = "wrong/schema"
        self.assertTrue(MODEL.validate_with_builtin(bad, self.schema))
        bad2 = copy.deepcopy(self.model)
        del bad2["states"]
        self.assertTrue(MODEL.validate_with_builtin(bad2, self.schema))

    def test_semantic_checks_pass(self):
        self.assertEqual(MODEL.semantic_checks(self.model), [])

    def test_probe_facts_identity_and_structure(self):
        self.assertEqual(self.probe["schema"], "dgps4.rev.boot-flow-exe-probe.v1")
        exe = self.probe["exe"]
        self.assertEqual(exe["file_name"], "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        self.assertEqual(exe["size"], 151393064)
        self.assertEqual(
            exe["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(exe["image_base"], "0x140000000")
        self.assertEqual(len(self.probe["functions"]), 41)
        self.assertEqual(len(self.probe["strings"]), 21)
        self.assertEqual(len(self.probe["immediate_checks"]), 5)
        self.assertEqual(len(self.probe["call_sites"]), 211)
        self.assertEqual(len(self.probe["ref_sites"]), 36)
        model_exe = self.model["provenance"]["exe"]
        self.assertEqual(model_exe["sha256"], exe["sha256"])
        self.assertEqual(model_exe["bytes"], exe["size"])

    def test_probe_live_check_if_original_exe_present(self):
        exe = Path(os.environ.get("DGPS4_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present on this host")
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(PROBE_TOOL), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_p48_compact_facts_pin(self):
        self.assertEqual(self.p48["schema"], "dgps4.rev.p48-derived-facts/1")
        self.assertEqual(self.p48["task"], "p03")
        self.assertEqual(len(self.p48["functions"]), 43)
        self.assertEqual(len(self.p48["strings"]), 18)
        self.assertEqual(len(self.p48["wb_title_handlers"]), 16)
        self.assertEqual(len(self.p48["open_questions"]), 5)
        fields = self.p48["cdo_defaults"]["fields"]
        self.assertEqual(fields["HoldTime"]["value"], 5.0)
        self.assertEqual(fields["FadeInEndTime"]["value"], 0.5)
        self.assertEqual(fields["MinInputTime"]["value"], 0.5)
        self.assertEqual(len(self.model["provenance"]["repo_inputs"]), 17)

    def test_no_original_game_files_committed_in_p03_artifacts(self):
        forbidden_suffixes = {".exe", ".dll", ".pak", ".ucas", ".utoc", ".wav", ".wem", ".ogg", ".mp3", ".mp4"}
        for rel in (MODEL_REL, SCHEMA_REL, PROBE_REL, P48_REL):
            self.assertNotIn(Path(rel).suffix, forbidden_suffixes)
            self.assertLess((REPO_ROOT / rel).stat().st_size, 20 * 1024 * 1024)
        for path in TRACE_DIR.glob("*.json"):
            self.assertLess(path.stat().st_size, 64 * 1024)


class TestSavedLanguageSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((REPO_ROOT / MODEL_REL).read_text(encoding="utf-8"))
        cls.base_trace = json.loads(
            (TRACE_DIR / "01_first_run_en_natural_end.json").read_text(encoding="utf-8")
        )

    def _sim_with(self, **settings):
        trace = copy.deepcopy(self.base_trace)
        trace["initial"]["settings"].update(settings)
        return SIM.Simulator(self.model, trace)

    def test_needs_first_language_select_truth_table(self):
        # NoLanguageSelect true -> bypass regardless of saved language.
        self.assertFalse(self._sim_with(no_language_select=True, saved_culture=None)._needs_first_language_select())
        self.assertFalse(self._sim_with(no_language_select=True, saved_culture="en")._needs_first_language_select())
        # NoLanguageSelect false, saved-language FString empty/unset (Num <= 1) -> needs.
        self.assertTrue(self._sim_with(no_language_select=False, saved_culture=None)._needs_first_language_select())
        self.assertTrue(self._sim_with(no_language_select=False, saved_culture="")._needs_first_language_select())
        # NoLanguageSelect false, saved-language FString present (Num > 1) -> bypass.
        self.assertFalse(self._sim_with(no_language_select=False, saved_culture="en")._needs_first_language_select())
        self.assertFalse(self._sim_with(no_language_select=False, saved_culture="ja")._needs_first_language_select())

    def test_guard_expression_matches_verified_disassembly(self):
        guards = {g["id"]: g for g in self.model["guards"]}
        g = guards["g_needs_first_language_select"]
        self.assertIn("saved-language FString", g["expression"])
        self.assertIn("+0x68", g["description"])
        self.assertIn("[this+0x70]", g["description"])
        self.assertNotIn("language count", g["expression"].lower())
        self.assertNotIn("language count", g["description"].lower())
        refs = {(e["kind"], e["ref"]) for e in g["evidence"]}
        self.assertIn(("exe_function", "settings_needs_lang"), refs)
        self.assertIn(("exe_function", "settings_apply_lang_entry"), refs)
        self.assertIn(("exe_function", "settings_delete_lang"), refs)
        self.assertIn(("exe_function", "settings_save_lang"), refs)
        self.assertIn(("exe_instruction", "0x144dc1987"), refs)
        self.assertIn(("exe_instruction", "0x144dbd7d6"), refs)
        self.assertIn(("exe_instruction", "0x144dc19c6"), refs)
        funcs = {f["id"]: f for f in self.model["native_functions"]}
        self.assertIn("FString::operator=", funcs["settings_apply_lang_entry"]["summary"])
        self.assertIn("this+0x68", funcs["settings_delete_lang"]["summary"])

    def test_language_states_and_transitions_use_corrected_text(self):
        states = {s["id"]: s for s in self.model["states"]}
        self.assertIn("saved-language FString at [settings+0x68]", states["language_select"]["summary"])
        transitions = {t["id"]: t for t in self.model["transitions"]}
        self.assertIn("saved-language FString exists", transitions["t_lang_bypass_immediate"]["guard"])
        self.assertIn("langselect_complete", transitions["t_lang_bypass_immediate"]["action"])

    def test_saved_culture_field_is_required(self):
        trace = copy.deepcopy(self.base_trace)
        del trace["initial"]["settings"]["saved_culture"]
        with self.assertRaises(SIM.SimError):
            SIM.Simulator(self.model, trace)
        trace2 = copy.deepcopy(self.base_trace)
        trace2["initial"]["settings"]["saved_culture"] = 5
        with self.assertRaises(SIM.SimError):
            SIM.Simulator(self.model, trace2)


class TestHelpersAndGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((REPO_ROOT / MODEL_REL).read_text(encoding="utf-8"))
        cls.base_trace = json.loads(
            (TRACE_DIR / "01_first_run_en_natural_end.json").read_text(encoding="utf-8")
        )

    def test_extract_option_case_insensitive(self):
        self.assertEqual(SIM.extract_option("?From=Menu?", "From"), "Menu")
        self.assertEqual(SIM.extract_option("?from=menu", "From"), "menu")
        self.assertEqual(SIM.extract_option("?A=1?From=NewGame?", "From"), "NewGame")
        self.assertIsNone(SIM.extract_option("", "From"))
        self.assertIsNone(SIM.extract_option("?Other=Menu", "From"))
        self.assertIsNone(SIM.extract_option("?From", "From"))

    def test_boot_logo_variant_matrix_symbolic(self):
        expected = {
            "en": "EN",
            "ja": "JP",
            "ja-JP": "JP",
            "JA": "JP",
            "zh-Hans": "SC",
            "zh-hans-CN": "SC",
            "zh-CN": "SC",
            "zh-cn": "SC",
            "zh-SG": "SC",
            "zh-Hant": "EN",
            "ko": "EN",
            "ru": "EN",
            "fr": "EN",
            "de": "EN",
            "es-ES": "EN",
            "es-419": "EN",
            "it": "EN",
            "pt-BR": "EN",
            "pl": "EN",
            "tr": "EN",
            "th": "EN",
        }
        for culture, want in expected.items():
            self.assertEqual(SIM.boot_logo_variant_for(culture), want, culture)
        self.assertIsNone(SIM.boot_logo_variant_for(None))

    def test_title_logo_index_exact_match_only(self):
        expected = {
            "en": 0,
            "EN": 0,
            "ja": 1,
            "zh-Hans": 2,
            "zh-hans": 2,
            "zh-CN": 0,
            "zh-SG": 0,
            "zh-Hant": 0,
            "ko": 0,
        }
        for culture, want in expected.items():
            self.assertEqual(SIM.title_logo_index_for(culture), want, culture)
        self.assertIsNone(SIM.title_logo_index_for(None))

    def test_logo_selection_model_matrix_consistent(self):
        rows = self.model["logo_selection"]["language_matrix"]
        self.assertEqual(len(rows), 15)
        for row in rows:
            self.assertEqual(
                SIM.boot_logo_variant_for(row["culture"]),
                row["boot_logo_variant"],
                row["culture"],
            )
            self.assertEqual(
                SIM.title_logo_index_for(row["culture"]),
                row["title_logo_switcher_index"],
                row["culture"],
            )

    def test_gate_from_menu_bypasses_even_on_first_play(self):
        trace = copy.deepcopy(self.base_trace)
        trace["initial"]["world_options"] = "?From=mEnU?"
        trace["events"] = []
        trace["expected"] = {}
        result = SIM.simulate(self.model, trace)
        self.assertEqual(
            result["transitions"],
            ["t_engine_to_boot_map", "t_boot_begin_gate_false", "t_title_show"],
        )
        self.assertEqual(result["final"]["state"], "title_menu")
        self.assertEqual(result["final"]["boot_flow_played_flag"], 0)

    def test_gate_token_matching_is_case_insensitive(self):
        trace = copy.deepcopy(self.base_trace)
        trace["initial"]["boot_flow"] = {
            "played_flag": 1,
            "saved_token": "SkipBootFlow",
            "dev_token": "skipbootflow",
        }
        trace["events"] = [
            {"event": "language_decided", "index": 1},
            {"event": "natural_end"},
        ]
        result = SIM.simulate(self.model, trace)
        self.assertEqual(result["transitions"][1], "t_boot_begin_gate_true")
        self.assertEqual(result["final"]["culture"], "ja")
        self.assertEqual(result["final"]["boot_logo_variant"], "JP")

    def test_gate_played_flag_and_token_mismatch_skips_boot(self):
        trace = copy.deepcopy(self.base_trace)
        trace["initial"]["boot_flow"] = {
            "played_flag": 1,
            "saved_token": "SkipBootFlow",
            "dev_token": "DifferentToken",
        }
        trace["events"] = []
        result = SIM.simulate(self.model, trace)
        self.assertEqual(result["final"]["state"], "title_menu")
        self.assertNotIn("language_select", result["states"])
        self.assertFalse(result["final"]["boot_notice_shown"])

    def test_timeout_sets_open_flag_and_leaves_culture_unresolved(self):
        result = SIM.simulate(
            self.model,
            json.loads((TRACE_DIR / "13_language_timeout_open_p48_o4.json").read_text(encoding="utf-8")),
        )
        self.assertEqual(result["final"]["open_transitions_taken"], ["t_lang_timeout"])
        self.assertEqual(result["final"]["open_flags"], ["p48_o4_timeout_auto_language_unresolved"])
        self.assertIsNone(result["final"]["culture"])
        self.assertIsNone(result["final"]["boot_logo_variant"])
        self.assertIsNone(result["final"]["title_logo_index"])

    def test_unknown_event_raises(self):
        trace = copy.deepcopy(self.base_trace)
        trace["events"] = [{"event": "does_not_exist"}]
        with self.assertRaises(SIM.SimError):
            SIM.simulate(self.model, trace)

    def test_invalid_language_index_raises(self):
        trace = copy.deepcopy(self.base_trace)
        trace["events"] = [{"event": "language_decided", "index": 15}]
        with self.assertRaises(SIM.SimError):
            SIM.simulate(self.model, trace)
        trace["events"] = [{"event": "language_decided", "index": -1}]
        with self.assertRaises(SIM.SimError):
            SIM.simulate(self.model, trace)
        trace["events"] = [{"event": "language_decided", "index": True}]
        with self.assertRaises(SIM.SimError):
            SIM.simulate(self.model, trace)

    def test_title_options_and_urls(self):
        transitions = {t["id"]: t for t in self.model["transitions"]}
        self.assertIn("From=NewGame?", transitions["t_newgame_load"]["action"])
        self.assertIn("From=Continue?", transitions["t_continue_load"]["action"])
        self.assertIn("p48_o3", transitions["t_challenge_load"]["open_items"])
        self.assertIn("GetChallengeStartMapOptions", transitions["t_challenge_load"]["action"])
        urls = {
            "t_title_link_qq": "https://x.com/pukeygoddess",
            "t_title_link_discord": "https://alliance-arts.co.jp/redirect/whoyou_discord/ ",
            "t_title_link_x": "https://steamcommunity.com/app/4150720/discussions/",
            "t_title_link_streamguide": "https://alliance-arts.co.jp/news-detail/2793/",
        }
        for tid, url in urls.items():
            self.assertEqual(transitions[tid]["action"], f"LaunchURL('{url}')")
            self.assertIn(url, transitions[tid]["action"])
        self.assertTrue(urls["t_title_link_discord"].endswith(" "))
        self.assertTrue(transitions["t_title_link_discord"]["action"].endswith("')"))

    def test_title_links_fixture_launches_all_four_urls(self):
        trace = json.loads((TRACE_DIR / "26_title_links_launchers.json").read_text(encoding="utf-8"))
        result = SIM.simulate(self.model, trace)
        self.assertEqual(len(result["final"]["urls_launched"]), 4)
        self.assertEqual(result["final"]["state"], "title_menu")


class TestTraceFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((REPO_ROOT / MODEL_REL).read_text(encoding="utf-8"))
        cls.paths = sorted(TRACE_DIR.glob("*.json"))

    def test_fixture_inventory(self):
        names = [p.stem for p in self.paths]
        self.assertEqual(len(names), 28)
        self.assertEqual(names, EXPECTED_FIXTURE_NAMES)

    def test_all_fixtures_replay_and_match_expected(self):
        for path in self.paths:
            with self.subTest(fixture=path.name):
                trace = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(trace["schema"], "dgps4.gameplay.boot-flow-trace/1")
                self.assertEqual(trace["name"], path.stem)
                result = SIM.simulate(self.model, trace)
                self.assertEqual(SIM.compare_expected(result, trace["expected"]), [])

    def test_simulator_check_cli(self):
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(SIM_TOOL), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK: 28 boot-flow trace fixtures replayed deterministically", proc.stdout)

    def test_deterministic_replay_does_not_mutate_trace(self):
        path = TRACE_DIR / "01_first_run_en_natural_end.json"
        trace = json.loads(path.read_text(encoding="utf-8"))
        snapshot = json.dumps(trace, sort_keys=True)
        r1 = SIM.simulate(self.model, trace)
        r2 = SIM.simulate(self.model, trace)
        self.assertEqual(r1, r2)
        self.assertEqual(json.dumps(trace, sort_keys=True), snapshot)

    def test_every_model_transition_exercised_except_documented_open_or_modal(self):
        taken = set()
        for path in self.paths:
            trace = json.loads(path.read_text(encoding="utf-8"))
            result = SIM.simulate(self.model, trace)
            taken.update(result["transitions"])
        model_ids = {t["id"] for t in self.model["transitions"]}
        self.assertTrue(taken.issubset(model_ids))
        # All boot-flow, title transition and confirm/choice edges are exercised.
        must_hit = {
            "t_engine_to_boot_map",
            "t_boot_begin_gate_true",
            "t_boot_begin_gate_false",
            "t_lang_bypass_immediate",
            "t_lang_decided",
            "t_lang_timeout",
            "t_notice_natural_end",
            "t_notice_skip",
            "t_notice_autoadvance",
            "t_title_show",
            "t_title_newgame_nosave",
            "t_title_newgame_hassave",
            "t_title_delete_save",
            "t_title_continue_blocked",
            "t_title_continue",
            "t_title_challenge_nosave",
            "t_title_challenge_choice",
            "t_title_setting",
            "t_title_exit",
            "t_title_credits",
            "t_title_link_qq",
            "t_title_link_discord",
            "t_title_link_x",
            "t_title_link_streamguide",
            "t_confirm_cancelled",
            "t_confirm_newgame",
            "t_confirm_exit",
            "t_confirm_challenge_newgame",
            "t_confirm_delete_save",
            "t_choice_continue_challenge",
            "t_choice_newgame",
            "t_choice_dismissed",
            "t_difficulty_selected",
            "t_newgame_load",
            "t_continue_load",
            "t_challenge_load",
            "t_exit_quit",
        }
        self.assertEqual(must_hit - taken, set())
        missing = model_ids - taken
        # t_notice_null_player is inferred/untested by design (null MediaPlayer arg).
        self.assertEqual(missing, {"t_notice_null_player"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
