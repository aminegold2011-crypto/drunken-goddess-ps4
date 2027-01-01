#!/usr/bin/env python3
"""Agent-11 independent original-exe probe for the IsFamOverkill player gate.

Checks the original shipping executable (sha256 9c657b78...):
  * IsFamOverkill 0x144df26b0 reads player status [ [subsys+0xb0]+0x340 ]
    and compares byte [+0x120] against zero at 0x144df273c; non-zero (player
    busted) forces dl=1 and the predicate returns false.
  * CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill at 0x144ded350,
    branches on the bool (je 0x144ded3a1), and only on true calls
    GetExcessAlcohol 0x144daa4d0 and adds Rule[+0xf0] (default 5) * excess
    to levelMult * (player alcohol + fam alcohol).
  * The drink/bust update function 0x144da9b50 writes byte [+0x120] = 1 at
    0x144daa3a2 when [status+0x124] >= [status+0x12c] (cur >= max).

Writes derived evidence JSON and disassembly text only (no raw exe bytes).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064

IS_FAM_OVERKILL = 0x144DF26B0
GET_EXCESS_ALCOHOL = 0x144DAA4D0
CALC_VICTORY_COIN_REWARD = 0x144DED2B0
DRINK_BUST_UPDATE = 0x144DA9B50


class Image:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = [
            (
                s.VirtualAddress,
                s.Misc_VirtualSize,
                s.PointerToRawData,
                s.SizeOfRawData,
                s.Name.rstrip(b"\0").decode("ascii", "replace"),
            )
            for s in self.pe.sections
        ]

    def file_offset(self, va: int):
        rva = va - self.image_base
        for sva, svs, raw, rsz, name in self.sections:
            if sva <= rva < sva + max(svs, rsz):
                return raw + (rva - sva), name
        return None, None

    def code(self, va: int, size: int) -> bytes:
        off, _ = self.file_offset(va)
        if off is None:
            return b""
        return self.data[off : off + size]

    def disasm(self, va: int, size: int, stop_at_ret: bool = False):
        md = Cs(CS_ARCH_X86, CS_MODE_64)
        md.skipdata = True
        out = []
        for ins in md.disasm(self.code(va, size), va):
            out.append(ins)
            if stop_at_ret and ins.mnemonic == "ret":
                break
        return out


def call_target(ins):
    if ins.mnemonic != "call" or not ins.bytes or ins.bytes[0] != 0xE8:
        return None
    rel = struct.unpack("<i", ins.bytes[1:5])[0]
    return ins.address + 5 + rel


def ins_at(insns, va):
    for ins in insns:
        if ins.address == va:
            return ins
    return None


def has_bytes(image: Image, va: int, pattern_hex: str) -> bool:
    off, _ = image.file_offset(va)
    if off is None:
        return False
    pattern = bytes.fromhex(pattern_hex)
    return image.data[off : off + len(pattern)] == pattern


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--disasm-out", required=True)
    args = ap.parse_args()

    image = Image(Path(args.exe))
    sha = hashlib.sha256(image.data).hexdigest()
    checks = []

    def check(cid: str, ok: bool, detail: str):
        checks.append({"id": cid, "pass": bool(ok), "detail": detail})

    check(
        "exe.sha256_size",
        sha == EXPECTED_SHA256 and len(image.data) == EXPECTED_SIZE,
        f"sha256={sha} size={len(image.data)} expected={EXPECTED_SHA256}/{EXPECTED_SIZE}",
    )

    is_ins = image.disasm(IS_FAM_OVERKILL, 0x100, stop_at_ret=True)
    calc_ins = image.disasm(CALC_VICTORY_COIN_REWARD, 0x1C0)
    # Stop CalcVictoryCoinReward listing at its ret after 0x144ded3a9.
    calc_cut = []
    for ins in calc_ins:
        calc_cut.append(ins)
        if ins.address > 0x144DED3B0 and ins.mnemonic == "ret":
            break
    excess_ins = image.disasm(GET_EXCESS_ALCOHOL, 0x80, stop_at_ret=True)
    bust_ins = image.disasm(DRINK_BUST_UPDATE, 0x900)
    bust_window = [i for i in bust_ins if 0x144DAA370 <= i.address <= 0x144DAA3B0]

    # IsFamOverkill anchors.
    check(
        "isfam.player_status_byte_0x120_cmp_zero",
        has_bytes(image, 0x144DF273C, "80ba2001000000"),
        "0x144df273c: cmp byte ptr [rdx + 0x120], 0 (bytes 80ba2001000000)",
    )
    check(
        "isfam.player_status_pointer_chain",
        has_bytes(image, 0x144DF2724, "488b8fb0000000")
        and has_bytes(image, 0x144DF2730, "488b9140030000"),
        "0x144df2724 mov rcx,[rdi+0xb0] (player actor); 0x144df2730 mov rdx,[rcx+0x340] (player status)",
    )
    check(
        "isfam.player_status_nonnull_guard",
        has_bytes(image, 0x144DF2737, "4885d2") and has_bytes(image, 0x144DF273A, "740d"),
        "0x144df2737 test rdx,rdx; 0x144df273a je 0x144df2749 (null status -> dl=0)",
    )
    check(
        "isfam.nonzero_byte_forces_busted_flag",
        has_bytes(image, 0x144DF2743, "7404")
        and has_bytes(image, 0x144DF2745, "b201")
        and has_bytes(image, 0x144DF2749, "32d2"),
        "0x144df2743 je 0x144df2749; 0x144df2745 mov dl,1 (non-zero); 0x144df2749 xor dl,dl (zero)",
    )
    check(
        "isfam.final_predicate_rejects_busted",
        has_bytes(image, 0x144DF2763, "84d2")
        and has_bytes(image, 0x144DF2765, "7512")
        and has_bytes(image, 0x144DF2767, "b001")
        and has_bytes(image, 0x144DF277E, "32c0"),
        "0x144df2763 test dl,dl; 0x144df2765 jne false; 0x144df2767 mov al,1; 0x144df277e xor al,al",
    )
    excess_calls = [i for i in is_ins if call_target(i) == GET_EXCESS_ALCOHOL]
    check(
        "isfam.calls_get_excess_alcohol",
        len(excess_calls) == 1,
        f"call sites: {[hex(i.address) for i in excess_calls]} -> 0x{GET_EXCESS_ALCOHOL:x}",
    )
    check(
        "isfam.margin_rule_offset_default_10_min_1",
        has_bytes(image, 0x144DF2701, "488b87d0020000")
        and has_bytes(image, 0x144DF270D, "8b80ec000000")
        and has_bytes(image, 0x144DF271F, "b80a000000"),
        "0x144df2701 mov rax,[rdi+0x2d0] (rule); 0x144df270d mov eax,[rax+0xec] margin; 0x144df271f mov eax,0xa default",
    )

    # GetExcessAlcohol anchors: max(0, [+0x124] - [+0x12c]).
    check(
        "excess.uses_0x124_minus_0x12c",
        has_bytes(image, GET_EXCESS_ALCOHOL, "8b9124010000")
        and has_bytes(image, GET_EXCESS_ALCOHOL + 0x8, "2b912c010000")
        and has_bytes(image, GET_EXCESS_ALCOHOL + 0x10, "0f4fc2"),
        "0x144daa4d0 mov edx,[rcx+0x124]; 0x144daa4d8 sub edx,[rcx+0x12c]; 0x144daa4e0 cmovg eax,edx (max(0, cur-max))",
    )

    # CalcVictoryCoinReward anchors.
    calc_calls = [(i.address, call_target(i)) for i in calc_cut if call_target(i) is not None]
    overkill_call = [a for a, t in calc_calls if t == IS_FAM_OVERKILL]
    excess_call = [a for a, t in calc_calls if t == GET_EXCESS_ALCOHOL]
    check(
        "calc.calls_isfamoverkill_at_0x144ded350",
        overkill_call == [0x144DED350],
        f"call sites -> IsFamOverkill: {[hex(a) for a in overkill_call]}",
    )
    check(
        "calc.branches_on_overkill_bool",
        has_bytes(image, 0x144DED355, "84c0") and has_bytes(image, 0x144DED357, "7448"),
        "0x144ded355 test al,al; 0x144ded357 je 0x144ded3a1 (skip overkill bonus -> base only)",
    )
    check(
        "calc.bonus_branch_calls_excess_and_rule_f0_default_5",
        excess_call == [0x144DED367]
        and has_bytes(image, 0x144DED36C, "488b8bd0020000")
        and has_bytes(image, 0x144DED378, "8b89f0000000")
        and has_bytes(image, 0x144DED386, "b905000000")
        and has_bytes(image, 0x144DED393, "480fafc8")
        and has_bytes(image, 0x144DED397, "4803cd"),
        "0x144ded367 call GetExcessAlcohol; 0x144ded378 mov ecx,[rcx+0xf0]; 0x144ded386 mov ecx,5 default; 0x144ded393 imul rcx,rax; 0x144ded397 add rcx,rbp",
    )
    check(
        "calc.skip_path_uses_base_only",
        has_bytes(image, 0x144DED3A1, "0f57c0") and has_bytes(image, 0x144DED3A4, "f2480f2ac5"),
        "0x144ded3a1 xorps xmm0,xmm0; 0x144ded3a4 cvtsi2sd xmm0,rbp (base = levelMult * (player+fam alcohol))",
    )
    check(
        "calc.sums_player_and_fam_alcohol",
        has_bytes(image, 0x144DED343, "8d0437") and has_bytes(image, 0x144DED349, "480fafe9"),
        "0x144ded343 lea eax,[rdi+rsi] (alcohol sum); 0x144ded349 imul rbp,rcx (x level multiplier)",
    )

    # Drink/bust update writes status byte +0x120 = 1.
    check(
        "bust.guard_cur_ge_max_then_sets_byte_0x120",
        has_bytes(image, 0x144DAA389, "8b862c010000")
        and has_bytes(image, 0x144DAA38F, "398624010000")
        and has_bytes(image, 0x144DAA395, "0f8ccf000000")
        and has_bytes(image, 0x144DAA3A2, "c6862001000001"),
        "0x144daa389 mov eax,[rsi+0x12c] max; 0x144daa38f cmp [rsi+0x124],eax; 0x144daa395 jl skip; 0x144daa3a2 mov byte [rsi+0x120],1",
    )
    check(
        "bust.writer_inside_0x144da9b50",
        any(
            i.address == 0x144DAA3A2 and i.mnemonic == "mov"
            and "byte ptr [rsi + 0x120], 1" in i.op_str
            for i in bust_ins
        ),
        "disassembled 0x144da9b50 body contains 0x144daa3a2 mov byte ptr [rsi + 0x120], 1",
    )

    passed = sum(1 for c in checks if c["pass"])
    result = {
        "schema": "fix12a-agent11-original-exe-overkill-gate/1",
        "exe": {
            "path": str(image.path),
            "size": len(image.data),
            "sha256": sha,
            "image_base": hex(image.image_base),
        },
        "functions": {
            "IsFamOverkill": {
                "va": hex(IS_FAM_OVERKILL),
                "file_offset": hex(image.file_offset(IS_FAM_OVERKILL)[0]),
                "section": image.file_offset(IS_FAM_OVERKILL)[1],
                "instruction_count": len(is_ins),
            },
            "GetExcessAlcohol": {
                "va": hex(GET_EXCESS_ALCOHOL),
                "file_offset": hex(image.file_offset(GET_EXCESS_ALCOHOL)[0]),
                "instruction_count": len(excess_ins),
            },
            "CalcVictoryCoinReward": {
                "va": hex(CALC_VICTORY_COIN_REWARD),
                "file_offset": hex(image.file_offset(CALC_VICTORY_COIN_REWARD)[0]),
                "calls": [
                    {"at": hex(a), "target": hex(t)} for a, t in calc_calls
                ],
            },
            "DrinkBustUpdate": {
                "va": hex(DRINK_BUST_UPDATE),
                "status_write_at": "0x144daa3a2",
                "instruction_count": len(bust_ins),
            },
        },
        "checks": checks,
        "summary": {"passed": passed, "total": len(checks), "verdict": "PASS" if passed == len(checks) else "FAIL"},
    }
    json_path = Path(args.json_out)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    text_lines = []
    text_lines.append(f"exe={image.path} size={len(image.data)} sha256={sha}")
    for label, va, insns in (
        ("IsFamOverkill", IS_FAM_OVERKILL, is_ins),
        ("GetExcessAlcohol", GET_EXCESS_ALCOHOL, excess_ins),
        ("CalcVictoryCoinReward", CALC_VICTORY_COIN_REWARD, calc_cut),
        ("DrinkBustUpdate window 0x144daa370..0x144daa3b0", 0x144DAA370, bust_window),
    ):
        off, sec = image.file_offset(va)
        text_lines.append(f"\n== {label} VA=0x{va:x} file_off=0x{off:x} section={sec} ==")
        for ins in insns:
            target = call_target(ins)
            tgt = f" -> 0x{target:x}" if target is not None else ""
            text_lines.append(
                f"0x{ins.address:x}: {ins.bytes.hex():<24} {ins.mnemonic} {ins.op_str}{tgt}"
            )
    text_lines.append("\n== Checks ==")
    for c in checks:
        text_lines.append(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['id']}: {c['detail']}")
    text_lines.append(
        f"SUMMARY: {passed}/{len(checks)} passed -> {result['summary']['verdict']}"
    )
    Path(args.disasm_out).write_text("\n".join(text_lines) + "\n", encoding="utf-8")

    print(f"exe sha256={sha} size={len(image.data)}")
    print(f"checks={passed}/{len(checks)} verdict={result['summary']['verdict']}")
    print(f"wrote {json_path}")
    print(f"wrote {args.disasm_out}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
