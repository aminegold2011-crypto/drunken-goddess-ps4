#!/usr/bin/env python3
"""Deterministic evidence probe for task p08 (recovered Fam/skill runtime).

Re-checks every claim in analysis/gameplay/fam_runtime_recovered.json against:

  * the original Windows UE 5.8 Shipping executable (raw PE parsing, stdlib
    only): exact image hash/size, 73 recovered native functions by VA, length,
    SHA-256 and direct call/jump targets, 33 UFunction wrapper thunks and their
    mode-shim chains, 109-entry native class table, class-name string
    constants, default difficulty modifiers, and every referenced VA mapped;
  * the 11 committed source manifests/extractions listed in source_files;
  * extracted cooked data for Fam skills, localization, main-game rule,
    levels, trick cut-in table, deck template, drinks and decoded Suggest
    switch cases (rule 0010, legacy placeholders);
  * the b17 manifest (20 gaps, trick/animation predicates) and
    fam_animations.json (604/604 validation, cut-in semantics);
  * all 136 test vectors across 14 groups executed through the reference model
    tools/gameplay/fam_runtime_model.py, including a selector fixture.

Usage (from the repo root):
    python tools/gameplay/fam_recovery_probe.py --write
    python tools/gameplay/fam_recovery_probe.py
    python tools/gameplay/fam_recovery_probe.py --repo PATH --exe PATH/TO/Shipping.exe

With --write the deterministic report is written to
analysis/gameplay/fam_runtime_probe.json (or --out PATH).  Without --write the
recomputed report must be byte-identical to the committed report.  The probe
exits non-zero if any check fails or the committed report is missing/stale.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(os.environ.get(
    "DG_ORIGINAL_EXE",
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
))
RECOVERED_REL = "analysis/gameplay/fam_runtime_recovered.json"
PROBE_REL = "analysis/gameplay/fam_runtime_probe.json"
MODEL_REL = "tools/gameplay/fam_runtime_model.py"
SCHEMA = "dgps4.fam-recovery-probe.v1"
GENERATOR = "tools/gameplay/fam_recovery_probe.py"

EXPECTED_EXE_BYTES = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_FUNCTION_TOTAL_BYTES = 22050

REQUIRED_SOURCES = [
    "analysis/gameplay/fam_runtime_manifest.json",
    "analysis/gameplay/fam_animations.json",
    "analysis/gameplay/event_scripts_decoded.json",
    "analysis/gameplay/classes.json",
    "analysis/gameplay/extracted/data/fam_skills.json",
    "analysis/gameplay/extracted/data/fam_trick_cutin.json",
    "analysis/gameplay/extracted/data/fam_skill_deck.json",
    "analysis/gameplay/extracted/data/main_game_rule.json",
    "analysis/gameplay/extracted/data/game_levels.json",
    "analysis/gameplay/extracted/data/drinks.json",
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
]

CHECKS: list[dict] = []


def check(check_id: str, actual, expected=True, detail: str | None = None) -> bool:
    ok = actual == expected
    CHECKS.append({
        "id": check_id,
        "ok": bool(ok),
        "expected": expected,
        "actual": actual,
        "detail": detail,
    })
    return ok


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def u64(data: bytes, off: int) -> int:
    return struct.unpack_from("<Q", data, off)[0]


def parse_pe(data: bytes) -> dict:
    if data[:2] != b"MZ":
        raise ValueError("not an MZ executable")
    e_lfanew = u32(data, 0x3C)
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        raise ValueError("missing PE signature")
    coff = e_lfanew + 4
    machine = u16(data, coff)
    section_count = u16(data, coff + 2)
    optional_size = u16(data, coff + 16)
    opt = coff + 20
    magic = u16(data, opt)
    if magic != 0x20B:
        raise ValueError(f"unexpected optional header magic 0x{magic:x}")
    image_base = u64(data, opt + 24)
    sections = []
    table = opt + optional_size
    for i in range(section_count):
        o = table + i * 40
        sections.append({
            "name": data[o:o + 8].rstrip(b"\0").decode("latin1"),
            "vsize": u32(data, o + 8),
            "va": u32(data, o + 12),
            "raw_size": u32(data, o + 16),
            "raw_ptr": u32(data, o + 20),
            "characteristics": u32(data, o + 36),
        })
    return {
        "machine": machine,
        "optional_magic": magic,
        "image_base": image_base,
        "sections": sections,
    }


def section_for(pe: dict, va: int):
    rva = va - pe["image_base"] if va >= pe["image_base"] else va
    for s in pe["sections"]:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["raw_size"]):
            return s, rva - s["va"]
    return None, None


def va_to_off(pe: dict, data_len: int, va: int) -> int:
    s, delta = section_for(pe, va)
    if s is None:
        raise ValueError(f"VA 0x{va:x} is not in any PE section")
    if delta >= s["raw_size"]:
        raise ValueError(f"VA 0x{va:x} is in uninitialized tail of {s['name']}")
    off = s["raw_ptr"] + delta
    if off >= data_len:
        raise ValueError(f"VA 0x{va:x} maps past end of file")
    return off


def read_va(data: bytes, pe: dict, va: int, n: int) -> bytes:
    off = va_to_off(pe, len(data), va)
    if off + n > len(data):
        raise ValueError(f"read 0x{n:x} at VA 0x{va:x} crosses end of file")
    return data[off:off + n]


def is_mapped_va(pe: dict, data_len: int, va: int) -> bool:
    if va == pe["image_base"]:
        return True  # PE headers at the image base
    try:
        va_to_off(pe, data_len, va)
        return True
    except ValueError:
        return False


def has_direct_target(code: bytes, base_va: int, target_va: int,
                      allow_call: bool = True, allow_jump: bool = True) -> bool:
    """Scan raw x86-64 bytes for a direct rel32 call/jmp (or rel8 jmp) to target."""
    for i in range(len(code) - 4):
        op = code[i]
        if (allow_call and op == 0xE8) or (allow_jump and op == 0xE9):
            rel = struct.unpack_from("<i", code, i + 1)[0]
            if base_va + i + 5 + rel == target_va:
                return True
    if allow_jump:
        for i in range(len(code) - 1):
            if code[i] == 0xEB:
                rel = struct.unpack_from("<b", code, i + 1)[0]
                if base_va + i + 2 + rel == target_va:
                    return True
    return False


def read_utf16z(data: bytes, pe: dict, va: int, max_bytes: int = 256) -> str:
    off = va_to_off(pe, len(data), va)
    raw = data[off:off + max_bytes]
    end = 0
    while end + 1 < len(raw) and (raw[end] != 0 or raw[end + 1] != 0):
        end += 2
    return raw[:end].decode("utf-16le", errors="replace")


# ---------------------------------------------------------------------------
# Embedded byte tables derived from the shipping executable with capstone
# (tools/gameplay/fam_recovery_probe.py verifies them using only stdlib).
FUNCTION_TABLE = {
    "0x144df1650": {"name": 'GetFamRuleGauge', "len": 7, "sha256": "4286c3e3ccc8c05dc85499f23d3ca270170eb2c701b5b0bd6d5c17c72d8a9ffb", "prefix": "8b8130060000c3", "calls": [], "jumps": []},
    "0x144df1660": {"name": 'GetFamRuleGaugeMax', "len": 45, "sha256": "9aa52cbfe9853d6bb71723d10b5ce8eded03ddea0e5ff60916bb1bc2f89531d6", "prefix": "488b81d002000048", "calls": [], "jumps": []},
    "0x144df2790": {"name": 'IsFamRuleGaugeFull', "len": 63, "sha256": "eb8be15587feecf8efcd573c539bdebef8104064cbe3fc9f922075690ff873bf", "prefix": "488b81d002000048", "calls": [], "jumps": []},
    "0x144df71f0": {"name": 'SetFamRuleGauge', "len": 104, "sha256": "7a473fdebe638c8a79db410cc96b0033319b31580288f6acc2cfac7e4531759c", "prefix": "4883ec284c8b81d0", "calls": ['0x142302eb0'], "jumps": ['0x144df720f']},
    "0x144deb110": {"name": 'AddFamRuleGauge', "len": 117, "sha256": "0cdc620e7949ed716b5c72d2b7d4922bf32ac0321cda74bec2f09b07add5424f", "prefix": "4c63c24c8bd185d2", "calls": [], "jumps": ['0x144deb133', '0x144df71f0']},
    "0x144df5cd0": {"name": 'ResetFamRuleGauge', "len": 199, "sha256": "b9801a35b852314cdfc2abfaa8a830a5da6dd1cf2eba3aacd9af7c01e31a7928", "prefix": "4883ec28488b81d0", "calls": ['0x142302eb0'], "jumps": ['0x144df5cf1', '0x144df71f0']},
    "0x144df2fa0": {"name": 'OnBartenderDrinkedForFamRuleGauge', "len": 267, "sha256": "b9deb5ba46ec5858e57911b4a50f1d1bdf5e65c5be56a0a6bb415b70d48aad8b", "prefix": "48895c240848896c", "calls": ['0x1411c4430', '0x141505fd0', '0x144df71f0'], "jumps": ['0x144df3005', '0x144df3041']},
    "0x144df0df0": {"name": 'GetCurrentFamAlcoholMax', "len": 219, "sha256": "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360", "prefix": "48895c241048896c", "calls": ['0x144de6b00', '0x144df17e0', '0x144e0a880', '0x144e0ab30'], "jumps": ['0x144df0e1d', '0x144df0eb6']},
    "0x144df1060": {"name": 'GetDrinkBlessingCount', "len": 124, "sha256": "dde32a5ba8f638c586aca5ac76522e68f00fc95c9806270d9b6614c9d2b999fb", "prefix": "8b81800100004c8b", "calls": [], "jumps": ['0x141504aa0']},
    "0x144df0bb0": {"name": 'GetBlessedAlcohol', "len": 81, "sha256": "a59b155b3a76f74f9115d6e46141a8205897ed216cfbef8a9c33568656fcfd4e", "prefix": "40534883ec20488b", "calls": ['0x144df1060'], "jumps": []},
    "0x144dec630": {"name": 'BlessDrinkByDrinkID', "len": 1684, "sha256": "1d2bb38d2723a660cd3ac3ffaf6e9183229a1f9c91c2ef9da8faf6c2d671c094", "prefix": "48895c2418488974", "calls": ['0x141149f80', '0x1411ede50', '0x1419ded60', '0x1419ef860', '0x144df1060'], "jumps": ['0x144dec6ae', '0x144dec6d6', '0x144dec8a0', '0x144decbe7', '0x144decca8']},
    "0x144df2f20": {"name": 'OnBartenderDrinkedForBlessing', "len": 126, "sha256": "ad0527d37bb89d6cf5d8cde479ef4be97b6c90ba09f26b87771696560aa4d9cb", "prefix": "48896c2418564883", "calls": ['0x1411c4430', '0x141505fd0', '0x144dec630'], "jumps": []},
    "0x144df71b0": {"name": 'SetFamDrinkBlessing', "len": 59, "sha256": "3075024081f0ecb336423a086c2b4863271be217f5e1b73e56c978de63b964fd", "prefix": "40534883ec20803d", "calls": ['0x14141a2a0', '0x141502df0'], "jumps": []},
    "0x144dedd40": {"name": 'ClearFamDrinkBlessing', "len": 61, "sha256": "ba48b0b862fb95f43901f5e56ebb6e849f69457d885c1480e777a4f93f934844", "prefix": "48895c2408574883", "calls": ['0x141504aa0', '0x141505fd0'], "jumps": []},
    "0x141505fd0": {"name": 'SharedFlagGet', "len": 82, "sha256": "0c8b53923cca9f9c489fba44dfca21064f089507fe193216771d09b3ba0067ce", "prefix": "448b41044585c074", "calls": [], "jumps": []},
    "0x144dcda50": {"name": 'IsFamSkillItemEligibleOuter', "len": 107, "sha256": "3343d32c934321fa79cdb34c0970e172cdad3ac69a9af00bb56f3c4f76010f48", "prefix": "48895c2408488974", "calls": ['0x144dce0f0'], "jumps": []},
    "0x144dce0f0": {"name": 'IsFamSkillItemEligibleInner', "len": 591, "sha256": "3d7657d893a174fb150162eef07733f8fd811bc1b43360b7d218545974145d44", "prefix": "48895c2418555657", "calls": ['0x1411400d0', '0x141151160', '0x1411c4430', '0x141265780', '0x1414ae5b0', '0x1414d5a90', '0x144cecea0', '0x1467ca450'], "jumps": ['0x144dce31c']},
    "0x144ded240": {"name": 'WeightScaling', "len": 107, "sha256": "57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5", "prefix": "440fb6c984c9745a", "calls": [], "jumps": []},
    "0x144df6270": {"name": 'SelectRandomFamSkillItemImpl', "len": 1495, "sha256": "4c7caee499d2110e09ef396626c4a53c99dfe6a44f1656d8e720cf5db1b5e008", "prefix": "488bc44c8948204c", "calls": ['0x14113f360', '0x14115d520', '0x1411c4430', '0x1414ae5b0', '0x1414d5a90', '0x144cfc2d0', '0x144dcda50', '0x144de61c0', '0x144de6360', '0x144ded240', '0x144df17e0', '0x144df2960', '0x144df35a0', '0x144df3e30', '0x144e0ab30', '0x144e0add0', '0x144e0aec0', '0x1467d6535'], "jumps": ['0x144df6334', '0x144df6367', '0x144df63cf', '0x144df659a', '0x144df65c6', '0x144df6671', '0x144df67e6']},
    "0x144df35a0": {"name": 'SelectFamSkillCombo', "len": 1756, "sha256": "860027eb55b6f41f9e303e19fd03ee6ee2f7fdc6be28a9843f1cbeaa933e72ca", "prefix": "4c89442418488954", "calls": ['0x14113f360', '0x14113fd70', '0x1411c4430', '0x144dcda50', '0x144de6230', '0x144de6270', '0x144de6360', '0x144ded3f0', '0x144df0840', '0x144df2960', '0x144df3e30', '0x1467d653b'], "jumps": ['0x144df36ef', '0x144df380b', '0x144df3875', '0x144df3914', '0x144df391c', '0x144df39c7', '0x144df3a2d', '0x144df3a98', '0x144df3b84']},
    "0x144df3e30": {"name": 'WeightedPick', "len": 627, "sha256": "29ca1cd9cf8dd6c3f68d77c600581ab3b37e8a259a47b67056e8342946dec446", "prefix": "4c8bdc49895b1857", "calls": ['0x14113f360', '0x1411400d0', '0x141173e50', '0x1411c4430', '0x144de6270'], "jumps": ['0x144df3fa2', '0x144df3fff', '0x144df4054']},
    "0x144df6c00": {"name": 'SelectRandomFamSkillItem', "len": 313, "sha256": "97867105486ac2630562dcbb9103d7722cba2e444d249c96fa1d36fb602eb385", "prefix": "4053555657415648", "calls": ['0x14141a2a0', '0x144df6270'], "jumps": ['0x144df6ce3']},
    "0x144df0ed0": {"name": 'GetCurrentFamSkills', "len": 147, "sha256": "84dce747fef06430bf83952b2a9e79f6ccaedd975034776a7d6beebb91fab259", "prefix": "48895c2410488974", "calls": ['0x14113f360'], "jumps": []},
    "0x144deb9c0": {"name": 'ApplyFamSkill', "len": 34, "sha256": "9a2f8003ff4a7ff0a816ed8038b3cd8ad1a4507b9e965de6cdc23a02581274e6", "prefix": "4885d27415483b91", "calls": [], "jumps": ['0x144deb9f0']},
    "0x144deb9f0": {"name": 'ApplyFamSkillCombo', "len": 401, "sha256": "63bb65a380822d62cf6a1d1eb6a6e6a3b4895853b9386af7e1bc8e16efb50578", "prefix": "48895c241048896c", "calls": ['0x14113f360', '0x14141a2a0', '0x144dcef70', '0x144dd0a40', '0x144dd0a60', '0x144dedb30'], "jumps": ['0x144debb2e', '0x144debb6e']},
    "0x144dcef70": {"name": 'ActivateFamSkillItem', "len": 69, "sha256": "a72ea4455cec0b9b6694c3af67c41776aaaf28ab36ad07bcb9d707c64a5ef4a3", "prefix": "48895c2408488974", "calls": ['0x144dce5f0'], "jumps": ['0x144dcefc0']},
    "0x144dce5f0": {"name": 'CalculateFamSkillRank', "len": 618, "sha256": "3165c7461f02cc82e93584dd78fade55bdaf30392b5c55446ac5cad53521fe3e", "prefix": "4c8bdc5641564883", "calls": ['0x14141a2a0', '0x142f072e0', '0x144cfba40', '0x144cfc2d0', '0x144d49b10', '0x144dce9d0', '0x144dcfc10', '0x144e0b7f0', '0x1467ca450'], "jumps": ['0x144dce687', '0x144dce6b3', '0x144dce6dd', '0x144dce821', '0x144dce83d']},
    "0x144dcefc0": {"name": 'ApplyFamSkillRankEffects', "len": 2600, "sha256": "65758ec77fb40e12e537f459bc270ee041be44821e65e5d993452e36ab66b3a4", "prefix": "488954241048894c", "calls": ['0x14113f360', '0x14113f800', '0x141151540', '0x1411c4430', '0x141304720', '0x14141a2a0', '0x1414efa90', '0x141502df0', '0x141504aa0', '0x141d96710', '0x1423dc270', '0x142f072e0', '0x144394060', '0x1448543e0', '0x14485e9b0', '0x14487b540', '0x1448810c0', '0x1448db090', '0x144ce7a90', '0x144cfe830', '0x144d01be0', '0x144d098d0', '0x144d18470', '0x144d37810', '0x144dcec50', '0x144dcfb80', '0x144dd01b0', '0x144dd0a40', '0x144dd0a60', '0x144df5fd0', '0x144dfb560'], "jumps": ['0x144dcf0ed', '0x144dcf119', '0x144dcf16c', '0x144dcf290', '0x144dcf451', '0x144dcf524', '0x144dcf578', '0x144dcf5d8', '0x144dcf6c2', '0x144dcf8b1', '0x144dcf986', '0x144dcf9a9']},
    "0x144dce340": {"name": 'ComputeCutInCategory', "len": 271, "sha256": "fc59e45466ecec45c7784f74d9d89cca8caf9a987aab797cfa4fc9d8f28d5640", "prefix": "48895c2410488b11", "calls": [], "jumps": []},
    "0x144d91720": {"name": 'FamTableLevelEvaluate', "len": 212, "sha256": "cfa7d642bf6b4dc59e4677786495a0a6111bbeb95b41078321a03c3afa5b0a1b", "prefix": "4889742410574883", "calls": ['0x14141a2a0', '0x142f072e0', '0x144cfba40', '0x144e0b900'], "jumps": ['0x14448d300', '0x144d9177b', '0x144d917a7']},
    "0x144d91840": {"name": 'FamTrickCutInEvaluate', "len": 124, "sha256": "729d658a2df2ce024aa0ba1237f56079d9155606780b6a93735db20501c9772b", "prefix": "40534883ec30488b", "calls": ['0x1411c4430', '0x144d56780', '0x144d56ca0', '0x144dce340', '0x144df0ed0'], "jumps": ['0x144d61630']},
    "0x144d61630": {"name": 'CompareOp64', "len": 76, "sha256": "00d60e1e640389f99d4fefb6283bcd770d44db52d56e10d5096e5edfffcaa0d2", "prefix": "80f90577414c8d0d", "calls": [], "jumps": []},
    "0x14448d300": {"name": 'CompareOp32', "len": 100, "sha256": "d3caaa2247df039def4b50aaf9d06cf6d7f676a2d7ddfc44fd9813e4fe35e665", "prefix": "80f90577414c8d0d", "calls": [], "jumps": []},
    "0x144df1400": {"name": 'GetFamRuleChangeCost', "len": 578, "sha256": "9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687", "prefix": "48895c241048896c", "calls": ['0x14141a2a0', '0x141502df0', '0x141504aa0', '0x144de6ab0', '0x144decd20', '0x144df0840', '0x144df0940', '0x144df17e0', '0x144e0a880', '0x144e0ab30', '0x144e0add0', '0x144e0aec0'], "jumps": ['0x144df148e', '0x144df14d7', '0x144df1502', '0x144df15b7', '0x144df15d3', '0x144df15e9', '0x144df1628']},
    "0x144df3310": {"name": 'PayFamRuleChangeCost', "len": 372, "sha256": "556c636fa3c8be74ae57b9faecfed3233a7fc387433df4876a8baa8a3f396d3a", "prefix": "405356574883ec30", "calls": ['0x14141a2a0', '0x144df1400', '0x144df17e0', '0x144df6270', '0x144e12810'], "jumps": []},
    "0x144df0840": {"name": 'GetSingleChangeCost', "len": 251, "sha256": "be298a015e75420c64fd62d6605099c37890f3ea46598028fe053d3896907987", "prefix": "4c8bdc49895b1049", "calls": ['0x1411c4430', '0x1414ae5b0', '0x1414c51d0', '0x1414d3910', '0x144cfc2d0'], "jumps": ['0x144df08fb']},
    "0x144df0940": {"name": 'GetComboChangeCost', "len": 412, "sha256": "8b5c0912a1c63c9ed5e197f22e6b4151ed67d2fc560cf0e961cc9456dcd7324b", "prefix": "488bc44889581048", "calls": ['0x1411c4430', '0x1414ae5b0', '0x1414c51d0', '0x1414d3910', '0x144cfc2d0'], "jumps": ['0x144df0a81', '0x144df0a95', '0x144df0ac6']},
    "0x144decd20": {"name": 'CostScaler', "len": 177, "sha256": "bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636", "prefix": "4883ec680f297424", "calls": [], "jumps": []},
    "0x144df0c30": {"name": 'GetRerollCost', "len": 244, "sha256": "fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940", "prefix": "48895c240848896c", "calls": ['0x144df0f90', '0x144df17e0', '0x144df1a10', '0x144e0ab30', '0x144e2da80'], "jumps": ['0x144decd20', '0x144df0cad', '0x144df0cd3']},
    "0x144e2da80": {"name": 'GetFreeRerollBonus', "len": 13, "sha256": "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973", "prefix": "8b81b40200000381", "calls": [], "jumps": []},
    "0x144df16c0": {"name": 'GetFreeChangeCountPerTurn', "len": 39, "sha256": "45719ad2545d53a99a33b6e76a9378d05d1711fd48c9073e3d4736f7ea573b24", "prefix": "4883ec28e8470300", "calls": ['0x144df1a10', '0x144e2da80'], "jumps": []},
    "0x144df1b70": {"name": 'GetTrickUseCoinCost', "len": 86, "sha256": "9d2e4e0e99862b71a523dd98189e1143c01979f1525626c9da99c56fa61e7074", "prefix": "40534883ec20488b", "calls": ['0x144df17e0', '0x144e0ab30'], "jumps": ['0x144decd20', '0x144df1b9a']},
    "0x144df1ac0": {"name": 'GetSuggestedFamSkillPartner', "len": 8, "sha256": "70a9cf8bd45b6584b8ab7caa3a274f009a2c3a4151d9f7192451e4edd3817dbc", "prefix": "488b8188060000c3", "calls": [], "jumps": []},
    "0x144df1ad0": {"name": 'GetCurrentOrSuggestedSkills', "len": 159, "sha256": "e84d43f69677c5a9cc5a7f6566e6f35e7106980d41f97fe562473755d853560c", "prefix": "48895c240848896c", "calls": ['0x14113f360'], "jumps": []},
    "0x144df17e0": {"name": 'GetSubsystemCtx', "len": 174, "sha256": "734799fd8031db1aa3f038bbd9660de8bc73356597037662db1db1020ff0296f", "prefix": "48895c2408574883", "calls": ['0x14141a2a0', '0x142f07690', '0x144cfba40'], "jumps": ['0x142f072e0', '0x144df1836', '0x144df1862']},
    "0x144df1a10": {"name": 'GetPlayerProgressFromObject', "len": 174, "sha256": "e8c2fcd9a7902bfe69f6ce023fdc6b4ee3656177b908c81d84400f3eba308b41", "prefix": "48895c2408574883", "calls": ['0x14141a2a0', '0x142f07690', '0x144cff6e0'], "jumps": ['0x142f072e0', '0x144df1a66', '0x144df1a92']},
    "0x144de6ab0": {"name": 'GetRoundCostBase', "len": 67, "sha256": "3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857", "prefix": "448b49384c8bc145", "calls": [], "jumps": ['0x144de6ae7']},
    "0x144de6b00": {"name": 'GetRoundData', "len": 55, "sha256": "6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215", "prefix": "448b41384c8bc945", "calls": [], "jumps": []},
    "0x144e0a880": {"name": 'GetCurrentGameLevel', "len": 11, "sha256": "a4a4f023dba0bbb7d3bc24dcb4ecf809742a02e56d3dcc668df67d5413d53836", "prefix": "8b919c010000e935", "calls": [], "jumps": ['0x144e0aec0']},
    "0x144e0add0": {"name": 'GetCurrentFamTableLevel', "len": 230, "sha256": "211df909bf558e4697bf6b793141be36d67495be720aa75f4c23e7af91a93fc8", "prefix": "40534883ec20488b", "calls": ['0x144480680', '0x144de6b00', '0x144e0aec0'], "jumps": []},
    "0x144e0b900": {"name": 'ResolveCurrentFamTableLevel', "len": 169, "sha256": "ce40ba7f413fa4860cf6af0da9d6fbb952a0e956232ab1936aa292a6576263aa", "prefix": "40534883ec20488b", "calls": ['0x144480680', '0x144de6b00', '0x144e0aec0'], "jumps": ['0x144e0add0']},
    "0x144e0aec0": {"name": 'ResolveGameLevelByIndex', "len": 187, "sha256": "3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384", "prefix": "4883ec284c8b81d0", "calls": ['0x1414ae5b0', '0x1414d5a90', '0x144d0c0f0'], "jumps": []},
    "0x144de61c0": {"name": 'GetDefaultDifficultyModifiers', "len": 98, "sha256": "c57886c03683553d7cc8af9ff03fe693879fb625db9e67c7c74cf4d514785af5", "prefix": "4883ec288b0d26d1", "calls": ['0x1467ca930', '0x1467ca9fc', '0x1467caa68'], "jumps": ['0x144de61e7']},
    "0x144e0ab30": {"name": 'GetActiveDifficultyModifiers', "len": 116, "sha256": "909afb2999b34de370c949181048aaf6771b894fbed5a01efdacda78465fddd5", "prefix": "40534883ec20488b", "calls": ['0x144480680'], "jumps": ['0x144de61c0']},
    "0x144de6360": {"name": 'IsFamSkillIgnoringAlcoholCondition', "len": 211, "sha256": "e76aca17150664c9072e2908f297ca30e5eb04aee5ca8e8a4ec14b212c1c6304", "prefix": "4889742410574883", "calls": ['0x1411c4430', '0x1414c51d0', '0x1414d3910', '0x144de6070'], "jumps": ['0x144de63ea']},
    "0x144de6270": {"name": 'GetItemWeightMultiplier', "len": 227, "sha256": "94f25b62160c9ea85fc26061477d3805f53613461ac2dd3187a37d63fe6a7232", "prefix": "4889742410574883", "calls": ['0x1411c4430', '0x1414c51d0', '0x1414d3910', '0x144de6070'], "jumps": ['0x144de6324']},
    "0x144de6230": {"name": 'GetComboWeightMultiplier', "len": 63, "sha256": "970603646a0ec779d72a5e151638c2930115e649befd96fb17c4044c9a6ce16b", "prefix": "40534883ec304889", "calls": ['0x144de5f80'], "jumps": []},
    "0x144df2960": {"name": 'ResolveFamSkillItemSoftPtr', "len": 123, "sha256": "8c91d3721d6d381ea5a1d18a2ff705922eda6aa4d7ab89eab9d33a5a8a106c60", "prefix": "48895c2408574883", "calls": ['0x1414ae5b0', '0x1414d5a90', '0x144cfc2d0'], "jumps": []},
    "0x144ded3f0": {"name": 'RandomPairCompatibilityPredicate', "len": 649, "sha256": "c7f67e6885fcb5672944fa1b294bc3fcd1f3656a42df23e1e9c49bda5e4be0cb", "prefix": "4c8bdc5553498d6b", "calls": ['0x141149f80', '0x141188830', '0x1411c4430', '0x144dcdc30', '0x1467ca450'], "jumps": ['0x144ded4ff', '0x144ded544', '0x144ded628', '0x144ded663']},
    "0x144dd55f0": {"name": 'ApplyPlayerMaxDownUnlessStronger', "len": 527, "sha256": "aa4ab7ab2e43b0e30d92a5de88d958981e75312ff550f44bbf3c02ec9bd639e2", "prefix": "40535541564883ec", "calls": ['0x141504aa0', '0x141505fd0', '0x144d49b10', '0x144da9860', '0x144deb260'], "jumps": ['0x141504aa0', '0x144dd566d', '0x144dd56b3', '0x144dd577f']},
    "0x144deb260": {"name": 'FemmeAccumulatorApply', "len": 145, "sha256": "382c6cf6870563cb7392739a96d25d50becea0f9290eea17ce262366a78e5d5a", "prefix": "85d20f8e88000000", "calls": ['0x144daafa0', '0x144df17e0', '0x144e0a180'], "jumps": []},
    "0x144dd2a20": {"name": 'LockRandomTrickType', "len": 1063, "sha256": "395632c1fdcdde6265b96e96afea07d0a32ef3de9ecce7367d624cf1c6ff2f41", "prefix": "405556488d6c24b1", "calls": ['0x14113f360', '0x14115d520', '0x141161ee0', '0x1411756b0', '0x1411c4430', '0x14141a2a0', '0x141502df0', '0x141504aa0', '0x1448810c0', '0x144b0b300', '0x144d49b10', '0x144dd00d0', '0x144df74b0', '0x144e0a9e0', '0x1467d6535'], "jumps": ['0x144dd2a8f', '0x144dd2ac4', '0x144dd2b0b', '0x144dd2c97', '0x144dd2d48']},
    "0x144d235b0": {"name": 'BuildEligibilityArgsAndCheck', "len": 182, "sha256": "f1e8e5c04fe9abf8d471ec6628682632339a627a87c93bf346717ce5c04f845b", "prefix": "48895c240848896c", "calls": ['0x1411c4430', '0x1414d5550', '0x1414d5580', '0x144dce0f0'], "jumps": ['0x144d23616']},
    "0x144d6c2b0": {"name": 'PlayFamTrickCutIn::Execute', "len": 601, "sha256": "ca460946110084e9e1f17f1de4bfa465c4fc84e9072bd08755d01b68093d8389", "prefix": "4056574883ec7848", "calls": ['0x1411c4430', '0x14141a2a0', '0x1414f4400', '0x141502df0', '0x142f072e0', '0x14447c740', '0x144484390', '0x144ce79b0', '0x144d01cd0', '0x144d56740', '0x144d56ca0', '0x144d58ca0', '0x144d6be80', '0x144dce340', '0x144dce450', '0x144df0ed0'], "jumps": ['0x144d6c323', '0x144d6c36c', '0x144d6c398', '0x144d6c3b5']},
    "0x144d6c8e0": {"name": 'PreloadFamTrickCutIn::Execute', "len": 385, "sha256": "4aa9401a174696983391ab5c93b82cb11a9b7376a69859ba479d455d66d42c6f", "prefix": "48895c2418488974", "calls": ['0x1411c4430', '0x14141a2a0', '0x142f072e0', '0x144484390', '0x144ce79b0', '0x144d01cd0', '0x144d56740', '0x144d56ca0', '0x144d590d0', '0x144dce340', '0x144dce450', '0x144df1ad0'], "jumps": ['0x144d6c95f', '0x144d6c9a3', '0x144d6c9cf']},
    "0x144d6bde0": {"name": 'PlayFamFlipbook::Execute', "len": 148, "sha256": "95f2a41f10858cb01442fe3f91112fb3d977480273607eef8440a8873b26c36a", "prefix": "48895c2408488974", "calls": ['0x144cf5940', '0x144d56740', '0x144d56c10', '0x144d6bd30'], "jumps": []},
    "0x144d6c540": {"name": 'PlaySearchFamAnim::Execute', "len": 52, "sha256": "8848b159b7964991e204cc2c279e269e60b4a20aa7c6a289a47bfb8c5c89d9a4", "prefix": "40534883ec20488b", "calls": ['0x144d56740', '0x144d573c0'], "jumps": ['0x144d6a3b0']},
    "0x144d6a3b0": {"name": 'PlayFamAnim::Execute', "len": 539, "sha256": "d4b3ad3258c1e42d428dbc20a5842d777b31758ec0f76dcc828de7f2092f6cf2", "prefix": "48895c2410488974", "calls": ['0x141304350', '0x14141a2a0', '0x14447cc20', '0x144484390', '0x144c9b3c0', '0x144ce4430', '0x144d563d0', '0x144d56740', '0x144d56c10', '0x144d6a1e0', '0x144daf560', '0x144daf620'], "jumps": ['0x144d6a452', '0x144d6a4d8', '0x144d6a552', '0x144d6a5b5']},
    "0x144d6c720": {"name": 'PreloadFamAnim::Execute', "len": 258, "sha256": "a94cd430a7286cfb74d1baf234e31f5dbcdfca688b8fd5a6a416595a8c473fcb", "prefix": "48895c2410574883", "calls": ['0x141304350', '0x14141a2a0', '0x144c9b3c0', '0x144d563d0', '0x144d56740', '0x144d56c10', '0x144d6c610', '0x144db02b0'], "jumps": ['0x144d6c79a']},
    "0x144d6a5d0": {"name": 'PlayFamAnimNoVoice::Handle', "len": 49, "sha256": "adb909d27eb1a9f0b0ecf06ed13dd1e5ca3462497af57ee4917e406bf4683aad", "prefix": "40534883ec2080b9", "calls": ['0x144d6a1e0'], "jumps": ['0x144d56700']},
    "0x144d6b0a0": {"name": 'PlayFamAnimKeepCamera::Handle', "len": 78, "sha256": "d55773d8de36b4db475df7a5b49126987daa5080105b3783d06f67f13bc840a0", "prefix": "40534883ec20488b", "calls": ['0x144d6aad0'], "jumps": ['0x144d6b6a0']},
    "0x144d6a610": {"name": 'PlayFamAnimNoVoice?::Handle2', "len": 195, "sha256": "a01cbab39555e4deb6bfb44394a723fc5aca9c005ce4215027db54e69b09be7a", "prefix": "40534883ec2080b9", "calls": ['0x144d56740', '0x144d56c10', '0x144d6a1e0', '0x144da0a40', '0x144dae870'], "jumps": ['0x144d56700', '0x144d6a664']},
    "0x144d6c830": {"name": 'PlayFamAnim?::Handle3', "len": 49, "sha256": "25c00a239d483df75fc4f5102256eb81b62382ca670d436c9f552875aad018ee", "prefix": "40534883ec2080b9", "calls": ['0x144d6c610'], "jumps": ['0x144d56700']},
}

WRAPPER_TABLE = {
    "0x144d1b7f0": {"name": 'AddFamRuleGauge', "impl": "0x144deb110", "target": '0x144deb110', "len": 131, "sha256": "70a6a557323de454e98e4b91e574ed983198f9c9be02cd1a00f96fd7213d0f8d"},
    "0x144d279a0": {"name": 'SelectRandomFamSkillItem', "impl": "0x144df6c00", "target": '0x144df6c00', "len": 44, "sha256": "bee23ae3fa2b56400c01545e40c7ca2208e05d02ad22ecc7682c11e29fbb0b4c"},
    "0x144d1f740": {"name": 'GetFamRuleChangeCost', "impl": "0x144df1400", "target": '0x144df1400', "len": 43, "sha256": "9997581c81dd5c348045614cff8b9e5fba68f5e80ccabceecec976209b8a99b8"},
    "0x144d26100": {"name": 'PayFamRuleChangeCost', "impl": "0x144df3310", "target": '0x144df3310', "len": 43, "sha256": "918b16d0c8ec83c948712a7241ff2fb00bc747873bea1038ec913909f15aa4ab"},
    "0x144d1f770": {"name": 'GetFamRuleGauge', "impl": "0x144df1650", "target": '0x144df1650', "len": 43, "sha256": "62f92fc1505fabc821280de2dd9e65ebbd097495c03a5d558f7b861dbdbe1419"},
    "0x144d1f7a0": {"name": 'GetFamRuleGaugeMax', "impl": "0x144df1660", "target": '0x144df1660', "len": 43, "sha256": "84ff9615feed8ab513914fa99b69d82315ad8f0e15e32773c6af63b984b77a53"},
    "0x144d239a0": {"name": 'IsFamRuleGaugeFull', "impl": "0x144df2790", "target": '0x144df2790', "len": 43, "sha256": "b5c54d5d001dbd270626298674ca22fc2eb22016003fb1728cda797058ab9443"},
    "0x144d273a0": {"name": 'ResetFamRuleGauge', "impl": "0x144df5cd0", "target": '0x144df5cd0', "len": 107, "sha256": "305406dfec3edbe8fa07b5b861a988354e95f9edc7918229f8aca17f4246655e"},
    "0x144d23930": {"name": 'IsFamDrinkBlessingActive', "impl": "0x141505fd0", "target": '0x141505fd0', "len": 50, "sha256": "ee801b313328a9adb347ab7c77930b221a07ff0c4b52de54db588dca6957b479"},
    "0x144d1d540": {"name": 'ClearFamDrinkBlessing', "impl": "0x144dedd40", "target": '0x144dedd40', "len": 133, "sha256": "cf4da4c013eb2fd7f277e6a0251c3516ffee9780a3f2cb28cc32793b6f328a3e"},
    "0x144d286e0": {"name": 'SetFamDrinkBlessing', "impl": "0x144df71b0", "target": '0x144df71b0', "len": 133, "sha256": "7a82c4a9f987ec9a8fcac7ae21ca4afb5668c1cd101e52ed1b9feb92bbb67b92"},
    "0x144d1c610": {"name": 'BlessDrinkByDrinkID', "impl": "0x144dec630", "target": '0x144dec630', "len": 146, "sha256": "fee4ea5980faec6d0dada5967523a051c1f28ef0b3d3b359930a3deabd8293c4"},
    "0x144d1e5a0": {"name": 'GetBlessedAlcohol', "impl": "0x144df0bb0", "target": '0x144df0bb0', "len": 148, "sha256": "8bbc3b2b5cc4d3dddcf964a80cf0e0c31c78ed185987b86ef35dcbf736a544c3"},
    "0x144d1f240": {"name": 'GetDrinkBlessingCount', "impl": "0x144df1060", "target": '0x144df1060', "len": 146, "sha256": "03f9a6e5cef839becf61b96137e2fae72f65cede6e51d44db73bf18d1050a063"},
    "0x144d1bf50": {"name": 'ApplyFamSkill', "impl": "0x144deb9c0", "target": '0x144deb9c0', "len": 133, "sha256": "c90f20c759dd6b6a8df5f9b116d207b9e94621c9954ae0ad39bbb8cd78d22393"},
    "0x144d1bfe0": {"name": 'ApplyFamSkillCombo', "impl": "0x144deb9f0", "target": '0x144deb9f0', "len": 201, "sha256": "de3eafda9621905b46f7c3da4208f2fa239e20f8081c2da95646c4e3af5b488c"},
    "0x144d1ec20": {"name": 'GetCurrentFamAlcoholMax', "impl": "0x144df0df0", "target": '0x144df0df0', "len": 43, "sha256": "6897b0acb6ae20b0f866d9575369259d6a3651c59a47f444a3bb791a340ad33d"},
    "0x144d1f860": {"name": 'GetFreeChangeCountPerTurn', "impl": "0x144df16c0", "target": '0x144df16c0', "len": 43, "sha256": "7fc8f7a767dd9d77c5f1329354cfe1a3e712c9f0c3d268775db464090b6a7481"},
    "0x144d21940": {"name": 'GetSuggestedFamSkillPartner', "impl": "0x144df1ac0", "target": '0x144df1ac0', "len": 44, "sha256": "10d222d3917a309ee5ee1ed7eb4dd24046a446d7a1c21db4ccc21e8ef6fba2fc"},
    "0x144d21c80": {"name": 'GetTrickUseCoinCost', "impl": "0x144df1b70", "target": '0x144df1b70', "len": 43, "sha256": "af347882ab4afbb51e29f924f0325dcd182030648c86e597deee2e47cd9ad15d"},
    "0x144d1e9f0": {"name": 'GetCoinChangeFamRuleCost', "impl": "0x144df0c30", "target": '0x144df0c30', "len": 146, "sha256": "944831f2bddafd0a239d3777b143b04078fdaf931d1e4c13b463878e9beabc00"},
    "0x144d1ec50": {"name": 'GetCurrentFamSkills', "impl": "0x144df0ed0", "target": '0x144df0ed0', "len": 122, "sha256": "3886bb4467f8ded186436a23e04e9c57b458aab84e531433335a71303dafd633"},
    "0x144d24f40": {"name": 'OnBartenderDrinkedForFamRuleGauge', "impl": "0x144df2fa0", "target": '0x144df2fa0', "len": 259, "sha256": "7b2204b1d4ebdea65cc956d303bbcf70e2109f4d69081aace816049f3ba6bcac"},
    "0x144d24e30": {"name": 'OnBartenderDrinkedForBlessing', "impl": "0x144df2f20", "target": '0x144df2f20', "len": 259, "sha256": "9017c816e5b422a511bd267086fd592207306423f4cd1dd24cf26af08f2f2faa"},
    "0x144cf92b0": {"name": 'Famme? mode0 wrapper A', "impl": "0x144dd55f0", "target": '0x144dd5090', "len": 198, "sha256": "8578dc3ffd77057b69af467da4c4b06293ed460fc140c3c436891ba8e0812159"},
    "0x144cf96d0": {"name": 'Famme? mode1 wrapper B', "impl": "0x144dd55f0", "target": '0x144dd50a0', "len": 198, "sha256": "451dd07909bb3f85689e037e210893dd27b8c4f3016777138ae0bed3e18d12d4"},
    "0x144cf83a0": {"name": 'LockRandomTrickType', "impl": "0x144dd2a20", "target": '0x144dd2a20', "len": 236, "sha256": "9cc1776c6409f09dc6c837a762361798ef95673e3f2c16d5d41505de9fc97cab"},
    "0x144dd5090": {"name": 'ApplyPlayerMaxDownUnlessStronger mode0', "impl": "0x144dd55f0", "target": '0x144dd55f0', "len": 496, "sha256": "8118b5a1a91dd3a27d5e0c15d2c4829033477fbdf6f84eeb50d6472b8674ab7a"},
    "0x144dd50a0": {"name": 'ApplyPlayerMaxDownUnlessStronger mode1', "impl": "0x144dd55f0", "target": '0x144dd55f0', "len": 499, "sha256": "8d8b65e429ccc7074ff8c7e24e352007d2505a74dfb4c98eb5ab655705bed2cd"},
    "0x144cdbb40": {"name": 'PlayFamAnimNoVoice handler', "impl": "0x144d6a5d0", "target": '0x144d6a5d0', "len": 354, "sha256": "da0e5e0b0b7e77cf18dfd4d641d48223ae06d4b8b8facf0e1a41fd1c6538cc32"},
    "0x144cdbb80": {"name": 'PlayFamAnimKeepCamera handler', "impl": "0x144d6b0a0", "target": '0x144d6b0a0', "len": 290, "sha256": "09c46f656c19f65561dea9cb6b3f15d1d86bd6378dd81694a9c4a58bcd6c0836"},
    "0x144cdbd60": {"name": 'PlayFamAnim handler C', "impl": "0x144d6a610", "target": '0x144d6a610', "len": 242, "sha256": "20ab9770d1c7594f381f0b7ff0d468ec689f9f017c2c61edbbcc23f0836afaaa"},
    "0x144cdbcb0": {"name": 'PlayFamAnim handler D', "impl": "0x144d6c830", "target": '0x144d6c830', "len": 165, "sha256": "4f57619c4f20ce839ce2fbb58f586c1f0d99d9101e42f83cb0b4e04e9d5eed00"},
}

WRAPPER_TABLE = {
    "0x144d1b7f0": {"name": 'AddFamRuleGauge', "impl": "0x144deb110", "target": '0x144deb110', "len": 131, "sha256": "70a6a557323de454e98e4b91e574ed983198f9c9be02cd1a00f96fd7213d0f8d", "prefix": "48895c2408488974"},
    "0x144d279a0": {"name": 'SelectRandomFamSkillItem', "impl": "0x144df6c00", "target": '0x144df6c00', "len": 44, "sha256": "bee23ae3fa2b56400c01545e40c7ca2208e05d02ad22ecc7682c11e29fbb0b4c", "prefix": "40534883ec20488b"},
    "0x144d1f740": {"name": 'GetFamRuleChangeCost', "impl": "0x144df1400", "target": '0x144df1400', "len": 43, "sha256": "9997581c81dd5c348045614cff8b9e5fba68f5e80ccabceecec976209b8a99b8", "prefix": "40534883ec20488b"},
    "0x144d26100": {"name": 'PayFamRuleChangeCost', "impl": "0x144df3310", "target": '0x144df3310', "len": 43, "sha256": "918b16d0c8ec83c948712a7241ff2fb00bc747873bea1038ec913909f15aa4ab", "prefix": "40534883ec20488b"},
    "0x144d1f770": {"name": 'GetFamRuleGauge', "impl": "0x144df1650", "target": '0x144df1650', "len": 43, "sha256": "62f92fc1505fabc821280de2dd9e65ebbd097495c03a5d558f7b861dbdbe1419", "prefix": "40534883ec20488b"},
    "0x144d1f7a0": {"name": 'GetFamRuleGaugeMax', "impl": "0x144df1660", "target": '0x144df1660', "len": 43, "sha256": "84ff9615feed8ab513914fa99b69d82315ad8f0e15e32773c6af63b984b77a53", "prefix": "40534883ec20488b"},
    "0x144d239a0": {"name": 'IsFamRuleGaugeFull', "impl": "0x144df2790", "target": '0x144df2790', "len": 43, "sha256": "b5c54d5d001dbd270626298674ca22fc2eb22016003fb1728cda797058ab9443", "prefix": "40534883ec20488b"},
    "0x144d273a0": {"name": 'ResetFamRuleGauge', "impl": "0x144df5cd0", "target": '0x144df5cd0', "len": 26, "sha256": "a114f583148c902a6262003a80f8d3cde9c8b0b24c2cb9f2fa945ea05a3ed3d1", "prefix": "488b42204533c048"},
    "0x144d23930": {"name": 'IsFamDrinkBlessingActive', "impl": "0x141505fd0", "target": '0x141505fd0', "len": 50, "sha256": "ee801b313328a9adb347ab7c77930b221a07ff0c4b52de54db588dca6957b479", "prefix": "40534883ec20488b"},
    "0x144d1d540": {"name": 'ClearFamDrinkBlessing', "impl": "0x144dedd40", "target": '0x144dedd40', "len": 133, "sha256": "cf4da4c013eb2fd7f277e6a0251c3516ffee9780a3f2cb28cc32793b6f328a3e", "prefix": "48895c2408488974"},
    "0x144d286e0": {"name": 'SetFamDrinkBlessing', "impl": "0x144df71b0", "target": '0x144df71b0', "len": 133, "sha256": "7a82c4a9f987ec9a8fcac7ae21ca4afb5668c1cd101e52ed1b9feb92bbb67b92", "prefix": "48895c2408488974"},
    "0x144d1c610": {"name": 'BlessDrinkByDrinkID', "impl": "0x144dec630", "target": '0x144dec630', "len": 146, "sha256": "fee4ea5980faec6d0dada5967523a051c1f28ef0b3d3b359930a3deabd8293c4", "prefix": "48895c240848896c"},
    "0x144d1e5a0": {"name": 'GetBlessedAlcohol', "impl": "0x144df0bb0", "target": '0x144df0bb0', "len": 148, "sha256": "8bbc3b2b5cc4d3dddcf964a80cf0e0c31c78ed185987b86ef35dcbf736a544c3", "prefix": "48895c240848896c"},
    "0x144d1f240": {"name": 'GetDrinkBlessingCount', "impl": "0x144df1060", "target": '0x144df1060', "len": 146, "sha256": "03f9a6e5cef839becf61b96137e2fae72f65cede6e51d44db73bf18d1050a063", "prefix": "48895c240848896c"},
    "0x144d1bf50": {"name": 'ApplyFamSkill', "impl": "0x144deb9c0", "target": '0x144deb9c0', "len": 133, "sha256": "c90f20c759dd6b6a8df5f9b116d207b9e94621c9954ae0ad39bbb8cd78d22393", "prefix": "48895c2408488974"},
    "0x144d1bfe0": {"name": 'ApplyFamSkillCombo', "impl": "0x144deb9f0", "target": '0x144deb9f0', "len": 201, "sha256": "de3eafda9621905b46f7c3da4208f2fa239e20f8081c2da95646c4e3af5b488c", "prefix": "48895c2408488974"},
    "0x144d1ec20": {"name": 'GetCurrentFamAlcoholMax', "impl": "0x144df0df0", "target": '0x144df0df0', "len": 43, "sha256": "6897b0acb6ae20b0f866d9575369259d6a3651c59a47f444a3bb791a340ad33d", "prefix": "40534883ec20488b"},
    "0x144d1f860": {"name": 'GetFreeChangeCountPerTurn', "impl": "0x144df16c0", "target": '0x144df16c0', "len": 43, "sha256": "7fc8f7a767dd9d77c5f1329354cfe1a3e712c9f0c3d268775db464090b6a7481", "prefix": "40534883ec20488b"},
    "0x144d21940": {"name": 'GetSuggestedFamSkillPartner', "impl": "0x144df1ac0", "target": '0x144df1ac0', "len": 44, "sha256": "10d222d3917a309ee5ee1ed7eb4dd24046a446d7a1c21db4ccc21e8ef6fba2fc", "prefix": "40534883ec20488b"},
    "0x144d21c80": {"name": 'GetTrickUseCoinCost', "impl": "0x144df1b70", "target": '0x144df1b70', "len": 43, "sha256": "af347882ab4afbb51e29f924f0325dcd182030648c86e597deee2e47cd9ad15d", "prefix": "40534883ec20488b"},
    "0x144d1e9f0": {"name": 'GetCoinChangeFamRuleCost', "impl": "0x144df0c30", "target": '0x144df0c30', "len": 146, "sha256": "944831f2bddafd0a239d3777b143b04078fdaf931d1e4c13b463878e9beabc00", "prefix": "48895c240848896c"},
    "0x144d1ec50": {"name": 'GetCurrentFamSkills', "impl": "0x144df0ed0", "target": '0x144df0ed0', "len": 122, "sha256": "3886bb4467f8ded186436a23e04e9c57b458aab84e531433335a71303dafd633", "prefix": "48895c2408574883"},
    "0x144d24f40": {"name": 'OnBartenderDrinkedForFamRuleGauge', "impl": "0x144df2fa0", "target": '0x144df2fa0', "len": 259, "sha256": "7b2204b1d4ebdea65cc956d303bbcf70e2109f4d69081aace816049f3ba6bcac", "prefix": "48895c240848896c"},
    "0x144d24e30": {"name": 'OnBartenderDrinkedForBlessing', "impl": "0x144df2f20", "target": '0x144df2f20', "len": 259, "sha256": "9017c816e5b422a511bd267086fd592207306423f4cd1dd24cf26af08f2f2faa", "prefix": "48895c240848896c"},
    "0x144cf92b0": {"name": 'Famme? mode0 wrapper A', "impl": "0x144dd55f0", "target": '0x144dd5090', "len": 198, "sha256": "8578dc3ffd77057b69af467da4c4b06293ed460fc140c3c436891ba8e0812159", "prefix": "48895c2408488974"},
    "0x144cf96d0": {"name": 'Famme? mode1 wrapper B', "impl": "0x144dd55f0", "target": '0x144dd50a0', "len": 198, "sha256": "451dd07909bb3f85689e037e210893dd27b8c4f3016777138ae0bed3e18d12d4", "prefix": "48895c2408488974"},
    "0x144cf83a0": {"name": 'LockRandomTrickType', "impl": "0x144dd2a20", "target": '0x144dd2a20', "len": 26, "sha256": "1d04897288e3313a4ffd673d03f662a60ff335140aa851f96d3fd11ff1d9fd9a", "prefix": "488b42204533c048"},
    "0x144dd5090": {"name": 'ApplyPlayerMaxDownUnlessStronger mode0', "impl": "0x144dd55f0", "target": '0x144dd55f0', "len": 7, "sha256": "60af6d187cc10b4f90aef16370a536f6221af0749302372c152dba0af2972424", "prefix": "33d2e959050000"},
    "0x144dd50a0": {"name": 'ApplyPlayerMaxDownUnlessStronger mode1', "impl": "0x144dd55f0", "target": '0x144dd55f0', "len": 7, "sha256": "e195f1c82c3498b95437c325bbdc00d53f27988c4121b355ab2b828c353cb8f4", "prefix": "b201e949050000"},
    "0x144cdbb40": {"name": 'PlayFamAnimNoVoice handler', "impl": "0x144d6a5d0", "target": '0x144d6a5d0', "len": 26, "sha256": "df2ff1380d78f9840b6471cf7e54cf7b6066e105b113fd8fe73fade506f758b9", "prefix": "488b42204533c048"},
    "0x144cdbb80": {"name": 'PlayFamAnimKeepCamera handler', "impl": "0x144d6b0a0", "target": '0x144d6b0a0', "len": 26, "sha256": "5ea5fa1c1783d369bdc26be1548450d3846ca0dfc7ff3a58d469a13fdab3ce3d", "prefix": "488b42204533c048"},
    "0x144cdbd60": {"name": 'PlayFamAnim handler C', "impl": "0x144d6a610", "target": '0x144d6a610', "len": 26, "sha256": "254910647ac4202fdf8d914162f75045e34c1b1a6c6d200be548386453fa3947", "prefix": "488b42204533c048"},
    "0x144cdbcb0": {"name": 'PlayFamAnim handler D', "impl": "0x144d6c830", "target": '0x144d6c830', "len": 26, "sha256": "e5bcfd6f65cd6ee6aede7628f12466ab07b6f6e1682878257194d8c919cb579b", "prefix": "488b42204533c048"},
}



# ---------------------------------------------------------------------------
# Native executable checks
# ---------------------------------------------------------------------------
def verify_native(data: bytes, pe: dict, recovered: dict, exe_path: Path) -> dict:
    exe = recovered["source_exe"]
    check("exe.bytes", len(data), EXPECTED_EXE_BYTES)
    check("exe.sha256", sha256_hex(data), EXPECTED_EXE_SHA256)
    check("exe.image_base", hex(pe["image_base"]), hex(EXPECTED_IMAGE_BASE))
    check("exe.source.image_base", exe.get("image_base"), hex(EXPECTED_IMAGE_BASE))
    check("exe.source.bytes", exe.get("bytes"), EXPECTED_EXE_BYTES)
    check("exe.source.sha256", exe.get("sha256"), EXPECTED_EXE_SHA256)
    check("exe.source.basename", Path(exe.get("path", "")).name, exe_path.name)
    check("exe.machine", hex(pe["machine"]), "0x8664")
    check("exe.optional_magic", hex(pe["optional_magic"]), "0x20b")

    text = next((s for s in pe["sections"] if s["name"] == ".text"), None)
    check("exe.section.text_present", text is not None)
    if text is not None:
        check("exe.section.text_va", hex(pe["image_base"] + text["va"]), "0x140001000")
        check("exe.section.text_vsize", hex(text["vsize"]), "0x68efbac")
    rdata = next((s for s in pe["sections"] if s["name"] == ".rdata"), None)
    dsec = next((s for s in pe["sections"] if s["name"] == ".data"), None)
    check("exe.section.rdata_va", hex(pe["image_base"] + rdata["va"]) if rdata else None, "0x1468f1000")
    check("exe.section.data_va", hex(pe["image_base"] + dsec["va"]) if dsec else None, "0x14862c000")
    check("exe.section.pdata_present", any(s["name"] == ".pdata" for s in pe["sections"]), True)

    # --- 73 recovered functions ---
    json_fns = {f["va"]: f for f in recovered["functions"]}
    missing, extra, mismatches, not_in_text = [], [], [], []
    total_bytes = 0
    for va, info in FUNCTION_TABLE.items():
        total_bytes += info["len"]
        jf = json_fns.get(va)
        if jf is None:
            missing.append(va)
        elif jf.get("name") != info["name"]:
            mismatches.append(va)
        sec, _ = section_for(pe, int(va, 16))
        if sec is None or sec["name"] != ".text":
            not_in_text.append(va)
            continue
        try:
            code = read_va(data, pe, int(va, 16), info["len"])
        except ValueError:
            not_in_text.append(va)
            continue
        check(f"native.fn.{va}.sha256", sha256_hex(code), info["sha256"],
              f"{info['name']} len={info['len']}")
        missing_tgts = []
        for t in info["calls"]:
            if not has_direct_target(code, int(va, 16), int(t, 16), allow_call=True, allow_jump=False):
                missing_tgts.append("call:" + t)
        for t in info["jumps"]:
            if not has_direct_target(code, int(va, 16), int(t, 16), allow_call=False, allow_jump=True):
                missing_tgts.append("jmp:" + t)
        check(f"native.fn.{va}.targets", missing_tgts, [], info["name"])
    for va in json_fns:
        if va not in FUNCTION_TABLE:
            extra.append(va)
    check("native.functions.count", len(FUNCTION_TABLE), 73)
    check("native.functions.json_count", len(recovered["functions"]), 73)
    check("native.functions.bytes_total", total_bytes, EXPECTED_FUNCTION_TOTAL_BYTES)
    check("native.functions.missing_from_json", missing, [])
    check("native.functions.extra_in_json", extra, [])
    check("native.functions.name_mismatches", mismatches, [])
    check("native.functions.all_in_text", not_in_text, [])
    check("native.functions.json_keys",
          sorted({k for f in recovered["functions"] for k in f}),
          sorted(["va", "name", "semantics", "args", "returns", "confidence"]))
    check("native.functions.confidence",
          sorted({f.get("confidence") for f in recovered["functions"]}),
          ["confirmed_by_disassembly"])
    empty_sem = [f["va"] for f in recovered["functions"]
                 if not str(f.get("semantics", "")).strip()
                 or not str(f.get("args", "")).strip()
                 or not str(f.get("returns", "")).strip()]
    check("native.functions.nonempty_fields", empty_sem, [])

    # --- 33 UFunction wrapper thunks ---
    wjson = {w["wrapper_va"]: w for w in recovered["wrapper_map"]}
    w_missing, w_extra, w_name_mismatch, w_impl_mismatch = [], [], [], []
    w_not_text, w_chains = [], []
    for va, info in WRAPPER_TABLE.items():
        jw = wjson.get(va)
        if jw is None:
            w_missing.append(va)
        else:
            if jw.get("name") != info["name"]:
                w_name_mismatch.append(va)
            if jw.get("impl_va") != info["impl"]:
                w_impl_mismatch.append(va)
        sec, _ = section_for(pe, int(va, 16))
        if sec is None or sec["name"] != ".text":
            w_not_text.append(va)
            continue
        code = read_va(data, pe, int(va, 16), info["len"])
        check(f"native.wrapper.{va}.sha256", sha256_hex(code), info["sha256"],
              f"{info['name']} len={info['len']} -> {info['target']}")
        tgt = int(info["target"], 16)
        check(f"native.wrapper.{va}.target",
              has_direct_target(code, int(va, 16), tgt, allow_call=True, allow_jump=True),
              True, f"{info['name']} -> {info['target']}")
        if info["target"] != info["impl"]:
            shim = WRAPPER_TABLE.get(info["target"])
            chain_ok = False
            if shim is not None and shim["target"] == info["impl"]:
                try:
                    shim_code = read_va(data, pe, tgt, shim["len"])
                    chain_ok = has_direct_target(shim_code, tgt, int(info["impl"], 16),
                                                 allow_call=True, allow_jump=True)
                except ValueError:
                    chain_ok = False
            w_chains.append(info["target"] + "->" + info["impl"])
            check(f"native.wrapper.{va}.mode_shim_chain", chain_ok, True,
                  f"{info['target']} -> {info['impl']}")
    for va in wjson:
        if va not in WRAPPER_TABLE:
            w_extra.append(va)
    check("native.wrappers.count", len(WRAPPER_TABLE), 33)
    check("native.wrappers.json_count", len(recovered["wrapper_map"]), 33)
    check("native.wrappers.missing_from_json", w_missing, [])
    check("native.wrappers.extra_in_json", w_extra, [])
    check("native.wrappers.name_mismatches", w_name_mismatch, [])
    check("native.wrappers.impl_mismatches", w_impl_mismatch, [])
    check("native.wrappers.all_in_text", w_not_text, [])
    check("native.wrappers.mode_shim_chains", w_chains, ["0x144dd5090->0x144dd55f0", "0x144dd50a0->0x144dd55f0"])

    # --- class resolution constants (strings + native class table) ---
    crc = recovered["class_resolution_constants"]
    for key, name in (
        ("BCS_PlayerProgressSubsystem_string", "BCS_PlayerProgressSubsystem"),
        ("BCS_FamSkillItemDataAsset_string", "BCS_FamSkillItemDataAsset"),
        ("BCS_GameLevelDataAsset_string", "BCS_GameLevelDataAsset"),
    ):
        va = int(crc[key], 16)
        check(f"native.class.{key}", read_utf16z(data, pe, va), name,
              f"UTF-16LE at {crc[key]}")
    prologue = "4c8bdc4883ec7884c90f85a700000048"
    for key in (
        "BCS_PlayerProgressSubsystem_class_const",
        "BCS_FamSkillItemDataAsset_class_const",
        "BCS_GameLevelDataAsset_class_const",
        "BCS_PlayerProgressSubsystem_resolver_helper",
        "native_class_registration",
    ):
        va = int(crc[key], 16)
        sec, _ = section_for(pe, va)
        prefix = read_va(data, pe, va, 16).hex() if sec and sec["name"] == ".text" else ""
        check(f"native.class.{key}.prologue", prefix, prologue,
              f"{crc[key]} in {sec['name'] if sec else '?'}")

    table_va = int(crc["native_class_table"], 16)
    entries = []
    for idx in range(4096):
        va = table_va + idx * 16
        sec_s, _ = section_for(pe, va)
        if sec_s is None:
            break
        try:
            sptr, fptr = struct.unpack_from("<QQ", read_va(data, pe, va, 16))
        except ValueError:
            break
        ssec, _ = section_for(pe, sptr)
        fsec, _ = section_for(pe, fptr)
        if not ssec or not fsec or ssec["name"] != ".rdata" or fsec["name"] != ".text":
            break
        entries.append((sptr, fptr))
    check("native.class.table_entries", len(entries), crc["native_class_table_functions"])
    check("native.class.table_entries_count", len(entries), 109)

    # --- default difficulty modifiers static ---
    default_static = "0x14874f600"
    check("native.difficulty.default_static_ref",
          recovered["state_layout"]["BCS_DifficultyModifiers"].get("default_static"),
          default_static)
    dsoff = va_to_off(pe, len(data), int(default_static, 16))
    # BCS_DifficultyModifiers: +0x34 DrinkRerollCostMultiplier, +0x38 FamRuleChangeCostMultiplier,
    # +0x3c TrickUseCoinCostMultiplier, +0x48 FamAlcoholMaxMultiplier.
    check("native.difficulty.default_values", [
        struct.unpack_from("<f", data, dsoff + 0x34)[0],
        struct.unpack_from("<f", data, dsoff + 0x38)[0],
        struct.unpack_from("<f", data, dsoff + 0x3C)[0],
        struct.unpack_from("<f", data, dsoff + 0x48)[0],
    ], [1.0, 1.0, 1.0, 1.0])

    # --- every VA mentioned anywhere in the recovered JSON must map into PE ---
    all_vas: set[str] = set()

    def collect_vas(obj):
        if isinstance(obj, str):
            all_vas.update(m.group(0).lower() for m in re.finditer(r"0x1[0-9a-fA-F]{8}", obj))
        elif isinstance(obj, dict):
            for v in obj.values():
                collect_vas(v)
        elif isinstance(obj, list):
            for v in obj:
                collect_vas(v)

    collect_vas(recovered)
    unmapped = sorted(v for v in all_vas if not is_mapped_va(pe, len(data), int(v, 16)))
    check("recovered.all_vas_mapped", unmapped, [], f"unique={len(all_vas)}")

    # --- b17 trigger map VAs resolve to recovered functions/wrappers/targets ---
    known = set(FUNCTION_TABLE) | set(WRAPPER_TABLE)
    for info in FUNCTION_TABLE.values():
        known.update(info["calls"])
        known.update(info["jumps"])
    for info in WRAPPER_TABLE.values():
        known.add(info["target"])
    trigger_vas = []
    for t in recovered["b17_trigger_map"]:
        trigger_vas.extend(t.get("recovered_va", []))
    unresolved_trigger = sorted(set(v for v in trigger_vas if v not in known))
    check("triggers.count", len(recovered["b17_trigger_map"]), 16)
    check("triggers.recovered_vas_resolved", unresolved_trigger, [],
          f"refs={len(trigger_vas)} unique={len(set(trigger_vas))}")
    check("triggers.unique_va_count", len(set(trigger_vas)), 44)
    bad_trigger = [t.get("trigger") for t in recovered["b17_trigger_map"]
                   if not t.get("trigger") or not t.get("kind")
                   or not (t.get("behavior") or t.get("recovered"))]
    check("triggers.fields_nonempty", bad_trigger, [])

    return {
        "exe": {
            "basename": exe_path.name,
            "bytes": len(data),
            "sha256": sha256_hex(data),
            "image_base": hex(pe["image_base"]),
            "machine": hex(pe["machine"]),
            "optional_magic": hex(pe["optional_magic"]),
            "sections": {s["name"]: {"va": hex(pe["image_base"] + s["va"]),
                                      "vsize": s["vsize"], "raw_size": s["raw_size"]}
                         for s in pe["sections"]},
        },
        "functions": {
            "count": len(FUNCTION_TABLE),
            "bytes_total": total_bytes,
            "json_count": len(recovered["functions"]),
            "missing_from_json": missing,
            "extra_in_json": extra,
        },
        "wrappers": {
            "count": len(WRAPPER_TABLE),
            "json_count": len(recovered["wrapper_map"]),
            "mode_shim_chains": w_chains,
        },
        "class_resolution": {
            "native_class_table_entries": len(entries),
            "class_strings": 3,
            "code_prologues": 5,
        },
        "trigger_vas": {
            "refs": len(trigger_vas),
            "unique": len(set(trigger_vas)),
        },
        "all_vas_mapped": len(all_vas),
    }


# ---------------------------------------------------------------------------
# Data evidence derivation (extracted cooked assets)
# ---------------------------------------------------------------------------
def derive_data_evidence(repo: Path):
    base = repo / "analysis" / "gameplay" / "extracted"
    fam_skills_raw = load_json(base / "data" / "fam_skills.json")
    loc_raw = load_json(base / "text" / "DA_LocalizeTextData_FamRule.json")
    main_raw = load_json(base / "data" / "main_game_rule.json")
    levels_raw = load_json(base / "data" / "game_levels.json")
    trick_raw = load_json(base / "data" / "fam_trick_cutin.json")
    deck_raw = load_json(base / "data" / "fam_skill_deck.json")
    drinks_raw = load_json(base / "data" / "drinks.json")

    skills = []
    for a in fam_skills_raw["assets"]:
        p = a["properties"]
        objs = a.get("objects", {}) or {}
        sd = p["SkillDataMap"][0]["Value"]
        ranks = sd["RankDataMap"]
        r0 = [r for r in ranks if str(r.get("Key")) == "0"][0]["Value"]
        effects = []
        for ref in r0.get("SkillEffects", []):
            idx = ref["$ref"].split("/")[-1]
            op = objs[idx]["properties"]
            ab = op.get("FamAbilityClass", {})
            effects.append({"ability_class": ab.get("name"), "event_magnitude": op.get("EventMagnitude")})
        skills.append({
            "name": a["name"],
            "skill_item_id": p.get("SkillItemID"),
            "b_is_enabled_serialized": (False if p.get("bIsEnabled") is False else "default_true"),
            "cutin_category": p.get("CutInCategory"),
            "required_unlocked_special_drink_count": p.get("RequiredUnlockedSpecialDrinkCount", 0),
            "required_unlocked_drinks": [x["asset"] for x in p.get("RequiredUnlockedDrinks", [])],
            "required_fam_alcohol_percent": p.get("RequiredFamAlcoholPercent", 0),
            "item_name_key": p.get("ItemName", {}).get("key"),
            "effects": effects,
            "effect_object_count": len(effects),
        })

    loc_keys = [e["key"] for e in loc_raw["entries"]]
    localization = {
        "entry_count": loc_raw["entryCount"],
        "keys": loc_keys,
        "missing_rule_0010_keys": [k for k in ("SYS_01RUL_10_00", "SYS_01RUL_10_01") if k not in loc_keys],
    }

    mgr = main_raw["assets"][0]["properties"]
    main_ids = [int(x["asset"].rsplit("_", 1)[1]) for x in mgr["FamSkillItemDataAssets"]]
    main_game_rule = {
        "fam_skill_item_data_assets_count": len(mgr["FamSkillItemDataAssets"]),
        "fam_skill_item_ids": main_ids,
        "initial_alcohol_max": mgr["InitialAlcoholMax"],
        "hard_modifiers": mgr["HardModifiers"],
        "game_levels": [x["asset"] for x in mgr["GameLevelDatas"]],
    }

    gls = []
    for a in levels_raw["assets"]:
        p = a["properties"]
        combos = p.get("FamSkillCombos", [])
        gls.append({
            "name": a["name"],
            "level_index": p.get("LevelIndex", 1),
            "reroll_cost_base": p.get("RerollCostBase", 10),
            "fam_skill_combo_base_chance": p.get("FamSkillComboBaseChance", 0.0),
            "fam_skill_items_count": len(p.get("FamSkillItems", [])),
            "fam_skill_item_ids": [int(x["SkillItem"]["asset"].rsplit("_", 1)[1]) for x in p.get("FamSkillItems", [])],
            "fam_skill_combos_count": len(combos),
            "random_pair_combos": sum(1 for c in combos if c.get("bRandomPair")),
            "rounds": p.get("Rounds", []),
            "random_fam_skill_pair_cost_percent": p.get("RandomFamSkillPairCostPercent", 100),
        })

    tr = trick_raw["assets"][0]["properties"]
    fam_trick_cutin = [{"key": x["Key"], "asset": x["Value"]["asset"]} for x in tr["Flipbooks"]]

    deck = deck_raw["assets"][0]["properties"]["DeckItems"]
    fam_skill_deck = {
        "slots": len(deck),
        "null_slots": sum(1 for x in deck if x.get("SkillItemDataAsset") is None),
    }

    drinks = []
    for a in drinks_raw["assets"]:
        p = a["properties"]
        drinks.append({
            "name": a["name"],
            "drink_id": p.get("DrinkID"),
            "alcohol": p.get("Alcohol"),
            "bIsSpecial": bool(p.get("bIsSpecial", False)),
            "bDrawOnlyByTransform": bool(p.get("bDrawOnlyByTransform", False)),
        })

    derived = {
        "fam_skills": skills,
        "localization": localization,
        "main_game_rule": main_game_rule,
        "game_levels": gls,
        "fam_trick_cutin": fam_trick_cutin,
        "fam_skill_deck": fam_skill_deck,
        "drinks": drinks,
    }
    raw = {
        "fam_skills": fam_skills_raw,
        "loc": loc_raw,
        "main": main_raw,
        "levels": levels_raw,
        "trick": trick_raw,
        "deck": deck_raw,
        "drinks": drinks_raw,
        "loc_keys": set(loc_keys),
        "main_ids": main_ids,
    }
    return derived, raw


def suggest_switch_ids(repo: Path) -> list[int]:
    decoded = load_json(repo / "analysis" / "gameplay" / "event_scripts_decoded.json")
    target = None
    for asset in decoded.get("assets", []):
        exs = asset.get("exports", [])
        if any(e.get("class_name") == "CBS_ScriptAsset"
               and e.get("name") == "CS_Battle_FamRule_Suggest" for e in exs):
            target = asset
            break
    if target is None:
        return []
    by_index = {e["export_index"]: e for e in target["exports"]}
    values = []
    for e in target["exports"]:
        if e.get("class_name") != "CBS_Command_Case":
            continue
        for prop in e.get("properties", []):
            if prop.get("name") != "Conditions":
                continue
            for ref in prop.get("value", []) or []:
                cond = by_index.get(ref["package_index"] - 1)
                if cond is None or cond.get("name") != ref["name"]:
                    continue
                props = {p["name"]: p.get("value") for p in cond.get("properties", [])}
                if props.get("Key") == "FamSkillID" and isinstance(props.get("Value"), int):
                    values.append(props["Value"])
    return sorted(values)


def verify_data_and_rules(repo: Path, recovered: dict, derived: dict, raw: dict) -> dict:
    de = recovered["data_evidence"]
    check("data_evidence.keys", sorted(de.keys()), sorted(derived.keys()))
    for key in sorted(derived):
        check(f"data.{key}", derived[key] == de.get(key), True)
    check("data.fam_skills.count", len(derived["fam_skills"]), 19)
    check("data.localization.entry_count", derived["localization"]["entry_count"], 38)
    check("data.main_game_rule.fam_list_count", derived["main_game_rule"]["fam_skill_item_data_assets_count"], 18)
    check("data.game_levels.count", len(derived["game_levels"]), 5)
    check("data.fam_trick_cutin.count", len(derived["fam_trick_cutin"]), 9)
    check("data.fam_skill_deck.slots", derived["fam_skill_deck"], {"slots": 20, "null_slots": 20})
    check("data.drinks.count", len(derived["drinks"]), 12)

    # --- rule 0010: disabled placeholder, absent from shipping pools/text/switch ---
    fs_raw = raw["fam_skills"]
    loc_keys = raw["loc_keys"]
    main_ids = raw["main_ids"]
    a10 = next((a for a in fs_raw["assets"] if a["name"] == "DA_FamSkillItem_0010"), None)
    check("rule0010.asset_present", a10 is not None)
    suggest_ids = suggest_switch_ids(repo)
    if a10 is not None:
        p10 = a10["properties"]
        r0 = [r for r in p10["SkillDataMap"][0]["Value"]["RankDataMap"]
              if str(r.get("Key")) == "0"][0]["Value"]
        effects10 = r0.get("SkillEffects", [])
        objs10 = a10.get("objects") or {}
        derived_ev = {
            "bIsEnabled": p10.get("bIsEnabled"),
            "cutin_category": p10.get("CutInCategory"),
            "skill_effects_count": len(effects10),
            "effect_objects_count": len(objs10),
            "item_name_key": p10.get("ItemName", {}).get("key"),
            "missing_localization_keys": [k for k in ("SYS_01RUL_10_00", "SYS_01RUL_10_01") if k not in loc_keys],
            "localization_entry_count": raw["loc"]["entryCount"],
            "in_main_game_rule_fam_list": 10 in main_ids,
            "main_game_rule_fam_ids": main_ids,
            "in_suggest_switch_cases": 10 in suggest_ids,
            "suggest_switch_fam_skill_ids": suggest_ids,
        }
        ev = recovered["rule_0010"]["evidence"]
        for key, val in derived_ev.items():
            check(f"rule0010.{key}", ev.get(key), val)
        check("rule0010.status", recovered["rule_0010"].get("status"), "resolved_disabled_placeholder")
        gate = str(ev.get("selector_gate", ""))
        check("rule0010.selector_gate_gate_text", "byte[+0x30]==0" in gate and "cases 1..9,11..19" in gate, True)
        check("rule0010.not_aliased_to_0018",
              "0018" in str(recovered["rule_0010"].get("behavior", ""))
              and 18 in ev.get("main_game_rule_fam_ids", [])
              and bool(recovered["rule_0010"].get("next_probe")), True)

    # --- legacy disabled skills, hard modifier, transform-only drink, deck template ---
    skills_by_name = {s["name"]: s for s in derived["fam_skills"]}
    skill_by_id = {s["skill_item_id"]: s for s in derived["fam_skills"]}
    loc_key_set = set(loc_keys)
    hard = derived["main_game_rule"]["hard_modifiers"]
    ignore_assets = [x["asset"] for x in hard.get("FamSkillsIgnoringFamAlcoholCondition", [])]
    combo_mults = {x["SkillItem"]["asset"]: x["Multiplier"]
                   for x in hard.get("FamSkillComboWeightMultipliers", [])}

    def short_category(skill):
        c = skill.get("cutin_category")
        if c is None:
            return None
        return c.split("::")[-1]

    def loc_present(idx):
        return (f"SYS_01RUL_{idx:02d}_00" in loc_key_set
                and f"SYS_01RUL_{idx:02d}_01" in loc_key_set)

    s5, s6 = skill_by_id[5], skill_by_id[6]
    s16, s18 = skill_by_id[16], skill_by_id[18]
    legacy_derived = {
        "DA_FamSkillItem_0005": {
            "b_is_enabled": False if s5["b_is_enabled_serialized"] is False else True,
            "cutin_category": short_category(s5),
            "required_unlocked_special_drink_count": s5["required_unlocked_special_drink_count"],
            "effects": [e["ability_class"] for e in s5["effects"]],
            "in_main_game_rule_list": 5 in main_ids,
            "localization_present": loc_present(5),
        },
        "DA_FamSkillItem_0016": {
            "b_is_enabled": False if s16["b_is_enabled_serialized"] is False else True,
            "cutin_category": short_category(s16),
            "effects": [e["ability_class"] for e in s16["effects"]],
            "in_main_game_rule_list": 16 in main_ids,
            "localization_present": loc_present(16),
        },
        "DA_FamSkillItem_0018": {
            "b_is_enabled": False if s18["b_is_enabled_serialized"] is False else True,
            "cutin_category": short_category(s18),
            "effects": [e["ability_class"] for e in s18["effects"]],
            "in_main_game_rule_list": 18 in main_ids,
            "localization_present": loc_present(18),
        },
        "DA_FamSkillItem_0006": {
            "b_is_enabled": False if s6["b_is_enabled_serialized"] is False else True,
            "cutin_category": short_category(s6),
            "required_fam_alcohol_percent": s6["required_fam_alcohol_percent"],
            "required_unlocked_drinks": [x.rsplit("/", 1)[-1] for x in s6["required_unlocked_drinks"]],
            "effects": [e["ability_class"] for e in s6["effects"]],
            "hard_modifier_ignore_alcohol_condition":
                "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006" in ignore_assets,
            "hard_modifier_combo_weight_multiplier":
                combo_mults.get("/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006"),
        },
    }
    d120 = next(d for d in derived["drinks"] if d["drink_id"] == 120)
    legacy_derived["DA_Drink_0120"] = {
        "drink_id": d120["drink_id"],
        "b_is_special": d120["bIsSpecial"],
        "b_draw_only_by_transform": d120["bDrawOnlyByTransform"],
        "alcohol": d120["alcohol"],
    }
    legacy_derived["deck_template"] = {
        "asset": "DA_FamSkillItem_Deck",
        "slots": derived["fam_skill_deck"]["slots"],
        "populated": derived["fam_skill_deck"]["slots"] - derived["fam_skill_deck"]["null_slots"],
    }
    legacy = recovered["legacy_placeholders"]
    check("legacy.keys", sorted(legacy.keys()), sorted(legacy_derived.keys()))
    for name, fields in legacy_derived.items():
        rec = legacy.get(name, {})
        mismatches = [k for k, v in fields.items() if rec.get(k) != v]
        check(f"legacy.{name}.fields", mismatches, [])
        if name != "deck_template":
            check(f"legacy.{name}.status_text", bool(str(rec.get("behavior", "")).strip()), True)

    # classes.json / executable native class registry corroboration
    classes_txt = (repo / "analysis" / "gameplay" / "classes.json").read_text(encoding="utf-8")
    for sym in ("BCS_FamSkillAbility_BlindShuffleTricks", "BCS_FamSkillAbility_SealRandomTricks"):
        check(f"legacy.native_class_registry.{sym}", sym in classes_txt, True)
    check("legacy.transform_drink_excluded_from_special_count",
          d120["bIsSpecial"] and d120["bDrawOnlyByTransform"], True)

    return {
        "data_evidence_keys": sorted(derived.keys()),
        "fam_skills": len(derived["fam_skills"]),
        "drinks": len(derived["drinks"]),
        "game_levels": len(derived["game_levels"]),
        "cutins": len(derived["fam_trick_cutin"]),
        "localization_entries": derived["localization"]["entry_count"],
        "rule_0010": {
            "bIsEnabled": recovered["rule_0010"]["evidence"].get("bIsEnabled"),
            "effects": recovered["rule_0010"]["evidence"].get("skill_effects_count"),
            "missing_loc_keys": recovered["rule_0010"]["evidence"].get("missing_localization_keys"),
            "suggest_switch_fam_skill_ids": suggest_ids,
        },
        "legacy_placeholders": sorted(legacy_derived.keys()),
    }


# ---------------------------------------------------------------------------
# b17 manifest + animations checks
# ---------------------------------------------------------------------------
def verify_b17(repo: Path, recovered: dict) -> dict:
    manifest_path = repo / "analysis" / "gameplay" / "fam_runtime_manifest.json"
    anim_path = repo / "analysis" / "gameplay" / "fam_animations.json"
    manifest_bytes = manifest_path.read_bytes()
    anim_bytes = anim_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    anim = json.loads(anim_bytes.decode("utf-8"))
    sb = recovered["sources_b17"]

    check("b17.manifest.schema", manifest.get("schema"), "dgps4.fam-runtime.v1")
    check("b17.manifest_schema", sb.get("manifest_schema"), manifest.get("schema"))
    check("b17.manifest_bytes", sb.get("manifest_bytes"), len(manifest_bytes))
    check("b17.manifest_sha256", sb.get("manifest_sha256"), sha256_hex(manifest_bytes))
    check("b17.animations_bytes", sb.get("fam_animations_bytes"), len(anim_bytes))
    check("b17.animations_sha256", sb.get("fam_animations_sha256"), sha256_hex(anim_bytes))
    validation = anim.get("validation", {})
    check("b17.animations.validation_total", validation.get("total"), 604)
    check("b17.animations.validation_passed", validation.get("passed"), 604)
    check("b17.animations.validation_failed", validation.get("failed"), 0)
    check("b17.animations.validation_all_ok", validation.get("all_ok"), True)
    check("b17.animations.sources_validation", sb.get("fam_animations_validation"), validation.get("total"))
    check("b17.animations.sources_passed", sb.get("fam_animations_passed"), validation.get("passed"))

    gaps = manifest.get("gaps", [])
    check("b17.manifest.gap_count", len(gaps), 20)
    check("b17.sources_gap_count", sb.get("gap_count"), len(gaps))
    rgaps = recovered["manifest_gaps"]
    check("b17.recovered_gap_count", len(rgaps), 20)
    check("b17.recovered_gap_indices", [g.get("index") for g in rgaps], list(range(1, 21)))
    gap_mismatch = [g.get("index") for g in rgaps
                    if g.get("index", 0) < 1 or g["index"] > len(gaps)
                    or g.get("manifest_text") != gaps[g["index"] - 1]]
    check("b17.gap_manifest_text_matches", gap_mismatch, [])
    gap_empty = [g.get("index") for g in rgaps
                 if not str(g.get("status", "")).strip()
                 or not str(g.get("resolution", "")).strip()
                 or not g.get("evidence")
                 or not str(g.get("remaining", "")).strip()
                 or not str(g.get("next_probe", "")).strip()]
    check("b17.gap_required_fields", gap_empty, [])
    statuses = {g["index"]: g["status"] for g in rgaps}
    blocked_like = sorted(i for i, s in statuses.items() if s.startswith(("blocked", "partial")))
    check("b17.gap_blocked_like_count", len(blocked_like), 15)

    blockers = recovered["open_blockers"]
    expected_blockers = sorted([
        "blueprint_bodies", "engine_media_flipbook", "chooser_execution", "audio_voice",
        "deck_source", "callers_save", "periodic_animation_loop_curves",
        "fullscreen_movie_layer", "blueprint_rig_lipsync", "blocking_timing",
    ])
    check("blockers.ids", sorted(b.get("id") for b in blockers), expected_blockers)
    check("blockers.count", len(blockers), 10)
    block_empty = [b.get("id") for b in blockers
                   if not b.get("gap_indices") or not str(b.get("detail", "")).strip()
                   or not str(b.get("next_probe", "")).strip()]
    check("blockers.fields_nonempty", block_empty, [])
    covered = set()
    bad_indices = []
    for b in blockers:
        for gi in b.get("gap_indices", []):
            covered.add(gi)
            if not (1 <= gi <= 20):
                bad_indices.append(gi)
    check("blockers.gap_indices_valid", bad_indices, [])
    check("blockers.cover_blocked_like_gaps", sorted(set(blocked_like) - covered), [])

    trick = manifest.get("trick", {})
    check("trick.entry_wait_seconds", trick.get("entry_wait_seconds"), 0.33)
    check("trick.fullscreen_movie", trick.get("fullscreen_movie"), "T_FAM_RULE_CUTIN")
    check("trick.fullscreen_chroma_key", trick.get("fullscreen_chroma_key"), True)
    check("trick.fullscreen_wait", trick.get("fullscreen_wait"), False)
    check("trick.single_sounds", trick.get("single_sounds"),
          {"Bottle": "FemmeTrick_Bottle", "Rule": "FemmeTrick_Rule", "Card": "FemmeTrick_Card"})
    check("trick.combo_threshold", trick.get("combo_threshold"), 4)
    check("trick.combo_threshold_op", trick.get("combo_threshold_op"), "ECBS_CompareOp::GreaterOrEqual")
    check("trick.combo_sounds", [trick.get("combo_then_sound"), trick.get("combo_else_sound")],
          ["FemmeTrick_Combo2", "FemmeTrick_Combo1"])
    check("trick.trailing_level_value", trick.get("trailing_level_value"), 4)
    check("trick.trailing_op_present", trick.get("trailing_op_present"), False)
    check("trick.trailing_animation", trick.get("trailing_animation"), "DA_FamAnim_Idle_C_06_Loop")
    cutins = trick.get("cutins", [])
    check("trick.cutins_count", len(cutins), 9)
    check("trick.cutins_frames_fps",
          all(c.get("num_frames") == 42 and c.get("fps") == 24.0
              and c.get("duration_seconds") == 1.75 and c.get("resolves") is True
              for c in cutins), True)
    check("trick.deck", trick.get("deck"), {"name": "DA_FamSkillItem_Deck", "slot_count": 20, "populated_slot_count": 0})

    # animations cutin semantics
    cs = anim.get("scripts", {}).get("cutin_semantics", {})
    cond = cs.get("condition_semantics", {})
    check("anim.cutin_semantics.keys", sorted(cs.keys()), sorted([
        "fullscreen_movies", "trick_cutin_tables", "switch_cases", "single_sounds",
        "combo", "trailing_fam_table_level_if", "condition_semantics",
        "condition_semantics_note",
    ]))
    movies = cs.get("fullscreen_movies", [])
    check("anim.fullscreen_movie", [movies[0]["movie"]["name"], movies[0]["chroma_key"], movies[0]["wait"]]
          if movies else None, ["T_FAM_RULE_CUTIN", True, False])
    cases = cs.get("switch_cases", [])
    check("anim.switch_cases_count", len(cases), 4)
    check("anim.switch_cases_single", [c.get("sounds") for c in cases[:3]],
          [["FemmeTrick_Bottle"], ["FemmeTrick_Rule"], ["FemmeTrick_Card"]])
    nested = cases[3].get("nested_if", {}) if len(cases) >= 4 else {}
    ncond = (nested.get("conditions") or [{}])[0]
    check("anim.combo_nested_if", [
        ncond.get("class"), ncond.get("properties"),
        nested.get("then_sounds"), nested.get("else_sounds"),
    ], ["BCS_ChobiCondition_FamTableLevel", {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4},
        ["FemmeTrick_Combo2"], ["FemmeTrick_Combo1"]])
    entry_if = cond.get("entry_if", {})
    check("anim.entry_if.class", entry_if.get("class"), "BCS_ChobiCondition_FamTrickCutIn")
    check("anim.entry_if.serialized_properties", entry_if.get("serialized_properties"), {})
    check("anim.entry_if.decoded_defaults", entry_if.get("decoded_defaults"), {
        "Op": "ECBS_CompareOp::Equal (byte +0x38 = 0)",
        "Value": "EBCS_FamTrickCutIn::None (byte +0x39 = 0)",
        "bNegate": False,
    })
    check("anim.entry_if.branches",
          "T_FAM_RULE_CUTIN" in entry_if.get("then_branch", "")
          and "DA_FamTrickCutIn" in entry_if.get("else_branch", ""), True)
    trailing_if = cond.get("trailing_if", {})
    check("anim.trailing_if.class", trailing_if.get("class"), "BCS_ChobiCondition_FamTableLevel")
    check("anim.trailing_if.serialized", trailing_if.get("serialized_properties"), {"Value": 4})
    check("anim.trailing_if.op_default",
          trailing_if.get("decoded_defaults", {}).get("Op"),
          "ECBS_CompareOp::Equal (byte +0x38 = 0)")
    check("anim.trailing_if.then", "DA_FamAnim_Idle_C_06_Loop" in trailing_if.get("then_branch", ""), True)
    combo_if = cond.get("combo_if", {})
    check("anim.combo_if", [
        combo_if.get("class"), combo_if.get("serialized_properties"),
        combo_if.get("then_branch"), combo_if.get("else_branch"),
    ], ["BCS_ChobiCondition_FamTableLevel",
        {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4},
        "PlaySE FemmeTrick_Combo2", "PlaySE FemmeTrick_Combo1"])
    check("anim.compare_op_enum", cond.get("compare_op_enum"), {
        "Equal": 0, "NotEqual": 1, "Less": 2, "LessOrEqual": 3,
        "Greater": 4, "GreaterOrEqual": 5,
    })
    check("anim.cutin_tree_node_count", int(anim.get("scripts", {}).get("cutin_tree_node_count", 0)) > 0, True)

    return {
        "manifest_bytes": len(manifest_bytes),
        "manifest_sha256": sha256_hex(manifest_bytes),
        "animations_bytes": len(anim_bytes),
        "animations_sha256": sha256_hex(anim_bytes),
        "animations_validation": "604/604",
        "gaps": len(gaps),
        "blocked_like_gaps": len(blocked_like),
        "open_blockers": len(blockers),
        "trick_cutins": len(cutins),
    }


# ---------------------------------------------------------------------------
# Reference model test vectors
# ---------------------------------------------------------------------------
def load_model(path: Path):
    spec = importlib.util.spec_from_file_location("fam_runtime_model", str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fam_runtime_model"] = mod
    spec.loader.exec_module(mod)
    return mod


def make_selector_items():
    def item(i, **kw):
        d = {
            "id": i, "enabled": True, "cutin_category": 0, "weight": 1.0,
            "weight_scaling": 0, "change_cost": 100,
            "required_fam_alcohol_percent": 0,
            "required_unlocked_special_drink_count": 0,
            "required_unlocked_drink_ids": [],
        }
        d.update(kw)
        return d
    return [
        item(1, cutin_category=2),
        item(2, cutin_category=1),
        item(3, cutin_category=1),
        item(4, weight=1.5, cutin_category=3),
        item(5, weight=0.5, cutin_category=2),
        item(6, weight=1.0, weight_scaling=1, required_fam_alcohol_percent=50),
    ]


def verify_test_vectors(recovered: dict, model) -> dict:
    tv = recovered.get("test_vectors", {})
    expected_groups = [
        "eligibility", "weight_scaling", "combine_categories", "compare_op",
        "cutin_evaluate", "table_level_evaluate", "weighted_pick", "gauge",
        "blessing", "blessed_alcohol", "cost_scaler", "change_cost",
        "reroll_cost", "selector",
    ]
    check("vectors.groups", sorted(tv.keys()), sorted(expected_groups))
    per_group = {}
    total = 0
    passed = 0

    def record(group, idx, ok, detail=None, actual=None, expected=None):
        nonlocal total, passed
        total += 1
        if ok:
            passed += 1
            check(f"vectors.{group}[{idx}]", True, True, detail)
        else:
            check(f"vectors.{group}[{idx}]", actual, expected, detail)

    for group in expected_groups:
        vectors = tv.get(group, [])
        group_passed = 0
        if not vectors:
            check(f"vectors.{group}.nonempty", len(vectors) > 0, True)
        for i, v in enumerate(vectors):
            ok = False
            detail = v.get("name") or v.get("item_name")
            if group == "eligibility":
                got = model.eligible(v["item"], v["unlocked_drinks"], v["fam_alcohol"],
                                     v["fam_alcohol_max"], v["ignore"])
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "weight_scaling":
                got = model.weight_scaling(v["mode"], v["alcohol"], v["max"])
                exp = model.f32(v["expected"])
                ok = got == exp
                record(group, i, ok, detail, got, exp)
            elif group == "combine_categories":
                got = model.combine_categories(v["categories"])
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "compare_op":
                got = model.compare_op(v["op"], v["lhs"], v["rhs"])
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "cutin_evaluate":
                got = model.fam_trick_cutin_evaluate(v["category"], v["op"], v["rhs"])
                branch = model.cutin_script_branch(v["category"], v["op"], v["rhs"])
                ok = got == v["expected"] and branch == v["branch"]
                record(group, i, ok, detail, {"value": got, "branch": branch},
                       {"value": v["expected"], "branch": v["branch"]})
            elif group == "table_level_evaluate":
                got = model.fam_table_level_evaluate(v["level"], v["op"], v["rhs"]) if v["valid"] else False
                ok = got == v["expected"]
                record(group, i, ok, ("null_context" if not v["valid"] else detail), got, v["expected"])
            elif group == "weighted_pick":
                dm = v["diff_multipliers"]
                item, state = model.weighted_pick(
                    v["items"], v["raw_weights"],
                    diff_weight_fn=lambda it, dm=dm: dm.get(it, 1.0),
                    rng_state=v["rng_state"])
                ok = item == v["expected_item"] and state == v["expected_state"]
                record(group, i, ok, detail, {"item": item, "state": state},
                       {"item": v["expected_item"], "state": v["expected_state"]})
            elif group == "gauge":
                g = model.GaugeState(**v["initial"])
                trace = []
                for op in v["ops"]:
                    if op[0] == "add":
                        g.add(op[1])
                    elif op[0] == "reset":
                        g.reset()
                    elif op[0] == "set":
                        g.set(op[1])
                    elif op[0] == "is_full":
                        g.is_full()
                    else:
                        trace = None
                        break
                    trace.append({"gauge": g.gauge, "overflow": g.overflow,
                                  "broadcasts": len(g.broadcasts)})
                ok = trace == v["trace"]
                if ok and "expected" in v and v["ops"] and v["ops"][0][0] == "is_full":
                    ok = g.is_full() == v["expected"][0]
                record(group, i, ok, detail, trace, v["trace"])
            elif group == "blessing":
                counts = {int(k): int(x) for k, x in v["counts_init"].items()}
                drinks = copy.deepcopy(v["drinks_init"])
                updated, _ = model.bless_drink_by_id(
                    counts, v["drink_id"], drinks, lambda d: int(d.get("owner_id", 7)) == 7)
                exp_counts = {int(k): int(x) for k, x in v["expected_counts"].items()}
                for d in drinks:
                    d.setdefault("owner_id", 7)
                ok = (updated == v["expected_updated"] and counts == exp_counts
                      and drinks == v["expected_drinks"])
                record(group, i, ok, detail,
                       {"updated": updated, "counts": counts, "drinks": drinks},
                       {"updated": v["expected_updated"], "counts": exp_counts,
                        "drinks": v["expected_drinks"]})
            elif group == "blessed_alcohol":
                counts = {int(k): int(x) for k, x in v["counts"].items()}
                got = model.blessed_alcohol(counts, v["drink"])
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "cost_scaler":
                b = float("nan") if v["b"] is None else v["b"]
                c = float("nan") if v["c"] is None else v["c"]
                got = model.cost_scaler(v["value"], b, c)
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "change_cost":
                kwargs = {k: v[k] for k in v if k != "expected"}
                got = model.fam_rule_change_cost(**kwargs)
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            elif group == "reroll_cost":
                kwargs = {k: v[k] for k in v if not k.startswith("expected_")}
                got = model.reroll_cost(**kwargs)
                exp = (v["expected_cost"], v["expected_epoch"], v["expected_max"])
                ok = got == exp
                record(group, i, ok, detail, list(got), list(exp))
            elif group == "selector":
                items = make_selector_items()
                if v["random_pair_combo"]:
                    combos = [{"b_random_pair": True, "weight": 1.0,
                               "weight_scaling": 0, "change_cost": -1}]
                else:
                    combos = [{"b_random_pair": False, "item": items[0], "partner": items[2],
                               "weight": 1.0, "weight_scaling": 0, "change_cost": 210}]
                res = model.select_skill(
                    items=items, combos=combos, unlocked_drinks=[],
                    fam_alcohol=v["fam_alcohol"], fam_alcohol_max=v["fam_alcohol_max"],
                    diff=v["diff"],
                    force_combo_attempt=v["params"]["force_combo_attempt"],
                    rand15_combo=v["params"]["rand15_combo"],
                    rand15_single=v["params"]["rand15_single"])
                got = {
                    "item_id": res["item"]["id"] if res["item"] else None,
                    "partner_id": res["partner"]["id"] if res["partner"] else None,
                    "is_combo": res["is_combo"],
                    "combo_cost": res["combo_cost"],
                }
                ok = got == v["expected"]
                record(group, i, ok, detail, got, v["expected"])
            if ok:
                group_passed += 1
        per_group[group] = {"passed": group_passed, "total": len(vectors)}

    check("vectors.total", total, 136)
    check("vectors.passed", passed, total)
    return {"groups": len(expected_groups), "total": total, "passed": passed,
            "failed": total - passed, "per_group": per_group}


# ---------------------------------------------------------------------------
# Report assembly
# ---------------------------------------------------------------------------
def build_report(repo: Path, exe_path: Path) -> dict:
    CHECKS.clear()
    recovered_path = repo / RECOVERED_REL
    model_path = repo / MODEL_REL
    if not model_path.is_file():
        raise FileNotFoundError(f"missing reference model: {model_path}")
    recovered_bytes = recovered_path.read_bytes()
    model_bytes = model_path.read_bytes()
    recovered = json.loads(recovered_bytes.decode("utf-8"))
    check("recovered.schema", recovered.get("schema"), "dgps4.fam-runtime-recovered.v1")
    check("recovered.generator", recovered.get("generator"),
          "tools/gameplay/fam_recovery_probe.py (source/exe/data/vector verification) + tools/gameplay/fam_runtime_model.py (executable reference model)")
    check("recovered.runtime_model_keys", sorted(recovered.get("runtime_model", {}).keys()), sorted([
        "eligibility", "weight_scaling", "weighted_picker", "selector",
        "cutin_category_combiner", "activation", "gauge", "blessing", "femme",
        "lock_random_trick_type", "costs", "alcohol_max", "cutin_conditions",
        "script_flow",
    ]))
    check("recovered.runtime_model_nonempty",
          all(bool(v) for v in recovered.get("runtime_model", {}).values()), True)

    # --- source_files ---
    source_files = recovered.get("source_files", {})
    check("source_files.required", sorted(set(REQUIRED_SOURCES) - set(source_files)), [])
    check("source_files.count", len(source_files), 11)
    source_info = {}
    for rel, rec in source_files.items():
        p = repo / rel
        if not p.is_file():
            check(f"source.{rel}.present", False, True)
            continue
        b = p.read_bytes()
        source_info[rel] = {"bytes": len(b), "sha256": sha256_hex(b)}
        check(f"source.{rel}.bytes", len(b), rec.get("bytes"))
        check(f"source.{rel}.sha256", sha256_hex(b), rec.get("sha256"))

    # --- executable ---
    data = exe_path.read_bytes()
    pe = parse_pe(data)
    native = verify_native(data, pe, recovered, exe_path)

    # --- extracted data + rule 0010 + legacy ---
    derived, raw = derive_data_evidence(repo)
    data_summary = verify_data_and_rules(repo, recovered, derived, raw)

    # --- b17 ---
    b17_summary = verify_b17(repo, recovered)

    # --- reference model vectors ---
    model = load_model(model_path)
    vector_summary = verify_test_vectors(recovered, model)

    inputs = {
        "exe": native["exe"],
        "recovered_json": {
            "path": RECOVERED_REL,
            "bytes": len(recovered_bytes),
            "sha256": sha256_hex(recovered_bytes),
        },
        "model": {
            "path": MODEL_REL,
            "bytes": len(model_bytes),
            "sha256": sha256_hex(model_bytes),
        },
        "source_files": source_info,
    }
    probe = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "inputs": inputs,
        "native": {
            "functions": native["functions"],
            "wrappers": native["wrappers"],
            "class_resolution": native["class_resolution"],
            "difficulty_defaults": [1.0, 1.0, 1.0, 1.0],
            "trigger_vas": native["trigger_vas"],
            "all_vas_mapped": native["all_vas_mapped"],
        },
        "data": data_summary,
        "b17": b17_summary,
        "test_vectors": vector_summary,
        "checks": CHECKS,
        "summary": {
            "checks_total": len(CHECKS),
            "checks_passed": sum(1 for c in CHECKS if c["ok"]),
            "checks_failed": sum(1 for c in CHECKS if not c["ok"]),
            "all_ok": all(c["ok"] for c in CHECKS),
        },
    }
    return probe


def serialize(probe: dict) -> str:
    return json.dumps(probe, ensure_ascii=True, indent=2) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=REPO_ROOT)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE,
                    help="original Shipping executable (default: cache path or $DG_ORIGINAL_EXE)")
    ap.add_argument("--out", type=Path, default=None,
                    help="probe report path (default: analysis/gameplay/fam_runtime_probe.json)")
    ap.add_argument("--write", action="store_true",
                    help="write the probe report instead of comparing with the committed file")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    if not args.exe.is_file():
        print(f"error: original executable not found: {args.exe} (pass --exe)", file=sys.stderr)
        return 2
    out_path = (args.out if args.out is not None else repo / PROBE_REL)
    try:
        probe = build_report(repo, args.exe.resolve())
    except Exception as exc:  # noqa: BLE001 - report exact failure to caller
        print(f"error: probe failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    text = serialize(probe)
    summary = probe["summary"]
    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
        try:
            shown = out_path.resolve().relative_to(repo).as_posix()
        except ValueError:
            shown = str(out_path)
        print(f"wrote {shown} bytes={len(text.encode('utf-8'))} sha256={sha256_hex(text.encode('utf-8'))}")
    else:
        if not out_path.is_file():
            print(f"error: committed probe report missing: {out_path} (run with --write)", file=sys.stderr)
            return 4
        existing = out_path.read_bytes()
        current = text.encode("utf-8")
        if existing != current:
            print(f"error: committed probe report is stale: {out_path} "
                  f"(existing sha256={sha256_hex(existing)} recomputed sha256={sha256_hex(current)})",
                  file=sys.stderr)
            print("rerun with --write after reviewing the diff", file=sys.stderr)
            return 4
        print(f"report matches {out_path.name} bytes={len(current)} sha256={sha256_hex(current)}")

    print(f"checks={summary['checks_passed']}/{summary['checks_total']} failed={summary['checks_failed']}")
    print(f"native functions={probe['native']['functions']['count']} "
          f"bytes={probe['native']['functions']['bytes_total']} "
          f"wrappers={probe['native']['wrappers']['count']} "
          f"class_table={probe['native']['class_resolution']['native_class_table_entries']} "
          f"vas_mapped={probe['native']['all_vas_mapped']}")
    print(f"data sources={len(probe['inputs']['source_files'])} gaps={probe['b17']['gaps']} "
          f"blockers={probe['b17']['open_blockers']} cutins={probe['b17']['trick_cutins']}")
    print(f"vectors={probe['test_vectors']['passed']}/{probe['test_vectors']['total']} "
          f"groups={probe['test_vectors']['groups']} "
          f"recovered_sha256={probe['inputs']['recovered_json']['sha256']}")
    failures = [c for c in probe["checks"] if not c["ok"]]
    for c in failures[:25]:
        print(f"FAIL {c['id']}: expected={c['expected']!r} actual={c['actual']!r}", file=sys.stderr)
    if len(failures) > 25:
        print(f"... and {len(failures) - 25} more failures", file=sys.stderr)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
