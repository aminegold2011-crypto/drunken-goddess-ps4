#!/usr/bin/env python3
"""p17 helper (agent-24): step-level verification of the 4 used BP command
classes from the raw decoded Kismet bytecode plus the two unused cooked
letterbox packages.

This tool is independent of the p09 CFG step table and of the C++ host model:

  1. It parses the raw Kismet ubergraph listings embedded in
     ``analysis/gameplay/eventscript_vm_inputs.json`` (`bp_program_text`),
     which came from the CUE4Parse dump of the cooked Blueprint packages
     (base dispatch slot84 thunk 0x144486700 -> helper 0x1444807a0 ->
     ProcessEvent slot74 0x1414cf160).
  2. It runs a small Kismet bytecode interpreter over those instructions for a
     context matrix: WB_MainGame_C widget count 0/1/2, SelectGlassGuide object
     valid/invalid, BCS_MainGameSubsystem available/missing,
     BCS_PlayerProgressSubsystem available/missing, reward values (0, positive,
     int32 max, negative) and the latent Delay 0.5 s continuation (linkage 26,
     uid 1224517412, ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin).
  3. It cross-checks the raw bytecode against the p09 dossier
     (``analysis/gameplay/eventscript_vm_recovered.json`` bp_resolution steps,
     ``tests/vectors/eventscript_vm_vectors.json`` BP behavioral vectors) and
     against the 17 BP exports in ``analysis/gameplay/event_scripts_decoded.json``.
  4. It writes ``analysis/gameplay/p17_agent24_bp.json`` with the parsed
     programs, per-context golden vectors (expected ``dg::story::recovered::
     execute_bp_program`` field/event results) and detailed instruction traces.
     ``tests/event_runtime/test_p17_agent24_bp.cpp`` loads the golden vectors
     and asserts the C++ host model reproduces every field and event.

Usage (from repo root):
  python tools/gameplay/p17_agent24_bp_vectors.py            # write JSON
  python tools/gameplay/p17_agent24_bp_vectors.py --check    # verify bytes
  python tools/gameplay/p17_agent24_bp_vectors.py --verify   # checks only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.p17_agent24_bp/1"
GENERATOR = "tools/gameplay/p17_agent24_bp_vectors.py"
OUT_REL = "analysis/gameplay/p17_agent24_bp.json"
INPUTS_REL = "analysis/gameplay/eventscript_vm_inputs.json"
DOSSIER_REL = "analysis/gameplay/eventscript_vm_recovered.json"
DECODED_REL = "analysis/gameplay/event_scripts_decoded.json"
VECTORS_REL = "tests/vectors/eventscript_vm_vectors.json"

ROOT = Path(__file__).resolve().parents[2]

USED_CLASSES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BP_ChobiCommand_HideSelectGlassGuide_C",
    "BP_ChobiCommand_ShowSelectGlassGuide_C",
]
UNUSED_CLASSES = [
    "BP_ChobiCommand_ShowLetterBox_C",
    "BP_ChobiCommand_HideLetterBox_C",
]

# Static facts recovered from the exe/dossier (see eventscript_vm_recovered.json
# bp_resolution.base_dispatch and the BP command dispatch entries).
BASE_DISPATCH = {
    "slot84_thunk": "0x144486700",
    "helper": "0x1444807a0",
    "execute_fname": "0x148ad2218",
    "process_event_slot74": "0x1414cf160",
    "return_value": 1,
}

# Semantic event names matching dg::story::recovered::BpEventKind spelling so
# the generated vectors are directly usable by the C++ test.
EVENT_KIND = {
    "parent_execute": "ParentExecute",
    "set_array": "ResetFoundWidgets",
    "get_all_widgets": "GetAllWidgetsOfClass",
    "array_is_not_empty": "ArrayIsNotEmpty",
    "array_get": "ArrayGet",
    "array_get_oob": "ArrayGetOutOfBounds",
    "widget_action": "WidgetAction",
    "widget_action_skipped": "WidgetActionSkipped",
    "delay": "DelayScheduled",
    "jump": "Jump",
    "jump_if_not": "Branch",
    "get_world_subsystem": "GetWorldSubsystem",
    "get_game_instance_subsystem": "GetGameInstanceSubsystem",
    "calc_reward": "CalcVictoryCoinReward",
    "add_coin": "AddCoin",
    "parent_finish_execute": "ParentFinishExecute",
    "pop_flow": "PopExecutionFlow",
    "return": "Return",
}

WIDGET_ACTION = {
    "Pop Coin UI": "PopCoinUI",
    "Out Coin UI": "OutCoinUI",
    "StartIn": "StartIn",
    "StartOut": "StartOut",
    "ShowLetterBox": "ShowLetterBox",
    "HideLetterBox": "HideLetterBox",
}


# ---------------------------------------------------------------------------
# Raw bytecode parsing
# ---------------------------------------------------------------------------
def parse_bp_program_text(text: str) -> dict:
    """Parse the bp_program_text listing into per-package programs."""
    packages: dict[str, dict] = {}
    current_pkg = None
    current_func = None
    in_ubergraph = False
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\n")
        if line.startswith("#########################"):
            pkg_file = line[len("#########################"):].strip()
            current_pkg = pkg_file[:-len(".uasset")] if pkg_file.endswith(".uasset") else pkg_file
            packages[current_pkg] = {
                "package_file": pkg_file,
                "functions": {},
                "entry_offset": None,
                "entry_function": None,
                "execute_tokens": [],
                "ubergraph_name": None,
                "instructions": [],
                "instructions_by_pc": {},
            }
            current_func = None
            in_ubergraph = False
            continue
        if current_pkg is None:
            continue
        if line.startswith("== "):
            rest = line[3:]
            if ": " in rest or rest.endswith(":"):
                name_part, _, tail = rest.partition(": ")
            else:
                name_part, tail = rest, ""
            current_func = name_part.strip()
            packages[current_pkg]["functions"][current_func] = {
                "has_inline_listing": bool(tail.strip()),
            }
            if current_func == "Execute":
                # Python-repr list of {'offset': N, 'json': '{...}'}; extract the
                # EX_LocalFinalFunction target and the EX_IntConst entry offset.
                offset_match = re.search(r'"Parameters":\[\{"Token":"EX_IntConst","Value":(-?\d+)\}\]', tail)
                if offset_match is None:
                    offset_match = re.search(r'"Token":"EX_IntConst","Value":(-?\d+)', tail)
                func_match = re.search(r"ExecuteUbergraph_[A-Za-z0-9_]+", tail)
                packages[current_pkg]["entry_offset"] = int(offset_match.group(1)) if offset_match else None
                packages[current_pkg]["entry_function"] = func_match.group(0) if func_match else None
                packages[current_pkg]["execute_tokens"] = re.findall(r'"Token":"(EX_[A-Za-z0-9_]+)"', tail)
                packages[current_pkg]["execute_expression_count"] = tail.count("'offset':")
                packages[current_pkg]["functions"][current_func]["calls_entry"] = packages[current_pkg]["entry_function"]
                packages[current_pkg]["functions"][current_func]["entry_offset"] = packages[current_pkg]["entry_offset"]
                in_ubergraph = False
            elif current_func.startswith("ExecuteUbergraph_"):
                packages[current_pkg]["ubergraph_name"] = current_func
                in_ubergraph = True
            else:
                in_ubergraph = False
            continue
        if in_ubergraph:
            m = re.match(r"^\s*@\s*(\d+)\s+\[(\d+)\]\s+(.*)$", line)
            if m:
                pc = int(m.group(1))
                index = int(m.group(2))
                raw = m.group(3).strip()
                instr = classify_instruction(pc, index, raw)
                packages[current_pkg]["instructions"].append(instr)
                packages[current_pkg]["instructions_by_pc"][str(pc)] = instr
    for pkg in packages.values():
        pcs = [i["pc"] for i in pkg["instructions"]]
        if pcs != sorted(pcs):
            raise ValueError(f"instructions not sorted for {pkg['package_file']}")
    return packages


RE_PUSH = re.compile(r"^PUSH\((\d+)\)$")
RE_JUMP = re.compile(r"^JUMP\((\d+)\)$")
RE_JUMPIFNOT = re.compile(
    r"^JUMPIFNOT\((\d+),\s*EX_LocalVariable\((\w+):BoolProperty\)\)$")
RE_SETARRAY = re.compile(
    r"^SETARRAY\(EX_LocalVariable\((\w+):ArrayProperty\) = \[\]\)$")
RE_DELAY = re.compile(
    r"^CALLMATH\(Class'KismetSystemLibrary:Delay'\[EX_Self, EX_FloatConst\(([-0-9.eE+]+)\), "
    r"STRUCT\(Class'LatentActionInfo', SKIP\((\d+)\), EX_IntConst\((\d+)\), "
    r"EX_NameConst\('([^']+)'\), EX_Self\)\]\)$")
RE_GET_SUBSYSTEM = re.compile(
    r"^LETOBJ\(EX_LocalVariable\((\w+):ObjectProperty\) = CALLMATH\(Class'"
    r"SubsystemBlueprintLibrary:(GetWorldSubsystem|GetGameInstanceSubsystem)'"
    r"\[EX_Self, OBJ\(Class'([^']+)'\)\]\)\)$")
RE_CALC_REWARD = re.compile(
    r"^LET\(EX_LocalVariable\((\w+):IntProperty\) = CTX\(EX_LocalVariable\((\w+):ObjectProperty\)"
    r"\.Class'([^']+):CalcVictoryCoinReward'\[\]\)\)$")
RE_ARRAY_ISNOTEMPTY = re.compile(
    r"^LETBOOL\(EX_LocalVariable\((\w+):BoolProperty\) = CTX\(OBJ\(Class'Default__KismetArrayLibrary'\)"
    r"\.Class'KismetArrayLibrary:Array_IsNotEmpty'\[EX_LocalVariable\((\w+):ArrayProperty\)\]\)\)$")
RE_GET_ALL_WIDGETS = re.compile(
    r"^CTX\(OBJ\(Class'Default__WidgetBlueprintLibrary'\)\.Class'WidgetBlueprintLibrary:"
    r"GetAllWidgetsOfClass'\[EX_Self, EX_LocalVariable\((\w+):ArrayProperty\), "
    r"OBJ\(WidgetBlueprintGeneratedClass'([^']+)'\), (EX_True|EX_False)\]\)$")
RE_ARRAY_GET = re.compile(
    r"^CTX\(OBJ\(Class'Default__KismetArrayLibrary'\)\.Class'KismetArrayLibrary:Array_Get'"
    r"\[EX_LocalVariable\((\w+):ArrayProperty\), EX_IntConst\((-?\d+)\), "
    r"EX_LocalVariable\((\w+):ObjectProperty\)\]\)$")
RE_ADDCOIN = re.compile(
    r"^CTX\(EX_LocalVariable\((\w+):ObjectProperty\)\.Class'([^']+):AddCoin'"
    r"\[EX_LocalVariable\((\w+):IntProperty\)\]\)$")
RE_WIDGET_CALL = re.compile(
    r"^CTX\(EX_LocalVariable\((\w+):ObjectProperty\)\.([^\[\]]+)\[\]\)$")
RE_WIDGET_PROP_CALL = re.compile(
    r"^CTX\(CTX\(EX_LocalVariable\((\w+):ObjectProperty\)\.EX_InstanceVariable\((\w+):ObjectProperty\)\)"
    r"\.([^\[\]]+)\[\]\)$")


def classify_instruction(pc: int, index: int, raw: str) -> dict:
    """Classify one raw Kismet bytecode instruction into a structured record."""
    base = {"pc": pc, "index": index, "raw": raw}
    if raw.startswith("PUSH("):
        m = RE_PUSH.match(raw)
        if m:
            return {**base, "kind": "push_flow", "target": int(m.group(1))}
    if raw == "COMPUTEDJUMP(EX_LocalVariable(EntryPoint:IntProperty))":
        return {**base, "kind": "computed_jump_entry"}
    if raw == "POPFLOW":
        return {**base, "kind": "pop_flow"}
    if raw.startswith("POPIFNOT("):
        m = re.match(r"^POPIFNOT\(EX_LocalVariable\((\w+):BoolProperty\)\)$", raw)
        if m:
            return {**base, "kind": "pop_if_not", "cond_local": m.group(1)}
    if raw.startswith("JUMP("):
        m = RE_JUMP.match(raw)
        if m:
            return {**base, "kind": "jump", "target": int(m.group(1))}
    if raw.startswith("JUMPIFNOT("):
        m = RE_JUMPIFNOT.match(raw)
        if m:
            return {**base, "kind": "jump_if_not", "target": int(m.group(1)),
                    "cond_local": m.group(2)}
    if raw.startswith("SETARRAY("):
        m = RE_SETARRAY.match(raw)
        if m:
            return {**base, "kind": "set_array", "out_local": m.group(1)}
    if raw.startswith("CALLMATH(Class'KismetSystemLibrary:Delay'"):
        m = RE_DELAY.match(raw)
        if m:
            return {
                **base,
                "kind": "delay",
                "seconds": float(m.group(1)),
                "seconds_literal": m.group(1),
                "linkage": int(m.group(2)),
                "uid": int(m.group(3)),
                "execution_function": m.group(4),
                "callback_target": "self",
            }
    if raw.startswith("LETOBJ("):
        m = RE_GET_SUBSYSTEM.match(raw)
        if m:
            method = m.group(2)
            return {
                **base,
                "kind": "get_world_subsystem" if method == "GetWorldSubsystem" else "get_game_instance_subsystem",
                "out_local": m.group(1),
                "method": method,
                "subsystem_class": m.group(3),
            }
    if raw.startswith("LET("):
        m = RE_CALC_REWARD.match(raw)
        if m:
            return {
                **base,
                "kind": "calc_reward",
                "out_local": m.group(1),
                "owner_local": m.group(2),
                "owner_class": m.group(3),
            }
    if raw.startswith("LETBOOL("):
        m = RE_ARRAY_ISNOTEMPTY.match(raw)
        if m:
            return {
                **base,
                "kind": "array_is_not_empty",
                "out_local": m.group(1),
                "array_local": m.group(2),
            }
    if raw == "Class'CBS_Command:Execute'[]":
        return {**base, "kind": "parent_execute", "parent_class": "CBS_Command"}
    if raw == "Class'CBS_Command:FinishExecute'[]":
        return {**base, "kind": "parent_finish_execute", "parent_class": "CBS_Command"}
    if raw.startswith("CTX(OBJ(Class'Default__WidgetBlueprintLibrary')"):
        m = RE_GET_ALL_WIDGETS.match(raw)
        if m:
            return {
                **base,
                "kind": "get_all_widgets",
                "out_local": m.group(1),
                "widget_class": m.group(2),
                "top_level_only": m.group(3) == "EX_True",
            }
    if raw.startswith("CTX(OBJ(Class'Default__KismetArrayLibrary')"):
        m = RE_ARRAY_GET.match(raw)
        if m:
            return {
                **base,
                "kind": "array_get",
                "array_local": m.group(1),
                "index": int(m.group(2)),
                "out_local": m.group(3),
            }
    if raw.startswith("CTX(CTX(EX_LocalVariable("):
        m = RE_WIDGET_PROP_CALL.match(raw)
        if m:
            return {
                **base,
                "kind": "widget_property_call",
                "item_local": m.group(1),
                "property": m.group(2),
                "method": m.group(3),
            }
    if raw.startswith("CTX(EX_LocalVariable("):
        m = RE_ADDCOIN.match(raw)
        if m:
            return {
                **base,
                "kind": "add_coin",
                "owner_local": m.group(1),
                "owner_class": m.group(2),
                "arg_local": m.group(3),
            }
        m = RE_WIDGET_CALL.match(raw)
        if m:
            return {
                **base,
                "kind": "widget_call",
                "item_local": m.group(1),
                "method": m.group(2),
            }
    if raw == "RETURN(EX_Nothing)":
        return {**base, "kind": "return"}
    if raw == "EX_EndOfScript":
        return {**base, "kind": "end_of_script"}
    return {**base, "kind": "unclassified"}


# ---------------------------------------------------------------------------
# Kismet bytecode interpreter (subset used by the BP command ubergraphs)
# ---------------------------------------------------------------------------
def default_context(**overrides) -> dict:
    ctx = {
        "main_game_widget_count": 1,
        "select_glass_guide_valid": True,
        "world_subsystem_available": True,
        "game_instance_subsystem_available": True,
        "victory_coin_reward": 0,
    }
    ctx.update(overrides)
    return ctx


def static_program_facts(pkg: dict) -> dict:
    """Facts derived purely from the parsed instruction stream."""
    instrs = pkg["instructions"]
    by_kind = {}
    for i in instrs:
        by_kind.setdefault(i["kind"], []).append(i)
    # Prologue stub = instructions up to and including the COMPUTEDJUMP that
    # enters the ubergraph at the Execute entry point (e.g. AddCoin pc0
    # PUSH(401) + pc5 COMPUTEDJUMP; the other packages only have pc0
    # COMPUTEDJUMP). Later PushExecutionFlow instructions (letterbox pc15) are
    # real body steps listed in the p09 step table.
    prologue_last = 0
    for idx, i in enumerate(instrs):
        if i["kind"] == "computed_jump_entry":
            prologue_last = idx
            break
    stub_pcs = [i["pc"] for i in instrs[: prologue_last + 1]]
    body_pcs = [i["pc"] for i in instrs
                if i["pc"] not in stub_pcs and i["kind"] != "end_of_script"]
    # The 4 used BP classes guard Array_Get with Array_IsNotEmpty + JUMPIFNOT;
    # the 2 unused letterbox packages use the equivalent PUSH/POPIFNOT/POPFLOW
    # idiom (pc129/134 PopExecutionFlowIfNot) instead. Both guard forms count.
    guard = bool(by_kind.get("array_is_not_empty")) and (
        bool(by_kind.get("jump_if_not")) or bool(by_kind.get("pop_if_not")))
    array_gets = by_kind.get("array_get", [])
    widget_calls = by_kind.get("widget_call", [])
    prop_calls = by_kind.get("widget_property_call", [])
    widget_action = None
    widget_action_kind = None
    select_glass_property = None
    if widget_calls:
        widget_action = widget_calls[0]["method"]
        widget_action_kind = WIDGET_ACTION.get(widget_action)
    if prop_calls:
        widget_action = prop_calls[0]["method"]
        widget_action_kind = WIDGET_ACTION.get(widget_action)
        select_glass_property = prop_calls[0]["property"]
    delays = by_kind.get("delay", [])
    delay = delays[0] if delays else None
    parent_finish = [i for i in instrs if i["kind"] == "parent_finish_execute"]
    return {
        "entry_offset": pkg["entry_offset"],
        "ubergraph_name": pkg["ubergraph_name"],
        "ubergraph_expression_count": len(instrs),
        "stub_pcs": stub_pcs,
        "body_pcs": body_pcs,
        "unclassified_pcs": [i["pc"] for i in by_kind.get("unclassified", [])],
        "array_is_not_empty_guard": guard,
        "array_get_unguarded": bool(array_gets) and not guard,
        "array_get_pc": array_gets[0]["pc"] if array_gets else None,
        "widget_class": (by_kind.get("get_all_widgets") or [{}])[0].get("widget_class"),
        "widget_action_method": widget_action,
        "widget_action_kind": widget_action_kind,
        "select_glass_property": select_glass_property,
        "has_latent_delay": delay is not None,
        "delay": (
            {
                "pc": delay["pc"],
                "seconds": delay["seconds"],
                "linkage": delay["linkage"],
                "uid": delay["uid"],
                "execution_function": delay["execution_function"],
                "callback_target": delay["callback_target"],
            }
            if delay is not None
            else None
        ),
        "parent_execute": bool(by_kind.get("parent_execute")),
        "finish_execute_pcs": [i["pc"] for i in parent_finish],
        # Filled in from a representative interpreter execution trace after the
        # context-matrix vectors are generated (see trace_call_sequence()).
        "call_sequence": [],
        "subsystem_classes": {
            "world": (by_kind.get("get_world_subsystem") or [{}])[0].get("subsystem_class"),
            "game_instance": (by_kind.get("get_game_instance_subsystem") or [{}])[0].get("subsystem_class"),
        },
        # CalcVictoryCoinReward/AddCoin are the recovered method names; the
        # owner_class fields record which subsystem class receives the call.
        "reward_method": "CalcVictoryCoinReward" if by_kind.get("calc_reward") else None,
        "reward_owner_class": (by_kind.get("calc_reward") or [{}])[0].get("owner_class"),
        "add_coin_method": "AddCoin" if by_kind.get("add_coin") else None,
        "add_coin_owner_class": (by_kind.get("add_coin") or [{}])[0].get("owner_class"),
    }


class BpInterpreter:
    """Executes one parsed ubergraph for one context matrix entry."""

    def __init__(self, pkg: dict, context: dict):
        self.pkg = pkg
        self.ctx = context
        self.instrs = pkg["instructions"]
        self.pc_to_idx = {i["pc"]: idx for idx, i in enumerate(self.instrs)}
        self.entry_offset = pkg["entry_offset"]
        if self.entry_offset is None:
            raise ValueError(f"no entry offset for {pkg['package_file']}")
        self.facts = static_program_facts(pkg)
        self.widgets = [
            {"index": i, "class": self.facts["widget_class"]}
            for i in range(max(0, int(context["main_game_widget_count"])))
        ]
        self.reset_dynamic()

    def reset_dynamic(self):
        self.locals = {}
        self.flow = []
        self.sync_trace = []
        self.latent_trace = []
        self.events = []
        self.parent_execute_called = False
        self.parent_finish_execute_called = False
        self.widget_action_invoked = False
        self.widget_action_method = None
        self.select_glass_property_read = False
        self.select_glass_property_valid = False
        self.array_get_out_of_bounds = False
        self.array_is_not_empty = False
        self.delay_scheduled = None
        self.latent_resume_ran = False
        self.latent_resume_pc = -1
        self.world_subsystem_resolved = False
        self.game_instance_subsystem_resolved = False
        self.reward_computed = False
        self.reward = 0
        self.add_coin_invoked = False
        self.coin_balance_delta = 0

    # -- event helpers -----------------------------------------------------
    def _event(self, kind: str, pc: int, latent: bool, detail: str, **extra):
        ev = {"kind": EVENT_KIND.get(kind, kind), "pc": pc, "latent": latent, "detail": detail}
        ev.update(extra)
        self.events.append(ev)
        return ev

    def _append_trace(self, trace: list, instr: dict, latent: bool, detail: str, **extra):
        entry = {
            "pc": instr["pc"],
            "raw_kind": instr["kind"],
            "latent": latent,
            "detail": detail,
        }
        entry.update(extra)
        trace.append(entry)

    # -- execution ---------------------------------------------------------
    def run(self) -> dict:
        self._run_phase(start_pc=0, latent=False)
        if self.facts["has_latent_delay"]:
            linkage = self.facts["delay"]["linkage"]
            self.latent_resume_ran = True
            self.latent_resume_pc = linkage
            # UE Kismet latently resumes the ubergraph through a new
            # ProcessEvent/FFrame: locals are reset to their type defaults and
            # the execution flow stack is empty.
            self.locals = {}
            self.flow = []
            self._run_phase(start_pc=linkage, latent=True)
        return self.result()

    def _run_phase(self, start_pc: int, latent: bool) -> None:
        trace = self.latent_trace if latent else self.sync_trace
        if start_pc not in self.pc_to_idx:
            raise ValueError(f"pc {start_pc} not in program {self.pkg['package_file']}")
        idx = self.pc_to_idx[start_pc]
        steps = 0
        while 0 <= idx < len(self.instrs):
            steps += 1
            if steps > 512:
                raise RuntimeError(f"ubergraph loop in {self.pkg['package_file']}")
            instr = self.instrs[idx]
            kind = instr["kind"]
            pc = instr["pc"]
            next_idx = idx + 1
            jump_to = None

            if kind == "push_flow":
                self.flow.append(instr["target"])
                self._append_trace(trace, instr, latent, f"push flow target {instr['target']}",
                                   target=instr["target"])
            elif kind == "computed_jump_entry":
                jump_to = self.entry_offset
                self._append_trace(trace, instr, latent, f"computed jump EntryPoint -> {self.entry_offset}",
                                   target=self.entry_offset)
            elif kind == "pop_flow":
                if self.flow:
                    target = self.flow.pop()
                    jump_to = target
                    self._append_trace(trace, instr, latent, f"pop flow -> {target}",
                                       target=target, flow_empty=False)
                else:
                    # Flow stack empty (latent resume frame): PopExecutionFlow
                    # terminates the ubergraph call.
                    self._append_trace(trace, instr, latent, "pop flow on empty stack -> return",
                                       target=None, flow_empty=True)
                    jump_to = None
                    next_idx = len(self.instrs)
                self._event("pop_flow", pc, latent, f"flow_pop -> {jump_to if jump_to is not None else 'end'}")
            elif kind == "pop_if_not":
                cond = bool(self.locals.get(instr["cond_local"], False))
                if not cond:
                    if self.flow:
                        jump_to = self.flow.pop()
                        self._append_trace(trace, instr, latent,
                                           f"pop if not {instr['cond_local']} ({cond}) -> {jump_to}",
                                           cond=cond, taken=True, target=jump_to)
                    else:
                        self._append_trace(trace, instr, latent,
                                           f"pop if not {instr['cond_local']} ({cond}) on empty flow -> return",
                                           cond=cond, taken=True, target=None, flow_empty=True)
                        jump_to = None
                        next_idx = len(self.instrs)
                else:
                    self._append_trace(trace, instr, latent,
                                       f"pop if not {instr['cond_local']} ({cond}) -> fallthrough",
                                       cond=cond, taken=False)
            elif kind == "jump":
                jump_to = instr["target"]
                self._append_trace(trace, instr, latent, f"jump {jump_to}", target=jump_to)
                self._event("jump", pc, latent, f"Jump({jump_to})")
            elif kind == "jump_if_not":
                cond = bool(self.locals.get(instr["cond_local"], False))
                if not cond:
                    jump_to = instr["target"]
                self._append_trace(trace, instr, latent,
                                   f"jump if not {instr['cond_local']} ({cond}) -> {'target ' + str(instr['target']) if jump_to is not None else 'fallthrough'}",
                                   cond=cond, taken=jump_to is not None, target=instr["target"])
                detail = (f"JumpIfNot({instr['target']}, true) -> fallthrough"
                          if cond else f"JumpIfNot({instr['target']}, false) -> {instr['target']}")
                self._event("jump_if_not", pc, latent, detail,
                            target=instr["target"], condition=cond, taken=not cond)
            elif kind == "set_array":
                self.locals[instr["out_local"]] = []
                self._append_trace(trace, instr, latent, f"{instr['out_local']} = []")
                self._event("set_array", pc, latent, "FoundWidgets=[]")
            elif kind == "get_all_widgets":
                # WidgetBlueprintLibrary::GetAllWidgetsOfClass resets the array
                # and collects widgets of the requested class (TopLevelOnly).
                self.locals[instr["out_local"]] = list(self.widgets)
                detail = f"{instr['widget_class']} count={len(self.widgets)}"
                self._append_trace(trace, instr, latent, detail,
                                   widget_class=instr["widget_class"],
                                   widget_count=len(self.widgets),
                                   top_level_only=instr["top_level_only"])
                self._event("get_all_widgets", pc, latent, detail)
            elif kind == "array_is_not_empty":
                length = len(self.locals.get(instr["array_local"], []))
                value = length > 0
                self.locals[instr["out_local"]] = value
                self.array_is_not_empty = value
                self._append_trace(trace, instr, latent, f"{instr['out_local']} = {str(value).lower()}",
                                   value=value)
                self._event("array_is_not_empty", pc, latent, str(value).lower(), value=value)
            elif kind == "array_get":
                array = self.locals.get(instr["array_local"], [])
                index = instr["index"]
                if 0 <= index < len(array):
                    item = array[index]
                    oob = False
                    detail = f"FoundWidgets[{index}] valid"
                else:
                    item = None
                    oob = True
                    self.array_get_out_of_bounds = True
                    detail = (f"FoundWidgets[{index}] out of bounds (0 WB_MainGame_C widgets); "
                              "unguarded Array_Get")
                self.locals[instr["out_local"]] = item
                self._append_trace(trace, instr, latent, detail, index=index, out_of_bounds=oob,
                                   item_valid=item is not None)
                self._event("array_get_oob" if oob else "array_get", pc, latent, detail,
                            out_of_bounds=oob)
            elif kind in ("widget_call", "widget_property_call"):
                item = self.locals.get(instr["item_local"])
                method = instr["method"]
                if kind == "widget_property_call":
                    # Reading the instance object property happens on a valid
                    # item; then the local virtual call is skipped when null.
                    property_name = instr["property"]
                    self.select_glass_property_read = item is not None
                    self.select_glass_property_valid = bool(self.ctx["select_glass_guide_valid"]) if item is not None else False
                    target_valid = item is not None and self.select_glass_property_valid
                    if target_valid:
                        self.widget_action_invoked = True
                        self.widget_action_method = method
                        detail = f"{property_name}.{method}()"
                        self._append_trace(trace, instr, latent, detail, method=method,
                                           property=property_name, invoked=True)
                        self._event("widget_action", pc, latent, detail, method=method)
                    else:
                        if item is None:
                            detail = f"Item is null; {property_name}.{method} not invoked"
                        else:
                            detail = f"{property_name} is null; {method} not invoked"
                        self._append_trace(trace, instr, latent, detail, method=method,
                                           property=property_name, invoked=False)
                        self._event("widget_action_skipped", pc, latent, detail, method=method)
                else:
                    if item is not None:
                        self.widget_action_invoked = True
                        self.widget_action_method = method
                        detail = f"Item.{method}()"
                        self._append_trace(trace, instr, latent, detail, method=method, invoked=True)
                        self._event("widget_action", pc, latent, detail, method=method)
                    else:
                        detail = f"Item is null after out-of-bounds Array_Get; {method} not invoked"
                        self._append_trace(trace, instr, latent, detail, method=method, invoked=False)
                        self._event("widget_action_skipped", pc, latent, detail, method=method)
            elif kind == "delay":
                self.delay_scheduled = {
                    "pc": pc,
                    "seconds": instr["seconds"],
                    "linkage": instr["linkage"],
                    "uid": instr["uid"],
                    "execution_function": instr["execution_function"],
                    "callback_target": instr["callback_target"],
                }
                detail = (f"KismetSystemLibrary:Delay({instr['seconds_literal']}, "
                          f"Linkage=SkipOffsetConst({instr['linkage']}), "
                          f"Uid={instr['uid']}, "
                          f"ExecutionFunction={instr['execution_function']}, "
                          "CallbackTarget=self)")
                self._append_trace(trace, instr, latent, detail, **self.delay_scheduled)
                self._event("delay", pc, latent, detail,
                            seconds=instr["seconds"], linkage=instr["linkage"], uid=instr["uid"])
            elif kind == "get_world_subsystem":
                resolved = bool(self.ctx["world_subsystem_available"])
                self.world_subsystem_resolved = resolved
                self.locals[instr["out_local"]] = (
                    {"kind": "world_subsystem", "class": instr["subsystem_class"]} if resolved else None)
                detail = instr["subsystem_class"]
                self._append_trace(trace, instr, latent, detail, subsystem_class=instr["subsystem_class"],
                                   resolved=resolved)
                self._event("get_world_subsystem", pc, latent, detail, resolved=resolved)
            elif kind == "get_game_instance_subsystem":
                resolved = bool(self.ctx["game_instance_subsystem_available"])
                self.game_instance_subsystem_resolved = resolved
                self.locals[instr["out_local"]] = (
                    {"kind": "game_instance_subsystem", "class": instr["subsystem_class"]} if resolved else None)
                detail = instr["subsystem_class"]
                self._append_trace(trace, instr, latent, detail, subsystem_class=instr["subsystem_class"],
                                   resolved=resolved)
                self._event("get_game_instance_subsystem", pc, latent, detail, resolved=resolved)
            elif kind == "calc_reward":
                owner = self.locals.get(instr["owner_local"])
                if owner is not None:
                    self.reward_computed = True
                    self.reward = int(self.ctx["victory_coin_reward"])
                    self.locals[instr["out_local"]] = self.reward
                    detail = f"reward={self.reward}"
                    self._append_trace(trace, instr, latent, detail, called=True, reward=self.reward)
                    self._event("calc_reward", pc, latent, detail, called=True, reward=self.reward)
                else:
                    # EX_Context on a null object skips the call; the IntProperty
                    # local keeps its zero default.
                    self.locals[instr["out_local"]] = 0
                    detail = "skipped: BCS_MainGameSubsystem is null; reward remains 0"
                    self._append_trace(trace, instr, latent, detail, called=False, reward=0)
                    self._event("calc_reward", pc, latent, detail, called=False, reward=0)
            elif kind == "add_coin":
                owner = self.locals.get(instr["owner_local"])
                amount = int(self.locals.get(instr["arg_local"], 0) or 0)
                if owner is not None:
                    self.add_coin_invoked = True
                    self.coin_balance_delta = amount
                    detail = f"AddCoin({amount})"
                    self._append_trace(trace, instr, latent, detail, called=True, amount=amount)
                    self._event("add_coin", pc, latent, detail, called=True, amount=amount)
                else:
                    detail = "skipped: BCS_PlayerProgressSubsystem is null"
                    self._append_trace(trace, instr, latent, detail, called=False, amount=amount)
                    self._event("add_coin", pc, latent, detail, called=False, amount=amount)
            elif kind == "parent_execute":
                self.parent_execute_called = True
                detail = "CBS_Command:Execute"
                self._append_trace(trace, instr, latent, detail)
                self._event("parent_execute", pc, latent, detail)
            elif kind == "parent_finish_execute":
                self.parent_finish_execute_called = True
                detail = ("CBS_Command:FinishExecute (empty path)"
                          if not self.widget_action_invoked and self.facts["array_is_not_empty_guard"]
                          else "CBS_Command:FinishExecute")
                self._append_trace(trace, instr, latent, detail)
                self._event("parent_finish_execute", pc, latent, detail)
            elif kind == "return":
                detail = ""
                self._append_trace(trace, instr, latent, "return")
                self._event("return", pc, latent, detail)
                next_idx = len(self.instrs)
            elif kind == "end_of_script":
                next_idx = len(self.instrs)
            else:
                raise ValueError(f"unclassified instruction {raw_placeholder(instr)}")

            if jump_to is not None:
                if jump_to not in self.pc_to_idx:
                    raise ValueError(f"jump target {jump_to} missing in {self.pkg['package_file']}")
                idx = self.pc_to_idx[jump_to]
            else:
                idx = next_idx

    def result(self) -> dict:
        facts = self.facts
        sync_pcs = [t["pc"] for t in self.sync_trace
                    if t["pc"] not in self.facts["stub_pcs"]]
        latent_pcs = [t["pc"] for t in self.latent_trace]
        expected = {
            "known_class": True,
            "execute_return": True,
            "completes_synchronously": not facts["has_latent_delay"],
            "parent_execute_called": self.parent_execute_called,
            "parent_finish_execute_called": self.parent_finish_execute_called,
            "array_is_not_empty_guarded": facts["array_is_not_empty_guard"],
            "array_is_not_empty": self.array_is_not_empty,
            "array_get_unguarded": facts["array_get_unguarded"],
            "array_get_out_of_bounds": self.array_get_out_of_bounds,
            "widget_action": facts["widget_action_kind"],
            "widget_action_name": facts["widget_action_method"],
            "widget_action_invoked": self.widget_action_invoked,
            "select_glass_property_read": self.select_glass_property_read,
            "select_glass_property_valid": self.select_glass_property_valid,
            "latent_delay_scheduled": bool(self.delay_scheduled),
            "delay_seconds": float(self.delay_scheduled["seconds"]) if self.delay_scheduled else 0.0,
            "delay_linkage": int(self.delay_scheduled["linkage"]) if self.delay_scheduled else -1,
            "delay_uid": int(self.delay_scheduled["uid"]) if self.delay_scheduled else 0,
            "delay_execution_function": (
                self.delay_scheduled["execution_function"] if self.delay_scheduled else ""),
            "latent_resume_ran": self.latent_resume_ran,
            "latent_resume_pc": self.latent_resume_pc,
            "world_subsystem_resolved": self.world_subsystem_resolved,
            "game_instance_subsystem_resolved": self.game_instance_subsystem_resolved,
            "reward_computed": self.reward_computed,
            "reward": self.reward,
            "add_coin_invoked": self.add_coin_invoked,
            "coin_balance_delta": self.coin_balance_delta,
            "executed_pcs": sync_pcs,
            "latent_pcs": latent_pcs,
            "events": [
                {"kind": e["kind"], "pc": e["pc"], "latent": e["latent"]}
                for e in self.events
            ],
        }
        return {
            "expected": expected,
            "trace": {
                "sync": self.sync_trace,
                "latent": self.latent_trace,
                "events": self.events,
            },
            "host_state": {
                "parent_execute_calls": 1 if self.parent_execute_called else 0,
                "parent_finish_execute_calls": 1 if self.parent_finish_execute_called else 0,
                "widget_action_calls": 1 if self.widget_action_invoked else 0,
                "widget_action_method": self.widget_action_method if self.widget_action_invoked else None,
                "array_get_oob_events": 1 if self.array_get_out_of_bounds else 0,
                "delay_timers_scheduled": 1 if self.delay_scheduled else 0,
                "calc_reward_calls": 1 if self.reward_computed else 0,
                "add_coin_calls": 1 if self.add_coin_invoked else 0,
                "coin_balance_delta": self.coin_balance_delta,
            },
        }


def raw_placeholder(instr: dict) -> str:
    return f"pc {instr['pc']}: {instr['raw']}"


# ---------------------------------------------------------------------------
# Context matrix
# ---------------------------------------------------------------------------
def build_context_matrix() -> list[tuple[str, str, dict]]:
    matrix: list[tuple[str, str, dict]] = []
    add = "BP_ChobiCommand_AddCoinBattleWin_C"
    hide_coin = "BP_ChobiCommand_HideCoinUI_C"
    show_guide = "BP_ChobiCommand_ShowSelectGlassGuide_C"
    hide_guide = "BP_ChobiCommand_HideSelectGlassGuide_C"

    # AddCoinBattleWin: 1 widget x subsystem availability x reward values.
    for world in (True, False):
        for gi in (True, False):
            for reward in (250, 0, 2147483647, -7):
                wid = f"addcoin_w1_world{int(world)}_gi{int(gi)}_reward{reward}"
                matrix.append((wid, add, default_context(
                    main_game_widget_count=1,
                    world_subsystem_available=world,
                    game_instance_subsystem_available=gi,
                    victory_coin_reward=reward,
                )))
    # AddCoinBattleWin: widget count 0 (unguarded Array_Get out of bounds).
    for world in (True, False):
        for gi in (True, False):
            reward = 80
            wid = f"addcoin_w0_world{int(world)}_gi{int(gi)}_reward{reward}"
            matrix.append((wid, add, default_context(
                main_game_widget_count=0,
                world_subsystem_available=world,
                game_instance_subsystem_available=gi,
                victory_coin_reward=reward,
            )))
    # AddCoinBattleWin: count 2 -> element 0 still used.
    matrix.append(("addcoin_w2_world1_gi1_reward100", add, default_context(
        main_game_widget_count=2, victory_coin_reward=100)))

    # HideCoinUI: empty / single / multiple widgets.
    for count in (0, 1, 2):
        matrix.append((f"hidecoinui_w{count}", hide_coin, default_context(
            main_game_widget_count=count)))

    # Show/HideSelectGlassGuide: widget count x SelectGlassGuide property.
    for cls, tag in ((show_guide, "showglass"), (hide_guide, "hideglass")):
        matrix.append((f"{tag}_w0", cls, default_context(
            main_game_widget_count=0, select_glass_guide_valid=True)))
        for valid in (True, False):
            matrix.append((f"{tag}_w1_glass{int(valid)}", cls, default_context(
                main_game_widget_count=1, select_glass_guide_valid=valid)))
        matrix.append((f"{tag}_w2_glass1", cls, default_context(
            main_game_widget_count=2, select_glass_guide_valid=True)))
    return matrix


def build_unused_matrix() -> list[tuple[str, str, dict]]:
    matrix = []
    for cls, tag in (("BP_ChobiCommand_ShowLetterBox_C", "showletterbox"),
                     ("BP_ChobiCommand_HideLetterBox_C", "hideletterbox")):
        for count in (0, 1, 2):
            matrix.append((f"{tag}_w{count}", cls, default_context(
                main_game_widget_count=count)))
    return matrix


# ---------------------------------------------------------------------------
# Cross-checks
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_dossier(parsed: dict, dossier: dict) -> list[dict]:
    """Compare parsed raw bytecode with the p09 dossier step tables."""
    rows = []
    resolved = dossier["bp_resolution"]["resolved"]
    for class_name, entry in resolved.items():
        pkg_short = entry["package_short"]
        pkg = parsed[pkg_short]
        facts = static_program_facts(pkg)
        dossier_steps = entry["steps"]
        dossier_pcs = [s["pc"] for s in dossier_steps]
        raw_body_pcs = facts["body_pcs"]
        missing_in_raw = [pc for pc in dossier_pcs if pc not in raw_body_pcs]
        extra_in_raw = [pc for pc in raw_body_pcs if pc not in dossier_pcs]
        missing_in_dossier = list(missing_in_raw)
        dossier_ops = [s["op"] for s in dossier_steps]
        dossier_text = entry["summary"] + " " + " ".join(dossier_ops)
        dossier_guard = (
            any(op.startswith("Array_IsNotEmpty") for op in dossier_ops)
            and any(op.startswith("JumpIfNot") or op.startswith("PopExecutionFlowIfNot")
                    for op in dossier_ops))
        dossier_finish = any("CBS_Command:FinishExecute" in op for op in dossier_ops)
        dossier_parent_execute = any("CBS_Command:Execute" in op for op in dossier_ops)
        dossier_delay = "KismetSystemLibrary:Delay" in dossier_text
        rows.append({
            "class": class_name,
            "package_short": pkg_short,
            "entry_offset_dossier": entry["entry_offset"],
            "entry_offset_raw_execute": pkg["entry_offset"],
            "entry_offset_match": entry["entry_offset"] == pkg["entry_offset"],
            "entry_function_raw": pkg["entry_function"],
            "ubergraph_name": pkg["ubergraph_name"],
            "ubergraph_expression_count": facts["ubergraph_expression_count"],
            "dossier_step_count": len(dossier_pcs),
            "raw_body_instruction_count": len(raw_body_pcs),
            "dossier_pcs": dossier_pcs,
            "raw_body_pcs": raw_body_pcs,
            "dossier_pcs_absent_from_raw": missing_in_raw,
            "raw_body_pcs_omitted_from_dossier": extra_in_raw,
            "raw_stub_pcs": facts["stub_pcs"],
            "raw_body_instruction_count_matches_expression_count": (
                facts["ubergraph_expression_count"] - len(facts["stub_pcs"]) - 1 == len(raw_body_pcs)
            ),
            "all_dossier_pcs_present_in_raw": not missing_in_raw,
            "fact_agreement": {
                "array_is_not_empty_guard": (
                    facts["array_is_not_empty_guard"] == dossier_guard),
                "array_get_unguarded": (
                    facts["array_get_unguarded"] == (not dossier_guard and facts["array_get_pc"] is not None)),
                "finish_call": (
                    (facts["finish_execute_pcs"] != []) == dossier_finish),
                "parent_execute_present": (
                    facts["parent_execute"] == dossier_parent_execute),
                "latent_delay": (
                    facts["has_latent_delay"] == dossier_delay),
                "widget_class": (
                    facts["widget_class"] in dossier_text),
            },
            "missing_in_dossier_note": (
                "raw bytecode instructions omitted from the p09 CFG step table "
                "(unconditional jumps that the CFG step extraction merged into the "
                "next reachable target)"
                if extra_in_raw else ""
            ),
            "dossier_steps": [
                {"pc": s["pc"], "latent_resume": bool(s.get("latent_resume", False)), "op": s["op"]}
                for s in dossier_steps
            ],
        })
    return rows


def is_subsequence(needle: list, haystack: list) -> bool:
    it = iter(haystack)
    return all(any(item == candidate for candidate in it) for item in needle)


def check_vectors_file(vectors: dict, facts_by_class: dict, decoded_checks: dict) -> dict:
    """Cross-check the p09 BP behavioral vectors against the raw bytecode facts."""
    behavioral = {
        v["id"]: v for v in vectors["behavioral_vectors"]
        if str(v.get("id", "")).startswith("bp.")
    }
    required_ids = [
        "bp.addcoinbattlewin_program", "bp.hidecoinui_program",
        "bp.selectglassguide_show_hide", "bp.unused_letterbox_programs",
    ]
    present = all(pid in behavioral for pid in required_ids)
    if not present:
        return {
            "bp_behavioral_vector_ids": sorted(behavioral.keys()),
            "count": len(behavioral),
            "match": False,
            "missing_required_ids": [pid for pid in required_ids if pid not in behavioral],
        }

    add_exp = behavioral["bp.addcoinbattlewin_program"]["expected"]
    hide_exp = behavioral["bp.hidecoinui_program"]["expected"]
    glass_exp = behavioral["bp.selectglassguide_show_hide"]["expected"]
    letter_exp = behavioral["bp.unused_letterbox_programs"]["expected"]

    add_f = facts_by_class["BP_ChobiCommand_AddCoinBattleWin_C"]
    hide_f = facts_by_class["BP_ChobiCommand_HideCoinUI_C"]
    show_f = facts_by_class["BP_ChobiCommand_ShowSelectGlassGuide_C"]
    hide_glass_f = facts_by_class["BP_ChobiCommand_HideSelectGlassGuide_C"]
    show_box_f = facts_by_class["BP_ChobiCommand_ShowLetterBox_C"]
    hide_box_f = facts_by_class["BP_ChobiCommand_HideLetterBox_C"]

    add_checks = {
        "entry_offset": add_exp["entry_offset"] == add_f["entry_offset"],
        "ubergraph_expr_count": add_exp["ubergraph_expr_count"] == add_f["ubergraph_expression_count"],
        "delay_seconds": add_exp["delay_seconds"] == add_f["delay"]["seconds"],
        "delay_linkage": add_exp["delay_linkage"] == add_f["delay"]["linkage"],
        "widget_class": add_exp["widget_class"] == add_f["widget_class"],
        "array_is_not_empty_guard": add_exp["array_is_not_empty_guard"] == add_f["array_is_not_empty_guard"],
        "call_sequence_ordered_subsequence_of_raw": is_subsequence(
            add_exp["call_sequence"], add_f["call_sequence"]),
    }
    hide_checks = {
        "entry_offset": hide_exp["entry_offset"] == hide_f["entry_offset"],
        "ubergraph_expr_count": hide_exp["ubergraph_expr_count"] == hide_f["ubergraph_expression_count"],
        "widget_class": hide_exp["widget_class"] == hide_f["widget_class"],
        "array_is_not_empty_guard": hide_exp["array_is_not_empty_guard"] == hide_f["array_is_not_empty_guard"],
        "call_sequence_ordered_subsequence_of_raw": is_subsequence(
            hide_exp["call_sequence"], hide_f["call_sequence"]),
    }
    glass_checks = {}
    expanded_glass_sequences = {}
    for class_name, action, facts_entry in (
        ("BP_ChobiCommand_ShowSelectGlassGuide_C", "StartIn", show_f),
        ("BP_ChobiCommand_HideSelectGlassGuide_C", "StartOut", hide_glass_f),
    ):
        expanded = [action if item == "{StartIn|StartOut}" else item
                    for item in glass_exp["call_sequence"]]
        expanded_glass_sequences[class_name] = expanded
        glass_checks[class_name] = {
            "entry_offset": glass_exp["entry_offsets"][class_name] == facts_entry["entry_offset"],
            "widget_class": glass_exp["widget_class"] == facts_entry["widget_class"],
            "property": glass_exp["property"] == facts_entry["select_glass_property"],
            "array_is_not_empty_guard": facts_entry["array_is_not_empty_guard"],
            "call_sequence_ordered_subsequence_of_raw": is_subsequence(
                expanded, facts_entry["call_sequence"]),
        }
    letter_checks = {
        "entry_offsets_262": (
            letter_exp["entry_offsets"] == 262
            and show_box_f["entry_offset"] == 262
            and hide_box_f["entry_offset"] == 262),
        "widget_class": (
            letter_exp["widget_class"] == "WB_SharedDialogue_C"
            and show_box_f["widget_class"] == "WB_SharedDialogue_C"
            and hide_box_f["widget_class"] == "WB_SharedDialogue_C"),
        "calls_in_raw_sequences": (
            "ShowLetterBox" in show_box_f["call_sequence"]
            and "HideLetterBox" in hide_box_f["call_sequence"]
            and letter_exp["calls"] == ["ShowLetterBox", "HideLetterBox"]),
        "observed_export_count_zero": (
            letter_exp["observed_export_count"] == 0
            and "BP_ChobiCommand_ShowLetterBox_C" not in decoded_checks["counts_by_class"]
            and "BP_ChobiCommand_HideLetterBox_C" not in decoded_checks["counts_by_class"]),
        "program_recovered": bool(letter_exp["program_recovered"]),
    }
    call_sequence_by_class = {
        "BP_ChobiCommand_AddCoinBattleWin_C": list(add_exp["call_sequence"]),
        "BP_ChobiCommand_HideCoinUI_C": list(hide_exp["call_sequence"]),
        **expanded_glass_sequences,
    }
    all_checks = {
        "addcoin": add_checks,
        "hidecoinui": hide_checks,
        "selectglass": glass_checks,
        "letterbox": letter_checks,
    }
    def flatten_ok(node) -> bool:
        if isinstance(node, dict):
            return all(flatten_ok(v) for v in node.values())
        return bool(node)
    return {
        "bp_behavioral_vector_ids": sorted(behavioral.keys()),
        "count": len(behavioral),
        "call_sequence_by_class": call_sequence_by_class,
        "checks": all_checks,
        "raw_call_sequence_by_class": {
            "BP_ChobiCommand_AddCoinBattleWin_C": add_f["call_sequence"],
            "BP_ChobiCommand_HideCoinUI_C": hide_f["call_sequence"],
            "BP_ChobiCommand_ShowSelectGlassGuide_C": show_f["call_sequence"],
            "BP_ChobiCommand_HideSelectGlassGuide_C": hide_glass_f["call_sequence"],
            "BP_ChobiCommand_ShowLetterBox_C": show_box_f["call_sequence"],
            "BP_ChobiCommand_HideLetterBox_C": hide_box_f["call_sequence"],
        },
        "match": flatten_ok(all_checks),
    }


def check_decoded_exports(decoded: dict, dossier: dict) -> dict:
    by_class: dict[str, list[dict]] = {}
    occurrences = []
    for script in decoded["assets"]:
        for export in script["exports"]:
            cls = export.get("class_name", "")
            if cls.startswith("BP_"):
                props = export.get("properties", [])
                occurrences.append({
                    "script": script["event_script_relative_path"],
                    "asset_path": script["asset_path"],
                    "export_index": export["export_index"],
                    "name": export["name"],
                    "class": cls,
                    "outer_export_index": export.get("outer_export_index"),
                    "top_level_order": export.get("top_level_order"),
                    "property_count": len(props),
                })
                by_class.setdefault(cls, []).append(export["export_index"])
    summary = {cls: len(idx) for cls, idx in sorted(by_class.items())}
    used = dossier["bp_resolution"]["used_classes"]
    return {
        "total_exports": len(occurrences),
        "counts_by_class": summary,
        "dossier_used_classes": used,
        "counts_match_dossier": summary == {k: v for k, v in sorted(used.items())},
        "all_exports_propertyless": all(o["property_count"] == 0 for o in occurrences),
        "distinct_scripts": len({o["asset_path"] for o in occurrences}),
        "occurrences": occurrences,
    }


def check_interpreter_against_dossier(parsed: dict, dossier: dict, traces_by_class: dict) -> dict:
    """Every dossier step must be exercised by at least one context vector."""
    resolved = dossier["bp_resolution"]["resolved"]
    result = {}
    for class_name in USED_CLASSES + UNUSED_CLASSES:
        entry = resolved[class_name]
        dossier_pcs = [s["pc"] for s in entry["steps"]]
        latent_flags = {s["pc"]: bool(s.get("latent_resume", False)) for s in entry["steps"]}
        vectors = traces_by_class.get(class_name, [])
        seen_sync = set()
        seen_latent = set()
        for v in vectors:
            seen_sync.update(t["pc"] for t in v["trace"]["sync"])
            seen_latent.update(t["pc"] for t in v["trace"]["latent"])
        seen = seen_sync | seen_latent
        missing = [pc for pc in dossier_pcs if pc not in seen]
        latent_agreement = []
        for pc in dossier_pcs:
            expected_latent = latent_flags[pc]
            observed_sync = pc in seen_sync
            observed_latent = pc in seen_latent
            if expected_latent:
                ok = observed_latent and not observed_sync
            else:
                ok = observed_sync and not observed_latent
            latent_agreement.append({"pc": pc, "dossier_latent": expected_latent, "ok": ok})
        # pc 15 (latent FinishExecute) appears in AddCoin latent only; pc 10/236/251/271/249
        # are sync paths executed under different contexts, so check per-pc as above.
        # Note: AddCoin pc 15 latent and Show/Hide pcs are distinct packages.
        facts = static_program_facts(parsed[entry["package_short"]])
        result[class_name] = {
            "dossier_step_count": len(dossier_pcs),
            "vectors": len(vectors),
            "dossier_pcs_all_executed": not missing,
            "missing_dossier_pcs": missing,
            "latent_flag_agreement": all(a["ok"] for a in latent_agreement),
            "latent_flag_details": latent_agreement,
            "raw_body_pcs_omitted_from_dossier": [
                pc for pc in facts["body_pcs"] if pc not in dossier_pcs],
        }
    return result


def trace_call_sequence(trace_block: dict) -> list[str]:
    """Named calls in execution order (sync path then latent continuation)."""
    sequence = []
    for phase in ("sync", "latent"):
        for entry in trace_block.get(phase, []):
            kind = entry.get("raw_kind")
            if kind == "parent_execute":
                sequence.append("Execute")
            elif kind == "get_all_widgets":
                sequence.append("GetAllWidgetsOfClass")
            elif kind == "array_is_not_empty":
                sequence.append("Array_IsNotEmpty")
            elif kind == "array_get":
                sequence.append("Array_Get")
            elif kind in ("widget_call", "widget_property_call"):
                sequence.append(entry.get("method", ""))
            elif kind == "delay":
                sequence.append("Delay")
            elif kind == "calc_reward":
                sequence.append("CalcVictoryCoinReward")
            elif kind == "add_coin":
                sequence.append("AddCoin")
            elif kind == "parent_finish_execute":
                sequence.append("FinishExecute")
    return sequence


EXPECTED_DOSSIER_STEP_COUNTS = {
    "BP_ChobiCommand_AddCoinBattleWin_C": 15,
    "BP_ChobiCommand_HideCoinUI_C": 14,
    "BP_ChobiCommand_HideSelectGlassGuide_C": 13,
    "BP_ChobiCommand_ShowSelectGlassGuide_C": 13,
    "BP_ChobiCommand_ShowLetterBox_C": 13,
    "BP_ChobiCommand_HideLetterBox_C": 14,
}


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
def generate() -> dict:
    inputs = json.loads((ROOT / INPUTS_REL).read_text(encoding="utf-8"))
    dossier = json.loads((ROOT / DOSSIER_REL).read_text(encoding="utf-8"))
    decoded = json.loads((ROOT / DECODED_REL).read_text(encoding="utf-8"))
    vectors_file = json.loads((ROOT / VECTORS_REL).read_text(encoding="utf-8"))

    parsed = parse_bp_program_text(inputs["bp_program_text"])
    if len(parsed) != 6:
        raise SystemExit(f"expected 6 BP packages, parsed {len(parsed)}")

    # Verify raw input checks against the derived dossier bp_packages metadata.
    raw_package_checks = []
    for pkg_short, pkg in parsed.items():
        meta = inputs["bp_packages"][pkg_short]
        facts = static_program_facts(pkg)
        exec_fn = next(
            (f for f in meta.get("functions", []) if f.get("name") == "Execute"), {})
        ubergraph_fn = next(
            (f for f in meta.get("functions", []) if f.get("name", "").startswith("ExecuteUbergraph_")),
            {})
        raw_package_checks.append({
            "package_short": pkg_short,
            "class_name": meta["class_name"],
            "used_in_scripts": meta["used_in_scripts"],
            "observed_export_count": meta["observed_export_count"],
            "entry_offset_inputs": exec_fn.get("execute_ubergraph_entry_offset"),
            "entry_offset_raw_execute": pkg["entry_offset"],
            "entry_offset_match": exec_fn.get("execute_ubergraph_entry_offset") == pkg["entry_offset"],
            "execute_bytecode_count_inputs": exec_fn.get("bytecode_count"),
            "execute_bytecode_count_raw": pkg["execute_expression_count"],
            "execute_bytecode_count_match": (
                exec_fn.get("bytecode_count") == pkg["execute_expression_count"]),
            "ubergraph_bytecode_count_inputs": ubergraph_fn.get("bytecode_count"),
            "ubergraph_expression_count_raw": facts["ubergraph_expression_count"],
            "expression_count_match": (
                ubergraph_fn.get("bytecode_count") == facts["ubergraph_expression_count"]),
            "bytecode_expression_count_inputs": meta.get("bytecode_expression_count"),
            "sum_of_function_bytecode_counts": sum(
                f.get("bytecode_count", 0) for f in meta.get("functions", [])),
            "sum_matches_inputs_total": (
                meta.get("bytecode_expression_count")
                == sum(f.get("bytecode_count", 0) for f in meta.get("functions", []))),
            "unclassified_instructions": facts["unclassified_pcs"],
            "wrapped_instruction_elsewhere": facts["unclassified_pcs"] == [],
        })

    facts_by_class = {}
    for class_name in USED_CLASSES + UNUSED_CLASSES:
        entry = dossier["bp_resolution"]["resolved"][class_name]
        facts_by_class[class_name] = static_program_facts(parsed[entry["package_short"]])

    vectors = []
    traces_by_class: dict[str, list] = {c: [] for c in USED_CLASSES}
    for vector_id, class_name, context in build_context_matrix():
        pkg_short = dossier["bp_resolution"]["resolved"][class_name]["package_short"]
        interp = BpInterpreter(parsed[pkg_short], context).run()
        vector = {
            "id": vector_id,
            "class": class_name,
            "context": context,
            "expected": interp["expected"],
            "host_state": interp["host_state"],
            "trace": interp["trace"],
        }
        vectors.append(vector)
        traces_by_class[class_name].append(vector)

    unused_vectors = []
    traces_by_class_unused: dict[str, list] = {c: [] for c in UNUSED_CLASSES}
    for vector_id, class_name, context in build_unused_matrix():
        pkg_short = dossier["bp_resolution"]["resolved"][class_name]["package_short"]
        interp = BpInterpreter(parsed[pkg_short], context).run()
        vector = {
            "id": vector_id,
            "class": class_name,
            "context": context,
            "expected": interp["expected"],
            "host_state": interp["host_state"],
            "trace": interp["trace"],
        }
        unused_vectors.append(vector)
        traces_by_class_unused[class_name].append(vector)

    # Representative execution-order call sequences from the raw interpreter.
    for class_name in USED_CLASSES + UNUSED_CLASSES:
        candidates = [v for v in vectors + unused_vectors if v["class"] == class_name]
        chosen = None
        for candidate in candidates:
            if candidate["context"]["main_game_widget_count"] >= 1 and (
                class_name not in (
                    "BP_ChobiCommand_ShowSelectGlassGuide_C",
                    "BP_ChobiCommand_HideSelectGlassGuide_C")
                or candidate["context"]["select_glass_guide_valid"]
            ):
                chosen = candidate
                break
        if chosen is None:
            chosen = candidates[0]
        facts_by_class[class_name]["call_sequence"] = trace_call_sequence(chosen["trace"])
        facts_by_class[class_name]["call_sequence_source_vector"] = chosen["id"]

    programs = {}
    for class_name in USED_CLASSES + UNUSED_CLASSES:
        entry = dossier["bp_resolution"]["resolved"][class_name]
        pkg_short = entry["package_short"]
        pkg = parsed[pkg_short]
        programs[class_name] = {
            "class_name": class_name,
            "package_short": pkg_short,
            "package_file": pkg["package_file"],
            "used_in_scripts": class_name in USED_CLASSES,
            "entry_offset": pkg["entry_offset"],
            "entry_function": "Execute",
            "ubergraph_name": pkg["ubergraph_name"],
            "ubergraph_called": pkg["entry_function"],
            "facts": facts_by_class[class_name],
            "instructions": pkg["instructions"],
        }

    dossier_rows = check_dossier(parsed, dossier)
    all_traces = {**traces_by_class, **traces_by_class_unused}
    interpreter_checks = check_interpreter_against_dossier(parsed, dossier, all_traces)
    decoded_checks = check_decoded_exports(decoded, dossier)
    vector_file_checks = check_vectors_file(vectors_file, facts_by_class, decoded_checks)

    # Determinism self-check: re-run the matrix and compare serialized traces.
    rerun = []
    for _, class_name, context in build_context_matrix():
        pkg_short = dossier["bp_resolution"]["resolved"][class_name]["package_short"]
        rerun.append(BpInterpreter(parsed[pkg_short], context).run())
    deterministic = all(
        json.dumps(rerun[i]["expected"], sort_keys=True) ==
        json.dumps(vectors[i]["expected"], sort_keys=True)
        for i in range(len(vectors)))

    # Summary of expected outcomes for quick report reading.
    addcoin_vectors = [v for v in vectors if v["class"] == "BP_ChobiCommand_AddCoinBattleWin_C"]
    event_kinds_by_class = {}
    for class_name in USED_CLASSES + UNUSED_CLASSES:
        kinds = sorted({
            e["kind"]
            for v in traces_by_class.get(class_name, []) + traces_by_class_unused.get(class_name, [])
            for e in v["expected"]["events"]
        })
        event_kinds_by_class[class_name] = kinds

    checks = {
        "all_6_packages_parsed": len(parsed) == 6,
        "raw_packages_wrapped": all(c["wrapped_instruction_elsewhere"] for c in raw_package_checks),
        "raw_entry_offsets_match_inputs": all(c["entry_offset_match"] for c in raw_package_checks),
        "raw_execute_bytecode_counts_match_inputs": all(c["execute_bytecode_count_match"] for c in raw_package_checks),
        "raw_expression_counts_match_inputs": all(c["expression_count_match"] for c in raw_package_checks),
        "raw_function_bytecode_sums_match": all(c["sum_matches_inputs_total"] for c in raw_package_checks),
        "dossier_classes_cover_6_packages": (
            sorted(r["class"] for r in dossier_rows) == sorted(USED_CLASSES + UNUSED_CLASSES)),
        "dossier_entry_offsets_match_raw": all(r["entry_offset_match"] for r in dossier_rows),
        "dossier_step_counts_expected": all(
            r["dossier_step_count"] == EXPECTED_DOSSIER_STEP_COUNTS[r["class"]]
            for r in dossier_rows),
        "dossier_pcs_all_present_in_raw": all(r["all_dossier_pcs_present_in_raw"] for r in dossier_rows),
        "dossier_fact_agreement_all": all(
            all(r["fact_agreement"].values()) for r in dossier_rows),
        "dossier_latent_flags_match_vectors": all(
            v["latent_flag_agreement"] for v in interpreter_checks.values()),
        "dossier_pcs_all_executed": all(
            v["dossier_pcs_all_executed"] for v in interpreter_checks.values()),
        "decoded_bp_export_counts_match_dossier": decoded_checks["counts_match_dossier"],
        "decoded_bp_exports_propertyless": decoded_checks["all_exports_propertyless"],
        "decoded_bp_exports_total_17": decoded_checks["total_exports"] == 17,
        "vectors_file_bp_behavioral_confirmed": vector_file_checks["match"],
        "deterministic_rerun": deterministic,
        "used_vectors_32": len(vectors) == 32,
        "unused_vectors_6": len(unused_vectors) == 6,
    }
    if not all(checks.values()):
        failed = [k for k, v in checks.items() if not v]
        raise SystemExit(f"self-check failed: {failed}")

    out = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "description": (
            "p17 helper agent-24 BP Kismet step-level verification: parsed raw ubergraph "
            "bytecode for the 4 script-used BP command classes and 2 unused letterbox "
            "packages, independent bytecode interpreter context-matrix vectors with golden "
            "expected results for dg::story::recovered::execute_bp_program, and dossier/"
            "decoded-export cross-checks."
        ),
        "source_hashes": {
            INPUTS_REL: sha256_file(ROOT / INPUTS_REL),
            DOSSIER_REL: sha256_file(ROOT / DOSSIER_REL),
            DECODED_REL: sha256_file(ROOT / DECODED_REL),
            VECTORS_REL: sha256_file(ROOT / VECTORS_REL),
        },
        "base_dispatch": BASE_DISPATCH,
        "used_classes": USED_CLASSES,
        "unused_classes": UNUSED_CLASSES,
        "raw_package_checks": raw_package_checks,
        "programs": programs,
        "dossier_step_checks": dossier_rows,
        "interpreter_checks": interpreter_checks,
        "decoded_export_checks": decoded_checks,
        "p09_vector_file_checks": vector_file_checks,
        "event_kinds_by_class": event_kinds_by_class,
        "vectors": vectors,
        "unused_letterbox_vectors": unused_vectors,
        "context_matrix": {
            "axes": {
                "main_game_widget_count": [0, 1, 2],
                "select_glass_guide_valid": [True, False],
                "world_subsystem_available": [True, False],
                "game_instance_subsystem_available": [True, False],
                "victory_coin_reward": [0, 250, 2147483647, -7, 80, 100],
            },
            "used_vector_count": len(vectors),
            "unused_vector_count": len(unused_vectors),
            "addcoin_vector_count": len(addcoin_vectors),
        },
        "checks": checks,
    }
    return out


def dump_json(obj: dict) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify committed JSON bytes")
    parser.add_argument("--verify", action="store_true", help="run checks without writing")
    args = parser.parse_args(argv)

    out = generate()
    text = dump_json(out)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    out_path = ROOT / OUT_REL

    if args.check or args.verify:
        if not out_path.exists():
            print(f"FAIL missing {OUT_REL}")
            return 1
        committed = out_path.read_bytes()
        if committed != text.encode("utf-8"):
            print(f"FAIL {OUT_REL} differs from regenerated bytes "
                  f"(committed {len(committed)}B sha256={hashlib.sha256(committed).hexdigest()[:16]}.., "
                  f"regenerated {len(text.encode('utf-8'))}B sha256={digest[:16]}..)")
            return 1
        print(f"OK   {OUT_REL} bytes={len(text.encode('utf-8'))} sha256={digest}")
        print(f"OK   used_vectors={len(out['vectors'])} unused_vectors={len(out['unused_letterbox_vectors'])} "
              f"programs={len(out['programs'])} checks={sum(1 for v in out['checks'].values() if v)}/{len(out['checks'])}")
        return 0

    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"WROTE {OUT_REL} bytes={len(text.encode('utf-8'))} sha256={digest}")
    print(f"OK   used_vectors={len(out['vectors'])} unused_vectors={len(out['unused_letterbox_vectors'])} "
          f"programs={len(out['programs'])} checks={sum(1 for v in out['checks'].values() if v)}/{len(out['checks'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
