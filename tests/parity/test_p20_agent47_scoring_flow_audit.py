#!/usr/bin/env python3
"""Tests for tools/parity/p20_agent47_scoring_flow_audit.py.

Pure standard library. Builds a minimal p20+p86 merged post-p86 host
playthrough trace that satisfies every audit check, then mutates it into the
known pre-p86 486a7c4 failure modes (and the pre-p20 p86 standalone session
hash) to prove the audit rejects them.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p20_agent47_scoring_flow_audit as audit  # noqa: E402


def make_valid_trace():
    body = [
        {"type": "state", "screen": "menu", "tick": 2550, "phase": "replace",
         "from": "title", "raw": "difficulty_select", "stack_depth": 1},
        {"type": "ui", "screen": "menu", "tick": 2551, "widget": "WB_DifficultySelect",
         "tag": "mounted", "visible": True},
        {"type": "ui", "screen": "menu", "tick": 2552, "tag": "label_alcohol_max",
         "text": "Max Intoxication"},
        {"type": "ui", "screen": "menu", "tick": 2553, "tag": "label_lp",
         "text": "Lives (number of candles)"},
        {"type": "ui", "screen": "menu", "tick": 2554, "tag": "label_initial_hand",
         "text": "Starting Hand Size"},
        {"type": "ui", "screen": "menu", "tick": 2555, "tag": "label_hand_limit",
         "text": "Max Hand Size"},
        {"type": "ui", "screen": "menu", "tick": 2556, "tag": "value_alcohol_max",
         "text": "15"},
        {"type": "ui", "screen": "menu", "tick": 2557, "tag": "value_lp",
         "text": "0"},
        {"type": "ui", "screen": "menu", "tick": 2558, "tag": "value_initial_hand",
         "text": "0"},
        {"type": "ui", "screen": "menu", "tick": 2559, "tag": "value_hand_limit",
         "text": "2"},
        {"type": "event", "name": "difficulty_selected", "tick": 2560,
         "detail": "Normal card selected; WB_DifficultySelect bound from recovered difficulty preview",
         "data": {"difficulty": "normal", "level": 1, "max_level": 20,
                  "alcohol_max": 15, "hand_limit": 2, "initial_hand": 0, "lp": 0,
                  "bound": 27}},
        {"type": "state", "screen": "bar_round", "tick": 2570},
        {"type": "state", "screen": "search", "tick": 2610},
        {"type": "event", "name": "victory_coin", "tick": 2590,
         "data": {"seq": 359, "state": "BustBartender"},
         "detail": "base=0 coins=0 resolved=true unresolved="},
        {"type": "event", "name": "add_coin", "tick": 2590,
         "data": {"seq": 360, "state": "BustBartender"},
         "detail": "amount=0 coin=0->0"},
        {"type": "score", "tick": 2590, "target": "coins", "value": 0,
         "delta": 0, "reason": "bust_bartender_victory_coin"},
        {"type": "event", "name": "growth_transition", "tick": 2601,
         "data": {"seq": 550, "state": "GameOver"},
         "detail": "xp_granted=0 total_xp=0->0 level=1->1 ticks=1 finished=true"},
        {"type": "event", "name": "add_battle_xp", "tick": 2601,
         "data": {"seq": 551, "state": "GameOver"},
         "detail": "xp=0 total_xp=0 level=1"},
        {"type": "event", "name": "choice_dialog", "tick": 2601,
         "data": {"seq": 552, "state": "GameOver"},
         "detail": "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 "
                   "use_money=false retry_text_resolved=true"},
        {"type": "event", "name": "growth_layout", "tick": 2601,
         "data": {"seq": 553, "state": "GameOver"},
         "detail": "retry_map=/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame "
                   "title_map=/Game/Bacchus/Maps/Boot.Boot title_option=From=Menu? "
                   "fade_out_delay=0.600000"},
        {"type": "state", "screen": "result", "tick": 2630, "phase": "replace",
         "from": "search", "raw": "game_over", "stack_depth": 3},
        {"type": "event", "name": "growth_transition", "tick": 2630,
         "detail": "g02 simulate_growth_transition bound onto WB_GameOver and WB_Choise",
         "data": {"bound": 41, "finished": True, "level_after": 1,
                  "level_before": 1, "status_rows": 4, "ticks_executed": 1,
                  "total_xp_after": 0, "total_xp_before": 0, "xp_granted": 0}},
        {"type": "event", "name": "choice_dialog", "tick": 2630,
         "detail": "WB_GameOver choice dialog bound onto WB_Choise",
         "data": {"hide_retry_button": False, "left_key": "SYS_05BTN_END_000",
                  "retry_text_resolved": True, "right_key": "SYS_05BTN_TTL_000",
                  "use_money": False}},
        {"type": "score", "tick": 2631, "target": "xp.total", "value": 0,
         "delta": 0, "reason": "growth_transition"},
        {"type": "score", "tick": 2631, "target": "player.level", "value": 1,
         "delta": 0, "reason": "growth_transition"},
        {"type": "ui", "screen": "result", "tick": 2632, "tag": "bound_gauge",
         "widget": audit.GAUGE_CURRENT_WIDGET, "text": "1"},
        {"type": "ui", "screen": "result", "tick": 2632, "tag": "bound_gauge",
         "widget": audit.GAUGE_MAX_WIDGET, "text": "20"},
        {"type": "ui", "screen": "result", "tick": 2632, "tag": "bound_choice",
         "widget": audit.RESULT_CHOICE_WIDGET, "text": "Title Screen"},
        {"type": "state", "screen": "save", "tick": 2650},
        {"type": "state", "screen": "load", "tick": 2670},
    ]
    header = {
        "type": "header", "schema": "dg-parity-trace-v1", "source": "port",
        "screens": ["boot", "title", "menu", "bar_round", "gameplay", "search",
                    "result", "save", "load", "settings", "pause", "video"],
    }
    summary = {
        "type": "summary", "result": "ok", "tick": 2673, "final_screen": "load",
        "counters": {
            "session_entries": 559, "session_ticks": 32,
            "session_trace_hash": "f142f4eacaa64e57",
            "result_status_rows": 4, "result_bound": 41,
        },
    }
    return [header] + body + [summary]


def ids_of(result):
    return {f["id"] for f in result["failures"]}


class AuditTests(unittest.TestCase):
    def test_valid_post_p86_trace_passes_all_checks(self):
        result = audit.audit_records(make_valid_trace())
        self.assertTrue(result["ok"], msg=json.dumps(result["failures"], indent=2))
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["checks_total"], 79)
        self.assertEqual(result["checks_passed"], 79)

    def test_pre_p86_status_rows_six_rejected(self):
        records = make_valid_trace()
        for rec in records:
            if rec.get("name") == "growth_transition" and "status_rows" in rec.get("data", {}):
                rec["data"]["status_rows"] = 6
            if rec.get("type") == "summary":
                rec["counters"]["result_status_rows"] = 6
        failures = ids_of(audit.audit_records(records))
        self.assertIn("result.growth.status_rows", failures)
        self.assertIn("summary.result_status_rows", failures)

    def test_pre_p86_synthetic_victory_coin_rejected(self):
        records = make_valid_trace()
        for rec in records:
            if rec.get("name") == "victory_coin" and rec.get("data", {}).get("state"):
                rec["detail"] = "base=100 coins=200 resolved=true unresolved=U08"
            if rec.get("name") == "add_coin" and rec.get("data", {}).get("state"):
                rec["detail"] = "amount=200 coin=0->200"
            if rec.get("type") == "score" and rec.get("target") == "coins":
                rec["value"] = 200
                rec["delta"] = 200
        failures = ids_of(audit.audit_records(records))
        for check in ("victory_coin.base", "victory_coin.coins",
                      "victory_coin.unresolved", "victory_coin.no_synthetic_hook",
                      "add_coin.amount", "add_coin.coin_after",
                      "score.coins.delta", "score.coins.value"):
            self.assertIn(check, failures)

    def test_stale_session_hashes_rejected(self):
        for stale in ("18ab32864d7c9869",   # pre-p86 p20 base
                      "9b591e95711a7b4e"):  # pre-p20 p86 standalone slice
            records = make_valid_trace()
            records[-1]["counters"]["session_trace_hash"] = stale
            failures = ids_of(audit.audit_records(records))
            self.assertIn("session.trace_hash", failures, msg=stale)

    def test_session_trace_hash_override_for_alternate_baseline(self):
        records = make_valid_trace()
        records[-1]["counters"]["session_trace_hash"] = "9b591e95711a7b4e"
        self.assertIn("session.trace_hash", ids_of(audit.audit_records(records)))
        overridden = audit.audit_records(
            records, session_trace_hash="9b591e95711a7b4e")
        self.assertTrue(overridden["ok"],
                        msg=json.dumps(overridden["failures"], indent=2))

    def test_choice_key_mismatch_rejected(self):
        records = make_valid_trace()
        for rec in records:
            if rec.get("name") == "choice_dialog":
                if "state" in rec.get("data", {}):
                    rec["detail"] = ("left=SYS_05BTN_END_000 right=SYS_05BTN_END_020 "
                                     "use_money=false retry_text_resolved=true")
                elif "left_key" in rec.get("data", {}):
                    rec["data"]["right_key"] = "SYS_05BTN_END_020"
        failures = ids_of(audit.audit_records(records))
        self.assertIn("gameover.choice.right", failures)
        self.assertIn("result.choice.right_key", failures)

    def test_wrong_gauge_text_and_missing_result_state_rejected(self):
        records = make_valid_trace()
        for rec in records:
            if rec.get("widget") == audit.GAUGE_CURRENT_WIDGET:
                rec["text"] = "2"
            if rec.get("type") == "state" and rec.get("screen") == "result":
                rec["screen"] = "other"
        failures = ids_of(audit.audit_records(records))
        self.assertIn("result.ui.gauge_current_level", failures)
        self.assertIn("result.state_record", failures)

    def test_missing_binder_growth_and_choice_rejected(self):
        records = make_valid_trace()
        records = [r for r in records if not (
            r.get("name") == "growth_transition" and "status_rows" in r.get("data", {}))]
        records = [r for r in records if not (
            r.get("name") == "choice_dialog" and "left_key" in r.get("data", {}))]
        failures = ids_of(audit.audit_records(records))
        self.assertIn("result.growth.event", failures)
        self.assertIn("result.choice.event", failures)

    def test_parse_kv_detail_handles_empty_and_ranges(self):
        parsed = audit.parse_kv_detail("base=0 coins=0 resolved=true unresolved=")
        self.assertEqual(parsed["base"], "0")
        self.assertEqual(parsed["unresolved"], "")
        parsed = audit.parse_kv_detail(
            "xp_granted=0 total_xp=0->0 level=1->1 ticks=1 finished=true")
        self.assertEqual(parsed["total_xp_before"], "0")
        self.assertEqual(parsed["total_xp_after"], "0")
        self.assertEqual(parsed["level_before"], "1")
        self.assertEqual(parsed["level_after"], "1")
        parsed = audit.parse_kv_detail("amount=0 coin=0->0")
        self.assertEqual(parsed["amount"], "0")
        self.assertEqual(parsed["coin_before"], "0")
        self.assertEqual(parsed["coin_after"], "0")

    def test_audit_file_records_sha_and_bytes(self):
        records = make_valid_trace()
        text = "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":"))
                         for r in records) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            path.write_bytes(text.encode("utf-8"))
            result = audit.audit_file(path)
        self.assertTrue(result["ok"], msg=json.dumps(result["failures"], indent=2))
        self.assertEqual(result["trace"]["records"], len(records))
        self.assertEqual(result["trace"]["bytes"], len(text.encode("utf-8")))
        self.assertEqual(result["trace"]["sha256"],
                         __import__("hashlib").sha256(text.encode("utf-8")).hexdigest())


if __name__ == "__main__":
    unittest.main()
