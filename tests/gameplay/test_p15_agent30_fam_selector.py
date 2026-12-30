#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for the p15 agent-30 U09 Fam-skill selector helper slice.

Run from the repository root:

  python tests/gameplay/test_p15_agent30_fam_selector.py -v
  python -m unittest tests.gameplay.test_p15_agent30_fam_selector -v

The tests replay the 221 helper vectors in
``tools/gameplay/p15_agent30_fam_selector_vectors.json`` against the exact
shipping-exe model ``tools/gameplay/p15_agent30_fam_selector_model.py`` through
a small world adapter (see ``build_world`` below).  Only committed JSON and
pure-stdlib Python are read; the shipping exe is exercised separately by
``tools/gameplay/p15_agent30_fam_selector_probe.py --exe <path> --write-evidence``.
"""
from __future__ import annotations

import json
import math
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bar_rule_model as owner_model  # noqa: E402
import p15_agent30_fam_selector_model as m  # noqa: E402

VECTORS_PATH = TOOLS / "p15_agent30_fam_selector_vectors.json"
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_FN_COUNTS = {
    "fam_weight_scale": 17,
    "effective_weight": 9,
    "chance_probability": 13,
    "selector_chance": 9,
    "selector_rand_threshold": 10,
    "selector_uses_weighted": 13,
    "requirements_met": 18,
    "fam_alcohol_gate": 16,
    "item_modifier": 8,
    "pair_modifier": 7,
    "is_waived": 5,
    "disjoint_items": 10,
    "get_selector_context": 6,
    "get_game_selector": 8,
    "round_entry_clamped": 7,
    "effective_selector_index": 8,
    "change_cost_for_item": 10,
    "build_candidates": 4,
    "uniform_picker": 8,
    "weighted_picker": 16,
    "select_random_fam_skill_item": 19,
}
REL_TOL = 1e-6
ABS_TOL = 1e-6


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


VECTORS = load_json(VECTORS_PATH)


def values_equal(got, expect) -> bool:
    """Compare model output to a vector's expected JSON value.

    Floats are compared with the tolerance documented in float32_notes;
    bools are never accepted as ints or floats, and vice versa.
    """
    if expect is None or isinstance(expect, (str, bool)):
        return type(got) is type(expect) and got == expect
    if isinstance(expect, int):
        return type(got) is int and got == expect
    if isinstance(expect, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return False
        return math.isclose(float(got), expect, rel_tol=REL_TOL, abs_tol=ABS_TOL)
    if isinstance(expect, list):
        return (
            isinstance(got, list)
            and len(got) == len(expect)
            and all(values_equal(g, e) for g, e in zip(got, expect))
        )
    if isinstance(expect, dict):
        return (
            isinstance(got, dict)
            and set(got) == set(expect)
            and all(values_equal(got[k], expect[k]) for k in expect)
        )
    return got == expect


class World:
    """Adapter from a vector JSON world description to model objects.

    The JSON worlds intentionally use short, serialisable placeholders:
      * items/drinks/game_levels/rules/progresses/actors are dicts keyed by a
        short local name; item soft refs hold the local name (or a
        ``{"item": ..., "path": ...}`` partner reference).
      * ``modifiers`` lists describe item/pair entries and waivers using
        ``item`` (resolved object ref), ``key`` (fast-path key compare) or
        ``ref_item`` (lazy soft-ref resolution), matching the model's
        ``ModifierEntry`` fields.
      * a soft ref whose referenced local name is absent from the world is
        modelled as ``SoftRef(obj=None, path=name)`` i.e. an unresolved asset
        path, exactly like the shipping exe's lazy resolve returning null.
    """

    def __init__(self, name: str, spec: dict):
        self.name = name
        self.spec = spec
        self.drinks = {}
        for dname, dspec in spec.get("drinks", {}).items():
            self.drinks[dname] = m.DrinkAsset(
                drink_id=int(dspec["drink_id"]), name=dspec.get("name", dname)
            )
        self.items = {}
        for iname, ispec in spec.get("items", {}).items():
            req_drinks = []
            for dref in ispec.get("required_drinks", []):
                drink = self.drinks.get(dref)
                req_drinks.append(m.SoftRef(obj=drink, path=dref))
            self.items[iname] = m.FamSkillItem(
                uid=iname,
                key=ispec.get("key", ""),
                enabled=bool(ispec.get("enabled", True)),
                required_special_drink_count=int(
                    ispec.get("required_special_drink_count", 0)
                ),
                required_drinks=req_drinks,
                required_fam_alcohol_percent=int(
                    ispec.get("required_fam_alcohol_percent", 0)
                ),
                tags=tuple(ispec.get("tags", [])),
            )
        self.ctx = self._build_ctx(spec.get("modifiers"))
        self.owned = [
            self._build_owned(o) for o in spec.get("owned", [])
        ]
        self.game_levels = {}
        for lname, lspec in spec.get("game_levels", {}).items():
            self.game_levels[lname] = self._build_level(lname, lspec)
        self.candidate_sets = {}
        for cname, cspec in spec.get("candidate_sets", {}).items():
            self.candidate_sets[cname] = [
                m.Candidate(item=self.items[c["item"]], weight=float(c["weight"]))
                for c in cspec
            ]
        self.rules = {}
        for rname, rspec in spec.get("rules", {}).items():
            levels = []
            for lref in rspec.get("game_levels", []):
                lvl = self.game_levels.get(lref)
                levels.append(m.SoftRef(obj=lvl, path=lref))
            fallbacks = []
            for fref in rspec.get("fallback_items", []):
                item = self.items.get(fref)
                fallbacks.append(
                    m.SoftRef(obj=item, path=item.key if item is not None else fref)
                )
            self.rules[rname] = m.RuleDataAsset(
                name=rname,
                modifier_ctx=self.ctx,
                game_levels=levels,
                fallback_items=fallbacks,
            )
        self.progresses = {}
        for pname, pspec in spec.get("progresses", {}).items():
            self.progresses[pname] = self._build_progress(pname, pspec)
        self.actors = {}
        for aname, aspec in spec.get("actors", {}).items():
            self.actors[aname] = m.Actor(
                progress=(
                    self.progresses[aspec["progress"]]
                    if aspec.get("progress") is not None
                    else None
                ),
                rule_data=(
                    self.rules[aspec["rule_data"]]
                    if aspec.get("rule_data") is not None
                    else None
                ),
                cur_fam_alcohol=int(aspec.get("cur_fam_alcohol", 0)),
                max_fam_alcohol=int(aspec.get("max_fam_alcohol", 0)),
            )

    @staticmethod
    def _build_owned(o):
        if o is None:
            return None
        return m.OwnedItem(
            drink_id=int(o["drink_id"]),
            byte_30=bool(o.get("byte_30", True)),
            byte_48=bool(o.get("byte_48", True)),
            byte_49=bool(o.get("byte_49", False)),
        )

    def _modifier_entry(self, spec: dict, with_weight: bool) -> m.ModifierEntry:
        key = spec.get("key", "")
        ref = None
        if "item" in spec:
            name = spec["item"]
            obj = self.items.get(name) if name is not None else None
            ref = m.SoftRef(obj=obj, path=obj.key if obj is not None else None)
        elif "ref_item" in spec:
            name = spec["ref_item"]
            obj = self.items.get(name) if name is not None else None
            ref = m.SoftRef(obj=obj, path=obj.key if obj is not None else None)
        weight = float(spec.get("weight", 1.0)) if with_weight else 1.0
        return m.ModifierEntry(key=key, ref=ref, weight=weight)

    def _build_ctx(self, spec):
        table = m.ModifierTable()
        waivers = []
        if spec:
            table.item_entries = [
                self._modifier_entry(e, True) for e in spec.get("item", [])
            ]
            table.pair_entries = [
                self._modifier_entry(e, True) for e in spec.get("pair", [])
            ]
            waivers = [
                self._modifier_entry(e, False) for e in spec.get("waivers", [])
            ]
        return m.FamContext(table=table, waivers=waivers)

    def item_ref(self, name):
        """Selector item soft ref: name -> resolved item + key path."""
        if name is None:
            return m.SoftRef(obj=None, path=None)
        item = self.items.get(name)
        return m.SoftRef(obj=item, path=item.key if item is not None else name)

    def selector_entry_ref(self, spec: dict):
        name = spec.get("item")
        if name is not None:
            return self.item_ref(name)
        return m.SoftRef(obj=None, path=spec.get("path"))

    def combo_ref(self, value):
        """Combo primary/partner ref.

        ``None`` -> absent (obj=None, path=None); string -> resolved item with
        key path; ``{"item": ..., "path": ...}`` -> object and path are kept
        exactly, so ``{"item": "f", "path": null}`` models a cached object
        whose soft path qword is null (SoftRef.present() false).
        """
        if value is None:
            return m.SoftRef(obj=None, path=None)
        if isinstance(value, str):
            item = self.items.get(value)
            return m.SoftRef(obj=item, path=item.key if item is not None else value)
        if isinstance(value, dict):
            name = value.get("item")
            obj = self.items.get(name) if name is not None else None
            return m.SoftRef(obj=obj, path=value.get("path"))
        raise TypeError("unsupported combo ref %r" % (value,))

    def _build_level(self, name: str, spec: dict) -> m.GameLevelAsset:
        rounds = [
            m.RoundEntry(
                word_0=int(r.get("word_0", 0)),
                fam_table_level=int(r.get("fam_table_level", 0)),
                word_8=int(r.get("word_8", 0)),
                word_12=int(r.get("word_12", 0)),
            )
            for r in spec.get("rounds", [])
        ]
        items = [
            m.SelectorEntry(
                item_ref=self.selector_entry_ref(it),
                weight=float(it.get("weight", 1.0)),
                scaling_mode=int(it.get("scaling_mode", 0)),
                change_cost=int(it.get("change_cost", 0)),
            )
            for it in spec.get("items", [])
        ]
        combos = []
        for cb in spec.get("combos", []):
            if cb.get("random_pair"):
                combos.append(
                    m.ComboGroup(
                        random_pair=True,
                        weight=float(cb.get("weight", 1.0)),
                        scaling_mode=int(cb.get("scaling_mode", 0)),
                        change_cost=int(cb.get("change_cost", 0)),
                    )
                )
            else:
                combos.append(
                    m.ComboGroup(
                        random_pair=False,
                        primary_ref=self.combo_ref(cb.get("primary")),
                        partner_ref=self.combo_ref(cb.get("partner")),
                        weight=float(cb.get("weight", 1.0)),
                        scaling_mode=int(cb.get("scaling_mode", 0)),
                        change_cost=int(cb.get("change_cost", 0)),
                    )
                )
        return m.GameLevelAsset(
            name=name,
            rounds=rounds,
            items=items,
            combo_base_chance=float(spec.get("combo_base_chance", 0.0)),
            combo_cost_percent=int(spec.get("combo_cost_percent", 100)),
            combos=combos,
        )

    def _build_progress(self, name: str, spec: dict) -> m.Progress:
        rule_ref = spec.get("rule_data")
        rule = self.rules[rule_ref] if rule_ref is not None else None
        owned = [self._build_owned(o) for o in spec.get("owned", [])]
        return m.Progress(
            current_level_index=int(spec.get("current_level_index", 1)),
            current_round_index=int(spec.get("current_round_index", 0)),
            field_1dc=int(spec.get("field_1dc", 0)),
            flag_1e0=bool(spec.get("flag_1e0", False)),
            byte_254=int(spec.get("byte_254", 0)),
            rule_data=rule,
            owned=owned,
        )


_WORLD_CACHE = {}


def get_world(name: str) -> World:
    if name not in _WORLD_CACHE:
        _WORLD_CACHE[name] = World(name, VECTORS["worlds"][name])
    return _WORLD_CACHE[name]


def resolve_item(world: World, name):
    if name is None:
        return None
    return world.items[name]


def _rng_kwargs(args: dict):
    kwargs = {}
    if "rng_state" in args:
        kwargs["rng_state"] = m.RngState(int(args["rng_state"]))
    kwargs["rand_source"] = args.get("rng")
    return kwargs


def evaluate_case(case: dict):
    """Run one vector case through the model via the world adapter."""
    fn = case["fn"]
    args = case["args"]
    world_name = case.get("world")
    world = get_world(world_name) if world_name is not None else None

    if fn == "fam_weight_scale":
        return m.fam_weight_scale(args["mode"], args["cur"], args["maxv"])
    if fn == "effective_weight":
        return m.effective_weight(
            args["mode"], args["cur"], args["maxv"], args["weight"]
        )
    if fn == "chance_probability":
        return m.chance_probability(args["chance_raw"], args["cur"], args["maxv"])
    if fn == "selector_chance":
        return m.selector_chance(
            args["gate"], args["chance_raw"], args["cur"], args["maxv"]
        )
    if fn == "selector_rand_threshold":
        return m.selector_rand_threshold(args["rand15"])
    if fn == "selector_uses_weighted":
        return m.selector_uses_weighted(
            args["gate"], args["chance_raw"], args["cur"], args["maxv"],
            args["rand15"],
        )
    if fn == "requirements_met":
        return m.requirements_met(resolve_item(world, args["item"]), world.owned)
    if fn == "fam_alcohol_gate":
        return m.fam_alcohol_gate(
            resolve_item(world, args["item"]), world.owned,
            args["cur"], args["maxv"], args["waiver"],
        )
    if fn == "item_modifier":
        return m.item_modifier(world.ctx, resolve_item(world, args["item"]))
    if fn == "pair_modifier":
        return m.pair_modifier(
            world.ctx, resolve_item(world, args["a"]), resolve_item(world, args["b"])
        )
    if fn == "is_waived":
        return m.is_waived(world.ctx, resolve_item(world, args["item"]))
    if fn == "disjoint_items":
        return m.disjoint_items(
            resolve_item(world, args["a"]), resolve_item(world, args["b"])
        )
    if fn == "get_selector_context":
        pname = args["progress"]
        progress = world.progresses[pname] if pname is not None else None
        ctx = m.get_selector_context(progress)
        if ctx is m.DEFAULT_CTX:
            return "default"
        if progress is not None and progress.rule_data is not None \
                and ctx is progress.rule_data.modifier_ctx:
            return "rule"
        raise AssertionError("get_selector_context returned an unknown context")
    if fn == "get_game_selector":
        progress = world.progresses[args["progress"]]
        sel = m.get_game_selector(progress, args["one_based_index"])
        return sel.name if sel is not None else None
    if fn == "round_entry_clamped":
        sel = world.game_levels[args["selector"]]
        entry = m.round_entry_clamped(sel, args["one_based_index"])
        return [entry.word_0, entry.fam_table_level, entry.word_8, entry.word_12]
    if fn == "effective_selector_index":
        progress = world.progresses[args["progress"]]
        return m.effective_selector_index(progress)
    if fn == "change_cost_for_item":
        sname = args["selector"]
        sel = world.game_levels[sname] if sname is not None else None
        return m.change_cost_for_item(sel, resolve_item(world, args["item"]))
    if fn == "build_candidates":
        sel = world.game_levels[args["selector"]]
        candidates = m.build_candidates(
            sel, world.ctx, world.owned, args["cur"], args["maxv"]
        )
        return [
            {"item": c.item.uid, "weight": c.weight} for c in candidates
        ]
    if fn == "uniform_picker":
        candidates = [
            m.Candidate(item=world.items[c["item"]], weight=float(c["weight"]))
            for c in args["candidates"]
        ]
        kwargs = _rng_kwargs(args)
        chosen = m.uniform_picker(candidates, world.ctx, **kwargs)
        return chosen.uid if chosen is not None else None
    if fn == "weighted_picker":
        sname = args["selector"]
        sel = world.game_levels[sname] if sname is not None else None
        candidates = world.candidate_sets[args["candidates"]]
        kwargs = _rng_kwargs(args)
        wr = m.weighted_picker(
            sel, candidates, world.owned, args["cur"], args["maxv"],
            world.ctx, args["flag"], **kwargs,
        )
        return {
            "success": wr.success,
            "primary": wr.primary.uid if wr.primary is not None else None,
            "secondary": wr.secondary.uid if wr.secondary is not None else None,
            "out_int": wr.out_int,
        }
    if fn == "select_random_fam_skill_item":
        actor = world.actors[args["actor"]]
        res = m.select_random_fam_skill_item(
            actor, args["flag"], rand_source=args.get("rng")
        )
        return {
            "primary": res.primary.uid if res.primary is not None else None,
            "out_item": res.out_item.uid if res.out_item is not None else None,
            "out_bool": res.out_bool,
            "out_int": res.out_int,
            "path": res.path,
        }
    raise KeyError("unknown vector function %r" % (fn,))


class VectorMetadataTests(unittest.TestCase):
    def test_vector_file_metadata(self):
        self.assertEqual(
            VECTORS["schema"], "p15-agent30-fam-selector-vectors-v1"
        )
        self.assertEqual(VECTORS["task"], "p15")
        self.assertEqual(VECTORS["agent"], 30)
        self.assertEqual(VECTORS["exe_sha256"], EXPECTED_EXE_SHA256)
        self.assertEqual(VECTORS["count"], len(VECTORS["cases"]))
        self.assertEqual(len(VECTORS["cases"]), 221)
        ids = [c["id"] for c in VECTORS["cases"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, ["H%03d" % i for i in range(1, 222)])
        counts = {}
        for c in VECTORS["cases"]:
            counts[c["fn"]] = counts.get(c["fn"], 0) + 1
            self.assertIn("note", c)
            self.assertTrue(c["note"])
            if "world" in c:
                self.assertIn(c["world"], VECTORS["worlds"])
        self.assertEqual(counts, EXPECTED_FN_COUNTS)
        self.assertEqual(sum(counts.values()), 221)

    def test_no_nan_or_infinity_in_vectors(self):
        text = VECTORS_PATH.read_text(encoding="utf-8")
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)


class VectorReplayTests(unittest.TestCase):
    def test_all_221_helper_vectors_pass(self):
        counts = {}
        for case in VECTORS["cases"]:
            got = evaluate_case(case)
            counts[case["fn"]] = counts.get(case["fn"], 0) + 1
            self.assertTrue(
                values_equal(got, case["expect"]),
                "%s %s(%r) -> %r, expected %r (note: %s)"
                % (
                    case["id"], case["fn"], case["args"], got,
                    case["expect"], case["note"],
                ),
            )
        self.assertEqual(counts, EXPECTED_FN_COUNTS)

    def test_h143_unresolved_level_vector(self):
        case = next(c for c in VECTORS["cases"] if c["id"] == "H143")
        self.assertEqual(case["fn"], "get_game_selector")
        self.assertEqual(case["args"], {"progress": "p_mid", "one_based_index": 2})
        self.assertIsNone(case["expect"])
        world = get_world("context")
        progress = world.progresses["p_mid"]
        self.assertEqual(progress.rule_data.game_levels[1].path, "lv_combos")
        self.assertIsNone(progress.rule_data.game_levels[1].resolve())
        self.assertIsNone(evaluate_case(case))

    def test_worlds_match_model_shape(self):
        # Sanity-check the adapter reaches every world and all world-local refs.
        for wname, spec in VECTORS["worlds"].items():
            world = get_world(wname)
            self.assertEqual(set(world.items), set(spec.get("items", {})))
            self.assertEqual(set(world.rules), set(spec.get("rules", {})))
            self.assertEqual(set(world.progresses), set(spec.get("progresses", {})))
            self.assertEqual(set(world.actors), set(spec.get("actors", {})))

    def test_values_equal_is_strict_on_types(self):
        self.assertTrue(values_equal(True, True))
        self.assertFalse(values_equal(1, True))
        self.assertFalse(values_equal(True, 1))
        self.assertTrue(values_equal(0.5, 0.5000001))
        self.assertFalse(values_equal(0.5, 0.51))
        self.assertTrue(values_equal({"a": 1.0, "b": None}, {"b": None, "a": 1.0}))
        self.assertFalse(values_equal({"a": 1.0}, {"a": 1.0, "b": None}))


class OwnerCompatibilityTests(unittest.TestCase):
    """Cross-check the shared U09 primitives against the owner model."""

    def test_owner_primitive_parity(self):
        overflow_cases = []
        for case in VECTORS["cases"]:
            fn = case["fn"]
            a = case["args"]
            if fn == "fam_weight_scale":
                got = m.fam_weight_scale(a["mode"], a["cur"], a["maxv"])
                owner = owner_model.fam_weight_scale(
                    int(a["mode"]) & 0xFF, a["cur"], a["maxv"]
                )
            elif fn == "effective_weight":
                got = m.effective_weight(
                    a["mode"], a["cur"], a["maxv"], a["weight"]
                )
                try:
                    owner = owner_model.effective_weight(
                        a["mode"], a["cur"], a["maxv"], a["weight"]
                    )
                except OverflowError:
                    overflow_cases.append(case["id"])
                    continue
            elif fn == "selector_chance":
                got = m.selector_chance(
                    a["gate"], a["chance_raw"], a["cur"], a["maxv"]
                )
                owner = owner_model.selector_chance(
                    a["gate"], a["chance_raw"], a["cur"], a["maxv"]
                )
            elif fn == "selector_uses_weighted":
                got = m.selector_uses_weighted(
                    a["gate"], a["chance_raw"], a["cur"], a["maxv"],
                    a["rand15"],
                )
                owner = owner_model.selector_uses_weighted(
                    a["gate"], a["chance_raw"], a["cur"], a["maxv"],
                    a["rand15"],
                )
            else:
                continue
            self.assertTrue(
                values_equal(got, owner),
                "%s %s owner parity mismatch: agent30=%r owner=%r"
                % (case["id"], fn, got, owner),
            )
        # Owner bar_rule_model.f32 does not model binary32 overflow to +/-inf;
        # H024 (weight 3e38 * scale 2.0 -> +inf -> non-finite -> 0.0) is the
        # only vector where it raises instead of returning the exe's 0.0.
        self.assertEqual(overflow_cases, ["H024"])

    def test_owner_f32_overflow_limitation(self):
        case = next(c for c in VECTORS["cases"] if c["id"] == "H024")
        a = case["args"]
        self.assertEqual(
            m.effective_weight(a["mode"], a["cur"], a["maxv"], a["weight"]),
            0.0,
        )
        with self.assertRaises(OverflowError):
            owner_model.effective_weight(
                a["mode"], a["cur"], a["maxv"], a["weight"]
            )


class ProbeEvidenceTests(unittest.TestCase):
    """Offline structural checks + tamper rejection for the U09 evidence JSON,
    plus optional shipping-exe byte verification when the exe is present."""

    @classmethod
    def setUpClass(cls):
        import p15_agent30_fam_selector_probe as probe

        cls.probe = probe
        cls.evidence_path = (
            REPO_ROOT / "analysis" / "gameplay"
            / "p15_agent30_fam_selector_evidence.json"
        )
        cls.evidence = json.loads(cls.evidence_path.read_text(encoding="utf-8"))

    def test_evidence_file_schema_and_counts(self):
        ev = self.evidence
        self.assertEqual(ev["schema"], "p15-agent30-fam-selector-evidence-v1")
        self.assertEqual(ev["task"], "p15")
        self.assertEqual(ev["agent"], 30)
        self.assertEqual(ev["exe"]["sha256"], EXPECTED_EXE_SHA256)
        self.assertEqual(ev["exe"]["size"], 151393064)
        self.assertEqual(ev["exe"]["image_base"], "0x140000000")
        self.assertEqual(len(ev["functions"]), 21)
        self.assertEqual(len(ev["instructions"]), 354)
        self.assertEqual(ev["counts"]["instructions_with_rip_target"], 30)
        self.assertEqual(len(ev["constants"]), 5)
        self.assertEqual(len(ev["strings"]), 13)
        self.assertEqual(len(ev["static_objects"]), 4)
        self.assertEqual(len(ev["imports"]), 2)
        self.assertEqual(ev["enum"]["values"], {
            "0": "None",
            "1": "FamAlcoholRatio",
            "2": "FamAlcoholHalfDouble",
            "3": "EBCS_MAX",
        })

    def test_evidence_structure_matches_embedded_specs(self):
        self.probe.verify_evidence_structure(self.evidence)

    def test_evidence_tamper_rejection(self):
        total, failures = self.probe.run_tamper_checks(self.evidence)
        self.assertGreaterEqual(total, 20)
        self.assertEqual(failures, [])

    def test_model_constants_match_evidence_constants(self):
        def bits(x):
            return struct.unpack("<I", struct.pack("<f", x))[0]

        by_va = {c["va"]: c for c in self.evidence["constants"]}
        one = by_va["0x146926338"]
        self.assertEqual(one["bits"], hex(bits(m.F32_ONE)))
        self.assertEqual(one["value"], 1.0)
        two = by_va["0x146952df8"]
        self.assertEqual(two["bits"], hex(bits(m.F32_TWO)))
        self.assertEqual(two["value"], 2.0)
        inv = by_va["0x146952cb4"]
        self.assertEqual(inv["bits"], hex(bits(m.F32_INV_32768)))
        self.assertEqual(inv["value"], m.F32_INV_32768)
        self.assertEqual(by_va["0x146952d78"]["value"], m.F64_0_01)
        self.assertEqual(by_va["0x14695a190"]["value"], m.F64_I32_MAX)

    def test_shipping_exe_bytes_if_present(self):
        import os

        exe = Path(os.environ.get(
            "P15_AGENT30_EXE",
            r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
            r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        ))
        if not exe.exists():
            self.skipTest("shipping exe not present on this host")
        pe = self.probe.PEImage(exe)
        self.assertEqual(pe.sha256, EXPECTED_EXE_SHA256)
        self.assertEqual(pe.size, 151393064)
        counts = self.probe.verify_evidence_exe(self.evidence, pe)
        self.assertEqual(counts["functions"], 21)
        self.assertEqual(counts["instructions"], 354)
        self.assertEqual(counts["rip_targets"], 30)
        self.assertEqual(counts["constants"], 5)
        self.assertEqual(counts["strings"], 13)
        self.assertEqual(counts["static_objects"], 4)
        self.assertEqual(counts["imports"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
