"""Agent-50 independent original-exe probe for fix12 W1/F8/overkill constants.

Reads the original Shipping exe from C:\\dgps4-cache\\original (never committed)
and disassembles the claimed functions with capstone. Writes a JSON summary
and disassembly text into reports/evidence/fix12/agent-50/.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import capstone
import pefile

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
OUT = Path(r"C:\dgps4-a50\repo\reports\evidence\fix12\agent-50")
OUT.mkdir(parents=True, exist_ok=True)

FUNCS = {
    "BCS_ChobiCondition_FamOverkill": 0x144D91550,
    "IsFamOverkill": 0x144DF26B0,
    "GetExcessAlcohol": 0x144DAA4D0,
    "ConditionCtor_RemainLife": 0x144D92740,
    "GetRetryOpenLevelOptions": 0x144E65A70,
    "ChallengeCheck": 0x144E0C370,
}
STRINGS = {
    "From=Continue?": 0x14793E968,
    "From=NewGame?": 0x14793E988,
}


def main():
    pe = pefile.PE(str(EXE), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    sections = [(s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData) for s in pe.sections]

    def va_to_off(va):
        rva = va - base
        for vrva, vsize, praw, rsize in sections:
            if vrva <= rva < vrva + max(vsize, rsize):
                off = praw + (rva - vrva)
                if off < len(data):
                    return off
        raise KeyError(hex(va))

    data = EXE.read_bytes()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    summary = {
        "exe": str(EXE),
        "exe_size": len(data),
        "exe_sha256": hashlib.sha256(data).hexdigest(),
        "image_base": hex(base),
        "functions": {},
        "strings": {},
        "checks": {},
    }

    all_lines = []
    for name, va in FUNCS.items():
        off = va_to_off(va)
        chunk = data[off:off + 900]
        lines = []
        insns = []
        for i, insn in enumerate(md.disasm(chunk, va)):
            if i > 180:
                break
            # Stop on int3 padding after at least a few instructions.
            if i > 3 and insn.mnemonic == "int3" and all(b == 0xCC for b in insn.bytes):
                break
            lines.append(f"0x{insn.address:x}: {insn.bytes.hex():<24} {insn.mnemonic} {insn.op_str}")
            insns.append(insn)
        text = "\n".join(lines)
        (OUT / f"disasm_{name}.txt").write_text(text + "\n", encoding="utf-8")
        all_lines.append(f"=== {name} @ 0x{va:x} ===\n{text}\n")
        opblob = "\n".join(f"{i.mnemonic} {i.op_str}" for i in insns)
        calls = []
        for i in insns:
            if i.mnemonic in ("call", "jmp") and i.op_str.startswith("0x"):
                try:
                    calls.append(hex(int(i.op_str, 16)))
                except ValueError:
                    pass
        summary["functions"][name] = {
            "va": hex(va),
            "instructions": len(insns),
            "first_bytes": chunk[:32].hex(),
            "calls": sorted(set(calls)),
            "mentions_124": "+ 0x124" in opblob or "0x124" in opblob,
            "mentions_12c": "+ 0x12c" in opblob or "0x12c" in opblob,
            "mentions_120": "+ 0x120" in opblob or "0x120" in opblob,
            "mentions_ec": "0xec" in opblob,
            "mentions_2d0": "0x2d0" in opblob,
            "mentions_3f0": "0x3f0" in opblob,
            "mentions_1b7": "0x1b7" in opblob,
            "mentions_1d4": "0x1d4" in opblob,
            "mentions_1b5": "0x1b5" in opblob,
            "has_immediate_10": bool(re.search(r", 0xa\b|, 0x10\b", opblob)),
            "optext_has_mov_0x38": "mov byte ptr [rbx + 0x38], 0" in opblob,
            "optext_has_mov_0x3c_1": "mov dword ptr [rbx + 0x3c], 1" in opblob,
        }

    for label, va in STRINGS.items():
        off = va_to_off(va)
        raw = data[off:off + 64]
        text = raw[:len(label) * 2].decode("utf-16le", "replace")
        summary["strings"][label] = {"va": hex(va), "encoding": "utf-16le",
                                     "bytes": raw[:len(label) * 2].hex(), "decoded": text}
        summary["checks"][f"string_{label}"] = (text == label)

    f = summary["functions"]
    c = summary["checks"]
    c["famoverkill_condition_calls_isfamoverkill_or_reads"] = (
        f["BCS_ChobiCondition_FamOverkill"]["instructions"] > 10)
    c["getexcess_reads_124_and_12c"] = (
        f["GetExcessAlcohol"]["mentions_124"] and f["GetExcessAlcohol"]["mentions_12c"])
    c["isfamoverkill_reads_120_ec_2d0"] = (
        f["IsFamOverkill"]["mentions_120"] and f["IsFamOverkill"]["mentions_ec"] and f["IsFamOverkill"]["mentions_2d0"])
    c["remainlife_ctor_default_value1"] = (
        f["ConditionCtor_RemainLife"]["optext_has_mov_0x38"] and f["ConditionCtor_RemainLife"]["optext_has_mov_0x3c_1"])
    c["retry_options_calls_challengecheck_0x144e0c370"] = (
        "0x144e0c370" in f["GetRetryOpenLevelOptions"]["calls"])
    c["retry_options_mentions_1b7_1d4_1b5"] = all(
        f["GetRetryOpenLevelOptions"][k] for k in ("mentions_1b7", "mentions_1d4", "mentions_1b5"))
    c["challengecheck_reads_3f0"] = f["ChallengeCheck"]["mentions_3f0"]

    (OUT / "original_exe_probe_agent50.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (OUT / "original_exe_probe_agent50_disasm.txt").write_text("\n".join(all_lines), encoding="utf-8")
    print(json.dumps({"sha256": summary["exe_sha256"], "checks": c,
                      "functions": {k: {kk: vv for kk, vv in v.items() if kk not in ("calls",)}
                                    for k, v in f.items()}}, indent=2))


if __name__ == "__main__":
    sys.exit(main())
