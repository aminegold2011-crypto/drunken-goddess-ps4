#!/usr/bin/env python3
"""Verify p45 save/settings code anchors directly in the original shipping exe.

Reads the original Windows UE 5.8 shipping executable (never committed) with
``pefile`` and disassembles the anchored code with ``capstone`` to confirm the
exact instructions/pointers reported by the p45 owner and helper-34:

  * GVAS magic immediate 0x53415647 ('GVAS') and FileVersion >= 3 check in the
    UGameUserSettings GVAS reader (0x142890283 / 0x1428902f1)
  * UGameUserSettings::LoadSettings Version == 5 gate (0x142895750, cmp at
    0x142895841 with jne to 0x142895a44)
  * UGameUserSettings and BCS_GameUserSettings vtables (slots +0x2d8, +0x2e0,
    +0x2e8, +0x318), including the BCS SaveSettings override (0x144d19b70) that
    tail-calls the base SaveSettings (0x14289afd0)
  * save-root path builders 0x1461b1090 / 0x1461b0cf0 and their rip-relative
    references to LOCALAPPDATA/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/
    DrunkenGoddessReflux and ``%s.sav``/``*.sav``
  * required UTF-16LE/ASCII metadata strings (GameUserSettings, .ini,
    UINavigation, ...)

Usage:
  python tools/rev/p45_agent12_anchor_probe.py \
      [--exe PATH] [--out analysis/rev/p45_agent12_anchors.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import struct
import sys

import capstone
import pefile

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# Anchors from p45 owner (agent-54) and helper-34 notes.
FUNCTIONS = {
    "ugus_validate_settings_vfunc_base_2d8": 0x1428A1F90,
    "ugus_load_settings_vfunc_base_2e0": 0x142890AE0,
    "ugus_save_settings_vfunc_base_2e8": 0x14289AFD0,
    "ugus_set_to_defaults_vfunc_base_318": 0x14289C640,
    "bcs_game_user_settings_vfunc_2d8": 0x144DB8E50,
    "bcs_game_user_settings_save_settings_vfunc_2e8": 0x144D19B70,
    "bcs_get_save_dir_func_0x1461b1090": 0x1461B1090,
    "bcs_enumerate_saves_func_0x1461b0cf0": 0x1461B0CF0,
}

VTABLE_SLOTS = {
    "ugus_base": {
        "expected_base": 0x146F10D60,
        "slots": {
            0x2D8: 0x1428A1F90,  # ValidateSettings (owner; helper-34 earlier called it SaveSettings)
            0x2E0: 0x142890AE0,  # LoadSettings
            0x2E8: 0x14289AFD0,  # SaveSettings
            0x318: 0x14289C640,  # SetToDefaults
        },
    },
    "bcs_game_user_settings": {
        "expected_base": 0x147906290,
        "slots": {
            0x2D8: 0x144DB8E50,  # BCS override
            0x2E0: 0x142890AE0,  # inherited LoadSettings
            0x2E8: 0x144D19B70,  # BCS override
            0x318: 0x14289C640,  # inherited SetToDefaults
        },
    },
}

REQUIRED_STRINGS = [
    "LOCALAPPDATA",
    "LocalLow",
    "AllianceArts",
    "PUKEY_GODDESS_SHOT_TRICK",
    "DrunkenGoddessReflux",
    "GameUserSettings",
    ".ini",
    "UINavigation",
]

# RIP-relative string refs that identify the save-root path builders.
EXPECTED_PATH_REFS = {
    0x1461B1090: {
        "LOCALAPPDATA": 0x1474C7A78,
        "DrunkenGoddessReflux": 0x147E4D1E0,
        "LocalLow": 0x1474C7AD0,
        "AllianceArts": 0x14793B368,
        "PUKEY_GODDESS_SHOT_TRICK": 0x147936A30,
        "%s.sav": 0x147E4D210,
    },
    0x1461B0CF0: {
        "LocalLow": 0x1474C7AD0,
        "AllianceArts": 0x14793B368,
        "*.sav": 0x14705FAD0,
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ExeImage:
    def __init__(self, path: pathlib.Path):
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = sha256_bytes(self.data)
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.image_size = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append(
                {
                    "name": name,
                    "va": self.image_base + s.VirtualAddress,
                    "rva": s.VirtualAddress,
                    "virtual_size": s.Misc_VirtualSize,
                    "raw_size": s.SizeOfRawData,
                    "raw_ptr": s.PointerToRawData,
                }
            )

    def rva_to_off(self, rva: int) -> int | None:
        for s in self.pe.sections:
            vsz = max(s.Misc_VirtualSize, s.SizeOfRawData)
            if s.VirtualAddress <= rva < s.VirtualAddress + vsz:
                delta = rva - s.VirtualAddress
                if delta >= s.SizeOfRawData:
                    return None
                return s.PointerToRawData + delta
        return None

    def off_to_rva(self, off: int) -> int | None:
        for s in self.pe.sections:
            start = s.PointerToRawData
            if start <= off < start + s.SizeOfRawData:
                return s.VirtualAddress + (off - start)
        return None

    def read_va(self, va: int, size: int) -> bytes | None:
        off = self.rva_to_off(va - self.image_base)
        if off is None:
            return None
        return self.data[off:off + size]

    def u64(self, va: int) -> int | None:
        blob = self.read_va(va, 8)
        if blob is None or len(blob) < 8:
            return None
        return struct.unpack("<Q", blob)[0]

    def section_for_va(self, va: int) -> str | None:
        rva = va - self.image_base
        for s in self.sections:
            if s["rva"] <= rva < s["rva"] + max(s["virtual_size"], s["raw_size"]):
                return s["name"]
        return None


def make_disassembler() -> capstone.Cs:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    return md


def disassemble_function(img: ExeImage, md: capstone.Cs, va: int, max_bytes: int = 0x900):
    blob = img.read_va(va, max_bytes)
    if blob is None:
        return []
    insns = []
    for ins in md.disasm(blob, va):
        insns.append(ins)
        if ins.mnemonic == "ret":
            break
    return insns


def insn_record(ins: capstone.Cs) -> dict:
    return {
        "addr": hex(ins.address),
        "bytes": ins.bytes.hex(),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def decode_text_at(img: ExeImage, va: int, max_bytes: int = 96) -> str | None:
    blob = img.read_va(va, max_bytes)
    if not blob:
        return None
    if len(blob) >= 2 and blob[1:2] == b"\x00" and blob[0] != 0:
        raw = blob[: len(blob) // 2 * 2]
        text = raw.decode("utf-16le", errors="replace").split("\x00")[0]
    else:
        text = blob.split(b"\x00")[0].decode("ascii", errors="replace")
    return text[:64]


def find_aligned_qword_hits(img: ExeImage, value: int) -> list[int]:
    needle = struct.pack("<Q", value)
    hits = []
    pos = 0
    while True:
        i = img.data.find(needle, pos)
        if i < 0:
            break
        pos = i + 1
        if i % 8 != 0:
            continue
        rva = img.off_to_rva(i)
        if rva is None:
            continue
        hits.append(img.image_base + rva)
    return hits


def rip_refs(img: ExeImage, md: capstone.Cs, insns: list) -> list[dict]:
    refs = []
    for ins in insns:
        if ins.mnemonic != "lea" or "rip" not in ins.op_str:
            continue
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                target = ins.address + ins.size + op.mem.disp
                refs.append(
                    {
                        "insn_addr": hex(ins.address),
                        "target": hex(target),
                        "target_text": decode_text_at(img, target),
                    }
                )
    return refs


def verify_code_anchors(img: ExeImage, md: capstone.Cs) -> dict:
    checks: list[dict] = []

    # 1. GVAS magic compare
    magic_insns = list(md.disasm(img.read_va(0x142890283, 32) or b"", 0x142890283))
    ok = (
        bool(magic_insns)
        and magic_insns[0].mnemonic == "cmp"
        and magic_insns[0].op_str == "dword ptr [rsp + 0x50], 0x53415647"
        and len(magic_insns) > 1
        and magic_insns[1].mnemonic == "je"
    )
    literal = struct.pack("<I", 0x53415647)
    checks.append(
        {
            "id": "gvas_magic_cmp",
            "va": "0x142890283",
            "expected": "cmp dword ptr [rsp + 0x50], 0x53415647 ; je ...",
            "matched": ok,
            "immediate_ascii": literal.decode("ascii", errors="replace"),
            "instructions": [insn_record(i) for i in magic_insns[:3]],
        }
    )

    # 2. GVAS FileVersion compare (>= 3)
    fv_insns = list(md.disasm(img.read_va(0x1428902F1, 32) or b"", 0x1428902F1))
    ok = (
        bool(fv_insns)
        and fv_insns[0].mnemonic == "cmp"
        and fv_insns[0].op_str == "dword ptr [rsp + 0x54], 3"
        and len(fv_insns) > 1
        and fv_insns[1].mnemonic == "jl"
    )
    checks.append(
        {
            "id": "gvas_file_version_cmp",
            "va": "0x1428902f1",
            "expected": "cmp dword ptr [rsp + 0x54], 3 ; jl ...",
            "matched": ok,
            "instructions": [insn_record(i) for i in fv_insns[:3]],
        }
    )

    # 3. LoadSettings Version==5 gate inside 0x142895750
    gate_start = 0x142895750
    gate_insns = disassemble_function(img, md, gate_start, 0x600)
    cmp_idx = next(
        (
            n
            for n, ins in enumerate(gate_insns)
            if ins.mnemonic == "cmp" and ins.op_str == "dword ptr [rsp + 0x54], 5"
        ),
        None,
    )
    gate_ok = False
    cmp_rec = None
    branch_rec = None
    branch_target = None
    if cmp_idx is not None:
        cmp_rec = insn_record(gate_insns[cmp_idx])
        if cmp_idx + 1 < len(gate_insns):
            nxt = gate_insns[cmp_idx + 1]
            branch_rec = insn_record(nxt)
            if nxt.mnemonic == "jne" and nxt.op_str.startswith("0x"):
                branch_target = int(nxt.op_str, 16)
                gate_ok = True
    checks.append(
        {
            "id": "load_settings_version_gate_5",
            "function_va": hex(gate_start),
            "function_prologue": [insn_record(i) for i in gate_insns[:4]],
            "cmp": cmp_rec,
            "branch": branch_rec,
            "branch_target": hex(branch_target) if branch_target else None,
            "branch_target_instructions": [
                insn_record(i) for i in gate_insns if branch_target and branch_target <= i.address < branch_target + 0x18
            ][:4],
            "matched": gate_ok,
            "function_insn_count": len(gate_insns),
            "function_end_va": hex(gate_insns[-1].address) if gate_insns else None,
        }
    )

    return {"checks": checks, "all_matched": all(c["matched"] for c in checks)}


def verify_vtables_and_functions(img: ExeImage, md: capstone.Cs) -> dict:
    func_records = {}
    for name, va in FUNCTIONS.items():
        insns = disassemble_function(img, md, va, 0x900)
        func_records[name] = {
            "va": hex(va),
            "section": img.section_for_va(va),
            "insn_count_until_ret": len(insns),
            "prologue": [insn_record(i) for i in insns[:6]],
            "end_va": hex(insns[-1].address) if insns else None,
        }

    # Verify BCS SaveSettings override calls base SaveSettings early.
    bcs_save_insns = disassemble_function(img, md, 0x144D19B70, 0x80)
    call_records = [
        insn_record(i) for i in bcs_save_insns if i.mnemonic == "call" and i.op_str == "0x14289afd0"
    ]
    tail_records = [insn_record(i) for i in bcs_save_insns if i.mnemonic == "jmp"]
    func_records["bcs_game_user_settings_save_settings_vfunc_2e8"]["calls_base_save_settings"] = call_records
    func_records["bcs_game_user_settings_save_settings_vfunc_2e8"]["tail_jumps"] = tail_records

    vtables = {}
    for vname, spec in VTABLE_SLOTS.items():
        base = spec["expected_base"]
        slots = {}
        all_ok = True
        for off, expected in spec["slots"].items():
            actual = img.u64(base + off)
            slot_addr = base + off
            hits = find_aligned_qword_hits(img, expected)
            # Inherited slots legitimately appear in both the base and BCS
            # vtables; require the expected slot address among the hits.
            ok = actual == expected and slot_addr in hits
            all_ok = all_ok and ok
            slots[f"+{off:#x}"] = {
                "slot_va": hex(slot_addr),
                "expected": hex(expected),
                "actual": hex(actual) if actual is not None else None,
                "matched": ok,
                "qword_occurrences": [hex(h) for h in hits],
                "target_prologue": [
                    insn_record(i)
                    for i in list(md.disasm(img.read_va(expected, 24) or b"", expected))[:3]
                ],
            }
        vtables[vname] = {
            "base_va": hex(base),
            "section": img.section_for_va(base),
            "slots": slots,
            "all_matched": all_ok,
        }

    return {
        "functions": func_records,
        "vtables": vtables,
        "bcs_override_calls_base_save": bool(call_records),
        "all_matched": all(v["all_matched"] for v in vtables.values()) and bool(call_records),
    }


def verify_strings(img: ExeImage) -> dict:
    data = img.data
    results = {}
    all_ok = True
    for text in REQUIRED_STRINGS:
        entry = {"ascii_count": 0, "utf16_count": 0, "ascii_vas": [], "utf16_vas": []}
        for kind, needle in (("ascii", text.encode("ascii")), ("utf16", text.encode("utf-16le"))):
            pos = 0
            count = 0
            vas = []
            while True:
                idx = data.find(needle, pos)
                if idx < 0:
                    break
                pos = idx + 1
                count += 1
                rva = img.off_to_rva(idx)
                if rva is not None and len(vas) < 12:
                    vas.append(hex(img.image_base + rva))
            entry[f"{kind}_count"] = count
            entry[f"{kind}_vas"] = vas
        entry["present"] = entry["ascii_count"] > 0 or entry["utf16_count"] > 0
        all_ok = all_ok and entry["present"]
        results[text] = entry
    return {"strings": results, "all_present": all_ok}


def verify_path_refs(img: ExeImage, md: capstone.Cs) -> dict:
    results = {}
    all_ok = True
    for fn_va, expected in EXPECTED_PATH_REFS.items():
        insns = disassemble_function(img, md, fn_va, 0x900)
        refs = rip_refs(img, md, insns)
        by_target = {}
        for r in refs:
            by_target.setdefault(int(r["target"], 16), []).append(r)
        matches = {}
        for label, target in expected.items():
            found = by_target.get(target, [])
            ok = bool(found)
            all_ok = all_ok and ok
            matches[label] = {
                "expected_target": hex(target),
                "found": ok,
                "insn_addrs": [f["insn_addr"] for f in found],
                "text_at_target": decode_text_at(img, target),
            }
        results[hex(fn_va)] = {
            "matches": matches,
            "all_refs": refs,
            "all_matched": all(m["found"] for m in matches.values()),
        }
    return {"path_functions": results, "all_matched": all_ok}


def main(argv: list[str] | None = None) -> int:
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(repo_root / "analysis" / "rev" / "p45_agent12_anchors.json"))
    args = ap.parse_args(argv)

    exe_path = pathlib.Path(args.exe)
    if not exe_path.is_file():
        raise SystemExit(f"exe not found: {exe_path}")
    img = ExeImage(exe_path)
    md = make_disassembler()

    code = verify_code_anchors(img, md)
    vt = verify_vtables_and_functions(img, md)
    strings = verify_strings(img)
    paths = verify_path_refs(img, md)
    all_ok = code["all_matched"] and vt["all_matched"] and strings["all_present"] and paths["all_matched"]

    report = {
        "task": "p45",
        "agent": 12,
        "kind": "original_exe_code_anchor_verification",
        "exe_name": exe_path.name,
        "exe_bytes": len(img.data),
        "exe_sha256": img.sha256,
        "pe": {
            "image_base": hex(img.image_base),
            "image_size": hex(img.image_size),
            "section_count": len(img.sections),
            "sections": [
                {k: (hex(v) if isinstance(v, int) and k in ("va", "rva") else v) for k, v in s.items()}
                for s in img.sections
            ],
        },
        "code_anchors": code,
        "vtables_and_functions": vt,
        "strings": strings,
        "save_path_rip_refs": paths,
        "all_anchors_verified": all_ok,
    }
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"exe {exe_path.name} {len(img.data)} bytes sha256={img.sha256}")
    print(f"code anchors: {code['all_matched']}")
    print(f"vtables/functions: {vt['all_matched']}")
    print(f"strings: {strings['all_present']}")
    print(f"path refs: {paths['all_matched']}")
    print(f"ALL VERIFIED: {all_ok}")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
