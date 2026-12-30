#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 helper (agent-56) acceptance gate for the wave-5 bar rules / state machine replacement.

Standard-library only, deterministic, offline. It compares the recovered source-of-truth
JSON contracts with the committed C++/generated artifacts:

  p05 session controller
    * baseline counts and statuses in analysis/gameplay/bar_state_machine_recovered.json
    * state_specs() parity (22 states) against the p05 recovered JSON
    * transition_specs() identity, endpoints, endpoints indices and statuses (42 rows)
    * p05 recovered guard-token presence in the 12 reclassified rows
    * removal of the 6 recovered branch policy hooks from SessionPolicies / code
    * T24 SearchModeService::start(false, false) call-site parity

  p04 typed bar rules data + model invariants
    * embedded source hashes in src/gameplay/bar_rules_data.inc
    * 9 typed DA_SkillItemV2 rank maps -> generated SkillItemDef effects (50 effects)
    * referenced_skill_items union parity and units extra-finding cross-check
    * RuleHooks fields / hook_registry() / unresolved_mechanics() / units status invariants
    * stale ResetFamRuleGauge address check in src/gameplay/bar_rules.cpp

No files are written. Exit 0 when every check passes, 1 when any check fails, 2 on usage error.
This is a static contract gate: it does not execute the game, emulator, or C++ tests, and it does
not prove the four open p05 blockers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p15.agent56_acceptance_gate/1"
AGENT = "agent-56"
TASK = "p15"

P05_JSON_REL = "analysis/gameplay/bar_state_machine_recovered.json"
SESSION_CPP_REL = "src/gameplay/main_game_session.cpp"
SESSION_H_REL = "src/gameplay/main_game_session.h"
INC_REL = "src/gameplay/bar_rules_data.inc"
BLUEPRINTS_REL = "analysis/gameplay/bar_rules_blueprints.json"
UNITS_REL = "tools/gameplay/bar_rules_units.json"
BAR_CPP_REL = "src/gameplay/bar_rules.cpp"
BAR_H_REL = "src/gameplay/bar_rules.h"

EXPECTED_P05 = {
    "schema": "dgps4.gameplay.bar_state_machine_recovered/1",
    "states": 22,
    "transitions": 42,
    "trace_vectors": 46,
    "questions": 8,
    "blockers": 4,
    "status_counts": {
        "confirmed": 40,
        "blocked_reclassified": 1,
        "confirmed_dev_path": 1,
    },
    "resolved_questions": 7,
    "partial_questions": 1,
    "blocker_ids": [
        "B-Q3-EXTERNAL-CALLERS",
        "B-T29-BLUEPRINT-ENDING-TRIGGER",
        "B-UFS-STARTSEARCHMODE-COMMAND",
        "B-HELPER-SYMBOLS",
    ],
}

# Exact p05 status -> acceptable C++ confidence/status token rules are implemented in
# status_conforms(). The legacy enum had only Confirmed / ConfirmedCallHypothesizedCondition /
# Hypothesized; the gate accepts an owner extension or documented partial/blocked/dev token.

# Six SessionPolicies hooks whose decision branches p05 fully recovered (agent-15 audit).
REMOVED_POLICIES = [
    "should_launch_cheer",          # T10 unconditional after WaitDelay(0.2)
    "player_glass_reselect",        # T06 Twice.Player tag branch
    "both_glass_selected",          # T07/T08 Twice.Fam/Skip.Player/IsSelectedByPlayerAndBartender
    "coin_flip_bartender_first",    # T19 RandResult<4 / FixResult.Front switch
    "bust_player_decision",         # T23/T24/T25 LP==0 + CoinFlipResult branches
    "start_game_phase",             # Q1/G09 native StartGamePhase -> OnStartGamePhase -> Start
]

# Two host seams that are not resolved by p05 itself (G10 GetRetryOpenLevelOptions,
# U16 ResolveRetryButtonText). They are reported as advisory until the owner removes
# or renames them. T12/T13 were folded from the agent-36 Kismet decode and
# IsFamRuleGaugeFull native body, so those two seams were removed from SessionPolicies.
BLOCKED_POLICY_SEAMS = [
    "retry_open_level_options",
    "retry_text_override_key",
]

# Recovered p05 guard/action tokens that must appear in the 12 reclassified transition rows.
# Matching is whitespace-insensitive and case-insensitive.
RECLASSIFIED_ROW_TOKENS = {
    "T06": ["Twice.Player", "Skip.Player", "Level=1"],
    "T08": ["Twice.Fam", "Skip.Player", "IsSelectedByPlayerAndBartender"],
    "T10": ["0.2", "Cheer"],
    "T12": ["IsFamRuleGaugeFull", "ForceSuggest", "ResetFamRuleGauge"],
    "T19": ["RandResult", "SelectGlassBartender_C"],
    "T23": ["GetLP", "EqualEqual_IntInt", "CS_EVENT_020_00"],
    "T24": ["GetLP", "EqualEqual_IntInt", "Start(false,false)", "CS_Battle_Lose"],
    "T25": ["CS_Battle_Lose", "Shuffle(false)", "Turn.End", "ChoiseSkillItem_C"],
    "T27": ["CS_Battle_Draw", "RestartMainGame", "StartGamePhase", "GA_MainGameState_Start"],
    "T29": [
        "B-T29-BLUEPRINT-ENDING-TRIGGER",
        "AchieveEnding",
        "ShowEnding",
        "HideEnding",
    ],
    "G09": ["0x144dd6b90", "OnStartGamePhase", "FinishedOpening"],
    "G13": ["DevelopmentBuild", "Temp_bool_IsClosed", "LoadAsset", "InpActEvt_Two"],
}

TYPED_CLASSES = {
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
}

EXPECTED_TYPED_SKILLS = [f"DA_SkillItemV2_{i:04d}" for i in range(1, 10)]
EXPECTED_UNIT_STATUS_COUNTS = {"resolved": 8, "partial": 14, "blocked": 2}
RECOVERED_RESET_VA = "0x144df5cd0"
STALE_RESET_VA = "0x144e106f0"
EXPECTED_ACTIVE_HOOKS = 9
EXPECTED_REMOVED_HOOKS = 6
EXPECTED_UNRESOLVED = 16

STATE_PHASE_MAP = {
    "main_game_entry": "MainGameEntry",
    "main_game_turn": "MainGameTurn",
    "main_game_reward": "MainGameReward",
    "main_game_first_round": "MainGameFirstRound",
    "main_game_result": "MainGameResult",
    "game_over": "GameOver",
    "ending": "Ending",
}


