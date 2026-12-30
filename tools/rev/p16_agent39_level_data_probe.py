#!/usr/bin/env python3
"""p16 agent-39 static probe: BCS_GameLevelDataAsset draw fields + interact enum.

Reads the original shipping executable (never committed), validates its
size/SHA-256, checks exact instruction byte anchors for the recovered CDO
constructor 0x144de6870, GetLevelData 0x144e0aec0, DrawSearchAssignments
0x144e2c080 and the EBCS_SearchModeInteractPointID descriptor/enum array, then
joins the exe enum table with the cooked repo catalogs (game_levels.json and
search_mode.json) to emit deterministic evidence JSON.

Exit codes: 0 pass, 1 check failed, 2 exe/repo input missing.
Python 3 stdlib only (no pefile/capstone needed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "dgps4.p16.agent39_level_data_probe.v1"
TASK = "p16"
AGENT = "agent-39"
GENERATOR = "tools/rev/p16_agent39_level_data_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = Path("analysis/gameplay/p16_agent39_level_data_evidence.json")
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

GAME_LEVELS_REL = "analysis/gameplay/extracted/data/game_levels.json"
GAME_LEVELS_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
SEARCH_MODE_REL = "analysis/gameplay/search_mode.json"
SEARCH_MODE_SHA256 = "c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6"

ENUM_DESCRIPTOR_BASE = 0x14874B418
ENUM_NAME_CSTR = 0x1478D7D88
ENUM_NAME_UTF16 = 0x1478D7E38
ENUM_ARRAY = 0x1478D6E30
ENUM_COUNT = 34
ENUM_GETTER_STATIC = 0x144D05340
ENUM_GETTER_SINGLETON = 0x144D10460
ENUM_SINGLETON_GLOBAL = 0x148AFDAF0

CTOR_VA = 0x144DE6870
CTOR_END = 0x144DE6AB0
CTOR_SHA256 = "656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce"
CTOR_VTABLE = 0x1479036F0
CTOR_CLASS_NAME_UTF16 = 0x1479039B0

GET_LEVEL_DATA_VA = 0x144E0AEC0
GET_LEVEL_DATA_END = 0x144E0AF7B
GET_LEVEL_DATA_SHA256 = "3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384"

DRAW_VA = 0x144E2C080

# Cooked spot mapping comes from the repo catalog; these expected counts are
# checked independently of the catalog contents to catch extraction drift.
EXPECTED_INTERACT_POINT_ASSETS = 14
EXPECTED_MAP_ACTOR_TOTAL = 30
EXPECTED_MAP_ACTOR_WITH_SPOT = 29
EXPECTED_ENUM_SPOT_SHORT = 29
EXPECTED_NO_SPOT_VALUES = [1, 27, 29, 33]
EXPECTED_ENUM_WITH_ASSET = 14

# Reflection property entries: (name, name_ptr_va, offset_qword_va, offset)
REFLECTION_PROPERTIES: List[Tuple[str, int, int, int]] = [
    ("LevelIndex", 0x1478EFC48, 0x1478EFC78, 0x28),
    ("Rounds", 0x1478EFCC0, 0x1478EFCF0, 0x30),
    ("ChallengeSkipOptions", 0x1478EFD50, 0x1478EFD80, 0x40),
    ("RerollCostBase", 0x1478EFD88, 0x1478EFDB8, 0x50),
    ("VictoryCoinMultiplier", 0x1478EFDC0, 0x1478EFDF0, 0x54),
    ("SoulDropCount", 0x1478EFDF8, 0x1478EFE28, 0x58),
    ("UniqueSoulDrawRate", 0x1478EFE50, 0x1478EFE80, 0x5C),
    ("SoulSpotCandidates", 0x1478EFF78, 0x1478EFFA8, 0x60),
]


class ProbeError(RuntimeError):
    pass


class PEImage:
    def __init__(self, data: bytes) -> None:
        self.data = data
        if data[:2] != b"MZ":
            raise ProbeError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\x00\x00":
            raise ProbeError("not a PE file (missing PE signature)")
        machine = struct.unpack_from("<H", data, pe + 4)[0]
        if machine != 0x8664:
            raise ProbeError(f"unexpected machine 0x{machine:x}")
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ProbeError("expected PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        sec_off = opt + opt_size
        self.sections: List[Dict[str, int]] = []
        for i in range(nsec):
            off = sec_off + i * 40
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "va": va, "vsize": vsize, "raw_ptr": raw_ptr, "raw_size": raw_size,
            })

    def va_to_offset(self, va: int, size: int = 1) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise ProbeError(f"VA 0x{va:x} below image base")
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= rva < sec["va"] + span:
                delta = rva - sec["va"]
                if delta + size > sec["raw_size"]:
                    raise ProbeError(f"VA 0x{va:x} (+{size}) not backed by raw data")
                return sec["raw_ptr"] + delta
        raise ProbeError(f"VA 0x{va:x} not in a section")

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va, size)
        return self.data[off:off + size]

    def read_cstr(self, va: int, max_len: int = 256) -> str:
        off = self.va_to_offset(va, 1)
        end = self.data.find(b"\x00", off, off + max_len)
        if end < 0:
            raise ProbeError(f"unterminated C string at 0x{va:x}")
        return self.data[off:end].decode("ascii")

    def read_utf16_cstr(self, va: int, max_chars: int = 256) -> str:
        off = self.va_to_offset(va, 2)
        out = bytearray()
        for _ in range(max_chars):
            pair = self.data[off:off + 2]
            if pair == b"\x00\x00" or len(pair) < 2:
                break
            out += pair
            off += 2
        return out.decode("utf-16le")


class Checker:
    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []
        self.errors: List[str] = []

    def check_bytes(self, pe: PEImage, name: str, va: int, expected_hex: str,
                    note: str) -> bytes:
        expected = bytes.fromhex(expected_hex)
        try:
            actual = pe.read_va(va, len(expected))
        except ProbeError as exc:
            self.errors.append(f"{name}: {exc}")
            self.entries.append({
                "name": name, "va": f"0x{va:x}", "expected_hex": expected_hex,
                "actual_hex": None, "ok": False, "note": note,
            })
            return b""
        ok = actual == expected
        if not ok:
            self.errors.append(
                f"{name} @0x{va:x}: expected {expected_hex} got {actual.hex()}")
        self.entries.append({
            "name": name, "va": f"0x{va:x}", "expected_hex": expected_hex,
            "actual_hex": actual.hex(), "ok": ok, "note": note,
        })
        return actual

    def check_true(self, name: str, condition: bool, detail: str) -> None:
        self.entries.append({
            "name": name, "ok": bool(condition), "detail": detail,
        })
        if not condition:
            self.errors.append(f"{name}: {detail}")


def u32(data: bytes, offset: int = 0) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def i32(data: bytes, offset: int = 0) -> int:
    return struct.unpack_from("<i", data, offset)[0]


def u64(data: bytes, offset: int = 0) -> int:
    return struct.unpack_from("<Q", data, offset)[0]


def i64(data: bytes, offset: int = 0) -> int:
    return struct.unpack_from("<q", data, offset)[0]


def rel32_target(va: int, insn: bytes, disp_offset: int = 1) -> int:
    return va + len(insn) + i32(insn, disp_offset)


def parse_store_imm32(pe: PEImage, checker: Checker, name: str, va: int,
                      expected_disp: int, expected_value: int, note: str,
                      sib: bool = False) -> int:
    prefix = b"\xC7\x44\x24" if sib else b"\xC7\x43"
    total = 8 if sib else 7
    actual = pe.read_va(va, total)
    disp = actual[3] if sib else actual[2]
    imm = u32(actual, 4 if sib else 3)
    expected = prefix + bytes([expected_disp]) + struct.pack("<I", expected_value)
    ok = actual == expected
    entry = {
        "name": name, "va": f"0x{va:x}", "expected_hex": expected.hex(),
        "actual_hex": actual.hex(), "ok": ok, "note": note,
        "decoded_disp": f"0x{disp:x}", "decoded_imm_u32": imm,
    }
    checker.entries.append(entry)
    if not ok:
        checker.errors.append(
            f"{name} @0x{va:x}: expected {expected.hex()} got {actual.hex()}")
    return imm


def load_json_with_hash(path: Path, expected_sha: str, checker: Checker,
                        name: str, display_path: str = "") -> Dict[str, Any]:
    if not path.is_file():
        raise ProbeError(f"missing repo input: {path}")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    # Use the committed repo-relative path so the evidence JSON is
    # byte-reproducible across checkouts/agents (never embed an absolute root).
    shown = display_path or path.name
    checker.check_true(
        name,
        sha == expected_sha,
        f"{shown} size={len(raw)} sha256={sha}",
    )
    return json.loads(raw.decode("utf-8"))


def check_enum(pe: PEImage, checker: Checker) -> Dict[str, Any]:
    desc = pe.read_va(ENUM_DESCRIPTOR_BASE, 0x38)
    reg_func = u64(desc, 0x00)
    name_cstr_ptr = u64(desc, 0x10)
    name_cstr_ptr2 = u64(desc, 0x18)
    array_ptr = u64(desc, 0x20)
    name_len_field = u32(desc, 0x28)
    count_field = u32(desc, 0x2C)
    extra_field = u32(desc, 0x30)

    checker.check_true(
        "enum_descriptor_array_pointer",
        array_ptr == ENUM_ARRAY,
        f"descriptor+0x20=0x{array_ptr:x} expected 0x{ENUM_ARRAY:x}",
    )
    checker.check_true(
        "enum_descriptor_name_pointers",
        name_cstr_ptr == ENUM_NAME_CSTR and name_cstr_ptr2 == ENUM_NAME_CSTR,
        f"descriptor+0x10/0x18=0x{name_cstr_ptr:x}/0x{name_cstr_ptr2:x} "
        f"expected 0x{ENUM_NAME_CSTR:x}",
    )
    checker.check_true(
        "enum_descriptor_count_field",
        (count_field & 0xFFFF) == ENUM_COUNT,
        f"descriptor+0x2c raw=0x{count_field:08x} low16={count_field & 0xFFFF}",
    )
    name_cstr = pe.read_cstr(ENUM_NAME_CSTR)
    name_utf16 = pe.read_utf16_cstr(ENUM_NAME_UTF16)
    checker.check_true(
        "enum_names",
        name_cstr == "EBCS_SearchModeInteractPointID"
        and name_utf16 == "EBCS_SearchModeInteractPointID",
        f"cstr={name_cstr!r} utf16={name_utf16!r}",
    )

    entries: List[Dict[str, Any]] = []
    raw = pe.read_va(ENUM_ARRAY, ENUM_COUNT * 16 + 16)
    for i in range(ENUM_COUNT):
        name_ptr = u64(raw, i * 16)
        value = i64(raw, i * 16 + 8)
        full = pe.read_cstr(name_ptr)
        prefix = "EBCS_SearchModeInteractPointID::"
        checker.check_true(
            f"enum_entry_{i}",
            value == i and full.startswith(prefix),
            f"value={value} full_name={full!r} name_va=0x{name_ptr:x}",
        )
        entries.append({
            "value": value,
            "name": full[len(prefix):] if full.startswith(prefix) else full,
            "full_name": full,
            "name_string_va": f"0x{name_ptr:x}",
        })
    # Getter anchors: static 0x144d05340 + singleton 0x144d10460. The array is
    # bounded by the descriptor count (34); the adjacent trailing record is not
    # part of this enum (its ptr names RequiredUnlockedSpecialDrinkCount).

    # Getter anchors: static 0x144d05340 + singleton getter 0x144d10460.
    checker.check_bytes(
        pe, "enum_getter_static_entry", ENUM_GETTER_STATIC,
        "4883ec2880f90175", "EBCS_SearchModeInteractPointID static getter")
    checker.check_bytes(
        pe, "enum_getter_singleton_entry", ENUM_GETTER_SINGLETON,
        "4883ec28488b0585d6de034885c075", "singleton getter wrapper")
    mov_global = pe.read_va(0x144D10464, 7)
    global_target = rel32_target(0x144D10464, mov_global, 3)
    checker.check_true(
        "enum_getter_singleton_global",
        mov_global.hex() == "488b0585d6de03" and global_target == ENUM_SINGLETON_GLOBAL,
        f"mov target=0x{global_target:x} expected 0x{ENUM_SINGLETON_GLOBAL:x}",
    )
    return {
        "enum_name": "EBCS_SearchModeInteractPointID",
        "descriptor_base_va": f"0x{ENUM_DESCRIPTOR_BASE:x}",
        "descriptor_registration_func_ptr": f"0x{reg_func:x}",
        "descriptor_name_cstr_va": f"0x{ENUM_NAME_CSTR:x}",
        "descriptor_name_utf16_va": f"0x{ENUM_NAME_UTF16:x}",
        "descriptor_array_field_va": f"0x{ENUM_DESCRIPTOR_BASE + 0x20:x}",
        "descriptor_name_len_field_raw": name_len_field,
        "descriptor_count_field_va": f"0x{ENUM_DESCRIPTOR_BASE + 0x2C:x}",
        "descriptor_count_field_raw": f"0x{count_field:08x}",
        "descriptor_extra_field_raw": extra_field,
        "count": ENUM_COUNT,
        "array_va": f"0x{ENUM_ARRAY:x}",
        "array_record_size": 16,
        "static_getter_va": f"0x{ENUM_GETTER_STATIC:x}",
        "singleton_getter_va": f"0x{ENUM_GETTER_SINGLETON:x}",
        "singleton_global_va": f"0x{ENUM_SINGLETON_GLOBAL:x}",
        "entries": entries,
    }


def check_reflection_properties(pe: PEImage,
                                checker: Checker) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for name, name_ptr_va, offset_va, expected_offset in REFLECTION_PROPERTIES:
        name_ptr = u64(pe.read_va(name_ptr_va, 8))
        actual_name = pe.read_cstr(name_ptr)
        header = pe.read_va(offset_va, 8)
        qword = u64(header)
        low_byte = qword & 0xFF
        offset = (qword >> 16) & 0xFFFF
        ok = actual_name == name and low_byte == 1 and offset == expected_offset
        if not ok:
            checker.errors.append(
                f"reflection property {name}: name={actual_name!r} "
                f"header=0x{qword:x} offset=0x{offset:x} expected=0x{expected_offset:x}")
        checker.entries.append({
            "name": f"reflection_{name}",
            "ok": ok,
            "detail": (
                f"name_ptr@0x{name_ptr_va:x}->0x{name_ptr:x}({actual_name!r}); "
                f"offset_qword@0x{offset_va:x}=0x{qword:x} -> +0x{offset:x}"),
        })
        rows.append({
            "name": name,
            "name_ptr_slot_va": f"0x{name_ptr_va:x}",
            "name_string_va": f"0x{name_ptr:x}",
            "offset_qword_va": f"0x{offset_va:x}",
            "offset_qword": f"0x{qword:x}",
            "offset": f"0x{offset:x}",
            "offset_int": offset,
        })
    return rows


def check_cdo_ctor(pe: PEImage, checker: Checker) -> Dict[str, Any]:
    body = pe.read_va(CTOR_VA, CTOR_END - CTOR_VA)
    sha = hashlib.sha256(body).hexdigest()
    checker.check_true(
        "cdo_ctor_extent_hash",
        sha == CTOR_SHA256,
        f"0x{CTOR_VA:x}..0x{CTOR_END:x} size=0x{len(body):x} sha256={sha}",
    )
    checker.check_bytes(
        pe, "cdo_ctor_entry", CTOR_VA,
        "48895c241048896c2418488974242057415641574883ec40",
        "BCS_GameLevelDataAsset CDO constructor entry")
    checker.check_bytes(
        pe, "cdo_ctor_vtable_store", 0x144DE68C4,
        "488d0525ceb102488903",
        "lea rax,[rip+0x2b1ce25] -> 0x1479036f0; mov [rbx],rax")
    vtable_bytes = pe.read_va(0x144DE68C4, 7)
    vtable_target = rel32_target(0x144DE68C4, vtable_bytes, 3)
    checker.check_true(
        "cdo_ctor_vtable_target",
        vtable_target == CTOR_VTABLE,
        f"vtable target=0x{vtable_target:x} expected 0x{CTOR_VTABLE:x}",
    )
    class_name = pe.read_utf16_cstr(CTOR_CLASS_NAME_UTF16)
    checker.check_true(
        "cdo_class_name",
        class_name == "BCS_GameLevelDataAsset",
        f"UTF-16 at 0x{CTOR_CLASS_NAME_UTF16:x}={class_name!r}",
    )

    level_index = parse_store_imm32(
        pe, checker, "cdo_level_index_default", 0x144DE689D, 0x28, 1,
        "mov dword [rbx+0x28],1 (LevelIndex default)")
    reroll_base = parse_store_imm32(
        pe, checker, "cdo_reroll_cost_default", 0x144DE68A8, 0x50, 10,
        "mov dword [rbx+0x50],10 (RerollCostBase default)")
    victory_mult = parse_store_imm32(
        pe, checker, "cdo_victory_coin_multiplier_default", 0x144DE68B6,
        0x54, 2, "mov dword [rbx+0x54],2 (VictoryCoinMultiplier default)")
    soul_drop = parse_store_imm32(
        pe, checker, "cdo_soul_drop_count_default", 0x144DE68BD, 0x58, 3,
        "mov dword [rbx+0x58],3 (SoulDropCount default)")
    unique_rate = parse_store_imm32(
        pe, checker, "cdo_unique_soul_draw_rate_default", 0x144DE693A,
        0x5C, 80, "mov dword [rbx+0x5c],80 (UniqueSoulDrawRate default)")
    checker.check_bytes(
        pe, "cdo_soul_spot_candidates_tarray_lea", 0x144DE68A4,
        "488d7360", "lea rsi,[rbx+0x60] -> TArray<uint8> SoulSpotCandidates")
    raw_candidates = parse_store_imm32(
        pe, checker, "cdo_soul_spot_candidates_default_bytes", 0x144DE6A61,
        0x60, 0x09030708,
        "mov dword [rsp+0x60],0x09030708 -> bytes 08 07 03 09", sib=True)
    default_bytes = list(struct.pack("<I", raw_candidates))
    checker.check_true(
        "cdo_soul_spot_candidates_order",
        default_bytes == [8, 7, 3, 9],
        f"little-endian immediate bytes={default_bytes}",
    )
    checker.check_bytes(
        pe, "cdo_soul_spot_candidates_count_edi", 0x144DE6A49,
        "bf04000000", "mov edi,4 (TArray count written below)")
    checker.check_bytes(
        pe, "cdo_soul_spot_candidates_count_store", 0x144DE6A77,
        "897e08", "mov dword [rsi+8],edi -> +0x68 count = 4")
    checker.check_bytes(
        pe, "cdo_soul_spot_candidates_memcpy_call", 0x144DE6A7F,
        "e89c6a37fc", "call 0x14115d520 (array storage helper)")
    checker.check_bytes(
        pe, "cdo_soul_spot_candidates_copy_call", 0x144DE6A8F,
        "e8a1fa9e01", "call 0x1467d6535 (memcpy of 4 bytes)")
    copy_target = rel32_target(0x144DE6A8F, pe.read_va(0x144DE6A8F, 5), 1)
    checker.check_true(
        "cdo_soul_spot_candidates_copy_target",
        copy_target == 0x1467D6535,
        f"call target=0x{copy_target:x} expected 0x1467d6535",
    )
    return {
        "va": f"0x{CTOR_VA:x}",
        "end_va": f"0x{CTOR_END:x}",
        "size": CTOR_END - CTOR_VA,
        "sha256": sha,
        "vtable_va": f"0x{CTOR_VTABLE:x}",
        "class_name": class_name,
        "offsets": {
            "LevelIndex": 0x28,
            "RerollCostBase": 0x50,
            "VictoryCoinMultiplier": 0x54,
            "SoulDropCount": 0x58,
            "UniqueSoulDrawRate": 0x5C,
            "SoulSpotCandidates": 0x60,
        },
        "defaults": {
            "LevelIndex": level_index,
            "RerollCostBase": reroll_base,
            "VictoryCoinMultiplier": victory_mult,
            "SoulDropCount": soul_drop,
            "UniqueSoulDrawRate": unique_rate,
            "SoulSpotCandidates": default_bytes,
        },
    }


def check_get_level_data(pe: PEImage, checker: Checker) -> Dict[str, Any]:
    body = pe.read_va(GET_LEVEL_DATA_VA, GET_LEVEL_DATA_END - GET_LEVEL_DATA_VA)
    sha = hashlib.sha256(body).hexdigest()
    if GET_LEVEL_DATA_SHA256:
        checker.check_true(
            "get_level_data_extent_hash", sha == GET_LEVEL_DATA_SHA256,
            f"sha256={sha}")
    checker.check_bytes(
        pe, "get_level_data_entry", GET_LEVEL_DATA_VA,
        "4883ec284c8b81d00200004d85c0", "sub rsp,0x28; mov r8,[rcx+0x2d0]; test r8,r8")
    checker.check_bytes(
        pe, "get_level_data_progress_table_ptr", 0x144E0AEC4,
        "4c8b81d0020000", "mov r8,[rcx+0x2d0] (progress -> GameLevelDatas)")
    checker.check_bytes(
        pe, "get_level_data_one_based_index", 0x144E0AED4,
        "8d42ff", "lea eax,[rdx-1] (1-based level index)")
    checker.check_bytes(
        pe, "get_level_data_count_check", 0x144E0AEDF,
        "413b8020010000", "cmp eax,[r8+0x120] (GameLevelDatas count)")
    checker.check_bytes(
        pe, "get_level_data_index_stride", 0x144E0AEF8,
        "488d0c80", "lea rcx,[rax+rax*4]")
    checker.check_bytes(
        pe, "get_level_data_data_ptr", 0x144E0AEFC,
        "498b8018010000", "mov rax,[r8+0x118] (GameLevelDatas data ptr)")
    checker.check_bytes(
        pe, "get_level_data_element_stride", 0x144E0AF03,
        "488d3cc8", "lea rdi,[rax+rcx*8] -> stride 0x28 = 5*8")
    checker.check_bytes(
        pe, "get_level_data_softptr_resolve_call", 0x144E0AF0A,
        "e8a1366afc", "call 0x1414ae5b0 (soft object ptr resolve)")
    checker.check_bytes(
        pe, "get_level_data_class_check_call", 0x144E0AF3D,
        "e8ae11f0ff", "call 0x144d0c0f0 (class check)")
    class_target = rel32_target(0x144E0AF3D, pe.read_va(0x144E0AF3D, 5), 1)
    checker.check_true(
        "get_level_data_class_check_target",
        class_target == 0x144D0C0F0,
        f"call target=0x{class_target:x} expected 0x144d0c0f0",
    )
    checker.check_bytes(
        pe, "get_level_data_null_return", 0x144E0AF74,
        "33c04883c428c3", "xor eax,eax; add rsp,0x28; ret (shared failure path)")
    # Branch targets: all three early-out branches jump to 0x144e0af74.
    for name, va in (
        ("progress_null_branch", 0x144E0AECE),
        ("index_below_one_branch", 0x144E0AED9),
        ("index_above_count_branch", 0x144E0AEE6),
    ):
        insn = pe.read_va(va, 6)
        target = rel32_target(va, insn, 2)
        checker.check_true(
            name, target == 0x144E0AF74,
            f"jcc at 0x{va:x} -> 0x{target:x} expected 0x144e0af74")
    return {
        "va": f"0x{GET_LEVEL_DATA_VA:x}",
        "end_va": f"0x{GET_LEVEL_DATA_END:x}",
        "size": GET_LEVEL_DATA_END - GET_LEVEL_DATA_VA,
        "sha256": sha,
        "progress_table_ptr_offset": "0x2d0",
        "game_level_datas_ptr_offset": "0x118",
        "game_level_datas_count_offset": "0x120",
        "entry_stride": "0x28",
        "index_base": 1,
        "failure_va": "0x144e0af74",
        "semantics": (
            "level_index=1..count indexes GameLevelDatas[level_index-1] "
            "(stride 0x28), resolves soft object via 0x1414ae5b0, validates "
            "class via 0x144d0c0f0; null/out-of-range/unresolved/mismatch "
            "all return nullptr (0x144e0af74: xor eax,eax; add rsp,0x28; ret)"
        ),
    }


def check_draw_reads(pe: PEImage, checker: Checker) -> List[Dict[str, Any]]:
    reads = [
        ("draw_get_level_data_call", 0x144E2C57B, "e840e9fdff", None,
         "call 0x144e0aec0 (GetLevelData) with level index from [rsp+0x34]"),
        ("draw_soul_spot_candidates_ptr", 0x144E2C5A6, "488b7860", "+0x60",
         "mov rdi,[rax+0x60] -> SoulSpotCandidates TArray data ptr"),
        ("draw_soul_spot_candidates_count", 0x144E2C5AD, "4c637868", "+0x68",
         "movsxd r15,[rax+0x68] -> SoulSpotCandidates TArray count"),
        ("draw_soul_drop_count_compare", 0x144E2C717, "45395558", "+0x58",
         "cmp [r13+0x58],r10d (SoulDropCount vs filtered candidate count)"),
        ("draw_soul_drop_count_clamp", 0x144E2C727, "450f4c5558", "+0x58",
         "cmovl r10d,[r13+0x58] (limit = min(filtered_count, SoulDropCount))"),
        ("draw_unique_rate_compare", 0x144E2C74E, "41394d5c", "+0x5c",
         "cmp [r13+0x5c],ecx with ecx=100 (UniqueSoulDrawRate)"),
        ("draw_unique_rate_clamp", 0x144E2C75B, "410f4c4d5c", "+0x5c",
         "cmovl ecx,[r13+0x5c] (weight_cap = min(100, max(0, rate)))"),
    ]
    out: List[Dict[str, Any]] = []
    for name, va, expected_hex, field, note in reads:
        raw = checker.check_bytes(pe, name, va, expected_hex, note)
        row: Dict[str, Any] = {
            "name": name,
            "va": f"0x{va:x}",
            "bytes": expected_hex,
            "field_offset": field,
            "note": note,
        }
        if name == "draw_get_level_data_call" and raw:
            target = rel32_target(va, raw, 1)
            checker.check_true(
                "draw_get_level_data_target",
                target == GET_LEVEL_DATA_VA,
                f"call target=0x{target:x} expected 0x{GET_LEVEL_DATA_VA:x}")
            row["call_target_va"] = f"0x{target:x}"
        out.append(row)
    return out


def build_cooked_levels(repo_root: Path, checker: Checker,
                        cdo_defaults: Dict[str, Any]) -> Dict[str, Any]:
    path = repo_root / GAME_LEVELS_REL
    doc = load_json_with_hash(path, GAME_LEVELS_SHA256, checker,
                              "cooked_game_levels_sha256", GAME_LEVELS_REL)
    assets = doc.get("assets", [])
    checker.check_true(
        "cooked_game_levels_count",
        doc.get("assetCount") == 5 and len(assets) == 5,
        f"assetCount={doc.get('assetCount')} len={len(assets)}",
    )
    rows: List[Dict[str, Any]] = []
    tracked = ["SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"]
    for index, asset in enumerate(assets, start=1):
        props = asset.get("properties", {})
        name = asset.get("name", "")
        cls = asset.get("className", "")
        expected_name = f"DA_GameLevel_{index:02d}"
        checker.check_true(
            f"cooked_level_{index}_identity",
            name == expected_name and cls == "BCS_GameLevelDataAsset",
            f"name={name!r} class={cls!r}",
        )
        missing = [field for field in tracked if field not in props]
        checker.check_true(
            f"cooked_level_{index}_draw_fields_omitted",
            len(missing) == len(tracked),
            f"present={[f for f in tracked if f in props]} missing={missing}",
        )
        serialized_level_index = "LevelIndex" in props
        effective_level_index = props.get("LevelIndex", 1)
        checker.check_true(
            f"cooked_level_{index}_level_index",
            effective_level_index == index,
            f"serialized={serialized_level_index} effective={effective_level_index}",
        )
        rows.append({
            "asset_name": name,
            "class_name": cls,
            "serialized_property_count": len(props),
            "serialized_properties": sorted(props.keys()),
            "level_index_serialized": serialized_level_index,
            "level_index": effective_level_index,
            "draw_fields_present": [f for f in tracked if f in props],
            "draw_fields_omitted": missing,
            "effective_draw": {
                "soul_drop_count": cdo_defaults["SoulDropCount"],
                "unique_soul_draw_rate": cdo_defaults["UniqueSoulDrawRate"],
                "soul_spot_candidates": list(cdo_defaults["SoulSpotCandidates"]),
            },
            "effective_source": "CDO ctor 0x144de6870 defaults (all draw fields omitted)",
        })
    return {
        "source_file": GAME_LEVELS_REL,
        "sha256": GAME_LEVELS_SHA256,
        "asset_count": len(assets),
        "tracked_fields": tracked,
        "fields_omitted_in_all_levels": True,
        "levels": rows,
    }


def build_spot_mapping(repo_root: Path, enum_entries: List[Dict[str, Any]],
                       checker: Checker) -> Dict[str, Any]:
    path = repo_root / SEARCH_MODE_REL
    doc = load_json_with_hash(path, SEARCH_MODE_SHA256, checker,
                              "cooked_search_mode_sha256", SEARCH_MODE_REL)

    interact_points = doc.get("interact_points", [])
    actors = doc.get("maps", {}).get("interact_object_map", {}).get("actors", [])
    checker.check_true(
        "catalog_interact_point_asset_count",
        len(interact_points) == EXPECTED_INTERACT_POINT_ASSETS,
        f"interact_points={len(interact_points)}",
    )
    checker.check_true(
        "catalog_map_actor_count",
        len(actors) == EXPECTED_MAP_ACTOR_TOTAL,
        f"actors={len(actors)}",
    )

    prefix = "EBCS_SearchModeInteractPointID::"
    by_short_asset: Dict[str, Dict[str, Any]] = {}
    for ip in interact_points:
        spot_id = ip.get("properties", {}).get("SpotID", "")
        if not spot_id.startswith(prefix):
            checker.errors.append(f"unexpected interact point SpotID {spot_id!r}")
            continue
        short = spot_id[len(prefix):]
        row = {
            "asset_name": ip.get("primary_export"),
            "package": ip.get("package"),
            "spot_short": ip.get("spot_short"),
            "script": ip.get("script"),
        }
        if ip.get("spot_short") != short:
            checker.errors.append(
                f"interact point {short} spot_short={ip.get('spot_short')!r}")
        by_short_asset[short] = row

    by_short_actor: Dict[str, Dict[str, Any]] = {}
    actor_total = len(actors)
    for actor in actors:
        spot_id = actor.get("spot_id")
        if not spot_id:
            continue
        if not spot_id.startswith(prefix):
            checker.errors.append(f"unexpected actor spot_id {spot_id!r}")
            continue
        short = spot_id[len(prefix):]
        if actor.get("spot_short") != short:
            checker.errors.append(
                f"actor {short} spot_short={actor.get('spot_short')!r}")
        by_short_actor[short] = {
            "actor_name": actor.get("name"),
            "actor_class": actor.get("class"),
            "spot_short": actor.get("spot_short"),
            "interact_point_asset": actor.get("interact_point_asset"),
        }
    checker.check_true(
        "catalog_map_actors_with_spot_count",
        len(by_short_actor) == EXPECTED_MAP_ACTOR_WITH_SPOT,
        f"actors_with_spot={len(by_short_actor)}",
    )

    mapped_rows: List[Dict[str, Any]] = []
    no_spot_values: List[int] = []
    asset_count = 0
    for entry in enum_entries:
        name = entry["name"]
        value = entry["value"]
        asset = by_short_asset.get(name)
        actor = by_short_actor.get(name)
        # spot_short is the cooked map actor spot_short only. Asset-only
        # interact points (FamRoomDocuments, FamRoomMemo) have no placed actor
        # and therefore stay spot_short=None while still reporting their asset.
        spot_short = actor["spot_short"] if actor is not None else None
        if actor is not None and asset is not None:
            if actor["spot_short"] != asset["spot_short"]:
                checker.errors.append(
                    f"spot_short mismatch for {name}: actor={actor['spot_short']!r} "
                    f"asset={asset['spot_short']!r}")
        if asset is not None:
            asset_count += 1
        if spot_short is None:
            no_spot_values.append(value)
        row = {
            "value": value,
            "name": name,
            "full_name": entry["full_name"],
            "spot_short": spot_short,
            "spot_short_source": "map_actor" if actor is not None else None,
            "has_map_actor": actor is not None,
            "map_actor_name": actor["actor_name"] if actor else None,
            "has_interact_point_asset": asset is not None,
            "interact_point_asset": asset["package"] if asset else None,
            "interact_point_asset_name": asset["asset_name"] if asset else None,
        }
        mapped_rows.append(row)

    mapped_count = sum(1 for r in mapped_rows if r["spot_short"] is not None)
    checker.check_true(
        "enum_spot_short_mapped_count",
        mapped_count == EXPECTED_ENUM_SPOT_SHORT,
        f"mapped={mapped_count} expected={EXPECTED_ENUM_SPOT_SHORT}",
    )
    checker.check_true(
        "enum_interact_point_asset_count",
        asset_count == EXPECTED_ENUM_WITH_ASSET,
        f"assets={asset_count} expected={EXPECTED_ENUM_WITH_ASSET}",
    )
    checker.check_true(
        "enum_spot_short_unmapped_nonzero_values",
        no_spot_values == [0] + EXPECTED_NO_SPOT_VALUES,
        f"no_spot_values={no_spot_values} expected={[0] + EXPECTED_NO_SPOT_VALUES}",
    )
    for value in (8, 7, 3, 9, 12, 6):
        row = mapped_rows[value]
        checker.check_true(
            f"placement_mapping_{value}",
            row["spot_short"] == row["name"],
            f"{value}->{row['name']}->{row['spot_short']}",
        )
    return {
        "source_file": SEARCH_MODE_REL,
        "sha256": SEARCH_MODE_SHA256,
        "interact_point_asset_count": len(by_short_asset),
        "map_actor_total": actor_total,
        "map_actor_with_spot_count": len(by_short_actor),
        "enum_spot_short_count": mapped_count,
        "enum_with_interact_point_asset_count": asset_count,
        "enum_without_spot_nonzero": EXPECTED_NO_SPOT_VALUES,
        "enum_without_spot_including_none": [0] + EXPECTED_NO_SPOT_VALUES,
        "default_candidates_resolved": [
            {
                "byte": value,
                "name": mapped_rows[value]["name"],
                "spot_short": mapped_rows[value]["spot_short"],
                "has_map_actor": mapped_rows[value]["has_map_actor"],
                "interact_point_asset": mapped_rows[value]["interact_point_asset"],
            }
            for value in (8, 7, 3, 9)
        ],
        "placement_mapping_requested": {
            str(value): {
                "name": mapped_rows[value]["name"],
                "full_name": mapped_rows[value]["full_name"],
                "spot_short": mapped_rows[value]["spot_short"],
                "has_map_actor": mapped_rows[value]["has_map_actor"],
                "interact_point_asset": mapped_rows[value]["interact_point_asset"],
            }
            for value in (8, 7, 3, 9, 12, 6)
        },
        "entries": mapped_rows,
    }


def build_report(exe_path: Path, repo_root: Path) -> Dict[str, Any]:
    if not exe_path.is_file():
        raise ProbeError(f"missing original exe: {exe_path}")
    data = exe_path.read_bytes()
    checker = Checker()
    sha = hashlib.sha256(data).hexdigest()
    checker.check_true(
        "exe_size_sha256",
        len(data) == EXE_SIZE and sha == EXE_SHA256,
        f"size={len(data)} sha256={sha}",
    )
    pe = PEImage(data)
    checker.check_true(
        "exe_image_base",
        pe.image_base == IMAGE_BASE,
        f"image_base=0x{pe.image_base:x}",
    )

    enum_table = check_enum(pe, checker)
    reflection = check_reflection_properties(pe, checker)
    cdo_ctor = check_cdo_ctor(pe, checker)
    get_level_data = check_get_level_data(pe, checker)
    draw_reads = check_draw_reads(pe, checker)
    cooked_levels = build_cooked_levels(repo_root, checker, cdo_ctor["defaults"])
    spot_mapping = build_spot_mapping(
        repo_root, enum_table["entries"], checker)

    # Attach the cooked spot mapping to the enum table entries too.
    spot_rows = spot_mapping["entries"]
    for entry, spot in zip(enum_table["entries"], spot_rows):
        assert entry["value"] == spot["value"] and entry["name"] == spot["name"]
        entry["spot_short"] = spot["spot_short"]
        entry["spot_short_source"] = spot["spot_short_source"]
        entry["has_map_actor"] = spot["has_map_actor"]
        entry["has_interact_point_asset"] = spot["has_interact_point_asset"]
        entry["interact_point_asset"] = spot["interact_point_asset"]

    ok = not checker.errors
    report: Dict[str, Any] = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generator": GENERATOR,
        "source_of_truth": (
            "original UE 5.8 shipping executable static bytes + cooked repo "
            "asset exports (game_levels.json, search_mode.json)"
        ),
        "exe": {
            "basename": exe_path.name,
            "size": len(data),
            "sha256": sha,
            "image_base": f"0x{pe.image_base:x}",
        },
        "checks": {
            "all_ok": ok,
            "total": len(checker.entries),
            "passed": sum(1 for e in checker.entries if e.get("ok")),
            "errors": checker.errors,
            "entries": checker.entries,
        },
        "counts": {
            "enum_values": enum_table["count"],
            "enum_with_spot_short": spot_mapping["enum_spot_short_count"],
            "interact_point_assets": spot_mapping["interact_point_asset_count"],
            "map_actors_with_spot": spot_mapping["map_actor_with_spot_count"],
            "cooked_game_levels": cooked_levels["asset_count"],
            "reflection_properties_checked": len(reflection),
            "static_anchors": len(checker.entries),
        },
        "recovered_level_data": {
            "asset_class": "BCS_GameLevelDataAsset",
            "field_offsets": {
                "LevelIndex": 0x28,
                "SoulDropCount": 0x58,
                "UniqueSoulDrawRate": 0x5C,
                "SoulSpotCandidates_ptr": 0x60,
                "SoulSpotCandidates_count": 0x68,
            },
            "cdo_defaults": {
                "SoulDropCount": 3,
                "UniqueSoulDrawRate": 80,
                "SoulSpotCandidates": [8, 7, 3, 9],
            },
            "effective_per_cooked_level": [
                {
                    "level_index": i,
                    "asset_name": f"DA_GameLevel_{i:02d}",
                    "soul_drop_count": 3,
                    "unique_soul_draw_rate": 80,
                    "soul_spot_candidates": [8, 7, 3, 9],
                }
                for i in range(1, 6)
            ],
            "get_level_data": get_level_data,
        },
        "cdo_constructor": cdo_ctor,
        "reflection_properties": reflection,
        "draw_field_reads": draw_reads,
        "enum_table": enum_table,
        "cooked_levels": cooked_levels,
        "spot_mapping": spot_mapping,
        "limitations": [
            "Static byte/disassembly evidence only; no live UE object instance was executed for this slice.",
            "Cooked DA_GameLevel_01..05 omit all three draw fields; effective values rely on standard UE archetype/CDO default semantics backed by the CDO ctor initializers and draw disasm reads.",
            "The 3 enum values without a cooked spot (0 None, 1 BarEntrance, 33 ToiletPaintingDoorSide) remain absent; callers must not invent spot targets.",
        ],
    }
    if not ok:
        raise ProbeCheckFailed(report)
    return report


class ProbeCheckFailed(RuntimeError):
    def __init__(self, report: Dict[str, Any]) -> None:
        super().__init__("static checks failed")
        self.report = report


def serialize(report: Dict[str, Any]) -> str:
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT)
    parser.add_argument("--out", type=Path, default=None,
                        help=f"output path (default <repo>/{DEFAULT_OUT})")
    parser.add_argument("--check", action="store_true",
                        help="compare generated report with existing --out "
                             "instead of writing it")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    out_path = args.out or (args.repo_root / DEFAULT_OUT)
    if not args.exe.is_file():
        print(f"p16 agent-39 probe: missing exe {args.exe}", file=sys.stderr)
        return 2
    try:
        report = build_report(args.exe, args.repo_root)
    except ProbeCheckFailed as exc:
        if not args.quiet:
            for err in exc.report["checks"]["errors"]:
                print(f"FAIL: {err}", file=sys.stderr)
            print(
                f"p16 agent-39 probe: {exc.report['checks']['passed']}/"
                f"{exc.report['checks']['total']} checks passed",
                file=sys.stderr,
            )
        if out_path.exists() and args.check:
            print(f"evidence mismatch: {out_path}", file=sys.stderr)
        return 1
    except ProbeError as exc:
        print(f"p16 agent-39 probe: {exc}", file=sys.stderr)
        return 2

    text = serialize(report)
    if args.check:
        if not out_path.is_file():
            print(f"p16 agent-39 probe: missing evidence {out_path}",
                  file=sys.stderr)
            return 2
        existing = out_path.read_text(encoding="utf-8")
        if existing != text:
            print(f"p16 agent-39 probe: evidence mismatch {out_path}",
                  file=sys.stderr)
            return 1
        if not args.quiet:
            print(
                f"p16 agent-39 probe: OK {report['checks']['passed']}/"
                f"{report['checks']['total']} checks; evidence matches {out_path}"
            )
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    if not args.quiet:
        print(
            f"p16 agent-39 probe: OK {report['checks']['passed']}/"
            f"{report['checks']['total']} checks; wrote {out_path} "
            f"({len(text.encode('utf-8'))} bytes, sha256="
            f"{hashlib.sha256(text.encode('utf-8')).hexdigest()})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
