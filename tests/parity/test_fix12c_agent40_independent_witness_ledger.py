#!/usr/bin/env python3
"""Tests for tools/parity/fix12c_agent40_independent_witness_ledger.py.

Run from the repo root::

    python -m unittest tests.parity.test_fix12c_agent40_independent_witness_ledger -v

The pure model/evidence tests are offline (stdlib only).  The original-exe
disassembly test runs when C:\\dgps4-cache\\original is present and is skipped
with an explicit reason otherwise.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.parity import fix12c_agent40_independent_witness_ledger as ledger_mod  # noqa: E402

EVIDENCE = REPO / "reports" / "evidence" / "fix12" / "agent-40"
LEDGER_PATH = EVIDENCE / "fix12c_witness_ledger.json"
WITNESS_PATH = EVIDENCE / "host_witness.json"
DT_PATH = REPO / ledger_mod.DT_REL


def load_committed_ledger() -> dict:
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


def model_rows_from_ledger(ledger: dict) -> list[dict]:
    return [
        {
            "level": int(r["level"]),
            "xp": int(r["xp_to_this_level"]),
            "xp_hard": int(r["xp_to_this_level_hard"]),
            "lp": int(r["lp"]),
        }
        for r in ledger["datatable"]["rows"]
    ]


def model_rule_from_ledger(ledger: dict) -> dict:
    cdo = ledger["datatable"]["rule_cdo"]
    return {
        "game_level_count": int(cdo["game_level_count"]),
        "xp_multiplier": float(cdo["xp_multiplier"]),
        "max_player_level_override": int(cdo["max_player_level_override"]),
    }


class F6ModelTests(unittest.TestCase):
    def test_precedence_chain(self) -> None:
        m = ledger_mod.f6_model
        self.assertEqual(m(False, True, 1, 1, 1, 1, False), "From=NewGame?")
        self.assertEqual(m(True, False, 1, 1, 1, 1, False), "From=NewGame?")
        self.assertEqual(m(True, True, 1, 1, 1, 1, False), "")
        self.assertEqual(m(True, True, 2, 1, 0, 0, False), "From=Continue?")
        self.assertEqual(m(True, True, 0, 1, 1, 1, False), "From=Continue?")
        self.assertEqual(m(True, True, 0, 0, 1, 0, False), "")
        self.assertEqual(m(True, True, 0, 0, 0, 1, False), "")
        self.assertEqual(m(True, True, 0, 0, 0, 0, False), "From=NewGame?")

    def test_raw_byte_and_masking(self) -> None:
        m = ledger_mod.f6_model
        # +0x3f0 is compared as a byte equal to 1.
        self.assertEqual(m(True, True, 0x101, 0, 0, 0, False), "")
        self.assertEqual(m(True, True, 0x100, 0, 0, 0, False), "From=NewGame?")
        # +0x1b7 masks to its low byte; 0x100 is zero and 0x101 is non-zero.
        self.assertEqual(m(True, True, 0, 0x100, 0, 0, False), "From=NewGame?")
        self.assertEqual(m(True, True, 0, 0x101, 0, 0, False), "From=Continue?")
        # ShippingDemoFlag false in Shipping; when true it bypasses ChallengeCheck.
        self.assertEqual(m(True, True, 1, 0, 0, 0, True), "From=NewGame?")
        self.assertEqual(m(True, True, 1, 1, 0, 0, True), "From=Continue?")

    def test_forced_challenge_policy_semantics(self) -> None:
        m = ledger_mod.f6_model
        self.assertEqual(m(True, True, 0, 1, 1, 1, False, forced_challenge=True), "")
        self.assertEqual(m(False, True, 0, 1, 0, 0, False, forced_challenge=True), "From=NewGame?")
        self.assertEqual(m(True, True, 0, 0, 0, 0, True, forced_challenge=True), "From=NewGame?")
        self.assertEqual(m(True, True, 0, 1, 0, 0, False, forced_challenge=True), "")

    def test_64_row_base_counts_49_4_11(self) -> None:
        counts = {"From=NewGame?": 0, "From=Continue?": 0, "empty": 0}
        for has_gi in (False, True):
            for mask in range(32):
                out = ledger_mod.f6_model(
                    has_gi,
                    bool(mask & 0x10),
                    1 if (mask & 0x08) else 0,
                    1 if (mask & 0x04) else 0,
                    1 if (mask & 0x02) else 0,
                    1 if (mask & 0x01) else 0,
                    False,
                )
                if out == "From=NewGame?":
                    counts["From=NewGame?"] += 1
                elif out == "From=Continue?":
                    counts["From=Continue?"] += 1
                else:
                    counts["empty"] += 1
        self.assertEqual(counts, {"From=NewGame?": 49, "From=Continue?": 4, "empty": 11})
        # has_gi=True half matches the a22 probe's 17/4/11 32-row truth table.
        gi_true = {"From=NewGame?": 0, "From=Continue?": 0, "empty": 0}
        for mask in range(32):
            out = ledger_mod.f6_model(
                True,
                bool(mask & 0x10),
                1 if (mask & 0x08) else 0,
                1 if (mask & 0x04) else 0,
                1 if (mask & 0x02) else 0,
                1 if (mask & 0x01) else 0,
                False,
            )
            if out == "From=NewGame?":
                gi_true["From=NewGame?"] += 1
            elif out == "From=Continue?":
                gi_true["From=Continue?"] += 1
            else:
                gi_true["empty"] += 1
        self.assertEqual(gi_true, {"From=NewGame?": 17, "From=Continue?": 4, "empty": 11})

    def test_raw_edge_counts_40_16_39(self) -> None:
        counts = {"From=NewGame?": 0, "From=Continue?": 0, "empty": 0}
        specs = []
        for v in ledger_mod.RAW_VALUES:
            specs += [
                (1, 1, v, 0, 0, 0, 0),
                (1, 0, v, 0, 0, 0, 0),
                (1, 1, v, 0, 0, 0, 1),
                (1, 1, 0, v, 0, 0, 0),
                (1, 1, 0, 0, v, 0, 0),
                (1, 1, 0, 0, 0, v, 0),
                (1, 1, 0, v, 0, 0, 1),
            ]
        for v1 in ledger_mod.COMBO_VALUES:
            for v2 in ledger_mod.COMBO_VALUES:
                specs.append((1, 1, 0, 0, v1, v2, 0))
        self.assertEqual(len(specs), 95)
        for spec in specs:
            out = ledger_mod.f6_model(
                spec[0] == 1,
                spec[1] == 1,
                spec[2],
                spec[3],
                spec[4],
                spec[5],
                spec[6] == 1,
            )
            if out == "From=NewGame?":
                counts["From=NewGame?"] += 1
            elif out == "From=Continue?":
                counts["From=Continue?"] += 1
            else:
                counts["empty"] += 1
        self.assertEqual(counts, {"From=NewGame?": 40, "From=Continue?": 16, "empty": 39})

    def test_challenge_model(self) -> None:
        c = ledger_mod.challenge_model
        self.assertTrue(c(True, 1, False))
        self.assertFalse(c(True, 0, False))
        self.assertFalse(c(True, 2, False))
        self.assertFalse(c(True, 1, True))  # demo flag bypass
        self.assertFalse(c(False, 1, False))
        self.assertTrue(c(True, 0x101, False))
        self.assertFalse(c(True, 0x100, False))


class LpModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ledger = load_committed_ledger()
        cls.rows = model_rows_from_ledger(cls.ledger)
        cls.rule = model_rule_from_ledger(cls.ledger)

    def test_dt_in_repo_matches_committed_ledger(self) -> None:
        if not DT_PATH.exists():
            self.skipTest(f"DT table absent on this branch: {DT_PATH}")
        dt = json.loads(DT_PATH.read_text(encoding="utf-8"))
        rows = ledger_mod.load_level_rows(dt)
        self.assertEqual(
            [[r["level"], r["xp"], r["xp_hard"], r["lp"]] for r in rows],
            [[r["level"], r["xp"], r["xp_hard"], r["lp"]] for r in self.rows],
        )
        bands = ledger_mod.lp_bands(rows)
        self.assertEqual(bands["lp_by_level"]["1"], 0)
        self.assertEqual(bands["lp_by_level"]["2"], 0)
        self.assertEqual(bands["lp_by_level"]["3"], 1)
        self.assertEqual(bands["lp_by_level"]["6"], 2)
        self.assertEqual(bands["lp_by_level"]["10"], 3)
        self.assertEqual(bands["lp_by_level"]["20"], 3)

    def test_reset_model_normal_hard_lp(self) -> None:
        m = ledger_mod.reset_model
        normal63 = m(
            {
                "name": "n63",
                "input": {
                    "total_xp": 63,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((normal63["player_level"], normal63["lp"], normal63["max_lp"]), (3, 1, 1))
        hard63 = m(
            {
                "name": "h63",
                "input": {
                    "total_xp": 63,
                    "stored_difficulty": 1,
                    "current_game_level": 1,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((hard63["player_level"], hard63["lp"], hard63["max_lp"]), (2, 0, 0))
        hard71 = m(
            {
                "name": "h71",
                "input": {
                    "total_xp": 71,
                    "stored_difficulty": 1,
                    "current_game_level": 1,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((hard71["player_level"], hard71["lp"]), (3, 1))
        final63 = m(
            {
                "name": "final63",
                "input": {
                    "total_xp": 63,
                    "stored_difficulty": 0,
                    "current_game_level": 5,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((final63["player_level"], final63["lp"]), (2, 0))
        neg = m(
            {
                "name": "neg",
                "input": {
                    "total_xp": -25,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((neg["total_xp"], neg["player_level"], neg["lp"]), (0, 1, 0))
        newgame = m(
            {
                "name": "ng",
                "input": {
                    "total_xp": 63,
                    "stored_difficulty": 1,
                    "current_game_level": 1,
                    "via": "newgame",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual(
            (newgame["player_level"], newgame["lp"], newgame["difficulty"], newgame["new_game_count"]),
            (3, 1, 0, 1),
        )
        huge = m(
            {
                "name": "huge",
                "input": {
                    "total_xp": 100000,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "via": "reset",
                    "newgame_difficulty": 0,
                },
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((huge["player_level"], huge["lp"]), (20, 3))

    def test_battle_xp_model(self) -> None:
        m = ledger_mod.battle_xp_model
        early = m(
            {
                "input": {
                    "total_xp": 63,
                    "player_level": 3,
                    "lp": 1,
                    "max_lp": 1,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "run_alcohol_consumed": 7,
                    "amount": 0,
                }
            },
            self.rows,
            self.rule,
        )
        self.assertFalse(early["result"]["has_effective_xp"])
        self.assertEqual(early["observed"]["run_alcohol_consumed"], 0)
        self.assertEqual(early["observed"]["total_xp"], 63)
        neg = m(
            {
                "input": {
                    "total_xp": 10,
                    "player_level": 1,
                    "lp": 0,
                    "max_lp": 0,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "run_alcohol_consumed": 3,
                    "amount": -50,
                }
            },
            self.rows,
            self.rule,
        )
        self.assertFalse(neg["result"]["leveled_up"])
        self.assertEqual(neg["result"]["level"], 1)
        carry = m(
            {
                "input": {
                    "total_xp": 63,
                    "player_level": 3,
                    "lp": 0,
                    "max_lp": 1,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "run_alcohol_consumed": 0,
                    "amount": 123,
                }
            },
            self.rows,
            self.rule,
        )
        self.assertEqual(
            (carry["observed"]["player_level"], carry["observed"]["lp"], carry["observed"]["max_lp"]),
            (6, 1, 2),
        )
        clamp_lp = m(
            {
                "input": {
                    "total_xp": 141,
                    "player_level": 5,
                    "lp": 3,
                    "max_lp": 1,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "run_alcohol_consumed": 0,
                    "amount": 45,
                }
            },
            self.rows,
            self.rule,
        )
        self.assertEqual((clamp_lp["observed"]["player_level"], clamp_lp["observed"]["lp"], clamp_lp["observed"]["max_lp"]), (6, 2, 2))
        cap = m(
            {
                "input": {
                    "total_xp": 2147483000,
                    "player_level": 1,
                    "lp": 0,
                    "max_lp": 0,
                    "stored_difficulty": 0,
                    "current_game_level": 1,
                    "run_alcohol_consumed": 0,
                    "amount": 1000,
                }
            },
            self.rows,
            self.rule,
        )
        self.assertEqual(cap["returned_total_xp"], ledger_mod.INT_MAX)
        self.assertEqual(cap["observed"]["player_level"], 20)
        self.assertTrue(cap["result"]["leveled_up"])


class EvidenceTests(unittest.TestCase):
    def test_committed_files_are_lf(self) -> None:
        for path in (LEDGER_PATH, WITNESS_PATH, EVIDENCE / "fix12c_witness_ledger.txt"):
            self.assertTrue(path.exists(), f"missing evidence file {path}")
            raw = path.read_bytes()
            self.assertNotIn(b"\r\n", raw, f"{path} contains CRLF")
            self.assertTrue(raw.endswith(b"\n"), f"{path} missing trailing LF")

    def test_committed_ledger_offline_verify(self) -> None:
        ok, problems = ledger_mod.offline_verify(LEDGER_PATH)
        self.assertTrue(ok, problems)
        self.assertEqual(problems, [])

    def test_offline_verify_rejects_tampering(self) -> None:
        ledger = load_committed_ledger()
        tampered = copy.deepcopy(ledger)
        tampered["host_witness"]["summary"]["base_rows"]["counts"]["From=NewGame?"] = 17
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tampered.json"
            path.write_text(json.dumps(tampered), encoding="utf-8")
            ok, problems = ledger_mod.offline_verify(path)
            self.assertFalse(ok)
            self.assertTrue(any("base counts" in p for p in problems), problems)
        tampered2 = copy.deepcopy(ledger)
        tampered2["problems"] = ["injected failure"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tampered2.json"
            path.write_text(json.dumps(tampered2), encoding="utf-8")
            ok, problems = ledger_mod.offline_verify(path)
            self.assertFalse(ok)

    def test_committed_witness_matches_independent_model(self) -> None:
        ledger = load_committed_ledger()
        witness = json.loads(WITNESS_PATH.read_text(encoding="utf-8"))
        rows = model_rows_from_ledger(ledger)
        rule = model_rule_from_ledger(ledger)
        checks = ledger_mod.CheckCollector()
        summary = ledger_mod.verify_host_witness(witness, rows, rule, checks)
        failures = checks.failures()
        self.assertEqual(failures, [])
        self.assertEqual(summary["base_rows"]["matched"], 64)
        self.assertEqual(summary["raw_edge_rows"]["matched"], 95)
        self.assertEqual(summary["challenge_checks"]["matched"], 40)
        self.assertEqual(summary["precedence_witnesses"]["matched"], 17)
        self.assertEqual(summary["reset_cases"]["matched"], 18)
        self.assertEqual(summary["battle_xp_cases"]["matched"], 16)
        self.assertTrue(summary["ctor_defaults"]["ok"])
        self.assertEqual(summary["level_rows"]["matched"], 20)

    def test_committed_ledger_matches_commit_contract(self) -> None:
        ledger = load_committed_ledger()
        self.assertEqual(ledger["schema"], ledger_mod.LEDGER_SCHEMA)
        self.assertEqual(ledger["verdict"], "PASS")
        self.assertEqual(ledger["problems"], [])
        self.assertEqual(ledger["checks"]["failed"], 0)
        self.assertEqual(ledger["checks"]["passed"], ledger["checks"]["total"])
        self.assertEqual(ledger["exe"]["sha256"], ledger_mod.PINNED_EXE_SHA256)
        self.assertEqual(ledger["exe"]["size"], ledger_mod.PINNED_EXE_SIZE)
        self.assertEqual(ledger["datatable"]["sha256"], ledger_mod.PINNED_DT_SHA256)
        self.assertEqual(ledger["host_witness"]["sha256"], ledger_mod.sha256_file(WITNESS_PATH))
        self.assertEqual(ledger["original_disasm"]["anchor_checks"]["passed"], 83)
        self.assertEqual(ledger["original_disasm"]["anchor_checks"]["total"], 83)
        for key in ("B_RETRY_OPTION_BYTES", "B_RUNTIME_CAPTURE", "B_SHOW_GROWTH_LEFT", "PS4_CONSOLE"):
            self.assertIn(key, ledger["residuals_blocked"])

    def test_original_exe_disasm_when_cache_available(self) -> None:
        if not ledger_mod.DEFAULT_EXE.exists():
            self.skipTest(f"original exe absent: {ledger_mod.DEFAULT_EXE}")
        try:
            import capstone  # noqa: F401
            import pefile  # noqa: F401
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"capstone/pefile unavailable: {exc}")
        checks = ledger_mod.CheckCollector()
        exe_info, disasm = ledger_mod.collect_exe_checks(ledger_mod.DEFAULT_EXE, checks)
        self.assertEqual(checks.failures(), [])
        self.assertTrue(exe_info["size_ok"] and exe_info["sha256_ok"] and exe_info["image_base_ok"])
        self.assertEqual(disasm["anchor_checks"]["passed"], disasm["anchor_checks"]["total"])
        self.assertEqual(disasm["f6"]["strings"]["continue"]["text"], "From=Continue?")
        self.assertEqual(disasm["f6"]["strings"]["newgame"]["text"], "From=NewGame?")
        self.assertEqual(disasm["f6"]["shipping_demo_flag_bytes"], "32c0c3")
        self.assertEqual(disasm["lp"]["apply_level_row_calls_in_reset_core"], ["0x144e111ff"])
        self.assertEqual(disasm["lp"]["reset_path_direct_lp_writes"], [])


if __name__ == "__main__":
    unittest.main()
