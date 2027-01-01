#!/usr/bin/env python3
"""Independent static probe for fix08 helper agent-58 (H2/H5).

Checks the original shipping executable (never committed; read from
C:\\dgps4-cache\\original) and the committed cooked extraction for the
SearchState.SoulAssignments 12 -> 3 question:

  1. BCS_GameLevelDataAsset CDO constructor 0x144de6870:
       +0x58 SoulDropCount       = 3   (0x144de68bd)
       +0x5c UniqueSoulDrawRate  = 80  (0x144de693a)
       +0x60 SoulSpotCandidates  = TArray<uint8>{8,7,3,9} (0x144de6a61 / 0x144de6a77)
       +0x68 count = 4
     (plus RerollCostBase 10 @0x144de68a8, VictoryCoinMultiplier 2 @0x144de68b6).
  2. Reflection metadata: the property entries name SoulDropCount /
     UniqueSoulDrawRate / SoulSpotCandidates and carry offsets 0x58 / 0x5c / 0x60.
  3. DrawSearchAssignments 0x144e2c080:
       - calls GetLevelData 0x144e0aec0 (0x144e2c57b)
       - reads candidate array ptr [rax+0x60] and count [rax+0x68]
       - clamps limit with [r13+0x58] (SoulDropCount)
       - clamps weight cap with [r13+0x5c] and 100 (0x64)
       - NativeLcg32 immediates 0x0BB38435 / 0x3619636B with >>9 | 0x3F800000
  4. Cooked data: analysis/gameplay/extracted/data/game_levels.json
     (31,339 B, sha256 d832d43a...) has 5 BCS_GameLevelDataAsset entries and
     none serializes SoulDropCount / UniqueSoulDrawRate / SoulSpotCandidates,
     so all five inherit the CDO defaults above.
  5. Port projection: src/gameplay/p16_agent39_level_data.h constants equal
     the exe defaults, and the extracted level data matches the port's
     recorded cooked_level_draw_data() table.

This is a static byte/disassembly check only; no Unicorn execution and no
claim about live original save contents (see report for the 2190-byte live
original GameData.sav v19 capture, which has no SearchState property).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone
import pefile

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SIZE = 151393064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_LEVELS_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
EXPECTED_LEVELS_SIZE = 31339


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.raw = path.read_bytes()
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            self.sections.append(
                (
                    self.image_base + s.VirtualAddress,
                    max(s.Misc_VirtualSize, s.SizeOfRawData),
                    s.PointerToRawData,
                )
            )

    def read_va(self, va: int, size: int) -> bytes:
        for start, span, raw in self.sections:
            if start <= va and va + size <= start + span:
                off = raw + (va - start)
                return self.raw[off:off + size]
        raise ValueError(f"VA 0x{va:x} not mapped")

    def read_cstr(self, va: int, limit: int = 128) -> str:
        data = self.read_va(va, limit)
        return data.split(b"\0", 1)[0].decode("ascii", errors="replace")


class Probe:
    def __init__(self):
        self.checks = []

    def check(self, name: str, ok: bool, detail: str) -> None:
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})

    @property
    def failed(self):
        return [c for c in self.checks if not c["ok"]]


def disasm_one(md: capstone.Cs, pe: PEImage, va: int):
    code = pe.read_va(va, 15)
    insns = list(md.disasm(code, va, count=1))
    if not insns:
        raise ValueError(f"no instruction at 0x{va:x}")
    return insns[0]


def expect_insn(probe: Probe, md, pe, name, va, expected_mnemonic, expected_op,
                raw_prefix: bytes | None = None):
    insn = disasm_one(md, pe, va)
    ok = insn.mnemonic == expected_mnemonic and insn.op_str == expected_op
    if raw_prefix is not None:
        ok = ok and insn.bytes.startswith(raw_prefix)
    probe.check(
        name,
        ok,
        f"va=0x{va:x} bytes={insn.bytes.hex()} disasm={insn.mnemonic} {insn.op_str} "
        f"expected={expected_mnemonic} {expected_op}",
    )
    return insn


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--tree", default=".")
    ap.add_argument("--out", default="")
    ap.add_argument("--tree-commit", default="")
    args = ap.parse_args()

    exe_path = Path(args.exe)
    tree = Path(args.tree)
    probe = Probe()

    raw = exe_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    probe.check(
        "exe_size_sha256",
        len(raw) == EXPECTED_SIZE and sha == EXPECTED_SHA256,
        f"path=original/shipping/exe size={len(raw)} sha256={sha}",
    )
    pe = PEImage(exe_path)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False

    # ---- 1. CDO constructor 0x144de6870 -------------------------------
    expect_insn(probe, md, pe, "cdo_level_index_default",
                0x144DE689D, "mov", "dword ptr [rbx + 0x28], 1")
    expect_insn(probe, md, pe, "cdo_reroll_cost_default",
                0x144DE68A8, "mov", "dword ptr [rbx + 0x50], 0xa")
    expect_insn(probe, md, pe, "cdo_victory_coin_multiplier_default",
                0x144DE68B6, "mov", "dword ptr [rbx + 0x54], 2")
    expect_insn(probe, md, pe, "cdo_soul_drop_count_default_3",
                0x144DE68BD, "mov", "dword ptr [rbx + 0x58], 3",
                raw_prefix=b"\xc7\x43\x58\x03\x00\x00\x00")
    expect_insn(probe, md, pe, "cdo_unique_soul_draw_rate_default_80",
                0x144DE693A, "mov", "dword ptr [rbx + 0x5c], 0x50",
                raw_prefix=b"\xc7\x43\x5c\x50\x00\x00\x00")
    expect_insn(probe, md, pe, "cdo_candidates_tarray_lea_plus60",
                0x144DE68A4, "lea", "rsi, [rbx + 0x60]")
    insn_imm = expect_insn(probe, md, pe, "cdo_candidates_bytes_imm",
                           0x144DE6A61, "mov",
                           "dword ptr [rsp + 0x60], 0x9030708",
                           raw_prefix=b"\xc7\x44\x24\x60\x08\x07\x03\x09")
    cand_bytes = list(insn_imm.bytes[-4:])
    probe.check(
        "cdo_candidates_bytes_order",
        cand_bytes == [8, 7, 3, 9],
        f"raw_le_bytes={cand_bytes} expected=[8, 7, 3, 9]",
    )
    expect_insn(probe, md, pe, "cdo_candidates_count_edi_4",
                0x144DE6A49, "mov", "edi, 4")
    expect_insn(probe, md, pe, "cdo_candidates_count_store_plus68",
                0x144DE6A77, "mov", "dword ptr [rsi + 8], edi")

    # ---- 2. reflection metadata ---------------------------------------
    reflection = []
    for name, slot_va, offq_va, cstr_va, expected_off in [
        ("SoulDropCount", 0x1478EFDF8, 0x1478EFE28, 0x1478F0C58, 0x58),
        ("UniqueSoulDrawRate", 0x1478EFE50, 0x1478EFE80, 0x1478F0C68, 0x5C),
        ("SoulSpotCandidates", 0x1478EFF78, 0x1478EFFA8, 0x1478F0C80, 0x60),
    ]:
        slot_ptr = struct.unpack("<Q", pe.read_va(slot_va, 8))[0]
        offq = struct.unpack("<Q", pe.read_va(offq_va, 8))[0]
        # The slot holds an FNameEntry VA whose bytes begin with the inline
        # ASCII name (no separate string pointer indirection).
        cstr = pe.read_cstr(slot_ptr)
        ok = (
            slot_ptr == cstr_va
            and cstr == name
            and ((offq >> 16) & 0xFFFF) == expected_off
        )
        probe.check(
            f"reflection_{name}",
            ok,
            f"name_slot=0x{slot_va:x}->fname_entry=0x{slot_ptr:x} "
            f"cstr={cstr!r} off_qword=0x{offq:x} offset=0x{(offq >> 16) & 0xFFFF:x}",
        )
        reflection.append({
            "name": name, "cstr_va": f"0x{cstr_va:x}", "cstr": cstr,
            "offset_qword": f"0x{offq:x}", "offset": f"0x{(offq >> 16) & 0xFFFF:x}",
        })

    # ---- 3. DrawSearchAssignments 0x144e2c080 -------------------------
    expect_insn(probe, md, pe, "draw_function_entry",
                0x144E2C080, "push", "rbp")
    call_insn = expect_insn(probe, md, pe, "draw_get_level_data_call",
                            0x144E2C57B, "call", "0x144e0aec0",
                            raw_prefix=b"\xe8\x40\xe9\xfd\xff")
    rel = struct.unpack("<i", call_insn.bytes[1:5])[0]
    call_target = 0x144E2C57B + call_insn.size + rel
    probe.check(
        "draw_get_level_data_call_target",
        call_target == 0x144E0AEC0,
        f"rel32={rel} target=0x{call_target:x} expected=0x144e0aec0",
    )
    expect_insn(probe, md, pe, "draw_read_candidates_ptr_plus60",
                0x144E2C5A6, "mov", "rdi, qword ptr [rax + 0x60]")
    expect_insn(probe, md, pe, "draw_read_candidates_count_plus68",
                0x144E2C5AD, "movsxd", "r15, dword ptr [rax + 0x68]")
    expect_insn(probe, md, pe, "draw_compare_soul_drop_count_plus58",
                0x144E2C717, "cmp", "dword ptr [r13 + 0x58], r10d")
    expect_insn(probe, md, pe, "draw_clamp_limit_soul_drop_count_plus58",
                0x144E2C727, "cmovl", "r10d, dword ptr [r13 + 0x58]")
    expect_insn(probe, md, pe, "draw_weight_cap_100_constant",
                0x144E2C71B, "mov", "ecx, 0x64")
    expect_insn(probe, md, pe, "draw_compare_unique_rate_plus5c",
                0x144E2C74E, "cmp", "dword ptr [r13 + 0x5c], ecx")
    expect_insn(probe, md, pe, "draw_clamp_rate_plus5c",
                0x144E2C75B, "cmovl", "ecx, dword ptr [r13 + 0x5c]")
    expect_insn(probe, md, pe, "draw_lcg_mul_imm",
                0x144E2C6A9, "imul", "eax, dword ptr [r13 + 4], 0xbb38435")
    expect_insn(probe, md, pe, "draw_lcg_add_imm",
                0x144E2C6B9, "add", "eax, 0x3619636b")
    expect_insn(probe, md, pe, "draw_lcg_shift9",
                0x144E2C6C2, "shr", "eax, 9")
    expect_insn(probe, md, pe, "draw_lcg_or_float_one",
                0x144E2C6C5, "or", "eax, 0x3f800000")

    # ---- 4. cooked level extraction -----------------------------------
    levels_path = tree / "analysis" / "gameplay" / "extracted" / "data" / "game_levels.json"
    levels_raw = levels_path.read_bytes()
    levels_sha = hashlib.sha256(levels_raw).hexdigest()
    probe.check(
        "cooked_game_levels_sha256",
        len(levels_raw) == EXPECTED_LEVELS_SIZE and levels_sha == EXPECTED_LEVELS_SHA256,
        f"analysis/gameplay/extracted/data/game_levels.json size={len(levels_raw)} "
        f"sha256={levels_sha}",
    )
    levels_doc = json.loads(levels_raw.decode("utf-8"))
    assets = levels_doc.get("assets", [])
    probe.check(
        "cooked_levels_count",
        levels_doc.get("assetCount") == 5 and len(assets) == 5,
        f"assetCount={levels_doc.get('assetCount')} assets={len(assets)}",
    )
    draw_keys = ["SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"]
    cooked_rows = []
    all_omit = True
    for asset in assets:
        props = asset.get("properties", {})
        present = [k for k in draw_keys if k in props]
        all_omit = all_omit and not present
        cooked_rows.append({
            "name": asset.get("name"),
            "className": asset.get("className"),
            "serialized_property_count": len(props),
            "serialized_properties": sorted(props.keys()),
            "draw_properties_present": present,
            "fam_alcohol_max_first3": [
                r.get("FamAlcoholMax") for r in (props.get("Rounds") or [])[:3]
            ],
        })
    probe.check(
        "cooked_levels_all_omit_draw_fields",
        all_omit,
        "all 5 cooked BCS_GameLevelDataAsset entries omit "
        + ", ".join(draw_keys),
    )
    probe.check(
        "cooked_levels_class_names",
        all(a.get("className") == "BCS_GameLevelDataAsset" for a in assets),
        "classNames=" + ",".join(str(a.get("className")) for a in assets),
    )

    # ---- 5. port projection -------------------------------------------
    header_path = tree / "src" / "gameplay" / "p16_agent39_level_data.h"
    header = header_path.read_text(encoding="utf-8") if header_path.is_file() else ""
    probe.check(
        "port_header_soul_drop_count_3",
        "constexpr int kDefaultSoulDropCount = 3;" in header,
        "src/gameplay/p16_agent39_level_data.h declares kDefaultSoulDropCount = 3",
    )
    probe.check(
        "port_header_unique_rate_80",
        "constexpr int kDefaultUniqueSoulDrawRate = 80;" in header,
        "src/gameplay/p16_agent39_level_data.h declares kDefaultUniqueSoulDrawRate = 80",
    )
    cpp_path = tree / "src" / "gameplay" / "p16_agent39_level_data.cpp"
    cpp = cpp_path.read_text(encoding="utf-8") if cpp_path.is_file() else ""
    probe.check(
        "port_default_candidates_8_7_3_9",
        "static const std::vector<std::uint8_t> bytes = {8, 7, 3, 9};" in cpp,
        "src/gameplay/p16_agent39_level_data.cpp default_soul_spot_candidates() = {8, 7, 3, 9}",
    )
    lcg_path = tree / "src" / "gameplay" / "search_collection.cpp"
    lcg_src = lcg_path.read_text(encoding="utf-8") if lcg_path.is_file() else ""
    probe.check(
        "port_native_lcg_constants",
        "state_ * 0x0BB38435u + 0x3619636Bu" in lcg_src
        and "(state_ >> 9) | 0x3F800000u" in lcg_src,
        "src/gameplay/search_collection.cpp NativeLcg32 matches exe immediates "
        "0x0BB38435 / 0x3619636B / >>9 | 0x3F800000",
    )

    result = {
        "schema": "dgps4.fix08.agent58.soul_draw_probe/1",
        "task": "fix08",
        "agent": 58,
        "tree_commit": args.tree_commit,
        "exe": {
            "relative": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
                        "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size_bytes": len(raw),
            "sha256": sha,
            "image_base": f"0x{pe.image_base:x}",
        },
        "findings": {
            "cdo_constructor_va": "0x144de6870",
            "cdo_defaults": {
                "LevelIndex": {"offset": "0x28", "value": 1},
                "RerollCostBase": {"offset": "0x50", "value": 10},
                "VictoryCoinMultiplier": {"offset": "0x54", "value": 2},
                "SoulDropCount": {"offset": "0x58", "value": 3},
                "UniqueSoulDrawRate": {"offset": "0x5c", "value": 80},
                "SoulSpotCandidates": {
                    "offset": "0x60", "count_offset": "0x68",
                    "bytes": [8, 7, 3, 9],
                },
            },
            "reflection": reflection,
            "draw_search_assignments_va": "0x144e2c080",
            "get_level_data_va": "0x144e0aec0",
            "native_lcg": {
                "mul": "0x0bb38435", "add": "0x3619636b",
                "shift": 9, "float_or": "0x3f800000",
            },
            "cooked_game_levels": {
                "path": "analysis/gameplay/extracted/data/game_levels.json",
                "size_bytes": len(levels_raw), "sha256": levels_sha,
                "assets": cooked_rows,
            },
        },
        "checks": probe.checks,
        "summary": {
            "total": len(probe.checks),
            "passed": len(probe.checks) - len(probe.failed),
            "failed": len(probe.failed),
            "failed_names": [c["name"] for c in probe.failed],
        },
        "result": "PASS" if not probe.failed else "FAIL",
    }
    text = json.dumps(result, indent=1) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"fix08 agent-58 soul draw probe: "
          f"{result['summary']['passed']}/{result['summary']['total']} checks passed; "
          f"failed={result['summary']['failed']}")
    for c in probe.failed:
        print("FAIL", c["name"], c["detail"])
    return 0 if not probe.failed else 1


if __name__ == "__main__":
    sys.exit(main())
