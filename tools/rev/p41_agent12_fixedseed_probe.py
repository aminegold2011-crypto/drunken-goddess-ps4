#!/usr/bin/env python3
"""p41 helper agent-12: C09 (U02 FixedSeed) static probe.

Verifies, against the shipped UE 5.8 Windows executable, the fixed-seed
initialization path of the search/collection subsystem:

  * seed-init function rooted at 0x1444679b0 (three chained .pdata records)
    and its only direct .text caller 0x1444637e2;
  * option parsing of "-Deterministic", "-UseFixedTimeStep" (config only) and
    "-FixedSeed" (command line, FParse::Param pattern);
  * the default QPC-seeded branch and fixed branch:
        fixed  -> [0x1488140b8]=1, srand(0) at 0x144468878,
                  LCG/float stream seed 0 via 0x1411a40c0
        default-> [0x1488140b8]=0, srand(low32(QPC1)),
                  stream seed low32(QPC2)
  * r15d == 0 at 0x144468869 (the fixed branch loads srand/stream seeds from
    r15d) via a basic-block must-zero dataflow proof over the seed subgraph;
  * FRunnableThreadWin::GuardedRun (0x14132d4e0) checks byte 0x1488140b8 and
    skips its QPC -> srand reseed when the byte is 1;
  * BuildSearchAssignments (split .pdata 0x144e2a3f0/0x144e2a3fa) has exactly
    one rand() call at 0x144e2a418, so fixed mode gives srand(0) -> rand()
    determinism for search assignments;
  * Windows UCRT srand(seed)/rand() first-5 vectors for reference seeds;
  * shipped Config tree scan (10 SteamInput/*.vdf files, no FixedSeed config).

This is a static byte/disassembly probe plus a live Windows UCRT CRT vector
capture; no game code is executed.  JSON output is deterministic (no
timestamps/paths from the host).

Usage:
  python tools/rev/p41_agent12_fixedseed_probe.py --check
  python tools/rev/p41_agent12_fixedseed_probe.py --emit [--out analysis/rev/p41_agent12_c09_fixedseed.json]

Dependencies (PyPI): pefile, capstone.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

import capstone
import pefile

SCHEMA = "dgps4.rev.p41_agent12_c09_fixedseed/1"
TOOL = "tools/rev/p41_agent12_fixedseed_probe.py"
EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
CONFIG_DIR = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Config"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_BASE = 0x140000000

SEED_INIT_START = 0x1444679B0
SEED_INIT_END = 0x1444692FA
SEED_INIT_PDATA = [
    (0x1444679B0, 0x144467ABC),
    (0x144467ABC, 0x144467D87),
    (0x144467D87, 0x1444692FA),
]
SEED_INIT_CALLERS = [0x1444637E2]
R15_REGION = (0x14446813F, 0x144468876)
FIXED_BRANCH = 0x144468869

BUILD_SEARCH_START = 0x144E2A3F0
BUILD_SEARCH_END = 0x144E2A5A3
BUILD_SEARCH_PDATA = [
    (0x144E2A3F0, 0x144E2A3FA),
    (0x144E2A3FA, 0x144E2A5A3),
]
BUILD_SEARCH_RANGE = (0x144E20000, 0x144E40000)
RAND_CALL = 0x144E2A418

GUARDED_RUN_ENTRY = 0x14132D4E0
GUARDED_RUN_END = 0x14132D60C

IAT_QPC = 0x1468F1B40
IAT_QPF = 0x1468F1408
IAT_GETTID = 0x1468F1B38
IAT_TRUNCF = 0x1468F28D0
IAT_RAND = 0x1468F2E28
IAT_SRAND = 0x1468F2E40

EXPECTED_IMPORTS = {
    IAT_QPC: ("KERNEL32.dll", "QueryPerformanceCounter"),
    IAT_QPF: ("KERNEL32.dll", "QueryPerformanceFrequency"),
    IAT_GETTID: ("KERNEL32.dll", "GetCurrentThreadId"),
    IAT_TRUNCF: ("api-ms-win-crt-math-l1-1-0.dll", "truncf"),
    IAT_RAND: ("api-ms-win-crt-utility-l1-1-0.dll", "rand"),
    IAT_SRAND: ("api-ms-win-crt-utility-l1-1-0.dll", "srand"),
}

STR_DETERMINISTIC = 0x147553C50
STR_USEFIXEDTIMESTEP = 0x147553C70
STR_FIXEDSEED = 0x147553C98
EXPECTED_STRINGS = [
    (STR_DETERMINISTIC, "Deterministic"),
    (STR_USEFIXEDTIMESTEP, "UseFixedTimeStep"),
    (STR_FIXEDSEED, "FixedSeed"),
]

GLOBAL_STREAM_SEED = 0x14880857C
GLOBAL_FIXED_FLAG = 0x1488140B8
GLOBAL_B9 = 0x1488140B9

# (va, exact bytes hex, mnemonic, branch/memory target or None)
ANCHORS = [
    # r15 zeroing / writes in the seed initialization function.
    (0x14446813F, "4533ff", "xor", None),
    (0x144468642, "448bfb", "mov", None),
    (0x144468645, "452bfc", "sub", None),
    (0x14446869A, "4533ff", "xor", None),
    # Option parsing: Deterministic, UseFixedTimeStep, FixedSeed.
    (0x144468744, "41be01000000", "mov", None),
    (0x14446874A, "c60568b93a0400", "mov", GLOBAL_B9),
    (0x144468751, "e86abbe1fc", "call", 0x1412842C0),
    (0x144468759, "488d15f0b40e03", "lea", STR_DETERMINISTIC),
    (0x144468760, "e85bb1e6fc", "call", 0x1412D38C0),
    (0x144468765, "0fb6f8", "movzx", None),
    (0x144468768, "84c0", "test", None),
    (0x14446876A, "751c", "jne", 0x144468788),
    (0x14446876C, "e84fbbe1fc", "call", 0x1412842C0),
    (0x144468774, "488d15f5b40e03", "lea", STR_USEFIXEDTIMESTEP),
    (0x14446877B, "e840b1e6fc", "call", 0x1412D38C0),
    (0x144468780, "84c0", "test", None),
    (0x144468782, "7504", "jne", 0x144468788),
    (0x144468784, "32db", "xor", None),
    (0x144468786, "eb02", "jmp", 0x14446878A),
    (0x144468788, "b301", "mov", None),
    (0x144468792, "888da0010000", "mov", None),
    (0x144468816, "889da0010000", "mov", None),
    # Seed-switch tests.
    (0x144468821, "4084ff", "test", None),
    (0x144468824, "7543", "jne", FIXED_BRANCH),
    (0x144468826, "40383d8cb83a04", "cmp", GLOBAL_B9),
    (0x14446882D, "753a", "jne", FIXED_BRANCH),
    (0x14446882F, "e88cbae1fc", "call", 0x1412842C0),
    (0x144468837, "488d155ab40e03", "lea", STR_FIXEDSEED),
    (0x14446883E, "e87db0e6fc", "call", 0x1412D38C0),
    (0x144468843, "84c0", "test", None),
    (0x144468845, "7522", "jne", FIXED_BRANCH),
    # Default QPC branch.
    (0x144468847, "488d4d88", "lea", None),
    (0x14446884B, "880567b83a04", "mov", GLOBAL_FIXED_FLAG),
    (0x144468851, "ff15e9924802", "call", IAT_QPC),
    (0x144468857, "8b5d88", "mov", None),
    (0x14446885A, "488d4d88", "lea", None),
    (0x14446885E, "ff15dc924802", "call", IAT_QPC),
    (0x144468864, "8b7d88", "mov", None),
    (0x144468867, "eb0d", "jmp", 0x144468876),
    # Fixed branch + common tail.
    (FIXED_BRANCH, "c60548b83a0401", "mov", GLOBAL_FIXED_FLAG),
    (0x144468870, "418bdf", "mov", None),
    (0x144468873, "418bff", "mov", None),
    (0x144468876, "8bcb", "mov", None),
    (0x144468878, "ff15c2a54802", "call", IAT_SRAND),
    (0x14446887E, "8bcf", "mov", None),
    (0x144468880, "e83bb8d3fc", "call", 0x1411A40C0),
    # FRunnableThreadWin::GuardedRun gate on 0x1488140b8.
    (0x14132D516, "803d9b6b4e0700", "cmp", GLOBAL_FIXED_FLAG),
    (0x14132D51D, "7515", "jne", 0x14132D534),
    (0x14132D51F, "488d4c2448", "lea", None),
    (0x14132D524, "ff1516465c05", "call", IAT_QPC),
    (0x14132D52A, "8b4c2448", "mov", None),
    (0x14132D52E, "ff150c595c05", "call", IAT_SRAND),
    (0x14132D534, "ff1596455c05", "call", None),
    # LCG/float stream function 0x1411a4070 and setter 0x1411a40c0.
    (0x1411A4074, "6905fe4466073584b30b", "imul", GLOBAL_STREAM_SEED),
    (0x1411A4083, "056b631936", "add", None),
    (0x1411A4088, "8905ee446607", "mov", GLOBAL_STREAM_SEED),
    (0x1411A408E, "25ffff7f00", "and", None),
    (0x1411A4093, "0d0000803f", "or", None),
    (0x1411A40A5, "ff1525e87405", "call", IAT_TRUNCF),
    (0x1411A40AB, "f30f5cf0", "subss", None),
    (0x1411A40BB, "c3", "ret", None),
    (0x1411A40C0, "890db6446607", "mov", GLOBAL_STREAM_SEED),
    (0x1411A40C6, "c3", "ret", None),
    # BuildSearchAssignments 10-byte split prologue + single rand() call.
    (0x144E2A3F0, "488bc4", "mov", None),
    (0x144E2A3F3, "57", "push", None),
    (0x144E2A3F4, "4154", "push", None),
    (0x144E2A3F6, "4883ec78", "sub", None),
    (RAND_CALL, "ff150a8aac01", "call", IAT_RAND),
    (0x144E2A42D, "89842490000000", "mov", None),
    (0x144E2A437, "89842494000000", "mov", None),
]

EXPECTED_CRT = {
    0: [38, 7719, 21238, 2437, 8855],
    1: [41, 18467, 6334, 26500, 19169],
    12345: [7584, 19164, 25795, 22125, 5828],
    0xDEADBEEF: [18337, 16920, 18732, 19770, 16163],
}

RE_STORE_IMM = re.compile(rb"\xc6\x05.....", re.DOTALL)
RE_STORE_REG = re.compile(
    rb"(?:[\x40-\x4f])?\x88[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", re.DOTALL
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_image():
    raw = EXE.read_bytes()
    pe = pefile.PE(data=raw, fast_load=False)
    base = pe.OPTIONAL_HEADER.ImageBase
    secs = []
    for s in pe.sections:
        secs.append(
            {
                "name": s.Name.rstrip(b"\x00").decode("ascii", "replace"),
                "va": base + s.VirtualAddress,
                "raw_off": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
                "vsize": s.Misc_VirtualSize,
            }
        )
    return raw, pe, base, secs


def read_va(raw, secs, va, n):
    for s in secs:
        if s["va"] <= va and va + n <= s["va"] + s["raw_size"]:
            o = s["raw_off"] + (va - s["va"])
            return raw[o : o + n]
    raise ValueError(f"VA range {va:#x}+{n:#x} not in raw sections")


def text_info(base, secs):
    s = next(x for x in secs if x["name"] == ".text")
    return s


def pdata_records(raw, pe, base, secs):
    d = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    blob = read_va(raw, secs, base + d.VirtualAddress, d.Size)
    recs = []
    for i in range(d.Size // 12):
        b, e, u = struct.unpack_from("<III", blob, i * 12)
        if b == 0 and e == 0:
            continue
        recs.append((base + b, base + e, base + u))
    recs.sort()
    return recs


def has_pdata_record(recs, start, end):
    return any(r[0] == start and r[1] == end for r in recs)


def find_e8_callers(raw, base, secs, target):
    s = text_info(base, secs)
    buf = raw[s["raw_off"] : s["raw_off"] + s["raw_size"]]
    tva = s["va"]
    out = []
    pos = 0
    while True:
        i = buf.find(b"\xe8", pos)
        if i < 0:
            break
        pos = i + 1
        if i + 5 <= len(buf):
            rel = struct.unpack_from("<i", buf, i + 1)[0]
            va = tva + i
            if va + 5 + rel == target:
                out.append(va)
    return out


def find_ff15_refs(raw, base, secs, iat):
    s = text_info(base, secs)
    buf = raw[s["raw_off"] : s["raw_off"] + s["raw_size"]]
    tva = s["va"]
    out = []
    pos = 0
    while True:
        i = buf.find(b"\xff\x15", pos)
        if i < 0:
            break
        pos = i + 1
        if i + 6 <= len(buf):
            disp = struct.unpack_from("<i", buf, i + 2)[0]
            va = tva + i
            if va + 6 + disp == iat:
                out.append(va)
    return out


def scan_rip_byte_stores(raw, base, secs, target):
    """Scan .text for RIP-relative byte stores (C6 05 imm8 and [REX] 88 /r
    with mod=00 rm=101) whose effective address equals target."""
    s = text_info(base, secs)
    buf = raw[s["raw_off"] : s["raw_off"] + s["raw_size"]]
    tva = s["va"]
    hits = []
    for m in RE_STORE_IMM.finditer(buf):
        va = tva + m.start()
        disp = struct.unpack_from("<i", buf, m.start() + 2)[0]
        if va + 7 + disp == target:
            hits.append((va, buf[m.start() : m.start() + 7].hex()))
    for m in RE_STORE_REG.finditer(buf):
        va = tva + m.start()
        b = m.group()
        end_off = m.end()
        if end_off + 4 > len(buf):
            continue
        disp = struct.unpack_from("<i", buf, end_off)[0]
        if va + len(b) + 4 + disp == target:
            full = buf[m.start() : end_off + 4]
            hits.append((va, full.hex()))
    # De-duplicate preserving address order; drop overlapping false parses
    # where a REX-prefixed encoding was also matched from its second byte.
    hits = sorted(set(hits))
    filtered = []
    for va, hx in hits:
        if any(ova != va and ova <= va < ova + len(bytes.fromhex(ohx)) for ova, ohx in hits):
            # Only keep the longest/match whose instruction boundaries align;
            # verify via exact known bytes later.  For our targets no such
            # overlap occurs.
            pass
        filtered.append((va, hx))
    return filtered


MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
MD.detail = True


def disasm_range(raw, secs, start, end):
    blob = read_va(raw, secs, start, end - start)
    out = []
    cur = start
    for ins in MD.disasm(blob, start):
        if ins.address != cur:
            raise ValueError(f"disassembly gap at {cur:#x} (got {ins.address:#x})")
        if ins.address + ins.size > end:
            raise ValueError(f"instruction at {ins.address:#x} crosses end {end:#x}")
        out.append(ins)
        cur = ins.address + ins.size
        if cur == end:
            break
    if cur != end:
        raise ValueError(f"disassembly stopped at {cur:#x}, expected {end:#x}")
    return out


def insn_text(ins):
    return f"{ins.mnemonic} {ins.op_str}".strip()


def insn_mem_target(ins):
    for op in ins.operands:
        if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
            return ins.address + ins.size + op.mem.disp
    return None


def insn_branch_target(ins):
    if ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
        if ins.mnemonic.startswith("j") or ins.mnemonic == "call":
            return ins.operands[0].imm
    return None


def reg_name(ins, reg):
    return ins.reg_name(reg)


def writes_r15(ins):
    out = []
    for op in ins.operands:
        if op.type == capstone.x86.X86_OP_REG and (op.access & capstone.CS_AC_WRITE):
            nm = reg_name(ins, op.reg)
            if nm in ("r15", "r15d", "r15w", "r15b"):
                out.append(nm)
    # Include implicit writes as a safety net.
    try:
        _reads, writes = ins.regs_access()
    except Exception:
        writes = []
    for reg in writes:
        nm = reg_name(ins, reg)
        if nm in ("r15", "r15d", "r15w", "r15b") and nm not in out:
            out.append(nm)
    return out


def is_zero_xor(ins):
    if ins.mnemonic != "xor" or len(ins.operands) != 2:
        return False
    a, b = ins.operands
    return (
        a.type == capstone.x86.X86_OP_REG
        and b.type == capstone.x86.X86_OP_REG
        and a.reg == b.reg
        and reg_name(ins, a.reg) in ("r15", "r15d", "r15w", "r15b")
    )


def must_zero_r15_analysis(raw, secs):
    """Forward must-zero dataflow for r15 over R15_REGION.

    Abstract state: True = r15 is guaranteed zero on all paths entering the
    instruction; False = not guaranteed.  Calls preserve r15 per Win64 ABI.
    """
    start, end = R15_REGION
    insns = disasm_range(raw, secs, start, end)
    by_addr = {i.address: i for i in insns}
    states = {start: True}
    work = [start]
    exits = set()
    writes = []
    seen_writes = set()
    while work:
        addr = work.pop()
        ins = by_addr[addr]
        st = states[addr]
        w = writes_r15(ins)
        if w:
            key = (addr, insn_text(ins))
            if key not in seen_writes:
                seen_writes.add(key)
                writes.append(
                    {"va": f"0x{addr:x}", "bytes": ins.bytes.hex(), "text": insn_text(ins)}
                )
            st2 = True if is_zero_xor(ins) else False
        else:
            st2 = st
        succs = []
        nxt = addr + ins.size
        mn = ins.mnemonic
        if mn in ("ret", "int3", "ud2"):
            pass
        elif mn == "jmp":
            t = insn_branch_target(ins)
            if t is None:
                raise ValueError(f"indirect jmp inside r15 region at {addr:#x}")
            if start <= t < end:
                succs.append(t)
            else:
                exits.add((addr, "jmp", t))
        elif mn.startswith("j"):
            t = insn_branch_target(ins)
            if t is None:
                raise ValueError(f"indirect jcc inside r15 region at {addr:#x}")
            if start <= t < end:
                succs.append(t)
            else:
                exits.add((addr, "jcc", t))
            if nxt < end:
                succs.append(nxt)
            else:
                exits.add((addr, "fallthrough", nxt))
        else:
            # Normal instruction or call: fall through; calls preserve r15.
            if nxt < end:
                succs.append(nxt)
            else:
                exits.add((addr, "fallthrough", nxt))
        for s in succs:
            if s not in by_addr:
                raise ValueError(f"successor {s:#x} is not an instruction boundary")
            if s not in states:
                states[s] = st2
                work.append(s)
            elif states[s] and not st2:
                states[s] = False
                work.append(s)
    # External direct branch scan: pre-region and post-region pdata bodies.
    external_into_region = []
    region_branches_out_before = []
    pre = disasm_range(raw, secs, SEED_INIT_START, start)
    post = disasm_range(raw, secs, end, SEED_INIT_END)
    for ins in pre + post:
        if ins.mnemonic.startswith("j"):
            t = insn_branch_target(ins)
            if t is not None and start <= t < end:
                external_into_region.append(
                    {"va": f"0x{ins.address:x}", "text": insn_text(ins), "target": f"0x{t:x}"}
                )
    for ins in insns:
        if ins.mnemonic.startswith("j"):
            t = insn_branch_target(ins)
            if t is not None and t < start:
                region_branches_out_before.append(
                    {"va": f"0x{ins.address:x}", "text": insn_text(ins), "target": f"0x{t:x}"}
                )
    return {
        "region": [f"0x{start:x}", f"0x{end:x}"],
        "instructions_decoded": len(insns),
        "entry_r15_is_cleared_at": "0x14446813f",
        "r15_writes_in_region": writes,
        "external_direct_branch_targets_into_region": external_into_region,
        "branches_from_region_to_before_region": region_branches_out_before,
        "out_of_region_exits": [
            {"va": f"0x{a:x}", "kind": k, "target": f"0x{t:x}"}
            for a, k, t in sorted(exits)
        ],
        "must_zero_at_0x144468869": bool(states.get(FIXED_BRANCH, False)),
        "reachable_instructions": len(states),
        "assumptions": [
            "Calls preserve r15 per Windows x64 ABI (r15 is nonvolatile).",
            "No indirect jump exists inside the r15 region (asserted).",
            "No direct branch from outside [0x14446813f,0x144468876) enters it (checked on the pre/post pdata bodies).",
        ],
    }


def crt_vectors():
    lib = ctypes.CDLL("ucrtbase.dll")
    lib.srand.argtypes = [ctypes.c_uint]
    lib.srand.restype = None
    lib.rand.argtypes = []
    lib.rand.restype = ctypes.c_int
    out = []
    for seed in (0, 1, 12345, 0xDEADBEEF):
        lib.srand(seed)
        vals = [int(lib.rand()) for _ in range(5)]
        out.append(
            {
                "seed": f"0x{seed:x}",
                "first5": vals,
                "matches_expected": vals == EXPECTED_CRT[seed],
            }
        )
    return out


def lcg_stream(seed, n):
    x = seed & 0xFFFFFFFF
    out = []
    for _ in range(n):
        x = (x * 0x0BB38435 + 0x3619636B) & 0xFFFFFFFF
        out.append(x)
    return out


def scan_config():
    out = {
        "dir_relative": "Config",
        "exists": CONFIG_DIR.is_dir(),
        "files": [],
        "file_count": 0,
        "total_bytes": 0,
        "terms_searched": ["fixedseed", "deterministic", "usefixedtimestep"],
        "terms_found": [],
    }
    if not CONFIG_DIR.is_dir():
        return out
    found = set()
    files = []
    total = 0
    for dp, _dn, fn in os.walk(CONFIG_DIR):
        for f in sorted(fn):
            p = Path(dp) / f
            rel = str(p.relative_to(CONFIG_DIR)).replace("\\", "/")
            data = p.read_bytes()
            files.append({"path": rel, "size": len(data)})
            total += len(data)
            low = data.lower()
            for term in out["terms_searched"]:
                if term.encode("ascii") in low or term.encode("utf-16le") in low:
                    found.add(term)
    files.sort(key=lambda x: x["path"])
    out["files"] = files
    out["file_count"] = len(files)
    out["total_bytes"] = total
    out["terms_found"] = sorted(found)
    return out


def build_payload():
    errors = []
    checks = []

    def chk(name, cond, detail=None):
        ok = bool(cond)
        rec = {"name": name, "ok": ok}
        if detail is not None:
            rec["detail"] = detail
        checks.append(rec)
        if not ok:
            errors.append(f"{name}: {detail}" if detail is not None else name)

    raw, pe, base, secs = load_image()
    sha = sha256_bytes(raw)
    chk("exe_size", len(raw) == EXPECTED_SIZE, f"{len(raw)} vs {EXPECTED_SIZE}")
    chk("exe_sha256", sha == EXPECTED_SHA256, f"{sha}")
    chk("image_base", base == EXPECTED_BASE, f"0x{base:x}")

    recs = pdata_records(raw, pe, base, secs)
    for i, (a, b) in enumerate(SEED_INIT_PDATA):
        chk(f"seed_init_pdata_record_{i}", has_pdata_record(recs, a, b), f"0x{a:x}..0x{b:x}")
    for i, (a, b) in enumerate(BUILD_SEARCH_PDATA):
        chk(f"build_search_pdata_record_{i}", has_pdata_record(recs, a, b), f"0x{a:x}..0x{b:x}")

    guarded_recs = [r for r in recs if r[0] <= GUARDED_RUN_ENTRY < r[1]]
    guarded_bounds = (
        [f"0x{guarded_recs[0][0]:x}", f"0x{guarded_recs[0][1]:x}"] if guarded_recs else None
    )
    chk(
        "guarded_run_pdata",
        guarded_recs and guarded_recs[0][0] == GUARDED_RUN_ENTRY and guarded_recs[0][1] == GUARDED_RUN_END,
        str(guarded_bounds),
    )

    # Direct .text callers of the seed-init root.
    callers = find_e8_callers(raw, base, secs, SEED_INIT_START)
    chk("seed_init_direct_callers", callers == SEED_INIT_CALLERS, ",".join(f"0x{c:x}" for c in callers))

    # Disassemble the whole seed function pdata body to get exact instruction facts.
    seed_insns = disasm_range(raw, secs, SEED_INIT_START, SEED_INIT_END)
    seed_by_addr = {i.address: i for i in seed_insns}

    # Anchor verification.
    anchor_facts = []
    for va, hx, mn, target in ANCHORS:
        ins = seed_by_addr.get(va)
        if ins is None:
            # Anchors outside the seed function body.
            blob = read_va(raw, secs, va, max(len(bytes.fromhex(hx)), 1))
            ins_cap = next(MD.disasm(read_va(raw, secs, va, 16), va), None)
            ins = ins_cap
        if ins is None:
            chk(f"anchor_{va:x}", False, "not decodable")
            continue
        got_hx = ins.bytes.hex()
        ok = got_hx == hx and ins.mnemonic == mn
        if target is not None:
            t_br = insn_branch_target(ins)
            t_mem = insn_mem_target(ins)
            ok = ok and (t_br == target or t_mem == target)
        chk(
            f"anchor_{va:x}",
            ok,
            f"{got_hx} {insn_text(ins)} vs {hx} {mn} target={target and hex(target)}",
        )
        anchor_facts.append(
            {
                "va": f"0x{va:x}",
                "bytes": hx,
                "text": insn_text(ins),
                "rip_mem_target": f"0x{insn_mem_target(ins):x}" if insn_mem_target(ins) else None,
                "branch_target": f"0x{insn_branch_target(ins):x}" if insn_branch_target(ins) else None,
            }
        )

    # UTF-16LE option strings.
    string_facts = {}
    for va, text in EXPECTED_STRINGS:
        want = text.encode("utf-16le") + b"\x00\x00"
        got = read_va(raw, secs, va, len(want))
        ok = got == want
        chk(f"string_{text}", ok, f"0x{va:x} {got[:32].hex()}")
        string_facts[text] = {"va": f"0x{va:x}", "utf16le_hex": want.hex()}

    # Import table bindings.
    imports_by_iat = {}
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode()
        for imp in entry.imports:
            imports_by_iat[imp.address] = {
                "dll": dll,
                "name": imp.name.decode() if imp.name else None,
            }
    import_facts = []
    for iat, (dll, name) in sorted(EXPECTED_IMPORTS.items()):
        got = imports_by_iat.get(iat)
        ok = got is not None and got["dll"] == dll and got["name"] == name
        chk(f"import_{name}", ok, f"0x{iat:x} {got}")
        import_facts.append({"iat": f"0x{iat:x}", "dll": dll, "name": name, "bound": ok})

    # Raw FF15 references.
    srand_refs = find_ff15_refs(raw, base, secs, IAT_SRAND)
    chk(
        "srand_ff15_refs",
        srand_refs == [0x14132D52E, 0x144468878],
        ",".join(f"0x{x:x}" for x in srand_refs),
    )
    rand_refs = find_ff15_refs(raw, base, secs, IAT_RAND)
    rand_in_build = [x for x in rand_refs if BUILD_SEARCH_RANGE[0] <= x < BUILD_SEARCH_RANGE[1]]
    chk("rand_ff15_ref_count", len(rand_refs) == 251, str(len(rand_refs)))
    chk("rand_first_ref", bool(rand_refs) and rand_refs[0] == 0x14125BE30, hex(rand_refs[0]) if rand_refs else "none")
    chk("build_search_single_rand_ref", rand_in_build == [RAND_CALL], ",".join(f"0x{x:x}" for x in rand_in_build))

    # Byte-store scan for the two globals (RIP-relative C6/88 forms).
    stores_b8 = scan_rip_byte_stores(raw, base, secs, GLOBAL_FIXED_FLAG)
    stores_b9 = scan_rip_byte_stores(raw, base, secs, GLOBAL_B9)
    chk(
        "stores_to_fixed_flag_b8",
        [v for v, _ in stores_b8] == [0x14446884B, 0x144468869],
        str([(hex(v), h) for v, h in stores_b8]),
    )
    chk(
        "stores_to_b9",
        [v for v, _ in stores_b9] == [0x14446874A],
        str([(hex(v), h) for v, h in stores_b9]),
    )

    # r15d must-zero dataflow proof.
    r15_proof = must_zero_r15_analysis(raw, secs)
    chk(
        "r15_must_zero_at_fixed_branch",
        r15_proof["must_zero_at_0x144468869"] is True,
        str(r15_proof["must_zero_at_0x144468869"]),
    )
    chk(
        "r15_no_external_branch_into_region",
        r15_proof["external_direct_branch_targets_into_region"] == [],
        str(r15_proof["external_direct_branch_targets_into_region"]),
    )
    chk(
        "r15_no_branch_out_before_region",
        r15_proof["branches_from_region_to_before_region"] == [],
        str(r15_proof["branches_from_region_to_before_region"]),
    )

    # CRT vectors.
    crt = crt_vectors()
    chk("crt_vectors_ucrtbase", all(v["matches_expected"] for v in crt), str(crt))

    # Config scan.
    cfg = scan_config()
    if cfg["exists"]:
        chk("config_file_count", cfg["file_count"] == 10, str(cfg["file_count"]))
        chk("config_files_are_steaminput_vdf", all(f["path"].startswith("SteamInput/") and f["path"].endswith(".vdf") for f in cfg["files"]), "")
        chk("config_no_fixedseed_terms", cfg["terms_found"] == [], str(cfg["terms_found"]))
    else:
        chk("config_dir_present", False, "Config directory missing")

    # Build switch truth table from verified branch layout.
    switch_table = []
    for det in (False, True):
        for uts in (False, True):
            for fseed in (False, True):
                fixed = det or fseed
                switch_table.append(
                    {
                        "deterministic": det,
                        "use_fixed_time_step": uts,
                        "fixed_seed": fseed,
                        "fixed_branch": fixed,
                        "crt_srand_seed": 0 if fixed else "low32(QPC1)",
                        "float_stream_seed": 0 if fixed else "low32(QPC2)",
                    }
                )
    chk(
        "switch_table_shape",
        len(switch_table) == 8
        and sum(1 for r in switch_table if r["fixed_branch"]) == 6
        and sum(1 for r in switch_table if not r["fixed_branch"]) == 2,
        "",
    )

    lcg_states = lcg_stream(0, 5)
    lcg_model = {
        "seed_register": f"0x{GLOBAL_STREAM_SEED:x}",
        "multiplier": "0xbb38435",
        "increment": "0x3619636b",
        "state_mask": "0xffffffff",
        "float_bits_formula": "0x3f800000 | (state & 0x7fffff), then truncf(v) and v - truncf(v) -> [0,1)",
        "first5_states_for_seed_0": [f"0x{x:08x}" for x in lcg_states],
        "note": "Pure-Python transcription of the recovered LCG arithmetic; not executed in the original binary.",
    }
    chk(
        "lcg_seed0_first5",
        lcg_states[0] == 0x3619636B and lcg_states[-1] == 0x44A0D40F,
        ",".join(f"0x{x:08x}" for x in lcg_states),
    )

    payload = {
        "schema": SCHEMA,
        "tool": TOOL,
        "exe": {
            "size": len(raw),
            "sha256": sha,
            "image_base": f"0x{base:x}",
        },
        "seed_init": {
            "root_entry": f"0x{SEED_INIT_START:x}",
            "end": f"0x{SEED_INIT_END:x}",
            "pdata_records": [
                {"start": f"0x{a:x}", "end": f"0x{b:x}"} for a, b in SEED_INIT_PDATA
            ],
            "direct_e8_callers_in_text": [f"0x{x:x}" for x in callers],
            "instructions_decoded": len(seed_insns),
            "option_strings": string_facts,
            "key_instructions": anchor_facts,
            "r15d_zero_proof": r15_proof,
            "default_branch": {
                "flag_store_zero": {"va": "0x14446884b", "target": f"0x{GLOBAL_FIXED_FLAG:x}", "text": "mov byte ptr [rip+0x43ab867], al"},
                "qpc_calls": ["0x144468851", "0x14446885e"],
                "qpc_seed_regs": {"ebx": "low32 QPC1 at [rbp-0x78]", "edi": "low32 QPC2 at [rbp-0x78]"},
            },
            "fixed_branch": {
                "flag_store_one": {"va": "0x144468869", "target": f"0x{GLOBAL_FIXED_FLAG:x}", "text": "mov byte ptr [rip+0x43ab848], 1"},
                "seed_moves": ["0x144468870 mov ebx, r15d", "0x144468873 mov edi, r15d"],
                "r15d_is_zero": True,
            },
            "common_tail": {
                "srand_call": {"va": "0x144468878", "iat": f"0x{IAT_SRAND:x}", "arg_ecx": "ebx"},
                "stream_seed_call": {"va": "0x144468880", "callee": "0x1411a40c0", "arg_ecx": "edi"},
            },
            "switch_semantics": {
                "deterministic_sets_fixed_seed": True,
                "fixedseed_sets_fixed_seed": True,
                "use_fixed_time_step_alone_sets_fixed_seed": False,
                "use_fixed_time_step_effect": "bl = Deterministic || UseFixedTimeStep is stored to [rbp+0x1a0] at 0x144468816 (config copy), not tested by seed branch",
                "b9_condition": {
                    "store_zero_at": "0x14446874a",
                    "test_at": "0x144468826",
                    "test_text": "cmp byte ptr [rip+0x43ab88c], dil (dil = Deterministic, 0 on this path)",
                    "always_false_reason": "b9 is set to 0 at 0x14446874a immediately before the test and no other RIP byte store to b9 exists in .text",
                    "effective": "condition never triggers fixed branch",
                },
                "truth_table": switch_table,
            },
            "byte_store_scan": {
                "scope": "RIP-relative byte store forms in .text: C6 05 imm8 and [REX] 88 /r mod=00 rm=101",
                "global_b8": {"va": f"0x{GLOBAL_FIXED_FLAG:x}", "stores": [{"va": f"0x{v:x}", "bytes": h} for v, h in stores_b8]},
                "global_b9": {"va": f"0x{GLOBAL_B9:x}", "stores": [{"va": f"0x{v:x}", "bytes": h} for v, h in stores_b9]},
            },
        },
        "imports": import_facts,
        "iat_refs": {
            "srand_ff15_sites": [f"0x{x:x}" for x in srand_refs],
            "rand_ff15_ref_count": len(rand_refs),
            "rand_first_ff15_site": f"0x{rand_refs[0]:x}" if rand_refs else None,
            "rand_sites_in_build_search_range": [f"0x{x:x}" for x in rand_in_build],
            "build_search_range": [f"0x{BUILD_SEARCH_RANGE[0]:x}", f"0x{BUILD_SEARCH_RANGE[1]:x}"],
        },
        "guarded_run": {
            "entry": f"0x{GUARDED_RUN_ENTRY:x}",
            "end": f"0x{GUARDED_RUN_END:x}",
            "flag_read_at": "0x14132d516 cmp byte ptr [rip+0x74e6b9b], 0 -> 0x1488140b8",
            "jne_skip_at": "0x14132d51d jne 0x14132d534",
            "qpc_call_at": "0x14132d524",
            "srand_call_at": "0x14132d52e",
            "conclusion": "When 0x1488140b8 == 1 (fixed branch), GuardedRun skips its QPC -> srand reseed and leaves the seed-init srand(0) in effect.",
        },
        "build_search_assignments": {
            "root_start": f"0x{BUILD_SEARCH_START:x}",
            "continuation_start": "0x144e2a3fa",
            "end": f"0x{BUILD_SEARCH_END:x}",
            "pdata_records": [{"start": f"0x{a:x}", "end": f"0x{b:x}"} for a, b in BUILD_SEARCH_PDATA],
            "rand_call": {"va": f"0x{RAND_CALL:x}", "bytes": "ff150a8aac01", "iat": f"0x{IAT_RAND:x}"},
            "single_rand_ref_in_range": rand_in_build == [RAND_CALL],
            "note": "The rand() call is at 0x144e2a418, inside the continuation .pdata record 0x144e2a3fa..0x144e2a5a3; its eax result is stored twice at [rsp+0x90]/[rsp+0x94] for the assignment builder.",
        },
        "lcg_stream": lcg_model,
        "crt_srand_rand_vectors": {
            "library": "ucrtbase.dll (Windows UCRT via ctypes)",
            "method": "srand(seed); rand() x5",
            "vectors": crt,
        },
        "shipped_config": cfg,
        "checks": checks,
    }
    payload["summary"] = {
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "checks_total": len(checks),
        "anchors_total": len(ANCHORS),
        "conclusion": (
            "Fixed seed is selected only by '-Deterministic' or '-FixedSeed' command-line switches "
            "(not '-UseFixedTimeStep' alone); the fixed branch sets byte 0x1488140b8=1, calls "
            "srand(0), and sets the float-stream LCG state 0x14880857c=0 via 0x1411a40c0. "
            "Retail/absent-switch launches seed srand and the float stream from two QPC low dwords. "
            "BuildSearchAssignments calls rand() once at 0x144e2a418, so fixed mode makes that "
            "assignment draw deterministic for the Windows UCRT."
        ),
    }
    if errors:
        print("C09 static probe checks failed:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        raise SystemExit(1)
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify exe facts and print summary")
    ap.add_argument("--emit", action="store_true", help="emit deterministic JSON evidence")
    ap.add_argument(
        "--out",
        default=str(
            Path(__file__).resolve().parents[2] / "analysis" / "rev" / "p41_agent12_c09_fixedseed.json"
        ),
    )
    args = ap.parse_args(argv)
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
        print(f"checks: {s['checks_passed']}/{s['checks_total']} OK | anchors: {s['anchors_total']}")
        print(f"exe sha256: {payload['exe']['sha256']} size={payload['exe']['size']}")
        print(f"r15 must-zero at 0x144468869: {payload['seed_init']['r15d_zero_proof']['must_zero_at_0x144468869']}")
        print(
            "switch semantics: fixed iff Deterministic or FixedSeed; "
            "UseFixedTimeStep alone does not set fixed seed"
        )
        print("CRT srand(0) rand5: " + str(payload["crt_srand_rand_vectors"]["vectors"][0]["first5"]))
        print("Config files: %d, terms found: %s" % (
            payload["shipped_config"]["file_count"], payload["shipped_config"]["terms_found"]
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
