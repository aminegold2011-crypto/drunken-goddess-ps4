#!/usr/bin/env python3
"""Independent fix12c helper witness ledger (agent-40).

This tool deliberately does not import the owner's or other helpers' ledger
generators.  It independently:

1. Pins and disassembles the original Shipping exe with pefile + Capstone:
   - F6 GetRetryOpenLevelOptions thunk 0x144d208e0 / impl 0x144e65a70,
     ChallengeCheck 0x144e0c370, ShippingDemoFlag 0x144480680; resolves the
     UTF-16LE option strings referenced by the impl's RIP-relative leas.
   - LP anchors: ctor 0x144d11460, ApplyLevelRow 0x144e05e50,
     ResetProgressForNewGame 0x144d273e0, ResetOrTransitionCore 0x144e106f0
     reset path, StartNewGameWithDifficulty 0x144e13350.
2. Loads the committed DT_PlayerLevelStatus table and the Rule CDO defaults
   and derives an independent Python model for F6, reset/new-game level/LP
   recompute, and AddBattleXP.
3. Compares the host witness JSON produced by the separately compiled
   tools/parity/fix12c_agent40_host_witness.cpp harness (linked against the
   fix12c final-head libraries) against that model.  No expected F6/LP/XP
   value is hardcoded in the C++ harness.
4. Emits a deterministic JSON + TXT ledger.  PS4 console / live original
   runtime capture residuals stay documented as BLOCKED.

Usage (full live run, from the repo or a worktree)::

    python tools/parity/fix12c_agent40_independent_witness_ledger.py \
        --host-witness-json reports/evidence/fix12/agent-40/host_witness.json \
        --source-root C:/dgps4-a40/work/fix12c-a40/wt-final \
        --json-out reports/evidence/fix12/agent-40/fix12c_witness_ledger.json \
        --txt-out reports/evidence/fix12/agent-40/fix12c_witness_ledger.txt

Offline verification of a committed ledger (no exe/harness needed)::

    python tools/parity/fix12c_agent40_independent_witness_ledger.py \
        --offline-verify reports/evidence/fix12/agent-40/fix12c_witness_ledger.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PINNED_EXE_SIZE = 151393064
PINNED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PINNED_IMAGE_BASE = 0x140000000
PINNED_DT_SHA256 = (
    "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf"
)
DT_REL = Path("analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json")
RULE_DATA_REL = Path("src/gameplay/scoring_recovered_data.inc")
LEDGER_SCHEMA = "dgps4.fix12c.agent40.independent_witness_ledger.v1"
INT_MAX = 2147483647

FUNC = {
    "f6_thunk": 0x144D208E0,
    "f6_impl": 0x144E65A70,
    "challenge_check": 0x144E0C370,
    "shipping_demo_flag": 0x144480680,
    "lp_ctor": 0x144D11460,
    "apply_level_row": 0x144E05E50,
    "reset_progress_for_new_game": 0x144D273E0,
    "reset_or_transition_core": 0x144E106F0,
    "start_new_game_with_difficulty": 0x144E13350,
}

RAW_VALUES = [-1, 0, 1, 2, 3, 0xFE, 0xFF, 0x100, 0x101, 0x1FF]
COMBO_VALUES = [-1, 0, 1, 0x100, 0x101]

RESIDUALS_BLOCKED = {
    "B_RETRY_OPTION_BYTES": (
        "Host SessionContext retry_* flags are mirrors; the live writer timing "
        "of subsystem +0x3f0/+0x1b7/+0x1d4/+0x1b5 after reset/save transitions "
        "has no captured original runtime trace."
    ),
    "B_RUNTIME_CAPTURE": (
        "No live original Shipping runtime capture / PS4 console trace is "
        "available; F6/LP/XP evidence is static exe disassembly + host witness."
    ),
    "B_SHOW_GROWTH_LEFT": (
        "ShowGrowthScreen / growth UI residual remains outside fix12c scope "
        "and is not claimed resolved here."
    ),
    "PS4_CONSOLE": (
        "No PS4 hardware or emulator console run was performed for this "
        "helper ledger; console validation remains PENDING."
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_text(text: str) -> str:
    return " ".join(text.lower().split())


# ---------------------------------------------------------------------------
# Independent model (derived from original exe decode + DT/Rule CDO data)
# ---------------------------------------------------------------------------


def load_level_rows(dt_json: Dict[str, Any]) -> List[Dict[str, int]]:
    rows_obj = dt_json["rows"]
    row_count = int(dt_json.get("rowCount", len(rows_obj)))
    rows: List[Dict[str, int]] = []
    for level in range(1, row_count + 1):
        raw = rows_obj[str(level)]
        rows.append(
            {
                "level": level,
                "xp": int(raw["XPToThisLevel"]),
                "xp_hard": int(raw["XPToThisLevelHard"]),
                "lp": int(raw["LP"]),
            }
        )
    return rows


def lp_bands(rows: List[Dict[str, int]]) -> Dict[str, Any]:
    by_lp: Dict[int, List[int]] = {}
    lp_by_level: Dict[str, int] = {}
    for row in rows:
        by_lp.setdefault(row["lp"], []).append(row["level"])
        lp_by_level[str(row["level"])] = row["lp"]
    bands: Dict[str, Any] = {}
    for lp in sorted(by_lp):
        levels = by_lp[lp]
        # Compact consecutive ranges like 1-2, 3-5, 6-9, 10-20.
        ranges: List[str] = []
        start = prev = levels[0]
        for lv in levels[1:]:
            if lv == prev + 1:
                prev = lv
                continue
            ranges.append(str(start) if start == prev else f"{start}-{prev}")
            start = prev = lv
        ranges.append(str(start) if start == prev else f"{start}-{prev}")
        bands[str(lp)] = {"ranges": ranges, "levels": levels}
    return {"lp_by_level": lp_by_level, "lp_bands": bands}


def load_rule_cdo(source_root: Path) -> Dict[str, Any]:
    path = source_root / RULE_DATA_REL
    if not path.exists():
        return {
            "source": f"{RULE_DATA_REL.as_posix()} (absent; using embedded Rule CDO defaults)",
            "source_sha256": None,
            "present": False,
            "game_level_count": 5,
            "xp_multiplier": 1.0,
            "max_player_level_override": 0,
        }
    raw_text = path.read_text(encoding="utf-8")
    match = re.search(
        r'kRuleCdoDefaultsJson\s*=\s*R"DGJSON\((.*?)\)DGJSON"', raw_text, re.S
    )
    if not match:
        raise RuntimeError(f"kRuleCdoDefaultsJson not found in {path}")
    raw = json.loads(match.group(1))
    return {
        "source": RULE_DATA_REL.as_posix(),
        "source_sha256": sha256_file(path),
        "present": True,
        "game_level_count": int(raw.get("0x120", 5)),
        "xp_multiplier": float(raw.get("0x84", 1.0)),
        "max_player_level_override": int(raw.get("0x180", 0)),
        "rule_keys_checked": ["0x84", "0x120", "0x180"],
        "rule_raw_subset": {
            "0x84": raw.get("0x84"),
            "0x120": raw.get("0x120"),
            "0x180": raw.get("0x180"),
        },
    }


def f6_model(
    has_gi: bool,
    has_subsystem: bool,
    challenge_flag: int,
    continue_flag: int,
    flag_1d4: int,
    flag_1b5: int,
    demo_build: bool,
    forced_challenge: bool = False,
) -> str:
    """Independent implementation of the F6 impl byte semantics.

    Decoded from 0x144e65a70:
      !GI || !subsystem -> "From=NewGame?"  (via 0x144e65ad2 -> 0x144e65b2c)
      ChallengeCheck(+0x3f0 == 1, ShippingDemoFlag false) -> ""
      byte [+0x1b7] != 0 -> "From=Continue?"
      byte [+0x1d4] != 0 || byte [+0x1b5] != 0 -> ""
      else -> "From=NewGame?"
    """
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    challenge_byte = 1 if forced_challenge else int(challenge_flag)
    if (not demo_build) and ((challenge_byte & 0xFF) == 1):
        return ""
    if int(continue_flag) & 0xFF:
        return "From=Continue?"
    if (int(flag_1d4) & 0xFF) or (int(flag_1b5) & 0xFF):
        return ""
    return "From=NewGame?"


def challenge_model(subsystem_present: bool, challenge_flag: int, demo: bool) -> bool:
    if demo or not subsystem_present:
        return False
    return (int(challenge_flag) & 0xFF) == 1


def effective_difficulty_model(
    stored_difficulty: int, current_game_level: int, rule: Dict[str, Any]
) -> int:
    count = int(rule["game_level_count"])
    if count > 1 and int(current_game_level) == count:
        return 1
    return int(stored_difficulty) & 0xFF


def effective_total_xp_model(
    total_xp: int, difficulty: int, rule: Dict[str, Any]
) -> int:
    raw = max(0, int(total_xp))
    mult = float(rule["xp_multiplier"]) if difficulty == 1 else 1.0
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    value = math.floor(float(raw) * mult)
    return max(0, min(INT_MAX, value))


def max_level_model(rows: List[Dict[str, int]], rule: Dict[str, Any]) -> int:
    count = max(len(rows), 1)
    override = int(rule["max_player_level_override"])
    if override >= 1:
        return min(override, count)
    return count


def calc_level_model(
    xp: int, difficulty: int, rows: List[Dict[str, int]], rule: Dict[str, Any]
) -> int:
    max_level = max_level_model(rows, rule)
    acc = 0
    for i in range(1, max_level + 1):
        row = rows[i - 1]
        if difficulty == 1 and row["xp_hard"] >= 0:
            inc = row["xp_hard"]
        else:
            inc = row["xp"]
        acc += inc
        if int(xp) < acc:
            return max(1, i - 1)
    return max_level


def reset_model(
    case: Dict[str, Any], rows: List[Dict[str, int]], rule: Dict[str, Any]
) -> Dict[str, Any]:
    via = case["input"]["via"]
    stored_diff = int(case["input"]["stored_difficulty"])
    newgame_diff = int(case["input"]["newgame_difficulty"])
    difficulty = newgame_diff if via == "newgame" else stored_diff
    cgl = int(case["input"]["current_game_level"])
    xp = max(0, int(case["input"]["total_xp"]))
    eff_diff = effective_difficulty_model(difficulty, cgl, rule)
    threshold = effective_total_xp_model(xp, eff_diff, rule)
    candidate = calc_level_model(threshold, eff_diff, rows, rule)
    max_level = max_level_model(rows, rule)
    level = max(1, min(max_level, candidate))
    lp = rows[level - 1]["lp"]
    return {
        "total_xp": xp,
        "player_level": level,
        "lp": lp,
        "max_lp": lp,
        "difficulty": difficulty,
        "current_game_level": cgl,
        "run_alcohol_consumed": 0,
        "fam_won": False,
        "start_new_game": via == "newgame",
        "reset_count": 1 if via == "reset" else 0,
        "new_game_count": 1 if via == "newgame" else 0,
        "save_count": 0,
    }


def battle_xp_model(
    case: Dict[str, Any], rows: List[Dict[str, int]], rule: Dict[str, Any]
) -> Dict[str, Any]:
    inp = case["input"]
    total_in = int(inp["total_xp"])
    level_in = int(inp["player_level"])
    lp_in = int(inp["lp"])
    max_in = int(inp["max_lp"])
    stored_diff = int(inp["stored_difficulty"])
    cgl = int(inp["current_game_level"])
    amount = int(inp["amount"])
    if amount < 0:
        amount = 0
    if amount <= 0:
        return {
            "returned_total_xp": total_in,
            "observed": {
                "total_xp": total_in,
                "player_level": level_in,
                "lp": lp_in,
                "max_lp": max_in,
                "run_alcohol_consumed": 0,
            },
            "result": {
                "total_xp": total_in,
                "has_effective_xp": False,
                "effective_xp": 0,
                "level": level_in,
                "leveled_up": False,
            },
        }
    raw = min(INT_MAX, total_in + amount)
    eff_diff = effective_difficulty_model(stored_diff, cgl, rule)
    eff = effective_total_xp_model(raw, eff_diff, rule)
    candidate = calc_level_model(eff, eff_diff, rows, rule)
    leveled = candidate > level_in
    if leveled:
        level_out = candidate
        new_max = rows[level_out - 1]["lp"]
        gain = max(0, new_max - max_in)
        lp_out = max(0, min(new_max, lp_in + gain))
        max_out = new_max
    else:
        level_out = level_in
        lp_out = lp_in
        max_out = max_in
    return {
        "returned_total_xp": raw,
        "observed": {
            "total_xp": raw,
            "player_level": level_out,
            "lp": lp_out,
            "max_lp": max_out,
            "run_alcohol_consumed": 0,
        },
        "result": {
            "total_xp": raw,
            "has_effective_xp": True,
            "effective_xp": eff,
            "level": level_out,
            "leveled_up": leveled,
        },
    }


# ---------------------------------------------------------------------------
# Original exe decode
# ---------------------------------------------------------------------------


class CheckCollector:
    def __init__(self) -> None:
        self.rows: List[Dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: Any = None) -> bool:
        row: Dict[str, Any] = {"group": group, "name": name, "ok": bool(ok)}
        if detail is not None:
            row["detail"] = detail
        self.rows.append(row)
        return bool(ok)

    def failures(self) -> List[Dict[str, Any]]:
        return [r for r in self.rows if not r["ok"]]

    def group_counts(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for row in self.rows:
            grp = out.setdefault(row["group"], {"total": 0, "passed": 0, "failed": 0})
            grp["total"] += 1
            if row["ok"]:
                grp["passed"] += 1
            else:
                grp["failed"] += 1
        return out


def collect_exe_checks(
    exe_path: Path, checks: CheckCollector
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    import capstone  # type: ignore
    import pefile  # type: ignore

    raw = exe_path.read_bytes()
    size = len(raw)
    digest = sha256_bytes(raw)
    pe = pefile.PE(data=raw, fast_load=True)
    image_base = int(pe.OPTIONAL_HEADER.ImageBase)

    checks.add("exe_pins", "exe_size", size == PINNED_EXE_SIZE, {"size": size})
    checks.add("exe_pins", "exe_sha256", digest == PINNED_EXE_SHA256, {"sha256": digest})
    checks.add(
        "exe_pins", "exe_image_base", image_base == PINNED_IMAGE_BASE,
        {"image_base": hex(image_base)},
    )

    def read_va(va: int, length: int) -> bytes:
        rva = va - image_base
        sec = pe.get_section_by_rva(rva)
        if sec is None:
            raise ValueError(f"no section for va {hex(va)}")
        off = int(sec.PointerToRawData) + (rva - int(sec.VirtualAddress))
        return raw[off : off + length]

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def disasm(va: int, length: int) -> List[Any]:
        return list(md.disasm(read_va(va, length), va))

    def by_addr(insns: List[Any]) -> Dict[int, Any]:
        return {int(i.address): i for i in insns}

    disasm_results: Dict[str, Any] = {}
    anchor_log: List[Dict[str, Any]] = []
    problem_log: List[str] = []

    def check_insn(
        group: str,
        insns: List[Any],
        va: int,
        mnemonic: str,
        op_str: str,
        name: str,
    ) -> bool:
        ins = by_addr(insns).get(va)
        observed = f"{ins.mnemonic} {ins.op_str}".strip() if ins is not None else None
        expected = f"{mnemonic} {op_str}".strip()
        ok = observed is not None and norm_text(observed) == norm_text(expected)
        checks.add(group, name, ok, {"va": hex(va), "expected": expected, "observed": observed})
        anchor_log.append(
            {"va": hex(va), "expected": expected, "observed": observed, "ok": ok}
        )
        if not ok:
            problem_log.append(f"{name} @ {hex(va)}: expected '{expected}', got {observed!r}")
        return ok

    # --- F6 -----------------------------------------------------------------
    f6_insns = {
        "thunk": disasm(FUNC["f6_thunk"], 0x80),
        "impl": disasm(FUNC["f6_impl"], 0x180),
        "challenge_check": disasm(FUNC["challenge_check"], 0x30),
        "shipping_demo_flag": disasm(FUNC["shipping_demo_flag"], 3),
    }
    thunk = f6_insns["thunk"]
    impl = f6_insns["impl"]
    challenge = f6_insns["challenge_check"]
    demo = f6_insns["shipping_demo_flag"]

    f6_anchor_specs = [
        ("thunk", 0x144D20905, "call", "0x144e65a70", "f6_thunk_calls_impl"),
        ("impl", 0x144E65A90, "call", "0x143d87310", "f6_impl_game_instance_getter"),
        ("impl", 0x144E65A95, "test", "rax, rax", "f6_impl_test_gi"),
        ("impl", 0x144E65A98, "je", "0x144e65acf", "f6_impl_gi_null_branch"),
        ("impl", 0x144E65A9D, "call", "0x144da8e20", "f6_impl_subsystem_getter"),
        ("impl", 0x144E65AA8, "je", "0x144e65ad2", "f6_impl_subsystem_null_branch"),
        ("impl", 0x144E65AAD, "call", "0x144e0c370", "f6_impl_calls_challenge_check"),
        ("impl", 0x144E65AB2, "test", "al, al", "f6_impl_test_challenge_result"),
        ("impl", 0x144E65AB4, "je", "0x144e65ac2", "f6_impl_challenge_false_branch"),
        ("impl", 0x144E65AB6, "mov", "qword ptr [rdi], r14", "f6_impl_empty_string_len"),
        ("impl", 0x144E65AB9, "mov", "qword ptr [rdi + 8], r14", "f6_impl_empty_string_ptr"),
        ("impl", 0x144E65AC2, "cmp", "byte ptr [rbx + 0x1b7], r14b", "f6_impl_continue_byte"),
        ("impl", 0x144E65AC9, "je", "0x144e65ad2", "f6_impl_continue_zero_branch"),
        ("impl", 0x144E65ACB, "mov", "al, 1", "f6_impl_mark_continue"),
        ("impl", 0x144E65AD9, "cmp", "byte ptr [rbx + 0x1d4], r14b", "f6_impl_block_1d4_byte"),
        ("impl", 0x144E65AE0, "jne", "0x144e65aef", "f6_impl_block_1d4_branch"),
        ("impl", 0x144E65AE2, "cmp", "byte ptr [rbx + 0x1b5], r14b", "f6_impl_block_1b5_byte"),
        ("impl", 0x144E65AE9, "jne", "0x144e65aef", "f6_impl_block_1b5_branch"),
        ("impl", 0x144E65AEB, "test", "al, al", "f6_impl_test_continue"),
        ("impl", 0x144E65AED, "je", "0x144e65b2c", "f6_impl_newgame_branch"),
        ("impl", 0x144E65AF3, "lea", "rdx, [rip + 0x2ad8e6e]", "f6_impl_continue_string_lea"),
        ("impl", 0x144E65B2C, "lea", "rdx, [rip + 0x2ad8e55]", "f6_impl_newgame_string_lea"),
        ("challenge_check", 0x144E0C379, "call", "0x144480680", "challenge_calls_demo_flag"),
        ("challenge_check", 0x144E0C37E, "test", "al, al", "challenge_test_demo_flag"),
        ("challenge_check", 0x144E0C380, "jne", "0x144e0c393", "challenge_demo_false_branch"),
        ("challenge_check", 0x144E0C382, "cmp", "byte ptr [rbx + 0x3f0], 1", "challenge_cmp_flag_3f0"),
        ("challenge_check", 0x144E0C389, "jne", "0x144e0c393", "challenge_flag_ne1_false_branch"),
        ("challenge_check", 0x144E0C38B, "mov", "al, 1", "challenge_true_result"),
        ("challenge_check", 0x144E0C392, "ret", "", "challenge_true_ret"),
        ("challenge_check", 0x144E0C393, "xor", "al, al", "challenge_false_result"),
    ]
    for group_key, va, mnem, ops, name in f6_anchor_specs:
        check_insn("f6_disasm", f6_insns[group_key], va, mnem, ops, name)

    demo_bytes = read_va(FUNC["shipping_demo_flag"], 3)
    demo_ok = (
        demo_bytes == b"\x32\xc0\xc3"
        and len(demo) == 2
        and demo[0].mnemonic == "xor"
        and norm_text(demo[0].op_str) == "al, al"
        and demo[1].mnemonic == "ret"
    )
    checks.add(
        "f6_disasm",
        "shipping_demo_flag_false",
        demo_ok,
        {"bytes": demo_bytes.hex(), "insns": [f"{i.mnemonic} {i.op_str}" for i in demo]},
    )
    anchor_log.append(
        {
            "va": hex(FUNC["shipping_demo_flag"]),
            "expected": "32 c0 c3 (xor al,al; ret)",
            "observed": demo_bytes.hex(),
            "ok": demo_ok,
        }
    )
    if not demo_ok:
        problem_log.append("ShippingDemoFlag is not xor al,al; ret (32 c0 c3)")

    def resolve_rip_string(insns: List[Any], va: int, label: str) -> Dict[str, Any]:
        ins = by_addr(insns).get(va)
        target = None
        text = None
        if ins is not None:
            match = re.search(r"\[rip\s*\+\s*(0x[0-9a-fA-F]+)\]", ins.op_str)
            if match:
                target = int(ins.address) + int(ins.size) + int(match.group(1), 16)
                buf = read_va(target, 64)
                text = buf.decode("utf-16le", errors="ignore").split("\x00")[0]
        return {
            "label": label,
            "lea_va": hex(va),
            "target_va": hex(target) if target is not None else None,
            "text": text,
        }

    str_continue = resolve_rip_string(impl, 0x144E65AF3, "From=Continue?")
    str_newgame = resolve_rip_string(impl, 0x144E65B2C, "From=NewGame?")
    for item in (str_continue, str_newgame):
        ok = item["text"] == item["label"]
        checks.add(
            "f6_disasm",
            f"f6_string_{item['label']}",
            ok,
            {
                "target_va": item["target_va"],
                "text": item["text"],
            },
        )
        anchor_log.append(
            {
                "va": item["lea_va"],
                "expected": f'UTF-16LE "{item["label"]}"',
                "observed": f'{item["target_va"]}: {item["text"]!r}',
                "ok": ok,
            }
        )
        if not ok:
            problem_log.append(
                f"F6 string {item['label']} mismatch: {item['text']!r} at {item['target_va']}"
            )

    disasm_results["f6"] = {
        "functions": {
            "thunk": hex(FUNC["f6_thunk"]),
            "impl": hex(FUNC["f6_impl"]),
            "challenge_check": hex(FUNC["challenge_check"]),
            "shipping_demo_flag": hex(FUNC["shipping_demo_flag"]),
        },
        "instruction_counts": {k: len(v) for k, v in f6_insns.items()},
        "strings": {"continue": str_continue, "newgame": str_newgame},
        "shipping_demo_flag_bytes": demo_bytes.hex(),
        "derived_precedence": [
            "!has_game_instance || !has_subsystem -> From=NewGame?",
            "ChallengeCheck(+0x3f0 == 1 and ShippingDemoFlag false) -> empty string",
            "byte [+0x1b7] != 0 -> From=Continue? (checked before +0x1d4/+0x1b5)",
            "byte [+0x1d4] != 0 || byte [+0x1b5] != 0 -> empty string",
            "else -> From=NewGame?",
        ],
    }

    # --- LP -----------------------------------------------------------------
    lp_regions = {
        "ctor": disasm(FUNC["lp_ctor"], 0x290),
        "apply_level_row": disasm(FUNC["apply_level_row"], 0x210),
        "reset_progress_for_new_game": disasm(FUNC["reset_progress_for_new_game"], 0x30),
        "reset_or_transition_core": disasm(FUNC["reset_or_transition_core"], 0xE50),
        "start_new_game_with_difficulty": disasm(FUNC["start_new_game_with_difficulty"], 0xD0),
    }
    lp_anchor_specs = [
        ("ctor", 0x144D11472, "xor", "edi, edi", "lp_ctor_zeroes_rdi"),
        ("ctor", 0x144D11683, "mov", "qword ptr [rbx + 0x244], rdi", "lp_ctor_lp_and_maxlp_zero"),
        ("ctor", 0x144D1168A, "mov", "qword ptr [rbx + 0x24c], 1", "lp_ctor_level1_xp0"),
        ("ctor", 0x144D11695, "mov", "byte ptr [rbx + 0x254], dil", "lp_ctor_difficulty0"),
        ("apply_level_row", 0x144E05EFC, "mov", "eax, dword ptr [rdi + 0x1c]", "apply_level_row_read_row_lp_1"),
        ("apply_level_row", 0x144E05F04, "mov", "dword ptr [rbx + 0x248], eax", "apply_level_row_set_max_lp"),
        ("apply_level_row", 0x144E05F0A, "mov", "eax, dword ptr [rdi + 0x1c]", "apply_level_row_read_row_lp_2"),
        ("apply_level_row", 0x144E05F0D, "mov", "dword ptr [rbx + 0x244], eax", "apply_level_row_set_lp"),
        ("reset_progress_for_new_game", 0x144D273FE, "call", "0x144e106f0", "reset_wrapper_calls_core"),
        ("reset_progress_for_new_game", 0x144D27403, "mov", "byte ptr [rbx], al", "reset_wrapper_returns_al"),
        ("reset_or_transition_core", 0x144E10700, "xor", "esi, esi", "reset_core_zeroes_esi"),
        ("reset_or_transition_core", 0x144E10CB7, "mov", "eax, dword ptr [rdi + 0x24c]", "reset_core_saves_level"),
        ("reset_or_transition_core", 0x144E10CC1, "mov", "eax, dword ptr [rdi + 0x250]", "reset_core_saves_xp"),
        ("reset_or_transition_core", 0x144E10CCB, "movzx", "eax, byte ptr [rdi + 0x254]", "reset_core_saves_difficulty"),
        ("reset_or_transition_core", 0x144E11135, "call", "0x144e11540", "reset_core_delete_old_save"),
        ("reset_or_transition_core", 0x144E11142, "mov", "byte ptr [rdi + 0x254], al", "reset_core_restore_difficulty"),
        ("reset_or_transition_core", 0x144E1114C, "test", "eax, eax", "reset_core_test_saved_xp"),
        ("reset_or_transition_core", 0x144E1114E, "cmovs", "eax, esi", "reset_core_clamp_negative_xp"),
        ("reset_or_transition_core", 0x144E11151, "mov", "dword ptr [rdi + 0x250], eax", "reset_core_store_xp"),
        ("reset_or_transition_core", 0x144E11157, "call", "0x144e0b670", "reset_core_get_max_level"),
        ("reset_or_transition_core", 0x144E1115F, "cmp", "qword ptr [rdi + 0x2d8], rsi", "reset_core_check_table_present"),
        ("reset_or_transition_core", 0x144E11166, "je", "0x144e111cc", "reset_core_table_null_branch"),
        ("reset_or_transition_core", 0x144E1118D, "mov", "ecx, dword ptr [rax + 0x120]", "reset_core_rule_game_level_count"),
        ("reset_or_transition_core", 0x144E11193, "cmp", "ecx, 1", "reset_core_count_gt1_check"),
        ("reset_or_transition_core", 0x144E11196, "jle", "0x144e111a7", "reset_core_count_le1_branch"),
        ("reset_or_transition_core", 0x144E11198, "cmp", "dword ptr [rdi + 0x19c], ecx", "reset_core_final_level_compare"),
        ("reset_or_transition_core", 0x144E1119E, "jne", "0x144e111a7", "reset_core_not_final_branch"),
        ("reset_or_transition_core", 0x144E111A0, "mov", "byte ptr [rsp + 0x40], 1", "reset_core_final_forces_hard"),
        ("reset_or_transition_core", 0x144E111B5, "call", "0x144e0ad70", "reset_core_effective_total_xp"),
        ("reset_or_transition_core", 0x144E111C5, "call", "0x144e07fb0", "reset_core_calc_level_for_xp"),
        ("reset_or_transition_core", 0x144E111D0, "cmp", "eax, r15d", "reset_core_compare_candidate_max"),
        ("reset_or_transition_core", 0x144E111D6, "cmovl", "r15d, eax", "reset_core_min_candidate"),
        ("reset_or_transition_core", 0x144E111DA, "mov", "eax, 1", "reset_core_level_floor_one"),
        ("reset_or_transition_core", 0x144E111DF, "cmp", "r15d, 1", "reset_core_compare_level_one"),
        ("reset_or_transition_core", 0x144E111E3, "cmovg", "eax, r15d", "reset_core_max_level_one"),
        ("reset_or_transition_core", 0x144E111E9, "mov", "dword ptr [rdi + 0x24c], eax", "reset_core_store_level"),
        ("reset_or_transition_core", 0x144E111EF, "call", "0x144e0b130", "reset_core_get_level_row"),
        ("reset_or_transition_core", 0x144E111FF, "call", "0x144e05e50", "reset_core_apply_level_row"),
        ("start_new_game_with_difficulty", 0x144E1338C, "mov", "qword ptr [rsp + 0x30], rbp", "newgame_prologue_saves_rbp"),
        ("start_new_game_with_difficulty", 0x144E13391, "xor", "ebp, ebp", "newgame_zeroes_ebp"),
        ("start_new_game_with_difficulty", 0x144E13398, "movzx", "edi, byte ptr [rbx + 0x254]", "newgame_saves_old_difficulty"),
        ("start_new_game_with_difficulty", 0x144E1339F, "mov", "dword ptr [rbx + 0x1b0], ebp", "newgame_clears_1b0"),
        ("start_new_game_with_difficulty", 0x144E133A5, "mov", "byte ptr [rbx + 0x1d4], bpl", "newgame_clears_1d4"),
        ("start_new_game_with_difficulty", 0x144E133AC, "call", "0x144480680", "newgame_calls_demo_flag"),
        ("start_new_game_with_difficulty", 0x144E133B3, "mov", "ecx, esi", "newgame_arg_difficulty"),
        ("start_new_game_with_difficulty", 0x144E133B5, "cmovne", "ecx, ebp", "newgame_demo_zeroes_difficulty"),
        ("start_new_game_with_difficulty", 0x144E133B8, "mov", "byte ptr [rbx + 0x254], cl", "newgame_writes_difficulty"),
        ("start_new_game_with_difficulty", 0x144E133C1, "call", "0x144e106f0", "newgame_calls_reset_core"),
        ("start_new_game_with_difficulty", 0x144E133CD, "jne", "0x144e133e6", "newgame_reset_branch"),
        ("start_new_game_with_difficulty", 0x144E133CF, "mov", "byte ptr [rbx + 0x254], dil", "newgame_restore_difficulty_on_fail"),
    ]
    for group_key, va, mnem, ops, name in lp_anchor_specs:
        check_insn("lp_disasm", lp_regions[group_key], va, mnem, ops, name)

    core_insns = lp_regions["reset_or_transition_core"]
    apply_calls = [
        hex(int(i.address))
        for i in core_insns
        if i.mnemonic == "call" and norm_text(i.op_str) == "0x144e05e50"
    ]
    apply_call_ok = apply_calls == ["0x144e111ff"]
    checks.add(
        "lp_disasm",
        "reset_core_single_apply_level_row_call",
        apply_call_ok,
        {"calls": apply_calls},
    )
    if not apply_call_ok:
        problem_log.append(f"ResetOrTransitionCore ApplyLevelRow calls: {apply_calls}")

    direct_lp_writes: List[str] = []
    for ins in core_insns:
        addr = int(ins.address)
        if not (0x144E10CB7 <= addr <= 0x144E11204):
            continue
        ops = norm_text(ins.op_str)
        if ins.mnemonic.startswith("mov") and (
            "[rdi + 0x244]" in ops or "[rdi + 0x248]" in ops
        ):
            direct_lp_writes.append(f"{hex(addr)} {ins.mnemonic} {ins.op_str}")
    no_direct_ok = not direct_lp_writes
    checks.add(
        "lp_disasm",
        "reset_path_no_direct_lp_maxlp_writes",
        no_direct_ok,
        {"direct_writes_to_rdi_244_248": direct_lp_writes},
    )
    if not no_direct_ok:
        problem_log.append(
            f"direct LP/MaxLP writes in reset path: {direct_lp_writes}"
        )

    disasm_results["lp"] = {
        "functions": {
            "ctor": hex(FUNC["lp_ctor"]),
            "apply_level_row": hex(FUNC["apply_level_row"]),
            "reset_progress_for_new_game": hex(FUNC["reset_progress_for_new_game"]),
            "reset_or_transition_core": hex(FUNC["reset_or_transition_core"]),
            "start_new_game_with_difficulty": hex(FUNC["start_new_game_with_difficulty"]),
        },
        "instruction_counts": {k: len(v) for k, v in lp_regions.items()},
        "ctor_zeroed_rdi_va": "0x144d11472",
        "apply_level_row_calls_in_reset_core": apply_calls,
        "reset_path_direct_lp_writes": direct_lp_writes,
        "derived_semantics": [
            "ctor: LP=MaxLP=0 (+0x244 qword 0), level=1/XP=0 (+0x24c qword 1), difficulty=0 (+0x254)",
            "ApplyLevelRow: row.LP (row+0x1c) stored raw into MaxLP (+0x248) and LP (+0x244)",
            "ResetProgressForNewGame wrapper delegates to ResetOrTransitionCore 0x144e106f0",
            "ResetOrTransitionCore restore path: save level/xp/diff; DeleteOldSave; restore diff; XP=max(0,XP);",
            "  effective difficulty = Hard if GameLevelCount>1 and current_game_level(+0x19c)==GameLevelCount(+0x120), else diff byte;",
            "  GetEffectiveTotalXP -> CalcLevelForXP -> clamp[1,GetMaxPlayerLevel] -> store level -> ApplyLevelRow (LP=MaxLP=row.LP)",
            "StartNewGameWithDifficulty: clear +0x1b0/+0x1d4, write difficulty arg (Shipping demo flag false), call ResetOrTransitionCore",
        ],
    }

    disasm_results["anchor_checks"] = {
        "total": len(anchor_log),
        "passed": sum(1 for a in anchor_log if a["ok"]),
        "rows": anchor_log,
    }
    disasm_results["problems"] = problem_log

    exe_info = {
        "path": str(exe_path),
        "size": size,
        "sha256": digest,
        "image_base": hex(image_base),
        "pinned_size": PINNED_EXE_SIZE,
        "pinned_sha256": PINNED_EXE_SHA256,
        "pinned_image_base": hex(PINNED_IMAGE_BASE),
        "size_ok": size == PINNED_EXE_SIZE,
        "sha256_ok": digest == PINNED_EXE_SHA256,
        "image_base_ok": image_base == PINNED_IMAGE_BASE,
        "capstone_version": getattr(capstone, "__version__", "unknown"),
        "pefile_version": getattr(pefile, "__version__", "unknown"),
    }
    return exe_info, disasm_results


# ---------------------------------------------------------------------------
# Host witness checks against independent model
# ---------------------------------------------------------------------------


def verify_host_witness(
    witness: Dict[str, Any],
    rows: List[Dict[str, int]],
    rule: Dict[str, Any],
    checks: CheckCollector,
) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    f6 = witness["f6"]
    lp = witness["lp"]

    # Base 64-row truth table: rec_scoring, scoring_ui, default policy, forced policy.
    base_rows = f6["base_rows"]
    base_ok = 0
    base_mismatches: List[str] = []
    base_counts = {"From=NewGame?": 0, "From=Continue?": 0, "empty": 0}
    expected_order: List[List[int]] = []
    for has_gi in (0, 1):
        for mask in range(32):
            expected_order.append(
                [
                    has_gi,
                    1 if (mask & 0x10) else 0,
                    1 if (mask & 0x08) else 0,
                    1 if (mask & 0x04) else 0,
                    1 if (mask & 0x02) else 0,
                    1 if (mask & 0x01) else 0,
                ]
            )
    order_ok = len(base_rows) == 64 and all(
        [int(x) for x in base_rows[i][:6]] == expected_order[i] for i in range(64)
    )
    checks.add(
        "f6_witness",
        "base_rows_64_input_domain",
        order_ok,
        {"rows": len(base_rows)},
    )
    if not order_ok:
        base_mismatches.append("base_rows input order/domain mismatch")
    for idx, row in enumerate(base_rows):
        has_gi, subsystem, challenge, cont, f1d4, f1b5 = [int(x) for x in row[:6]]
        rec_out, ui_out, policy_out, forced_out = row[6], row[7], row[8], row[9]
        exp = f6_model(has_gi, subsystem, challenge, cont, f1d4, f1b5, False, False)
        exp_forced = f6_model(has_gi, subsystem, challenge, cont, f1d4, f1b5, False, True)
        if rec_out == "From=NewGame?":
            base_counts["From=NewGame?"] += 1
        elif rec_out == "From=Continue?":
            base_counts["From=Continue?"] += 1
        else:
            base_counts["empty"] += 1
        ok = rec_out == exp and ui_out == exp and policy_out == exp and forced_out == exp_forced
        if ok:
            base_ok += 1
        else:
            base_mismatches.append(
                f"base row {idx} {row[:6]}: rec={rec_out!r} ui={ui_out!r} "
                f"policy={policy_out!r} forced={forced_out!r}; expected={exp!r} "
                f"forced_expected={exp_forced!r}"
            )
    base_ok_row = base_ok == 64 and not base_mismatches
    checks.add(
        "f6_witness",
        "base_rows_model_match",
        base_ok_row,
        {"checked": 64, "matched": base_ok, "mismatches": base_mismatches[:5]},
    )
    # 64-row base table (has_gi x 32 flags): GI=1 contributes 17/4/11 and the
    # GI=0 half adds 32 NewGame rows -> 49/4/11.  (The a22 probe's 32-row
    # truth_table counts 17/4/11 correspond to the has_gi=1 half only.)
    expected_counts = {"From=NewGame?": 49, "From=Continue?": 4, "empty": 11}
    counts_ok = (
        base_counts == expected_counts
        and f6["base_counts"] == expected_counts
        and int(f6["base_disagreements"]) == 0
    )
    checks.add(
        "f6_witness",
        "base_counts_49_4_11",
        counts_ok,
        {
            "model_counts": base_counts,
            "harness_counts": f6["base_counts"],
            "expected": expected_counts,
            "harness_disagreements": f6["base_disagreements"],
        },
    )
    summary["base_rows"] = {
        "checked": len(base_rows),
        "matched": base_ok,
        "counts": base_counts,
        "expected_counts": expected_counts,
        "input_domain_ok": order_ok,
        "harness_disagreements": int(f6["base_disagreements"]),
        "mismatches": base_mismatches[:10],
    }

    # ChallengeCheck raw byte matrix (rec + UI).
    raw_values = [int(v) for v in f6["raw_values"]]
    raw_values_ok = raw_values == RAW_VALUES
    checks.add(
        "f6_witness",
        "raw_values_domain",
        raw_values_ok,
        {"raw_values": raw_values, "expected": RAW_VALUES},
    )
    cchecks = f6["challenge_checks"]
    challenge_ok = 0
    challenge_mismatches: List[str] = []
    expected_challenge_pairs = [
        (v, subsystem, demo)
        for v in RAW_VALUES
        for subsystem in (0, 1)
        for demo in (0, 1)
    ]
    challenge_domain_ok = len(cchecks) == len(expected_challenge_pairs) and all(
        [int(cchecks[i][0]), int(cchecks[i][1]), int(cchecks[i][2])]
        == list(expected_challenge_pairs[i])
        for i in range(len(expected_challenge_pairs))
    )
    checks.add(
        "f6_witness",
        "challenge_check_matrix_domain",
        challenge_domain_ok,
        {"rows": len(cchecks)},
    )
    for idx, row in enumerate(cchecks):
        v, subsystem, demo, rec_val, ui_val = int(row[0]), int(row[1]), int(row[2]), bool(row[3]), bool(row[4])
        exp = challenge_model(subsystem == 1, v, demo == 1)
        if rec_val == exp and ui_val == exp:
            challenge_ok += 1
        else:
            challenge_mismatches.append(
                f"challenge row {idx} v={v} sub={subsystem} demo={demo}: "
                f"rec={rec_val} ui={ui_val} expected={exp}"
            )
    checks.add(
        "f6_witness",
        "challenge_check_model_match",
        challenge_ok == len(cchecks) and not challenge_mismatches,
        {"checked": len(cchecks), "matched": challenge_ok},
    )
    summary["challenge_checks"] = {
        "checked": len(cchecks),
        "matched": challenge_ok,
        "harness_disagreements": int(f6["challenge_disagreements"]),
        "mismatches": challenge_mismatches[:5],
    }

    # Raw byte edge rows (95).
    expected_raw_specs: List[Tuple[str, int, Tuple[int, int, int, int, int, int, int]]] = []
    for v in RAW_VALUES:
        expected_raw_specs.append(("challenge_subsystem", v, (1, 1, v, 0, 0, 0, 0)))
        expected_raw_specs.append(("challenge_no_subsystem", v, (1, 0, v, 0, 0, 0, 0)))
        expected_raw_specs.append(("challenge_demo", v, (1, 1, v, 0, 0, 0, 1)))
        expected_raw_specs.append(("continue", v, (1, 1, 0, v, 0, 0, 0)))
        expected_raw_specs.append(("flag_1d4", v, (1, 1, 0, 0, v, 0, 0)))
        expected_raw_specs.append(("flag_1b5", v, (1, 1, 0, 0, 0, v, 0)))
        expected_raw_specs.append(("continue_demo", v, (1, 1, 0, v, 0, 0, 1)))
    for v1 in COMBO_VALUES:
        for v2 in COMBO_VALUES:
            expected_raw_specs.append(
                ("block_pair", v1 * 100000 + v2, (1, 1, 0, 0, v1, v2, 0))
            )
    raw_rows = f6["raw_edge_rows"]
    raw_domain_ok = len(raw_rows) == len(expected_raw_specs) and all(
        raw_rows[i][0] == expected_raw_specs[i][0]
        and int(raw_rows[i][1]) == expected_raw_specs[i][1]
        for i in range(len(expected_raw_specs))
    )
    checks.add(
        "f6_witness",
        "raw_edge_rows_domain",
        raw_domain_ok,
        {"rows": len(raw_rows), "expected_rows": len(expected_raw_specs)},
    )
    raw_ok = 0
    raw_mismatches: List[str] = []
    raw_counts = {"From=NewGame?": 0, "From=Continue?": 0, "empty": 0}
    for idx, row in enumerate(raw_rows):
        kind, v = row[0], int(row[1])
        rec_out, ui_out, policy_out = row[2], row[3], row[4]
        if idx < len(expected_raw_specs):
            _, _, inp = expected_raw_specs[idx]
        else:
            inp = (0, 0, 0, 0, 0, 0, 0)
        exp = f6_model(inp[0] == 1, inp[1] == 1, inp[2], inp[3], inp[4], inp[5], inp[6] == 1)
        if rec_out == "From=NewGame?":
            raw_counts["From=NewGame?"] += 1
        elif rec_out == "From=Continue?":
            raw_counts["From=Continue?"] += 1
        else:
            raw_counts["empty"] += 1
        if rec_out == exp and ui_out == exp and policy_out == exp:
            raw_ok += 1
        else:
            raw_mismatches.append(
                f"raw row {idx} kind={kind} v={v}: rec={rec_out!r} ui={ui_out!r} "
                f"policy={policy_out!r} expected={exp!r}"
            )
    raw_expected_counts = {"From=NewGame?": 40, "From=Continue?": 16, "empty": 39}
    raw_counts_ok = (
        raw_counts == raw_expected_counts
        and f6["raw_edge_counts"] == raw_expected_counts
        and int(f6["raw_edge_disagreements"]) == 0
    )
    checks.add(
        "f6_witness",
        "raw_edge_rows_model_match",
        raw_ok == len(raw_rows) and not raw_mismatches,
        {"checked": len(raw_rows), "matched": raw_ok},
    )
    checks.add(
        "f6_witness",
        "raw_edge_counts_40_16_39",
        raw_counts_ok,
        {
            "model_counts": raw_counts,
            "harness_counts": f6["raw_edge_counts"],
            "expected": raw_expected_counts,
            "harness_disagreements": f6["raw_edge_disagreements"],
        },
    )
    summary["raw_edge_rows"] = {
        "checked": len(raw_rows),
        "matched": raw_ok,
        "counts": raw_counts,
        "expected_counts": raw_expected_counts,
        "input_domain_ok": raw_domain_ok,
        "harness_disagreements": int(f6["raw_edge_disagreements"]),
        "mismatches": raw_mismatches[:10],
    }

    # Precedence witnesses.
    witnesses = f6["precedence_witnesses"]
    witness_ok = 0
    witness_mismatches: List[str] = []
    witness_by_name: Dict[str, Dict[str, Any]] = {}
    for w in witnesses:
        witness_by_name[w["name"]] = w
        has_gi, subsystem, challenge, cont, f1d4, f1b5, demo, forced = [int(x) for x in w["inputs"]]
        exp = f6_model(has_gi == 1, subsystem == 1, challenge, cont, f1d4, f1b5, demo == 1, False)
        # The witness's forced_policy column is the policy output with
        # challenge_choice_only = inputs[7]; it only forces the challenge path
        # for the cases that set that bit.
        exp_forced = (
            f6_model(has_gi == 1, subsystem == 1, challenge, cont, f1d4, f1b5, demo == 1, True)
            if forced == 1
            else exp
        )
        ok = (
            w["rec"] == exp
            and w["ui"] == exp
            and w["policy"] == exp
            and w["forced_policy"] == exp_forced
        )
        if ok:
            witness_ok += 1
        else:
            witness_mismatches.append(
                f"witness {w['name']}: rec={w['rec']!r} ui={w['ui']!r} "
                f"policy={w['policy']!r} forced={w['forced_policy']!r}; "
                f"expected={exp!r}/{exp_forced!r}"
            )
    checks.add(
        "f6_witness",
        "precedence_witnesses_model_match",
        len(witnesses) == 17 and witness_ok == 17 and not witness_mismatches,
        {"checked": len(witnesses), "matched": witness_ok},
    )
    key_expectations = {
        "no_game_instance": ("From=NewGame?", "From=NewGame?"),
        "no_subsystem": ("From=NewGame?", "From=NewGame?"),
        "challenge_over_continue": ("", ""),
        "challenge_byte_2_not_challenge": ("From=Continue?", "From=Continue?"),
        "challenge_byte_0x101_challenges": ("", ""),
        "challenge_byte_0x100_not_challenge": ("From=NewGame?", "From=NewGame?"),
        "demo_bypass_challenge": ("From=NewGame?", "From=NewGame?"),
        "demo_challenge_continue": ("From=Continue?", "From=Continue?"),
        "continue_before_blocks": ("From=Continue?", "From=Continue?"),
        "block_1d4_only": ("", ""),
        "block_1b5_only": ("", ""),
        "all_zero": ("From=NewGame?", "From=NewGame?"),
        "continue_byte_0x100_ignored": ("From=NewGame?", "From=NewGame?"),
        "continue_byte_0x101_continues": ("From=Continue?", "From=Continue?"),
        "forced_choice_no_subsystem": ("From=NewGame?", "From=NewGame?"),
        "forced_choice_present": ("From=Continue?", ""),
        "forced_choice_demo": ("From=NewGame?", "From=NewGame?"),
    }
    key_ok = True
    for name, (exp_rec, exp_forced) in key_expectations.items():
        w = witness_by_name.get(name)
        if not w or w["rec"] != exp_rec or w["forced_policy"] != exp_forced:
            key_ok = False
    checks.add(
        "f6_witness",
        "precedence_witnesses_key_expectations",
        key_ok,
        {"names": sorted(witness_by_name.keys())},
    )
    summary["precedence_witnesses"] = {
        "checked": len(witnesses),
        "matched": witness_ok,
        "names": sorted(witness_by_name.keys()),
        "mismatches": witness_mismatches[:5],
    }

    # Policy defaults / SessionContext defaults.
    pol = f6["policies"]
    expected_ctx_fields = {
        "retry_has_game_instance": True,
        "retry_subsystem_present": True,
        "retry_demo_build": False,
        "retry_challenge_flag_3f0": 0,
        "retry_continue_flag_1b7": False,
        "retry_block_flag_1d4": False,
        "retry_block_flag_1b5": False,
        "challenge_choice_only": False,
    }
    pol_ok = (
        pol["present"] is True
        and pol["default_ctx_fields"] == expected_ctx_fields
        and pol["default_ctx_output"] == f6_model(True, True, 0, 0, 0, 0, False, False)
        and pol["forced_default_ctx_output"] == f6_model(True, True, 1, 0, 0, 0, False, True)
    )
    checks.add(
        "f6_witness",
        "default_policy_and_context_defaults",
        pol_ok,
        {
            "present": pol["present"],
            "default_ctx_output": pol["default_ctx_output"],
            "forced_default_ctx_output": pol["forced_default_ctx_output"],
            "default_ctx_fields": pol["default_ctx_fields"],
        },
    )
    summary["policies"] = {
        "present": pol["present"],
        "default_ctx_output": pol["default_ctx_output"],
        "forced_default_ctx_output": pol["forced_default_ctx_output"],
        "default_ctx_fields": pol["default_ctx_fields"],
    }

    # LP ctor defaults.
    ctor = lp["ctor_defaults"]
    expected_snapshot = {
        "coin": 0,
        "lp": 0,
        "max_lp": 0,
        "total_xp": 0,
        "player_level": 1,
        "current_game_level": 1,
        "run_alcohol_consumed": 0,
        "difficulty": 0,
        "fam_won": False,
        "start_new_game": False,
        "save_exists": False,
    }
    expected_service = {
        "get_lp": 0,
        "max_lp": 0,
        "total_xp": 0,
        "player_level": 1,
        "current_game_level": 1,
        "difficulty": 0,
        "run_alcohol_consumed": 0,
    }
    ctor_ok = (
        ctor["snapshot"] == expected_snapshot and ctor["service"] == expected_service
    )
    checks.add(
        "lp_witness",
        "progress_snapshot_and_service_ctor_defaults",
        ctor_ok,
        {"expected_snapshot": expected_snapshot, "observed_snapshot": ctor["snapshot"]},
    )
    summary["ctor_defaults"] = {"ok": ctor_ok, "observed": ctor}

    # Level rows mirror DT exactly.
    expected_level_rows = [[r["level"], r["xp"], r["xp_hard"], r["lp"]] for r in rows]
    level_rows_ok = lp["level_rows"] == expected_level_rows
    checks.add(
        "lp_witness",
        "default_level_rows_match_dt_20",
        level_rows_ok and len(lp["level_rows"]) == 20,
        {"rows": len(lp["level_rows"]), "expected_rows": len(expected_level_rows)},
    )
    summary["level_rows"] = {
        "checked": len(lp["level_rows"]),
        "matched": 20 if level_rows_ok else 0,
    }

    # Reset/new-game matrix.
    reset_rows = lp["reset_cases"]
    reset_ok = 0
    reset_mismatches: List[str] = []
    for case in reset_rows:
        exp = reset_model(case, rows, rule)
        obs = case["observed"]
        diffs = {}
        for key, exp_val in exp.items():
            obs_val = obs.get(key)
            if obs_val != exp_val:
                diffs[key] = {"observed": obs_val, "expected": exp_val}
        if not diffs:
            reset_ok += 1
        else:
            reset_mismatches.append(f"{case['name']}: {diffs}")
    checks.add(
        "lp_witness",
        "reset_and_new_game_recompute_matrix",
        len(reset_rows) == 18 and reset_ok == 18 and not reset_mismatches,
        {"checked": len(reset_rows), "matched": reset_ok, "mismatches": reset_mismatches[:5]},
    )
    # Explicit pin for the three key LP bands + final-level hard override.
    reset_by_name = {c["name"]: c["observed"] for c in reset_rows}
    reset_pin_ok = (
        reset_by_name.get("normal_xp63_l3_lp1", {}).get("player_level") == 3
        and reset_by_name.get("normal_xp63_l3_lp1", {}).get("lp") == 1
        and reset_by_name.get("normal_xp63_l3_lp1", {}).get("max_lp") == 1
        and reset_by_name.get("hard_xp63_l2_lp0", {}).get("player_level") == 2
        and reset_by_name.get("hard_xp63_l2_lp0", {}).get("lp") == 0
        and reset_by_name.get("final_level_forces_hard_xp63_l2_lp0", {}).get("player_level") == 2
        and reset_by_name.get("final_level_forces_hard_xp63_l2_lp0", {}).get("lp") == 0
        and reset_by_name.get("normal_xp413_l10_lp3", {}).get("lp") == 3
    )
    checks.add(
        "lp_witness",
        "reset_lp_band_and_final_level_pins",
        reset_pin_ok,
        {
            "normal_xp63_l3_lp1": reset_by_name.get("normal_xp63_l3_lp1"),
            "hard_xp63_l2_lp0": reset_by_name.get("hard_xp63_l2_lp0"),
            "final_level_forces_hard_xp63_l2_lp0": reset_by_name.get(
                "final_level_forces_hard_xp63_l2_lp0"
            ),
        },
    )
    summary["reset_cases"] = {
        "checked": len(reset_rows),
        "matched": reset_ok,
        "mismatches": reset_mismatches[:5],
    }

    # AddBattleXP matrix.
    battle_rows = lp["battle_xp_cases"]
    battle_ok = 0
    battle_mismatches: List[str] = []
    for case in battle_rows:
        exp = battle_xp_model(case, rows, rule)
        diffs = {}
        if case["returned_total_xp"] != exp["returned_total_xp"]:
            diffs["returned_total_xp"] = {
                "observed": case["returned_total_xp"],
                "expected": exp["returned_total_xp"],
            }
        for section in ("observed", "result"):
            for key, exp_val in exp[section].items():
                obs_val = case[section].get(key)
                if obs_val != exp_val:
                    diffs[f"{section}.{key}"] = {"observed": obs_val, "expected": exp_val}
        if not diffs:
            battle_ok += 1
        else:
            battle_mismatches.append(f"{case['name']}: {diffs}")
    checks.add(
        "lp_witness",
        "add_battle_xp_matrix",
        len(battle_rows) == 16 and battle_ok == 16 and not battle_mismatches,
        {"checked": len(battle_rows), "matched": battle_ok, "mismatches": battle_mismatches[:5]},
    )
    battle_by_name = {c["name"]: c for c in battle_rows}
    battle_pin_ok = (
        battle_by_name.get("early_zero_clears_run_alcohol", {}).get("observed", {}).get("run_alcohol_consumed") == 0
        and battle_by_name.get("early_zero_clears_run_alcohol", {}).get("result", {}).get("leveled_up") is False
        and battle_by_name.get("negative_amount_clamps_zero", {}).get("result", {}).get("has_effective_xp") is False
        and battle_by_name.get("level_up_normal_to_l3_lp1", {}).get("observed", {}).get("lp") == 1
        and battle_by_name.get("lp_carry_clamped_old_lp", {}).get("observed", {}).get("lp") == 2
        and battle_by_name.get("lp_carry_gain", {}).get("observed", {}).get("lp") == 1
        and battle_by_name.get("no_level_up_at_max_stays", {}).get("result", {}).get("leveled_up") is False
        and battle_by_name.get("int_max_clamp", {}).get("returned_total_xp") == INT_MAX
    )
    checks.add(
        "lp_witness",
        "add_battle_xp_key_pins",
        battle_pin_ok,
        {
            "early_zero": battle_by_name.get("early_zero_clears_run_alcohol"),
            "lp_carry_gain": battle_by_name.get("lp_carry_gain"),
            "int_max_clamp": battle_by_name.get("int_max_clamp"),
        },
    )
    summary["battle_xp_cases"] = {
        "checked": len(battle_rows),
        "matched": battle_ok,
        "mismatches": battle_mismatches[:5],
    }

    return summary


# ---------------------------------------------------------------------------
# Ledger assembly
# ---------------------------------------------------------------------------


def build_ledger(
    exe_path: Path,
    source_root: Path,
    host_witness_source: str,
    host_witness_bytes: bytes,
) -> Dict[str, Any]:
    checks = CheckCollector()
    witness = json.loads(host_witness_bytes.decode("utf-8"))
    checks.add(
        "host_witness_input",
        "host_witness_schema",
        witness.get("schema") == "fix12c.agent40.host_witness.v1",
        {"schema": witness.get("schema")},
    )

    dt_path = source_root / DT_REL
    dt_bytes = dt_path.read_bytes()
    dt_sha = sha256_bytes(dt_bytes)
    dt = json.loads(dt_bytes.decode("utf-8"))
    checks.add(
        "datatable",
        "dt_sha256_pin",
        dt_sha == PINNED_DT_SHA256,
        {"sha256": dt_sha, "pinned": PINNED_DT_SHA256},
    )
    rows = load_level_rows(dt)
    row_count_ok = int(dt.get("rowCount", 0)) == 20 and len(rows) == 20
    checks.add(
        "datatable",
        "dt_row_count_20",
        row_count_ok,
        {"rowCount": dt.get("rowCount"), "parsed_rows": len(rows)},
    )
    bands = lp_bands(rows)
    expected_lp_by_level = {
        "1": 0, "2": 0, "3": 1, "4": 1, "5": 1,
        "6": 2, "7": 2, "8": 2, "9": 2,
        **{str(lv): 3 for lv in range(10, 21)},
    }
    bands_ok = (
        bands["lp_by_level"] == expected_lp_by_level
        and bands["lp_bands"]["0"]["ranges"] == ["1-2"]
        and bands["lp_bands"]["1"]["ranges"] == ["3-5"]
        and bands["lp_bands"]["2"]["ranges"] == ["6-9"]
        and bands["lp_bands"]["3"]["ranges"] == ["10-20"]
    )
    checks.add(
        "datatable",
        "dt_lp_bands_0_1_2_3",
        bands_ok,
        {"lp_bands": {k: v["ranges"] for k, v in bands["lp_bands"].items()}},
    )

    rule = load_rule_cdo(source_root)
    rule_ok = (
        rule["game_level_count"] == 5
        and abs(rule["xp_multiplier"] - 1.0) < 1e-9
        and rule["max_player_level_override"] == 0
    )
    checks.add(
        "datatable",
        "rule_cdo_defaults_checked",
        rule_ok,
        {
            "source": rule["source"],
            "game_level_count": rule["game_level_count"],
            "xp_multiplier": rule["xp_multiplier"],
            "max_player_level_override": rule["max_player_level_override"],
            "present": rule["present"],
        },
    )

    exe_info, disasm_results = collect_exe_checks(exe_path, checks)
    summary = verify_host_witness(witness, rows, rule, checks)

    failures = checks.failures()
    problems = list(disasm_results.get("problems", []))
    for failure in failures:
        problems.append(
            f"{failure['group']}/{failure['name']}: {json.dumps(failure.get('detail'), sort_keys=True)}"
        )
    # Deduplicate identical problem strings (disasm anchors are also in failures).
    dedup_problems: List[str] = []
    seen = set()
    for p in problems:
        if p not in seen:
            seen.add(p)
            dedup_problems.append(p)

    group_counts = checks.group_counts()
    total = len(checks.rows)
    passed = total - len(failures)
    verdict = "PASS" if not failures and not disasm_results.get("problems") else "FAIL"

    ledger: Dict[str, Any] = {
        "schema": LEDGER_SCHEMA,
        "task": "fix12c",
        "agent": 40,
        "role": "helper",
        "tool": "tools/parity/fix12c_agent40_independent_witness_ledger.py",
        "host_harness": "tools/parity/fix12c_agent40_host_witness.cpp",
        "exe": exe_info,
        "datatable": {
            "path": DT_REL.as_posix(),
            "sha256": dt_sha,
            "pinned_sha256": PINNED_DT_SHA256,
            "row_count": len(rows),
            "lp_by_level": bands["lp_by_level"],
            "lp_bands": {k: v["ranges"] for k, v in bands["lp_bands"].items()},
            "rows": [
                {
                    "level": r["level"],
                    "xp_to_this_level": r["xp"],
                    "xp_to_this_level_hard": r["xp_hard"],
                    "lp": r["lp"],
                }
                for r in rows
            ],
            "rule_cdo": rule,
        },
        "original_disasm": disasm_results,
        "host_witness": {
            "schema": witness.get("schema"),
            "source": host_witness_source,
            "bytes": len(host_witness_bytes),
            "sha256": sha256_bytes(host_witness_bytes),
            "summary": summary,
        },
        "checks": {
            "total": total,
            "passed": passed,
            "failed": len(failures),
            "groups": group_counts,
            "failures": failures[:25],
        },
        "problems": dedup_problems[:25],
        "residuals_blocked": RESIDUALS_BLOCKED,
        "verdict": verdict,
    }
    return ledger


def render_text(ledger: Dict[str, Any]) -> str:
    exe = ledger["exe"]
    dt = ledger["datatable"]
    dis = ledger["original_disasm"]
    hw = ledger["host_witness"]
    s = hw["summary"]
    checks = ledger["checks"]
    lines = [
        "fix12c agent-40 independent witness ledger",
        f"schema: {ledger['schema']}",
        f"exe: {exe['path']}",
        f"exe pins: size={exe['size']} ({'OK' if exe['size_ok'] else 'FAIL'}) "
        f"sha256={exe['sha256']} ({'OK' if exe['sha256_ok'] else 'FAIL'}) "
        f"image_base={exe['image_base']} ({'OK' if exe['image_base_ok'] else 'FAIL'})",
        f"tools: capstone={exe['capstone_version']} pefile={exe['pefile_version']}",
        f"F6 disasm anchors: {dis['anchor_checks']['passed']}/{dis['anchor_checks']['total']} "
        f"(thunk {dis['f6']['functions']['thunk']}, impl {dis['f6']['functions']['impl']}, "
        f"ChallengeCheck {dis['f6']['functions']['challenge_check']}, "
        f"ShippingDemoFlag bytes={dis['f6']['shipping_demo_flag_bytes']})",
        f"F6 strings: Continue={dis['f6']['strings']['continue']['target_va']}:"
        f"{dis['f6']['strings']['continue']['text']!r} "
        f"NewGame={dis['f6']['strings']['newgame']['target_va']}:"
        f"{dis['f6']['strings']['newgame']['text']!r}",
        f"LP disasm anchors: reset_core_apply_calls={dis['lp']['apply_level_row_calls_in_reset_core']} "
        f"direct_lp_writes={len(dis['lp']['reset_path_direct_lp_writes'])}",
        f"DT_PlayerLevelStatus: sha256={dt['sha256']} rows={dt['row_count']} "
        f"bands={dt['lp_bands']}",
        f"Rule CDO: {dt['rule_cdo']['source']} GameLevelCount={dt['rule_cdo']['game_level_count']} "
        f"XPMultiplier={dt['rule_cdo']['xp_multiplier']} "
        f"MaxPlayerLevelOverride={dt['rule_cdo']['max_player_level_override']}",
        f"host witness: schema={hw['schema']} bytes={hw['bytes']} sha256={hw['sha256']} source={hw['source']}",
        f"  F6 base rows: {s['base_rows']['matched']}/{s['base_rows']['checked']} "
        f"counts={s['base_rows']['counts']} harness_disagreements={s['base_rows']['harness_disagreements']}",
        f"  F6 raw byte rows: {s['raw_edge_rows']['matched']}/{s['raw_edge_rows']['checked']} "
        f"counts={s['raw_edge_rows']['counts']} harness_disagreements={s['raw_edge_rows']['harness_disagreements']}",
        f"  F6 ChallengeCheck rows: {s['challenge_checks']['matched']}/{s['challenge_checks']['checked']}",
        f"  F6 precedence witnesses: {s['precedence_witnesses']['matched']}/{s['precedence_witnesses']['checked']}",
        f"  F6 policy defaults: project-policy-present={s['policies']['present']} "
        f"default_ctx={s['policies']['default_ctx_output']!r} "
        f"forced_default_ctx={s['policies']['forced_default_ctx_output']!r}",
        f"  LP ctor defaults: {'OK' if s['ctor_defaults']['ok'] else 'FAIL'} "
        f"(lp={s['ctor_defaults']['observed']['snapshot']['lp']} "
        f"max_lp={s['ctor_defaults']['observed']['snapshot']['max_lp']} "
        f"level={s['ctor_defaults']['observed']['snapshot']['player_level']})",
        f"  LP level rows vs DT: {s['level_rows']['matched']}/{s['level_rows']['checked']}",
        f"  LP reset/new-game cases: {s['reset_cases']['matched']}/{s['reset_cases']['checked']}",
        f"  AddBattleXP cases: {s['battle_xp_cases']['matched']}/{s['battle_xp_cases']['checked']}",
        f"checks: {checks['passed']}/{checks['total']} passed, {checks['failed']} failed",
        f"RESULT: {ledger['verdict']}",
        "Residuals BLOCKED (not invented): "
        + ", ".join(sorted(ledger["residuals_blocked"].keys())),
    ]
    if ledger["problems"]:
        lines.append("problems:")
        for p in ledger["problems"]:
            lines.append(f"  - {p}")
    return "\n".join(lines) + "\n"


def offline_verify(ledger_path: Path) -> Tuple[bool, List[str]]:
    problems: List[str] = []
    if not ledger_path.exists():
        return False, [f"missing ledger: {ledger_path}"]
    raw = ledger_path.read_bytes()
    if b"\r\n" in raw:
        problems.append("ledger JSON has CRLF line endings (expected LF)")
    try:
        ledger = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # pragma: no cover - defensive
        return False, [f"invalid JSON: {exc}"]
    if ledger.get("schema") != LEDGER_SCHEMA:
        problems.append(f"schema mismatch: {ledger.get('schema')!r}")
    if ledger.get("task") != "fix12c" or ledger.get("agent") != 40:
        problems.append("task/agent mismatch")
    if ledger.get("verdict") != "PASS":
        problems.append(f"verdict is {ledger.get('verdict')!r}, expected PASS")
    if ledger.get("problems"):
        problems.append(f"ledger records {len(ledger['problems'])} problems")
    checks = ledger.get("checks", {})
    if checks.get("failed") != 0 or checks.get("passed") != checks.get("total"):
        problems.append(
            f"checks not all passing: passed={checks.get('passed')} total={checks.get('total')} failed={checks.get('failed')}"
        )
    exe = ledger.get("exe", {})
    if exe.get("sha256") != PINNED_EXE_SHA256 or exe.get("size") != PINNED_EXE_SIZE:
        problems.append("exe pin mismatch in ledger")
    if not (exe.get("size_ok") and exe.get("sha256_ok") and exe.get("image_base_ok")):
        problems.append("exe pin flags not all true")
    dt = ledger.get("datatable", {})
    if dt.get("sha256") != PINNED_DT_SHA256 or dt.get("row_count") != 20:
        problems.append("datatable pin/row count mismatch")
    s = ledger.get("host_witness", {}).get("summary", {})
    if s.get("base_rows", {}).get("counts") != {
        "From=NewGame?": 49,
        "From=Continue?": 4,
        "empty": 11,
    }:
        problems.append("F6 base counts mismatch (expected 49/4/11 for 64 rows)")
    if s.get("raw_edge_rows", {}).get("counts") != {
        "From=NewGame?": 40,
        "From=Continue?": 16,
        "empty": 39,
    }:
        problems.append("F6 raw edge counts mismatch (expected 40/16/39)")
    if s.get("reset_cases", {}).get("matched") != 18 or s.get("reset_cases", {}).get("checked") != 18:
        problems.append("reset matrix not 18/18")
    if s.get("battle_xp_cases", {}).get("matched") != 16 or s.get("battle_xp_cases", {}).get("checked") != 16:
        problems.append("add_battle_xp matrix not 16/16")
    for key in RESIDUALS_BLOCKED:
        if key not in ledger.get("residuals_blocked", {}):
            problems.append(f"residual {key} missing from residuals_blocked")
    return not problems, problems


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--host-witness-json", type=Path, default=None)
    parser.add_argument("--host-witness-exe", type=Path, default=None)
    parser.add_argument("--source-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--txt-out", type=Path, default=None)
    parser.add_argument("--offline-verify", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.offline_verify is not None:
        ok, problems = offline_verify(args.offline_verify)
        print(f"offline-verify {args.offline_verify}: {'PASS' if ok else 'FAIL'}")
        for p in problems:
            print(f"  - {p}")
        return 0 if ok else 1

    if args.host_witness_json is None and args.host_witness_exe is None:
        parser.error("provide --host-witness-json or --host-witness-exe (or use --offline-verify)")
    if not args.exe.exists():
        print(f"original exe missing: {args.exe}", file=sys.stderr)
        return 2

    if args.host_witness_json is not None:
        witness_bytes = args.host_witness_json.read_bytes()
        witness_source = str(args.host_witness_json)
    else:
        proc = subprocess.run(
            [str(args.host_witness_exe)],
            check=False,
            capture_output=True,
        )
        if proc.returncode != 0:
            print(
                f"host witness exe failed ({proc.returncode}): {proc.stderr.decode('utf-8', 'replace')}",
                file=sys.stderr,
            )
            return 2
        witness_bytes = proc.stdout
        witness_source = f"{args.host_witness_exe} (stdout)"

    ledger = build_ledger(args.exe, args.source_root, witness_source, witness_bytes)
    json_text = json.dumps(ledger, indent=2, sort_keys=False, ensure_ascii=False) + "\n"
    text = render_text(ledger)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_bytes(json_text.encode("utf-8"))
    if args.txt_out is not None:
        args.txt_out.parent.mkdir(parents=True, exist_ok=True)
        args.txt_out.write_bytes(text.encode("utf-8"))
    print(text, end="")
    if args.json_out is not None:
        print(f"json-out: {args.json_out} sha256={sha256_bytes(json_text.encode('utf-8'))}")
    if args.txt_out is not None:
        print(f"txt-out: {args.txt_out} sha256={sha256_bytes(text.encode('utf-8'))}")
    return 0 if ledger["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
