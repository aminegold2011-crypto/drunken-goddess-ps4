#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent46_integration_audit.py (stdlib unittest only).

Run from the repo root:
  python -X utf8 tests/parity/test_fix12_agent46_integration_audit.py -v
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent46_integration_audit.py"
SPEC = REPO / "reports" / "evidence" / "fix12" / "agent-49" / "fix12_script_command_spec.json"

spec = importlib.util.spec_from_file_location("fix12_a46_integration_audit", TOOL)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


def make_spec(hide_count=2):
    base = {"exec_index": 2, "export_index": 22, "class": "BCS_ChobiCommand_RemoveAllGlasses"}
    hide = [
        {"exec_index": 20, "export_index": 35, "class": "BP_ChobiCommand_HideCoinUI_C"},
        {"exec_index": 41, "export_index": 36, "class": "BP_ChobiCommand_HideCoinUI_C"},
    ][:hide_count]
    return {
        "spec_canonical_sha256": "0" * 64,
        "scripts": {"CS_EVENT_010_00": {"exec_order": [base] + hide}},
    }


def make_trace(entries, declared_hash=None, ticks="20"):
    lines = [f"{seq}|{tick}|{action}|{state}|{detail}" for seq, (tick, action, state, detail) in enumerate(entries, 1)]
    text = "\n".join(lines)
    digest = audit.fnv1a64(text) if declared_hash is None else declared_hash
    return "\n".join(
        ["scenario=full_round"] + lines + [f"ticks={ticks}", "states=MapEntry,Start,BustBartender", f"hash={digest}"]
    ) + "\n"


def good_entries(hide_rows=2):
    entries = [
        (1, "map_enter", "MapEntry", "options=From=NewGame?"),
        (20, "script", "BustBartender", "CS_EVENT_010_00 async"),
        (20, "script_command", "BustBartender", "ShowOverkillBonus"),
        (20, "script_command", "BustBartender", "AddCoinBattleWin PopCoinUI -> Delay(0.5)"),
    ]
    for _ in range(hide_rows):
        entries.append((20, "script_command", "BustBartender", "HideCoinUI"))
    entries.append((20, "script_completed", "BustBartender", "CS_EVENT_010_00"))
    entries.append((20, "wait_delay", "BustBartender", "Delay=3.000000 SkipOffset=1367"))
    return entries


def bad_order_entries(hide_rows=2):
    entries = [
        (1, "map_enter", "MapEntry", "options=From=NewGame?"),
        (20, "script", "BustBartender", "CS_EVENT_010_00 async"),
        (20, "script_completed", "BustBartender", "CS_EVENT_010_00"),
        (20, "script_command", "BustBartender", "ShowOverkillBonus"),
        (20, "victory_coin", "BustBartender", "base=800 coins=1600 resolved=true unresolved="),
    ]
    for _ in range(hide_rows):
        entries.append((20, "script_command", "BustBartender", "HideCoinUI"))
    entries.append((20, "wait_delay", "BustBartender", "Delay=3.000000 SkipOffset=1367"))
    return entries


def make_tree(root: Path, *, hide_count=2, scoring_count=None, hide_rows=2, ordering="good",
              markers=True, tamper_hash=False):
    if scoring_count is None:
        scoring_count = hide_count
    (root / "src" / "gameplay").mkdir(parents=True, exist_ok=True)
    (root / "analysis" / "gameplay").mkdir(parents=True, exist_ok=True)
    (root / "reports" / "evidence" / "fix12" / "agent-49").mkdir(parents=True, exist_ok=True)
    (root / "reports" / "evidence" / "fix12" / "agent-49" / "fix12_script_command_spec.json").write_text(
        json.dumps(make_spec(hide_count)), encoding="utf-8"
    )
    scoring = (
        '  } else if (script_name == "CS_EVENT_010_00") {\n'
        "    out.known_script = true;\n"
        f"    out.hide_coin_ui_count = {scoring_count};\n"
        "  }\n"
    )
    (root / "src" / "gameplay" / "scoring.cpp").write_text(scoring, encoding="utf-8")

    if markers:
        h_text = "  void run_script(int, bool, int, int, int, int on_failed, int on_executed);\n"
        cpp_text = (
            "auto finish = [this, body = std::move(on_executed), cb = std::move(on_complete)]() { body(); };\n"
            "ctx.suppress_decoded_ending_script_effects = ending_id != 1;\n"
            "auto on_script_aborted = [&]() {};\n"
            "auto on_script_aborted = [&]() {};\n"
            "ctx.run_script(id, true, finished, ScriptRunArgs{}, on_script_aborted);\n"
            "ctx.run_script(other, true, finished, ScriptRunArgs{}, on_script_aborted);\n"
        )
        search_h = "bool apply_round_progress_to_saved_profile();\n"
    else:
        h_text = "  void run_script(int, bool, int, int, int, int on_failed);\n"
        cpp_text = "auto finish = [this, cb = std::move(on_complete)]() {};\n"
        search_h = "// bHasWonAgainstFam is left untouched.\n"
    (root / "src" / "gameplay" / "main_game_session.h").write_text(h_text, encoding="utf-8")
    (root / "src" / "gameplay" / "main_game_session.cpp").write_text(cpp_text, encoding="utf-8")
    (root / "src" / "gameplay" / "search_runtime.h").write_text(search_h, encoding="utf-8")

    entries = good_entries(hide_rows) if ordering == "good" else bad_order_entries(hide_rows)
    declared = "deadbeefdeadbeef" if tamper_hash else None
    (root / "analysis" / "gameplay" / "r15_full_round_trace.txt").write_text(
        make_trace(entries, declared_hash=declared, ticks="20"), encoding="utf-8"
    )


