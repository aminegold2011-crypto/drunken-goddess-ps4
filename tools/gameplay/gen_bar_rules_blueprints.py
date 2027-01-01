#!/usr/bin/env python3
"""Derive compact Blueprint/data-asset evidence for p04 from state_probe output.

The state_probe JSON files contain the full cooked-asset dump (raw Kismet
object trees for every Blueprint function).  This script reduces them to a
small, deterministic evidence JSON that is safe to commit:

  * probe metadata (tool, CUE4Parse version, engine, input sha256, counts)
  * per-Blueprint CDO properties, summarized function call/property/constant
    reachability, and compact Kismet ops for the functions used as evidence
  * typed DA_SkillItemV2 RankDataMap -> effect instance -> serialized
    property values (parsed directly from the typed export properties)

No game binaries, assets, or raw Kismet object dumps are written to the repo.
Raw probe JSONs and the original assets stay outside the repository.

Usage (run from the repository root):
    python tools/gameplay/gen_bar_rules_blueprints.py \
        --bp  <p04_bp_probe.json> \
        --bp2 <p04_bp2_probe.json> \
        --da  <p04_da_probe.json> \
        --da2 <p04_da2_probe.json> \
        --state <p04_state_probe.json> \
        --out analysis/gameplay/bar_rules_blueprints.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# Functions whose compact op stream is embedded verbatim as evidence.
KEY_OPS = {
    "BP_SkillEffect_ClearCards.uasset": {"ExecuteUbergraph_BP_SkillEffect_ClearCards"},
    "BP_SkillEffect_AddDrawCard.uasset": {"ExecuteUbergraph_BP_SkillEffect_AddDrawCard"},
    "BP_SkillEffect_AddDrawCardByAlcoh.uasset": {"ExecuteUbergraph_BP_SkillEffect_AddDrawCardByAlcoh"},
    "BP_SkillEffect_ReduceAlcoholResultRandom.uasset": {"ExecuteUbergraph_BP_SkillEffect_ReduceAlcoholResultRandom"},
    "BP_DrinkResultEffect_MultiplyAlco.uasset": {"GetApplyResultToAlcohol"},
    "BP_SkillEffect_SelectGlassTwice_Fam.uasset": {"ExecuteUbergraph_BP_SkillEffect_SelectGlassTwice_Fam"},
    "BP_SkillEffect_SelectGlassTwice.uasset": {"ExecuteUbergraph_BP_SkillEffect_SelectGlassTwice"},
    "BP_SkillEffect_SelectGlass_MultiplyAlcohol.uasset": {"ExecuteUbergraph_BP_SkillEffect_SelectGlass_MultiplyAlcohol"},
    "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip.uasset": {"ExecuteUbergraph_BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip"},
    "BP_SkillEffect_GiveDeltaAlcohol.uasset": {"Activate", "ExecuteUbergraph_BP_SkillEffect_GiveDeltaAlcohol"},
    "GA_SkillEffect_SelectGlass_ChangeDrinkByCoinflip.uasset": {"GetCoinFlipAnimation"},
    "GA_SkillEffect_SelectGlassTwice.uasset": {"ExecuteUbergraph_GA_SkillEffect_SelectGlassTwice"},
    "GA_MainGameState_DrawCard.uasset": {"ExecuteUbergraph_GA_MainGameState_DrawCard"},
    "GA_MainGameState_ShuffleDrinksOnBoard.uasset": {"ExecuteUbergraph_GA_MainGameState_ShuffleDrinksOnBoard"},
    "GA_MainGameState_ReduceAlcohol.uasset": {"ExecuteUbergraph_GA_MainGameState_ReduceAlcohol"},
    "GA_MainGameState_Cheer.uasset": {"Apply Drink Player", "Apply Drink Bartender"},
}

DA_KEEP_PROPS = [
    "SkillItemID",
    "bIsSpecial",
    "RandomDrawRate",
    "HandCountDrawDecay",
    "RequiredAlcohol",
    "RankRequiredAlcohol",
    "RankRequiredAlcoholMode",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def short_path(value: str) -> str:
    """Trim UE object paths to their final package/object component."""
    if not isinstance(value, str):
        return value
    m = re.search(r"([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)$", value)
    if m:
        return m.group(2) if m.group(1) == m.group(2) else m.group(1) + "." + m.group(2)
    return value


def clean_cdo_value(value):
    """Compact a CDO/export property value: shorten UE asset paths."""
    if isinstance(value, dict):
        return {k: clean_cdo_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_cdo_value(v) for v in value]
    if isinstance(value, str):
        s = re.sub(r"[A-Za-z0-9_]+'([^']+)'", r"\1", value)
        if s.startswith("/Game/"):
            base = s.rsplit("/", 1)[-1]
            return base
        return s
    return value


def clean_line(line: str) -> str:
    line = re.sub(r"ResolvedOwner:[^'}\)]*", "R", line)
    line = re.sub(r"ObjectPath=[^ ]+ ", "", line)
    line = re.sub(
        r"Variable=\{New:\{Path:\[([^\]]+)\] R'[^']*'\}\}", r"Var(\1)", line
    )
    line = re.sub(
        r"Property=\{New:\{Path:\[([^\]]+)\] R'[^']*'\}\}", r"Prop(\1)", line
    )
    return line


def compact_op(line: str) -> str:
    """Reduce one Kismet line to opcode + essential semantic tokens."""
    m = re.match(r"(EX_[A-Za-z0-9_]+)<[^>]*>@(\d+)", line)
    if not m:
        return line[:180]
    op, off = m.groups()
    calls = []
    for mm in re.finditer(
        r"StackNode=Class'[^']*?\.([A-Za-z0-9_]+):([A-Za-z0-9_]+)'", line
    ):
        c = mm.group(1) + ":" + mm.group(2)
        if c not in calls:
            calls.append(c)
    local_funcs = []
    for mm in re.finditer(
        r"(?:StackNode|FunctionName)=Function'[^']*?:([A-Za-z0-9_]+)'", line
    ):
        n = mm.group(1)
        if n not in local_funcs:
            local_funcs.append(n)
    for mm in re.finditer(r"StackNode=Function'[^']*?\.([A-Za-z0-9_]+):([A-Za-z0-9_]+)'", line):
        n = mm.group(2)
        if n not in local_funcs:
            local_funcs.append(n)
    vfns = re.findall(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", line)
    props = []
    for mm in re.finditer(
        r"(?:Path:\[([^\]]+)\]|(?:Prop|Var)\(([^)]+)\))", line
    ):
        n = mm.group(1) or mm.group(2)
        if n and n not in props:
            props.append(n)
    consts = []
    for pat in (
        r"EX_IntConst\(Value=([^)]*)\)",
        r"EX_FloatConst\(Value=([^)]*)\)",
        r"EX_ByteConst\(Value=([^)]*)\)",
        r"EX_NameConst\(Value=([^)]*)\)",
        r"EX_StringConst\(Value=([^)]*)\)",
    ):
        consts += re.findall(pat, line)
    if "EX_True()" in line:
        consts.append("true")
    if "EX_False()" in line:
        consts.append("false")
    if "EX_NoObject()" in line:
        consts.append("null")
    objconsts = re.findall(r"EX_ObjectConst\(Value=(?:[A-Za-z0-9_]+')?([^')]*)", line)
    jumps = re.findall(r"(?:CodeOffset|PushingAddress)=(\d+)", line)
    parts = [f"@{off}", op]
    if vfns:
        parts.append("vfn=" + ",".join(vfns))
    if calls:
        parts.append("call=" + ",".join(dict.fromkeys(calls)))
    if local_funcs:
        parts.append("func=" + ",".join(local_funcs))
    if props:
        parts.append("refs=" + ",".join(props[:10]))
    if consts:
        parts.append("consts=" + ",".join(consts[:10]))
    if objconsts:
        short = [short_path(c) for c in objconsts if c]
        if short:
            parts.append("objs=" + ",".join(dict.fromkeys(short)))
    if jumps:
        parts.append("jump=" + ",".join(jumps))
    return " ".join(parts)


def summarize_function(exp: dict, include_ops: bool) -> dict:
    lines = exp.get("kismet") or []
    ops = [compact_op(clean_line(l)) for l in lines]
    calls, vfns, props, consts, funcs, jumps = [], [], [], [], [], []
    for o in ops:
        if "call=" in o:
            seg = o.split("call=", 1)[1].split(" ", 1)[0]
            calls += [c for c in seg.split(",") if c]
        if "vfn=" in o:
            seg = o.split("vfn=", 1)[1].split(" ", 1)[0]
            vfns += [c for c in seg.split(",") if c]
        if "refs=" in o:
            seg = o.split("refs=", 1)[1].split(" ", 1)[0]
            props += [c for c in seg.split(",") if c]
        if "consts=" in o:
            seg = o.split("consts=", 1)[1].split(" ", 1)[0]
            consts += [c for c in seg.split(",") if c]
        if "func=" in o:
            seg = o.split("func=", 1)[1].split(" ", 1)[0]
            funcs += [c for c in seg.split(",") if c]
        if "jump=" in o:
            seg = o.split("jump=", 1)[1].split(" ", 1)[0]
            jumps += [c for c in seg.split(",") if c]
    out = {
        "name": exp.get("name"),
        "parameters": [p.get("name") for p in exp.get("parameters", [])],
        "kismet_line_count": len(lines),
        "calls": list(dict.fromkeys(calls)),
        "virtual_calls": list(dict.fromkeys(vfns)),
        "local_function_refs": list(dict.fromkeys(funcs)),
        "property_refs": list(dict.fromkeys(props)),
        "constants": list(dict.fromkeys(consts)),
        "jump_targets": list(dict.fromkeys(jumps)),
    }
    if include_ops:
        out["ops"] = ops
    return out


def summarize_blueprint(asset: dict) -> dict:
    exports = asset.get("exports", [])
    basename = asset["file"].rsplit("/", 1)[-1]
    top = next((e for e in exports if e.get("is_top_level")), None)
    cdo_props = {}
    cdo_raw = []
    for e in exports:
        if str(e.get("name", "")).startswith("Default__"):
            for p in e.get("properties", []) or []:
                if p.get("name") == "UberGraphFrame":
                    continue
                cdo_props[p["name"]] = clean_cdo_value(p.get("value"))
                cdo_raw.append({"name": p["name"], "type": p.get("type")})
    funcs = []
    for e in exports:
        if e.get("kind") == "function":
            inc = e["name"] in KEY_OPS.get(basename, set())
            funcs.append(summarize_function(e, inc))
    return {
        "asset_path": asset["asset_path"],
        "asset_file": asset["file"],
        "generated_class": top.get("name") if top else None,
        "export_count": len(exports),
        "cdo_properties": cdo_props,
        "cdo_property_types": {r["name"]: r["type"] for r in cdo_raw},
        "functions": funcs,
    }


def summarize_da(asset: dict) -> dict:
    exports = asset.get("exports", [])
    primary = next((e for e in exports if e.get("name") == asset["file"].rsplit("/", 1)[-1].replace(".uasset", "")), None)
    item_props = {}
    skill_map = None
    if primary:
        for p in primary.get("properties", []) or []:
            if p["name"] in DA_KEEP_PROPS:
                item_props[p["name"]] = clean_cdo_value(p.get("value"))
            if p["name"] == "SkillDataMap":
                skill_map = p.get("value")
    # Map serialized effect instance exports by name.
    instances = {}
    for e in exports:
        if not e.get("properties") or str(e.get("name", "")).startswith("Default__"):
            continue
        if e is primary:
            continue
        vals = {}
        for p in e["properties"]:
            if p["name"] == "bActivateAfterSkillMovie":
                continue
            vals[p["name"]] = clean_cdo_value(p.get("value"))
        instances[e["name"]] = {
            "export_type": e.get("export_type"),
            "properties": vals,
        }
    ranks = []
    if skill_map and skill_map.get("entries"):
        rdm = skill_map["entries"][0]["value"].get("RankDataMap", {})
        for ent in rdm.get("entries", []):
            effects = []
            for path in ent["value"].get("SkillEffects", {}).get("items", []):
                # path form: Class'/Game/.../DA_X.DA_X:InstanceName'
                m = re.search(r":([^']+)'?$", path)
                inst = m.group(1) if m else path
                ref = instances.get(inst, {})
                effects.append({
                    "instance": inst,
                    "class": ref.get("export_type") or path.split("'")[0],
                    "properties": ref.get("properties", {}),
                })
            ranks.append({"rank": ent["key"], "effects": effects})
    return {
        "asset_path": asset["asset_path"],
        "asset_file": asset["file"],
        "item_properties": item_props,
        "skill_type": (skill_map["entries"][0]["key"] if skill_map and skill_map.get("entries") else None),
        "ranks": ranks,
        "instances": instances,
    }


def load_probe(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bp", required=True, type=Path)
    ap.add_argument("--bp2", required=True, type=Path)
    ap.add_argument("--da", required=True, type=Path)
    ap.add_argument("--da2", required=True, type=Path)
    ap.add_argument("--state", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=REPO / "analysis" / "gameplay" / "bar_rules_blueprints.json")
    args = ap.parse_args()

    probes = {}
    blueprints = {}
    da_maps = {}
    specs = [
        ("bp_skill_effects", args.bp, "blueprints"),
        ("bp_effects_fam", args.bp2, "blueprints"),
        ("da_rank_maps_a", args.da, "da"),
        ("da_rank_maps_b", args.da2, "da"),
        ("state_abilities", args.state, "blueprints"),
    ]
    for name, path, kind in specs:
        d = load_probe(path)
        probes[name] = {
            "input_file": path.name,
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
            "tool": d.get("tool"),
            "cue4parse_version": d.get("cue4parse_version"),
            "engine": d.get("engine"),
            "requested_count": d.get("requested_count"),
            "loaded_count": d.get("loaded_count"),
            "failed_count": d.get("failed_count"),
        }
        for a in d.get("assets", []):
            if "exports" not in a:
                continue
            base = a["file"].rsplit("/", 1)[-1].replace(".uasset", "")
            if kind == "da":
                da_maps[base] = summarize_da(a)
            else:
                blueprints[base] = summarize_blueprint(a)
    out = {
        "schema": "dgps4.rev.bar_rules_blueprints/1",
        "task": "p04",
        "agent": "agent-3",
        "description": (
            "Compact derived evidence from cooked shipping-game Blueprints and "
            "BCS_SkillItemDataAsset rank maps, extracted with tools/gameplay/state_probe "
            "using the generated UE 5.8 usmap.  Regenerate from state_probe outputs with "
            "tools/gameplay/gen_bar_rules_blueprints.py.  Contains no game assets/binaries."
        ),
        "probe_commands": [
            "dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --mappings <usmap> --out <p04_bp_probe.json> --assets @p04_bp_assets.txt",
            "dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --mappings <usmap> --out <p04_bp2_probe.json> --assets @p04_bp2_assets.txt",
            "dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --mappings <usmap> --out <p04_da_probe.json> --assets @p04_da_assets.txt",
            "dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --mappings <usmap> --out <p04_da2_probe.json> --assets @p04_da2_assets.txt",
            "dotnet run --project tools/gameplay/state_probe -c Release --no-build -- --mappings <usmap> --out <p04_state_probe.json> --assets @p04_state_assets.txt",
        ],
        "probes": probes,
        "blueprints": blueprints,
        "da_rank_maps": da_maps,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out} bytes={len(text.encode('utf-8'))} sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()}")
    print(f"blueprints={len(blueprints)} da_maps={len(da_maps)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
