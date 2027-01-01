#!/usr/bin/env python3
"""agent-58 independent verification of original-exe anchors for reopened fix03.

Reads the original shipping exe from C:\\dgps4-cache\\original (never committed),
verifies sha256, maps VAs to raw bytes through PE sections, disassembles the
cited instructions with Capstone and resolves the _finite import via the PE
import directory (pefile).  Writes only derived JSON evidence.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
PINNED_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def main():
    data = EXE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    pe = pefile.PE(data=data, fast_load=True)
    pe.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_BASERELOC"],
    ])
    image_base = pe.OPTIONAL_HEADER.ImageBase
    sections = []
    for s in pe.sections:
        sections.append({
            "name": s.Name.rstrip(b"\x00").decode("latin1"),
            "va": image_base + s.VirtualAddress,
            "vsize": s.Misc_VirtualSize,
            "rawptr": s.PointerToRawData,
            "rawsize": s.SizeOfRawData,
        })

    def va_to_off(va: int) -> int:
        rva = va - image_base
        for s in pe.sections:
            if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
                off = s.PointerToRawData + (rva - s.VirtualAddress)
                if off < len(data):
                    return off
        raise KeyError(hex(va))

    def raw(va: int, n: int) -> bytes:
        off = va_to_off(va)
        return data[off:off + n]

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    def disasm(va: int, n: int, max_insn: int = 8):
        code = raw(va, n)
        out = []
        for insn in md.disasm(code, va):
            out.append({
                "va": hex(insn.address),
                "bytes": insn.bytes.hex(),
                "mnemonic": insn.mnemonic,
                "op_str": insn.op_str,
            })
            if len(out) >= max_insn:
                break
        return out

    # Resolve IAT imports: address -> dll!name
    imports = {}
    for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        dll = entry.dll.decode("latin1")
        for imp in entry.imports:
            if imp.address is not None:
                name = imp.name.decode("latin1") if imp.name else f"ord_{imp.ordinal}"
                imports[imp.address] = {"dll": dll, "name": name}
    finite_iat = imports.get(0x1468F2910)

    # Resolve rip-relative call at 0x144e07f57 manually
    call_bytes = raw(0x144E07F57, 6)
    target = None
    if call_bytes[:2] == b"\xff\x15":
        disp = struct.unpack("<i", call_bytes[2:6])[0]
        target = 0x144E07F57 + 6 + disp

    result = {
        "exe_path": str(EXE),
        "sha256": sha,
        "sha256_matches_pin": sha == PINNED_SHA,
        "size": len(data),
        "image_base": hex(image_base),
        "pe_machine": hex(pe.FILE_HEADER.Machine),
        "finite_iat_entry": finite_iat,
        "anchors": {},
    }

    anchors = {
        "effective_total_xp_entry_0x144e07f00": {"va": 0x144E07F00, "n": 96, "max": 24},
        "finite_call_0x144e07f57": {"va": 0x144E07F57, "n": 40, "max": 10},
        "difficulty_prologue_0x144e07f17": {"va": 0x144E07F08, "n": 24, "max": 8},
        "apply_level_row_entry_0x144e05e50": {"va": 0x144E05E50, "n": 64, "max": 16},
        "add_battle_xp_entry_0x144e05570": {"va": 0x144E05570, "n": 64, "max": 16},
        "set_coin_wrapper_0x144e12810": {"va": 0x144E12810, "n": 16, "max": 5},
        "add_coin_helper_coin_zero_0x144e128c6": {"va": 0x144E128B8, "n": 32, "max": 10},
        "calc_drink_deck_bonus_special_0x144deceb6": {"va": 0x144DECEA8, "n": 32, "max": 10},
        "calc_level_for_xp_0x144e07fb0": {"va": 0x144E07FB0, "n": 32, "max": 8},
        "get_cumulative_xp_table_0x144e0a7b0": {"va": 0x144E0A7B0, "n": 32, "max": 8},
        "get_difficulty_preview_0x144e0abb0": {"va": 0x144E0ABB0, "n": 32, "max": 8},
        "get_difficulty_0x144e0aad0": {"va": 0x144E0AAD0, "n": 24, "max": 6},
    }
    for name, spec in anchors.items():
        result["anchors"][name] = disasm(spec["va"], spec["n"], spec["max"])

    result["finite_call"] = {
        "bytes": call_bytes.hex(),
        "rip_target_va": hex(target) if target else None,
        "iat_entry_at_target": finite_iat,
        "matches_iat_0x1468f2910": target == 0x1468F2910,
    }
    # fallback 1.0f constant referenced by je 0x144e07f69 (movss xmm6,[rip+disp])
    # decode from disassembly of 0x144e07f57 window
    window = result["anchors"]["finite_call_0x144e07f57"]
    fallback_const = None
    for ins in md.disasm(raw(0x144E07F57, 40), 0x144E07F57):
        if ins.address == 0x144E07F69:
            # usually movss xmm6, [rip+disp] (F3 0F 10 35 disp32) or movss xmm0
            if len(ins.bytes) == 8 and ins.bytes[:3] == b"\xf3\x0f\x10":
                disp = struct.unpack("<i", ins.bytes[4:8])[0]
                cva = ins.address + 8 + disp
                fallback_const = {
                    "va": hex(cva),
                    "bytes": raw(cva, 4).hex(),
                    "f32": struct.unpack("<f", raw(cva, 4))[0],
                }
    result["fallback_constant_1f"] = fallback_const
    result["coin_zero_imm_at_0x144e128c6"] = {
        "bytes": raw(0x144E128C6, 6).hex(),
        "disasm": disasm(0x144E128C6, 6, 1),
    }
    result["set_coin_wrapper_imm_at_0x144e12810"] = {
        "bytes": raw(0x144E12810, 7).hex(),
        "disasm": disasm(0x144E12810, 7, 2),
    }
    result["deck_special_cmp_at_0x144deceb6"] = {
        "bytes": raw(0x144DECEB6, 6).hex(),
        "disasm": disasm(0x144DECEB6, 6, 1),
    }
    out = Path(__file__).resolve().parent / "a58_exe_anchors.json"
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print("sha256", sha, "matches_pin", sha == PINNED_SHA, "size", len(data))
    print("image_base", hex(image_base))
    print("finite_call", result["finite_call"])
    print("fallback", fallback_const)
    print("coin_zero", result["coin_zero_imm_at_0x144e128c6"])
    print("set_coin", result["set_coin_wrapper_imm_at_0x144e12810"])
    print("deck_special", result["deck_special_cmp_at_0x144deceb6"])
    print("prologue 0x144e07f00 first 12:")
    for i in result["anchors"]["effective_total_xp_entry_0x144e07f00"][:12]:
        print(" ", i["va"], i["bytes"], i["mnemonic"], i["op_str"])


if __name__ == "__main__":
    main()
