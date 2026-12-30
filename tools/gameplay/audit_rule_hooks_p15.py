#!/usr/bin/env python3
"""p15 helper audit: RuleHooks vs p04/p05 evidence + bar_rules_data.inc drift.

Read-only audit (report only; touches no owner files). Verifies:

1. RuleHooks seam structure: RuleHooks fields == ActiveBlocked hook_registry
   entries, every active hook has a call site in bar_rules.cpp, removed hooks
   are absent from RuleHooks, and every active hook's unit is listed in
   unresolved_mechanics() with a non-resolved p04 status.
2. Hook -> p04 unit evidence crosswalk (status, residual unresolved list,
   vector count) plus p05 state-machine interaction scan.
3. Generator/data drift: gen_bar_rules_data.build() == committed
   src/gameplay/bar_rules_data.inc, header source hashes match, and semantic
   cross-checks against p04 typed DA_SkillItemV2 rank maps (U15/U22 and the
   extra_skill_item_findings), U01 strong/weak drinks, U23 cumulative XP,
   main_game_rule fields, and the separate legacy data/gameplay/bar_rules.json.
4. p04/p05 resolved helper wiring: which exported free functions are actually
   called by bar_rules.cpp production code vs unit-test-only (UNWIRED).

Exit codes: 0 structural checks pass (drift warnings are printed), 1 any
structural FAIL, or any drift WARN with --strict.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BAR_CPP = ROOT / "src" / "gameplay" / "bar_rules.cpp"
BAR_H = ROOT / "src" / "gameplay" / "bar_rules.h"
INC = ROOT / "src" / "gameplay" / "bar_rules_data.inc"
GEN = ROOT / "tools" / "gameplay" / "gen_bar_rules_data.py"
UNITS = ROOT / "tools" / "gameplay" / "bar_rules_units.json"
RECOVERED = ROOT / "analysis" / "gameplay" / "bar_rules_recovered.json"
VECTORS = ROOT / "analysis" / "gameplay" / "bar_rule_vectors.json"
BLUEPRINTS = ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
P05 = ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
LEGACY_DATA = ROOT / "data" / "gameplay" / "bar_rules.json"
DATA_INDEX = ROOT / "data" / "gameplay" / "index.json"

# Canonical p04 EffectClass names for typed BP_SkillEffect_* classes.
EFFECT_CLASSES = {
    "BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C": "CheckGlassAlcohol",
    "BP_SkillEffect_SelectGlassTwice_C": "SelectGlassTwice",
    "BP_SkillEffect_ReduceAlcoholResultRandom_C": "ReduceAlcoholResultRandom",
    "BP_SkillEffect_AddAlcoholToPlayer_C": "AddAlcoholToPlayer",
    "BP_SkillEffect_AddAlcoholMax_C": "AddAlcoholMax",
    "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C": "MultiplyAlcohol",
    "BP_SkillEffect_SelectGlassTwice_Fam_C": "SelectGlassTwiceFam",
    "BP_SkillEffect_RemoveGlass_C": "RemoveGlass",
    "BP_SkillEffect_AddDrawCard_C": "AddDrawCard",
    "BP_SkillEffect_AddDrawCardByAlcoh_C": "AddDrawCardByAlcohol",
    "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C": "ChangeDrinkCoinFlip",
    "BP_SkillEffect_GiveDeltaAlcohol_C": "GiveDeltaAlcohol",
    "BP_SkillEffect_ClearCards_C": "ClearCards",
    "BP_SkillEffect_ChangeOtherCardRandom_C": "ChangeOtherCardRandom",
    "BP_SkillEffect_OffsetAlcoholResult_C": "OffsetAlcoholResult",
}

# Minimum evidence-based expectation for every active hook. Used only to catch
# accidental promotion to resolved without evidence; each entry cites p04.
HOOK_UNIT = {
    "fam_alcohol_percent_condition": "U02",
    "resolve_transform": "U03",
    "fam_activation_halve": "U04",
    "resolve_alcohol_delta": "U05",
    "evaluate_bust": "U06",
    "effective_rank_thresholds": "U07",
    "draw_weight": "U08",
    "fam_rule_weight": "U09",
    "resolve_base_abv": "U10",
    "fam_rule_trigger": "U12",
    "sample_drinks": "U14",
}

failures: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL: {msg}")


def warn(msg: str) -> None:
    warnings.append(msg)
    print(f"WARN: {msg}")


def ok(msg: str) -> None:
    print(f"PASS: {msg}")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# 1. RuleHooks seam structure
# ---------------------------------------------------------------------------

def parse_rule_hooks_fields(header: str) -> list[str]:
    m = re.search(r"struct RuleHooks \{(.*?)\n\};", header, re.S)
    if not m:
        fail("RuleHooks struct not found in bar_rules.h")
        return []
    body = m.group(1)
    fields = []
    for fm in re.finditer(r"std::function<[^;]*?>[^;]*?\b(\w+)\s*;", body):
        fields.append(fm.group(1))
    return fields


def parse_hook_registry(cpp: str) -> list[dict]:
    start = cpp.find("const std::vector<HookBinding>& hook_registry()")
    if start < 0:
        fail("hook_registry() not found")
        return []
    end = cpp.find("return table;", start)
    seg = cpp[start:end]
    entries = []
    # Notes may span multiple adjacent C++ string literals (implicit
    # concatenation), so capture the entry body up to the closing "}," and
    # join every string literal it contains.
    pat = re.compile(
        r'\{\s*"(\w+)",\s*"([^"]*)",\s*"([^"]*)",\s*HookStatus::(\w+),(.*?)\},',
        re.S,
    )
    for m in pat.finditer(seg):
        body = m.group(5)
        lits = re.findall(r'"((?:[^"\\]|\\.)*)"', body)
        entries.append(
            {
                "hook": m.group(1),
                "evidence_key": m.group(2),
                "unit": m.group(3),
                "status": m.group(4),
                "note": re.sub(r"\s+", " ", "".join(lits)).strip(),
            }
        )
    return entries


def parse_unresolved_ids(cpp: str) -> list[str]:
    start = cpp.find("const std::vector<UnresolvedMechanic>& unresolved_mechanics()")
    if start < 0:
        fail("unresolved_mechanics() not found")
        return []
    end = cpp.find("return table;", start)
    seg = cpp[start:end]
    return re.findall(r'\{\s*"(U\d+)"\s*,', seg)


def audit_hook_structure(cpp: str, header: str) -> tuple[list[str], list[dict], list[str]]:
    fields = parse_rule_hooks_fields(header)
    registry = parse_hook_registry(cpp)
    unresolved_ids = parse_unresolved_ids(cpp)
    print(f"INFO: RuleHooks fields={len(fields)} hook_registry entries={len(registry)} "
          f"unresolved_mechanics={len(unresolved_ids)}")

    active = [e for e in registry if e["status"] == "ActiveBlocked"]
    removed = [e for e in registry if e["status"] == "RemovedProven"]
    active_names = [e["hook"] for e in active]
    removed_names = [e["hook"] for e in removed]

    if sorted(fields) == sorted(active_names):
        ok(f"RuleHooks fields == ActiveBlocked hooks ({len(active)}: {', '.join(active_names)})")
    else:
        fail(f"RuleHooks fields != ActiveBlocked hooks: fields={sorted(fields)} active={sorted(active_names)}")

    leaked = sorted(set(removed_names) & set(fields))
    if leaked:
        fail(f"RemovedProven hooks still present in RuleHooks: {leaked}")
    else:
        ok(f"RemovedProven hooks absent from RuleHooks ({len(removed)}: {', '.join(removed_names)})")

    # Call sites: `hooks.<name>` in bar_rules.cpp.
    cpp_lines = cpp.splitlines()
    call_lines: dict[str, list[int]] = {}
    for i, line in enumerate(cpp_lines, 1):
        for hm in re.finditer(r"hooks\.(\w+)", line):
            call_lines.setdefault(hm.group(1), []).append(i)
    for e in active:
        lines = call_lines.get(e["hook"], [])
        if not lines:
            fail(f"active hook {e['hook']} has no `hooks.<name>` call site in bar_rules.cpp")
        else:
            print(f"  hook {e['hook']:30s} unit={e['unit']:3s} call_lines={lines}")

    # Every ActiveBlocked unit must be present in unresolved_mechanics().
    for e in active:
        if e["unit"] not in unresolved_ids:
            fail(f"active hook {e['hook']} unit {e['unit']} missing from unresolved_mechanics()")
    if all(e["unit"] in unresolved_ids for e in active):
        ok("all 11 ActiveBlocked hook units present in unresolved_mechanics()")

    # Every active hook must name an evidence key that exists in evidence_table().
    for e in active:
        if e["evidence_key"] and f'"{e["evidence_key"]}"' not in cpp:
            fail(f"active hook {e['hook']} evidence key {e['evidence_key']} not found in cpp")
    ok("active hook evidence keys all exist in bar_rules.cpp")

    unexpected = [e["hook"] for e in active if HOOK_UNIT.get(e["hook"]) != e["unit"]]
    if unexpected:
        fail(f"active hook unit mapping changed vs audited baseline: {unexpected}")
    else:
        ok("active hook -> p04 unit mapping matches audited baseline")
    return fields, registry, unresolved_ids


# ---------------------------------------------------------------------------
# 2. Hook vs p04/p05 evidence
# ---------------------------------------------------------------------------

def audit_hook_evidence(registry: list[dict]) -> None:
    units_doc = load_json(UNITS)
    units = {u["id"]: u for u in units_doc["units"]}
    vectors = load_json(VECTORS)
    by_unit = vectors["counts"]["by_unit"]
    recovered = load_json(RECOVERED)
    rec_summary = recovered.get("summary", {})

    print("\n== Hook vs p04/p05 evidence ==")
    status_counts: dict[str, int] = {}
    for e in registry:
        if e["status"] != "ActiveBlocked":
            continue
        u = units.get(e["unit"])
        if u is None:
            fail(f"p04 unit {e['unit']} missing from bar_rules_units.json")
            continue
        status = u["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
        if status == "resolved":
            fail(f"active hook {e['hook']} maps to RESOLVED p04 unit {e['unit']}")
        print(f"  {e['hook']:30s} {e['unit']:3s} p04={status:7s} vectors={by_unit.get(e['unit'], 0):3d} "
              f"evidence={e['evidence_key']}")
        for item in u.get("unresolved", []):
            print(f"      unresolved: {item}")
    print(f"INFO: active hook unit statuses: {status_counts} "
          f"(resolved p04 units: {rec_summary.get('resolved_units')})")

    # p04 extra_skill_item_findings (typed rank maps) presence check.
    extra = units_doc.get("extra_skill_item_findings", [])
    item_findings = [x for x in extra if isinstance(x, dict) and "item_id" in x]
    protocol_findings = [x for x in extra if isinstance(x, dict) and "id" in x]
    print(f"INFO: p04 extra_skill_item_findings: {len(item_findings)} item rank maps "
          f"({[x['asset'] for x in item_findings]}), {len(protocol_findings)} protocol finding(s)")

    # p05: does it resolve any of the 11 hook residuals? Scan for hook/unit terms.
    p05 = load_json(P05)
    p05_text = json.dumps(p05)
    hits = []
    for kw in ("fam_alcohol_percent_condition", "resolve_transform", "fam_activation_halve",
               "resolve_alcohol_delta", "evaluate_bust", "effective_rank_thresholds",
               "draw_weight", "fam_rule_weight", "resolve_base_abv", "fam_rule_trigger",
               "sample_drinks", "RequiredFamAlcoholPercent", "bAlcoholFollowsBartender",
               "HandCountDrawDecay", "FamSkillComboWeightMultipliers"):
        c = p05_text.count(kw)
        if c:
            hits.append((kw, c))
    print(f"INFO: p05 questions statuses: "
          f"{ {k: v.get('status') for k, v in p05.get('questions', {}).items()} }")
    print(f"INFO: p05 mentions of hook names/units evidence terms: "
          f"{hits if hits else 'none'}")

    # Confirm the one p05 call site adjacent to U12 (ResetFamRuleGauge).
    t12 = next((t for t in p05.get("transitions", []) if t.get("id") == "T12"), None)
    if t12:
        actions = t12.get("actions", [])
        has_reset = any("ResetFamRuleGauge" in str(a) for a in actions)
        print(f"INFO: p05 T12 actions={actions} ResetFamRuleGauge_call_site={has_reset}")
        if has_reset:
            ok("p05 T12 confirms ResetFamRuleGauge call site in SuggestChangeRules fast path "
               "(caller only; gauge_reset formula itself recovered by p04 U12)")
    else:
        warn("p05 T12 transition missing")

    # Structural check: all p04 partial/blocked hooks remain evidence-backed.
    for e in registry:
        if e["status"] != "ActiveBlocked":
            continue
        u = units.get(e["unit"], {})
        if u.get("status") not in ("partial", "blocked"):
            fail(f"hook {e['hook']} unit {e['unit']} status is {u.get('status')}")
    ok("all 11 active hooks map to p04 partial/blocked units with explicit residual probes")


# ---------------------------------------------------------------------------
# 3. Generator + generated inc drift
# ---------------------------------------------------------------------------

def load_generator():
    spec = importlib.util.spec_from_file_location("gen_bar_rules_data", GEN)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def parse_blocks(inc_text: str, start_marker: str, end_marker: str, split_marker: str) -> list[str]:
    start = inc_text.find(start_marker)
    end = inc_text.find(end_marker, start + 1)
    if start < 0 or end < 0:
        fail(f"markers not found in inc: {start_marker!r} .. {end_marker!r}")
        return []
    seg = inc_text[start:end]
    return seg.split(split_marker)[1:]


def parse_inc_skills(inc_text: str) -> dict[int, dict]:
    blocks = parse_blocks(inc_text, "// ---- Skill items", "// ---- Fam rules", "  {\n    SkillItemDef s;")
    out: dict[int, dict] = {}
    for block in blocks:
        sid_m = re.search(r"s\.skill_id = (\d+);", block)
        if not sid_m:
            continue
        sid = int(sid_m.group(1))
        entry: dict = {
            "skill_id": sid,
            "kind": re.search(r"s\.kind = SkillKind::(\w+);", block).group(1),
            "random_draw_rate": int(re.search(r"s\.random_draw_rate = (-?\d+);", block).group(1)),
            "has_hand_count_decay": "s.has_hand_count_decay = true;" in block,
            "hand_count_decay": float(re.search(r"s\.hand_count_decay = ([^;]+);", block).group(1)),
            "rank_required_alcohol": [
                int(x) for x in re.search(r"s\.rank_required_alcohol = \{([^}]*)\};", block).group(1).split(",") if x.strip()
            ],
            "mode": re.search(r"s\.rank_mode = RankAlcoholMode::(\w+);", block).group(1),
            "referenced": [
                int(x) for x in re.search(r"s\.referenced_skill_items = \{([^}]*)\};", block).group(1).split(",") if x.strip()
            ],
            "ranks": [],
        }
        rank_parts = block.split("    {\n      SkillRankDef r;")[1:]
        for rp in rank_parts:
            rm = re.search(r"r\.rank = (\d+);", rp)
            if not rm:
                continue
            effects = []
            for em in re.finditer(
                r"e\.effect = EffectClass::(\w+);\s*"
                r'e\.class_name = "([^"]*)";\s*'
                r"e\.param = (-?\d+);\s*"
                r"e\.param2 = (-?\d+);\s*"
                r"e\.has_param = (true|false);",
                rp,
            ):
                effects.append(
                    {
                        "effect": em.group(1),
                        "class_name": em.group(2),
                        "param": int(em.group(3)),
                        "param2": int(em.group(4)),
                        "has_param": em.group(5) == "true",
                    }
                )
            entry["ranks"].append({"rank": int(rm.group(1)), "effects": effects})
        # Legacy duplicate ids (6/7/8) appear a second time; keep the non-legacy item.
        if sid in out:
            if out[sid]["kind"] != "Legacy":
                continue
            if entry["kind"] == "Legacy":
                continue
        out[sid] = entry
    return out


def audit_generator(inc_bytes: bytes, inc_text: str) -> None:
    print("\n== Generator / bar_rules_data.inc drift ==")
    gen = load_generator()
    built = gen.build().encode("utf-8")
    committed_sha = sha256_bytes(inc_bytes)
    built_sha = sha256_bytes(built)
    print(f"INFO: committed inc {len(inc_bytes)} bytes sha256={committed_sha}")
    print(f"INFO: generator build {len(built)} bytes sha256={built_sha}")
    if inc_bytes == built:
        ok("generator build() is byte-identical to committed src/gameplay/bar_rules_data.inc")
    else:
        fail("generator build() differs from committed bar_rules_data.inc")

    header_sources = re.findall(r"//   ([0-9a-f]{64})  (\S+)", inc_text)
    if not header_sources:
        fail("no source hashes found in bar_rules_data.inc header")
    for digest, rel in header_sources:
        p = ROOT / rel
        if not p.exists():
            fail(f"generator source missing: {rel}")
            continue
        actual = sha256_bytes(p.read_bytes())
        if actual != digest:
            fail(f"source hash drift: {rel} header={digest[:12]} actual={actual[:12]}")
    if len(header_sources) == 9 and all(
        (ROOT / rel).exists() and sha256_bytes((ROOT / rel).read_bytes()) == digest
        for digest, rel in header_sources
    ):
        ok(f"all {len(header_sources)} generator source hashes in inc header match current files")

    # --- Typed rank maps vs generated inc (p04 da_rank_maps) ---
    bp = load_json(BLUEPRINTS)
    da_maps = bp.get("da_rank_maps", {})
    inc_skills = parse_inc_skills(inc_text)
    print(f"INFO: parsed {len(inc_skills)} non-legacy skill items from inc; "
          f"{len(da_maps)} typed DA_SkillItemV2 rank maps in p04 blueprints")

    # Required effect classes per typed map (proves class coverage).
    mismatches = 0
    checked_effects = 0
    for asset_name, entry in sorted(da_maps.items()):
        sid = int(asset_name.rsplit("_", 1)[-1])
        skill = inc_skills.get(sid)
        if not skill:
            fail(f"typed rank map {asset_name} missing from inc skill_items")
            continue
        typed_ranks = sorted(entry["ranks"], key=lambda r: r["rank"])
        if len(typed_ranks) != len(skill["ranks"]):
            fail(f"{asset_name}: rank count typed={len(typed_ranks)} inc={len(skill['ranks'])}")
        typed_refs: set[int] = set()
        for tr in typed_ranks:
            rank = int(tr["rank"])
            ir = next((r for r in skill["ranks"] if r["rank"] == rank), None)
            if ir is None:
                fail(f"{asset_name} rank {rank} missing in inc")
                continue
            typed_classes = []
            for te in tr["effects"]:
                cls = te["class"]
                effect_name = EFFECT_CLASSES.get(cls)
                if effect_name is None:
                    fail(f"{asset_name} unknown typed effect class {cls}")
                    continue
                typed_classes.append(effect_name)
                ie = next((x for x in ir["effects"] if x["effect"] == effect_name), None)
                if ie is None:
                    fail(f"{asset_name} rank {rank}: effect {effect_name} missing in inc")
                    continue
                props = te.get("properties") or {}
                checked_effects += 1
                # Capture typed asset refs for union check.
                for k, v in props.items():
                    if "Skill Item Data Asset" in k and isinstance(v, str):
                        typed_refs.add(int(v.rsplit("_", 1)[-1]))
                if "Additional Skill Item Data Assets" in props:
                    for it in props["Additional Skill Item Data Assets"].get("items", []):
                        typed_refs.add(int(it.rsplit("_", 1)[-1]))
                if "ReplacementSkillItems" in props:
                    for it in props["ReplacementSkillItems"].get("items", []):
                        typed_refs.add(int(it.rsplit("_", 1)[-1]))
                # Compare payload semantics.
                if effect_name == "CheckGlassAlcohol":
                    exp = int(props.get("RandomAdditionlalChance", 0))
                    if ie["param"] != exp:
                        mismatches += 1
                        fail(f"{asset_name} rank {rank} CheckGlassAlcohol param inc={ie['param']} typed={exp}")
                elif effect_name == "ReduceAlcoholResultRandom":
                    exp = int(props.get("RandomPercent", 0))
                    if ie["param"] != exp:
                        mismatches += 1
                        fail(f"{asset_name} rank {rank} ReduceAlcoholResultRandom inc={ie['param']} typed={exp}")
                elif effect_name in ("AddAlcoholToPlayer", "AddAlcoholMax"):
                    exp = int(props.get("Value", 0))
                    if ie["param"] != exp:
                        mismatches += 1
                        fail(f"{asset_name} rank {rank} {effect_name} inc={ie['param']} typed={exp}")
                elif effect_name == "SelectGlassTwiceFam":
                    exp = int(props.get("RandomPercent", 0))
                    if ie["param"] != exp:
                        mismatches += 1
                        fail(f"{asset_name} rank {rank} SelectGlassTwiceFam inc={ie['param']} typed={exp}")
                elif effect_name == "AddDrawCard":
                    exp_chance = int(props.get("RandomPercent", 0))
                    exp_count = int((props.get("Additional Skill Item Data Assets") or {}).get("count", 0))
                    if ie["param"] != exp_chance or ie["param2"] != exp_count:
                        mismatches += 1
                        fail(f"{asset_name} rank {rank} AddDrawCard inc={ie['param']}/{ie['param2']} typed={exp_chance}/{exp_count}")
                elif effect_name == "MultiplyAlcohol":
                    # U22: rank0 omits override and inherits CDO Multiply=2; ranks 1..3 explicit 3/4/5.
                    exp = 2 if rank == 0 and "Multiply" not in props else int(props.get("Multiply", 0))
                    if ie["param"] != exp:
                        warn(f"SEMANTIC DRIFT {asset_name} rank {rank} MultiplyAlcohol inc_param={ie['param']} "
                             f"effective_typed={exp} (rank0 omits override -> BP CDO Multiply=2; "
                             f"runtime masks via multiply_alcohol_rank_multiplier(rank))")
                        mismatches += 1
                elif effect_name == "ChangeDrinkCoinFlip":
                    exp = 100 if rank == 0 and "RotateSpeedPercent" not in props else int(props.get("RotateSpeedPercent", 0))
                    if ie["param"] != exp:
                        warn(f"SEMANTIC DRIFT {asset_name} rank {rank} ChangeDrinkCoinFlip inc_param={ie['param']} "
                             f"effective_typed={exp} (rank0 omits override -> BP CDO RotateSpeedPercent=100; "
                             f"runtime masks via coinflip_rotate_speed_percent(rank))")
                        mismatches += 1
                elif effect_name == "AddDrawCardByAlcohol":
                    ref = props.get("Additional Skill Item Data Asset", "")
                    exp_tier = int(ref.rsplit("_", 1)[-1]) - 100 if ref else 0
                    # Generator stores raw payload int32@0 (-1..-4); runtime maps -param -> 100+tier.
                    # Flag every rank: the inc carries only the encoded negative tier, not the
                    # per-rank typed asset reference (referenced_skill_items is a union).
                    if ie["param"] == -exp_tier:
                        warn(f"SEMANTIC DRIFT {asset_name} rank {rank} AddDrawCardByAlcohol inc_param={ie['param']} "
                             f"typed_asset=DA_SkillItemV2_010{exp_tier} (inc encodes tier as -N, no per-rank "
                             f"asset ref; runtime derives 100+(-param))")
                        mismatches += 1
                    else:
                        warn(f"SEMANTIC DRIFT {asset_name} rank {rank} AddDrawCardByAlcohol inc_param={ie['param']} "
                             f"typed_asset_tier={exp_tier} (encoded -param != -tier; runtime would derive "
                             f"{100 - ie['param']})")
                        mismatches += 1
                elif effect_name == "ClearCards":
                    refs = props.get("ReplacementSkillItems") or {}
                    exp_count = int(refs.get("count", 0))
                    if ie["param"] != exp_count:
                        warn(f"SEMANTIC DRIFT {asset_name} rank {rank} ClearCards inc_param={ie['param']} "
                             f"typed_replacement_count={exp_count} (p04 U15: raw payload count differs from typed "
                             f"ReplacementSkillItems; runtime masks via clear_cards_replacement_count(rank))")
                        mismatches += 1
            inc_classes = [x["effect"] for x in ir["effects"]]
            if sorted(typed_classes) != sorted(inc_classes):
                fail(f"{asset_name} rank {rank} effect class set inc={inc_classes} typed={typed_classes}")
        if typed_refs and sorted(typed_refs) != sorted(skill["referenced"]):
            fail(f"{asset_name} referenced_skill_items inc={skill['referenced']} typed_union={sorted(typed_refs)}")
    print(f"INFO: typed rank-map effects checked={checked_effects}; mismatches={mismatches}")
    if mismatches == 0:
        ok("generated inc effect classes/params match all 9 typed DA_SkillItemV2 rank maps")
    else:
        print(f"INFO: {mismatches} typed rank-map vs generated raw-param mismatch(es) classified as semantic drift above")

    # --- U01 drinks cross-check ---
    drink_blocks = parse_blocks(inc_text, "// ---- Drinks", "// ---- Skill items", "  {\n    DrinkDef d;")
    drinks = {}
    for b in drink_blocks:
        did_m = re.search(r"d\.drink_id = (\d+);", b)
        if not did_m:
            continue
        did = int(did_m.group(1))
        drinks[did] = {
            "alcohol": int(re.search(r"d\.alcohol = (-?\d+);", b).group(1)),
            "tp": int(re.search(r"d\.tp = (-?\d+);", b).group(1)),
            "draw_only": "d.draw_only_by_transform = true;" in b,
            "ignore_per_glass": "d.ignore_per_glass_alcohol_effects = true;" in b,
            "is_special": "d.is_special = true;" in b,
            "follows_bartender": "d.alcohol_follows_bartender = true;" in b,
        }
    extracted_drinks = load_json(ROOT / "analysis/gameplay/extracted/data/drinks.json")
    if len(drinks) == len(extracted_drinks["assets"]) == 12:
        ok(f"drinks count matches typed data ({len(drinks)})")
    else:
        fail(f"drinks count inc={len(drinks)} typed={len(extracted_drinks['assets'])}")
    strong = sorted(d for d, v in drinks.items() if v["alcohol"] >= 4)
    weak = sorted(d for d, v in drinks.items() if v["alcohol"] < 4)
    cross = load_json(RECOVERED)["data_crosschecks"]["U01_drinks"]
    exp_strong = sorted(int(x.rsplit("_", 1)[-1]) for x in cross["strong"])
    exp_weak = sorted(int(x.rsplit("_", 1)[-1]) for x in cross["weak"])
    if strong == exp_strong and weak == exp_weak:
        ok(f"U01 strong/weak split matches p04 (Alcohol>=4): strong={strong} weak={weak}")
    else:
        fail(f"U01 split drift inc strong={strong} weak={weak} expected strong={exp_strong} weak={exp_weak}")
    if drinks.get(120, {}).get("follows_bartender") and drinks.get(120, {}).get("draw_only") and drinks.get(120, {}).get("is_special"):
        ok("drink 0120 Astaquila flags follow bartender/draw-only/special present")
    else:
        fail(f"drink 0120 flags unexpected: {drinks.get(120)}")

    # --- U23 level table cross-check ---
    level_blocks = parse_blocks(inc_text, "// ---- DT_PlayerLevelStatus", "// ---- Key items", "  {\n    LevelRowDef l;")
    rows = []
    for b in level_blocks:
        rows.append(
            {
                "level": int(re.search(r"l\.level = (\d+);", b).group(1)),
                "xp": int(re.search(r"l\.xp_to_this_level = (-?\d+);", b).group(1)),
                "xp_hard": int(re.search(r"l\.xp_to_this_level_hard = (-?\d+);", b).group(1)),
            }
        )
    rows.sort(key=lambda r: r["level"])
    cum_n = []
    cum_h = []
    acc_n = acc_h = 0
    for r in rows:
        acc_n += r["xp"]
        acc_h += r["xp_hard"]
        cum_n.append(acc_n)
        cum_h.append(acc_h)
    lv = load_json(RECOVERED)["data_crosschecks"]["U23_player_level_table"]
    if len(rows) == lv["rows"] == 20 and cum_n == lv["cumulative_normal"] and cum_h == lv["cumulative_hard"]:
        ok(f"U23 DT_PlayerLevelStatus rows={len(rows)} cumulative normal/hard match p04 "
           f"(max normal={cum_n[-1]}, hard={cum_h[-1]})")
    else:
        fail(f"U23 level drift: rows={len(rows)} cum_n={cum_n} cum_h={cum_h}")

    # --- main_game_rule fields cross-check ---
    main = load_json(ROOT / "analysis/gameplay/extracted/data/main_game_rule.json")["assets"][0]["properties"]
    expected_snippets = [
        f"catalog.main_rule.initial_alcohol_max = {int(main['InitialAlcoholMax'])};",
        "catalog.main_rule.initial_unlocked_drinks = {10, 20};",
        "catalog.main_rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition = {6};",
        "catalog.main_rule.hard_modifiers.fam_alcohol_max_multiplier = 1.5;",
        "catalog.main_rule.self_destruct_trick = 3;",
        "catalog.main_rule.self_destruct_use_count = 3;",
        "catalog.main_rule.max_search_available_count = 4;",
        "catalog.main_rule.search_available_count_denominator = 5;",
        "catalog.main_rule.check_skill_item = 1;",
    ]
    missing = [s for s in expected_snippets if s not in inc_text]
    if missing:
        fail(f"main rule snippets missing from inc: {missing}")
    else:
        ok("main_game_rule scalars/hard modifiers present in inc match extracted data")
    transform_count = len(re.findall(r"catalog\.main_rule\.drink_transform_rules\.push_back\(t\);", inc_text))
    if transform_count == len(main.get("DrinkTransformRules", [])) == 2:
        ok("inc contains exactly the 2 base DrinkTransformRules from main_game_rule.json (10->30 rate30, 10->40 rate100)")
    else:
        fail(f"base transform rule count inc={transform_count} typed={len(main.get('DrinkTransformRules', []))}")
    # p04 U03 recovered 6 Fam GA CDO transform modifiers; confirm they are not represented.
    bp_text = json.dumps(bp)
    ga_mod_count = bp_text.count("AdditionalTransformRules")
    if ga_mod_count:
        print(f"INFO: p04 blueprint evidence mentions AdditionalTransformRules {ga_mod_count} time(s); "
              f"generated catalog has {transform_count} base rules and 0 Fam GA modifier transforms "
              f"(U03 residual model gap, hook resolve_transform remains ActiveBlocked)")

    # --- legacy data/gameplay/bar_rules.json consistency ---
    legacy_bytes = LEGACY_DATA.read_bytes()
    legacy_sha = sha256_bytes(legacy_bytes)
    idx = load_json(DATA_INDEX)
    idx_entry = next((d for d in idx["datasets"] if d["path"] == "data/gameplay/bar_rules.json"), None)
    if idx_entry and idx_entry["sha256"] == legacy_sha:
        ok(f"legacy data/gameplay/bar_rules.json matches data/gameplay/index.json "
           f"(sha256={legacy_sha}, {len(legacy_bytes)} bytes)")
    else:
        fail("legacy data/gameplay/bar_rules.json sha256 differs from data/gameplay/index.json")
    legacy = load_json(LEGACY_DATA)["data"]
    legacy_consts = legacy["constants"]
    exp_consts = {
        "famAlcoholMaxMultiplier": float(main["HardModifiers"]["FamAlcoholMaxMultiplier"]),
        "initialAlcoholMax": int(main["InitialAlcoholMax"]),
        "maxSearchAvailableCount": int(main["MaxSearchAvailableCount"]),
        "searchAvailableCountDenominator": int(main["SearchAvailableCountDenominator"]),
        "selfDestructUseCount": int(main["SelfDestructUseCount"]),
    }
    if legacy_consts == exp_consts:
        ok("legacy bar_rules.json constants match extracted main_game_rule.json")
    else:
        warn(f"legacy bar_rules.json constants drift: {legacy_consts} vs {exp_consts}")
    legacy_transforms = legacy.get("transformRules", [])
    print(f"INFO: legacy bar_rules.json is a separate preload dataset "
          f"(schema={load_json(LEGACY_DATA).get('schema')}, transformRules={len(legacy_transforms)}, "
          f"not consumed by bar_rules.cpp or gen_bar_rules_data.py)")


# ---------------------------------------------------------------------------
# 4. p04/p05 resolved helpers wired into the reference paths?
# ---------------------------------------------------------------------------

# Helpers named by p04 units; several are declared/defined but never called by
# bar_rules.cpp production code (unit/model tests call them directly). This is
# evidence for the owner, not a structural failure.
HELPER_WIRING = [
    ("U04", "multiply_alcohol_result"),
    ("U04", "random_percent_succeeds"),
    ("U04", "multiply_alco_apply"),
    ("U04", "reduce_alcohol_result_success"),
    ("U05", "pre_drink_delta"),
    ("U05", "preview_give_delta_add"),
    ("U06", "would_bust_on_drink"),
    ("U06", "clamp_intoxication"),
    ("U21", "is_fam_overkill"),
    ("U21", "overkill_cost"),
    ("U07", "fill_rank_required_alcohol"),
    ("U07", "rank_requirement_need"),
    ("U07", "effective_trick_rank"),
    ("U07", "effective_trick_required"),
    ("U08", "doping_liver_item_id"),
    ("U08", "doping_draw_count"),
    ("U09", "fam_weight_scale"),
    ("U09", "effective_weight"),
    ("U09", "selector_chance"),
    ("U09", "selector_uses_weighted"),
    ("U12", "fam_gauge_max"),
    ("U12", "fam_gauge_add"),
    ("U12", "gauge_reset"),
    ("U12", "fam_combo_partner"),
    ("U12", "blessing_multiplier"),
    ("U12", "blessed_alcohol"),
    ("U12", "blessing_apply_step"),
    ("U12", "scale_round"),
    ("U14", "pattern_pick"),
    ("U14", "pattern_slots"),
    ("U14", "fallback_pattern"),
    ("U14", "fallback_slot_strong"),
    ("U15", "clear_cards_replacement_count"),
    ("U22", "multiply_alcohol_rank_multiplier"),
    ("U22", "coinflip_rotate_speed_percent"),
    ("U22", "coinflip_animation_enum"),
]


def strip_cpp_noise(text: str) -> str:
    """Remove comments and string/char literals for call-site counting."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j < 0:
                break
            out.append("\n")
            i = j + 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j < 0:
                break
            out.append(" ")
            i = j + 2
        elif c in ('"', "'"):
            quote = c
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote:
                    j += 1
                    break
                j += 1
            out.append(" ")
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def audit_helper_wiring(cpp: str) -> None:
    print("\n== p04/p05 resolved helper wiring in bar_rules.cpp (code only) ==")
    stripped = strip_cpp_noise(cpp)
    unwired: list[tuple[str, str]] = []
    absent: list[tuple[str, str]] = []
    wired = 0
    for unit, name in HELPER_WIRING:
        count = len(re.findall(r"\b" + re.escape(name) + r"\b", stripped))
        if count <= 1:
            state = "UNWIRED" if count == 1 else "ABSENT"
            if count == 1:
                unwired.append((unit, name))
            else:
                absent.append((unit, name))
            print(f"  {unit:3s} {name:36s} {state} (occurrences={count})")
        else:
            wired += 1
    print(f"INFO: helper wiring: wired={wired} unwired(defined-only)={len(unwired)} absent={len(absent)}")
    print("INFO: unwired helpers: " + ", ".join(f"{u}:{n}" for u, n in unwired))
    # Specific hook residuals that the unwired helpers correspond to.
    notes = [
        ("U06/U21", "is_fam_overkill", "apply_intoxication_delta() hardcodes Last Call Overkill at "
         "clamped - max >= 10 and reset max-6 instead of calling is_fam_overkill()/overkill_cost()"),
        ("U07", "effective_trick_rank/effective_trick_required",
         "evaluate_card_requirement() keeps the RuleHooks::effective_rank_thresholds seam and does not "
         "call the exported GetEffectiveTrickRank/Required wrappers"),
        ("U08", "doping_liver_item_id/doping_draw_count",
         "resolve_skill_use() case 7 uses ctx.glasses_drunk + rank_parameters().liver_card_id; exported "
         "payload helpers are unit-test-only"),
        ("U12", "gauge_reset/fam_gauge_add/blessing_apply_step",
         "advance_fam_rule_gauge() still uses reference raw = clamped_before + glasses*step with "
         "threshold 3 and carry; proven clamp/overflow/reset/blessing helpers are unit-test-only"),
    ]
    for unit, names, note in notes:
        print(f"INFO: {unit} residual seam [{names}]: {note}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true", help="exit 1 if any semantic drift WARN is found")
    args = ap.parse_args()

    cpp = BAR_CPP.read_text(encoding="utf-8")
    header = BAR_H.read_text(encoding="utf-8")
    inc_bytes = INC.read_bytes()
    inc_text = inc_bytes.decode("utf-8")

    fields, registry, unresolved_ids = audit_hook_structure(cpp, header)
    audit_hook_evidence(registry)
    audit_generator(inc_bytes, inc_text)
    audit_helper_wiring(cpp)

    print("\n== Summary ==")
    print(f"RuleHooks fields: {len(fields)}")
    print(f"hook_registry: {len(registry)} (ActiveBlocked={sum(1 for e in registry if e['status']=='ActiveBlocked')}, "
          f"RemovedProven={sum(1 for e in registry if e['status']=='RemovedProven')})")
    print(f"unresolved_mechanics entries: {len(unresolved_ids)}")
    print(f"failures={len(failures)} warnings={len(warnings)}")
    if failures:
        for f in failures:
            print(f"  FAIL: {f}")
        return 1
    if args.strict and warnings:
        return 1
    print("PASS: structural RuleHooks + generator drift audit (see WARN lines for known semantic mismatches)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