class IntegrationAuditTests(unittest.TestCase):
    def test_all_pass_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_tree(root)
            out = root / "audit.json"
            proc = run_tool(["--repo-root", str(root), "--json-out", str(out)])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(result["verdict"], "PASS")
            self.assertEqual(result["passed"], result["total"])
            self.assertEqual(result["checks"][0]["id"], "spec_hidecoin_ui_count")
            self.assertTrue(result["r15_trace"]["hash_ok"])

    def test_stale_hidecoin_ui_and_ordering_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_tree(root, scoring_count=1, hide_rows=1, ordering="bad")
            out = root / "audit.json"
            proc = run_tool(["--repo-root", str(root), "--json-out", str(out)])
            self.assertEqual(proc.returncode, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            failed = {c["id"] for c in result["checks"] if not c["ok"]}
            self.assertEqual(
                failed,
                {
                    "scoring_hidecoin_ui_count",
                    "trace_hidecoin_ui_rows",
                    "trace_script_effect_ordering",
                },
            )

    def test_missing_helper_slices_fail_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_tree(root, markers=False)
            out = root / "audit.json"
            proc = run_tool(["--repo-root", str(root), "--json-out", str(out)])
            self.assertEqual(proc.returncode, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            failed = {c["id"] for c in result["checks"] if not c["ok"]}
            self.assertEqual(
                failed,
                {
                    "ending_effects_suppressed_f7",
                    "distinct_abort_routing_a28",
                    "script_body_before_completed_a34",
                    "saved_progress_writeback_a9_a17",
                },
            )

    def test_trace_hash_tamper_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_tree(root, tamper_hash=True)
            out = root / "audit.json"
            proc = run_tool(["--repo-root", str(root), "--json-out", str(out)])
            self.assertEqual(proc.returncode, 1)
            result = json.loads(out.read_text(encoding="utf-8"))
            by_id = {c["id"]: c for c in result["checks"]}
            self.assertFalse(by_id["trace_hash_self_consistent"]["ok"])
            self.assertIn("hash declared=deadbeefdeadbeef", by_id["trace_hash_self_consistent"]["actual"])

    def test_trace_ordering_bust_both_draw(self):
        entries = [
            (10, "script", "BustBoth", "CS_Battle_Draw async"),
            (10, "script_completed", "BustBoth", "CS_Battle_Draw"),
            (10, "script_command", "BustBoth", "HideCoinUI"),
        ]
        trace = audit.parse_trace(make_trace(entries, ticks="10"))
        ok, _expected, actual = audit.check_trace_ordering(trace)
        self.assertFalse(ok)
        self.assertIn("script_completed before", actual)

    def test_committed_decoded_spec_facts(self):
        self.assertTrue(SPEC.is_file(), f"missing committed spec: {SPEC}")
        parsed = audit.parse_spec(SPEC.read_text(encoding="utf-8"))
        summary = parsed["summary"]
        event = summary["CS_EVENT_010_00"]
        self.assertEqual(len(event["hide_coin_ui"]), 2)
        self.assertEqual(
            [(e["exec_index"], e["export_index"]) for e in event["hide_coin_ui"]],
            [(20, 35), (41, 36)],
        )
        self.assertEqual(event["non_comment"], 39)
        self.assertEqual(summary["CS_Battle_Win"]["non_comment"], 62)
        self.assertEqual(summary["CS_Battle_Draw"]["non_comment"], 27)
        self.assertEqual(summary["CS_Battle_Lose"]["non_comment"], 14)
        self.assertEqual(summary["CS_Battle_GameOver"]["non_comment"], 7)
        self.assertEqual(summary["CS_Battle_Draw"]["key_counts"]["HideCoinUI"], 1)
        self.assertEqual(summary["CS_Battle_Win"]["key_counts"]["HideCoinUI"], 1)

    def test_fnv_hash_matches_known_vectors(self):
        self.assertEqual(audit.fnv1a64(""), "cbf29ce484222325")
        self.assertEqual(audit.fnv1a64("a"), "af63dc4c8601ec8c")


if __name__ == "__main__":
    unittest.main()