class GateParseError(RuntimeError):
    """Raised when a source artifact no longer has the shape this gate parses."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def rel(root: Path, rel_path: str) -> Path:
    return root / rel_path


def norm_ws_lower(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def add_check(
    checks: List[dict],
    check_id: str,
    ok: bool,
    detail: str,
    failures: Optional[Sequence[str]] = None,
    meta: Optional[dict] = None,
) -> None:
    item = {
        "id": check_id,
        "status": "PASS" if ok else "FAIL",
        "detail": detail,
        "failures": list(failures or []),
    }
    if meta:
        item["meta"] = meta
    checks.append(item)


# ---------------------------------------------------------------------------
# C++ text scanning / row parsing
# ---------------------------------------------------------------------------


def strip_cpp_comments(text: str) -> str:
    """Replace // and /* */ comments with spaces, preserving line numbers and literals."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j == -1:
                out.append(" " * (n - i))
                break
            out.append(" " * (j - i))
            i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j == -1:
                j = n - 2
            seg = text[i : j + 2]
            out.append("".join("\n" if ch == "\n" else " " for ch in seg))
            i = j + 2
        elif c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        elif c == "'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "'":
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def strip_cpp_strings_and_comments(text: str) -> str:
    """Replace comments and string/char literal bodies so code scans ignore trace text."""
    clean = strip_cpp_comments(text)
    out: List[str] = []
    i = 0
    n = len(clean)
    while i < n:
        c = clean[i]
        if c == '"':
            j = i + 1
            newlines = 0
            while j < n:
                if clean[j] == "\\":
                    if j + 1 < n and clean[j + 1] == "\n":
                        newlines += 1
                    j += 2
                    continue
                if clean[j] == '"':
                    j += 1
                    break
                if clean[j] == "\n":
                    newlines += 1
                j += 1
            out.append('""' + ("\n" * newlines))
            i = j
        elif c == "'":
            j = i + 1
            while j < n:
                if clean[j] == "\\":
                    j += 2
                    continue
                if clean[j] == "'":
                    j += 1
                    break
                j += 1
            out.append("''")
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def extract_brace_rows(src: str, table_regex: str) -> List[Tuple[str, int]]:
    """Return (row_content_without_outer_braces, offset) for rows inside `table = {{ ... }}`."""
    m = re.search(table_regex, src)
    if not m:
        raise GateParseError(f"table initializer not found: {table_regex}")
    i = m.end()
    n = len(src)
    rows: List[Tuple[str, int]] = []
    while i < n:
        c = src[i]
        if c.isspace():
            i += 1
            continue
        if c == "}":
            break
        if c == ",":
            # Separator between rows (and allowed trailing comma).
            i += 1
            continue
        if c != "{":
            # Unexpected token between rows; stop with explicit error.
            raise GateParseError(f"unexpected token {c!r} after table marker at offset {i}")
        row_offset = i
        depth = 0
        j = i
        buf: List[str] = []
        closed = False
        while j < n:
            ch = src[j]
            if ch == '"':
                k = j + 1
                while k < n:
                    if src[k] == "\\":
                        k += 2
                        continue
                    if src[k] == '"':
                        k += 1
                        break
                    k += 1
                buf.append(src[j:k])
                j = k
                continue
            if ch == "'":
                k = j + 1
                while k < n:
                    if src[k] == "\\":
                        k += 2
                        continue
                    if src[k] == "'":
                        k += 1
                        break
                    k += 1
                buf.append(src[j:k])
                j = k
                continue
            if ch == "{":
                depth += 1
                if depth > 1:
                    buf.append(ch)
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    closed = True
                    break
                buf.append(ch)
            else:
                buf.append(ch)
            j += 1
        if not closed:
            raise GateParseError("unterminated row in table initializer")
        rows.append(("".join(buf), row_offset))
        i = j
    return rows


def split_top_level(s: str) -> List[str]:
    fields: List[str] = []
    depth = 0
    cur: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == '"':
            j = i + 1
            while j < n:
                if s[j] == "\\":
                    j += 2
                    continue
                if s[j] == '"':
                    j += 1
                    break
                j += 1
            cur.append(s[i:j])
            i = j
            continue
        if c == "'":
            j = i + 1
            while j < n:
                if s[j] == "\\":
                    j += 2
                    continue
                if s[j] == "'":
                    j += 1
                    break
                j += 1
            cur.append(s[i:j])
            i = j
            continue
        if c == "{":
            depth += 1
            cur.append(c)
        elif c == "}":
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            fields.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        fields.append(tail)
    return fields


def unescape_cpp_string(tok: str) -> str:
    tok = tok.strip()
    if not (tok.startswith('"') and tok.endswith('"')):
        raise GateParseError(f"expected C++ string literal, got {tok[:60]!r}")
    body = tok[1:-1]
    out: List[str] = []
    i = 0
    mapping = {
        "n": "\n",
        "t": "\t",
        "r": "\r",
        "\\": "\\",
        '"': '"',
        "'": "'",
        "0": "\0",
    }
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            out.append(mapping.get(nxt, nxt))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def cpp_string_field(tok: str) -> str:
    tok = tok.strip()
    if tok.startswith('"'):
        return unescape_cpp_string(tok)
    # Allow empty default brace or raw literal for forward compatibility.
    return tok


def line_of(clean_src: str, offset: int) -> int:
    return clean_src.count("\n", 0, offset) + 1


def parse_state_rows(clean_src: str) -> List[dict]:
    rows = extract_brace_rows(
        clean_src,
        r"static\s+const\s+std::array\s*<\s*StateSpec\s*,\s*kStateCount\s*>\s*table\s*=\s*\{\{",
    )
    out: List[dict] = []
    for content, offset in rows:
        f = split_top_level(content)
        if len(f) != 18:
            raise GateParseError(
                f"StateSpec row at line {line_of(clean_src, offset)} has {len(f)} fields, expected 18"
            )
        out.append(
            {
                "line": line_of(clean_src, offset),
                "index_enum": f[0].strip(),
                "id": cpp_string_field(f[1]),
                "asset": cpp_string_field(f[2]),
                "class_path": cpp_string_field(f[3]),
                "state_name_ja": cpp_string_field(f[4]),
                "next_state_class": cpp_string_field(f[5]),
                "next_state_enum": f[6].strip(),
                "b05_index": int(f[7]),
                "phase_enum": f[8].strip(),
                "status_check_phase_enum": f[9].strip(),
                "blocks_game_menu": f[10].strip() == "true",
                "ends_fam_skill_on_begin": f[11].strip() == "true",
                "terminal": f[12].strip() == "true",
                "achievement_stat": cpp_string_field(f[13]),
                "reroll_cost": int(f[14]),
                "owned_tags_raw": f[15].strip(),
                "ending_id": int(f[16]),
                "evidence": cpp_string_field(f[17]),
            }
        )
    return out


def parse_transition_rows(clean_src: str) -> List[dict]:
    rows = extract_brace_rows(
        clean_src,
        r"static\s+const\s+std::array\s*<\s*TransitionSpec\s*,\s*(?:42|kTransitionCount)\s*>\s*table\s*=\s*\{\{",
    )
    out: List[dict] = []
    for content, offset in rows:
        f = split_top_level(content)
        if len(f) != 10:
            raise GateParseError(
                f"TransitionSpec row at line {line_of(clean_src, offset)} has {len(f)} fields, expected 10"
            )
        out.append(
            {
                "line": line_of(clean_src, offset),
                "id": cpp_string_field(f[0]),
                "from": cpp_string_field(f[1]),
                "to": cpp_string_field(f[2]),
                "from_state": f[3].strip(),
                "to_state": f[4].strip(),
                "confidence_full": f[5].strip(),
                "confidence": f[5].strip().split("::")[-1],
                "trigger": cpp_string_field(f[6]),
                "condition": cpp_string_field(f[7]),
                "evidence": cpp_string_field(f[8]),
                "hook": cpp_string_field(f[9]),
            }
        )
    return out


