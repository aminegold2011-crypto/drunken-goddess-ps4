#!/usr/bin/env python3
"""Disassemble the original UE5 shipping build's localized boot logo selector
(BCS_BootNoticeWidget::GetLocalizedLogoMovie, 0x144e488c0) and the helper
routines it uses, for fix09 / P01-E parity evidence.

Inputs are read from the original game cache only (never committed):
  C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe

Requires capstone (pip install capstone) for the disassembly; the rest is
stdlib. Output is a text file under reports/evidence/fix09/agent41/.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

import capstone

EXE_REL = "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
FUNC_VA = 0x144E488C0
HELPERS = [
    ("prefix_compare_dispatch", 0x14117B870, 0x80),
    ("wcsnicmp_ci_ascii", 0x1411A9210, 0x90),
    ("wcsicmp_ci_ascii", 0x1411A8EB0, 0x70),
]
LITERAL_VAS = {
    "ja": 0x14719CFD4,
    "zh-Hans": 0x14793AAC0,
    "zh-CN": 0x14793DB88,
    "zh-SG": 0x14793DB98,
    "empty_fstring": 0x146922A20,
}


def parse_pe(data: bytes):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    base = struct.unpack_from("<Q", data, opt + 24)[0]
    so = opt + optsz
    secs = []
    for i in range(nsec):
        off = so + i * 40
        name = data[off:off + 8].rstrip(b"\x00").decode("latin1")
        vsz, va, rsz, ra = struct.unpack_from("<IIII", data, off + 8)
        secs.append((name, va, vsz, ra, rsz))
    return base, secs


def va_to_off(base, secs, va):
    rva = va - base
    for _name, sva, vsz, ra, rsz in secs:
        if sva <= rva < sva + max(vsz, rsz):
            return ra + (rva - sva)
    return None


def wstr(data, base, secs, va, n=64):
    off = va_to_off(base, secs, va)
    if off is None:
        return ""
    return data[off:off + n * 2].decode("utf-16le", "replace").split("\x00")[0]


def disasm(data, base, secs, va, max_bytes, stop_at_ret=False):
    off = va_to_off(base, secs, va)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    out = []
    for i, ins in enumerate(md.disasm(data[off:off + max_bytes], va)):
        line = f"{ins.address:016x}: {ins.mnemonic:8s} {ins.op_str}"
        ann = []
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                target = ins.address + ins.size + op.mem.disp
                try:
                    s = wstr(data, base, secs, target, 40)
                except Exception:
                    s = ""
                if s:
                    ann.append(f"-> {target:#x} {s!r}")
                else:
                    ann.append(f"-> {target:#x}")
        if ann:
            line += "    ; " + " ".join(ann)
        out.append(line)
        if stop_at_ret and ins.mnemonic.startswith("ret") and i > 2:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", type=Path, default=Path(r"C:/dgps4-cache/original"))
    ap.add_argument("--out", type=Path,
                    default=Path(__file__).resolve().parents[4] / "reports/evidence/fix09/agent41/original_logo_selector_0x144e488c0_disasm_agent41.txt")
    args = ap.parse_args()
    exe = args.original / EXE_REL
    data = exe.read_bytes()
    base, secs = parse_pe(data)
    fo = va_to_off(base, secs, FUNC_VA)
    fn_len = 0x15B
    fn_sha = hashlib.sha256(data[fo:fo + fn_len]).hexdigest()
    lines = []
    lines.append("Original exe: " + str(exe))
    lines.append(f"exe bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
    lines.append(f"image_base={base:#x}")
    lines.append("")
    lines.append("Function: BCS_BootNoticeWidget::GetLocalizedLogoMovie")
    lines.append(f"VA={FUNC_VA:#x} RVA={FUNC_VA - base:#x} file_off={fo:#x} len={fn_len:#x}")
    lines.append(f"function bytes sha256={fn_sha}")
    lines.append("")
    lines.append("UTF-16 literals referenced:")
    for name, va in LITERAL_VAS.items():
        lines.append(f"  {name:14s} {va:#x} -> {wstr(data, base, secs, va)!r}")
    lines.append("")
    lines.append("Decoded rule (this disassembly):")
    lines.append("  1. prefix ci 'ja' (len 2, 0x14117b870 -> 0x1411a9210 ASCII-ci n-compare) -> [this+0x348] JP")
    lines.append("  2. else prefix ci 'zh-Hans' (len 7) -> [this+0x358] SC")
    lines.append("  3. else full ci equality 'zh-CN' or 'zh-SG' (0x1411a8eb0, ASCII-ci via lowercase table) -> [this+0x358] SC")
    lines.append("  4. else -> [this+0x350] EN; if selected JP/SC pointer is null -> [this+0x350] EN")
    lines.append("")
    lines.append("=== GetLocalizedLogoMovie 0x144e488c0 ===")
    lines.extend(disasm(data, base, secs, FUNC_VA, 0x200, stop_at_ret=True))
    lines.append("")
    for label, va, size in HELPERS:
        lines.append(f"=== helper {label} {va:#x} ===")
        lines.extend(disasm(data, base, secs, va, size, stop_at_ret=True))
        lines.append("")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size} B) function_sha256={fn_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
