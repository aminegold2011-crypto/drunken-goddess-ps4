#!/usr/bin/env python3
"""Deterministic PE32+ reader + capstone helpers for the p43 Fam runtime RE.

Resolves logical function extents from .pdata by merging chained unwind-info
fragments (UNW_FLAG_CHAININFO = 0x4) into their primary RUNTIME_FUNCTION.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
from bisect import bisect_right
from pathlib import Path

import capstone
import pefile
from capstone import x86

EXE_PATH = Path(
    os.environ.get(
        "DG_ORIGINAL_EXE",
        r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
        r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    )
)
IMAGE_BASE = 0x140000000


class Exe:
    def __init__(self, path: Path | str = EXE_PATH):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        assert self.base == IMAGE_BASE, hex(self.base)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append(
                {
                    "name": name,
                    "va": s.VirtualAddress,
                    "vsize": s.Misc_VirtualSize,
                    "raw": s.PointerToRawData,
                    "rsize": s.SizeOfRawData,
                }
            )
        self._parse_pdata()
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        # load IAT import names for winapi annotation
        try:
            self.pe.parse_data_directories(
                directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]]
            )
            self.imports = {}
            for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
                for imp in entry.imports:
                    if imp.address:
                        self.imports[imp.address] = (
                            imp.name.decode("ascii", "replace")
                            if imp.name
                            else f"ord_{imp.ordinal}"
                        )
        except Exception:
            self.imports = {}

    # ----- sections / raw memory -------------------------------------------
    def _parse_pdata(self):
        pdata = next(s for s in self.sections if s["name"] == ".pdata")
        entries = []
        n = pdata["rsize"] // 12
        for i in range(n):
            b, e, u = struct.unpack_from("<III", self.data, pdata["raw"] + i * 12)
            if not b or e <= b:
                continue
            # unwind header flags byte at unwind info RVA
            ub = self.read_va(self.base + u, 1)
            flags = (ub[0] >> 3) if ub else 4
            entries.append((self.base + b, self.base + e, flags, u))
        entries.sort()
        # primary entries are those without CHAININFO; chained fragments attach
        # to the most recent primary.
        primaries = []
        for b, e, flags, u in entries:
            if flags & 4 and primaries:
                pb, pe_, pu, pf = primaries[-1]
                primaries[-1] = (pb, max(pe_, e), pu, pf)
            else:
                primaries.append((b, e, u, flags))
        self.functions = []  # sorted (begin, end)
        self.func_by_begin = {}
        for b, e, u, flags in primaries:
            self.functions.append((b, e))
            self.func_by_begin[b] = e
        self.func_starts = [f[0] for f in self.functions]

    def section_for_va(self, va):
        rva = va - self.base
        for s in self.sections:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["rsize"]):
                return s
        return None

    def read_va(self, va, n):
        s = self.section_for_va(va)
        if s is None:
            return b""
        off = s["raw"] + (va - self.base - s["va"])
        if off < 0 or off >= len(self.data):
            return b""
        return self.data[off : off + n]

    def cstr(self, va, maxn=200):
        b = self.read_va(va, maxn)
        z = b.find(b"\0")
        if z >= 0:
            b = b[:z]
        try:
            return b.decode("utf-8")
        except Exception:
            return b.decode("latin1")

    def wstr(self, va, maxn=200):
        b = self.read_va(va, maxn * 2)
        out = []
        for i in range(0, len(b) - 1, 2):
            c = b[i] | (b[i + 1] << 8)
            if c == 0:
                break
            out.append(chr(c))
        return "".join(out)

    # ----- function boundaries --------------------------------------------
    def containing_function(self, va):
        i = bisect_right(self.func_starts, va) - 1
        if i < 0:
            return None
        b, e = self.functions[i]
        if b <= va < e:
            return b, e
        return None

    def function_end(self, va):
        hit = self.containing_function(va)
        if hit and hit[0] == va:
            return hit[1]
        if hit:
            return hit[1]
        # fall back: nearest next primary
        i = bisect_right(self.func_starts, va)
        if i < len(self.func_starts):
            return self.func_starts[i]
        return va + 0x1000

    # ----- disassembly -----------------------------------------------------
    def disasm(self, va, end=None, max_insns=20000):
        if end is None:
            end = self.function_end(va)
        code = self.read_va(va, end - va)
        out = []
        for ins in self.md.disasm(code, va):
            if ins.address >= end:
                break
            out.append(ins)
            if len(out) >= max_insns:
                break
        return out

    def rip_target(self, ins, op):
        return ins.address + ins.size + op.mem.disp

    def annotate(self, ins):
        """Return list of (kind, target, label) annotations for an instruction."""
        anns = []
        for op in ins.operands:
            if op.type == x86.X86_OP_MEM and op.mem.base == x86.X86_REG_RIP:
                t = ins.address + ins.size + op.mem.disp
                lab = ""
                s = self.section_for_va(t)
                if s and s["name"] in (".rdata", ".data"):
                    c = self.cstr(t, 80)
                    if len(c) >= 2 and all(32 <= ord(ch) < 127 for ch in c[: min(len(c), 8)]):
                        lab = repr(c[:80])
                    else:
                        w = self.wstr(t, 60)
                        if len(w) >= 4 and all(32 <= ord(ch) < 127 for ch in w[:4]):
                            lab = "L" + repr(w[:60])
                anns.append(("rip", t, lab))
            elif op.type == x86.X86_OP_IMM and ins.mnemonic in ("call", "jmp"):
                t = op.imm
                lab = ""
                if t in self.imports:
                    lab = "IAT:" + self.imports[t]
                anns.append(("call" if ins.mnemonic == "call" else "jmp", t, lab))
        return anns


def fmt_insn(exe, ins, annotate=True):
    text = f"{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}"
    if annotate:
        anns = exe.annotate(ins)
        if anns:
            parts = []
            for kind, t, lab in anns:
                parts.append(f"{kind}->{t:#x}" + (f" {lab}" if lab else ""))
            text += "   ; " + "; ".join(parts)
    return text


if __name__ == "__main__":
    import sys

    exe = Exe()
    if len(sys.argv) < 2:
        print(f"exe sha256={exe.sha256} functions={len(exe.functions)} imports={len(exe.imports)}")
        sys.exit(0)
    for a in sys.argv[1:]:
        va = int(a, 16)
        hit = exe.containing_function(va)
        print(f"# {va:#x} containing={hit} primary={hit and hit[0]==va}")
        insns = exe.disasm(va, hit[1] if hit else None)
        print(f"# insns={len(insns)} size={insns[-1].address + insns[-1].size - va if insns else 0}")
        for ins in insns:
            print(fmt_insn(exe, ins))
