#!/usr/bin/env python3
"""fix10 helper (agent-59) deterministic verification.

1. Checks the fresh GameUserSettings.ini template embedded in
   src/save/src/bcs_settings_ini.cpp against the live original capture bytes
   (2232 B, sha256 270902abe...).
2. If the original shipping executable is present, verifies its sha256 and
   disassembles the key GVAS-loader / SaveDataVersion-writer sites.
Exits 0 when all checks pass (exe checks are skipped when the file is absent).
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INI_CPP = REPO / "src/save/src/bcs_settings_ini.cpp"
EXPECTED_INI_SHA = "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"
EXPECTED_INI_BYTES = 2232
ORIGINAL_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def check_ini_template() -> bool:
    src = INI_CPP.read_text(encoding="utf-8")
    m = re.search(r"kFreshBcsGameUserSettingsIniLines\[\]\s*=\s*\{(.*?)\};", src, re.S)
    if not m:
        print("FAIL: kFreshBcsGameUserSettingsIniLines not found")
        return False
    lines = re.findall(r'"((?:[^"\\]|\\.)*)",', m.group(1))
    out = "".join(l + "\r\n" for l in lines).encode("utf-8")
    sha = hashlib.sha256(out).hexdigest()
    sections = sum(1 for l in lines if l.startswith("["))
    kv = sum(1 for l in lines if "=" in l and not l.startswith(";"))
    ok = sha == EXPECTED_INI_SHA and len(out) == EXPECTED_INI_BYTES
    print(
        f"{'PASS' if ok else 'FAIL'}: fresh INI template lines={len(lines)} "
        f"bytes={len(out)} sha256={sha} sections={sections} kv={kv}"
    )
    if lines:
        print(f"      first line={lines[0]!r} last line={lines[-1]!r}")
    return ok


def check_original_exe() -> bool:
    if not ORIGINAL_EXE.is_file():
        print(f"SKIP: original exe not found at {ORIGINAL_EXE}")
        return True
    data = ORIGINAL_EXE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    ok = sha == EXPECTED_EXE_SHA
    print(f"{'PASS' if ok else 'FAIL'}: original exe bytes={len(data)} sha256={sha}")
    if not ok:
        return False
    try:
        import capstone  # type: ignore
        import pefile  # type: ignore
    except Exception as exc:  # pragma: no cover
        print(f"SKIP: capstone/pefile unavailable ({exc})")
        return True

    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def off(va: int) -> int:
        return pe.get_offset_from_rva(va - base)

    checks = [
        ("GVAS loader lower-bound FileVersion<3", 0x1428902F1, "cmp", "dword ptr [rsp + 0x54], 3"),
        ("GVAS loader jl", 0x1428902F6, "jl", "0x142890308"),
        ("GVAS loader second lower-bound <2", 0x1428903AD, "cmp", "dword ptr [rsp + 0x54], 2"),
        ("SystemData fresh SaveDataVersion=1", 0x144DBF86A, "mov", "dword ptr [rax + 0x28], 1"),
        ("GameData fresh SaveDataVersion=19", 0x144E06242, "mov", "dword ptr [rax + 0x28], 0x13"),
    ]
    all_ok = True
    for label, va, mnem, ops in checks:
        ins = next(md.disasm(data[off(va):off(va) + 16], va))
        got_ops = ins.op_str
        match = ins.mnemonic == mnem and got_ops == ops
        # capstone may render 0x13 as 0x13; accept "0x13" exactly
        if mnem == "mov" and va == 0x144E06242 and ins.mnemonic == "mov":
            match = got_ops in ("dword ptr [rax + 0x28], 0x13", "dword ptr [rax + 0x28], 19")
        print(
            f"{'PASS' if match else 'FAIL'}: {label} @ {hex(va)} -> "
            f"{ins.mnemonic} {got_ops}"
        )
        all_ok = all_ok and match

    # Count cmp/jl branches touching the FileVersion stack slot in the loader
    # window 0x142890130..+0x420: only two lower-bound compares, no upper bound.
    code = data[off(0x142890130):off(0x142890130) + 0x420]
    slot_refs = []
    for ins in md.disasm(code, 0x142890130):
        if "rsp + 0x54" in ins.op_str:
            slot_refs.append((hex(ins.address), ins.mnemonic, ins.op_str))
    print(f"INFO: loader [rsp+0x54] refs in 0x420 window: {slot_refs}")
    upper = [r for r in slot_refs if r[1] in ("cmp", "jg", "jge", "ja", "jae")]
    if len([r for r in slot_refs if r[1] == "cmp"]) != 2:
        print("FAIL: expected exactly two (lower-bound) FileVersion compares")
        all_ok = False
    return all_ok


def main() -> int:
    ok_ini = check_ini_template()
    ok_exe = check_original_exe()
    print(f"fix10 agent-59 verify: {'PASS' if ok_ini and ok_exe else 'FAIL'}")
    return 0 if (ok_ini and ok_exe) else 1


if __name__ == "__main__":
    sys.exit(main())
