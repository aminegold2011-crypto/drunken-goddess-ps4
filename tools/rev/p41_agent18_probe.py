#!/usr/bin/env python3
"""p41 agent-18 probe: U02 residual assignment / interact-point state pipeline.

Helper-only artifact for task p41 (search/collection dossier). It verifies, against
the original Windows UE 5.8 shipping executable only:

  1. Static checks (raw PE + capstone):
     - exe identity (sha256, size, image base)
     - exact terminal code ranges and pdata primary ranges for the functions below
     - entry byte fingerprints and key instruction byte patterns (field offsets)
     - direct E8 call-edge scan over .text
     - scalar float/SIMD arithmetic scan (to prove no float weights in the state
       pipeline; only 0x144e2d9e0 computes RequiredCoin)

  2. Unicorn micro-emulation (stubbed engine helpers, real game code):
     - 0x144e30f80 key-build loop: flag 0 reads soul+0xa8/+0xb8/+0xc0;
       flag 1 reads soul+0xd0/+0xe0/+0xe8; key is a 0x20-byte struct
       {16-byte prefix, deep-copied byte buffer ptr, count, cap}.
     - 0x144e2cf00 map lookup helper returns entry+0x20 (ID field pointer).
     - 0x144e309d0 add/broadcast path: new key allocates sequential ID at
       this+0x1e8, stores it at entry+0x20, inserts lease weak ref into
       entry+0x50 TSet and broadcasts event object built at 0x141166460;
       existing key with no existing weak ref only inserts into entry+0x50.
     - 0x144e336b0 release path: increments per-lease counter map (this+0x1f0)
       +0x28; when entry+0x50 has one live ref it removes the whole map entry
       (0x144e34120) and broadcasts; otherwise removes one TSet ref
       (0x144e33fd0) and broadcasts.
     - 0x144e2d9e0 RequiredCoin: round-toward-negative-infinity/floor(max(0,
       soul+0xf0) * multiplier) via ROUNDPD imm=1, multiplier from
       progress->0x144e0ab30+0x40 or 1.0 fallback, finite/non-negative guard,
       clamp to 2147483647.

Limitations (do not over-read results):
  - Engine helpers (allocator, hash, weak pointer, TSet add, event factory,
    broadcast, 0x144c88440 key copy) are stubbed. Only the game function body
    under test executes from the shipping exe bytes.
  - Unicorn executes code, but this is NOT a full game runtime / console test.
  - Static call edges are direct E8 rel32 only (no indirect/vtable refs).

Usage:
  python tools/rev/p41_agent18_probe.py --mode all
  python tools/rev/p41_agent18_probe.py --mode check --out analysis/rev/p41_agent18_probe.json
  python tools/rev/p41_agent18_probe.py --mode emulate --exe <path-to-exe>

Deps: pefile, capstone, unicorn (pip install pefile capstone unicorn).
"""

import argparse
import hashlib
import json
import math
import os
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import pefile
    import capstone
except Exception as exc:  # pragma: no cover
    print("ERROR: pefile and capstone are required: %s" % exc)
    sys.exit(2)

DEFAULT_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_BASE = 0x140000000

# Function table: (name, entry_va, code_end_va_exclusive, notes)
# code_end is the first padding byte after the final 'ret' (verified in disassembly);
# pdata rows for split functions only cover leading fragments, recorded separately.
FUNCTIONS = [
    ("SoulSubsystem_ResyncAssignmentKeys", 0x144E30F80, 0x144E319BF,
     "key-build + weak-ref resync for one lease assignment; calls 0x144e319c0 first"),
    ("SoulSubsystem_ReleaseAssignmentKeys", 0x144E33A40, 0x144E33FC9,
     "release all key refs held by an old lease assignment"),
    ("SoulSubsystem_AddKeyRef", 0x144E309D0, 0x144E30F77,
     "add lease ref for key; creates map entry + sequential ID + broadcast on new key"),
    ("SoulSubsystem_RemoveKeyRef", 0x144E336B0, 0x144E33A37,
     "remove lease ref for key; increments +0x1f0 counter; removes entry on last ref"),
    ("SoulSubsystem_SweepExpiredRefs", 0x144E319C0, 0x144E31DE0,
     "scans +0x198 entries/+0x50 TSet, drops expired weak refs via 0x141505fd0"),
    ("SoulSubsystem_LookupKeyEntry", 0x144E2CF00, 0x144E2CF58,
     "hash + 0x144e28180 lookup; returns entry+0x20 (ID pointer) or 0"),
    ("SoulSubsystem_LookupKeyEntryRaw", 0x144E28180, 0x144E28219,
     "map hash-table lookup, returns entry index or -1"),
    ("SoulSubsystem_MapAddKeyEntry", 0x144E27640, 0x144E27849,
     "stride-0xa8 map add returning element index"),
    ("TSet_AddWeakRef", 0x144E27A50, 0x144E27C71,
     "stride-0x28 TSet add: 8-byte key at +0, 0x18-byte payload at +0x08, chain next at +0x20"),
    ("TSet_RemoveWeakRef", 0x144E33FD0, 0x144E3411A,
     "stride-0x28 TSet remove by 8-byte weak key"),
    ("SoulSubsystem_MapTakeKeyEntry", 0x144E34120, 0x144E343B3,
     "moves stride-0xa8 entry out of map and removes hash entry"),
    ("SoulSubsystem_SettleKeyEntry", 0x144E2F480, 0x144E2F5F1,
     "post-broadcast settle: lookup key entry; if id matches and +0x48 clear, attach/validate event at +0x28, set +0x48, release +0x38 TArray refs; else 0x144e2bc90"),
    ("MakeSoulIconLeaseObject", 0x144E291F0, 0x144E292D8,
     "UObject construction thunk for BCS_SoulIconLease (class getter 0x144cff600; class name UTF-16 at 0x147921218)"),
    ("BuildSearchAssignments", 0x144E2A3F0, 0x144E2A6A1,
     "draw + assign: new lease 0x144e291f0 outer=this param3=0x40 stored this+0x190; 0x144e30f80(this,new,array,0); 0x144e33a40(this,old)"),
    ("MakeInteractPointRewardData", 0x144E2EE00, 0x144E2F189,
     "copies soul fields into interact-point reward data + BCS_RewardEffect_AcquireSoul"),
    ("SearchMode_ActivateInteractPoints", 0x144E15480, 0x144E15CDA,
     "applies active interact-point records (stride 200) to actors"),
    ("SoulSubsystem_ComputeRequiredCoin", 0x144E2D9E0, 0x144E2DA78,
     "RequiredCoin = floor(max(0,soul+0xf0) * multiplier), fallback 1.0"),
]

