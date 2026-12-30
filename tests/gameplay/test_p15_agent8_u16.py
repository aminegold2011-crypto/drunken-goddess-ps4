#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 / agent-8 helper tests: U16 residual slice.

U16 = "Search modes 4/5, SelfDestruct 0003, disabled rules 0005/0016".

Covers the U16 recovery implemented in
``tools/gameplay/p15_agent8_u16_probe.py``:

* ``BCS_SearchModeSubsystem::Start`` (``0x144e200f0``) branch flow and
  ``BCS_ChobiCommand_StartSearchMode`` (``0x144d74b00``) Win/EventScene
  forwarding (modes 4/5 are instance names, no enum).
* Search-count refresh ``0x144e20da0``:
  ``max(1, min_s32(rule[+0x204], trunc_i32(status[+0x124]/rule[+0x208])+1))``
  written to both ``+0x74`` and ``+0x78`` with signed idiv faults.
* ``BCS_ChobiCondition_TrickOveruse`` SelfDestruct predicate
  (``0x144df2830`` / ``0x144df0120`` / caller ``0x144d92ae0``): configured
  ``SelfDestructTrick`` (rule+0x260 != 0) AND ``AlcoholMax(+0x12c) <= 0``.
* ``SelectRandomFamSkillItem`` (``0x144df6270``) ``bIsEnabled`` gate at
  ``byte[item+0x30]`` and cooked flags for disabled ``DA_FamSkillItem_0005``
  and ``_0016``.
* Cooked data for ``DA_SkillItemV2_0003`` ("Cool Off") and the shipping rule
  (MaxSearchAvailableCount=4, SearchAvailableCountDenominator=5,
  SelfDestructUseCount=3).

Run from the repository root:

  python tests/gameplay/test_p15_agent8_u16.py -v
  python -m unittest tests.gameplay.test_p15_agent8_u16 -v
  python tools/gameplay/p15_agent8_u16_probe.py --self-test
  python tools/gameplay/p15_agent8_u16_probe.py --check-evidence
  python tools/gameplay/p15_agent8_u16_probe.py --check-data

Offline and deterministic by default.  The shipping-exe byte-anchor test runs
only when the original exe is present (``DG_ORIGINAL_EXE`` or the standard
cache path) and is otherwise skipped cleanly; the exe is never committed.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
PROBE_PATH = REPO_ROOT / "tools" / "gameplay" / "p15_agent8_u16_probe.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent8_u16_evidence.json"
DATA_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"
TEXT_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "text"


