#!/usr/bin/env python3
"""Generate disassembly excerpt evidence for agent-17 P02-C (original exe only)."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from exe_tools import PE, disasm  # noqa: E402
from emu_lib import FUNCS  # noqa: E402

OUT = Path(r"C:\dgps4-a17\repo\reports\evidence\par02\agent17\disasm_excerpts.txt")

ORDER = [
    ("GetEffectiveTotalXP_impl", "effective_total_xp_impl"),
    ("GetEffectiveTotalXP_thunk", "get_effective_total_xp_thunk"),
    ("GetCumulativeXPTable", "get_cumulative_xp_table"),
    ("CalcLevelForXP", "calc_level_for_xp"),
    ("GetMaxPlayerLevel", "get_max_player_level"),
    ("GetLevelRow", "get_level_row"),
    ("GetDifficulty", "get_difficulty"),
    ("GetDifficultyPreview", "get_difficulty_preview"),
    ("ApplyLevelRow", "apply_level_row"),
    ("CalcCachedAlcohol_0x144e07e80", "calc_cached_alcohol"),
    ("AddBattleXP", "add_battle_xp"),
]


def main():
    pe = PE()
    lines = []
    lines.append(f"exe_sha256={pe.sha256}")
    lines.append(f"exe_size={pe.size}")
    lines.append(f"image_base={pe.image_base:#x}")
    lines.append("")
    lines.append("=== helper 0x144480680 ShippingDemoFlag ===")
    for ins in disasm(pe, 0x144480680, 16, stop_at_cc=True):
        lines.append(f"{ins.address:x}: {ins.bytes.hex():20s} {ins.mnemonic} {ins.op_str}")
    lines.append("")
    lines.append("=== helper 0x144de61c0 GetDefaultDifficultyModifiers ===")
    for ins in disasm(pe, 0x144DE61C0, 0x40, stop_at_cc=True):
        lines.append(f"{ins.address:x}: {ins.bytes.hex():20s} {ins.mnemonic} {ins.op_str}")
    lines.append("")
    lines.append("=== rodata 0x14874f600 default modifiers CDO (first 0x4c bytes) ===")
    raw = pe.read(0x14874F600, 0x4C)
    for off in range(0, 0x4C, 4):
        w = struct.unpack_from("<I", raw, off)[0]
        f = struct.unpack_from("<f", raw, off)[0]
        lines.append(f"  +0x{off:02x}: 0x{w:08x} f32={f!r}")
    lines.append("")
    lines.append("=== constant loaded at 0x144e07f69 (1.0f) and 0x144e07f97 (double clamp) ===")
    c1 = struct.unpack("<f", pe.read(0x146926338, 4))[0]
    c2 = struct.unpack("<d", pe.read(0x14695A190, 8))[0]
    lines.append(f"  0x146926338 f32={c1!r} bits={pe.read(0x146926338,4).hex()}")
    lines.append(f"  0x14695a190 f64={c2!r} bits={pe.read(0x14695A190,8).hex()}")
    lines.append("")
    for name, key in ORDER:
        va, ln = FUNCS[key]
        lines.append(f"=== {name} {va:#x} (max {ln:#x} bytes, stops at int3) ===")
        for ins in disasm(pe, va, ln, stop_at_cc=True):
            if ins.mnemonic == "int3":
                break
            lines.append(f"{ins.address:x}: {ins.bytes.hex():20s} {ins.mnemonic} {ins.op_str}")
        lines.append("")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} bytes={OUT.stat().st_size} lines={len(lines)}")


if __name__ == "__main__":
    main()