def row_text(row: dict) -> str:
    return " ".join(
        str(row.get(k, "")) for k in ("trigger", "condition", "evidence", "hook")
    )


def status_conforms(expected_status: str, confidence_token: str, text: str) -> bool:
    tok = re.sub(r"[^a-z0-9]", "", confidence_token.lower())
    flat = re.sub(r"[^a-z0-9]", "", text.lower())
    if expected_status == "confirmed":
        return tok == "confirmed"
    if expected_status == "confirmed_call_partial_guard":
        return ("partial" in tok) or (
            tok == "confirmedcallhypothesizedcondition" and "partial" in flat
        )
    if expected_status == "blocked_reclassified":
        return (
            "block" in tok
            or "bt29blueprintendingtrigger" in flat
            or "blockedreclassified" in flat
        )
    if expected_status == "confirmed_dev_path":
        return ("dev" in tok) or ("confirmeddevpath" in flat)
    raise ValueError(f"unknown p05 status: {expected_status}")


def parse_owned_tags(raw: str) -> List[str]:
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"', raw)
    return [unescape_cpp_string(t) for t in tokens]


def parse_session_policy_fields(clean_header: str) -> List[str]:
    m = re.search(r"struct\s+SessionPolicies\s*\{(.*?)\n\};", clean_header, re.S)
    if not m:
        raise GateParseError("SessionPolicies struct not found in main_game_session.h")
    body = m.group(1)
    # Each hook is a single std::function<...> name; member declarations are one per line
    # with the name immediately before ';'. Only declarations have ';' in this struct.
    names = re.findall(r"\b(\w+)\s*;", body)
    # Filter out identifiers that appear inside template parameter lists (none in current
    # hooks) by keeping names that follow a closing '>' or start a declarator line.
    fields: List[str] = []
    for name in names:
        if name in fields:
            continue
        if re.search(r"(?:>\s*|\n\s*)" + re.escape(name) + r"\s*;", body):
            fields.append(name)
    return fields


def scan_policy_refs(clean_src: str, names: Iterable[str]) -> Dict[str, List[int]]:
    wanted = set(names)
    refs: Dict[str, List[int]] = {name: [] for name in names}
    for lineno, line in enumerate(clean_src.splitlines(), 1):
        for m in re.finditer(r"\bpolicies\.(\w+)", line):
            name = m.group(1)
            if name in wanted:
                refs[name].append(lineno)
    return refs


# ---------------------------------------------------------------------------
# p05 baseline + session contract checks
# ---------------------------------------------------------------------------


