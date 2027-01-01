#!/usr/bin/env python3
"""Agent-23 round-6 independent original-exe check for the IsFamOverkill / victory-coin
player-busted gate and reset-progress branch evidence.

Pure stdlib PE parser + capstone disassembly; no repo code imported.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECT_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECT_SIZE = 151393064


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_pe(data):
    assert data[:2] == b"MZ"
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe_off:pe_off + 4] == b"PE\0\0"
    coff = pe_off + 4
    machine, nsec, ts, _, _, opt_size, chars = struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, hex(magic)
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sec_off = opt + opt_size
    secs = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vsize, vaddr, rsize, roff))
    return image_base, secs


def va_to_off(secs, image_base, va):
    rva = va - image_base
    for name, vsize, vaddr, rsize, roff in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return roff + (rva - vaddr)
    raise KeyError(hex(va))


def disasm(data, off, size, base):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    out = []
    for ins in md.disasm(data[off:off + size], base):
        out.append({
            "va": hex(ins.address),
            "bytes": ins.bytes.hex(),
            "mnemonic": ins.mnemonic,
            "op_str": ins.op_str,
        })
    return out


def main():
    data = EXE.read_bytes()
    actual_sha = hashlib.sha256(data).hexdigest()
    assert actual_sha == EXPECT_SHA, actual_sha
    assert len(data) == EXPECT_SIZE, len(data)
    image_base, secs = parse_pe(data)
    assert image_base == 0x140000000, hex(image_base)

    targets = {
        "IsFamOverkill_0x144df26b0": (0x144df26b0, 0x100),
        "CalcVictoryCoinReward_0x144ded2b0": (0x144ded2b0, 0x150),
        "BustStore_0x144daa380": (0x144daa380, 0x40),
        "RestartMainGame_0x144df5f00": (0x144df5f00, 0x80),
        "ResetProgressForNewGame_0x144e106f0": (0x144e106f0, 0x180),
    }
    funcs = {}
    for name, (va, size) in targets.items():
        off = va_to_off(secs, image_base, va)
        funcs[name] = {"va": hex(va), "file_off": hex(off), "insns": disasm(data, off, size, va)}

    checks = []

    def find(insns, mnemonic, op_substr, va=None):
        for ins in insns:
            if ins["mnemonic"] == mnemonic and (op_substr in ins["op_str"]) and (va is None or ins["va"] == hex(va)):
                return ins
        return None

    isf = funcs["IsFamOverkill_0x144df26b0"]["insns"]
    c = find(isf, "cmp", "[rdx + 0x120], 0", 0x144df273c)
    checks.append({"check": "IsFamOverkill_cmp_player_status_0x120_zero_at_0x144df273c",
                   "pass": bool(c and c["bytes"] == "807a2000" or (c and "byte ptr [rdx + 0x120], 0" in c["op_str"])),
                   "insn": c})
    checks.append({"check": "IsFamOverkill_no_overkill_when_byte_0x120_nonzero",
                   "pass": bool(find(isf, "je", "0x144df2749", 0x144df2743) and find(isf, "mov", "dl, 1", 0x144df2745)
                                and find(isf, "xor", "dl, dl", 0x144df2749)
                                and find(isf, "test", "dl, dl", 0x144df2763)
                                and find(isf, "jne", "0x144df2779", 0x144df2765)),
                   "evidence": "cmp byte[rdx+0x120],0 -> je returns dl=0 -> at 0x144df2763 test dl,dl -> jne 0x144df2779 (false)"})
    checks.append({"check": "IsFamOverkill_excess_vs_margin_gate_esi_ge_eax_at_0x144df275f",
                   "pass": bool(find(isf, "cmp", "esi, eax", 0x144df275f) and find(isf, "jl", "0x144df2779", 0x144df2761)),
                   "evidence": "GetExcessAlcohol call 0x144daa4d0 -> esi; margin in eax from rule+0xec (default 0xa)"})

    cvr = funcs["CalcVictoryCoinReward_0x144ded2b0"]["insns"]
    call = None
    for ins in cvr:
        if ins["mnemonic"] == "call" and "0x144df26b0" in ins["op_str"]:
            call = ins
            break
    checks.append({"check": "CalcVictoryCoinReward_calls_IsFamOverkill_0x144df26b0",
                   "pass": call is not None, "insn": call})
    # find imul/add overkill term after the call (rule+0xf0 * excess)
    after = [i for i in cvr if call and int(i["va"], 16) > int(call["va"], 16)][:30]
    has_5x = (any(i["va"] == "0x144ded393" and i["mnemonic"] == "imul" and i["op_str"] == "rcx, rax" for i in after)
              and any(i["va"] == "0x144ded397" and i["mnemonic"] == "add" and i["op_str"] == "rcx, rbp" for i in after)
              and any(i["va"] == "0x144ded357" and i["mnemonic"] == "je" and i["op_str"] == "0x144ded3a1" for i in after))
    checks.append({"check": "CalcVictoryCoinReward_overkill_term_5xexcess_added_only_when_IsFamOverkill_true",
                   "pass": bool(has_5x),
                   "next_insns": [i["mnemonic"] + " " + i["op_str"] for i in after[:14]]})

    bust = funcs["BustStore_0x144daa380"]["insns"]
    store = find(bust, "mov", "byte ptr [rsi + 0x120], 1", 0x144daa3a2)
    checks.append({"check": "bust_path_sets_player_status_byte_0x120_1_at_0x144daa3a2",
                   "pass": store is not None, "insn": store})

    rst = funcs["RestartMainGame_0x144df5f00"]["insns"]
    clr = find(rst, "mov", "byte ptr [rax + 0x120], 0", 0x144df5f36)
    checks.append({"check": "RestartMainGame_clears_player_status_byte_0x120_at_0x144df5f36",
                   "pass": clr is not None, "insn": clr})

    rp = funcs["ResetProgressForNewGame_0x144e106f0"]["insns"]
    # print branch structure around entry for report (compare/je/ja dispatch)
    rp_head = [i["va"] + ": " + i["mnemonic"] + " " + i["op_str"] for i in rp[:45]]

    result = {
        "exe": str(EXE),
        "sha256": actual_sha,
        "size": len(data),
        "image_base": hex(image_base),
        "checks": checks,
        "passed": sum(1 for x in checks if x["pass"]),
        "failed": sum(1 for x in checks if not x["pass"]),
        "funcs": {k: {"va": v["va"], "file_off": v["file_off"], "insn_count": len(v["insns"]),
                      "insns": [i["va"] + ": " + i["mnemonic"] + " " + i["op_str"] for i in v["insns"]]}
                  for k, v in funcs.items()},
        "ResetProgressForNewGame_head": rp_head,
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\dgps4-a23\work\r6_orig_exe_check.json")
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"checks: {result['passed']}/{len(checks)} passed, {result['failed']} failed")
    for chk in checks:
        print(("PASS " if chk["pass"] else "FAIL ") + chk["check"])
        if "insn" in chk and chk["insn"]:
            print("     " + chk["insn"]["va"] + ": " + chk["insn"]["mnemonic"] + " " + chk["insn"]["op_str"] + "  bytes=" + chk["insn"]["bytes"])
    print("out:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
