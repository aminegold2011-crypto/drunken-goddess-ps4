"""Verification tests for p06 agent-34 U04 asset-side slice.

Run from repo root:
  python -m unittest tests.rev.test_p06_agent34_u04 -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS_REV = ROOT / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p06_agent34_model as model  # noqa: E402

FINDINGS_PATH = ROOT / "analysis" / "rev" / "p06_agent34_findings.json"
VECTORS_PATH = ROOT / "analysis" / "rev" / "p06_agent34_vectors.json"
ORIGINAL_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK"
    r"\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)


def _effect_from_vector(eff: dict) -> model.NextRoundEffect:
    boosts = [
        model.DrinkRateBoost(
            drink_id=int(b.get("drink_id", 0)),
            rate_multiplier_bits=int(b.get("rate_bits", 0x40000000)),
        )
        for b in eff.get("boosts", [])
    ]
    return model.NextRoundEffect(
        coin_gained_multiplier_bits=int(eff.get("coin_bits", 0x3F800000)),
        dword_4=int(eff.get("dword_4", 0)),
        dword_8=int(eff.get("dword_8", 0)),
        dword_c=int(eff.get("dword_c", 0)),
        draw_skill_item_count=int(eff.get("draw_skill_item_count", 0)),
        draw_candidates_count=int(eff.get("draw_candidates_count", 0)),
        boosts=boosts,
    )


class U04AssetSideSliceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cooked = model.load_cooked_data(ROOT)
        cls.summary = cls.cooked["summary"]
        cls.records = cls.cooked["records"]
        cls.findings = json.loads(FINDINGS_PATH.read_text(encoding="utf-8"))
        cls.vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # Cooked data cross-checks
    # ------------------------------------------------------------------
    def test_cooked_sources_agree_54_souls(self) -> None:
        summary = self.summary
        self.assertEqual(summary["soul_count"], 54)
        self.assertTrue(summary["soul_sets_match"])
        self.assertTrue(summary["normalized_54_souls_match"])
        self.assertTrue(summary["soul_ids_unique"])
        sources = summary["sources"]
        self.assertEqual(
            sources["search_mode_json"]["sha256"],
            "c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6",
        )
        self.assertEqual(sources["search_mode_json"]["bytes"], 1_358_834)
        self.assertEqual(
            sources["souls_json"]["sha256"],
            "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25",
        )
        self.assertEqual(sources["souls_json"]["bytes"], 56_694)

    def test_appear_condition_distribution(self) -> None:
        ac = self.summary["appear_condition"]
        self.assertEqual(ac["soul_count"], 42)
        self.assertEqual(
            ac["property_soul_counts"],
            {
                "AllowedGameLevels": 2,
                "MinGameLevel": 7,
                "RequiredLevelWinCount": 2,
                "RequiredSoulIDs": 32,
                "RequiredTipID": 5,
                "RequiredUnlockedSpecialDrinkCount": 1,
            },
        )
        self.assertEqual(ac["required_soul_ids"]["soul_count"], 32)
        self.assertEqual(
            ac["required_soul_ids"]["list_length_histogram"], {"1": 32}
        )
        self.assertEqual(ac["required_soul_ids"]["reference_count"], 32)
        self.assertTrue(
            ac["required_soul_ids"]["all_references_resolve_to_known_soul_ids"]
        )
        self.assertEqual(
            ac["required_tip_id"]["souls"],
            {
                "DA_Soul_Common_Lust05": "LustSoul",
                "DA_Soul_Unique_Lust01": "LustSoul",
                "DA_Soul_Unique_Lust02": "LustSoul",
                "DA_Soul_Unique_Lust03": "LustSoul",
                "DA_Soul_Unique_Lust04": "LustSoul",
            },
        )
        self.assertEqual(
            ac["min_game_level"]["value_histogram"],
            {"2": 2, "3": 1, "4": 2, "5": 2},
        )
        self.assertEqual(
            ac["allowed_game_levels"]["souls"],
            {
                "DA_Soul_Special_Gold01": [2],
                "DA_Soul_Special_Silver01": [1],
            },
        )
        self.assertEqual(
            ac["required_level_win_count"]["souls"],
            {
                "DA_Soul_Special_Gold01": 3,
                "DA_Soul_Special_Silver01": 3,
            },
        )
        self.assertEqual(
            ac["required_unlocked_special_drink_count"]["souls"],
            {"DA_Soul_Unique_Envy01": 4},
        )
        self.assertEqual(
            ac["required_unlocked_special_drink_count"]["runtime_enforcement"],
            "UNRESOLVED_IN_THIS_SLICE",
        )

    def test_required_unlocked_special_drink_count_raw_field(self) -> None:
        envy = self.cooked["records_by_name"]["DA_Soul_Unique_Envy01"]
        self.assertEqual(
            envy["appear_condition"],
            {"RequiredUnlockedSpecialDrinkCount": 4},
        )
        holders = [
            rec["name"]
            for rec in self.records
            if rec["appear_condition"]
            and "RequiredUnlockedSpecialDrinkCount"
            in rec["appear_condition"]
        ]
        self.assertEqual(holders, ["DA_Soul_Unique_Envy01"])

    def test_next_round_effect_distribution_and_scalars(self) -> None:
        nre = self.summary["next_round_effect"]
        self.assertEqual(nre["soul_count"], 11)
        self.assertEqual(
            nre["property_soul_counts"],
            {
                "AlcoholMaxBonus": 1,
                "CoinGainedMultiplier": 1,
                "DrawSkillItemCandidates": 1,
                "DrawSkillItemCount": 1,
                "FreeChangeCountBonus": 1,
                "RequiredAlcoholOffset": 1,
                "SpecialDrinkRateBoosts": 7,
            },
        )
        by_name = self.cooked["records_by_name"]
        blessed = by_name["DA_Soul_Common_Blessed01"]["next_round_effect"]
        self.assertEqual(blessed["RequiredAlcoholOffset"], -3)
        self.assertEqual(blessed["DrawSkillItemCount"], 1)
        self.assertEqual(len(blessed["DrawSkillItemCandidates"]), 3)
        self.assertEqual(
            [c["SkillItem"] for c in blessed["DrawSkillItemCandidates"]],
            ["DA_SkillItemV2_0001", "DA_SkillItemV2_0002", "DA_SkillItemV2_0003"],
        )
        self.assertEqual(
            by_name["DA_Soul_Common_Drunkard01"]["next_round_effect"][
                "AlcoholMaxBonus"
            ],
            6,
        )
        self.assertEqual(
            by_name["DA_Soul_Common_Miser01"]["next_round_effect"][
                "CoinGainedMultiplier"
            ]["float_bits"],
            0x40000000,
        )
        self.assertEqual(
            by_name["DA_Soul_Common_Rejection01"]["next_round_effect"][
                "FreeChangeCountBonus"
            ],
            1,
        )

    def test_special_drink_boost_links_and_unlockers(self) -> None:
        links = self.summary["special_drink_boost_links"]
        self.assertEqual(len(links), 7)
        expected = {
            "Envy": ("DA_Drink_0100", 100, 5, "DA_Soul_Unique_Envy01"),
            "Gluttony": ("DA_Drink_0110", 110, 5, "DA_Soul_Unique_Gluttony01"),
            "Greed": ("DA_Drink_0090", 90, 5, "DA_Soul_Unique_Greed01"),
            "Lust": ("DA_Drink_0070", 70, 1, "DA_Soul_Unique_Lust01"),
            "Pride": ("DA_Drink_0050", 50, 1, "DA_Soul_Unique_Pride01"),
            "Sloth": ("DA_Drink_0060", 60, 1, "DA_Soul_Unique_Sloth01"),
            "Wrath": ("DA_Drink_0080", 80, 5, "DA_Soul_Unique_Wrath01"),
        }
        for link in links:
            school = link["school"]
            drink_asset, drink_id, alcohol, unlocker = expected[school]
            self.assertEqual(link["soul"], f"DA_Soul_Common_{school}05")
            self.assertEqual(link["drink_asset"], drink_asset)
            self.assertEqual(link["drink_id"], drink_id)
            self.assertEqual(link["alcohol"], alcohol)
            self.assertTrue(link["is_special"])
            self.assertEqual(link["rate_multiplier"], 2.0)
            self.assertEqual(link["rate_multiplier_bits"], 0x40000000)
            self.assertEqual(link["paired_unlocker_soul"], unlocker)
            self.assertTrue(link["paired_unlocker_unlocks_same_drink"])

        unlock_links = self.summary["unlock_drink_links"]
        self.assertEqual(len(unlock_links), 7)
        pairs = {(u["soul"], u["drink_asset"]) for u in unlock_links}
        expected_pairs = {
            (f"DA_Soul_Unique_{school}01", data[0])
            for school, data in expected.items()
        }
        self.assertEqual(pairs, expected_pairs)
        self.assertTrue(all(u["is_special"] for u in unlock_links))

    def test_drinks_special_flags_and_ids(self) -> None:
        drinks = self.summary["drinks"]
        self.assertEqual(drinks["asset_count"], 12)
        self.assertTrue(drinks["ids_unique"])
        self.assertEqual(drinks["special_count"], 8)
        self.assertEqual(
            drinks["special_ids"], [50, 60, 70, 80, 90, 100, 110, 120]
        )
        self.assertEqual(
            drinks["boostable_special_ids"], [50, 60, 70, 80, 90, 100, 110]
        )
        self.assertEqual(drinks["nonboostable_special_ids"], [120])
        special_by_id = {
            d["drink_id"]: d for d in drinks["special_drinks"]
        }
        self.assertEqual(
            {k: v["alcohol"] for k, v in special_by_id.items()},
            {50: 1, 60: 1, 70: 1, 80: 5, 90: 5, 100: 5, 110: 5, 120: 1},
        )
        self.assertTrue(
            special_by_id[120]["b_alcohol_follows_bartender"]
        )
        self.assertTrue(special_by_id[120]["b_draw_only_by_transform"])

    # ------------------------------------------------------------------
    # Lookup 0x144e2e120 model + committed Unicorn vectors
    # ------------------------------------------------------------------
    def test_lookup_model_vectors_match_committed(self) -> None:
        vectors = self.vectors["lookup_0x144e2e120"]
        self.assertEqual(len(vectors), 12)
        for vec in vectors:
            spec = vec["map"]
            buckets = spec["buckets"]
            if spec["bucket_mode"] == "external" and not buckets and spec[
                "hash_size"
            ]:
                buckets = [-1] * spec["hash_size"]
            elements = [
                model.MapElement(
                    key=int(e["key"]),
                    value_bits=int(e["value_bits"]),
                    next_index=int(e["next"]),
                )
                for e in spec["elements"]
            ]
            got = model.lookup_from_tmap_layout(
                vec["key_u32"],
                num=spec["num"],
                free_count=spec["free_count"],
                hash_size=spec["hash_size"],
                buckets=buckets,
                elements=elements,
            )
            self.assertEqual(got, vec["expected_bits"], vec["id"])
            self.assertEqual(got, vec["emulated_bits"], vec["id"])
            self.assertEqual(got, vec["model_bits"], vec["id"])
            self.assertTrue(vec["pass"], vec["id"])
        self.assertEqual(
            self.vectors["summary"]["lookup_vectors_passed"], 12
        )

    def test_lookup_edge_cases_and_errors(self) -> None:
        # 70 and 72 both hash to bucket 0 when HashSize == 2.
        elements = [
            model.MapElement(70, 0x40000000, -1),
            model.MapElement(72, 0x40400000, 0),
        ]
        got = model.lookup_from_tmap_layout(
            72,
            num=2,
            free_count=0,
            hash_size=2,
            buckets=[1, -1],
            elements=elements,
        )
        self.assertEqual(got, 0x40400000)
        got_tail = model.lookup_from_tmap_layout(
            70,
            num=2,
            free_count=0,
            hash_size=2,
            buckets=[1, -1],
            elements=elements,
        )
        self.assertEqual(got_tail, 0x40000000)
        got_miss = model.lookup_from_tmap_layout(
            74,
            num=2,
            free_count=0,
            hash_size=2,
            buckets=[1, -1],
            elements=elements,
        )
        self.assertEqual(got_miss, model.DEFAULT_RATE_BITS)
        got_empty_bucket = model.lookup_from_tmap_layout(
            71,
            num=2,
            free_count=0,
            hash_size=2,
            buckets=[1, -1],
            elements=elements,
        )
        self.assertEqual(got_empty_bucket, model.DEFAULT_RATE_BITS)
        # All slots free short-circuits to default before touching buckets.
        self.assertEqual(
            model.lookup_from_tmap_layout(
                70,
                num=1,
                free_count=1,
                hash_size=2,
                buckets=[0, -1],
                elements=elements,
            ),
            model.DEFAULT_RATE_BITS,
        )
        with self.assertRaises(ValueError):
            model.lookup_from_tmap_layout(
                1,
                num=1,
                free_count=0,
                hash_size=0,
                buckets=[],
                elements=[],
            )
        # Key 4 hashes to bucket 0; element 0 holds key 2 and next=0, so the
        # traversal revisits element 0 without a key match.
        with self.assertRaises(ValueError):
            model.lookup_from_tmap_layout(
                4,
                num=1,
                free_count=0,
                hash_size=2,
                buckets=[0, -1],
                elements=[model.MapElement(2, 0x3F800000, 0)],
            )
        # High-bit u32 key handling matches mov r9d,edx zero-extension.
        high = model.lookup_from_tmap_layout(
            0xFFFFFFFE,
            num=1,
            free_count=0,
            hash_size=8,
            buckets=[-1, -1, -1, -1, -1, -1, 0, -1],
            elements=[model.MapElement(0xFFFFFFFE, 0x3FC00000, -1)],
        )
        self.assertEqual(high, 0x3FC00000)

    # ------------------------------------------------------------------
    # Predicate 0x144e36370 model + committed Unicorn vectors
    # ------------------------------------------------------------------
    def test_predicate_vectors_match_committed(self) -> None:
        vectors = self.vectors["predicate_0x144e36370"]
        self.assertEqual(len(vectors), 13)
        for vec in vectors:
            got = _effect_from_vector(vec["effect"]).is_default()
            self.assertIs(got, vec["expected"], vec["id"])
            self.assertIs(got, vec["emulated"], vec["id"])
            self.assertIs(got, vec["model"], vec["id"])
            self.assertTrue(vec["pass"], vec["id"])
        self.assertEqual(
            self.vectors["summary"]["predicate_vectors_passed"], 13
        )

    def test_predicate_semantics_and_quirks(self) -> None:
        self.assertTrue(model.NextRoundEffect().is_default())
        # 1e-8f is smaller than one ULP around 1.0f in either direction.
        self.assertFalse(
            model.NextRoundEffect(
                coin_gained_multiplier_bits=0x3F800001
            ).is_default()
        )
        self.assertFalse(
            model.NextRoundEffect(
                coin_gained_multiplier_bits=0x3F7FFFFF
            ).is_default()
        )
        self.assertFalse(
            model.NextRoundEffect(coin_gained_multiplier_bits=0x40000000).is_default()
        )
        self.assertFalse(model.NextRoundEffect(dword_4=1).is_default())
        self.assertFalse(model.NextRoundEffect(dword_8=1).is_default())
        self.assertFalse(model.NextRoundEffect(dword_c=1).is_default())
        self.assertFalse(model.NextRoundEffect(draw_skill_item_count=1).is_default())
        self.assertTrue(model.NextRoundEffect(draw_skill_item_count=0).is_default())
        self.assertTrue(model.NextRoundEffect(draw_skill_item_count=-1).is_default())
        # Candidate array count at +0x20 is not read by 0x144e36370.
        self.assertTrue(model.NextRoundEffect(draw_candidates_count=9).is_default())
        # Boost count alone forces non-default even for a 1.0f multiplier.
        self.assertFalse(
            model.NextRoundEffect(
                boosts=[model.DrinkRateBoost(70, 0x3F800000)]
            ).is_default()
        )
        # comiss unordered (NaN) does not take ja: predicate passes float test.
        self.assertTrue(
            model.NextRoundEffect(
                coin_gained_multiplier_bits=0x7FC00000
            ).is_default()
        )

    # ------------------------------------------------------------------
    # Totals reset 0x144e365b0 / merge 0x144e36190 model
    # ------------------------------------------------------------------
    def test_totals_step_vectors_match_committed(self) -> None:
        vectors = self.vectors["totals_reset_merge"]
        self.assertEqual(len(vectors), 4)
        for vec in vectors:
            totals = model.totals_from_step_vector(vec["steps"])
            snap = totals.snapshot(vec["lookup_keys"])
            got = {
                "dword_0": snap["dword_0"],
                "dword_4": snap["dword_4"],
                "dword_8": snap["dword_8"],
                "dword_c": snap["dword_c"],
                "coin_bits": snap["coin_gained_multiplier_bits"],
                "map_bits": {
                    str(k): int(v)
                    for k, v in snap["special_drink_rate_bits"].items()
                },
                "lookup_bits": {
                    str(k): int(v) for k, v in snap["lookups_bits"].items()
                },
            }
            self.assertEqual(got, vec["expected"], vec["id"])
            self.assertTrue(vec["pass"], vec["id"])
        self.assertEqual(self.vectors["summary"]["totals_vectors_passed"], 4)

    def test_totals_reset_and_merge_exact_offsets(self) -> None:
        totals = model.SoulModifierTotals()
        totals.dword_0 = 99
        totals.dword_4 = 98
        totals.dword_8 = 97
        totals.dword_c = 96
        totals.coin_gained_multiplier_bits = 0x40400000
        totals.special_drink_rate.set_direct(70, 0x40800000)
        totals.reset()
        snap = totals.snapshot([70])
        self.assertEqual(snap["dword_0"], 0)
        self.assertEqual(snap["dword_4"], 0)
        self.assertEqual(snap["dword_8"], 0)
        self.assertEqual(snap["dword_c"], 0)
        self.assertEqual(snap["coin_gained_multiplier_bits"], 0x3F800000)
        self.assertEqual(snap["special_drink_rate_bits"], {})
        self.assertEqual(snap["lookups_bits"], {"70": 0x3F800000})

        # Merge maps effect+8 -> totals+0, effect+4 -> totals+4,
        # effect+c -> totals+c; totals+8 is never written by merge.
        totals.merge_next_round_effect(
            model.NextRoundEffect(
                coin_gained_multiplier_bits=0x40000000,
                dword_4=10,
                dword_8=20,
                dword_c=30,
            )
        )
        self.assertEqual(totals.dword_0, 20)
        self.assertEqual(totals.dword_4, 10)
        self.assertEqual(totals.dword_8, 0)
        self.assertEqual(totals.dword_c, 30)
        self.assertEqual(totals.coin_gained_multiplier_bits, 0x40000000)

        totals.merge_next_round_effect(
            model.NextRoundEffect(
                coin_gained_multiplier_bits=0x3FC00000,
                dword_4=1,
                dword_8=2,
                dword_c=3,
            )
        )
        self.assertEqual(totals.dword_0, 22)
        self.assertEqual(totals.dword_4, 11)
        self.assertEqual(totals.dword_8, 0)
        self.assertEqual(totals.dword_c, 33)
        self.assertEqual(totals.coin_gained_multiplier_bits, 0x40400000)

    def test_boost_merge_stacking_and_skips(self) -> None:
        totals = model.SoulModifierTotals()
        totals.merge_next_round_effect(
            model.NextRoundEffect(
                boosts=[
                    model.DrinkRateBoost(70, 0x40000000),
                    model.DrinkRateBoost(70, 0x40400000),  # *3.0
                    model.DrinkRateBoost(100, 0x40200000),  # 2.5
                    model.DrinkRateBoost(0, 0x40000000),  # skipped ID 0
                    model.DrinkRateBoost(
                        50, 0x40000000, resolved=False
                    ),  # resolution failure
                ]
            )
        )
        self.assertEqual(totals.special_drink_rate.lookup_bits(70), 0x40C00000)
        self.assertEqual(totals.special_drink_rate.lookup_bits(100), 0x40200000)
        self.assertEqual(totals.special_drink_rate.lookup_bits(50), 0x3F800000)
        self.assertEqual(totals.special_drink_rate.lookup_bits(0), 0x3F800000)
        self.assertEqual(totals.special_drink_rate.items_bits(), [(70, 0x40C00000), (100, 0x40200000)])

    def test_float32_rounding(self) -> None:
        self.assertEqual(
            model.f32_mul_bits(0x3FC00000, 0x40000000), 0x40400000
        )
        # 1.1f * 1.1f -> double 1.2100000381469727 -> 0x3f9ae148.
        self.assertEqual(
            model.f32_mul_bits(0x3F8CCCCD, 0x3F8CCCCD), 0x3F9AE148
        )

    def test_cooked_boost_flow_through_model(self) -> None:
        records = self.records
        drinks = self.cooked["drinks_by_name"]
        lookup_keys = [0, 10, 50, 60, 70, 80, 90, 100, 110, 120]
        boost_souls = [r for r in records if r["special_drink_rate_boosts"]]
        effect_souls = [r for r in records if r["next_round_effect_keys"]]
        self.assertEqual(len(boost_souls), 7)
        self.assertEqual(len(effect_souls), 11)

        t_boost, _ = model.apply_cooked_boost_souls(
            boost_souls, drinks, lookup_keys
        )
        boost_snap = t_boost.snapshot(lookup_keys)
        expected_lookup = {
            "0": 0x3F800000,
            "10": 0x3F800000,
            "50": 0x40000000,
            "60": 0x40000000,
            "70": 0x40000000,
            "80": 0x40000000,
            "90": 0x40000000,
            "100": 0x40000000,
            "110": 0x40000000,
            "120": 0x3F800000,
        }
        self.assertEqual(boost_snap["lookups_bits"], expected_lookup)
        self.assertEqual(boost_snap["coin_gained_multiplier_bits"], 0x3F800000)
        self.assertEqual(
            boost_snap["special_drink_rate_bits"],
            {
                "50": 0x40000000,
                "60": 0x40000000,
                "70": 0x40000000,
                "80": 0x40000000,
                "90": 0x40000000,
                "100": 0x40000000,
                "110": 0x40000000,
            },
        )
        t_all, _ = model.apply_cooked_boost_souls(
            effect_souls, drinks, lookup_keys
        )
        all_snap = t_all.snapshot(lookup_keys)
        self.assertEqual(all_snap["lookups_bits"], expected_lookup)
        # Only Miser01 sets CoinGainedMultiplier=2.0f among cooked souls.
        self.assertEqual(
            all_snap["coin_gained_multiplier_bits"], 0x40000000
        )
        self.assertEqual(
            self.vectors["cooked_boost_flow"]["boost_only_snapshot"],
            boost_snap,
        )
        self.assertEqual(
            self.vectors["cooked_boost_flow"]["all_effect_souls_snapshot"],
            all_snap,
        )
        self.assertTrue(self.vectors["summary"]["cooked_boost_flow_pass"])

    # ------------------------------------------------------------------
    # Committed findings/probe consistency
    # ------------------------------------------------------------------
    def test_findings_consistency(self) -> None:
        findings = self.findings
        self.assertEqual(findings["exe"]["sha256"], EXPECTED_EXE_SHA256)
        self.assertEqual(findings["exe"]["size_bytes"], 151_393_064)
        static = findings["static_verification"]
        self.assertTrue(static["all_passed"])
        self.assertEqual(static["checks_passed"], static["checks_total"])
        self.assertEqual(static["checks_total"], 46)
        self.assertEqual(
            findings["emulation"]["lookup_0x144e2e120"],
            {"vectors_total": 12, "vectors_passed": 12},
        )
        self.assertEqual(
            findings["emulation"]["predicate_0x144e36370"],
            {"vectors_total": 13, "vectors_passed": 13},
        )
        self.assertEqual(
            findings["model_totals_vectors"],
            {"vectors_total": 4, "vectors_passed": 4},
        )
        self.assertTrue(findings["cooked_boost_flow"]["pass"])
        self.assertEqual(findings["cooked_cross_check"], self.summary)
        unresolved_ids = {u["id"] for u in findings["unresolved"]}
        self.assertEqual(
            unresolved_ids,
            {"U04-34-A", "U04-34-B", "U04-34-C", "U04-34-D"},
        )
        topics = {c["topic"] for c in findings["recovered_runtime"]["corrections"]}
        self.assertIn(
            "GetEffectiveRequiredCoin / CanAcquireSoul multiplier", topics
        )
        self.assertIn("RequiredUnlockedSpecialDrinkCount", topics)
        predicate = findings["recovered_runtime"]["predicate_0x144e36370"]
        self.assertIn("BCS_SoulNextRoundEffect", predicate["argument"])
        self.assertEqual(
            predicate["not_checked"],
            "u32[+0x20] DrawSkillItemCandidates.Num",
        )
        self.assertEqual(
            self.vectors["summary"]["lookup_vectors_passed"], 12
        )
        self.assertEqual(
            self.vectors["summary"]["predicate_vectors_passed"], 13
        )
        self.assertEqual(self.vectors["summary"]["totals_vectors_passed"], 4)
        self.assertTrue(self.vectors["summary"]["all_passed"])

    @unittest.skipUnless(
        ORIGINAL_EXE.is_file(),
        "original shipping exe not present on this host",
    )
    def test_probe_check_mode_replays_committed_json(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(TOOLS_REV / "p06_agent34_probe.py"),
                "--check",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checks: 46/46 passed", proc.stdout)
        self.assertIn("emulation: lookup 12/12 predicate 13/13", proc.stdout)
        self.assertIn("model_totals: 4/4 cooked_boost_flow=PASS", proc.stdout)
        self.assertIn("check: findings_match=True vectors_match=True", proc.stdout)
        self.assertIn("RESULT: PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
