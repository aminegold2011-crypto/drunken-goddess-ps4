#!/usr/bin/env python3
"""Independent native-exe probe for the p16 agent-47 scoring fixes (pure stdlib
static checks + optional capstone disassembly + optional Unicorn real-body
emulation of Overkill_ShowStart/Hide/Tick and the descriptor table).

Verifies two defects reported by p16 agent-4 against the original shipping exe:
  A. Level-parameter descriptor table @0x14793c9e0 entry 4 (LP) fallback pointer
     is 0x14793caf0 ("残機（ロウソクの数）"), not 0x14793cae0 (which is interior
     of the HandLimit key "SYS_05BTN_MNU_023" -> "U_023").
  B. Overkill_Tick 0x144e76130 exact SSE/double/NaN semantics:
     slide x = f32(offset - f32(offset*alpha)); fade opacity =
     f32(saved - f32(saved*alpha)); fade translation in double precision;
     MINSS/MAXSS return the source operand on NaN/unordered; NaN dt or NaN
     duration clamps alpha to 1.0; slide/fade completion clears only the active
     state byte and fade completion tail-calls vtable+0x2c0 (remove); Hide keeps
     fade state for NaN fade duration.

Usage:
  python tools/rev/p16_agent47_scoring_exe_probe.py [--exe PATH] [--emulate]
      [--require-unicorn] [--json PATH]

Exit codes: 0 all requested checks pass; 1 failure; 2 exe missing/parse error.
Unicorn/capstone are optional imports; static checks use only the stdlib.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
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

DESC_TABLE_VA = 0x14793C9E0
DESC_TABLE_HEX = (
    "40ca93470100000050ca9347010000001000000000000000"
    "78ca93470100000090ca9347010000001400000000000000"
    "b8ca934701000000c8ca9347010000001800000000000000"
    "f0ca93470100000008cb9347010000001c00000000000000"
)
DESC_EXPECTED = [
    # (row_offset, fallback_va, fallback, key_va, key)
    (0x10, 0x14793CA40, "酔い度上限", 0x14793CA50, "SYS_05BTN_MNU_020"),
    (0x14, 0x14793CA78, "初期トリック使用可能数", 0x14793CA90, "SYS_05BTN_MNU_022"),
    (0x18, 0x14793CAB8, "手札上限", 0x14793CAC8, "SYS_05BTN_MNU_023"),
    (0x1C, 0x14793CAF0, "残機（ロウソクの数）", 0x14793CB08, "SYS_05BTN_MNU_021"),
]

TICK_VA = 0x144E76130
SHOW_START_VA = 0x144E762C0
HIDE_VA = 0x144E76320
SET_TEXT_VA = 0x144E76380
HELPER_VA = 0x143DD2680
SET_OPACITY_VA = 0x143D9E310
SET_TRANSLATION_VA = 0x143D9E510
GET_OPACITY_VA = 0x143D87F80
GET_TRANSFORM_VA = 0x1416EC920
CONST_ONE_VA = 0x146926338

FINGERPRINTS = {
    "Overkill_Tick": (TICK_VA, "40534883ec500f29742440488bd90f29"),
    "Overkill_ShowStart": (SHOW_START_VA, "40534883ec300f57c966c781a0040000"),
    "Overkill_Hide": (HIDE_VA, "40534883ec20488bd966c781a0040000"),
    "Overkill_SetText": (SET_TEXT_VA, "48895c2410574883ec30488b99800400"),
    "helper_0x143dd2680": (HELPER_VA, "4c8bdc53554881ecc8000000410f2973"),
    "SetRenderOpacity": (SET_OPACITY_VA, "4883ec480f29742430488d5424200f28"),
    "SetRenderTranslation": (SET_TRANSLATION_VA, "0f10020f118190000000e9719d0000cc"),
    "GetRenderOpacity": (GET_OPACITY_VA, "40534883ec40488d5424200f29742430"),
    "GetRenderTransform": (GET_TRANSFORM_VA, "488d8190000000c3cccccccccccccccc"),
}

# Exact bytes at the instruction anchors that define the recovered order.
TICK_BYTE_ANCHORS = [
    ("fade_addss_elapsed", 0x144E76165, "f30f58bb88040000"),
    ("fade_movss_elapsed", 0x144E76173, "f30f11bb88040000"),
    ("fade_divss_duration", 0x144E7617B, "f30f5ebb78040000"),
    ("fade_movss_saved_opacity", 0x144E76183, "f30f108b8c040000"),
    ("fade_minss_one", 0x144E7618B, "f30f5d3da501ab01"),
    ("fade_maxss_zero", 0x144E76193, "f30f5ff8"),
    ("fade_mulss_saved_alpha", 0x144E7619A, "f30f59c7"),
    ("fade_subss_opacity", 0x144E7619E, "f30f5cc8"),
    ("fade_movsd_saved_x", 0x144E761A7, "f20f108b90040000"),
    ("fade_cvtps2pd_offset", 0x144E761CA, "0f5ac0"),
    ("fade_cvtss2sd_alpha", 0x144E761CD, "f30f5ad7"),
    ("fade_subsd_x", 0x144E761D1, "f20f5cc1"),
    ("fade_mulsd_x", 0x144E761D5, "f20f59c2"),
    ("fade_addsd_x", 0x144E761D9, "f20f58c1"),
    ("fade_movsd_x_out", 0x144E761DD, "f20f11442420"),
    ("fade_mulsd_y", 0x144E761E6, "f20f59c2"),
    ("fade_subsd_y", 0x144E761EA, "f20f5cd8"),
    ("fade_comiss_one", 0x144E761F9, "0f2f3d3801ab01"),
    ("fade_jb", 0x144E76200, "0f82a5000000"),
    ("fade_clear_byte_4a1", 0x144E7620C, "c683a104000000"),
    ("fade_tail_jmp_remove", 0x144E76222, "48ffa0c0020000"),
    ("slide_addss_elapsed", 0x144E76229, "f30f58bb88040000"),
    ("slide_movss_duration", 0x144E76231, "f30f108370040000"),
    ("slide_comiss_dur_zero", 0x144E7623C, "0f2fc1"),
    ("slide_movss_one", 0x144E7623F, "f30f1035f100ab01"),
    ("slide_movss_elapsed", 0x144E76247, "f30f11bb88040000"),
    ("slide_jbe", 0x144E7624F, "760e"),
    ("slide_divss", 0x144E76251, "f30f5ef8"),
    ("slide_minss_one", 0x144E76255, "f30f5dfe"),
    ("slide_maxss_zero", 0x144E76259, "f30f5ff9"),
    ("slide_movaps_alpha_one", 0x144E7625F, "0f28fe"),
    ("slide_call_opacity", 0x144E76268, "e8a380f2fe"),
    ("slide_mulss_offset_alpha", 0x144E76280, "f30f59c7"),
    ("slide_subss_offset", 0x144E76284, "f30f5cc8"),
    ("slide_cvtps2pd_x", 0x144E76288, "0f5ac1"),
    ("slide_movsd_x_out", 0x144E7628E, "f20f11442420"),
    ("slide_movsd_y_zero", 0x144E76294, "f20f114c2428"),
    ("slide_call_translation", 0x144E7629A, "e87182f2fe"),
    ("slide_comiss_alpha_one", 0x144E7629F, "0f2ffe"),
    ("slide_jb", 0x144E762A2, "7207"),
    ("slide_clear_byte_4a0", 0x144E762A4, "c683a004000000"),
    ("hide_set_word_100", 0x144E76329, "66c781a00400000001"),
    ("hide_comiss_zero_fade", 0x144E76354, "0f2f8b78040000"),
    ("hide_jb", 0x144E76365, "7213"),
    ("hide_call_remove", 0x144E7636D, "ff90c0020000"),
    ("hide_clear_byte_4a1", 0x144E76373, "c683a104000000"),
]

DISASM_ANCHORS = [
    (0x144E76143, "movaps"), (0x144E76146, "call"),
    (0x144E7614B, "cmp"), (0x144E76152, "jne"), (0x144E76158, "cmp"),
    (0x144E7615F, "je"), (0x144E76165, "addss"), (0x144E7617B, "divss"),
    (0x144E7618B, "minss"), (0x144E76193, "maxss"), (0x144E7619A, "mulss"),
    (0x144E7619E, "subss"), (0x144E761A7, "movsd"), (0x144E761CA, "cvtps2pd"),
    (0x144E761CD, "cvtss2sd"), (0x144E761D1, "subsd"), (0x144E761D5, "mulsd"),
    (0x144E761D9, "addsd"), (0x144E761E6, "mulsd"), (0x144E761EA, "subsd"),
    (0x144E761F9, "comiss"), (0x144E761F4, "call"), (0x144E761FE, None),
    (0x144E76222, "jmp"), (0x144E76229, "addss"), (0x144E7623C, "comiss"),
    (0x144E7624F, "jbe"), (0x144E76251, "divss"), (0x144E76255, "minss"),
    (0x144E76259, "maxss"), (0x144E76268, "call"), (0x144E76280, "mulss"),
    (0x144E76284, "subss"), (0x144E76288, "cvtps2pd"), (0x144E7629A, "call"),
    (0x144E7629F, "comiss"), (0x144E762A2, "jb"), (0x144E762A4, "mov"),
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


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def bits_f32(x: float) -> bytes:
    return struct.pack("<f", float(x))


def same_float(a: float, b: float, kind: str = "d") -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    if kind == "f":
        return bits_f32(a) == bits_f32(b)
    return struct.pack("<d", a) == struct.pack("<d", b)


def static_checks(pe: PEImage, data: bytes, report: Dict[str, Any]) -> List[str]:
    errs: List[str] = []
    # --- descriptor table (defect A) ---
    raw = pe.read_va(DESC_TABLE_VA, 0x60)
    report["descriptor_table"] = {
        "va": f"0x{DESC_TABLE_VA:x}",
        "hex": raw.hex(),
        "entries": [],
    }
    if raw.hex() != DESC_TABLE_HEX:
        errs.append("descriptor table raw bytes differ from expected")
    for i, (row_off, fb_va, fb_txt, key_va, key_txt) in enumerate(DESC_EXPECTED):
        fb, key, row, pad = struct.unpack_from("<QQII", raw, i * 0x18)
        fb_text = pe.read_cstr_utf16(fb)
        key_text = pe.read_cstr_utf16(key)
        ent = {
            "index": i, "fallback_va": fb, "fallback_text": fb_text,
            "key_va": key, "key_text": key_text, "row_offset": row, "pad": pad,
        }
        report["descriptor_table"]["entries"].append(ent)
        if (fb, fb_text, key, key_text, row) != (fb_va, fb_txt, key_va, key_txt, row_off):
            errs.append(f"descriptor entry {i} mismatch: {ent!r}")
        if pad != 0:
            errs.append(f"descriptor entry {i} padding nonzero: {pad}")
    wrong_va = 0x14793CAE0
    wrong_text = pe.read_cstr_utf16(wrong_va)
    report["descriptor_table"]["wrong_lp_va_0x14793cae0_text"] = wrong_text
    report["descriptor_table"]["lp_key_va_plus_0x18"] = "0x%x" % (0x14793CAC8 + 0x18)
    if wrong_text != "U_023":
        errs.append(f"0x14793cae0 decoded to {wrong_text!r}, expected 'U_023'")
    if pe.read_cstr_utf16(0x14793CAF0) != "残機（ロウソクの数）":
        errs.append("LP fallback 0x14793caf0 text mismatch")

    # --- function fingerprints ---
    fps: Dict[str, str] = {}
    for name, (va, expect_hex) in FINGERPRINTS.items():
        actual = pe.read_va(va, 16).hex()
        fps[name] = actual
        if actual != expect_hex:
            errs.append(f"fingerprint {name}@0x{va:x}: {actual} != {expect_hex}")
    report["fingerprints"] = fps

    # --- instruction byte anchors ---
    anchor_results: List[Dict[str, Any]] = []
    for name, va, hexbytes in TICK_BYTE_ANCHORS:
        actual = pe.read_va(va, len(bytes.fromhex(hexbytes))).hex()
        ok = actual == hexbytes
        anchor_results.append({"name": name, "va": f"0x{va:x}", "bytes": actual, "ok": ok})
        if not ok:
            errs.append(f"tick byte anchor {name}@0x{va:x}: {actual} != {hexbytes}")
    report["tick_byte_anchors"] = {
        "total": len(anchor_results),
        "passed": sum(1 for a in anchor_results if a["ok"]),
    }
    if pe.read_va(CONST_ONE_VA, 4).hex() != "0000803f":
        errs.append("constant 1.0f @0x146926338 mismatch")

    # --- optional capstone disassembly anchors ---
    try:
        import capstone  # type: ignore
    except Exception as exc:  # noqa: BLE001
        report["capstone"] = {"available": False, "reason": str(exc)}
    else:
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        code = pe.read_va(TICK_VA, 0x18B)
        insns = list(md.disasm(code, TICK_VA))
        by_addr = {i.address: i for i in insns}
        anchor_ok = 0
        bad: List[str] = []
        for va, mnem in DISASM_ANCHORS:
            if mnem is None:
                continue
            ins = by_addr.get(va)
            if ins is None or ins.mnemonic != mnem:
                bad.append(f"0x{va:x}: {(ins.mnemonic if ins else None)!r} != {mnem!r}")
            else:
                anchor_ok += 1
        report["capstone"] = {
            "available": True,
            "version": getattr(capstone, "__version__", "?"),
            "instructions_in_tick": len(insns),
            "disasm_anchors_ok": anchor_ok,
            "disasm_anchors_total": sum(1 for _, m in DISASM_ANCHORS if m is not None),
            "tick_end_ret_seen": any(i.mnemonic == "ret" and i.address == 0x144E762BA for i in insns),
            "bad": bad,
        }
        if bad:
            errs.extend("disasm anchor " + b for b in bad)
        if not any(i.address == 0x144E762BA and i.mnemonic == "ret" for i in insns):
            errs.append("Overkill_Tick ret @0x144e762ba not decoded")
    return errs


def emulate_checks(pe: PEImage, report: Dict[str, Any], require: bool) -> List[str]:
    errs: List[str] = []
    try:
        import unicorn  # type: ignore
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE  # type: ignore
        from unicorn.x86_const import (  # type: ignore
            UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP,
            UC_X86_REG_RIP, UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2,
        )
    except Exception as exc:  # noqa: BLE001
        report["unicorn"] = {"available": False, "reason": str(exc)}
        if require:
            return [f"unicorn unavailable: {exc}"]
        print(f"[unicorn] unavailable, emulation skipped: {exc}")
        return errs

    sys.path.insert(0, str(REPO_ROOT / "tools" / "gameplay"))
    import p07_scoring_model as m  # noqa: PLC0415

    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    PAGE = 0x1000
    pages = [
        0x144E76000, 0x143DD2000, 0x143D9E000, 0x143D87000,
        0x1416EC000, 0x146926000,
    ]
    for va in pages:
        uc.mem_map(va, PAGE)
        uc.mem_write(va, pe.read_va(va, PAGE))
    # Fake data pages: struct, vtable, remove stub, sentinel, transform, stack.
    THIS = 0x50000000
    VT = 0x50010000
    REMOVE_STUB = 0x50020000
    SENTINEL = 0x50030000
    TRANSFORM_MEM = 0x50040000
    STACK = 0x50050000
    STACK_SIZE = 0x20000
    for base, size in ((THIS, PAGE), (VT, PAGE), (REMOVE_STUB, PAGE),
                       (SENTINEL, PAGE), (TRANSFORM_MEM, PAGE),
                       (STACK, STACK_SIZE)):
        uc.mem_map(base, size)
    uc.mem_write(REMOVE_STUB, b"\xc3")
    uc.mem_write(SENTINEL, b"\xc3")
    uc.mem_write(THIS, struct.pack("<Q", VT))
    uc.mem_write(VT + 0x2C0, struct.pack("<Q", REMOVE_STUB))
    uc.mem_write(THIS + 0x2E0, b"\x00")  # helper early-return condition

    # Patch leaf helpers with `ret`; hooks emulate only their observable
    # effect on the synthetic widget (render opacity +0xe0 and transform +0x90)
    # or return the helper result, matching the real leaf bodies.
    for va in (HELPER_VA, SET_OPACITY_VA, SET_TRANSLATION_VA, GET_OPACITY_VA):
        uc.mem_write(va, b"\xc3")

    counters = {"helper": 0, "remove": 0, "sentinel": 0}
    last_events: List[Tuple[str, Any]] = []

    def hook_helper(uc_, addr, size, ud):
        counters["helper"] += 1

    def hook_set_opacity(uc_, addr, size, ud):
        this = uc_.reg_read(UC_X86_REG_RCX)
        op_bits = uc_.reg_read(UC_X86_REG_XMM1) & 0xFFFFFFFF
        uc_.mem_write(this + 0xE0, struct.pack("<I", op_bits))
        last_events.append(("opacity", struct.unpack("<f", struct.pack("<I", op_bits))[0]))

    def hook_set_translation(uc_, addr, size, ud):
        this = uc_.reg_read(UC_X86_REG_RCX)
        ptr = uc_.reg_read(UC_X86_REG_RDX)
        raw = bytes(uc_.mem_read(ptr, 16))
        uc_.mem_write(this + 0x90, raw)
        x, y = struct.unpack("<dd", raw)
        last_events.append(("translation", (x, y)))

    def hook_get_opacity(uc_, addr, size, ud):
        this = uc_.reg_read(UC_X86_REG_RCX)
        bits = struct.unpack("<I", bytes(uc_.mem_read(this + 0xE0, 4)))[0]
        uc_.reg_write(UC_X86_REG_XMM0, bits)

    def hook_remove(uc_, addr, size, ud):
        counters["remove"] += 1

    def hook_sentinel(uc_, addr, size, ud):
        counters["sentinel"] += 1
        uc_.emu_stop()

    for va, fn in (
        (HELPER_VA, hook_helper), (SET_OPACITY_VA, hook_set_opacity),
        (SET_TRANSLATION_VA, hook_set_translation), (GET_OPACITY_VA, hook_get_opacity),
        (REMOVE_STUB, hook_remove), (SENTINEL, hook_sentinel),
    ):
        uc.hook_add(UC_HOOK_CODE, fn, begin=va, end=va)

    STACK_TOP = STACK + STACK_SIZE
    INIT_RSP = STACK_TOP - 8

    def reset_struct(slide_duration: float, slide_offset_x: float, fade_duration: float) -> None:
        uc.mem_write(THIS, bytes(PAGE))
        uc.mem_write(THIS, struct.pack("<Q", VT))
        uc.mem_write(THIS + 0x2E0, b"\x00")
        uc.mem_write(THIS + 0x470, bits_f32(f32(slide_duration)))
        uc.mem_write(THIS + 0x474, bits_f32(f32(slide_offset_x)))
        uc.mem_write(THIS + 0x478, bits_f32(f32(fade_duration)))
        uc.mem_write(THIS + 0xE0, bits_f32(0.0))
        uc.mem_write(THIS + 0x90, struct.pack("<dd", 0.0, 0.0))
        counters["remove"] = 0
        counters["helper"] = 0
        last_events.clear()

    def call(entry: int, dt: Optional[float] = None) -> Dict[str, Any]:
        counters["sentinel"] = 0
        counters["helper"] = 0
        last_events.clear()
        uc.reg_write(UC_X86_REG_RSP, INIT_RSP)
        uc.mem_write(INIT_RSP, struct.pack("<Q", SENTINEL))
        uc.reg_write(UC_X86_REG_RCX, THIS)
        uc.reg_write(UC_X86_REG_RDX, 0)
        if dt is not None:
            bits = struct.unpack("<I", bits_f32(f32(dt)))[0]
            uc.reg_write(UC_X86_REG_XMM2, bits)
        uc.emu_start(entry, 0, count=10000)
        rip = uc.reg_read(UC_X86_REG_RIP)
        if rip != SENTINEL or counters["sentinel"] != 1:
            raise RuntimeError(f"emulation did not return to sentinel: rip=0x{rip:x}")
        return {
            "events": list(last_events),
            "helper_calls": counters["helper"],
            "remove_calls": counters["remove"],
        }

    def read_state() -> Dict[str, Any]:
        elapsed = struct.unpack("<f", bytes(uc.mem_read(THIS + 0x488, 4)))[0]
        saved_opacity = struct.unpack("<f", bytes(uc.mem_read(THIS + 0x48C, 4)))[0]
        saved_x, saved_y = struct.unpack("<dd", bytes(uc.mem_read(THIS + 0x490, 16)))
        state_word = struct.unpack("<H", bytes(uc.mem_read(THIS + 0x4A0, 2)))[0]
        render_opacity = struct.unpack("<f", bytes(uc.mem_read(THIS + 0xE0, 4)))[0]
        render_x, render_y = struct.unpack("<dd", bytes(uc.mem_read(THIS + 0x90, 16)))
        return {
            "elapsed": elapsed, "saved_opacity": saved_opacity,
            "saved_x": saved_x, "saved_y": saved_y, "state_word": state_word,
            "opacity": render_opacity, "x": render_x, "y": render_y,
        }

    scenarios = [
        ("slide_complete", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", 0.05], ["tick", 0.05], ["tick", 0.05]]),
        ("slide_non_dyadic_x", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", 0.1]]),
        ("slide_nan_duration", ("nan", -120.0, 0.2),
         [["show_start"], ["tick", 0.1]]),
        ("slide_nan_dt", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", "nan"]]),
        ("slide_negative_dt_then_complete", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", -0.05], ["tick", 0.2]]),
        ("fade_non_dyadic_from_zero", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.07]]),
        ("fade_non_dyadic_from_slide", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.07]]),
        ("fade_nan_duration", (0.15, -120.0, "nan"),
         [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.1]]),
        ("fade_nan_dt", (0.15, -120.0, 0.2),
         [["show_start"], ["tick", 0.2], ["hide"], ["tick", "nan"]]),
        ("zero_durations", (0.0, -120.0, 0.0),
         [["show_start"], ["tick", 0.016], ["hide"]]),
        ("hide_before_show_default_fade", (0.15, -120.0, 0.2),
         [["hide"]]),
    ]
    scenario_reports: List[Dict[str, Any]] = []
    total_ops = 0
    total_failed = 0

    def to_float(v: Any) -> float:
        if isinstance(v, str):
            return {"nan": float("nan"), "inf": float("inf"), "-inf": float("-inf")}[v]
        return float(v)

    for name, defaults, ops in scenarios:
        sd, so, fd = (to_float(v) for v in defaults)
        reset_struct(sd, so, fd)
        w = m.OverkillWidgetState(slide_duration=sd, slide_offset_x=so, fade_duration=fd)
        op_reports: List[Dict[str, Any]] = []
        ok = True
        for op in ops:
            total_ops += 1
            prev_removed = w.removed
            if op[0] == "show_start":
                resp = call(SHOW_START_VA)
                w.show_start()
            elif op[0] == "hide":
                resp = call(HIDE_VA)
                w.hide()
            elif op[0] == "tick":
                dt = to_float(op[1])
                resp = call(TICK_VA, dt)
                w.tick(dt)
            else:
                raise AssertionError(op)
            native = read_state()
            expected_remove = 1 if (w.removed and not prev_removed) else 0
            checks = {
                "elapsed": same_float(native["elapsed"], w.elapsed, "f"),
                "saved_opacity": same_float(native["saved_opacity"], w.saved_opacity, "f"),
                "saved_x": same_float(native["saved_x"], w.saved_x, "d"),
                "saved_y": same_float(native["saved_y"], w.saved_y, "d"),
                "state_word": native["state_word"] == w.state_word,
                "render_opacity": same_float(native["opacity"], w.opacity, "f"),
                "render_x": same_float(native["x"], w.x, "d"),
                "render_y": same_float(native["y"], w.y, "d"),
                "remove_calls": resp["remove_calls"] == expected_remove,
            }
            if op[0] == "tick":
                checks["helper_calls"] = resp["helper_calls"] == 1
                checks["event_shape"] = (
                    len(resp["events"]) == 2 and resp["events"][0][0] == "opacity"
                    and resp["events"][1][0] == "translation"
                )
            op_ok = all(checks.values())
            ok = ok and op_ok
            if not op_ok:
                total_failed += 1
                errs.append(
                    f"emulation mismatch {name} op={op!r}: failed={[k for k,v in checks.items() if not v]} "
                    f"native={native!r} model={w.as_dict()!r}"
                )
            op_reports.append({
                "op": op, "ok": op_ok, "checks": checks,
                "native": native, "model": w.as_dict(),
                "remove_calls": resp["remove_calls"],
                "helper_calls": resp["helper_calls"],
                "events": resp["events"],
            })
        scenario_reports.append({"name": name, "ok": ok, "ops": op_reports})

    report["unicorn"] = {
        "available": True,
        "version": getattr(unicorn, "__version__", "?"),
        "scenarios": len(scenario_reports),
        "ops": total_ops,
        "failed_ops": total_failed,
        "results": scenario_reports,
    }
    return errs


def _json_sanitize(obj: Any) -> Any:
    """Replace non-finite floats with strings so the evidence file is strict JSON."""
    if isinstance(obj, float):
        if math.isnan(obj):
            return "nan"
        if math.isinf(obj):
            return "inf" if obj > 0 else "-inf"
        return obj
    if isinstance(obj, dict):
        return {str(k): _json_sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_sanitize(v) for v in obj]
    return obj


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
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
        "tool": "p16_agent47_scoring_exe_probe",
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
        print(f"ERROR: exe identity mismatch size={len(data)} sha256={sha}", file=sys.stderr)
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

    errs = static_checks(pe, data, report)
    report["checks"]["static_ok"] = not errs
    report["checks"]["static_errors"] = list(errs)
    print(f"[static] descriptor table + {len(FINGERPRINTS)} fingerprints + "
          f"{len(TICK_BYTE_ANCHORS)} tick byte anchors: "
          f"{'PASS' if not errs else 'FAIL'}")
    if report.get("capstone", {}).get("available"):
        cap = report["capstone"]
        print(f"[capstone] {cap['instructions_in_tick']} insns, anchors "
              f"{cap['disasm_anchors_ok']}/{cap['disasm_anchors_total']}, "
              f"ret@0x144e762ba={cap['tick_end_ret_seen']}")

    if args.emulate or args.require_unicorn:
        emu_errs = emulate_checks(pe, report, args.require_unicorn)
        report["checks"]["emulate_errors"] = list(emu_errs)
        report["checks"]["emulate_ok"] = not emu_errs
        errs.extend(emu_errs)
        uni = report.get("unicorn", {})
        if uni.get("available"):
            print(f"[unicorn] {uni['scenarios']} scenarios / {uni['ops']} ops, "
                  f"failed_ops={uni['failed_ops']}: "
                  f"{'PASS' if not emu_errs else 'FAIL'}")
        else:
            print(f"[unicorn] skipped: {uni.get('reason')}")

    report["ok"] = not errs
    report["errors"] = errs
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(_json_sanitize(report), ensure_ascii=False, indent=1,
                       sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8", newline="\n")
        print(f"WROTE {args.json}")
    if errs:
        for e in errs[:30]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("PROBE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