def check_p05(root: Path, checks: List[dict], meta_out: dict) -> None:
    cpp_raw = read_text(rel(root, SESSION_CPP_REL))
    header_raw = read_text(rel(root, SESSION_H_REL))
    p05_path = rel(root, P05_JSON_REL)
    p05_bytes = p05_path.read_bytes()
    p05 = json.loads(p05_bytes.decode("utf-8"))

    meta_out["p05_json_sha256"] = sha256_bytes(p05_bytes)
    meta_out["p05_json_bytes"] = len(p05_bytes)
    meta_out["session_cpp_sha256"] = sha256_bytes(cpp_raw.encode("utf-8"))

    # --- baseline integrity ---
    failures: List[str] = []
    if p05.get("schema") != EXPECTED_P05["schema"]:
        failures.append(f"schema={p05.get('schema')!r} expected {EXPECTED_P05['schema']!r}")
    for key in ("states", "transitions", "trace_vectors"):
        actual = len(p05.get(key, []))
        if actual != EXPECTED_P05[key]:
            failures.append(f"{key}={actual} expected {EXPECTED_P05[key]}")
    questions = p05.get("questions", {})
    if len(questions) != EXPECTED_P05["questions"]:
        failures.append(f"questions={len(questions)} expected {EXPECTED_P05['questions']}")
    resolved_q = sum(
        1 for q in questions.values() if str(q.get("status", "")).lower().startswith("resolved")
    )
    partial_q = sum(
        1 for q in questions.values() if str(q.get("status", "")).lower().startswith("partial")
    )
    if resolved_q != EXPECTED_P05["resolved_questions"]:
        failures.append(f"resolved_questions={resolved_q} expected {EXPECTED_P05['resolved_questions']}")
    if partial_q != EXPECTED_P05["partial_questions"]:
        failures.append(f"partial_questions={partial_q} expected {EXPECTED_P05['partial_questions']}")
    blockers = p05.get("blockers", [])
    blocker_ids = sorted(b.get("id", "") for b in blockers)
    if sorted(EXPECTED_P05["blocker_ids"]) != blocker_ids:
        failures.append(f"blocker_ids={blocker_ids} expected {sorted(EXPECTED_P05['blocker_ids'])}")
    status_counts: Dict[str, int] = {}
    for t in p05.get("transitions", []):
        status = t.get("status")
        status_counts[status] = status_counts.get(status, 0) + 1
    if status_counts != EXPECTED_P05["status_counts"]:
        failures.append(
            f"status_counts={status_counts} expected {EXPECTED_P05['status_counts']}"
        )
    add_check(
        checks,
        "p05-baseline-json",
        not failures,
        "schema/states/transitions/vectors/questions/blockers/status counts",
        failures,
        {
            "sha256": meta_out["p05_json_sha256"],
            "bytes": meta_out["p05_json_bytes"],
            "states": len(p05.get("states", [])),
            "transitions": len(p05.get("transitions", [])),
            "vectors": len(p05.get("trace_vectors", [])),
            "status_counts": status_counts,
            "questions_resolved": resolved_q,
            "questions_partial": partial_q,
            "blockers": blocker_ids,
        },
    )

    clean_cpp = strip_cpp_comments(cpp_raw)
    clean_header = strip_cpp_comments(header_raw)

    try:
        state_rows = parse_state_rows(clean_cpp)
        trans_rows = parse_transition_rows(clean_cpp)
    except GateParseError as exc:
        add_check(
            checks,
            "p05-session-parse",
            False,
            "parse state_specs()/transition_specs() initializer tables",
            [str(exc)],
        )
        return
    add_check(
        checks,
        "p05-session-parse",
        True,
        f"parsed state_specs() rows={len(state_rows)} transition_specs() rows={len(trans_rows)}",
    )

    j_states = p05["states"]
    j_trans = p05["transitions"]
    state_by_id = {s["id"]: s for s in j_states}
    state_ids = [s["id"] for s in j_states]

    # --- state parity ---
    state_failures: List[str] = []
    if len(state_rows) != len(j_states):
        state_failures.append(f"state row count {len(state_rows)} != p05 {len(j_states)}")
    id_to_enum = {row["id"]: row["index_enum"] for row in state_rows}
    enum_to_id = {row["index_enum"]: row["id"] for row in state_rows}
    seen_state_ids: List[str] = []
    for idx, cs in enumerate(state_rows):
        js = state_by_id.get(cs["id"])
        if js is None:
            state_failures.append(f"line {cs['line']} unknown state id {cs['id']!r}")
            continue
        seen_state_ids.append(cs["id"])
        cdo = js.get("cdo_properties", {})
        checks_fields = [
            ("index", cs["b05_index"], js["index"]),
            ("asset", cs["asset"], js["asset"]),
            ("class_path", cs["class_path"], js["class_path"]),
            ("phase", cs["phase_enum"], "GamePhase::" + STATE_PHASE_MAP.get(js["phase"], "?")),
            (
                "status_check_phase",
                cs["status_check_phase_enum"],
                "StatusCheckPhase::" + (js.get("status_check_phase") or "None"),
            ),
            ("blocks_game_menu", cs["blocks_game_menu"], bool(js.get("blocks_game_menu"))),
            ("terminal", cs["terminal"], bool(js.get("terminal"))),
            ("owned_tags", parse_owned_tags(cs["owned_tags_raw"]), list(js.get("owned_tags", []))),
            ("next_state_class", cs["next_state_class"], cdo.get("NextStateAbilityClass", "")),
            (
                "achievement_stat",
                cs["achievement_stat"],
                cdo.get("AchievementStatOnActivate", ""),
            ),
        ]
        if "RerollCost" in cdo:
            checks_fields.append(("reroll_cost", cs["reroll_cost"], int(cdo["RerollCost"])))
        if "Ending ID" in cdo:
            checks_fields.append(("ending_id", cs["ending_id"], int(cdo["Ending ID"])))
        expected_name = cdo.get("StateName", cdo.get("Ending Name"))
        if expected_name is not None:
            checks_fields.append(("state_name", cs["state_name_ja"], expected_name))
        # next_state enum must point to the class named by next_state_class (or Count).
        nxt = cs["next_state_class"]
        if nxt:
            base = re.sub(r"_C$", "", nxt)
            matches = [s["id"] for s in j_states if s["class_path"].endswith(base + "_C")]
            expected_next_enum = (
                id_to_enum.get(matches[0], "MISSING") if len(matches) == 1 else "AMBIGUOUS"
            )
        else:
            expected_next_enum = "StateIndex::Count"
        checks_fields.append(("next_state", cs["next_state_enum"], expected_next_enum))
        for field, actual, expected in checks_fields:
            if actual != expected:
                state_failures.append(
                    f"line {cs['line']} {cs['id']}.{field}={actual!r} expected {expected!r}"
                )
    if seen_state_ids != state_ids:
        state_failures.append(
            f"state id order differs: code={seen_state_ids} p05={state_ids}"
        )
    add_check(
        checks,
        "p05-state-parity",
        not state_failures,
        f"state_specs() rows={len(state_rows)} vs p05 states={len(j_states)}",
        state_failures,
        {"rows": len(state_rows), "expected": len(j_states), "mismatches": len(state_failures)},
    )

    # --- transition identity / endpoints ---
    j_trans_by_id = {t["id"]: t for t in j_trans}
    j_trans_ids = [t["id"] for t in j_trans]
    trans_failures: List[str] = []
    if len(trans_rows) != len(j_trans):
        trans_failures.append(f"transition row count {len(trans_rows)} != p05 {len(j_trans)}")
    code_ids = [r["id"] for r in trans_rows]
    if code_ids != j_trans_ids:
        trans_failures.append(f"transition id order differs: code={code_ids} p05={j_trans_ids}")
    for row in trans_rows:
        jt = j_trans_by_id.get(row["id"])
        if jt is None:
            trans_failures.append(f"line {row['line']} unknown transition id {row['id']!r}")
            continue
        for field in ("from", "to"):
            if row[field] != jt[field]:
                trans_failures.append(
                    f"line {row['line']} {row['id']}.{field}={row[field]!r} expected {jt[field]!r}"
                )
        for field, json_field in (("from_state", "from"), ("to_state", "to")):
            val = jt[json_field]
            expected_enum = id_to_enum[val] if val in id_to_enum else "StateIndex::Count"
            if row[field] != expected_enum:
                trans_failures.append(
                    f"line {row['line']} {row['id']}.{field}={row[field]!r} expected {expected_enum!r}"
                )
    add_check(
        checks,
        "p05-transition-identity",
        not trans_failures,
        f"transition_specs() rows={len(trans_rows)} identity/endpoints/state indices",
        trans_failures,
        {"rows": len(trans_rows), "expected": len(j_trans), "mismatches": len(trans_failures)},
    )

    # --- transition status parity ---
    status_failures: List[str] = []
    code_status_hist: Dict[str, int] = {}
    for row in trans_rows:
        jt = j_trans_by_id.get(row["id"])
        if jt is None:
            continue
        code_status_hist[row["confidence"]] = code_status_hist.get(row["confidence"], 0) + 1
        if not status_conforms(jt["status"], row["confidence"], row_text(row)):
            status_failures.append(
                f"line {row['line']} {row['id']} code={row['confidence']} "
                f"expected={jt['status']}"
            )
    add_check(
        checks,
        "p05-transition-status",
        not status_failures,
        f"p05 status parity mismatches={len(status_failures)}/{len(trans_rows)}",
        status_failures,
        {
            "code_status_histogram": code_status_hist,
            "p05_status_histogram": EXPECTED_P05["status_counts"],
            "mismatches": len(status_failures),
        },
    )

    # --- recovered guard-token parity for the 12 reclassified rows ---
    token_failures: List[str] = []
    token_meta: Dict[str, dict] = {}
    rows_by_id = {r["id"]: r for r in trans_rows}
    for tid, tokens in RECLASSIFIED_ROW_TOKENS.items():
        row = rows_by_id.get(tid)
        if row is None:
            token_failures.append(f"{tid}: row missing")
            continue
        hay = norm_ws_lower(row_text(row))
        missing = [tok for tok in tokens if norm_ws_lower(tok) not in hay]
        token_meta[tid] = {"line": row["line"], "required": tokens, "missing": missing}
        if missing:
            token_failures.append(f"line {row['line']} {tid} missing tokens: {missing}")
    add_check(
        checks,
        "p05-reclassified-row-tokens",
        not token_failures,
        f"reclassified rows checked={len(RECLASSIFIED_ROW_TOKENS)} missing-token rows={len(token_failures)}",
        token_failures,
        {"rows": token_meta},
    )

    # --- recovered policy hooks still cited in transition rows ---
    hook_failures: List[str] = []
    hook_rows: Dict[str, List[str]] = {}
    for row in trans_rows:
        text = row_text(row)
        found = [name for name in REMOVED_POLICIES if name in text]
        if found:
            hook_rows[row["id"]] = found
            hook_failures.append(f"line {row['line']} {row['id']} cites removed hook(s): {found}")
    add_check(
        checks,
        "p05-transition-policy-hooks",
        not hook_failures,
        f"transition rows citing recovered-removed policies={len(hook_failures)}",
        hook_failures,
        {"rows": hook_rows},
    )

    # --- SessionPolicies struct + code usage of recovered-removed hooks ---
    policy_failures: List[str] = []
    policy_meta: Dict[str, object] = {}
    try:
        policy_fields = parse_session_policy_fields(clean_header)
    except GateParseError as exc:
        policy_fields = []
        policy_failures.append(str(exc))
    if len(policy_fields) == 0 and not policy_failures:
        policy_failures.append("SessionPolicies parse produced 0 fields")
    refs = scan_policy_refs(clean_cpp, REMOVED_POLICIES + BLOCKED_POLICY_SEAMS)
    removed_detail: Dict[str, dict] = {}
    for name in REMOVED_POLICIES:
        in_header = name in policy_fields
        lines = refs[name]
        removed_detail[name] = {"in_header": in_header, "cpp_lines": lines}
        if in_header:
            policy_failures.append(f"SessionPolicies still declares recovered-removed hook {name}")
        if lines:
            policy_failures.append(
                f"cpp still references policies.{name} at lines {lines} ({len(lines)} refs)"
            )
    blocked_detail: Dict[str, dict] = {}
    for name in BLOCKED_POLICY_SEAMS:
        blocked_detail[name] = {
            "in_header": name in policy_fields,
            "cpp_lines": refs[name],
        }
    policy_meta = {
        "header_fields": policy_fields,
        "removed": removed_detail,
        "blocked_seams": blocked_detail,
    }
    add_check(
        checks,
        "p05-policy-removal",
        not policy_failures,
        f"SessionPolicies fields={len(policy_fields)}; recovered-removed hooks still declared/used="
        + str(sum(1 for d in removed_detail.values() if d["in_header"] or d["cpp_lines"])),
        policy_failures,
        policy_meta,
    )

    # --- T24 recovered SearchModeService::start(false,false) call-site check ---
    code_only = strip_cpp_strings_and_comments(cpp_raw)
    start_calls: List[Tuple[int, str]] = []
    for m in re.finditer(r"(?<![A-Za-z0-9_])start\s*\(\s*([^()]*?)\s*\)", code_only):
        args = re.sub(r"\s+", " ", m.group(1)).strip()
        start_calls.append((line_of(code_only, m.start()), args))
    normalized_args = [re.sub(r"\s+", "", a) for _, a in start_calls]
    t24_failures: List[str] = []
    if "false,false" not in normalized_args:
        t24_failures.append(
            "no SearchModeService::start(false, false) call found in session cpp "
            f"(p05 T24 Start(false,false)@3867; observed start() args={[a for _, a in start_calls]})"
        )
    # Note: p05 T24 condition/status_note also records that the player controller calls
    # SearchModeSubsystem:Start(true,false) separately before StartGamePhase, so a
    # start(true, false) call elsewhere is not by itself a failure; T24's own branch must
    # provide start(false, false) and its transition row must carry the Start(false,false)
    # token (checked by p05-reclassified-row-tokens).
    add_check(
        checks,
        "p05-t24-searchmode-start-args",
        not t24_failures,
        f"lowercase start() calls={len(start_calls)} args={[a for _, a in start_calls]}",
        t24_failures,
        {"calls": [{"line": l, "args": a} for l, a in start_calls]},
    )


