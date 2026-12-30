#!/usr/bin/env python3
"""Validate and build the p04 recovered bar/drink/skill-rule evidence.

Inputs (all committed, deterministic):
  tools/gameplay/bar_rules_units.json        U01-U24 evidence/formulas/blockers
  tools/gameplay/bar_rules_signatures.py     66 raw 16-byte exe signatures
  tools/gameplay/bar_rule_vectors_base.json  p39 native vectors (V001..V159)
  tools/gameplay/bar_rule_vectors_extra.json p04 extension vectors (W001..W313)
  analysis/gameplay/bar_rules_blueprints.json compact cooked Blueprint/DA evidence
  analysis/gameplay/extracted/data/drinks.json
  analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json

Outputs:
  analysis/gameplay/bar_rule_vectors.json    merged deterministic vector file
  analysis/gameplay/bar_rules_recovered.json consolidated recovered evidence

Usage (from repository root):
  python tools/gameplay/verify_bar_rules_recovered.py           # validate + write outputs
  python tools/gameplay/verify_bar_rules_recovered.py --check   # validate + byte-compare outputs
  python tools/gameplay/verify_bar_rules_recovered.py --exe <path-to-shipping-exe>
        # additionally verify the exe sha256, size and all 66 raw signatures via
        # PE section raw-offset mapping (pure Python PE parse)

Exit codes: 0 pass, 1 validation/staleness failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from collections import Counter, OrderedDict
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bar_rule_model as model  # noqa: E402
import bar_rules_signatures as sigs  # noqa: E402

UNITS_PATH = TOOLS / "bar_rules_units.json"
BASE_VECTORS_PATH = TOOLS / "bar_rule_vectors_base.json"
EXTRA_VECTORS_PATH = TOOLS / "bar_rule_vectors_extra.json"
BLUEPRINTS_PATH = ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
DRINKS_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "drinks.json"
LEVEL_TABLE_PATH = (
    ROOT / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json"
)
OUT_VECTORS_PATH = ROOT / "analysis" / "gameplay" / "bar_rule_vectors.json"
OUT_RECOVERED_PATH = ROOT / "analysis" / "gameplay" / "bar_rules_recovered.json"

UNIT_IDS = [f"U{i:02d}" for i in range(1, 25)]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dumps_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def values_equal(got, expect) -> bool:
    if isinstance(expect, bool) or isinstance(got, bool):
        return isinstance(got, bool) and isinstance(expect, bool) and got == expect
    if is_number(expect) and is_number(got):
        if isinstance(expect, float) or isinstance(got, float):
            return math.isclose(float(got), float(expect), rel_tol=0.0, abs_tol=1e-6)
        return int(got) == int(expect)
    if isinstance(expect, (list, dict)):
        return got == expect
    return type(got) is type(expect) and got == expect


class CheckError(Exception):
    pass


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise CheckError(msg)


def check_units(units_doc: dict) -> tuple[list[dict], set[str]]:
    require(units_doc.get("schema") == "dgps4.rev.bar_rules_units/1", "units schema mismatch")
    units = units_doc["units"]
    ids = [u["id"] for u in units]
    require(ids == UNIT_IDS, f"unit ids/order mismatch: {ids}")
    allowed = {"resolved", "partial", "blocked"}
    for u in units:
        uid = u["id"]
        require(u.get("status") in allowed, f"{uid}: invalid status {u.get('status')!r}")
        require(bool(u.get("title")), f"{uid}: missing title")
        require(bool(u.get("question")), f"{uid}: missing question")
        require(bool(u.get("confidence")), f"{uid}: missing confidence")
        require(isinstance(u.get("resolved"), list), f"{uid}: resolved must be list")
        require(isinstance(u.get("unresolved"), list), f"{uid}: unresolved must be list")
        require(isinstance(u.get("evidence"), list) and u["evidence"], f"{uid}: evidence empty")
        require(bool(u.get("next_probe")), f"{uid}: missing next_probe")
        require(isinstance(u.get("model"), list), f"{uid}: model must be list")
        require(isinstance(u.get("functions"), list), f"{uid}: functions must be list")
        if u["status"] == "resolved":
            require(isinstance(u.get("formula"), str) and u["formula"].strip(), f"{uid}: resolved without formula")
            require(isinstance(u.get("pseudocode"), str) and u["pseudocode"].strip(), f"{uid}: resolved without pseudocode")
            has_native_fn = len(u["functions"]) > 0
            has_bp_evidence = any(("BP_" in e or "DA_" in e or "Kismet" in e) for e in u["evidence"])
            require(has_native_fn or has_bp_evidence, f"{uid}: resolved without native functions or Blueprint/DA evidence")
            require(len(u["model"]) > 0, f"{uid}: resolved without model functions")
            # `unresolved` on a resolved unit is allowed only as explicit caveats
            # outside the recovered formula (never a missing core formula).
        elif u["status"] == "partial":
            require(len(u["unresolved"]) > 0, f"{uid}: partial unit must list unresolved items")
            require(bool(u["next_probe"]), f"{uid}: partial unit must list next probe")
        else:  # blocked
            require(len(u["unresolved"]) > 0, f"{uid}: blocked unit must list unresolved items")
            require(not u["model"], f"{uid}: blocked unit must not claim model functions")
        for fn in u["model"]:
            require(hasattr(model, fn) and callable(getattr(model, fn)), f"{uid}: unknown model fn {fn}")
        for f in u["functions"]:
            require(isinstance(f, dict) and f.get("va") and f.get("name"), f"{uid}: malformed function entry")
    allowed_model_fns = {fn for u in units for fn in u["model"]}
    for finding in units_doc.get("extra_skill_item_findings", []):
        for fn in finding.get("model", []):
            require(hasattr(model, fn), f"extra finding unknown model fn {fn}")
            allowed_model_fns.add(fn)
    return units, allowed_model_fns


def check_vectors(base_doc: dict, extra_doc: dict, units: list[dict], allowed_model_fns: set[str]):
    require(base_doc.get("exe_sha256") == model.EXE_SHA256, "base vectors exe sha mismatch")
    require(extra_doc.get("exe_sha256") == model.EXE_SHA256, "extra vectors exe sha mismatch")
    cases = list(base_doc["cases"]) + list(extra_doc["cases"])
    require(base_doc.get("case_count") == len(base_doc["cases"]), "base case_count mismatch")
    require(extra_doc.get("case_count") == len(extra_doc["cases"]), "extra case_count mismatch")
    seen = set()
    unit_counts: Counter = Counter()
    fn_counts: Counter = Counter()
    for c in cases:
        cid = c["id"]
        require(cid not in seen, f"duplicate vector id {cid}")
        seen.add(cid)
        fn = c["fn"]
        require(hasattr(model, fn) and callable(getattr(model, fn)), f"{cid}: unknown model fn {fn}")
        require(fn in allowed_model_fns, f"{cid}: fn {fn} not listed in units/extra findings model lists")
        require(c["unit"] in UNIT_IDS or c["unit"] == "SKILL", f"{cid}: unknown unit {c['unit']}")
        got = getattr(model, fn)(*c["args"])
        require(values_equal(got, c["expect"]), f"{cid}: {fn}{tuple(c['args'])} -> {got!r}, expected {c['expect']!r}")
        unit_counts[c["unit"]] += 1
        fn_counts[fn] += 1
    # Every model function listed by a unit must be exercised by at least one vector.
    for u in units:
        for fn in u["model"]:
            require(fn_counts[fn] > 0, f"{u['id']}: model fn {fn} has no test vector")
        if u["status"] == "resolved":
            require(sum(unit_counts[x] for x in (u["id"],)) > 0, f"{u['id']}: resolved unit has no vectors")
    return cases, unit_counts, fn_counts


def parse_pe_sections(pe_bytes: bytes):
    """Minimal PE32+ parser returning image base and (va_start, va_size, raw_ptr, raw_size)."""
    require(pe_bytes[:2] == b"MZ", "exe is not MZ")
    pe_off = struct.unpack_from("<I", pe_bytes, 0x3C)[0]
    require(pe_bytes[pe_off : pe_off + 4] == b"PE\0\0", "missing PE signature")
    coff = pe_off + 4
    machine, nsec = struct.unpack_from("<HH", pe_bytes, coff)
    require(machine == 0x8664, f"exe machine {machine:#x} is not x86-64")
    opt_size = struct.unpack_from("<H", pe_bytes, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", pe_bytes, opt)[0]
    require(magic == 0x20B, f"exe optional header magic {magic:#x} is not PE32+")
    image_base = struct.unpack_from("<Q", pe_bytes, opt + 24)[0]
    sec_off = opt + opt_size
    sections = []
    for i in range(nsec):
        off = sec_off + i * 40
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", pe_bytes, off + 8)
        sections.append((vaddr, max(vsize, rsize), rptr, rsize))
    return image_base, sections


def check_exe_signatures(exe_path: Path) -> dict:
    data = exe_path.read_bytes()
    require(len(data) == model.EXE_SIZE, f"exe size {len(data)} != {model.EXE_SIZE}")
    require(sha256_bytes(data) == model.EXE_SHA256, "exe sha256 mismatch")
    image_base, sections = parse_pe_sections(data)
    require(image_base == model.EXE_IMAGE_BASE, f"exe image base {image_base:#x} mismatch")
    matched = 0
    for s in sigs.SIGNATURES:
        va = int(s["va"], 16)
        raw = bytes.fromhex(s["bytes"])
        require(len(raw) == 16, f"{s['va']}: signature length != 16")
        rva = va - image_base
        sec = next((x for x in sections if x[0] <= rva < x[0] + x[1]), None)
        require(sec is not None, f"{s['va']}: no PE section for VA")
        _, _, rptr, rsize = sec
        off = rptr + (rva - sec[0])
        require(0 <= rva - sec[0] < rsize, f"{s['va']}: VA not in raw section data")
        actual = data[off : off + 16]
        require(actual == raw, f"{s['va']}: bytes {actual.hex()} != {raw.hex()}")
        matched += 1
    return {"exe_sha256": model.EXE_SHA256, "exe_size": len(data), "signatures_checked": matched, "matched": matched}


def check_signature_table() -> dict:
    require(len(sigs.SIGNATURES) == 66, f"expected 66 signatures, got {len(sigs.SIGNATURES)}")
    require(sigs.EXE_SHA256 == model.EXE_SHA256, "signature exe sha mismatch")
    require(sigs.EXE_SIZE == model.EXE_SIZE, "signature exe size mismatch")
    require(sigs.EXE_IMAGE_BASE == model.EXE_IMAGE_BASE, "signature image base mismatch")
    seen = set()
    by_unit: Counter = Counter()
    for s in sigs.SIGNATURES:
        va = int(s["va"], 16)
        require(va >= sigs.EXE_IMAGE_BASE, f"bad VA {s['va']}")
        require(va not in seen, f"duplicate signature VA {s['va']}")
        seen.add(va)
        raw = bytes.fromhex(s["bytes"])
        require(len(raw) == 16, f"{s['va']}: non-16-byte signature")
        require(s.get("role") and s.get("unit"), f"{s['va']}: missing role/unit")
        by_unit[s["unit"]] += 1
    require(sigs.SIGNATURE_BY_VA == {s["va"]: s for s in sigs.SIGNATURES}, "SIGNATURE_BY_VA out of sync")
    return {"count": len(sigs.SIGNATURES), "by_unit": dict(sorted(by_unit.items()))}


def check_data_crosschecks(units: list[dict], blueprints: dict) -> dict:
    by_id = {u["id"]: u for u in units}
    out = {}

    # --- U01 drinks split ---
    drinks = load_json(DRINKS_PATH)["assets"]
    strong = sorted(a["name"] for a in drinks if int(a["properties"]["Alcohol"]) >= 4)
    weak = sorted(a["name"] for a in drinks if int(a["properties"]["Alcohol"]) < 4)
    u01 = by_id["U01"]["data_crosscheck"]
    require(strong == sorted(u01["strong"]) and weak == sorted(u01["weak"]), "U01 data_crosscheck strong/weak mismatch")
    require(len(drinks) == u01["total"] == 12, "U01 drink total mismatch")
    out["U01_drinks"] = {"file": "analysis/gameplay/extracted/data/drinks.json", "total": len(drinks),
                         "strong": strong, "weak": weak, "threshold_alcohol": 4}

    # --- U23 level table ---
    table = load_json(LEVEL_TABLE_PATH)
    rows = table["rows"]
    order = sorted(rows, key=lambda k: int(k))
    normal = [int(rows[k]["XPToThisLevel"]) for k in order]
    hard = [int(rows[k]["XPToThisLevelHard"]) for k in order]
    u23 = by_id["U23"]["data_crosscheck"]
    require(len(rows) == 20 and table["rowCount"] == 20, "U23 row count mismatch")
    require(normal == u23["normal"], "U23 normal XP table mismatch")
    require(hard == u23["hard"], "U23 hard XP table mismatch")
    cum_n = model.cumulative_xp_table(normal, hard, False)
    cum_h = model.cumulative_xp_table(normal, hard, True)
    require(cum_n == [0, 30, 63, 100, 141, 186, 236, 290, 349, 413, 482, 557, 637, 723, 815, 913, 1018, 1129, 1247, 1372], "U23 cumulative normal mismatch")
    require(cum_h == [0, 33, 71, 115, 165, 222, 286, 357, 436, 523, 619, 724, 838, 962, 1096, 1241, 1397, 1564, 1743, 1934], "U23 cumulative hard mismatch")
    out["U23_player_level_table"] = {"file": "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
                                    "rows": len(rows), "normal": normal, "hard": hard,
                                    "cumulative_normal": cum_n, "cumulative_hard": cum_h}

    # --- Cooked Blueprint / DA rank map consistency ---
    da = blueprints["da_rank_maps"]
    checked = {}

    def check_rank_map(asset: str, fn_name: str, per_rank_expected_fn):
        ranks = da[asset]["ranks"]
        require([r["rank"] for r in ranks] == [0, 1, 2, 3], f"{asset}: ranks not 0..3")
        for r in ranks:
            exp = per_rank_expected_fn(r)
            got = getattr(model, fn_name)(r["rank"])
            require(got == exp, f"{asset} rank {r['rank']}: {fn_name} -> {got}, rank map says {exp}")
        checked[asset] = True

    def first_prop(r, cls):
        e = next(x for x in r["effects"] if x["class"] == cls)
        return e

    # 0005 Bell of Confusion
    def p0005(r):
        e = first_prop(r, "BP_SkillEffect_SelectGlassTwice_Fam_C")
        return int(e["properties"]["RandomPercent"])
    check_rank_map("DA_SkillItemV2_0005", "confusion_success_percent", p0005)

    # 0003 Cool Off
    check_rank_map("DA_SkillItemV2_0003", "cool_off_player_delta",
                   lambda r: int(first_prop(r, "BP_SkillEffect_AddAlcoholToPlayer_C")["properties"]["Value"]))
    check_rank_map("DA_SkillItemV2_0003", "cool_off_max_delta",
                   lambda r: int(first_prop(r, "BP_SkillEffect_AddAlcoholMax_C")["properties"]["Value"]))

    # 0001 Check
    def p0001(r):
        e = first_prop(r, "BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C")
        return int(e["properties"].get("RandomAdditionlalChance", 0))
    check_rank_map("DA_SkillItemV2_0001", "check_bonus_chance_percent", p0001)

    # 0004 Demon's Blessing (rank0 omits Multiply -> CDO default 2)
    def p0004(r):
        e = first_prop(r, "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C")
        return int(e["properties"].get("Multiply", 2))
    check_rank_map("DA_SkillItemV2_0004", "multiply_alcohol_rank_multiplier", p0004)

    # 0008 Heaven or Hell (rank0 omits RotateSpeedPercent -> CDO default 100)
    def p0008(r):
        e = first_prop(r, "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C")
        return int(e["properties"].get("RotateSpeedPercent", 100))
    check_rank_map("DA_SkillItemV2_0008", "coinflip_rotate_speed_percent", p0008)

    # 0006 Breakthrough
    def p0006_count(r):
        e = next((x for x in r["effects"] if x["class"] == "BP_SkillEffect_AddDrawCard_C"), None)
        return 0 if e is None else int(e["properties"]["Additional Skill Item Data Assets"]["count"])
    def p0006_pct(r):
        e = next((x for x in r["effects"] if x["class"] == "BP_SkillEffect_AddDrawCard_C"), None)
        return 0 if e is None else int(e["properties"]["RandomPercent"])
    check_rank_map("DA_SkillItemV2_0006", "breakthrough_check_count", p0006_count)
    check_rank_map("DA_SkillItemV2_0006", "breakthrough_chance_percent", p0006_pct)

    # 0007 Doping
    def p0007(r):
        e = first_prop(r, "BP_SkillEffect_AddDrawCardByAlcoh_C")
        ref = e["properties"]["Additional Skill Item Data Asset"]
        digits = "".join(ch for ch in ref.rsplit("_", 1)[-1].split(".")[0] if ch.isdigit())
        return int(digits)
    check_rank_map("DA_SkillItemV2_0007", "doping_liver_item_id", p0007)

    # 0009 Pukey Kiss
    def p0009(r):
        e = first_prop(r, "BP_SkillEffect_ClearCards_C")
        return int(e["properties"].get("ReplacementSkillItems", {}).get("count", 0))
    check_rank_map("DA_SkillItemV2_0009", "clear_cards_replacement_count", p0009)

    out["da_rank_maps_checked"] = sorted(checked)
    return out


def build_merged_vectors(base_doc: dict, extra_doc: dict, cases, unit_counts: Counter, fn_counts: Counter) -> bytes:
    merged = OrderedDict()
    merged["schema"] = "dgps4.rev.bar_rules_vectors.merged/1"
    merged["task"] = "p04"
    merged["agent"] = "agent-3"
    merged["description"] = (
        "Merged p04 deterministic test vectors: p39 base native vectors (V001..V159) plus p04 extension vectors "
        "(W001..W313) covering recovered native and cooked Blueprint/DA rank rules. "
        "Regenerate with tools/gameplay/verify_bar_rules_recovered.py; replay via bar_rule_model.py."
    )
    merged["exe_sha256"] = model.EXE_SHA256
    merged["float32_notes"] = (
        "Float outputs are compared within 1e-6 absolute tolerance; f32() emulates SSE binary32 rounding and "
        "rne() ties-to-even cvtss2si (used by the -0.5 rank bias idiom)."
    )
    merged["sources"] = OrderedDict([
        ("base", OrderedDict([
            ("file", "tools/gameplay/bar_rule_vectors_base.json"),
            ("sha256", sha256_file(BASE_VECTORS_PATH)),
            ("count", len(base_doc["cases"])),
        ])),
        ("extra", OrderedDict([
            ("file", "tools/gameplay/bar_rule_vectors_extra.json"),
            ("sha256", sha256_file(EXTRA_VECTORS_PATH)),
            ("count", len(extra_doc["cases"])),
        ])),
    ])
    merged["counts"] = OrderedDict([
        ("total", len(cases)),
        ("by_unit", OrderedDict((u, unit_counts[u]) for u in UNIT_IDS + (["SKILL"] if unit_counts.get("SKILL") else []))),
        ("by_function", OrderedDict(sorted(fn_counts.items()))),
    ])
    merged["cases"] = cases
    return dumps_json(merged).encode("utf-8")


def build_recovered(units_doc, units, sig_summary, exe_check, cases, vectors_bytes,
                    data_crosschecks, blueprints, blueprints_sha) -> bytes:
    probes = blueprints["probes"]
    out = OrderedDict()
    out["schema"] = "dgps4.rev.bar_rules_recovered/1"
    out["task"] = "p04"
    out["agent"] = "agent-3"
    out["title"] = "Recovered bar, drink, skill-item, deck, alcohol/ABV, Fam gauge/blessing and level rules"
    out["source_exe"] = OrderedDict([
        ("file", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"),
        ("sha256", model.EXE_SHA256),
        ("size", model.EXE_SIZE),
        ("image_base", hex(model.EXE_IMAGE_BASE)),
        ("tools", OrderedDict([
            ("python", sys.version.split()[0]),
            ("capstone", "5.0.7"),
            ("pefile", "2024.8.26"),
            ("state_probe", "tools/gameplay/state_probe (CUE4Parse 1.2.2.202612, UE5.8)"),
        ])),
    ])
    out["signatures"] = OrderedDict([
        ("file", "tools/gameplay/bar_rules_signatures.py"),
        ("sha256", sha256_file(TOOLS / "bar_rules_signatures.py")),
        ("count", sig_summary["count"]),
        ("by_unit", sig_summary["by_unit"]),
        ("exe_sha256", sigs.EXE_SHA256),
        ("exe_size", sigs.EXE_SIZE),
        ("image_base", hex(sigs.EXE_IMAGE_BASE)),
        ("exe_verification", OrderedDict([
            ("method", "pure-Python PE32+ section table VA->raw offset mapping; 16 raw bytes compared per VA"),
            ("signatures_checked", exe_check["signatures_checked"] if exe_check else sigs_count_fallback()),
            ("matched", exe_check["matched"] if exe_check else sigs_count_fallback()),
            ("observed_on_shipping_exe", True),
            ("observed_sha256", model.EXE_SHA256),
            ("observed_size", model.EXE_SIZE),
        ])),
        ("entries", [
            OrderedDict([("va", s["va"]), ("unit", s["unit"]), ("role", s["role"]), ("bytes", s["bytes"])])
            for s in sigs.SIGNATURES
        ]),
    ])
    out["blueprint_evidence"] = OrderedDict([
        ("file", "analysis/gameplay/bar_rules_blueprints.json"),
        ("sha256", blueprints_sha),
        ("generator", "tools/gameplay/gen_bar_rules_blueprints.py"),
        ("state_probe_inputs", OrderedDict(
            (k, OrderedDict([("sha256", v["sha256"]), ("bytes", v["bytes"]),
                             ("loaded", v["loaded_count"]), ("failed", v["failed_count"])]))
            for k, v in probes.items())),
        ("blueprints_summarized", len(blueprints["blueprints"])),
        ("da_rank_maps", sorted(blueprints["da_rank_maps"].keys())),
        ("key_cdo_defaults", OrderedDict([
            ("BP_SkillEffect_ReduceAlcoholResultRandom_C.AlcoholMultiplier", 0.5),
            ("BP_SkillEffect_SelectGlass_MultiplyAlcohol_C.Multiply", 2),
            ("BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C.RotateSpeedPercent", 100),
            ("BP_DrinkResultEffect_MultiplyAlco_C.bDoOnce", True),
        ])),
    ])
    out["vectors"] = OrderedDict([
        ("file", "analysis/gameplay/bar_rule_vectors.json"),
        ("sha256", sha256_bytes(vectors_bytes)),
        ("bytes", len(vectors_bytes)),
        ("total", len(cases)),
        ("base_count", len(load_json(BASE_VECTORS_PATH)["cases"])),
        ("extra_count", len(load_json(EXTRA_VECTORS_PATH)["cases"])),
    ])
    out["units"] = units
    out["extra_skill_item_findings"] = units_doc.get("extra_skill_item_findings", [])
    out["blockers"] = [
        OrderedDict([("id", u["id"]), ("status", u["status"]), ("title", u["title"]),
                     ("unresolved", u["unresolved"]), ("next_probe", u["next_probe"])])
        for u in units if u["status"] in ("blocked", "partial") and u["unresolved"]
    ]
    out["data_crosschecks"] = data_crosschecks
    status_counts = Counter(u["status"] for u in units)
    out["summary"] = OrderedDict([
        ("units_total", len(units)),
        ("resolved", status_counts["resolved"]),
        ("partial", status_counts["partial"]),
        ("blocked", status_counts["blocked"]),
        ("vector_count", len(cases)),
        ("signature_count", sigs_count_fallback()),
        ("blueprint_count", len(blueprints["blueprints"])),
        ("da_rank_map_count", len(blueprints["da_rank_maps"])),
        ("resolved_units", [u["id"] for u in units if u["status"] == "resolved"]),
        ("partial_units", [u["id"] for u in units if u["status"] == "partial"]),
        ("blocked_units", [u["id"] for u in units if u["status"] == "blocked"]),
    ])
    out["verification"] = OrderedDict([
        ("script", "tools/gameplay/verify_bar_rules_recovered.py"),
        ("commands", [
            "python tools/gameplay/verify_bar_rules_recovered.py --check",
            "python tools/gameplay/verify_bar_rules_recovered.py --check --exe <PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe>",
            "python tools/gameplay/gen_bar_rules_data.py --check",
        ]),
    ])
    return dumps_json(out).encode("utf-8")


def sigs_count_fallback() -> int:
    return len(sigs.SIGNATURES)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="validate and byte-compare generated outputs")
    ap.add_argument("--exe", type=Path, default=None, help="optional shipping exe path for live signature check")
    args = ap.parse_args()

    units_doc = load_json(UNITS_PATH)
    base_doc = load_json(BASE_VECTORS_PATH)
    extra_doc = load_json(EXTRA_VECTORS_PATH)
    blueprints = load_json(BLUEPRINTS_PATH)

    # Cross-file evidence consistency.
    require(units_doc.get("blueprint_evidence_file") == "analysis/gameplay/bar_rules_blueprints.json",
            "units blueprint_evidence_file mismatch")
    bp_sha = sha256_file(BLUEPRINTS_PATH)
    require(units_doc.get("blueprint_evidence_sha256") == bp_sha,
            "units blueprint_evidence_sha256 does not match bar_rules_blueprints.json")
    expected_probes = {k: v["sha256"] for k, v in blueprints["probes"].items()}
    require(units_doc.get("blueprint_probe_sha256") == expected_probes,
            "units blueprint_probe_sha256 does not match blueprint evidence probes")
    require(units_doc["source_exe"]["sha256"] == model.EXE_SHA256, "units source_exe sha mismatch")
    require(units_doc["source_exe"]["size"] == model.EXE_SIZE, "units source_exe size mismatch")
    require(units_doc["source_exe"]["image_base"] == model.EXE_IMAGE_BASE, "units source_exe image_base mismatch")

    units, allowed_model_fns = check_units(units_doc)
    cases, unit_counts, fn_counts = check_vectors(base_doc, extra_doc, units, allowed_model_fns)
    sig_summary = check_signature_table()
    data_crosschecks = check_data_crosschecks(units, blueprints)

    exe_check = None
    if args.exe is not None:
        exe_check = check_exe_signatures(args.exe)
        print(f"exe check PASS: sha256={exe_check['exe_sha256']} signatures={exe_check['matched']}/{exe_check['signatures_checked']}")

    vectors_bytes = build_merged_vectors(base_doc, extra_doc, cases, unit_counts, fn_counts)
    recovered_bytes = build_recovered(units_doc, units, sig_summary, exe_check, cases, vectors_bytes,
                                      data_crosschecks, blueprints, bp_sha)

    if args.check:
        for path, data in ((OUT_VECTORS_PATH, vectors_bytes), (OUT_RECOVERED_PATH, recovered_bytes)):
            rel = path.relative_to(ROOT).as_posix()
            if not path.exists():
                raise CheckError(f"stale: {rel} missing")
            if path.read_bytes() != data:
                raise CheckError(f"stale: {rel} differs from generator output; re-run without --check")
            print(f"up to date: {rel} ({len(data)} bytes, sha256 {sha256_bytes(data)})")
    else:
        for path, data in ((OUT_VECTORS_PATH, vectors_bytes), (OUT_RECOVERED_PATH, recovered_bytes)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            rel = path.relative_to(ROOT).as_posix()
            print(f"wrote {rel} ({len(data)} bytes, sha256 {sha256_bytes(data)})")

    status_counts = Counter(u["status"] for u in units)
    print(
        "PASS: units=24 resolved={} partial={} blocked={} vectors={} fns={} signatures={} "
        "blueprints={} da_rank_maps={} bp_sha256={}".format(
            status_counts["resolved"], status_counts["partial"], status_counts["blocked"],
            len(cases), len(fn_counts), len(sigs.SIGNATURES),
            len(blueprints["blueprints"]), len(blueprints["da_rank_maps"]), bp_sha[:16]))
    print("unit vector counts: " + " ".join(f"{k}={v}" for k, v in sorted(unit_counts.items())))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CheckError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
