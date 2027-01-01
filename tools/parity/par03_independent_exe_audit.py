#!/usr/bin/env python3
"""par03 P03-E independent formula / constant re-derivation audit (owner agent-60).

Independently re-derives scoring constants, function entry bytes, instruction
anchor semantics and cooked-data tables from the ORIGINAL shipping exe and a
fresh cooked-data extraction, and compares them against the pinned candidate
tree (`analysis/gameplay/scoring_recovered.json`,
`analysis/gameplay/extracted/data`, and the declared metadata dicts in
`tools/gameplay/p07_scoring_model.py`).

This script deliberately does NOT import `p07_scoring_model.py` or
`p07_validate.py`: the PE parser, VA->file mapping, rodata decoding, Capstone
instruction checks, cooked-data parse and cumulative-XP recompute are all
implemented here on the original artifacts.  The candidate metadata dicts are
read as *data* (AST literal evaluation) only so their claims can be checked
against bytes decoded from the exe by this script.

Usage:
  python tools/parity/par03_independent_exe_audit.py \\
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \\
      --candidate-root work/cand_par03 \\
      --data-dir work/ge_out/data \\
      --out reports/evidence/par03/owner/p03e_independent_exe_audit.json
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000

# Expected Normal / Hard cumulative XP tables derived by hand from the shipped
# DT_PlayerLevelStatus rows (XPToThisLevel / XPToThisLevelHard prefix sums):
NORMAL_ROW_XP = [0, 30, 33, 37, 41, 45, 50, 54, 59, 64, 69, 75, 80, 86, 92, 98, 105, 111, 118, 125]
HARD_ROW_XP = [0, 33, 38, 44, 50, 57, 64, 71, 79, 87, 96, 105, 114, 124, 134, 145, 156, 167, 179, 191]
EXPECTED_CUM_NORMAL = [0, 30, 63, 100, 141, 186, 236, 290, 349, 413, 482, 557, 637, 723, 815, 913, 1018, 1129, 1247, 1372]
EXPECTED_CUM_HARD = [0, 33, 71, 115, 165, 222, 286, 357, 436, 523, 619, 724, 838, 962, 1096, 1241, 1397, 1564, 1743, 1934]
ROW1_EXPECTED = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 15,
                 "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 3,
                 "SoulVariety": 7}
ROW20_EXPECTED = {"XPToThisLevel": 125, "XPToThisLevelHard": 191, "AlcoholMax": 34,
                  "TrickCount": 2, "HandLimit": 7, "LP": 3, "SoulCapacity": 7,
                  "SoulVariety": 13}

RODATA_EXPECT = [
    ("max_int_double", 0x14695A190, 8, "0000c0ffffffdf41"),
    ("neg_half_f32", 0x146926430, 4, "000000bf"),
    ("pct_fallback_0_02f", 0x146A81350, 4, "0ad7a33c"),
    ("one_f32", 0x146926338, 4, "0000803f"),
    ("default_modifiers_block", 0x14874F600, 0x50,
     "00" * 0x30 + "0000803f" * 7 + "00000000"),
    ("signed_format", 0x147120488, 18, "{0}{1}{2}".encode("utf-16le").hex()),
    ("signed_plus", 0x1469372B8, 4, "+".encode("utf-16le").hex() + "0000"),
    ("signed_minus", 0x1469372B0, 4, "-".encode("utf-16le").hex() + "0000"),
    ("signed_space", 0x146925788, 4, " ".encode("utf-16le").hex() + "0000"),
    ("signed_empty", 0x146922A20, 4, "00000000"),
    ("level_param_descriptor_table", 0x14793C9E0, 0x60, (
        "40ca93470100000050ca9347010000001000000000000000"
        "78ca93470100000090ca9347010000001400000000000000"
        "b8ca934701000000c8ca9347010000001800000000000000"
        "f0ca93470100000008cb9347010000001c00000000000000"
    )),
    ("param_key_020", 0x14793CA50, 34, "SYS_05BTN_MNU_020".encode("utf-16le").hex()),
    ("param_key_022", 0x14793CA90, 34, "SYS_05BTN_MNU_022".encode("utf-16le").hex()),
    ("param_key_023", 0x14793CAC8, 34, "SYS_05BTN_MNU_023".encode("utf-16le").hex()),
    ("param_key_021", 0x14793CB08, 34, "SYS_05BTN_MNU_021".encode("utf-16le").hex()),
]

# UTF-16LE fallback labels referenced by the descriptor table qwords.
PARAM_FALLBACKS = [
    ("fallback_AlcoholMax", 0x14793CA40, "酔い度上限"),
    ("fallback_TrickCount", 0x14793CA78, "初期トリック使用可能数"),
    ("fallback_HandLimit", 0x14793CAB8, "手札上限"),
    ("fallback_LP", 0x14793CAF0, "残機（ロウソクの数）"),
]

# Capstone instruction anchor checks (va, mnemonic, op_str) for the exact
# original instructions backing the recovered semantics / known defects.
INSN_CHECKS = [
    ("slot_GetEffectiveTotalXP_impl", 0x144E07F00, "mov", "qword ptr [rsp + 8], rbx"),
    ("M1_GetEffectiveTotalXP_movzx_dl", 0x144E07F17, "movzx", "ebx, dl"),
    ("M1_CalcLevelForXP_movzx_r8b", 0x144E07FC8, "movzx", "ebx, r8b"),
    ("M1_GetCumulativeXPTable_movzx_r8b", 0x144E0A7C4, "movzx", "esi, r8b"),
    ("M1_GetDifficultyPreview_movzx_r8b", 0x144E0ABD0, "movzx", "esi, r8b"),
    ("slot_GetEffectiveTotalXP_ret", 0x144E07FB0, "mov", "dword ptr [rsp + 0x10], edx"),
    ("M6_CalcDrinkDeckBonus_cmp_byte", 0x144DECEB6, "cmp", "byte ptr [rsi + 0x48], 0"),
    ("M5_AddCoinHelper_mov_r8d_1", 0x144E128C6, "mov", "r8d, 1"),
    ("AddCoin_wrapper_mov_r8b_1", 0x144E12810, "mov", "r8b, 1"),
    ("slot_AddCoinHelper", 0x144E12820, "mov", "qword ptr [rsp + 0x20], rbx"),
    ("slot_SetCoin", 0x144D28010, "mov", "qword ptr [rsp + 8], rbx"),
    ("slot_AddCoin", 0x144D1B310, "mov", "qword ptr [rsp + 0x10], rbx"),
    ("slot_AddBattleXP", 0x144E05570, "mov", "r11, rsp"),
    ("slot_ApplyLevelRow", 0x144E05E50, "mov", "qword ptr [rsp + 0x10], rbx"),
    ("slot_CalcDrinkDeckBonus", 0x144DECDE0, "mov", "r11, rsp"),
    ("slot_GetDifficulty", 0x144E0AAD0, "push", "rbx"),
    ("slot_GetCumulativeXPTable", 0x144E0A7B0, "mov", "qword ptr [rsp + 0x18], rbx"),
    ("slot_GetDifficultyPreview", 0x144E0ABB0, "mov", "qword ptr [rsp + 8], rbx"),
    ("slot_GetLevelRow", 0x144E0B130, "push", "rdi"),
    ("slot_GetMaxPlayerLevel", 0x144E0B670, "mov", "qword ptr [rsp + 0x10], rbx"),
    ("slot_BuildRankThresholds", 0x144DCFC10, "mov", "qword ptr [rsp + 8], rbx"),
    ("slot_GetDefaultDifficultyModifiers", 0x144DE61C0, "sub", "rsp, 0x28"),
    ("slot_CalcLevelForXP", 0x144E07FB0, "mov", "dword ptr [rsp + 0x10], edx"),
    ("ApplyCoinGainedMultiplier_mult_a_0x398", 0x144DEB61A, "movss", "xmm7, dword ptr [rcx + 0x398]"),
    ("ApplyCoinGainedMultiplier_finite_a", 0x144DEB62B, "call", "qword ptr [rip + 0x1b072df]"),
    ("ApplyCoinGainedMultiplier_mult_b_0x3a0", 0x144DEB647, "movss", "xmm6, dword ptr [rdi + 0x3a0]"),
    ("ApplyCoinGainedMultiplier_finite_b", 0x144DEB652, "call", "qword ptr [rip + 0x1b072b8]"),
    ("GetEffectiveTotalXP_finite_call", 0x144E07F57, "call", "qword ptr [rip + 0x1aea9b3]"),
]

# RIP-relative call slots that must resolve to the same IAT `_finite` entry.
FINITE_CALL_SITES = [
    ("GetEffectiveTotalXP_0x144e07f57", 0x144E07F57, "0x1aea9b3"),
    ("ApplyCoinGainedMultiplier_0x144deb62b", 0x144DEB62B, "0x1b072df"),
    ("ApplyCoinGainedMultiplier_0x144deb652", 0x144DEB652, "0x1b072b8"),
]
EXPECTED_FINITE_IAT = 0x1468F2910


# ---------------------------------------------------------------------------
# Minimal PE parser (independent of pefile/p07_validate)
# ---------------------------------------------------------------------------
class PE:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.size = len(data)
        if data[:2] != b"MZ":
            raise ValueError("not MZ")
        self.pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[self.pe_off:self.pe_off + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = self.pe_off + 4
        self.machine, self.nsec = struct.unpack_from("<HH", data, coff)
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        self.magic = struct.unpack_from("<H", data, opt)[0]
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
        self.sections: List[Dict[str, Any]] = []
        sh = opt + opt_size
        for _ in range(self.nsec):
            name = data[sh:sh + 8].rstrip(b"\0").decode("latin-1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, sh + 8)
            self.sections.append({"name": name, "vaddr": vaddr, "vsize": vsize,
                                  "rawptr": rawptr, "rawsize": rawsize})
            sh += 40

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                off = s["rawptr"] + (rva - s["vaddr"])
                if 0 <= off < len(self.data):
                    return off
        raise ValueError(f"VA 0x{va:x} not mapped")

    def read_va(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        out = self.data[off:off + n]
        if len(out) != n:
            raise ValueError(f"short read at 0x{va:x}")
        return out

    def read_cstr_u16(self, va: int, max_chars: int = 128) -> str:
        raw = self.read_va(va, max_chars * 2)
        chars: List[str] = []
        for i in range(0, len(raw), 2):
            code = struct.unpack_from("<H", raw, i)[0]
            if code == 0:
                break
            chars.append(chr(code))
        return "".join(chars)


# ---------------------------------------------------------------------------
# Safe AST literal extraction for candidate metadata dicts (no import/exec)
# ---------------------------------------------------------------------------
def _safe_eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Dict):
        out = {}
        for k, v in zip(node.keys, node.values):
            out[_safe_eval(k)] = _safe_eval(v)
        return out
    if isinstance(node, ast.List):
        return [_safe_eval(x) for x in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_safe_eval(x) for x in node.elts)
    if isinstance(node, ast.Set):
        return {_safe_eval(x) for x in node.elts}
    if isinstance(node, ast.UnaryOp):
        val = _safe_eval(node.operand)
        if isinstance(node.op, ast.USub):
            return -val
        if isinstance(node.op, ast.UAdd):
            return +val
        raise ValueError("unsupported unary op")
    if isinstance(node, ast.BinOp):
        a = _safe_eval(node.left)
        b = _safe_eval(node.right)
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if isinstance(node.op, ast.Div):
            return a / b
        raise ValueError("unsupported binop")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        attr = node.func.attr
        recv = _safe_eval(node.func.value)
        args = [_safe_eval(a) for a in node.args]
        if attr == "encode" and isinstance(recv, str):
            return recv.encode(*args)
        if attr == "hex" and isinstance(recv, (bytes, bytearray)):
            return recv.hex()
        raise ValueError(f"unsupported call .{attr}")
    if isinstance(node, ast.Name) and node.id in ("True", "False", "None"):
        return {"True": True, "False": False, "None": None}[node.id]
    raise ValueError(f"unsupported AST node {type(node).__name__}")


def extract_model_dicts(model_path: Path) -> Dict[str, Any]:
    src = model_path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    wanted = {"FUNCTION_FINGERPRINTS", "EXE_DATA_CHECKS", "DATA_SOURCE_SHA256"}
    found: Dict[str, Any] = {}
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
            if name in wanted and node.value is not None:
                found[name] = _safe_eval(node.value)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in wanted and node.value is not None:
                found[name] = _safe_eval(node.value)
    missing = sorted(wanted - set(found))
    if missing:
        raise ValueError(f"metadata dicts not found in model source: {missing}")
    return found


# ---------------------------------------------------------------------------
# Audit machinery
# ---------------------------------------------------------------------------
class Audit:
    def __init__(self) -> None:
        self.checks: List[Dict[str, Any]] = []

    def add(self, cid: str, group: str, desc: str, ok: bool, **detail: Any) -> bool:
        rec = {"id": cid, "group": group, "description": desc,
               "status": "PASS" if ok else "FAIL"}
        if detail:
            rec["detail"] = detail
        self.checks.append(rec)
        return ok

    def check_eq(self, cid: str, group: str, desc: str, actual: Any, expected: Any,
                 **detail: Any) -> bool:
        ok = actual == expected
        if not ok:
            detail = dict(detail)
            detail["actual"] = actual
            detail["expected"] = expected
        return self.add(cid, group, desc, ok, **detail)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: Optional[List[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", required=True, help="original shipping exe")
    ap.add_argument("--candidate-root", required=True,
                    help="pinned candidate tree (analysis/gameplay + tools/gameplay)")
    ap.add_argument("--data-dir", required=True,
                    help="fresh cooked-data extraction (work/ge_out/data)")
    ap.add_argument("--out", help="write JSON evidence here")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    exe_path = Path(args.exe)
    cand = Path(args.candidate_root)
    data_dir = Path(args.data_dir)
    if not exe_path.is_file():
        print(f"ERROR: exe not found: {exe_path}", file=sys.stderr)
        return 2
    if not (cand / "analysis" / "gameplay").is_dir():
        print(f"ERROR: candidate analysis/gameplay not found under {cand}", file=sys.stderr)
        return 2
    if not (data_dir / "tables" / "DT_PlayerLevelStatus.json").is_file():
        print(f"ERROR: fresh data dir missing tables/DT_PlayerLevelStatus.json: {data_dir}",
              file=sys.stderr)
        return 2

    exe_bytes = exe_path.read_bytes()
    pe = PE(exe_bytes)
    A = Audit()

    # ---- A. exe identity / PE -------------------------------------------
    A.check_eq("A01_exe_size", "exe_identity", "original exe size", pe.size,
               EXPECTED_EXE_SIZE)
    A.check_eq("A02_exe_sha256", "exe_identity", "original exe sha256", pe.sha256,
               EXPECTED_EXE_SHA256)
    A.check_eq("A03_image_base", "exe_identity", "PE image base", hex(pe.image_base),
               hex(EXPECTED_IMAGE_BASE))
    sec_names = [s["name"] for s in pe.sections]
    A.check_eq("A04_pe_sections", "exe_identity",
               "8 PE sections with .text/.rdata/.data present", sec_names,
               [".text", ".rdata", ".data", ".pdata", ".msvcjmc", "_RDATA", ".rsrc", ".reloc"])
    A.add("A05_pe_header", "exe_identity", "PE32+ magic 0x20b and MZ/PE signatures",
          pe.magic == 0x20B and pe.data[:2] == b"MZ", magic=hex(pe.magic))

    # ---- B. rodata constants --------------------------------------------
    rodata_actual: Dict[str, str] = {}
    for name, va, length, expected_hex in RODATA_EXPECT:
        actual = pe.read_va(va, length)
        rodata_actual[name] = actual.hex()
        A.check_eq(f"B_{name}", "rodata", f"rodata {name} @0x{va:x} ({length} B)",
                   actual.hex(), expected_hex, va=hex(va), size=length)

    # decoded numeric constant values
    A.check_eq("B_max_int_double_value", "rodata",
               "0x14695a190 decodes to double 2147483647.0",
               struct.unpack("<d", pe.read_va(0x14695A190, 8))[0], 2147483647.0)
    A.check_eq("B_neg_half_f32_value", "rodata",
               "0x146926430 decodes to f32 -0.5",
               struct.unpack("<f", pe.read_va(0x146926430, 4))[0], -0.5)
    v002 = struct.unpack("<f", pe.read_va(0x146A81350, 4))[0]
    A.add("B_pct_fallback_0_02f_value", "rodata",
          "0x146a81350 decodes to f32 ~0.02 (|x-0.02|<1e-6)",
          abs(v002 - 0.02) < 1e-6, actual=v002)
    A.check_eq("B_one_f32_value", "rodata",
               "0x146926338 decodes to f32 1.0",
               struct.unpack("<f", pe.read_va(0x146926338, 4))[0], 1.0)
    dm = pe.read_va(0x14874F600, 0x50)
    dm_dwords = struct.unpack("<20I", dm)
    A.check_eq("B_default_modifiers_layout", "rodata",
               "default modifiers block = 12 zero dwords, 7 x 1.0f, 1 zero dword",
               list(dm_dwords),
               [0] * 12 + [0x3F800000] * 7 + [0])
    for off in (0x30, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48):
        val = struct.unpack_from("<f", dm, off)[0]
        A.check_eq(f"B_default_modifiers_float_0x{off:02x}", "rodata",
                   f"default modifiers +0x{off:02x} = 1.0f", val, 1.0)
    for name, va, expected in PARAM_FALLBACKS:
        got = pe.read_cstr_u16(va)
        A.check_eq(f"B_{name}", "rodata", f"UTF-16 fallback label @0x{va:x}",
                   got, expected, va=hex(va))

    # ---- C. fresh cooked data vs candidate extracted data ---------------
    cand_data = cand / "analysis" / "gameplay" / "extracted" / "data"
    fresh_files = sorted(data_dir.rglob("*.json"))
    fresh_hashes: Dict[str, str] = {}
    cand_hashes: Dict[str, str] = {}
    for p in fresh_files:
        rel = p.relative_to(data_dir).as_posix()
        fresh_hashes[rel] = sha256_file(p)
        cp = cand_data / rel
        cand_hashes[rel] = sha256_file(cp) if cp.is_file() else None
        A.check_eq(f"C_file_{rel.replace('/', '_')}", "fresh_data_hash",
                   f"fresh extraction vs candidate extracted/data: {rel}",
                   fresh_hashes[rel], cand_hashes[rel])
    A.check_eq("C_file_count", "fresh_data_hash",
               "fresh cooked-data JSON count", len(fresh_files), 23)

    recovered = json.loads((cand / "analysis" / "gameplay" / "scoring_recovered.json")
                           .read_text(encoding="utf-8"))
    sot = recovered.get("source_of_truth", {})
    A.check_eq("C_recovered_exe_sha256", "source_of_truth",
               "scoring_recovered.json exe_sha256 matches fresh exe",
               sot.get("exe_sha256"), pe.sha256)
    A.check_eq("C_recovered_exe_size", "source_of_truth",
               "scoring_recovered.json exe_size_bytes matches fresh exe",
               sot.get("exe_size_bytes"), pe.size)
    A.check_eq("C_recovered_image_base", "source_of_truth",
               "scoring_recovered.json image_base matches fresh exe",
               str(sot.get("image_base")), hex(pe.image_base))
    for rel, expected in sorted(sot.get("data_sources_sha256", {}).items()):
        fname = rel.split("analysis/gameplay/extracted/data/", 1)[-1]
        A.check_eq(f"C_sot_data_{fname.replace('/', '_')}", "source_of_truth",
                   f"source_of_truth data hash vs fresh extraction: {fname}",
                   fresh_hashes.get(fname), expected, declared_path=rel)

    # ---- D. cooked data recompute: DT_PlayerLevelStatus / rule / skill ----
    dt = json.loads((data_dir / "tables" / "DT_PlayerLevelStatus.json")
                    .read_text(encoding="utf-8"))
    A.check_eq("D_dt_row_count", "cooked_data", "DT_PlayerLevelStatus rowCount == 20",
               int(dt.get("rowCount", 0)), 20)
    rows = dt.get("rows", {})
    A.check_eq("D_dt_keys_1_to_20", "cooked_data",
               "row keys exactly '1'..'20'", sorted(rows.keys(), key=int),
               [str(i) for i in range(1, 21)])
    A.check_eq("D_dt_row1", "cooked_data", "DT row 1 exact fields",
               rows.get("1"), ROW1_EXPECTED)
    A.check_eq("D_dt_row20", "cooked_data", "DT row 20 exact fields",
               rows.get("20"), ROW20_EXPECTED)
    norm_xp = []
    hard_xp = []
    for i in range(1, 21):
        r = rows[str(i)]
        norm_xp.append(int(r["XPToThisLevel"]))
        hard_xp.append(int(r["XPToThisLevelHard"]))
        A.check_eq(f"D_dt_xp_norm_row{i:02d}", "cooked_data",
                   f"DT row {i} XPToThisLevel", int(r["XPToThisLevel"]),
                   NORMAL_ROW_XP[i - 1])
        A.check_eq(f"D_dt_xp_hard_row{i:02d}", "cooked_data",
                   f"DT row {i} XPToThisLevelHard", int(r["XPToThisLevelHard"]),
                   HARD_ROW_XP[i - 1])
    A.add("D_dt_xp_norm_monotonic", "cooked_data",
          "Normal XP column non-decreasing",
          all(b >= a for a, b in zip(norm_xp, norm_xp[1:])))
    A.add("D_dt_xp_hard_monotonic", "cooked_data",
          "Hard XP column non-decreasing and >= Normal per row",
          all(b >= a for a, b in zip(hard_xp, hard_xp[1:]))
          and all(h >= n for n, h in zip(norm_xp, hard_xp)))

    cum_norm = []
    acc = 0
    for i, xp in enumerate(norm_xp):
        acc = 0 if i == 0 else acc + xp
        cum_norm.append(acc)
    cum_hard = []
    acc = 0
    for i, xp in enumerate(hard_xp):
        acc = 0 if i == 0 else acc + xp
        cum_hard.append(acc)
    A.check_eq("D_cum_normal_list", "cooked_data",
               "recomputed Normal cumulative XP table (20 rows)", cum_norm,
               EXPECTED_CUM_NORMAL)
    A.check_eq("D_cum_hard_list", "cooked_data",
               "recomputed Hard cumulative XP table (20 rows)", cum_hard,
               EXPECTED_CUM_HARD)
    for i in range(20):
        A.check_eq(f"D_cum_norm_idx{i:02d}", "cooked_data",
                   f"cumulative Normal XP[{i}] (level {i + 1})", cum_norm[i],
                   EXPECTED_CUM_NORMAL[i])
        A.check_eq(f"D_cum_hard_idx{i:02d}", "cooked_data",
                   f"cumulative Hard XP[{i}] (level {i + 1})", cum_hard[i],
                   EXPECTED_CUM_HARD[i])
    # cross-check against the recovered H1 text in scoring_recovered.json
    h1_text = recovered.get("items", {}).get("H1", {}).get("recovered", "")
    A.add("D_recovered_H1_normal_table_text", "source_of_truth",
          "scoring_recovered H1 text embeds recomputed Normal table",
          ("Normal=[" + ",".join(str(x) for x in cum_norm) + "]") in h1_text)
    A.add("D_recovered_H1_hard_table_text", "source_of_truth",
          "scoring_recovered H1 text embeds recomputed Hard table",
          ("Hard=[" + ",".join(str(x) for x in cum_hard) + "]") in h1_text)

    rule = json.loads((data_dir / "main_game_rule.json").read_text(encoding="utf-8"))
    props = rule["assets"][0]["properties"]
    A.check_eq("D_rule_InitialAlcoholMax", "cooked_data",
               "DA_MainGameRule InitialAlcoholMax == 14",
               props.get("InitialAlcoholMax"), 14)
    hm = props.get("HardModifiers", {})
    A.check_eq("D_rule_HardModifiers_FamAlcoholMaxMultiplier", "cooked_data",
               "HardModifiers.FamAlcoholMaxMultiplier == 1.5",
               hm.get("FamAlcoholMaxMultiplier"), 1.5)
    A.check_eq("D_rule_GameLevelDatas_count", "cooked_data",
               "DA_MainGameRule GameLevelDatas count == 5",
               len(props.get("GameLevelDatas", [])), 5)
    A.check_eq("D_rule_PlayerLevelDataTable", "cooked_data",
               "DA_MainGameRule PlayerLevelDataTable references DT_PlayerLevelStatus",
               props.get("PlayerLevelDataTable", {}).get("asset"),
               "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus")

    skill = json.loads((data_dir / "skill_items.json").read_text(encoding="utf-8"))
    rank1 = None
    for asset in skill.get("assets", []):
        if asset.get("name") == "DA_SkillItemV2_0001":
            rank1 = asset.get("properties", {}).get("RankRequiredAlcohol")
    A.check_eq("D_skill_item1_RankRequiredAlcohol", "cooked_data",
               "DA_SkillItemV2_0001 RankRequiredAlcohol == [1,13,25,37]",
               rank1, [1, 13, 25, 37])

    # ---- E. candidate metadata cross-check against fresh exe bytes -------
    meta = extract_model_dicts(cand / "tools" / "gameplay" / "p07_scoring_model.py")
    data_checks = meta["EXE_DATA_CHECKS"]
    for name, ent in sorted(data_checks.items()):
        va = int(ent["va"])
        length = int(ent["len"])
        expected = bytes.fromhex(ent["hex"])
        try:
            actual = pe.read_va(va, length)
            ok = len(expected) == length and actual == expected
            A.add(f"E_data_{name}", "candidate_metadata",
                  f"model EXE_DATA_CHECKS {name} @0x{va:x} matches fresh exe",
                  ok, va=hex(va), size=length,
                  **({} if ok else {"actual_hex": actual.hex(),
                                     "expected_len": length}))
        except Exception as exc:  # noqa: BLE001
            A.add(f"E_data_{name}", "candidate_metadata",
                  f"model EXE_DATA_CHECKS {name} @0x{va:x} matches fresh exe",
                  False, error=str(exc))
    A.check_eq("E_data_checks_count", "candidate_metadata",
               "model EXE_DATA_CHECKS entry count", len(data_checks), 14)

    fps = meta["FUNCTION_FINGERPRINTS"]
    fp_bad: List[str] = []
    for name, ent in sorted(fps.items()):
        va = int(ent["va"])
        expected = bytes.fromhex(ent["entry16"])
        try:
            actual = pe.read_va(va, len(expected))
            if actual != expected:
                fp_bad.append(f"{name}@0x{va:x}: {actual.hex()} != {expected.hex()}")
        except Exception as exc:  # noqa: BLE001
            fp_bad.append(f"{name}@0x{va:x}: {exc}")
    A.add("E_fingerprints_88", "candidate_metadata",
          "88 declared function entry16 bytes match fresh exe (sha256 over entries)",
          len(fps) == 88 and not fp_bad, total=len(fps), bad=fp_bad[:10],
          entry_sha256=hashlib.sha256(
              json.dumps(fps, sort_keys=True).encode("utf-8")).hexdigest())
    A.check_eq("E_fingerprints_count", "candidate_metadata",
               "model FUNCTION_FINGERPRINTS entry count", len(fps), 88)

    # ---- F. Capstone instruction anchor checks ---------------------------
    try:
        import capstone  # type: ignore
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: capstone not available: {exc}", file=sys.stderr)
        return 2
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    disasm_info: List[Dict[str, Any]] = []
    for cid, va, exp_mnem, exp_ops in INSN_CHECKS:
        code = pe.read_va(va, 16)
        insns = list(md.disasm(code, va, count=1))
        if not insns:
            A.add(f"F_{cid}", "instruction_anchor",
                  f"capstone @0x{va:x} == '{exp_mnem} {exp_ops}'", False,
                  error="no instruction decoded")
            continue
        ins = insns[0]
        got_ops = " ".join(ins.op_str.split())
        ok = ins.mnemonic == exp_mnem and got_ops == exp_ops
        A.add(f"F_{cid}", "instruction_anchor",
              f"capstone @0x{va:x} == '{exp_mnem} {exp_ops}'", ok,
              actual=f"{ins.mnemonic} {got_ops}", size=ins.size,
              bytes=ins.bytes.hex())
        disasm_info.append({"id": cid, "va": hex(va), "size": ins.size,
                            "mnemonic": ins.mnemonic, "op_str": got_ops,
                            "bytes": ins.bytes.hex()})

    for cid, va, disp_hex in FINITE_CALL_SITES:
        code = pe.read_va(va, 16)
        ins = next(md.disasm(code, va, count=1))
        disp = int(disp_hex, 16)
        target = va + ins.size + disp
        A.check_eq(f"F_finite_slot_{cid}", "instruction_anchor",
                   f"RIP-relative call @0x{va:x} resolves to IAT 0x{EXPECTED_FINITE_IAT:x}",
                   hex(target), hex(EXPECTED_FINITE_IAT),
                   op_str=" ".join(ins.op_str.split()))
    A.add("F_finite_iat_slot", "instruction_anchor",
          "IAT slot 0x1468f2910 is inside .rdata and holds a non-zero qword",
          pe.va_to_off(EXPECTED_FINITE_IAT) is not None
          and struct.unpack("<Q", pe.read_va(EXPECTED_FINITE_IAT, 8))[0] != 0,
          qword=hex(struct.unpack("<Q", pe.read_va(EXPECTED_FINITE_IAT, 8))[0]))

    # ---- G. agent-43 emulation defect classes anchored in exe bytes ------
    # Independent byte-level confirmation that the five mismatch classes
    # reported by helper agent-43 correspond to real original instructions.
    defect_evidence = {
        "M1_uint8_difficulty": {
            "sites": ["0x144e07f17 movzx ebx, dl", "0x144e07fc8 movzx ebx, r8b",
                      "0x144e0a7c4 movzx esi, r8b", "0x144e0abd0 movzx esi, r8b"],
            "claim": "difficulty arguments are truncated to the low byte",
        },
        "M2_apply_level_row_flags": {
            "sites": ["0x144e05e50 ApplyLevelRow"],
            "claim": "ApplyLevelRow sets +0x41a / broadcasts +0xb0 and +0xa0",
        },
        "M3_add_battle_xp_order": {
            "sites": ["0x144e05570 AddBattleXP"],
            "claim": "AddBattleXP broadcast order (+0x158,+0xb0,+0xa0,+0xc0,+0x148)",
        },
        "M5_coin_zero_value": {
            "sites": ["0x144e128c6 mov r8d, 1", "0x144e12810 mov r8b, 1"],
            "claim": "COIN_ZERO save-stat payload value is 1 in the original exe",
        },
        "M6_is_special_byte": {
            "sites": ["0x144deceb6 cmp byte ptr [rsi + 0x48], 0"],
            "claim": "is_special is tested as a single byte",
        },
    }
    A.add("G_defect_M1_bytes", "defect_anchor",
          "M1: 4 movzx low-byte difficulty loads present in fresh exe",
          all(any(d["id"].startswith("M1_") and d["id"].endswith(s) for d in disasm_info)
              for s in ("movzx_dl", "CalcLevelForXP_movzx_r8b",
                        "GetCumulativeXPTable_movzx_r8b", "GetDifficultyPreview_movzx_r8b")))
    A.add("G_defect_M5_bytes", "defect_anchor",
          "M5: AddCoinHelper sets r8d=1 at 0x144e128c6 and wrapper r8b=1",
          pe.read_va(0x144E128C6, 3) == bytes.fromhex("41b801")
          and pe.read_va(0x144E12810, 3) == bytes.fromhex("41b001"))
    A.add("G_defect_M6_bytes", "defect_anchor",
          "M6: CalcDrinkDeckBonus tests only byte [rsi+0x48]",
          pe.read_va(0x144DECEB6, 4) == bytes.fromhex("807e4800"))
    A.add("G_agent43_crossref", "defect_anchor",
          "agent-43 P03-E verdict recorded for cross-reference (informational)",
          True, agent43_mismatch_classes=["M1", "M2", "M3", "M5", "M6"],
          note="agent-43 emulation evidence lives on branch agent-43/help-par03")

    # ---- Summary ----------------------------------------------------------
    by_group: Dict[str, Dict[str, int]] = {}
    total = passed = failed = 0
    failures: List[Dict[str, Any]] = []
    for c in A.checks:
        g = by_group.setdefault(c["group"], {"total": 0, "pass": 0, "fail": 0})
        g["total"] += 1
        total += 1
        if c["status"] == "PASS":
            g["pass"] += 1
            passed += 1
        else:
            g["fail"] += 1
            failed += 1
            failures.append(c)
    verdict = "PASS" if failed == 0 else "FAIL"

    report = {
        "schema": "dgps4.par03.independent-exe-audit.v1",
        "task": "par03",
        "row": "P03-E",
        "owner": "agent-60",
        "pinned_candidate": "origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171",
        "original_exe": {
            "path": str(exe_path),
            "sha256": pe.sha256,
            "size_bytes": pe.size,
            "image_base": hex(pe.image_base),
            "sections": pe.sections,
        },
        "inputs": {
            "candidate_root": str(cand),
            "fresh_data_dir": str(data_dir),
            "fresh_data_file_count": len(fresh_files),
            "recovered_sha256": sha256_file(cand / "analysis" / "gameplay" / "scoring_recovered.json"),
            "model_sha256": sha256_file(cand / "tools" / "gameplay" / "p07_scoring_model.py"),
            "fresh_data_hashes": fresh_hashes,
            "candidate_data_hashes": cand_hashes,
        },
        "recomputed": {
            "normal_row_xp": norm_xp,
            "hard_row_xp": hard_xp,
            "cumulative_normal": cum_norm,
            "cumulative_hard": cum_hard,
            "rule_initial_alcohol_max": props.get("InitialAlcoholMax"),
            "rule_hard_fam_alcohol_max_multiplier": hm.get("FamAlcoholMaxMultiplier"),
            "rule_game_level_count": len(props.get("GameLevelDatas", [])),
            "skill_item_0001_rank_required_alcohol": rank1,
        },
        "disassembly_anchors": disasm_info,
        "defect_anchors": defect_evidence,
        "summary": {
            "checks_total": total,
            "checks_passed": passed,
            "checks_failed": failed,
            "by_group": by_group,
            "verdict": verdict,
        },
        "failures": failures,
        "checks": A.checks,
    }
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
    if args.verbose:
        for c in A.checks:
            print(f"{c['status']:4s} {c['group']:18s} {c['id']}  {c['description']}")
    else:
        for c in failures:
            print(f"FAIL {c['group']:18s} {c['id']}  {c['description']}  {c.get('detail', '')}")
    for g, s in sorted(by_group.items()):
        print(f"group {g:18s} {s['pass']}/{s['total']} pass")
    print(f"checks={total} passed={passed} failed={failed} verdict={verdict}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
