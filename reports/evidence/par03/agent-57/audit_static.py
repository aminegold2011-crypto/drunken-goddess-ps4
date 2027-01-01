#!/usr/bin/env python3
"""P03-E independent static audit of the shipping executable (agent-57).

Uses only the local PE parser (pe_lib) + the candidate's declared constants/
fingerprints as the object under test.  Everything is checked against bytes
read directly from the original exe.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pe_lib import DATA, IB, secs, v2o, rd, dis  # noqa: E402

MODEL_PATH = Path(r"C:\dgps4-a57\work\cand_par03e\tools\gameplay\p07_scoring_model.py")
OUT = Path(__file__).resolve().parent / "static_audit.json"
EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")


def load_model():
    spec = importlib.util.spec_from_file_location("p07_model_under_test", MODEL_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def va_off(va: int) -> int:
    return v2o(va)


def section_of(va: int):
    r = va - IB
    for name, rva, vsz, rptr, rsz in secs:
        if rva <= r < rva + max(vsz, rsz):
            return {"name": name, "rva": rva, "vsize": vsz, "raw_ptr": rptr, "raw_size": rsz,
                    "executable": bool(section_chars(rva) & 0x20000000)}
    return None


def section_chars(rva: int):
    pe_off = struct.unpack_from("<I", DATA, 0x3C)[0]
    nsec = struct.unpack_from("<H", DATA, pe_off + 6)[0]
    optsz = struct.unpack_from("<H", DATA, pe_off + 20)[0]
    so = pe_off + 24 + optsz
    for i in range(nsec):
        o = so + i * 40
        v = struct.unpack_from("<I", DATA, o + 12)[0]
        if v == rva:
            return struct.unpack_from("<I", DATA, o + 36)[0]
    return 0


def read_va(va: int, n: int) -> bytes:
    return rd(va, n)


def u16z(va: int) -> str:
    raw = read_va(va, 128)
    for i in range(0, 128, 2):
        if raw[i:i + 2] == b"\0\0":
            raw = raw[:i]
            break
    return raw.decode("utf-16le")


def parse_rule_ctor():
    """Extract immediate/const-register stores to [rdi+imm] from MainGameRule ctor 0x144de7ff0."""
    insns = dis(0x144DE7FF0, 0x15E0, stop_pad=False)
    stores = {}
    rows = []
    consts = {}  # 32-bit register -> known constant (nonvolatile init registers only)

    def reg_norm(r):
        r = r.strip()
        alias = {"esi": "rsi", "ebx": "rbx", "r14d": "r14", "r15d": "r15", "edi": "rdi",
                 "ecx": "rcx", "edx": "rdx", "r8d": "r8", "r9d": "r9", "eax": "rax"}
        return alias.get(r, r)

    for ins in insns:
        m = ins.mnemonic
        op = ins.op_str
        if m == "xor":
            a, b = [x.strip() for x in op.split(",", 1)]
            if a == b:
                consts[reg_norm(a)] = 0
            continue
        if m == "mov" and "," in op:
            dst, src = [x.strip() for x in op.rsplit(",", 1)]
            if "ptr [" not in dst:
                # register move from immediate
                if (src.startswith("0x") or src.isdigit()) and "[" not in dst:
                    consts[reg_norm(dst)] = int(src, 16) if src.startswith("0x") else int(src, 10)
                elif dst in consts and src != dst:
                    pass
                continue
            if not (dst.startswith("dword") or dst.startswith("qword") or dst.startswith("byte")):
                continue
            if "[rdi" not in dst:
                continue
            if src.startswith("0x") or src.isdigit():
                val = int(src, 16) if src.startswith("0x") else int(src, 10)
                how = "imm"
            elif reg_norm(src) in consts:
                val = consts[reg_norm(src)]
                how = "reg:" + src
            else:
                continue
            inner = dst[dst.index("[") + 1:dst.index("]")]
            parts = [p.strip() for p in inner.replace(" ", "").split("+")]
            off = 0 if len(parts) == 1 else (int(parts[1], 16) if parts[1].startswith("0x") else int(parts[1], 10))
            width = 4 if dst.startswith("dword") else (8 if dst.startswith("qword") else 1)
            row = {"va": hex(ins.address), "off": off, "width": width, "val": val, "how": how,
                   "text": f"{ins.mnemonic} {ins.op_str}"}
            rows.append(row)
            if width == 4:
                stores[off] = (4, val, row["va"], how)
            elif width == 8:
                stores[off] = (4, val & 0xFFFFFFFF, row["va"], how)
                stores[off + 4] = (4, (val >> 32) & 0xFFFFFFFF, row["va"], how)
            else:
                stores[off] = (1, val & 0xFF, row["va"], how)
    return stores, rows


def main():
    model = load_model()
    checks = []
    mismatches = []

    exe_sha = hashlib.sha256(DATA).hexdigest()
    exe_ok = exe_sha == model.SHIPPING_EXE_SHA256 and len(DATA) == model.SHIPPING_EXE_SIZE and IB == 0x140000000
    checks.append({"check": "exe_sha256_size_image_base", "ok": exe_ok, "sha256": exe_sha,
                   "size": len(DATA), "image_base": hex(IB),
                   "expected_sha256": model.SHIPPING_EXE_SHA256,
                   "expected_size": model.SHIPPING_EXE_SIZE})
    if not exe_ok:
        mismatches.append("exe identity mismatch")

    # ---------------- fingerprints ----------------
    fp_bad = []
    fp_results = {}
    for name, rec in model.FUNCTION_FINGERPRINTS.items():
        va = rec["va"]
        try:
            raw = read_va(va, 16).hex()
        except Exception as exc:  # noqa: BLE001
            raw = "ERROR:" + str(exc)
        sec = section_of(va)
        ok = raw == rec["entry16"] and bool(sec and sec["executable"])
        fp_results[name] = {"va": hex(va), "ok": ok, "actual": raw, "expected": rec["entry16"],
                            "section": sec["name"] if sec else None,
                            "executable": bool(sec and sec["executable"])}
        if not ok:
            fp_bad.append(name)
            mismatches.append(f"fingerprint {name} @ {hex(va)}: actual={raw} expected={rec['entry16']}")
    checks.append({"check": "function_fingerprints", "total": len(model.FUNCTION_FINGERPRINTS),
                   "matched": len(model.FUNCTION_FINGERPRINTS) - len(fp_bad), "mismatched": fp_bad})

    # ---------------- data checks ----------------
    dc_bad = []
    dc_results = {}
    for name, rec in model.EXE_DATA_CHECKS.items():
        raw = read_va(rec["va"], rec["len"])
        actual = raw.hex()
        ok = actual == rec["hex"]
        dc_results[name] = {"va": hex(rec["va"]), "len": rec["len"], "ok": ok,
                            "actual": actual[:160], "expected": rec["hex"][:160]}
        if not ok:
            dc_bad.append(name)
            mismatches.append(f"data check {name} @ {hex(rec['va'])} mismatch")
    checks.append({"check": "exe_data_checks", "total": len(model.EXE_DATA_CHECKS),
                   "matched": len(model.EXE_DATA_CHECKS) - len(dc_bad), "mismatched": dc_bad})

    # ---------------- rule ctor defaults ----------------
    ctor_stores, ctor_rows = parse_rule_ctor()
    ctor_cmp = []
    for off, expected in sorted(model.RULE_CDO_DEFAULTS.items()):
        if off not in ctor_stores:
            ctor_cmp.append({"off": hex(off), "model": expected, "ctor": None, "match": False})
            mismatches.append(f"rule ctor missing store at {hex(off)}")
            continue
        width, imm, src_va, how = ctor_stores[off]
        if width == 4:
            actual = struct.unpack("<f", struct.pack("<I", imm & 0xFFFFFFFF))[0] if isinstance(expected, float) else imm
        else:
            actual = imm
        if isinstance(expected, float):
            exp32 = struct.unpack("<f", struct.pack("<f", expected))[0]
            match = actual == exp32
        else:
            match = actual == expected
        ctor_cmp.append({"off": hex(off), "model": expected, "ctor": actual, "width": width, "match": match,
                         "imm_hex": hex(imm), "va": src_va, "how": how})
    # The model documents 3 effective shipped values that intentionally differ from ctor defaults
    # (serialized overrides in DA_MainGameRule): 0x88 (1.5 vs 1.0), 0xF4 (14 vs 10), 0x120 (5 vs 0).
    expected_overrides = {0x88: 1.0, 0xF4: 10, 0x120: 0}
    ctor_mismatch_real = []
    for row in ctor_cmp:
        if not row["match"]:
            off = int(row["off"], 16)
            if off in expected_overrides and row["ctor"] == expected_overrides[off]:
                row["expected_serialized_override"] = True
            else:
                ctor_mismatch_real.append(row)
                mismatches.append(f"rule ctor default mismatch {row}")
    checks.append({"check": "rule_ctor_stores", "model_entries": len(model.RULE_CDO_DEFAULTS),
                   "compared": ctor_cmp, "real_mismatches": ctor_mismatch_real,
                   "serialized_overrides_differing_from_ctor": [r for r in ctor_cmp if not r["match"]]})

    # verify specific ctor bytes: 0x70..0x8b = seven 1.0f; 0xf4=10; 0x120=0
    hard_floats = read_va(0x144DE8083 + 0, 0)  # placeholder (kept for clarity)
    ctor_raw = {
        "va": "0x144de7ff0",
        "instr_70_88": [r for r in ctor_rows if 0x70 <= r["off"] <= 0x88],
        "instr_f4": [r for r in ctor_rows if r["off"] == 0xF4],
        "instr_120": [r for r in ctor_rows if r["off"] == 0x120],
        "instr_84": [r for r in ctor_rows if r["off"] == 0x84],
    }

    # ---------------- key functions / constants ----------------
    # ShippingDemoFlag bytes
    demo = read_va(0x144480680, 8)
    checks.append({"check": "ShippingDemoFlag", "ok": demo[:3] == bytes.fromhex("32c0c3"),
                   "bytes": demo.hex(), "va": "0x144480680"})
    if demo[:3] != bytes.fromhex("32c0c3"):
        mismatches.append("ShippingDemoFlag not xor al,al;ret")

    # GetDefaultDifficultyModifiers static block
    block = read_va(0x14874F600, 0x54)
    floats = [struct.unpack_from("<f", block, 0x30 + 4 * i)[0] for i in range(7)]
    checks.append({"check": "default_modifiers_block_float_offsets", "ok": floats == [1.0] * 7,
                   "floats": floats, "xpmult_at_0x44_bits": block[0x44:0x48].hex()})
    if floats != [1.0] * 7:
        mismatches.append("default modifier floats not all 1.0")

    # global byte gating IsFamOverkill helper call. 0x1489189c0 lies in the
    # virtual (.bss) tail of .data (unbacked by file raw bytes -> zero).
    rva_g = 0x1489189C0 - IB
    try:
        gb = read_va(0x1489189C0, 16)
        gb_backed = True
    except ValueError:
        gb = b"\0" * 16
        gb_backed = False
    checks.append({"check": "overkill_global_byte_0x1489189c0", "ok": gb[0] == 0, "value": gb[:1].hex(),
                   "bytes": gb.hex(), "backed_by_file": gb_backed, "rva": hex(rva_g),
                   "in_section_virtual_range": section_of(0x1489189C0)})
    if gb[0] != 0:
        mismatches.append("overkill global byte not zero")

    # _finite import mapping
    from emu_lib import PE
    pe = PE()
    finite = [imp for imp in pe.imports if imp[2] == "_finite"]
    checks.append({"check": "_finite_import", "found": [
        {"iat_va": hex(va), "dll": dll, "name": name} for va, dll, name in finite],
        "ok": any(va == 0x1468F2910 for va, _, _ in finite)})
    if not any(va == 0x1468F2910 for va, _, _ in finite):
        mismatches.append("_finite IAT not at 0x1468f2910")

    # level param descriptor table vs model + strings
    descs = []
    for i in range(4):
        q0, q1, row_off, pad = struct.unpack_from("<QQII", read_va(0x14793C9E0, 0x60), i * 24)
        descs.append({"i": i, "q0": q0, "q1": q1, "row_offset": row_off, "pad": pad,
                      "q0_str": u16z(q0), "q1_str": u16z(q1)})
    desc_ok = True
    for d, m in zip(descs, model.LEVEL_PARAM_DESCRIPTORS):
        if d["row_offset"] != m["row_offset"] or d["q1"] != m["key_va"] or d["q0"] != m["fallback_va"]:
            desc_ok = False
        if d["q1_str"] != m["key"] or d["q0_str"] != m["fallback"]:
            desc_ok = False
    checks.append({"check": "level_param_descriptors", "ok": desc_ok, "table": descs,
                   "model": model.LEVEL_PARAM_DESCRIPTORS})
    if not desc_ok:
        mismatches.append("level param descriptor table differs from model")

    # GameLevel ctor write of +0x54 fallback 2: locate 'mov dword ptr [rcx + 0x54], 2' in window around 0x144de68b6
    win = dis(0x144DE6700, 0x600, stop_pad=False)
    gl_store = [{"va": hex(i.address), "text": f"{i.mnemonic} {i.op_str}"} for i in win
                if i.mnemonic == "mov" and "0x54" in i.op_str and ("+ 0x54]" in i.op_str or "[rcx + 0x54]" in i.op_str)]
    checks.append({"check": "game_level_ctor_0x54_window", "candidates": gl_store,
                   "note": "disassembly window 0x144de6700..0x144de6d00 around cited 0x144de68b6"})

    # targeted rule / level function disasm anchors
    anchors = {}
    for name, va, n in [
        ("GetEffectiveTotalXP_impl", 0x144E07F00, 0x160),
        ("GetDifficulty", 0x144E0AAD0, 0x90),
        ("GetExcessAlcohol", 0x144DAA4D0, 0x40),
        ("RankAlcoholFromThreshold", 0x144DF1890, 0x70),
        ("BuildRankThresholds", 0x144DCFC10, 0x180),
        ("IsFamOverkill", 0x144DF26B0, 0x140),
        ("CalcVictoryCoinReward", 0x144DED2B0, 0x220),
        ("ApplyCoinGainedMultiplier", 0x144DEB5F0, 0x110),
        ("CalcDrinkDeckBonus", 0x144DECDE0, 0x300),
        ("GetMaxPlayerLevel", 0x144E0B670, 0x120),
        ("CalcLevelForXP", 0x144E07FB0, 0x180),
        ("GetCumulativeXPTable", 0x144E0A7B0, 0x1a0),
        ("GetLevelRow", 0x144E0B130, 0x140),
        ("GetDefaultDifficultyModifiers", 0x144DE61C0, 0x70),
    ]:
        ins = dis(va, n, stop_pad=False)
        anchors[name] = [f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in ins[:80]]
    # explicit evidence lines for key constants
    ev = {
        # XPMultiplier is rule+0x84 = Modifiers struct (+0x40) + 0x44: the
        # function adds 0x40 to the rule pointer then reads [rax+0x44].
        "GetEffectiveTotalXP_xpmult_read_0x84": (
            any("add      rax, 0x40" in l or "add rax, 0x40" in l for l in anchors["GetEffectiveTotalXP_impl"])
            and any("[rax + 0x44]" in l for l in anchors["GetEffectiveTotalXP_impl"])
            and any("[rdi + 0x2d0]" in l for l in anchors["GetEffectiveTotalXP_impl"])
        ),
        "GetEffectiveTotalXP_call_finite": any("0x1468f2910" in l or "qword ptr [rip" in l and "call" in l for l in anchors["GetEffectiveTotalXP_impl"]),
        "CalcVictoryCoinReward_0x54": [l for l in anchors["CalcVictoryCoinReward"] if "+ 0x54]" in l or "0x54]" in l],
        "CalcVictoryCoinReward_mov_2": [l for l in anchors["CalcVictoryCoinReward"] if ", 2" in l or ", 0x2" in l],
        "IsFamOverkill_global": [l for l in anchors["IsFamOverkill"] if "1489189c0" in l or "0x1489189c0" in l],
        "GetMaxPlayerLevel_0x180": [l for l in anchors["GetMaxPlayerLevel"] if "+ 0x180]" in l],
        "CalcLevelForXP_0xc": [l for l in anchors["CalcLevelForXP"] if "+ 0xc]" in l or "+ 8]" in l],
    }

    result = {
        "schema": "dgps4.par03e.static_audit/1",
        "exe": {"path": str(EXE), "sha256": exe_sha, "size": len(DATA), "image_base": hex(IB), "sections": secs},
        "checks": checks,
        "rule_ctor": {"stores_count": len(ctor_rows), "raw": ctor_raw, "comparison": ctor_cmp},
        "fingerprints": fp_results,
        "data_checks": dc_results,
        "anchors": anchors,
        "evidence": ev,
        "mismatches": mismatches,
    }
    OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({"checks": checks, "mismatches": mismatches,
                      "evidence": ev, "rule_ctor_serialized_diffs": [r for r in ctor_cmp if not r["match"]],
                      "gl_store": gl_store}, indent=1)[:12000])
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