# Byte assertions: (va, expected_hex, meaning)
BYTE_ASSERTS = [
    # 0x144e30f80 key-build field reads
    (0x144E310A1, "4863b8e8000000", "flag1: movsxd rdi,[rax+0xe8] (byte count)"),
    (0x144E310A8, "4c8bb0e0000000", "flag1: mov r14,[rax+0xe0] (byte buffer ptr)"),
    (0x144E310B3, "0f1080d0000000", "flag1: movups xmm0,[rax+0xd0] (16-byte prefix)"),
    (0x144E31171, "4863b8c0000000", "flag0: movsxd rdi,[rax+0xc0] (byte count)"),
    (0x144E31178, "4c8bb0b8000000", "flag0: mov r14,[rax+0xb8] (byte buffer ptr)"),
    (0x144E31183, "0f1080a8000000", "flag0: movups xmm0,[rax+0xa8] (16-byte prefix)"),
    (0x144E31121, "e8bab868fc", "0x144e30f80: call 0x1414bc9e0 (TSet add 0x20-byte key) flag1"),
    (0x144E311F1, "e8eab768fc", "0x144e30f80: call 0x1414bc9e0 (TSet add 0x20-byte key) flag0"),
    (0x144E3180A, "e8a11e0000", "0x144e30f80: call 0x144e336b0 (release old refs)"),
    (0x144E3192C, "e89ff0ffff", "0x144e30f80: call 0x144e309d0 (add new refs)"),
    (0x144E3101D, "4863470848899c2478010000488b1f", "0x144e30f80: key loop starts, rbx=[rdi] soul ptrs"),
    # 0x144e309d0 add path
    (0x144E30AAB, "e850c4ffff", "0x144e309d0: call 0x144e2cf00 (lookup key entry)"),
    (0x144E30C45, "e8f669ffff", "0x144e309d0: call 0x144e27640 (map add entry) absent-key path"),
    (0x144E30C4A, "4c8bb7e8", "0x144e309d0: load qword [rdi+0x1e8] sequential id"),
    (0x144E30C55, "49ffc6", "0x144e309d0: inc r14 id"),
    (0x144E30C66, "4c89b7e8", "0x144e309d0: store qword [rdi+0x1e8] (this+0x1e8)"),
    (0x144E30C6D, "4c89740220", "0x144e309d0: store qword [rdx+rax+0x20] id into entry+0x20"),
    (0x144E30C13, "e8386effff", "0x144e309d0: call 0x144e27a50 existing-key TSet add"),
    (0x144E30CE4, "e8676dffff", "0x144e309d0: call 0x144e27a50 new-key TSet add (entry+0x50)"),
    (0x144E30D25, "e8365733fc", "0x144e309d0: call 0x141166460 event/delegate object (0x50)"),
    (0x144E30E38, "e8d32ff2ff", "0x144e309d0: call 0x144d53e10 broadcast on world+0x238"),
    (0x144E30EC9, "e832c0ffff", "0x144e309d0: call 0x144e2cf00 verify entry after broadcast"),
    # 0x144e2cf00 lookup helper
    (0x144E2CF38, "488d4920", "0x144e2cf00: lea rcx,[rcx+0x20] -> returns entry+0x20"),
    (0x144E2CF3C, "480f45c1", "0x144e2cf00: cmovne rax,rcx (0 when index==-1)"),
    # 0x144e336b0 release path
    (0x144E33892, "ff03", "0x144e336b0: inc dword [rbx] (+0x1f0 map counter at entry+0x28)"),
    (0x144E338E7, "0f85fa000000", "0x144e336b0: jne multi-ref path (single ref falls through)"),
    (0x144E33942, "e8d9070000", "0x144e336b0: call 0x144e34120 (take/remove entry, last ref)"),
    (0x144E33951, "e8fa6165ff", "0x144e336b0: call 0x144489b50 broadcast (last ref)"),
    (0x144E339F0, "e8db050000", "0x144e336b0: call 0x144e33fd0 (remove one TSet weak ref)"),
    (0x144E339FF, "e84c6165ff", "0x144e336b0: call 0x144489b50 broadcast (multi ref)"),
    # 0x144e291f0 is soul icon lease UObject thunk
    (0x144E29244, "e8b763edff", "0x144e291f0: call 0x144cff600 (BCS_SoulIconLease class)"),
    # 0x144e2d9e0 required coin math
    (0x144E2DA08, "e823d1fdff", "0x144e2d9e0: call 0x144e0ab30 multiplier provider"),
    (0x144E2DA51, "f20f2ad3f20f59d0", "0x144e2d9e0: cvtsi2sd xmm2,ebx; mulsd xmm2,xmm0"),
    (0x144E2DA5C, "660f3a09da01", "0x144e2d9e0: roundpd xmm3,xmm2,1 (imm=1: floor / toward -inf)"),
    (0x144E2DA62, "f20f5d1d26c7b201", "0x144e2d9e0: minsd xmm3,[0x14695a190]=2147483647.0"),
    # Agent-41 dossier correction: DemoBuild stub bytes
    (0x144480680, "32c0c3cc", "DemoBuild stub: xor al,al; ret; int3 (32 c0 c3 cc), not 33 c0 c3"),
    # Class registration entry fingerprints (context for lease/reward classes)
    (0x144CFF600, "4c8bdc4883ec7884c90f859c00000048", "BCS_SoulIconLease class getter/registration func"),
    (0x144D00740, "4c8bdc4883ec7884c90f85a300000048", "BCS_RewardEffect_AcquireSoul class getter/registration func"),
    # Class-name UTF-16 strings loaded by the class getters (0x144cff63f/0x144d0077f lea rdx)
    (0x147921218, "4200430053005f0053006f0075006c00490063006f006e004c006500610073006500",
     "UTF-16 class name 'BCS_SoulIconLease'"),
    (0x147911E20, "4200430053005f005200650077006100720064004500660066006500630074005f00410063007100750069007200650053006f0075006c00",
     "UTF-16 class name 'BCS_RewardEffect_AcquireSoul'"),
]

FLOAT_ARITH_MNEMONICS = {
    "addss", "addsd", "subss", "subsd", "mulss", "mulsd", "divss", "divsd",
    "sqrtss", "sqrtsd", "rsqrtss", "rcpss", "comiss", "comisd", "ucomiss", "ucomisd",
    "roundss", "roundsd", "minss", "minsd", "maxss", "maxsd",
    "cvtss2si", "cvtsd2si", "cvttss2si", "cvttsd2si", "cvtsi2ss", "cvtsi2sd",
    "cvtss2sd", "cvtsd2ss", "cvtps2pd", "cvtpd2ps", "cvtps2dq", "cvtdq2ps",
    "addps", "addpd", "subps", "subpd", "mulps", "mulpd", "divps", "divpd",
}


def hx(b):
    return b.hex()


