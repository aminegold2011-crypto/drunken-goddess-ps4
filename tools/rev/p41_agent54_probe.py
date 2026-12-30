#!/usr/bin/env python3
"""p41 agent-54 helper: static verification of the
SearchModeSubsystem::HandleInteractPointRewardRejected reject chain.

Helper-only artifact for task p41 (search/collection dossier). It verifies,
against the original Windows UE 5.8 shipping executable only:

  * exe identity (sha256 / size / image base / .text range)
  * x64 pdata rows and real terminal code ranges of every function in the slice
  * exact instruction bytes / RIP-relative targets / direct call edges
  * vtable 0x14790c3e0 slot +0x2e8 -> 0x144af5f60 (byte gate at subsystem+0x58)
  * SearchModeSubsystem ctor/dtor vtable writes and map initialisation
  * SearchMode native function table slot 0x14791b398 -> wrapper 0x144d22580
  * UFUNCTION name + delegate-bind name strings
  * class getter strings for BCS_InteractPointDataAsset,
    BCS_RewardEffect_RunChobiScript, BCS_RewardEffect_AcquireSoul,
    BCS_InteractObjectReward and the DemoBuild false stub at 0x144480680

No original game bytes are copied into the repository. Nothing here is a
runtime or console test; dynamic behaviour is covered by
tools/rev/p41_agent54_emu.py.

Usage:
  python tools/rev/p41_agent54_probe.py
  python tools/rev/p41_agent54_probe.py --out analysis/rev/p41_agent54_findings.json
  python tools/rev/p41_agent54_probe.py --no-write

Dependencies (PyPI): pefile, capstone.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

import capstone
import pefile

SCHEMA = "dgps4.rev.p41_agent54_findings/1"
AGENT = "agent-54 (helper)"
TASK = "p41"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent54_findings.json"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_BASE = 0x140000000
EXPECTED_IMAGE_SIZE = 0x93DE000


class Image:
    def __init__(self, path: Path):
        self.path = path
        self.pe = pefile.PE(str(path), fast_load=True)
        self.data = bytes(self.pe.__data__)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = [
            (
                s.VirtualAddress,
                s.Misc_VirtualSize,
                s.PointerToRawData,
                s.SizeOfRawData,
                s.Name.rstrip(b"\0").decode("latin1"),
            )
            for s in self.pe.sections
        ]
        self.text = next(s for s in self.pe.sections if s.Name.rstrip(b"\0") == b".text")
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self._pdata = None

    def off(self, va: int):
        rva = va - self.base
        for sva, svs, rs, sz, _name in self.sections:
            if sva <= rva < sva + max(svs, sz):
                return rs + rva - sva
        return None

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        if o is None or o + n > len(self.data):
            raise ValueError(f"unmapped read {va:#x}+{n}")
        return self.data[o : o + n]

    def u8(self, va: int) -> int:
        return self.read(va, 1)[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def i32(self, va: int) -> int:
        return struct.unpack("<i", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va: int, maxlen: int = 200) -> str:
        o = self.off(va)
        end = self.data.find(b"\0", o, o + maxlen)
        if end < 0:
            end = o + maxlen
        return self.data[o:end].decode("latin1")

    def wstr(self, va: int, maxlen: int = 400) -> str:
        raw = self.read(va, maxlen)
        out = []
        for i in range(0, len(raw), 2):
            c = struct.unpack_from("<H", raw, i)[0]
            if c == 0:
                break
            out.append(chr(c))
        return "".join(out)

    def pdata(self):
        if self._pdata is not None:
            return self._pdata
        sec = next(s for s in self.pe.sections if s.Name.rstrip(b"\0") == b".pdata")
        o = sec.PointerToRawData
        n = min(sec.Misc_VirtualSize, sec.SizeOfRawData)
        ex = self.data[o : o + n]
        rows = []
        for i in range(0, len(ex) - 11, 12):
            b, e, u = struct.unpack_from("<III", ex, i)
            if b:
                rows.append((self.base + b, self.base + e, u))
        rows.sort()
        self._pdata = rows
        return rows

    def pdata_rows(self, start: int, end: int):
        return [
            [f"{b:#x}", f"{e:#x}"]
            for b, e, _u in self.pdata()
            if b < end and e > start
        ]

    def pdata_cover(self, va: int):
        for b, e, _u in self.pdata():
            if b <= va < e:
                return b, e
        return None

    def insn(self, va: int):
        raw = self.read(va, 16)
        ins = next(self.md.disasm(raw, va, count=1), None)
        if ins is None:
            raise ValueError(f"cannot decode at {va:#x}: {raw.hex()}")
        return ins

    def ripref(self, va: int) -> int:
        ins = self.insn(va)
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                return ins.address + ins.size + op.mem.disp
        raise ValueError(f"no RIP-relative operand at {va:#x}: {ins.mnemonic} {ins.op_str}")


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, cid: str, ok: bool, detail: str):
        self.rows.append({"id": cid, "ok": bool(ok), "detail": detail})

    def eq(self, cid: str, got, want, detail: str = ""):
        ok = got == want
        self.add(cid, ok, f"{detail} got={got!r} want={want!r}" if detail else f"got={got!r} want={want!r}")

    def bytes_at(self, cid: str, img: Image, va: int, want_hex: str, note: str = ""):
        want = bytes.fromhex(want_hex)
        got = img.read(va, len(want))
        self.add(cid, got == want, f"{va:#x} {note} got={got.hex()} want={want_hex}")

    def insn_at(self, cid: str, img: Image, va: int, mnemonic: str, op_str: str):
        ins = img.insn(va)
        ok = ins.mnemonic == mnemonic and ins.op_str == op_str
        self.add(cid, ok, f"{va:#x} got='{ins.mnemonic} {ins.op_str}' want='{mnemonic} {op_str}'")

    def string_at(self, cid: str, img: Image, va: int, want: str, wide: bool = False):
        got = img.wstr(va) if wide else img.cstr(va)
        self.add(cid, got == want, f"{va:#x} got={got!r} want={want!r}")

    def lea_target(self, cid: str, img: Image, va: int, want: int, note: str = ""):
        got = img.ripref(va)
        self.add(cid, got == want, f"{va:#x} {note} target={got:#x} want={want:#x}")


def scan_calls(img: Image, start: int, end: int):
    """Linear disassembly of a terminal code range; returns direct call edges
    (rel32 targets) and indirect call sites."""
    calls = []
    indirect = []
    riprefs = []
    cur = start
    while cur < end:
        ins = img.insn(cur)
        if ins.mnemonic == "call":
            if ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
                calls.append({"site": f"{ins.address:#x}", "target": f"{ins.operands[0].imm:#x}"})
            else:
                indirect.append({"site": f"{ins.address:#x}", "text": f"{ins.mnemonic} {ins.op_str}"})
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                tgt = ins.address + ins.size + op.mem.disp
                riprefs.append({"site": f"{ins.address:#x}", "target": f"{tgt:#x}", "text": f"{ins.mnemonic} {ins.op_str}"})
        cur += ins.size
    return calls, indirect, riprefs


def has_call(calls, target: int) -> bool:
    t = f"{target:#x}"
    return any(c["target"] == t for c in calls)


def run_checks(img: Image):
    c = Checks()

    # ---------------------------------------------------------------- identity
    digest = hashlib.sha256(img.data).hexdigest()
    c.eq("exe.sha256", digest, EXPECTED_SHA256)
    c.eq("exe.size", len(img.data), EXPECTED_SIZE)
    c.eq("exe.image_base", img.base, EXPECTED_BASE)
    c.eq("exe.size_of_image", img.pe.OPTIONAL_HEADER.SizeOfImage, EXPECTED_IMAGE_SIZE)
    text_start = img.base + img.text.VirtualAddress
    text_end = text_start + img.text.SizeOfRawData
    c.add("exe.text_range", text_start == 0x140001000 and text_end >= 0x1468F0000,
          f".text {text_start:#x}..{text_end:#x}")

    # ------------------------------------------------ function table and extents
    # (name, entry, pdata_end_expected, terminal_ret_va, note)
    funcs = [
        ("HandleInteractPointRewardRejected_wrapper", 0x144D22580, 0x144D22605, 0x144D22604, "UFUNCTION wrapper"),
        ("HandleInteractPointRewardRejected_impl", 0x144E1A480, 0x144E1A4AA, 0x144E1A691, "pdata row truncated; real body to ret"),
        ("RewardRejected_delegate_callback", 0x144E1CC10, 0x144E1CC21, 0x144E1CEF4, "pdata row truncated; next func 0x144e1cf00"),
        ("FindWeakEntry", 0x144E19AD0, 0x144E19B3B, 0x144E19B3A, "stride-0xc weak scan"),
        ("BuildInteractRewardPackage", 0x144E13940, 0x144E13AD8, 0x144E13AD7, "0xb8-byte reward package builder"),
        ("ApplyInteractPointRewards", 0x144E16720, 0x144E16ADF, 0x144E16ADE, "win/lose reward activation"),
        ("FindInteractObject", 0x144E19A50, 0x144E19ACE, 0x144E19AC8, "actor lookup by actor+0x2a8; second ret path follows"),
        ("InteractPointCache_lazy_init", 0x144E17E00, 0x144E17E0F, 0x144E18192, "pdata truncated; asset scan init"),
        ("InteractPointCache_map_add", 0x144E14100, 0x144E1429A, 0x144E14299, "TMap<uint8, asset*> add"),
        ("InteractPointRewardKeySet_add", 0x144E13F10, 0x144E13F1E, 0x144E140F0, "pdata truncated; TSet<uint8> add"),
        ("RewardPackage_move_assign", 0x144E14F80, 0x144E150C7, None, "0xb8-byte package move assign"),
        ("RewardPackage_destructor", 0x144D12A60, 0x144D12B30, None, "0xb8-byte package destructor"),
        ("SearchModeSubsystem_ctor", 0x144D11BA0, 0x144D11E6A, None, "vtable + map + gate init"),
        ("SearchModeSubsystem_dtor", 0x144D13750, 0x144D13903, None, "vtable write"),
        ("ActorRewardSetter", 0x144D19C10, 0x144D19C89, None, "vfunc +0x250 or tail jmp +0x750"),
        ("GateAccessor_slot2e8", 0x144AF5F60, None, 0x144AF5F64, "no pdata row; 5-byte leaf"),
    ]
    extent_rows = []
    for name, entry, pdata_end, ret_va, note in funcs:
        if pdata_end is None:
            c.add(f"pdata.{name}.leaf_no_row", img.pdata_cover(entry) is None or img.pdata_cover(entry) == (entry, entry + 5),
                  f"pdata_cover({entry:#x})={img.pdata_cover(entry)}")
        else:
            row = img.pdata_cover(entry)
            ok = row is not None and row[0] == entry and row[1] == pdata_end
            c.add(f"pdata.{name}", ok, f"entry={entry:#x} got={row} want=({entry:#x}, {pdata_end:#x})")
        if ret_va is not None:
            c.eq(f"ret_byte.{name}", img.u8(ret_va), 0xC3, f"ret at {ret_va:#x}")
        extent_rows.append({
            "name": name, "entry": f"{entry:#x}",
            "pdata_rows": img.pdata_rows(entry, pdata_end or (entry + 5)),
            "terminal_ret": f"{ret_va:#x}" if ret_va else None,
            "note": note,
        })

    # --------------------------------------------- vtable / ctor / dtor / gate
    c.eq("vtable.SearchModeSubsystem", img.u64(0x14790C3E0 + 0x2E8), 0x144AF5F60, "slot +0x2e8")
    c.bytes_at("gate.bytes", img, 0x144AF5F60, "0fb64158c3", "movzx eax,byte[rcx+0x58]; ret")
    c.lea_target("ctor.vtable_lea", img, 0x144D11BB8, 0x14790C3E0)
    c.bytes_at("ctor.vtable_store", img, 0x144D11C5B, "488903", "mov [rbx],rax")
    c.bytes_at("ctor.gate_init", img, 0x144D11C58, "884b58", "mov byte[rcx+0x58],cl (cl=0)")
    c.bytes_at("ctor.flag70", img, 0x144D11BB0, "c6437001", "byte[this+0x70]=1")
    c.bytes_at("ctor.map_elems", img, 0x144D11C43, "48898b08010000", "qword[this+0x108]=0")
    c.bytes_at("ctor.map_bucket_init", img, 0x144D11C72, "c7833401000080000000", "dword[this+0x134]=0x80")
    c.bytes_at("ctor.map_guid", img, 0x144D11C7C, "c78338010000ffffffff", "dword[this+0x138]=-1")
    c.bytes_at("ctor.map_free", img, 0x144D11C86, "898b3c010000", "dword[this+0x13c]=ecx(0)")
    c.bytes_at("ctor.map_buckets", img, 0x144D11C8C, "48898b48010000", "qword[this+0x148]=0")
    c.bytes_at("ctor.map_bucket_count", img, 0x144D11C93, "898b50010000", "dword[this+0x150]=0")
    c.lea_target("dtor.vtable_lea", img, 0x144D13761, 0x14790C3E0)

    # ---------------------------------------- native table entry + UFUNCTION name
    c.eq("native_table.slot", img.u64(0x14791B398), 0x144D22580, "SearchModeSubsystem table 0x14791b300")
    c.string_at("native_table.name_ascii", img, 0x1478F1D18, "HandleInteractPointRewardRejected")
    c.string_at("delegate_bind.name_ascii", img, 0x14793CE10, "HandleInteractPointRewardRejected")

    # ---------------------------------------------------------------- wrapper
    c.bytes_at("wrapper.prologue", img, 0x144D22580, "48895c2408", "mov [rsp+8],rbx")
    c.bytes_at("wrapper.call_resolve", img, 0x144D2259C, "e83fbe77fc", "call 0x14149e3e0")
    c.bytes_at("wrapper.call_param_a", img, 0x144D225B3, "e8982f7bfc", "call 0x1414d5550")
    c.bytes_at("wrapper.call_param_b", img, 0x144D225D1, "e8aa2f7bfc", "call 0x1414d5580")
    c.bytes_at("wrapper.call_impl", img, 0x144D225F0, "e88b7e0f00", "call 0x144e1a480")
    calls, _ind, _rr = scan_calls(img, 0x144D22580, 0x144D225FC)
    c.eq("wrapper.call_count", len(calls), 4, "direct rel32 calls in wrapper")
    for tgt in (0x14149E3E0, 0x1414D5550, 0x1414D5580, 0x144E1A480):
        c.add(f"wrapper.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")

    # ------------------------------------------------------------- impl 1a480
    c.bytes_at("impl.null_actor_test", img, 0x144E1A480, "4885d20f84", "test rdx,rdx; je")
    c.bytes_at("impl.call_findweak", img, 0x144E1A495, "e836f6ffff", "call 0x144e19ad0")
    c.bytes_at("impl.queue_lea", img, 0x144E1A4B4, "488db7f0000000", "lea rsi,[rdi+0xf0]")
    c.bytes_at("impl.weak_encode_actor", img, 0x144E1A4FB, "e8f0886efc", "call 0x141502df0")
    c.bytes_at("impl.dedup_compare", img, 0x144E1A51B, "e8e00dcfff", "call 0x144b0b300")
    c.bytes_at("impl.queue_grow", img, 0x144E1A54F, "e80c4e32fc", "call 0x14113f360")
    c.bytes_at("impl.callback_slot_lea", img, 0x144E1A569, "488d9f00010000", "lea rbx,[rdi+0x100]")
    c.bytes_at("impl.dispatch_lookup", img, 0x144E1A57C, "e80fd10efe", "call 0x142f07690")
    c.bytes_at("impl.dispatch_target", img, 0x144E1A58D, "e8de6819fe", "call 0x142fb0e70")
    c.bytes_at("impl.alloc_callable", img, 0x144E1A5A9, "e8b2be34fc", "call 0x141166460 (ecx=0x28)")
    c.bytes_at("impl.refcount_call", img, 0x144E1A5C0, "e86bdc34fc", "call 0x141168230")
    c.lea_target("impl.callable_vtable", img, 0x144E1A5C9, 0x14756C100)
    c.lea_target("impl.callable_callback", img, 0x144E1A613, 0x144E1CC10)
    c.bytes_at("impl.weak_this_encode", img, 0x144E1A60E, "e8dd876efc", "call 0x141502df0")
    c.bytes_at("impl.bind_callable", img, 0x144E1A62B, "e8b0f56bff", "call 0x1444d9be0")
    c.bytes_at("impl.store_handle", img, 0x144E1A633, "48890b", "mov [rbx],rcx -> [this+0x100]")
    calls, _ind, _rr = scan_calls(img, 0x144E1A480, 0x144E1A692)
    for tgt in (0x144E19AD0, 0x141502DF0, 0x144B0B300, 0x14113F360, 0x142F07690, 0x142FB0E70,
                0x141166460, 0x141168230, 0x1444D9BE0, 0x141179050, 0x1411C4430):
        c.add(f"impl.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")
    c.add("impl.callback_addr_imm", img.ripref(0x144E1A613) == 0x144E1CC10, "lea callback ptr")

    # ---------------------------------------------------- FindWeakEntry 19ad0
    c.bytes_at("findweak.stride", img, 0x144E19AF0, "488d0c40", "lea rcx,[rax+rax*2]")
    c.bytes_at("findweak.end_lea", img, 0x144E19AF4, "488d3c8b", "lea rdi,[rbx+rcx*4] (stride 0xc)")
    c.bytes_at("findweak.call_resolve", img, 0x144E19B03, "e898af6efc", "call 0x141504aa0")
    c.bytes_at("findweak.return_entry", img, 0x144E19B2D, "488bc3", "mov rax,rbx")

    # ---------------------------------------------------------- callback 1cc10
    c.bytes_at("cb.clear_handle", img, 0x144E1CC2B, "48898100010000", "mov qword[rcx+0x100],0")
    c.bytes_at("cb.load_queue", img, 0x144E1CC35, "4c8ba9f0000000", "mov r13,[rcx+0xf0]")
    c.bytes_at("cb.zero_queue_ptr", img, 0x144E1CC3C, "488981f0000000", "mov [rcx+0xf0],0")
    c.bytes_at("cb.load_count", img, 0x144E1CC43, "486399f8000000", "movsxd rbx,dword[rcx+0xf8]")
    c.bytes_at("cb.zero_count_cap", img, 0x144E1CC4A, "488981f8000000", "mov qword[rcx+0xf8],0")
    c.bytes_at("cb.vfunc_gate_call", img, 0x144E1CC54, "ff90e8020000", "call qword[vtable+0x2e8]")
    c.bytes_at("cb.gate_false_jump", img, 0x144E1CC5C, "0f846b020000", "je 0x144e1cecd")
    c.bytes_at("cb.weak_resolve", img, 0x144E1CCA3, "e8f87d6efc", "call 0x141504aa0")
    c.bytes_at("cb.scan_e0", img, 0x144E1CCB4, "498b9ee0000000", "mov rbx,[r14+0xe0]")
    c.bytes_at("cb.key_byte", img, 0x144E1CCFE, "440fb64308", "movzx r8d,byte[rbx+8]")
    c.bytes_at("cb.empty_check", img, 0x144E1CCF7, "418b8610010000", "mov eax,[r14+0x110]")
    c.bytes_at("cb.empty_compare", img, 0x144E1CD03, "413b863c010000", "cmp eax,[r14+0x13c]")
    c.bytes_at("cb.bucket_count", img, 0x144E1CD10, "418b8e50010000", "mov ecx,[r14+0x150]")
    c.bytes_at("cb.buckets_ptr", img, 0x144E1CD1E, "488b4208", "mov rax,[rdx+8] -> this+0x148")
    c.bytes_at("cb.elements_ptr", img, 0x144E1CD3A, "498b9608010000", "mov rdx,[r14+0x108]")
    c.bytes_at("cb.call_builder", img, 0x144E1CD9C, "e89f6bffff", "call 0x144e13940")
    c.bytes_at("cb.actor_array_lea", img, 0x144E1CDA5, "488d9f78030000", "lea rbx,[rdi+0x378]")
    c.bytes_at("cb.free_old_array", img, 0x144E1CDB9, "e872763afc", "call 0x1411c4430")
    c.bytes_at("cb.actor_count", img, 0x144E1CDCC, "898780030000", "mov [rdi+0x380],eax")
    c.bytes_at("cb.actor_cap", img, 0x144E1CDD5, "898784030000", "mov [rdi+0x384],eax")
    c.bytes_at("cb.free_temp_array_a", img, 0x144E1CDEC, "e83f763afc", "call 0x1411c4430 (temp+0x98)")
    c.bytes_at("cb.free_temp_array_b", img, 0x144E1CDFA, "e831763afc", "call 0x1411c4430 (temp+0x88)")
    c.bytes_at("cb.ftxt_release", img, 0x144E1CE0F, "ff5010", "call [rax+0x10]")
    c.bytes_at("cb.free_old_queue", img, 0x144E1CEE5, "e846753afc", "call 0x1411c4430 (r13)")
    calls, _ind, _rr = scan_calls(img, 0x144E1CC10, 0x144E1CEF5)
    for tgt in (0x141504AA0, 0x144E13940, 0x1411C4430):
        c.add(f"cb.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")
    c.eq("cb.extent", 0x144E1CEF5 - 0x144E1CC10, 0x2E5, "terminal byte count (pad at 0x144e1cef5)")

    # ---------------------------------------------------------- builder 13940
    for i, va in enumerate(range(0x144E1396C, 0x144E139AC + 1, 0x0F)):
        # calls are 0x144e1396c, 75, 7e, 87, 90, 99, a2, ab (stride 9)
        pass
    ftxt_calls = [0x144E1396C, 0x144E13975, 0x144E1397E, 0x144E13987,
                  0x144E13990, 0x144E13999, 0x144E139A2, 0x144E139AB]
    for i, va in enumerate(ftxt_calls):
        ins = img.insn(va)
        c.add(f"builder.ftxt_ctor_{i}", ins.mnemonic == "call" and ins.op_str == "0x1411e5940",
              f"{va:#x} {ins.mnemonic} {ins.op_str}")
    c.bytes_at("builder.flags_word", img, 0x144E139B2, "66c787800000000101", "word[out+0x80]=0x101")
    c.bytes_at("builder.newobject_msg", img, 0x144E139CC, "488d15ad80b601", "lea rdx,L'NewObject with empty'")
    c.lea_target("builder.newobject_msg_ptr", img, 0x144E139CC, 0x14697BA80)
    builder_msg = img.wstr(0x14697BA80)
    c.add("builder.newobject_msg_str",
          builder_msg.startswith("NewObject with empty name can't be used to create default subobjects"),
          f"0x14697ba80 prefix={builder_msg[:80]!r}")
    c.bytes_at("builder.newobject_call", img, 0x144E139F8, "e8438e6dfc", "call 0x1414ec840")
    c.bytes_at("builder.class_getter", img, 0x144E139FF, "e84ccceeff", "call 0x144d00650")
    c.bytes_at("builder.state_flag_read", img, 0x144E139EE, "0fb64559", "movzx eax,byte[rbp+0x59]")
    c.bytes_at("builder.state_flag_write", img, 0x144E139F2, "888781000000", "mov [rdi+0x81],al")
    c.bytes_at("builder.objinit_ctor", img, 0x144E13A0C, "e88f606dfc", "call 0x1414e9aa0")
    c.bytes_at("builder.obj_new", img, 0x144E13A1B, "e880a36efc", "call 0x1414fdda0")
    c.bytes_at("builder.param_qword", img, 0x144E13A45, "488b4530", "mov rax,[rbp+0x30]")
    c.bytes_at("builder.param_qword_store", img, 0x144E13A4D, "48894360", "mov [rbx+0x60],rax")
    c.bytes_at("builder.param_xmm", img, 0x144E13A55, "0f104538", "movups xmm0,[rbp+0x38]")
    c.bytes_at("builder.param_xmm_store", img, 0x144E13A59, "0f114368", "movups [rbx+0x68],xmm0")
    c.bytes_at("builder.param_text", img, 0x144E13A5D, "e86ef24dfc", "call 0x1412f2cd0")
    c.bytes_at("builder.array_grow", img, 0x144E13A8C, "e8cfb832fc", "call 0x14113f360 (flags 0x808)")
    c.bytes_at("builder.array_append", img, 0x144E13A9D, "48891cd1", "mov [rcx+rdx*8],rbx")
    c.bytes_at("builder.return_out", img, 0x144E13AB7, "488bc7", "mov rax,rdi")
    c.bytes_at("builder.cookie_check", img, 0x144E13AC5, "e886699b01", "call 0x1467ca450")
    c.bytes_at("builder.end_ret", img, 0x144E13AD7, "c3", "builder terminates at 0x144e13ad7; next func starts 0x144e13ae0")
    c.bytes_at("builder.end_padding", img, 0x144E13AD8, "cccccccc", "int3 pad after builder")
    calls, _ind, _rr = scan_calls(img, 0x144E13940, 0x144E13AD8)
    for tgt in (0x1411E5940, 0x1414EC840, 0x144D00650, 0x1414E9AA0, 0x1414FDDA0,
                0x1412F2CD0, 0x14113F360, 0x1467CA450):
        c.add(f"builder.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")
    c.eq("builder.edge.ftxt_count", sum(1 for x in calls if x["target"] == "0x1411e5940"), 8)

    # ------------------------------------------------------- activation 16720
    c.bytes_at("act.lazy_flag_cmp", img, 0x144E1673C, "80b95801000000", "cmp byte[rcx+0x158],0")
    c.bytes_at("act.lazy_init_call", img, 0x144E1674F, "e8ac160000", "call 0x144e17e00")
    c.bytes_at("act.map_lea", img, 0x144E16762, "4d8dbd08010000", "lea r15,[r13+0x108]")
    c.bytes_at("act.asset_state", img, 0x144E16936, "0fb64f58", "movzx ecx,byte[rdi+0x58]")
    c.bytes_at("act.find_actor_call", img, 0x144E16968, "e8e3300000", "call 0x144e19a50")
    c.bytes_at("act.actor_flag_check", img, 0x144E1697E, "4438a0a9020000", "cmp byte[rax+0x2a9],r12b")
    c.bytes_at("act.call_builder", img, 0x144E16995, "e8a6cfffff", "call 0x144e13940")
    c.bytes_at("act.copy_package", img, 0x144E169A4, "e8d7e5ffff", "call 0x144e14f80")
    c.bytes_at("act.destroy_temp", img, 0x144E169AD, "e8aec0efff", "call 0x144d12a60")
    c.bytes_at("act.actor_setter", img, 0x144E169B7, "e85432f0ff", "call 0x144d19c10")
    c.bytes_at("act.array_e0_grow", img, 0x144E169DB, "e8808932fc", "call 0x14113f360")
    c.bytes_at("act.entry_ctor", img, 0x144E16A03, "e858d4ffff", "call 0x144e13e60")
    c.bytes_at("act.weak_actor", img, 0x144E16A2A, "e8c1c36efc", "call 0x141502df0")
    c.bytes_at("act.store_key", img, 0x144E16A31, "44887f08", "mov [rdi+8],r15b")
    c.bytes_at("act.actor_class", img, 0x144E16A35, "e856d9eeff", "call 0x144d04390")
    c.bytes_at("act.fname_string", img, 0x144E16A58, "488d15b163b202", "lea rdx,[rip+..]")
    c.lea_target("act.fname_string_ptr", img, 0x144E16A58, 0x14793CE10)
    c.bytes_at("act.fname_create", img, 0x144E16A64, "e8e7d84efc", "call 0x141304350")
    c.bytes_at("act.bind_delegate", img, 0x144E16A76, "e89514e8ff", "call 0x144c97f10")
    c.bytes_at("act.try_add_key", img, 0x144E16A8B, "e880d4ffff", "call 0x144e13f10")
    c.bytes_at("act.iter_next", img, 0x144E16A9F, "e8dc3433fc", "call 0x141149f80")
    calls, _ind, _rr = scan_calls(img, 0x144E16720, 0x144E16ADF)
    for tgt in (0x144E17E00, 0x144E19A50, 0x144E13940, 0x144E14F80, 0x144D12A60,
                0x144D19C10, 0x144E13E60, 0x141502DF0, 0x144D04390, 0x141304350,
                0x144C97F10, 0x144E13F10, 0x141149F80):
        c.add(f"act.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")
    # callers: ByLose passes r8b=0, ByWin passes r8b=1
    c.insn_at("act.caller_bylose_r8", img, 0x144E15FAE, "xor", "r8d, r8d")
    c.bytes_at("act.caller_bylose_call", img, 0x144E15FB8, "e863070000", "call 0x144e16720")
    c.bytes_at("act.caller_bywin_r8", img, 0x144E1645E, "41b001", "mov r8b,1")
    c.bytes_at("act.caller_bywin_call", img, 0x144E16468, "e8b3020000", "call 0x144e16720")

    # ------------------------------------------------------- lazy init 17e00
    c.bytes_at("init.lazy_flag_set", img, 0x144E17E22, "c6815801000001", "mov byte[rcx+0x158],1")
    c.bytes_at("init.map_lea", img, 0x144E17E17, "488db108010000", "lea rsi,[rcx+0x108]")
    c.lea_target("init.assetregistry_str", img, 0x144E17EB6, 0x146976B50)
    c.string_at("init.assetregistry_text", img, 0x146976B50, "AssetRegistry", wide=True)
    c.bytes_at("init.demo_stub_call", img, 0x144E17F83, "e8f88666ff", "call 0x144480680")
    c.bytes_at("init.demo_stub_bytes", img, 0x144480680, "32c0c3", "xor al,al; ret")
    c.bytes_at("init.class_getter", img, 0x144E17FFC, "e84f97eeff", "call 0x144d01750")
    c.bytes_at("init.asset_enabled", img, 0x144E18027, "44386328", "cmp byte[rbx+0x28],r12b")
    c.bytes_at("init.asset_key_byte", img, 0x144E18031, "440fb64329", "movzx r8d,byte[rbx+0x29]")
    c.bytes_at("init.map_add_call", img, 0x144E180D9, "e822c0ffff", "call 0x144e14100")
    c.bytes_at("init.pack_key_ptr", img, 0x144E180BF, "4c89742460", "mov [rsp+0x60],r14 (&asset+0x29)")
    c.bytes_at("init.pack_value_ptr", img, 0x144E180CC, "4c8d442460", "lea r8,[rsp+0x60]")
    c.bytes_at("init.sort_call", img, 0x144E17F40, "e8dbcaffff", "call 0x144e14a20")
    calls, _ind, _rr = scan_calls(img, 0x144E17E00, 0x144E18193)
    for tgt in (0x144D01750, 0x144480680, 0x144E14A20, 0x144E14100, 0x14146B420):
        c.add(f"init.edge.{tgt:#x}", has_call(calls, tgt), f"call {tgt:#x}")

    # ---------------------------------------------------- map add 14100 / set add
    c.bytes_at("mapadd.copy_key", img, 0x144E14145, "440fb600", "movzx r8d,byte[rax]")
    c.bytes_at("mapadd.store_key", img, 0x144E14149, "448806", "mov [rsi],r8b")
    c.bytes_at("mapadd.store_value", img, 0x144E1414F, "48894e08", "mov [rsi+8],rcx")
    c.bytes_at("mapadd.store_next", img, 0x144E14166, "c74610ffffffff", "mov dword[rsi+0x10],-1")
    c.bytes_at("mapadd.stride_check", img, 0x144E141B3, "488d0c40", "lea rcx,[rax+rax*2] (stride 0x18)")
    c.bytes_at("setadd.store_key", img, 0x144E13F4A, "8806", "mov [rsi],al")
    c.bytes_at("setadd.store_next", img, 0x144E13F4C, "44894604", "mov [rsi+4],r8d(-1)")
    c.bytes_at("setadd.stride", img, 0x144E13FA3, "488d0c40", "lea rcx,[rax+rax*2] (stride 0xc)")

    # --------------------------------------------------- FindInteractObject
    c.bytes_at("findobj.array_ptr", img, 0x144E19A64, "488bb9b0000000", "mov rdi,[rcx+0xb0]")
    c.bytes_at("findobj.count", img, 0x144E19A6E, "486381b8000000", "movsxd rax,dword[rcx+0xb8]")
    c.bytes_at("findobj.key_compare", img, 0x144E19AA0, "4038aba8020000", "cmp byte[rbx+0x2a8],bpl")

    # ---------------------------------------- package copy / dtor / entry ctor
    c.bytes_at("pkgcopy.first_ftxt", img, 0x144E14FA0, "e88b353dfc", "call 0x1411e8530")
    c.bytes_at("pkgcopy.free_old_a", img, 0x144E15038, "e8f3f33afc", "call 0x1411c4430")
    c.bytes_at("pkgcopy.free_old_b", img, 0x144E15071, "e8baf33afc", "call 0x1411c4430")
    calls, _ind, _rr = scan_calls(img, 0x144E14F80, 0x144E150C7)
    c.eq("pkgcopy.ftxt_move_count", sum(1 for x in calls if x["target"] == "0x1411e8530"), 8)
    c.add("pkgcopy.edge.free", has_call(calls, 0x1411C4430), "call 0x1411c4430")
    calls, _ind, _rr = scan_calls(img, 0x144D12A60, 0x144D12B30)
    c.add("pkgdtor.edge.free", has_call(calls, 0x1411C4430), "call 0x1411c4430")
    c.bytes_at("entryctor.stride", img, 0x144E13E76, "488d400c", "lea rax,[rax+0xc]")
    c.bytes_at("entryctor.zero_key", img, 0x144E13E74, "8808", "mov [rax],cl")
    c.bytes_at("entryctor.zero_weak", img, 0x144E13E70, "488948f8", "mov [rax-8],rcx")

    # ------------------------------------------------------- actor setter
    c.bytes_at("actorset.test_world_byte", img, 0x144D19C42, "f680d800000080", "test byte[rax+0xd8],0x80")
    c.bytes_at("actorset.vfunc_250", img, 0x144D19C58, "41ff9150020000", "call [r9+0x250]")
    c.bytes_at("actorset.vfunc_750", img, 0x144D19C82, "49ffa150070000", "jmp [r9+0x750]")

    # ------------------------------------------------------------ class getters
    cls_rows = []
    for name, fn, lea_va, str_va, text in [
        ("BCS_InteractPointDataAsset", 0x144D01750, 0x144D0178F, 0x147912100, "BCS_InteractPointDataAsset"),
        ("BCS_RewardEffect_RunChobiScript", 0x144D00650, 0x144D0068F, 0x147911DE0, "BCS_RewardEffect_RunChobiScript"),
        ("BCS_RewardEffect_AcquireSoul", 0x144D00740, 0x144D0077F, 0x147911E20, "BCS_RewardEffect_AcquireSoul"),
        ("BCS_InteractObjectReward", 0x144D04390, 0x144D043DE, 0x147910200, "BCS_InteractObjectReward"),
    ]:
        c.lea_target(f"class.{name}.lea", img, lea_va, str_va)
        c.string_at(f"class.{name}.name", img, str_va, text, wide=True)
        cls_rows.append({"name": name, "static_class_getter": f"{fn:#x}",
                         "name_string_va": f"{str_va:#x}", "lea_site": f"{lea_va:#x}"})

    # ------------------------------------------------------------- extra facts
    # Source strings in the /Script/Bacchus namespace referenced by the getters.
    c.lea_target("class.module_lea", img, 0x144D017A1, 0x1478458C0)
    c.string_at("class.module_string", img, 0x1478458C0, "/Script/Bacchus", wide=True)
    # InteractPointDataAsset metadata size 0x78, InteractObjectReward size 0x4a8
    c.bytes_at("class.ipda_size", img, 0x144D017E9, "c744242078000000", "class size 0x78")
    c.bytes_at("class.ior_size", img, 0x144D0442D, "c7442420a8040000", "class size 0x4a8")

    findings = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_of_truth": str(img.path),
        "exe": {
            "sha256": digest,
            "size": len(img.data),
            "image_base": f"{img.base:#x}",
            "size_of_image": f"{img.pe.OPTIONAL_HEADER.SizeOfImage:#x}",
            "text": {"start": f"{text_start:#x}", "raw_end": f"{text_end:#x}"},
        },
        "checks": {"total": len(c.rows), "passed": sum(1 for r in c.rows if r["ok"]),
                   "failed": sum(1 for r in c.rows if not r["ok"]), "rows": c.rows},
        "function_extents": extent_rows,
        "class_getters": cls_rows,
        "native_table": {
            "name": "SearchModeSubsystem native function table",
            "table_va": "0x14791b300", "count": 26,
            "rejected_slot_va": "0x14791b398", "wrapper": "0x144d22580",
            "name_ptr": "0x1478f1d18", "name": "HandleInteractPointRewardRejected",
            "delegate_bind_name_va": "0x14793ce10",
        },
        "vtable": {
            "va": "0x14790c3e0", "slot_2e8": "0x144af5f60",
            "gate_instruction": "0f b6 41 58 c3 (movzx eax, byte ptr [rcx+0x58]; ret)",
            "ctor_vtable_write": "0x144d11c5b", "ctor_gate_clear": "0x144d11c58",
            "dtor_vtable_write": "0x144d13768",
        },
        "limitations": [
            "Static disassembly / byte checks only; no runtime/console execution.",
            "Direct call edges are E8 rel32; calls through vtable slots or registers are listed only where checked explicitly.",
            "Function extents for truncated pdata rows were resolved by terminal ret plus int3 padding from raw disassembly (see function_extents).",
            "Symbolic names for asset fields +0x28/+0x29/+0x30..+0x59 and asset enum +0x58 values 0/1/2 are not recovered here; only offsets and observed branch logic are confirmed.",
        ],
    }
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    exe = Path(args.exe)
    if not exe.exists():
        print(f"ERROR: original exe not found: {exe}", file=sys.stderr)
        return 2
    img = Image(exe)
    findings = run_checks(img)
    chk = findings["checks"]
    print(f"exe sha256={findings['exe']['sha256']} size={findings['exe']['size']}")
    print(f"checks: total={chk['total']} passed={chk['passed']} failed={chk['failed']}")
    bad = [r for r in chk["rows"] if not r["ok"]]
    for r in bad[:40]:
        print(f"FAIL {r['id']}: {r['detail']}")
    if not args.no_write:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}")
    return 0 if chk["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
