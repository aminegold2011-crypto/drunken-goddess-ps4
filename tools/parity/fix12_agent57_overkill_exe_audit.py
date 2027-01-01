#!/usr/bin/env python3
"""fix12 helper (agent-57): original-exe evidence for W1 FamOverkill predicate.

Independently disassembles the original shipping binary
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256 9c657b78...aa082) around
the three errors whose addresses were reported by prior fix12 work (a25/a51):
  * BCS_ChobiCondition_FamOverkill 0x144d91550
  * IsFamOverkill                 0x144df26b0
  * GetExcessAlcohol              0x144daa4d0

Checks the recovered semantics directly from instruction bytes:
  * GetExcessAlcohol = max(0, [rcx+0x124] - [rcx+0x12c])
  * IsFamOverkill reads fam ([rcx+0xb8]->[+0x340]) and player
    ([rcx+0xb0]->[+0x340]) byte [+0x120]; player byte must be 0.
  * Margin comes from rule [rcx+0x2d0]->[+0xec], clamped to minimum 1, with
    default 10 when the rule is null; condition is excess >= margin.
  * BCS_ChobiCondition_FamOverkill returns true only when the subsystem lookups
    succeed and IsFamOverkill returns non-zero.

This proves the *predicate*; it does not prove runtime wiring, which is covered
by the C++ bridge tests.  Requires `pefile` and `capstone`.

Usage:
  python tools/parity/fix12_agent57_overkill_exe_audit.py \
      --exe C:/dgps4-cache/original/.../PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --json-out reports/evidence/fix12/agent-57/original_exe_overkill_audit_a57.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

EXPECTED_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_BYTES = 151393064
IMAGE_BASE = 0x140000000

FUNCS = {
    "BCS_ChobiCondition_FamOverkill": 0x144D91550,
    "IsFamOverkill": 0x144DF26B0,
    "GetExcessAlcohol": 0x144DAA4D0,
}


def main(argv: list[str] | None = None) -> int:
    import capstone
    import pefile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exe",
        default=os.path.join(
            "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
            "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        ),
    )
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    raw = open(args.exe, "rb").read()
    sha256 = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False

    # Decode each function until its first ret (BCS_ChobiCondition_FamOverkill
    # has a false-return block at 0x144d9157e after the true-return ret; decode
    # a fixed window past the first ret for that function instead).
    windows = {
        "BCS_ChobiCondition_FamOverkill": 0x30,
        "IsFamOverkill": 0x110,
        "GetExcessAlcohol": 0x20,
    }
    disasm: dict[str, list[dict[str, object]]] = {}
    for name, va in FUNCS.items():
        off = pe.get_offset_from_rva(va - base)
        insns = []
        for insn in md.disasm(raw[off : off + windows[name]], va):
            insns.append(
                {
                    "address": "0x%x" % insn.address,
                    "mnemonic": insn.mnemonic,
                    "op_str": insn.op_str,
                }
            )
        disasm[name] = insns

    def find(name: str, address: int, mnemonic: str | None = None, op_str: str | None = None) -> bool:
        for insn in disasm[name]:
            if int(insn["address"], 16) != address:
                continue
            if mnemonic is not None and insn["mnemonic"] != mnemonic:
                return False
            if op_str is not None and insn["op_str"] != op_str:
                return False
            return True
        return False

    checks: list[dict[str, object]] = []

    def check(check_name: str, ok: bool, detail: object) -> None:
        checks.append({"name": check_name, "ok": bool(ok), "detail": detail})

    check(
        "exe_identity",
        sha256 == EXPECTED_SHA256 and len(raw) == EXPECTED_BYTES and base == IMAGE_BASE,
        {"sha256": sha256, "bytes": len(raw), "image_base": "0x%x" % base},
    )
    check(
        "condition_entry_prologue",
        find("BCS_ChobiCondition_FamOverkill", 0x144D91550, "sub", "rsp, 0x28"),
        disasm["BCS_ChobiCondition_FamOverkill"][:2],
    )
    check(
        "condition_calls_is_fam_overkill",
        find("BCS_ChobiCondition_FamOverkill", 0x144D9156B, "mov", "rcx, rax")
        and any(
            insn["address"] == "0x144d9156e"
            and insn["mnemonic"] == "call"
            and insn["op_str"] == "0x144df26b0"
            for insn in disasm["BCS_ChobiCondition_FamOverkill"]
        )
        and any(
            insn["mnemonic"] == "mov" and insn["op_str"] == "al, 1"
            for insn in disasm["BCS_ChobiCondition_FamOverkill"]
        )
        and any(
            insn["mnemonic"] == "test" and insn["op_str"] == "al, al"
            for insn in disasm["BCS_ChobiCondition_FamOverkill"]
        ),
        disasm["BCS_ChobiCondition_FamOverkill"],
    )
    check(
        "get_excess_alcohol_max0_intox_minus_max",
        find("GetExcessAlcohol", 0x144DAA4D0, "mov", "edx, dword ptr [rcx + 0x124]")
        and find("GetExcessAlcohol", 0x144DAA4D8, "sub", "edx, dword ptr [rcx + 0x12c]")
        and find("GetExcessAlcohol", 0x144DAA4DE, "test", "edx, edx")
        and find("GetExcessAlcohol", 0x144DAA4E0, "cmovg", "eax, edx")
        and find("GetExcessAlcohol", 0x144DAA4E3, "ret", ""),
        disasm["GetExcessAlcohol"],
    )
    check(
        "is_fam_overkill_reads_fam_pointer_and_excess",
        any(
            i["mnemonic"] == "mov"
            and i["op_str"] == "rbx, qword ptr [rcx + 0xb8]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["mnemonic"] == "mov"
            and i["op_str"] == "rbx, qword ptr [rbx + 0x340]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["mnemonic"] == "call" and i["op_str"] == "0x144daa4d0"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["mnemonic"] == "mov" and i["op_str"] == "esi, eax"
            for i in disasm["IsFamOverkill"]
        ),
        None,
    )
    check(
        "is_fam_overkill_margin_rule_default10_min1",
        any(
            i["address"] == "0x144df2701"
            and i["mnemonic"] == "mov"
            and i["op_str"] == "rax, qword ptr [rdi + 0x2d0]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df270d"
            and i["mnemonic"] == "mov"
            and i["op_str"] == "eax, dword ptr [rax + 0xec]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2713"
            and i["mnemonic"] == "mov"
            and i["op_str"] == "ecx, 1"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2718"
            and i["mnemonic"] == "cmp"
            and i["op_str"] == "eax, ecx"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df271a"
            and i["mnemonic"] == "cmovl"
            and i["op_str"] == "eax, ecx"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df271f"
            and i["mnemonic"] == "mov"
            and i["op_str"] == "eax, 0xa"
            for i in disasm["IsFamOverkill"]
        ),
        None,
    )
    check(
        "is_fam_overkill_player_status_byte_0x120_must_be_zero",
        any(
            i["mnemonic"] == "mov"
            and i["op_str"] == "rcx, qword ptr [rdi + 0xb0]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["mnemonic"] == "mov"
            and i["op_str"] == "rdx, qword ptr [rcx + 0x340]"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df273c"
            and i["mnemonic"] == "cmp"
            and i["op_str"] == "byte ptr [rdx + 0x120], 0"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2763"
            and i["mnemonic"] == "test"
            and i["op_str"] == "dl, dl"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2765"
            and i["mnemonic"] == "jne"
            and i["op_str"] == "0x144df2779"
            for i in disasm["IsFamOverkill"]
        ),
        None,
    )
    check(
        "is_fam_overkill_excess_ge_margin",
        any(
            i["address"] == "0x144df275f"
            and i["mnemonic"] == "cmp"
            and i["op_str"] == "esi, eax"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2761"
            and i["mnemonic"] == "jl"
            and i["op_str"] == "0x144df2779"
            for i in disasm["IsFamOverkill"]
        )
        and any(
            i["address"] == "0x144df2767"
            and i["mnemonic"] == "mov"
            and i["op_str"] == "al, 1"
            for i in disasm["IsFamOverkill"]
        ),
        None,
    )

    failed = [c["name"] for c in checks if not c["ok"]]
    payload = {
        "tool": "tools/parity/fix12_agent57_overkill_exe_audit.py",
        "helper": "agent-57",
        "task": "fix12",
        "exe": args.exe.replace("\\", "/"),
        "exe_sha256": sha256,
        "exe_bytes": len(raw),
        "image_base": "0x%x" % base,
        "pefile_version": getattr(pefile, "__version__", "unknown"),
        "capstone_version": capstone.__version__,
        "functions": {k: "0x%x" % v for k, v in FUNCS.items()},
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": failed,
        "verdict": "PASS" if not failed else "FAIL",
        "checks": checks,
        "disassembly": disasm,
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print(
            "wrote %s bytes=%d sha256=%s"
            % (
                args.json_out,
                len(text.encode("utf-8")),
                hashlib.sha256(text.encode("utf-8")).hexdigest(),
            )
        )
    print(
        "checks=%d passed=%d failed=%d verdict=%s"
        % (len(checks), len(checks) - len(failed), len(failed), payload["verdict"])
    )
    for item in checks:
        print("  [%s] %s" % ("PASS" if item["ok"] else "FAIL", item["name"]))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