# ---------------------------------------------------------------------------
# p04 bar rules data / invariants checks
# ---------------------------------------------------------------------------


def parse_inc_skill_blocks(inc_text: str) -> Tuple[List[dict], str]:
    # Normalize CRLF so the generated-file layout checks work on any checkout.
    inc_text = inc_text.replace("\r\n", "\n").replace("\r", "\n")
    start = inc_text.find("// ---- Skill items")
    end = inc_text.find("// ---- Fam rules", start + 1)
    if start == -1 or end == -1:
        raise GateParseError("bar_rules_data.inc Skill items / Fam rules section markers missing")
    section = inc_text[start:end]
    blocks: List[dict] = []
    for raw in re.split(r"\n  \{\n    SkillItemDef s;", section)[1:]:
        sid_m = re.search(r"s\.skill_id = (\d+);", raw)
        if not sid_m:
            continue
        kind_m = re.search(r"s\.kind = SkillKind::(\w+);", raw)
        enabled_m = re.search(r"s\.enabled = (true|false);", raw)
        refs_m = re.search(r"s\.referenced_skill_items = \{([^}]*)\};", raw)
        refs = (
            [int(x) for x in re.findall(r"-?\d+", refs_m.group(1))]
            if refs_m and refs_m.group(1).strip()
            else []
        )
        ranks: List[dict] = []
        for rraw in re.split(r"\n    \{\n      SkillRankDef r;", raw)[1:]:
            rm = re.search(r"r\.rank = (\d+);", rraw)
            if not rm:
                continue
            effects: List[dict] = []
            for em in re.finditer(
                r'e\.effect = EffectClass::(\w+);\s*'
                r'e\.class_name = "([^"]+)";\s*'
                r"e\.param = (-?\d+);\s*"
                r"e\.param2 = (-?\d+);\s*"
                r"e\.has_param = (true|false);",
                rraw,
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
            ranks.append({"rank": int(rm.group(1)), "effects": effects})
        blocks.append(
            {
                "skill_id": int(sid_m.group(1)),
                "kind": kind_m.group(1) if kind_m else "",
                "enabled": bool(enabled_m and enabled_m.group(1) == "true"),
                "referenced_skill_items": sorted(refs),
                "ranks": sorted(ranks, key=lambda r: r["rank"]),
            }
        )
    return blocks, section


def expected_typed_effect(
    effect_name: str,
    props: dict,
    blueprints: dict,
    rank: int,
) -> Tuple[int, int]:
    """Independent typed rank payload truth (p04 U15/U22 + U05 GiveDeltaAlcohol schema value)."""
    if effect_name == "CheckGlassAlcohol":
        return int(props.get("RandomAdditionlalChance", 0)), 0
    if effect_name == "SelectGlassTwice":
        return 0, 0
    if effect_name == "ReduceAlcoholResultRandom":
        return int(props["RandomPercent"]), 0
    if effect_name in ("AddAlcoholToPlayer", "AddAlcoholMax"):
        return int(props["Value"]), 0
    if effect_name == "MultiplyAlcohol":
        cdo = blueprints["blueprints"]["BP_SkillEffect_SelectGlass_MultiplyAlcohol"][
            "cdo_properties"
        ]["Multiply"]
        return int(props.get("Multiply", cdo)), 0
    if effect_name == "SelectGlassTwiceFam":
        return int(props["RandomPercent"]), 0
    if effect_name == "RemoveGlass":
        return 0, 0
    if effect_name == "AddDrawCard":
        extra = props.get("Additional Skill Item Data Assets")
        if extra is None:
            return int(props["RandomPercent"]), 0
        count = int(extra.get("count", 0))
        items = extra.get("items") or []
        if count != len(items):
            raise GateParseError(
                f"typed AddDrawCard count {count} != items length {len(items)} at rank {rank}"
            )
        return int(props["RandomPercent"]), count
    if effect_name == "AddDrawCardByAlcohol":
        ref = props["Additional Skill Item Data Asset"]
        m = re.search(r"DA_SkillItemV2_(\d{4})", str(ref))
        if not m:
            raise GateParseError(f"typed AddDrawCardByAlcohol ref not parsed: {ref!r}")
        asset_id = int(m.group(1))
        tier = asset_id - 100
        if not 1 <= tier <= 4:
            raise GateParseError(f"typed AddDrawCardByAlcohol tier out of range: {ref!r}")
        return -tier, 0
    if effect_name == "ChangeDrinkCoinFlip":
        cdo = blueprints["blueprints"][
            "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip"
        ]["cdo_properties"]["RotateSpeedPercent"]
        return int(props.get("RotateSpeedPercent", cdo)), 0
    if effect_name == "GiveDeltaAlcohol":
        # Typed instances carry no override; p04 U05 records the serialized schema prop 1
        # value 1 for all exports (see bar_rules_units.json extra skill findings).
        return 1, 0
    if effect_name == "ClearCards":
        repl = props.get("ReplacementSkillItems") or {}
        count = int(repl.get("count", 0))
        items = repl.get("items") or []
        if count != len(items):
            raise GateParseError(
                f"typed ClearCards count {count} != items length {len(items)} at rank {rank}"
            )
        return count, 0
    raise GateParseError(f"no typed expectation for effect class {effect_name!r}")


def collect_typed_refs(value, out: set) -> None:
    if isinstance(value, str):
        for m in re.finditer(r"DA_SkillItemV2_(\d{4})", value):
            out.add(int(m.group(1)))
    elif isinstance(value, dict):
        for v in value.values():
            collect_typed_refs(v, out)
    elif isinstance(value, list):
        for v in value:
            collect_typed_refs(v, out)


def collect_typed_effect_refs(entry: dict) -> set:
    """Union of DA_SkillItemV2 references in rank effect properties only.

    Top-level entry metadata (asset path/name) also contains the skill's own id and
    must not be counted as an effect reference.
    """
    out: set = set()
    for typed_rank in entry.get("ranks", []):
        for effect in typed_rank.get("effects", []):
            collect_typed_refs(effect.get("properties") or {}, out)
    return out


def check_p04(root: Path, checks: List[dict], meta_out: dict) -> None:
    inc_path = rel(root, INC_REL)
    inc_bytes = inc_path.read_bytes()
    inc_text = inc_bytes.decode("utf-8")
    blueprints = json.loads(read_text(rel(root, BLUEPRINTS_REL)))
    units = json.loads(read_text(rel(root, UNITS_REL)))
    bar_cpp_raw = read_text(rel(root, BAR_CPP_REL))
    bar_h_raw = read_text(rel(root, BAR_H_REL))

    meta_out["inc_sha256"] = sha256_bytes(inc_bytes)
    meta_out["inc_bytes"] = len(inc_bytes)

    # --- embedded source hashes ---
    src_failures: List[str] = []
    sources = re.findall(r"//\s+([0-9a-f]{64})\s{2}(\S+)", inc_text)
    if len(sources) < 9:
        src_failures.append(f"expected >=9 source hash lines, found {len(sources)}")
    checked_sources = 0
    for digest, rel_path in sources:
        p = root / rel_path
        if not p.is_file():
            src_failures.append(f"source missing: {rel_path}")
            continue
        actual = sha256_file(p)
        checked_sources += 1
        if actual != digest:
            src_failures.append(
                f"source hash drift {rel_path}: header={digest[:16]}.. actual={actual[:16]}.."
            )
    add_check(
        checks,
        "p04-inc-source-hashes",
        not src_failures,
        f"embedded source hashes={len(sources)} checked={checked_sources} mismatches={len(src_failures)}",
        src_failures,
        {"sources": [{"path": p, "sha256": d} for d, p in sources]},
    )

    # --- typed rank map parity ---
    rank_failures: List[str] = []
    try:
        blocks, _ = parse_inc_skill_blocks(inc_text)
    except GateParseError as exc:
        add_check(
            checks,
            "p04-typed-rank-data",
            False,
            "parse bar_rules_data.inc skill blocks",
            [str(exc)],
        )
        blocks = []
    active_by_sid: Dict[int, dict] = {}
    for b in blocks:
        if b["kind"] != "Legacy" and b["skill_id"] not in active_by_sid:
            active_by_sid[b["skill_id"]] = b
    da_maps = blueprints.get("da_rank_maps", {})
    if sorted(da_maps.keys()) != EXPECTED_TYPED_SKILLS:
        rank_failures.append(
            f"typed da_rank_maps keys={sorted(da_maps.keys())} expected={EXPECTED_TYPED_SKILLS}"
        )
    typed_effects_checked = 0
    ranks_checked = 0
    skills_checked = 0
    expected_by_asset: Dict[str, Dict[int, Dict[str, List[Tuple[int, int, str]]]]] = {}
    for asset_name in EXPECTED_TYPED_SKILLS:
        entry = da_maps.get(asset_name)
        if entry is None:
            continue
        sid = int(asset_name.rsplit("_", 1)[1])
        block = active_by_sid.get(sid)
        if block is None:
            rank_failures.append(f"{asset_name}: no non-legacy SkillItemDef block for skill_id={sid}")
            continue
        skills_checked += 1
        if block["kind"] != "Active":
            rank_failures.append(f"{asset_name}: kind={block['kind']} expected Active")
        if not block["enabled"]:
            rank_failures.append(f"{asset_name}: enabled=false expected true")
        typed_ranks = {int(r["rank"]): r for r in entry.get("ranks", [])}
        inc_ranks = {int(r["rank"]): r for r in block["ranks"]}
        if sorted(typed_ranks.keys()) != [0, 1, 2, 3]:
            rank_failures.append(f"{asset_name}: typed ranks={sorted(typed_ranks.keys())} expected [0,1,2,3]")
        if sorted(inc_ranks.keys()) != [0, 1, 2, 3]:
            rank_failures.append(f"{asset_name}: inc ranks={sorted(inc_ranks.keys())} expected [0,1,2,3]")

        # referenced_skill_items = union of typed DA refs in rank effect properties.
        typed_refs: set = collect_typed_effect_refs(entry)
        if sorted(typed_refs) != block["referenced_skill_items"]:
            rank_failures.append(
                f"{asset_name}: referenced_skill_items={block['referenced_skill_items']} "
                f"expected typed union={sorted(typed_refs)}"
            )

        per_rank_expected: Dict[int, Dict[str, List[Tuple[int, int, str]]]] = {}
        for rank in [0, 1, 2, 3]:
            tr = typed_ranks.get(rank)
            ir = inc_ranks.get(rank)
            if tr is None or ir is None:
                continue
            ranks_checked += 1
            typed_effects = tr.get("effects", [])
            inc_effects = ir.get("effects", [])
            expected_rank_list: Dict[str, List[Tuple[int, int, str]]] = {}
            if len(typed_effects) != len(inc_effects):
                rank_failures.append(
                    f"{asset_name} rank{rank}: effect count inc={len(inc_effects)} "
                    f"typed={len(typed_effects)}"
                )
            for idx, te in enumerate(typed_effects):
                cls = te.get("class", "")
                effect_name = TYPED_CLASSES.get(cls)
                props = te.get("properties") or {}
                if effect_name is None:
                    rank_failures.append(f"{asset_name} rank{rank}: unknown typed effect class {cls!r}")
                    continue
                try:
                    exp_param, exp_param2 = expected_typed_effect(effect_name, props, blueprints, rank)
                except (KeyError, GateParseError) as exc:
                    rank_failures.append(
                        f"{asset_name} rank{rank} {effect_name}: typed payload error: {exc}"
                    )
                    continue
                expected_rank_list.setdefault(effect_name, []).append(
                    (exp_param, exp_param2, cls)
                )
                if idx >= len(inc_effects):
                    continue
                ie = inc_effects[idx]
                typed_effects_checked += 1
                if ie["class_name"] != cls:
                    rank_failures.append(
                        f"{asset_name} rank{rank} effect[{idx}]: class inc={ie['class_name']} "
                        f"typed={cls}"
                    )
                if ie["effect"] != effect_name:
                    rank_failures.append(
                        f"{asset_name} rank{rank} effect[{idx}]: enum inc={ie['effect']} "
                        f"expected={effect_name}"
                    )
                if (ie["param"], ie["param2"]) != (exp_param, exp_param2):
                    rank_failures.append(
                        f"{asset_name} rank{rank} {effect_name}: inc=({ie['param']},{ie['param2']}) "
                        f"typed=({exp_param},{exp_param2})"
                    )
                if not ie["has_param"]:
                    rank_failures.append(
                        f"{asset_name} rank{rank} {effect_name}: has_param=false expected true"
                    )
            per_rank_expected[rank] = expected_rank_list
        expected_by_asset[asset_name] = per_rank_expected

    if skills_checked != 9:
        rank_failures.append(f"typed skills checked={skills_checked} expected=9")
    if ranks_checked != 36:
        rank_failures.append(f"typed ranks checked={ranks_checked} expected=36")
    if typed_effects_checked != 50:
        rank_failures.append(f"typed effects checked={typed_effects_checked} expected=50")
    add_check(
        checks,
        "p04-typed-rank-data",
        not rank_failures,
        f"skills={skills_checked}/9 ranks={ranks_checked}/36 effects={typed_effects_checked}/50 "
        f"mismatches={len(rank_failures)}",
        rank_failures,
        {
            "skills_checked": skills_checked,
            "ranks_checked": ranks_checked,
            "effects_checked": typed_effects_checked,
            "mismatches": len(rank_failures),
            "inc_sha256": meta_out["inc_sha256"],
            "inc_bytes": meta_out["inc_bytes"],
            "inc_skill_blocks_total": len(blocks),
            "inc_active_blocks_1_9": skills_checked,
        },
    )

    # --- units JSON cross-check (status counts + CheckGlass extra finding) ---
    unit_failures: List[str] = []
    unit_counts: Dict[str, int] = {}
    for u in units.get("units", []):
        st = u.get("status", "")
        unit_counts[st] = unit_counts.get(st, 0) + 1
    if unit_counts != EXPECTED_UNIT_STATUS_COUNTS:
        unit_failures.append(
            f"units status counts={unit_counts} expected {EXPECTED_UNIT_STATUS_COUNTS}"
        )
    if len(units.get("units", [])) != 24:
        unit_failures.append(f"units total={len(units.get('units', []))} expected 24")
    extra_item1 = None
    for extra in units.get("extra_skill_item_findings", []):
        if extra.get("item_id") == 1:
            extra_item1 = extra
            break
    if extra_item1 is None:
        unit_failures.append("extra_skill_item_findings item_id=1 (CheckGlass) missing")
    else:
        rank_payloads = {int(r["rank"]): r for r in extra_item1.get("rank_payloads", [])}
        expected_0001 = expected_by_asset.get("DA_SkillItemV2_0001", {})
        for rank in [0, 1, 2, 3]:
            exp_list = expected_0001.get(rank, {}).get("CheckGlassAlcohol", [])
            typed_param = exp_list[0][0] if exp_list else None
            payload = rank_payloads.get(rank, {})
            bonus = payload.get("bonus_chance_percent")
            props = payload.get("properties") or {}
            expected_bonus = int(props.get("RandomAdditionlalChance", 0))
            if typed_param != expected_bonus or bonus != expected_bonus:
                unit_failures.append(
                    f"CheckGlass rank{rank} bonus typed={typed_param} "
                    f"units_props={expected_bonus} units_bonus={bonus}"
                )
    add_check(
        checks,
        "p04-units-crosscheck",
        not unit_failures,
        f"units={len(units.get('units', []))} status_counts={unit_counts} "
        f"CheckGlass extra finding cross-check",
        unit_failures,
        {"status_counts": unit_counts, "total": len(units.get("units", []))},
    )

    # --- RuleHooks / hook_registry / unresolved_mechanics invariants ---
    invariant_failures: List[str] = []
    clean_h = strip_cpp_comments(bar_h_raw)
    clean_c = strip_cpp_comments(bar_cpp_raw)
    m = re.search(r"struct\s+RuleHooks\s*\{(.*?)\n\};", clean_h, re.S)
    hook_fields: List[str] = []
    if not m:
        invariant_failures.append("RuleHooks struct not found in bar_rules.h")
    else:
        hook_fields = re.findall(r"\b(\w+)\s*;", m.group(1))
    reg_body = ""
    mreg = re.search(r"hook_registry\s*\(\s*\)\s*\{(.*?)\n\}", clean_c, re.S)
    if not mreg:
        invariant_failures.append("hook_registry() body not found in bar_rules.cpp")
    else:
        reg_body = mreg.group(1)
    registry = re.findall(
        r'\{\s*"([a-z0-9_]+)"\s*,\s*"[^"]*"\s*,\s*"(U\d+|)"\s*,\s*HookStatus::(\w+)',
        reg_body,
    )
    active = [name for name, _unit, status in registry if status == "ActiveBlocked"]
    removed = [name for name, _unit, status in registry if status == "RemovedProven"]
    if len(hook_fields) != EXPECTED_ACTIVE_HOOKS:
        invariant_failures.append(
            f"RuleHooks field count={len(hook_fields)} expected {EXPECTED_ACTIVE_HOOKS}"
        )
    if len(active) != EXPECTED_ACTIVE_HOOKS:
        invariant_failures.append(
            f"hook_registry ActiveBlocked={len(active)} expected {EXPECTED_ACTIVE_HOOKS}"
        )
    if len(removed) != EXPECTED_REMOVED_HOOKS:
        invariant_failures.append(
            f"hook_registry RemovedProven={len(removed)} expected {EXPECTED_REMOVED_HOOKS}"
        )
    if set(active) != set(hook_fields):
        invariant_failures.append(
            f"active hooks != RuleHooks fields: only_active={sorted(set(active)-set(hook_fields))} "
            f"only_fields={sorted(set(hook_fields)-set(active))}"
        )
    removed_still_present = sorted(set(removed) & set(hook_fields))
    if removed_still_present:
        invariant_failures.append(f"removed hooks still in RuleHooks: {removed_still_present}")
    unresolved_body = ""
    mun = re.search(r"unresolved_mechanics\s*\(\s*\)\s*\{(.*?)\n\}", clean_c, re.S)
    unresolved_ids: List[str] = []
    if not mun:
        invariant_failures.append("unresolved_mechanics() body not found in bar_rules.cpp")
    else:
        unresolved_body = mun.group(1)
        unresolved_ids = re.findall(r'^\s*\{\s*"(U\d+)"', unresolved_body, re.M)
    if len(unresolved_ids) != EXPECTED_UNRESOLVED:
        invariant_failures.append(
            f"unresolved_mechanics entries={len(unresolved_ids)} expected {EXPECTED_UNRESOLVED}"
        )
    not_resolved_ids = sorted(
        u["id"] for u in units.get("units", []) if u.get("status") != "resolved"
    )
    if sorted(unresolved_ids) != not_resolved_ids:
        invariant_failures.append(
            f"unresolved_mechanics ids != units partial+blocked: "
            f"only_cpp={sorted(set(unresolved_ids)-set(not_resolved_ids))} "
            f"only_units={sorted(set(not_resolved_ids)-set(unresolved_ids))}"
        )
    active_units = {name: unit for name, unit, status in registry if status == "ActiveBlocked"}
    unit_status = {u["id"]: u.get("status") for u in units.get("units", [])}
    for name, unit in active_units.items():
        if unit_status.get(unit) == "resolved":
            invariant_failures.append(f"active hook {name} bound to resolved unit {unit}")
        if unit not in unresolved_ids:
            invariant_failures.append(f"active hook {name} unit {unit} missing from unresolved_mechanics")
    add_check(
        checks,
        "p04-rulehooks-invariants",
        not invariant_failures,
        f"RuleHooks fields={len(hook_fields)} registry={len(registry)} "
        f"(active={len(active)}, removed={len(removed)}) unresolved={len(unresolved_ids)}",
        invariant_failures,
        {
            "rulehooks_fields": hook_fields,
            "active_hooks": active,
            "removed_hooks": removed,
            "unresolved_ids": unresolved_ids,
        },
    )

    # --- stale ResetFamRuleGauge address in bar_rules.cpp ---
    addr_failures: List[str] = []
    stale_lines: List[int] = []
    recovered_lines: List[int] = []
    for lineno, line in enumerate(bar_cpp_raw.splitlines(), 1):
        if STALE_RESET_VA in line:
            stale_lines.append(lineno)
        if RECOVERED_RESET_VA in line:
            recovered_lines.append(lineno)
    for lineno in stale_lines:
        addr_failures.append(
            f"line {lineno}: stale ResetFamRuleGauge address {STALE_RESET_VA} "
            f"(recovered {RECOVERED_RESET_VA})"
        )
    if not recovered_lines:
        addr_failures.append(f"recovered ResetFamRuleGauge address {RECOVERED_RESET_VA} not found")
    add_check(
        checks,
        "p04-stale-reset-address",
        not addr_failures,
        f"stale {STALE_RESET_VA} hits={len(stale_lines)}; recovered {RECOVERED_RESET_VA} "
        f"hits={len(recovered_lines)}",
        addr_failures,
        {"stale_lines": stale_lines, "recovered_lines": recovered_lines},
    )


# ---------------------------------------------------------------------------
# Gate driver / CLI
# ---------------------------------------------------------------------------


def run_gate(root: Path) -> dict:
    checks: List[dict] = []
    meta: dict = {}
    try:
        check_p05(root, checks, meta)
    except (GateParseError, OSError, KeyError, json.JSONDecodeError) as exc:
        add_check(checks, "p05-gate-error", False, "p05 checks aborted", [f"{type(exc).__name__}: {exc}"])
    try:
        check_p04(root, checks, meta)
    except (GateParseError, OSError, KeyError, json.JSONDecodeError) as exc:
        add_check(checks, "p04-gate-error", False, "p04 checks aborted", [f"{type(exc).__name__}: {exc}"])
    failures = []
    for c in checks:
        for msg in c["failures"]:
            failures.append({"check": c["id"], "message": msg})
    warnings = []
    for c in checks:
        if c["id"] == "p05-policy-removal":
            blocked = (c.get("meta") or {}).get("blocked_seams", {})
            for name, info in blocked.items():
                if info.get("in_header") or info.get("cpp_lines"):
                    warnings.append(
                        {
                            "check": c["id"],
                            "message": f"documented blocked seam still present: {name} "
                            f"(header={info.get('in_header')}, cpp_lines={info.get('cpp_lines')})",
                        }
                    )
    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    return {
        "schema": SCHEMA,
        "agent": AGENT,
        "task": TASK,
        "repo_root": str(root),
        "artifacts": meta,
        "summary": {
            "checks": len(checks),
            "passed": passed,
            "failed": failed,
            "result": "PASS" if failed == 0 else "FAIL",
            "p05_failed": sum(1 for c in checks if c["id"].startswith("p05") and c["status"] == "FAIL"),
            "p04_failed": sum(1 for c in checks if c["id"].startswith("p04") and c["status"] == "FAIL"),
            "failure_messages": len(failures),
            "advisories": len(warnings),
        },
        "checks": checks,
        "failures": failures,
        "advisories": warnings,
    }


def print_human(report: dict) -> None:
    print(f"p15 acceptance gate ({report['agent']}) schema={report['schema']}")
    arts = report["artifacts"]
    if "p05_json_sha256" in arts:
        print(
            f"p05 json sha256={arts['p05_json_sha256']} bytes={arts.get('p05_json_bytes')} "
            f"session_cpp_sha256={arts.get('session_cpp_sha256')}"
        )
    if "inc_sha256" in arts:
        print(
            f"bar_rules_data.inc sha256={arts['inc_sha256']} bytes={arts.get('inc_bytes')}"
        )
    for c in report["checks"]:
        print(f"[{c['status']}] {c['id']}: {c['detail']}")
        for msg in c["failures"]:
            print(f"    - {msg}")
    for adv in report["advisories"]:
        print(f"[ADVISORY] {adv['check']}: {adv['message']}")
    s = report["summary"]
    print(
        f"SUMMARY checks={s['checks']} passed={s['passed']} failed={s['failed']} "
        f"p05_failed={s['p05_failed']} p04_failed={s['p04_failed']} "
        f"failure_messages={s['failure_messages']} advisories={s['advisories']} "
        f"RESULT={s['result']}"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="p15 agent-56 acceptance gate: p05 session contract parity + p04 typed bar data"
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="repository root (default: two levels above this script)",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON report")
    args = parser.parse_args(argv)
    root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    report = run_gate(root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=False))
    else:
        print_human(report)
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
