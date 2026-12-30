#!/usr/bin/env python3
"""Native-exe probe for p16 agent-45: MakeSignedNumberText grouping (U18).

Resolves blocker B_SIGNED_ASNUMBER from the original shipping executable by
tracing and emulating the exact call chain behind MakeSignedNumberText:

  MakeSignedNumberText 0x144e57270
    rdx = abs((int64)(int32)value)                    (movsxd/neg/cmovns)
    rcx = out FText*, r8d = Options = nullptr          (xor r8d, r8d)
    TargetCulture = empty FCulturePtr (16 zero bytes on stack)
    call FText::AsNumber 0x1411f23c0
      -> default culture from FInternationalization 0x1411fe200
      -> culture formatter vtable+0x80 via 0x1411c7400
      -> Options == nullptr: copy 24 bytes from formatter+0x8c
         (FNumberFormattingOptions::Default installed by formatter ctor
          0x1411b7960 -> 0x1411e52f0: UseGrouping=1, MinIntegralDigits=1,
          MaxIntegralDigits=324, MinFractionalDigits=0, MaxFractionalDigits=3)
      -> call number formatter 0x1411cc9f0 with abs64
         -> call digit builder 0x1411ccb50 with grouping flag from options[1]
            and formatter group separator +0x70, primary +0x74, secondary
            +0x75, min-grouping +0x76; builder inserts the separator every
            primary/secondary digits and reverses the temp buffer to MSB-first
    -> FText::Format("{0}{1}{2}", sign, prefix, digits)

For the default en/invariant culture the culture formatter fallback separator
is ',' (0x2c at 0x1411c14ad; group size 3), so |N| >= 1000 is grouped:
"+1234" -> "+1,234", INT_MIN -> "-2,147,483,648",
"+ 2147483647" -> "+ 2,147,483,647".

Static checks are pure stdlib (PE parser + byte anchors/call targets).
--emulate executes the real bodies of 0x1411e52f0, 0x1411b7960 and
0x1411ccb50 with Unicorn to read back the formatted UTF-16 output.

Usage:
  python tools/rev/p16_agent45_signed_number_exe_probe.py [--exe PATH]
      [--emulate] [--require-unicorn] [--json PATH]

Exit codes: 0 pass; 1 check failure; 2 exe missing/identity/parse error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SIZE = 151393064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000

FINGERPRINTS: Dict[str, Tuple[int, str]] = {
    "MakeSignedNumberText": (0x144E57270, "48895c240848896c2410565741564881"),
    "FText_AsNumber": (0x1411F23C0, "48895c241048896c2418488974242057"),
    "NumberFormatterCtor": (0x1411B7960, "40534883ec2033c0c641760148890148"),
    "OptionsDefault": (0x1411E52F0, "33c066c7010001894104488bc1c64102"),
    "CultureFormatterInit": (0x1411C10F0, "48895c241048896c2420565741544156"),
    "NumberFormatter": (0x1411CC9F0, "48895c24085556574154415541564157"),
    "NumberBuilder": (0x1411CCB50, "48895c240848896c2410488974242057"),
}

BYTE_ANCHORS: List[Tuple[str, int, str]] = [
    # MakeSignedNumberText 0x144e57270
    ("MakeSigned.movsxd_value", 0x144E57285, "4863ea"),
    ("MakeSigned.neg_rdx", 0x144E5729F, "48f7da"),
    ("MakeSigned.test_ebp", 0x144E572A2, "85ed"),
    ("MakeSigned.zero_culture_ptr", 0x144E572A4, "f30f7f442430"),
    ("MakeSigned.cmovns_abs", 0x144E572AA, "480f49d5"),
    ("MakeSigned.zero_options_r8", 0x144E572AE, "4533c0"),
    ("MakeSigned.call_asnumber", 0x144E572B1, "e80ab139fc"),
    ("MakeSigned.cmovne_prefix", 0x144E572CE, "480f45d0"),
    ("MakeSigned.cmovs_sign", 0x144E572EF, "480f48d0"),
    ("MakeSigned.call_format", 0x144E57330, "e8db7344fc"),
    # FText::AsNumber 0x1411f23c0
    ("AsNumber.call_i18n", 0x1411F23F2, "e809be0000"),
    ("AsNumber.call_culture_formatter", 0x1411F2418, "e8e34ffdff"),
    ("AsNumber.lea_default_options", 0x1411F2425, "488d908c000000"),
    ("AsNumber.movups_options", 0x1411F2440, "0f1002"),
    ("AsNumber.movsd_options", 0x1411F244B, "f20f104a10"),
    ("AsNumber.shr_sign", 0x1411F2453, "48c1e93f"),
    ("AsNumber.neg_rdx", 0x1411F245A, "48f7da"),
    ("AsNumber.cmove_abs", 0x1411F246A, "490f44d6"),
    ("AsNumber.call_number_builder", 0x1411F246E, "e87da5fdff"),
    # formatter ctor 0x1411b7960
    ("FormatterCtor.init_min_grouping_byte", 0x1411B7968, "c6417601"),
    ("FormatterCtor.add_rcx_0x8c", 0x1411B79AD, "4881c18c000000"),
    ("FormatterCtor.call_options_default", 0x1411B79B4, "e837d90200"),
    # FNumberFormattingOptions::Default 0x1411e52f0
    ("OptionsDefault.word_flags", 0x1411E52F2, "66c7010001"),
    ("OptionsDefault.byte_rounding", 0x1411E52FD, "c6410200"),
    ("OptionsDefault.min_integral", 0x1411E5301, "c7410801000000"),
    ("OptionsDefault.max_integral", 0x1411E5308, "48c7410c44010000"),
    ("OptionsDefault.max_fractional", 0x1411E5310, "c7411403000000"),
    # culture number-formatter init 0x1411c10f0
    ("CultureInit.call_formatter_ctor", 0x1411C1121, "e83a68ffff"),
    ("CultureInit.store_use_grouping", 0x1411C1136, "88838d000000"),
    ("CultureInit.fallback_group_sep", 0x1411C14AD, "41bc2c000000"),
    ("CultureInit.store_group_sep", 0x1411C14E3, "66894370"),
    ("CultureInit.fallback_decimal_sep", 0x1411C150F, "41be2e000000"),
    ("CultureInit.store_decimal_sep", 0x1411C1548, "66894372"),
    ("CultureInit.store_primary_group", 0x1411C1554, "884374"),
    ("CultureInit.store_secondary_group", 0x1411C1571, "884375"),
    ("CultureInit.store_min_grouping", 0x1411C1581, "40886b76"),
    ("CultureInit.es_override_seps", 0x1411C1A4A, "c74370a0002c00"),
    ("CultureInit.es_override_min_grouping", 0x1411C1A65, "c6437602"),
    # number formatter 0x1411cc9f0
    ("NumberFormatter.read_group_sep", 0x1411CCA46, "450fb74870"),
    ("NumberFormatter.read_primary_group", 0x1411CCA4F, "450fb64074"),
    ("NumberFormatter.test_use_grouping", 0x1411CCA5C, "45386e01"),
    ("NumberFormatter.read_secondary_group", 0x1411CCA9C, "440fb64b75"),
    ("NumberFormatter.call_builder", 0x1411CCAA6, "e8a5000000"),
    # digit builder 0x1411ccb50
    ("Builder.load_secondary", 0x1411CCB94, "410fb6f1"),
    ("Builder.load_grouping", 0x1411CCBA0, "440fb6da"),
    ("Builder.load_primary", 0x1411CCBA4, "450fb6e0"),
    ("Builder.jne_skip_sep", 0x1411CCBEA, "750d"),
    ("Builder.inc_sep_len", 0x1411CCBEC, "ffc3"),
    ("Builder.write_sep", 0x1411CCBEE, "668929"),
    ("Builder.reset_secondary_count", 0x1411CCBF5, "448d4eff"),
    ("Builder.write_digit", 0x1411CCC19, "668901"),
    ("Builder.reverse_read", 0x1411CCCE0, "0fb702"),
    ("Builder.reverse_write", 0x1411CCCE7, "664189044e"),
    ("Builder.null_terminate", 0x1411CCCF4, "6647892c31"),
]

LITERALS: Dict[str, Tuple[int, str, int]] = {
    # name: (va, expected text, byte length incl. NUL terminator)
    "format_{0}{1}{2}": (0x147120488, "{0}{1}{2}", 20),
    "plus": (0x1469372B8, "+", 4),
    "minus": (0x1469372B0, "-", 4),
    "space": (0x146925788, " ", 4),
    "empty": (0x146922A20, "", 2),
}

CALL_TARGETS: List[Tuple[str, int, int]] = [
    ("MakeSignedNumberText->FText::AsNumber", 0x144E572B1, 0x1411F23C0),
    ("FText::AsNumber->i18n_singleton", 0x1411F23F2, 0x1411FE200),
    ("FText::AsNumber->culture_formatter", 0x1411F2418, 0x1411C7400),
    ("FText::AsNumber->number_formatter", 0x1411F246E, 0x1411CC9F0),
    ("FormatterCtor->OptionsDefault", 0x1411B79B4, 0x1411E52F0),
    ("CultureInit->FormatterCtor", 0x1411C1121, 0x1411B7960),
    ("NumberFormatter->NumberBuilder", 0x1411CCAA6, 0x1411CCB50),
]

BUILDER_SCENARIOS: List[Tuple[int, int, int, int, int, int, str]] = [
    # value, grouping, primary, secondary, min_grouping, sep, expected
    (0, 1, 3, 3, 1, 0x2C, "0"),
    (1, 1, 3, 3, 1, 0x2C, "1"),
    (28, 1, 3, 3, 1, 0x2C, "28"),
    (999, 1, 3, 3, 1, 0x2C, "999"),
    (1000, 1, 3, 3, 1, 0x2C, "1,000"),
    (1234, 1, 3, 3, 1, 0x2C, "1,234"),
    (9999, 1, 3, 3, 1, 0x2C, "9,999"),
    (10000, 1, 3, 3, 1, 0x2C, "10,000"),
    (1234567, 1, 3, 3, 1, 0x2C, "1,234,567"),
    (2147483647, 1, 3, 3, 1, 0x2C, "2,147,483,647"),
    (2147483648, 1, 3, 3, 1, 0x2C, "2,147,483,648"),
    (9223372036854775807, 1, 3, 3, 1, 0x2C,
     "9,223,372,036,854,775,807"),
    # Negative control: UseGrouping=0 must emit ungrouped digits.
    (1234, 0, 3, 3, 1, 0x2C, "1234"),
]


class PEImage:
    def __init__(self, data: bytes) -> None:
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file (missing PE signature)")
        machine = struct.unpack_from("<H", data, pe + 4)[0]
        if machine != 0x8664:
            raise ValueError(f"unexpected machine 0x{machine:x}")
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("expected PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.sections: List[Dict[str, Any]] = []
        sec_off = opt + opt_size
        for i in range(nsec):
            off = sec_off + i * 40
            name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "va": va,
                "raw_size": raw_size, "raw_ptr": raw_ptr,
            })

    def va_to_offset(self, va: int, size: int = 1) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise ValueError(f"VA 0x{va:x} below image base")
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= rva < sec["va"] + span:
                delta = rva - sec["va"]
                if delta + size > sec["raw_size"]:
                    raise ValueError(f"VA 0x{va:x} (+{size}) not backed by raw data")
                return sec["raw_ptr"] + delta
        raise ValueError(f"VA 0x{va:x} not in a section")

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va, size)
        return self.data[off:off + size]

    def read_cstr_utf16(self, va: int, max_chars: int = 256) -> str:
        off = self.va_to_offset(va, 2)
        out = bytearray()
        for _ in range(max_chars):
            pair = self.data[off:off + 2]
            if pair == b"\0\0" or len(pair) < 2:
                break
            out += pair
            off += 2
        return out.decode("utf-16le")


def call_target(pe: PEImage, call_va: int) -> int:
    raw = pe.read_va(call_va, 5)
    if raw[0] != 0xE8:
        raise ValueError(f"0x{call_va:x} is not a rel32 call (0x{raw[0]:02x})")
    rel = struct.unpack_from("<i", raw, 1)[0]
    return call_va + 5 + rel


def static_checks(pe: PEImage, report: Dict[str, Any]) -> List[str]:
    errs: List[str] = []
    fp_ok = 0
    fp_details: Dict[str, Any] = {}
    for name, (va, expected_hex) in FINGERPRINTS.items():
        actual = pe.read_va(va, len(expected_hex) // 2).hex()
        ok = actual == expected_hex
        fp_details[name] = {"va": f"0x{va:X}", "ok": ok, "bytes": actual}
        if ok:
            fp_ok += 1
        else:
            errs.append(f"fingerprint {name}@0x{va:x}: got {actual} expected {expected_hex}")
    report["fingerprints"] = {"ok": fp_ok, "total": len(FINGERPRINTS), "details": fp_details}

    anchor_ok = 0
    anchor_bad: List[str] = []
    for name, va, expected_hex in BYTE_ANCHORS:
        try:
            actual = pe.read_va(va, len(expected_hex) // 2).hex()
        except Exception as exc:  # noqa: BLE001
            anchor_bad.append(f"{name}@0x{va:x}: {exc}")
            continue
        if actual == expected_hex:
            anchor_ok += 1
        else:
            anchor_bad.append(f"{name}@0x{va:x}: got {actual} expected {expected_hex}")
    errs.extend(f"byte anchor {b}" for b in anchor_bad)
    report["byte_anchors"] = {
        "ok": anchor_ok, "total": len(BYTE_ANCHORS), "failures": anchor_bad,
    }

    lit_details: Dict[str, Any] = {}
    lit_ok = 0
    for name, (va, expected, nbytes) in LITERALS.items():
        raw = pe.read_va(va, nbytes)
        text = raw[:-2].decode("utf-16le", errors="replace")
        ok = text == expected and raw[-2:] == b"\0\0"
        lit_details[name] = {
            "va": f"0x{va:X}", "text": text, "bytes": raw.hex(), "ok": ok,
        }
        if ok:
            lit_ok += 1
        else:
            errs.append(f"literal {name}@0x{va:x}: got {text!r} expected {expected!r}")
    report["literals"] = {"ok": lit_ok, "total": len(LITERALS), "details": lit_details}

    call_details: Dict[str, Any] = {}
    call_ok = 0
    for name, call_va, expected_target in CALL_TARGETS:
        try:
            target = call_target(pe, call_va)
        except Exception as exc:  # noqa: BLE001
            errs.append(f"call {name}@0x{call_va:x}: {exc}")
            continue
        ok = target == expected_target
        call_details[name] = {
            "call_va": f"0x{call_va:X}", "target": f"0x{target:X}",
            "expected": f"0x{expected_target:X}", "ok": ok,
        }
        if ok:
            call_ok += 1
        else:
            errs.append(
                f"call {name}@0x{call_va:x}: target 0x{target:x} "
                f"expected 0x{expected_target:x}"
            )
    report["call_targets"] = {
        "ok": call_ok, "total": len(CALL_TARGETS), "details": call_details,
    }

    # Semantic sanity: options default bytes encode UseGrouping=1, etc.
    opts_ctor = pe.read_va(0x1411E52F0, 40)
    report["options_default_bytes"] = opts_ctor.hex()
    if not opts_ctor.startswith(
        bytes.fromhex("33c066c7010001894104488bc1c6410200"
                      "c741080100000048c7410c44010000"
                      "c7411403000000c3")
    ):
        errs.append("FNumberFormattingOptions::Default body bytes changed")
    return errs


def emulate_checks(pe: PEImage, report: Dict[str, Any], require: bool) -> List[str]:
    errs: List[str] = []
    try:
        import unicorn  # type: ignore  # noqa: F401
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL  # type: ignore
        from unicorn.x86_const import (  # type: ignore
            UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP,
            UC_X86_REG_R8, UC_X86_REG_R9,
        )
    except Exception as exc:  # noqa: BLE001
        report["unicorn"] = {"available": False, "reason": str(exc)}
        if require:
            return [f"unicorn unavailable: {exc}"]
        print(f"[unicorn] unavailable, emulation skipped: {exc}")
        return errs

    PAGE = 0x1000
    SENTINEL = 0x60000000
    STACK = 0x70000000
    STACK_SIZE = 0x20000
    SCRATCH = 0x50000000

    def map_page(uc: Any, va: int, data: bytes) -> None:
        base = va & ~(PAGE - 1)
        uc.mem_map(base, PAGE, UC_PROT_ALL)
        uc.mem_write(va, data)

    def base_machine() -> Any:
        uc = Uc(UC_ARCH_X86, UC_MODE_64)
        uc.mem_map(STACK, STACK_SIZE, UC_PROT_ALL)
        uc.mem_map(SENTINEL, PAGE, UC_PROT_ALL)
        uc.mem_write(SENTINEL, b"\x90" * PAGE)
        return uc

    details: Dict[str, Any] = {"available": True, "scenarios": 0, "ops": 0}

    # 1. Emulate FNumberFormattingOptions::Default 0x1411e52f0.
    uc = base_machine()
    map_page(uc, 0x1411E5000, pe.read_va(0x1411E5000, PAGE))
    OPT_BUF = SCRATCH
    uc.mem_map(OPT_BUF, PAGE, UC_PROT_ALL)
    rsp = STACK + 0x10008
    uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.reg_write(UC_X86_REG_RCX, OPT_BUF)
    uc.emu_start(0x1411E52F0, SENTINEL)
    opt_raw = bytes(uc.mem_read(OPT_BUF, 24))
    flags0, flags1, flags2, flags3 = opt_raw[0], opt_raw[1], opt_raw[2], opt_raw[3]
    d4 = struct.unpack_from("<I", opt_raw, 4)[0]
    min_int = struct.unpack_from("<I", opt_raw, 8)[0]
    max_int = struct.unpack_from("<I", opt_raw, 0xC)[0]
    min_frac = struct.unpack_from("<I", opt_raw, 0x10)[0]
    max_frac = struct.unpack_from("<I", opt_raw, 0x14)[0]
    opts_ok = (
        flags0 == 0 and flags1 == 1 and flags2 == 0 and flags3 == 0
        and d4 == 0 and min_int == 1 and max_int == 324
        and min_frac == 0 and max_frac == 3
    )
    details["options_default"] = {
        "va": "0x1411E52F0", "raw": opt_raw.hex(),
        "AlwaysSign": flags0, "UseGrouping": flags1,
        "RoundingMode": flags2, "pad": flags3, "dword4": d4,
        "MinIntegralDigits": min_int, "MaxIntegralDigits": max_int,
        "MinFractionalDigits": min_frac, "MaxFractionalDigits": max_frac,
        "ok": opts_ok,
    }
    if not opts_ok:
        errs.append(f"OptionsDefault emulation unexpected: {opt_raw.hex()}")
    details["scenarios"] += 1
    details["ops"] += 1

    # 2. Emulate formatter ctor 0x1411b7960 -> calls real 0x1411e52f0.
    uc = base_machine()
    map_page(uc, 0x1411B7000, pe.read_va(0x1411B7000, PAGE))
    map_page(uc, 0x1411E5000, pe.read_va(0x1411E5000, PAGE))
    FMT_BUF = SCRATCH
    uc.mem_map(FMT_BUF, PAGE, UC_PROT_ALL)
    rsp = STACK + 0x10008
    uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.reg_write(UC_X86_REG_RCX, FMT_BUF)
    uc.emu_start(0x1411B7960, SENTINEL)
    fmt_raw = bytes(uc.mem_read(FMT_BUF, 0xA4))
    embedded = fmt_raw[0x8C:0x8C + 24]
    ctor_ok = (
        fmt_raw[0x76] == 1
        and embedded == opt_raw
        and fmt_raw[0x70:0x74] == b"\0\0\0\0"
    )
    details["formatter_ctor"] = {
        "va": "0x1411B7960",
        "min_grouping_byte_0x76": fmt_raw[0x76],
        "embedded_options_0x8c": embedded.hex(),
        "embedded_equals_default": embedded == opt_raw,
        "ok": ctor_ok,
    }
    if not ctor_ok:
        errs.append("formatter ctor embedded options mismatch")
    details["scenarios"] += 1
    details["ops"] += 1

    # 3. Emulate digit builder 0x1411ccb50 for default/grouped scenarios.
    builder_details: List[Dict[str, Any]] = []
    for (value, grouping, primary, secondary, min_grouping, sep, expected) in BUILDER_SCENARIOS:
        try:
            uc = base_machine()
            map_page(uc, 0x1411CC000, pe.read_va(0x1411CC000, PAGE))
            # Security cookie read at 0x1487eee00 (use zero-filled page).
            cookie_page = 0x1487EEE00 & ~(PAGE - 1)
            uc.mem_map(cookie_page, PAGE, UC_PROT_ALL)
            # Security-check call target 0x1467ca450 -> `ret` stub.
            map_page(uc, 0x1467CA450, b"\xc3")
            # memmove target 0x1467d653b -> `ret` stub (not hit for defaults).
            map_page(uc, 0x1467D653B, b"\xc3")
            uc.mem_map(SCRATCH, 0x10000, UC_PROT_ALL)
            digits = SCRATCH + 0x1000
            out = SCRATCH + 0x2000
            uc.mem_write(digits, "0123456789".encode("utf-16le") + b"\0\0")
            rsp = STACK + 0x10008
            uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
            # Windows x64 stack args after return address + 0x20 shadow space.
            uc.mem_write(rsp + 0x28, bytes([min_grouping]))
            uc.mem_write(rsp + 0x30, struct.pack("<H", sep))
            uc.mem_write(rsp + 0x38, struct.pack("<Q", digits))
            uc.mem_write(rsp + 0x40, struct.pack("<I", 1))
            uc.mem_write(rsp + 0x48, struct.pack("<I", 324))
            uc.mem_write(rsp + 0x50, struct.pack("<Q", out))
            uc.mem_write(rsp + 0x58, struct.pack("<I", 0x29))
            uc.reg_write(UC_X86_REG_RSP, rsp)
            uc.reg_write(UC_X86_REG_RCX, value)
            uc.reg_write(UC_X86_REG_RDX, grouping)
            uc.reg_write(UC_X86_REG_R8, primary)
            uc.reg_write(UC_X86_REG_R9, secondary)
            uc.emu_start(0x1411CCB50, SENTINEL)
            length = uc.reg_read(UC_X86_REG_RAX) & 0xFFFFFFFF
            raw = bytes(uc.mem_read(out, 0x80))
            actual = raw.decode("utf-16le", errors="ignore").split("\x00")[0]
            term_ok = raw[length * 2:length * 2 + 2] == b"\0\0"
            ok = actual == expected and length == len(expected) and term_ok
            builder_details.append({
                "value": value, "grouping": grouping,
                "primary": primary, "secondary": secondary,
                "min_grouping": min_grouping, "sep": sep,
                "expected": expected, "actual": actual,
                "return_len": length, "nul_terminated": term_ok, "ok": ok,
            })
            if not ok:
                errs.append(
                    f"builder value={value} grouping={grouping}: "
                    f"got {actual!r} len={length} expected {expected!r}"
                )
            details["scenarios"] += 1
            details["ops"] += 1
        except Exception as exc:  # noqa: BLE001
            errs.append(f"builder value={value}: unicorn error {exc}")
            builder_details.append({
                "value": value, "expected": expected, "error": str(exc), "ok": False,
            })
    details["builder_scenarios"] = builder_details
    details["failed_ops"] = len(errs)
    report["unicorn"] = details
    return errs


def _json_sanitize(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _json_sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_sanitize(v) for v in obj]
    return obj


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--emulate", action="store_true",
                    help="run Unicorn real-body emulation (requires unicorn)")
    ap.add_argument("--require-unicorn", action="store_true",
                    help="fail if unicorn is unavailable")
    ap.add_argument("--json", type=Path, default=None,
                    help="write full JSON evidence report to this path")
    args = ap.parse_args(argv)
    exe = args.exe
    report: Dict[str, Any] = {
        "tool": "p16_agent45_signed_number_exe_probe",
        "exe": str(exe),
        "checks": {},
    }
    if not exe.exists():
        print(f"ERROR: exe not found: {exe}", file=sys.stderr)
        return 2
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    report["exe_size_bytes"] = len(data)
    report["exe_sha256"] = sha
    if len(data) != EXPECTED_SIZE or sha != EXPECTED_SHA256:
        print(f"ERROR: exe identity mismatch size={len(data)} sha256={sha}",
              file=sys.stderr)
        return 2
    try:
        pe = PEImage(data)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: PE parse failed: {exc}", file=sys.stderr)
        return 2
    report["image_base"] = f"0x{pe.image_base:x}"
    if pe.image_base != EXPECTED_IMAGE_BASE:
        print(f"ERROR: image base 0x{pe.image_base:x}", file=sys.stderr)
        return 2

    errs = static_checks(pe, report)
    report["checks"]["static_ok"] = not errs
    report["checks"]["static_errors"] = list(errs)
    print(
        f"[static] fingerprints {report['fingerprints']['ok']}/"
        f"{report['fingerprints']['total']} + byte anchors "
        f"{report['byte_anchors']['ok']}/{report['byte_anchors']['total']} + "
        f"literals {report['literals']['ok']}/{report['literals']['total']} + "
        f"call targets {report['call_targets']['ok']}/"
        f"{report['call_targets']['total']}: "
        f"{'PASS' if not errs else 'FAIL'}"
    )

    if args.emulate or args.require_unicorn:
        emu_errs = emulate_checks(pe, report, args.require_unicorn)
        report["checks"]["emulate_errors"] = list(emu_errs)
        report["checks"]["emulate_ok"] = not emu_errs
        errs.extend(emu_errs)
        uni = report.get("unicorn", {})
        if uni.get("available"):
            print(
                f"[unicorn] options_default + formatter_ctor + "
                f"{len(uni.get('builder_scenarios', []))} builder scenarios / "
                f"{uni.get('ops')} ops, failed_ops={uni.get('failed_ops')}: "
                f"{'PASS' if not emu_errs else 'FAIL'}"
            )
            for row in uni.get("builder_scenarios", []):
                if "actual" in row:
                    print(f"  {row['value']} -> {row['actual']!r} "
                          f"(grouping={row['grouping']})")
        else:
            print(f"[unicorn] skipped: {uni.get('reason')}")

    report["ok"] = not errs
    report["errors"] = errs
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(_json_sanitize(report), ensure_ascii=False, indent=1,
                       sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8", newline="\n",
        )
        print(f"WROTE {args.json}")
    if errs:
        for e in errs[:30]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("PROBE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
