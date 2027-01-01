#!/usr/bin/env python3
"""fix12 agent-15 round 2: independent original-Kismet audit of T26/F2 award paths.

Reads a pinned fresh `state_probe` dump of the original cooked assets
`GA_MainGameState_BustBartender.uasset` and `BP_ChobiCommand_AddCoinBattleWin.uasset`,
rebuilds the Kismet CFG from the raw statement strings (sequential flow,
Jump/JumpIfNot CodeOffset, execution-flow stack Push/Pop/PopIfNot, latent Delay
SkipOffset resumes and same-asset local virtual calls), inventories the
CalcVictoryCoinReward / AddCoin / MarkFamWon / RunScriptAsync / SwitchValue /
BindDelegate sites, checks the decoded event-script award inventory, audits the
recovered port BpProgram (make_add_coin_battle_win / execute_add_coin), and
(optionally) checks the original shipping exe bytes for MarkFamWon and strings.

Stdlib only, deterministic output (no timestamps, repo-relative labels).

Usage (from repo root):
  python -X utf8 tools/parity/fix12_agent15_t26_award_paths.py \
      --probe reports/evidence/fix12/agent15/state_probe_t26_award_paths.json \
      --out reports/evidence/fix12/agent15/t26_award_paths.json \
      --markdown reports/evidence/fix12/agent15/t26_award_paths.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "dgps4.fix12.agent15.t26_award_paths/1"
TOOL_REL = "tools/parity/fix12_agent15_t26_award_paths.py"
REPO = Path(__file__).resolve().parents[2]

BUST_SUFFIX = "GA_MainGameState_BustBartender.uasset"
ADDCOIN_SUFFIX = "BP_ChobiCommand_AddCoinBattleWin.uasset"
AWARD_CLASS = "BP_ChobiCommand_AddCoinBattleWin_C"
HIDE_CLASS = "BP_ChobiCommand_HideCoinUI_C"

DEFAULT_PROBE = "reports/evidence/fix12/agent15/state_probe_t26_award_paths.json"
DEFAULT_SCAN_REFS = "reports/evidence/fix12/agent15/scan_refs_t26_award_paths.json"
DEFAULT_DECODED = "analysis/gameplay/event_scripts_decoded.json"
DEFAULT_HANDLERS = "src/story/src/recovered_core_handlers.cpp"
DEFAULT_VM = "src/story/src/vm.cpp"
DEFAULT_HEADER = "src/story/include/dg/story/recovered_core_handlers.hpp"
DEFAULT_STORY_SRC = "src/story/src"
DEFAULT_SESSION_SOURCE = "src/gameplay/main_game_session.cpp"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_MARKFAMWON_VA = 0x144E0D530
EXE_MARKFAMWON_PREFIX = (
    "48895c2410574883ec20488b99d8030000488bf94885db0f858500000033c9e8ccdcefff"
)
EXE_MARKFAMWON_PATTERNS = ["80bbb801000000", "32c0", "c683b801000001", "b001"]
EXE_STRING_COUNTS = {
    "Start Select Reward Item": {"ascii": 0, "utf16": 0},
    "PopCoin": {"ascii": 0, "utf16": 0},
    "Pop Coin UI": {"ascii": 0, "utf16": 0},
    "Out Coin UI": {"ascii": 0, "utf16": 0},
    "CalcVictoryCoinReward": {"ascii": 1, "utf16": 0},
    "bIsRecoverCoinFlip": {"ascii": 1, "utf16": 0},
    "bIsSpecial": {"ascii": 1, "utf16": 0},
    "MarkFamWon": {"ascii": 1, "utf16": 0},
    "Wait Item Select": {"ascii": 0, "utf16": 0},
}
SCAN_TOKEN_FILES = {
    "Start Select Reward Item": [
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
    ],
    "PopCoin": [
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
    ],
    "Pop Coin UI": [
        "Bacchus/Art/UI/MainGame/WB_MainGame.uasset",
        "Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_PlayDrinkToBoard.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectTrickCard.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.uasset",
    ],
    "Out Coin UI": [
        "Bacchus/Art/UI/MainGame/WB_MainGame.uasset",
        "Bacchus/EventScript/Command/BP_ChobiCommand_HideCoinUI.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_PlayDrinkToBoard.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectTrickCard.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.uasset",
    ],
    "PopCoinUI": [
        "Bacchus/Art/UI/MainGame/DrawCard/WB_MainGame_DrawCard.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_DrawCard.uasset",
    ],
    "bIsRecoverCoinFlip": [
        "Bacchus/Gameplay/MainGame/SkillItem/Skill/Ability/GA_SkillEffect_RecoverByCoinFlip.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
    ],
    "Wait Item Select": [
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
    ],
    "Bacchus.Event.SkillItem.Selected": [
        "Bacchus/Gameplay/MainGame/SkillCard/BP_SkillCard.uasset",
        "Bacchus/Gameplay/MainGame/SkillItem/BP_SkillItem.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_ChoiseSkillItem.uasset",
    ],
    "Bacchus.Event.SkillItem.Hovered": [
        "Bacchus/Gameplay/MainGame/SkillCard/BP_SkillCard.uasset",
        "Bacchus/Gameplay/MainGame/SkillItem/BP_SkillItem.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
        "Bacchus/Gameplay/MainGame/State/GA_MainGameState_ChoiseSkillItem.uasset",
    ],
}
KEY_PCS_BUST = [1536, 1367, 1596, 1646, 4349, 4546, 4926, 4963, 5828, 7302, 7332, 7422]
AWARD_PC_BUST = [1596, 1646]
AWARD_PC_ADDCOIN = [56, 136]
ADDCOIN_STEP_KEYWORDS = {
    182: ["Execute"],
    192: ["SetArray", "FoundWidgets"],
    203: ["GetAllWidgetsOfClass", "WB_MainGame_C"],
    255: ["Array_Get", "unguarded"],
    310: ["Pop Coin UI"],
    346: ["Delay", "0.5", "26", "1224517412", "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"],
    400: ["PopExecutionFlow", "401"],
    401: ["Return"],
    26: ["GetWorldSubsystem", "BCS_MainGameSubsystem"],
    56: ["CalcVictoryCoinReward"],
    106: ["GetGameInstanceSubsystem", "BCS_PlayerProgressSubsystem"],
    136: ["AddCoin"],
    177: ["Jump(15)", "FinishExecute"],
    15: ["FinishExecute"],
    25: ["PopExecutionFlow", "401"],
}
PARSED_FIELDS = [
    "class_name",
    "package_short",
    "entry_offset",
    "ubergraph_expr_count",
    "parent_execute_call",
    "finish_call",
    "array_is_not_empty_guard",
    "unguarded_array_get",
    "widget_class",
    "widget_action",
    "has_latent_delay",
    "delay_seconds",
    "delay_linkage",
    "delay_uid",
    "delay_execution_function",
    "world_subsystem",
    "game_instance_subsystem",
    "reward_method",
    "add_coin_method",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def evidence_digest(evidence: Dict[str, Any]) -> str:
    body = {k: v for k, v in evidence.items() if k != "evidence_digest"}
    return sha256_bytes(canonical_json_bytes(body))


def strip_cpp_comments(text: str) -> str:
    """Replace // and /* */ comments with spaces while preserving newlines."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif c == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i < n:
                out.append("  ")
                i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def find_matching_brace(text: str, open_idx: int) -> int:
    """Return index of the brace matching text[open_idx] == '{', skipping strings/chars."""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            quote = c
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    break
                i += 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced brace")


def extract_cpp_function_body(text: str, signature_pattern: str) -> str:
    m = re.search(signature_pattern, text)
    if not m:
        raise ValueError(f"function not found: {signature_pattern}")
    open_idx = text.find("{", m.end())
    if open_idx < 0:
        raise ValueError(f"no body for: {signature_pattern}")
    close_idx = find_matching_brace(text, open_idx)
    return text[open_idx + 1 : close_idx]


def unescape_cpp_string(raw: str) -> str:
    out: List[str] = []
    i = 0
    while i < len(raw):
        c = raw[i]
        if c == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "'": "'", "\\": "\\", "0": "\0"}
            out.append(mapping.get(nxt, nxt))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def join_string_literals(expr: str) -> str:
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', expr)
    return unescape_cpp_string("".join(parts))


def find_asset(probe: Dict[str, Any], suffix: str) -> Dict[str, Any]:
    for asset in probe.get("assets", []):
        if str(asset.get("file", "")).endswith(suffix):
            return asset
    raise ValueError(f"asset missing from probe: {suffix}")


def probe_metadata(probe: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": probe.get("schema"),
        "tool": probe.get("tool"),
        "cue4parse_version": probe.get("cue4parse_version"),
        "engine": probe.get("engine"),
        "mappings": probe.get("mappings"),
        "requested_count": probe.get("requested_count"),
        "loaded_count": probe.get("loaded_count"),
        "failed_count": probe.get("failed_count"),
    }


STMT_RE = re.compile(r"^(EX_\w+)<([^>]+)>@(\d+)(?:\s+(.*))?$", re.S)


def parse_ubergraph(asset: Dict[str, Any]) -> Dict[str, Any]:
    ub = None
    for e in asset.get("exports", []):
        if e.get("export_type") == "Function" and str(e.get("name", "")).startswith("ExecuteUbergraph_"):
            ub = e
            break
    if ub is None:
        raise ValueError("ExecuteUbergraph export missing")
    kismet = ub.get("kismet") or []
    stmts: Dict[int, str] = {}
    ops: Dict[int, str] = {}
    order: List[int] = []
    for raw in kismet:
        m = STMT_RE.match(raw)
        if not m:
            raise ValueError(f"unparsed kismet statement: {raw[:80]}")
        pc = int(m.group(3))
        if pc in stmts:
            raise ValueError(f"duplicate pc {pc}")
        ops[pc] = m.group(1)
        stmts[pc] = raw
        order.append(pc)
    first = order[0] if order else None
    base_return = None
    if first is not None:
        m = re.search(r"PushingAddress=(\d+)", stmts[first])
        if m:
            base_return = int(m.group(1))
    return {
        "name": ub.get("name"),
        "export_index": ub.get("export_index"),
        "script_expression_count": ub.get("script_expression_count"),
        "declared_statements": len(kismet),
        "stmt_count": len(stmts),
        "first_pc": first,
        "last_pc": order[-1] if order else None,
        "ordered_ascending": order == sorted(order),
        "base_return_pc": base_return,
        "order": order,
        "stmt_pcs": sorted(stmts),
        "stmts": stmts,
        "ops": ops,
    }


def extract_entries(asset: Dict[str, Any], ub_name: str, stmts: Dict[int, str]) -> Tuple[Dict[str, int], List[str]]:
    entries: Dict[str, int] = {}
    direct: List[str] = []
    for e in asset.get("exports", []):
        if e.get("export_type") != "Function":
            continue
        name = str(e.get("name", ""))
        if name == ub_name:
            continue
        ks = e.get("kismet") or []
        joined = " ".join(ks)
        ints = [int(x) for x in re.findall(r"EX_IntConst\(Value=(-?\d+)\)", joined)]
        is_stub = (
            len(ks) <= 4
            and "EX_LocalFinalFunction" in joined
            and "ExecuteUbergraph" in joined
            and len(ints) == 1
            and ints[0] in stmts
        )
        if is_stub:
            entries[name] = ints[0]
        else:
            direct.append(name)
    return entries, sorted(direct)


class KismetGraph:
    """Static CFG over (pc, execution-flow stack) states with deterministic BFS."""

    def __init__(self, ub: Dict[str, Any], entries: Dict[str, int]):
        self.stmts: Dict[int, str] = ub["stmts"]
        self.ops: Dict[int, str] = ub["ops"]
        self.order: List[int] = ub["order"]
        self.nxt: Dict[int, Optional[int]] = {
            self.order[i]: (self.order[i + 1] if i + 1 < len(self.order) else None)
            for i in range(len(self.order))
        }
        self.base = ub["base_return_pc"]
        self.entries = entries
        self.entry_to_name = {v: k for k, v in entries.items()}

    def succ(
        self,
        pc: int,
        stack: Tuple[int, ...],
        latent: bool = True,
        calls: bool = True,
    ) -> List[Tuple[int, Tuple[int, ...]]]:
        op = self.ops[pc]
        s = self.stmts[pc]
        raw: List[Tuple[Optional[int], Tuple[int, ...]]] = []
        if op == "EX_PushExecutionFlow":
            m = re.search(r"PushingAddress=(\d+)", s)
            if m:
                raw.append((self.nxt.get(pc), stack + (int(m.group(1)),)))
        elif op == "EX_PopExecutionFlow":
            if stack:
                raw.append((stack[-1], stack[:-1]))
        elif op == "EX_PopExecutionFlowIfNot":
            raw.append((self.nxt.get(pc), stack))
            if stack:
                raw.append((stack[-1], stack[:-1]))
        elif op == "EX_Jump":
            m = re.search(r"CodeOffset=(\d+)", s)
            if m:
                raw.append((int(m.group(1)), stack))
        elif op == "EX_JumpIfNot":
            m = re.search(r"CodeOffset=(\d+)", s)
            if m:
                raw.append((int(m.group(1)), stack))
            raw.append((self.nxt.get(pc), stack))
        elif op in ("EX_Return", "EX_EndOfScript", "EX_ComputedJump"):
            pass
        else:
            raw.append((self.nxt.get(pc), stack))
        if latent:
            for skip in re.findall(r"EX_SkipOffsetConst\(Value=(\d+)\)", s):
                raw.append((int(skip), stack))
        if calls:
            m = re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", s)
            if m:
                callee = m.group(1).strip()
                if callee in self.entries:
                    callee_stack = (self.base,) if self.base is not None else ()
                    raw.append((self.entries[callee], callee_stack))
        out: List[Tuple[int, Tuple[int, ...]]] = []
        seen = set()
        for target, st in raw:
            if target is None or target not in self.stmts:
                continue
            node = (target, st)
            if node not in seen:
                seen.add(node)
                out.append(node)
        return out

    def bfs(
        self,
        entry_pc: int,
        latent: bool = True,
        calls: bool = True,
        max_states: int = 200000,
    ) -> Dict[str, Any]:
        start_stack = (self.base,) if self.base is not None else ()
        start = (entry_pc, start_stack)
        if entry_pc not in self.stmts:
            return {"states": 0, "first_node": {}, "prev": {}, "max_stack": 0}
        prev: Dict[Tuple[int, Tuple[int, ...]], Optional[Tuple[int, Tuple[int, ...]]]] = {start: None}
        first_node: Dict[int, Tuple[int, Tuple[int, ...]]] = {entry_pc: start}
        q = deque([start])
        max_stack = len(start_stack)
        while q and len(prev) < max_states:
            node = q.popleft()
            pc, stack = node
            for nx in self.succ(pc, stack, latent=latent, calls=calls):
                if nx not in prev:
                    prev[nx] = node
                    first_node.setdefault(nx[0], nx)
                    max_stack = max(max_stack, len(nx[1]))
                    q.append(nx)
        return {"states": len(prev), "first_node": first_node, "prev": prev, "max_stack": max_stack}

    def witness(self, bfs_result: Dict[str, Any], target_pc: int) -> Optional[List[int]]:
        node = bfs_result["first_node"].get(target_pc)
        if node is None:
            return None
        prev = bfs_result["prev"]
        seq: List[int] = []
        cur: Optional[Tuple[int, Tuple[int, ...]]] = node
        while cur is not None:
            seq.append(cur[0])
            cur = prev[cur]
        seq.reverse()
        return seq


