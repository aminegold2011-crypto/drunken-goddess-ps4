#!/usr/bin/env python3
"""fix12a helper agent-47: original-exe disasm for the player_busted gate.

Independently disassembles the original shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256 9c657b78...aa082) at:
  * IsFamOverkill         0x144df26b0
  * CalcVictoryCoinReward 0x144ded2b0

Confirms directly from instruction bytes that:
  * IsFamOverkill tests `cmp byte ptr [rdx + 0x120], 0` on the live player
    status object ([rcx+0xb0] -> [+0x340]) so overkill is false when the
    player busted (BustBoth/T27 both-bust Cheer).
  * CalcVictoryCoinReward calls IsFamOverkill (0x144df26b0) at 0x144ded350,
    then GetExcessAlcohol (0x144daa4d0) at 0x144ded367 and reads Rule+0xf0 at
    0x144ded378 for the +overkill coin bonus.

Usage:
  python tools/parity/fix12a_agent47_overkill_coin_exe_disasm.py \
      --exe <original exe> --out reports/evidence/fix12a/agent-47/r2/...
Requires `pefile` and `capstone`.
"""
import argparse
import hashlib
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    import capstone
    import pefile

    raw = open(args.exe, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    lines = []
    lines.append("exe: %s" % args.exe.replace("\\", "/"))
    lines.append("bytes: %d" % len(raw))
    lines.append("sha256: %s" % sha)

    def show(va, size, label):
        off = pe.get_offset_from_rva(va - base)
        lines.append("")
        lines.append("### %s @ 0x%x" % (label, va))
        for insn in md.disasm(raw[off:off + size], va):
            text = "0x%x: %-8s %s" % (insn.address, insn.mnemonic, insn.op_str)
            if insn.mnemonic == "cmp" and "byte ptr [rdx + 0x120]" in insn.op_str:
                text += "   ; playerStatus.byte_0x120 == 0 required (not busted)"
            elif insn.mnemonic == "call" and insn.op_str == "0x144daa4d0":
                text += "   ; GetExcessAlcohol"
            elif insn.mnemonic == "call" and insn.op_str == "0x144df26b0":
                text += "   ; IsFamOverkill"
            lines.append(text)
            if insn.mnemonic == "ret":
                break

    show(0x144DF26B0, 0x140, "IsFamOverkill (original exe)")
    show(0x144DED2B0, 0x180, "CalcVictoryCoinReward (original exe)")

    body = "\n".join(lines)
    checks = [
        ("sha256_expected",
         sha == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"),
        ("is_fam_overkill_reads_player_status_byte_0x120",
         "0x144df273c: cmp      byte ptr [rdx + 0x120], 0" in body),
        ("calc_victory_coin_calls_is_fam_overkill_at_0x144ded350",
         "0x144ded350: call     0x144df26b0" in body),
        ("calc_victory_coin_calls_get_excess_at_0x144ded367",
         "0x144ded367: call     0x144daa4d0" in body),
        ("calc_victory_coin_reads_rule_0xf0_at_0x144ded378",
         "0x144ded378: mov      ecx, dword ptr [rcx + 0xf0]" in body),
    ]
    passed = 0
    print(body)
    print("")
    for name, ok in checks:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
        passed += 1 if ok else 0
    print("checks=%d passed=%d failed=%d verdict=%s" %
          (len(checks), passed, len(checks) - passed,
           "PASS" if passed == len(checks) else "FAIL"))
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(body + "\n\n")
            for name, ok in checks:
                f.write("  [%s] %s\n" % ("PASS" if ok else "FAIL", name))
            f.write("checks=%d passed=%d failed=%d verdict=%s\n" %
                    (len(checks), passed, len(checks) - passed,
                     "PASS" if passed == len(checks) else "FAIL"))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
