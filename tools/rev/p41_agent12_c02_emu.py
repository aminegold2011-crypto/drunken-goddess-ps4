#!/usr/bin/env python3
"""p41 helper agent-12: C02 (U04 challenge-eligible-souls branch) real-body
Unicorn vectors for SearchMode eligibility and unique valid-soul counting.

Executes the original shipping x86-64 bodies of:
  * 0x144e2f600..0x144e2f81f  Soul eligible-for-search gate (150 insns).
  * 0x144dcdac0..0x144dcdc29  count of unique valid elements in a TArray
    (called by the obj+0x124 branch; filter bytes +0x30/+0x48/+0x49 and
    unique key at +0x34 are all in this real body).

Only the following leaf/engine calls are replaced by deterministic stubs
(logged per vector):
  0x144e2dc40  progress getter          -> scenario progress pointer or null
  0x144e0c540  final-level/challenge    -> scenario bool
  0x1418274d0  count-map lookup         -> scenario owned[key] pointer or null
  0x144e0bdb0  flag predicate           -> scenario bool
  0x14115d520  TArray reserve helper    -> heap buffer; writes ptr/max
  0x1467d6535  memcpy                   -> byte copy
  0x1411c4430  free                     -> no-op (logged)
  0x141265780  TSet insert              -> set semantics; updates [rcx+8]=n,
                                           [rcx+0x34]=0 so the real caller's
                                           [base+8]-[base+0x34] returns unique n
  0x1411400d0, 0x141151160 (TSet cleanup) and 0x1467ca450 (__security_check_cookie)
                                        -> ret (expected unreachable/benign; logged)

The expected result of every vector is computed independently by a pure
Python reference model of the recovered rules; observed Unicorn return value
must match. No original game file is copied into the repo.

Usage:
  python tools/rev/p41_agent12_c02_emu.py --check
  python tools/rev/p41_agent12_c02_emu.py --emit [--out analysis/rev/p41_agent12_c02_vectors.json]
  python tools/rev/p41_agent12_c02_emu.py --list

Dependencies (PyPI): pefile, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
    UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
    UC_X86_REG_RIP,
)

SCHEMA = "dgps4.rev.p41_agent12_c02_vectors/1"
TOOL = "tools/rev/p41_agent12_c02_emu.py"
EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_BASE = 0x140000000

ENTRY = 0x144E2F600
ENTRY_END = 0x144E2F81F
COUNT_ENTRY = 0x144DCDAC0
COUNT_END = 0x144DCDC29

# Leaf helpers stubbed in the Unicorn host.
STUB_FREE = 0x1411C4430
STUB_MEMCPY = 0x1467D6535
STUB_ALLOC_ARRAY = 0x14115D520
STUB_COOKIE = 0x1467CA450
STUB_MAP_LOOKUP = 0x1418274D0
STUB_PROGRESS = 0x144E2DC40
STUB_CHALLENGE = 0x144E0C540
STUB_FLAG = 0x144E0BDB0
STUB_TSET_INSERT = 0x141265780
STUB_TSET_FREE_A = 0x1411400D0
STUB_TSET_FREE_B = 0x141151160

STUB_ADDRS = {
    STUB_FREE: "free",
    STUB_MEMCPY: "memcpy",
    STUB_ALLOC_ARRAY: "array_reserve",
    STUB_COOKIE: "security_check_cookie",
    STUB_MAP_LOOKUP: "count_map_lookup",
    STUB_PROGRESS: "progress_getter",
    STUB_CHALLENGE: "challenge_mode_predicate",
    STUB_FLAG: "flag_predicate",
    STUB_TSET_INSERT: "tset_insert",
    STUB_TSET_FREE_A: "tset_cleanup_a",
    STUB_TSET_FREE_B: "tset_cleanup_b",
}

# Raw-bytes anchors inside the real bodies. (va, hex, note)
ANCHORS = [
    (0x144E2F600, "48895c2408", "entry: mov [rsp+8],rbx"),
    (0x144E2F616, "4533e4", "xor r12d,r12d"),
    (0x144E2F619, "418be9", "mov ebp,r9d (phase)"),
    (0x144E2F624, "418bd8", "mov ebx,r8d (stage)"),
    (0x144E2F627, "488bfa", "mov rdi,rdx (obj)"),
    (0x144E2F62A, "4c8bf1", "mov r14,rcx (this)"),
    (0x144E2F630, "4885d2", "test rdx,rdx"),
    (0x144E2F633, "0f8488000000", "je return_false (null obj)"),
    (0x144E2F639, "40387230", "cmp byte [rdx+0x30],sil (enabled)"),
    (0x144E2F643, "807a3c01", "cmp byte [rdx+0x3c],1 (repeatable/unique bypass)"),
    (0x144E2F649, "488b5234", "mov rdx,[rdx+0x34] (soul id key)"),
    (0x144E2F64D, "4883c178", "add rcx,0x78 (count map)"),
    (0x144E2F651, "e87a7e9ffc", "call 0x1418274d0 count map"),
    (0x144E2F659, "740c", "je passed_count_gate"),
    (0x144E2F65B, "8b00", "mov eax,[rax] count"),
    (0x144E2F65D, "85c0", "test eax,eax"),
    (0x144E2F65F, "410f48c4", "cmovs eax,r12d (clamp negative to 0)"),
    (0x144E2F663, "85c0", "test eax,eax"),
    (0x144E2F665, "7f5a", "jg reject (owned count > 0)"),
    (0x144E2F667, "498bce", "mov rcx,r14 (this)"),
    (0x144E2F66A, "e8d1e5ffff", "call 0x144e2dc40 progress"),
    (0x144E2F672, "741a", "je no_challenge_mode"),
    (0x144E2F674, "488bc8", "mov rcx,rax (progress)"),
    (0x144E2F677, "e8c4cefdff", "call 0x144e0c540 final-level/challenge"),
    (0x144E2F67C, "84c0", "test al,al"),
    (0x144E2F67E, "740e", "je no_challenge_mode"),
    (0x144E2F680, "39b798010000", "cmp dword [rdi+0x198],esi (esi=0)"),
    (0x144E2F686, "41b701", "mov r15b,1"),
    (0x144E2F689, "e909010000", "jmp 0x144e2f797 (shared jne tests ZF from cmp)"),
    (0x144E2F68E, "4532ff", "xor r15b,r15b"),
    (0x144E2F691, "399f08010000", "cmp dword [rdi+0x108],ebx (min level)"),
    (0x144E2F697, "7f28", "jg reject"),
    (0x144E2F699, "48638718010000", "movsxd rax,dword [rdi+0x118] stage count"),
    (0x144E2F6A4, "488b8f10010000", "mov rcx,[rdi+0x110] stages ptr"),
    (0x144E2F6B4, "3919", "cmp dword [rcx],ebx"),
    (0x144E2F6DC, "39af20010000", "cmp dword [rdi+0x120],ebp (min phase)"),
    (0x144E2F6E2, "7fdd", "jg reject"),
    (0x144E2F6E4, "39b724010000", "cmp dword [rdi+0x124],esi (challenge need)"),
    (0x144E2F6EA, "0f8ead000000", "jle skip_challenge_gate"),
    (0x144E2F6F0, "498bce", "mov rcx,r14 (this)"),
    (0x144E2F6F3, "e848e5ffff", "call 0x144e2dc40 progress"),
    (0x144E2F6FB, "0f847d000000", "je reject (progress null)"),
    (0x144E2F701, "486398e8020000", "movsxd rbx,dword [rax+0x2e8] progress array count"),
    (0x144E2F708, "488bb0e0020000", "mov rsi,[rax+0x2e0] progress array ptr"),
    (0x144E2F714, "895c2448", "mov [rsp+0x48],ebx local TArray count"),
    (0x144E2F748, "e8d3dd32fc", "call 0x14115d520 reserve copy array"),
    (0x144E2F75C, "e8d46d9a01", "call 0x1467d6535 memcpy"),
    (0x144E2F761, "8b9f24010000", "mov ebx,dword [rdi+0x124] need"),
    (0x144E2F76C, "be01000000", "mov esi,1"),
    (0x144E2F771, "e84ae3f9ff", "call 0x144dcdac0 unique valid count"),
    (0x144E2F776, "3bc3", "cmp eax,ebx"),
    (0x144E2F778, "7c04", "jl reject"),
    (0x144E2F77A, "32db", "xor bl,bl (pass flag)"),
    (0x144E2F77E, "b301", "mov bl,1 (reject flag)"),
    (0x144E2F780, "40f6c601", "test sil,1"),
    (0x144E2F790, "e89b4c39fc", "call 0x1411c4430 free local array"),
    (0x144E2F795, "84db", "test bl,bl"),
    (0x144E2F797, "0f8524ffffff", "jne return_false"),
    (0x144E2F79D, "488b9f28010000", "mov rbx,[rdi+0x128] RequiredSoulIDs ptr"),
    (0x144E2F7A4, "48638730010000", "movsxd rax,dword [rdi+0x130] RequiredSoulIDs count"),
    (0x144E2F7B7, "498d4e78", "lea rcx,[r14+0x78] count map"),
    (0x144E2F7BB, "e8107d9ffc", "call 0x1418274d0 owned count lookup"),
    (0x144E2F7C3, "0f84f8feffff", "je reject (missing required soul)"),
    (0x144E2F7CD, "410f48c4", "cmovs eax,r12d"),
    (0x144E2F7D3, "0f8ee8feffff", "jle reject (owned <= 0)"),
    (0x144E2F7E2, "4584ff", "test r15b,r15b (challenge mode skips flag)"),
    (0x144E2F7E7, "4c39a738010000", "cmp qword [rdi+0x138],r12 (flag ptr)"),
    (0x144E2F7EE, "7428", "je success"),
    (0x144E2F7F0, "498bce", "mov rcx,r14"),
    (0x144E2F7F3, "e848e4ffff", "call 0x144e2dc40 progress"),
    (0x144E2F7FB, "0f84c0feffff", "je reject (progress null)"),
    (0x144E2F808, "488bc8", "mov rcx,rax"),
    (0x144E2F80B, "e8a0c5fdff", "call 0x144e0bdb0 flag predicate"),
    (0x144E2F810, "84c0", "test al,al"),
    (0x144E2F812, "0f84a9feffff", "je reject"),
    (0x144E2F818, "b001", "mov al,1 success"),
    (0x144E2F81A, "e9a4feffff", "jmp epilogue"),
    (0x144E2F81F, "cc", "int3 padding"),
    # 0x144dcdac0 real-body anchors
    (0x144DCDAC0, "48895c2408", "count entry: mov [rsp+8],rbx"),
    (0x144DCDAF1, "4533ff", "xor r15d,r15d"),
    (0x144DCDAF4, "48634108", "movsxd rax,dword [rcx+8] count"),
    (0x144DCDB0D, "488d34c3", "lea rsi,[rbx+rax*8] end ptr"),
    (0x144DCDB34, "4c8b03", "mov r8,[rbx] element ptr"),
    (0x144DCDB3A, "7426", "je skip null"),
    (0x144DCDB3C, "41387830", "cmp byte [r8+0x30],dil"),
    (0x144DCDB40, "7420", "je skip disabled"),
    (0x144DCDB42, "41387848", "cmp byte [r8+0x48],dil"),
    (0x144DCDB46, "741a", "je skip flag48=0"),
    (0x144DCDB48, "41387849", "cmp byte [r8+0x49],dil"),
    (0x144DCDB4C, "7514", "jne skip flag49!=0"),
    (0x144DCDB4E, "4983c034", "add r8,0x34 key ptr"),
    (0x144DCDB5D, "e81e7c49fc", "call 0x141265780 TSet insert"),
    (0x144DCDB6F, "448b751b", "mov r14d,[rbp+0x1b] TSet free/base field"),
    (0x144DCDB73, "8b7def", "mov edi,[rbp-0x11] TSet total field"),
    (0x144DCDBFB, "412bfe", "sub edi,r14d (unique count)"),
    (0x144DCDC28, "c3", "ret"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_text_and_sections(pe: pefile.PE, raw: bytes):
    secs = []
    for s in pe.sections:
        n = s.Name.rstrip(b"\x00").decode("ascii", "replace")
        va = pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress
        d = raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
        secs.append({"name": n, "va": va, "size": len(d), "data": d,
                     "vsize": s.Misc_VirtualSize})
    return secs


def section_for(secs, va):
    for s in secs:
        if s["va"] <= va < s["va"] + s["size"]:
            return s
    raise ValueError(f"VA {va:#x} not in any raw section")


def read_va(secs, va, n):
    s = section_for(secs, va)
    o = va - s["va"]
    return s["data"][o:o + n]


def pdata_records(pe: pefile.PE, raw: bytes, base: int):
    d = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    secs = load_text_and_sections(pe, raw)
    rawrec = read_va(secs, base + d.VirtualAddress, d.Size)
    out = []
    for i in range(d.Size // 12):
        b, e, u = struct.unpack_from("<III", rawrec, i * 12)
        if b == 0 and e == 0:
            continue
        out.append((base + b, base + e, base + u))
    out.sort()
    return out


def static_check():
    """Verify exe identity and raw-byte anchors; return (facts, errors)."""
    errors = []
    if not EXE.exists():
        return None, [f"shipping exe not found: {EXE}"]
    raw = EXE.read_bytes()
    sha = sha256_bytes(raw)
    if len(raw) != EXPECTED_SIZE:
        errors.append(f"size {len(raw)} != {EXPECTED_SIZE}")
    if sha != EXPECTED_SHA256:
        errors.append(f"sha256 {sha} != {EXPECTED_SHA256}")
    pe = pefile.PE(data=raw, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    if base != EXPECTED_BASE:
        errors.append(f"image base {base:#x} != {EXPECTED_BASE:#x}")
    secs = load_text_and_sections(pe, raw)
    anchors_out = []
    for va, hx, note in ANCHORS:
        got = read_va(secs, va, len(bytes.fromhex(hx))).hex()
        ok = got == hx
        if not ok:
            errors.append(f"anchor {va:#x}: {got} != {hx} ({note})")
        anchors_out.append({"va": f"0x{va:x}", "bytes": hx, "note": note, "ok": ok})
    # Function body hashes and pdata records.
    recs = pdata_records(pe, raw, base)
    chain = [(0x1444679B0, 0x144467ABC), (0x144467ABC, 0x144467D87), (0x144467D87, 0x1444692FA)]
    entry_recs = [r for r in recs if r[0] <= ENTRY < r[1]]
    count_recs = [r for r in recs if r[0] <= COUNT_ENTRY < r[1]]
    if not entry_recs:
        errors.append("no .pdata record covers 0x144e2f600")
    if not count_recs:
        errors.append("no .pdata record covers 0x144dcdac0")
    entry_bounds = [f"0x{entry_recs[0][0]:x}", f"0x{entry_recs[0][1]:x}"] if entry_recs else None
    count_bounds = [f"0x{count_recs[0][0]:x}", f"0x{count_recs[0][1]:x}"] if count_recs else None
    if entry_bounds != [f"0x{ENTRY:x}", f"0x{ENTRY_END:x}"]:
        errors.append(f"entry pdata bounds {entry_bounds}")
    if count_bounds != [f"0x{COUNT_ENTRY:x}", f"0x{COUNT_END:x}"]:
        errors.append(f"count pdata bounds {count_bounds}")
    entry_bytes = read_va(secs, ENTRY, ENTRY_END - ENTRY)
    count_bytes = read_va(secs, COUNT_ENTRY, COUNT_END - COUNT_ENTRY)
    facts = {
        "exe_size": len(raw),
        "exe_sha256": sha,
        "image_base": f"0x{base:x}",
        "entry": {"va": f"0x{ENTRY:x}", "end": f"0x{ENTRY_END:x}",
                  "size": ENTRY_END - ENTRY, "pdata_bounds": entry_bounds,
                  "sha256": sha256_bytes(entry_bytes)},
        "unique_counter": {"va": f"0x{COUNT_ENTRY:x}", "end": f"0x{COUNT_END:x}",
                           "size": COUNT_END - COUNT_ENTRY, "pdata_bounds": count_bounds,
                           "sha256": sha256_bytes(count_bytes)},
        "anchors": anchors_out,
        "stubs": [
            {"va": f"0x{k:x}", "name": v} for k, v in sorted(STUB_ADDRS.items())
        ],
        "callers_of_entry": None,
    }
    # Direct callers of entry (raw e8 rel32 scan over .text).
    text = next(s for s in secs if s["name"] == ".text")
    buf = text["data"]
    callers = []
    pos = 0
    while True:
        i = buf.find(b"\xe8", pos)
        if i < 0:
            break
        if i + 5 <= len(buf):
            rel = struct.unpack_from("<i", buf, i + 1)[0]
            va = text["va"] + i
            if va + 5 + rel == ENTRY:
                callers.append(f"0x{va:x}")
        pos = i + 1
    facts["callers_of_entry"] = callers
    if callers != ["0x144e2c35c", "0x144e2c8c2"]:
        errors.append(f"entry callers changed: {callers}")
    return facts, errors


# ---------------------------------------------------------------------------
# Independent reference model (recovered rules from 0x144e2f600 disassembly)
# ---------------------------------------------------------------------------

def clamp_owned(count_value):
    """cmovs eax,r12d: negative -> 0; then test eax,eax."""
    if count_value is None:
        return None
    return 0 if count_value < 0 else count_value


def reference_model(sc: dict) -> bool:
    if not sc.get("obj_present", True):
        return False
    if not sc.get("enabled", True):
        return False
    unique_flag = sc.get("unique_flag", 0)
    if unique_flag != 1:
        owned = sc.get("owned", {})
        cnt = clamp_owned(owned.get(str(sc.get("soul_id", 0)), owned.get(sc.get("soul_id", 0), None)))
        if cnt is None:
            cnt = 0
        if cnt > 0:
            return False
    progress_present = bool(sc.get("progress", False))
    r15 = False
    if progress_present and sc.get("challenge_mode", False):
        # cmp [rdi+0x198], 0; shared jne at 0x144e2f797 (ZF from this cmp).
        if sc.get("field_198", 0) != 0:
            return False
        r15 = True
    else:
        if sc.get("min_level", 0) > sc.get("stage", 0):
            return False
        stages = sc.get("stages", [])
        if len(stages) > 0 and sc.get("stage", 0) not in stages:
            return False
        if sc.get("min_phase", 0) > sc.get("phase", 0):
            return False
        need = sc.get("challenge_need", 0)
        if need > 0:
            if not progress_present:
                return False
            uniq = set()
            for ed in sc.get("elements", []):
                if not ed.get("ptr", True):
                    continue
                if not ed.get("enabled", True):
                    continue
                if not ed.get("flag48", True):
                    continue
                if ed.get("flag49", False):
                    continue
                # 0x141265780 reads a 32-bit key (dword [r8]) for the TSet.
                uniq.add(int(ed.get("key", 0)) & 0xFFFFFFFF)
            if len(uniq) < need:
                return False
    # RequiredSoulIDs obj+0x128/+0x130.
    for k in sc.get("required_souls", []):
        owned = sc.get("owned", {})
        cov = owned.get(str(k), owned.get(k, None))
        # Missing key -> lookup returns null -> reject. Present value is clamped
        # (cmovs) then jle rejects <= 0.
        cnt = 0 if (cov is None or cov < 0) else cov
        if cnt <= 0:
            return False
    if not r15 and sc.get("flag_ptr", False):
        if not progress_present:
            return False
        if not sc.get("flag_result", True):
            return False
    return True


def _owned_count(sc: dict, key: int):
    owned = sc.get("owned", {})
    raw = owned.get(str(key), owned.get(key, None))
    if raw is None:
        return 0
    return 0 if raw < 0 else int(raw)


def expected_trace(sc: dict) -> dict:
    """Expected stub-call counts implied by the recovered rules (early exits
    included so every count is independently checkable)."""
    t = {"progress_getter": 0, "challenge_mode_predicate": 0, "count_map_lookup": 0,
         "flag_predicate": 0, "array_reserve": 0, "memcpy": 0, "free": 0,
         "tset_insert": 0, "tset_unique": 0, "tset_duplicate": 0,
         "security_check_cookie": 0, "tset_cleanup_a": 0, "tset_cleanup_b": 0}
    if not sc.get("obj_present", True) or not sc.get("enabled", True):
        return t
    unique_flag = sc.get("unique_flag", 0)
    if unique_flag != 1:
        t["count_map_lookup"] += 1
        if _owned_count(sc, int(sc.get("soul_id", 0))) > 0:
            return t  # reject at 0x144e2f665 before progress getter
    # 0x144e2f66a progress getter (unconditional once obj passes count gate).
    t["progress_getter"] += 1
    progress_present = bool(sc.get("progress", False))
    challenge_active = False
    if progress_present:
        t["challenge_mode_predicate"] += 1
        if sc.get("challenge_mode", False):
            challenge_active = True
    if challenge_active:
        if sc.get("field_198", 0) != 0:
            return t  # shared ZF jne at 0x144e2f797
        # Skips min level/stage/phase/obj+0x124 gate; jumps to RequiredSoulIDs.
    else:
        if sc.get("min_level", 0) > sc.get("stage", 0):
            return t
        stages = sc.get("stages", [])
        if len(stages) > 0 and sc.get("stage", 0) not in stages:
            return t
        if sc.get("min_phase", 0) > sc.get("phase", 0):
            return t
        need = sc.get("challenge_need", 0)
        if need > 0:
            # Re-fetch progress at 0x144e2f6f3.
            t["progress_getter"] += 1
            if not progress_present:
                return t
            elems = sc.get("elements", [])
            if elems:
                t["array_reserve"] += 1
                t["memcpy"] += 1
                t["free"] += 1
            # 0x144dcdac0 runs (even for count 0) and ends with cookie check.
            t["security_check_cookie"] += 1
            keys = set()
            for ed in elems:
                if not ed.get("ptr", True):
                    continue
                if not ed.get("enabled", True):
                    continue
                if not ed.get("flag48", True):
                    continue
                if ed.get("flag49", False):
                    continue
                t["tset_insert"] += 1
                k = int(ed.get("key", 0)) & 0xFFFFFFFF
                if k in keys:
                    t["tset_duplicate"] += 1
                else:
                    keys.add(k)
                    t["tset_unique"] += 1
            if len(keys) < need:
                return t
    # RequiredSoulIDs loop: lookup stops on first missing/<= 0 count.
    for k in sc.get("required_souls", []):
        t["count_map_lookup"] += 1
        if _owned_count(sc, int(k)) <= 0:
            return t
    if not challenge_active and sc.get("flag_ptr", False):
        t["progress_getter"] += 1
        if not progress_present:
            return t
        t["flag_predicate"] += 1
        if not sc.get("flag_result", True):
            return t
    return t


def event_counts(trace):
    c = {"progress_getter": 0, "challenge_mode_predicate": 0, "count_map_lookup": 0,
         "flag_predicate": 0, "array_reserve": 0, "memcpy": 0, "free": 0,
         "tset_insert": 0, "tset_unique": 0, "tset_duplicate": 0,
         "security_check_cookie": 0, "tset_cleanup_a": 0, "tset_cleanup_b": 0}
    for ev in trace:
        if ev == "progress_getter":
            c["progress_getter"] += 1
        elif ev == "challenge_mode_predicate":
            c["challenge_mode_predicate"] += 1
        elif ev == "count_map_lookup":
            c["count_map_lookup"] += 1
        elif ev == "flag_predicate":
            c["flag_predicate"] += 1
        elif ev.startswith("array_reserve"):
            c["array_reserve"] += 1
        elif ev.startswith("memcpy:"):
            c["memcpy"] += 1
        elif ev.startswith("free"):
            c["free"] += 1
        elif ev.startswith("tset:"):
            c["tset_insert"] += 1
            if ev.endswith(":new"):
                c["tset_unique"] += 1
            elif ev.endswith(":dup"):
                c["tset_duplicate"] += 1
        elif ev == "security_check_cookie":
            c["security_check_cookie"] += 1
        elif ev == "tset_cleanup_a":
            c["tset_cleanup_a"] += 1
        elif ev == "tset_cleanup_b":
            c["tset_cleanup_b"] += 1
    return c


# ---------------------------------------------------------------------------
# Unicorn harness
# ---------------------------------------------------------------------------

HEAP_BASE = 0x20000000
HEAP_SIZE = 0x400000
STACK_BASE = 0x10000000
STACK_SIZE = 0x200000
STACK_TOP = STACK_BASE + STACK_SIZE
SENTINEL = 0x30000000


class C02Emulator:
    def __init__(self):
        if not EXE.exists():
            raise FileNotFoundError(EXE)
        raw = EXE.read_bytes()
        self.raw = raw
        self.pe = pefile.PE(data=raw, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.image_size = ((self.pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF)
        self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mu.mem_map(self.base, self.image_size, UC_PROT_ALL)
        self.mu.mem_write(self.base, raw[:self.pe.OPTIONAL_HEADER.SizeOfHeaders])
        for s in self.pe.sections:
            va = self.base + s.VirtualAddress
            d = raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
            if d:
                self.mu.mem_write(va, d)
        self.mu.mem_map(HEAP_BASE, HEAP_SIZE, UC_PROT_ALL)
        self.mu.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.mu.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.mu.mem_write(SENTINEL, b"\xcc")
        # Replace each external leaf stub with a bare `ret`; the code hook
        # below performs the side effects and sets RAX before that ret runs.
        for stub_addr in STUB_ADDRS:
            self.mu.mem_write(stub_addr, b"\xc3")
        self.mu.hook_add(UC_HOOK_CODE, self._hook)

    # -- memory helpers -----------------------------------------------------
    def _write(self, addr, data):
        self.mu.mem_write(addr, data)

    def _pack(self, fmt, *vals):
        return struct.pack(fmt, *vals)

    def _alloc(self, n, align=16):
        self.heap = (self.heap + align - 1) & ~(align - 1)
        a = self.heap
        self.heap += max(n, 16)
        if self.heap >= HEAP_BASE + HEAP_SIZE:
            raise RuntimeError("emulator heap exhausted")
        return a

    # -- stub hook ----------------------------------------------------------
    def _hook(self, uc, addr, size, _ud):
        if addr not in STUB_ADDRS:
            return
        name = STUB_ADDRS[addr]
        rsp = uc.reg_read(UC_X86_REG_RSP)

        def set_rax(val=0):
            uc.reg_write(UC_X86_REG_RAX, val & 0xFFFFFFFFFFFFFFFF)

        # Every stub address holds a bare `ret` in the private Unicorn copy:
        # perform side effects / set RAX here and let the ret execute normally.
        if addr == STUB_PROGRESS:
            self.trace.append("progress_getter")
            set_rax(self.progress_ptr or 0)
        elif addr == STUB_CHALLENGE:
            self.trace.append("challenge_mode_predicate")
            set_rax(1 if self.sc.get("challenge_mode", False) else 0)
        elif addr == STUB_FLAG:
            self.trace.append("flag_predicate")
            set_rax(1 if self.sc.get("flag_result", True) else 0)
        elif addr == STUB_MAP_LOOKUP:
            self.trace.append("count_map_lookup")
            key = uc.reg_read(UC_X86_REG_RDX)
            set_rax(self._map_lookup(key))
        elif addr == STUB_ALLOC_ARRAY:
            cnt = uc.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF
            arg5 = struct.unpack("<Q", uc.mem_read(rsp + 0x28, 8))[0]
            arg7 = struct.unpack("<Q", uc.mem_read(rsp + 0x38, 8))[0]
            buf = self._alloc(max(cnt * 8, 16), 8)
            # Zero the reservation so a short copy cannot read stale heap bytes.
            self._write(buf, b"\x00" * (cnt * 8))
            self._write(arg5, struct.pack("<Q", buf))
            self._write(arg7, struct.pack("<i", cnt))
            self.trace.append(f"array_reserve:{cnt}")
        elif addr == STUB_MEMCPY:
            dst = uc.reg_read(UC_X86_REG_RCX)
            src = uc.reg_read(UC_X86_REG_RDX)
            n = uc.reg_read(UC_X86_REG_R8)
            if n:
                self._write(dst, bytes(uc.mem_read(src, n)))
            self.trace.append(f"memcpy:{n}")
            set_rax(dst)
        elif addr == STUB_FREE:
            p = uc.reg_read(UC_X86_REG_RCX)
            self.freed.append(p)
            self.trace.append("free" if p else "free:null")
            # real free is void; leave RAX untouched
        elif addr == STUB_TSET_INSERT:
            rcx = uc.reg_read(UC_X86_REG_RCX)
            # Real 0x141265780 receives the key pointer in R8 and reads a
            # 32-bit key with `mov eax,dword ptr [r14]` (r14=r8); RDX is a
            # scratch output buffer and is not the key.
            key_ptr = uc.reg_read(UC_X86_REG_R8)
            key = struct.unpack("<I", uc.mem_read(key_ptr, 4))[0]
            s = self.tsets.setdefault(rcx, set())
            if key in s:
                self.trace.append("tset:dup")
            else:
                s.add(key)
                self._write(rcx + 8, struct.pack("<i", len(s)))
                self._write(rcx + 0x34, struct.pack("<i", 0))
                self.trace.append("tset:new")
        elif addr == STUB_COOKIE:
            # __security_check_cookie returns void on the success path and
            # MUST preserve RAX: 0x144dcdac0 computes its return value before
            # calling it and returns immediately after.
            self.trace.append("security_check_cookie")
        elif addr == STUB_TSET_FREE_A:
            self.trace.append("tset_cleanup_a")
        elif addr == STUB_TSET_FREE_B:
            self.trace.append("tset_cleanup_b")
        else:  # pragma: no cover
            raise RuntimeError(f"unhandled stub {name}")

    def _map_lookup(self, key):
        owned = self.owned
        if key not in owned:
            return 0
        if key not in self.map_ptrs:
            a = self._alloc(4, 4)
            self._write(a, struct.pack("<i", int(owned[key])))
            self.map_ptrs[key] = a
        return self.map_ptrs[key]

    # -- per-vector run -----------------------------------------------------
    def run(self, sc: dict):
        self.sc = sc
        # Dynamic allocations start at +0x20000 so they never overlap the
        # fixed this/obj/progress/element fixture regions at +0x10000..+0x14000.
        self.heap = HEAP_BASE + 0x20000
        self.trace = []
        self.tsets = {}
        self.freed = []
        self.map_ptrs = {}
        self.owned = {}
        for k, v in sc.get("owned", {}).items():
            self.owned[int(k)] = int(v)
        self.this = 0x20010000
        self.obj = None
        self.progress_ptr = None
        # this+0x78 is only passed as an opaque pointer to the map stub.
        self._write(self.this, b"\x00" * 0x100)
        if sc.get("obj_present", True):
            self.obj = 0x20011000
            b = bytearray(0x200)
            struct.pack_into("<Q", b, 0x34, int(sc.get("soul_id", 0)))
            b[0x30] = 1 if sc.get("enabled", True) else 0
            b[0x3C] = int(sc.get("unique_flag", 0)) & 0xFF
            struct.pack_into("<i", b, 0x108, int(sc.get("min_level", 0)))
            struct.pack_into("<i", b, 0x120, int(sc.get("min_phase", 0)))
            struct.pack_into("<i", b, 0x124, int(sc.get("challenge_need", 0)))
            struct.pack_into("<i", b, 0x198, int(sc.get("field_198", 0)))
            self._write(self.obj, bytes(b))
            stages = [int(x) for x in sc.get("stages", [])]
            if stages:
                a = self._alloc(4 * len(stages), 4)
                self._write(a, struct.pack("<%di" % len(stages), *stages))
                self._write(self.obj + 0x110, struct.pack("<Q", a))
                self._write(self.obj + 0x118, struct.pack("<i", len(stages)))
            req = [int(x) for x in sc.get("required_souls", [])]
            if req:
                a = self._alloc(8 * len(req), 8)
                self._write(a, struct.pack("<%dQ" % len(req), *req))
                self._write(self.obj + 0x128, struct.pack("<Q", a))
                self._write(self.obj + 0x130, struct.pack("<i", len(req)))
            if sc.get("flag_ptr", False):
                a = self._alloc(8, 8)
                self._write(a, b"FLAGPTR\x00")
                self._write(self.obj + 0x138, struct.pack("<Q", a))
        if sc.get("progress", False):
            self.progress_ptr = 0x20012000
            self._write(self.progress_ptr, b"\x00" * 0x300)
            elems = sc.get("elements", [])
            ptrs = []
            for i, ed in enumerate(elems):
                ea = 0x20013000 + 0x100 * i
                eb = bytearray(0x60)
                eb[0x30] = 1 if ed.get("enabled", True) else 0
                struct.pack_into("<Q", eb, 0x34, int(ed.get("key", i + 1)))
                eb[0x48] = 1 if ed.get("flag48", True) else 0
                eb[0x49] = 1 if ed.get("flag49", False) else 0
                self._write(ea, bytes(eb))
                ptrs.append(ea if ed.get("ptr", True) else 0)
            arr = 0
            if ptrs:
                arr = self._alloc(8 * len(ptrs), 8)
                self._write(arr, struct.pack("<%dQ" % len(ptrs), *ptrs))
            self._write(self.progress_ptr + 0x2E0, struct.pack("<Q", arr))
            self._write(self.progress_ptr + 0x2E8, struct.pack("<i", len(ptrs)))
        # Reset registers deterministically.
        for reg in (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_R8,
                    UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12,
                    UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15):
            self.mu.reg_write(reg, 0)
        # Zero a full 64 KiB stack window per vector so no stale shadow space /
        # locals from a previous vector can leak into this run.
        self._write(STACK_TOP - 0x10000, b"\x00" * 0x10000)
        # Leave 0x8000 bytes above the initial frame for Windows x64 shadow
        # space / caller home area (the body stores at [rsp+8] ... [rsp+0x30]).
        stack_init = STACK_TOP - 0x8000
        rsp0 = stack_init - 8  # Windows x64 entry alignment: rsp % 16 == 8
        self._write(rsp0, struct.pack("<Q", SENTINEL))
        self.mu.reg_write(UC_X86_REG_RSP, rsp0)
        self.mu.reg_write(UC_X86_REG_RCX, self.this)
        self.mu.reg_write(UC_X86_REG_RDX, self.obj or 0)
        self.mu.reg_write(UC_X86_REG_R8, int(sc.get("stage", 0)) & 0xFFFFFFFF)
        self.mu.reg_write(UC_X86_REG_R9, int(sc.get("phase", 0)) & 0xFFFFFFFF)
        self.mu.emu_start(ENTRY, SENTINEL, timeout=5_000_000, count=2_000_000)
        rip = self.mu.reg_read(UC_X86_REG_RIP)
        if rip != SENTINEL:
            raise RuntimeError(f"emulation stopped at {rip:#x}, expected sentinel")
        rax = self.mu.reg_read(UC_X86_REG_RAX)
        return {
            "return_al": rax & 0xFF,
            "return_rax": rax,
            "trace": list(self.trace),
            "counts": event_counts(self.trace),
            "freed_nonnull": sum(1 for p in self.freed if p),
        }


# ---------------------------------------------------------------------------
# Vector table
# ---------------------------------------------------------------------------

def V(name, sc, note, checks=None):
    return {"id": name, "scenario": sc, "note": note, "checks": checks or {}}


def e(key, enabled=True, flag48=True, flag49=False, ptr=True):
    return {"key": key, "enabled": enabled, "flag48": flag48, "flag49": flag49, "ptr": ptr}


VECTORS = [
    V("c02_null_obj", {"obj_present": False}, "null obj -> return false"),
    V("c02_disabled", {"enabled": False}, "byte[obj+0x30]==0 -> return false"),
    V("c02_trivial_pass", {"soul_id": 100}, "enabled, no other gates"),
    V("c02_owned_positive_reject",
      {"soul_id": 100, "unique_flag": 0, "owned": {"100": 1}},
      "uniqueness flag != 1 and owned count 1 -> reject"),
    V("c02_owned_negative_clamped_pass",
      {"soul_id": 100, "unique_flag": 0, "owned": {"100": -3}},
      "owned -3 clamped to 0 by cmovs -> pass"),
    V("c02_owned_zero_pass",
      {"soul_id": 100, "unique_flag": 0, "owned": {"100": 0}},
      "owned 0 -> pass"),
    V("c02_unique_flag1_bypass_owned",
      {"soul_id": 100, "unique_flag": 1, "owned": {"100": 5}},
      "byte[obj+0x3c]==1 skips count-map lookup -> pass"),
    V("c02_unique_flag2_does_not_bypass",
      {"soul_id": 100, "unique_flag": 2, "owned": {"100": 5}},
      "only exact byte 1 skips; 2 still checks owned -> reject"),
    V("c02_min_level_reject", {"min_level": 3, "stage": 2}, "min_level 3 > stage 2 -> reject"),
    V("c02_min_level_equal_pass", {"min_level": 2, "stage": 2}, "min_level == stage -> pass"),
    V("c02_allowed_stages_reject", {"stages": [1, 3], "stage": 2},
      "nonempty stages list without current stage -> reject"),
    V("c02_allowed_stages_pass", {"stages": [1, 2, 3], "stage": 2},
      "current stage present -> pass"),
    V("c02_allowed_stages_empty_skip", {"stages": [], "stage": 9},
      "empty stages list skips membership test -> pass"),
    V("c02_min_phase_reject", {"min_phase": 4, "phase": 3}, "min_phase 4 > phase 3 -> reject"),
    V("c02_min_phase_equal_pass", {"min_phase": 3, "phase": 3}, "min_phase == phase -> pass"),
    V("c02_challenge_need_negative_skip",
      {"challenge_need": -1, "progress": False},
      "need <= 0 skips obj+0x124 branch even without progress -> pass"),
    V("c02_challenge_need_positive_null_progress_reject",
      {"challenge_need": 1, "progress": False},
      "need > 0 and progress getter null -> reject"),
    V("c02_challenge_need_positive_zero_elems_reject",
      {"challenge_need": 1, "progress": True, "elements": []},
      "need 1, progress array empty -> unique count 0 -> reject",
      {"array_reserve": 0, "memcpy": 0, "free": 0, "tset_insert": 0,
       "security_check_cookie": 1}),
    V("c02_challenge_need1_one_valid_pass",
      {"challenge_need": 1, "progress": True, "elements": [e(11)]},
      "need 1, one valid element -> unique 1 >= 1 -> pass",
      {"array_reserve": 1, "memcpy": 1, "free": 1, "tset_insert": 1,
       "tset_unique": 1, "tset_duplicate": 0, "security_check_cookie": 1}),
    V("c02_challenge_need2_one_valid_reject",
      {"challenge_need": 2, "progress": True, "elements": [e(11)]},
      "need 2, only 1 valid -> reject",
      {"array_reserve": 1, "memcpy": 1, "free": 1, "tset_insert": 1,
       "tset_unique": 1}),
    V("c02_challenge_need2_two_valid_pass",
      {"challenge_need": 2, "progress": True, "elements": [e(11), e(22)]},
      "need 2, 2 valid distinct keys -> pass",
      {"array_reserve": 1, "memcpy": 1, "free": 1, "tset_insert": 2,
       "tset_unique": 2, "tset_duplicate": 0}),
    V("c02_challenge_null_elem_reject",
      {"challenge_need": 1, "progress": True, "elements": [e(11, ptr=False)]},
      "null element pointer skipped -> 0 valid -> reject",
      {"tset_insert": 0}),
    V("c02_challenge_elem_disabled_reject",
      {"challenge_need": 1, "progress": True, "elements": [e(11, enabled=False)]},
      "byte[elem+0x30]==0 skipped -> reject", {"tset_insert": 0}),
    V("c02_challenge_elem_flag48_zero_reject",
      {"challenge_need": 1, "progress": True, "elements": [e(11, flag48=False)]},
      "byte[elem+0x48]==0 skipped -> reject", {"tset_insert": 0}),
    V("c02_challenge_elem_flag49_one_reject",
      {"challenge_need": 1, "progress": True, "elements": [e(11, flag49=True)]},
      "byte[elem+0x49]!=0 skipped -> reject", {"tset_insert": 0}),
    V("c02_challenge_duplicate_keys_need2_reject",
      {"challenge_need": 2, "progress": True, "elements": [e(77), e(77)]},
      "two valid elements with same key -> unique 1 < 2 -> reject",
      {"tset_insert": 2, "tset_unique": 1, "tset_duplicate": 1}),
    V("c02_challenge_duplicate_keys_need1_pass",
      {"challenge_need": 1, "progress": True, "elements": [e(77), e(77)]},
      "two valid duplicate keys -> unique 1 >= 1 -> pass",
      {"tset_insert": 2, "tset_unique": 1, "tset_duplicate": 1}),
    V("c02_challenge_mixed_filters_unique2_pass",
      {"challenge_need": 2, "progress": True,
       "elements": [e(1), e(2, enabled=False), e(1), e(3, flag49=True), e(4)]},
      "valid keys {1,4} after filters/dup -> unique 2 >= 2 -> pass",
      {"tset_insert": 3, "tset_unique": 2, "tset_duplicate": 1}),
    V("c02_challenge_need3_three_valid_pass",
      {"challenge_need": 3, "progress": True, "elements": [e(5), e(6), e(7)]},
      "need 3, three distinct valid keys -> pass", {"tset_unique": 3}),
    V("c02_challenge_key_is_low32_dword_highbits_collide_reject",
      {"challenge_need": 2, "progress": True,
       "elements": [e(0x0000000100000007), e(0x0000000200000007)]},
      "keys differ only in high dword; real TSet insert reads dword [r8] so both map to key 7 -> unique 1 < 2 -> reject",
      {"tset_insert": 2, "tset_unique": 1, "tset_duplicate": 1}),
    V("c02_challenge_key_is_low32_dword_distinct_low_pass",
      {"challenge_need": 2, "progress": True,
       "elements": [e(0x0000000100000007), e(0x0000000200000008)]},
      "different low dwords 7 and 8 -> unique 2 >= 2 -> pass",
      {"tset_insert": 2, "tset_unique": 2, "tset_duplicate": 0}),
    V("c02_required_souls_pass",
      {"required_souls": [11, 22], "owned": {"11": 1, "22": 2}, "stage": 0, "phase": 0},
      "all required souls owned > 0 -> pass"),
    V("c02_required_souls_missing_reject",
      {"required_souls": [11, 33], "owned": {"11": 1}},
      "missing required soul -> map lookup null -> reject"),
    V("c02_required_souls_zero_reject",
      {"required_souls": [11], "owned": {"11": 0}},
      "owned count 0 -> jle reject"),
    V("c02_required_souls_negative_reject",
      {"required_souls": [11], "owned": {"11": -1}},
      "owned -1 clamped to 0 -> reject"),
    V("c02_flag_ptr_null_skip", {"flag_ptr": False, "progress": False},
      "no flag pointer -> skip flag gate"),
    V("c02_flag_check_false_reject",
      {"flag_ptr": True, "flag_result": False, "progress": True, "challenge_mode": False},
      "flag ptr set, normal mode, predicate false -> reject"),
    V("c02_flag_check_true_pass",
      {"flag_ptr": True, "flag_result": True, "progress": True, "challenge_mode": False},
      "flag ptr set, normal mode, predicate true -> pass"),
    V("c02_flag_check_null_progress_reject",
      {"flag_ptr": True, "flag_result": True, "progress": False},
      "flag ptr set, progress getter null -> reject"),
    V("c02_challenge_mode_field198_nonzero_reject",
      {"progress": True, "challenge_mode": True, "field_198": 1},
      "final-level/challenge mode, [obj+0x198]!=0 -> reject (shared ZF jne)"),
    V("c02_challenge_mode_field198_zero_skips_gates_pass",
      {"progress": True, "challenge_mode": True, "field_198": 0,
       "min_level": 99, "stage": 0, "stages": [7], "min_phase": 99, "phase": 0,
       "challenge_need": 5, "elements": [], "required_souls": [],
       "flag_ptr": True, "flag_result": False},
      "challenge mode with [obj+0x198]==0 skips min level/stage/phase/0x124 gate and skips flag gate (r15b=1) -> pass"),
    V("c02_challenge_mode_still_checks_required_souls",
      {"progress": True, "challenge_mode": True, "field_198": 0,
       "required_souls": [11]},
      "challenge mode still runs RequiredSoulIDs loop -> missing -> reject"),
    V("c02_normal_progress_challenge_false_checks_level",
      {"progress": True, "challenge_mode": False, "min_level": 99, "stage": 0},
      "progress present but predicate false -> normal gates -> reject"),
    V("c02_complex_all_gates_pass",
      {"soul_id": 500, "unique_flag": 0, "owned": {"500": 0, "11": 2},
       "stage": 2, "min_level": 2, "stages": [1, 2, 3], "phase": 3, "min_phase": 3,
       "challenge_need": 2, "progress": True,
       "elements": [e(11), e(22), e(22, flag48=False)],
       "required_souls": [11], "flag_ptr": True, "flag_result": True,
       "challenge_mode": False},
      "all normal gates pass with mixed elements, required souls and flag predicate",
      {"array_reserve": 1, "memcpy": 1, "free": 1, "tset_insert": 2,
       "tset_unique": 2, "tset_duplicate": 0, "flag_predicate": 1}),
]


def run_all(emu: C02Emulator):
    results = []
    for vec in VECTORS:
        sc = vec["scenario"]
        exp = reference_model(sc)
        obs = emu.run(sc)
        counts = obs["counts"]
        trace_exp = expected_trace(sc)
        trace_ok = all(counts.get(k, 0) == v for k, v in trace_exp.items())
        extra_exp = vec.get("checks", {})
        extra_ok = all(counts.get(k, 0) == v for k, v in extra_exp.items())
        # Every free() reached by the C02 bodies receives a non-null local
        # buffer (allocated by the reserve stub when elements are non-empty).
        free_nonnull_ok = obs["freed_nonnull"] == trace_exp["free"]
        if trace_exp["array_reserve"]:
            n_elems = len(sc.get("elements", []))
            extra_ok = extra_ok and (f"array_reserve:{n_elems}" in obs["trace"])
            extra_ok = extra_ok and (f"memcpy:{8 * n_elems}" in obs["trace"])
        ok = (
            (obs["return_al"] == (1 if exp else 0))
            and trace_ok
            and extra_ok
            and free_nonnull_ok
        )
        results.append({
            "id": vec["id"],
            "note": vec["note"],
            "scenario": sc,
            "expected": bool(exp),
            "observed_al": obs["return_al"],
            "pass": ok,
            "counts": counts,
            "expected_counts": {k: v for k, v in trace_exp.items() if v or k in ("security_check_cookie",)},
            "checks": extra_exp,
            "trace": obs["trace"],
            "trace_ok": trace_ok,
            "extra_counts_ok": extra_ok,
            "free_nonnull_ok": free_nonnull_ok,
            "freed_nonnull": obs["freed_nonnull"],
        })
    return results


def build_payload():
    facts, errors = static_check()
    if errors:
        raise SystemExit("static check failed:\n  " + "\n  ".join(errors))
    emu = C02Emulator()
    results = run_all(emu)
    failed = [r for r in results if not r["pass"]]
    if failed:
        print("FAILED vectors:")
        for r in failed:
            print(f"  {r['id']}: expected={r['expected']} observed={r['observed_al']} "
                  f"trace_ok={r['trace_ok']} extra_ok={r['extra_counts_ok']}")
            print(f"    counts={r['counts']}")
            print(f"    expected_counts={r['expected_counts']}")
            print(f"    trace={r['trace']}")
        raise SystemExit(1)
    payload = {
        "schema": SCHEMA,
        "tool": TOOL,
        "exe": {k: facts[k] for k in ("exe_size", "exe_sha256", "image_base")},
        "functions": {
            "eligibility_gate": facts["entry"],
            "unique_valid_counter": facts["unique_counter"],
            "callers_of_eligibility_gate": facts["callers_of_entry"],
        },
        "anchors_checked": len(facts["anchors"]),
        "stubs": facts["stubs"],
        "stub_semantics": {
            "progress_getter": "returns scenario progress ptr (0x144e2dc40 not executed)",
            "challenge_mode_predicate": "returns scenario challenge_mode bool (0x144e0c540 not executed)",
            "count_map_lookup": "returns scenario owned[key] int32 ptr or null (0x1418274d0 not executed)",
            "flag_predicate": "returns scenario flag_result bool (0x144e0bdb0 not executed)",
            "array_reserve": "allocates deterministic heap buffer; writes *outPtr and *outMax (0x14115d520 not executed)",
            "memcpy": "copies bytes (0x1467d6535 not executed)",
            "free": "logs and no-ops (0x1411c4430 not executed)",
            "tset_insert": "set semantics on 32-bit key read from [r8] (real 0x141265780 reads dword [r8]); writes [rcx+8]=unique_count,[rcx+0x34]=0 so real caller [base+8]-[base+0x34] returns unique count (0x141265780 not executed)",
            "security_check_cookie": "ret (0x1467ca450 not executed)",
            "tset_cleanup_a": "ret (0x1411400d0 expected unreachable)",
            "tset_cleanup_b": "ret (0x141151160 expected unreachable)",
        },
        "real_bodies_executed": [
            {"va": f"0x{ENTRY:x}", "end": f"0x{ENTRY_END:x}", "role": "eligibility gate"},
            {"va": f"0x{COUNT_ENTRY:x}", "end": f"0x{COUNT_END:x}", "role": "unique valid element counter"},
        ],
        "vectors": results,
        "summary": {
            "vectors_total": len(results),
            "vectors_passed": sum(1 for r in results if r["pass"]),
            "expected_true": sum(1 for r in results if r["expected"]),
            "expected_false": sum(1 for r in results if not r["expected"]),
            "anchors_ok": sum(1 for a in facts["anchors"] if a["ok"]),
            "anchors_total": len(facts["anchors"]),
            "real_bodies": 2,
        },
        "vectors_sha256": sha256_bytes(json.dumps(results, sort_keys=True,
                                                  separators=(",", ":")).encode("utf-8")),
        "limits": [
            "Host Unicorn only; engine helper functions are stubbed at explicit boundaries and logged per vector.",
            "No live game runtime/PS4 hardware execution; gate behavior outside these two bodies is out of scope.",
            "The TSet insert stub preserves only the counted fields observed by 0x144dcdac0; the real TSet allocation/hash path is not executed.",
        ],
    }
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify exe anchors and all vectors")
    ap.add_argument("--emit", action="store_true", help="emit vector JSON")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] /
                                         "analysis" / "rev" / "p41_agent12_c02_vectors.json"))
    ap.add_argument("--list", action="store_true", help="list vector ids")
    args = ap.parse_args(argv)
    if args.list:
        for v in VECTORS:
            print(v["id"])
        return 0
    if not (args.check or args.emit):
        ap.print_help()
        return 2
    payload = build_payload()
    if args.emit:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        print(f"wrote {out} ({out.stat().st_size} bytes)")
    if args.check:
        s = payload["summary"]
        print(f"static anchors: {s['anchors_ok']}/{s['anchors_total']} OK")
        print(f"exe sha256: {payload['exe']['exe_sha256']} size={payload['exe']['exe_size']}")
        print(f"real bodies: {s['real_bodies']} | vectors: {s['vectors_passed']}/{s['vectors_total']} PASS "
              f"(true={s['expected_true']} false={s['expected_false']})")
        print(f"vectors_sha256: {payload['vectors_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