def parse_latent_delay(stmt: str) -> Dict[str, Any]:
    m_float = re.search(r"EX_FloatConst\(Value=([-0-9.]+)\)", stmt)
    m_struct = re.search(
        r"EX_StructConst\(Properties=\[(.*?)\] Struct=Class'/Script/Engine\.LatentActionInfo'",
        stmt,
        re.S,
    )
    seconds = float(m_float.group(1)) if m_float else None
    skip = uid = None
    function = None
    if m_struct:
        props = m_struct.group(1)
        m = re.search(r"EX_SkipOffsetConst\(Value=(\d+)\)", props)
        skip = int(m.group(1)) if m else None
        m = re.search(r"EX_IntConst\(Value=(-?\d+)\)", props)
        uid = int(m.group(1)) if m else None
        m = re.search(r"EX_NameConst\(Value=([^)]+)\)", props)
        function = m.group(1).strip() if m else None
    return {
        "is_delay": "KismetSystemLibrary:Delay" in stmt,
        "seconds": seconds,
        "skip_offset": skip,
        "uid": uid,
        "execution_function": function,
    }


def switchvalue_cases(stmt: str) -> Dict[str, Any]:
    m_cases = re.search(r"EX_SwitchValue\(Cases=\[(.*?)\] DefaultTerm=", stmt, re.S)
    cases_inner = m_cases.group(1) if m_cases else ""
    cases = []
    pat = re.compile(
        r"\{CaseIndexValueTerm:EX_(True|False)\(\) CaseTerm:EX_LocalVariable\("
        r"Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\] ResolvedOwner:Function'[^']*'\}\}\) "
        r"NextOffset:(\d+)\}"
    )
    for m in pat.finditer(cases_inner):
        cases.append({"index": m.group(1), "term_var": m.group(2), "next_offset": int(m.group(3))})
    m_idx = re.search(
        r"IndexTerm=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]",
        stmt,
    )
    m_end = re.search(r"EndGotoOffset=(\d+)", stmt)
    return {
        "cases": cases,
        "index_term_var": m_idx.group(1) if m_idx else None,
        "end_goto_offset": int(m_end.group(1)) if m_end else None,
    }


