#!/usr/bin/env python3
"""Independent raw-PE static evidence for two p16 FAM native divergences.

Task p16 helper slice (agent-59), stdlib only (capstone optional, used only to
attach human-readable disassembly text to the committed JSON evidence).

Pins the original shipping executable by size + SHA-256, maps VAs through the
PE section table, and verifies the instruction bytes and RIP-relative constant
targets of two native functions:

  * 0x144df0df0 GetCurrentFamAlcoholMax
      mult = float[mods+0x48]; if !_finite((double)mult) || mult < 0 -> 1.0f
      x = (2.0 * (double)mult) * (double)(int32)round.FamAlcoholMax - 0.5
      n = cvtsd2si(x)                 (round-to-nearest-even, default MXCSR)
      return max(1, n >> 1)           (32-bit eax, arithmetic shift)
  * 0x144decd20 CostScaler
      b = float xmm1, c = float xmm2, value = double xmm0
      if !_finite((double)b) || b < 0 -> 1.0f   (constant 0x146926338)
      if !_finite((double)c) || c < 0 -> 1.0f   (constant 0x146926338, NOT 0.9f)
      result = floor((b * value) * c)
      clamp [0, 2147483647.0]                   (0x14695a190, NOT 600000000)
      cvttsd2si eax, result

Both disagree with the p08 dossier entries and with the current agent-15
runtime (src/gameplay/fam_skill_runtime.cpp) on the edge cases tabulated in
the emitted JSON.  Agent-32 owns the exe-vs-runtime defect/fix slice; this
script only provides an independent, deterministic static corroboration plus
the exact shipped-data divergence list.

Usage:
  python tools/gameplay/p16_agent59_fam_native_evidence.py \
      --json-out analysis/gameplay/p16_agent59_fam_native_evidence.json
Exit 0 on pass (or clean skip when the original exe is absent and
--require-exe was not given).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXE_REL = Path(
    "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
IMAGE_BASE = 0x140000000
DOSSIER_REL = Path("analysis/gameplay/fam_runtime_recovered.json")


class PeImage:
    """Minimal PE32+ section mapper over raw file bytes (stdlib only)."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = pe_off + 4
        num_sections = struct.unpack_from("<H", data, coff + 2)[0]
        optional_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"unexpected optional header magic {magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        sec_off = opt + optional_size
        self.sections = []
        for i in range(num_sections):
            off = sec_off + i * 40
            name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from(
                "<IIII", data, off + 8)
            self.sections.append((name, vaddr, max(vsize, raw_size), raw_ptr))

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for _name, vaddr, span, raw_ptr in self.sections:
            if vaddr <= rva < vaddr + span:
                return raw_ptr + (rva - vaddr)
        raise KeyError(f"VA {va:#x} not mapped by any section")

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        return self.data[off:off + size]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f64_from_bits(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]


def native_alcohol_max(round_max, mult: float) -> int:
    """Bit-exact model of 0x144df0df0 after context/level resolution."""
    if round_max is None:
        return 12
    m = f32_from_bits(struct.unpack("<I", struct.pack("<f", mult))[0])
    if not math.isfinite(m) or m < 0.0:
        m = 1.0
    raw = (2.0 * m) * float(round_max) - 0.5
    # Python round() on a float implements round-half-to-even, matching the
    # SSE cvtsd2si instruction under the default MXCSR rounding mode.
    n = int(round(raw))
    q = n >> 1
    if q < 1:
        q = 1
    q &= 0xFFFFFFFF
    return q - 0x100000000 if q >= 0x80000000 else q


def native_cost_scaler(value: int, b_bits: int, c_bits: int) -> int:
    """Bit-exact model of 0x144decd20 (b, c are float32 inputs)."""
    b = f32_from_bits(b_bits)
    c = f32_from_bits(c_bits)
    bw = b if (math.isfinite(b) and b >= 0.0) else 1.0
    cw = c if (math.isfinite(c) and c >= 0.0) else 1.0
    prod = (bw * float(value)) * cw
    floor_val = math.floor(prod) if math.isfinite(prod) else (0 if prod < 0 else 2147483647)
    clamped = min(max(float(floor_val), 0.0), 2147483647.0)
    return int(clamped)