def _load_probe():
    spec = importlib.util.spec_from_file_location("p15_agent8_u16_probe", PROBE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Register before exec so dataclasses can resolve __module__ lookups.
    sys.modules["p15_agent8_u16_probe"] = module
    spec.loader.exec_module(module)
    return module


probe = _load_probe()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _asset(data, name: str):
    for asset in data.get("assets", []):
        if asset.get("name") == name:
            return asset
    raise AssertionError(f"asset {name} not found")


class EvidenceTests(unittest.TestCase):
    """Committed evidence is complete, internally consistent and replayable."""

    @classmethod
    def setUpClass(cls):
        cls.ev = _load_json(EVIDENCE_PATH)

    def test_schema_identity(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "p15_agent8_u16_evidence_v1")
        self.assertEqual(ev["task"], "p15")
        self.assertEqual(ev["helper"], "agent-8")
        self.assertEqual(ev["base_branch"], "agent-20/p15")
        self.assertEqual(ev["source_exe"]["sha256"], probe.EXE_SHA256)
        self.assertEqual(ev["source_exe"]["sha256"], "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertEqual(ev["source_exe"]["size"], probe.EXE_SIZE)
        self.assertEqual(ev["source_exe"]["size"], 151393064)
        self.assertEqual(ev["source_exe"]["image_base"], "0x140000000")

    def test_u16_status_and_gaps(self):
        u16 = self.ev["units"]["U16"]
        self.assertEqual(u16["old_status"], "blocked")
        self.assertEqual(u16["new_status"], "resolved_native_with_explicit_gaps")
        self.assertGreaterEqual(len(u16["unresolved"]), 4)
        self.assertGreaterEqual(len(u16["handoff_to_owner"]), 4)

    def test_u16_cites_exact_functions(self):
        u16 = self.ev["units"]["U16"]
        self.assertEqual(u16["search_modes_4_5"]["command_impl"], "0x144d74b00")
        self.assertEqual(u16["search_modes_4_5"]["start_impl"], "0x144e200f0")
        self.assertEqual(u16["search_count_formula"]["va"], "0x144e20da0")
        self.assertIn("trunc_i32", u16["search_count_formula"]["formula"])
        self.assertEqual(
            u16["self_destruct_0003"]["predicate_0x144df2830"]["va"],
            "0x144df2830",
        )
        self.assertEqual(u16["self_destruct_0003"]["condition_0x144df0120"]["va"], "0x144df0120")
        self.assertIn("0x144d92ae0", u16["self_destruct_0003"]["condition_0x144df0120"]["caller"])
        self.assertEqual(len(u16["self_destruct_0003"]["self_destruct_use_count_scan"]["callers"]), 24)
        self.assertIn("0x144df6494", u16["disabled_rules_0005_0016"]["gate_va"])

    def test_dead_flag_branches_documented(self):
        cond = self.ev["units"]["U16"]["self_destruct_0003"]["condition_0x144df0120"]
        self.assertIn("*r9==1", cond["dead_flag_branches"])
        self.assertIn("do not model", cond["dead_flag_branches"])

    def test_verification_checks_all_passed(self):
        v = self.ev["verification"]
        self.assertEqual(v["exe_checks_failed"], 0)
        self.assertEqual(v["exe_checks_total"], len(v["checks"]))
        self.assertGreaterEqual(v["exe_checks_total"], 42)
        self.assertEqual(v["groups"]["anchor"], len(probe.ANCHORS))
        self.assertEqual(v["groups"]["property_record"], 4 * len(probe.RECORD_CHECKS))

    def test_evidence_offline_checker_passes(self):
        self.assertEqual(probe.check_evidence_file(EVIDENCE_PATH), 0)

    def test_stored_vectors_match_live_model(self):
        offline = probe.run_model_vectors()
        self.assertEqual(offline["failed"], 0)
        self.assertEqual(self.ev["model"]["vectors_total"], offline["total"])
        self.assertEqual(len(self.ev["model"]["vectors"]), offline["total"])
        for stored, live in zip(self.ev["model"]["vectors"], offline["vectors"]):
            self.assertEqual(stored["id"], live["id"])
            self.assertEqual(stored["ok"], True)
            self.assertEqual(stored["expected"], stored["actual"])

    def test_cooked_declared_block_matches_runtime_summary(self):
        self.assertEqual(self.ev["cooked_data"]["declared"], probe.COOKED_SUMMARY)


class AnchorTests(unittest.TestCase):
    """Embedded anchor table shape and optional live-exe verification."""

    def test_anchor_table_shape(self):
        self.assertEqual(len(probe.ANCHORS), 15)
        names = {a["name"] for a in probe.ANCHORS}
        for expected in (
            "search_start_0x144e200f0",
            "search_count_updater_0x144e20da0",
            "get_main_game_rule_0x144e03a70",
            "trick_overuse_self_destruct_0x144df2830",
            "trick_overuse_condition_0x144df0120",
            "trick_overuse_condition_caller_0x144d92ae0",
            "select_random_fam_skill_0x144df6270",
            "chobi_start_search_mode_0x144d74b00",
            "guard_constant_false_0x144480680",
            "fname_on_update_alcohol_0x14793ce00",
            "fname_search_count_0x14793cec8",
            "fname_toilet_search_0x14793cee8",
        ):
            self.assertIn(expected, names)

    def test_anchor_sizes_and_hex_wellformed(self):
        sizes = {a["name"]: a["size"] for a in probe.ANCHORS}
        self.assertEqual(sizes["search_start_0x144e200f0"], 0x3D7)
        self.assertEqual(sizes["search_count_updater_0x144e20da0"], 0x11D)
        self.assertEqual(sizes["get_main_game_rule_0x144e03a70"], 0x8D)
        self.assertEqual(sizes["trick_overuse_self_destruct_0x144df2830"], 0x125)
        self.assertEqual(sizes["trick_overuse_condition_0x144df0120"], 0xB4)
        self.assertEqual(sizes["select_random_fam_skill_0x144df6270"], 0x5D7)
        self.assertEqual(sizes["guard_constant_false_0x144480680"], 3)
        for a in probe.ANCHORS:
            self.assertEqual(len(a["hex"]), a["size"] * 2, a["name"])
            int(a["hex"], 16)  # must parse as hex

    def test_guard_stub_is_constant_false(self):
        guard = next(a for a in probe.ANCHORS if a["name"] == "guard_constant_false_0x144480680")
        self.assertEqual(guard["hex"], "32c0c3")  # xor al, al ; ret

    def test_fname_strings_decode(self):
        by_name = {a["name"]: bytes.fromhex(a["hex"]) for a in probe.ANCHORS}
        self.assertEqual(by_name["fname_on_update_alcohol_0x14793ce00"].split(b"\x00")[0], b"OnUpdateAlcohol")
        self.assertEqual(
            by_name["fname_search_count_0x14793cec8"].decode("utf-16-le").rstrip("\x00"),
            "SEARCH_COUNT",
        )
        self.assertEqual(
            by_name["fname_toilet_search_0x14793cee8"].decode("utf-16-le").rstrip("\x00"),
            "TOILET_SEARCH",
        )

    def test_property_records_packed_offsets(self):
        expected = {
            "MaxSearchAvailableCount": 0x204,
            "SearchAvailableCountDenominator": 0x208,
            "SelfDestructTrick": 0x258,
            "SelfDestructUseCount": 0x280,
            "FamRoomRetreatTrick": 0x288,
            "FamRoomRetreatMinGameLevel": 0x2B0,
        }
        self.assertEqual(len(probe.RECORD_CHECKS), 6)
        for rec in probe.RECORD_CHECKS:
            self.assertEqual(rec["expected_offset"], expected[rec["name"]])
            self.assertEqual(len(rec["hex"]), 0x48 * 2)
            raw = bytes.fromhex(rec["hex"])
            packed = int.from_bytes(raw[0x30:0x38], "little")
            self.assertEqual(packed >> 16, expected[rec["name"]])
            self.assertEqual(packed & 0xFFFF, 1)

    def test_live_exe_anchor_verification(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(probe.DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present on this machine")
        verify = probe.verify_exe(exe)
        self.assertEqual(verify["sha256"], probe.EXE_SHA256)
        self.assertEqual(verify["checks_failed"], 0, [c for c in verify["checks"] if not c["ok"]])
        self.assertEqual(verify["checks_total"], 42)


class SearchCountModelTests(unittest.TestCase):
    """0x144e20da0 formula semantics (x86 int32 idiv/cmov/inc)."""

    def test_cooked_points(self):
        cases = {0: 1, 4: 1, 5: 2, 9: 2, 10: 3, 14: 3, 15: 4, 19: 4, 20: 4, 100: 4}
        for alc, expected in cases.items():
            r = probe.search_count_update(alcohol_current=alc, max_available=4, denominator=5)
            self.assertTrue(r["updated"], alc)
            self.assertEqual(r["max_count"], expected, alc)
            self.assertEqual(r["current_count"], expected, alc)

    def test_trunc_toward_zero_negative(self):
        self.assertEqual(
            probe.search_count_update(alcohol_current=-1, max_available=4, denominator=5)["max_count"],
            1,
        )
        self.assertEqual(
            probe.search_count_update(alcohol_current=-14, max_available=4, denominator=5)["max_count"],
            1,
        )

    def test_negative_denominator(self):
        # trunc(14 / -5) == -2 -> +1 == -1 -> min(-1, max) == -1 -> max(1, -1) == 1
        r = probe.search_count_update(alcohol_current=14, max_available=4, denominator=-5)
        self.assertEqual(r["max_count"], 1)
        # trunc(-14 / -5) == 2 -> +1 == 3 -> min(3, 4) == 3
        r = probe.search_count_update(alcohol_current=-14, max_available=4, denominator=-5)
        self.assertEqual(r["max_count"], 3)

    def test_divide_by_zero_faults_without_write(self):
        r = probe.search_count_update(
            alcohol_current=14, max_available=4, denominator=0, old_max=7, old_current=7
        )
        self.assertEqual(r["fault"], "DE")
        self.assertFalse(r["updated"])
        self.assertEqual(r["max_count"], 7)
        self.assertEqual(r["current_count"], 7)
        self.assertIsNone(r["notify_max"])

    def test_idiv_overflow_faults(self):
        r = probe.search_count_update(
            alcohol_current=probe.INT32_MIN, max_available=4, denominator=-1
        )
        self.assertEqual(r["fault"], "DE")
        self.assertFalse(r["updated"])

    def test_inc_int32_wrap_to_min(self):
        r = probe.search_count_update(
            alcohol_current=probe.INT32_MAX, max_available=4, denominator=1
        )
        self.assertTrue(r["updated"])
        self.assertEqual(r["max_count"], 1)
        self.assertEqual(r["current_count"], 1)

    def test_max_available_clamps_and_floor(self):
        self.assertEqual(
            probe.search_count_update(alcohol_current=100, max_available=0, denominator=5)["max_count"],
            1,
        )
        self.assertEqual(
            probe.search_count_update(alcohol_current=100, max_available=-9, denominator=5)["max_count"],
            1,
        )
        self.assertEqual(
            probe.search_count_update(alcohol_current=100, max_available=2, denominator=5)["max_count"],
            2,
        )

    def test_guards_early_return(self):
        for kw in (
            {"flag_1f2": True},
            {"flag_213": True},
            {"weak_world_valid": False},
            {"status_present": False},
            {"rule_present": False},
        ):
            r = probe.search_count_update(
                alcohol_current=14, max_available=4, denominator=0, old_max=5, old_current=6, **kw
            )
            self.assertFalse(r["updated"], kw)
            self.assertIsNone(r["fault"], kw)
            self.assertEqual((r["max_count"], r["current_count"]), (5, 6), kw)
            self.assertIsNone(r["notify_max"], kw)
            self.assertIsNone(r["notify_current"], kw)

    def test_notify_only_on_change(self):
        r = probe.search_count_update(
            alcohol_current=14, max_available=4, denominator=5, old_max=3, old_current=3
        )
        self.assertIsNone(r["notify_max"])
        self.assertIsNone(r["notify_current"])
        r = probe.search_count_update(
            alcohol_current=14, max_available=4, denominator=5, old_max=2, old_current=3
        )
        self.assertEqual(r["notify_max"], [2, 3])
        self.assertIsNone(r["notify_current"])

    def test_cooked_sweep_matches_closed_form(self):
        for alc in range(0, 25):
            r = probe.search_count_update(alcohol_current=alc, max_available=4, denominator=5)
            self.assertEqual(r["max_count"], max(1, min(4, alc // 5 + 1)), alc)


class TrickOveruseModelTests(unittest.TestCase):
    """0x144df2830 / 0x144df0120 predicate."""

    def test_pending_threshold(self):
        for mx, expected in ((0, True), (-1, True), (-100, True), (probe.INT32_MIN, True), (1, False), (14, False)):
            self.assertIs(
                probe.trick_overuse_self_destruct_pending(alcohol_max=mx), expected, mx
            )

    def test_pending_requires_configured_trick_and_resources(self):
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, self_destruct_trick_configured=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, rule_present=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, holder_present=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, status_present=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, subsystem_found=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, map_entry_found=False))
        self.assertFalse(probe.trick_overuse_self_destruct_pending(alcohol_max=0, guard_stub_returns=True))

    def test_condition_evaluate_matches_pending(self):
        for mx in (-50, -1, 0, 1, 14, 99):
            for configured in (True, False):
                for attached in (True, False):
                    p = probe.trick_overuse_self_destruct_pending(
                        alcohol_max=mx, self_destruct_trick_configured=configured
                    )
                    c = probe.trick_overuse_condition_evaluate(
                        alcohol_max=mx,
                        self_destruct_trick_configured=configured,
                        condition_attached=attached,
                    )
                    self.assertEqual(c["result"], p and attached, (mx, configured, attached))
                    self.assertEqual(c["out_flag"], 0)
                    self.assertEqual(c["out_aux"], 0)

    def test_condition_writes_alcohol_max(self):
        c = probe.trick_overuse_condition_evaluate(alcohol_max=14)
        self.assertEqual(c["out_max"], 14)
        self.assertFalse(c["result"])
        c = probe.trick_overuse_condition_evaluate(alcohol_max=0)
        self.assertEqual(c["out_max"], 0)
        self.assertTrue(c["result"])
        c = probe.trick_overuse_condition_evaluate(alcohol_max=14, holder_present=False)
        self.assertEqual(c["out_max"], 0)
        self.assertFalse(c["result"])

    def test_condition_missing_holder_zeroes_out_max(self):
        c = probe.trick_overuse_condition_evaluate(alcohol_max=-5, status_present=False)
        self.assertEqual(c["out_max"], 0)
        self.assertFalse(c["result"])


class FamEligibilityModelTests(unittest.TestCase):
    """0x144df6270 bIsEnabled gate and U02 percent gate subset."""

    def test_disabled_items_never_eligible(self):
        for bypass in (False, True):
            self.assertFalse(
                probe.fam_item_random_eligible(
                    enabled=False,
                    weight=1.0,
                    unlocked_ok=True,
                    required_fam_alcohol_percent=0,
                    fam_cur=100,
                    fam_max=100,
                    bypass_percent=bypass,
                )
            )

    def test_weight_must_be_positive(self):
        for w in (0.0, -1.0, -0.001):
            self.assertFalse(
                probe.fam_item_random_eligible(
                    weight=w, enabled=True, bypass_percent=True
                )
            )
        self.assertTrue(probe.fam_item_random_eligible(weight=0.001, enabled=True, bypass_percent=True))

    def test_item_missing_and_unlock_gate(self):
        self.assertFalse(probe.fam_item_random_eligible(item_present=False, enabled=True, bypass_percent=True))
        self.assertFalse(probe.fam_item_random_eligible(enabled=True, unlocked_ok=False, bypass_percent=True))

    def test_percent_gate(self):
        self.assertTrue(
            probe.fam_item_random_eligible(
                enabled=True, required_fam_alcohol_percent=50, fam_cur=60, fam_max=120
            )
        )
        self.assertFalse(
            probe.fam_item_random_eligible(
                enabled=True, required_fam_alcohol_percent=50, fam_cur=59, fam_max=120
            )
        )
        self.assertFalse(
            probe.fam_item_random_eligible(
                enabled=True, required_fam_alcohol_percent=50, fam_cur=0, fam_max=0
            )
        )
        self.assertTrue(
            probe.fam_item_random_eligible(
                enabled=True, required_fam_alcohol_percent=0, fam_cur=0, fam_max=0
            )
        )
        self.assertTrue(
            probe.fam_item_random_eligible(
                enabled=True, required_fam_alcohol_percent=50, fam_cur=0, fam_max=120, bypass_percent=True
            )
        )

    def test_percent_gate_uses_int64_product(self):
        # cur*100 = 3e9 overflows int32 (would wrap negative) but the recovered
        # comparison is int64 (s64(cur)*100 >= s64(pct)*max), so it passes.
        self.assertTrue(
            probe.fam_item_random_eligible(
                enabled=True,
                required_fam_alcohol_percent=50,
                fam_cur=30_000_000,
                fam_max=10,
            )
        )
        # 32-bit-visible boundary that still fails in int64.
        self.assertFalse(
            probe.fam_item_random_eligible(
                enabled=True,
                required_fam_alcohol_percent=probe.INT32_MAX,
                fam_cur=probe.INT32_MAX,
                fam_max=probe.INT32_MAX,
            )
        )


class StartSearchModeModelTests(unittest.TestCase):
    """0x144e200f0 Start flow with helper fixture status."""

    def _run(self, win, event_scene, mutate=None):
        entries = [
            {"name": "self", "get_is_this": True, "extra_nonzero": True, "weak_valid": True},
            {"name": "zero_extra", "get_is_this": False, "extra_nonzero": False, "weak_valid": True},
            {"name": "dead_weak", "get_is_this": False, "extra_nonzero": True, "weak_valid": False},
            {"name": "other_alive", "get_is_this": False, "extra_nonzero": True, "weak_valid": True},
        ]
        status = probe.SearchStatusModel(
            alcohol_current=14, alcohol_prev=14, alcohol_max=20, entries=entries
        )
        st = probe.StartSearchState(status=status)
        if mutate:
            mutate(st)
        return probe.start_search_mode(st, win, event_scene), st

    def test_win_default_full_flow(self):
        res, _ = self._run(True, False)
        self.assertTrue(res["win_flag"])
        self.assertEqual(res["max_search"], 3)
        self.assertEqual(res["current_search"], 3)
        self.assertEqual(res["entries"], ["other_alive"])
        self.assertEqual(len(res["removed"]), 3)
        self.assertEqual(res["count_update"]["notify_max"], [0, 3])
        self.assertIn("notify:SEARCH_COUNT", res["events"])
        self.assertNotIn("notify:TOILET_SEARCH", res["events"])
        self.assertIn("broadcast:OnUpdateAlcohol", res["events"])
        self.assertEqual(res["events"][-1], "tail:vtable+0x2f0")

    def test_lose_resets_alcohol_before_counts(self):
        res, st = self._run(False, False)
        self.assertEqual(st.status.alcohol_current, 0)
        self.assertEqual(st.status.alcohol_prev, 0)
        self.assertEqual(st.status.alcohol_ratio, 0.0)
        self.assertEqual(st.status.alcohol_state, 0)
        self.assertEqual(res["max_search"], 1)
        self.assertEqual(res["current_search"], 1)
        ev = res["events"]
        self.assertIn("notify:TOILET_SEARCH", ev)
        self.assertLess(ev.index("set_current_alcohol(0,keepPrev=False)"), ev.index("refresh_search_counts"))

    def test_event_scene_early_tail(self):
        res, st = self._run(True, True)
        self.assertEqual(res["events"], ["early:+0xc8=1", "early:+0x78=1", "tail:vtable+0x2f0"])
        self.assertTrue(res["event_scene_flag"])
        self.assertEqual(res["current_search"], 1)
        self.assertEqual(res["max_search"], 0)
        self.assertIsNone(res["count_update"])
        self.assertFalse(res["win_flag"])
        self.assertEqual(len(st.status.entries), 4)

    def test_1f1_fallthrough_skips_notify_and_reset_but_updates(self):
        def mut(st):
            st.flag_1f1 = True
            st.flag_1f0 = True
        res, st = self._run(False, False, mut)
        # early path clears nothing, then falls through to 0x144e2013a
        self.assertTrue(st.flag_1f0)
        self.assertEqual(st.status.alcohol_current, 14)
        self.assertEqual(res["events"], [
            "early:+0xc8=0",
            "at_2013a:+0x70=0",
            "skip_notifications",
            "store_weak_world(valid=1)",
            "refresh_search_counts",
            "filter_entries",
            "broadcast:OnUpdateAlcohol",
            "tail:vtable+0x2f0",
        ])
        self.assertEqual(res["max_search"], 3)
        self.assertEqual(res["entries"], ["other_alive"])

    def test_1f1_early_path_does_not_clear_flag_1f0(self):
        # entry jumps straight to early when +0x1f1 != 0, so +0x1f0 clear at
        # 0x144e20111 is skipped; with event_scene=0 it then writes +0x70.
        def mut(st):
            st.flag_1f1 = True
            st.flag_1f0 = True
        res, st = self._run(True, False, mut)
        self.assertTrue(st.flag_1f0)
        self.assertEqual(res["events"][0], "early:+0xc8=0")
        self.assertFalse(res["count_update"]["fault"])

    def test_a2a0_null_clears_1f0_and_falls_through(self):
        def mut(st):
            st.a2a0_object = False
            st.current_search = 10
            st.max_search = 10
        res, st = self._run(True, False, mut)
        self.assertFalse(st.flag_1f0)
        self.assertFalse(res["flag_41c"])
        self.assertIn("a2a0_null", res["events"])
        self.assertEqual(res["count_update"]["notify_max"], [10, 3])
        self.assertEqual(res["count_update"]["notify_current"], [10, 3])

    def test_ctx_null_skips_update_and_filter(self):
        def mut(st):
            st.ctx_present = False
        res, _ = self._run(True, False, mut)
        self.assertIsNone(res["count_update"])
        self.assertEqual(res["max_search"], 0)
        self.assertEqual(len(res["entries"]), 4)
        self.assertIn("notify:SEARCH_COUNT", res["events"])
        self.assertEqual(res["events"][-1], "tail:vtable+0x2f0")

    def test_world_null_skips_reset_counts_filter(self):
        def mut(st):
            st.world_present = False
        res, st = self._run(False, False, mut)
        self.assertEqual(st.status.alcohol_current, 14)
        self.assertEqual(res["max_search"], 0)
        self.assertEqual(res["current_search"], 0)
        self.assertIn("skip_filter_broadcast", res["events"])
        self.assertEqual(len(res["entries"]), 4)

    def test_status_null_skips_status_paths(self):
        def mut(st):
            st.status = None
        res, _ = self._run(False, False, mut)
        self.assertIsNone(res["alcohol_current"])
        self.assertEqual(res["entries"], [])
        self.assertIn("skip_filter_broadcast", res["events"])
        self.assertEqual(res["max_search"], 0)

    def test_status_present_without_holder_skips_reset(self):
        def mut(st):
            st.status = None
        res, _ = self._run(True, False, mut)
        self.assertNotIn("set_current_alcohol(0,keepPrev=False)", res["events"])

    def test_notify_target_null_skips_notifications(self):
        def mut(st):
            st.notify_target_present = False
        res, _ = self._run(False, False, mut)
        self.assertIn("notify_target_null", res["events"])
        self.assertNotIn("notify:SEARCH_COUNT", res["events"])
        self.assertNotIn("notify:TOILET_SEARCH", res["events"])

    def test_count_flag_1f2_skips_refresh_but_filters(self):
        def mut(st):
            st.counts_flag_1f2 = True
            st.current_search = 9
            st.max_search = 9
        res, _ = self._run(True, False, mut)
        self.assertFalse(res["count_update"]["updated"])
        self.assertEqual((res["max_search"], res["current_search"]), (9, 9))
        self.assertEqual(res["entries"], ["other_alive"])

    def test_same_old_counts_no_notify(self):
        def mut(st):
            st.status.alcohol_current = 3
            st.status.alcohol_prev = 3
            st.current_search = 1
            st.max_search = 1
        res, _ = self._run(True, False, mut)
        self.assertIsNone(res["count_update"]["notify_max"])
        self.assertIsNone(res["count_update"]["notify_current"])

    def test_denominator_zero_fault_propagates_from_start(self):
        def mut(st):
            st.denominator = 0
        res, _ = self._run(True, False, mut)
        self.assertEqual(res["count_update"]["fault"], "DE")
        self.assertFalse(res["count_update"]["updated"])
        self.assertEqual(probe.INT32_MIN, -2147483648)


class CookedDataTests(unittest.TestCase):
    """Shipping cooked data claims (repo extracted derived metadata)."""

    @classmethod
    def setUpClass(cls):
        cls.rule = _asset(_load_json(DATA_DIR / "main_game_rule.json"), "DA_MainGameRule")
        cls.fam = {a["name"]: a for a in _load_json(DATA_DIR / "fam_skills.json")["assets"]}
        cls.skills = {a["name"]: a for a in _load_json(DATA_DIR / "skill_items.json")["assets"]}
        cls.fam_text = {
            e["key"]: e["texts"].get("en")
            for e in _load_json(TEXT_DIR / "DA_LocalizeTextData_FamRule.json")["entries"]
        }
        cls.trick_text = {
            e["key"]: e["texts"].get("en")
            for e in _load_json(TEXT_DIR / "DA_LocalizeTextData_Trick.json")["entries"]
        }

    def test_verify_cooked_data_passes(self):
        data = probe.verify_cooked_data(REPO_ROOT)
        self.assertEqual(data["failed"], 0, [c for c in data["checks"] if not c["ok"]])
        self.assertEqual(data["total"], 45)

    def test_rule_fields(self):
        p = self.rule["properties"]
        self.assertEqual(p["MaxSearchAvailableCount"], 4)
        self.assertEqual(p["SearchAvailableCountDenominator"], 5)
        self.assertEqual(p["SelfDestructUseCount"], 3)
        # Both FamRoomRetreat fields are null/unset in the cooked rule (omitted
        # from properties); probe --check-data verifies .get(...) is None.
        self.assertIsNone(p.get("FamRoomRetreatTrick"))
        self.assertIsNone(p.get("FamRoomRetreatMinGameLevel"))
        self.assertEqual(
            p["SelfDestructTrick"]["asset"],
            "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003",
        )

    def test_fam_skill_list_has_18_ids_without_0010(self):
        refs = self.rule["properties"]["FamSkillItemDataAssets"]
        ids = [int(r["asset"].rsplit("_", 1)[-1]) for r in refs]
        self.assertEqual(ids, list(range(1, 10)) + list(range(11, 20)))
        self.assertNotIn(10, ids)
        self.assertIn(5, ids)
        self.assertIn(16, ids)

    def test_disabled_flags(self):
        disabled = sorted(
            a["properties"]["SkillItemID"]
            for a in self.fam.values()
            if a["properties"].get("bIsEnabled") is False
        )
        self.assertEqual(disabled, [5, 10, 16])
        self.assertIs(self.fam["DA_FamSkillItem_0005"]["properties"]["bIsEnabled"], False)
        self.assertIs(self.fam["DA_FamSkillItem_0016"]["properties"]["bIsEnabled"], False)
        self.assertNotIn("bIsEnabled", self.fam["DA_FamSkillItem_0001"]["properties"])

    def test_fam_0005_details(self):
        a = self.fam["DA_FamSkillItem_0005"]
        self.assertEqual(a["properties"]["RequiredUnlockedSpecialDrinkCount"], 1)
        self.assertEqual(a["properties"]["ItemName"]["key"], "SYS_01RUL_05_00")
        eff = a["objects"]["1"]
        self.assertEqual(eff["className"], "BCS_SkillEffect_ActivateDirectorAbility_Fam")
        ability = eff["properties"]["FamAbilityClass"]
        self.assertEqual(ability["name"], "GA_FamSkillEffect_InfernoSeven_C")
        self.assertTrue(ability["asset"].endswith("/FamSkilllAbility/GA_FamSkillEffect_InfernoSeven"))
        self.assertEqual(self.fam_text["SYS_01RUL_05_00"], "Inferno Seven")
        self.assertEqual(
            self.fam_text["SYS_01RUL_05_01"],
            "House Special drinks are twice as likely to show up.",
        )

    def test_fam_0016_details(self):
        a = self.fam["DA_FamSkillItem_0016"]
        self.assertEqual(a["properties"]["CutInCategory"], "EBCS_FamTrickCategory::Card")
        eff = a["objects"]["1"]
        ability = eff["properties"]["FamAbilityClass"]
        self.assertEqual(ability["name"], "BCS_FamSkillAbility_BlindShuffleTricks")
        self.assertEqual(ability["nativeModule"], "/Script/Bacchus")
        self.assertEqual(self.fam_text["SYS_01RUL_16_00"], "Blind Shuffle")
        self.assertEqual(
            self.fam_text["SYS_01RUL_16_01"],
            "Your usable Drunken Deception cards are turned face down and shuffled.",
        )

    def test_skill_item_0003_cool_off(self):
        a = self.skills["DA_SkillItemV2_0003"]
        p = a["properties"]
        self.assertEqual(a["className"], "BCS_SkillItemDataAsset")
        self.assertEqual(p["SkillItemID"], 3)
        self.assertEqual(p["ItemName"], {"table": "DA_LocalizeTextData_Trick", "key": "SYS_00TRK_03_00"})
        self.assertEqual(p["RandomDrawRate"], 10)
        self.assertEqual(p["HandCountDrawDecay"], 0.7)
        self.assertEqual(p["RequiredAlcohol"], 2)
        self.assertEqual(p["RankRequiredAlcohol"], [2, 14, 26, 38])
        self.assertEqual(self.trick_text["SYS_00TRK_03_00"], "Cool Off")
        val = p["SkillDataMap"][0]["Value"]
        self.assertEqual(val["SkillScript"]["asset"], "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown")
        self.assertEqual(
            val["ReactionScript"]["asset"],
            "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown_Reaction",
        )
        self.assertEqual(val["SkillVideo"]["asset"], "/Game/Bacchus/Movie/Player/T_PLAYER_ICEPICK_A")
        self.assertEqual(len(val["RankDataMap"]), 4)
        self.assertEqual(len(a["objects"]), 8)
        for obj in a["objects"].values():
            self.assertEqual(obj.get("properties"), {})

    def test_0003_is_distinct_from_fam_0003(self):
        fam3 = self.fam["DA_FamSkillItem_0003"]
        self.assertEqual(fam3["properties"]["ItemName"]["key"], "SYS_01RUL_03_00")
        self.assertNotEqual(fam3["properties"]["ItemName"], self.skills["DA_SkillItemV2_0003"]["properties"]["ItemName"])

    def test_trick_overuse_script_reference(self):
        raw = (REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json").read_text(encoding="utf-8")
        self.assertEqual(raw.count("BCS_ChobiCondition_TrickOveruse"), 3)
        self.assertIn("CS_Battle_Glass_Wait_Select", raw)
        self.assertIn("BCS_ChobiCondition_TrickOveruse_0", raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
