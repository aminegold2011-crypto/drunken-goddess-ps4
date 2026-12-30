#!/usr/bin/env python3
"""Derive p07 agent-4 compact flow artifacts (stdlib only).

Inputs:
  --raw-bp-dir DIR   directory containing bpdump_all.json and dump_wbmaingame.json
                     produced by tools/rev/p07_agent4_bpdump (not committed)
  --event-dir DIR    extracted event-script JSON dir
                     (default: <repo>/analysis/gameplay/extracted/event_scripts)
  --out-dir DIR      output directory (default: <repo>/analysis/rev)

Outputs:
  p07_agent4_bp_flow.json     compact Kismet statement summaries, wrapper entry
                              offsets, raw source hashes and canonical data hash
  p07_agent4_event_flow.json  result-flow EventScript command trees re-derived
                              from the committed extracted event-script JSON

The canonical data hashes (bp_data_sha256 / event_data_sha256) are SHA-256 over
UTF-8 JSON with sort_keys=True, separators=(",", ":"), ensure_ascii=True of the
data object (everything except the envelope metadata).

Usage:
  python tools/rev/p07_agent4_derive.py --raw-bp-dir work/p07 --out-dir analysis/rev
  python tools/rev/p07_agent4_derive.py --event-only --out-dir analysis/rev
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENT_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "event_scripts"
DEFAULT_OUT_DIR = REPO_ROOT / "analysis" / "rev"

CANON = dict(sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon_hash(obj) -> str:
    return sha_bytes(json.dumps(obj, **CANON).encode("utf-8"))


# ---------------------------------------------------------------------------
# Kismet expression summarizer (used by the BP flow half)
# ---------------------------------------------------------------------------

def _owner_short(v):
    """Resolve a UObject pointer-like dict to a short readable name."""
    if not isinstance(v, dict):
        return str(v)
    on = v.get("ObjectName")
    if isinstance(on, str):
        return on.replace("Class'", "").replace("'", "").replace("Function'", "").replace(
            "WidgetBlueprintGeneratedClass'", "")
    return ""


def _var_ref(v):
    """Return a readable variable reference for a blueprint variable/context."""
    if not isinstance(v, dict):
        return str(v)
    t = v.get("Token", "")
    if t == "EX_Context":
        rv = v.get("RValuePointer")
        if isinstance(rv, dict):
            base = _var_ref(rv)
            if base:
                return base
        oe = v.get("ObjectExpression")
        if isinstance(oe, dict):
            oref = _var_ref(oe)
            ce = v.get("ContextExpression")
            if isinstance(ce, dict):
                inner = _var_ref(ce)
                if oref and inner:
                    return f"{oref}.{inner}"
                if inner:
                    return inner
    var = v.get("Variable", v)
    if isinstance(var, dict):
        if "Property" in var and isinstance(var["Property"], dict):
            return str(var["Property"].get("Name"))
        if "Path" in var:
            path = ".".join(str(x) for x in var["Path"])
            own = _owner_short(var.get("ResolvedOwner", {}))
            return f"{own}.{path}" if own else path
        if "ObjectName" in var:
            return _owner_short(var)
    return ""


def ptrname(v):
    if isinstance(v, dict):
        if v.get("Token") == "EX_Context":
            return _var_ref(v)
        if "Property" in v:
            pr = v["Property"]
            return str(pr.get("Name") if isinstance(pr, dict) else pr)
        if "Path" in v:
            path = ".".join(str(x) for x in v["Path"])
            own = _owner_short(v.get("ResolvedOwner", {}))
            return f"{own}.{path}" if own else path
        if "Variable" in v:
            return ptrname(v["Variable"])
        if "ObjectName" in v:
            return str(v["ObjectName"])
    return str(v)[:80]


def summarize(e, depth=0):
    if not isinstance(e, dict):
        return repr(e)[:80]
    t = e.get("Token", "?")
    if t == "EX_EndOfScript":
        return "END"
    if t == "EX_Nothing":
        return "Nothing"
    if t in ("EX_True", "EX_False", "EX_Self", "EX_NothingInt32"):
        return t[3:]
    if t == "EX_Jump":
        return f"Jump @{e.get('CodeOffset')}"
    if t == "EX_JumpIfNot":
        return f"JumpIfNot @{e.get('CodeOffset')} if !({summarize(e.get('BooleanExpression', {}), depth + 1)})"
    if t == "EX_PushExecutionFlow":
        return f"PushFlow @{e.get('PushingAddress')}"
    if t == "EX_PopExecutionFlow":
        return "PopFlow"
    if t == "EX_PopExecutionFlowIfNot":
        return f"PopFlowIfNot !({summarize(e.get('BooleanExpression', {}), depth + 1)})"
    if t == "EX_ComputedJump":
        return f"ComputedJump({summarize(e.get('CodeOffsetExpression', {}), depth + 1)})"
    if t in ("EX_LocalFinalFunction", "EX_FinalFunction", "EX_LocalVirtualFunction", "EX_VirtualFunction", "EX_CallMath"):
        fn = e.get("Function", {})
        fname = fn.get("ObjectName", str(fn)) if isinstance(fn, dict) else str(fn)
        ps = e.get("Parameters", [])
        return f"CALL {fname}({', '.join(summarize(x, depth + 1) for x in ps)})"
    if t in ("EX_Let", "EX_LetObj", "EX_LetBool", "EX_LetWeakObjPtr", "EX_LetMulticastDelegate", "EX_LetValueOnPersistentFrame"):
        var = ptrname(e.get("Variable", e.get("AssigningProperty", {})))
        val = e.get("Expression", e.get("Assignment"))
        return f"{var} = {summarize(val, depth + 1)}"
    if t in ("EX_LocalVariable", "EX_InstanceVariable", "EX_LocalOutVariable"):
        ref = _var_ref(e)
        return ref if ref else t
    if t == "EX_Context":
        obj = summarize(e.get("ObjectExpression", {}), depth + 1)
        ce = e.get("ContextExpression", {})
        rv = e.get("RValuePointer")
        rvs = ptrname(rv) if rv else ""
        return f"CTX[{obj}]: {summarize(ce, depth + 1)}" + (f" -> {rvs}" if rvs else "")
    if t in ("EX_IntConst", "EX_FloatConst", "EX_ByteConst", "EX_Int64Const", "EX_StringConst", "EX_UnicodeStringConst", "EX_NameConst", "EX_ObjectConst", "EX_ClassConst"):
        return f"{t[3:]}({e.get('Value')})"
    if t == "EX_SwitchValue":
        return f"Switch({summarize(e.get('IndexTerm', {}), depth + 1)}) default@{e.get('EndGotoOffset')} cases={[(summarize(c.get('CaseIndexValueTerm', {}), depth + 1), c.get('NextOffset')) for c in e.get('Cases', [])]}"
    if t == "EX_Return":
        return f"Return({summarize(e.get('Expression', {}), depth + 1)})"
    if t == "EX_SetArray":
        return f"SetArray {summarize(e.get('AssigningProperty', {}), depth + 1)} = [{', '.join(summarize(x, depth + 1) for x in e.get('Elements', []))}]"
    if t == "EX_ArrayGetByRef":
        return f"{summarize(e.get('ArrayVariable', {}), depth + 1)}[{summarize(e.get('ArrayIndex', {}), depth + 1)}]"
    if t in ("EX_Cast", "EX_MetaCast"):
        return f"{t[3:]}({e.get('TargetType')}, {summarize(e.get('Target', e.get('Expression', {})), depth + 1)})"
    if t == "EX_SkipOffsetConst":
        return f"SkipOffset={e.get('Value')}"
    if t == "EX_TextConst":
        v = e.get("Value", {})
        if isinstance(v, dict):
            def txt(x):
                if isinstance(x, dict) and "Value" in x:
                    return str(x["Value"])
                return str(x)
            return f"Text({txt(v.get('TableIdString') or v.get('table'))}:{txt(v.get('KeyString') or v.get('key'))})"
        return f"Text({v})"
    if t == "EX_StructConst":
        s = e.get("Struct", {})
        sn = s.get("ObjectName", "") if isinstance(s, dict) else ""
        sn = sn.replace("Class'", "").replace("'", "")
        props = []
        for p in e.get("Properties", []):
            if isinstance(p, dict) and "StructExpression" in p:
                props.append(summarize(p["StructExpression"], depth + 1))
            elif isinstance(p, dict):
                props.append(summarize(p, depth + 1))
        return f"StructConst({sn}: {', '.join(props)})"
    # generic
    parts = []
    for k, v in e.items():
        if k in ("Token",):
            continue
        if isinstance(v, list):
            parts.append(f"{k}=[{', '.join(summarize(x, depth + 1) for x in v)}]")
        elif isinstance(v, dict):
            parts.append(f"{k}={summarize(v, depth + 1)}")
        else:
            parts.append(f"{k}={v}")
    return t + "(" + ", ".join(parts) + ")"


def compact_op(st):
    s = summarize(st)
    s = re.sub(r"Class'Default__(\w+)'", r"Default.\1", s)
    s = re.sub(r"WidgetBlueprintGeneratedClass'([^']+)'", r"\1", s)
    s = re.sub(r"Class'([\w]+):([\w]+)'", r"\1.\2", s)
    s = re.sub(r"Class'([\w]+)'", r"\1", s)
    s = re.sub(r"ObjectConst\(\{'ObjectName': \"([^\"]+)\"[^}]*\}\)", r"\1", s)
    s = re.sub(r"ObjectConst\(\{\}\)", "None", s)
    s = re.sub(r"EX_NoObject\(\)", "None", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:320]


# ---------------------------------------------------------------------------
# BP flow
# ---------------------------------------------------------------------------

BP_DETAIL_PKGS = [
    "BP_ChobiCommand_AddCoinBattleWin.uasset",
    "BP_ChobiCommand_HideCoinUI.uasset",
    "WB_MainGame.uasset",
    "GA_MainGameState_BustPlayer.uasset",
    "GA_MainGameState_GameOver.uasset",
    "WB_GameOver.uasset",
    "WB_Choise.uasset",
]
BP_SUMMARY_PKGS = [
    "GA_MainGameState_BustBartender.uasset",
    "GA_MainGameState_BustBoth.uasset",
    "WB_ChoiseHandItem_Right.uasset",
    "WB_ChoiseSimple.uasset",
    "WB_ChoiseSimpleButton.uasset",
    "WB_MainGame_HandCheckButton.uasset",
    "WB_OverkillBonus.uasset",
    "WB_GameOver_Gauge.uasset",
    "WB_GameOver_StatusUp.uasset",
]


def extract_entries(pkg):
    """Map wrapper function name -> entry byte offset (for functions that call ExecuteUbergraph_<Class>)."""
    entries = {}
    for fn, f in pkg["functions"].items():
        bc = f.get("script_bytecode")
        if not isinstance(bc, list):
            continue
        ub = [st for st in bc if isinstance(st, dict) and "ExecuteUbergraph_" in json.dumps(st)]
        for st in ub:
            s = json.dumps(st)
            m = re.search(r"Function'[\w]+:ExecuteUbergraph_(\w+)'", s)
            if not m:
                continue

            # find IntConst entry byte offset in the call parameters
            def find_int(o):
                if isinstance(o, dict):
                    if o.get("Token") == "EX_IntConst":
                        return o.get("Value")
                    for v in o.values():
                        r = find_int(v)
                        if r is not None:
                            return r
                elif isinstance(o, list):
                    for v in o:
                        r = find_int(v)
                        if r is not None:
                            return r
                return None

            intr = find_int(st)
            if intr is not None:
                entries[fn] = {"entry": intr, "ubergraph": "ExecuteUbergraph_" + m.group(1)}
    return entries


def build_bp_flow(raw1: bytes, raw2: bytes):
    d1 = json.loads(raw1.decode("utf-8"))
    d2 = json.loads(raw2.decode("utf-8"))
    pkgs_all = {}
    pkgs_all.update(d1["packages"])
    pkgs_all.update(d2["packages"])

    by_short = {}
    for k, p in pkgs_all.items():
        short = k.split("/")[-1]
        by_short[short] = (k, p)

    packages = {}
    for short, detail in [(s, True) for s in BP_DETAIL_PKGS] + [(s, False) for s in BP_SUMMARY_PKGS]:
        assert short in by_short, short
        key, p = by_short[short]
        structs = []
        for s in p.get("structs", []):
            structs.append({"name": s["name"], "class": s["class"], "super": s.get("super"),
                            "expr_count": s.get("script_expression_count", 0)})
        entries = extract_entries(p)
        ubergraphs = {}
        for fn, e in entries.items():
            if fn.startswith("ExecuteUbergraph"):
                continue
            ug = e["ubergraph"]
            ubergraphs.setdefault(ug, []).append({"wrapper": fn, "entry": e["entry"]})

        fns = {}
        for fn in sorted(p["functions"], key=lambda x: (not x.startswith("ExecuteUbergraph"), x)):
            f = p["functions"][fn]
            bc = f.get("script_bytecode")
            if not isinstance(bc, list):
                bc = []
            offs = f.get("statement_offsets") or []
            raw_fn = {
                "class": f.get("class"),
                "outer": f.get("outer"),
                "script_expression_count": f.get("script_expression_count"),
                "statement_offsets": offs,
                "script_bytecode": bc,
            }
            item = {
                "expr_count": len(bc),
                "raw_sha256": canon_hash(raw_fn),
            }
            # statement offsets only meaningful for ubergraphs (and linear functions)
            if fn.startswith("ExecuteUbergraph") and offs:
                item["first_offset"] = offs[0] if offs else None
                item["last_offset"] = offs[-1] if offs else None
            if detail:
                stmts = []
                for i, st in enumerate(bc):
                    op = compact_op(st)
                    off = offs[i] if i < len(offs) else None
                    stmts.append({"i": i, "off": off, "op": op})
                item["statements"] = stmts
            fns[fn] = item
        pk = {
            "asset_path": key,
            "exports": p.get("exports"),
            "structs": structs,
            "entries": ubergraphs,
            "functions": fns,
        }
        if short == "WB_MainGame.uasset":
            pk["note"] = "dumped separately (dump_wbmaingame.json) with filter Art/UI/MainGame/WB_MainGame.uasset; 6 functions (1 ubergraph + 5 wrappers/events)"
        packages[short] = pk

    data = {
        "packages": packages,
        "counts": {
            "packages": len(packages),
            "detail_packages": len(BP_DETAIL_PKGS),
            "summary_packages": len(BP_SUMMARY_PKGS),
            "statements": sum(len(f.get("statements", [])) for p in packages.values() for f in p["functions"].values()),
        },
    }
    meta = {
        "schema": "dgps4.p07_agent4_bp_flow/1",
        "title": "p07 agent-4 decoded Kismet bytecode: result commands, result abilities, growth/gameover widgets",
        "source": {
            "raw_dump_sources": [
                {"file": "bpdump_all.json", "bytes": len(raw1), "sha256": sha_bytes(raw1)},
                {"file": "dump_wbmaingame.json", "bytes": len(raw2), "sha256": sha_bytes(raw2)},
            ],
            "method": "CUE4Parse 1.2.2.202612 DefaultFileProvider over original paks, ReadScriptData=true, usmap from UsmapGenerator(exe); raw dumper tools/rev/p07_agent4_bpdump/; compacted by tools/rev/p07_agent4_derive.py",
            "derived_by": "tools/rev/p07_agent4_derive.py",
            "exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        },
        "bp_data_sha256": canon_hash(data),
    }
    return {**meta, **data}


# ---------------------------------------------------------------------------
# Event flow
# ---------------------------------------------------------------------------

RESULT_CLASSES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BCS_ChobiCommand_ShowOverkillBonus",
    "BCS_ChobiCommand_HideOverkillBonus",
    "BCS_ChobiCommand_ShowGrowthScreen",
    "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
    "BCS_ChobiCommand_ShowLevelUp",
    "BCS_ChobiCommand_RetryFromSearchOnRetry",
    "BCS_ChobiCommand_RetryFromPreviousSearchOnRetry",
    "BCS_ChobiCommand_RetryFromLastBattleOnRetry",
    "BCS_ChobiCommand_RestartMainGame",
    "BCS_ChobiCommand_StartSearchMode",
    "BCS_ChobiCommand_ShowBlackBelt",
    "BCS_ChobiCommand_TiltBoard",
    "BCS_ChobiCommand_AchieveEnding",
    "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_HideEnding",
    "BCS_ChobiCommand_WaitNext",
    "BCS_ChobiCommand_ChangeComicImage",
    "BCS_ChobiCommand_PlayFamAnim",
    "BCS_ChobiCommand_SetDrunkEffectLevel",
    "BCS_ChobiCommand_StartComic",
    "BCS_ChobiCommand_StopBGM",
    "BCS_ChobiCommand_PlayBGM",
    "CBS_Command_RunScript",
    "CBS_Command_If",
    "CBS_Command_Switch",
    "CBS_Command_Jump",
    "CBS_Command_Wait",
]

DETAIL_SCRIPTS = [
    "CS_Battle_Win", "CS_Battle_Draw", "CS_Battle_Lose", "CS_Battle_GameOver",
    "CS_EVENT_010_00", "CS_EVENT_020_00", "CS_EVENT_100_00", "CS_EVENT_110_00",
    "CS_EVENT_110_01", "CS_EVENT_110_03", "CS_EVENT_230_00", "CS_EVENT_GoddessFragment_00",
    "CS_EVENT_END02_00", "CS_EVENT_END03_00", "CS_EVENT_END05_00", "CS_EVENT_END06_00",
    "CS_EVENT_END07_01", "CS_EVENT_END08_00", "CS_EVENT_END09_00", "CS_EVENT_END10_00",
    "CS_EVENT_CHALLENGE_100_00", "CS_Search_StartFromLose", "CS_Search_GetKey_Gold", "CS_Search_GetKey_Silver",
]


def compact_val(v):
    if isinstance(v, dict):
        if "Text" in v and isinstance(v["Text"], dict):
            return {"Text": v["Text"]}
        if "asset" in v and isinstance(v["asset"], str):
            return {"asset": v["asset"].split("/")[-1]}
        if "$ref" in v and len(v) <= 2:
            return {"ref": v["$ref"].split("/")[-1]}
        if "Value" in v and len(v) <= 3 and not isinstance(v["Value"], (dict, list)):
            return {"Value": v["Value"]}
        if set(v.keys()) <= {"X", "Y", "Z"}:
            return {k: round(float(x), 4) for k, x in v.items()}
        out = {}
        for k, x in v.items():
            if k in ("$type",):
                continue
            out[k] = compact_val(x)
            if len(json.dumps(out, ensure_ascii=False)) > 180:
                break
        return out
    if isinstance(v, list):
        return [compact_val(x) for x in v[:16]]
    return v


def cmd_props(cls, props):
    keep = {}
    for k, v in props.items():
        if k in ("Cases", "ThenCommands", "ElseCommands", "Commands", "Conditions", "ElseParams", "ThenParams"):
            continue
        keep[k] = compact_val(v)
    return keep


class ScriptTree:
    def __init__(self, asset):
        self.a = asset
        self.objs = asset.get("objects", {})
        self.refs = []
        self.classes = {}

    def obj(self, idx):
        return self.objs.get(str(idx), {})

    def collect_assets(self, v):
        if isinstance(v, dict):
            if isinstance(v.get("asset"), str):
                p = v["asset"]
                name = p.split("/")[-1]
                if name.startswith("CS_") or "/EventScript/" in p:
                    self.refs.append(name)
            for x in v.values():
                self.collect_assets(x)
        elif isinstance(v, list):
            for x in v:
                self.collect_assets(x)

    def count_cls(self, cls):
        self.classes[cls] = self.classes.get(cls, 0) + 1

    def node(self, ref):
        if not (isinstance(ref, dict) and "$ref" in ref):
            return None
        idx = ref["$ref"].split("/")[-1]
        return self.cmd(idx)

    def cmd(self, idx):
        o = self.obj(idx)
        cls = o.get("className", "?")
        props = o.get("properties", {})
        self.count_cls(cls)
        self.collect_assets(props)
        out = {"i": idx, "cls": cls, "props": cmd_props(cls, props)}
        if cls == "CBS_Command_If":
            conds = []
            for c in props.get("Conditions", []):
                ci = c["$ref"].split("/")[-1]
                co = self.obj(ci)
                ccls = co.get("className", "?")
                self.count_cls(ccls)
                cprops = co.get("properties", {})
                self.collect_assets(cprops)
                conds.append({"i": ci, "cls": ccls, "props": {k: compact_val(v) for k, v in cprops.items()}})
            out["conditions"] = conds
            out["then"] = [x for x in (self.node(r) for r in props.get("ThenCommands", [])) if x]
            if props.get("ElseCommands"):
                out["else"] = [x for x in (self.node(r) for r in props.get("ElseCommands", [])) if x]
        elif cls == "CBS_Command_Switch":
            cases = []
            for c in props.get("Cases", []):
                ci = c["$ref"].split("/")[-1]
                co = self.obj(ci)
                ccls = co.get("className", "?")
                self.count_cls(ccls)
                cprops = co.get("properties", {})
                self.collect_assets(cprops)
                case = {"i": ci, "cls": ccls,
                        "props": {k: compact_val(v) for k, v in cprops.items()
                                  if k not in ("ThenCommands", "Commands", "ElseCommands", "Conditions")}}
                sub = cprops.get("ThenCommands") or cprops.get("Commands") or []
                if sub:
                    case["then"] = [x for x in (self.node(r) for r in sub) if x]
                cases.append(case)
            out["cases"] = cases
        elif cls in ("CBS_Command_Repeat", "CBS_Command_While", "CBS_Command_Weight"):
            for key in ("Commands", "ThenCommands", "ElseCommands"):
                if props.get(key):
                    out[key.lower()] = [x for x in (self.node(r) for r in props[key]) if x]
        return out

    def run(self):
        cmds = [x for x in (self.node(r) for r in self.a["properties"].get("Commands", [])) if x]
        return {
            "name": self.a["name"],
            "exportIndex": self.a.get("exportIndex"),
            "top_commands": len(self.a["properties"].get("Commands", [])),
            "commands": cmds,
            "script_refs": sorted(set(self.refs)),
            "class_counts": dict(sorted(self.classes.items())),
        }


def build_event_flow(event_dir: Path):
    files = sorted(event_dir.glob("*.json"))
    assert files, f"no event script json in {event_dir}"
    src_info = []
    usages = {}
    ref_graph = {}
    detail = {}
    asset_index = {}
    for p in files:
        raw = p.read_bytes()
        src_info.append({"file": f"analysis/gameplay/extracted/event_scripts/{p.name}",
                         "bytes": len(raw), "sha256": sha_bytes(raw)})
        d = json.loads(raw.decode("utf-8"))
        for a in d["assets"]:
            name = a["name"]
            asset_index[name] = {
                "category": d["category"],
                "file": p.name,
                "exportIndex": a.get("exportIndex"),
                "objects": len(a.get("objects", {})),
                "top_commands": len(a["properties"].get("Commands", [])),
            }
            t = ScriptTree(a)
            tree = t.run()
            for cls, cnt in tree["class_counts"].items():
                usages.setdefault(cls, {"count": 0, "assets": []})
                usages[cls]["count"] += cnt
                usages[cls]["assets"].append(name)
            if tree["script_refs"]:
                ref_graph[name] = tree["script_refs"]
            if name in DETAIL_SCRIPTS:
                detail[name] = tree
    missing = [n for n in DETAIL_SCRIPTS if n not in detail]
    assert not missing, missing

    # command usage restricted to result-relevant classes
    cmd_usage = {c: {"count": usages.get(c, {}).get("count", 0),
                     "assets": sorted(usages.get(c, {}).get("assets", []))} for c in RESULT_CLASSES}

    data = {
        "source_files": src_info,
        "asset_index": dict(sorted(asset_index.items())),
        "detail_scripts": detail,
        "command_usage": cmd_usage,
        "script_refs": dict(sorted(ref_graph.items())),
        "counts": {
            "source_files": len(src_info),
            "assets": len(asset_index),
            "detail_scripts": len(detail),
            "result_classes": len(RESULT_CLASSES),
        },
    }
    meta = {
        "schema": "dgps4.p07_agent4_event_flow/1",
        "title": "p07 agent-4 result-flow EventScript command trees derived from committed extracted/event_scripts JSON",
        "source_dir": "analysis/gameplay/extracted/event_scripts",
        "derived_by": "tools/rev/p07_agent4_derive.py",
        "event_data_sha256": canon_hash(data),
    }
    return {**meta, **data}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-bp-dir", help="directory with bpdump_all.json and dump_wbmaingame.json")
    ap.add_argument("--event-dir", default=str(DEFAULT_EVENT_DIR))
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    ap.add_argument("--event-only", action="store_true", help="skip the BP flow half")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.event_only:
        if not args.raw_bp_dir:
            ap.error("--raw-bp-dir is required unless --event-only is given")
        raw_dir = Path(args.raw_bp_dir)
        raw1 = (raw_dir / "bpdump_all.json").read_bytes()
        raw2 = (raw_dir / "dump_wbmaingame.json").read_bytes()
        bp = build_bp_flow(raw1, raw2)
        bp_path = out_dir / "p07_agent4_bp_flow.json"
        bp_path.write_text(json.dumps(bp, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {bp_path} counts={bp['counts']} bp_data_sha256={bp['bp_data_sha256']}")

    ev = build_event_flow(Path(args.event_dir))
    ev_path = out_dir / "p07_agent4_event_flow.json"
    ev_path.write_text(json.dumps(ev, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {ev_path} counts={ev['counts']} event_data_sha256={ev['event_data_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