def runtime_cost_scaler_as_written(value: int, b: float, c: float,
                                   cap: int = 600000000,
                                   c_fallback: float = 0.9) -> int:
    """Current agent-15 fam_cost_scaler semantics (double args, 0.9, 6e8)."""
    bw = b if (math.isfinite(b) and b >= 0.0) else 1.0
    cw = c if (math.isfinite(c) and c >= 0.0) else c_fallback
    result = math.floor(bw * float(value) * cw)
    return int(min(max(result, 0), cap))


def check_bytes(image: PeImage, checks: list[dict], name: str, va: int,
                expected_hex: str) -> None:
    actual = image.read(va, len(expected_hex) // 2)
    ok = actual.hex() == expected_hex
    checks.append({
        "name": name, "va": f"{va:#x}", "expected_hex": expected_hex,
        "actual_hex": actual.hex(), "ok": ok})
    if not ok:
        raise AssertionError(
            f"{name} @ {va:#x}: expected {expected_hex} actual {actual.hex()}")


def signed_disp32(raw: bytes) -> int:
    return struct.unpack("<i", raw)[0]


def rip_target_next(image: PeImage, next_insn_va: int, disp_va: int) -> int:
    disp = signed_disp32(image.read(disp_va, 4))
    return next_insn_va + disp


def check_rip_load(image: PeImage, checks: list[dict], name: str,
                   insn_va: int, insn_size: int, disp_offset: int,
                   expected_target: int, expected_bytes_hex: str) -> None:
    target = rip_target_next(image, insn_va + insn_size,
                             insn_va + disp_offset)
    const = image.read(target, len(expected_bytes_hex) // 2)
    ok = (target == expected_target and const.hex() == expected_bytes_hex)
    checks.append({
        "name": name, "insn_va": f"{insn_va:#x}",
        "resolved_target": f"{target:#x}",
        "expected_target": f"{expected_target:#x}",
        "target_bytes_hex": const.hex(),
        "expected_bytes_hex": expected_bytes_hex, "ok": ok})
    if not ok:
        raise AssertionError(
            f"{name}: target {target:#x} bytes {const.hex()} "
            f"(expected {expected_target:#x} {expected_bytes_hex})")


def maybe_capstone_disasm(image: PeImage, va: int, size: int):
    try:
        import capstone  # type: ignore
    except Exception:
        return None
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    lines = []
    for insn in md.disasm(image.read(va, size), va):
        lines.append(f"{insn.address:#x}: {insn.bytes.hex():<20} "
                     f"{insn.mnemonic:<9} {insn.op_str}")
        if insn.mnemonic in ("ret", "int3"):
            break
    return {"tool": f"capstone {getattr(capstone, '__version__', '?')}",
            "lines": lines}


def load_alcohol_max_values(repo: Path):
    dossier = json.loads((repo / DOSSIER_REL).read_text(encoding="utf-8"))
    levels = dossier["data_evidence"]["game_levels"]
    mult = float(dossier["data_evidence"]["main_game_rule"]["hard_modifiers"][
        "FamAlcoholMaxMultiplier"])
    values = []
    for lv in levels:
        for rnd in lv["rounds"]:
            values.append((lv["name"], int(rnd["FamAlcoholMax"])))
    return values, mult


def runtime_alcohol_max_predicted(round_max: int, mult: float):
    """agent-15 fam_current_alcohol_max: llround(double(float(M))*double(mult)).

    Returns None when the product is non-finite: the current C++ calls
    std::llround on NaN/Inf, which is a domain error / unspecified value,
    whereas native sanitizes the multiplier to 1.0f first.
    """
    m = f32_from_bits(struct.unpack("<I", struct.pack("<f", mult))[0])
    product = float(struct.unpack("<f", struct.pack("<f", float(round_max)))[0]) * m
    if not math.isfinite(product):
        return None
    # C++ llround = round half away from zero.
    rounded = int(math.floor(product + 0.5)) if product >= 0 else -int(math.floor(-product + 0.5))
    if rounded < 1:
        return 1
    return min(rounded, 2147483647)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--exe", type=Path, default=Path(EXE_REL))
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--require-exe", action="store_true")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()

    alcohol_values, hard_mult = load_alcohol_max_values(repo)

    output = {
        "schema": "dgps4.p16-agent59-fam-native-evidence.v1",
        "generator": "tools/gameplay/p16_agent59_fam_native_evidence.py",
        "exe_pinned": {"path": str(EXE_REL), "bytes": EXE_BYTES,
                       "sha256": EXE_SHA256},
    }

    if not args.exe.is_file():
        output["checked"] = False
        output["skip_reason"] = f"original exe not present at {args.exe}"
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(output, indent=1, ensure_ascii=True) + "\n",
                encoding="utf-8", newline="\n")
        print(f"SKIP native evidence: {output['skip_reason']}")
        return 2 if args.require_exe else 0

    exe_sha = sha256_file(args.exe)
    exe_bytes = args.exe.stat().st_size
    if exe_sha != EXE_SHA256 or exe_bytes != EXE_BYTES:
        print(f"FAIL exe pin: bytes={exe_bytes} sha256={exe_sha}",
              file=sys.stderr)
        return 1
    image = PeImage(args.exe.read_bytes())
    if image.image_base != IMAGE_BASE:
        print(f"FAIL image base {image.image_base:#x}", file=sys.stderr)
        return 1

    checks: list[dict] = []
    try:
        # ---- GetCurrentFamAlcoholMax @ 0x144df0df0 ---------------------
        check_bytes(image, checks, "alc_load_mult_f32",
                    0x144DF0E5C, "f30f107348")
        check_bytes(image, checks, "alc_cvtps2pd_mult",
                    0x144DF0E61, "0f5ac6")
        # call qword ptr [rip + 0x1b01aa3] -> IAT slot 0x1468f2910 (_finite)
        call_site = 0x144DF0E67
        call_bytes = image.read(call_site, 6)
        iat_target = call_site + 6 + signed_disp32(call_bytes[2:6])
        checks.append({
            "name": "alc_call_finite_iat",
            "va": f"{call_site:#x}", "iat_target": f"{iat_target:#x}",
            "ok": call_bytes.hex() == "ff15a31ab001" and
                  iat_target == 0x1468F2910})
        if not checks[-1]["ok"]:
            raise AssertionError("alc _finite IAT call mismatch")
        check_bytes(image, checks, "alc_mult_sanitize_load",
                    0x144DF0E79, "f30f1035b754b301")
        check_rip_load(image, checks, "alc_const_1_0f", 0x144DF0E79, 8, 4,
                       0x146926338, "0000803f")
        check_bytes(image, checks, "alc_mulsd_xmm1_xmm0",
                    0x144DF0E95, "f20f59c8")
        check_bytes(image, checks, "alc_subsd_const",
                    0x144DF0E99, "f20f5c0ddf54b301")
        check_rip_load(image, checks, "alc_const_0_5_f64", 0x144DF0E99, 8, 4,
                       0x146926380, "000000000000e03f")
        check_bytes(image, checks, "alc_cvtsd2si_not_trunc",
                    0x144DF0EA1, "f2480f2dc1")
        check_bytes(image, checks, "alc_sar_1",
                    0x144DF0EA6, "48d1f8")
        check_bytes(image, checks, "alc_cmovl_min1",
                    0x144DF0EAC, "0f4cc5")
        check_bytes(image, checks, "alc_fallback_12",
                    0x144DF0EB1, "b80c000000")
        checks.append({
            "name": "alc_dossier_cvttsd2si_claim_absent",
            "va": "0x144df0ea1",
            "expected_hex": "not f2480f2cc1 (cvttsd2si truncation)",
            "actual_hex": image.read(0x144DF0EA1, 4).hex(),
            "ok": image.read(0x144DF0EA1, 4).hex() != "f2480f2cc1"})

        # ---- CostScaler @ 0x144decd20 ----------------------------------
        check_bytes(image, checks, "cost_cvtss2sd_b",
                    0x144DECD47, "f30f5ac7")
        cost_call_site = 0x144DECD4B
        cost_call = image.read(cost_call_site, 6)
        cost_iat = cost_call_site + 6 + signed_disp32(cost_call[2:6])
        checks.append({
            "name": "cost_call_finite_iat_b",
            "va": f"{cost_call_site:#x}", "iat_target": f"{cost_iat:#x}",
            "ok": cost_call.hex() == "ff15bf5bb001" and
                  cost_iat == 0x1468F2910})
        if not checks[-1]["ok"]:
            raise AssertionError("cost _finite IAT call (b) mismatch")
        check_bytes(image, checks, "cost_b_sanitize_load",
                    0x144DECD5F, "f30f103dd195b301")
        check_rip_load(image, checks, "cost_const_1_0f_b", 0x144DECD5F, 8, 4,
                       0x146926338, "0000803f")
        check_bytes(image, checks, "cost_cvtss2sd_c",
                    0x144DECD6A, "f30f5ac6")
        check_bytes(image, checks, "cost_c_sanitize_load",
                    0x144DECD7E, "f30f1035b295b301")
        check_rip_load(image, checks, "cost_const_1_0f_c", 0x144DECD7E, 8, 4,
                       0x146926338, "0000803f")
        check_bytes(image, checks, "cost_mulsd_b_value",
                    0x144DECDA4, "f2410f59d2")
        check_bytes(image, checks, "cost_mulsd_times_c",
                    0x144DECDAF, "f20f59d0")
        check_bytes(image, checks, "cost_roundpd_floor",
                    0x144DECDB6, "660f3a09da01")
        check_bytes(image, checks, "cost_minsd_const",
                    0x144DECDBB + 1, "f20f5d1dccd3b601")
        check_rip_load(image, checks, "cost_const_clamp_2147483647",
                       0x144DECDBB + 1, 8, 4, 0x14695A190,
                       "0000c0ffffffdf41")
        check_bytes(image, checks, "cost_maxsd_zero",
                    0x144DECDC4, "f20f5fd8")
        check_bytes(image, checks, "cost_cvttsd2si_eax",
                    0x144DECDC8, "f20f2cc3")
    except AssertionError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1

    # ---- deterministic divergence tables ---------------------------------
    amax_samples = []
    for m, mult_hex in [
            (7, 0x3FC00000), (9, 0x3FC00000), (11, 0x3FC00000),
            (13, 0x3FC00000), (23, 0x3FC00000), (25, 0x3FC00000),
            (1, 0x3FC00000), (5, 0x3FC00000), (2, 0x3FC00000),
            (6, 0x3FC00000), (5, 0x3F400000), (14, 0x3F400000),
            (10, 0x3F8CCCCD), (15, 0x3F8CCCCD), (258, 0x3F8CCCCD),
            (7, 0x00000000), (5, 0xBF800000), (7, 0x7FC00000),
            (7, 0x7F800000), (7, 0x3F800000), (258, 0x3F800000)]:
        mult = f32_from_bits(mult_hex)
        amax_samples.append({
            "round_max": m, "mult_bits": f"0x{mult_hex:08x}",
            "mult": None if not math.isfinite(mult) else mult,
            "native_0x144df0df0": native_alcohol_max(m, mult),
            "runtime_agent15_predicted": runtime_alcohol_max_predicted(m, mult),
            "diverges": native_alcohol_max(m, mult) !=
                        runtime_alcohol_max_predicted(m, mult),
        })
    amax_samples.append({
        "round_max": None, "mult_bits": "0x3FC00000", "mult": 1.5,
        "native_0x144df0df0": native_alcohol_max(None, 1.5),
        "runtime_agent15_predicted": 12, "diverges": False})

    shipped_divergences = []
    seen_values = set()
    for level_name, m in alcohol_values:
        if m in seen_values:
            continue
        seen_values.add(m)
        native_val = native_alcohol_max(m, hard_mult)
        runtime_val = runtime_alcohol_max_predicted(m, hard_mult)
        if native_val != runtime_val:
            shipped_divergences.append({
                "fam_alcohol_max": m, "native": native_val,
                "runtime_agent15_predicted": runtime_val,
            })
    shipped_divergences.sort(key=lambda x: x["fam_alcohol_max"])
    shipped_rounds = sum(
        1 for _lv, m in alcohol_values
        if native_alcohol_max(m, hard_mult) !=
        runtime_alcohol_max_predicted(m, hard_mult))

    cost_samples = []
    for value, b_bits, c_bits in [
            (100, 0x3F800000, 0x3F666666),   # c = float32 0.9
            (100, 0x3F800000, 0x3F800000),   # c = 1.0
            (1000000000, 0x3F800000, 0x3F800000),
            (3000000000, 0x3F800000, 0x3F800000),
            (600000001, 0x3F800000, 0x3F800000),
            (100, 0x3F800000, 0xBF800000),   # c = -1 -> native fallback 1.0
            (100, 0x3F800000, 0x7FC00000),   # c = NaN -> native fallback 1.0
            (100, 0xBF800000, 0x3F800000),   # b = -1 -> native fallback 1.0
            (100, 0x3F800000, 0x3F333333)]:  # c = float32 0.7
        b = f32_from_bits(b_bits)
        c = f32_from_bits(c_bits)
        cost_samples.append({
            "value": value, "b_bits": f"0x{b_bits:08x}",
            "c_bits": f"0x{c_bits:08x}",
            "b": None if not math.isfinite(b) else b,
            "c": None if not math.isfinite(c) else c,
            "native_0x144decd20": native_cost_scaler(value, b_bits, c_bits),
            "runtime_agent15_as_written": runtime_cost_scaler_as_written(
                value, b, c),
        })

    output.update({
        "checked": True,
        "exe_actual": {"bytes": exe_bytes, "sha256": exe_sha},
        "functions": {
            "0x144df0df0": {
                "name": "GetCurrentFamAlcoholMax",
                "semantics": (
                    "if ctx/level/mods missing return 12; mult=float[mods+0x48]; "
                    "if !_finite((double)mult)||mult<0 -> mult=1.0f; "
                    "base=int32[round+8]; x=(2*(double)mult)*(double)base-0.5; "
                    "n=cvtsd2si(x) (RNE); return max(1, n>>1) in eax"),
                "dossier_claim": "cvttsd2si truncation (contradicted by bytes)",
                "disassembly": maybe_capstone_disasm(image, 0x144DF0DF0, 0xE0),
            },
            "0x144decd20": {
                "name": "CostScaler",
                "semantics": (
                    "b,c are float32 (xmm1,xmm2), value double (xmm0); invalid "
                    "b or c (!finite or <0) -> 1.0f (0x146926338); "
                    "floor((b*value)*c); clamp [0,2147483647.0] (0x14695a190); "
                    "cvttsd2si eax"),
                "dossier_claim": (
                    "c fallback 0.9 and clamp 600000000 (contradicted by bytes)"),
                "disassembly": maybe_capstone_disasm(image, 0x144decd20, 0xC0),
            },
        },
        "static_checks": checks,
        "alcohol_max": {
            "hard_multiplier": hard_mult,
            "shipped_distinct_values": len(seen_values),
            "shipped_divergent_distinct_values": len(shipped_divergences),
            "shipped_divergent_rounds": shipped_rounds,
            "divergent_shipped_values": shipped_divergences,
            "samples": amax_samples,
        },
        "cost_scaler": {
            "samples": cost_samples,
        },
    })

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(output, indent=1, ensure_ascii=True) + "\n",
            encoding="utf-8", newline="\n")

    print(f"PASS exe pin bytes={exe_bytes} sha256={exe_sha}")
    print(f"static_checks: total={len(checks)} "
          f"passed={sum(1 for c in checks if c['ok'])}")
    print(f"alcohol_max native-vs-agent15: shipped distinct="
          f"{len(shipped_divergences)}/{len(seen_values)} "
          f"rounds={shipped_rounds}/{len(alcohol_values)}")
    div_cost = sum(1 for s in cost_samples
                   if s["native_0x144decd20"] !=
                   s["runtime_agent15_as_written"])
    print(f"cost_scaler native-vs-agent15(samples): "
          f"divergent={div_cost}/{len(cost_samples)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
