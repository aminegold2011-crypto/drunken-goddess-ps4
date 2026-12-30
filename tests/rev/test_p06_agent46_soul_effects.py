#!/usr/bin/env python3
"""Independent tests for the p06 agent-46 BCS_SoulSubsystem effect slice.

The tests reimplement the recovered arithmetic/lifecycle rules from the
disassembly notes (not by importing the probe's model helpers), replay every
committed vector independently, cross-check the pinned cooked soul/drink/
skill-item data, and (when the original shipping exe is present) verify the
probe regenerates the committed JSON byte-for-byte.

Run:
    python -m unittest tests.rev.test_p06_agent46_soul_effects -v
or:
    python tests/rev/test_p06_agent46_soul_effects.py -v
"""

from __future__ import annotations

import copy
import hashlib
import json
import struct
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE = REPO_ROOT / "tools" / "rev" / "p06_agent46_soul_effects_probe.py"
REPORT_JSON = REPO_ROOT / "analysis" / "rev" / "p06_agent46_soul_effects.json"
SOULS_JSON = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "souls.json"
DRINKS_JSON = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "drinks.json"
SKILLS_JSON = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "skill_items.json"
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
COOKED_PINS = {
    SOULS_JSON: "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25",
    DRINKS_JSON: "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e",
    SKILLS_JSON: "c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215",
}


def r32(value: int) -> int:
    value &= 0xFFFFFFFF
    if value >= 0x80000000:
        value -= 0x100000000
    return value


def f32(value: float | int) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def f32_bits(value: float | int) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def blank_totals() -> dict:
    # DefaultTotals 0x144e365b0: zero 4 ints, 1.0f coin at +0x10, empty TMap +0x18.
    return {
        "alcohol_max_bonus": 0,
        "free_change_count_bonus": 0,
        "hand_limit_bonus": 0,
        "required_alcohol_offset": 0,
        "coin_gained_multiplier": f32(1.0),
        "special_drink_rates": {},
    }


def load_totals(raw: dict | None) -> dict:
    out = blank_totals()
    if raw:
        out["alcohol_max_bonus"] = r32(int(raw.get("alcohol_max_bonus", 0)))
        out["free_change_count_bonus"] = r32(int(raw.get("free_change_count_bonus", 0)))
        out["hand_limit_bonus"] = r32(int(raw.get("hand_limit_bonus", 0)))
        out["required_alcohol_offset"] = r32(int(raw.get("required_alcohol_offset", 0)))
        out["coin_gained_multiplier"] = f32(float(raw.get("coin_gained_multiplier", 1.0)))
        rates = raw.get("special_drink_rates") or {}
        out["special_drink_rates"] = {
            int(k): f32(float(v)) for k, v in rates.items() if int(k) != 0
        }
    return out


def dump_totals(totals: dict) -> dict:
    return {
        "alcohol_max_bonus": r32(int(totals["alcohol_max_bonus"])),
        "free_change_count_bonus": r32(int(totals["free_change_count_bonus"])),
        "hand_limit_bonus": r32(int(totals["hand_limit_bonus"])),
        "required_alcohol_offset": r32(int(totals["required_alcohol_offset"])),
        "coin_gained_multiplier": f32(float(totals["coin_gained_multiplier"])),
        "special_drink_rates": {
            str(k): f32(float(v)) for k, v in sorted(totals["special_drink_rates"].items())
        },
    }


def load_passive(raw: dict | None) -> tuple[int, int, int]:
    raw = raw or {}
    return (
        r32(int(raw.get("alcohol_max_bonus", 0))),
        r32(int(raw.get("free_change_count_bonus", 0))),
        r32(int(raw.get("hand_limit_bonus", 0))),
    )


def load_next_effect(raw: dict | None) -> dict:
    raw = raw or {}
    boosts = []
    for item in raw.get("special_drink_rate_boosts") or []:
        boosts.append(
            {
                "resolved": bool(item.get("resolved", True)),
                "drink_id": item.get("drink_id"),
                "rate": f32(float(item.get("rate_multiplier", 1.0))),
            }
        )
    return {
        "coin": f32(float(raw.get("coin_gained_multiplier", 1.0))),
        "free": r32(int(raw.get("free_change_count_bonus", 0))),
        "alcohol": r32(int(raw.get("alcohol_max_bonus", 0))),
        "offset": r32(int(raw.get("required_alcohol_offset", 0))),
        "draw_count": r32(int(raw.get("draw_skill_item_count", 0))),
        "candidates": copy.deepcopy(raw.get("draw_skill_item_candidates") or []),
        "boosts": boosts,
    }