class PEImage:
    def __init__(self, path):
        self.path = str(path)
        self.raw = open(self.path, "rb").read()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.size = len(self.raw)
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            self.sections.append({
                "name": s.Name.rstrip(b"\0").decode("ascii", "replace"),
                "va": self.base + s.VirtualAddress,
                "rva": s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "rawptr": s.PointerToRawData,
                "rawsize": s.SizeOfRawData,
            })
        self.text = next(s for s in self.sections if s["name"] == ".text")
        self.pdata = next((s for s in self.sections if s["name"] == ".pdata"), None)
        self._image = None

    def off(self, va):
        return self.pe.get_offset_from_rva(va - self.base)

    def bytes_at(self, va, n):
        o = self.off(va)
        return self.raw[o:o + n]

    def u32(self, va):
        return struct.unpack("<I", self.bytes_at(va, 4))[0]

    def u64(self, va):
        return struct.unpack("<Q", self.bytes_at(va, 8))[0]

    def f32(self, va):
        return struct.unpack("<f", self.bytes_at(va, 4))[0]

    def f64(self, va):
        return struct.unpack("<d", self.bytes_at(va, 8))[0]

    def pdata_rows(self):
        out = []
        if not self.pdata:
            return out
        r = self.raw[self.pdata["rawptr"]:self.pdata["rawptr"] + self.pdata["rawsize"]]
        for i in range(0, len(r) - 11, 12):
            b, e, u = struct.unpack_from("<III", r, i)
            if b:
                out.append((self.base + b, self.base + e, self.base + u))
        return out

    def pdata_containing(self, va, rows=None):
        rows = rows if rows is not None else self.pdata_rows()
        return [{"begin": hex(b), "end": hex(e), "size": e - b}
                for b, e, _ in rows if b <= va < e]

    def pdata_primary(self, va, rows=None):
        rows = rows if rows is not None else self.pdata_rows()
        return [{"begin": hex(b), "end": hex(e), "size": e - b}
                for b, e, _ in rows if b == va]

    def image_bytes(self):
        if self._image is None:
            size = (self.pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
            img = bytearray(size)
            hdr = self.pe.OPTIONAL_HEADER.SizeOfHeaders
            img[:hdr] = self.raw[:hdr]
            for s in self.pe.sections:
                d = self.raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
                img[s.VirtualAddress:s.VirtualAddress + len(d)] = d
            self._image = bytes(img)
        return self._image


def do_check(pe):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    rows = pe.pdata_rows()
    result = {
        "exe": {
            "path": pe.path,
            "sha256": pe.sha256,
            "size": pe.size,
            "image_base": hex(pe.base),
            "sha256_expected": EXPECTED_SHA256,
            "size_expected": EXPECTED_SIZE,
            "image_base_expected": hex(EXPECTED_BASE),
        },
        "identity_checks": {
            "sha256_match": pe.sha256 == EXPECTED_SHA256,
            "size_match": pe.size == EXPECTED_SIZE,
            "image_base_match": pe.base == EXPECTED_BASE,
        },
        "functions": [],
        "byte_assertions": [],
        "call_edges": {},
        "constants": {},
        "checks": {},
    }

    for name, start, end, note in FUNCTIONS:
        code = pe.bytes_at(start, end - start)
        insns = list(md.disasm(code, start))
        covered = sum(i.size for i in insns)
        float_hits = []
        for i in insns:
            if i.mnemonic in FLOAT_ARITH_MNEMONICS:
                float_hits.append({"va": hex(i.address), "op": "%s %s" % (i.mnemonic, i.op_str)})
        result["functions"].append({
            "name": name,
            "entry": hex(start),
            "end_exclusive": hex(end),
            "size": end - start,
            "note": note,
            "fingerprint_prefix16": hx(pe.bytes_at(start, 16)),
            "pdata_primary": pe.pdata_primary(start, rows),
            "pdata_entries_inside": len([1 for b, e, _ in rows if start <= b < end]),
            "insn_count": len(insns),
            "insn_bytes_covered": covered,
            "linear_decode_complete": covered == end - start,
            "last_insn": "%s %s" % (insns[-1].mnemonic, insns[-1].op_str) if insns else None,
            "scalar_float_arith_count": len(float_hits),
            "scalar_float_arith": float_hits,
        })

    passed = 0
    failed = 0
    for va, expected, meaning in BYTE_ASSERTS:
        obs = hx(pe.bytes_at(va, len(bytes.fromhex(expected))))
        ok = obs == expected
        passed += int(ok)
        failed += int(not ok)
        result["byte_assertions"].append({
            "va": hex(va), "expected_hex": expected, "observed_hex": obs,
            "meaning": meaning, "pass": ok,
        })

    # Direct E8 rel32 call scan over .text
    text = pe.text
    raw = pe.raw
    rd = text["rawptr"]
    end = rd + text["rawsize"]
    va_of_raw = pe.base + text["rva"] - rd
    targets = {start: name for name, start, _, _ in FUNCTIONS}
    targets[0x144E32200 - 0x144E32200] = None  # no-op keep dict clean
    found = {hex(t): [] for t in targets if targets[t] is not None}
    pos = rd
    while True:
        i = raw.find(b"\xe8", pos, end)
        if i < 0:
            break
        pos = i + 1
        if i + 5 > end:
            break
        rel = struct.unpack_from("<i", raw, i + 1)[0]
        callva = va_of_raw + i
        tgt = callva + 5 + rel
        if tgt in targets and targets[tgt] is not None:
            found[hex(tgt)].append(hex(callva))
    for tgt_hex in found:
        site_objs = []
        for site in found[tgt_hex]:
            rng = pe.pdata_containing(int(site, 16), rows)
            site_objs.append({"site": site, "pdata_container": rng[0] if rng else None})
        result["call_edges"][tgt_hex] = {"target_name": targets[int(tgt_hex, 16)], "count": len(site_objs), "sites": site_objs}

    # Constants used by 0x144e2d9e0
    result["constants"] = {
        "fallback_multiplier_f32_va": "0x146926338",
        "fallback_multiplier_f32_value": pe.f32(0x146926338),
        "required_coin_max_f64_va": "0x14695a190",
        "required_coin_max_f64_value": pe.f64(0x14695A190),
        "soul_icon_lease_class_registration_call": "0x144cff600 (from 0x144e29244)",
        "reward_acquire_soul_class_registration_call": "0x144d00740 (from 0x144e2ee00)",
    }

    result["checks"] = {
        "byte_assertions_total": len(BYTE_ASSERTS),
        "byte_assertions_passed": passed,
        "byte_assertions_failed": failed,
        "functions_decoded": len(FUNCTIONS),
        "functions_float_arith": [f["name"] for f in result["functions"] if f["scalar_float_arith_count"] > 0],
        "note": "Only 0x144e2d9e0 (RequiredCoin) has scalar float arithmetic; the "
                "key/ref/entry state pipeline functions have zero scalar float ops.",
    }
    result["ok"] = (failed == 0 and all(result["identity_checks"].values())
                    and all(f["linear_decode_complete"] for f in result["functions"]))
    return result


# ---------------------------------------------------------------- emulation

def do_emulate(pe):
    try:
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
        from unicorn.x86_const import (
            UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RAX, UC_X86_REG_RBX,
            UC_X86_REG_RBP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
            UC_X86_REG_R9, UC_X86_REG_RDI, UC_X86_REG_R12, UC_X86_REG_R13,
            UC_X86_REG_R14, UC_X86_REG_R15,
        )
    except Exception as exc:
        return {"ok": False, "error": "unicorn not available: %s" % exc, "tests": []}

    BASE = pe.base
    STACK = 0x70000000
    DATA = 0x10000000
    HEAP = 0x20000000
    STOP = DATA + 0x90000
    RET_STUB = DATA + 0x90010

    class Harness:
        def __init__(self):
            self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
            img = pe.image_bytes()
            self.uc.mem_map(BASE, len(img), UC_PROT_ALL)
            self.uc.mem_write(BASE, img)
            for b, sz in [(STACK, 0x200000), (DATA, 0x1000000), (HEAP, 0x1000000)]:
                self.uc.mem_map(b, sz, UC_PROT_ALL)
            self.uc.mem_write(STOP, b"\x90")
            self.uc.mem_write(RET_STUB, b"\xc3")
            self.heap = [HEAP + 0x10000]
            self.calls = []
            self.hook_stop = self.h(0x1414C51D0, lambda u: None)  # placeholder overwritten
            # remove placeholder by re-hooking harmlessly? simpler: do not use
            self.h(0x1414C51D0, self._noop)
            self.h(RET_STUB, self._ret_stub)

        def _noop(self, uc):
            self.stub(uc, 0)

        def _ret_stub(self, uc):
            self.stub(uc, uc.reg_read(UC_X86_REG_RAX))

        def h(self, addr, fn):
            return self.uc.hook_add(UC_HOOK_CODE, lambda u, a, s, ud: fn(u), begin=addr, end=addr)

        def rq(self, a):
            return struct.unpack("<Q", bytes(self.uc.mem_read(a, 8)))[0]

        def rd(self, a):
            return struct.unpack("<I", bytes(self.uc.mem_read(a, 4)))[0]

        def wq(self, a, v):
            self.uc.mem_write(a, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))

        def wd(self, a, v):
            self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

        def ret_from_hook(self, uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ra = self.rq(rsp)
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, ra)

        def stub(self, uc, rax=0):
            uc.reg_write(UC_X86_REG_RAX, rax & 0xFFFFFFFFFFFFFFFF)
            self.ret_from_hook(uc)

        def alloc_bytes(self, n):
            n = max(n, 16)
            p = self.heap[0]
            self.heap[0] = (p + n + 0x3F) & ~0xF
            self.uc.mem_write(p, b"\x00" * n)
            return p

        def alloc_helper(self, uc):
            # UE TArray realloc helper shape: rcx=elem_size, rdx=align,
            # r8=count, r9=?, [rsp+0x28]=out ptr slot, [rsp+0x30]=count,
            # [rsp+0x38]=max slot. Hook RSP points at return address.
            rsp = uc.reg_read(UC_X86_REG_RSP)
            slot = self.rq(rsp + 0x28)
            elem_size = uc.reg_read(UC_X86_REG_RCX)
            count = uc.reg_read(UC_X86_REG_R8)
            p = self.alloc_bytes(elem_size * max(count, 1))
            self.wq(slot, p)
            self.calls.append(("alloc_helper", slot, elem_size, count, p))
            self.stub(uc, p)

        def weak(self, uc):
            out = uc.reg_read(UC_X86_REG_RCX)
            src = uc.reg_read(UC_X86_REG_RDX)
            v = self.rq(src)
            self.wq(out, v)
            self.stub(uc, 0)

        def copy20(self, uc):
            dst = uc.reg_read(UC_X86_REG_RCX)
            src = uc.reg_read(UC_X86_REG_RDX)
            self.uc.mem_write(dst, bytes(self.uc.mem_read(src, 0x20)))
            self.stub(uc, dst)

        def run(self, start, rcx=0, rdx=0, r8=0, r9=0, until=STOP, count=3000000):
            rsp0 = 0x70100000 - 8
            self.wq(rsp0, STOP)
            uc = self.uc
            uc.reg_write(UC_X86_REG_RSP, rsp0)
            uc.reg_write(UC_X86_REG_RCX, rcx)
            uc.reg_write(UC_X86_REG_RDX, rdx)
            uc.reg_write(UC_X86_REG_R8, r8)
            uc.reg_write(UC_X86_REG_R9, r9)
            uc.emu_start(start, until, count=count)
            return uc.reg_read(UC_X86_REG_RIP)

    tests = []

    # ---- Test A: 0x144e30f80 key build loop (flag 0 vs flag 1)
    def test_key_build():
        h = Harness()
        inserts, allocs, memcpys, frees = [], [], [], []
        h.h(0x1414BC9E0, lambda uc: (
            inserts.append((uc.reg_read(UC_X86_REG_R8), bytes(h.uc.mem_read(uc.reg_read(UC_X86_REG_R8), 0x20)))),
            h.wd(uc.reg_read(UC_X86_REG_RDX), len(inserts) - 1),
            h.stub(uc, 0))[-1])
        h.h(0x1411C4430, lambda uc: (frees.append(uc.reg_read(UC_X86_REG_RCX)), h.stub(uc, 0))[-1])
        h.h(0x14115D520, lambda uc: (h.alloc_helper(uc), None)[-1])
        def memcpy_hook(uc):
            dst = uc.reg_read(UC_X86_REG_RCX)
            src = uc.reg_read(UC_X86_REG_RDX)
            n = uc.reg_read(UC_X86_REG_R8)
            data = bytes(uc.mem_read(src, n))
            uc.mem_write(dst, data)
            memcpys.append({"dst": dst, "src": src, "n": n, "data_hex": data.hex()})
            h.stub(uc, dst)
        h.h(0x1467D6535, memcpy_hook)

        soul_arr = DATA + 0x1000
        arr = DATA + 0x100
        souls = []
        for i in range(2):
            s = DATA + 0x2000 + i * 0x1000
            m0 = bytes([0xF0 + i]) * 16
            b0 = DATA + 0x8000 + i * 0x100
            d0 = bytes([0x10 + i, 0x11, 0x12, 0x13, 0x14][:4 + i])
            h.uc.mem_write(s + 0xA8, m0)
            h.wq(s + 0xB8, b0)
            h.wd(s + 0xC0, len(d0))
            h.wd(s + 0xC4, 8)
            h.uc.mem_write(b0, d0)
            m1 = bytes([0xE0 + i]) * 16
            b1 = DATA + 0x9000 + i * 0x100
            d1 = bytes([0x20 + i, 0x21, 0x22, 0x23, 0x24][:3 + i])
            h.uc.mem_write(s + 0xD0, m1)
            h.wq(s + 0xE0, b1)
            h.wd(s + 0xE8, len(d1))
            h.wd(s + 0xEC, 8)
            h.uc.mem_write(b1, d1)
            h.wq(soul_arr + 8 * i, s)
            souls.append({"addr": s, "marker0": m0.hex(), "data0": d0.hex(), "marker1": m1.hex(), "data1": d1.hex()})
        h.wq(arr, soul_arr); h.wd(arr + 8, 2); h.wd(arr + 12, 2)

        modes = []
        for flag in (0, 1):
            del inserts[:]; del allocs[:]; del memcpys[:]; del frees[:]
            h.heap[0] = HEAP + 0x10000
            h.uc.mem_write(DATA + 0x20000, b"\x00" * 0x400)
            rbp = STACK + 0x100000
            rsp = rbp - 0x100
            h.uc.reg_write(UC_X86_REG_RBP, rbp)
            h.uc.reg_write(UC_X86_REG_RSP, rsp)
            h.uc.reg_write(UC_X86_REG_R12, 0)
            h.uc.reg_write(UC_X86_REG_R15, DATA + 0x3000)
            h.uc.reg_write(UC_X86_REG_R13, DATA + 0x4000)
            h.uc.reg_write(UC_X86_REG_RDI, arr)
            h.uc.reg_write(UC_X86_REG_R14, flag)
            h.uc.emu_start(0x144E3101D, 0x144E31212, count=1000000)
            rec_keys = []
            ok = len(inserts) == 2 and len(memcpys) == 2
            for i, (kp, key) in enumerate(inserts):
                prefix = key[:16].hex()
                ptr = struct.unpack_from("<Q", key, 0x10)[0]
                cnt = struct.unpack_from("<I", key, 0x18)[0]
                cap = struct.unpack_from("<I", key, 0x1C)[0]
                data = bytes(h.uc.mem_read(ptr, cnt)).hex() if ptr and cnt < 64 else ""
                exp_prefix = souls[i]["marker0" if flag == 0 else "marker1"]
                exp_data = souls[i]["data0" if flag == 0 else "data1"]
                key_ok = (prefix == exp_prefix and data == exp_data and cnt == len(bytes.fromhex(exp_data)) and cap == 0)
                ok = ok and key_ok
                rec_keys.append({"prefix_hex": prefix, "buffer_ptr": hex(ptr), "count": cnt, "cap": cap,
                                 "buffer_data_hex": data, "expected_prefix": exp_prefix,
                                 "expected_data": exp_data, "pass": key_ok})
            modes.append({
                "flag": flag,
                "field_offsets_read": ("+0xa8 prefix, +0xb8 ptr, +0xc0 count" if flag == 0
                                       else "+0xd0 prefix, +0xe0 ptr, +0xe8 count"),
                "tset_inserts": len(inserts),
                "allocs": len(allocs),
                "memcpys": len(memcpys),
                "frees": len(frees),
                "keys": rec_keys,
                "pass": ok,
            })
        return {
            "test": "key_build_0x144e30f80",
            "entry_slice": "0x144e3101d..0x144e31212 (key construction loop; guards skipped by harness)",
            "description": "Real game code builds 0x20-byte per-soul keys into local TSet. "
                           "flag!=1 reads soul+0xa8..+0xc7; flag==1 reads soul+0xd0..+0xef.",
            "modes": modes,
            "pass": all(m["pass"] for m in modes),
        }
    tests.append(test_key_build())

    # ---- Test B: 0x144e2cf00 lookup helper
    def test_lookup_helper():
        h = Harness()
        state = {"idx": 2}
        h.h(0x1414167A0, lambda uc: h.stub(uc, 0x4242))
        h.h(0x144E28180, lambda uc: h.stub(uc, state["idx"]))
        map_base = DATA + 0x30000
        entries = DATA + 0x31000
        h.wq(map_base, entries)
        key = DATA + 0x5000
        h.uc.mem_write(key, bytes(range(0x20)))
        obs = []
        for idx in (2, -1):
            state["idx"] = idx
            h.run(0x144E2CF00, rcx=map_base, rdx=key)
            rax = h.uc.reg_read(UC_X86_REG_RAX)
            expected = (entries + idx * 0xA8 + 0x20) if idx >= 0 else 0
            obs.append({"lookup_index": idx, "rax": hex(rax), "expected": hex(expected), "pass": rax == expected})
        return {
            "test": "lookup_helper_0x144e2cf00",
            "entry_slice": "0x144e2cf00 whole function (0x1414167a0 and 0x144e28180 stubbed)",
            "description": "Returns entry+0x20 (the entry id field address) for a matching index, 0 if -1.",
            "cases": obs,
            "pass": all(o["pass"] for o in obs),
        }
    tests.append(test_lookup_helper())

    # ---- Test C: 0x144e309d0 add-key paths
    def test_add_key():
        h = Harness()
        state = {"lookup_calls": 0, "existing": False}
        cls_table = DATA + 0x100
        cls_rec = DATA + 0x200
        h.wq(0x14891BB00, cls_table)
        h.wd(0x14891BB08, 1)
        h.wq(cls_table, cls_rec)
        h.wq(cls_rec, 0)
        this = DATA + 0x3000
        assign = DATA + 0x4000
        key = DATA + 0x5000
        entries = DATA + 0x30000
        entry = entries
        VT = DATA + 0x90020
        h.wq(VT, RET_STUB)
        h.wd(assign + 0xC, 0)
        h.wq(this + 0x198, entries)
        # key layout: 16-byte prefix + buffer ptr at +0x10 + count at +0x18 + max at +0x1c
        keybuf = DATA + 0x6000
        h.uc.mem_write(keybuf, b"\xaa\xbb\xcc")
        h.uc.mem_write(key, bytes(range(16)) + struct.pack("<QII", keybuf, 3, 3))

        events, bcasts, binders, map_adds, tset_adds = [], [], [], [], []
        h.h(0x14141A2A0, lambda uc: h.stub(uc, 0))
        h.h(0x141502DF0, lambda uc: h.weak(uc))
        h.h(0x141166460, lambda uc: (
            events.append(h.alloc_bytes(0x60)), h.wq(events[-1], VT), h.stub(uc, events[-1]))[-1])
        h.h(0x141168230, lambda uc: h.stub(uc, 0x1234))
        h.h(0x142532C60, lambda uc: h.stub(uc, 0x10070000))
        h.h(0x144C88440, lambda uc: h.copy20(uc))
        h.h(0x14115D520, lambda uc: h.alloc_helper(uc))
        h.h(0x141385A30, lambda uc: (
            uc.mem_write(uc.reg_read(UC_X86_REG_RCX),
                         bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), 0x20 * uc.reg_read(UC_X86_REG_R8)))),
            h.stub(uc, uc.reg_read(UC_X86_REG_RCX)))[-1])
        for a in (0x1411DC6F0, 0x1411C4430, 0x141179050, 0x141151540, 0x142ED7F40):
            h.h(a, lambda uc: h.stub(uc, 0))
        h.h(0x144D53E10, lambda uc: (
            bcasts.append({"rcx": uc.reg_read(UC_X86_REG_RCX), "rdx": uc.reg_read(UC_X86_REG_RDX),
                           "r8": uc.reg_read(UC_X86_REG_R8), "r9": uc.reg_read(UC_X86_REG_R9)}),
            h.stub(uc, 0))[-1])
        h.h(0x144E2F480, lambda uc: (
            binders.append({"rcx": uc.reg_read(UC_X86_REG_RCX), "rdx": uc.reg_read(UC_X86_REG_RDX),
                            "r8": uc.reg_read(UC_X86_REG_R8), "r9": uc.reg_read(UC_X86_REG_R9)}),
            h.stub(uc, 0))[-1])
        h.h(0x144E27640, lambda uc: (
            map_adds.append({"map": uc.reg_read(UC_X86_REG_RCX), "key": uc.reg_read(UC_X86_REG_R8)}),
            h.wd(uc.reg_read(UC_X86_REG_RDX), 0), h.stub(uc, 0))[-1])
        h.h(0x144E27A50, lambda uc: (
            tset_adds.append({"tset": uc.reg_read(UC_X86_REG_RCX), "weak_pair": uc.reg_read(UC_X86_REG_R8)}),
            h.wd(uc.reg_read(UC_X86_REG_RDX), 0), h.stub(uc, 0))[-1])

        def lookup(uc):
            state["lookup_calls"] += 1
            if state["existing"] or state["lookup_calls"] >= 2:
                h.stub(uc, entry + 0x20)
            else:
                h.stub(uc, 0)
        h.h(0x144E2CF00, lookup)

        modes = []
        # Case 1: new key -> create entry, sequential id 41->42, TSet add, event, broadcast, bind
        for case in ("new_key", "existing_key_no_ref"):
            del events[:]; del bcasts[:]; del binders[:]; del map_adds[:]; del tset_adds[:]
            state["lookup_calls"] = 0
            state["existing"] = (case == "existing_key_no_ref")
            h.heap[0] = HEAP + 0x10000
            h.uc.mem_write(entries, b"\x00" * 0x400)
            h.wq(this + 0x1E8, 41)
            h.uc.mem_write(this + 0x240, b"\x00" * 8)
            h.run(0x144E309D0, rcx=this, rdx=key, r8=assign)
            rip = h.uc.reg_read(UC_X86_REG_RIP)
            if case == "new_key":
                ev_fields = [h.rq(events[0] + o) for o in range(0, 0x50, 8)] if events else []
                ok = (rip == STOP and h.rq(this + 0x1E8) == 42 and h.rq(entry + 0x20) == 42
                      and len(map_adds) == 1 and len(tset_adds) == 1 and tset_adds[0]["tset"] == entry + 0x50
                      and len(events) == 1 and len(bcasts) == 1 and bcasts[0]["rcx"] == 0x10070000 + 0x238
                      and len(binders) == 1 and binders[0]["r8"] == 42
                      and len(ev_fields) >= 10 and ev_fields[0] == 0x14793D2B8
                      and ev_fields[2] == 0x1234 and ev_fields[3] == this and ev_fields[9] == 42)
                modes.append({
                    "case": case,
                    "pass": ok,
                    "new_id_this_plus_1e8": h.rq(this + 0x1E8),
                    "entry_id_at_plus_0x20": h.rq(entry + 0x20),
                    "map_add_calls": len(map_adds),
                    "tset_add_calls": len(tset_adds),
                    "tset_add_target": hex(tset_adds[0]["tset"]) if tset_adds else None,
                    "event_object_allocated": len(events),
                    "event_qwords_0x00_to_0x48": [hex(v) for v in ev_fields],
                    "broadcast_calls": len(bcasts),
                    "broadcast_rcx": hex(bcasts[0]["rcx"]) if bcasts else None,
                    "bind_delegate_calls": len(binders),
                    "bind_delegate_id_r8": binders[0]["r8"] if binders else None,
                })
            else:
                ok = (rip == STOP and h.rq(this + 0x1E8) == 41 and len(events) == 0
                      and len(bcasts) == 0 and len(map_adds) == 0 and len(tset_adds) == 1
                      and tset_adds[0]["tset"] == entry + 0x50)
                modes.append({
                    "case": case,
                    "pass": ok,
                    "new_id_this_plus_1e8": h.rq(this + 0x1E8),
                    "map_add_calls": len(map_adds),
                    "tset_add_calls": len(tset_adds),
                    "tset_add_target": hex(tset_adds[0]["tset"]) if tset_adds else None,
                    "event_object_allocated": len(events),
                    "broadcast_calls": len(bcasts),
                })
        return {
            "test": "add_key_ref_0x144e309d0",
            "entry_slice": "0x144e309d0 whole function (engine helpers stubbed; FObjectKey class guard uses fake class table)",
            "description": "Absent key: map add -> id=++this+0x1e8 at entry+0x20 -> ref inserted into "
                           "entry+0x50 TSet -> event object (vtable 0x14793d2b8, id at +0x48) -> broadcast "
                           "world+0x238 -> bind/verify. Existing key with empty ref TSet only adds ref.",
            "cases": modes,
            "pass": all(m["pass"] for m in modes),
        }
    tests.append(test_add_key())

    # ---- Test D: 0x144e336b0 release-key paths
    def test_release_key():
        h = Harness()
        state = {"lookup": 0}
        h.h(0x1414167A0, lambda uc: h.stub(uc, 0x111))
        h.h(0x144E28180, lambda uc: h.stub(uc, state["lookup"]))
        h.h(0x144C88440, lambda uc: h.copy20(uc))
        h.h(0x144DDD610, lambda uc: h.stub(uc, DATA + 0x50000))
        for a in (0x142ECFBB0, 0x144C31740, 0x1411C4430, 0x142ED7F40, 0x142EC7FE0,
                  0x144C5C2A0, 0x144CEEB40, 0x141151540, 0x1467CA450):
            h.h(a, lambda uc: h.stub(uc, 0))
        rec = {}
        def rec_hook(name, extra=None):
            def fn(uc):
                entry = {"rcx": uc.reg_read(UC_X86_REG_RCX), "rdx": uc.reg_read(UC_X86_REG_RDX),
                         "r8": uc.reg_read(UC_X86_REG_R8)}
                if extra:
                    entry.update(extra(uc))
                rec.setdefault(name, []).append(entry)
                h.stub(uc, 0)
            return fn
        h.h(0x144E34120, rec_hook("remove_entry_0x144e34120"))
        h.h(0x144E33FD0, rec_hook("remove_tset_elem_0x144e33fd0"))
        h.h(0x144489B50, rec_hook("broadcast_0x144489b50"))

        this = DATA + 0x3000
        entries = DATA + 0x30000
        entry = entries
        key = DATA + 0x5000
        weakptr = DATA + 0x6000
        elem = DATA + 0x31000
        bucket = DATA + 0x31200
        weakval = 0x1122334455667788
        keybuf = DATA + 0x6100
        h.uc.mem_write(keybuf, b"\x01\x02\x03")
        h.uc.mem_write(key, bytes(range(16)) + struct.pack("<QII", keybuf, 3, 3))

        def reset():
            for v in rec.values():
                v.clear()
            h.uc.mem_write(entries, b"\x00" * 0x1000)
            h.wq(this + 0x198, entry)
            h.wq(this + 0x1e8, 41)
            h.wq(entry + 0x20, 7)
            h.wq(entry + 0x28, 0)
            h.wq(weakptr, weakval)
            h.wq(entry + 0x50, elem)
            h.wd(entry + 0x58, 1)
            h.wd(entry + 0x84, 0)
            h.wq(entry + 0x90, bucket)
            h.wd(entry + 0x98, 1)
            h.wd(elem, weakval & 0xFFFFFFFF)
            h.wd(elem + 4, weakval >> 32)
            h.wq(elem + 0x18, 0xAAAA)
            h.wd(elem + 0x20, 0xFFFFFFFF)
            h.wd(bucket, 0)
            h.wq(DATA + 0x50028, 5)
        modes = []
        for case in ("single_last_ref", "multi_ref_decrement", "missing_key"):
            reset()
            state["lookup"] = 0
            if case == "multi_ref_decrement":
                h.wd(entry + 0x58, 2)
            if case == "missing_key":
                state["lookup"] = -1
            rip = h.run(0x144E336B0, rcx=this, rdx=key, r8=weakptr)
            counter = h.rq(DATA + 0x50028)
            if case == "missing_key":
                ok = (rip == STOP and counter == 5 and not rec.get("remove_entry_0x144e34120")
                      and not rec.get("remove_tset_elem_0x144e33fd0")
                      and not rec.get("broadcast_0x144489b50"))
            elif case == "single_last_ref":
                re = rec.get("remove_entry_0x144e34120", [])
                bc = rec.get("broadcast_0x144489b50", [])
                ok = (rip == STOP and counter == 6 and len(re) == 1 and re[0]["rcx"] == this + 0x198
                      and re[0]["rdx"] == key and len(bc) == 1 and bc[0]["rcx"] == this + 0x30
                      and bc[0]["rdx"] == 0xAAAA and bc[0]["r8"] == 0
                      and not rec.get("remove_tset_elem_0x144e33fd0"))
            else:
                rt = rec.get("remove_tset_elem_0x144e33fd0", [])
                bc = rec.get("broadcast_0x144489b50", [])
                ok = (rip == STOP and counter == 6 and len(rt) == 1 and rt[0]["rcx"] == entry + 0x50
                      and rt[0]["rdx"] == weakptr and len(bc) == 1 and bc[0]["rcx"] == this + 0x30
                      and bc[0]["rdx"] == 0xAAAA and bc[0]["r8"] == 0
                      and not rec.get("remove_entry_0x144e34120"))
            modes.append({
                "case": case,
                "pass": ok,
                "counter_at_this_plus_1f0_entry_plus_0x28": counter,
                "remove_entry_calls": len(rec.get("remove_entry_0x144e34120", [])),
                "remove_tset_elem_calls": len(rec.get("remove_tset_elem_0x144e33fd0", [])),
                "broadcast_calls": len(rec.get("broadcast_0x144489b50", [])),
                "broadcast_args": [{"rcx": hex(v["rcx"]), "rdx": hex(v["rdx"]), "r8": hex(v["r8"])}
                                   for v in rec.get("broadcast_0x144489b50", [])],
            })
        return {
            "test": "remove_key_ref_0x144e336b0",
            "entry_slice": "0x144e336b0 whole function (hash/lookup/counter-map/broadcast stubbed; TSet scan runs on fake entry)",
            "description": "Increments per-lease counter map (this+0x1f0 -> entry+0x28 int) on every "
                           "matched ref removal; last live ref (count-free==1) takes whole key entry out "
                           "of map and broadcasts; multi ref removes one TSet element and broadcasts.",
            "cases": modes,
            "pass": all(m["pass"] for m in modes),
        }
    tests.append(test_release_key())

    # ---- Test E: 0x144e2d9e0 RequiredCoin
    def test_required_coin():
        h = Harness()
        state = {"progress": 0, "mult": 0}
        h.h(0x144E2DC40, lambda uc: h.stub(uc, state["progress"]))
        h.h(0x144E0AB30, lambda uc: h.stub(uc, state["mult"]))
        def finite_hook(uc):
            uc.reg_write(UC_X86_REG_RAX, 1)
            uc.reg_write(UC_X86_REG_RIP, 0x144E2DA32)
        h.h(0x144E2DA2C, finite_hook)
        this = DATA + 0x3000
        soul = DATA + 0x4000
        mult = DATA + 0x5000
        cases = []
        cfg = [
            ("fallback_1.0_positive", 0, 0, 50, 50),
            ("fallback_1.0_negative_source", 0, 0, -7, 0),
            ("multiplier_1.5_7.5_to_10_floor", 1, 1.5, 7, 10),
            ("multiplier_1.5_13.5_to_13_floor", 1, 1.5, 9, 13),
            ("multiplier_0.5_0.5_to_0_floor", 1, 0.5, 1, 0),
            ("negative_multiplier_guarded_to_1.0", 1, -1.5, 10, 10),
            ("clamp_to_int32_max", 1, 1.5, 0x7FFFFFFF, 0x7FFFFFFF),
        ]
        for name, use_prog, mult_val, req, expected in cfg:
            state["progress"] = this if use_prog else 0
            state["mult"] = mult
            if use_prog:
                h.uc.mem_write(mult + 0x40, struct.pack("<f", mult_val))
            h.wd(soul + 0xF0, req & 0xFFFFFFFF if req >= 0 else (req & 0xFFFFFFFF))
            h.uc.mem_write(soul + 0xF0, struct.pack("<i", req))
            h.run(0x144E2D9E0, rcx=this, rdx=soul)
            rax = h.uc.reg_read(UC_X86_REG_RAX)
            signed = rax - (1 << 64) if rax & (1 << 63) else rax
            if signed >= (1 << 31):
                signed -= (1 << 32)
            ok = signed == expected
            cases.append({
                "case": name, "progress_present": bool(use_prog),
                "multiplier_f32": mult_val if use_prog else None,
                "raw_soul_plus_0xf0": req, "expected": expected,
                "observed": signed, "pass": ok,
            })
        return {
            "test": "required_coin_0x144e2d9e0",
            "entry_slice": "0x144e2d9e0 whole function (progress provider and __finite call stubbed; real FP math executes)",
            "description": "RequiredCoin = floor(max(0, (int)soul+0xf0) * mult) via roundpd imm=1; "
                           "mult = progress->0x144e0ab30->+0x40 f32 or 1.0 fallback; non-finite/negative "
                           "mult falls back to 1.0; result min(2147483647.0), max(0.0), cvttsd2si.",
            "cases": cases,
            "pass": all(c["pass"] for c in cases),
        }
    tests.append(test_required_coin())

    return {
        "ok": all(t["pass"] for t in tests),
        "tests_total": len(tests),
        "tests_passed": sum(1 for t in tests if t["pass"]),
        "tests": tests,
        "limitations": [
            "Engine helpers (allocator, hash, weak pointer, TSet add, event factory, "
            "0x144c88440 copy, broadcast, counter-map lookup) are stubbed by hooks.",
            "0x144e30f80 key loop test starts at 0x144e3101d after the guard block; "
            "guards (class flags, this+0x240, assignment ptr) are covered statically.",
            "Micro-emulation is host verification, not a game/console runtime trace.",
        ],
    }


