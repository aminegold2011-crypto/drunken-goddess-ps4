#!/usr/bin/env python3
"""p06 agent-39 helper probe: closes C02 (eligibility +0x124 branch) and C06
(ResultIndex ctor) with raw-PE anchors and Unicorn emulation of the original
x64 code.

Requires: Python 3.10+ and the ``unicorn`` package (tested with 2.1.4).
Standard library only for PE parsing, hashing and JSON.

Usage:
  python tools/rev/p06_agent39_probe.py --check
  python tools/rev/p06_agent39_probe.py --emit analysis/rev/p06_agent39_vectors.json
  python tools/rev/p06_agent39_probe.py --check --expect-json analysis/rev/p06_agent39_vectors.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SIZE = 151393064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

# Addresses (image base 0x140000000).
V_ELIG = 0x144E2F600
V_C02_CMP = 0x144E2F6E4
V_FINAL_CMP = 0x144E2F680
V_FINAL_SKIP_FLAG = 0x144E2F7E2
V_REQ_SOULS = 0x144E2F79D
V_HELPER = 0x144DCDAC0
V_HELPER_FILTER = 0x144DCDB3C
V_HELPER_KEY = 0x144DCDB4E
V_GET_PROGRESS = 0x144E2DC40
V_HAS_FINAL = 0x144E0C540
V_FLAG_LOOKUP = 0x144E0BDB0
V_MAP_LOOKUP = 0x1418274D0
V_ALLOC = 0x14115D520
V_MEMCPY = 0x1467D6535
V_FREE = 0x1411C4430
V_TSET_INSERT = 0x141265780
V_COOKIE = 0x1467CA450
V_RESULT_CTOR = 0x14448F6F0
V_RESULT_CTOR_TAIL = 0x14448F709
V_RESULT_BASE_CTOR = 0x14447E970
V_RESULT_BASE2 = 0x1414E9BF0
V_CTOR_PRE = 0x1414F2300
V_RESULT_EVAL = 0x14448F730
V_EVAL_GET_CTX = 0x144487040
V_EVAL_GET_IDX = 0x144487810
V_COMPARE = 0x14448D300
V_BOGUS_C06 = 0x144479600
V_DRINK_0x30 = 0x144DEE5CC
V_DRINK_0x49 = 0x144DEE612
V_DRINK_0x48 = 0x144DEE645
V_DRINK_0x34 = 0x144DEE668
V_PROG_ARR = 0x144E06622
V_PROG_ARR_DEREF = 0x144E06640
V_SOUL_GRANT_ARR = 0x144E299C7

# (id, va, expected_hex, note)
ANCHORS = [
    ("elig_entry", V_ELIG, "48895c240848896c2418565741544156",
     "eligibility predicate 0x144e2f600 entry (this, soul, level, phase) -> al"),
    ("elig_c02_branch", V_C02_CMP, "39b7240100000f8ead000000",
     "cmp dword [rdi+0x124], esi; jle 0x144e2f79d (C02 branch skipped when requirement <= 0)"),
    ("elig_final_level_gate", V_FINAL_CMP, "39b79801000041b701e9090100004532ff",
     "cmp dword [rdi+0x198], esi; mov r15b,1; jmp 0x144e2f797; xor r15b,r15b"),
    ("elig_flag_skip_in_final_mode", V_FINAL_SKIP_FLAG, "4584ff75314c39a7380100",
     "test r15b,r15b; jne return_true; cmp qword [rdi+0x138],r12 (final-level mode skips +0x138)"),
    ("elig_required_souls_loop", V_REQ_SOULS, "488b9f28010000486387",
     "mov rbx,[rdi+0x128]; movsxd rax,[rdi+0x130] (RequiredSoulIDs array)"),
    ("helper_entry", V_HELPER, "48895c2408488974241048897c241855",
     "special-drink count helper 0x144dcdac0 entry"),
    ("helper_filter", V_HELPER_FILTER, "41387830742041387848741a4138784975144983c034488d",
     "filter: byte[+0x30]!=0; byte[+0x48]!=0; byte[+0x49]==0; add r8,0x34 (DrinkID)"),
    ("helper_key", V_HELPER_KEY, "4983c034488d55d74533c9",
     "add r8,0x34; lea rdx,[rbp-0x29]; xor r9d,r9d before TSet insert 0x141265780"),
    ("progress_getter", V_GET_PROGRESS, "40574883ec20e8657b0dfe488bf84885",
     "progress subsystem accessor 0x144e2dc40 entry"),
    ("has_final_level_flag", V_HAS_FINAL, "40534883ec20488bd9e8324167ff84c0",
     "HasFinalLevelFlag 0x144e0c540 entry"),
    ("flag_lookup", V_FLAG_LOOKUP, "4c8b91e00300004d85d27515443891f0",
     "keyed save-flag lookup 0x144e0bdb0 entry (used with soul+0x138)"),
    ("resultindex_ctor", V_RESULT_CTOR, "40534883ec20488bd9e8022c06fd488b",
     "CBS_Condition_ResultIndex ctor 0x14448f6f0 entry"),
    ("resultindex_ctor_tail", V_RESULT_CTOR_TAIL,
     "488d05786a0d03c6433800488903488bc3c7433c010000004883c4205bc3",
     "lea rax,[rip+0x30d6a78]; [rbx+0x38]=0; [rbx]=rax; [rbx+0x3c]=1; ret"),
    ("resultindex_eval", V_RESULT_EVAL, "40574883ec20488d54243848c7442438",
     "CBS_Condition_ResultIndex execute 0x14448f730 entry"),
    ("compare_dispatch", V_COMPARE, "80f90577414c8d0df42cb7fb0fb6c1418b84814cd348",
     "compare helper 0x14448d300: cmp cl,5; ja false; jump table ops 0..5"),
    ("base_condition_ctor", V_RESULT_BASE_CTOR, "40534883ec20488bd9e872b206fd488d",
     "base condition ctor 0x14447e970 called by ResultIndex ctor"),
    ("bogus_c06_address", V_BOGUS_C06, "4c8bdc4883ec7884c90f85a300000048",
     "owner caveat C06/C03 address 0x144479600: unrelated function, no ResultIndex vtable write"),
    ("drink_layout_0x30", V_DRINK_0x30, "807b30000f840701",
     "drink helper 0x144dee180: cmp byte [rbx+0x30],0 (bIsEnabled)"),
    ("drink_layout_0x49", V_DRINK_0x49, "807b4900742d418b",
     "drink helper 0x144dee180: cmp byte [rbx+0x49],0 (bDrawOnlyByTransform)"),
    ("drink_layout_0x48", V_DRINK_0x48, "807b4800745f498b",
     "drink helper 0x144dee180: cmp byte [rbx+0x48],0 (bIsSpecial)"),
    ("drink_layout_0x34", V_DRINK_0x34, "8b4334394234746d48",
     "drink helper 0x144dee180: mov eax,[rbx+0x34]; cmp [rdx+0x34],eax (DrinkID)"),
    ("progress_unlocked_drink_array", V_PROG_ARR,
     "488bbbe0020000486383e8020000488d34c7483bfe74340f1f8000000000488b",
     "progress+0x2e0 ptr / +0x2e8 count, 8-byte elements"),
    ("progress_unlocked_drink_deref", V_PROG_ARR_DEREF, "488b074885c0741c396834488d50",
     "mov rax,[rdi]; test rax,rax; ... cmp dword [rax+0x34],ebp (element is DrinkDataAsset*)"),
    ("soul_grant_items_array", V_SOUL_GRANT_ARR, "498b9d9001000049638598010000488d",
     "AcquireSoul 0x144e293e0: ptr [soul+0x190], count [soul+0x198], stride 0x28 elements"),
]


def align_up(v: int, a: int) -> int:
    return (v + a - 1) & ~(a - 1)


class PEImage:
    """Minimal PE32+ reader (stdlib only)."""

    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        (_machine, nsec, _ts, _sym, _nsym, opt_size, _chars) = struct.unpack_from(
            "<HHIIIHH", raw, pe_off + 4
        )
        opt = pe_off + 24
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+ (magic 0x%04x)" % magic)
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", raw, opt + 56)[0]
        self.sections = []
        sec = opt + opt_size
        for _ in range(nsec):
            name = raw[sec:sec + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", raw, sec + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "vaddr": vaddr,
                "rsize": rsize, "rptr": rptr,
            })
            sec += 40

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rsize"]):
                off = s["rptr"] + (rva - s["vaddr"])
                if 0 <= off < len(self.raw):
                    return off
        raise ValueError("VA 0x%x not mapped to file data" % va)

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        if off + size > len(self.raw):
            raise ValueError("VA 0x%x size %d extends past EOF" % (va, size))
        return self.raw[off:off + size]


# ---------------------------------------------------------------------------
# Reference model (from the disassembly) used to compute vector expectations.
# Actual values come from Unicorn emulation of the original bytes.
# ---------------------------------------------------------------------------

def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def ref_compare(op: int, a: int, b: int) -> bool:
    a = s32(a)
    b = s32(b)
    op &= 0xFF
    if op == 0:
        return a == b
    if op == 1:
        return a != b
    if op == 2:
        return a < b
    if op == 3:
        return a <= b
    if op == 4:
        return a > b
    if op == 5:
        return a >= b
    return False


def ref_special_drink_count(drinks) -> int:
    uniq = set()
    for d in drinks or []:
        if d is None:
            continue
        if (int(d.get("enabled", 0)) & 0xFF) == 0:
            continue
        if (int(d.get("special", 0)) & 0xFF) == 0:
            continue
        if (int(d.get("draw_only", 0)) & 0xFF) != 0:
            continue
        uniq.add(int(d.get("drink_id", 0)) & 0xFFFFFFFF)
    return len(uniq)


def ref_elig(inp: dict) -> bool:
    soul = inp.get("soul")
    if soul is None:
        return False
    if not soul.get("enabled", True):
        return False
    acquired = {int(k): int(v) for k, v in (inp.get("acquired") or {}).items()}
    soul_id = int(soul.get("soul_id", 101))
    category = int(soul.get("category", 1)) & 0xFF
    if category != 1 and max(0, acquired.get(soul_id, 0)) > 0:
        return False
    prog = inp.get("progress") or {}
    present = bool(prog.get("present", False))
    final_level = bool(prog.get("final_level", False)) if present else False
    flags = {int(k): bool(v) for k, v in (prog.get("flags") or {}).items()}
    final_mode = present and final_level
    grant = int(soul.get("grant_key_items", 0))
    level = int(inp.get("level", 0))
    phase = int(inp.get("phase", 0))
    if final_mode:
        if grant != 0:
            return False
    else:
        if level < int(soul.get("min_level", 0)):
            return False
        allowed = [int(x) for x in (soul.get("allowed_levels") or [])]
        if allowed and level not in allowed:
            return False
        if phase < int(soul.get("min_phase", 0)):
            return False
        req_drinks = int(soul.get("required_special_drinks", 0))
        if req_drinks > 0:
            if not present:
                return False
            if ref_special_drink_count(inp.get("unlocked_drinks")) < req_drinks:
                return False
    for rid in soul.get("required_souls") or []:
        if max(0, acquired.get(int(rid), 0)) <= 0:
            return False
    if not final_mode:
        flag_key = int(soul.get("required_flag_key", 0)) & 0xFFFFFFFFFFFFFFFF
        if flag_key != 0:
            if not present:
                return False
            if not flags.get(flag_key, False):
                return False
    return True


# ---------------------------------------------------------------------------
# Unicorn emulation of the original x64 code.
# ---------------------------------------------------------------------------

SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x100000
SOUL = 0x20010000
THIS = 0x20014000
PROGRESS = 0x20016000
EVAL_CTX = 0x20017000
COND = 0x20018000
CTOR_OBJ = 0x2001A000
ARENA = 0x20020000
ARENA_END = 0x20040000
HEAP = 0x20040000
HEAP_END = 0x20050000
STACK_CLEAR = 0x200E0000
STACK_TOP = 0x200F0000
SENTINEL = 0x200FF000

CLEAR_START = SOUL
CLEAR_LEN = HEAP_END - SOUL  # 0x40000
STACK_CLEAR_LEN = STACK_TOP - STACK_CLEAR
ZEROS_CLEAR = bytes(CLEAR_LEN)
ZEROS_STACK = bytes(STACK_CLEAR_LEN)


class Emulator:
    def __init__(self, pe: PEImage):
        try:
            from unicorn import (Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE,
                                 UC_PROT_ALL)
            from unicorn import x86_const as x86
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "unicorn is required for p06_agent39_probe.py: pip install unicorn"
            ) from exc
        self.uc_mod = __import__("unicorn")
        self.x86 = x86
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        # Map every PE section at its virtual address.
        for sec in pe.sections:
            size = align_up(max(sec["vsize"], sec["rsize"], 1), 0x1000)
            va = pe.image_base + sec["vaddr"]
            self.uc.mem_map(va, size, UC_PROT_ALL)
            if sec["rsize"]:
                self.uc.mem_write(va, pe.raw[sec["rptr"]:sec["rptr"] + sec["rsize"]])
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xF4")  # hlt; hook stops before execution
        self.uc.hook_add(UC_HOOK_CODE, self._h_sentinel,
                         begin=SENTINEL, end=SENTINEL)
        self.hit_sentinel = False
        self.state: dict = {}
        self._install_patches()
        self._install_entry_hooks()

    # -- Unicorn hook plumbing ------------------------------------------------
    def _h_sentinel(self, uc, address, size, user):
        self.hit_sentinel = True
        uc.emu_stop()

    def _patch_ret(self, va: int, callback):
        self.uc.mem_write(va, b"\xC3")
        self.uc.hook_add(self.uc_mod.UC_HOOK_CODE, callback, begin=va, end=va)

    def _entry_hook(self, va: int, callback):
        self.uc.hook_add(self.uc_mod.UC_HOOK_CODE, callback, begin=va, end=va)

    def _install_patches(self):
        self._patch_ret(V_GET_PROGRESS, self._h_get_progress)
        self._patch_ret(V_HAS_FINAL, self._h_has_final)
        self._patch_ret(V_MAP_LOOKUP, self._h_map_lookup)
        self._patch_ret(V_FLAG_LOOKUP, self._h_flag_lookup)
        self._patch_ret(V_ALLOC, self._h_alloc)
        self._patch_ret(V_MEMCPY, self._h_memcpy)
        self._patch_ret(V_FREE, self._h_free)
        self._patch_ret(V_TSET_INSERT, self._h_tset_insert)
        self._patch_ret(V_COOKIE, self._h_cookie)
        self._patch_ret(V_CTOR_PRE, self._h_ctor_pre)
        self._patch_ret(V_RESULT_BASE2, self._h_base2)
        self._patch_ret(V_EVAL_GET_CTX, self._h_eval_get_ctx)
        self._patch_ret(V_EVAL_GET_IDX, self._h_eval_get_idx)

    def _install_entry_hooks(self):
        self._entry_hook(V_HELPER, self._h_helper_entry)
        self._entry_hook(V_RESULT_BASE_CTOR, self._h_base_ctor_entry)

    # -- state ---------------------------------------------------------------
    def _reset_state(self):
        self.state = {
            "progress_ptr": 0,
            "progress_final": False,
            "acquired_slots": {},
            "flags": {},
            "eval_ctx_ptr": 0,
            "eval_idx": 0,
            "counts": {
                "get_progress": 0, "has_final": 0, "map_lookup": 0,
                "flag_lookup": 0, "alloc": 0, "memcpy": 0, "free": 0,
                "tset_insert": 0, "helper": 0, "ctx_get": 0, "idx_get": 0,
                "pre_ctor": 0, "base_ctor": 0, "base2": 0,
            },
            "tset_seen": set(),
            "allocs": [],
            "frees": [],
            "arena_cursor": ARENA,
            "heap_cursor": HEAP,
        }

    def _prepare_stack(self):
        self.hit_sentinel = False
        self.uc.mem_write(STACK_CLEAR, ZEROS_STACK)
        rsp = STACK_TOP - 8
        self.uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        self.uc.reg_write(self.x86.UC_X86_REG_RSP, rsp)

    def _prepare_call(self):
        self.uc.mem_write(CLEAR_START, ZEROS_CLEAR)
        self._prepare_stack()

    def _arena_alloc(self, size: int, alignment: int = 8) -> int:
        cur = align_up(self.state["arena_cursor"], alignment)
        end = cur + max(size, 1)
        if end > ARENA_END:
            raise RuntimeError("probe arena exhausted")
        self.state["arena_cursor"] = end
        return cur

    def _run(self, entry: int):
        self.uc.emu_start(entry, 0, count=2_000_000)
        if not self.hit_sentinel:
            raise RuntimeError("emulation did not return to sentinel (entry 0x%x)" % entry)

    def _aux(self) -> dict:
        allocs = self.state["allocs"]
        frees = self.state["frees"]
        return {
            "counts": {k: v for k, v in sorted(self.state["counts"].items()) if v},
            "tset_unique": len(self.state["tset_seen"]),
            "alloc_count": len(allocs),
            "alloc_sizes": [n for _p, n in allocs],
            "free_count": len(frees),
            "all_freed": all(p in frees for p, _n in allocs) if allocs else True,
            "live_allocs": sum(1 for p, _n in allocs if p not in frees),
        }

    # -- hook callbacks (patched entries: instruction at address is `ret`) ----
    def _h_get_progress(self, uc, address, size, user):
        self.state["counts"]["get_progress"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, self.state["progress_ptr"])

    def _h_has_final(self, uc, address, size, user):
        self.state["counts"]["has_final"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, 1 if self.state["progress_final"] else 0)

    def _h_map_lookup(self, uc, address, size, user):
        self.state["counts"]["map_lookup"] += 1
        key = uc.reg_read(self.x86.UC_X86_REG_RDX)
        uc.reg_write(self.x86.UC_X86_REG_RAX, self.state["acquired_slots"].get(key, 0))

    def _h_flag_lookup(self, uc, address, size, user):
        self.state["counts"]["flag_lookup"] += 1
        key = uc.reg_read(self.x86.UC_X86_REG_RDX)
        val = 1 if self.state["flags"].get(key, False) else 0
        uc.reg_write(self.x86.UC_X86_REG_RAX, val)

    def _h_alloc(self, uc, address, size, user):
        # Signature inferred from caller 0x144e2f746:
        # ecx=8, edx=8, r8d=count, r9d=0, [rsp+0x28]=&TArray.ptr, [rsp+0x30]=count,
        # [rsp+0x38]=&TArray.capacity.
        x86 = self.x86
        self.state["counts"]["alloc"] += 1
        rsp = uc.reg_read(x86.UC_X86_REG_RSP)
        out_addr = struct.unpack("<Q", uc.mem_read(rsp + 0x28, 8))[0]
        count = struct.unpack("<I", uc.mem_read(rsp + 0x30, 4))[0]
        cap_addr = struct.unpack("<Q", uc.mem_read(rsp + 0x38, 8))[0]
        nbytes = count * 8
        ptr = align_up(self.state["heap_cursor"], 16)
        self.state["heap_cursor"] = ptr + max(align_up(nbytes, 16), 16)
        if nbytes:
            uc.mem_write(ptr, bytes(nbytes))
        uc.mem_write(out_addr, struct.pack("<Q", ptr))
        if cap_addr:
            uc.mem_write(cap_addr, struct.pack("<I", count))
        self.state["allocs"].append((ptr, nbytes))
        uc.reg_write(x86.UC_X86_REG_RAX, ptr)

    def _h_memcpy(self, uc, address, size, user):
        x86 = self.x86
        self.state["counts"]["memcpy"] += 1
        dst = uc.reg_read(x86.UC_X86_REG_RCX)
        src = uc.reg_read(x86.UC_X86_REG_RDX)
        n = uc.reg_read(x86.UC_X86_REG_R8)
        if n:
            data = bytes(uc.mem_read(src, n))
            uc.mem_write(dst, data)
        uc.reg_write(x86.UC_X86_REG_RAX, dst)

    def _h_free(self, uc, address, size, user):
        self.state["counts"]["free"] += 1
        ptr = uc.reg_read(self.x86.UC_X86_REG_RCX)
        self.state["frees"].append(ptr)
        uc.reg_write(self.x86.UC_X86_REG_RAX, 0)

    def _h_tset_insert(self, uc, address, size, user):
        # Hooked TSet insert 0x141265780 invoked by helper with r8 = &DrinkID.
        # Model set membership in Python and keep the helper's TSet counters
        # consistent at [rbp-0x11] (Num, read into edi) and [rbp+0x1b]
        # (free count, read into r14d); helper returns edi - r14d.
        x86 = self.x86
        self.state["counts"]["tset_insert"] += 1
        r8 = uc.reg_read(x86.UC_X86_REG_R8)
        key = struct.unpack("<I", uc.mem_read(r8, 4))[0]
        seen = self.state["tset_seen"]
        seen.add(key)
        rbp = uc.reg_read(x86.UC_X86_REG_RBP)
        uc.mem_write(rbp - 0x11, struct.pack("<i", len(seen)))
        uc.mem_write(rbp + 0x1B, struct.pack("<i", 0))
        uc.reg_write(x86.UC_X86_REG_RAX, 0)

    def _h_cookie(self, uc, address, size, user):
        # __security_check_cookie leaves RAX intact in this build; the helper
        # keeps its return value in EAX across this call.
        pass

    def _h_helper_entry(self, uc, address, size, user):
        # Entry hook (not patched): reset per-invocation set.
        self.state["counts"]["helper"] += 1
        self.state["tset_seen"] = set()

    def _h_ctor_pre(self, uc, address, size, user):
        self.state["counts"]["pre_ctor"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, 0x11110000)

    def _h_base2(self, uc, address, size, user):
        self.state["counts"]["base2"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, 0)

    def _h_base_ctor_entry(self, uc, address, size, user):
        self.state["counts"]["base_ctor"] += 1

    def _h_eval_get_ctx(self, uc, address, size, user):
        self.state["counts"]["ctx_get"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, self.state["eval_ctx_ptr"])

    def _h_eval_get_idx(self, uc, address, size, user):
        self.state["counts"]["idx_get"] += 1
        uc.reg_write(self.x86.UC_X86_REG_RAX, self.state["eval_idx"] & 0xFFFFFFFF)

    # -- vector runners -------------------------------------------------------
    def run_eligibility(self, inp: dict):
        x86 = self.x86
        self._reset_state()
        self._prepare_call()
        prog = inp.get("progress") or {}
        present = bool(prog.get("present", False))
        self.state["progress_ptr"] = PROGRESS if present else 0
        self.state["progress_final"] = bool(prog.get("final_level", False)) if present else False
        self.state["flags"] = {
            int(k): bool(v) for k, v in (prog.get("flags") or {}).items()
        }
        for key, val in (inp.get("acquired") or {}).items():
            key_i = int(key)
            addr = self._arena_alloc(4, 4)
            self.uc.mem_write(addr, struct.pack("<i", int(val)))
            self.state["acquired_slots"][key_i] = addr
        soul = inp.get("soul")
        if soul is not None:
            s = SOUL
            self.uc.mem_write(s + 0x30, bytes([1 if soul.get("enabled", True) else 0]))
            self.uc.mem_write(s + 0x34, struct.pack("<Q", int(soul.get("soul_id", 101)) & 0xFFFFFFFF))
            self.uc.mem_write(s + 0x3C, bytes([int(soul.get("category", 1)) & 0xFF]))
            self.uc.mem_write(s + 0x108, struct.pack("<i", int(soul.get("min_level", 0))))
            allowed = [int(x) for x in (soul.get("allowed_levels") or [])]
            if allowed:
                arr = self._arena_alloc(4 * len(allowed), 4)
                self.uc.mem_write(arr, struct.pack("<" + "i" * len(allowed), *allowed))
                self.uc.mem_write(s + 0x110, struct.pack("<Q", arr))
                self.uc.mem_write(s + 0x118, struct.pack("<i", len(allowed)))
            self.uc.mem_write(s + 0x120, struct.pack("<i", int(soul.get("min_phase", 0))))
            self.uc.mem_write(s + 0x124, struct.pack("<i", int(soul.get("required_special_drinks", 0))))
            reqs = [int(x) for x in (soul.get("required_souls") or [])]
            if reqs:
                arr = self._arena_alloc(8 * len(reqs), 8)
                self.uc.mem_write(arr, struct.pack("<" + "Q" * len(reqs), *reqs))
                self.uc.mem_write(s + 0x128, struct.pack("<Q", arr))
                self.uc.mem_write(s + 0x130, struct.pack("<i", len(reqs)))
            self.uc.mem_write(s + 0x138, struct.pack(
                "<Q", int(soul.get("required_flag_key", 0)) & 0xFFFFFFFFFFFFFFFF))
            grant = int(soul.get("grant_key_items", 0))
            self.uc.mem_write(s + 0x198, struct.pack("<i", grant))
            if grant != 0:
                self.uc.mem_write(s + 0x190, struct.pack("<Q", ARENA))
            drinks = inp.get("unlocked_drinks") or []
            if drinks:
                ptrs = []
                for d in drinks:
                    if d is None:
                        ptrs.append(0)
                        continue
                    da = self._arena_alloc(0x60, 8)
                    self.uc.mem_write(da + 0x30, bytes([int(d.get("enabled", 0)) & 0xFF]))
                    self.uc.mem_write(da + 0x34, struct.pack(
                        "<I", int(d.get("drink_id", 0)) & 0xFFFFFFFF))
                    self.uc.mem_write(da + 0x48, bytes([int(d.get("special", 0)) & 0xFF]))
                    self.uc.mem_write(da + 0x49, bytes([int(d.get("draw_only", 0)) & 0xFF]))
                    ptrs.append(da)
                arr = self._arena_alloc(8 * len(ptrs), 8)
                self.uc.mem_write(arr, struct.pack("<" + "Q" * len(ptrs), *ptrs))
                self.uc.mem_write(PROGRESS + 0x2E0, struct.pack("<Q", arr))
                self.uc.mem_write(PROGRESS + 0x2E8, struct.pack("<i", len(ptrs)))
        self.uc.reg_write(x86.UC_X86_REG_RCX, THIS)
        self.uc.reg_write(x86.UC_X86_REG_RDX, SOUL if soul is not None else 0)
        self.uc.reg_write(x86.UC_X86_REG_R8D, int(inp.get("level", 0)) & 0xFFFFFFFF)
        self.uc.reg_write(x86.UC_X86_REG_R9D, int(inp.get("phase", 0)) & 0xFFFFFFFF)
        self._run(V_ELIG)
        al = self.uc.reg_read(x86.UC_X86_REG_RAX) & 0xFF
        if al not in (0, 1):
            raise RuntimeError("eligibility returned non-bool al=%d" % al)
        return bool(al), self._aux()

    def run_compare(self, op: int, a: int, b: int) -> bool:
        x86 = self.x86
        self._reset_state()
        self._prepare_call()
        self.uc.reg_write(x86.UC_X86_REG_ECX, op & 0xFF)
        self.uc.reg_write(x86.UC_X86_REG_EDX, a & 0xFFFFFFFF)
        self.uc.reg_write(x86.UC_X86_REG_R8D, b & 0xFFFFFFFF)
        self._run(V_COMPARE)
        al = self.uc.reg_read(x86.UC_X86_REG_RAX) & 0xFF
        return bool(al)

    def _write_cond(self, op: int, value: int):
        self.uc.mem_write(COND, bytes(0x80))
        self.uc.mem_write(COND + 0x38, bytes([op & 0xFF]))
        self.uc.mem_write(COND + 0x3C, struct.pack("<i", int(value)))

    def run_eval(self, op: int, value: int, idx: int, ctx_present: bool = True) -> bool:
        x86 = self.x86
        self._reset_state()
        self._prepare_call()
        self._write_cond(op, value)
        self.state["eval_ctx_ptr"] = EVAL_CTX if ctx_present else 0
        self.state["eval_idx"] = idx & 0xFFFFFFFF
        self.uc.reg_write(x86.UC_X86_REG_RCX, COND)
        self._run(V_RESULT_EVAL)
        al = self.uc.reg_read(x86.UC_X86_REG_RAX) & 0xFF
        if al not in (0, 1):
            raise RuntimeError("eval returned non-bool al=%d" % al)
        return bool(al)

    def run_ctor(self):
        x86 = self.x86
        self._reset_state()
        self._prepare_call()
        self.uc.mem_write(CTOR_OBJ, b"\xCC" * 0x100)
        self.uc.reg_write(x86.UC_X86_REG_RCX, CTOR_OBJ)
        self._run(V_RESULT_CTOR)
        rax = self.uc.reg_read(x86.UC_X86_REG_RAX)
        mem = bytes(self.uc.mem_read(CTOR_OBJ, 0x100))
        diff = []
        i = 0
        while i < len(mem):
            if mem[i] != 0xCC:
                j = i
                while j < len(mem) and mem[j] != 0xCC:
                    j += 1
                diff.append({"offset": i, "hex": mem[i:j].hex()})
                i = j
            else:
                i += 1
        return {"rax": hex(rax), "diff": diff}, self._aux()

    def run_ctor_then_eval(self, idx: int) -> bool:
        x86 = self.x86
        # First run the real ctor into fresh object memory.
        self._reset_state()
        self._prepare_call()
        self.uc.mem_write(CTOR_OBJ, b"\xCC" * 0x100)
        self.uc.reg_write(x86.UC_X86_REG_RCX, CTOR_OBJ)
        self._run(V_RESULT_CTOR)
        # Then evaluate on that object without touching its fields.
        self._reset_state()
        self._prepare_stack()
        self.state["eval_ctx_ptr"] = EVAL_CTX
        self.state["eval_idx"] = idx & 0xFFFFFFFF
        self.uc.reg_write(x86.UC_X86_REG_RCX, CTOR_OBJ)
        self._run(V_RESULT_EVAL)
        al = self.uc.reg_read(x86.UC_X86_REG_RAX) & 0xFF
        if al not in (0, 1):
            raise RuntimeError("eval-after-ctor returned non-bool al=%d" % al)
        return bool(al)


# ---------------------------------------------------------------------------
# Vector builders (deterministic order).
# ---------------------------------------------------------------------------

def _soul(**kw):
    base = {
        "enabled": True,
        "category": 1,
        "soul_id": 101,
        "min_level": 0,
        "allowed_levels": [],
        "min_phase": 0,
        "required_special_drinks": 0,
        "required_souls": [],
        "required_flag_key": 0,
        "grant_key_items": 0,
    }
    base.update(kw)
    return base


def _prog(present=True, final_level=False, flags=None):
    out = {"present": bool(present), "final_level": bool(final_level) if present else False}
    if flags:
        out["flags"] = {str(int(k)): bool(v) for k, v in flags.items()}
    return out


def _drink(drink_id, enabled=1, special=1, draw_only=0):
    return {"drink_id": drink_id, "enabled": enabled, "special": special, "draw_only": draw_only}


def _valid_drinks(n, start=10):
    return [_drink(start + i) for i in range(n)]


def build_eligibility_vectors():
    cases = []  # (id, input)

    def add(vid, soul, **kw):
        inp = {
            "soul": soul,
            "progress": kw.pop("progress", _prog(False)),
            "level": kw.pop("level", 1),
            "phase": kw.pop("phase", 0),
            "acquired": kw.pop("acquired", {}),
            "unlocked_drinks": kw.pop("unlocked_drinks", []),
        }
        if kw:
            raise ValueError("unused keys: %r" % kw)
        cases.append((vid, inp))

    # Basic reject/accept gates.
    add("elig_null_soul", None)
    add("elig_baseline_pass", _soul())
    add("elig_disabled", _soul(enabled=False))
    add("elig_nonunique_owned_positive", _soul(category=0), acquired={"101": 1})
    add("elig_nonunique_owned_zero", _soul(category=0), acquired={"101": 0})
    add("elig_nonunique_owned_negative", _soul(category=0), acquired={"101": -3})
    add("elig_nonunique_not_owned", _soul(category=0), acquired={})
    add("elig_unique_owned_ok", _soul(category=1), acquired={"101": 3})
    add("elig_category2_owned_reject", _soul(category=2), acquired={"101": 1})
    add("elig_category2_not_owned_ok", _soul(category=2), acquired={})
    add("elig_min_level_fail", _soul(min_level=3), level=2)
    add("elig_min_level_equal", _soul(min_level=3), level=3)
    add("elig_allowed_levels_contains", _soul(allowed_levels=[1, 2]), level=2)
    add("elig_allowed_levels_missing", _soul(allowed_levels=[1, 2]), level=3)
    add("elig_phase_fail", _soul(min_phase=2), phase=1)
    add("elig_phase_equal", _soul(min_phase=2), phase=2)

    # C02: RequiredUnlockedSpecialDrinkCount (+0x124).
    add("elig_c02_req_zero_no_progress",
        _soul(required_special_drinks=0), progress=_prog(False))
    add("elig_c02_req_negative_no_progress",
        _soul(required_special_drinks=-1), progress=_prog(False))
    add("elig_c02_progress_null_reject",
        _soul(required_special_drinks=1), progress=_prog(False), unlocked_drinks=_valid_drinks(1))
    add("elig_c02_req1_count0",
        _soul(required_special_drinks=1), progress=_prog(True), unlocked_drinks=[])
    add("elig_c02_req4_count3",
        _soul(required_special_drinks=4), progress=_prog(True), unlocked_drinks=_valid_drinks(3))
    add("elig_c02_req4_count4",
        _soul(required_special_drinks=4), progress=_prog(True), unlocked_drinks=_valid_drinks(4))
    add("elig_c02_req4_count5",
        _soul(required_special_drinks=4), progress=_prog(True), unlocked_drinks=_valid_drinks(5))
    dup = [_drink(10), _drink(10), _drink(20), _drink(20)]
    add("elig_c02_dup_ids_req4_fail",
        _soul(required_special_drinks=4), progress=_prog(True), unlocked_drinks=dup)
    add("elig_c02_dup_ids_req2_pass",
        _soul(required_special_drinks=2), progress=_prog(True), unlocked_drinks=dup)
    add("elig_c02_filter_disabled",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[_drink(10 + i, enabled=0) for i in range(4)])
    add("elig_c02_filter_non_special",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[_drink(10 + i, special=0) for i in range(4)])
    add("elig_c02_filter_draw_only",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[_drink(10 + i, draw_only=1) for i in range(4)])
    add("elig_c02_filter_null",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[None, _drink(10)])
    add("elig_c02_filter_null_only_req1_fail",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[None, None])
    mixed = [
        None,
        _drink(10, enabled=0, special=1),
        _drink(20, enabled=1, special=0),
        _drink(30, enabled=1, special=1, draw_only=1),
        _drink(40, enabled=1, special=1, draw_only=0),
        _drink(40, enabled=1, special=1, draw_only=0),
    ]
    add("elig_c02_filter_mixed_req1_pass",
        _soul(required_special_drinks=1), progress=_prog(True), unlocked_drinks=mixed)
    add("elig_c02_filter_mixed_req2_fail",
        _soul(required_special_drinks=2), progress=_prog(True), unlocked_drinks=mixed)
    add("elig_c02_nonzero_byte_values_pass",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[_drink(7, enabled=2, special=2, draw_only=0)])
    add("elig_c02_draw_only_byte2_reject",
        _soul(required_special_drinks=1), progress=_prog(True),
        unlocked_drinks=[_drink(7, enabled=1, special=1, draw_only=2)])
    add("elig_c02_zero_count_array",
        _soul(required_special_drinks=1), progress=_prog(True), unlocked_drinks=[])
    add("elig_c02_req_int_max_fail",
        _soul(required_special_drinks=2147483647), progress=_prog(True),
        unlocked_drinks=_valid_drinks(1))

    # RequiredSoulIDs.
    add("elig_req_souls_missing",
        _soul(required_souls=[202]), acquired={})
    add("elig_req_souls_zero",
        _soul(required_souls=[202]), acquired={"202": 0})
    add("elig_req_souls_negative",
        _soul(required_souls=[202]), acquired={"202": -2})
    add("elig_req_souls_present",
        _soul(required_souls=[202]), acquired={"202": 1})
    add("elig_req_souls_multi_one_missing",
        _soul(required_souls=[201, 202]), acquired={"201": 1})
    add("elig_req_souls_multi_all_present",
        _soul(required_souls=[201, 202]), acquired={"201": 1, "202": 2})

    # Required flag (+0x138, keyed save-flag lookup 0x144e0bdb0).
    add("elig_flag_key_zero_no_progress",
        _soul(required_flag_key=0), progress=_prog(False))
    add("elig_flag_set_progress_null",
        _soul(required_flag_key=777), progress=_prog(False))
    add("elig_flag_present_satisfied",
        _soul(required_flag_key=777), progress=_prog(True, flags={777: True}))
    add("elig_flag_present_unsatisfied",
        _soul(required_flag_key=777), progress=_prog(True, flags={777: False}))
    add("elig_flag_present_other_key_only",
        _soul(required_flag_key=777), progress=_prog(True, flags={888: True}))

    # Final-level mode (progress != null && HasFinalLevelFlag -> r15b=1).
    add("elig_final_skips_min_level_and_flag",
        _soul(min_level=5, min_phase=5, required_flag_key=777),
        progress=_prog(True, final_level=True), level=0, phase=0)
    add("elig_final_skips_allowed_levels",
        _soul(allowed_levels=[9]), progress=_prog(True, final_level=True), level=1)
    add("elig_final_skips_phase",
        _soul(min_phase=5), progress=_prog(True, final_level=True), phase=0)
    add("elig_final_skips_c02",
        _soul(required_special_drinks=5), progress=_prog(True, final_level=True),
        unlocked_drinks=[])
    add("elig_final_rejects_grant_key_items",
        _soul(grant_key_items=1), progress=_prog(True, final_level=True))
    add("elig_final_rejects_grant_with_req_soul_missing",
        _soul(grant_key_items=1, required_souls=[202]),
        progress=_prog(True, final_level=True), acquired={})
    add("elig_final_still_checks_required_souls_missing",
        _soul(required_souls=[202]), progress=_prog(True, final_level=True), acquired={})
    add("elig_final_required_souls_present_pass",
        _soul(required_souls=[202]), progress=_prog(True, final_level=True),
        acquired={"202": 1})
    add("elig_final_disabled_still_rejected",
        _soul(enabled=False), progress=_prog(True, final_level=True))
    add("elig_final_nonunique_owned_still_rejected",
        _soul(category=0), progress=_prog(True, final_level=True), acquired={"101": 1})
    add("elig_nonfinal_grant_items_ignored",
        _soul(grant_key_items=1), progress=_prog(True, final_level=False))
    add("elig_progress_null_grant_items_ignored",
        _soul(grant_key_items=1), progress=_prog(False))
    add("elig_nonfinal_req_drinks_fail_with_final_progress_present",
        _soul(required_special_drinks=1), progress=_prog(True, final_level=False),
        unlocked_drinks=[])

    # Combined paths + aux checks.
    add("elig_c02_and_req_souls_pass",
        _soul(required_special_drinks=4, required_souls=[202]),
        progress=_prog(True, final_level=False), acquired={"202": 1},
        unlocked_drinks=_valid_drinks(4))
    add("elig_c02_pass_but_req_soul_missing",
        _soul(required_special_drinks=4, required_souls=[202]),
        progress=_prog(True, final_level=False), acquired={},
        unlocked_drinks=_valid_drinks(4))
    add("elig_c02_then_flag_satisfied",
        _soul(required_special_drinks=4, required_flag_key=777),
        progress=_prog(True, final_level=False, flags={777: True}),
        unlocked_drinks=_valid_drinks(4))
    add("elig_flag_check_after_req_souls_pass",
        _soul(required_souls=[202], required_flag_key=777),
        progress=_prog(True, final_level=False, flags={777: True}),
        acquired={"202": 1})

    return [
        {"id": vid, "rule": "soul_eligibility", "input": inp, "expected": ref_elig(inp)}
        for vid, inp in cases
    ]


def build_compare_vectors():
    ops = [0, 1, 2, 3, 4, 5, 6, 255]
    pairs = [
        (5, 5), (3, 5), (5, 3), (-1, 0), (0, -1), (-5, -5),
        (2147483647, -2147483648), (-2147483648, -2147483648),
    ]
    out = []
    for op in ops:
        for a, b in pairs:
            inp = {"op": op, "a": a, "b": b}
            out.append({
                "id": "compare_op%d_a%d_b%d" % (op, a, b),
                "rule": "compare_op",
                "input": inp,
                "expected": ref_compare(op, a, b),
            })
    return out


def build_eval_vectors():
    cases = []  # (id, op, value, idx, ctx_present)

    def add(vid, op, value, idx, ctx=True):
        cases.append((vid, op, value, idx, ctx))

    add("eval_null_ctx_false", 0, 1, 1, False)
    add("eval_default_eq1_idx1_true", 0, 1, 1)
    add("eval_default_eq1_idx2_false", 0, 1, 2)
    add("eval_default_eq1_idx0_false", 0, 1, 0)
    add("eval_default_eq1_idxneg1_false", 0, 1, -1)
    add("eval_eq2_idx2_true", 0, 2, 2)
    add("eval_eq3_idx2_false", 0, 3, 2)
    for op in range(6):
        add("eval_op%d_2_2" % op, op, 2, 2)
        add("eval_op%d_3_2" % op, op, 2, 3)
        add("eval_op%d_1_2" % op, op, 2, 1)
    add("eval_op6_invalid_false", 6, 2, 2)
    add("eval_op255_invalid_false", 255, 2, 2)
    add("eval_op2_lt_neg1_0_true", 2, 0, -1)
    add("eval_op4_gt_neg1_0_false", 4, 0, -1)
    add("eval_op4_gt_1_neg1_true", 4, -1, 1)
    add("eval_op5_ge_2_2_true", 5, 2, 2)
    add("eval_op3_le_neg5_neg5_true", 3, -5, -5)

    out = []
    for vid, op, value, idx, ctx in cases:
        inp = {"op": op, "value": value, "idx": idx, "ctx_present": ctx}
        expected = bool(ctx) and ref_compare(op, idx, value)
        out.append({"id": vid, "rule": "cond_result_index", "input": inp, "expected": expected})
    return out


def build_ctor_vectors():
    return [
        {
            "id": "resultindex_ctor_from_0xcc",
            "rule": "resultindex_ctor",
            "input": {"prefill_byte": "cc", "object_va": hex(CTOR_OBJ)},
            "expected": {
                "rax": hex(CTOR_OBJ),
                "diff": [
                    {"offset": 0, "hex": "8861564701000000"},
                    {"offset": 40, "hex": "00"},
                    {"offset": 44, "hex": "0000000000000000"},
                    {"offset": 56, "hex": "00"},
                    {"offset": 60, "hex": "01000000"},
                ],
            },
        },
        {
            "id": "resultindex_defaults_after_ctor_idx1_true",
            "rule": "cond_result_index_after_ctor",
            "input": {"idx": 1},
            "expected": True,
        },
        {
            "id": "resultindex_defaults_after_ctor_idx2_false",
            "rule": "cond_result_index_after_ctor",
            "input": {"idx": 2},
            "expected": False,
        },
    ]


# ---------------------------------------------------------------------------
# Probe execution / reporting.
# ---------------------------------------------------------------------------

def build_document(exe_path: Path) -> dict:
    raw = exe_path.read_bytes()
    size = len(raw)
    sha = hashlib.sha256(raw).hexdigest()
    pe = PEImage(raw)
    errors = []

    anchors_out = []
    for aid, va, expected_hex, note in ANCHORS:
        try:
            actual = pe.read_va(va, len(bytes.fromhex(expected_hex))).hex()
        except Exception as exc:
            actual = None
            errors.append("anchor %s: %s" % (aid, exc))
        ok = actual == expected_hex
        if not ok and actual is not None:
            errors.append("anchor %s at 0x%x: got %s expected %s" % (aid, va, actual, expected_hex))
        anchors_out.append({
            "id": aid, "va": "0x%x" % va, "bytes": expected_hex,
            "actual": actual, "ok": ok, "note": note,
        })

    emu = Emulator(pe)
    vectors_out = []
    counts_by_rule: dict[str, int] = {}
    passed_by_rule: dict[str, int] = {}

    def record(vec: dict, actual, aux=None):
        out = dict(vec)
        out["actual"] = actual
        if aux is not None:
            out["aux"] = aux
        out["pass"] = actual == vec["expected"]
        vectors_out.append(out)
        rule = vec["rule"]
        counts_by_rule[rule] = counts_by_rule.get(rule, 0) + 1
        if out["pass"]:
            passed_by_rule[rule] = passed_by_rule.get(rule, 0) + 1
        if not out["pass"]:
            errors.append("vector %s: expected %r actual %r" % (
                vec["id"], vec["expected"], actual))

    for vec in build_eligibility_vectors():
        actual, aux = emu.run_eligibility(vec["input"])
        record(vec, actual, aux)
    for vec in build_compare_vectors():
        inp = vec["input"]
        actual = emu.run_compare(inp["op"], inp["a"], inp["b"])
        record(vec, actual)
    for vec in build_eval_vectors():
        inp = vec["input"]
        actual = emu.run_eval(inp["op"], inp["value"], inp["idx"], inp["ctx_present"])
        record(vec, actual)
    for vec in build_ctor_vectors():
        rule = vec["rule"]
        if rule == "resultindex_ctor":
            actual, aux = emu.run_ctor()
            record(vec, actual, aux)
        elif rule == "cond_result_index_after_ctor":
            actual = emu.run_ctor_then_eval(vec["input"]["idx"])
            record(vec, actual)
        else:
            raise ValueError("unknown ctor rule %s" % rule)

    # Aux sanity checks that lock the C02 filter/cleanup behavior.
    by_id = {v["id"]: v for v in vectors_out}

    def aux_of(vid):
        return by_id[vid].get("aux", {})

    if aux_of("elig_c02_req4_count4").get("alloc_count") != 1 or \
            aux_of("elig_c02_req4_count4").get("free_count") != 1 or \
            aux_of("elig_c02_req4_count4").get("all_freed") is not True:
        errors.append("aux guard failed: req4_count4 allocation/cleanup")
    if aux_of("elig_c02_req4_count4").get("tset_unique") != 4:
        errors.append("aux guard failed: req4_count4 tset_unique")
    for vid in ("elig_c02_req_zero_no_progress", "elig_c02_progress_null_reject",
                "elig_c02_req1_count0"):
        a = aux_of(vid)
        if vid == "elig_c02_req1_count0" and a.get("alloc_count") != 0:
            errors.append("aux guard failed: zero-count array allocated")
        if vid != "elig_c02_req1_count0" and a.get("alloc_count") != 0:
            errors.append("aux guard failed: %s allocated" % vid)
    if aux_of("elig_c02_filter_mixed_req2_fail").get("tset_unique") != 1:
        errors.append("aux guard failed: mixed filter unique count")
    if aux_of("elig_final_skips_c02").get("counts", {}).get("helper", 0) != 0:
        errors.append("aux guard failed: final mode called helper")
    if aux_of("elig_final_skips_min_level_and_flag").get("counts", {}).get("flag_lookup", 0) != 0:
        errors.append("aux guard failed: final mode called flag lookup")
    if aux_of("elig_flag_present_satisfied").get("counts", {}).get("flag_lookup", 0) != 1:
        errors.append("aux guard failed: flag lookup not called exactly once")
    if aux_of("elig_c02_pass_but_req_soul_missing").get("counts", {}).get("helper", 0) != 1:
        errors.append("aux guard failed: C02 helper not called before RequiredSoulIDs")
    if aux_of("elig_c02_and_req_souls_pass").get("counts", {}).get("get_progress", 0) != 2:
        errors.append("aux guard failed: expected 2 progress getter calls in C02 path")
    ctor_aux = aux_of("resultindex_ctor_from_0xcc")
    if ctor_aux.get("counts", {}).get("pre_ctor", 0) != 1 or \
            ctor_aux.get("counts", {}).get("base_ctor", 0) != 1 or \
            ctor_aux.get("counts", {}).get("base2", 0) != 1:
        errors.append("aux guard failed: ctor call sequence")

    total = len(vectors_out)
    passed = sum(1 for v in vectors_out if v["pass"])
    doc = {
        "schema": "p06-agent39-emulation-v1",
        "generator": "tools/rev/p06_agent39_probe.py",
        "exe": {
            "size": size,
            "sha256": sha,
            "expected_size": EXPECTED_SIZE,
            "expected_sha256": EXPECTED_SHA256,
            "size_ok": size == EXPECTED_SIZE,
            "sha256_ok": sha == EXPECTED_SHA256,
        },
        "evidence": {
            "ok": not errors,
            "errors": sorted(errors),
            "anchor_count": len(anchors_out),
            "anchors_ok": sum(1 for a in anchors_out if a["ok"]),
            "anchors": anchors_out,
        },
        "summary": {
            "vector_count": total,
            "passed": passed,
            "failed": total - passed,
            "by_rule": dict(sorted(counts_by_rule.items())),
            "passed_by_rule": dict(sorted(passed_by_rule.items())),
        },
        "vectors": vectors_out,
    }
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to original shipping exe")
    ap.add_argument("--emit", metavar="PATH", help="write deterministic vectors JSON to PATH")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH",
                    help="compare generated JSON text with saved file")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    exe = Path(args.exe)
    if not exe.is_file():
        print("MISSING EXE: %s" % exe, file=sys.stderr)
        return 2
    try:
        doc = build_document(exe)
    except RuntimeError as exc:
        print("PROBE ERROR: %s" % exc, file=sys.stderr)
        return 2
    text = dumps(doc)
    data = text.encode("utf-8")
    ok = doc["evidence"]["ok"] and doc["summary"]["failed"] == 0
    ok = ok and doc["exe"]["size_ok"] and doc["exe"]["sha256_ok"]

    if args.emit:
        out = Path(args.emit)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        print("wrote %s (%d bytes, sha256 %s)" % (
            out, len(data), hashlib.sha256(data).hexdigest()))
    if args.expect_json:
        saved = Path(args.expect_json)
        if not saved.is_file():
            print("CHECK FAIL: missing " + str(saved))
            return 1
        if saved.read_bytes() != data:
            print("CHECK FAIL: generated JSON differs from " + str(saved))
            ok = False
        else:
            print("CHECK OK: %s sha256=%s" % (saved, hashlib.sha256(data).hexdigest()))

    if args.json:
        print(text, end="")
    else:
        ex = doc["exe"]
        ev = doc["evidence"]
        sm = doc["summary"]
        print("exe size=%d sha256=%s size_ok=%s sha256_ok=%s" % (
            ex["size"], ex["sha256"], ex["size_ok"], ex["sha256_ok"]))
        print("anchors %d/%d passed" % (ev["anchors_ok"], ev["anchor_count"]))
        print("vectors %d/%d passed by_rule=%s" % (
            sm["passed"], sm["vector_count"], json.dumps(sm["by_rule"], sort_keys=True)))
        if ev["errors"]:
            for err in ev["errors"]:
                print("ERROR: " + err)
        print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    if args.check or args.expect_json:
        return 0 if ok else 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