def load_catalog(raw: dict | None) -> dict:
    out = {}
    for name, entry in (raw or {}).items():
        out[name] = {
            "passive": load_passive(entry.get("passive")),
            "next": load_next_effect(entry.get("next_round")),
            "supersedes": list(entry.get("supersedes") or []),
        }
    return out


def apply_round_effect(acc: dict, effect: dict) -> None:
    # 0x144e36190: dword adds +0/+0xc/+4, float multiply +0x10, boost map merge.
    acc["alcohol_max_bonus"] = r32(acc["alcohol_max_bonus"] + effect["alcohol"])
    acc["required_alcohol_offset"] = r32(acc["required_alcohol_offset"] + effect["offset"])
    acc["free_change_count_bonus"] = r32(acc["free_change_count_bonus"] + effect["free"])
    acc["coin_gained_multiplier"] = f32(acc["coin_gained_multiplier"] * effect["coin"])
    for boost in effect["boosts"]:
        if not boost["resolved"]:
            continue
        drink_id = boost["drink_id"]
        if drink_id is None or int(drink_id) == 0:
            continue
        key = int(drink_id)
        current = acc["special_drink_rates"].get(key, f32(1.0))
        acc["special_drink_rates"][key] = f32(current * boost["rate"])


def model_recalc_passive(payload: dict) -> dict:
    catalog = load_catalog(payload.get("catalog"))
    acquired = payload.get("acquired_soul_counts") or {}
    cached = load_totals(payload.get("cached_passive"))

    # Pass 1: build TSet<FName> of superseded IDs from count>0 acquired souls.
    superseded: set[str] = set()
    for name, count in acquired.items():
        if int(count) <= 0:
            continue
        soul = catalog.get(name)
        if soul is None:
            continue
        for target in soul["supersedes"]:
            if target != name:
                superseded.add(target)

    # Pass 2: accumulate passive three-int effect 'count' times per unsuppressed soul.
    computed = blank_totals()
    for name, count in acquired.items():
        if int(count) <= 0 or name in superseded:
            continue
        soul = catalog.get(name)
        if soul is None:
            continue
        alc, free, hand = soul["passive"]
        for _ in range(int(count)):
            computed["alcohol_max_bonus"] = r32(computed["alcohol_max_bonus"] + alc)
            computed["free_change_count_bonus"] = r32(computed["free_change_count_bonus"] + free)
            computed["hand_limit_bonus"] = r32(computed["hand_limit_bonus"] + hand)

    changed = dump_totals(computed) != dump_totals(cached)
    notify = int(payload.get("notify", 0))
    return {
        "totals": dump_totals(computed if changed else cached),
        "changed": changed,
        "broadcast": changed and notify != 0,
    }


def model_getters(payload: dict) -> dict:
    passive = load_totals(payload.get("cached_passive"))
    active = load_totals(payload.get("active_round"))
    return {
        "get_passive_alcohol_max_bonus": passive["alcohol_max_bonus"],
        "get_hand_limit_bonus": passive["hand_limit_bonus"],
        "get_round_alcohol_max_bonus": active["alcohol_max_bonus"],
        "get_round_coin_gained_multiplier": active["coin_gained_multiplier"],
        "is_round_effects_active": bool(payload.get("active_flag", False)),
        # 0x144e2da80: mov eax,[rcx+0x2b4]; add eax,[rcx+0x24c]; ret
        "get_free_change_count": r32(
            active["free_change_count_bonus"] + passive["free_change_count_bonus"]
        ),
        "get_passive_totals": dump_totals(passive),
        "get_round_totals": dump_totals(active),
    }


def model_apply_pending(payload: dict) -> dict:
    catalog = load_catalog(payload.get("catalog"))
    active = blank_totals()
    output: list[dict] = []
    for name in payload.get("pending_next_round_soul_ids") or []:
        soul = catalog.get(name)
        if soul is None:
            continue
        effect = soul["next"]
        apply_round_effect(active, effect)
        # cmp dword [rdi+0x10],0 / jle skip: only positive draw count emits.
        if effect["draw_count"] > 0:
            output.append(
                {
                    "draw_skill_item_count": effect["draw_count"],
                    "candidates": copy.deepcopy(effect["candidates"]),
                }
            )
    return {
        "round": dump_totals(active),
        "output": output,
        "pending": [],
        "active": True,
        "broadcast": True,
    }


