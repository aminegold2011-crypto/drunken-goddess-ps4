#!/usr/bin/env python3
"""Independent original-exe legacy-scan probe for fix10 (helper agent-19).

This probe re-derives, first-hand from the original shipping executable
(never committed; read from C:\\dgps4-cache\\original), the exact semantics of
the original save path builder `0x1461b1090` and the legacy save scan
`0x1461b0cf0`, and cross-checks two claims made by helper agent-46's probe
(`tools/rev/fix10_agent46_save_policy_probe.py`, report fix10-agent-46.md):

  agent-46 claim A: slot +0x208 "moves" each legacy `*.sav` into the active
                    root ("pure file move", filename-level move).
  agent-46 claim B: when moved_count > 0 the scan deletes the LEGACY
                    directory ("delete legacy dir").

The actual instructions prove the opposite on both points:

  1. Slot +0x208 of the platform file object vtable (0x1469670c8) is
     `0x14118f3c0`, a stream COPY: OpenRead(src) via slot +0xe8, OpenWrite(dst)
     via slot +0x110, size via +0x50, loop { read +0x20 / write +0x30 } in
     <=1 MiB (0x100000) chunks, returns `remaining == 0`. It never deletes or
     renames the source and calls no import directly (only alloc/free).
  2. The loop counter r13d at 0x1461b0fcd..0x1461b0fd3 is a FAILURE counter:
     `lea r13d,[rdi+1]; test al,al; cmovne r13d,edi` keeps the old value when
     the copy returned true and increments it when the copy returned false.
     `test r13d,r13d; jle 0x1461b1021` skips cleanup when there were zero
     failures; otherwise slot +0x1f8 (`0x141190710` = remove directory via
     slot +0x140 enumerate / +0x128 RemoveDirectoryW / +0x118 re-check) is
     called with rdx = the ACTIVE/NEW root (`[r12]`, the first argument of
     the scan, also used for the initial DirectoryExists at 0x1461b0d4b and
     CreateDirectoryTree at 0x1461b0e3f). The legacy root is never deleted.
  3. The scan always returns true (`0x1461b106d: mov al,1`), skips when the
     active root directory already exists, and skips when the legacy root
     does not exist. It performs no GVAS parse.

Structure of this probe:
  - A. PE/exe pin (size, sha256, image base) and section map.
  - B. GVAS loader `0x142890130` FileVersion policy (magic compare, only two
       signed lower-bound compares on the FileVersion slot, single xref).
  - C. Path builder `0x1461b1090` (env, 5-segment join, "%s.sav", 2-segment
       join, lazy-init guard globals, single scan call, result byte store).
  - D. Legacy scan `0x1461b0cf0` (existence gates, "*.sav" pattern, per-file
       join pair, copy arg order, failure counter polarity, rollback delete
       target = active root, always-true return, single xref, no loader call).
  - E. Vtable slot resolution (0x1469670c8) + callee proof for +0x208 copy,
       +0x1f8 delete-dir, +0x118 DirectoryExists (GetFileAttributesW),
       +0x128 RemoveDirectoryW.
  - F. UTF-16LE string literals and absence of a "DGRS" string in the exe.
  - G. Port state on the candidate tree (strict FileVersion==3, no tolerant
       policy API, PS4 BCS paths leave legacy_save_root empty, no legacy scan
       consumer, PS4 RuntimeEngine still on DGRS PersistenceService,
       kCurrentBcsSaveDataVersion cap).

Deterministic: `--emit` writes the evidence JSON, `--check` recomputes and
compares it with the committed JSON.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "dgps4.fix10.agent19.legacy_scan_probe.v1"
GENERATOR = "tools/rev/fix10_agent19_legacy_scan_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = Path("reports/evidence/fix10/agent19/original_legacy_scan_probe.json")
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

LOADER = 0x142890130
LOADER_END = 0x1428905B0
PATH_BUILDER = 0x1461B1090
PATH_BUILDER_END = 0x1461B1262
LEGACY_SCAN = 0x1461B0CF0
LEGACY_SCAN_END = 0x1461B107F
PLATFORM_VTABLE = 0x1469670C8

# Verified vtable slots of the platform file object (0x1469670c8).
VTABLE_SLOTS = {
    "+0x78": 0x141319680,
    "+0xe8": 0x141325370,
    "+0x110": 0x141325710,
    "+0x118": 0x1413190C0,
    "+0x128": 0x141318AF0,
    "+0x140": 0x141321BA0,
    "+0x1f8": 0x141190710,
    "+0x200": 0x1411906C0,
    "+0x208": 0x14118F3C0,
}

# UTF-16LE literals used by the path builder and legacy scan.
LITERALS = {
    "LOCALAPPDATA": (0x1474C7A78, "LOCALAPPDATA"),
    "dotdot": (0x146939DA8, ".."),
    "LocalLow": (0x1474C7AD0, "LocalLow"),
    "AllianceArts": (0x14793B368, "AllianceArts"),
    "PUKEY_GODDESS_SHOT_TRICK": (0x147936A30, "PUKEY_GODDESS_SHOT_TRICK"),
    "DrunkenGoddessReflux": (0x147E4D1E0, "DrunkenGoddessReflux"),
    "slot_fmt": (0x147E4D210, "%s.sav"),
    "sav_wildcard": (0x14705FAD0, "*.sav"),
}

# Lazy-init globals resolved from the path builder's RIP-relative operands.
GUARD_STATE = 0x148B37C88
CACHED_RESULT = 0x148B37C84


def load_deps():
    try:
        import capstone
        import pefile
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise SystemExit(
            "fix10_agent19_legacy_scan_probe requires capstone and pefile "
            f"({exc}); run: python -m pip install capstone pefile"
        )
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    return capstone, pefile, md


class Image:
    def __init__(self, path: Path, pefile, md):
        self.path = path
        self.data = path.read_bytes()
        self.pe = pefile.PE(str(path))
        self.md = md
        self.ib = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            lo = self.ib + s.VirtualAddress
            hi = lo + max(s.Misc_VirtualSize, s.SizeOfRawData)
            delta = s.PointerToRawData - lo
            self.sections.append((lo, hi, delta, name))
        self.iat = {}
        for entry in getattr(self.pe, "DIRECTORY_ENTRY_IMPORT", []):
            dll = entry.dll.decode("ascii", "replace")
            for imp in entry.imports:
                self.iat[imp.address] = (imp.name.decode("ascii", "replace") if imp.name else "?", dll)

    def va2off(self, va: int) -> int:
        for lo, hi, delta, _ in self.sections:
            if lo <= va < hi:
                off = va + delta
                if 0 <= off < len(self.data):
                    return off
        raise ValueError(f"VA {va:#x} not in any section")
    def read(self, va: int, n: int) -> bytes:
        off = self.va2off(va)
        return self.data[off:off + n]

    def section_of(self, va: int):
        for lo, hi, _delta, name in self.sections:
            if lo <= va < hi:
                return name
        return None

    def insns(self, va: int, end: int):
        from capstone.x86 import X86_OP_MEM, X86_REG_RIP

        out = []
        for ins in self.md.disasm(self.read(va, end - va), va):
            tgt = None
            for op in ins.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    tgt = ins.address + ins.size + op.mem.disp
            out.append(
                {
                    "va": ins.address,
                    "bytes": ins.bytes.hex(),
                    "mnem": ins.mnemonic,
                    "ops": ins.op_str,
                    "rip": tgt,
                }
            )
        return out

    def direct_calls(self, va: int, end: int):
        calls = []
        for ins in self.insns(va, end):
            if ins["mnem"] == "call" and ins["ops"].startswith("0x"):
                calls.append((ins["va"], int(ins["ops"], 16)))
        return calls

    def import_calls(self, va: int, end: int):
        hits = []
        for ins in self.insns(va, end):
            if ins["mnem"] in ("call", "jmp") and ins["rip"] in self.iat:
                hits.append((ins["va"], self.iat[ins["rip"]][0], self.iat[ins["rip"]][1]))
        return hits

    def xref_calls_to(self, target: int):
        """Scan .text for E8 rel32 calls whose target is `target`."""
        text = next(((lo, hi) for lo, hi, _d, n in self.sections if n == ".text"), None)
        if text is None:
            return []
        lo, hi = text
        start = self.va2off(lo)
        region = self.data[start:start + (hi - lo)]
        hits = []
        i = 0
        n = len(region)
        while True:
            j = region.find(b"\xe8", i)
            if j < 0 or j + 5 > n:
                break
            rel = int.from_bytes(region[j + 1:j + 5], "little", signed=True)
            va = lo + j
            if va + 5 + rel == target:
                hits.append(va)
            i = j + 1
        return hits


def hx(v):
    return hex(v) if isinstance(v, int) else v


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--emit", action="store_true", help="write evidence JSON to --out")
    ap.add_argument("--check", action="store_true", help="verify committed JSON equals fresh run")
    args = ap.parse_args(argv)

    capstone, pefile, md = load_deps()
    exe = args.exe
    if not exe.is_file():
        raise SystemExit(
            f"original exe not found at {exe}; run `python bin\\ps4-fetch.py ensure` first"
        )
    img = Image(exe, pefile, md)
    repo = args.repo.resolve()

    checks = []
    ev = {}

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # ------------------------------------------------------------------ A. exe pin
    raw = img.data
    sha = hashlib.sha256(raw).hexdigest()
    check("exe_sha256", sha == EXE_SHA256, {"sha256": sha, "expected": EXE_SHA256})
    check("exe_size", len(raw) == EXE_SIZE, {"size": len(raw), "expected": EXE_SIZE})
    check("image_base", img.ib == IMAGE_BASE, {"image_base": hx(img.ib)})
    ev["exe"] = {"size": len(raw), "sha256": sha, "image_base": hx(img.ib)}
    ev["sections"] = [
        {"name": name, "va": hx(lo), "size": hi - lo}
        for lo, hi, _delta, name in img.sections
    ]

    # ------------------------------------------------------------------ B. loader
    loader = img.insns(LOADER, LOADER_END)
    by_va = {i["va"]: i for i in loader}
    magic = by_va.get(0x142890283)
    check(
        "loader_magic_cmp",
        magic is not None
        and magic["bytes"] == "817c245047564153"
        and magic["ops"] == "dword ptr [rsp + 0x50], 0x53415647",
        {"va": "0x142890283", "bytes": magic["bytes"] if magic else None, "ops": magic["ops"] if magic else None},
    )
    fv3 = by_va.get(0x1428902F1)
    fv3_jl = by_va.get(0x1428902F6)
    check(
        "loader_fv_lt3",
        fv3 is not None
        and fv3["bytes"] == "837c245403"
        and fv3_jl is not None
        and fv3_jl["mnem"] == "jl"
        and fv3_jl["ops"] == "0x142890308",
        {"cmp": fv3["ops"] if fv3 else None, "jl": fv3_jl["ops"] if fv3_jl else None, "target": "0x142890308"},
    )
    fv2 = by_va.get(0x1428903AD)
    fv2_jl = by_va.get(0x1428903B2)
    check(
        "loader_fv_lt2",
        fv2 is not None
        and fv2["bytes"] == "837c245402"
        and fv2_jl is not None
        and fv2_jl["mnem"] == "jl"
        and fv2_jl["ops"] == "0x142890426",
        {"cmp": fv2["ops"] if fv2 else None, "jl": fv2_jl["ops"] if fv2_jl else None, "target": "0x142890426"},
    )
    fv_cmps = [
        i["va"] for i in loader
        if i["mnem"] == "cmp" and "[rsp + 0x54]" in i["ops"] and i["ops"].startswith("dword ptr")
    ]
    check(
        "loader_only_two_fv_cmps",
        fv_cmps == [0x1428902F1, 0x1428903AD],
        {"cmp_sites": [hx(v) for v in fv_cmps], "note": "both signed lower-bound compares; no ==3 / upper bound"},
    )
    loader_xrefs = img.xref_calls_to(LOADER)
    check(
        "loader_xref_single",
        loader_xrefs == [0x142877D0C],
        {"call_sites": [hx(v) for v in loader_xrefs]},
    )
    ev["loader"] = {
        "entry": hx(LOADER),
        "magic_cmp": {"va": "0x142890283", "imm": "0x53415647"},
        "fv_cmps": [
            {"va": "0x1428902f1", "cmp": "cmp dword ptr [rsp + 0x54], 3", "branch": "jl 0x142890308 (signed)"},
            {"va": "0x1428903ad", "cmp": "cmp dword ptr [rsp + 0x54], 2", "branch": "jl 0x142890426 (signed)"},
        ],
        "fv_cmp_sites": [hx(v) for v in fv_cmps],
        "call_sites": [hx(v) for v in loader_xrefs],
        "policy": "FileVersion >= 3 takes the v3 header path with no upper bound; no UE4/UE5 floor compare",
    }

    # ------------------------------------------------------------------ C. path builder
    builder = img.insns(PATH_BUILDER, PATH_BUILDER_END)
    bmap = {i["va"]: i for i in builder}

    env_call = bmap.get(0x1461B10C3)
    check(
        "builder_env_call",
        env_call is not None and env_call["ops"] == "0x14131acf0",
        {"va": "0x1461b10c3", "ops": env_call["ops"] if env_call else None},
    )
    seg_leas = []
    for va in (0x1461B10CC, 0x1461B10D3, 0x1461B10FC, 0x1461B1112, 0x1461B112A, 0x1461B113C):
        i = bmap.get(va)
        seg_leas.append({"va": hx(va), "rip": hx(i["rip"]) if i else None})
    expected_leas = [
        (0x1461B10CC, 0x147E4D1E0),  # DrunkenGoddessReflux (p2 holder / legacy segment)
        (0x1461B10D3, 0x146922A20),  # empty string fallback
        (0x1461B10FC, 0x146939DA8),  # ".."
        (0x1461B1112, 0x1474C7AD0),  # LocalLow
        (0x1461B112A, 0x14793B368),  # AllianceArts
        (0x1461B113C, 0x147936A30),  # PUKEY_GODDESS_SHOT_TRICK
    ]
    ok_leas = all(bmap.get(va) and bmap[va]["rip"] == tgt for va, tgt in expected_leas)
    check("builder_segment_lea_targets", ok_leas, {"leas": seg_leas})
    join5 = bmap.get(0x1461B114E)
    r8d5 = bmap.get(0x1461B1124)
    check(
        "builder_join5",
        join5 is not None
        and join5["ops"] == "0x1412c6290"
        and r8d5 is not None
        and r8d5["bytes"] == "41b805000000",
        {"call_va": "0x1461b114e", "r8d": bmap[0x1461B1124]["ops"] if r8d5 else None},
    )
    slotfmt = bmap.get(0x1461B1156)
    slotfmt_call = bmap.get(0x1461B1161)
    check(
        "builder_slot_format",
        slotfmt is not None
        and slotfmt["rip"] == 0x147E4D210
        and slotfmt_call is not None
        and slotfmt_call["ops"] == "0x1411756b0",
        {"lea_va": "0x1461b1156", "literal": hx(slotfmt["rip"]) if slotfmt else None, "call": slotfmt_call["ops"] if slotfmt_call else None},
    )
    join2 = bmap.get(0x1461B11A1)
    r8d2 = bmap.get(0x1461B1172)
    check(
        "builder_join2",
        join2 is not None
        and join2["ops"] == "0x1412c6290"
        and r8d2 is not None
        and r8d2["bytes"] == "41b802000000",
        {"call_va": "0x1461b11a1", "r8d": r8d2["ops"] if r8d2 else None},
    )
    guard_lock_lea = bmap.get(0x1461B1215)
    guard_lock_call = bmap.get(0x1461B121C)
    check(
        "builder_guard_lock_global",
        guard_lock_lea is not None
        and guard_lock_lea["rip"] == GUARD_STATE
        and guard_lock_call is not None
        and guard_lock_call["ops"] == "0x1467caa68",
        {"guard": hx(guard_lock_lea["rip"]) if guard_lock_lea else None, "lock_fn": guard_lock_call["ops"] if guard_lock_call else None},
    )
    guard_cmp = bmap.get(0x1461B1221)
    guard_jne = bmap.get(0x1461B1228)
    check(
        "builder_guard_state_cmp",
        guard_cmp is not None
        and guard_cmp["rip"] == GUARD_STATE
        and guard_cmp["ops"] == "dword ptr [rip + 0x2986a60], -1"
        and guard_jne is not None
        and guard_jne["mnem"] == "jne",
        {"cmp_va": "0x1461b1221", "target": hx(guard_cmp["rip"]) if guard_cmp else None},
    )
    scan_call = bmap.get(0x1461B1246)
    check(
        "builder_scan_call",
        scan_call is not None and scan_call["ops"] == "0x1461b0cf0",
        {"va": "0x1461b1246", "ops": scan_call["ops"] if scan_call else None},
    )
    arg_leas = [bmap.get(va) for va in (0x1461B122A, 0x1461B1236, 0x1461B123E)]
    arg_ok = (
        arg_leas[0] is not None and arg_leas[0]["ops"] == "rax, [rbp - 0x61]"
        and arg_leas[1] is not None and arg_leas[1]["ops"] == "rax, [rbp - 0x51]"
        and arg_leas[2] is not None and arg_leas[2]["ops"] == "rax, [rbp - 0x41]"
    )
    check(
        "builder_scan_args_newroot_first",
        arg_ok,
        {
            "arg0": "&[rbp-0x61] active/new root (filled by join5 at 0x1461b114e)",
            "arg1": "&[rbp-0x51] LOCALAPPDATA (filled by env call at 0x1461b10c3)",
            "arg2": "&[rbp-0x41] DrunkenGoddessReflux literal holder (0x147e4d1e0)",
        },
    )
    res_store = bmap.get(0x1461B1252)
    check(
        "builder_store_cached_result",
        res_store is not None and res_store["rip"] == CACHED_RESULT and res_store["mnem"] == "mov",
        {"va": "0x1461b1252", "target": hx(res_store["rip"]) if res_store else None, "bytes": res_store["bytes"] if res_store else None},
    )
    ev["path_builder"] = {
        "entry": hx(PATH_BUILDER),
        "env_getter": "0x14131acf0",
        "join_fn": "0x1412c6290",
        "join5_call": "0x1461b114e",
        "slot_format": "0x1411756b0 at 0x1461b1161 with rdx=0x147e4d210 (%s.sav)",
        "join2_call": "0x1461b11a1",
        "guard_state_global": hx(GUARD_STATE),
        "cached_result_global": hx(CACHED_RESULT),
        "scan_call": "0x1461b1246 -> 0x1461b0cf0",
        "scan_args": [
            {"slot": "[rbp-0x79]", "points_to": "&[rbp-0x61] active/new root FString"},
            {"slot": "[rbp-0x71]", "points_to": "&[rbp-0x51] LOCALAPPDATA FString"},
            {"slot": "[rbp-0x69]", "points_to": "&[rbp-0x41] DrunkenGoddessReflux FString"},
        ],
        "result": "scan returns bool (always true); stored to byte [0x148b37c84]; guard state [0x148b37c88] compared to -1",
    }

    # ------------------------------------------------------------------ D. legacy scan
    scan = img.insns(LEGACY_SCAN, LEGACY_SCAN_END)
    smap = {i["va"]: i for i in scan}

    def expect_seq(cid, items, extra=None):
        """items: list of (va, expected_bytes_or_None, expected_mnem, ops_substring_or_None)."""
        results = []
        ok = True
        for va, raw_hex, mnem, ops_sub in items:
            ins = smap.get(va)
            good = ins is not None
            if good and raw_hex is not None:
                good = ins["bytes"] == raw_hex
            if good and mnem is not None:
                good = ins["mnem"] == mnem
            if good and ops_sub is not None:
                good = ops_sub in ins["ops"]
            ok = ok and good
            results.append(
                {
                    "va": hx(va),
                    "ok": good,
                    "found": None if ins is None else f"{ins['mnem']} {ins['ops']}",
                }
            )
        detail = {"items": results}
        if extra:
            detail.update(extra)
        return check(cid, ok, detail)

    # D1: early-exit gates.
    expect_seq(
        "scan_active_root_exists_gate",
        [
            (0x1461B0D2F, None, "mov", "rax, qword ptr [rdx + 0x118]"),
            (0x1461B0D4B, "ffd0", "call", "rax"),
            (0x1461B0D4D, "84c0", "test", "al, al"),
            (0x1461B0D4F, "0f8518030000", "jne", "0x1461b106d"),
        ],
        {"meaning": "if active/new root directory already exists -> jump to return (no scan)"},
    )
    expect_seq(
        "scan_legacy_root_join5",
        [
            (0x1461B0DDE, "41b805000000", "mov", "r8d, 5"),
            (0x1461B0DF0, "e89b5411fb", "call", "0x1412c6290"),
            (0x1461B0E08, None, "call", "qword ptr [rax + 0x118]"),
            (0x1461B0E0E, "84c0", "test", "al, al"),
            (0x1461B0E10, "0f8438020000", "je", "0x1461b104e"),
        ],
        {"meaning": "legacy root = LOCALAPPDATA + .. + LocalLow + AllianceArts + DrunkenGoddessReflux; missing -> return"},
    )
    # The legacy scan flag literals.
    leg_leas = []
    for va in (0x1461B0D95, 0x1461B0DA0, 0x1461B0DAB):
        i = smap.get(va)
        leg_leas.append((va, i["rip"] if i else None))
    check(
        "scan_legacy_segment_literals",
        leg_leas == [(0x1461B0D95, 0x146939DA8), (0x1461B0DA0, 0x1474C7AD0), (0x1461B0DAB, 0x14793B368)],
        {"leas": [{"va": hx(v), "rip": hx(t)} for v, t in leg_leas]},
    )
    expect_seq(
        "scan_create_tree_gate",
        [
            (0x1461B0E24, None, "mov", "r8, qword ptr [rax + 0x200]"),
            (0x1461B0E3F, "41ffd0", "call", "r8"),
            (0x1461B0E42, "84c0", "test", "al, al"),
            (0x1461B0E44, "0f84fc010000", "je", "0x1461b1046"),
        ],
        {"meaning": "CreateDirectoryTree(active root); failure -> cleanup (no delete call)"},
    )
    expect_seq(
        "scan_wildcard_pattern_join",
        [
            (0x1461B0E74, None, "lea", "rax, [rip + 0xeaec55]"),
            (0x1461B0E7B, None, "mov", "qword ptr [rbp - 0x70], rax"),
            (0x1461B0E64, "c7459805000000", "mov", "dword ptr [rbp - 0x68], 5"),
            (0x1461B0EA5, "e8e65311fb", "call", "0x1412c6290"),
            (0x1461B0EC7, "ffd3", "call", "rbx"),
        ],
        {"pattern_literal": "0x14705fad0", "meaning": "legacy_root + '*.sav' -> FindFiles(vtable+0x78 of IFileManager 0x1411b0700)"},
    )
    expect_seq(
        "scan_loop_join_pair",
        [
            (0x1461B0F4C, "e83f5311fb", "call", "0x1412c6290"),
            (0x1461B0F95, "e8f65211fb", "call", "0x1412c6290"),
        ],
        {"meaning": "join2(active_root, filename) -> [rsp+0x50]; join2(filesystem_legacy_root, filename) -> [rbp-0x80]"},
    )
    expect_seq(
        "scan_copy_call_and_arg_order",
        [
            (0x1461B0F9A, None, "cmp", "dword ptr [rbp - 0x78], r13d"),
            (0x1461B0FA1, None, "mov", "rax, qword ptr [r14]"),
            (0x1461B0FA7, None, "cmovne", "r8, qword ptr [rbp - 0x80]"),
            (0x1461B0FAF, None, "cmp", "dword ptr [rsp + 0x58], r13d"),
            (0x1461B0FB4, "44886c2420", "mov", "byte ptr [rsp + 0x20], r13b"),
            (0x1461B0FB9, None, "cmovne", "rdx, qword ptr [rsp + 0x50]"),
            (0x1461B0FBF, "4533c9", "xor", "r9d, r9d"),
            (0x1461B0FC2, "ff9008020000", "call", "qword ptr [rax + 0x208]"),
        ],
        {"meaning": "rcx=platform file object, rdx=active/new path (dst), r8=legacy path (src), r9b=0, stack byte=0"},
    )
    expect_seq(
        "scan_failure_counter_polarity",
        [
            (0x1461B0FCD, "448d6f01", "lea", "r13d, [rdi + 1]"),
            (0x1461B0FD1, "84c0", "test", "al, al"),
            (0x1461B0FD3, "440f45ef", "cmovne", "r13d, edi"),
            (0x1461B0FFC, "4585ed", "test", "r13d, r13d"),
            (0x1461B0FFF, "7e20", "jle", "0x1461b1021"),
        ],
        {"meaning": "r13d counts copy FAILURES: success (al=1) keeps old value; false increments; zero failures skips cleanup"},
    )
    expect_seq(
        "scan_failure_deletes_active_root",
        [
            (0x1461B1001, "498b06", "mov", "rax, qword ptr [r14]"),
            (0x1461B1004, "4c8b80f8010000", "mov", "r8, qword ptr [rax + 0x1f8]"),
            (0x1461B100B, "498b0424", "mov", "rax, qword ptr [r12]"),
            (0x1461B100F, "83780800", "cmp", "dword ptr [rax + 8], 0"),
            (0x1461B1015, "4c8b38", "mov", "r15, qword ptr [rax]"),
            (0x1461B1018, "498bd7", "mov", "rdx, r15"),
            (0x1461B101B, "498bce", "mov", "rcx, r14"),
            (0x1461B101E, "41ffd0", "call", "r8"),
        ],
        {"meaning": "on any copy failure delete directory rdx = [r12] string = first arg = active/NEW root (same [r12] used at 0x1461b0d36 and 0x1461b0e2b)"},
    )
    expect_seq(
        "scan_always_returns_true",
        [
            (0x1461B106D, "b001", "mov", "al, 1"),
            (0x1461B106F, None, "mov", "rcx, qword ptr [rbp - 0x10]"),
            (0x1461B1076, None, "call", "0x1467ca450"),
        ],
        {"meaning": "every exit path converges on 0x1461b106d mov al,1"},
    )
    # Verify r12 = first scan arg and [r12] is the active root at entry.
    entry_uses = []
    for va in (0x1461B0D12, 0x1461B0D36, 0x1461B0E2B, 0x1461B0F51, 0x1461B100B):
        i = smap.get(va)
        entry_uses.append({"va": hx(va), "ins": None if i is None else f"{i['mnem']} {i['ops']}"})
    r12_ok = (
        smap.get(0x1461B0D12) is not None and smap[0x1461B0D12]["ops"] == "r12, rcx"
        and smap.get(0x1461B0D36) is not None and smap[0x1461B0D36]["ops"] == "rdx, qword ptr [r12]"
        and smap.get(0x1461B0E2B) is not None and smap[0x1461B0E2B]["ops"] == "rax, qword ptr [r12]"
        and smap.get(0x1461B0F51) is not None and smap[0x1461B0F51]["ops"] == "rcx, qword ptr [r12]"
        and smap.get(0x1461B100B) is not None and smap[0x1461B100B]["ops"] == "rax, qword ptr [r12]"
    )
    check(
        "scan_r12_is_first_arg_active_root",
        r12_ok,
        {"r12 = rcx (arg0) at 0x1461b0d12; [r12] used for exists/create_tree/join/delete": entry_uses},
    )
    scan_xrefs = img.xref_calls_to(LEGACY_SCAN)
    check("scan_xref_single", scan_xrefs == [0x1461B1246], {"call_sites": [hx(v) for v in scan_xrefs]})
    scan_calls = img.direct_calls(LEGACY_SCAN, LEGACY_SCAN_END)
    scan_call_targets = sorted({t for _va, t in scan_calls})
    expected_scan_calls = sorted(
        {
            0x1411C4810, 0x1411C81B0, 0x1412C6290, 0x1411B0700, 0x1411C4430,
            0x141159940, 0x1467CA450, 0x1467D65FB,
        }
    )
    check(
        "scan_direct_calls_no_loader",
        scan_call_targets == expected_scan_calls and LOADER not in scan_call_targets,
        {"targets": [hx(t) for t in scan_call_targets]},
    )
    check(
        "scan_no_gvas_parse",
        LOADER not in scan_call_targets and not any(t in (0x142890130, 0x1428905B0) for t in scan_call_targets),
        {"note": "no call to GVAS loader 0x142890130 or LoadGameFromSlot helper 0x1428905b0; filename-level copy only"},
    )

    ev["legacy_scan"] = {
        "entry": hx(LEGACY_SCAN),
        "call_sites": [hx(v) for v in scan_xrefs],
        "direct_call_targets": [hx(t) for t in scan_call_targets],
        "semantics": {
            "active_root_exists": "returns true immediately (0x1461b0d4f jne 0x1461b106d)",
            "legacy_root_missing": "returns true (0x1461b0e10 je 0x1461b104e)",
            "create_tree_failure": "cleanup, returns true (0x1461b0e44 je 0x1461b1046)",
            "per_file_action": "copy legacy_root/<name> (src r8) -> active_root/<name> (dst rdx) via vtable slot +0x208; returns true only if all bytes written",
            "failure_counter": "r13d incremented when copy returns false (0x1461b0fcd..0x1461b0fd3)",
            "on_any_failure": "delete ACTIVE root directory via slot +0x1f8 (rdx=[r12] active root) at 0x1461b101e; legacy root untouched",
            "on_success": "legacy directory and files are left in place; only the copied files exist in active root",
            "return_value": "always true (0x1461b106d mov al,1)",
            "corrects_agent46": [
                "agent-46 'moves it via +0x208' is wrong: +0x208 is 0x14118f3c0 stream copy (OpenRead/OpenWrite/chunk copy), source left in place",
                "agent-46 'when moved_count > 0 calls +0x1f8 (delete legacy dir)' is wrong: counter is failures (success keeps old value, failure increments) and +0x1f8 is called with the ACTIVE/new root to roll back partial copies",
            ],
        },
    }

    # ------------------------------------------------------------------ E. vtable + callees
    slots = {}
    for name, expected in VTABLE_SLOTS.items():
        off = int(name, 16)
        actual = int.from_bytes(img.read(PLATFORM_VTABLE + off, 8), "little")
        slots[name] = {"expected": hx(expected), "actual": hx(actual), "ok": actual == expected}
    check(
        "platform_vtable_slots",
        all(v["ok"] for v in slots.values()),
        {"vtable": hx(PLATFORM_VTABLE), "slots": slots},
    )

    # E1: +0x208 copy function 0x14118f3c0.
    copy = img.insns(0x14118F3C0, 0x14118F52A)
    cmap = {i["va"]: i for i in copy}
    copy_seq = [
        (0x14118F3DF, "ff90e8000000", "call", "qword ptr [rax + 0xe8]"),
        (0x14118F422, "ff9010010000", "call", "qword ptr [rax + 0x110]"),
        (0x14118F472, "ff5050", "call", "qword ptr [rax + 0x50]"),
        (0x14118F483, "b800001000", "mov", "eax, 0x100000"),
        (0x14118F48B, "483bf0", "cmp", "rsi, rax"),
        (0x14118F48E, "4c0f4ff8", "cmovg", "r15, rax"),
        (0x14118F4BA, "41ffd1", "call", "r9"),
        (0x14118F4CD, "ff5030", "call", "qword ptr [rax + 0x30]"),
        (0x14118F4E4, "400f94c6", "sete", "sil"),
        (0x14118F51E, "400fb6c6", "movzx", "eax, sil"),
    ]
    copy_ok = True
    copy_items = []
    for va, raw_hex, mnem, ops_sub in copy_seq:
        i = cmap.get(va)
        good = i is not None and i["bytes"] == raw_hex and i["mnem"] == mnem and ops_sub in i["ops"]
        copy_ok = copy_ok and good
        copy_items.append({"va": hx(va), "ok": good, "found": None if i is None else f"{i['mnem']} {i['ops']}"})
    copy_calls = img.direct_calls(0x14118F3C0, 0x14118F52A)
    copy_call_targets = sorted({t for _va, t in copy_calls})
    check(
        "copy_fn_0x14118f3c0",
        copy_ok and copy_call_targets == [0x1411C4430, 0x1411CDB90] and not img.import_calls(0x14118F3C0, 0x14118F52A),
        {
            "sequence": copy_items,
            "direct_call_targets": [hx(t) for t in copy_call_targets],
            "import_calls": img.import_calls(0x14118F3C0, 0x14118F52A),
            "meaning": "OpenRead(src,+0xe8) -> OpenWrite(dst,+0x110) -> loop read(+0x20)/write(+0x30) <=1MiB -> returns remaining==0; no delete/rename",
        },
    )

    # E2: +0x1f8 delete-directory function 0x141190710.
    deldir = img.insns(0x141190710, 0x1411907A0)
    dmap = {i["va"]: i for i in deldir}
    del_seq = [
        (0x141190746, "ff9040010000", "call", "qword ptr [rax + 0x140]"),
        (0x141190757, "ff9028010000", "call", "qword ptr [rax + 0x128]"),
        (0x14119077A, "ff9018010000", "call", "qword ptr [rax + 0x118]"),
    ]
    del_ok = True
    del_items = []
    for va, raw_hex, mnem, ops_sub in del_seq:
        i = dmap.get(va)
        good = i is not None and i["bytes"] == raw_hex and i["mnem"] == mnem and ops_sub in i["ops"]
        del_ok = del_ok and good
        del_items.append({"va": hx(va), "ok": good, "found": None if i is None else f"{i['mnem']} {i['ops']}"})
    del_calls = sorted({t for _va, t in img.direct_calls(0x141190710, 0x1411907A0)})
    check(
        "delete_dir_fn_0x141190710",
        del_ok
        and del_calls == [0x14131C5A0, 0x141329320]
        and not img.import_calls(0x141190710, 0x1411907A0),
        {
            "sequence": del_items,
            "direct_call_targets": [hx(t) for t in del_calls],
            "meaning": "enumerate dir (+0x140), RemoveDirectoryW (+0x128), re-check DirectoryExists (+0x118); direct calls are last-error/sleep helpers only",
        },
    )

    # E3: import proofs for +0x118 exists and +0x128 RemoveDirectoryW.
    exists_imps = img.import_calls(0x1413190C0, 0x141319400)
    rm_imps = img.import_calls(0x141318AF0, 0x141318C30)
    check(
        "exists_fn_uses_getfileattributesw",
        any(name == "GetFileAttributesW" for _va, name, _dll in exists_imps),
        {"imports": [{"va": hx(va), "name": name} for va, name, _dll in exists_imps]},
    )
    check(
        "remove_dir_fn_uses_removedirectoryw",
        [name for _va, name, _dll in rm_imps if name == "RemoveDirectoryW"] == ["RemoveDirectoryW"],
        {"imports": [{"va": hx(va), "name": name} for va, name, _dll in rm_imps]},
    )
    ev["vtable"] = {
        "vtable": hx(PLATFORM_VTABLE),
        "slots": slots,
        "slot_0x208_copy_fn": {
            "fn": "0x14118f3c0",
            "sequence": copy_items,
            "direct_call_targets": [hx(t) for t in copy_call_targets],
            "verdict": "stream copy (not move/rename/delete)",
        },
        "slot_0x1f8_delete_dir_fn": {
            "fn": "0x141190710",
            "sequence": del_items,
            "verdict": "recursive directory delete (used on ACTIVE root on copy failure)",
        },
    }

    # ------------------------------------------------------------------ F. strings
    lit_results = {}
    literals_ok = True
    for name, (va, expected) in LITERALS.items():
        raw_lit = img.read(va, (len(expected) + 2) * 2)
        text = raw_lit.decode("utf-16-le", "replace")
        ok = text.startswith(expected + "\x00") or text == expected
        literals_ok = literals_ok and ok
        lit_results[name] = {"va": hx(va), "expected": expected, "ok": ok}
    check("string_literals_utf16", literals_ok, {"literals": lit_results})
    dgrs_ascii = raw.count(b"DGRS")
    dgrs_utf16 = raw.count("DGRS".encode("utf-16-le"))
    check(
        "no_dgrs_string_in_exe",
        dgrs_ascii == 0 and dgrs_utf16 == 0,
        {"ascii_occurrences": dgrs_ascii, "utf16le_occurrences": dgrs_utf16},
    )
    ev["strings"] = {"literals": lit_results, "dgrs_ascii": dgrs_ascii, "dgrs_utf16le": dgrs_utf16}

    # ------------------------------------------------------------------ G. port state (candidate tree)
    port = {}

    def read_text(rel):
        p = repo / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    def file_sha(rel):
        p = repo / rel
        return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None

    gvas_cpp = read_text("src/save/src/gvas.cpp")
    gvas_hpp = read_text("src/save/include/dg/save/gvas.hpp")
    port["gvas_cpp_strict_eq3"] = "doc.header.file_version != kGvasFileVersion" in gvas_cpp
    port["gvas_cpp_line"] = next(
        (i + 1 for i, ln in enumerate(gvas_cpp.splitlines()) if "doc.header.file_version != kGvasFileVersion" in ln),
        None,
    )
    port["gvas_hpp_tolerant_api"] = bool(any(k in gvas_hpp for k in ("LoadPolicy", "Tolerant", "tolerant", "kGvasMinFileVersion")))
    check(
        "port_gvas_strict_file_version_eq3",
        port["gvas_cpp_strict_eq3"] and not port["gvas_hpp_tolerant_api"],
        {
            "file": "src/save/src/gvas.cpp",
            "line": port["gvas_cpp_line"],
            "sha256": file_sha("src/save/src/gvas.cpp"),
            "hpp_tolerant_api": port["gvas_hpp_tolerant_api"],
            "note": "original accepts FileVersion >= 3 (no upper bound/equality)",
        },
    )

    bcs_paths_cpp = read_text("src/save/src/bcs_paths.cpp")
    ps4_fn_start = bcs_paths_cpp.find("BcsPaths bcs_paths_for_ps4(")
    ps4_fn_body = bcs_paths_cpp[ps4_fn_start:] if ps4_fn_start >= 0 else ""
    host_legacy_line = next(
        (i + 1 for i, ln in enumerate(bcs_paths_cpp.splitlines()) if "paths.legacy_save_root = local" in ln),
        None,
    )
    port["bcs_paths_host_legacy_line"] = host_legacy_line
    port["bcs_paths_ps4_sets_legacy_root"] = "legacy_save_root" in ps4_fn_body
    check(
        "port_bcs_ps4_legacy_root_empty",
        host_legacy_line is not None and not port["bcs_paths_ps4_sets_legacy_root"],
        {
            "file": "src/save/src/bcs_paths.cpp",
            "host_legacy_line": host_legacy_line,
            "ps4_sets_legacy_root": port["bcs_paths_ps4_sets_legacy_root"],
            "sha256": file_sha("src/save/src/bcs_paths.cpp"),
        },
    )

    # Search src/ (production code only, excluding tests) for a BCS legacy-scan
    # consumer. DGRS persistence helpers `legacy_save_root_for` /
    # `default_legacy_save_root` are a different (legacy DGRS root) symbol and
    # are excluded by the word-boundary regex.
    import re as _re

    bcs_legacy_re = _re.compile(
        r"(?<![A-Za-z0-9_])legacy_save_root(?![A-Za-z0-9_])|bcs_paths_for_ps4|legacy_scan|LegacyScan|MigrateLegacy"
    )
    legacy_scan_consumers = []
    for p in sorted((repo / "src").rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"):
            continue
        rel = p.relative_to(repo).as_posix()
        if "/tests/" in rel or rel.endswith("_test.cpp"):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for m in bcs_legacy_re.finditer(txt):
            legacy_scan_consumers.append({"file": rel, "needle": m.group(0)})
    definitions = ("src/save/src/bcs_paths.cpp", "src/save/include/dg/save/bcs_paths.hpp")
    consumer_files = sorted({c["file"] for c in legacy_scan_consumers if c["file"] not in definitions})
    port["legacy_scan_consumer_files"] = consumer_files
    port["all_bcs_legacy_symbol_refs"] = legacy_scan_consumers
    port["bcs_legacy_symbol_files"] = sorted({c["file"] for c in legacy_scan_consumers})
    check(
        "port_no_legacy_scan_consumer_or_ps4_caller",
        consumer_files == [],
        {
            "consumer_files": consumer_files,
            "bcs_legacy_symbol_files": port["bcs_legacy_symbol_files"],
            "note": "no production caller of bcs_paths_for_ps4/legacy_save_root outside the definition files; no *.sav legacy scan implementation",
        },
    )

    runtime_engine = read_text("src/ps4_app/runtime_engine.cpp")
    port["ps4_runtime_uses_persistence_service"] = "PersistenceService" in runtime_engine
    port["ps4_runtime_mentions_bcs"] = any(
        k in runtime_engine for k in ("BcsSave", "bcs_save", "BcsPaths", "bcs_paths", "GameData.sav")
    )
    check(
        "port_ps4_runtime_on_legacy_dgrs",
        port["ps4_runtime_uses_persistence_service"] and not port["ps4_runtime_mentions_bcs"],
        {
            "file": "src/ps4_app/runtime_engine.cpp",
            "sha256": file_sha("src/ps4_app/runtime_engine.cpp"),
            "uses_persistence_service": port["ps4_runtime_uses_persistence_service"],
            "mentions_bcs": port["ps4_runtime_mentions_bcs"],
        },
    )

    bcs_save_hpp = read_text("src/save/include/dg/save/bcs_save.hpp")
    bcs_save_cpp = read_text("src/save/src/bcs_save.cpp")
    bcs_runtime_cpp = read_text("src/runtime/bcs_runtime.cpp")
    cap_line = next(
        (i + 1 for i, ln in enumerate(bcs_save_hpp.splitlines()) if "kCurrentBcsSaveDataVersion" in ln),
        None,
    )
    guards = [
        {"file": "src/save/src/bcs_save.cpp", "line": i + 1}
        for i, ln in enumerate(bcs_save_cpp.splitlines())
        if "> kCurrentBcsSaveDataVersion" in ln
    ] + [
        {"file": "src/runtime/bcs_runtime.cpp", "line": i + 1}
        for i, ln in enumerate(bcs_runtime_cpp.splitlines())
        if "> ds::kCurrentBcsSaveDataVersion" in ln or "> kCurrentBcsSaveDataVersion" in ln
    ]
    port["kCurrentBcsSaveDataVersion_line"] = cap_line
    port["savedataversion_upper_bound_guards"] = guards
    check(
        "port_bcs_savedataversion_cap",
        "kCurrentBcsSaveDataVersion = 3" in bcs_save_hpp and len(guards) >= 3,
        {
            "header_line": cap_line,
            "guards": guards,
            "note": "port rejects SaveDataVersion > 3; live original GameData.sav capture (agent-39 par06) stores SaveDataVersion=19",
        },
    )
    ev["port_state"] = port
    ev["port_files_sha256"] = {
        rel: file_sha(rel)
        for rel in (
            "src/save/src/gvas.cpp",
            "src/save/include/dg/save/gvas.hpp",
            "src/save/src/bcs_paths.cpp",
            "src/save/src/bcs_save.cpp",
            "src/save/include/dg/save/bcs_save.hpp",
            "src/ps4_app/runtime_engine.cpp",
            "src/runtime/bcs_runtime.cpp",
        )
    }
    ev["candidate_base_hint"] = "origin/agent-2/p95 a520f1f1"

    # ------------------------------------------------------------------ result
    passed = sum(1 for c in checks if c["ok"])
    result = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": ev["exe"],
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": len(checks) - passed,
        "checks": checks,
        "evidence": ev,
    }

    for c in checks:
        mark = "PASS" if c["ok"] else "FAIL"
        print(f"[{mark}] {c['id']}")
    print(f"fix10 agent19 legacy-scan probe: {passed}/{len(checks)} checks passed")

    if args.emit:
        out = args.out if args.out.is_absolute() else (repo / args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"evidence written: {out}")
    if args.check:
        out = args.out if args.out.is_absolute() else (repo / args.out)
        if not out.is_file():
            raise SystemExit(f"evidence check FAILED: missing {out}")
        committed = json.loads(out.read_text(encoding="utf-8"))
        if committed != json.loads(json.dumps(result)):
            raise SystemExit(
                f"evidence check FAILED: {out} differs from fresh run (re-run with --emit after reviewing the diff)"
            )
        print(f"evidence check OK: {out}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
