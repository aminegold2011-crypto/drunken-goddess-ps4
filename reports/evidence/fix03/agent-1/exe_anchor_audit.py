#!/usr/bin/env python3
"""agent-1 independent exe anchor audit for reopened fix03 (not reusing owner scripts).

Verifies directly from the original shipping PE:
  * 0x144e07f57 bytes are call qword ptr [rip+disp] -> IAT 0x1468f2910
  * IAT slot 0x1468f2910 is imported from api-ms-win-crt-math-l1-1-0.dll as _finite
  * fallback constant at 0x146926338 is 1.0f
  * _finite(+inf/-inf/NaN) == 0, _finite(finite) == 1 via real ucrtbase.dll
  * M5: 0x144e128c6 mov r8d,1 before AddSaveStat call; wrapper 0x144e12810 mov r8b,1
  * M6: 0x144deceb6 cmp byte ptr [rsi+0x48],0
  * disassembly of GetEffectiveTotalXP_impl 0x144e07f00..0x144e07fb0, AddCoin helper
    around 0x144e128c6 and CalcDrinkDeckBonus around 0x144deceb6
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import struct
import sys
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
IMAGE_BASE = 0x140000000

def main() -> int:
    data = EXE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    pe = pefile.PE(data=data, fast_load=False)
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    base = pe.OPTIONAL_HEADER.ImageBase
    chk("image_base", base == IMAGE_BASE, hex(base))
    chk("sha256", sha == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082", sha)

    def read_va(va: int, n: int) -> bytes:
        rva = va - IMAGE_BASE
        return pe.get_data(rva, n)

    # 1. call site bytes
    site = 0x144E07F57
    b = read_va(site, 6)
    chk("0x144e07f57_bytes", b.hex() == "ff15b3a9ae01", b.hex())
    disp = struct.unpack("<i", b[2:6])[0]
    iat = site + 6 + disp
    chk("rip_target_iat", iat == 0x1468F2910, hex(iat))

    # 2. import table lookup for IAT slot
    found = None
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode("ascii", "replace")
        for imp in entry.imports:
            if imp.address == iat:
                found = {
                    "dll": dll,
                    "name": imp.name.decode("ascii", "replace") if imp.name else None,
                    "ordinal": imp.ordinal,
                    "iat": hex(imp.address),
                }
    chk("iat_import_is_finite", bool(found and found["name"] == "_finite"), found)

    # 3. fallback constant 1.0f
    fb = read_va(0x146926338, 4)
    chk("fallback_1.0f", fb == b"\x00\x00\x80\x3f", {"hex": fb.hex(), "float": struct.unpack("<f", fb)[0]})

    # 4. real CRT _finite semantics (ucrtbase exports _finite; api-ms-win-crt-math is an API set)
    ucrt = ctypes.CDLL("ucrtbase.dll")
    ucrt._finite.argtypes = [ctypes.c_double]
    ucrt._finite.restype = ctypes.c_int
    samples = {
        "+inf": (float("inf"), 0),
        "-inf": (float("-inf"), 0),
        "nan": (float("nan"), 0),
        "1.0": (1.0, 1),
        "-0.0": (-0.0, 1),
        "0.0": (0.0, 1),
        "1.5": (1.5, 1),
        "-1.5": (-1.5, 1),
        "1e-45f32": (struct.unpack("<f", struct.pack("<I", 1))[0], 1),
    }
    f_res = {}
    for k, (v, exp) in samples.items():
        r = int(ucrt._finite(v))
        f_res[k] = {"value": repr(v), "finite_ret": r, "expected": exp}
        chk(f"_finite_{k}", r == exp, f_res[k])

    # 5. disassemble effective_total_xp 0x144e07f00..0x144e07fb0
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    def dis(va: int, n: int):
        out = []
        for ins in md.disasm(read_va(va, n), va):
            out.append({
                "va": hex(ins.address),
                "bytes": ins.bytes.hex(),
                "text": f"{ins.mnemonic} {ins.op_str}".strip(),
            })
        return out

    eff = dis(0x144E07F00, 0xB0)
    eff_text = "\n".join(f"{i['va']}: {i['bytes']}: {i['text']}" for i in eff)
    chk("eff_call_executed_unpatched",
        any(i["va"] == "0x144e07f57" and i["bytes"] == "ff15b3a9ae01" for i in eff), None)
    chk("eff_test_je", any(i["va"] == "0x144e07f5d" and i["text"].startswith("test eax, eax") for i in eff)
        and any(i["va"] == "0x144e07f5f" and i["text"].startswith("je 0x144e07f69") for i in eff), None)
    chk("eff_comiss_jae", any(i["va"] == "0x144e07f64" and i["bytes"] == "0f2ff0" and "comiss xmm6, xmm0" in i["text"] for i in eff)
        and any(i["va"] == "0x144e07f67" and i["bytes"] == "7308" and i["text"].startswith("jae 0x144e07f71") for i in eff), None)

    # 6. M5 coin helper region
    coin = dis(0x144E12890, 0x60)
    coin_text = "\n".join(f"{i['va']}: {i['bytes']}: {i['text']}" for i in coin)
    mov_r8d_1 = [i for i in coin if i["va"] == "0x144e128c6" and i["bytes"] == "41b801000000"]
    chk("M5_0x144e128c6_mov_r8d_1", bool(mov_r8d_1), mov_r8d_1)
    wrapper = dis(0x144E12810, 0x30)
    wrapper_text = "\n".join(f"{i['va']}: {i['bytes']}: {i['text']}" for i in wrapper)
    chk("M5_wrapper_0x144e12810_mov_r8b_1",
        any(i["va"] == "0x144e12810" and "r8b, 1" in i["text"] for i in wrapper), None)

    # 7. M6 CalcDrinkDeckBonus region
    deck = dis(0x144DECDE0, 0x260)
    deck_text = "\n".join(f"{i['va']}: {i['bytes']}: {i['text']}" for i in deck)
    m6 = [i for i in deck if i["va"] == "0x144deceb6"]
    chk("M6_0x144deceb6_cmp_byte_rsi_0x48_0",
        bool(m6) and m6[0]["bytes"] == "807e4800" and "byte ptr [rsi + 0x48], 0" in m6[0]["text"], m6)

    report = {
        "exe": str(EXE),
        "exe_bytes": len(data),
        "exe_sha256": sha,
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "checks": checks,
        "disasm": {
            "effective_total_xp_0x144e07f00": eff_text,
            "coin_helper_0x144e12890": coin_text,
            "set_coin_wrapper_0x144e12810": wrapper_text,
            "calc_drink_deck_bonus_0x144dece0_excerpt": "\n".join(
                f"{i['va']}: {i['text']}" for i in deck if 0x144dece80 <= int(i["va"], 16) <= 0x144decf00),
        },
    }
    out = Path(__file__).resolve().parent / "exe_anchor_audit.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"checks_passed={report['checks_passed']}/{report['checks_total']}")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + ("" if c["ok"] else f"  -> {c['detail']}"))
    if report["checks_passed"] != report["checks_total"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