def model_restore(payload: dict) -> dict:
    catalog = load_catalog(payload.get("catalog"))
    saved = payload.get("saved") or {}

    recent: list = []
    for item in saved.get("recent_acquired_soul_ids") or []:
        if item is None:
            continue
        recent.append(item)
        if len(recent) > 5:
            recent = recent[-5:]

    recalc = model_recalc_passive(
        {
            "acquired_soul_counts": saved.get("acquired_soul_counts") or {},
            "catalog": payload.get("catalog") or {},
            "cached_passive": payload.get("previous_cached_passive") or {},
            "notify": 0,
        }
    )
    return {
        "cached_passive": recalc["totals"],
        "recalc_changed": recalc["changed"],
        "recalc_broadcast": recalc["broadcast"],
        "round": dump_totals(blank_totals()),
        "active": False,
        "pending": list(saved.get("pending_next_round_soul_ids") or []),
        "recent": recent,
        "search_assignments_cleared": True,
        "broadcasts": ["OnKeyItemsChanged", "OnSoulModifiersChanged"],
    }


def replay_vector(vector: dict):
    kind = vector["kind"]
    p = vector["input"]
    if kind == "defaults":
        return dump_totals(blank_totals())
    if kind == "getters":
        return model_getters(p)
    if kind == "passive_accumulate":
        acc = load_totals(p.get("initial"))
        alc, free, hand = load_passive(p.get("effect"))
        for _ in range(int(p.get("repeat", 1))):
            acc["alcohol_max_bonus"] = r32(acc["alcohol_max_bonus"] + alc)
            acc["free_change_count_bonus"] = r32(acc["free_change_count_bonus"] + free)
            acc["hand_limit_bonus"] = r32(acc["hand_limit_bonus"] + hand)
        return dump_totals(acc)
    if kind == "passive_recalc":
        return model_recalc_passive(p)
    if kind == "round_accumulate":
        acc = load_totals(p.get("initial"))
        catalog = load_catalog(p.get("catalog"))
        for item in p.get("effects") or []:
            effect = catalog[item]["next"] if isinstance(item, str) else load_next_effect(item)
            apply_round_effect(acc, effect)
        return dump_totals(acc)
    if kind == "special_lookup":
        rates = load_totals({"special_drink_rates": p.get("special_drink_rates")})[
            "special_drink_rates"
        ]
        return {
            str(key): f32(rates.get(int(key), f32(1.0))) for key in p.get("lookup_keys") or []
        }
    if kind == "pending_alcohol_query":
        catalog = load_catalog(p.get("catalog"))
        total = 0
        for name in p.get("pending_next_round_soul_ids") or []:
            soul = catalog.get(name)
            if soul is not None:
                total = r32(total + soul["next"]["alcohol"])
        return total
    if kind == "apply_pending":
        return model_apply_pending(p)
    if kind == "clear_round":
        before = load_totals(p.get("initial_active_round"))
        return {
            "round": dump_totals(blank_totals()),
            "active": False,
            "broadcast": True,
            "pending": list(p.get("pending_next_round_soul_ids") or []),
            "initial_round_was_nondefault": dump_totals(before) != dump_totals(blank_totals()),
        }
    if kind == "write_to_save":
        returned = set(p.get("key_items_returned_this_win") or [])
        return {
            "save_acquired_soul_counts": {
                str(k): int(v) for k, v in sorted((p.get("acquired_soul_counts") or {}).items())
            },
            "save_owned_key_item_ids": [
                k for k in (p.get("owned_key_item_ids") or []) if k not in returned
            ],
            "save_ever_acquired_key_item_ids": list(p.get("ever_acquired_key_item_ids") or []),
            "save_pending_next_round_soul_ids": list(p.get("pending_next_round_soul_ids") or []),
            "save_recent_acquired_soul_ids": list(p.get("recent_acquired_soul_ids") or []),
            "persists_cached_passive_totals": False,
            "persists_active_round_totals": False,
            "persists_active_flag": False,
        }
    if kind == "restore_from_save":
        return model_restore(p)
    if kind == "registry_gate":
        out = []
        for case in p.get("cases") or []:
            maps_built = bool(case.get("maps_built_flag", False))
            cached = int(case.get("cached_demobuild", 0))
            current = int(case.get("current_demobuild", 0))
            out.append((not maps_built) or (cached != current))
        return out
    raise AssertionError(f"unhandled vector kind {kind}")


class CommittedReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        cls.vectors = {v["id"]: v for v in cls.doc["vectors"]}

    def test_schema_result_and_counts(self):
        doc = self.doc
        self.assertEqual(doc["schema"], "dgps4.p06.agent46.soul_effects.v1")
        result = doc["result"]
        self.assertTrue(result["pass"])
        self.assertEqual(result["checks_failed"], 0)
        self.assertEqual(
            (result["anchor_checks"], result["function_hash_checks"], result["name_pair_checks"],
             result["rel32_checks"], result["vector_checks"], result["cooked_checks"]),
            (117, 23, 9, 43, 25, 6),
        )
        self.assertEqual(result["checks_total"], 226)
        self.assertEqual(result["checks_passed"], 226)
        self.assertEqual(len(doc["checks"]), 226)
        self.assertTrue(all(c["ok"] for c in doc["checks"]))
        self.assertEqual(doc["exe"]["size"], EXE_SIZE)
        self.assertEqual(doc["exe"]["sha256"], EXE_SHA256)
        self.assertEqual(doc["exe"]["image_base"], "0x140000000")

    def test_nine_public_getters_have_name_table_and_wrapper_digest(self):
        names = [
            "GetFreeChangeCount",
            "GetHandLimitBonus",
            "GetPassiveAlcoholMaxBonus",
            "GetPassiveTotals",
            "GetPendingNextRoundAlcoholMaxBonus",
            "GetRoundAlcoholMaxBonus",
            "GetRoundCoinGainedMultiplier",
            "GetRoundTotals",
            "IsRoundEffectsActive",
        ]
        self.assertEqual([a["name"] for a in self.doc["public_api"]], names)
        pairs = {p["method"]: p for p in self.doc["name_table_pairs"]}
        self.assertEqual(sorted(pairs), sorted(names))
        for entry in self.doc["public_api"]:
            self.assertTrue(entry["name_table"]["ok"], entry["name"])
            self.assertEqual(len(entry["wrapper"]["sha256"]), 64)
        funcs = {f["key"]: f for f in self.doc["functions"]}
        for name in names:
            self.assertEqual(funcs[name]["label_kind"], "public_reflection_name")
            self.assertTrue(funcs[name]["verified"])
        self.assertEqual(len(funcs), 23)

    def test_every_committed_vector_matches_independent_model(self):
        self.assertEqual(len(self.vectors), 25)
        for vid, vector in self.vectors.items():
            with self.subTest(vector=vid):
                actual = replay_vector(vector)
                self.assertEqual(actual, vector["expected"])
                self.assertEqual(vector["actual"], vector["expected"])
                self.assertTrue(vector["ok"])

    def test_specific_recovered_invariants(self):
        self.assertEqual(self.vectors["direct_getters_and_free_change_sum"]["expected"]["get_free_change_count"], 3)
        self.assertEqual(
            self.vectors["get_free_change_count_int32_wrap"]["expected"]["get_free_change_count"],
            -2147483648,
        )
        coin = self.vectors["round_accumulate_coin_f32_rounding"]["expected"]["coin_gained_multiplier"]
        self.assertEqual(f32_bits(coin), 0x3FAA5E36)
        self.assertAlmostEqual(coin, 1.331, places=6)
        self.assertNotEqual(coin, 1.331)
        self.assertFalse(self.vectors["passive_recalc_supersedes_zero_passive"]["expected"]["changed"])
        self.assertTrue(self.vectors["apply_pending_empty_list_sets_active"]["expected"]["active"])
        self.assertEqual(
            self.vectors["restore_from_save_effect_lifecycle"]["expected"]["recent"],
            ["R3", "R4", "R5", "R6", "R7"],
        )

    def test_divergence_evidence_vector_ids_exist(self):
        divergence_ids = [d["id"] for d in self.doc["divergences"]]
        self.assertEqual(divergence_ids, [f"D0{i}" for i in range(1, 8)])
        for divergence in self.doc["divergences"]:
            self.assertGreaterEqual(len(divergence["evidence_vectors"]), 1)
            for vid in divergence["evidence_vectors"]:
                self.assertIn(vid, self.vectors, f"{divergence['id']} -> {vid}")

    def test_caveats_keep_owner_boundaries(self):
        caveats = {c["id"]: c for c in self.doc["caveats"]}
        self.assertIn("C05", caveats)
        self.assertIn("SelfDestructTrick", caveats["C05"]["note"])
        self.assertIn("EscapeSpecialSouls", caveats["C05"]["note"])
        self.assertIn("C06", caveats)
        self.assertIn("0x144479600", caveats["C06"]["note"])
        self.assertIn("C07", caveats)
        self.assertIn("H01", caveats)
        self.assertIn("H02", caveats)
        self.assertIn("H03", caveats)

    def test_cooked_summary_in_report(self):
        summary = self.doc["cooked_data"]["summary"]
        self.assertEqual(
            summary,
            {
                "soul_asset_count": 54,
                "drink_asset_count": 12,
                "skill_item_asset_count": 21,
                "souls_with_passive_effect": 12,
                "souls_with_next_round_effect": 11,
                "souls_with_supersedes_soul_ids": 0,
                "special_drink_boost_links": 7,
                "draw_skill_item_candidate_links": 3,
                "souls_properties_with_bIsEnabled_present": 0,
            },
        )


class CookedDataCrossCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.souls_doc = json.loads(SOULS_JSON.read_text(encoding="utf-8"))
        cls.drinks_doc = json.loads(DRINKS_JSON.read_text(encoding="utf-8"))
        cls.skills_doc = json.loads(SKILLS_JSON.read_text(encoding="utf-8"))
        cls.souls = cls.souls_doc["assets"]
        cls.drinks = cls.drinks_doc["assets"]
        cls.skills = cls.skills_doc["assets"]

    def test_pinned_hashes(self):
        for path, pin in COOKED_PINS.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), pin, path.name)

    def test_soul_counts_and_enabled_default_omission(self):
        self.assertEqual(len(self.souls), 54)
        self.assertEqual(len(self.drinks), 12)
        self.assertEqual(len(self.skills), 21)
        self.assertTrue(all("bIsEnabled" not in a["properties"] for a in self.souls))
        self.assertTrue(
            all(a.get("className") == "BCS_SoulDataAsset" for a in self.souls)
        )
        self.assertTrue(
            all(a.get("className") == "BCS_DrinkDataAsset" for a in self.drinks)
        )
        self.assertTrue(
            all(a.get("className") == "BCS_SkillItemDataAsset" for a in self.skills)
        )

    def test_expected_passive_effect_table(self):
        expected = {
            "DA_Soul_Special_Gold01": (0, 0, 1),
            "DA_Soul_Special_Silver01": (0, 0, 1),
            "DA_Soul_Unique_Charity01": (5, 0, 0),
            "DA_Soul_Unique_Courage01": (5, 0, 0),
            "DA_Soul_Unique_Faith01": (5, 0, 0),
            "DA_Soul_Unique_Hope01": (5, 0, 0),
            "DA_Soul_Unique_Ice01": (5, 1, 0),
            "DA_Soul_Unique_Ice02": (8, 1, 0),
            "DA_Soul_Unique_Ice03": (12, 1, 0),
            "DA_Soul_Unique_Justice01": (5, 0, 0),
            "DA_Soul_Unique_Order01": (5, 0, 0),
            "DA_Soul_Unique_Prudence01": (5, 0, 0),
        }
        actual = {}
        for asset in self.souls:
            passive = asset["properties"].get("PassiveEffect")
            if passive:
                actual[asset["name"]] = (
                    int(passive.get("AlcoholMaxBonus", 0)),
                    int(passive.get("FreeChangeCountBonus", 0)),
                    int(passive.get("HandLimitBonus", 0)),
                )
        self.assertEqual(actual, expected)

    def test_expected_next_round_effect_table_and_links(self):
        next_assets = {
            a["name"]: a["properties"]["NextRoundEffect"]
            for a in self.souls
            if a["properties"].get("NextRoundEffect")
        }
        self.assertEqual(len(next_assets), 11)
        self.assertEqual(
            next_assets["DA_Soul_Common_Blessed01"],
            {
                "RequiredAlcoholOffset": -3,
                "DrawSkillItemCount": 1,
                "DrawSkillItemCandidates": [
                    {"SkillItem": {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0001"}, "Weight": 1},
                    {"SkillItem": {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0002"}, "Weight": 1},
                    {"SkillItem": {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003"}, "Weight": 1},
                ],
            },
        )
        self.assertEqual(next_assets["DA_Soul_Common_Drunkard01"], {"AlcoholMaxBonus": 6})
        self.assertEqual(next_assets["DA_Soul_Common_Miser01"], {"CoinGainedMultiplier": 2.0})
        self.assertEqual(next_assets["DA_Soul_Common_Rejection01"], {"FreeChangeCountBonus": 1})
        boost_expected = {
            "DA_Soul_Common_Envy05": ("DA_Drink_0100", 100),
            "DA_Soul_Common_Gluttony05": ("DA_Drink_0110", 110),
            "DA_Soul_Common_Greed05": ("DA_Drink_0090", 90),
            "DA_Soul_Common_Lust05": ("DA_Drink_0070", 70),
            "DA_Soul_Common_Pride05": ("DA_Drink_0050", 50),
            "DA_Soul_Common_Sloth05": ("DA_Drink_0060", 60),
            "DA_Soul_Common_Wrath05": ("DA_Drink_0080", 80),
        }
        self.assertEqual(len([k for k in next_assets if "SpecialDrinkRateBoosts" in next_assets[k]]), 7)
        drinks_by_name = {d["name"]: d for d in self.drinks}
        for soul_name, (drink_name, drink_id) in boost_expected.items():
            boosts = next_assets[soul_name]["SpecialDrinkRateBoosts"]
            self.assertEqual(len(boosts), 1, soul_name)
            self.assertEqual(boosts[0]["RateMultiplier"], 2.0)
            self.assertEqual(
                boosts[0]["Drink"]["asset"],
                f"/Game/Bacchus/Gameplay/MainGame/Drink/{drink_name}",
            )
            drink = drinks_by_name[drink_name]
            self.assertEqual(drink["properties"]["DrinkID"], drink_id)
            self.assertTrue(drink["properties"].get("bIsSpecial"))

    def test_draw_candidates_resolve_to_skill_items(self):
        skills_by_name = {s["name"]: s for s in self.skills}
        blessed = next(
            a["properties"]["NextRoundEffect"]
            for a in self.souls
            if a["name"] == "DA_Soul_Common_Blessed01"
        )
        resolved = []
        for cand in blessed["DrawSkillItemCandidates"]:
            asset = cand["SkillItem"]["asset"]
            name = asset.rsplit("/", 1)[-1]
            resolved.append((name, skills_by_name[name]["properties"]["SkillItemID"], cand["Weight"]))
        self.assertEqual(
            resolved,
            [
                ("DA_SkillItemV2_0001", 1, 1),
                ("DA_SkillItemV2_0002", 2, 1),
                ("DA_SkillItemV2_0003", 3, 1),
            ],
        )

    def test_supersedes_absent_in_cooked_souls(self):
        with_supersedes = [
            a["name"] for a in self.souls if a["properties"].get("SupersedesSoulIDs")
        ]
        self.assertEqual(with_supersedes, [])

    def test_drink_ids_and_special_flags(self):
        by_id = {d["properties"]["DrinkID"]: d for d in self.drinks}
        self.assertEqual(sorted(by_id), [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120])
        special_ids = sorted(
            i for i, d in by_id.items() if bool(d["properties"].get("bIsSpecial"))
        )
        self.assertEqual(special_ids, [50, 60, 70, 80, 90, 100, 110, 120])
        boosted_ids = {50, 60, 70, 80, 90, 100, 110}
        self.assertEqual(len(boosted_ids), 7)
        self.assertNotIn(120, boosted_ids)


class ExeProbeTests(unittest.TestCase):
    @unittest.skipUnless(EXE_PATH.is_file(), "original shipping exe not present on this host")
    def test_exe_pin_and_probe_regenerates_committed_json(self):
        raw = EXE_PATH.read_bytes()
        self.assertEqual(len(raw), EXE_SIZE)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), EXE_SHA256)
        run = subprocess.run(
            [sys.executable, str(PROBE), "--check", "--expect-json", str(REPORT_JSON)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(run.returncode, 0, run.stdout + "\n" + run.stderr)
        self.assertIn("[PASS] generated probe JSON matches", run.stdout)
        self.assertIn("checks 226/226 passed; failed=0", run.stdout)
        self.assertIn("anchors=117 funcs=23 name_pairs=9 rel32=43 vectors=25 cooked=6", run.stdout)

    @unittest.skipUnless(EXE_PATH.is_file(), "original shipping exe not present on this host")
    def test_probe_disasm_mode_passes(self):
        run = subprocess.run(
            [sys.executable, str(PROBE), "--check", "--disasm"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(run.returncode, 0, run.stdout + "\n" + run.stderr)
        self.assertIn("checks 343/343 passed; failed=0", run.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