def build_findings(pe, check, emu):
    # Static summary for one place where peer reviewers can read the answer.
    f = {x["name"]: x for x in check["functions"]}
    return {
        "scope": "p41 agent-18: U02 residual assignment/interact-point state pipeline",
        "exe": {"path": pe.path, "sha256": pe.sha256, "size": pe.size, "image_base": hex(pe.base)},
        "static": {
            "state_pipeline_functions": {
                "0x144e30f80": "Resync keys for lease: sweep expired (0x144e319c0) -> build local "
                               "0x20-byte key TSet from soul array (+0xa8/+0xb8/+0xc0 for flag!=1, "
                               "+0xd0/+0xe0/+0xe8 for flag==1) -> release lease refs from all matching "
                               "entries via 0x144e336b0 -> increment this+0x1f0 lease counter -> add "
                               "lease refs for each key via 0x144e309d0. No float weights.",
                "0x144e33a40": "Sweep + release all key refs held by an old assignment object: scan "
                               "this+0x198 entries whose +0x50 TSet contains old lease weak ptr; copy "
                               "keys; increment this+0x1f0 lease counter per removed key; call "
                               "0x144e336b0 per key. No float weights.",
                "0x144e309d0": "Add lease ref for one key: guards; lookup this+0x198 via 0x144e2cf00. "
                               "Absent: 0x144e27640 map add; id = ++*(this+0x1e8) stored at entry+0x20; "
                               "insert lease weak ref into entry+0x50 TSet (0x144e27a50); allocate 0x50 "
                               "event object (vtable 0x14793d2b8; weak subsystem pair +0x18..+0x27, key "
                               "copy +0x28..+0x47, id +0x48); broadcast via 0x144d53e10(world+0x238,...); verify "
                               "lookup; store event handle at entry+0x28/+0x30; 0x144e2f480 post-broadcast settle. "
                               "Existing: scan entry+0x50 TSet by lease weak key, return if present, "
                               "else insert into entry+0x50. No float weights.",
                "0x144e336b0": "Remove lease ref for one key: lookup; scan entry+0x50 TSet for lease "
                               "weak key; increment this+0x1f0 counter entry+0x28; resolve delegate object "
                               "(entry+0x28 -> 0x142ecfbb0 class 0x144c31740); if live refs (count-free)==1 "
                               "take whole entry out of map (0x144e34120) and broadcast 0x144489b50; else "
                               "remove one TSet element (0x144e33fd0) and broadcast.",
                "0x144e319c0": "Sweep this+0x198 entries; for each entry iterate +0x50 TSet, drop "
                               "elements where 0x141505fd0(weakptr+0x10) reports expired; collect key+weak "
                               "copies stride 0x28 and call 0x144e336b0 for remaining live refs.",
                "0x144e2cf00": "Hash key (0x1414167a0) + table lookup (0x144e28180) over stride-0xa8 "
                               "map at this+0x198; returns entry+0x20 (id field pointer) or 0.",
                "0x144e291f0": "UObject construction thunk: calls class getter 0x144cff600 whose "
                               "class name string is 'BCS_SoulIconLease' at 0x147921218, constructs object "
                               "(outer=param_1, param3=0x40); NOT an array constructor (corrects agent-41).",
            },
            "data_layout": {
                "this+0x198": "TSet/Map (stride 0xa8 entries): +0x00 key (0x20 bytes), +0x20 sequential "
                              "qword id, +0x28 event/delegate handle/object (qword), +0x30 TArray/struct "
                              "(0x20 bytes), +0x50 TSet of lease weak refs (0x50-byte TSet, elements "
                              "stride 0x28: weak key 8 bytes at +0x00/+0x04, 0x18-byte payload "
                              "at +0x08..+0x1f (weak/pair copies), next int at +0x20), +0xa0 hash chain next int.",
                "this+0x1e8": "qword next sequential key-entry id (incremented on new entry).",
                "this+0x1f0": "Map (stride 0x38) keyed by 8-byte lease weak ptr pair at +0/+0x04, "
                              "int counter at +0x28 incremented per key added/removed/reapplied.",
                "this+0x240": "byte flag guarding 0x144e30f80 / 0x144e309d0.",
                "key_0x20": "{16-byte prefix from soul+0xa8 (flag!=1) or +0xd0 (flag==1); "
                            "byte buffer ptr at +0x10 deep-copied from soul+0xb8 (count +0xc0) or "
                            "soul+0xe0 (count +0xe8); +0x18 count; +0x1c capacity}. Structurally an "
                            "FString-like 16-byte prefix + TArray<uint8>-like buffer; exact asset "
                            "property names not yet mapped (hypothesis: FString/soft tag + byte blob).",
            },
            "interact_point_reward_bridge": {
                "0x144e2ee00": "Copies soul+0x40/+0x48, +0x50/+0x58, +0x60/+0x68, +0x80/+0x88, "
                               "+0x90/+0x98 into 16-byte ref-counted descriptor pairs at out+0x00.. "
                               "out+0x78; duplicates soul+0x40/+0x48 into out+0x50; selects soul+0x50 "
                               "or +0x70 pair by 0x141205d30(soul+0x70) into out+0x60; stores "
                               "0x0100 at out+0x80; builds TArray at out+0x88 with new "
                               "BCS_RewardEffect_AcquireSoul (class reg 0x144d00740) whose +0x60 = "
                               "qword soul+0x34; out+0xa8 = 0x144e2d9e0 RequiredCoin; out+0xac = "
                               "qword soul+0x34 (SoulID copy).",
                "0x144e2d9e0": "RequiredCoin (int) = floor(max(0,(int)soul+0xf0) * mult) via ROUNDPD imm=1; "
                               "mult from progress->0x144e0ab30+0x40 f32, fallback 1.0 at 0x146926338, "
                               "guarded finite/>=0, clamped to 2147483647.0 (0x14695a190).",
                "0x144e15480": "ActivateInteractPoints: resets actor+0x2f0..0x39f fields for all actors "
                               "at this+0xb0; then for each set bit in stride-200 record TSet, matches "
                               "actor with *(char*)(actor+0x2a8)==record[0], copies eight 16-byte "
                               "descriptor pairs (actor+0x2f0..0x36f), byte flags (+0x370/+0x371), "
                               "TArray at +0x378 (ptr/count/max +0x380/+0x384), qwords +0x388/+0x390 "
                               "and +0x398 / +0x39c; calls 0x144d19c10(actor).",
                "0x144d26590": "RefreshSoulInteractPoints: for each search actor record (stride 0x14: "
                               "weak actor +0, soul id +8, flag +0x10), predicate 0x144e2a800; if "
                               "eligible resolves soul 0x144e2d440, calls 0x144e2ee00, moves reward "
                               "effect TArray from temp+0x88 into actor+0x378 (count actor+0x380).",
                "relation_to_U02": "The assignment state pipeline (0x144e30f80/309d0/336b0/33a40) "
                                   "operates only on 0x20-byte keys, weak refs, ids and integer counters. "
                                   "Reward derivation and RequiredCoin happen later in 0x144e2ee00/0x144e2d9e0 "
                                   "when building interact-point data. No per-soul draw weight is consumed "
                                   "in these functions.",
            },
            "draw_weight_note": "Cooked soul assets expose DrawWeight (54 assets: 10/5/15/20 values, "
                                "draw_series_counts), RequiredCoin, bGuaranteedWhenAvailable, "
                                "FixedSpotCandidates, AppearCondition. DrawWeight is asset-side only; "
                                "it is not read in the state pipeline; its consumer must be the draw "
                                "selection path (agent-13 / 0x144e2c080 territory) - not rechecked here.",
            "dossier_corrections": [
                "0x144e291f0 is the BCS_SoulIconLease UObject construction thunk (calls 0x144cff600), "
                "not an Array constructor.",
                "0x144e30f80 and 0x144e33a40 are lease key-ref resync/release pipelines over a "
                "stride-0xa8 map (+0x198) and per-lease integer counter map (+0x1f0); they do not "
                "compute or merge per-soul float weights.",
                "DemoBuild stub 0x144480680 bytes are 32 c0 c3 cc (xor al,al; ret; int3), not 33 c0 c3.",
                "Entry+0x50 is the only lease-weak-ref TSet in the stride-0xa8 entry; 0x144e2cf00 "
                "returns entry+0x20, so +0x30 offsets relative to that pointer are entry+0x50.",
            ],
        },
        "probe": {
            "check_ok": check["ok"],
            "emulation_ok": emu.get("ok") if emu else None,
            "emulation_tests_passed": emu.get("tests_passed") if emu else None,
            "emulation_tests_total": emu.get("tests_total") if emu else None,
        },
        "limitations": [
            "Exact cooked-asset property names for soul+0xa8/+0xb8 and +0xd0/+0xe0 are unconfirmed; "
            "struct layout and field offsets are statically and dynamically verified.",
            "Function ranges for 0x144e30f80/0x144e33a40/0x144e309d0/0x144e336b0 come from terminal "
            "disassembly; pdata rows cover only leading fragments (recorded in probe JSON).",
            "Direct call-edge scan cannot see vtable/indirect references.",
            "No PS4 hardware or runtime capture was performed; this is static + host Unicorn evidence.",
        ],
    }


