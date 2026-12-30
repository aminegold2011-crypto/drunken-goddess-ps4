"""Deterministic tests for p06 agent-23 U10/U15 native slice.

Run from repo root:
  python -m unittest discover -s tests/rev -p "test_p06_agent23_u10_u15.py" -v
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOLS_REV = REPO / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p06_agent23_model as M  # noqa: E402
import p06_agent23_probe as P  # noqa: E402

EVIDENCE = REPO / "analysis" / "rev" / "p06_agent23_u10_u15.json"
VECTORS = REPO / "analysis" / "rev" / "p06_agent23_u10_u15_vectors.json"
GAME_LEVELS = REPO / "analysis" / "gameplay" / "extracted" / "data" / "game_levels.json"


class TestU10ChallengeRules(unittest.TestCase):
    def test_lookup_defaults_and_misses(self):
        self.assertEqual(M.DEFAULT_SKIP_OPTIONS, ((5, 400), (10, 800)))
        p = M.default_progress(current_game_level=5)
        self.assertEqual(M.lookup_skip_cost(p, 5), 400)
        self.assertEqual(M.lookup_skip_cost(p, 10), 800)
        self.assertEqual(M.lookup_skip_cost(p, 7), -1)
        # Lookup uses [progress+0x19c] (current level), not fixed last level.
        p4 = M.default_progress(current_game_level=4)
        self.assertEqual(M.lookup_skip_cost(p4, 5), 400)
        self.assertEqual(M.lookup_skip_cost(M.PlayerProgress(data=None), 5), -1)
        self.assertEqual(M.lookup_skip_cost(M.default_progress(current_game_level=0), 5), -1)
        self.assertEqual(M.lookup_skip_cost(M.default_progress(current_game_level=6), 5), -1)

    def test_can_advance_gates_and_boundaries(self):
        make = lambda **kw: M.default_progress(current_game_level=kw.pop("level", 5), **kw)
        # Default cooked L5: RequiredLevelWinCount=99; (win_count+1)+count <= 99.
        self.assertTrue(M.can_advance(make(win_count=93, coins=400), 5))
        self.assertFalse(M.can_advance(make(win_count=94, coins=400), 5))
        self.assertTrue(M.can_advance(make(win_count=88, coins=800), 10))
        self.assertFalse(M.can_advance(make(win_count=89, coins=800), 10))
        self.assertFalse(M.can_advance(make(win_count=0, coins=399), 5))
        self.assertTrue(M.can_advance(make(win_count=0, coins=400), 5))
        self.assertFalse(M.can_advance(make(win_count=-1, coins=400), 5))
        self.assertFalse(M.can_advance(make(win_count=0, coins=400), 7))
        self.assertFalse(M.can_advance(make(win_count=0, coins=400), 0))
        self.assertFalse(M.can_advance(make(win_count=0, coins=400, level=4), 5))
        self.assertFalse(M.can_advance(make(win_count=0, coins=400), 5, demo=True))
        # bEnabled / RequiredLevelWinCount gates.
        levels = M.default_levels()
        levels[4].enabled = False
        p_disabled = M.PlayerProgress(data=M.GameRuleData(levels), current_game_level=5, coins=400)
        self.assertFalse(M.can_advance(p_disabled, 5))
        levels[4].enabled = True
        levels[4].required_level_win_count = 0
        p_req0 = M.PlayerProgress(data=M.GameRuleData(levels), current_game_level=5, coins=400)
        self.assertFalse(M.can_advance(p_req0, 5))
        # Single-level data rejected by [data+0x120] <= 1 gate.
        p_one = M.PlayerProgress(data=M.GameRuleData([M.LevelData(required_level_win_count=99)]), current_game_level=1, coins=400)
        self.assertFalse(M.can_advance(p_one, 5))

    def test_challenge_mode_predicate(self):
        self.assertTrue(M.challenge_mode(M.default_progress(current_game_level=5)))
        self.assertFalse(M.challenge_mode(M.default_progress(current_game_level=4)))
        self.assertFalse(M.challenge_mode(M.default_progress(current_game_level=5), demo=True))
        one = M.PlayerProgress(data=M.GameRuleData([M.LevelData()]), current_game_level=1)
        self.assertFalse(M.challenge_mode(one))

    def test_advance_challenge_rounds_mutation_and_failures(self):
        p = M.default_progress(current_game_level=5, coins=500, win_count=10, current_round=11, flag_1dc=7, flag_1e0=True)
        self.assertTrue(M.advance_challenge_rounds(p, 5, 400))
        self.assertEqual(p.coins, 100)
        self.assertEqual(p.win_count, 15)
        self.assertFalse(p.flag_1a0)  # CurrentRound 11 % 10 != 0
        self.assertTrue(p.flag_41a)
        self.assertEqual(p.flag_1dc, 0)
        self.assertFalse(p.flag_1e0)
        self.assertEqual(p.events, [["coins_changed", 500, 100], ["progress_flag_b0", True]])

        p10 = M.default_progress(current_game_level=5, coins=1000, win_count=20, current_round=10)
        self.assertTrue(M.advance_challenge_rounds(p10, 10, 800))
        self.assertEqual((p10.coins, p10.win_count), (200, 30))
        self.assertTrue(p10.flag_1a0)  # CurrentRound 10 % 10 == 0

        # Wrong cost argument vs lookup -> false, no mutation.
        p_bad = M.default_progress(current_game_level=5, coins=1000, win_count=20, current_round=10)
        self.assertFalse(M.advance_challenge_rounds(p_bad, 5, 800))
        self.assertEqual((p_bad.coins, p_bad.win_count, p_bad.events), (1000, 20, []))
        # Lookup miss is -1, cost<0 rejects even when caller passes -1.
        self.assertFalse(M.advance_challenge_rounds(p_bad, 7, -1))
        self.assertFalse(M.advance_challenge_rounds(M.default_progress(current_game_level=5, coins=399, win_count=20), 5, 400))
        self.assertFalse(M.advance_challenge_rounds(M.default_progress(current_game_level=4, coins=1000, win_count=0), 5, 400))

    def test_cmd_advance_always_false_but_calls_impl(self):
        p = M.default_progress(current_game_level=5, coins=500, win_count=10, current_round=11, flag_1dc=7, flag_1e0=True)
        self.assertFalse(M.cmd_advance_challenge_rounds(p, 5))
        self.assertEqual((p.coins, p.win_count, p.flag_1dc, p.flag_1e0), (100, 15, 0, False))
        self.assertTrue(p.flag_41a)

        p2 = M.default_progress(current_game_level=5, coins=500, win_count=10, current_round=11)
        self.assertFalse(M.cmd_advance_challenge_rounds(p2, 5, ctx_present=False))
        self.assertEqual((p2.coins, p2.win_count, p2.events), (500, 10, []))
        self.assertFalse(M.cmd_advance_challenge_rounds(None, 5))
        p_demo = M.default_progress(current_game_level=5, coins=500, win_count=10)
        self.assertFalse(M.cmd_advance_challenge_rounds(p_demo, 5, demo=True))
        self.assertEqual((p_demo.coins, p_demo.win_count), (500, 10))


class TestU15AdvanceRules(unittest.TestCase):
    def test_approval_command_sets_flag_and_always_false(self):
        soul = M.SoulSubsystem()
        self.assertFalse(M.cmd_approve_level_advance(soul, found=True))
        self.assertTrue(soul.approval_flag)
        soul2 = M.SoulSubsystem(approval_flag=False)
        self.assertFalse(M.cmd_approve_level_advance(soul2, found=False))
        self.assertFalse(soul2.approval_flag)
        self.assertFalse(M.cmd_approve_level_advance(None, found=True))

    def test_condition_threshold_approval_and_items(self):
        def player(level, **kw):
            return M.default_progress(current_game_level=level, **kw)

        # L4: bRequireScriptApproval false, RequiredLevelWinCount 3, no key items.
        self.assertFalse(M.check_advance_condition(M.SoulSubsystem(), player(4, win_count=2), 0))
        self.assertTrue(M.check_advance_condition(M.SoulSubsystem(), player(4, win_count=3), 0))
        self.assertTrue(M.check_advance_condition(M.SoulSubsystem(), player(4, win_count=2), 1))

        # L3: approval gate replaces numeric threshold (win_count 3 ignored when byte 0).
        soul = M.SoulSubsystem(owned_key_item_ids=[103], approval_flag=False)
        self.assertFalse(M.check_advance_condition(soul, player(3, win_count=3), 0))
        soul.approval_flag = True
        self.assertTrue(M.check_advance_condition(soul, player(3, win_count=0), 0))
        self.assertFalse(M.check_advance_condition(M.SoulSubsystem(approval_flag=True), player(3, win_count=0), 0))

        # L1: required Silver id 101; item resolution variants.
        self.assertTrue(M.check_advance_condition(M.SoulSubsystem(owned_key_item_ids=[101]), player(1), 0))
        self.assertFalse(M.check_advance_condition(M.SoulSubsystem(), player(1), 0))
        for status, owned, expected in [
            ("nullptr", [], True),       # entry+8==0 skipped
            ("demo", [101], False),      # DemoBuild true -> id 0 -> false
            ("unresolved", [101], False),
            ("wrongclass", [101], False),
            ("id0", [0], False),
        ]:
            levels = M.default_levels()
            levels[0].required_key_items = [M.ItemReq(101, status)]
            p = M.PlayerProgress(data=M.GameRuleData(levels), current_game_level=1)
            s = M.SoulSubsystem(owned_key_item_ids=owned)
            self.assertEqual(M.check_advance_condition(s, p, 0), expected, status)

        # bEnabled false and null player.
        levels = M.default_levels()
        levels[3].enabled = False
        p_disabled = M.PlayerProgress(data=M.GameRuleData(levels), current_game_level=4, win_count=99)
        self.assertFalse(M.check_advance_condition(M.SoulSubsystem(), p_disabled, 0))
        self.assertFalse(M.check_advance_condition(M.SoulSubsystem(), None, 0))

    def test_on_win_add_bit_uses_cleared_round_lt_current_round(self):
        def p(cleared, current):
            return M.default_progress(current_game_level=4, win_count=2, cleared_round=cleared, current_round=current)

        self.assertTrue(M.advance_condition_met_on_win(M.SoulSubsystem(), p(4, 5)))
        self.assertFalse(M.advance_condition_met_on_win(M.SoulSubsystem(), p(5, 5)))
        self.assertFalse(M.advance_condition_met_on_win(M.SoulSubsystem(), p(6, 5)))
        self.assertFalse(M.advance_condition_met_on_win(M.SoulSubsystem(), None))

    def test_try_advance_flow(self):
        # L1 -> L2 (Silver owned).
        soul = M.SoulSubsystem(owned_key_item_ids=[101])
        player = M.default_progress(current_game_level=1, win_count=7, current_round=4)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 1)
        self.assertEqual((player.current_game_level, player.win_count), (2, 0))
        self.assertTrue(player.flag_41a)
        self.assertEqual(player.events, [["level_changed", 1, 2], ["progress_flag_b0", True]])
        self.assertFalse(soul.approval_flag)

        # L2 -> L3 strips Silver and Gold (KeyItemsLostOnLevelStart of L3), keeps Goddess.
        soul = M.SoulSubsystem(owned_key_item_ids=[101, 102, 103])
        player = M.default_progress(current_game_level=2, win_count=5)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 1)
        self.assertEqual(player.current_game_level, 3)
        self.assertEqual(soul.owned_key_item_ids, [103])
        self.assertEqual(len(soul.events), 2)
        self.assertEqual(soul.events[0], ["key_items_changed", [101, 102, 103], [102, 103]])
        self.assertEqual(soul.events[1], ["key_items_changed", [102, 103], [103]])

        # L3 -> L4 approved skips win threshold; approval consumed.
        soul = M.SoulSubsystem(owned_key_item_ids=[103], approval_flag=True)
        player = M.default_progress(current_game_level=3, win_count=0)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 1)
        self.assertEqual(player.current_game_level, 4)
        self.assertFalse(soul.approval_flag)
        self.assertEqual(soul.owned_key_item_ids, [103])

        # L3 without approval fails even at win count 3 with Goddess.
        soul = M.SoulSubsystem(owned_key_item_ids=[103], approval_flag=False)
        player = M.default_progress(current_game_level=3, win_count=3)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 0)
        self.assertEqual(player.current_game_level, 3)

        # L4 -> L5 at RequiredLevelWinCount=3.
        soul = M.SoulSubsystem()
        player = M.default_progress(current_game_level=4, win_count=3)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 1)
        self.assertEqual(player.current_game_level, 5)

        # Final level cannot advance.
        soul = M.SoulSubsystem(approval_flag=True)
        player = M.default_progress(current_game_level=5, win_count=99)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 0)
        self.assertFalse(soul.approval_flag)

        # Lock byte +0x319 blocks and clears approval.
        soul = M.SoulSubsystem(owned_key_item_ids=[101], approval_flag=True, lock_flag_319=1)
        player = M.default_progress(current_game_level=1)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 0)
        self.assertFalse(soul.approval_flag)
        self.assertEqual(player.current_game_level, 1)

        # Missing key item fails and clears approval.
        soul = M.SoulSubsystem(approval_flag=True)
        player = M.default_progress(current_game_level=1)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 0)
        self.assertFalse(soul.approval_flag)

        # New level record unresolved -> returns 1 without stripping items.
        levels = M.default_levels()
        levels[2] = None
        data = M.GameRuleData(levels)
        soul = M.SoulSubsystem(owned_key_item_ids=[101, 102], approval_flag=True)
        player = M.PlayerProgress(data=data, current_game_level=2)
        self.assertEqual(M.try_advance_game_level_on_round_start(soul, player), 1)
        self.assertEqual(player.current_game_level, 3)
        self.assertFalse(soul.approval_flag)
        self.assertEqual(soul.owned_key_item_ids, [101, 102])
        self.assertEqual(soul.events, [])

    def test_set_game_level_and_win_count(self):
        p = M.default_progress(current_game_level=2, win_count=7, current_round=20, flag_1a0=True)
        self.assertTrue(M.set_game_level(p, 9))
        self.assertEqual((p.current_game_level, p.win_count), (5, 0))
        self.assertTrue(p.flag_41a)
        self.assertTrue(p.flag_1a0)  # set_game_level resets count without recomputing +0x1a0
        self.assertEqual(p.events, [["level_changed", 2, 5], ["progress_flag_b0", True]])

        p = M.default_progress(current_game_level=3, win_count=4)
        self.assertTrue(M.set_game_level(p, 0))
        self.assertEqual((p.current_game_level, p.win_count), (1, 0))
        self.assertEqual(p.events, [["level_changed", 3, 1], ["progress_flag_b0", True]])

        p = M.default_progress(current_game_level=3, win_count=4)
        self.assertFalse(M.set_game_level(p, 3))
        self.assertEqual((p.current_game_level, p.win_count, p.events), (3, 4, []))

        # SetLevelWinCount: clamp >=0; update +0x1a0 only on change; touch +0x41a.
        p = M.default_progress(current_game_level=5, win_count=5, current_round=20, flag_1a0=False)
        M.set_level_win_count(p, 12)
        self.assertEqual(p.win_count, 12)
        self.assertTrue(p.flag_1a0)
        self.assertTrue(p.flag_41a)
        self.assertEqual(p.events, [["progress_flag_b0", True]])

        p = M.default_progress(current_game_level=5, win_count=5, current_round=21, flag_1a0=True)
        M.set_level_win_count(p, 12)
        self.assertEqual(p.win_count, 12)
        self.assertFalse(p.flag_1a0)

        p = M.default_progress(current_game_level=5, win_count=0, current_round=20, flag_1a0=True)
        M.set_level_win_count(p, -3)  # clamps to 0 == current -> no-op
        self.assertEqual(p.win_count, 0)
        self.assertTrue(p.flag_1a0)
        self.assertFalse(p.flag_41a)
        self.assertEqual(p.events, [])


class TestEvidenceAndProbe(unittest.TestCase):
    def test_vector_file_covers_u10_and_u15_and_replays(self):
        payload = json.loads(VECTORS.read_text(encoding="utf-8"))
        vectors = payload["vectors"]
        self.assertGreaterEqual(len(vectors), 60)
        self.assertEqual(payload["vector_count"], len(vectors))
        ids = [v["id"] for v in vectors]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any(i.startswith("u10_") for i in ids))
        self.assertTrue(any(i.startswith("u15_") for i in ids))
        for vector in vectors:
            actual = M.run_vector(vector)
            self.assertEqual(actual, vector["expect"], vector["id"])

    def test_evidence_json_schema_and_confidence(self):
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(ev["schema"], "p06_agent23_u10_u15_evidence/v1")
        self.assertEqual(ev["source_of_truth"]["size_bytes"], 151393064)
        self.assertEqual(
            ev["source_of_truth"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(ev["demo_build_stub"]["bytes_hex"], "32c0c3cc")
        self.assertEqual(len(ev["functions"]), 29)
        for fn in ev["functions"]:
            self.assertEqual(fn["decoded"], "confirmed", fn["name"])
            self.assertEqual(len(fn["sha256"]), 64, fn["name"])
        self.assertGreaterEqual(len(ev["byte_checks"]), 27)
        self.assertEqual(len(ev["reflection_fields"]), 10)
        skip = ev["challenge_skip_options"]
        self.assertEqual(skip["confidence"], "confirmed")
        self.assertEqual(skip["property"]["metadata_qword"], "0x400001")
        self.assertEqual(skip["property"]["offset"], "0x40")
        self.assertEqual([(r["count"], r["cost"]) for r in skip["ctor_array_records"]], [(5, 400), (10, 800)])
        self.assertFalse(any(skip["cooked_asset_cross_check"]["challenge_skip_options_present_by_asset"].values()))

    def test_cooked_game_levels_match_advance_condition_table(self):
        payload = json.loads(GAME_LEVELS.read_text(encoding="utf-8"))
        assets = payload["assets"]
        self.assertEqual(len(assets), 5)
        by_name = {a["name"]: a["properties"] for a in assets}
        for props in by_name.values():
            self.assertNotIn("ChallengeSkipOptions", props)
        l1 = by_name["DA_GameLevel_01"]["AdvanceCondition"]
        self.assertTrue(l1["bEnabled"])
        self.assertNotIn("bRequireScriptApproval", l1)
        self.assertNotIn("RequiredLevelWinCount", l1)
        self.assertEqual(l1["RequiredKeyItems"], [{"asset": "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Silver"}])
        l3 = by_name["DA_GameLevel_03"]["AdvanceCondition"]
        self.assertTrue(l3["bRequireScriptApproval"])
        self.assertEqual(l3["RequiredLevelWinCount"], 3)
        self.assertEqual(l3["RequiredKeyItems"], [{"asset": "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_GoddessFragment"}])
        self.assertEqual(
            by_name["DA_GameLevel_03"]["KeyItemsLostOnLevelStart"],
            [
                {"asset": "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Silver"},
                {"asset": "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Gold"},
            ],
        )
        l4 = by_name["DA_GameLevel_04"]["AdvanceCondition"]
        self.assertNotIn("bRequireScriptApproval", l4)
        self.assertEqual(l4["RequiredLevelWinCount"], 3)
        self.assertNotIn("RequiredKeyItems", l4)
        l5 = by_name["DA_GameLevel_05"]["AdvanceCondition"]
        self.assertEqual(l5["RequiredLevelWinCount"], 99)

    @unittest.skipUnless(P.DEFAULT_EXE.is_file(), "original shipping exe not present in C:\\dgps4-cache\\original")
    def test_probe_verifies_raw_exe_bytes(self):
        raw = P.DEFAULT_EXE.read_bytes()
        pe = P.PEImage(raw)
        evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        checker = P.verify(pe, evidence, verbose=False)
        self.assertEqual(checker.failures, [])
        self.assertGreaterEqual(checker.passed, 260)
        proc = subprocess.run(
            [sys.executable, str(TOOLS_REV / "p06_agent23_probe.py"), "--check"],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS p06_agent23_probe", proc.stdout)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), P.EXPECTED_EXE_SHA256)


if __name__ == "__main__":
    unittest.main()
