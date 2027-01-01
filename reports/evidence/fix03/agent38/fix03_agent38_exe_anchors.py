#!/usr/bin/env python3
"""Agent-38 independent exe-anchor audit for reopened fix03 (par03 corrections).

Verifies, directly from the original shipping exe bytes (never committed), the
three par03 anchors:
  * P02-C/_finite: 0x144e07f57 call qword [rip+...] -> IAT 0x1468f2910 _finite,
    then test eax / je fallback movss 1.0f (0x146926338 = 00 00 80 3f) and
    comiss keep-if->=0 gate.
  * M5 COIN_ZERO: SetCoin wrapper 0x144e12810 sets r8b=1; AddCoinHelper writes
    r8d=1 at 0x144e128c6 before AddSaveStat(FName COIN_ZERO @0x14793cbd8).
  * M6 is_special low byte: CalcDrinkDeckBonus 0x144deceb6 cmp byte [rsi+0x48],0.

Also probes the real UCRT _finite export behaviour via ctypes (double arg).
Emits derived evidence JSON only (no exe bytes beyond short instruction words
already quoted in the binary's public disassembly).
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone
import pefile

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
IAT_FINITE = 0x1468F2910


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("fix03_agent38_exe_anchors.json")
    data = EXE.read_bytes()
    pe = pefile.PE(data=data, fast_load=False)
    img = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    checks = []

    def check(name, cond, detail):
        checks.append({"name": name, "pass": bool(cond), "detail": detail})
        return bool(cond)

    def dis(va, n):
        res = []
        for ins in md.disasm(pe.get_data(va - img, n), va):
            res.append({"va": ins.address, "bytes": ins.bytes.hex(),
                        "mnemonic": ins.mnemonic, "op_str": ins.op_str})
            if ins.mnemonic in ("ret", "int3"):
                break
        return res

    # ---- imports ----
    fin_imports = []
    for ent in pe.DIRECTORY_ENTRY_IMPORT:
        for imp in ent.imports:
            if imp.address == IAT_FINITE:
                fin_imports.append({
                    "dll": ent.dll.decode("ascii", "replace"),
                    "name": imp.name.decode("ascii", "replace") if imp.name else None,
                    "ordinal": imp.ordinal,
                })
    check("iat_0x1468f2910_is_crt_finite",
          len(fin_imports) == 1 and fin_imports[0]["name"] == "_finite",
          {"slot": hex(IAT_FINITE), "imports": fin_imports})

    # ---- P02-C _finite call site ----
    eff = dis(0x144E07F00, 0xB0)
    by_va = {ins["va"]: ins for ins in eff}
    call = by_va.get(0x144E07F57)
    call_target = None
    if call and call["mnemonic"] == "call":
        disp = struct.unpack("<i", bytes.fromhex(call["bytes"])[2:6])[0]
        call_target = 0x144E07F57 + 6 + disp
    check("eff_call_0x144e07f57_targets_finite_iat",
          call is not None and call["bytes"] == "ff15b3a9ae01" and call_target == IAT_FINITE,
          {"instruction": call, "computed_target": hex(call_target) if call_target else None})

    seq = [(hex(va), by_va[va]["mnemonic"], by_va[va]["op_str"]) for va in
           (0x144E07F5D, 0x144E07F5F, 0x144E07F61, 0x144E07F64, 0x144E07F67,
            0x144E07F69, 0x144E07F71) if va in by_va]
    check("eff_test_eax_je_fallback_then_comiss_keep_nonneg",
          any(a == "0x144e07f5d" and m == "test" and o == "eax, eax" for a, m, o in seq) and
          any(a == "0x144e07f5f" and m == "je" and o == "0x144e07f69" for a, m, o in seq) and
          any(a == "0x144e07f69" and m == "movss" for a, m, o in seq) and
          any(a == "0x144e07f61" and m == "xorps" for a, m, o in seq) and
          any(a == "0x144e07f64" and m == "comiss" for a, m, o in seq) and
          any(a == "0x144e07f67" and m == "jae" and o == "0x144e07f71" for a, m, o in seq),
          {"sequence": seq})

    fallback = by_va[0x144E07F69]
    disp = struct.unpack("<i", bytes.fromhex(fallback["bytes"])[4:8])[0]
    fallback_target = 0x144E07F69 + 8 + disp
    const_bytes = pe.get_data(fallback_target - img, 4)
    check("eff_fallback_const_1.0f_at_0x146926338",
          fallback_target == 0x146926338 and const_bytes.hex() == "0000803f" and
          struct.unpack("<f", const_bytes)[0] == 1.0,
          {"target": hex(fallback_target), "bytes": const_bytes.hex(),
           "value": struct.unpack("<f", const_bytes)[0]})

    # ---- UCRT _finite behaviour ----
    crt = {}
    for dll in ("ucrtbase.dll", r"C:\Windows\System32\downlevel\api-ms-win-crt-math-l1-1-0.dll"):
        try:
            lib = ctypes.CDLL(dll)
            lib._finite.argtypes = [ctypes.c_double]
            lib._finite.restype = ctypes.c_int
            vals = {
                "0.0": 0.0, "1.5": 1.5, "-2.5": -2.5,
                "FLT_MAX": struct.unpack("<f", struct.pack("<f", 3.4028234663852886e38))[0],
                "+inf": float("inf"), "-inf": float("-inf"), "nan": float("nan"),
            }
            crt[dll] = {k: int(lib._finite(v)) for k, v in vals.items()}
        except Exception as exc:  # pragma: no cover
            crt[dll] = {"error": str(exc)}
    ok = all(
        isinstance(v, dict) and v.get("+inf") == 0 and v.get("-inf") == 0 and
        v.get("nan") == 0 and v.get("0.0") == 1 and v.get("1.5") == 1 and
        v.get("-2.5") == 1 and v.get("FLT_MAX") == 1
        for v in crt.values()
    )
    check("ucrt_finite_returns_0_for_inf_nan_and_1_for_finite", ok, crt)

    # ---- M5 COIN_ZERO value=1 ----
    setcoin = dis(0x144E12810, 0x10)
    helper = dis(0x144E12820, 0x120)
    hby = {i["va"]: i for i in helper}
    wrapper_ok = (setcoin and setcoin[0]["va"] == 0x144E12810 and
                  setcoin[0]["bytes"] == "41b001" and setcoin[0]["mnemonic"] == "mov" and
                  "0x144e12820" in setcoin[1]["op_str"])
    lea = hby.get(0x144E128B5)
    lea_target = None
    if lea:
        disp = struct.unpack("<i", bytes.fromhex(lea["bytes"])[3:7])[0]
        lea_target = 0x144E128BC + disp
    fname_bytes = pe.get_data(lea_target - img, 20) if lea_target else b""
    fname_str = fname_bytes.decode("utf-16-le", "ignore").split("\0")[0] if fname_bytes else ""
    r8d1 = hby.get(0x144E128C6)
    call_stat = hby.get(0x144E128D2)
    check("m5_setcoin_wrapper_sets_r8b_1",
          wrapper_ok,
          {"wrapper": setcoin[:3]})
    check("m5_helper_coin_zero_passes_r8d_1_to_addsavestat",
          lea is not None and lea_target == 0x14793CBD8 and fname_str == "COIN_ZERO" and
          r8d1 is not None and r8d1["bytes"] == "41b801000000" and
          r8d1["mnemonic"] == "mov" and r8d1["op_str"] == "r8d, 1" and
          call_stat is not None and call_stat["mnemonic"] == "call" and
          call_stat["bytes"].startswith("e8"),
          {"lea_fname": lea, "fname": fname_str, "fname_va": hex(lea_target) if lea_target else None,
           "mov_r8d": r8d1, "call_addsavestat": call_stat})

    # ---- M6 byte is_special ----
    deck = dis(0x144DECDE0, 0x110)
    dby = {i["va"]: i for i in deck}
    cmp48 = dby.get(0x144DECEB6)
    je = dby.get(0x144DECEBA)
    inc = dby.get(0x144DECEBC)
    check("m6_deck_is_special_tests_low_byte_0x48",
          cmp48 is not None and cmp48["bytes"] == "807e4800" and
          cmp48["mnemonic"] == "cmp" and "byte ptr [rsi + 0x48], 0" in cmp48["op_str"] and
          je is not None and je["mnemonic"] == "je" and
          inc is not None and inc["mnemonic"] == "inc" and "[r15]" in inc["op_str"],
          {"cmp": cmp48, "je": je, "inc": inc})

    passed = sum(1 for c in checks if c["pass"])
    doc = {
        "agent": "agent-38",
        "purpose": "independent exe-anchor audit for reopened fix03 (par03 corrections)",
        "exe": {
            "path": str(EXE),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "image_base": hex(img),
        },
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_pass": passed == len(checks),
        "anchors": {
            "finite_iat": {"va": hex(IAT_FINITE), "imports": fin_imports},
            "effective_total_xp_call": call,
            "effective_total_xp_fallback_const": {
                "va": hex(fallback_target), "bytes": const_bytes.hex(), "f32": 1.0},
            "setcoin_wrapper": setcoin,
            "coin_zero_mov_r8d": r8d1,
            "deck_cmp_is_special": cmp48,
        },
    }
    out_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(json.dumps({"checks": [(c["name"], c["pass"]) for c in checks],
                      "passed": passed, "total": len(checks),
                      "out": str(out_path)}, indent=2))
    return 0 if doc["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