def analyze_callbacks(ub: Dict[str, Any], entries: Dict[str, int]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    mutating_tokens = [
        "RunScriptAsync",
        "CalcVictoryCoinReward",
        "AddCoin(",
        "Out Coin UI",
        "Pop Coin UI",
        "PopCoin",
        "Delay",
        "Turn.End",
        "ChoiseSkillItem",
        "MarkFamWon",
        "FinishExecute",
        "AddToViewport",
        "OnPressedAccept",
        "Broadcast",
    ]
    nxt: Dict[int, Optional[int]] = {}
    order = ub["order"]
    for i, pc in enumerate(order):
        nxt[pc] = order[i + 1] if i + 1 < len(order) else None
    for prefix in ("OnStarted_", "OnCompleted_", "OnAborted_", "OnFailed_"):
        matches = sorted(n for n in entries if n.startswith(prefix))
        for name in matches:
            pc = entries[name]
            region: List[int] = []
            cur: Optional[int] = pc
            for _ in range(10):
                if cur is None or cur not in ub["stmts"]:
                    break
                region.append(cur)
                if ub["ops"][cur] == "EX_PopExecutionFlow":
                    break
                cur = nxt.get(cur)
            ops = [ub["ops"][p] for p in region]
            joined = " ".join(ub["stmts"][p] for p in region)
            found = [tok for tok in mutating_tokens if tok in joined]
            out[name] = {
                "entry_pc": pc,
                "region_pcs": region,
                "region_ops": ops,
                "calls_or_coin_tokens": found,
                "noop": ops == ["EX_LetObj", "EX_PopExecutionFlow"] and not found,
            }
    return out


def analyze_bust_bartender(asset: Dict[str, Any]) -> Dict[str, Any]:
    ub = parse_ubergraph(asset)
    entries, direct = extract_entries(asset, ub["name"], ub["stmts"])
    graph = KismetGraph(ub, entries)
    stmts = ub["stmts"]

    calc_pcs = [pc for pc in sorted(stmts) if "BCS_MainGameSubsystem:CalcVictoryCoinReward" in stmts[pc]]
    addcoin_pcs = [pc for pc in sorted(stmts) if "BCS_PlayerProgressSubsystem:AddCoin" in stmts[pc]]
    calc_mentions = [pc for pc in sorted(stmts) if "CalcVictoryCoinReward" in stmts[pc]]
    mark_pcs = [pc for pc in sorted(stmts) if "BCS_PlayerProgressSubsystem:MarkFamWon" in stmts[pc]]
    runscript_pcs = [pc for pc in sorted(stmts) if "CBS_AsyncAction_RunScript:RunScriptAsync" in stmts[pc]]

    def entries_reaching(pc: int, latent: bool = True) -> List[str]:
        hits = []
        for name in sorted(entries, key=lambda n: entries[n]):
            res = graph.bfs(entries[name], latent=latent, calls=True)
            if pc in res["first_node"]:
                hits.append(name)
        return hits

    # Delegates and add-multicast sites.
    binds: List[Dict[str, Any]] = []
    for pc in sorted(stmts):
        if ub["ops"][pc] != "EX_BindDelegate":
            continue
        s = stmts[pc]
        m_fn = re.search(r"\bFunctionName=([A-Za-z0-9_]+)", s)
        m_del = re.search(r"Delegate=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", s)
        m_obj = re.search(r"ObjectTerm=(\S+)", s)
        entry = {
            "pc": pc,
            "function": m_fn.group(1) if m_fn else None,
            "delegate_var": m_del.group(1) if m_del else None,
            "object_term": m_obj.group(1) if m_obj else None,
        }
        for pc2 in sorted(stmts):
            if not (pc < pc2 <= pc + 40 and ub["ops"][pc2] == "EX_AddMulticastDelegate"):
                continue
            s2 = stmts[pc2]
            if entry["delegate_var"] and entry["delegate_var"] not in s2:
                continue
            m_prop = re.search(
                r"EX_InstanceVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\] ResolvedOwner:Class'([^']+)'",
                s2,
            )
            entry["add_multicast_pc"] = pc2
            entry["delegate_property"] = m_prop.group(1) if m_prop else None
            entry["delegate_owner_class"] = m_prop.group(2) if m_prop else None
            break
        binds.append(entry)

    event_tags = []
    for pc in sorted(stmts):
        for tag in re.findall(r"EX_NameConst\(Value=(Bacchus\.Event\.[A-Za-z0-9_.]+)\)", stmts[pc]):
            event_tags.append(
                {
                    "pc": pc,
                    "tag": tag,
                    "is_wait_gameplay_event": "WaitGameplayEvent" in stmts[pc],
                    "wait_return_var": (
                        re.search(r"Path:\[(CallFunc_WaitGameplayEvent_ReturnValue_[0-9]+)\]", stmts[pc]).group(1)
                        if re.search(r"Path:\[(CallFunc_WaitGameplayEvent_ReturnValue_[0-9]+)\]", stmts[pc])
                        else None
                    ),
                }
            )

    # SwitchValue polarity block.
    const_pcs = {
        "cs_event_010_00": [pc for pc in sorted(stmts) if "CS_EVENT_010_00.CS_EVENT_010_00" in stmts[pc]],
        "cs_battle_win": [pc for pc in sorted(stmts) if "CS_Battle_Win.CS_Battle_Win" in stmts[pc]],
    }
    switch_pc = runscript_pcs[0] if len(runscript_pcs) == 1 else None
    switch_parsed = switchvalue_cases(stmts[switch_pc]) if switch_pc is not None else {"cases": [], "index_term_var": None, "end_goto_offset": None}
    var_to_script: Dict[str, str] = {}
    script_names = {"cs_event_010_00": "CS_EVENT_010_00", "cs_battle_win": "CS_Battle_Win"}
    for key, pcs in const_pcs.items():
        for pc in pcs:
            m = re.search(r"Variable=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", stmts[pc])
            if m:
                var_to_script[m.group(1)] = script_names[key]
    cases = []
    true_script = false_script = None
    for c in switch_parsed["cases"]:
        script = var_to_script.get(c["term_var"], "UNKNOWN:" + c["term_var"])
        cases.append({"index": c["index"], "term_var": c["term_var"], "script": script, "next_offset": c["next_offset"]})
        if c["index"] == "True":
            true_script = script
        elif c["index"] == "False":
            false_script = script
    mark_stmt = stmts[mark_pcs[0]] if mark_pcs else ""
    m_receiver = re.search(r"ObjectExpression=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", mark_stmt)
    temp_bool_copy_pcs = [
        pc
        for pc in sorted(stmts)
        if "EX_LetBool" in stmts[pc]
        and "Temp_bool_Variable" in stmts[pc]
        and "CallFunc_MarkFamWon_ReturnValue" in stmts[pc]
    ]
    index_is_mark_result = (
        switch_parsed["index_term_var"] == "Temp_bool_Variable"
        and len(temp_bool_copy_pcs) == 1
        and "CallFunc_MarkFamWon_ReturnValue" in mark_stmt
    )

    callbacks = analyze_callbacks(ub, entries)

    # Function reference table (calls / binds) inside the ubergraph.
    ref_table: Dict[str, Any] = {}
    for name in sorted(entries, key=lambda n: (entries[n], n)):
        call_pcs = []
        final_pcs = []
        bind_pcs = []
        for pc in sorted(stmts):
            s = stmts[pc]
            m = re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", s)
            if m and m.group(1).strip() == name:
                call_pcs.append(pc)
            if re.search(r"StackNode=Function'[^']*:" + re.escape(name) + r"'", s):
                final_pcs.append(pc)
            m_fn = re.search(r"\bFunctionName=([A-Za-z0-9_]+)", s)
            if m_fn and m_fn.group(1) == name and ub["ops"][pc] == "EX_BindDelegate":
                bind_pcs.append(pc)
        raw_pcs = [pc for pc in sorted(stmts) if name in stmts[pc]]
        ref_table[name] = {
            "entry_pc": entries[name],
            "virtual_call_pcs": call_pcs,
            "local_final_call_pcs": final_pcs,
            "bind_delegate_pcs": bind_pcs,
            "raw_text_pcs": raw_pcs,
        }

    # Per-entry reachability (deterministic order by entry pc).
    reach: Dict[str, Any] = {}
    for name in sorted(entries, key=lambda n: (entries[n], n)):
        ep = entries[name]
        rs = graph.bfs(ep, latent=False, calls=True)
        rl = graph.bfs(ep, latent=True, calls=True)
        pcs_s = set(rs["first_node"])
        pcs_l = set(rl["first_node"])
        reach[name] = {
            "entry_pc": ep,
            "sync_states": rs["states"],
            "latent_states": rl["states"],
            "max_stack_latent": rl["max_stack"],
            "award_pcs_with_latent": sorted(p for p in pcs_l if p in AWARD_PC_BUST),
            "award_pcs_without_latent": sorted(p for p in pcs_s if p in AWARD_PC_BUST),
            "key_pcs_with_latent": [p for p in KEY_PCS_BUST if p in pcs_l],
        }
    funcs_with_award_latent = [n for n in sorted(reach) if reach[n]["award_pcs_with_latent"]]
    funcs_with_award_sync = [n for n in sorted(reach) if reach[n]["award_pcs_without_latent"]]

    pop_entry = entries.get("PopCoin")
    pop_res = graph.bfs(pop_entry, latent=True, calls=True) if pop_entry is not None else None
    pop_sync = graph.bfs(pop_entry, latent=False, calls=True) if pop_entry is not None else None
    pop_call_sites = []
    for pc in sorted(stmts):
        m = re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", stmts[pc])
        if m and m.group(1).strip() == "PopCoin":
            pop_call_sites.append(pc)

    # Direct PopCoin body statements (entry 8364.. return) plus latent resume.
    pop_body_pcs = {
        "reset_found_widgets": 8364,
        "get_all_widgets": 8375,
        "array_get_item0": 8427,
        "pop_coin_ui_call": 8482,
        "delay_0_5": 8518,
        "pop_execution_flow": 8572,
        "return": 8573,
    }
    pop_delay = parse_latent_delay(stmts[8518]) if 8518 in stmts else None
    pop_delay3 = parse_latent_delay(stmts[1687]) if 1687 in stmts else None
    pop_info = {
        "entry_pc": pop_entry,
        "call_sites_pc": pop_call_sites,
        "call_site_count_in_asset": len(pop_call_sites),
        "body_pcs": pop_body_pcs,
        "delay": {"pc": 8518, **pop_delay} if pop_delay else None,
        "latent_resume_pc": pop_delay["skip_offset"] if pop_delay else None,
        "award_pcs": sorted(p for p in set(pop_res["first_node"]) if p in AWARD_PC_BUST) if pop_res else [],
        "delay3": {"pc": 1687, **pop_delay3} if pop_delay3 else None,
        "out_coin_ui_pc": 1485 if 1485 in stmts else None,
        "on_pressed_accept_call_pc": 1521 if 1521 in stmts else None,
        "pop_execution_flow_loop_end_pc": 1535 if 1535 in stmts else None,
        "reaches_award_with_latent": bool(pop_res and any(p in pop_res["first_node"] for p in AWARD_PC_BUST)),
        "reaches_award_without_latent": bool(pop_sync and any(p in pop_sync["first_node"] for p in AWARD_PC_BUST)),
        "witness_to_1646_latent": graph.witness(pop_res, 1646) if pop_res else None,
    }

    # EventReceived_344672 (SkillItem.Selected wait callback) region.
    ev_name = next((n for n in entries if n.startswith("EventReceived_344672")), None)
    ev_entry = entries.get(ev_name) if ev_name else None
    ev_res = graph.bfs(ev_entry, latent=True, calls=True) if ev_entry is not None else None
    ev_sel_wait_pc = 7332 if 7332 in stmts else None
    sel_wait = {
        "wait_gameplay_event_pc": ev_sel_wait_pc,
        "tag": "Bacchus.Event.SkillItem.Selected" if ev_sel_wait_pc and "Bacchus.Event.SkillItem.Selected" in stmts[ev_sel_wait_pc] else None,
        "bind_delegate_pcs": [b["pc"] for b in binds if b["function"] == ev_name],
        "read_for_activation_pc": 7486 if 7486 in stmts else None,
        "entries_reaching_wait_creation_pc": entries_reaching(ev_sel_wait_pc) if ev_sel_wait_pc else [],
        "entries_reaching_bind_pc": entries_reaching(7422) if 7422 in stmts else [],
    }
    ev_info = {
        "function": ev_name,
        "entry_pc": ev_entry,
        "bind_delegate_pcs": sel_wait["bind_delegate_pcs"],
        "reachable_award_pcs_with_latent": sorted(p for p in set(ev_res["first_node"]) if p in AWARD_PC_BUST) if ev_res else [],
        "reaches_popcoin_call_pc": 5828 if ev_res and 5828 in ev_res["first_node"] else None,
        "witness_to_5828": graph.witness(ev_res, 5828) if ev_res else None,
        "witness_to_1646_latent": graph.witness(ev_res, 1646) if ev_res else None,
        "selected_wait_task": sel_wait,
        "b_is_special_jump_if_not_pc": 5755 if 5755 in stmts else None,
        "cast_pop_if_not_pc": 5726 if 5726 in stmts else None,
    }

    # K2_ActivateAbility branch and RunScript wiring.
    k2_entry = entries.get("K2_ActivateAbility")
    k2_res = graph.bfs(k2_entry, latent=True, calls=True) if k2_entry is not None else None
    k2_sync = graph.bfs(k2_entry, latent=False, calls=True) if k2_entry is not None else None
    jump6117 = stmts.get(6117, "")
    m_field = re.search(r"Path:\[([A-Za-z0-9_]+)\]", jump6117)
    m_offset = re.search(r"CodeOffset=(\d+)", jump6117)
    k2_info = {
        "entry_pc": k2_entry,
        "recover_coin_flip_jump_if_not_pc": 6117 if 6117 in stmts else None,
        "recover_coin_flip_field": m_field.group(1) if m_field else None,
        "recover_coin_flip_jump_code_offset": int(m_offset.group(1)) if m_offset else None,
        "start_coinflip_call_pc": 6153 if 6153 in stmts else None,
        "bust_call_pc": 6168 if 6168 in stmts else None,
        "reaches_mark_fam_won_pc": 4349 if k2_res and 4349 in k2_res["first_node"] else None,
        "reaches_runscript_async_pc": 4546 if k2_res and 4546 in k2_res["first_node"] else None,
        "reaches_activate_pc": 4926 if k2_res and 4926 in k2_res["first_node"] else None,
        "reaches_wb_coinflip_create_pc": 4963 if k2_res and 4963 in k2_res["first_node"] else None,
        "reaches_award_pcs_with_latent": sorted(p for p in set(k2_res["first_node"]) if p in AWARD_PC_BUST) if k2_res else [],
        "reaches_award_pcs_without_latent": sorted(p for p in set(k2_sync["first_node"]) if p in AWARD_PC_BUST) if k2_sync else [],
        "witness_to_4349": graph.witness(k2_res, 4349) if k2_res else None,
        "witness_to_4546": graph.witness(k2_res, 4546) if k2_res else None,
        "witness_to_4963": graph.witness(k2_res, 4963) if k2_res else None,
    }

    ssr_name = "Start Select Reward Item"
    wis_name = "Wait Item Select"
    ssr_entry = entries.get(ssr_name)
    wis_entry = entries.get(wis_name)
    ssr_res = graph.bfs(ssr_entry, latent=True, calls=True) if ssr_entry is not None else None
    wis_res = graph.bfs(wis_entry, latent=True, calls=True) if wis_entry is not None else None

    switch_info = {
        "mark_fam_won": {
            "pc": mark_pcs[0] if mark_pcs else None,
            "pcs": mark_pcs,
            "method": "BCS_PlayerProgressSubsystem:MarkFamWon",
            "receiver_var": m_receiver.group(1) if m_receiver else None,
            "result_var_in_statement": "CallFunc_MarkFamWon_ReturnValue" in mark_stmt,
        },
        "temp_bool_copy_pcs": temp_bool_copy_pcs,
        "script_constants": {
            "cs_event_010_00": {
                "pcs": const_pcs["cs_event_010_00"],
                "asset": "/Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00",
            },
            "cs_battle_win": {
                "pcs": const_pcs["cs_battle_win"],
                "asset": "/Game/Bacchus/EventScript/Battle/CS_Battle_Win",
            },
        },
        "run_script_async_pc": switch_pc,
        "run_script_async_stacknode": "CBS_AsyncAction_RunScript:RunScriptAsync",
        "index_term_var": switch_parsed["index_term_var"],
        "end_goto_offset": switch_parsed["end_goto_offset"],
        "cases": cases,
        "true_script": true_script,
        "false_script": false_script,
        "index_is_mark_fam_won_result": index_is_mark_result,
        "polarity_ok": bool(index_is_mark_result and true_script == "CS_EVENT_010_00" and false_script == "CS_Battle_Win"),
        "activate_pc": 4926 if 4926 in stmts else None,
        "create_wb_coinflip_pc": 4963 if 4963 in stmts else None,
        "set_wb_coinflip_field_pc": 5016 if 5016 in stmts else None,
        "add_to_viewport_pc": 5035 if 5035 in stmts else None,
        "callbacks": callbacks,
        "callbacks_all_noop": bool(callbacks) and all(c["noop"] for c in callbacks.values()),
        "callback_bind_pcs": [b["pc"] for b in binds if str(b["function"] or "").startswith(("OnStarted_", "OnCompleted_", "OnAborted_", "OnFailed_"))],
    }

    return {
        "asset": {
            "file": asset.get("file"),
            "asset_path": asset.get("asset_path"),
            "package": asset.get("package"),
            "export_count": len(asset.get("exports", [])),
            "function_count": asset.get("function_count"),
            "name_count": asset.get("name_count"),
            "import_count": asset.get("import_count"),
        },
        "ubergraph": {
            "name": ub["name"],
            "export_index": ub["export_index"],
            "script_expression_count": ub["script_expression_count"],
            "stmt_count": ub["stmt_count"],
            "first_pc": ub["first_pc"],
            "last_pc": ub["last_pc"],
            "ordered_ascending": ub["ordered_ascending"],
            "base_return_pc": ub["base_return_pc"],
        },
        "functions": {
            "entry_count": len(entries),
            "entries": {k: entries[k] for k in sorted(entries, key=lambda n: (entries[n], n))},
            "direct_body_functions": direct,
        },
        "award_sites": {
            "calc_victory_coin_reward_pcs": calc_pcs,
            "add_coin_pcs": addcoin_pcs,
            "calc_mention_pcs": calc_mentions,
            "all_award_pcs_within_popcoin_body_range": all(1536 <= p <= 1687 for p in calc_pcs + addcoin_pcs),
            "receiver_vars": {
                "calc_world_subsystem_var": (
                    re.search(r"ObjectExpression=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", stmts[calc_pcs[0]]).group(1)
                    if calc_pcs
                    and re.search(r"ObjectExpression=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", stmts[calc_pcs[0]])
                    else None
                ),
                "add_coin_gameinstance_var": (
                    re.search(r"ObjectExpression=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", stmts[addcoin_pcs[0]]).group(1)
                    if addcoin_pcs
                    and re.search(r"ObjectExpression=EX_LocalVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_]+)\]", stmts[addcoin_pcs[0]])
                    else None
                ),
            },
            "only_function_bodies_reaching_award_with_latent": funcs_with_award_latent,
            "only_function_bodies_reaching_award_without_latent": funcs_with_award_sync,
        },
        "popcoin": pop_info,
        "event_received_344672": ev_info,
        "k2_activate_ability": k2_info,
        "switch_value": switch_info,
        "delegates": binds,
        "gameplay_event_tags": event_tags,
        "callers": {
            "function_refs": ref_table,
            "start_select_reward_item": {
                "entry_pc": ssr_entry,
                "refs": ref_table.get(ssr_name),
                "reaches_selected_wait_creation_pc": bool(ssr_res and ev_sel_wait_pc in ssr_res["first_node"]),
                "reaches_bind_pc": bool(ssr_res and 7422 in ssr_res["first_node"]),
                "reaches_award": bool(ssr_res and any(p in ssr_res["first_node"] for p in AWARD_PC_BUST)),
                "witness_to_7332": graph.witness(ssr_res, 7332) if ssr_res else None,
            },
            "wait_item_select": {
                "entry_pc": wis_entry,
                "refs": ref_table.get(wis_name),
                "reaches_selected_wait_creation_pc": bool(wis_res and ev_sel_wait_pc in wis_res["first_node"]),
                "reaches_bind_pc": bool(wis_res and 7422 in wis_res["first_node"]),
                "reaches_award": bool(wis_res and any(p in wis_res["first_node"] for p in AWARD_PC_BUST)),
                "witness_to_7332": graph.witness(wis_res, 7332) if wis_res else None,
            },
            "entries_reaching_popcoin_call_pc_5828": entries_reaching(5828),
        },
        "reachability": reach,
        "reachability_summary": {
            "functions_reaching_award_with_latent": funcs_with_award_latent,
            "functions_reaching_award_without_latent": funcs_with_award_sync,
        },
    }


def stacknode_call(stmt: str) -> Optional[Tuple[str, str]]:
    m = re.search(r"StackNode=Class'[^']*\.([A-Za-z0-9_]+):([A-Za-z0-9_]+)'", stmt)
    if not m:
        return None
    return m.group(1), m.group(2)


def virtual_call_name(stmt: str) -> Optional[str]:
    m = re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", stmt)
    return m.group(1).strip() if m else None


def call_token(stmt: str) -> Optional[str]:
    virt = virtual_call_name(stmt)
    if virt:
        return virt
    call = stacknode_call(stmt)
    if call:
        return call[1]
    return None


def analyze_add_coin_battle_win(asset: Dict[str, Any]) -> Dict[str, Any]:
    ub = parse_ubergraph(asset)
    entries, direct = extract_entries(asset, ub["name"], ub["stmts"])
    graph = KismetGraph(ub, entries)
    stmts = ub["stmts"]
    ops = ub["ops"]
    entry_pc = entries.get("Execute")
    if entry_pc is None:
        raise ValueError("Execute entry missing from BP_ChobiCommand_AddCoinBattleWin")

    sync_bfs = graph.bfs(entry_pc, latent=False, calls=False)
    latent_bfs = graph.bfs(entry_pc, latent=True, calls=False)
    sync_pcs = set(sync_bfs["first_node"])
    latent_pcs = set(latent_bfs["first_node"])
    sync_order = graph.witness(sync_bfs, max(sync_pcs))
    if sync_order is None:
        raise ValueError("AddCoinBattleWin sync CFG witness missing")
    latent_to_25 = graph.witness(latent_bfs, 25)
    sync_set = set(sync_order)
    if latent_to_25 is not None:
        latent_extra = [p for p in latent_to_25 if p not in sync_set]
    else:
        # No latent edge reaches the PopExecutionFlow resume PC (25); fall back
        # to any latent-only statements in graph order so tampering is reported
        # as a failed check instead of crashing the audit.
        latent_extra = [
            p for p in ub["order"] if p in (latent_pcs - sync_set) and p not in sync_set
        ]
    expected_step_order = sync_order + latent_extra

    calc_pcs = [pc for pc in sorted(stmts) if "BCS_MainGameSubsystem:CalcVictoryCoinReward" in stmts[pc]]
    addcoin_pcs = [pc for pc in sorted(stmts) if "BCS_PlayerProgressSubsystem:AddCoin" in stmts[pc]]
    delay_pc = next((pc for pc in sorted(stmts) if ops[pc] == "EX_CallMath" and "KismetSystemLibrary:Delay" in stmts[pc]), None)
    delay = parse_latent_delay(stmts[delay_pc]) if delay_pc is not None else None

    exec_call = stacknode_call(stmts[entry_pc])
    finish_pc = next((pc for pc in sorted(stmts) if ops[pc] == "EX_FinalFunction" and stacknode_call(stmts[pc]) == ("CBS_Command", "FinishExecute")), None)
    finish_call = stacknode_call(stmts[finish_pc]) if finish_pc is not None else None
    array_get_pc = next((pc for pc in sorted(stmts) if ops[pc] == "EX_Context" and stacknode_call(stmts[pc]) == ("KismetArrayLibrary", "Array_Get")), None)
    get_widgets_pc = next((pc for pc in sorted(stmts) if ops[pc] == "EX_Context" and stacknode_call(stmts[pc]) == ("WidgetBlueprintLibrary", "GetAllWidgetsOfClass")), None)
    widget_call_pc = next((pc for pc in sorted(stmts) if virtual_call_name(stmts[pc]) == "Pop Coin UI"), None)
    world_pc = next((pc for pc in sorted(stmts) if "GetWorldSubsystem" in stmts[pc]), None)
    gi_pc = next((pc for pc in sorted(stmts) if "GetGameInstanceSubsystem" in stmts[pc]), None)

    widget_class_path = None
    if get_widgets_pc is not None:
        m = re.search(r"WidgetBlueprintGeneratedClass'([^']+)'", stmts[get_widgets_pc])
        widget_class_path = m.group(1) if m else None
    widget_class = widget_class_path.rsplit(".", 1)[-1] if widget_class_path else None
    widget_call_name = virtual_call_name(stmts[widget_call_pc]) if widget_call_pc is not None else None
    widget_action = {"Pop Coin UI": "PopCoinUI", "Out Coin UI": "OutCoinUI"}.get(widget_call_name)

    def class_const_name(pc: Optional[int]) -> Optional[str]:
        if pc is None:
            return None
        m = re.search(r"Value=Class'[^']*\.([A-Za-z0-9_]+)'", stmts[pc])
        return m.group(1) if m else None

    calc_call = stacknode_call(stmts[calc_pcs[0]]) if calc_pcs else None
    addcoin_call = stacknode_call(stmts[addcoin_pcs[0]]) if addcoin_pcs else None
    guard_mentions = [pc for pc in sorted(stmts) if "Array_IsNotEmpty" in stmts[pc]]
    valid_index_mentions = [pc for pc in sorted(stmts) if "Array_IsValidIndex" in stmts[pc]]
    array_get_mentions = [pc for pc in sorted(stmts) if "Array_Get" in stmts[pc]]

    tokens_raw: List[Dict[str, Any]] = []
    for pc in expected_step_order:
        tok = call_token(stmts[pc])
        if tok:
            tokens_raw.append({"pc": pc, "token": tok})
    call_tokens = [t["token"] for t in tokens_raw if t["token"] not in ("GetWorldSubsystem", "GetGameInstanceSubsystem")]

    witnesses = {}
    for pc in (401, 26, 56, 106, 136, 15, 25):
        witnesses[str(pc)] = graph.witness(latent_bfs, pc)
    sync_witness_to_401 = graph.witness(sync_bfs, 401)

    return {
        "asset": {
            "file": asset.get("file"),
            "asset_path": asset.get("asset_path"),
            "package": asset.get("package"),
            "export_count": len(asset.get("exports", [])),
            "function_count": asset.get("function_count"),
            "name_count": asset.get("name_count"),
            "import_count": asset.get("import_count"),
        },
        "class_export_name": next(
            (e.get("name") for e in asset.get("exports", []) if e.get("export_type") == "BlueprintGeneratedClass"),
            None,
        ),
        "ubergraph": {
            "name": ub["name"],
            "export_index": ub["export_index"],
            "script_expression_count": ub["script_expression_count"],
            "stmt_count": ub["stmt_count"],
            "first_pc": ub["first_pc"],
            "last_pc": ub["last_pc"],
            "ordered_ascending": ub["ordered_ascending"],
            "base_return_pc": ub["base_return_pc"],
            "statement_ops": {str(pc): ops[pc] for pc in sorted(stmts)},
        },
        "functions": {
            "entry_count": len(entries),
            "entries": {k: entries[k] for k in sorted(entries, key=lambda n: (entries[n], n))},
            "direct_body_functions": direct,
        },
        "entry_pc": entry_pc,
        "parent_calls": {
            "execute_pc": entry_pc,
            "execute_class": exec_call[0] if exec_call else None,
            "execute_method": exec_call[1] if exec_call else None,
            "execute_port_string": f"Class'{exec_call[0]}:{exec_call[1]}'" if exec_call else None,
            "finish_pc": finish_pc,
            "finish_class": finish_call[0] if finish_call else None,
            "finish_method": finish_call[1] if finish_call else None,
            "finish_port_string": f"Class'{finish_call[0]}:{finish_call[1]}'" if finish_call else None,
        },
        "sync_path": sync_order,
        "latent_only_pcs": latent_extra,
        "expected_step_order": expected_step_order,
        "expected_latent_flags": {str(pc): (pc in latent_extra) for pc in expected_step_order},
        "latent_resume_pc": delay["skip_offset"] if delay else None,
        "witnesses": witnesses,
        "sync_witness_to_401": sync_witness_to_401,
        "delay": {"pc": delay_pc, **delay} if delay else None,
        "award_sites": {
            "calc_victory_coin_reward_pcs": calc_pcs,
            "add_coin_pcs": addcoin_pcs,
            "calc_class_method": f"{calc_call[0]}:{calc_call[1]}" if calc_call else None,
            "add_coin_class_method": f"{addcoin_call[0]}:{addcoin_call[1]}" if addcoin_call else None,
            "award_pcs_with_latent": sorted(p for p in latent_pcs if p in (calc_pcs + addcoin_pcs)),
            "award_pcs_without_latent": sorted(p for p in sync_pcs if p in (calc_pcs + addcoin_pcs)),
            "reachable_with_latent": any(p in latent_pcs for p in calc_pcs + addcoin_pcs),
            "reachable_without_latent": any(p in sync_pcs for p in calc_pcs + addcoin_pcs),
        },
        "array_guard": {
            "array_is_not_empty_guard": bool(guard_mentions),
            "unguarded_array_get": bool(array_get_mentions) and not guard_mentions and not valid_index_mentions,
            "array_get_pc": array_get_pc,
            "array_get_mentions_pcs": array_get_mentions,
            "array_is_not_empty_mention_pcs": guard_mentions,
            "array_is_valid_index_mention_pcs": valid_index_mentions,
        },
        "widget": {
            "get_all_widgets_pc": get_widgets_pc,
            "widget_class_path": widget_class_path,
            "widget_class": widget_class,
            "array_get_pc": array_get_pc,
            "widget_call_pc": widget_call_pc,
            "widget_call_name": widget_call_name,
            "widget_action_enum": widget_action,
        },
        "subsystems": {
            "world_get_pc": world_pc,
            "world_subsystem": class_const_name(world_pc),
            "game_instance_get_pc": gi_pc,
            "game_instance_subsystem": class_const_name(gi_pc),
        },
        "reward_method": calc_call[1] if calc_call else None,
        "add_coin_method": addcoin_call[1] if addcoin_call else None,
        "call_tokens_in_order": call_tokens,
        "call_tokens_raw_with_pcs": tokens_raw,
    }


def collect_refs(value: Any, path: str, out: List[Dict[str, Any]]) -> None:
    if isinstance(value, dict):
        if "package_index" in value and "name" in value:
            out.append({"package_index": value["package_index"], "name": value.get("name"), "path": path})
            return
        for key, sub in value.items():
            collect_refs(sub, f"{path}.{key}" if path else str(key), out)
    elif isinstance(value, list):
        for i, sub in enumerate(value):
            collect_refs(sub, f"{path}[{i}]", out)


def analyze_decoded_scripts(decoded: Dict[str, Any]) -> Dict[str, Any]:
    assets = decoded.get("assets", [])
    total_exports = sum(len(a.get("exports", [])) for a in assets)
    root_refs_checked = 0
    ref_issues: List[Dict[str, Any]] = []
    award_occurrences: List[Dict[str, Any]] = []
    hide_occurrences: List[Dict[str, Any]] = []

    for asset in assets:
        short = str(asset.get("asset_path", "")).rsplit("/", 1)[-1]
        exports = asset.get("exports", [])
        by_pkg = {int(e["export_index"]) + 1: e for e in exports}
        root = next((e for e in exports if e.get("is_root")), None)
        if root is None:
            continue
        root_props = {p["name"]: p["value"] for p in root.get("properties", [])}
        root_refs = root_props.get("Commands") or []
        fingerprint = root_props.get("Fingerprint") or {}
        # Resolve root command refs and record control commands.
        root_classes: List[str] = []
        root_cmd_exports: List[Dict[str, Any]] = []
        for pos, ref in enumerate(root_refs):
            root_refs_checked += 1
            pkg = ref.get("package_index")
            exp = by_pkg.get(pkg)
            if exp is None or exp.get("name") != ref.get("name"):
                ref_issues.append({"script": short, "root_pos": pos, "ref": ref})
                root_classes.append("UNRESOLVED")
                root_cmd_exports.append({})
                continue
            root_classes.append(str(exp.get("class_name")))
            root_cmd_exports.append(exp)

        jumps: List[Dict[str, Any]] = []
        labels: List[Dict[str, Any]] = []
        ifs: List[Dict[str, Any]] = []
        for pos, exp in enumerate(root_cmd_exports):
            cls = exp.get("class_name")
            props = {p["name"]: p["value"] for p in exp.get("properties", [])}
            if cls == "CBS_Command_Jump":
                target = None
                tp = props.get("TargetPath") or []
                if isinstance(tp, list) and tp and isinstance(tp[0], dict):
                    target = tp[0].get("Index")
                jumps.append({"root_pos": pos, "name": exp.get("name"), "label": props.get("Label"), "target_index": target})
            elif cls == "CBS_Command_Label":
                labels.append({"root_pos": pos, "name": exp.get("name"), "label": props.get("Name")})
            elif cls == "CBS_Command_If":
                conds = []
                for r in props.get("Conditions") or []:
                    ce = by_pkg.get(r.get("package_index"))
                    conds.append(ce.get("class_name") if ce else "UNRESOLVED")
                then_cmds = [r.get("name") for r in props.get("ThenCommands") or []]
                else_cmds = [r.get("name") for r in props.get("ElseCommands") or []]
                ifs.append({
                    "root_pos": pos,
                    "name": exp.get("name"),
                    "conditions": conds,
                    "condition_ref_names": [r.get("name") for r in props.get("Conditions") or []],
                    "then_commands": then_cmds,
                    "else_commands": else_cmds,
                })

        # Root-level execution reachability (sequential + unconditional Jump edges).
        n_root = len(root_refs)
        parent: Dict[int, Optional[int]] = {0: None} if n_root else {}
        q = deque([0]) if n_root else deque()
        while q:
            i = q.popleft()
            exp = root_cmd_exports[i] if i < len(root_cmd_exports) else {}
            succ: List[int] = []
            if exp.get("class_name") == "CBS_Command_Jump":
                props = {p["name"]: p["value"] for p in exp.get("properties", [])}
                tp = props.get("TargetPath") or []
                if isinstance(tp, list) and tp and isinstance(tp[0], dict):
                    tgt = tp[0].get("Index")
                    if isinstance(tgt, int) and 0 <= tgt < n_root:
                        succ.append(tgt)
            elif i + 1 < n_root:
                succ.append(i + 1)
            for nx in succ:
                if nx not in parent:
                    parent[nx] = i
                    q.append(nx)

        def root_witness(target: int) -> Optional[List[int]]:
            if target not in parent:
                return None
            seq = []
            cur: Optional[int] = target
            while cur is not None:
                seq.append(cur)
                cur = parent[cur]
            seq.reverse()
            return seq

        # All reference occurrences (root + nested) to target command classes.
        all_refs_by_holder: List[Dict[str, Any]] = []
        for holder in exports:
            h_idx = holder.get("export_index")
            h_cls = holder.get("class_name")
            h_name = holder.get("name")
            for prop in holder.get("properties", []):
                refs: List[Dict[str, Any]] = []
                collect_refs(prop.get("value"), str(prop.get("name")), refs)
                for r in refs:
                    r["holder_index"] = h_idx
                    r["holder_class"] = h_cls
                    r["holder_name"] = h_name
                    r["is_root_holder"] = holder.get("is_root") is True
                    all_refs_by_holder.append(r)

        for exp in exports:
            cls = exp.get("class_name")
            if cls not in (AWARD_CLASS, HIDE_CLASS):
                continue
            target_pkg = int(exp["export_index"]) + 1
            root_positions: List[int] = []
            nested_refs: List[Dict[str, Any]] = []
            for ref in all_refs_by_holder:
                if ref.get("package_index") != target_pkg:
                    continue
                if ref.get("is_root_holder") and ref.get("path", "").startswith("Commands["):
                    root_positions.append(int(ref["path"][len("Commands[") : -1]))
                else:
                    nested_refs.append({
                        "holder_index": ref.get("holder_index"),
                        "holder_class": ref.get("holder_class"),
                        "holder_name": ref.get("holder_name"),
                        "path": ref.get("path"),
                    })
            if cls == AWARD_CLASS:
                for pos in sorted(root_positions):
                    jumps_skipping = [
                        j for j in jumps
                        if isinstance(j.get("target_index"), int) and j["root_pos"] < pos < j["target_index"]
                    ]
                    preceding = None
                    if pos - 1 >= 0 and pos - 1 < len(root_cmd_exports):
                        pe = root_cmd_exports[pos - 1]
                        preceding = {"root_pos": pos - 1, "class": pe.get("class_name"), "name": pe.get("name")}
                    if_info = next((i for i in ifs if i["root_pos"] == pos - 1), None)
                    award_occurrences.append({
                        "script": short,
                        "asset_path": asset.get("asset_path"),
                        "category": asset.get("event_script_category"),
                        "fingerprint_source_hash": fingerprint.get("SourceHash"),
                        "root_command_count": n_root,
                        "export_index": exp.get("export_index"),
                        "export_name": exp.get("name"),
                        "root_positions": sorted(root_positions),
                        "nested_refs": nested_refs,
                        "preceding_root_command": preceding,
                        "preceding_if": if_info,
                        "jumps": jumps,
                        "labels": labels,
                        "skipped_by_root_jump": jumps_skipping,
                        "root_reachable_from_0": root_witness(pos) is not None,
                        "root_witness_to_award": root_witness(pos),
                    })
                if not root_positions:
                    # Dangling or nested-only reference: record it so nested
                    # placement is visible instead of silently disappearing.
                    award_occurrences.append({
                        "script": short,
                        "asset_path": asset.get("asset_path"),
                        "category": asset.get("event_script_category"),
                        "fingerprint_source_hash": fingerprint.get("SourceHash"),
                        "root_command_count": n_root,
                        "export_index": exp.get("export_index"),
                        "export_name": exp.get("name"),
                        "root_positions": [],
                        "nested_refs": nested_refs,
                        "preceding_root_command": None,
                        "preceding_if": None,
                        "jumps": jumps,
                        "labels": labels,
                        "skipped_by_root_jump": [],
                        "root_reachable_from_0": False,
                        "root_witness_to_award": None,
                    })
            else:
                hide_occurrences.append({
                    "script": short,
                    "asset_path": asset.get("asset_path"),
                    "export_index": exp.get("export_index"),
                    "export_name": exp.get("name"),
                    "root_positions": sorted(root_positions),
                    "nested_refs": nested_refs,
                })

    award_occurrences.sort(key=lambda o: (o["script"], o["export_index"], tuple(o["root_positions"])))
    hide_occurrences.sort(key=lambda o: (o["script"], o["export_index"], tuple(o["root_positions"])))
    return {
        "schema": decoded.get("schema"),
        "decoder": decoded.get("decoder"),
        "asset_count": len(assets),
        "total_exports": total_exports,
        "errors": decoded.get("errors", []),
        "counts_declared": decoded.get("counts"),
        "integrity": {
            "root_command_refs_checked": root_refs_checked,
            "root_command_ref_issues": ref_issues[:20],
            "root_command_ref_issue_count": len(ref_issues),
            "all_root_refs_resolve": len(ref_issues) == 0,
        },
        "award_class": AWARD_CLASS,
        "hide_class": HIDE_CLASS,
        "award_occurrences_total": sum(len(o["root_positions"]) for o in award_occurrences),
        "award_command_exports_total": len(award_occurrences),
        "award_occurrences": award_occurrences,
        "hide_occurrences_total": sum(len(o["root_positions"]) for o in hide_occurrences),
        "hide_command_exports_total": len(hide_occurrences),
        "hide_occurrences": hide_occurrences,
        "award_all_root_direct": all(not o["nested_refs"] for o in award_occurrences),
        "hide_all_root_direct": all(not o["nested_refs"] for o in hide_occurrences),
        "award_scripts": sorted({o["script"] for o in award_occurrences}),
        "hide_scripts": sorted({o["script"] for o in hide_occurrences}),
    }


def extract_cpp_block(body: str, pattern: str) -> str:
    m = re.search(pattern, body)
    if not m:
        raise ValueError(f"block not found: {pattern}")
    open_idx = body.find("{", m.start())
    if open_idx < 0:
        raise ValueError(f"block has no brace: {pattern}")
    close_idx = find_matching_brace(body, open_idx)
    return body[open_idx + 1 : close_idx]


def parse_port_handlers(text: str) -> Dict[str, Any]:
    code = strip_cpp_comments(text)
    body = extract_cpp_function_body(code, r"BpProgram\s+make_add_coin_battle_win\s*\(\s*\)")
    fields: Dict[str, Any] = {}
    for m in re.finditer(r"p\.([a-z_]+)\s*=\s*([^;]+);", body):
        name = m.group(1)
        if name in ("steps", "call_sequence"):
            continue
        raw = m.group(2).strip()
        if raw.startswith('"'):
            value: Any = join_string_literals(raw)
        elif raw in ("true", "false"):
            value = raw == "true"
        elif raw.startswith("BpWidgetAction::"):
            value = raw.split("::", 1)[1]
        elif re.fullmatch(r"-?\d+\.\d*f", raw) or re.fullmatch(r"-?\d+f", raw):
            value = float(raw[:-1])
        elif re.fullmatch(r"-?\d+", raw):
            value = int(raw)
        else:
            value = raw
        fields[name] = value
    steps_inner = extract_cpp_block(body, r"p\.steps\s*=\s*\{")
    steps: List[Dict[str, Any]] = []
    for m in re.finditer(
        r"\{\s*(-?\d+)\s*,\s*((?:\"(?:[^\"\\]|\\.)*\"\s*)+),\s*(true|false)\s*\}",
        steps_inner,
        re.S,
    ):
        steps.append({"pc": int(m.group(1)), "desc": join_string_literals(m.group(2)), "latent": m.group(3) == "true"})
    seq_inner = extract_cpp_block(body, r"p\.call_sequence\s*=\s*\{")
    call_sequence = [unescape_cpp_string(s) for s in re.findall(r'"((?:[^"\\]|\\.)*)"', seq_inner)]

    exec_body = extract_cpp_function_body(
        code, r"BpExecutionResult\s+execute_add_coin\s*\([^)]*\)"
    )
    exec_add_coin_sites = [
        {"arg": m.group(1).strip() if m.group(1) is not None else ""}
        for m in re.finditer(r"(?:->|\.)\s*add_coin\s*\(([^)]*)\)", exec_body)
    ]
    exec_info = {
        "coin_balance_delta_assign_from_reward": bool(
            re.search(r"result\.coin_balance_delta\s*=\s*result\.reward\s*;", exec_body)
        ),
        "sets_reward_from_context": bool(
            re.search(r"result\.reward\s*=\s*context\.victory_coin_reward\s*;", exec_body)
        ),
        "add_coin_invoked_flag": bool(re.search(r"result\.add_coin_invoked\s*=\s*true\s*;", exec_body)),
        "progress_add_coin_call_sites": exec_add_coin_sites,
        "no_progress_mutation": len(exec_add_coin_sites) == 0,
    }
    return {
        "fields": fields,
        "steps": steps,
        "call_sequence": call_sequence,
        "execute_add_coin": exec_info,
    }


def check_port_conformance(port: Dict[str, Any], addcoin: Dict[str, Any]) -> Dict[str, Any]:
    fields = port["fields"]
    expected = {
        "class_name": addcoin.get("class_export_name"),
        "package_short": "BP_ChobiCommand_AddCoinBattleWin",
        "entry_offset": addcoin["entry_pc"],
        "ubergraph_expr_count": addcoin["ubergraph"]["stmt_count"],
        "parent_execute_call": addcoin["parent_calls"]["execute_port_string"],
        "finish_call": addcoin["parent_calls"]["finish_port_string"],
        "array_is_not_empty_guard": addcoin["array_guard"]["array_is_not_empty_guard"],
        "unguarded_array_get": addcoin["array_guard"]["unguarded_array_get"],
        "widget_class": addcoin["widget"]["widget_class"],
        "widget_action": addcoin["widget"]["widget_action_enum"],
        "has_latent_delay": bool(addcoin.get("delay") and addcoin["delay"].get("is_delay")),
        "delay_seconds": float(addcoin["delay"]["seconds"]) if addcoin.get("delay") else None,
        "delay_linkage": addcoin["delay"]["skip_offset"] if addcoin.get("delay") else None,
        "delay_uid": addcoin["delay"]["uid"] if addcoin.get("delay") else None,
        "delay_execution_function": addcoin["delay"]["execution_function"] if addcoin.get("delay") else None,
        "world_subsystem": addcoin["subsystems"]["world_subsystem"],
        "game_instance_subsystem": addcoin["subsystems"]["game_instance_subsystem"],
        "reward_method": addcoin["reward_method"],
        "add_coin_method": addcoin["add_coin_method"],
    }
    field_results: Dict[str, Any] = {}
    mismatches: List[Dict[str, Any]] = []
    for field in PARSED_FIELDS:
        port_v = fields.get(field)
        exp_v = expected.get(field)
        if isinstance(exp_v, float) or isinstance(port_v, float):
            try:
                ok = port_v is not None and exp_v is not None and abs(float(port_v) - float(exp_v)) < 1e-6
                port_norm: Any = round(float(port_v), 6) if port_v is not None else None
                exp_norm: Any = round(float(exp_v), 6) if exp_v is not None else None
            except (TypeError, ValueError):
                ok = False
                port_norm, exp_norm = port_v, exp_v
        else:
            ok = port_v == exp_v
            port_norm, exp_norm = port_v, exp_v
        field_results[field] = {"port": port_norm, "expected": exp_norm, "ok": ok}
        if not ok:
            mismatches.append({"field": field, "port": port_norm, "expected": exp_norm})

    expected_order = addcoin["expected_step_order"]
    expected_latent = addcoin["expected_latent_flags"]
    port_steps = port["steps"]
    port_pcs = [s["pc"] for s in port_steps]
    pc_order_ok = port_pcs == expected_order
    latent_mismatches = []
    for s in port_steps:
        exp_lat = expected_latent.get(str(s["pc"]))
        if exp_lat is None or s["latent"] != exp_lat:
            latent_mismatches.append({"pc": s["pc"], "port_latent": s["latent"], "expected_latent": exp_lat})
    keyword_mismatches = []
    for s in port_steps:
        kws = ADDCOIN_STEP_KEYWORDS.get(s["pc"])
        if kws is None:
            keyword_mismatches.append({"pc": s["pc"], "desc": s["desc"], "missing": ["UNEXPECTED_PC"]})
            continue
        missing = [kw for kw in kws if kw not in s["desc"]]
        if missing:
            keyword_mismatches.append({"pc": s["pc"], "desc": s["desc"], "missing": missing})
    if len(port_steps) != len(expected_order):
        keyword_mismatches.append({
            "pc": None,
            "desc": "step count",
            "missing": [f"expected {len(expected_order)} steps, got {len(port_steps)}"],
        })
    steps_ok = pc_order_ok and not latent_mismatches and not keyword_mismatches

    exp_seq = addcoin["call_tokens_in_order"]
    seq_ok = port["call_sequence"] == exp_seq
    exec_info = port["execute_add_coin"]
    exec_ok = bool(
        exec_info["no_progress_mutation"]
        and exec_info["coin_balance_delta_assign_from_reward"]
        and exec_info["sets_reward_from_context"]
        and exec_info["add_coin_invoked_flag"]
    )
    ok = not mismatches and steps_ok and seq_ok and exec_ok
    return {
        "ok": ok,
        "fields_checked": len(PARSED_FIELDS),
        "fields_ok_count": sum(1 for v in field_results.values() if v["ok"]),
        "field_results": field_results,
        "mismatches": mismatches,
        "steps": {
            "ok": steps_ok,
            "port_count": len(port_steps),
            "expected_count": len(expected_order),
            "expected_order": expected_order,
            "port_pcs": port_pcs,
            "pc_order_ok": pc_order_ok,
            "latent_mismatches": latent_mismatches,
            "keyword_mismatches": keyword_mismatches,
        },
        "call_sequence": {
            "ok": seq_ok,
            "port": port["call_sequence"],
            "expected": exp_seq,
        },
        "execute_add_coin": {
            "ok": exec_ok,
            **exec_info,
        },
    }


def read_text_exact(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def analyze_session_source(text: str) -> Dict[str, Any]:
    code = strip_cpp_comments(text)
    str_counts = {
        "CS_EVENT_010_00": len(re.findall(r'"CS_EVENT_010_00"', code)),
        "CS_Battle_Win": len(re.findall(r'"CS_Battle_Win"', code)),
    }
    tern_true_event = bool(re.search(r'\?\s*"CS_EVENT_010_00"\s*:\s*"CS_Battle_Win"', code))
    tern_true_battle = bool(re.search(r'\?\s*"CS_Battle_Win"\s*:\s*"CS_EVENT_010_00"', code))
    both_run_calls = bool(re.search(r'run_script\(\s*"CS_EVENT_010_00"', code)) and bool(
        re.search(r'run_script\(\s*"CS_Battle_Win"', code)
    )
    add_coin_sites: List[Dict[str, Any]] = []
    for m in re.finditer(r"(?:->|\.)\s*add_coin\s*\(([^)]*)\)", code):
        arg = m.group(1).strip()
        add_coin_sites.append({"line": line_of_offset(code, m.start()), "arg": arg})

    award_helper_defined = False
    award_helper_sites: List[Dict[str, Any]] = []
    m_fn = re.search(r"\bint\s+award_victory_coin\s*\([^)]*\)\s*\{", code)
    if m_fn:
        award_helper_defined = True
        open_idx = m_fn.end() - 1
        close_idx = find_matching_brace(code, open_idx)
        offsets = [m.start() for m in re.finditer(r"(?:->|\.)\s*add_coin\s*\(", code)]
        for site, off in zip(add_coin_sites, offsets):
            if open_idx < off < close_idx:
                award_helper_sites.append(site)
    award_lines = {s["line"] for s in award_helper_sites}
    non_award_sites = [s for s in add_coin_sites if s["line"] not in award_lines]
    negative_sites = [s for s in add_coin_sites if s["arg"].startswith("-")]
    non_award_non_negative = [
        s for s in non_award_sites if not s["arg"].startswith("-")
    ]
    polarity_fixed = tern_true_event and not tern_true_battle
    if polarity_fixed and len(award_helper_sites) == 1 and not non_award_non_negative:
        classification = "fixed_polarity_single_award_helper"
    elif polarity_fixed:
        classification = "fixed_polarity"
    elif both_run_calls:
        classification = "old_owner_both_scripts"
    else:
        classification = "unknown"
    return {
        "polarity_ternary_true_event_010": tern_true_event,
        "polarity_ternary_true_battle_win": tern_true_battle,
        "polarity_fixed": polarity_fixed,
        "both_script_run_calls": both_run_calls,
        "string_literal_counts": str_counts,
        "add_coin_call_sites": add_coin_sites,
        "award_helper_defined": award_helper_defined,
        "award_helper_add_coin_sites": award_helper_sites,
        "non_award_add_coin_sites": non_award_sites,
        "negative_charge_sites": negative_sites,
        "non_award_non_negative_sites": non_award_non_negative,
        "classification": classification,
    }


def analyze_scan_refs(obj: Dict[str, Any]) -> Dict[str, Any]:
    matches = sorted(obj.get("matches", []), key=lambda m: str(m.get("file")))
    token_files = {}
    for tok in SCAN_TOKEN_FILES:
        token_files[tok] = sorted(
            str(m.get("file")) for m in matches if tok in (m.get("matched_names") or [])
        )
    token_files_ok = all(token_files[t] == sorted(v) for t, v in SCAN_TOKEN_FILES.items())
    return {
        "schema": obj.get("schema"),
        "pattern": obj.get("pattern"),
        "packages_scanned": obj.get("packages_scanned"),
        "packages_failed": obj.get("packages_failed"),
        "matching_packages": obj.get("matching_packages"),
        "errors": obj.get("errors", []),
        "matched_files": sorted(str(m.get("file")) for m in matches),
        "token_files": token_files,
        "token_files_ok": token_files_ok,
    }


def analyze_exe(path: Optional[Path]) -> Dict[str, Any]:
    label = (
        "original-cache:PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
        "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    )
    if path is None or not path.exists():
        return {"present": False, "skipped": True, "label": label, "ok": None}
    data = path.read_bytes()
    size = len(data)
    sha = sha256_bytes(data)
    pe: Dict[str, Any] = {}
    try:
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        imgbase = struct.unpack_from("<Q", data, opt + 24)[0]
        rva = EXE_MARKFAMWON_VA - imgbase
        sec_off = opt + opt_size
        mark: Optional[Dict[str, Any]] = None
        for i in range(nsec):
            o = sec_off + i * 40
            name = data[o : o + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                fo = rawptr + (rva - vaddr)
                chunk = data[fo : fo + 0x100]
                prefix = bytes.fromhex(EXE_MARKFAMWON_PREFIX)
                mark = {
                    "va": hex(EXE_MARKFAMWON_VA),
                    "rva": hex(rva),
                    "section": name,
                    "section_vaddr": hex(vaddr),
                    "section_rawptr": hex(rawptr),
                    "file_offset": fo,
                    "first_32_bytes_hex": chunk[:32].hex(),
                    "prefix_matches": chunk[: len(prefix)].hex() == EXE_MARKFAMWON_PREFIX,
                    "pattern_contains": {
                        p: bytes.fromhex(p) in chunk for p in EXE_MARKFAMWON_PATTERNS
                    },
                }
                break
        pe = {
            "pe32plus": magic == 0x20B,
            "image_base": hex(imgbase),
            "mark_fam_won": mark,
        }
    except Exception as exc:  # pragma: no cover - malformed exe
        pe = {"error": str(exc)}
    counts: Dict[str, Any] = {}
    counts_ok = True
    for s, exp in EXE_STRING_COUNTS.items():
        obs = {"ascii": data.count(s.encode("ascii")), "utf16": data.count(s.encode("utf-16-le"))}
        ok = obs == exp
        counts[s] = {"expected": exp, "observed": obs, "ok": ok}
        counts_ok = counts_ok and ok
    mark = pe.get("mark_fam_won") if isinstance(pe, dict) else None
    mark_ok = bool(
        mark
        and mark.get("prefix_matches")
        and all(mark.get("pattern_contains", {}).values())
    )
    header_ok = sha == EXE_SHA256 and size == EXE_SIZE
    return {
        "present": True,
        "skipped": False,
        "label": label,
        "size": size,
        "sha256": sha,
        "size_ok": size == EXE_SIZE,
        "sha256_ok": sha == EXE_SHA256,
        "pe": pe,
        "mark_fam_won_bytes_ok": mark_ok,
        "string_counts": counts,
        "strings_ok": counts_ok,
        "ok": header_ok and mark_ok and counts_ok,
    }


def analyze_vm_and_story(vm_text: str, header_text: str, story_src_dir: Path) -> Dict[str, Any]:
    vm_code = strip_cpp_comments(vm_text)
    hdr_code = strip_cpp_comments(header_text)
    defaults: Dict[str, Any] = {}
    m = re.search(r"struct\s+BpExecutionContext\s*\{(.*?)\};", hdr_code, re.S)
    if m:
        for field in ("main_game_widget_count", "victory_coin_reward"):
            mm = re.search(r"\b" + field + r"\s*=\s*(-?\d+)\s*;", m.group(1))
            defaults[field] = int(mm.group(1)) if mm else None
    default_ctx_uses = len(
        re.findall(r"const\s+recovered::BpExecutionContext\s+context\s*;", vm_code)
    )
    ctx_overrides = re.findall(
        r"\bcontext\.(?:main_game_widget_count|victory_coin_reward|select_glass_guide_valid|"
        r"world_subsystem_available|game_instance_subsystem_available)\s*=",
        vm_code,
    )
    vm_add_coin_sites = [m.group(0) for m in re.finditer(r"(?:->|\.)\s*add_coin\s*\(", vm_code)]
    files = sorted(list(story_src_dir.glob("*.cpp")) + list(story_src_dir.glob("*.hpp")))
    sites: List[Dict[str, Any]] = []
    for f in files:
        c = strip_cpp_comments(read_text_exact(f))
        for mm in re.finditer(r"(?:->|\.)\s*add_coin\s*\(([^)]*)\)", c):
            sites.append(
                {"file": f.name, "line": line_of_offset(c, mm.start()), "arg": mm.group(1).strip()}
            )
    ok = bool(
        defaults.get("main_game_widget_count") == 0
        and defaults.get("victory_coin_reward") == 0
        and default_ctx_uses == 1
        and not ctx_overrides
        and not vm_add_coin_sites
        and not sites
    )
    return {
        "ok": ok,
        "execution_context_defaults": defaults,
        "vm_default_context_const_uses": default_ctx_uses,
        "vm_context_field_assignments": len(ctx_overrides),
        "vm_add_coin_call_sites": vm_add_coin_sites,
        "story_src_files_scanned": len(files),
        "story_src_add_coin_call_sites": sites,
        "bp_vm_effect": "events_only_default_reward_zero_no_progress_mutation",
    }


DECODED_AWARD_POS = {
    "CS_Battle_Draw": [26],
    "CS_Battle_Win": [26],
    "CS_EVENT_010_00": [8],
    "CS_EVENT_110_00": [40],
}
DECODED_AWARD_FINGERPRINTS = {
    "CS_Battle_Draw": 13834586750715580883,
    "CS_Battle_Win": 15521337690423348558,
    "CS_EVENT_010_00": 9881880876859785340,
    "CS_EVENT_110_00": 12380971892116244736,
}
DECODED_AWARD_REACHABLE = {
    "CS_Battle_Draw": True,
    "CS_Battle_Win": True,
    "CS_EVENT_010_00": True,
    "CS_EVENT_110_00": False,
}
DECODED_HIDE_POS = {
    "CS_Battle_Draw": [30],
    "CS_Battle_Win": [53],
    "CS_EVENT_010_00": [20, 41],
    "CS_Search_GetKey_Gold": [10],
    "CS_Search_GetKey_Silver": [10],
}
EXPECTED_ADDCOIN_STEPS = [182, 192, 203, 255, 310, 346, 400, 401, 26, 56, 106, 136, 177, 15, 25]
EXPECTED_ADDCOIN_CALLS = [
    "Execute",
    "GetAllWidgetsOfClass",
    "Array_Get",
    "Pop Coin UI",
    "Delay",
    "CalcVictoryCoinReward",
    "AddCoin",
    "FinishExecute",
]


def make_verdict(ok: bool, detail: str, **extra: Any) -> Dict[str, Any]:
    return {"status": "PASS" if ok else "FAIL", "detail": detail, **extra}


def build_verdicts(ctx: Dict[str, Any]) -> Dict[str, Any]:
    meta = ctx["probe_meta"]
    bust = ctx["bust"]
    add = ctx["addcoin"]
    dec = ctx["decoded"]
    port = ctx["port_conformance"]
    scan = ctx["scan_refs"]
    exe = ctx["exe"]
    vm = ctx["vm_story"]
    exe_present = bool(exe.get("present"))
    verdicts: Dict[str, Any] = {}

    probe_ok = bool(
        meta.get("schema") == "dgps4.state_probe/1"
        and meta.get("loaded_count") == 2
        and meta.get("requested_count") == 2
        and meta.get("failed_count") == 0
        and bust["ubergraph"]["stmt_count"] == 334
        and bust["ubergraph"]["script_expression_count"] == 334
        and add["ubergraph"]["stmt_count"] == 18
        and add["ubergraph"]["script_expression_count"] == 18
        and bust["ubergraph"]["ordered_ascending"]
        and add["ubergraph"]["ordered_ascending"]
        and bust["functions"]["entry_count"] == 26
        and add["functions"]["entry_count"] == 1
        and bust["functions"]["direct_body_functions"] == ["Add SpecialItems", "AddRewardByRandom"]
        and add["functions"]["direct_body_functions"] == []
    )
    verdicts["probe_integrity"] = make_verdict(
        probe_ok,
        "state_probe loaded 2/2 assets; BustBartender 334 stmts/26 entries; AddCoinBattleWin 18 stmts/1 entry",
    )

    reach_latent = bust["reachability_summary"]["functions_reaching_award_with_latent"]
    reach_sync = bust["reachability_summary"]["functions_reaching_award_without_latent"]
    award_only_popcoin = bool(
        bust["award_sites"]["calc_victory_coin_reward_pcs"] == [1596]
        and bust["award_sites"]["add_coin_pcs"] == [1646]
        and bust["award_sites"]["all_award_pcs_within_popcoin_body_range"]
        and bust["popcoin"]["reaches_award_with_latent"]
        and not bust["popcoin"]["reaches_award_without_latent"]
        and len(reach_latent) == 2
        and any(n.startswith("PopCoin") for n in reach_latent)
        and any(n.startswith("EventReceived_344672") for n in reach_latent)
        and reach_sync == []
        and bust["k2_activate_ability"]["reaches_award_pcs_with_latent"] == []
        and bust["k2_activate_ability"]["reaches_award_pcs_without_latent"] == []
    )
    verdicts["bust_bartender_award_only_in_popcoin"] = make_verdict(
        award_only_popcoin,
        "only method calls CalcVictoryCoinReward@1596 / AddCoin@1646; only PopCoin body + EventReceived_344672 (via call@5828) reach them with latency; K2_ActivateAbility reaches neither",
    )

    ssr = bust["callers"]["start_select_reward_item"]
    wis = bust["callers"]["wait_item_select"]
    sel = bust["event_received_344672"]["selected_wait_task"]
    exe_zero_ok = (not exe_present) or all(
        exe["string_counts"][s]["observed"] == {"ascii": 0, "utf16": 0}
        for s in ("Start Select Reward Item", "PopCoin", "Pop Coin UI", "Out Coin UI")
    )
    orphan_ok = bool(
        bust["popcoin"]["call_sites_pc"] == [5828]
        and bust["callers"]["entries_reaching_popcoin_call_pc_5828"]
        == ["EventReceived_344672E54150CD98197E418DAF8970EC"]
        and bust["event_received_344672"]["bind_delegate_pcs"] == [7422]
        and sel["wait_gameplay_event_pc"] == 7332
        and sel["tag"] == "Bacchus.Event.SkillItem.Selected"
        and sel["entries_reaching_wait_creation_pc"] == ["Start Select Reward Item", "Wait Item Select"]
        and sel["entries_reaching_bind_pc"] == ["Start Select Reward Item", "Wait Item Select"]
        and ssr["entry_pc"] == 7302
        and ssr["reaches_selected_wait_creation_pc"]
        and not ssr["reaches_award"]
        and ssr["refs"]["virtual_call_pcs"] == []
        and ssr["refs"]["local_final_call_pcs"] == []
        and ssr["refs"]["bind_delegate_pcs"] == []
        and ssr["refs"]["raw_text_pcs"] == []
        and wis["entry_pc"] == 8344
        and not wis["reaches_award"]
        and wis["refs"]["virtual_call_pcs"] == []
        and wis["refs"]["local_final_call_pcs"] == []
        and wis["refs"]["bind_delegate_pcs"] == []
        and wis["refs"]["raw_text_pcs"] == []
        and scan["schema"] == "dgps4.scan_refs/1"
        and scan["packages_scanned"] == 3672
        and scan["packages_failed"] == 0
        and scan["matching_packages"] == 19
        and scan["errors"] == []
        and scan["token_files_ok"]
        and exe_zero_ok
    )
    verdicts["popcoin_statically_orphaned"] = make_verdict(
        orphan_ok,
        "PopCoin called only @5828 <- EventReceived_344672 bound @7422 to SkillItem.Selected wait created @7332 inside uncalled Start Select Reward Item@7302 / Wait Item Select@8344; 0 refs in 3672 pkgs; 0 exe strings",
    )

    sw = bust["switch_value"]
    switch_ok = bool(
        sw["polarity_ok"]
        and sw["mark_fam_won"]["pcs"] == [4349]
        and sw["script_constants"]["cs_event_010_00"]["pcs"] == [4410]
        and sw["script_constants"]["cs_battle_win"]["pcs"] == [4429]
        and sw["run_script_async_pc"] == 4546
        and sw["index_term_var"] == "Temp_bool_Variable"
        and sw["true_script"] == "CS_EVENT_010_00"
        and sw["false_script"] == "CS_Battle_Win"
        and ((not exe_present) or exe.get("mark_fam_won_bytes_ok"))
    )
    verdicts["switchvalue_polarity_true_event010_false_battlewin"] = make_verdict(
        switch_ok,
        "MarkFamWon@4349 -> Temp_bool_Variable@4391 -> SwitchValue@4546: True->CS_EVENT_010_00@4410, False->CS_Battle_Win@4429 (RunScriptAsync@4546)",
    )

    callbacks_ok = bool(
        sw["callbacks_all_noop"]
        and sorted(sw["callbacks"].keys()) == sorted(
            [
                "OnStarted_9DDB310C496DD206FCBDC2B570A3F23B",
                "OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B",
                "OnAborted_9DDB310C496DD206FCBDC2B570A3F23B",
                "OnFailed_9DDB310C496DD206FCBDC2B570A3F23B",
            ]
        )
        and sw["callback_bind_pcs"] == [4670, 4734, 4798, 4862]
        and sw["activate_pc"] == 4926
        and sw["create_wb_coinflip_pc"] == 4963
    )
    verdicts["runscript_async_callbacks_noop"] = make_verdict(
        callbacks_ok,
        "OnStarted/OnCompleted/OnAborted/OnFailed @4239/4259/4279/4299 are LetObj+PopExecutionFlow no-ops; no Delay(3)/Out Coin UI/Turn.End/ChoiseSkillItem in callbacks; Activate@4926 then Create WB_CoinFlip@4963",
    )

    add_ok = bool(
        add["entry_pc"] == 182
        and add["delay"]
        and add["delay"]["pc"] == 346
        and add["delay"]["is_delay"]
        and abs(float(add["delay"]["seconds"]) - 0.5) < 1e-6
        and add["delay"]["skip_offset"] == 26
        and add["delay"]["uid"] == 1224517412
        and add["delay"]["execution_function"] == "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"
        and add["award_sites"]["calc_victory_coin_reward_pcs"] == [56]
        and add["award_sites"]["add_coin_pcs"] == [136]
        and add["award_sites"]["reachable_without_latent"] is False
        and add["award_sites"]["reachable_with_latent"] is True
        and add["expected_step_order"] == EXPECTED_ADDCOIN_STEPS
        and add["call_tokens_in_order"] == EXPECTED_ADDCOIN_CALLS
    )
    verdicts["add_coin_battle_win_latent_award"] = make_verdict(
        add_ok,
        "Execute@182 sync 182..401 schedules Delay@346(0.5, SkipOffset 26, uid 1224517412); latent 26->56 CalcVictoryCoinReward->106->136 AddCoin->177 Jump15->FinishExecute@15->25 Pop->401; award unreachable without latent edges",
    )

    ag = add["array_guard"]
    guard_ok = bool(
        ag["array_get_pc"] == 255
        and not ag["array_is_not_empty_guard"]
        and ag["unguarded_array_get"]
        and ag["array_is_not_empty_mention_pcs"] == []
        and ag["array_is_valid_index_mention_pcs"] == []
    )
    verdicts["add_coin_battle_win_unguarded_array_get"] = make_verdict(
        guard_ok,
        "Array_Get@255 on FoundWidgets has no Array_IsNotEmpty / Array_IsValidIndex guard",
    )

    award_by_script = {}
    for occ in dec["award_occurrences"]:
        award_by_script.setdefault(occ["script"], []).append(occ)
    award_pos_obs = {
        s: [o["root_positions"][0] for o in occs] if all(len(o["root_positions"]) == 1 for o in occs) else sorted(
            p for o in occs for p in o["root_positions"]
        )
        for s, occs in award_by_script.items()
    }
    fp_obs = {
        s: occs[0]["fingerprint_source_hash"] for s, occs in award_by_script.items()
    }
    reach_obs = {
        s: all(o["root_reachable_from_0"] for o in occs) for s, occs in award_by_script.items()
    }
    skipped_obs = {
        s: [j for o in occs for j in o["skipped_by_root_jump"]] for s, occs in award_by_script.items()
    }
    fam_if_ok = True
    for occ in dec["award_occurrences"]:
        if occ["script"] in ("CS_Battle_Win", "CS_EVENT_010_00"):
            pi = occ.get("preceding_if")
            if not (
                pi
                and "BCS_ChobiCondition_FamOverkill" in pi["conditions"]
                and "BCS_ChobiCondition_FamOverkill_0" in pi["condition_ref_names"]
                and any("ShowOverkillBonus" in c for c in pi["then_commands"])
                and any("TiltBoard" in c for c in pi["then_commands"])
                and occ["nested_refs"] == []
            ):
                fam_if_ok = False
    decoded_award_ok = bool(
        dec["schema"] == "dgps4.event_script_decoded/1"
        and dec["asset_count"] == 126
        and dec["total_exports"] == 6547
        and dec["errors"] == []
        and dec["integrity"]["all_root_refs_resolve"]
        and dec["award_occurrences_total"] == 4
        and dec["award_command_exports_total"] == 4
        and dec["award_all_root_direct"]
        and award_pos_obs == DECODED_AWARD_POS
        and fp_obs == DECODED_AWARD_FINGERPRINTS
        and reach_obs == DECODED_AWARD_REACHABLE
        and skipped_obs["CS_Battle_Draw"] == []
        and skipped_obs["CS_Battle_Win"] == []
        and skipped_obs["CS_EVENT_010_00"] == []
        and len(skipped_obs["CS_EVENT_110_00"]) == 1
        and skipped_obs["CS_EVENT_110_00"][0]["root_pos"] == 22
        and skipped_obs["CS_EVENT_110_00"][0]["target_index"] == 48
        and fam_if_ok
    )
    verdicts["decoded_award_occurrences_4_root_direct"] = make_verdict(
        decoded_award_ok,
        "AddCoinBattleWin in 4 scripts (Draw@26, Win@26, EVENT_010@8, EVENT_110@40), all direct root commands; Win/EVENT_010 FamOverkill If only wraps TiltBoard+ShowOverkillBonus; EVENT_110 award skipped by Jump@22->48",
    )

    hide_by_script: Dict[str, List[int]] = {}
    for occ in dec["hide_occurrences"]:
        hide_by_script.setdefault(occ["script"], []).extend(occ["root_positions"])
    hide_obs = {s: sorted(ps) for s, ps in sorted(hide_by_script.items())}
    decoded_hide_ok = bool(
        dec["hide_occurrences_total"] == 6
        and dec["hide_command_exports_total"] == 6
        and dec["hide_all_root_direct"]
        and hide_obs == DECODED_HIDE_POS
    )
    verdicts["decoded_hide_coin_ui_occurrences_6"] = make_verdict(
        decoded_hide_ok,
        "HideCoinUI root commands: Draw@30, Win@53, EVENT_010@20,41, GetKey_Gold@10, GetKey_Silver@10 (6 total, all root-direct)",
    )

    port_ok = bool(
        port["ok"]
        and port["fields_checked"] == 19
        and port["fields_ok_count"] == 19
        and port["mismatches"] == []
        and port["steps"]["ok"]
        and port["steps"]["port_count"] == 15
        and port["call_sequence"]["ok"]
        and port["execute_add_coin"]["ok"]
    )
    verdicts["port_add_coin_battle_win_conformance"] = make_verdict(
        port_ok,
        "make_add_coin_battle_win(): 19/19 fields, 15/15 steps (pc order + latent flags + keywords), call_sequence, execute_add_coin flags match original",
        fields_ok=f'{port["fields_ok_count"]}/{port["fields_checked"]}',
        mismatches=port["mismatches"],
    )

    verdicts["port_bp_award_no_progress_mutation"] = make_verdict(
        vm["ok"],
        "execute_add_coin() only sets coin_balance_delta/events; vm.cpp const default BpExecutionContext has reward=0/widget_count=0; 0 add_coin call sites in src/story/src",
    )

    if exe_present:
        verdicts["exe_markfamwon_and_strings"] = make_verdict(
            bool(exe.get("ok")),
            "exe sha256/size match; MarkFamWon impl prefix+patterns match @VA 0x144e0d530; startup strings absent / core names 1 ASCII each",
        )
    else:
        verdicts["exe_markfamwon_and_strings"] = {
            "status": "SKIP",
            "detail": "original exe not present; byte/string checks skipped",
        }

    verdicts["runtime_executed_path"] = {
        "status": "UNRESOLVED_STATIC_BLOCKED_RUNTIME",
        "detail": "static wiring proves RunScriptAsync->CS_EVENT_010_00/CS_Battle_Win->AddCoinBattleWin latent award is the only wired award path and PopCoin is statically orphaned; live original capture / PS4 console remains BLOCKED (B_RUNTIME_CAPTURE)",
    }
    return verdicts


def build_evidence(cfg: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    probe = load_json(cfg["probe_path"])
    scan_obj = load_json(cfg["scan_refs_path"])
    decoded_obj = load_json(cfg["decoded_path"])
    handlers_text = read_text_exact(cfg["handlers_path"])
    vm_text = read_text_exact(cfg["vm_path"])
    header_text = read_text_exact(cfg["header_path"])
    session_text = read_text_exact(cfg["session_source_path"])

    meta = probe_metadata(probe)
    bust = analyze_bust_bartender(find_asset(probe, BUST_SUFFIX))
    addcoin = analyze_add_coin_battle_win(find_asset(probe, ADDCOIN_SUFFIX))
    decoded = analyze_decoded_scripts(decoded_obj)
    port_parsed = parse_port_handlers(handlers_text)
    conformance = check_port_conformance(port_parsed, addcoin)
    scan = analyze_scan_refs(scan_obj)
    exe = analyze_exe(cfg["exe_path"] if not cfg.get("skip_exe") else None)
    vm_story = analyze_vm_and_story(vm_text, header_text, cfg["story_src_dir"])
    session = analyze_session_source(session_text)

    ctx = {
        "probe_meta": meta,
        "bust": bust,
        "addcoin": addcoin,
        "decoded": decoded,
        "port_conformance": conformance,
        "scan_refs": scan,
        "exe": exe,
        "vm_story": vm_story,
        "session_source": session,
    }
    verdicts = build_verdicts(ctx)

    sources = {
        "probe": {
            "label": cfg["labels"]["probe"],
            "sha256": sha256_file(cfg["probe_path"]),
            "bytes": cfg["probe_path"].stat().st_size,
        },
        "scan_refs": {
            "label": cfg["labels"]["scan_refs"],
            "sha256": sha256_file(cfg["scan_refs_path"]),
            "bytes": cfg["scan_refs_path"].stat().st_size,
        },
        "decoded": {
            "label": cfg["labels"]["decoded"],
            "sha256": sha256_file(cfg["decoded_path"]),
            "bytes": cfg["decoded_path"].stat().st_size,
        },
        "handlers": {
            "label": cfg["labels"]["handlers"],
            "sha256": sha256_file(cfg["handlers_path"]),
            "bytes": cfg["handlers_path"].stat().st_size,
        },
        "vm": {
            "label": cfg["labels"]["vm"],
            "sha256": sha256_file(cfg["vm_path"]),
            "bytes": cfg["vm_path"].stat().st_size,
        },
        "header": {
            "label": cfg["labels"]["header"],
            "sha256": sha256_file(cfg["header_path"]),
            "bytes": cfg["header_path"].stat().st_size,
        },
        "session_source": {
            "label": cfg["labels"]["session_source"],
            "sha256": sha256_file(cfg["session_source_path"]),
            "bytes": cfg["session_source_path"].stat().st_size,
        },
    }

    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL_REL,
        "sources": sources,
        "probe_meta": meta,
        "original_bust_bartender": bust,
        "original_add_coin_battle_win": addcoin,
        "decoded_scripts": decoded,
        "scan_refs": scan,
        "exe": exe,
        "vm_and_story": vm_story,
        "port": {"parsed": port_parsed, "conformance": conformance},
        "session_source": {
            "label": cfg["labels"]["session_source"],
            "sha256": sources["session_source"]["sha256"],
            **session,
        },
        "findings": {
            "static_wired_award_path": (
                "K2_ActivateAbility@6087 JumpIfNot bIsRecoverCoinFlip@6117 -> Bust@6168/entry6909 -> "
                "MarkFamWon@4349 -> SwitchValue@4546 (True->CS_EVENT_010_00@4410, False->CS_Battle_Win@4429) -> "
                "RunScriptAsync@4546/Activate@4926 -> decoded AddCoinBattleWin root command -> "
                "Delay@346(0.5, SkipOffset 26) latent -> CalcVictoryCoinReward@56 -> AddCoin@136 -> FinishExecute@15"
            ),
            "statically_orphaned_popcoin_path": (
                "PopCoin(entry8364) reaches CalcVictoryCoinReward@1596 / AddCoin@1646 only via "
                "Delay@8518(0.5, SkipOffset 1536), but PopCoin is called only from EventReceived_344672@5828; "
                "EventReceived_344672 is bound only @7422 to the Bacchus.Event.SkillItem.Selected wait created @7332 "
                "in Start Select Reward Item@7302 and Wait Item Select@8344, both with zero callers/binders; "
                "0 external package refs (3672 scanned), 0 exe strings"
            ),
            "runtime_execution_of_which_path": (
                "BLOCKED (B_RUNTIME_CAPTURE): no live original runtime trace or PS4 console capture; "
                "static proof only"
            ),
        },
        "verdicts": verdicts,
    }
    failed = [k for k, v in verdicts.items() if v.get("status") == "FAIL"]
    evidence["checks_pass"] = not failed
    evidence["failed_verdicts"] = failed
    digest = evidence_digest(evidence)
    evidence["evidence_digest"] = digest
    markdown = render_markdown(evidence)
    return evidence, markdown


def fmt_list(values: Any) -> str:
    if values is None:
        return "-"
    if isinstance(values, (list, tuple)):
        return "[" + ", ".join(str(v) for v in values) + "]"
    return str(values)


def render_markdown(ev: Dict[str, Any]) -> str:
    bust = ev["original_bust_bartender"]
    add = ev["original_add_coin_battle_win"]
    dec = ev["decoded_scripts"]
    port = ev["port"]["conformance"]
    vm = ev["vm_and_story"]
    scan = ev["scan_refs"]
    exe = ev["exe"]
    sess = ev["session_source"]
    sw = bust["switch_value"]
    lines: List[str] = []
    lines.append("# fix12 agent-15 round 2 — T26/F2 award-path audit (original Kismet vs port)")
    lines.append("")
    lines.append(f"- Schema: `{ev['schema']}`")
    lines.append(f"- Tool: `{ev['tool']}`")
    lines.append(f"- Evidence digest: `{ev['evidence_digest']}`")
    lines.append(f"- Checks pass: `{ev['checks_pass']}` (failed: {fmt_list(ev['failed_verdicts'])})")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append("| Input | Path label | SHA-256 | Bytes |")
    lines.append("|---|---|---|---|")
    for key in ("probe", "scan_refs", "decoded", "handlers", "vm", "header", "session_source"):
        s = ev["sources"][key]
        lines.append(f"| {key} | `{s['label']}` | `{s['sha256']}` | {s['bytes']} |")
    if exe.get("present"):
        lines.append(
            f"| exe | `{exe['label']}` | `{exe['sha256']}` | {exe['size']} |"
        )
    else:
        lines.append(f"| exe | `{exe.get('label', 'exe')}` | skipped (not present) | - |")
    lines.append("")
    lines.append("## Verdicts")
    lines.append("")
    lines.append("| Verdict | Status | Detail |")
    lines.append("|---|---|---|")
    for key, v in ev["verdicts"].items():
        lines.append(f"| `{key}` | **{v.get('status')}** | {v.get('detail', '')} |")
    lines.append("")
    lines.append("## Original BustBartender Kismet (`GA_MainGameState_BustBartender.uasset`)")
    lines.append("")
    ub = bust["ubergraph"]
    lines.append(
        f"- Ubergraph `{ub['name']}`: {ub['stmt_count']} statements (declared {ub['script_expression_count']}), "
        f"PCs {ub['first_pc']}..{ub['last_pc']}, prologue return PC {ub['base_return_pc']}."
    )
    lines.append(
        f"- Entry stubs: {bust['functions']['entry_count']}; direct-body functions: "
        f"{fmt_list(bust['functions']['direct_body_functions'])}."
    )
    lines.append(
        f"- Award method sites: `CalcVictoryCoinReward` at {fmt_list(bust['award_sites']['calc_victory_coin_reward_pcs'])}, "
        f"`AddCoin` at {fmt_list(bust['award_sites']['add_coin_pcs'])} (both in PopCoin latent body 1536..1687)."
    )
    lines.append(
        f"- Function bodies reaching award WITH latent edges: {fmt_list(bust['reachability_summary']['functions_reaching_award_with_latent'])}; "
        f"WITHOUT latent edges: {fmt_list(bust['reachability_summary']['functions_reaching_award_without_latent'])}."
    )
    lines.append("")
    lines.append("### PopCoin / Start Select Reward Item")
    lines.append("")
    pop = bust["popcoin"]
    lines.append(
        f"- PopCoin entry {pop['entry_pc']}; body reset={pop['body_pcs']['reset_found_widgets']} -> "
        f"GetAllWidgetsOfClass={pop['body_pcs']['get_all_widgets']} -> Array_Get={pop['body_pcs']['array_get_item0']} -> "
        f"Pop Coin UI={pop['body_pcs']['pop_coin_ui_call']} -> Delay={pop['body_pcs']['delay_0_5']} "
        f"({pop['delay']['seconds']}s, SkipOffset {pop['delay']['skip_offset']}, uid {pop['delay']['uid']}) -> "
        f"PopExecutionFlow={pop['body_pcs']['pop_execution_flow']} -> Return={pop['body_pcs']['return']}."
    )
    lines.append(
        f"- PopCoin latent resume PC {pop['latent_resume_pc']} reaches award {fmt_list(pop['award_pcs'])}; "
        f"Delay(3.0)@1687 SkipOffset 1367 -> Out Coin UI@1485 -> OnPressedAccept@1521 -> Pop@1535."
    )
    lines.append(f"- PopCoin call sites: {fmt_list(pop['call_sites_pc'])} (count {pop['call_site_count_in_asset']}).")
    evd = bust["event_received_344672"]
    lines.append(
        f"- EventReceived_344672 entry {evd['entry_pc']}, Binds {fmt_list(evd['bind_delegate_pcs'])}, "
        f"reaches PopCoin call 5828={evd['reaches_popcoin_call_pc'] is not None}, reaches award with latent {fmt_list(evd['reachable_award_pcs_with_latent'])}; "
        f"witness to 5828: {fmt_list(evd['witness_to_5828'])}."
    )
    sel = evd["selected_wait_task"]
    lines.append(
        f"- Selected wait: WaitGameplayEvent@{sel['wait_gameplay_event_pc']} tag `{sel['tag']}`, "
        f"BindDelegate@{fmt_list(sel['bind_delegate_pcs'])}, ReadyForActivation@7486; "
        f"wait creation reached only from {fmt_list(sel['entries_reaching_wait_creation_pc'])}."
    )
    for key in ("start_select_reward_item", "wait_item_select"):
        c = bust["callers"][key]
        refs = c["refs"]
        lines.append(
            f"- `{key}`: entry {c['entry_pc']}, virtual calls {fmt_list(refs['virtual_call_pcs'])}, "
            f"local-final calls {fmt_list(refs['local_final_call_pcs'])}, binds {fmt_list(refs['bind_delegate_pcs'])}, "
            f"raw text pcs {fmt_list(refs['raw_text_pcs'])}; reaches 7332={c['reaches_selected_wait_creation_pc']}, "
            f"reaches award={c['reaches_award']}."
        )
    lines.append(
        f"- scan-refs: {scan['packages_scanned']} packages scanned, failed {scan['packages_failed']}, "
        f"matches {scan['matching_packages']}; `Start Select Reward Item` files {fmt_list(scan['token_files']['Start Select Reward Item'])}; "
        f"`PopCoin` files {fmt_list(scan['token_files']['PopCoin'])}."
    )
    lines.append("")
    lines.append("### MarkFamWon / SwitchValue polarity and RunScriptAsync")
    lines.append("")
    lines.append(
        f"- MarkFamWon call @{sw['mark_fam_won']['pc']} (result `CallFunc_MarkFamWon_ReturnValue`), "
        f"temp copy @{fmt_list(sw['temp_bool_copy_pcs'])}; CS_EVENT_010_00 const @{fmt_list(sw['script_constants']['cs_event_010_00']['pcs'])}, "
        f"CS_Battle_Win const @{fmt_list(sw['script_constants']['cs_battle_win']['pcs'])}."
    )
    lines.append(
        f"- RunScriptAsync @{sw['run_script_async_pc']} SwitchValue IndexTerm=`{sw['index_term_var']}`: "
        f"True -> `{sw['true_script']}`, False -> `{sw['false_script']}` (polarity_ok={sw['polarity_ok']})."
    )
    for name, cb in sorted(sw["callbacks"].items()):
        lines.append(
            f"- Callback `{name}` entry {cb['entry_pc']}: pcs {fmt_list(cb['region_pcs'])}, ops {fmt_list(cb['region_ops'])}, noop={cb['noop']}."
        )
    lines.append(
        f"- Activate @{sw['activate_pc']}, Create WB_CoinFlip @{sw['create_wb_coinflip_pc']}, "
        f"AddToViewport @{sw['add_to_viewport_pc']} (no PopCoin/Delay3/Turn.End/ChoiseSkillItem in this block)."
    )
    lines.append("")
    lines.append("### AddCoinBattleWin original Kismet (`BP_ChobiCommand_AddCoinBattleWin.uasset`)")
    lines.append("")
    lines.append(
        f"- Execute @{add['entry_pc']} (ubergraph {add['ubergraph']['stmt_count']} stmts, prologue return {add['ubergraph']['base_return_pc']}). "
        f"Sync path {fmt_list(add['sync_path'])}; latent-only pcs {fmt_list(add['latent_only_pcs'])}."
    )
    lines.append(
        f"- Delay @{add['delay']['pc']}: {add['delay']['seconds']}s, SkipOffset {add['delay']['skip_offset']}, "
        f"uid {add['delay']['uid']}, function `{add['delay']['execution_function']}`."
    )
    lines.append(
        f"- Award sites: CalcVictoryCoinReward {fmt_list(add['award_sites']['calc_victory_coin_reward_pcs'])}, "
        f"AddCoin {fmt_list(add['award_sites']['add_coin_pcs'])}; reachable without latent="
        f"{add['award_sites']['reachable_without_latent']}, with latent={add['award_sites']['reachable_with_latent']}."
    )
    lines.append(
        f"- Widget `{add['widget']['widget_class']}` via GetAllWidgetsOfClass@{add['widget']['get_all_widgets_pc']}, "
        f"Array_Get@{add['widget']['array_get_pc']} unguarded={add['array_guard']['unguarded_array_get']}, "
        f"call `{add['widget']['widget_call_name']}` -> {add['widget']['widget_action_enum']} @{add['widget']['widget_call_pc']}."
    )
    lines.append(f"- Call tokens in order: {fmt_list(add['call_tokens_in_order'])}.")
    lines.append("")
    lines.append("## Decoded event-script inventory (`event_scripts_decoded.json`)")
    lines.append("")
    lines.append(
        f"- Assets {dec['asset_count']}, exports {dec['total_exports']}, errors {len(dec['errors'])}; "
        f"root refs checked {dec['integrity']['root_command_refs_checked']}, issues {dec['integrity']['root_command_ref_issue_count']}."
    )
    lines.append("")
    lines.append("| Award script | Root pos | Root cmds | Fingerprint | Preceding If | Skipped by jump | Root reachable |")
    lines.append("|---|---|---|---|---|---|---|")
    for occ in dec["award_occurrences"]:
        pi = occ.get("preceding_if")
        if_txt = (
            f"@{pi['root_pos']} {fmt_list(pi['conditions'])} then {fmt_list(pi['then_commands'])}"
            if pi
            else "-"
        )
        sk = [f"@{j['root_pos']}->{j['target_index']}" for j in occ["skipped_by_root_jump"]]
        lines.append(
            f"| {occ['script']} | {fmt_list(occ['root_positions'])} | {occ['root_command_count']} | "
            f"{occ['fingerprint_source_hash']} | {if_txt} | {fmt_list(sk)} | {occ['root_reachable_from_0']} |"
        )
    lines.append("")
    lines.append("| HideCoinUI script | Root pos |")
    lines.append("|---|---|")
    hide_by: Dict[str, List[int]] = {}
    for occ in dec["hide_occurrences"]:
        hide_by.setdefault(occ["script"], []).extend(occ["root_positions"])
    for s in sorted(hide_by):
        lines.append(f"| {s} | {fmt_list(sorted(hide_by[s]))} |")
    lines.append("")
    lines.append("## Port conformance (`src/story/src/recovered_core_handlers.cpp`)")
    lines.append("")
    lines.append(
        f"- `make_add_coin_battle_win()`: ok={port['ok']}, fields {port['fields_ok_count']}/{port['fields_checked']}, "
        f"steps ok={port['steps']['ok']} ({port['steps']['port_count']}/{port['steps']['expected_count']}), "
        f"call_sequence ok={port['call_sequence']['ok']}, execute_add_coin ok={port['execute_add_coin']['ok']}."
    )
    for field, res in port["field_results"].items():
        if not res["ok"]:
            lines.append(f"  - MISMATCH `{field}`: port={res['port']} expected={res['expected']}")
    if port["steps"]["keyword_mismatches"]:
        lines.append(f"  - Step keyword mismatches: {port['steps']['keyword_mismatches']}")
    if port["steps"]["latent_mismatches"]:
        lines.append(f"  - Step latent mismatches: {port['steps']['latent_mismatches']}")
    lines.append(
        f"- VM/story: `execute_add_coin` only sets coin_balance_delta/events; `BpExecutionContext` defaults "
        f"{vm['execution_context_defaults']}; story add_coin call sites {len(vm['story_src_add_coin_call_sites'])} "
        f"across {vm['story_src_files_scanned']} files (`ok={vm['ok']}`)."
    )
    lines.append("")
    lines.append("## Original exe byte/string check")
    lines.append("")
    if exe.get("present"):
        mark = exe["pe"].get("mark_fam_won") or {}
        lines.append(
            f"- sha256 `{exe['sha256']}` size {exe['size']} (ok={exe['sha256_ok'] and exe['size_ok']}); "
            f"MarkFamWon VA {mark.get('va')} section `{mark.get('section')}` file offset {mark.get('file_offset')} "
            f"prefix_ok={mark.get('prefix_matches')} patterns={mark.get('pattern_contains')}."
        )
        for s, res in exe["string_counts"].items():
            lines.append(
                f"- String `{s}`: observed ascii={res['observed']['ascii']} utf16={res['observed']['utf16']} "
                f"(expected {res['expected']['ascii']}/{res['expected']['utf16']})."
            )
    else:
        lines.append("- Original exe not present; skipped.")
    lines.append("")
    lines.append("## Session source (current branch context)")
    lines.append("")
    lines.append(
        f"- `{sess['label']}` sha256 `{sess['sha256']}` classification `{sess['classification']}`: "
        f"polarity_fixed={sess['polarity_fixed']}, both_script_run_calls={sess['both_script_run_calls']}, "
        f"add_coin sites={sess['add_coin_call_sites']}, award helper sites={sess['award_helper_add_coin_sites']}."
    )
    lines.append("")
    lines.append("## Runtime status")
    lines.append("")
    lines.append(
        "- **UNRESOLVED_STATIC_BLOCKED_RUNTIME**: static wiring proves the script-command award path is the only wired "
        "award path and PopCoin is statically orphaned; live original runtime capture / PS4 console remains BLOCKED (B_RUNTIME_CAPTURE)."
    )
    lines.append("")
    return "\n".join(lines)


def resolve_input(arg: str) -> Path:
    p = Path(arg)
    if p.is_absolute():
        return p
    cwd_p = Path.cwd() / p
    if cwd_p.exists():
        return cwd_p
    return REPO / p


def label_for(arg: str) -> str:
    p = Path(arg)
    return p.name if p.is_absolute() else p.as_posix()


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probe", default=DEFAULT_PROBE)
    ap.add_argument("--scan-refs", default=DEFAULT_SCAN_REFS)
    ap.add_argument("--decoded", default=DEFAULT_DECODED)
    ap.add_argument("--handlers", default=DEFAULT_HANDLERS)
    ap.add_argument("--vm", default=DEFAULT_VM)
    ap.add_argument("--header", default=DEFAULT_HEADER)
    ap.add_argument("--story-src", default=DEFAULT_STORY_SRC)
    ap.add_argument("--session-source", default=DEFAULT_SESSION_SOURCE)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--skip-exe", action="store_true")
    ap.add_argument("--out", default="reports/evidence/fix12/agent15/t26_award_paths.json")
    ap.add_argument("--markdown", default="reports/evidence/fix12/agent15/t26_award_paths.md")
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    exe_path: Optional[Path] = None
    if not args.skip_exe:
        exe_candidate = Path(args.exe)
        if not exe_candidate.is_absolute():
            exe_candidate = resolve_input(args.exe)
        exe_path = exe_candidate
    cfg = {
        "probe_path": resolve_input(args.probe),
        "scan_refs_path": resolve_input(args.scan_refs),
        "decoded_path": resolve_input(args.decoded),
        "handlers_path": resolve_input(args.handlers),
        "vm_path": resolve_input(args.vm),
        "header_path": resolve_input(args.header),
        "story_src_dir": resolve_input(args.story_src),
        "session_source_path": resolve_input(args.session_source),
        "exe_path": exe_path,
        "skip_exe": bool(args.skip_exe),
        "labels": {
            "probe": label_for(args.probe),
            "scan_refs": label_for(args.scan_refs),
            "decoded": label_for(args.decoded),
            "handlers": label_for(args.handlers),
            "vm": label_for(args.vm),
            "header": label_for(args.header),
            "session_source": label_for(args.session_source),
        },
    }
    evidence, markdown = build_evidence(cfg)
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = Path.cwd() / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
        encoding="utf-8",
    )
    md_path = Path(args.markdown)
    if not md_path.is_absolute():
        md_path = Path.cwd() / md_path
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown, encoding="utf-8")
    passed = sum(1 for v in evidence["verdicts"].values() if v.get("status") == "PASS")
    total = len(evidence["verdicts"])
    exe_state = "verified" if evidence["exe"].get("present") else "skipped"
    print(
        f"t26_award_paths: {'PASS' if evidence['checks_pass'] else 'FAIL'} "
        f"verdicts={passed}/{total} failed={evidence['failed_verdicts']} "
        f"port_mismatches={len(evidence['port']['conformance']['mismatches'])} "
        f"decoded_award={evidence['decoded_scripts']['award_occurrences_total']} "
        f"exe={exe_state} evidence_digest={evidence['evidence_digest']}"
    )
    return 0 if evidence["checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

