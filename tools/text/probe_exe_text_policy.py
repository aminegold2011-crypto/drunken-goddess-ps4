#!/usr/bin/env python3
"""Reproduce the p55 exe text/localization policy evidence (disassembly-only).

Reads the original shipping exe and reports, for a fixed set of function ranges:

  * direct call instructions (``call rel32`` -> target VA)
  * RIP-relative ``lea`` string literals (ASCII C-string or UTF-16LE)

No original game binary is committed; the exe is read from the local cache.
Expected observations are asserted so the p55 ``locale_parity.json`` exe
evidence can be re-verified deterministically.

Usage:
    python tools/text/probe_exe_text_policy.py
    python tools/text/probe_exe_text_policy.py --exe <path> --json-out <path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_EXE = (
    "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064

FUNCTIONS = {
    "GetLocalizedText_thunk": (0x144D1FF30, 0x144D20020),
    "GetLocalizedText_impl": (0x144E92E00, 0x144E9309D),
    "fallback_helper": (0x144E92AF0, 0x144E92E00),
    "culture_getter": (0x144D04630, 0x144D04760),
    "GetLevelLabelText": (0x144E75120, 0x144E75292),
    "level_round_caller": (0x144E60F99, 0x144E61623),
    "GetDefaultCulture": (0x144DBDDB0, 0x144DBDF00),
    "GetCurrentLanguageIndex": (0x144DBDCD0, 0x144DBDDB0),
    "SetLanguageByIndex": (0x144DC1EF0, 0x144DC2200),
    "GetTextRevealIntervalSeconds": (0x144DB7E00, 0x144DB7F00),
}

# (function, call_insn_va, target_va)
EXPECTED_CALL_EDGES = [
    ("GetLocalizedText_thunk", 0x144D1FFA5, 0x144E92E00),
    ("GetLocalizedText_impl", 0x144E92F1A, 0x144D04630),
    ("GetLocalizedText_impl", 0x144E92F30, 0x1427DA5D0),
    ("GetLocalizedText_impl", 0x144E92FBB, 0x144E92AF0),
    ("GetLocalizedText_impl", 0x144E92FC5, 0x141205D30),
    ("GetLocalizedText_impl", 0x144E9305E, 0x1411FFE80),
    ("GetLevelLabelText", 0x144E7525A, 0x14115A600),
    ("level_round_caller", 0x144E61076, 0x14115A600),
    ("level_round_caller", 0x144E6122D, 0x14115A600),
    ("level_round_caller", 0x144E614C4, 0x14115A600),
    ("level_round_caller", 0x144E6159D, 0x14115A600),
    ("level_round_caller", 0x144E61138, 0x14115A730),
    ("level_round_caller", 0x144E61265, 0x14115A730),
    ("level_round_caller", 0x144E613D9, 0x14115A730),
    ("level_round_caller", 0x144E6123C, 0x144E75120),
]

# (function, lea_insn_va, string_va, expected_value)
EXPECTED_STRING_LEAS = [
    ("fallback_helper", 0x144E92B18, 0x1479407A0, "ja"),
    ("fallback_helper", 0x144E92B61, 0x1479407A4, "ja-JP"),
    ("fallback_helper", 0x144E92C05, 0x14694188C, "en"),
    ("fallback_helper", 0x144E92C45, 0x1479407AC, "en-US"),
    ("fallback_helper", 0x144E92CDD, 0x1479407B4, "zh"),
    ("fallback_helper", 0x144E92D1D, 0x1479407B8, "zh-CN"),
    ("culture_getter", 0x144D0464D, 0x1478E75C8, "BCS_LocalizedTextDataRow"),
    ("GetLevelLabelText", 0x144E7517C, 0x14793EC10, "SYS_DIALOGUE_99inHELL_TITLE"),
    ("GetLevelLabelText", 0x144E75190, 0x14793CB30, "DA_LocalizeTextData_UI"),
    ("GetLevelLabelText", 0x144E75201, 0x14793F510, "SYS_05BTN_TURN_000"),
    ("level_round_caller", 0x144E61049, 0x14793E5D0, "/{0}"),
    ("level_round_caller", 0x144E61107, 0x146A214E0, "{0}/{1}"),
    ("level_round_caller", 0x144E611DC, 0x14793CC08, "SYS_05BTN_TURN_010"),
    ("level_round_caller", 0x144E611EF, 0x14793CB30, "DA_LocalizeTextData_UI"),
    ("level_round_caller", 0x144E6137E, 0x14793E5E0, "SYS_05BTN_TURN_020"),
    ("GetDefaultCulture", 0x144DBDE0E, 0x14793ABE8, "epiclocale="),
]

# Expected distinct call targets per probed function (deduped, order ascending).
EXPECTED_CALL_TARGETS = {
    "GetLevelLabelText": [
        0x141151540, 0x14115A600, 0x1411E5AD0, 0x1411E6CA0, 0x1411F1E40,
        0x1411FDFF0, 0x141304720, 0x14304A500, 0x144DA8E20, 0x144E0C540,
    ],
    "fallback_helper": [0x14115EB50, 0x1411C4430, 0x1411FFE80, 0x1467D661F],
    "culture_getter": [0x1414CBE90, 0x1414EDE10, 0x1414EE0F0, 0x144CC25A0],
    "GetDefaultCulture": [
        0x141159940, 0x14115E910, 0x1411C4430, 0x1411FE200, 0x1412842C0,
        0x1412DCCD0, 0x144480680, 0x144DBEFB0, 0x144DBF460, 0x144DC0190,
    ],
}


def ascii_cstr(data: bytes, off: int, limit: int = 128) -> str | None:
    raw = data[off:off + limit]
    end = raw.find(b"\0")
    if end < 2:
        return None
    s = raw[:end]
    if not all(32 <= b < 127 for b in s):
        return None
    return s.decode("ascii")


def utf16le_str(data: bytes, off: int, limit: int = 256) -> str | None:
    raw = data[off:off + limit]
    chars: list[str] = []
    for i in range(0, len(raw) - 1, 2):
        code = raw[i] | (raw[i + 1] << 8)
        if code == 0:
            break
        if not (32 <= code < 0x7F or code in (0x0A, 0x09)):
            return None
        chars.append(chr(code))
    if len(chars) < 2:
        return None
    return "".join(chars)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE, help="path to shipping exe")
    ap.add_argument("--json-out", default=None, help="optional JSON output path")
    args = ap.parse_args(argv)

    import capstone
    import pefile

    exe_path = Path(args.exe)
    data = exe_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_SIZE or sha256 != EXPECTED_SHA256:
        print(
            f"EXE MISMATCH: size={len(data)} sha256={sha256}; "
            f"expected size={EXPECTED_SIZE} sha256={EXPECTED_SHA256}",
            file=sys.stderr,
        )
        return 2

    pe = pefile.PE(data=data, fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    sections = [
        (s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData)
        for s in pe.sections
    ]

    def raw_offset(va: int) -> int | None:
        rva = va - image_base
        for vr, vs, pr, rs in sections:
            if vr <= rva < vr + vs:
                return pr + (rva - vr)
        return None

    def read_va(va: int, size: int) -> bytes:
        off = raw_offset(va)
        if off is None:
            return b""
        return data[off:off + size]

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    observations: dict[str, dict] = {}
    call_edges: set[tuple[str, int, int]] = set()
    string_leas: set[tuple[str, int, int, str]] = set()

    for name, (start, end) in FUNCTIONS.items():
        code = read_va(start, end - start)
        if not code:
            print(f"cannot read {name} at {start:#x}", file=sys.stderr)
            return 2
        calls = []
        strings = []
        for ins in md.disasm(code, start):
            if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
                target = ins.operands[0].imm
                calls.append({"at": f"0x{ins.address:x}", "target": f"0x{target:x}"})
                call_edges.add((name, ins.address, target))
            elif ins.mnemonic == "lea" and ins.operands and ins.operands[1].type == capstone.x86.X86_OP_MEM:
                mem = ins.operands[1].mem
                if mem.base == capstone.x86.X86_REG_RIP:
                    str_va = ins.address + ins.size + mem.disp
                    off = raw_offset(str_va)
                    if off is None:
                        continue
                    cval = ascii_cstr(data, off)
                    if cval is not None:
                        enc = "ascii"
                        val = cval
                    else:
                        wval = utf16le_str(data, off)
                        if wval is None:
                            continue
                        enc = "utf-16le"
                        val = wval
                    strings.append({
                        "insn_va": f"0x{ins.address:x}",
                        "string_va": f"0x{str_va:x}",
                        "encoding": enc,
                        "value": val,
                    })
                    string_leas.add((name, ins.address, str_va, val))
        observations[name] = {
            "start": f"0x{start:x}",
            "end_before": f"0x{end:x}",
            "insn_count": sum(1 for _ in md.disasm(code, start)),
            "call_count": len(calls),
            "calls": calls,
            "string_literals": strings,
        }

    checks: dict[str, bool] = {}
    for func, at, target in EXPECTED_CALL_EDGES:
        checks[f"call {func} {at:#x}->{target:#x}"] = (func, at, target) in call_edges
    for func, at, sva, val in EXPECTED_STRING_LEAS:
        checks[f"str {func} {at:#x}->{sva:#x} {val!r}"] = (func, at, sva, val) in string_leas
    for func, targets in EXPECTED_CALL_TARGETS.items():
        observed = sorted({t for f, _, t in call_edges if f == func})
        checks[f"targets {func}"] = observed == sorted(targets)
        observations[func]["distinct_call_targets"] = [f"0x{t:x}" for t in observed]

    ok = all(checks.values())
    result = {
        "schema": "dg.localization.exe_text_policy_probe/1",
        "task": "p55",
        "exe": {"path": str(exe_path), "size": len(data), "sha256": sha256, "image_base": f"0x{image_base:x}"},
        "method": "Capstone x86-64 disassembly of fixed VA ranges; call rel32 and RIP-relative lea literals.",
        "functions": observations,
        "checks": checks,
        "failed_checks": [k for k, v in checks.items() if not v],
        "all_checks_passed": ok,
        "checks_total": len(checks),
    }
    out = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(out, encoding="utf-8", newline="\n")
    print(out, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
