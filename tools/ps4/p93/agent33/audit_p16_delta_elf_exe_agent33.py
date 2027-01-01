#!/usr/bin/env python3
"""p93 agent-33: independent original-exe vs PS4-ELF audit of the p16 delta (U10).

Compares, from raw bytes only (no disassembler dependency):
  1. the original shipping exe (sha256 9c657b78...) U10 gate at
     0x144e08212..0x144e08241 (RVA 0x4e08212),
  2. the compiled `dg::gameplay::search::native_can_advance_challenge` machine
     code in the canonical ELF a1b86d9f (source 5ad3c14a, pre-p16 p95+p87 tree),
  3. the p16-merged ELF 9f39fd06 (source 7fbce423 = 5ad3c14a + b713d4ef).

Key finding recorded by this audit:
  * The canonical PS4 ELF compiled the pre-fix C++ (`win + 1 < 1`,
    `(win + 1) + rounds > required_wins`) into `test r8d,r8d; js` plus a
    32-bit `lea/inc` sum closed by an UNSIGNED compare `setbe` (`0f 96 c0`).
  * The p16-fixed PS4 ELF compiles the explicit wrap/64-bit code into
    `cmp r8d,0x7ffffffe; ja` + `movsxd`/`add rdx,rcx`/`cmp rdx,rax; setbe`,
    which is instruction-for-instruction the shipping exe gate semantics.
  * Both ELFs are semantically EQUIVALENT to the shipping exe on every tested
    input (boundary grid + deterministic random sample + the 5
    `ca_win_intmax*` parity fixtures): the pre-fix PS4 build's folded form is
    still correct because the 32-bit sum never wraps below 0x80000000 for
    positive `rounds` when `win == INT_MAX`, and `setbe` is unsigned.
  * The 5 parity mismatches `u10_can_advance[12..16]` reported by agent-19/6
    come from the host g++ -O2 build of the pre-fix source, which emitted a
    SIGNED 32-bit compare (`setle`, `0f 9e c0`) under signed-overflow UB and
    returned true on those 5 inputs. They are a host-build artifact and are
    NOT present in the canonical PS4 ELF bytes.
  * The U11/U18/U19 native search-rule functions added by the p16 delta
    (`search_native_rules.{h,cpp}`) are not linked into either ELF: the
    archive member is never referenced by the runtime (only by its unit test)
    and no `search_rules` / `native_soul_endures_recall` symbols are present.
    The entire linked p16 delta in 9f39fd06 is the U10 gate above.

Exit 0 only if every blocking check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import struct
import sys
from pathlib import Path

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_U10_FUNC_RVA = 0x4E08170
EXE_U10_GATE_RVA = 0x4E08212

# 0x144e08170 prologue: mov [rsp+8],rbx; mov [rsp+0x10],rsi; push rdi; sub rsp,0x20; movsxd rbx,edx
EXE_FUNC_PROLOGUE = bytes.fromhex("48895c24084889742410574883ec204863da")
# 0x144e08212..0x144e08241 (gate after skip-cost/enabled checks):
#   mov eax,[rdi+0x274] / inc eax / cmp eax,1 / jl fail / test ebx,ebx / jle fail /
#   cmp [rdi+0x238],ecx / jl fail / movsxd rdx,[rsi+0xa8] / test edx,edx / jle fail /
#   movsxd rcx,eax / add rcx,rbx / cmp rcx,rdx / jg fail
EXE_U10_GATE_BYTES = bytes.fromhex(
    "8b8774020000ffc083f8017cd185db7ecd398f380200007cc5486396a800000085d2"
    "7eba4863c84803cb483bca7faf"
)

# U11/U19 function entries cited by src/gameplay/search_native_rules.h: first bytes
# recorded solely as entry/address spot checks (semantic recovery belongs to p16).
EXE_P16_ENTRY_SPOT = {
    "U11_SoulEnduresRecall_0x144d92950": (0x4D92950, bytes.fromhex("48895c2410")),
    "U11_HasEscapeSpecialSoul_0x144d91a70": (0x4D91A70, bytes.fromhex("48895c240848896c2410")),
    "U19_NotifyFamDefeatedBySkillItem_0x144e2f190": (0x4E2F190, bytes.fromhex("488bc45541554156")),
    "U19_GrantKeyItem_0x144e2e240": (0x4E2E240, bytes.fromhex("40535541564883ec20")),
}

CANON_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_ELF_SIZE = 8561560
FIXED_ELF_SHA256 = "9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3"
FIXED_ELF_SIZE = 8561560

U10_MANGLED = (
    "_ZN2dg8gameplay6search28native_can_advance_challenge"
    "ERKNS1_21NativeChallengePlayerEPKNS1_19NativeChallengeDataEi"
)

# canonical a1b86d9f @0x31e16a..0x31e18b (folded pre-fix gate, UNSIGNED setbe):
#   mov r8d,[rdi+4] / test r8d,r8d / js fail / cmp [rdi+8],esi / jl fail /
#   mov eax,[rcx+0x2c] / test eax,eax / jle fail / lea ecx,[rdx+r8] / inc ecx /
#   cmp ecx,eax / setbe al
CANON_FOLDED_GATE_SNIPPET = bytes.fromhex(
    "448b47044585c078ca3977087cc58b412c85c07e94428d0c02ffc139c10f96c05dc3"
)
# p16-merged 9f39fd06 @0x31e16a..0x31e197 (overflow-safe gate, same form as exe):
#   mov r8d,[rdi+4] / cmp r8d,0x7ffffffe / ja fail / cmp [rdi+8],esi / jl fail /
#   movsxd rax,[rcx+0x2c] / test rax,rax / jle fail / inc r8d / mov ecx,r8d /
#   mov edx,edx / add rdx,rcx / cmp rdx,rax / setbe al
FIXED_GATE_SNIPPET = bytes.fromhex(
    "448b47044181f8feffff7f77c63977087cc14863412c4885c07e8e41ffc04489c189d2"
    "4801ca4839c20f96c05dc3"
)

SEARCH_RULES_SYMBOL_KEYS = (
    "search_rules",
    "native_soul_endures_recall",
    "native_has_escape_special_soul",
    "native_bp_reward_interaction",
    "native_reward_effect_decision",
    "native_reward_slot",
    "native_notify_fam_defeated",
    "native_grant_key_item",
    "native_fam_defeat",
)

# The 5 parity fixtures u10.can_advance[12..16] of tools/gameplay/p16_agent6_search_parity.py
# (player level 5, coins 1000, rounds 5; record enabled, required_wins per row).
CRITICAL_FIXTURE_CASES = [
    dict(id="ca_win_intmax", win=2147483647, req=10, two_opts=True, rounds=5),
    dict(id="ca_win_intmax_reqmax", win=2147483647, req=2147483647, two_opts=False, rounds=5),
    dict(id="ca_win_intmax_minus1", win=2147483646, req=10, two_opts=True, rounds=5),
    dict(id="ca_win_intmax_minus1_reqmax", win=2147483646, req=2147483647, two_opts=False, rounds=5),
    dict(id="ca_win_intmax_minus5", win=2147483642, req=10, two_opts=True, rounds=5),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x: int) -> int:
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def u32(x: int) -> int:
    return x & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# Exact predicate emulations of the three machine-code sequences.
# Each returns True only when every gate passes (equivalent to `return true`).
# ---------------------------------------------------------------------------
def gate_exe(win: int, rounds: int, cost: int, coins: int, required_wins: int) -> bool:
    """Original shipping exe 0x144e08212..0x144e08241."""
    eax = u32(u32(win) + 1)                      # mov eax,[rdi+274]; inc eax (32-bit wrap)
    if s32(eax) < 1:                             # cmp eax,1; jl fail
        return False
    if s32(rounds) <= 0:                         # test ebx,ebx; jle fail
        return False
    if s32(coins) < s32(cost):                   # cmp [rdi+238],ecx; jl fail
        return False
    rdx = s64(s32(required_wins))                # movsxd rdx,[rsi+0xa8]
    if rdx <= 0:                                 # test edx,edx; jle fail
        return False
    rcx = s64(s32(eax)) + s64(s32(rounds))       # movsxd rcx,eax; add rcx,rbx
    if rcx > rdx:                                # cmp rcx,rdx; jg fail
        return False
    return True


def gate_elf_canon(win: int, rounds: int, cost: int, coins: int, required_wins: int) -> bool:
    """a1b86d9f compiled gate: win<0 via js, 32-bit sum, UNSIGNED setbe."""
    if s32(rounds) <= 0:                         # test edx,edx; jle fail
        return False
    r8d = u32(win)                               # mov r8d,[rdi+4]
    if s32(r8d) < 0:                             # test r8d,r8d; js fail
        return False
    if s32(coins) < s32(cost):                   # cmp [rdi+8],esi; jl fail
        return False
    eax = s32(required_wins)                     # mov eax,[rcx+0x2c]
    if eax <= 0:                                 # test eax,eax; jle fail
        return False
    ecx = u32(u32(rounds) + r8d)                 # lea ecx,[rdx+r8]
    ecx = u32(ecx + 1)                           # inc ecx
    return ecx <= u32(eax)                       # cmp ecx,eax; setbe al (unsigned)


def gate_elf_fixed(win: int, rounds: int, cost: int, coins: int, required_wins: int) -> bool:
    """9f39fd06 compiled gate: unsigned > 0x7ffffffe reject, 64-bit unsigned sum compare."""
    if s32(rounds) <= 0:                         # test edx,edx; jle fail
        return False
    r8d = u32(win)                               # mov r8d,[rdi+4]
    if r8d > 0x7FFFFFFE:                         # cmp r8d,0x7ffffffe; ja fail
        return False                             # rejects win<0 and win==INT_MAX
    if s32(coins) < s32(cost):                   # cmp [rdi+8],esi; jl fail
        return False
    rax = s64(s32(required_wins))                # movsxd rax,[rcx+0x2c]
    if rax <= 0:                                 # test rax,rax; jle fail
        return False
    r8d = u32(r8d + 1)                           # inc r8d
    rcx = r8d                                    # mov ecx,r8d (zero-extend)
    rdx = u32(rounds)                            # mov edx,edx (zero-extend, rounds>0)
    rdx = (rdx + rcx) & 0xFFFFFFFFFFFFFFFF       # add rdx,rcx
    return rdx <= (rax & 0xFFFFFFFFFFFFFFFF)     # cmp rdx,rax; setbe al


def pe_rva_to_offset(data: bytes, rva: int):
    if data[:2] != b"MZ":
        return None, 0
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if pe + 24 > len(data) or data[pe:pe + 4] != b"PE\0\0":
        return None, 0
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    imagebase = (
        struct.unpack_from("<Q", data, opt + 24)[0]
        if magic == 0x20B
        else struct.unpack_from("<I", data, opt + 28)[0]
    )
    sec = opt + optsz
    for i in range(nsec):
        o = sec + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr), imagebase
    return None, imagebase


def elf_parse(data: bytes):
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not a little-endian ELF64")
    e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_phentsize = struct.unpack_from("<H", data, 0x36)[0]
    e_phnum = struct.unpack_from("<H", data, 0x38)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x3E)[0]
    phdrs = []
    for i in range(e_phnum):
        o = e_phoff + i * e_phentsize
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
            "<IIQQQQQQ", data, o
        )
        phdrs.append((p_type, p_offset, p_vaddr, p_filesz))
    secs = []
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        name, typ, flags, addr, offset, size, link, info, align, entsize = struct.unpack_from(
            "<IIQQQQIIQQ", data, o
        )
        secs.append(dict(name=name, typ=typ,addr=addr, offset=offset, size=size, link=link,
                         entsize=entsize))
    shstr = data[secs[e_shstrndx]["offset"]:secs[e_shstrndx]["offset"] + secs[e_shstrndx]["size"]]
    for s in secs:
        end = shstr.find(b"\0", s["name"])
        s["n"] = shstr[s["name"]:end].decode("utf-8", "replace")
    return phdrs, secs


def elf_vaddr_to_offset(phdrs, vaddr: int):
    for p_type, p_offset, p_vaddr, p_filesz in phdrs:
        if p_type == 1 and p_vaddr <= vaddr < p_vaddr + p_filesz:
            return p_offset + (vaddr - p_vaddr)
    return None


def elf_symbols(data: bytes, secs):
    out = []
    for sec in secs:
        if sec["typ"] != 2:  # SHT_SYMTAB
            continue
        strt = secs[sec["link"]]
        strs = data[strt["offset"]:strt["offset"] + strt["size"]]
        entsize = sec["entsize"] or 24
        for i in range(sec["size"] // entsize):
            o = sec["offset"] + i * entsize
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                "<IBBHQQ", data, o
            )
            end = strs.find(b"\0", st_name)
            nm = strs[st_name:end].decode("utf-8", "replace") if st_name < len(strs) else ""
            out.append(dict(name=nm, value=st_value, size=st_size, shndx=st_shndx))
    return out


def elf_scan_tokens(data: bytes):
    return {
        "host_git_path": data.count(b"C:/Program Files/Git"),
        "program_files": data.count(b"Program Files"),
        "nul_wrapped_app0_shaders": data.count(b"\x00/app0/assets/shaders\x00"),
        "app0_shaders_substr": data.count(b"/app0/assets/shaders"),
        "drive_c_slash": data.count(b"C:/"),
    }


def elf_gate(data: bytes):
    phdrs, secs = elf_parse(data)
    syms = elf_symbols(data, secs)
    exact = [s for s in syms if s["name"] == U10_MANGLED]
    if not exact:
        return None, None, syms, phdrs, secs
    h = exact[0]
    off = elf_vaddr_to_offset(phdrs, h["value"])
    if off is None:
        return None, h, syms, phdrs, secs
    return data[off:off + h["size"]], h, syms, phdrs, secs


def run_audit(exe_path: Path, elf_canon_path: Path, elf_fixed_path: Path):
    checks = []

    def chk(cid: str, ok: bool, detail: str, blocking: bool = True):
        checks.append(dict(id=cid, ok=bool(ok), blocking=blocking, detail=detail))

    # --- original exe ---
    exe = exe_path.read_bytes()
    exe_sha = sha256_bytes(exe)
    chk("exe.sha256", exe_sha == EXE_SHA256 and len(exe) == EXE_SIZE,
        f"sha256={exe_sha} bytes={len(exe)} expected={EXE_SHA256}/{EXE_SIZE}")
    gate_off, imagebase = pe_rva_to_offset(exe, EXE_U10_GATE_RVA)
    func_off, _ = pe_rva_to_offset(exe, EXE_U10_FUNC_RVA)
    exe_gate = exe[gate_off:gate_off + len(EXE_U10_GATE_BYTES)] if gate_off is not None else b""
    exe_pro = exe[func_off:func_off + len(EXE_FUNC_PROLOGUE)] if func_off is not None else b""
    chk("exe.u10_gate_bytes",
        gate_off is not None and exe_gate == EXE_U10_GATE_BYTES,
        f"va=0x{imagebase + EXE_U10_GATE_RVA:x} rva=0x{EXE_U10_GATE_RVA:x} "
        f"fileoff={hex(gate_off) if gate_off is not None else None} bytes={exe_gate.hex()}")
    chk("exe.u10_prologue",
        func_off is not None and exe_pro == EXE_FUNC_PROLOGUE,
        f"va=0x{imagebase + EXE_U10_FUNC_RVA:x} rva=0x{EXE_U10_FUNC_RVA:x} "
        f"fileoff={hex(func_off) if func_off is not None else None} bytes={exe_pro.hex()}")
    entry_spot = {}
    for name, (rva, prefix) in EXE_P16_ENTRY_SPOT.items():
        o, _ = pe_rva_to_offset(exe, rva)
        b = exe[o:o + 16] if o is not None else b""
        good = o is not None and len(b) == 16 and b.startswith(prefix)
        entry_spot[name] = dict(va=f"0x{imagebase + rva:x}", fileoff=o, first16=b.hex(), ok=bool(good))
        chk(f"exe.p16_entry.{name}", good, f"first16={b.hex()} expected_prefix={prefix.hex()}",
            blocking=False)

    # --- ELFs ---
    canon = elf_canon_path.read_bytes()
    fixed = elf_fixed_path.read_bytes()
    canon_sha, fixed_sha = sha256_bytes(canon), sha256_bytes(fixed)
    chk("elf.canon.sha256", canon_sha == CANON_ELF_SHA256 and len(canon) == CANON_ELF_SIZE,
        f"sha256={canon_sha} bytes={len(canon)} expected={CANON_ELF_SHA256}/{CANON_ELF_SIZE}")
    chk("elf.fixed.sha256", fixed_sha == FIXED_ELF_SHA256 and len(fixed) == FIXED_ELF_SIZE,
        f"sha256={fixed_sha} bytes={len(fixed)} expected={FIXED_ELF_SHA256}/{FIXED_ELF_SIZE}")

    canon_code, canon_sym, canon_syms, canon_ph, canon_secs = elf_gate(canon)
    fixed_code, fixed_sym, fixed_syms, fixed_ph, fixed_secs = elf_gate(fixed)
    canon_has_folded = canon_code is not None and CANON_FOLDED_GATE_SNIPPET in canon_code
    canon_has_fixed = canon_code is not None and FIXED_GATE_SNIPPET in canon_code
    fixed_has_fixed = fixed_code is not None and FIXED_GATE_SNIPPET in fixed_code
    fixed_has_folded = fixed_code is not None and CANON_FOLDED_GATE_SNIPPET in fixed_code
    chk("elf.canon.u10_folded_unsigned_gate",
        canon_has_folded and not canon_has_fixed,
        f"symbol={canon_sym['name'] if canon_sym else None} vaddr=0x{canon_sym['value']:x} "
        f"size={canon_sym['size']} folded={canon_has_folded} fixed={canon_has_fixed} "
        f"code={canon_code.hex() if canon_code else None}")
    chk("elf.fixed.u10_overflow_safe_gate",
        fixed_has_fixed and not fixed_has_folded,
        f"symbol={fixed_sym['name'] if fixed_sym else None} vaddr=0x{fixed_sym['value']:x} "
        f"size={fixed_sym['size']} fixed={fixed_has_fixed} folded={fixed_has_folded} "
        f"code={fixed_code.hex() if fixed_code else None}")

    canon_tok = elf_scan_tokens(canon)
    fixed_tok = elf_scan_tokens(fixed)
    for tag, tok in (("canon", canon_tok), ("fixed", fixed_tok)):
        chk(f"elf.{tag}.clean_shader_path",
            tok["host_git_path"] == 0 and tok["program_files"] == 0 and tok["drive_c_slash"] == 0
            and tok["app0_shaders_substr"] == 1 and tok["nul_wrapped_app0_shaders"] == 1,
            json.dumps(tok, sort_keys=True))

    # --- linked-symbol delta between the two ELFs ---
    canon_by_name = {s["name"]: s for s in canon_syms if s["name"]}
    fixed_by_name = {s["name"]: s for s in fixed_syms if s["name"]}
    only_fixed = sorted(set(fixed_by_name) - set(canon_by_name))
    only_canon = sorted(set(canon_by_name) - set(fixed_by_name))
    rules_canon = sorted(n for n in canon_by_name if any(k in n for k in SEARCH_RULES_SYMBOL_KEYS))
    rules_fixed = sorted(n for n in fixed_by_name if any(k in n for k in SEARCH_RULES_SYMBOL_KEYS))
    chk("elf.delta.no_search_rules_symbols",
        len(rules_canon) == 0 and len(rules_fixed) == 0,
        f"canon_hits={rules_canon} fixed_hits={rules_fixed} "
        "(U11/U18/U19 search_native_rules TU has no runtime callers; archive member not linked)")
    u10_changed = (
        canon_by_name.get(U10_MANGLED) is not None
        and fixed_by_name.get(U10_MANGLED) is not None
        and canon_by_name[U10_MANGLED]["size"] == 204
        and fixed_by_name[U10_MANGLED]["size"] == 216
    )
    size_changed_other = sorted(
        n for n in set(canon_by_name) & set(fixed_by_name)
        if n != U10_MANGLED and canon_by_name[n]["size"] != fixed_by_name[n]["size"]
    )
    addr_deltas = sorted({
        fixed_by_name[n]["value"] - canon_by_name[n]["value"]
        for n in set(canon_by_name) & set(fixed_by_name)
        if fixed_by_name[n]["value"] != canon_by_name[n]["value"]
    })
    section_names_c = [s["n"] for s in canon_secs]
    section_names_f = [s["n"] for s in fixed_secs]
    rodata_same = (
        next((s["size"] for s in canon_secs if s["n"] == ".rodata"), None)
        == next((s["size"] for s in fixed_secs if s["n"] == ".rodata"), None)
    )
    chk("elf.delta.only_u10_symbol_changed",
        u10_changed and len(only_fixed) == 0 and len(only_canon) == 0
        and len(size_changed_other) == 0 and addr_deltas == [16]
        and section_names_c == section_names_f and rodata_same,
        f"u10_size {canon_by_name.get(U10_MANGLED, {}).get('size')}->"
        f"{fixed_by_name.get(U10_MANGLED, {}).get('size')}; "
        f"symbols only_in_fixed={len(only_fixed)} only_in_canon={len(only_canon)}; "
        f"other_size_changed={size_changed_other[:5]}; symbol_addr_deltas={addr_deltas}; "
        f"sections_equal={section_names_c == section_names_f} rodata_same_size={rodata_same}")
    chk("elf.delta.no_new_global_symbols",
        len(only_fixed) == 0,
        f"only_in_fixed={only_fixed[:20]}", blocking=False)

    # --- differential emulation ---
    wins = [-0x80000000, -0x7FFFFFFF, -5, -2, -1, 0, 1, 2, 5, 10, 100,
            0x7FFFFFF0, 0x7FFFFFF5, 0x7FFFFFFA, 0x7FFFFFFB, 0x7FFFFFFC, 0x7FFFFFFD,
            0x7FFFFFFE, 0x7FFFFFFF]
    rounds_list = [-0x80000000, -5, -1, 0, 1, 2, 5, 10, 100, 0x7FFFFFF0, 0x7FFFFFFE, 0x7FFFFFFF]
    req_list = [-0x80000000, -1, 0, 1, 2, 5, 10, 100, 1000,
                0x7FFFFFF0, 0x7FFFFFFC, 0x7FFFFFFD, 0x7FFFFFFE, 0x7FFFFFFF]
    pairs = [(0, 0), (5, 4), (5, 5), (10, 9), (10, 10), (0, 1), (1, 0),
             (400, 399), (400, 400), (0x7FFFFFFF, 0x7FFFFFFF), (10, 0x7FFFFFFF), (0x7FFFFFFF, -1)]
    total = 0
    m_fixed = 0
    m_canon = 0
    canon_samples = []
    fixed_samples = []
    for w in wins:
        for r in rounds_list:
            for req in req_list:
                for cost, coins in pairs:
                    total += 1
                    a = gate_exe(w, r, cost, coins, req)
                    b = gate_elf_fixed(w, r, cost, coins, req)
                    c = gate_elf_canon(w, r, cost, coins, req)
                    if a != b:
                        m_fixed += 1
                        if len(fixed_samples) < 10:
                            fixed_samples.append(dict(win=s32(w), rounds=s32(r), req=s32(req),
                                                      cost=s32(cost), coins=s32(coins), exe=a, fixed=b))
                    if a != c:
                        m_canon += 1
                        if len(canon_samples) < 10:
                            canon_samples.append(dict(win=s32(w), rounds=s32(r), req=s32(req),
                                                      cost=s32(cost), coins=s32(coins), exe=a, canon=c))
    chk("emu.boundary_grid.exe_vs_fixed", m_fixed == 0,
        f"grid={total} mismatches={m_fixed} samples={fixed_samples}")
    chk("emu.boundary_grid.exe_vs_canon", m_canon == 0,
        f"grid={total} mismatches={m_canon} samples={canon_samples}")

    rng = random.Random(20270101)
    rand_total = 200000
    rm_canon = 0
    rm_fixed = 0
    rand_samples = []
    for _ in range(rand_total):
        vals = [rng.randint(-0x80000000, 0x7FFFFFFF) for _ in range(5)]
        # bias half the cases to small positive rounds/cost/coins so the gates after the
        # win check are actually reached
        if rng.random() < 0.5:
            vals[1] = rng.randint(-2, 200)
            vals[2] = rng.randint(-2, 1000)
            vals[3] = rng.randint(-2, 1000)
            vals[4] = rng.randint(-2, 0x7FFFFFFF)
        win, rounds, cost, coins, req = vals
        a = gate_exe(win, rounds, cost, coins, req)
        c = gate_elf_canon(win, rounds, cost, coins, req)
        f = gate_elf_fixed(win, rounds, cost, coins, req)
        if a != c:
            rm_canon += 1
        if a != f:
            rm_fixed += 1
        if a != c or a != f:
            if len(rand_samples) < 10:
                rand_samples.append(dict(win=win, rounds=rounds, cost=cost, coins=coins,
                                         req=req, exe=a, canon=c, fixed=f))
    chk("emu.random_200k.exe_vs_canon", rm_canon == 0,
        f"random_cases={rand_total} mismatches={rm_canon} samples={rand_samples}")
    chk("emu.random_200k.exe_vs_fixed", rm_fixed == 0,
        f"random_cases={rand_total} mismatches={rm_fixed} samples={rand_samples}")

    critical_rows = []
    for c in CRITICAL_FIXTURE_CASES:
        e = gate_exe(c["win"], c["rounds"], 400 if c["rounds"] == 5 else 800, 1000, c["req"])
        k = gate_elf_canon(c["win"], c["rounds"], 400 if c["rounds"] == 5 else 800, 1000, c["req"])
        f = gate_elf_fixed(c["win"], c["rounds"], 400 if c["rounds"] == 5 else 800, 1000, c["req"])
        critical_rows.append(dict(c, exe=e, canon=k, fixed=f, expected=False))
    chk("emu.critical_fixtures_12_16_match_exe",
        all(r["exe"] is False and r["canon"] is False and r["fixed"] is False for r in critical_rows),
        json.dumps(critical_rows))

    blocking_ok = all(c["ok"] for c in checks if c["blocking"])
    result = dict(
        task="p93-agent33-p16-delta-elf-exe-audit",
        verdict="PASS" if blocking_ok else "FAIL",
        finding=(
            "canonical PS4 ELF a1b86d9f U10 gate is semantically equivalent to the shipping exe "
            "(folded 32-bit unsigned compare); p16-fixed ELF 9f39fd06 compiles the exact exe "
            "semantics; the 5 parity mismatches are a host g++-O2 signed-compare UB artifact, "
            "not present in the canonical PS4 ELF; U11/U18/U19 search_native_rules symbols are "
            "not linked into either ELF; linked p16 delta = U10 code only"
        ),
        checks_total=len(checks),
        checks_failed=[c["id"] for c in checks if not c["ok"]],
        checks_blocking_failed=[c["id"] for c in checks if not c["ok"] and c["blocking"]],
        exe=dict(path=str(exe_path), sha256=exe_sha, bytes=len(exe),
                 imagebase=f"0x{imagebase:x}", u10_gate_fileoff=gate_off,
                 u10_gate_bytes=exe_gate.hex()),
        elf_canonical=dict(path=str(elf_canon_path), sha256=canon_sha, bytes=len(canon),
                           u10_vaddr=f"0x{canon_sym['value']:x}" if canon_sym else None,
                           u10_size=canon_sym["size"] if canon_sym else None,
                           gate_form="folded_unsigned_setbe" if canon_has_folded else "other",
                           tokens=canon_tok, search_rules_symbols=len(rules_canon)),
        elf_p16_fixed=dict(path=str(elf_fixed_path), sha256=fixed_sha, bytes=len(fixed),
                           u10_vaddr=f"0x{fixed_sym['value']:x}" if fixed_sym else None,
                           u10_size=fixed_sym["size"] if fixed_sym else None,
                           gate_form="overflow_safe_64bit_setbe" if fixed_has_fixed else "other",
                           tokens=fixed_tok, search_rules_symbols=len(rules_fixed)),
        elf_symbol_delta=dict(only_in_fixed=only_fixed[:20], only_in_canon=only_canon[:20],
                              other_size_changed=size_changed_other[:20],
                              symbol_addr_deltas=addr_deltas,
                              sections_equal=section_names_c == section_names_f,
                              rodata_same_size=rodata_same,
                              u10_size_before=canon_by_name.get(U10_MANGLED, {}).get("size"),
                              u10_size_after=fixed_by_name.get(U10_MANGLED, {}).get("size")),
        emulation=dict(boundary_grid_total=total, boundary_exe_vs_fixed=m_fixed,
                       boundary_exe_vs_canon=m_canon, boundary_canon_samples=canon_samples,
                       random_total=rand_total, random_exe_vs_canon=rm_canon,
                       random_exe_vs_fixed=rm_fixed, random_samples=rand_samples,
                       critical_fixture_rows=critical_rows),
        p16_entry_spot_checks=entry_spot,
        checks=checks,
    )
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--elf-canon", required=True)
    ap.add_argument("--elf-fixed", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    result = run_audit(Path(args.exe), Path(args.elf_canon), Path(args.elf_fixed))
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(f"AGENT33_P16_DELTA_AUDIT {result['verdict']} checks={result['checks_total']} "
          f"failed={result['checks_failed']} "
          f"boundary exe_vs_canon={result['emulation']['boundary_exe_vs_canon']} "
          f"exe_vs_fixed={result['emulation']['boundary_exe_vs_fixed']} "
          f"random exe_vs_canon={result['emulation']['random_exe_vs_canon']} "
          f"exe_vs_fixed={result['emulation']['random_exe_vs_fixed']}")
    for c in result["checks"]:
        tag = "PASS" if c["ok"] else ("FAIL" if c["blocking"] else "INFO-FAIL")
        print(tag + " " + c["id"] + ": " + c["detail"][:240])
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
