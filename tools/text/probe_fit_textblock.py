#!/usr/bin/env python3
"""Deterministic probe for the original BCS_FitTextBlock scale solver.

Recovers and checks (from the original shipping executable, never committed):

* Defaults and layout field offsets for the UMG `BCS_FitTextBlock` widget
  (constructor @ 0x144e8f0f5, property descriptor @ 0x793f7e0).
* The measured-scale solver @ 0x144e8f780 (candidate grid generation, binary
  search over the measure callback, final re-measure) and its wrapper /
  three-pass driver @ 0x144e901a0.
* The measure helper @ 0x144e8f610 (fits flag = available width/height vs
  measured width/height, 1.0 px inset applied by the wrapper).
* How the caller @ 0x144e91640 copies the widget fields into the layout
  context passed to the wrapper:
      ctx[+0x9c] = available width,  ctx[+0xa0] = available height
      ctx[+0xa8] = widget[+0x34c] NoWrapMinScale
      ctx[+0xac] = widget[+0x350] MinScale
      ctx[+0xb1] = culture in NoWrapPreferredLanguages (widget[+0x358])
* Observed property values across the extracted UI layouts.

The probe only validates itself against the original exe when run with
`--exe` (or the default cache path). `--check` recomputes the JSON and compares
it with the committed `analysis/text/fit_textblock_evidence.json`; when the
original binary is absent the `exe` block is ignored so CI still detects drift
in the layout scan and in the reference solver vectors.

Usage:
  python tools/text/probe_fit_textblock.py --write
  python tools/text/probe_fit_textblock.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EVIDENCE = REPO / "analysis" / "text" / "fit_textblock_evidence.json"

# Virtual addresses in the shipping image (image base 0x140000000).
VAS = {
    "fit_textblock_ctor": 0x144E8F0F5,
    "fit_textblock_dtor": 0x144E8FCA0,
    "fit_textblock_descriptor": 0x793F7E0,
    "measure_helper": 0x144E8F610,
    "scale_solver": 0x144E8F780,
    "solver_wrapper": 0x144E901A0,
    "layout_caller": 0x144E91640,
    "lang_ja": 0x14719CFD4,
    "lang_zh": 0x14793AAA0,
}
CONSTANTS = {
    "solver_eps": (0x14693DE04, 1e-8),
    "fit_eps_1e-4": (0x1469262B8, 1e-4),
    "scale_step_0.5": (0x14692631C, 0.5),
    "scale_step_neg0.5": (0x146926430, -0.5),
    "min_size_clamp_4": (0x1469263AC, 4.0),
    "one": (0x146926338, 1.0),
}


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def round_half_even(x: float) -> int:
    """Python round() uses round-half-to-even, matching SSE cvtss2si."""
    return int(round(x))


def _read_exe(exe_path: Path):
    import pefile  # type: ignore

    data = exe_path.read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    sections = [
        (s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData)
        for s in pe.sections
    ]

    def file_offset(va: int) -> int:
        rva = va - base
        for virt, vsize, raw, rsize in sections:
            if virt <= rva < virt + max(vsize, rsize):
                return raw + (rva - virt)
        raise ValueError(f"VA {va:#x} is not mapped in a section")

    def read(va: int, size: int) -> bytes:
        off = file_offset(va)
        return data[off : off + size]

    return data, read


class _Disassembler:
    def __init__(self, read):
        from capstone import CS_ARCH_X86, CS_MODE_64, Cs  # type: ignore
        from capstone.x86 import X86_OP_MEM, X86_REG_RIP  # type: ignore

        self.read = read
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True
        self.x86_op_mem = X86_OP_MEM
        self.x86_reg_rip = X86_REG_RIP

    def disasm(self, va: int, size: int):
        out = []
        for insn in self.md.disasm(self.read(va, size), va):
            rip_target = None
            for op in insn.operands:
                if op.type == self.x86_op_mem and op.mem.base == self.x86_reg_rip:
                    rip_target = insn.address + insn.size + op.mem.disp
            out.append(
                {
                    "addr": insn.address,
                    "mnemonic": insn.mnemonic,
                    "op_str": insn.op_str,
                    "rip_target": rip_target,
                }
            )
        return out


def _verify_exe(exe_path: Path) -> dict:
    data, read = _read_exe(exe_path)
    dis = _Disassembler(read)
    sha = hashlib.sha256(data).hexdigest()
    checks = []

    def check(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise SystemExit(f"exe check failed: {name} ({detail})")

    check("sha256", sha == EXPECTED_EXE_SHA256, sha)

    # --- solver structure -------------------------------------------------
    solver = dis.disasm(VAS["scale_solver"], 0x4A0)
    by_addr = {i["addr"]: i for i in solver}

    def ins_at(addr: int) -> dict:
        check(f"addr_{addr:x}_present", addr in by_addr, f"{addr:#x}")
        return by_addr[addr]

    ins = ins_at(0x144E8F820)
    check(
        "solver_mode2_branch",
        ins["mnemonic"] == "cmp" and "r13b" in ins["op_str"] and ins["op_str"].endswith(", 2"),
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = ins_at(0x144E8F82A)
    check(
        "solver_mode2_step_half",
        ins["rip_target"] == CONSTANTS["scale_step_0.5"][0],
        f'{ins["mnemonic"]} {ins["op_str"]} -> {ins["rip_target"]}',
    )
    ins = ins_at(0x144E8F8E0)
    check(
        "solver_grid_step_neg_half",
        ins["rip_target"] == CONSTANTS["scale_step_neg0.5"][0],
        f'{ins["mnemonic"]} {ins["op_str"]} -> {ins["rip_target"]}',
    )
    ins = ins_at(0x144E8FB1C)
    check(
        "solver_fits_flag_store",
        ins["mnemonic"] == "mov" and "[rcx + 5]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = ins_at(0x144E8FB54)
    check(
        "solver_exhausted_branch",
        ins["mnemonic"] == "jne",
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = ins_at(0x144E8FBC6)
    check(
        "solver_success_remeasure",
        ins["mnemonic"] == "mov" and "[rsp + 0x20]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )

    # --- wrapper structure ------------------------------------------------
    wrapper = dis.disasm(VAS["solver_wrapper"], 0x580)
    w_by = {i["addr"]: i for i in wrapper}

    def w_ins(addr: int) -> dict:
        check(f"wrapper_addr_{addr:x}_present", addr in w_by, f"{addr:#x}")
        return w_by[addr]

    ins = w_ins(0x144E90235)
    check(
        "wrapper_fraction_clamp_one",
        ins["rip_target"] == CONSTANTS["one"][0],
        f'{ins["mnemonic"]} {ins["op_str"]} -> {ins["rip_target"]}',
    )
    ins = w_ins(0x144E90249)
    check(
        "wrapper_bound_inset_sub",
        ins["mnemonic"] == "subss" and "xmm2, xmm0" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = w_ins(0x144E9027F)
    check(
        "wrapper_min_size_clamp_four",
        ins["rip_target"] == CONSTANTS["min_size_clamp_4"][0],
        f'{ins["mnemonic"]} {ins["op_str"]} -> {ins["rip_target"]}',
    )
    ins = w_ins(0x144E902A3)
    check(
        "wrapper_select_min_scale_field",
        ins["mnemonic"] == "movss" and "[rax + rdx]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    calls = [
        (addr, w_by.get(addr))
        for addr in (0x144E9068D, 0x144E906BB, 0x144E906ED)
    ]
    check(
        "wrapper_three_solver_calls",
        all(i and i["mnemonic"] == "call" and i["op_str"] == "0x144e8f780" for _, i in calls),
        "calls at 0x144e9068d, 0x144e906bb, 0x144e906ed",
    )
    # Stack arguments per pass (solver arg5 = caller [rsp+0x20] = sil,
    # solver arg6 = caller [rsp+0x28] = mode).
    p0_sil = w_ins(0x144E90688)
    p0_mode = w_ins(0x144E90600)
    check(
        "wrapper_pass0_sil_mode",
        "0x20]" in p0_sil["op_str"] and ", 1" in p0_sil["op_str"]
        and "0x28]" in p0_mode["op_str"] and "r12b" in p0_mode["op_str"],
        f'{p0_sil["op_str"]} / {p0_mode["op_str"]}',
    )
    p1_mode = w_ins(0x144E906AC)
    p1_sil = w_ins(0x144E906B6)
    check(
        "wrapper_pass1_sil_mode",
        "0x28]" in p1_mode["op_str"] and ", 1" in p1_mode["op_str"]
        and "0x20]" in p1_sil["op_str"] and ", 1" in p1_sil["op_str"],
        f'{p1_mode["op_str"]} / {p1_sil["op_str"]}',
    )
    p2_mode = w_ins(0x144E906D5)
    p2_sil = w_ins(0x144E906E3)
    check(
        "wrapper_pass2_sil_mode",
        "0x28]" in p2_mode["op_str"] and ", 2" in p2_mode["op_str"]
        and "0x20]" in p2_sil["op_str"] and "r12b" in p2_sil["op_str"],
        f'{p2_mode["op_str"]} / {p2_sil["op_str"]}',
    )
    ins = w_ins(0x144E906C8)
    check(
        "wrapper_pass2_gate_eps",
        ins["rip_target"] == CONSTANTS["fit_eps_1e-4"][0],
        f'{ins["mnemonic"]} {ins["op_str"]} -> {ins["rip_target"]}',
    )

    # --- caller copies widget fields into the layout context --------------
    caller = dis.disasm(VAS["layout_caller"], 0x500)
    c_by = {i["addr"]: i for i in caller}

    def c_ins(addr: int) -> dict:
        check(f"caller_addr_{addr:x}_present", addr in c_by, f"{addr:#x}")
        return c_by[addr]

    ins = c_ins(0x144E918B3)
    check(
        "caller_ctx_a8_from_widget_34c",
        ins["mnemonic"] == "movss" and "+ 0x34c]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E918BC)
    check(
        "caller_ctx_a8_store",
        ins["mnemonic"] == "movss" and "[rbp + 0x18]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E918C1)
    check(
        "caller_ctx_ac_from_widget_350",
        ins["mnemonic"] == "movss" and "+ 0x350]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E918CA)
    check(
        "caller_ctx_ac_store",
        ins["mnemonic"] == "movss" and "[rbp + 0x1c]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E918D3)
    check(
        "caller_ctx_b1_store_culture_flag",
        ins["mnemonic"] == "mov" and "[rbp + 0x21]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E918CF)
    check(
        "caller_ctx_b0_store",
        ins["mnemonic"] == "mov" and "[rbp + 0x20]" in ins["op_str"],
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )
    ins = c_ins(0x144E91934)
    check(
        "caller_culture_match_sets_flag",
        ins["mnemonic"] == "mov" and ins["op_str"] == "bl, 1",
        f'{ins["mnemonic"]} {ins["op_str"]}',
    )

    # --- constants --------------------------------------------------------
    const_evidence = {}
    for name, (va, expected) in CONSTANTS.items():
        raw = read(va, 4)
        value = struct.unpack("<f", raw)[0]
        check(f"const_{name}", value == f32(expected), f"{va:#x} -> {value!r}")
        const_evidence[name] = {"va": f"0x{va:x}", "f32": value}
    abs_mask = read(0x146926520, 16)
    check(
        "const_abs_mask",
        abs_mask == b"\xff\xff\xff\x7f" * 4,
        abs_mask.hex(),
    )
    const_evidence["abs_mask"] = {"va": "0x146926520", "bytes": abs_mask.hex()}

    # --- campaign / layout language strings -------------------------------
    for name, va, text in (("lang_ja", VAS["lang_ja"], "ja"), ("lang_zh", VAS["lang_zh"], "zh")):
        raw = read(va, 6)
        check(name, raw[:4] == text.encode("utf-16le"), raw.hex())

    return {
        "path_hint": "original shipping build; never committed",
        "size": len(data),
        "sha256": sha,
        "function_vas": {k: f"0x{v:x}" for k, v in VAS.items()},
        "constants": const_evidence,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Reference solver (decoded from 0x144e8f780 / 0x144e901a0).
# ---------------------------------------------------------------------------

SOLVER_EPS = f32(1e-8)
FIT_EPS = f32(1e-4)
STEP = f32(0.5)
NEG_STEP = f32(-0.5)
MIN_CLAMP = f32(4.0)
ONE = f32(1.0)


def generate_candidates(base: float, upper: float, lower: float, sil: bool, mode: int):
    """Candidate grid exactly as generated by 0x144e8f780..0x144e8f9b2.

    `base` is the base font size in pixels (ctx[0] target), `upper` is xmm2
    and `lower` is xmm3.  `sil` is solver arg5 (caller [rsp+0x20]), `mode` is
    solver arg6 (caller [rsp+0x28]).  The returned array is sorted descending.
    """
    base = f32(base)
    upper = f32(upper)
    lower = f32(lower)
    eps = SOLVER_EPS
    fit = FIT_EPS
    floor_bound = f32(lower - fit)
    cands: list[float] = []
    fallback = False

    if mode == 2:
        t = f32(f32(f32(base - upper) * 2.0) * 2.0)
        t = f32(t - STEP)
        k = round_half_even(t)
        # 32-bit arithmetic shift right by 1 (sign-propagating, like `sar`).
        k = k >> 1
        k += 1
        while True:
            cand = f32(base - f32(f32(k) * STEP))
            if not (cand >= floor_bound):
                fallback = True
                break
            cands.append(cand)
            k += 1
            cand = f32(base - f32(f32(k) * STEP))
            if not (cand >= floor_bound):
                # exit at 0x144e8f8d0 -> 0x144e8f949 (count > 0)
                if f32(lower + fit) < cands[-1]:
                    fallback = True
                break
    else:
        if upper < floor_bound:
            fallback = True
        else:
            cand = upper
            while True:
                if not ((not sil) and abs(f32(cand - upper)) <= eps):
                    cands.append(cand)
                cand = f32(cand + NEG_STEP)
                if not (cand >= floor_bound):
                    break
            if not cands:
                fallback = True
            elif f32(lower + fit) < cands[-1]:
                fallback = True

    if fallback:
        if sil:
            cands.append(lower)
        elif not (lower >= f32(upper - fit)):
            cands.append(lower)
    return cands


def solve_pass(measure, avail_w: float, avail_h: float, base: float, upper: float,
               lower: float, dl: bool, sil: bool, mode: int,
               current_scale=None, current_flag=None):
    """One solver pass. Returns dict(ok, scale, mode, remeasured, calls).

    `measure(scale, dl)` returns (width, height) in pixels and records the
    call; the fits predicate compares against 1.0-inset available dims.
    """
    cands = generate_candidates(base, upper, lower, sil, mode)
    calls = []
    if not cands:
        return {"ok": False, "scale": None, "mode": None, "remeasured": False,
                "candidates": len(cands), "calls": calls}

    lo, hi = 0, len(cands)
    while lo < hi:
        mid = (lo + hi) // 2
        w, h = measure(cands[mid], dl)
        calls.append(cands[mid])
        fits = (avail_w >= w) and (avail_h >= h)
        if fits:
            hi = mid
        else:
            lo = mid + 1
    if lo == len(cands):
        return {"ok": False, "scale": None, "mode": mode, "remeasured": False,
                "candidates": len(cands), "calls": calls}
    scale = cands[lo]
    remeasure = True
    if current_scale is not None:
        if abs(f32(current_scale - scale)) <= SOLVER_EPS and current_flag == dl:
            remeasure = False
    if remeasure:
        w, h = measure(scale, dl)
        calls.append(scale)
    return {"ok": True, "scale": scale, "mode": mode, "remeasured": remeasure,
            "candidates": len(cands), "calls": calls}


def solve_fit_block(measure, params: dict):
    """Wrapper @ 0x144e901a0 (scale search only; glyph collection omitted).

    Params mirror the recovered layout context fields:
      font_size_px   ctx[+0x58] (base font size px)
      bound_w        ctx[+0x9c] (available width, 1.0 px inset applied)
      bound_h        ctx[+0xa0] (available height, 1.0 px inset applied)
      nowrap_min     ctx[+0xa8] = widget[+0x34c] NoWrapMinScale
      min_scale      ctx[+0xac] = widget[+0x350] MinScale
      no_wrap_pref   ctx[+0xb1] = culture in NoWrapPreferredLanguages
      current_scale  optional previous scale (ctx[+0x18] pointee)
      current_flag   optional previous dl flag (ctx[+0x20] pointee)
    """
    out = {
        "ok": False, "scale": None, "mode": None, "pass": None,
        "remeasured": False, "calls": [],
    }
    font = f32(params["font_size_px"])
    if not (font > 0.0):
        return out
    bw = f32(params["bound_w"])
    bh = f32(params["bound_h"])
    if not (bw > 0.0) or not (bh > 0.0):
        return out
    avail_w = max(f32(bw - ONE), 0.0)
    avail_h = max(f32(bh - ONE), 0.0)

    min4 = min(font, MIN_CLAMP)

    def clamp_scale(frac):
        frac = min(f32(frac), ONE)
        frac = max(frac, f32(0.0))
        size = f32(frac * font)
        size = min(size, font)
        size = max(size, min4)
        return size

    no_wrap_min_px = clamp_scale(params.get("nowrap_min", 0.8))
    min_scale_px = clamp_scale(params.get("min_scale", 0.6))
    pref = bool(params.get("no_wrap_pref", False))
    # ctx[+0xb1]==0 -> pass0 reads ctx[+0xa8] (NoWrapMinScale), else +0xac.
    pass0_lower = min_scale_px if pref else no_wrap_min_px

    cur_scale = params.get("current_scale")
    cur_flag = params.get("current_flag")
    all_calls = []

    passes = [
        (font, pass0_lower, False, True, 0, "pass0_nowrap"),
        (font, min_scale_px, True, True, 1, "pass1_wrap"),
        (min_scale_px, min4, True, False, 2, "pass2_dense_wrap"),
    ]
    for idx, (upper, lower, dl, sil, mode, label) in enumerate(passes):
        if mode == 2:
            # 0x144e906c4..0x144e906d3: only run when min_scale_px > min4 + 1e-4.
            if not (min_scale_px > f32(min4 + FIT_EPS)):
                out["mode"] = 2
                return out
        res = solve_pass(measure, avail_w, avail_h, font, upper, lower, dl, sil,
                         mode, cur_scale, cur_flag)
        all_calls.extend(res["calls"])
        if res["ok"]:
            out.update(
                ok=True, scale=res["scale"], mode=res["mode"], pass_=label,
                remeasured=res["remeasured"],
            )
            out["pass"] = out.pop("pass_")
            out["calls"] = all_calls
            return out
    out["mode"] = 2
    out["calls"] = all_calls
    return out


def reference_vectors() -> list:
    """Synthetic linear-metric vectors exercising each pass of the wrapper.

    measure(scale, dl) records (scale, dl); the textual width/height are
    `scale * width_units`, `scale * line_height_units` (no wrap simulation).
    """
    vectors = []

    def run(name, params, width_units, line_height_units):
        calls = []

        def measure(scale, dl):
            calls.append((scale, dl))
            return f32(f32(scale) * width_units), f32(f32(scale) * line_height_units)

        res = solve_fit_block(measure, params)
        vectors.append(
            {
                "name": name,
                "params": params,
                "width_units_at_scale1": width_units,
                "line_height_units_at_scale1": line_height_units,
                "result": res,
                "measure_calls": len(calls),
            }
        )

    # Bounds 300x100 -> avail 299x99.  At 24 px: w=240<=299, h=24*4=96<=99.
    run(
        "fits_at_full_size_nowrap",
        {"font_size_px": 24.0, "bound_w": 300.0, "bound_h": 100.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=4.0,
    )
    # Bounds 300x401 -> avail 299x400.  h<=400 -> scale<=20; largest 0.5 px
    # grid candidate in pass0 is 20.0 (24 - 8*0.5).
    run(
        "shrinks_to_grid_point_nowrap",
        {"font_size_px": 24.0, "bound_w": 300.0, "bound_h": 401.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=20.0,
    )
    # Bounds 300x301 -> avail 299x300 -> scale<=15.  Pass0 lower=0.8*24=19.2
    # fails; pass1 (wrap, dl=1) lower=0.6*24=14.4 succeeds at 15.0.
    run(
        "fallback_to_wrap_pass1",
        {"font_size_px": 24.0, "bound_w": 300.0, "bound_h": 301.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=20.0,
    )
    # Same bounds, culture in NoWrapPreferredLanguages: pass0 lower becomes
    # MinScale (14.4), so the no-wrap pass0 itself succeeds at 15.0.
    run(
        "nowrap_pref_deepens_pass0",
        {"font_size_px": 24.0, "bound_w": 300.0, "bound_h": 301.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": True},
        width_units=10.0, line_height_units=20.0,
    )
    # Bounds 500x200.1 -> avail 499x199.1 -> scale<=9.955.  Pass0 (>=19.2) and
    # pass1 (>=14.4) fail; pass2 dense grid 14.0, 13.5, ..., 4.0 -> 9.5 fits.
    run(
        "dense_fallback_below_min_scale",
        {"font_size_px": 24.0, "bound_w": 500.0, "bound_h": 200.1,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=20.0,
    )
    # Bounds 500x51 -> avail 499x50 -> scale<=2.5 < min4=4: nothing fits,
    # returns false with mode 2.
    run(
        "no_fit_sets_mode2",
        {"font_size_px": 24.0, "bound_w": 500.0, "bound_h": 51.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=20.0,
    )
    # Invalid bound short-circuits before measuring.
    run(
        "zero_bound_short_circuit",
        {"font_size_px": 24.0, "bound_w": 0.0, "bound_h": 100.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False},
        width_units=10.0, line_height_units=4.0,
    )
    # Re-measure elision: chosen scale 24.0, dl=false equals previous cached
    # scale/flag -> no trailing measure call.
    run(
        "remeasure_elision",
        {"font_size_px": 24.0, "bound_w": 300.0, "bound_h": 100.0,
         "nowrap_min": 0.8, "min_scale": 0.6, "no_wrap_pref": False,
         "current_scale": 24.0, "current_flag": False},
        width_units=10.0, line_height_units=4.0,
    )
    return vectors


def scan_layouts() -> dict:
    files = sorted(
        (REPO / "analysis" / "ui" / "layouts" / "widgets").rglob("*.json")
    )
    fit_widgets = []
    property_counts: dict = {}
    font_counts: dict = {}
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for w in doc.get("widgets", []):
            cls = w.get("class", "")
            props = w.get("properties") or {}
            if cls == "BCS_FitTextBlock":
                rel = path.relative_to(REPO / "analysis" / "ui" / "layouts" / "widgets")
                entry = {"asset": rel.as_posix(), "path": w.get("path"), "properties": props}
                font = w.get("font") or {}
                if font:
                    entry["font"] = {
                        "name": (font.get("FontObject") or {}).get("name", ""),
                        "size": font.get("Size"),
                        "typeface": font.get("TypefaceFontName", ""),
                    }
                    key = f"{(font.get('FontObject') or {}).get('name','')}:{font.get('Size')}"
                    font_counts[key] = font_counts.get(key, 0) + 1
                fit_widgets.append(entry)
                for k, v in props.items():
                    key = f"{k}={json.dumps(v, sort_keys=True)}"
                    property_counts[key] = property_counts.get(key, 0) + 1
    return {
        "layout_files_scanned": len(files),
        "fit_textblock_count": len(fit_widgets),
        "property_value_counts": dict(sorted(property_counts.items())),
        "font_counts": dict(sorted(font_counts.items())),
        "widgets": sorted(fit_widgets, key=lambda e: (e["asset"], e["path"] or "")),
    }


def build_evidence(exe_path: Path | None) -> dict:
    exe = _verify_exe(exe_path) if exe_path and exe_path.exists() else None
    return {
        "schema": "dg.probe.fit_textblock/1",
        "task": "p35",
        "confidence_legend": {
            "confirmed": "direct disassembly/constant/layout evidence from original exe or layouts",
            "hypothesis": "consistent semantic naming inferred from UE 5.8 UMG behavior and caller field copies",
        },
        "exe": exe,
        "recovered": {
            "fit_textblock_defaults": {
                "confidence": "confirmed",
                "fields": {
                    "bFitToBox@widget+0x348": True,
                    "NoWrapMinScale@widget+0x34c": 0.8,
                    "MinScale@widget+0x350": 0.6,
                    "NoWrapPreferredLanguages@widget+0x358": ["ja", "zh"],
                    "FitVerticalAlignment@widget+0x368": 2,
                    "WS_Top@0x368": 0,
                },
                "notes": (
                    "bFitToBox setter @ 0x144e8efa0; ctor @ 0x144e8f0f5; dtor @ 0x144e8fca0; "
                    "descriptor @ 0x793f7e0. The layout context passed to the solver wrapper "
                    "is built by the caller @ 0x144e91640 (wrapper call @ 0x144e91aba); it "
                    "copies widget[+0x34c]->ctx[+0xa8], widget[+0x350]->ctx[+0xac]; "
                    "ctx[+0xb1] is set when the current culture matches an entry of "
                    "widget[+0x358] (NoWrapPreferredLanguages)."
                ),
            },
            "layout_context_fields": {
                "confidence": "confirmed",
                "ctx[+0x58]": "base font size px (must be > 0)",
                "ctx[+0x9c]": "available width px (must be > 0); inset 1.0 -> avail_w = max(w-1,0)",
                "ctx[+0xa0]": "available height px (must be > 0); inset 1.0 -> avail_h = max(h-1,0)",
                "ctx[+0xa8]": "NoWrapMinScale (widget +0x34c), default 0.8",
                "ctx[+0xac]": "MinScale (widget +0x350), default 0.6",
                "ctx[+0xb0]": "byte, passed to layout object setter 0x14186c990 (overflows/zeroed here)",
                "ctx[+0xb1]": "byte, culture in NoWrapPreferredLanguages",
            },
            "measure_helper@0x144e8f610": {
                "confidence": "confirmed",
                "returns": "measured width/height doubles (from 0x14185cdf0) into out[+8]/out[+0x10]",
                "fits_flag": "out[+5] = (avail_width >= measured_width && avail_height >= measured_height)",
            },
            "scale_solver@0x144e8f780": {
                "confidence": "confirmed",
                "inputs": {
                    "ctx[0]": "ptr to base font size px (ctx[+0x58])",
                    "ctx[8]": "measure context struct",
                    "ctx[0x10]": "ptr to out struct: +0 float scale, +4 dl(wrap), +5 fits, +6 mode, +8 double w, +0x10 double h",
                    "ctx[0x18]": "ptr to previous/current scale (re-measure elision)",
                    "ctx[0x20]": "ptr to previous dl flag byte (re-measure elision)",
                    "xmm2": "upper bound (start of grid)",
                    "xmm3": "lower bound",
                    "dl": "wrap flag: 1 -> measure with WrapTextAt=avail width; 0 -> WrapTextAt=0 (no wrap); stored to out+4",
                    "stack arg5 (sil)": "caller [rsp+0x20]; when 0, skip candidate equal to upper and require lower < upper-1e-4 to append lower",
                    "stack arg6 (mode)": "caller [rsp+0x28]; 0/1 = 0.5 px descending grid; 2 = dense grid from first grid point below upper",
                },
                "candidate_generation": {
                    "mode_0_1": (
                        "if upper < lower-1e-4: fallback append; else append upper, upper-0.5, ... "
                        "while >= lower-1e-4 (skipping first when sil==0 and |cand-upper|<=1e-8); "
                        "then append exact lower when lower+1e-4 < last (or array empty and sil==0 and lower < upper-1e-4)"
                    ),
                    "mode_2": (
                        "k0 = ((cvtss2si(((base-upper)*4) - 0.5) >> 1) + 1); "
                        "candidates = base - k*0.5 for k=k0.. while >= lower-1e-4; "
                        "then append lower when lower+1e-4 < last and (sil!=0 or lower < upper-1e-4); "
                        "if the first grid point is already below lower-1e-4, append lower only when sil!=0 or lower < upper-1e-4"
                    ),
                },
                "search": (
                    "binary search (lower_bound) over descending candidate array using the measure "
                    "helper; predicate fits(scale) is true when available width/height >= measured "
                    "width/height. If none fits: out+6=mode, return false. On success: if "
                    "abs(prev_scale - chosen) > 1e-8 or prev_flag != dl, re-measure at chosen; "
                    "out+6=mode; return true."
                ),
                "constants": "1e-8, 1e-4, 0.5, -0.5, 4.0, 1.0 (see exe.constants)",
            },
            "solver_wrapper@0x144e901a0": {
                "confidence": "confirmed",
                "early_out": "font (ctx+0x58), bound_w (ctx+0x9c), bound_h (ctx+0xa0) must all be > 0 else zeroed out struct",
                "available_area": "avail_w = max(bound_w - 1.0, 0), avail_h = max(bound_h - 1.0, 0)",
                "bounds": (
                    "font = ctx[+0x58]; min4 = min(font, 4.0); "
                    "xmm7 = clamp(clamp(ctx[+0xac],0,1)*font, min4, font) (MinScale px); "
                    "xmm9 = clamp(clamp(ctx[+0xa8],0,1)*font, min4, font) (NoWrapMinScale px) "
                    "when ctx[+0xb1]==0, else clamp(ctx[+0xac])*font (MinScale px)"
                ),
                "passes": [
                    {"pass": 0, "mode": 0, "dl_wrap": False, "sil": True, "upper": "font", "lower": "xmm9"},
                    {"pass": 1, "mode": 1, "dl_wrap": True, "sil": True, "upper": "font", "lower": "xmm7 (MinScale px)"},
                    {"pass": 2, "mode": 2, "dl_wrap": True, "sil": False, "upper": "xmm7 (MinScale px)", "lower": "min4",
                     "condition": "xmm7 > min4 + 1e-4"},
                ],
                "returned_scale": "chosen candidate in absolute px; out+6 = pass/mode id; on total failure out+6=2",
                "field_semantics": {
                    "confidence": "hypothesis",
                    "ctx[+0xa8]": "NoWrapMinScale (UE widget default 0.8): pass0 lower bound when culture not in NoWrapPreferredLanguages",
                    "ctx[+0xac]": "MinScale (UE widget default 0.6): pass1 lower bound, and pass0 lower bound when culture matches NoWrapPreferredLanguages",
                    "ctx[+0xb1]": "culture matches NoWrapPreferredLanguages -> let the no-wrap pass shrink further before wrapping",
                },
            },
            "fit_vertical_alignment": {
                "confidence": "hypothesis",
                "layout_values": {"VAlign_Top": 0, "FitVerticalAlignment_default": 2},
                "notes": "Layout loader stores FitVerticalAlignment; Top (0) is the only observed override (1 widget).",
            },
        },
        "reference_vectors": reference_vectors(),
        "layout_scan": scan_layouts(),
        "open_questions": [
            "Reference vectors use synthetic linear metrics (width/height proportional to scale) to pin the grid and pass selection; real wrap/line-break shaping lives in Slate and is not reimplemented by this probe.",
            "Runtime parity is verified against the host text layout used by the port, not an original pixel capture.",
            "The caller-level application of out.scale/out.mode beyond the wrapper (0x144e91ad2..) needs a pixel capture for end-to-end verification.",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to original shipping exe")
    ap.add_argument("--write", action="store_true", help="write evidence JSON")
    ap.add_argument("--check", action="store_true", help="compare recomputed evidence with committed JSON")
    ap.add_argument("--skip-exe", action="store_true", help="skip exe verification (no original binary)")
    ap.add_argument("--exe-only", action="store_true", help="print exe verification block only")
    args = ap.parse_args()

    exe_path = None if args.skip_exe else Path(args.exe)
    if args.exe_only:
        if not exe_path or not exe_path.exists():
            print("exe not available")
            return 1
        exe = _verify_exe(exe_path)
        print(json.dumps(exe, indent=1))
        return 0

    evidence = build_evidence(exe_path)
    text = json.dumps(evidence, indent=1, sort_keys=False, ensure_ascii=False) + "\n"

    if args.write:
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {EVIDENCE.relative_to(REPO)} ({len(text)} bytes)")
    if args.check:
        if not EVIDENCE.exists():
            print(f"missing {EVIDENCE}")
            return 1
        committed = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        fresh = json.loads(text)
        if fresh.get("exe") is None:
            # No original binary available: compare everything except the exe block.
            committed = dict(committed)
            fresh = dict(fresh)
            committed.pop("exe", None)
            fresh.pop("exe", None)
        if committed != fresh:
            diffs = [
                k for k in sorted(set(committed) | set(fresh))
                if committed.get(k) != fresh.get(k)
            ]
            print(f"evidence drift in keys: {diffs}")
            return 1
        print(
            "fit_textblock evidence check OK: "
            f"{len(evidence['reference_vectors'])} vectors, "
            f"{evidence['layout_scan']['fit_textblock_count']} BCS_FitTextBlock widgets"
        )
    if not args.write and not args.check:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