def main():
    ap = argparse.ArgumentParser(description="p41 agent-18 probe (U02 assignment state pipeline)")
    ap.add_argument("--exe", default=DEFAULT_EXE, help="path to original Shipping exe")
    ap.add_argument("--mode", choices=["check", "emulate", "all"], default="all")
    ap.add_argument("--out", default=None, help="output JSON path (default <repo>/analysis/rev/p41_agent18_probe.json)")
    ap.add_argument("--findings-out", default=None, help="findings JSON path (default <repo>/analysis/rev/p41_agent18_findings.json)")
    args = ap.parse_args()

    repo = Path(__file__).resolve().parents[2]
    out = Path(args.out) if args.out else repo / "analysis" / "rev" / "p41_agent18_probe.json"
    fout = Path(args.findings_out) if args.findings_out else repo / "analysis" / "rev" / "p41_agent18_findings.json"
    if not os.path.exists(args.exe):
        print("ERROR: exe not found: %s" % args.exe)
        sys.exit(2)
    pe = PEImage(args.exe)
    check = do_check(pe) if args.mode in ("check", "all") else None
    emu = do_emulate(pe) if args.mode in ("emulate", "all") else None
    doc = {
        "schema": "p41_agent18_probe.v1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": "tools/rev/p41_agent18_probe.py",
        "task": "p41",
        "agent": 18,
        "role": "helper",
        "exe": {"path": pe.path, "sha256": pe.sha256, "size": pe.size, "image_base": hex(pe.base)},
        "deps": {
            "pefile": getattr(pefile, "__version__", "unknown"),
            "capstone": getattr(capstone, "__version__", "unknown"),
            "unicorn": getattr(__import__("unicorn"), "__version__", "unknown") if emu else None,
        },
        "check": check,
        "emulation": emu,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print("wrote %s (%d bytes)" % (out, out.stat().st_size))
    if check is not None:
        print("check: ok=%s byte_assertions=%d/%d functions=%d float_arith=%s" % (
            check["ok"], check["checks"]["byte_assertions_passed"],
            check["checks"]["byte_assertions_total"], check["checks"]["functions_decoded"],
            check["checks"]["functions_float_arith"]))
    if emu is not None:
        print("emulation: ok=%s tests=%d/%d" % (emu.get("ok"), emu.get("tests_passed", 0), emu.get("tests_total", 0)))
        for t in emu.get("tests", []):
            print("  test %-32s pass=%s" % (t.get("test"), t.get("pass")))
    if check is not None and emu is not None:
        findings = build_findings(pe, check, emu)
        fout.parent.mkdir(parents=True, exist_ok=True)
        fout.write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
        print("wrote %s (%d bytes)" % (fout, fout.stat().st_size))
    ok = (check is None or check["ok"]) and (emu is None or emu.get("ok"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
