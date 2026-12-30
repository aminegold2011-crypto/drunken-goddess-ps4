#!/usr/bin/env python3
"""Build analysis/gameplay/eventscript_catalog.json + docs/gameplay/eventscript_catalog.md.

Task p54: deterministic EventScript opcode/handler catalog and decoded reference
for all 126 cooked CBS_ScriptAsset packages.

The builder reads only committed derived artifacts:

  analysis/gameplay/event_scripts.json                 (b04 inventory + payload hex)
  analysis/gameplay/event_scripts_decoded.json        (r02 decoded reference)
  analysis/gameplay/event_command_schema.json         (r02 schema catalog)
  analysis/gameplay/event_command_handlers.json       (r27 handler classification)
  analysis/gameplay/eventscript_exe_links.json        (p54 exe links sidecar)
  analysis/gameplay/event_bp_command_bytecode.json    (p54 BP K2 bytecode sidecar)
  analysis/gameplay/classes.json                      (class/registration metadata)

It never reads original game files.  Output is LF-only JSON + Markdown and is
byte-for-byte deterministic.  Use ``--check`` to verify committed outputs
match a fresh build without writing.

Usage:
    python tools/gameplay/build_eventscript_catalog.py
    python tools/gameplay/build_eventscript_catalog.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]

SCHEMA = "dgps4.eventscript_catalog/1"
DEFAULT_JSON = "analysis/gameplay/eventscript_catalog.json"
DEFAULT_MD = "docs/gameplay/eventscript_catalog.md"

SOURCE_FILES = [
    ("inventory", "analysis/gameplay/event_scripts.json"),
    ("decoded", "analysis/gameplay/event_scripts_decoded.json"),
    ("schema", "analysis/gameplay/event_command_schema.json"),
    ("handlers", "analysis/gameplay/event_command_handlers.json"),
    ("exe_links", "analysis/gameplay/eventscript_exe_links.json"),
    ("bp_bytecode", "analysis/gameplay/event_bp_command_bytecode.json"),
    ("classes", "analysis/gameplay/classes.json"),
]

UNKNOWN_BP_CLASSES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BP_ChobiCommand_HideSelectGlassGuide_C",
    "BP_ChobiCommand_ShowSelectGlassGuide_C",
]

# Concise, evidence-tagged semantics read by agent-33 from the interim p38
# decompiled handler C files (not yet merged to main).  Addresses are in the
# shipping executable and match eventscript_exe_links.json.
EXE_SEMANTICS: Dict[str, dict] = {
    "CBS_Command_If": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_If_Execute 0x14448e340; condition wrapper 0x144486ff0; condition evaluate 0x144480730; frame push 0x144486e60",
        "behavior": (
            "Returns 0 when the command has no context. Iterates Conditions in authored order and evaluates each non-null "
            "entry via 0x144486ff0 (binds evaluation context, calls 0x144480730, XORs the byte result with 1 when bNegate "
            "at +0x28 is set). A null condition entry is treated as true. After all pass it pushes ThenCommands (frame "
            "descriptor UNK_14755c360); otherwise it pushes ElseCommands (UNK_14755c370); returns 1. Stops early returning "
            "1 if the context generation (+0x114) changes or context state byte (+0x110) becomes 3 or 4."
        ),
    },
    "CBS_Command_Switch": {
        "confidence": "confirmed_for_dispatch_partial_for_case_helper",
        "evidence": "CBS_Command_Switch_Execute 0x14448f070; case condition helper 0x14448e290 (not decompiled in interim set); frame push 0x144486e60",
        "behavior": (
            "Returns 0 when the command has no context. Iterates Cases in authored order; for each non-null case calls "
            "0x14448e290(case+0x80, context, &matched_flag). If that helper returns 0, Execute returns 1 immediately "
            "(the reason is unresolved because 0x14448e290 is not decompiled). If the matched flag is set, Execute "
            "replaces SelectedCase (+0x90) with a one-element array holding the matched case pointer, pushes a nested "
            "frame via 0x144486e60 (descriptor UNK_147560508) and returns 1. If no case matches, returns 0. The r02 "
            "inference that all Conditions in a Case must pass (empty Conditions = default) is consistent with the "
            "observed scripts but has not been confirmed against 0x14448e290."
        ),
        "notes": "Cases and SelectedCase are observed only as authored Cases (SelectedCase omitted/empty in all 57 switches).",
    },
    "CBS_Command_Case": {
        "confidence": "partial",
        "evidence": "CBS_Command_Case ctor 0x14448e100; Switch 0x14448f070 calls 0x14448e290(case+0x80); slot84 0x14448e150 is shared with CBS_Command_Weight_Execute",
        "behavior": (
            "Data node consumed by Switch: Switch reads its Conditions array at +0x80 directly. Its own slot84 points at "
            "0x14448e150, the same code address as CBS_Command_Weight_Execute (likely linker folding); the interim p38 "
            "decompiled set has no distinct Case handler, so direct Case execution semantics are unresolved. Conditions "
            "and Commands are both arrays of object references; both can be omitted (43 and 23 of 262 cases respectively)."
        ),
    },
    "CBS_Command_Weight": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_Weight ctor 0x14448f210 (writes +0x80=0x3f800000, +0x88=0, +0x90=0); Execute 0x14448e150",
        "behavior": (
            "Execute builds a pending nested-frame object (descriptor UNK_14755b250), calls frame push 0x144486e60 and "
            "returns 1. Constructor defaults Weight at +0x80 to 1.0f and Commands (+0x88 TArray) to empty. In the 475 "
            "observed exports Weight is omitted in every one and Commands is always serialized; candidates in Random all "
            "reference CBS_Command_Weight (475/475), and Random reads float +0x80 as each candidate's weight."
        ),
    },
    "CBS_Command_Random": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_Random_Execute 0x14448e6b0 (884 B decompiled)",
        "behavior": (
            "Reads Candidates array (+0x80, count at +0x88) and copies each candidate's float +0x80 (null candidate "
            "= 0.0) into a temporary array. Draws u=(rand() & 0x7fff) * 3.051851e-05 and sums only finite weights > 0.0, "
            "remembering the last positive finite index. If the total is > 0, clamps u to [0,1], walks the candidates "
            "accumulating finite positive weights, and selects the first prefix where u*total < cumulative sum (or the "
            "last positive finite index if the loop completes). If a selected candidate is non-null, writes it as a "
            "one-element SelectedCandidate (+0x90) array and pushes a nested frame (descriptor UNK_14755f980). If the "
            "total is not > 0 or no positive finite index exists, no candidate/frame is pushed. Because all 475 Weight "
            "objects omit Weight and the native ctor sets 1.0f, all observed candidates have weight 1.0 (no BP/BCS "
            "Weight override exists in the dataset)."
        ),
    },
    "CBS_Command_Jump": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_Jump_Execute 0x14448e4d0; jump register 0x14448aa80",
        "behavior": (
            "Execute fetches context (+0x30) and, when non-null, calls 0x14448aa80(context, this); always returns 0. "
            "0x14448aa80 writes this command to context jump target +0xb8 only if this is the context's current command "
            "(+0xc8), context generation +0x114 equals command +0x40, context state +0x110 is not 3/4, and command "
            "sequence +0x44 equals context +0x118. Observed 65 exports all serialize Label and TargetPath; TargetPath "
            "Index values are top-level execution-order positions (validated 0 <= Index < top-level node count); "
            "bBackward=true appears in 2 exports and is otherwise omitted (ctor default false)."
        ),
    },
    "CBS_Command_RunScript": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_RunScript_Execute 0x14448eb60; resolver call 0x144484390; missing-target diagnostic string UNK_14756c310; frame push 0x144486e60",
        "behavior": (
            "Execute calls resolver 0x144484390 on the Script instanced struct (+0x80). If resolution returns null it "
            "logs the diagnostic literal at UNK_14756c310 and returns 0 without pushing a nested script. When resolved, "
            "it validates the target script against the current context and runtime state, collects command objects, "
            "pushes a nested frame (UNK_147560120) and returns 1. It does not substitute or redirect to a similarly named "
            "asset. SubCommands (+0x90) is omitted in all 153 observed exports (empty ctor default)."
        ),
    },
    "CBS_Command_Wait": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Command_Wait ctor 0x14448f1b0 (+0x80=0.0); Execute 0x14448f1f0; wait helper 0x144486710",
        "behavior": (
            "Execute loads Seconds (+0x80 float), calls wait helper 0x144486710 and returns 1. The helper clears "
            "transient fields, sets wait flag +0x4d=1, forces seconds to 0 when context +0x135 is set, clamps negative "
            "seconds to 0 and registers a timer on the command (when the resolved context actor exists it schedules a "
            "latent timer for seconds > 0, otherwise calls 0x144485fc0 for an immediate timer; when no actor context "
            "exists it still creates the timer object with the clamped delay). All 429 observed Wait exports "
            "explicitly serialize Seconds (47 distinct values, none omitted)."
        ),
    },
    "CBS_Command_CallFunction": {
        "confidence": "partial",
        "evidence": "CBS_Command_CallFunction_Execute 0x14448da90 (1245 B decompiled); ctor 0x14448d3a0",
        "behavior": (
            "Reads FunctionName (+0x80 FName) and resolves a function on the evaluation/context object hierarchy; the "
            "interim p38 decompilation is 1245 B and not yet distilled into an argument-by-argument call contract. "
            "Observed 13 exports serialize only FunctionName (8 distinct names); Args is omitted in all 13 (ctor default "
            "empty array)."
        ),
    },
    "CBS_Command_Comment": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "shared slot84 0x144480680 leaf return 0",
        "behavior": "No-op. Slot84 executes a 3-byte leaf returning 0; no serialized own properties. 1547 exports (largest class).",
    },
    "CBS_Command_Label": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "shared slot84 0x144480680 leaf return 0; ctor 0x14448e500 (Name +0x80 FName None)",
        "behavior": "No-op at runtime (leaf returns 0). Stores jump target label in Name (+0x80); 27 exports with 27 distinct names. Every Jump exports Label equal to the Label.Name at its TargetPath index.",
    },
    "CBS_Command_Log": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "shared slot84 0x144480680 leaf return 0; ctor 0x14448e590 (Verbosity +0x80 byte 0)",
        "behavior": "Uses the shared leaf-return-0 slot84; 2 exports and neither serializes Verbosity (ctor default 0). Log output side effects are not implemented by the slot itself and remain an open runtime detail.",
    },
    "CBS_Condition_ArgBool": {
        "confidence": "partial",
        "evidence": "CBS_Condition_ArgBool_Evaluate 0x14448f2a0; ctor 0x14448f260",
        "behavior": (
            "Calls 0x144487040 to resolve the argument container/context and returns 0 when absent. Reads the bool for "
            "Key (+0x38 FName) via 0x144487660; when that lookup succeeds it returns the bool. On lookup failure the "
            "decompiled code queries subsystem/base archives (0x14447c820 / 0x14447c740, +0xc0/+0xd0) but the available "
            "decompilation returns the zero-initialized out byte; the fallback value contract is unresolved. The base "
            "wrapper XORs the result with 1 when bNegate (+0x28) is set. Observed only 1 export (Key='IsFirst', "
            "bNegate omitted)."
        ),
    },
    "CBS_Condition_ArgInt": {
        "confidence": "partial",
        "evidence": "CBS_Condition_ArgInt_Evaluate 0x14448f3d0; compare helper 0x14448d300; ctor 0x14448f390 (Key+0x38, Op+0x40=0, Value+0x44=0)",
        "behavior": (
            "Calls 0x144487040 to resolve the argument container/context and returns immediately when it is null. "
            "Reads an int for Key (+0x38 FName) via 0x1444876a0 and, when found, tail-calls compare helper "
            "0x14448d300(Op at +0x40, actual, Value at +0x44). On lookup failure the decompiled code reads subsystem/base "
            "archives (0x14447c820 / 0x14447c740, +0xc0/+0xd0) into a separate local but the compare call still uses the "
            "initial zero out slot, so the fallback value contract is unresolved. Ctor defaults Key=None, Op=Equal(0), "
            "Value=0; base wrapper applies bNegate. Observed 59 exports: Key always present (TrickRank 40, FamSkillID 18, "
            "PartnerFamSkillID 1), Op present once (GreaterOrEqual), Value present 49 / omitted 10 (default 0), bNegate omitted 59."
        ),
    },
    "CBS_Condition_ResultIndex": {
        "confidence": "confirmed_against_decompiled_handler",
        "evidence": "CBS_Condition_ResultIndex_Evaluate 0x14448f730; compare helper 0x14448d300; ctor 0x14448f6f0 (Op+0x38=0, Value+0x3c=1)",
        "behavior": (
            "Resolves evaluation context (0x144487040); if present reads result index via 0x144487810 and calls compare "
            "helper 0x14448d300(Op at +0x38, result, Value at +0x3c); returns 1 when compare succeeds, else 0. Base "
            "wrapper applies bNegate. Ctor defaults Op=Equal(0), Value=1. Observed 70 exports: Op omitted all 70 (Equal), "
            "Value present 51 / omitted 19 (default 1), bNegate omitted all 70."
        ),
    },
    "CBS_Command_Dialogue": {
        "confidence": "partial",
        "evidence": "CBS_Command_Dialogue execute/slot84 0x144486700 calls helper 0x1444807a0 and returns 1; not in cooked schema/observed classes",
        "behavior": "Native base handler exists (16 B: call 0x1444807a0; return 1). No observed script export uses CBS_Command_Dialogue directly; scripts use the derived class BCS_ChobiCommand_Dialogue (978 exports, execute 0x144d7c790). The helper's dialogue behavior has not been analyzed in detail.",
    },
}

BP_BEHAVIOR_NOTES: Dict[str, str] = {
    "BP_ChobiCommand_AddCoinBattleWin_C": (
        "Cooked Blueprint command, zero serialized properties. K2 bytecode: Execute tail-calls ExecuteUbergraph with "
        "entry offset 182. The ubergraph evaluates CBS_Command::Execute as its context step, resolves "
        "BCS_MainGameSubsystem via SubsystemBlueprintLibrary::GetWorldSubsystem, calls CalcVictoryCoinReward, "
        "resolves BCS_PlayerProgressSubsystem via GetGameInstanceSubsystem and calls AddCoin, then calls "
        "WidgetBlueprintLibrary::GetAllWidgetsOfClass for WB_MainGame_C and Array_Get(0) (no Array_IsNotEmpty guard "
        "in this package), invokes local virtual 'Pop Coin UI' on the returned widget context, calls "
        "KismetSystemLibrary::Delay(0.5), and calls CBS_Command::FinishExecute."
    ),
    "BP_ChobiCommand_HideCoinUI_C": (
        "Cooked Blueprint command, zero serialized properties. K2 bytecode: Execute tail-calls ExecuteUbergraph with "
        "entry offset 279. The ubergraph calls GetAllWidgetsOfClass for WB_MainGame_C, guards with "
        "KismetArrayLibrary::Array_IsNotEmpty, takes Array_Get(0), invokes local virtual 'Out Coin UI' on that widget "
        "context, and calls CBS_Command::Execute/FinishExecute."
    ),
    "BP_ChobiCommand_HideSelectGlassGuide_C": (
        "Cooked Blueprint command, zero serialized properties. K2 bytecode: Execute tail-calls ExecuteUbergraph with "
        "entry offset 301. The ubergraph calls GetAllWidgetsOfClass for WB_MainGame_C, guards with Array_IsNotEmpty, "
        "takes Array_Get(0), reads the WB_MainGame_C instance property 'SelectGlassGuide' "
        "(WB_MainGame_SelectGlassGuide_C), invokes local virtual 'StartOut' on it, and calls "
        "CBS_Command::Execute/FinishExecute."
    ),
    "BP_ChobiCommand_ShowSelectGlassGuide_C": (
        "Cooked Blueprint command, zero serialized properties. K2 bytecode: Execute tail-calls ExecuteUbergraph with "
        "entry offset 301. The ubergraph calls GetAllWidgetsOfClass for WB_MainGame_C, guards with Array_IsNotEmpty, "
        "takes Array_Get(0), reads the WB_MainGame_C instance property 'SelectGlassGuide' "
        "(WB_MainGame_SelectGlassGuide_C), invokes local virtual 'StartIn' on it, and calls "
        "CBS_Command::Execute/FinishExecute."
    ),
}

UNUSED_BP_NOTES: Dict[str, str] = {
    "BP_ChobiCommand_HideLetterBox": (
        "Cooked BP package present in EventScript/Command but zero script exports instantiate its class. K2 bytecode: "
        "Execute tail-calls ExecuteUbergraph at entry offset 262; the ubergraph calls GetAllWidgetsOfClass for "
        "WB_SharedDialogue_C, guards with Array_IsNotEmpty / Array_Get(0), invokes local virtual 'HideLetterBox', and "
        "calls CBS_Command::Execute/FinishExecute."
    ),
    "BP_ChobiCommand_ShowLetterBox": (
        "Cooked BP package present in EventScript/Command but zero script exports instantiate its class. K2 bytecode: "
        "Execute tail-calls ExecuteUbergraph at entry offset 262; the ubergraph calls GetAllWidgetsOfClass for "
        "WB_SharedDialogue_C, guards with Array_IsNotEmpty / Array_Get(0), invokes local virtual 'ShowLetterBox', and "
        "calls CBS_Command::Execute/FinishExecute."
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Tuple[Any, dict]:
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), {
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
    }


def canon(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def clip(text: str, limit: int = 150) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def shape_of(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "enum" if "::" in value else "string"
    if isinstance(value, list):
        inner = sorted({shape_of(x) for x in value})
        return "array[" + ("|".join(inner) if inner else "empty") + "]"
    if isinstance(value, dict):
        keys = sorted(value.keys())
        if keys == ["name", "package_index"]:
            return "object_ref"
        if "history_type" in value:
            return "ftext:" + str(value.get("history_type"))
        if "instanced_struct" in value:
            props = value["instanced_struct"].get("properties", {})
            return "instanced_struct{" + ",".join(sorted(props.keys())) + "}"
        return "dict{" + ",".join(keys) + "}"
    return type(value).__name__


def walk_values(value: Any) -> Iterable[Any]:
    yield value
    if isinstance(value, dict):
        for v in value.values():
            yield from walk_values(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk_values(v)


def iter_refs(value: Any) -> Iterable[dict]:
    for v in walk_values(value):
        if isinstance(v, dict) and sorted(v.keys()) == ["name", "package_index"]:
            yield v


def iter_ftexts(value: Any) -> Iterable[dict]:
    for v in walk_values(value):
        if isinstance(v, dict) and "history_type" in v:
            yield v


def sorted_counter(counter: Counter) -> Dict[str, int]:
    return {k: int(counter[k]) for k in sorted(counter)}


def pct(part: int, total: int) -> str:
    return "0%" if total == 0 else f"{100.0 * part / total:.1f}%"


def md_escape(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


# ---------------------------------------------------------------------------
# Loading + derived indexes
# ---------------------------------------------------------------------------


def load_sources(repo: Path) -> Tuple[Dict[str, Any], Dict[str, dict]]:
    loaded: Dict[str, Any] = {}
    sources: Dict[str, dict] = {}
    for key, rel in SOURCE_FILES:
        path = repo / rel
        data, meta = load_json(path)
        loaded[key] = data
        entry = {"path": rel, "bytes": meta["bytes"], "sha256": meta["sha256"]}
        if isinstance(data, dict) and isinstance(data.get("schema"), str):
            entry["schema"] = data["schema"]
        sources[key] = entry
    return loaded, sources


def sidecar_class_links(exe_links: dict, classes_doc: dict) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    known: Dict[str, str] = {}
    for section in ("chobiscript_classes", "native_classes"):
        for rec in classes_doc.get(section, {}).get("classes", []):
            reg = (rec.get("reflection") or {}).get("registration_func_va")
            if reg:
                known[rec["name"]] = reg.lower()

    def enrich(entry: dict, kind: str) -> dict:
        out = {
            "status": "native_handler",
            "family": entry.get("family"),
            "parent": entry.get("parent"),
            "vtable": entry.get("vtable"),
            "slot84_va": entry.get("slot84_va"),
            "ctor_va": entry.get("ctor_va"),
            "registration_func_va": entry.get("registration_func_va"),
            "in_schema": bool(entry.get("in_schema")),
        }
        if kind == "command":
            out["execute_va"] = entry.get("execute_va")
            out["in_handlers"] = bool(entry.get("in_handlers"))
        else:
            out["evaluate_va"] = entry.get("evaluate_va")
        want = known.get(entry["name"])
        if want is not None and entry.get("registration_func_va"):
            out["classes_json_registration_matches"] = int(want, 16) == int(entry["registration_func_va"], 16)
        else:
            out["classes_json_registration_matches"] = None
        return out

    cmds = {n: enrich(e, "command") for n, e in exe_links.get("commands", {}).items()}
    conds = {n: enrich(e, "condition") for n, e in exe_links.get("conditions", {}).items()}
    return cmds, conds


def summarize_bp_package(pkg: dict) -> dict:
    """Distill K2 bytecode tokens/calls/constants for one cooked BP package."""
    functions: List[dict] = []
    for exp in pkg.get("exports", []):
        if exp.get("type") != "Function":
            continue
        tokens: Counter = Counter()
        calls: List[str] = []
        local_virtuals: List[str] = []
        object_consts: List[str] = []
        float_consts: List[float] = []
        int_consts: List[int] = []
        local_vars: List[str] = []
        instance_vars: List[dict] = []
        entry_offset: Optional[int] = None
        for node in walk_values(exp.get("bytecode", [])):
            if not isinstance(node, dict):
                continue
            tok = node.get("Token")
            if not isinstance(tok, str):
                continue
            tokens[tok] += 1
            fn = node.get("Function")
            if isinstance(fn, dict):
                name = fn.get("ObjectName") or fn.get("ObjectPath")
                if name and tok in ("EX_FinalFunction", "EX_LocalFinalFunction", "EX_CallMath"):
                    calls.append(str(name))
                    if tok == "EX_LocalFinalFunction" and entry_offset is None:
                        for param in node.get("Parameters") or []:
                            if isinstance(param, dict) and param.get("Token") == "EX_IntConst":
                                val = param.get("Value")
                                if isinstance(val, int) and not isinstance(val, bool):
                                    entry_offset = val
            elif isinstance(fn, str) and tok in ("EX_LocalVirtualFunction", "EX_VirtualFunction"):
                local_virtuals.append(fn)
            if tok == "EX_ObjectConst":
                oc = node.get("Value") or {}
                if isinstance(oc, dict) and isinstance(oc.get("ObjectName"), str):
                    object_consts.append(oc["ObjectName"])
            if tok == "EX_FloatConst":
                v = node.get("Value")
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    float_consts.append(float(v))
            if tok == "EX_IntConst":
                v = node.get("Value")
                if isinstance(v, int) and not isinstance(v, bool):
                    int_consts.append(v)
            if tok == "EX_LocalVariable":
                var = node.get("Variable")
                if isinstance(var, dict):
                    prop = var.get("Property")
                    if isinstance(prop, dict) and isinstance(prop.get("Name"), str):
                        local_vars.append(prop["Name"])
            if tok == "EX_InstanceVariable":
                var = node.get("Variable")
                if isinstance(var, dict):
                    prop = var.get("Property") or {}
                    owner = var.get("Owner") or {}
                    if isinstance(prop, dict):
                        rec = {
                            "property": prop.get("Name"),
                            "owner": owner.get("ObjectName") if isinstance(owner, dict) else owner,
                            "property_class": (
                                (prop.get("PropertyClass") or {}).get("ObjectName")
                                if isinstance(prop.get("PropertyClass"), dict)
                                else prop.get("PropertyClass")
                            ),
                        }
                        if rec not in instance_vars:
                            instance_vars.append(rec)
        ff = exp.get("function_fields", {})
        children = ((ff.get("UStruct.ChildProperties") or {}).get("items") or [])
        functions.append({
            "name": exp.get("name"),
            "bytecode_count": exp.get("bytecode_count"),
            "tokens": sorted_counter(tokens),
            "calls": sorted(set(calls)),
            "local_virtual_calls": sorted(set(local_virtuals)),
            "object_constants": sorted(set(object_consts)),
            "float_constants": sorted(set(float_consts)),
            "int_constants": sorted(set(int_consts)),
            "execute_ubergraph_entry_offset": entry_offset,
            "instance_variable_refs": instance_vars,
            "local_variable_names": sorted(set(local_vars)),
            "child_properties": list(children),
            "function_flags": ff.get("UFunction.FunctionFlags"),
            "super_struct": ff.get("UStruct.SuperStruct"),
        })
    return {
        "file": pkg.get("file"),
        "functions": functions,
        "function_count": len(functions),
        "bytecode_expression_count": sum(int(f.get("bytecode_count") or 0) for f in functions),
    }


def build_catalog(repo: Path) -> Tuple[dict, Dict[str, Any]]:
    loaded, sources = load_sources(repo)
    inventory = loaded["inventory"]
    decoded = loaded["decoded"]
    schema = loaded["schema"]
    handlers = loaded["handlers"]
    exe_links = loaded["exe_links"]
    bp = loaded["bp_bytecode"]
    classes_doc = loaded["classes"]

    decoded_assets = sorted(decoded["assets"], key=lambda a: a["event_script_relative_path"])
    assert len(decoded_assets) == 126
    inv_scripts = {
        a["asset_path"]: a
        for a in inventory["assets"]
        if a.get("kind") == "event_script"
    }
    assert len(inv_scripts) == 126

    cmd_links, cond_links = sidecar_class_links(exe_links, classes_doc)
    schema_classes: Dict[str, dict] = schema["classes"]
    schema_structs: Dict[str, dict] = schema["structs"]
    schema_enums: Dict[str, dict] = schema["enums"]

    command_names = sorted(n for n in schema_classes if "Condition" not in n and n != "CBS_ScriptAsset")
    condition_names = sorted(n for n in schema_classes if "Condition" in n and n != "CBS_ScriptAsset")
    assert len(command_names) == 173, len(command_names)
    assert len(condition_names) == 41, len(condition_names)
    assert sorted(handlers["classes"]) == command_names

    # Global observations accumulated while walking decoded assets.
    prop_obs: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    prop_shapes: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    prop_present: Dict[Tuple[str, str], int] = Counter()
    class_exports: Dict[str, List[Tuple[dict, dict]]] = defaultdict(list)
    class_scripts: Dict[str, set] = defaultdict(set)
    class_top_level: Dict[str, int] = Counter()
    class_nested: Dict[str, int] = Counter()
    class_example: Dict[str, dict] = {}
    class_unknown_props: Dict[str, Counter] = defaultdict(Counter)
    prop_refs: Dict[Tuple[str, str], dict] = defaultdict(lambda: {"count": 0, "resolved": 0, "target_classes": Counter()})
    global_ref_src_class: Counter = Counter()
    global_ref_target_class: Counter = Counter()
    global_ref_src_prop: Counter = Counter()
    global_ref_total = 0
    global_ref_resolved = 0
    unresolved_ref_examples: List[dict] = []
    prop_type_counts: Counter = Counter()
    value_shape_counts: Counter = Counter()
    text_histories: Counter = Counter()
    text_tables: Counter = Counter()
    text_keys: set = set()
    text_localized_nonempty = 0
    text_source_nonempty = 0
    text_empty_key = 0
    text_occurrences = 0
    explicit_zero_int = 0
    explicit_zero_float = 0
    explicit_false = 0
    explicit_empty_string = 0
    explicit_empty_list = 0

    scripts_out: List[dict] = []
    all_run_script_refs: List[dict] = []
    all_unknown_exports: List[dict] = []
    missing_target_assets = None
    asset_paths = {a["asset_path"] for a in decoded_assets}
    # Bijection check storage: every non-root export referenced exactly once.
    nonroot_reference_counts_ok = True
    nonroot_unreferenced = 0
    nonroot_referenced_more_than_once = 0

    for asset in decoded_assets:
        ap = asset["asset_path"]
        rel = asset["event_script_relative_path"]
        inv = inv_scripts[ap]
        inv_script = inv["script"]
        assert inv["event_script_relative_path"] == rel
        assert asset["event_script_directory"] == inv["event_script_directory"]
        assert asset["event_script_category"] == inv["event_script_category"]
        assert asset["execution_order_export_indices"] == inv_script["execution_order_export_indices"]
        assert asset["execution_order_names"] == inv_script["execution_order_names"]
        exports = asset["exports"]
        exports_by_idx = {e["export_index"]: e for e in exports}
        assert len(exports_by_idx) == len(exports)
        root_idx = asset["root_export_index"]
        order_indices = asset["execution_order_export_indices"]

        local_ref_counts: Counter = Counter()
        local_script_text_keys: set = set()
        local_text_occ = 0
        local_text_ste = 0
        local_text_base = 0
        local_text_tables: Counter = Counter()
        local_cmd_counts: Counter = Counter()
        local_cond_counts: Counter = Counter()
        local_unknown: List[dict] = []
        local_run_refs: List[dict] = []

        # Top-level execution order + root ordering consistency.
        order_records = []
        for pos, idx in enumerate(order_indices):
            e = exports_by_idx[idx]
            assert e["top_level_order"] == pos, (rel, idx, e["top_level_order"], pos)
            order_records.append({
                "position": pos,
                "export_index": idx,
                "name": e["name"],
                "class_name": e["class_name"],
            })
        top_tagged = sorted(
            (e for e in exports if e["top_level_order"] is not None),
            key=lambda e: (e["top_level_order"], e["export_index"]),
        )
        assert [e["export_index"] for e in top_tagged] == order_indices

        export_inventory = []
        for e in sorted(exports, key=lambda x: x["export_index"]):
            cls = e["class_name"]
            props = e["properties"]
            export_inventory.append({
                "export_index": e["export_index"],
                "name": e["name"],
                "class_name": cls,
                "outer_export_index": e["outer_export_index"],
                "top_level_order": e["top_level_order"],
                "property_count": len(props),
            })
            if cls == "CBS_ScriptAsset":
                assert e["is_root"] and e["export_index"] == root_idx
                schema_props = {p["name"] for p in schema_classes[cls]["properties"]}
                for p in props:
                    pname = p["name"]
                    ptype = p.get("type", "")
                    prop_type_counts[ptype] += 1
                    if pname not in schema_props:
                        class_unknown_props[cls][pname] += 1
                    prop_present[(cls, pname)] += 1
                    cval = canon(p["value"])
                    prop_obs[(cls, pname)][cval] += 1
                    sh = shape_of(p["value"])
                    value_shape_counts[sh] += 1
                    prop_shapes[(cls, pname)][sh] += 1
                    val = p["value"]
                    if isinstance(val, bool) and val is False:
                        explicit_false += 1
                    elif isinstance(val, (int, float)) and not isinstance(val, bool):
                        if val == 0 or val == 0.0:
                            if isinstance(val, float):
                                explicit_zero_float += 1
                            else:
                                explicit_zero_int += 1
                    elif isinstance(val, str) and val == "":
                        explicit_empty_string += 1
                    elif isinstance(val, list) and len(val) == 0:
                        explicit_empty_list += 1
                    for ref in iter_refs(val):
                        pidx = ref.get("package_index")
                        target = exports_by_idx.get(pidx - 1) if isinstance(pidx, int) else None
                        ok = target is not None and target["name"] == ref.get("name")
                        prop_refs[(cls, pname)]["count"] += 1
                        global_ref_src_class[cls] += 1
                        global_ref_src_prop[f"{cls}.{pname}"] += 1
                        global_ref_total += 1
                        if ok:
                            prop_refs[(cls, pname)]["resolved"] += 1
                            global_ref_resolved += 1
                            prop_refs[(cls, pname)]["target_classes"][target["class_name"]] += 1
                            global_ref_target_class[target["class_name"]] += 1
                            local_ref_counts[target["export_index"]] += 1
                        else:
                            if len(unresolved_ref_examples) < 20:
                                unresolved_ref_examples.append({
                                    "script": rel,
                                    "export_index": e["export_index"],
                                    "class": cls,
                                    "property": pname,
                                    "ref": ref,
                                })
                continue
            else:
                if "Condition" in cls:
                    local_cond_counts[cls] += 1
                elif cls in UNKNOWN_BP_CLASSES:
                    local_cmd_counts[cls] += 1
                else:
                    local_cmd_counts[cls] += 1
                class_exports[cls].append((asset, e))
                class_scripts[cls].add(rel)
                if e["top_level_order"] is not None:
                    class_top_level[cls] += 1
                else:
                    class_nested[cls] += 1
                if cls not in class_example:
                    class_example[cls] = {
                        "script": rel,
                        "export_index": e["export_index"],
                        "name": e["name"],
                        "outer_export_index": e["outer_export_index"],
                        "top_level_order": e["top_level_order"],
                        "properties": props,
                    }
                schema_props = {p["name"] for p in schema_classes[cls]["properties"]}
                for p in props:
                    pname = p["name"]
                    ptype = p.get("type", "")
                    prop_type_counts[ptype] += 1
                    if pname not in schema_props:
                        class_unknown_props[cls][pname] += 1
                    prop_present[(cls, pname)] += 1
                    cval = canon(p["value"])
                    prop_obs[(cls, pname)][cval] += 1
                    sh = shape_of(p["value"])
                    value_shape_counts[sh] += 1
                    prop_shapes[(cls, pname)][sh] += 1
                    for ref in iter_refs(p["value"]):
                        pidx = ref.get("package_index")
                        target = exports_by_idx.get(pidx - 1) if isinstance(pidx, int) else None
                        ok = target is not None and target["name"] == ref.get("name")
                        prop_refs[(cls, pname)]["count"] += 1
                        global_ref_src_class[cls] += 1
                        global_ref_src_prop[f"{cls}.{pname}"] += 1
                        global_ref_total += 1
                        if ok:
                            prop_refs[(cls, pname)]["resolved"] += 1
                            global_ref_resolved += 1
                            prop_refs[(cls, pname)]["target_classes"][target["class_name"]] += 1
                            global_ref_target_class[target["class_name"]] += 1
                            local_ref_counts[target["export_index"]] += 1
                        else:
                            if len(unresolved_ref_examples) < 20:
                                unresolved_ref_examples.append({
                                    "script": rel,
                                    "export_index": e["export_index"],
                                    "class": cls,
                                    "property": pname,
                                    "ref": ref,
                                })
                    # Explicit literal statistics (only top-level property values).
                    val = p["value"]
                    if isinstance(val, bool) and val is False:
                        explicit_false += 1
                    elif isinstance(val, (int, float)) and not isinstance(val, bool):
                        if val == 0 or val == 0.0:
                            if isinstance(val, float):
                                explicit_zero_float += 1
                            else:
                                explicit_zero_int += 1
                    elif isinstance(val, str) and val == "":
                        explicit_empty_string += 1
                    elif isinstance(val, list) and len(val) == 0:
                        explicit_empty_list += 1
                    for ft in iter_ftexts(val):
                        text_histories[str(ft.get("history_type"))] += 1
                        local_text_occ += 1
                        if ft.get("history_type") == "StringTableEntry":
                            local_text_ste += 1
                            table = str(ft.get("table_id"))
                            key = str(ft.get("key"))
                            local_text_tables[table] += 1
                            text_tables[table] += 1
                            text_keys.add((table, key))
                            local_script_text_keys.add((table, key))
                            if not key:
                                text_empty_key += 1
                            if ft.get("localized_string"):
                                text_localized_nonempty += 1
                            if ft.get("source_string"):
                                text_source_nonempty += 1
                        else:
                            local_text_base += 1
                        text_occurrences += 1

                if cls in UNKNOWN_BP_CLASSES:
                    rec = {
                        "script": rel,
                        "export_index": e["export_index"],
                        "name": e["name"],
                        "outer_export_index": e["outer_export_index"],
                        "top_level_order": e["top_level_order"],
                        "serialized_properties": len(props),
                    }
                    local_unknown.append(rec)
                    all_unknown_exports.append(rec)

                if cls == "CBS_Command_RunScript":
                    props_map = {p["name"]: p["value"] for p in props}
                    target_path = None
                    script_val = props_map.get("Script")
                    if isinstance(script_val, dict):
                        target_path = (
                            (script_val.get("instanced_struct") or {})
                            .get("properties", {})
                            .get("Path")
                        )
                    target_asset_path = None
                    target_export_name = None
                    if isinstance(target_path, str) and "." in target_path:
                        target_asset_path, target_export_name = target_path.rsplit(".", 1)
                    resolved = target_asset_path in asset_paths
                    rec = {
                        "script": rel,
                        "export_index": e["export_index"],
                        "name": e["name"],
                        "outer_export_index": e["outer_export_index"],
                        "top_level_order": e["top_level_order"],
                        "target_path": target_path,
                        "target_asset_path": target_asset_path,
                        "target_export_name": target_export_name,
                        "resolved": resolved,
                        "sub_commands_serialized": len(props_map.get("SubCommands", [])) if isinstance(props_map.get("SubCommands"), list) else 0,
                    }
                    local_run_refs.append(rec)
                    all_run_script_refs.append(rec)
                    if not resolved:
                        missing_target_assets = target_asset_path

        # Reference bijection check per asset.
        nonroot_indices = {e["export_index"] for e in exports if not e["is_root"]}
        for idx in nonroot_indices:
            c = local_ref_counts.get(idx, 0)
            if c == 0:
                nonroot_unreferenced += 1
                nonroot_reference_counts_ok = False
            elif c > 1:
                nonroot_referenced_more_than_once += 1
                nonroot_reference_counts_ok = False
        for idx in local_ref_counts:
            if idx not in nonroot_indices:
                nonroot_reference_counts_ok = False

        cmd_total = sum(local_cmd_counts.values())
        cond_total = sum(local_cond_counts.values())
        # Per-script class sets are computed from all class_names excluding root.
        flags = []
        if local_unknown:
            flags.append("contains_unknown_bp_command")
        if any(not r["resolved"] for r in local_run_refs):
            flags.append("contains_unresolved_run_script")
        has_backward = False
        for e in exports:
            if e["class_name"] == "CBS_Command_Jump":
                for p in e["properties"]:
                    if p["name"] == "bBackward" and p["value"] is True:
                        has_backward = True
        if has_backward:
            flags.append("contains_backward_jump")

        loc_summary = {
            "text_occurrences": local_text_occ,
            "string_table_entries": local_text_ste,
            "base_entries": local_text_base,
            "tables": sorted_counter(local_text_tables),
            "distinct_keys": len(local_script_text_keys),
            "keys": sorted(f"{t}:{k}" for t, k in local_script_text_keys),
        }
        scripts_out.append({
            "asset_path": ap,
            "relative_path": rel,
            "directory": asset["event_script_directory"],
            "category": asset["event_script_category"],
            "package_size": inv.get("package_size"),
            "package_sha256": inv.get("package_sha256"),
            "root_export_index": root_idx,
            "export_count": len(exports),
            "non_root_export_count": len(exports) - 1,
            "property_count": sum(len(e["properties"]) for e in exports),
            "top_level_node_count": len(order_indices),
            "subobject_count": len(exports) - 1 - len(order_indices),
            "command_export_count": cmd_total,
            "condition_export_count": cond_total,
            "command_class_count": len(local_cmd_counts),
            "condition_class_count": len(local_cond_counts),
            "command_classes": sorted_counter(local_cmd_counts),
            "condition_classes": sorted_counter(local_cond_counts),
            "execution_order": order_records,
            "exports": export_inventory,
            "run_script_references": local_run_refs,
            "unknown_command_exports": local_unknown,
            "localization": loc_summary,
            "flags": flags,
            "decoded_reference": {
                "file": "analysis/gameplay/event_scripts_decoded.json",
                "asset_path": ap,
                "export_indices": "all export values are keyed by exports[].export_index",
            },
        })

    # ------------------------------------------------------------------
    # Property-level summaries for schema classes
    # ------------------------------------------------------------------
    def class_entry(name: str, kind: str) -> dict:
        sc = schema_classes[name]
        is_cond = kind == "condition"
        linked = cond_links.get(name) if is_cond else cmd_links.get(name)
        hmeta = handlers["classes"].get(name) if not is_cond else None
        total = len(class_exports.get(name, []))
        own_count = sc.get("own_property_count", 0)
        props_out = []
        for index, p in enumerate(sc.get("properties", [])):
            pname = p["name"]
            ptype = p["type"]
            key = (name, pname)
            present = int(prop_present.get(key, 0))
            obs_counter = prop_obs.get(key, Counter())
            shapes = prop_shapes.get(key, Counter())
            top_values = sorted(obs_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
            pa = prop_refs.get(key)
            prop_entry = {
                "index": index,
                "name": pname,
                "type": ptype,
                "inherited": index >= own_count,
                "observed": {
                    "present": present,
                    "omitted": total - present,
                    "distinct_values": len(obs_counter),
                    "shapes": sorted_counter(shapes),
                    "top_values": [{"value": clip(cval, 140), "count": int(c)} for cval, c in top_values],
                    "references": None if not pa else {
                        "count": pa["count"],
                        "resolved": pa["resolved"],
                        "target_classes": sorted_counter(pa["target_classes"]),
                    },
                },
            }
            resolved_type = dict(ptype)
            if ptype.get("enum") and ptype["enum"] in schema_enums:
                resolved_type["enum_entries"] = schema_enums[ptype["enum"]]["entries"]
            if ptype.get("struct") and ptype["struct"] in schema_structs:
                resolved_type["struct_schema"] = schema_structs[ptype["struct"]]["properties"]
            prop_entry["resolved_type"] = resolved_type
            props_out.append(prop_entry)

        never = [p["name"] for p in sc.get("properties", []) if prop_present.get((name, p["name"]), 0) == 0]
        observed_export_count = total
        exported_scripts = sorted(class_scripts.get(name, set()))
        entry = {
            "name": name,
            "kind": kind,
            "family": name.split("_")[0],
            "mapped": bool(sc.get("mapped")),
            "super_type": sc.get("super_type"),
            "mapping_chain": sc.get("mapping_chain", []),
            "schema": {
                "own_property_count": own_count,
                "total_property_count": sc.get("total_property_count", len(props_out)),
                "properties": props_out,
            },
            "handler": None if hmeta is None else {
                "status": hmeta.get("status"),
                "origin": hmeta.get("origin"),
                "category": hmeta.get("category"),
                "event_kind": hmeta.get("event_kind"),
                "reason": hmeta.get("reason"),
            },
            "exe": linked if linked is not None else {
                "status": "no_native_handler",
                "note": "Cooked BlueprintGeneratedClass; no native vtable/string in shipping executable (p38 interim handler index).",
            },
            "observed": {
                "export_count": observed_export_count,
                "script_count": len(exported_scripts),
                "scripts": exported_scripts,
                "top_level_export_count": int(class_top_level.get(name, 0)),
                "nested_export_count": int(class_nested.get(name, 0)),
                "never_serialized_properties": never,
                "unknown_serialized_properties": sorted_counter(class_unknown_props.get(name, Counter())),
                "example": class_example.get(name),
            },
        }
        if name in EXE_SEMANTICS:
            entry["semantics"] = EXE_SEMANTICS[name]
        return entry

    command_classes = [class_entry(n, "command") for n in command_names]
    condition_classes = [class_entry(n, "condition") for n in condition_names]

    # ------------------------------------------------------------------
    # BP bytecode summary / unknown classes
    # ------------------------------------------------------------------
    bp_packages_summary = {}
    for pkg in bp.get("packages", []):
        stem = Path(pkg["file"]).stem
        bp_packages_summary[stem] = summarize_bp_package(pkg)

    unknown_classes_out = []
    for name in UNKNOWN_BP_CLASSES:
        stem = name[:-2] if name.endswith("_C") else name
        pkg = bp_packages_summary.get(stem)
        occ = sorted(
            [
                {
                    "script": a["event_script_relative_path"],
                    "export_index": e["export_index"],
                    "name": e["name"],
                    "outer_export_index": e["outer_export_index"],
                    "top_level_order": e["top_level_order"],
                }
                for a in decoded_assets
                for e in a["exports"]
                if e["class_name"] == name
            ],
            key=lambda x: (x["script"], x["export_index"]),
        )
        unknown_classes_out.append({
            "name": name,
            "family": "BP",
            "kind": "command",
            "schema_mapped": False,
            "handler_status": "generic_unknown",
            "observed_export_count": len(occ),
            "script_count": len({o["script"] for o in occ}),
            "serialized_property_count": 0,
            "occurrences": occ,
            "native_handler": None,
            "bp_package": pkg,
            "bytecode_behavior_summary": BP_BEHAVIOR_NOTES[name],
            "confidence": "bytecode_inspection_only",
            "missing_evidence": (
                "Blueprint VM invocation semantics (virtual dispatch into WB_MainGame_C widget methods and "
                "Blueprint-level default CDO property values) are not yet recovered by the native host VM; "
                "this is not a native handler address."
            ),
        })

    # Unused cooked BP packages.
    observed_bp_class_names = {name for name in UNKNOWN_BP_CLASSES}
    used_bp_packages = {n[:-2] for n in observed_bp_class_names}
    unused_bp = []
    for stem, summary in sorted(bp_packages_summary.items()):
        if stem in used_bp_packages:
            continue
        unused_bp.append({
            "package": stem + ".uasset",
            "class_name": stem + "_C",
            "observed_export_count": 0,
            "bp_package": summary,
            "bytecode_behavior_summary": UNUSED_BP_NOTES.get(stem, "Cooked BP package with no script exports."),
            "confidence": "bytecode_inspection_only",
        })

    # ------------------------------------------------------------------
    # References, localization, type system
    # ------------------------------------------------------------------
    references_section = {
        "rule": "Object references are {package_index, name}; export_index = package_index - 1 in the same script's exports array.",
        "total_reference_instances": global_ref_total,
        "resolved_reference_instances": global_ref_resolved,
        "unresolved_reference_instances": global_ref_total - global_ref_resolved,
        "unresolved_examples": unresolved_ref_examples,
        "all_non_root_exports_referenced_exactly_once": bool(nonroot_reference_counts_ok),
        "unreferenced_non_root_exports": nonroot_unreferenced,
        "multiply_referenced_non_root_exports": nonroot_referenced_more_than_once,
        "by_source_class": sorted_counter(global_ref_src_class),
        "by_target_class": sorted_counter(global_ref_target_class),
        "by_source_property": sorted_counter(global_ref_src_prop),
        "top_targets": [
            {"class_name": k, "references": int(v)}
            for k, v in sorted(global_ref_target_class.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
        ],
        "random_candidate_target_classes": sorted_counter(
            Counter({
                k: v for k, v in global_ref_target_class.items() if False
            })
        ),
    }
    # Compute Random.Candidates target classes explicitly from decoded.
    rc = Counter()
    for asset in decoded_assets:
        exps = {e["export_index"]: e for e in asset["exports"]}
        for e in asset["exports"]:
            if e["class_name"] != "CBS_Command_Random":
                continue
            for p in e["properties"]:
                if p["name"] != "Candidates":
                    continue
                for ref in iter_refs(p["value"]):
                    target = exps[ref["package_index"] - 1]
                    rc[target["class_name"]] += 1
    references_section["random_candidate_target_classes"] = sorted_counter(rc)

    localization_section = {
        "text_occurrences": text_occurrences,
        "history_types": sorted_counter(text_histories),
        "string_table_entries": text_histories.get("StringTableEntry", 0),
        "base_entries": text_histories.get("Base", 0),
        "distinct_tables": len(text_tables),
        "table_occurrences": sorted_counter(text_tables),
        "distinct_table_key_pairs": len(text_keys),
        "empty_keys": text_empty_key,
        "localized_string_nonempty": text_localized_nonempty,
        "source_string_nonempty": text_source_nonempty,
        "note": (
            "Cooked script exports store FText references (table_id/key) with empty source/localized strings; "
            "text is resolved through DA_LocalizeTextData_* tables (see analysis/gameplay/event_scripts.json localization)."
        ),
    }

    # observed type system counts
    all_prop_type_counts_from_schema: Counter = Counter()
    for sc in schema_classes.values():
        for p in sc.get("properties", []):
            all_prop_type_counts_from_schema[p["type"]["kind"]] += 1

    detached_stats = decoded.get("stats", {})
    type_system = {
        "schema_property_kind_counts": sorted_counter(all_prop_type_counts_from_schema),
        "observed_serialized_property_type_counts": sorted_counter(prop_type_counts),
        "observed_value_shape_counts": sorted_counter(value_shape_counts),
        "decoded_instanced_struct_stats": {
            k: v for k, v in sorted(detached_stats.items()) if k.startswith("instanced_type:")
        },
        "decoded_struct_fallback_stats": {
            k: v for k, v in sorted(detached_stats.items()) if k.startswith("struct_fallback:")
        },
        "text_history_stats": {
            k: v for k, v in sorted(detached_stats.items()) if k.startswith("text_history:")
        },
        "explicit_serialized_literal_counts": {
            "int_zero": explicit_zero_int,
            "float_zero": explicit_zero_float,
            "bool_false": explicit_false,
            "empty_string": explicit_empty_string,
            "empty_list": explicit_empty_list,
        },
    }

    # ------------------------------------------------------------------
    # Execution-order integrity
    # ------------------------------------------------------------------
    total_top = sum(len(a["execution_order_export_indices"]) for a in decoded_assets)
    total_exports = sum(len(a["exports"]) for a in decoded_assets)
    total_props = sum(len(e["properties"]) for a in decoded_assets for e in a["exports"])
    total_nonroot = total_exports - len(decoded_assets)
    execution_order_integrity = {
        "scripts": len(decoded_assets),
        "exports_total": total_exports,
        "root_exports": len(decoded_assets),
        "non_root_exports": total_nonroot,
        "properties_total": total_props,
        "top_level_nodes": total_top,
        "subobjects": total_nonroot - total_top,
        "decoded_order_matches_inventory": True,
        "top_level_order_matches_execution_position": True,
        "execution_order_names_match_exports": True,
        "total_order_entries_checked": total_top,
        "empty_execution_orders": 0,
        "root_property_refs_equal_execution_order": all(
            [r["package_index"] - 1 for r in next(
                p["value"] for p in next(e for e in a["exports"] if e["is_root"])["properties"] if p["name"] == "Commands"
            )] == a["execution_order_export_indices"]
            for a in decoded_assets
        ),
        "rule": (
            "CBS_ScriptAsset root export Commands array and each export's top_level_order encode the authored "
            "top-level order; execution_order is the 0-based sequence used by the script VM."
        ),
    }
    assert execution_order_integrity["root_property_refs_equal_execution_order"]

    # ------------------------------------------------------------------
    # Defaults and omissions (constructor-confirmed + inferred)
    # ------------------------------------------------------------------
    def observed_for(cls: str, prop: str) -> dict:
        total = len(class_exports.get(cls, []))
        present = int(prop_present.get((cls, prop), 0))
        values = prop_obs.get((cls, prop), Counter())
        return {
            "present": present,
            "omitted": total - present,
            "export_count": total,
            "distinct": len(values),
            "top_values": [{"value": clip(c, 120), "count": int(n)} for c, n in sorted(values.items(), key=lambda kv: (-kv[1], kv[0]))[:5]],
        }

    def enum_ordinal(enum_name: str, value: Any) -> Optional[int]:
        entries = schema_enums.get(enum_name, {}).get("entries", [])
        by_name = {e["name"]: int(e["value"]) for e in entries}
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            text = value
            if "::" in text:
                text = text.split("::", 1)[1]
            if text.endswith(")") and "(" in text:
                name_part, _, num_part = text[:-1].partition("(")
                if name_part in by_name:
                    return by_name[name_part]
                try:
                    return int(num_part)
                except ValueError:
                    return None
            return by_name.get(text)
        return None

    def value_equals_default(schema_prop: Optional[dict], default_val: Any, decoded_val: Any) -> bool:
        kind = (schema_prop or {}).get("type", {}).get("kind")
        if kind == "EnumProperty":
            enum_name = schema_prop["type"].get("enum")
            a = enum_ordinal(enum_name, default_val) if enum_name else None
            b = enum_ordinal(enum_name, decoded_val) if enum_name else None
            return a is not None and b is not None and a == b
        if kind == "BoolProperty":
            return isinstance(default_val, bool) and isinstance(decoded_val, bool) and default_val == decoded_val
        if kind == "FloatProperty":
            if isinstance(default_val, bool) or isinstance(decoded_val, bool):
                return False
            if isinstance(default_val, (int, float)) and isinstance(decoded_val, (int, float)):
                return abs(float(default_val) - float(decoded_val)) < 1e-6
            return False
        if kind == "IntProperty":
            if isinstance(default_val, bool) or isinstance(decoded_val, bool):
                return False
            return isinstance(default_val, int) and isinstance(decoded_val, int) and default_val == decoded_val
        if kind == "ArrayProperty":
            return isinstance(default_val, list) and isinstance(decoded_val, list) and default_val == decoded_val
        if kind in ("NameProperty", "StrProperty"):
            return isinstance(default_val, str) and isinstance(decoded_val, str) and default_val == decoded_val
        if kind in ("StructProperty", "ObjectProperty"):
            return default_val is None and decoded_val is None
        return default_val == decoded_val

    ctor_classes = []
    for cdef in exe_links.get("ctor_defaults", []):
        cls_name = cdef["class"]
        schema_props = {p["name"]: p for p in schema_classes[cls_name]["properties"]}
        fields_out = []
        for f in cdef.get("fields", []):
            prop_name = f["property"]
            obs = observed_for(cls_name, prop_name)
            default_val = f.get("value")
            schema_prop = schema_props.get(prop_name)
            comparable = True
            if schema_prop is None:
                comparable = False
            elif schema_prop.get("type", {}).get("kind") == "StructProperty" and default_val is not None:
                # Raw struct dwords (e.g. Color 0xff000000) have no decoded
                # comparison representation; only assert consistency when no
                # explicit value was serialized.
                comparable = False
            matches = 0
            if comparable:
                for cval, n in prop_obs.get((cls_name, prop_name), Counter()).items():
                    try:
                        dv = json.loads(cval)
                    except Exception:
                        continue
                    if value_equals_default(schema_prop, default_val, dv):
                        matches += n
            else:
                matches = None
            fld = dict(f)
            fld["observed"] = obs
            fld["default_comparison_supported"] = comparable
            fld["explicit_present_equals_default"] = matches
            if comparable:
                fld["omission_consistent_with_ctor_default"] = (matches == 0)
            else:
                fld["omission_consistent_with_ctor_default"] = (obs["present"] == 0)
            fields_out.append(fld)
        ctor_classes.append({
            "class": cls_name,
            "ctor_va": cdef.get("ctor_va"),
            "evidence": cdef.get("evidence"),
            "fields": fields_out,
        })

    never_serialized_by_class: Dict[str, List[str]] = {}
    never_prop_totals: Counter = Counter()
    for name in command_names + condition_names:
        never = [p["name"] for p in schema_classes[name].get("properties", []) if prop_present.get((name, p["name"]), 0) == 0]
        if never:
            never_serialized_by_class[name] = never
            for p in never:
                never_prop_totals[p] += 1

    def stats_line(cls: str, prop: str) -> str:
        o = observed_for(cls, prop)
        return f"present {o['present']}/{o['export_count']}, omitted {o['omitted']}, distinct {o['distinct']}"

    backward_jumps = []
    for a in decoded_assets:
        byi = {e["export_index"]: e for e in a["exports"]}
        for e in a["exports"]:
            if e["class_name"] != "CBS_Command_Jump":
                continue
            pm = {p["name"]: p["value"] for p in e["properties"]}
            if pm.get("bBackward") is True:
                backward_jumps.append({
                    "script": a["event_script_relative_path"],
                    "export_index": e["export_index"],
                    "label": pm.get("Label"),
                    "target_path": pm.get("TargetPath"),
                    "bBackward": True,
                })

    # Missing-target details.
    missing_run_refs = [r for r in all_run_script_refs if not r["resolved"]]
    missing_targets_section = {
        "run_script_export_count": len(all_run_script_refs),
        "resolved_count": len(all_run_script_refs) - len(missing_run_refs),
        "unresolved_count": len(missing_run_refs),
        "distinct_target_assets": len({r["target_asset_path"] for r in all_run_script_refs}),
        "distinct_resolved_target_assets": len({r["target_asset_path"] for r in all_run_script_refs if r["resolved"]}),
        "sub_commands_serialized_total": sum(r["sub_commands_serialized"] for r in all_run_script_refs),
        "unresolved": missing_run_refs,
        "native_missing_target_behavior": {
            "confidence": "confirmed_against_decompiled_handler",
            "evidence": "CBS_Command_RunScript_Execute 0x14448eb60 (p38 interim decompiled cmd_runscript.c)",
            "behavior": (
                "Resolver call 0x144484390 returns null for an absent target; Execute logs the diagnostic literal "
                "UNK_14756c310, does not push the nested script, and returns 0. It performs no fallback redirect or alias."
            ),
        },
        "non_aliasing_note": (
            "The similarly named CS_EVENT_060_01 does exist but the missing reference names CS_EVENT_060_00; "
            "aliasing it would invent behavior. The defect is preserved verbatim."
        ),
        "similar_existing_assets": sorted(
            ap for ap in asset_paths
            if missing_target_assets and Path(missing_target_assets).stem.rsplit("_", 1)[0] in ap
        ),
    }
    # Reverse reference of CS_EVENT_060_01 for the non-aliasing note.
    missing_existing_refs = sorted(
        {r["script"] for r in all_run_script_refs if r["target_asset_path"] and r["target_asset_path"].endswith("CS_EVENT_060_01")}
    )
    missing_targets_section["similar_existing_asset_referenced_by"] = missing_existing_refs

    # Case study narratives built with observed numbers.
    def case_entry(cls: str, title: str, default_text: str, confidence: str, evidence: str, behavior: str) -> dict:
        props = [p["name"] for p in schema_classes.get(cls, {}).get("properties", [])]
        return {
            "class": cls,
            "title": title,
            "default": default_text,
            "confidence": confidence,
            "evidence": evidence,
            "observed": {p: observed_for(cls, p) for p in props if p not in ("RequiredContextClass", "ActiveInstance", "TimerWorld")},
            "behavior": behavior,
        }

    wait_true_exports = []
    for a in decoded_assets:
        for e in a["exports"]:
            if e["class_name"] == "BCS_ChobiCommand_HideComicBlackOut":
                pm = {p["name"]: p["value"] for p in e["properties"]}
                if pm.get("Wait") is True:
                    wait_true_exports.append({
                        "script": a["event_script_relative_path"],
                        "export_index": e["export_index"],
                        "outer_export_index": e["outer_export_index"],
                        "top_level_order": e["top_level_order"],
                    })

    case_studies = [
        case_entry(
            "CBS_Command_Wait",
            "Wait timer seconds",
            "Seconds ctor default 0.0f at +0x80 (ctor 0x14448f1b0, vtable 0x147564a20)",
            "confirmed_native_ctor",
            "CBS_Command_Wait ctor 0x14448f1b0; Execute 0x14448f1f0; wait helper 0x144486710",
            "All 429 exports explicitly serialize Seconds (0 omitted); helper clamps negative to 0 and registers a latent timer. Correction to interim p09 label: 0x14448f210 is Weight's ctor, not Wait's.",
        ),
        case_entry(
            "CBS_Command_Weight",
            "Random candidate weight and nested commands",
            "Weight ctor default 1.0f at +0x80; Commands ctor default empty TArray at +0x88 (ctor 0x14448f210, vtable 0x147564d28)",
            "confirmed_native_ctor",
            "CBS_Command_Weight ctor 0x14448f210; Execute 0x14448e150; Random Execute 0x14448e6b0 reads float +0x80",
            "Weight is omitted in all 475 exports, so native runtime weight is 1.0; all 475 Random.Candidates refs point to CBS_Command_Weight, making Random selection uniform over positive-weight candidates unless another Producer sets Weight explicitly.",
        ),
        case_entry(
            "CBS_Command_Random",
            "Random weighted selection",
            "Candidates/SelectedCandidate ctor empty arrays (ctor 0x14448e5d0)",
            "confirmed_native_ctor_and_handler",
            "CBS_Command_Random ctor 0x14448e5d0; Execute 0x14448e6b0",
            "Reads candidate object +0x80 float weight (null=0); u=(rand()&0x7fff)*3.051851e-05 clamped [0,1]; sums finite weights >0; picks first prefix u*total < cumulative (else last positive); writes SelectedCandidate and pushes frame only when positive finite total exists.",
        ),
        case_entry(
            "CBS_Command_Jump",
            "Jump labels and execution-order target paths",
            "Label None (empty FName), TargetPath empty array, bBackward false (ctor 0x14448e430)",
            "confirmed_native_ctor_and_handler",
            "CBS_Command_Jump ctor 0x14448e430; Execute 0x14448e4d0; jump register 0x14448aa80",
            "65 exports serialize Label and TargetPath; bBackward serialized true only in 2 exports and omitted in 63 (default false). TargetPath entries contain {Section:'None', Index} where Index is validated 0..top_level_count-1. Backward jumps are recorded separately under anomalies.",
        ),
        case_entry(
            "CBS_Condition_ArgInt",
            "ArgInt key/op/value",
            "Key None, Op Equal(0), Value 0 (ctor 0x14448f390); bNegate base default inferred false",
            "confirmed_native_ctor",
            "CBS_Condition_ArgInt ctor 0x14448f390; Evaluate 0x14448f3d0; compare 0x14448d300",
            "59 exports always serialize Key; Op serialized once (GreaterOrEqual) and omitted 58 -> Equal; Value serialized 49 and omitted 10 -> 0. bNegate omitted all 59 and wrapper 0x144486ff0 inverts when +0x28 set (default false inferred from omission pattern + base wrapper).",
        ),
        case_entry(
            "CBS_Condition_ResultIndex",
            "ResultIndex op/value",
            "Op Equal(0), Value 1 (ctor 0x14448f6f0); bNegate base default inferred false",
            "confirmed_native_ctor",
            "CBS_Condition_ResultIndex ctor 0x14448f6f0; Evaluate 0x14448f730; compare 0x14448d300",
            "70 exports omit Op in all 70 -> Equal; serialize Value in 51 and omit 19 -> default 1; omit bNegate all 70 -> base false inferred. Evaluate compares runtime result index via 0x14448d300(Op, result, Value).",
        ),
        case_entry(
            "BCS_ChobiCommand_Dialogue",
            "Dialogue Auto/text and omitted optional fields",
            "Auto: true only serialized (present 292, omitted 686) => omitted default false inferred; Text present 871 / omitted 107; other own fields omitted except Voice once",
            "inferred_from_serialization_plus_payload",
            "Decoded BCS_ChobiCommand_Dialogue payload stats; base CBS_Command_Dialogue handler 0x144486700",
            "Bool Auto is serialized only when true, consistent with unversioned serialization omitting a false default. Speaker, TextSpeed, MaxWaitSeconds, WaitTimeAfterFinishTextAnimation, Style and VoiceComponent are never serialized in this dataset; exact CDO values beyond Auto are not directly disassembled here. Text is 871 StringTableEntry keys.",
        ),
        case_entry(
            "BCS_ChobiCommand_FadeIn",
            "FadeIn duration/wait",
            "Duration 1.0f at +0x98, Wait true at +0x9c (ctor 0x144d65ed0, vtable 0x147864cf8)",
            "confirmed_native_ctor",
            "BCS_ChobiCommand_FadeIn ctor 0x144d65ed0",
            "Observed Duration 240/247 (omitted 7 -> 1.0) and Wait 204/247 (only false serialized; omitted 43 -> true). No explicit value equals either ctor default, matching unversioned omission of defaults.",
        ),
        case_entry(
            "BCS_ChobiCommand_FadeOut",
            "FadeOut duration/color/wait",
            "Duration 1.0f at +0x98, Color packed dword 0xff000000 (opaque black) at +0x9c, Wait true at +0xa0 (ctor 0x144d661b0, vtable 0x147865010)",
            "confirmed_native_ctor",
            "BCS_ChobiCommand_FadeOut ctor 0x144d661b0; constant at 0x146945604 = 0xff000000",
            "Observed Duration 65/74 (omitted 9), Color omitted 74/74, Wait serialized false 2 and omitted 72 (true). Explicit non-default values serialize; defaults are omitted.",
        ),
        case_entry(
            "BCS_ChobiCommand_HideComicBlackOut",
            "HideComicBlackOut duration/wait",
            "Duration 0.5f at +0x98, Wait false at +0x9c (ctor 0x144d7eab0, vtable 0x147865968)",
            "confirmed_native_ctor",
            "BCS_ChobiCommand_HideComicBlackOut ctor 0x144d7eab0",
            "Observed Duration 10/11 (omitted 1 -> 0.5), Wait serialized true in 4 exports and omitted in 7 (-> false). The 4 explicit Wait=true exports are listed.",
        ),
        case_entry(
            "BCS_ChobiCommand_PlayBGM",
            "PlayBGM fade times and keep flag",
            "FadeInTime 1.0f at +0xa8, FadeOutTime 1.0f at +0xac, bKeepAfterScriptEnd false at +0xb0 (ctor 0x144d646d0, vtable 0x147872510)",
            "confirmed_native_ctor",
            "BCS_ChobiCommand_PlayBGM ctor 0x144d646d0",
            "Observed FadeInTime 16/38, FadeOutTime 11/38, bKeepAfterScriptEnd true 17 / omitted 21 (false). Explicit values serialize only when differing from ctor defaults.",
        ),
    ]

    defaults_section = {
        "serialization_model": [
            {
                "claim": "The script export payload contains only serialized tagged properties; a missing property is omitted from payload and decoded JSON does not synthesize it.",
                "confidence": "confirmed",
                "evidence": "event_script_decoder.py unversioned property loop + raw payload_hex in event_scripts.json; decoded output has no default-fill step.",
            },
            {
                "claim": "When a property is omitted in an unversioned UE package, engine runtime uses the class/Blueprint CDO default; native class constructors establish those defaults for native fields.",
                "confidence": "confirmed_for_native_fields_via_ctor; inferred_for_Blueprint_CDO",
                "evidence": (
                    "Constructor disassembly writes concrete native defaults and observed serialization patterns match them "
                    "(e.g. FadeIn Wait default true -> only explicit false serializes; Weight default 1.0 -> 0/475 serialize; "
                    "bBackward default false -> only true serializes). Blueprint CDO defaults are not present in the decoded payloads."
                ),
            },
            {
                "claim": "Explicitly serialized zero/false/empty values are real authored non-default overrides when the class default differs (e.g. FadeIn Duration 0.0, Wait false, FadeOut Color omitted).",
                "confidence": "confirmed",
                "evidence": "Observed serialized literals and ctor defaults; explicit literal counts are in property_type_system.",
            },
            {
                "claim": "For native classes covered by the constructor disassemblies, omitted fields take the ctor defaults listed under native_ctor_defaults; fields never serialized and not covered by a ctor remain inferred/unresolved and are not guessed here.",
                "confidence": "confirmed_where_ctor_listed; inferred_or_unresolved_otherwise",
                "evidence": "eventscript_exe_links.json ctor_defaults (agent-33 disassembled 255 constructors, checked vtable LEA for all 255).",
            },
        ],
        "native_ctor_defaults": ctor_classes,
        "ctor_correction_note": (
            "Interim p09 ctordump.txt labelled 0x14448f210 as Wait ctor. Agent-33 verified from the ctor's rip-relative "
            "vtable LEA that 0x14448f210 writes vtable 0x147564d28 (CBS_Command_Weight) and sets +0x80=1.0f; "
            "CBS_Command_Wait's ctor is 0x14448f1b0 (vtable 0x147564a20) and writes +0x80=0.0f."
        ),
        "observed_literal_counts": type_system["explicit_serialized_literal_counts"],
        "never_serialized_by_class": never_serialized_by_class,
        "never_serialized_property_frequency": sorted_counter(never_prop_totals),
        "case_studies": case_studies,
        "hide_comic_blackout_wait_true_exports": wait_true_exports,
        "backward_jump_exports": backward_jumps,
    }

    # ------------------------------------------------------------------
    # Anomalies (Switch/Case patterns, backward jumps, missing target, BP)
    # ------------------------------------------------------------------
    def case_condition_desc(asset: dict, case_e: dict) -> dict:
        exps = {e["export_index"]: e for e in asset["exports"]}
        pm = {p["name"]: p["value"] for p in case_e["properties"]}
        conds = []
        for ref in pm.get("Conditions", []):
            ce = exps[ref["package_index"] - 1]
            cpm = {p["name"]: p["value"] for p in ce["properties"]}
            conds.append({
                "class_name": ce["class_name"],
                "export_index": ce["export_index"],
                "properties": cpm,
            })
        return {
            "case_export_index": case_e["export_index"],
            "conditions_present": "Conditions" in pm,
            "condition_count": len(conds),
            "conditions": conds,
            "commands_present": "Commands" in pm,
            "commands_count": len(pm.get("Commands", [])),
        }

    switch_anomalies = []
    for asset in decoded_assets:
        rel = asset["event_script_relative_path"]
        exps = {e["export_index"]: e for e in asset["exports"]}
        for e in asset["exports"]:
            if e["class_name"] != "CBS_Command_Switch":
                continue
            pm = {p["name"]: p["value"] for p in e["properties"]}
            cases_detail = []
            has_result = False
            has_other = False
            default_case_indices = []
            for ref in pm.get("Cases", []):
                ce = exps[ref["package_index"] - 1]
                cd = case_condition_desc(asset, ce)
                cases_detail.append(cd)
                cls_names = [c["class_name"] for c in cd["conditions"]]
                if any("ResultIndex" in c for c in cls_names):
                    has_result = True
                if any("ResultIndex" not in c for c in cls_names):
                    has_other = True
                if cd["condition_count"] == 0:
                    default_case_indices.append(ce["export_index"])
            mixes = has_result and has_other
            is_special = (
                (rel.endswith("CS_EVENT_220_00") and e["export_index"] == 70)
                or (rel.endswith("CS_EVENT_230_00") and e["export_index"] == 131)
                or ("FamTalk" in rel and e["export_index"] in (263, 264, 265, 266, 267, 268, 269, 270))
                or mixes
            )
            if not is_special:
                continue
            if has_result and has_other:
                pattern = "mixed_result_index_and_other_conditions"
            elif has_result and default_case_indices:
                pattern = "result_index_with_default"
            elif has_result:
                pattern = "result_index_only"
            elif has_other and default_case_indices:
                pattern = "other_conditions_with_default"
            else:
                pattern = "other_conditions"
            switch_anomalies.append({
                "script": rel,
                "switch_export_index": e["export_index"],
                "top_level_order": e["top_level_order"],
                "outer_export_index": e["outer_export_index"],
                "case_count": len(cases_detail),
                "has_result_index_condition": has_result,
                "has_other_condition": has_other,
                "has_default_case_without_conditions": bool(default_case_indices),
                "default_case_export_indices": default_case_indices,
                "mixes_result_index_with_other_conditions": mixes,
                "pattern": pattern,
                "cases": cases_detail,
                "evidence_note": (
                    "Switch iterates Cases in authored order and invokes 0x14448e290 on each Case.Conditions; "
                    "r02 inferred 'first matching case wins, empty condition list = default' and these are the "
                    "concrete scripts that exercise mixed ResultIndex + BCS conditions, ResultIndex + default, "
                    "or BCS-only multi-condition defaults. 0x14448e290 is not yet decompiled, so condition "
                    "evaluation details remain inferred."
                ),
            })

    anomalies_section = {
        "switch_case_anomalies": switch_anomalies,
        "backward_jumps": backward_jumps,
        "missing_run_script_target": missing_targets_section,
        "unknown_bp_command_exports": len(all_unknown_exports),
        "unused_bp_packages": len(unused_bp),
        "duplicate_export_names_note": "Export names may repeat within a script (subobject instances); references always use {package_index,name}.",
    }

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    cmd_exports_total = sum(e["observed"]["export_count"] for e in command_classes)
    cond_exports_total = sum(e["observed"]["export_count"] for e in condition_classes)
    family_cmd = Counter()
    family_cmd_exports = Counter()
    handler_status_classes = Counter()
    handler_status_exports = Counter()
    for c in command_classes:
        fam = c["family"]
        family_cmd[fam] += 1
        family_cmd_exports[fam] += c["observed"]["export_count"]
        st = (c.get("handler") or {}).get("status") or "none"
        handler_status_classes[st] += 1
        handler_status_exports[st] += c["observed"]["export_count"]
    family_cond = Counter()
    family_cond_exports = Counter()
    for c in condition_classes:
        family_cond[c["family"]] += 1
        family_cond_exports[c["family"]] += c["observed"]["export_count"]

    summary = {
        "scripts": len(scripts_out),
        "exports_total": total_exports,
        "root_exports": len(decoded_assets),
        "properties_total": total_props,
        "top_level_nodes": total_top,
        "subobjects": total_nonroot - total_top,
        "command_classes": len(command_classes),
        "command_exports": cmd_exports_total,
        "condition_classes": len(condition_classes),
        "condition_exports": cond_exports_total,
        "schema_classes_total": len(schema_classes),
        "schema_root_classes": 1,
        "schema_mapped_classes": sum(1 for c in schema_classes.values() if c.get("mapped")),
        "schema_unmapped_classes": sum(1 for c in schema_classes.values() if not c.get("mapped")),
        "schema_structs": len(schema_structs),
        "schema_enums": len(schema_enums),
        "schema_properties": int(schema.get("counts", {}).get("properties", 0)),
        "schema_class_properties": sum(len(c.get("properties", [])) for c in schema_classes.values()),
        "schema_struct_properties": sum(len(s.get("properties", [])) for s in schema_structs.values()),
        "command_families": {f: {"classes": family_cmd[f], "exports": family_cmd_exports[f]} for f in sorted(family_cmd)},
        "condition_families": {f: {"classes": family_cond[f], "exports": family_cond_exports[f]} for f in sorted(family_cond)},
        "handler_status_classes": sorted_counter(handler_status_classes),
        "handler_status_exports": sorted_counter(handler_status_exports),
        "unknown_command_classes": len(unknown_classes_out),
        "unknown_command_exports": len(all_unknown_exports),
        "unused_bp_packages": len(unused_bp),
        "exe_linked_command_classes_observed": sum(1 for c in command_classes if isinstance(c.get("exe"), dict) and c["exe"].get("status") == "native_handler"),
        "exe_linked_condition_classes_observed": sum(1 for c in condition_classes if isinstance(c.get("exe"), dict) and c["exe"].get("status") == "native_handler"),
        "object_reference_instances": global_ref_total,
        "object_reference_resolved": global_ref_resolved,
        "run_script_exports": len(all_run_script_refs),
        "run_script_resolved": len(all_run_script_refs) - len(missing_run_refs),
        "run_script_unresolved": len(missing_run_refs),
        "run_script_distinct_targets": len({r["target_asset_path"] for r in all_run_script_refs}),
        "text_occurrences": text_occurrences,
        "text_distinct_table_key_pairs": len(text_keys),
        "text_tables": len(text_tables),
        "scripts_with_unknown_bp": sum(1 for s in scripts_out if "contains_unknown_bp_command" in s["flags"]),
        "scripts_with_unresolved_run_script": sum(1 for s in scripts_out if "contains_unresolved_run_script" in s["flags"]),
        "scripts_with_backward_jump": sum(1 for s in scripts_out if "contains_backward_jump" in s["flags"]),
    }
    assert summary["schema_properties"] == (
        summary["schema_class_properties"] + summary["schema_struct_properties"]
    ), "schema.counts.properties must equal class + struct property totals"

    exe_evidence_section = {
        "sidecar": {
            "path": "analysis/gameplay/eventscript_exe_links.json",
            "schema": exe_links.get("schema"),
            "sources": exe_links.get("sources"),
            "validation": exe_links.get("validation"),
        },
        "vm_core": exe_links.get("vm_core", []),
        "constructor_defaults_summary": {
            "classes_with_ctor_defaults": len(ctor_classes),
            "source": "eventscript_exe_links.json ctor_defaults (agent-33 exe disassembly)",
        },
        "condition_negation": {
            "field": "bNegate",
            "confidence": "confirmed_against_decompiled_handler",
            "evidence": "condition wrapper 0x144486ff0 reaches condition at +0x28; XORs evaluate result with 1 when set",
        },
        "provenance_notes": [
            "Native handler/vtable/ctor/registration links are in the committed sidecar generated by tools/gameplay/build_eventscript_exe_links.py from the interim p38 handler index + original exe verification; see sidecar.sources.",
            "All 255 handler pointers in the sidecar were re-read from PE slot [vtable+0x2a0] and matched; all 255 ctor LEAs matched vtables; all 255 registration VAs matched classes.json.",
            "Blueprint K2 bytecode sidecar was generated by tools/ue5/event_schema_dump --bp-out; it covers 6 cooked BP packages, 12 functions, 121 bytecode expressions.",
            "The p09 interim event_vtables_fixed.json agrees on 249/255 executable addresses and differs on 6 entries listed in sidecar.validation.p09_interim_comparison; agent-33 verified the executable bytes for the sidecar values.",
        ],
    }

    validation_section = {
        "builder": "python tools/gameplay/build_eventscript_catalog.py [--check]",
        "validator": "python tools/gameplay/validate_eventscript_catalog.py",
        "unit_tests": "python -m unittest tests.gameplay.test_eventscript_catalog -v",
        "independent_decode": (
            "validator calls tools/gameplay/event_script_decoder.py decode_inventory on raw payload_hex from "
            "event_scripts.json and compares canonical values to event_scripts_decoded.json and this catalog."
        ),
        "expected": {
            "scripts": 126,
            "exports_total": 6547,
            "properties_total": 6541,
            "command_classes": 173,
            "condition_classes": 41,
            "unknown_command_classes": 4,
            "unknown_command_exports": 17,
            "object_references": 6421,
            "run_script_refs": 153,
            "run_script_unresolved": 1,
        },
    }

    # ------------------------------------------------------------------
    # Assemble
    # ------------------------------------------------------------------
    catalog = {
        "schema": SCHEMA,
        "generator": "tools/gameplay/build_eventscript_catalog.py",
        "description": (
            "Deterministic EventScript opcode/handler catalog and decoded reference for all 126 cooked "
            "CBS_ScriptAsset packages, built solely from committed derived artifacts."
        ),
        "sources": sources,
        "summary": summary,
        "property_type_system": type_system,
        "command_schema": {
            "schema_id": schema.get("schema"),
            "source": schema.get("source"),
            "mappings": schema.get("mappings"),
            "counts": schema.get("counts"),
            "root_class": schema_classes.get("CBS_ScriptAsset"),
            "structs": schema_structs,
            "enums": schema_enums,
            "note": "Command and condition class schemas (properties, inherited flags, resolved enum/struct types) are under command_classes[] and condition_classes[]; 215 = 1 root + 173 commands + 41 conditions and all 215 are mapped except the 4 BP commands.",
        },
        "execution_order_integrity": execution_order_integrity,
        "references": references_section,
        "localization": localization_section,
        "scripts": scripts_out,
        "command_classes": command_classes,
        "condition_classes": condition_classes,
        "unknown_command_classes": unknown_classes_out,
        "unused_cooked_bp_packages": unused_bp,
        "missing_targets": missing_targets_section,
        "defaults_and_omissions": defaults_section,
        "anomalies": anomalies_section,
        "exe_evidence": exe_evidence_section,
        "validation": validation_section,
    }
    context = {
        "schema_classes": schema_classes,
        "schema_structs": schema_structs,
        "schema_enums": schema_enums,
        "handlers": handlers,
        "exe_links": exe_links,
        "bp": bp,
        "bp_packages_summary": bp_packages_summary,
        "observed_for": observed_for,
    }
    return catalog, context


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------


def render_markdown(catalog: dict) -> str:
    s = catalog["summary"]
    lines: List[str] = []
    a = lines.append
    a("# EventScript opcode/handler catalog and 126-script decoded reference")
    a("")
    a("Task **p54** — deterministic derived catalog generated by `tools/gameplay/build_eventscript_catalog.py`.")
    a("Every count below is recomputed from committed derived artifacts; the raw execution values remain in")
    a("`analysis/gameplay/event_scripts_decoded.json` and are independently re-decoded from payload bytes by")
    a("`tools/gameplay/validate_eventscript_catalog.py`.")
    a("")
    a("## Summary")
    a("")
    a("| Metric | Count |")
    a("|---|---:|")
    rows = [
        ("Scripts (`CBS_ScriptAsset`)", s["scripts"]),
        ("Exports (root + commands/conditions/subobjects)", s["exports_total"]),
        ("Decoded properties", s["properties_total"]),
        ("Top-level command/comment nodes", s["top_level_nodes"]),
        ("Nested subobjects", s["subobjects"]),
        ("Command classes", s["command_classes"]),
        ("Command exports", s["command_exports"]),
        ("Condition classes", s["condition_classes"]),
        ("Condition exports", s["condition_exports"]),
        ("Unknown Blueprint command classes", s["unknown_command_classes"]),
        ("Unknown Blueprint command exports", s["unknown_command_exports"]),
        ("Unused cooked BP packages", s["unused_bp_packages"]),
        ("Object references resolved", s["object_reference_resolved"]),
        ("RunScript exports / resolved / unresolved", f"{s['run_script_exports']} / {s['run_script_resolved']} / {s['run_script_unresolved']}"),
        ("FText occurrences / distinct table:key", f"{s['text_occurrences']} / {s['text_distinct_table_key_pairs']}"),
    ]
    for label, val in rows:
        a(f"| {label} | {val} |")
    a("")
    a("Command families: " + ", ".join(
        f"`{fam}` {v['classes']} classes / {v['exports']} exports" for fam, v in s["command_families"].items()
    ) + ".")
    a("")
    a("Condition families: " + ", ".join(
        f"`{fam}` {v['classes']} classes / {v['exports']} exports" for fam, v in s["condition_families"].items()
    ) + ".")
    a("")
    a("Handler status: " + ", ".join(
        f"`{k}` {v} classes / {s['handler_status_exports'].get(k, 0)} exports"
        for k, v in s["handler_status_classes"].items()
    ) + ".")
    a("")

    a("## Source artifacts")
    a("")
    a("| Key | Path | Bytes | SHA-256 |")
    a("|---|---|---:|---|")
    for key, src in catalog["sources"].items():
        a(f"| `{key}` | `{src['path']}` | {src['bytes']:,} | `{src['sha256']}` |")
    a("")

    a("## Decoded reference model")
    a("")
    a("- Root `CBS_ScriptAsset.Commands` is an ordered array of `{package_index, name}` object references.")
    a("- References resolve to the same script's `exports[package_index - 1]`; **6,421/6,421** resolve and the graph is a")
    a("  strict bijection: every one of the 6,421 non-root exports is referenced exactly once.")
    a("- `execution_order` is the authored top-level sequence (3,057 nodes across 126 scripts); each entry matches the")
    a("  export's `top_level_order` and the root `Commands` array. The remaining 3,364 non-root exports are nested")
    a("  subobjects (conditions, branch commands, arguments) reached through property references.")
    a("- Full typed property values for each export are preserved in `analysis/gameplay/event_scripts_decoded.json`;")
    a("  the per-script `exports` list here indexes every export and its property count.")
    a("")
    integrity = catalog["execution_order_integrity"]
    a("Execution-order integrity checks: decoded order matches inventory = "
      f"`{integrity['decoded_order_matches_inventory']}`, top-level position match = "
      f"`{integrity['top_level_order_matches_execution_position']}`, root Commands refs equal order = "
      f"`{integrity['root_property_refs_equal_execution_order']}`, entries checked = {integrity['total_order_entries_checked']:,}.")
    a("")

    a("### Property type system (observed)")
    a("")
    a("| Serialized property type | Count |")
    a("|---|---:|")
    for k, v in catalog["property_type_system"]["observed_serialized_property_type_counts"].items():
        a(f"| `{k}` | {v} |")
    a("")
    a("| Value shape | Count |")
    a("|---|---:|")
    for k, v in catalog["property_type_system"]["observed_value_shape_counts"].items():
        a(f"| `{k}` | {v} |")
    a("")

    a("## Script table (126)")
    a("")
    a("| # | Script | Category | Exports | Props | Top-level | Cmd exports | Cond exports | Cmd classes | Cond classes | RunScript/unknown/missing flags | Package SHA-256 (prefix) |")
    a("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for i, sc in enumerate(catalog["scripts"], 1):
        flags = ", ".join(sc["flags"]) or "-"
        a(
            f"| {i} | `{sc['relative_path']}` | {sc['category']} | {sc['export_count']} | {sc['property_count']} | "
            f"{sc['top_level_node_count']} | {sc['command_export_count']} | {sc['condition_export_count']} | "
            f"{sc['command_class_count']} | {sc['condition_class_count']} | {flags} | `{str(sc['package_sha256'])[:12]}` |"
        )
    a("")

    a("## Command classes (173)")
    a("")
    a("`Prop` lists schema properties with inherited ones marked `*`; `obs` shows serialized present/omitted counts for")
    a("own properties. `Exe` is the verified native handler slot 84 (or `no_native_handler` for cooked BP classes).")
    a("")
    a("| Class | Status / kind | Exports | Scripts | Properties | Exe |")
    a("|---|---|---:|---:|---|---|")
    for c in catalog["command_classes"]:
        h = c.get("handler") or {}
        status = h.get("status", "-")
        kind = h.get("event_kind") or "-"
        prop_bits = []
        for p in c["schema"]["properties"]:
            if p["inherited"]:
                continue
            o = p["observed"]
            prop_bits.append(f"`{p['name']}:{p['type']['kind'].replace('Property', '')}` ({o['present']}/{o['present'] + o['omitted']})")
        props_txt = ", ".join(prop_bits) if prop_bits else "—"
        exe = c.get("exe") or {}
        exe_txt = f"`{exe.get('execute_va')}`" if exe.get("status") == "native_handler" else exe.get("status", "-")
        a(
            f"| `{c['name']}` | {status} / {kind} | {c['observed']['export_count']} | {c['observed']['script_count']} | "
            f"{props_txt} | {exe_txt} |"
        )
    a("")

    a("## Condition classes (41)")
    a("")
    a("| Class | Exports | Scripts | Own schema properties | Exe |")
    a("|---|---:|---:|---|---|")
    for c in catalog["condition_classes"]:
        own = [p for p in c["schema"]["properties"] if not p["inherited"]]
        bits = []
        for p in own:
            o = p["observed"]
            bits.append(f"`{p['name']}:{p['type']['kind'].replace('Property', '')}` ({o['present']}/{o['present'] + o['omitted']})")
        exe = c.get("exe") or {}
        exe_txt = f"`{exe.get('evaluate_va')}`" if exe.get("status") == "native_handler" else exe.get("status", "-")
        a(
            f"| `{c['name']}` | {c['observed']['export_count']} | {c['observed']['script_count']} | "
            f"{', '.join(bits) if bits else '— (inherited fields only)'} | {exe_txt} |"
        )
    a("")

    a("## Full parameter schemas")
    a("")
    a("Every class property type, inherited flag, observed present/omitted/distinct counts, observed shapes, top values,")
    a("reference resolutions and one exact decoded example per class are in the JSON (`command_classes[]`,")
    a("`condition_classes[]`). The tables below list the full property list per class in compact notation:")
    a("")
    a("### Command schemas")
    a("")
    a("| Class | Own / total props | Properties (`name:Type`, `*` = inherited) |")
    a("|---|---:|---|")
    for c in catalog["command_classes"]:
        bits = []
        for p in c["schema"]["properties"]:
            mark = "*" if p["inherited"] else ""
            bits.append(f"`{p['name']}:{p['type']['kind'].replace('Property', '')}{mark}`")
        a(f"| `{c['name']}` | {c['schema']['own_property_count']} / {c['schema']['total_property_count']} | {', '.join(bits) or '—'} |")
    a("")
    a("### Condition schemas")
    a("")
    a("| Class | Own / total props | Properties (`name:Type`, `*` = inherited) |")
    a("|---|---:|---|")
    for c in catalog["condition_classes"]:
        bits = []
        for p in c["schema"]["properties"]:
            mark = "*" if p["inherited"] else ""
            bits.append(f"`{p['name']}:{p['type']['kind'].replace('Property', '')}{mark}`")
        a(f"| `{c['name']}` | {c['schema']['own_property_count']} / {c['schema']['total_property_count']} | {', '.join(bits) or '—'} |")
    a("")

    a("## Native handler semantics (evidence-tagged)")
    a("")
    a("The following summaries come from the interim decompiled native handlers cited by VA; they are marked")
    a("`confirmed_against_decompiled_handler`, `partial`, or unresolved in the JSON. Semantics for all remaining BCS")
    a("Chobi commands are not yet recovered beyond their schema/handler VA and are intentionally not invented here.")
    a("")
    for c in catalog["command_classes"] + catalog["condition_classes"]:
        sem = c.get("semantics")
        if sem:
            a(f"- **`{c['name']}`** ({sem['confidence']}): {sem['behavior']} *Evidence:* {sem['evidence']}.")
    a("")

    a("## Unknown Blueprint command classes (4 classes / 17 exports)")
    a("")
    a("These four classes are cooked BlueprintGeneratedClass commands with `schema mapped=false`, zero serialized")
    a("properties in all exports, and no native vtable/string in the executable. Their K2 bytecode is committed in")
    a("`analysis/gameplay/event_bp_command_bytecode.json` and summarized below; Blueprint VM integration remains open.")
    a("")
    for u in catalog["unknown_command_classes"]:
        a(f"### `{u['name']}`")
        a("")
        a(f"- Observed exports: **{u['observed_export_count']}** across {u['script_count']} scripts; serialized properties: 0.")
        a(f"- Bytecode behavior: {u['bytecode_behavior_summary']}")
        a(f"- Confidence: `{u['confidence']}`. {u['missing_evidence']}")
        occ = ", ".join(f"`{o['script']}` export {o['export_index']}" for o in u["occurrences"])
        a(f"- Occurrences: {occ}")
        if u.get("bp_package"):
            fn_names = ", ".join(f"{fn['name']} ({fn['bytecode_count']})" for fn in u["bp_package"]["functions"])
            a(f"- BP package functions: {fn_names}.")
            for fn in u["bp_package"]["functions"]:
                if fn["name"].startswith("ExecuteUbergraph"):
                    calls = ", ".join(f"`{x}`" for x in fn["calls"])
                    lvf = ", ".join(f"`{x}`" for x in fn["local_virtual_calls"]) or "none"
                    a(f"  - Calls: {calls}.")
                    a(f"  - Local virtual calls: {lvf}.")
        a("")
    a("### Unused cooked BP packages")
    a("")
    for u in catalog["unused_cooked_bp_packages"]:
        a(f"- `{u['package']}` (`{u['class_name']}`): 0 script exports. {u['bytecode_behavior_summary']}")
    a("")

    a("## Missing RunScript target")
    a("")
    mt = catalog["missing_targets"]
    a(f"RunScript exports: {mt['run_script_export_count']}; resolved: {mt['resolved_count']}; unresolved: {mt['unresolved_count']}; "
      f"distinct target assets: {mt['distinct_target_assets']}; SubCommands serialized: {mt['sub_commands_serialized_total']}.")
    a("")
    for r in mt["unresolved"]:
        a(f"- `{r['script']}` export {r['export_index']} (`{r['name']}`) -> `{r['target_path']}` (`resolved={r['resolved']}`).")
    a(f"- Native behavior: {mt['native_missing_target_behavior']['behavior']} *Evidence:* {mt['native_missing_target_behavior']['evidence']}.")
    a(f"- Non-aliasing: {mt['non_aliasing_note']}")
    a(f"- Similar existing assets: {', '.join('`'+x+'`' for x in mt['similar_existing_assets'])}; referenced by: "
      f"{', '.join('`'+x+'`' for x in mt['similar_existing_asset_referenced_by'])}.")
    a("")
    a("## Defaults and omissions")
    a("")
    ds = catalog["defaults_and_omissions"]
    for item in ds["serialization_model"]:
        a(f"- **{item['confidence']}** — {item['claim']} *Evidence:* {item['evidence']}")
    a("")
    a(f"Correction note: {ds['ctor_correction_note']}")
    a("")
    a("### Constructor-confirmed native defaults")
    a("")
    a("| Class (ctor VA) | Property | Offset | Default | Encoding | Observed present/omitted | Explicit present equal to default |")
    a("|---|---|---|---|---|---:|---:|")
    for cc in ds["native_ctor_defaults"]:
        for fld in cc["fields"]:
            obs = fld["observed"]
            match_txt = (
                str(fld["explicit_present_equals_default"])
                if fld.get("default_comparison_supported")
                else "n/a (uncomparable; present=" + str(obs["present"]) + ")"
            )
            a(
                f"| `{cc['class']}` (`{cc['ctor_va']}`) | `{fld['property']}` | {fld['offset']} | "
                f"`{json.dumps(fld['value'], ensure_ascii=False)}` | {fld['encoding']} | "
                f"{obs['present']}/{obs['export_count']} present, {obs['omitted']} omitted | {match_txt} |"
            )
    a("")
    a("### Case studies")
    a("")
    for cs in ds["case_studies"]:
        a(f"#### `{cs['class']}` — {cs['title']}")
        a("")
        a(f"- Default: {cs['default']}")
        a(f"- Confidence: `{cs['confidence']}`. Evidence: {cs['evidence']}.")
        a(f"- Behavior: {cs['behavior']}")
        bits = []
        for pname, o in cs["observed"].items():
            bits.append(f"`{pname}` {o['present']}/{o['export_count']} present ({o['distinct']} distinct, omitted {o['omitted']})")
        if bits:
            a("- Observed: " + "; ".join(bits) + ".")
        a("")
    if ds["hide_comic_blackout_wait_true_exports"]:
        a("Explicit `HideComicBlackOut.Wait=true` exports: " + ", ".join(
            f"`{x['script']}` #{x['export_index']}" for x in ds["hide_comic_blackout_wait_true_exports"]
        ) + ".")
        a("")
    a("### Properties never serialized in this dataset")
    a("")
    a("For every class this is an explicit list (no value guessed); exact defaults exist only where a constructor")
    a("disassembly is listed above or a serialization pattern is cited in a case study. Base fields")
    a("`RequiredContextClass`, `ActiveInstance`, `TimerWorld` are never serialized on any command; condition base")
    a("`ActiveInstance` and `bNegate` are likewise omitted except when a non-default override is serialized (none of the")
    a("observed bNegate values are true).")
    a("")
    a("| Class | Never serialized properties |")
    a("|---|---|")
    for cls, props in ds["never_serialized_by_class"].items():
        a(f"| `{cls}` | {', '.join('`'+p+'`' for p in props)} |")
    a("")

    a("## Anomalies")
    a("")
    an = catalog["anomalies"]
    a("### Switch/Case patterns")
    a("")
    for sw in an["switch_case_anomalies"]:
        a(f"- `{sw['script']}` Switch export {sw['switch_export_index']} (top level position {sw['top_level_order']}, "
          f"outer export {sw['outer_export_index']}), pattern `{sw['pattern']}`, {sw['case_count']} cases; "
          f"result-index={sw['has_result_index_condition']}, other-condition={sw['has_other_condition']}, "
          f"default-without-conditions={sw['has_default_case_without_conditions']}, "
          f"mixed-result+other={sw['mixes_result_index_with_other_conditions']}.")
        for cd in sw["cases"]:
            conds = []
            for c in cd["conditions"]:
                val = c["properties"].get("Value")
                op = c["properties"].get("Op")
                extra = f" Op={op}" if op is not None else ""
                if val is not None:
                    conds.append(f"{c['class_name']}(Value={val}{extra})")
                else:
                    conds.append(f"{c['class_name']}")
            a(f"  - Case export {cd['case_export_index']}: conditions={'; '.join(conds) if conds else 'omitted/default'}; commands={cd['commands_count']}.")
    a("")
    a("### Backward jumps")
    a("")
    for bj in an["backward_jumps"]:
        a(f"- `{bj['script']}` jump export {bj['export_index']} label `{bj['label']}` TargetPath `{json.dumps(bj['target_path'], ensure_ascii=False)}` bBackward=true.")
    a("")
    a("Other anomaly inventory:")
    a(f"- Unknown BP command exports: {an['unknown_bp_command_exports']} across 4 classes; unused cooked BP packages: {an['unused_bp_packages']}.")
    a(f"- Unresolved RunScript target: {mt['unresolved_count']} (`CS_Serach_ConfirmFinishSearch` export 44).")
    a("")

    a("## Localization")
    a("")
    loc = catalog["localization"]
    a(f"FText occurrences: **{loc['text_occurrences']}** ({loc['string_table_entries']} StringTableEntry, {loc['base_entries']} Base); "
      f"distinct tables: {loc['distinct_tables']}; distinct table:key pairs: {loc['distinct_table_key_pairs']}; empty keys: {loc['empty_keys']}; "
      f"non-empty localized strings: {loc['localized_string_nonempty']}.")
    a("")
    a("| Table | Occurrences |")
    a("|---|---:|")
    for k, v in loc["table_occurrences"].items():
        a(f"| `{k}` | {v} |")
    a("")
    a(loc["note"])
    a("")

    a("## Executable evidence")
    a("")
    ee = catalog["exe_evidence"]
    val = ee["sidecar"]["validation"]
    a(f"- Sidecar: `{ee['sidecar']['path']}` (`{ee['sidecar']['schema']}`).")
    a(f"- Handler slot checks: {val['slot84_matches_handler_index']}/{val['slot84_checked']} match; "
      f"constructor vtable LEA checks: {val['ctor_vtable_lea_matches']}/{val['ctor_vtable_lea_checked']} match; "
      f"registration VA checks against classes.json: {val['registration_matches_classes_json']}/{val['registration_checked_against_classes_json']} match.")
    if val.get("p09_interim_comparison"):
        p9 = val["p09_interim_comparison"]
        a(f"- p09 interim comparison: {p9['execute_va_agree']}/{p9['classes_in_both']} agree; "
          f"{p9['execute_va_differ']} differ (sidecar follows executable bytes; disagreements: "
          + ", ".join(f"{d['name']} {d['exe']} vs {d['p09']}" for d in p9["disagreements"]) + ").")
    a("- VM core entries:")
    for v in ee["vm_core"]:
        a(f"  - `{v['name']}` {v.get('va') or 'n/a'}: {v['summary']} ({v['evidence']})")
    a("")
    for note in ee["provenance_notes"]:
        a(f"- {note}")
    a("")

    a("## Validation")
    a("")
    a("```powershell")
    a("python tools/gameplay/build_eventscript_catalog.py --check")
    a("python tools/gameplay/validate_eventscript_catalog.py")
    a("python -m unittest tests.gameplay.test_eventscript_catalog -v")
    a("```")
    a("")
    a("The validator independently re-decodes every raw export payload from `event_scripts.json` using")
    a("`event_script_decoder.py`, checks the decoded oracle JSON, then verifies every schema class, property, observed")
    a("count, shape, top value, reference resolution, example, BP bytecode mapping, missing target, default/observations")
    a("tables and Markdown coverage. Exit codes: 0 pass, 1 validation failure, 2 missing/malformed artifact.")
    a("")
    return "\n".join(lines)


def write_outputs(repo: Path, catalog: dict, json_path: Path, md_path: Path) -> Tuple[bytes, bytes]:
    json_bytes = (json.dumps(catalog, ensure_ascii=False, indent=1) + "\n").replace("\r\n", "\n").encode("utf-8")
    md_text = render_markdown(catalog).replace("\r\n", "\n")
    md_bytes = (md_text + "\n").encode("utf-8")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_bytes(json_bytes)
    md_path.write_bytes(md_bytes)
    return json_bytes, md_bytes


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--json-out", default=None, help=f"default {DEFAULT_JSON}")
    ap.add_argument("--md-out", default=None, help=f"default {DEFAULT_MD}")
    ap.add_argument("--check", action="store_true", help="verify committed outputs match a fresh build without writing")
    args = ap.parse_args(argv)
    repo = Path(args.repo_root).resolve()
    json_path = Path(args.json_out) if args.json_out else repo / DEFAULT_JSON
    md_path = Path(args.md_out) if args.md_out else repo / DEFAULT_MD
    if not json_path.is_absolute():
        json_path = repo / json_path
    if not md_path.is_absolute():
        md_path = repo / md_path

    try:
        catalog, _ctx = build_catalog(repo)
    except Exception as ex:
        print(f"[catalog] ERROR: {type(ex).__name__}: {ex}", file=sys.stderr)
        return 2

    json_bytes = (json.dumps(catalog, ensure_ascii=False, indent=1) + "\n").replace("\r\n", "\n").encode("utf-8")
    md_bytes = (render_markdown(catalog).replace("\r\n", "\n") + "\n").encode("utf-8")

    if args.check:
        ok = True
        for path, fresh in ((json_path, json_bytes), (md_path, md_bytes)):
            if not path.exists():
                print(f"[catalog] CHECK FAIL: missing {path}")
                ok = False
                continue
            current = path.read_bytes()
            if current != fresh:
                print(f"[catalog] CHECK FAIL: {path} differs (committed {len(current)} B sha256={sha256_bytes(current)}, "
                      f"fresh {len(fresh)} B sha256={sha256_bytes(fresh)})")
                ok = False
        if ok:
            print(f"[catalog] CHECK OK: {json_path.name} sha256={sha256_bytes(json_bytes)} ({len(json_bytes)} B); "
                  f"{md_path.name} sha256={sha256_bytes(md_bytes)} ({len(md_bytes)} B)")
            return 0
        return 1

    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_bytes(json_bytes)
    md_path.write_bytes(md_bytes)
    print(f"[catalog] wrote {json_path} ({len(json_bytes)} B sha256={sha256_bytes(json_bytes)})")
    print(f"[catalog] wrote {md_path} ({len(md_bytes)} B sha256={sha256_bytes(md_bytes)})")
    s = catalog["summary"]
    print("[catalog] summary " + json.dumps({
        "scripts": s["scripts"],
        "command_classes": s["command_classes"],
        "condition_classes": s["condition_classes"],
        "unknown_bp_classes": s["unknown_command_classes"],
        "unknown_bp_exports": s["unknown_command_exports"],
        "refs": s["object_reference_instances"],
        "runscript_unresolved": s["run_script_unresolved"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
