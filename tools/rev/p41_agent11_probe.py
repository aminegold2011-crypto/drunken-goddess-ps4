#!/usr/bin/env python3
"""p41 / agent-11 raw-PE probe for the SearchMode/Soul outer runtime glue slice.

This is an independent probe (pefile + capstone, no imports from other helper
tools) over the shipping Windows exe.  It verifies:

  * SearchModeSubsystem::HandleSoulAcquired   impl 0x144e1a700 (wrapper 0x144d22950)
  * SearchModeSubsystem::RefreshSoulInteractPoints impl 0x144e1cf00 (wrapper 0x144d26590)
  * BCS_SoulSubsystem::HandleSearchStarted    impl 0x144e2e4e0 (wrapper 0x144d22860)
  * BCS_SoulSubsystem::GetSearchAssignments    impl 0x144e2de00 (wrapper 0x144d20bb0)
  * BCS_SoulSubsystem::ClearSearchAssignments  impl 0x144e2a9b0 -> 0x144e2a9c0
    (wrapper 0x144d1d5d0)
  * BCS_SoulSubsystem::FindSoulByID / LookupSoulData 0x144e2d440
    (wrapper 0x144d1e090) and lazy source-map rebuild 0x144e29da0
  * supporting leaf helpers 0x144e2a800, 0x144e343c0, 0x144e2ee00,
    0x144e1a3c0, 0x144e1a2a0, DemoBuild 0x144480680.

Usage:
    python tools/rev/p41_agent11_probe.py ^
        --exe C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe ^
        --emit analysis/rev/p41_agent11_bytefacts.json --check

The shipping exe is never committed.  Emitted JSON contains only hashes, VAs,
instruction mnemonics/operands and a few byte excerpts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
    import capstone
    from capstone import x86 as cs_x86
except Exception as exc:  # pragma: no cover - dependency guard
    sys.stderr.write(
        "p41_agent11_probe requires pefile and capstone (pip install pefile capstone): %s\n" % exc
    )
    raise SystemExit(2)

MASK64 = (1 << 64) - 1
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def sha256_hex(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def norm(s: str) -> str:
    return " ".join(s.replace(" + ", "+").split())


class PEImage:
    """Minimal raw-PE reader with chained-unwind-aware function extents."""

    def __init__(self, path: str):
        self.path = str(path)
        self.data = Path(path).read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=False)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.size = len(self.data)
        self.sha256 = sha256_hex(self.data)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            va = self.base + int(s.VirtualAddress)
            span = max(int(s.Misc_VirtualSize), int(s.SizeOfRawData))
            self.sections.append(
                {
                    "name": name,
                    "va": va,
                    "end": va + span,
                    "raw": int(s.PointerToRawData),
                    "raw_size": int(s.SizeOfRawData),
                    "exec": bool(int(s.Characteristics) & 0x20000000),
                }
            )
        self.section_by_name = {s["name"]: s for s in self.sections}
        self.section_starts = sorted(self.sections, key=lambda x: x["va"])
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.pdata = []
        self.pdata_begins = []
        self._pdata_index_by_begin = {}
        self._load_pdata()
        self._decode_cache = {}

    def _load_pdata(self):
        sec = self.section_by_name.get(".pdata")
        if not sec:
            return
        raw = self.data[sec["raw"] : sec["raw"] + sec["raw_size"]]
        entries = []
        for i in range(0, len(raw) - 11, 12):
            b, e, u = struct.unpack_from("<III", raw, i)
            if not (b or e):
                continue
            unwind = self.base + u
            flags = 0
            if u:
                try:
                    flags = (self.read(unwind, 1)[0] >> 3) & 7
                except Exception:
                    flags = 0
            entries.append(
                {"begin": self.base + b, "end": self.base + e, "unwind": unwind, "flags": flags}
            )
        entries.sort(key=lambda x: (x["begin"], x["end"]))
        self.pdata = entries
        self.pdata_begins = sorted({x["begin"] for x in entries})
        for idx, ent in enumerate(entries):
            self._pdata_index_by_begin.setdefault(ent["begin"], idx)

    def offset(self, va: int) -> int:
        for s in self.section_starts:
            if s["va"] <= va < s["end"]:
                delta = va - s["va"]
                if delta < s["raw_size"]:
                    return s["raw"] + delta
                raise ValueError("VA 0x%x is in uninitialized tail of %s" % (va, s["name"]))
        raise ValueError("VA 0x%x not mapped" % va)

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        return self.data[off : off + n]

    def true_extent(self, va: int):
        """Follow .pdata chained unwind fragments (UNW_FLAG_CHAININFO=4)."""
        idx = self._pdata_index_by_begin.get(va)
        if idx is None:
            return None
        end = self.pdata[idx]["end"]
        j = idx + 1
        while j < len(self.pdata):
            nb, ne, nf = self.pdata[j]["begin"], self.pdata[j]["end"], self.pdata[j]["flags"]
            if nb <= end and (nf & 4):
                end = max(end, ne)
                j += 1
            elif nb <= end and ne <= end:
                j += 1
            else:
                break
        return end

    def _decode(self, va: int, max_bytes: int = 0x6000):
        key = (va, max_bytes)
        if key in self._decode_cache:
            return self._decode_cache[key]
        te = self.true_extent(va)
        if te is not None:
            end = min(te, va + max_bytes)
            raw = self.read(va, end - va)
            insns = list(self.md.disasm(raw, va))
            result = (insns, (va, end))
        else:
            raw = self.read(va, min(max_bytes, 0x800))
            insns = []
            for ins in self.md.disasm(raw, va):
                if ins.mnemonic == "int3":
                    break
                insns.append(ins)
            end = insns[-1].address + insns[-1].size if insns else va
            result = (insns, (va, end))
        self._decode_cache[key] = result
        return result

    def branches(self, va: int, max_bytes: int = 0x6000):
        insns, (start, end) = self._decode(va, max_bytes)
        out = []
        for ins in insns:
            if ins.mnemonic in ("call", "jmp") and len(ins.operands) == 1:
                op = ins.operands[0]
                if op.type == cs_x86.X86_OP_IMM:
                    tgt = int(op.imm) & MASK64
                    out.append(
                        {
                            "insn_va": int(ins.address),
                            "mnemonic": ins.mnemonic,
                            "target": tgt,
                            "internal": start <= tgt < end,
                        }
                    )
        return out

    def insn_at(self, va: int):
        try:
            ins = next(self.md.disasm(self.read(va, 15), va), None)
        except Exception:
            return None
        if ins is None or ins.address != va:
            return None
        return ins

    def rip_target(self, ins):
        if ins is None:
            return None
        for op in ins.operands:
            if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
                return (int(ins.address) + int(ins.size) + int(op.mem.disp)) & MASK64
        return None



FUNCTIONS = [
    # key, label, va, kind
    ("searchmode_HandleSoulAcquired_impl", "BCS_SearchModeSubsystem::HandleSoulAcquired impl", 0x144E1A700, "impl"),
    ("searchmode_HandleSoulAcquired_wrapper", "HandleSoulAcquired Blueprint thunk", 0x144D22950, "wrapper"),
    ("searchmode_RefreshSoulInteractPoints_impl", "BCS_SearchModeSubsystem::RefreshSoulInteractPoints impl", 0x144E1CF00, "impl"),
    ("searchmode_RefreshSoulInteractPoints_wrapper", "RefreshSoulInteractPoints Blueprint thunk", 0x144D26590, "wrapper"),
    ("soul_HandleSearchStarted_impl", "BCS_SoulSubsystem::HandleSearchStarted impl", 0x144E2E4E0, "impl"),
    ("soul_HandleSearchStarted_wrapper", "HandleSearchStarted Blueprint thunk", 0x144D22860, "wrapper"),
    ("soul_GetSearchAssignments_impl", "BCS_SoulSubsystem::GetSearchAssignments impl", 0x144E2DE00, "impl"),
    ("soul_GetSearchAssignments_wrapper", "GetSearchAssignments Blueprint thunk", 0x144D20BB0, "wrapper"),
    ("soul_ClearSearchAssignments_thunk", "ClearSearchAssignments impl jump thunk", 0x144E2A9B0, "thunk"),
    ("soul_ClearSearchAssignments_body", "ClearSearchAssignments real body", 0x144E2A9C0, "impl"),
    ("soul_ClearSearchAssignments_wrapper", "ClearSearchAssignments Blueprint thunk", 0x144D1D5D0, "wrapper"),
    ("soul_FindSoulByID_impl", "BCS_SoulSubsystem::FindSoulByID / LookupSoulData impl", 0x144E2D440, "impl"),
    ("soul_FindSoulByID_wrapper", "FindSoulByID Blueprint thunk", 0x144D1E090, "wrapper"),
    ("helper_RebuildSoulDataMaps", "Soul source-map rebuild helper (soul+0x320 / soul+0x370)", 0x144E29DA0, "helper"),
    # supporting helpers
    ("helper_get_soul_subsystem", "SearchMode helper getter 0x144e1a3c0", 0x144E1A3C0, "helper"),
    ("helper_get_progress_144e1a2a0", "SearchMode helper 0x144e1a2a0", 0x144E1A2A0, "helper"),
    ("helper_SoulAvailableGate", "Soul availability gate helper 0x144e2a800", 0x144E2A800, "helper"),
    ("helper_EraseAssignedSoul", "Soul assignment map erase helper 0x144e343c0", 0x144E343C0, "helper"),
    ("helper_MakeInteractPointData", "BCS_SoulSubsystem::MakeInteractPointData impl", 0x144E2EE00, "impl"),
    ("helper_DemoBuild_stub", "DemoBuild stub (xor al,al; ret; int3)", 0x144480680, "helper"),
]


# (name, va, mnemonic, op_str) exactly as decoded by capstone from the shipping exe.
ANCHORS = [
    ("HSA_null_check", 0x144E1A710, "test", "rdx, rdx"),
    ("HSA_get_soul", 0x144E1A71E, "call", "0x144e1a3c0"),
    ("HSA_count", 0x144E1A72B, "movsxd", "rdx, dword ptr [rbp + 0xd8]"),
    ("HSA_flag_check", 0x144E1A750, "cmp", "byte ptr [rbx + 0x10], 0"),
    ("HSA_id_load", 0x144E1A756, "mov", "rax, qword ptr [rsi + 0x34]"),
    ("HSA_id_cmp", 0x144E1A75A, "cmp", "qword ptr [rbx + 8], rax"),
    ("HSA_weak_resolve", 0x144E1A763, "call", "0x141504aa0"),
    ("HSA_slot_byte", 0x144E1A77F, "movzx", "edx, byte ptr [rax + 0x2a8]"),
    ("HSA_erase_call", 0x144E1A786, "call", "0x144e343c0"),
    ("HSA_tail_refresh", 0x144E1A7A7, "jmp", "0x144e1cf00"),
    ("RSIP_count_guard", 0x144E1CF09, "cmp", "dword ptr [rcx + 0xd8], 0"),
    ("RSIP_get_soul", 0x144E1CF21, "call", "0x144e1a3c0"),
    ("RSIP_flag_check", 0x144E1CF92, "cmp", "byte ptr [rdi + 8], r15b"),
    ("RSIP_active_bit", 0x144E1CF9C, "test", "byte ptr [rax + 0x5d], 1"),
    ("RSIP_entry_id", 0x144E1CFA6, "mov", "rdx, qword ptr [rdi]"),
    ("RSIP_display_array", 0x144E1CFA9, "lea", "rbx, [rax + 0x378]"),
    ("RSIP_eligible_call", 0x144E1CFB3, "call", "0x144e2a800"),
    ("RSIP_clear_count", 0x144E1CFCE, "mov", "dword ptr [rbx + 8], r15d"),
    ("RSIP_clear_helper", 0x144E1CFF1, "call", "0x1411400d0"),
    ("RSIP_count_eq1", 0x144E1CFFB, "cmp", "ecx, 1"),
    ("RSIP_existing_id", 0x144E1D040, "mov", "rax, qword ptr [rdi]"),
    ("RSIP_existing_obj_id", 0x144E1D043, "cmp", "qword ptr [rsi + 0x60], rax"),
    ("RSIP_source_lookup", 0x144E1D04F, "call", "0x144e2d440"),
    ("RSIP_make_data", 0x144E1D064, "call", "0x144e2ee00"),
    ("RSIP_out_array", 0x144E1D069, "lea", "rsi, [rax + 0x88]"),
    ("RSIP_move_ptr", 0x144E1D085, "mov", "qword ptr [rbx], rax"),
    ("RSIP_destroy_tmp", 0x144E1D0A0, "call", "0x144d12a60"),
    ("RSIP_stride", 0x144E1D0A5, "add", "rdi, 0x14"),
    ("GATE_lookup", 0x144E2A810, "call", "0x144e2d440"),
    ("GATE_enabled", 0x144E2A81A, "cmp", "byte ptr [rax + 0x30], 0"),
    ("GATE_reacquire", 0x144E2A820, "cmp", "byte ptr [rax + 0x3c], 1"),
    ("GATE_count_lookup", 0x144E2A82D, "call", "0x1418274d0"),
    ("GATE_count_load", 0x144E2A837, "mov", "eax, dword ptr [rax]"),
    ("GATE_count_pos", 0x144E2A840, "test", "eax, eax"),
    ("ERASE_value_cmp", 0x144E343F1, "cmp", "qword ptr [rax], rbx"),
    ("ERASE_key_cmp", 0x144E34437, "cmp", "byte ptr [r10 + rcx*4], sil"),
    ("ERASE_unlink_write", 0x144E34493, "mov", "dword ptr [rcx], eax"),
    ("ERASE_free_call", 0x144E34498, "call", "0x141210590"),
    ("HSS_progress_call", 0x144E2E573, "call", "0x144e2dc40"),
    ("HSS_gamelevel_call", 0x144E2E590, "call", "0x144e0a880"),
    ("HSS_stage_match", 0x144E2E5D0, "cmp", "dword ptr [r14 - 8], r13d"),
    ("HSS_demobuild", 0x144E2E5FE, "call", "0x144480680"),
    ("HSS_key_class", 0x144E2E63D, "call", "0x144d053b0"),
    ("HSS_keyid_load", 0x144E2E660, "mov", "rdx, qword ptr [rdi + 0x2c]"),
    ("HSS_owned_scan", 0x144E2E696, "cmp", "qword ptr [rax], rdx"),
    ("HSS_grant_call", 0x144E2E6A7, "call", "0x144e2e240"),
    ("HSS_build_call", 0x144E2E762, "call", "0x144e2a3f0"),
    ("GSA_count_calc", 0x144E2DE28, "mov", "r8d, dword ptr [rcx + 0x148]"),
    ("GSA_holes_sub", 0x144E2DE2F, "sub", "r8d, dword ptr [rcx + 0x174]"),
    ("GSA_map_base", 0x144E2DE67, "lea", "r12, [rsi + 0x140]"),
    ("GSA_elem_stride", 0x144E2DFD4, "lea", "rcx, [rax + rax*4]"),
    ("GSA_key_load", 0x144E2E017, "movzx", "eax, byte ptr [rsi]"),
    ("GSA_value_load", 0x144E2E020, "mov", "rax, qword ptr [rsi + 4]"),
    ("GSA_value_store", 0x144E2E024, "mov", "qword ptr [rbx + 4], rax"),
    ("CSA_thunk", 0x144E2A9B0, "jmp", "0x144e2a9c0"),
    ("CSA_map_base", 0x144E2A9D7, "lea", "rbx, [rcx + 0x140]"),
    ("CSA_bucket_check", 0x144E2A9E1, "cmp", "dword ptr [rbx + 0x48], 1"),
    ("CSA_map_clear_call", 0x144E2A9ED, "call", "0x144c6a610"),
    ("CSA_extra_ptr", 0x144E2AA63, "mov", "rsi, qword ptr [r13 + 0x190]"),
    ("CSA_cleanup_call", 0x144E2AA9D, "call", "0x144e319c0"),
    ("CSA_tail", 0x144E2B03D, "jmp", "0x1414d0a20"),
    ("LOOKUP_flag3c0", 0x144E2D444, "cmp", "byte ptr [rcx + 0x3c0], 0"),
    ("LOOKUP_load_c3c1", 0x144E2D462, "movzx", "edi, byte ptr [rcx + 0x3c1]"),
    ("LOOKUP_demobuild", 0x144E2D469, "call", "0x144480680"),
    ("LOOKUP_cmp_dil_al", 0x144E2D46E, "cmp", "dil, al"),
    ("LOOKUP_rebuild_call", 0x144E2D47B, "call", "0x144e29da0"),
    ("LOOKUP_map_base", 0x144E2D480, "lea", "rcx, [rsi + 0x320]"),
    ("LOOKUP_map_find_call", 0x144E2D48A, "call", "0x144c67fe0"),
    ("LOOKUP_deref_slot", 0x144E2D49E, "mov", "rax, qword ptr [rax]"),
    ("REBUILD_set_c3c0", 0x144E29DCA, "mov", "byte ptr [rcx + 0x3c0], 1"),
    ("REBUILD_demobuild", 0x144E29DD1, "call", "0x144480680"),
    ("REBUILD_map1_base", 0x144E29DD6, "lea", "rdi, [rsi + 0x320]"),
    ("REBUILD_store_c3c1", 0x144E29DDD, "mov", "byte ptr [rsi + 0x3c1], al"),
    ("REBUILD_map1_hash_cmp", 0x144E29DE3, "cmp", "dword ptr [rdi + 0x48], 1"),
    ("REBUILD_map1_reset_call", 0x144E29DEE, "call", "0x144c6a820"),
    ("REBUILD_map1_reserve_call", 0x144E29E21, "call", "0x1411400d0"),
    ("REBUILD_map1_firstfree_set", 0x144E29E2A, "mov", "dword ptr [rdi + 0x30], 0xffffffff"),
    ("REBUILD_map1_bitarr_call", 0x144E29E50, "call", "0x141151160"),
    ("REBUILD_map1_after_call", 0x144E29E63, "call", "0x144aff590"),
    ("REBUILD_map2_base", 0x144E29E68, "add", "rsi, 0x370"),
    ("REBUILD_map2_reset_call", 0x144E29E7A, "call", "0x144c6a820"),
    ("REBUILD_map2_reserve_call", 0x144E29EAA, "call", "0x1411400d0"),
    ("REBUILD_map2_bitarr_call", 0x144E29ED9, "call", "0x141151160"),
    ("REBUILD_map2_after_call", 0x144E29EEC, "call", "0x144aff590"),
    ("REBUILD_enum_setup_call", 0x144E29EFC, "call", "0x141304350"),
    ("REBUILD_enum_52a0_call", 0x144E29F04, "call", "0x1412e52a0"),
    ("REBUILD_enum_66a0_call", 0x144E29F0F, "call", "0x1412e66a0"),
    ("REBUILD_class_soul_call", 0x144E29F36, "call", "0x144d063e0"),
    ("REBUILD_insert_soul_call", 0x144E2A0FE, "call", "0x144e27c80"),
    ("REBUILD_class_key_call", 0x144E2A192, "call", "0x144d053b0"),
    ("REBUILD_insert_key_call", 0x144E2A34C, "call", "0x144e27c80"),
    ("REBUILD_final_cleanup_call", 0x144E2A3A3, "call", "0x144aff590"),
    ("REBUILD_free_array_call", 0x144E2A3C0, "call", "0x1411c4430"),
    ("REBUILD_ret", 0x144E2A3EA, "ret", ""),
    ("DEMO_stub", 0x144480680, "xor", "al, al"),
]


# Direct call/jmp edges that define the recovered control-flow contract.
EDGE_SPECS = [
    # (label, owning function va, branch insn va, mnemonic, target va)
    ("HSA_get_soul", 0x144E1A700, 0x144E1A71E, "call", 0x144E1A3C0),
    ("HSA_weak_resolve", 0x144E1A700, 0x144E1A763, "call", 0x141504AA0),
    ("HSA_erase", 0x144E1A700, 0x144E1A786, "call", 0x144E343C0),
    ("HSA_tail_refresh", 0x144E1A700, 0x144E1A7A7, "jmp", 0x144E1CF00),
    ("RSIP_get_soul", 0x144E1CF00, 0x144E1CF21, "call", 0x144E1A3C0),
    ("RSIP_weak_resolve", 0x144E1CF00, 0x144E1CF84, "call", 0x141504AA0),
    ("RSIP_gate", 0x144E1CF00, 0x144E1CFB3, "call", 0x144E2A800),
    ("RSIP_clear_helper", 0x144E1CF00, 0x144E1CFF1, "call", 0x1411400D0),
    ("RSIP_class_default", 0x144E1CF00, 0x144E1D00D, "call", 0x144D00740),
    ("RSIP_source_lookup", 0x144E1CF00, 0x144E1D04F, "call", 0x144E2D440),
    ("RSIP_make_data", 0x144E1CF00, 0x144E1D064, "call", 0x144E2EE00),
    ("RSIP_free_old", 0x144E1CF00, 0x144E1D07D, "call", 0x1411C4430),
    ("RSIP_destroy_tmp", 0x144E1CF00, 0x144E1D0A0, "call", 0x144D12A60),
    ("GATE_data_lookup", 0x144E2A800, 0x144E2A810, "call", 0x144E2D440),
    ("GATE_count_lookup", 0x144E2A800, 0x144E2A82D, "call", 0x1418274D0),
    ("ERASE_map_lookup", 0x144E343C0, 0x144E343E3, "call", 0x144E2CF60),
    ("ERASE_remove", 0x144E343C0, 0x144E34498, "call", 0x141210590),
    ("HSS_progress", 0x144E2E4E0, 0x144E2E573, "call", 0x144E2DC40),
    ("HSS_gamelevel", 0x144E2E4E0, 0x144E2E590, "call", 0x144E0A880),
    ("HSS_demobuild", 0x144E2E4E0, 0x144E2E5FE, "call", 0x144480680),
    ("HSS_key_class", 0x144E2E4E0, 0x144E2E63D, "call", 0x144D053B0),
    ("HSS_grant", 0x144E2E4E0, 0x144E2E6A7, "call", 0x144E2E240),
    ("HSS_build", 0x144E2E4E0, 0x144E2E762, "call", 0x144E2A3F0),
    ("CSA_map_clear", 0x144E2A9C0, 0x144E2A9ED, "call", 0x144C6A610),
    ("CSA_cleanup", 0x144E2A9C0, 0x144E2AA9D, "call", 0x144E319C0),
    ("CSA_tail", 0x144E2A9C0, 0x144E2B03D, "jmp", 0x1414D0A20),
    ("LOOKUP_demobuild", 0x144E2D440, 0x144E2D469, "call", 0x144480680),
    ("LOOKUP_rebuild", 0x144E2D440, 0x144E2D47B, "call", 0x144E29DA0),
    ("LOOKUP_map_find", 0x144E2D440, 0x144E2D48A, "call", 0x144C67FE0),
    ("REBUILD_demobuild", 0x144E29DA0, 0x144E29DD1, "call", 0x144480680),
    ("REBUILD_map1_reset", 0x144E29DA0, 0x144E29DEE, "call", 0x144C6A820),
    ("REBUILD_map1_reserve", 0x144E29DA0, 0x144E29E21, "call", 0x1411400D0),
    ("REBUILD_map1_bitarr", 0x144E29DA0, 0x144E29E50, "call", 0x141151160),
    ("REBUILD_map1_after", 0x144E29DA0, 0x144E29E63, "call", 0x144AFF590),
    ("REBUILD_map2_reset", 0x144E29DA0, 0x144E29E7A, "call", 0x144C6A820),
    ("REBUILD_map2_reserve", 0x144E29DA0, 0x144E29EAA, "call", 0x1411400D0),
    ("REBUILD_map2_bitarr", 0x144E29DA0, 0x144E29ED9, "call", 0x141151160),
    ("REBUILD_map2_after", 0x144E29DA0, 0x144E29EEC, "call", 0x144AFF590),
    ("REBUILD_enum_setup", 0x144E29DA0, 0x144E29EFC, "call", 0x141304350),
    ("REBUILD_enum_52a0", 0x144E29DA0, 0x144E29F04, "call", 0x1412E52A0),
    ("REBUILD_enum_66a0", 0x144E29DA0, 0x144E29F0F, "call", 0x1412E66A0),
    ("REBUILD_class_soul", 0x144E29DA0, 0x144E29F36, "call", 0x144D063E0),
    ("REBUILD_add_soul", 0x144E29DA0, 0x144E2A0FE, "call", 0x144E27C80),
    ("REBUILD_class_key", 0x144E29DA0, 0x144E2A192, "call", 0x144D053B0),
    ("REBUILD_add_key", 0x144E29DA0, 0x144E2A34C, "call", 0x144E27C80),
    ("REBUILD_cleanup_1414ed2a0", 0x144E29DA0, 0x144E2A134, "call", 0x1414ED2A0),
    ("REBUILD_cleanup_144e28e90", 0x144E29DA0, 0x144E2A150, "call", 0x144E28E90),
    ("REBUILD_cleanup_144aff590", 0x144E29DA0, 0x144E2A158, "call", 0x144AFF590),
    ("REBUILD_cleanup_14146b420", 0x144E29DA0, 0x144E2A166, "call", 0x14146B420),
    ("REBUILD_final_144aff590", 0x144E29DA0, 0x144E2A3A3, "call", 0x144AFF590),
    ("REBUILD_free_array", 0x144E29DA0, 0x144E2A3C0, "call", 0x1411C4430),
    # wrapper -> impl / thunk edges
    ("WRAP_HSA->impl", 0x144D22950, 0x144D229C0, "call", 0x144E1A700),
    ("WRAP_RSIP->impl", 0x144D26590, 0x144D265A5, "jmp", 0x144E1CF00),
    ("WRAP_HSS->impl", 0x144D22860, 0x144D228D2, "call", 0x144E2E4E0),
    ("WRAP_GSA->impl", 0x144D20BB0, 0x144D20BD5, "call", 0x144E2DE00),
    ("WRAP_CSA->thunk", 0x144D1D5D0, 0x144D1D5E5, "jmp", 0x144E2A9B0),
    ("THUNK_CSA->body", 0x144E2A9B0, 0x144E2A9B0, "jmp", 0x144E2A9C0),
    ("WRAP_FINDSOUL->impl", 0x144D1E090, 0x144D1E108, "call", 0x144E2D440),
]

RIP_SPECS = [
    ("REBUILD_gc_global_soul_map", 0x144E2A0C9, 0x1489189C0),
    ("REBUILD_gc_global_key_map", 0x144E2A317, 0x1489189C0),
]



def insn_sig(img: PEImage, va: int):
    ins = img.insn_at(va)
    if ins is None:
        return {"va": va, "ok": False, "error": "undecodable", "bytes": img.read(va, 8).hex()}
    return {
        "va": va,
        "ok": True,
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
        "normalized": norm(ins.mnemonic + " " + ins.op_str),
        "bytes": bytes(ins.bytes).hex(),
        "size": int(ins.size),
        "rip_target": img.rip_target(ins),
    }


def run_probe(exe_path: str) -> dict:
    img = PEImage(exe_path)
    checks = []

    def add(name, ok, detail=None):
        rec = {"name": name, "ok": bool(ok)}
        if detail is not None:
            rec["detail"] = detail
        checks.append(rec)
        return rec

    add("exe_size", img.size == EXPECTED_EXE_SIZE, {"actual": img.size, "expected": EXPECTED_EXE_SIZE})
    add("exe_sha256", img.sha256 == EXPECTED_EXE_SHA256, {"actual": img.sha256, "expected": EXPECTED_EXE_SHA256})

    functions = {}
    for key, label, va, kind in FUNCTIONS:
        te = img.true_extent(va)
        insns, (start, end) = img._decode(va, max_bytes=0x6000)
        body = img.read(va, end - va)
        branches = img.branches(va, max_bytes=0x6000)
        rec = {
            "label": label,
            "kind": kind,
            "va": va,
            "rva": va - img.base,
            "extent": te,
            "decoded_end": end,
            "decoded_size": end - va,
            "instruction_count": len(insns),
            "entry_sha256_32": sha256_hex(img.read(va, 32)),
            "body_sha256": sha256_hex(body),
            "branches": branches,
        }
        functions[key] = rec

    anchors = []
    for name, va, mn, op in ANCHORS:
        sig = insn_sig(img, va)
        ok = sig.get("ok", False) and sig["mnemonic"] == mn and norm(sig["op_str"]) == norm(op)
        rec = {
            "name": name,
            "ok": ok,
            "va": va,
            "expected": norm(mn + " " + op),
            "mnemonic": sig.get("mnemonic"),
            "op_str": sig.get("op_str"),
            "normalized": sig.get("normalized"),
            "bytes": sig.get("bytes"),
        }
        anchors.append(rec)
    add("anchor_instructions", all(a["ok"] for a in anchors), {"total": len(anchors), "passed": sum(a["ok"] for a in anchors)})

    edges = []
    for label, owner, site, mn, target in EDGE_SPECS:
        # decode the owner directly to avoid depending on shared decoded caches
        actual = None
        for b in img.branches(owner, max_bytes=0x6000):
            if b["insn_va"] == site and b["mnemonic"] == mn and b["target"] == target:
                actual = b
                break
        rec = {
            "name": label,
            "ok": actual is not None,
            "owner_va": owner,
            "site_va": site,
            "expected_mnemonic": mn,
            "expected_target": target,
            "actual": actual,
        }
        edges.append(rec)
    add("direct_edges", all(e["ok"] for e in edges), {"total": len(edges), "passed": sum(e["ok"] for e in edges)})

    rips = []
    for name, va, target in RIP_SPECS:
        sig = insn_sig(img, va)
        ok = sig.get("ok", False) and sig.get("rip_target") == target
        rips.append({"name": name, "ok": ok, "va": va, "expected_target": target, "actual_target": sig.get("rip_target")})
    add("rip_targets", all(r["ok"] for r in rips), {"total": len(rips), "passed": sum(r["ok"] for r in rips)})

    demo_bytes = img.read(0x144480680, 8).hex()
    add("demobuild_stub_bytes", demo_bytes.startswith("32c0c3cc"), {"first_8_bytes": demo_bytes, "expected_prefix": "32c0c3cc"})

    result = {
        "schema": "p41_agent11_bytefacts/v1",
        "task": "p41",
        "agent": "agent-11",
        "branch": "agent-11/help-p41",
        "source_of_truth": {
            "exe_name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "exe_size": img.size,
            "exe_sha256": img.sha256,
            "image_base": hex(img.base),
            "note": "shipping Windows UE5.8 build; exe is never committed",
        },
        "method": "self-contained PE/.pdata + capstone decode; exact anchors/edges verified against raw bytes",
        "functions": functions,
        "anchors": anchors,
        "edges": edges,
        "rip_targets": rips,
        "checks": checks,
        "counts": {
            "functions": len(functions),
            "anchors": len(anchors),
            "edges": len(edges),
            "rip_targets": len(rips),
            "checks": len(checks),
            "checks_passed": sum(c["ok"] for c in checks),
            "checks_failed": sum(not c["ok"] for c in checks),
        },
        "all_checks_passed": all(c["ok"] for c in checks),
    }
    return result


def functions_by_va(specs, img):
    # Kept only as a tiny convenience for debugging scripts; not used in probe.
    return {va: {"branches": img.branches(va, max_bytes=0x6000)} for _, _, va, _ in specs}


def print_summary(res: dict):
    c = res["counts"]
    print("p41 agent-11 probe: all_checks_passed=%s checks=%d passed=%d failed=%d" % (
        res["all_checks_passed"], c["checks"], c["checks_passed"], c["checks_failed"]))
    print("exe sha256=%s size=%d" % (res["source_of_truth"]["exe_sha256"], res["source_of_truth"]["exe_size"]))
    for key in (
        "searchmode_HandleSoulAcquired_impl",
        "searchmode_RefreshSoulInteractPoints_impl",
        "soul_HandleSearchStarted_impl",
        "soul_GetSearchAssignments_impl",
        "soul_ClearSearchAssignments_thunk",
        "soul_ClearSearchAssignments_body",
        "soul_FindSoulByID_impl",
        "helper_RebuildSoulDataMaps",
        "helper_SoulAvailableGate",
        "helper_EraseAssignedSoul",
    ):
        f = res["functions"][key]
        print("  %-48s va=0x%x insns=%-4d sha32=%s" % (
            key, f["va"], f["instruction_count"], f["entry_sha256_32"][:16]))
    if not res["all_checks_passed"]:
        for chk in res["checks"]:
            if not chk["ok"]:
                print("FAILED:", chk["name"], chk.get("detail"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--emit", default="analysis/rev/p41_agent11_bytefacts.json")
    ap.add_argument("--check", action="store_true", help="exit 1 if any raw-byte check fails")
    args = ap.parse_args(argv)
    res = run_probe(args.exe)
    out = Path(args.emit)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print_summary(res)
    print("wrote", out)
    if args.check and not res["all_checks_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
