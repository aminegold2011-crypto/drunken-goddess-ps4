#!/usr/bin/env python3
"""Independent original-exe save-policy probe for fix10 (helper agent-46).

Re-verifies, first-hand from the original shipping executable (never committed;
read from C:\\dgps4-cache\\original), the two P07-D policy facts that fix10 must
match on the PS4 persistence path:

1. GVAS loader core `0x142890130`: FileVersion has **no upper bound** and no
   equality check against 3.  Only two comparisons on the FileVersion stack
   slot exist: `cmp [rsp+0x54], 3; jl legacy` (signed) and
   `cmp [rsp+0x54], 2; jl skip_custom_versions`.  FileVersion >= 3 therefore
   takes the v3 header layout with no further version test.  The loader also
   has no package-version floor (no 522/1018 compare); the UE4/UE5 pair and
   engine version are forwarded straight to archive vtable calls +0x100 /
   +0x110.  FileVersion < 3 takes a *distinct legacy branch* that reads ONE i32
   package version mapped through 0x141309eb0 (it is not an immediate
   "reject" in the loader itself; p73's live probe31 observed a crafted
   FileVersion=2 file rejected).

2. Active save path builder `0x1461b1090` and legacy scan `0x1461b0cf0`:
   - builder reads %LOCALAPPDATA%, joins "..", "LocalLow", "AllianceArts",
     "PUKEY_GODDESS_SHOT_TRICK", formats "%s.sav" with the slot, and calls the
     legacy scan once at `0x1461b1246` behind a lazy-init lock guard;
   - legacy scan = `%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux`
     (string literal 0x147e4d1e0 + "*.sav" 0x14705fad0) -> when the active save
     directory does NOT exist and the legacy directory DOES exist it enumerates
     `*.sav` and moves each file into the active root.  It is a filename-level
     move (no GVAS magic/version parsing in the function).

Finally the probe records the pin of the *port* behavior on the fixed candidate
base (Python strict vs tolerant codec on the FileVersion=4 fixture, C++ source
policy, PS4 path builder and legacy-scan wiring) so the original-vs-port delta
is explicit and re-checkable after the fix.

The probe is deterministic: `--emit` writes the committed evidence JSON and
`--check` verifies the on-disk JSON matches a fresh run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix10.agent46.original_save_policy_probe.v1"
GENERATOR = "tools/rev/fix10_agent46_save_policy_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = Path("reports/evidence/fix10/agent46/original_save_policy_probe.json")
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

LOADER = 0x142890130
PATH_BUILDER = 0x1461B1090
LEGACY_SCAN = 0x1461B0CF0

# UTF-16LE literals (resolved through RIP-relative LEA targets).
LITERALS = {
    "LOCALAPPDATA": 0x1474C7A78,
    "dotdot": 0x146939DA8,
    "LocalLow": 0x1474C7AD0,
    "AllianceArts": 0x14793B368,
    "PUKEY_GODDESS_SHOT_TRICK": 0x147936A30,
    "DrunkenGoddessReflux": 0x147E4D1E0,
    "slot_fmt": 0x147E4D210,
    "sav_wildcard": 0x14705FAD0,
}


def _load():
    try:
        import capstone  # noqa: F401
        import pefile
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise SystemExit(
            "fix10_agent46_save_policy_probe requires capstone and pefile "
            f"({exc}); pip install capstone pefile"
        )
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    return pefile, md


def _disasm(md, read_va, va, size, stop_at_ret=False):
    out = []
    for ins in md.disasm(read_va(va, size), va):
        out.append(ins)
        if stop_at_ret and ins.mnemonic in ("ret", "int3"):
            break
    return out


def _hexbytes(read_va, va, n):
    return read_va(va, n).hex()


def _rel_call_target(ins):
    if ins.mnemonic != "call":
        return None
    op = ins.op_str.strip()
    if op.startswith("0x"):
        return int(op, 16)
    return None


def _find_ins(insns, va):
    for ins in insns:
        if ins.address == va:
            return ins
    return None


def _raw_call_sites(text_data, text_va, target):
    hits = []
    pos = 0
    n = len(text_data)
    while True:
        i = text_data.find(b"\xe8", pos)
        if i < 0 or i + 5 > n:
            break
        rel = struct.unpack_from("<i", text_data, i + 1)[0]
        addr = text_va + i
        if (addr + 5 + rel) & 0xFFFFFFFFFFFFFFFF == target:
            hits.append(addr)
        pos = i + 1
    return hits


def _read_utf16(read_va, va, max_units=64):
    raw = read_va(va, max_units * 2)
    chars = []
    for i in range(0, len(raw) - 1, 2):
        unit = raw[i] | (raw[i + 1] << 8)
        if unit == 0:
            break
        chars.append(chr(unit))
    return "".join(chars)


def build_evidence(exe_path: Path, repo_root: Path):
    pefile, md = _load()
    raw = exe_path.read_bytes()
    exe_sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(str(exe_path), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    if base != IMAGE_BASE:
        raise SystemExit(f"unexpected image base {base:#x}")

    def read_va(va, n):
        return pe.get_data(va - base, n)

    checks = []

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    # ---------------------------------------------------------------- identity
    check(
        "exe.size",
        len(raw) == EXE_SIZE,
        f"size={len(raw)} expected={EXE_SIZE}",
    )
    check(
        "exe.sha256",
        exe_sha == EXE_SHA256,
        f"sha256={exe_sha} expected={EXE_SHA256}",
    )

    # ------------------------------------------------------- strings/literals
    literal_text = {}
    for name, va in LITERALS.items():
        text = _read_utf16(read_va, va)
        literal_text[name] = {"va": f"0x{va:x}", "utf16": text}
        expected = {
            "LOCALAPPDATA": "LOCALAPPDATA",
            "dotdot": "..",
            "LocalLow": "LocalLow",
            "AllianceArts": "AllianceArts",
            "PUKEY_GODDESS_SHOT_TRICK": "PUKEY_GODDESS_SHOT_TRICK",
            "DrunkenGoddessReflux": "DrunkenGoddessReflux",
            "slot_fmt": "%s.sav",
            "sav_wildcard": "*.sav",
        }[name]
        check(
            f"string.{name}",
            text == expected,
            f"va=0x{va:x} utf16={text!r} expected={expected!r}",
        )

    # ------------------------------------------------------------ loader core
    loader = _disasm(md, read_va, LOADER, 0x480)
    # Trim at the epilogue ret (0x1428905a1) and ignore trailing padding.
    loader = [i for i in loader if i.address < 0x1428905B0]

    ins = _find_ins(loader, 0x142890283)
    check(
        "loader.magic_cmp",
        ins is not None and ins.bytes.hex() == "817c245047564153" and ins.op_str == "dword ptr [rsp + 0x50], 0x53415647",
        f"0x142890283 bytes={_hexbytes(read_va, 0x142890283, 7)} -> GVAS cmp",
    )
    je_magic = _find_ins(loader, 0x14289028b)
    check(
        "loader.magic_je",
        je_magic is not None and je_magic.mnemonic == "je" and je_magic.op_str == "0x14289029e",
        f"0x14289028b {je_magic.mnemonic if je_magic else '?'} {je_magic.op_str if je_magic else ''} -> 0x14289029e",
    )
    check(
        "loader.magic_mismatch_sets_file_version_1",
        _hexbytes(read_va, 0x14289028d, 17)
        == "48895d50"
        + "c744245401000000"
        + "e988010000",
        "bad magic stores 0 at [rbp+0x50], FileVersion=1 at [rsp+0x54], jumps 0x142890426 (class read)",
    )
    check(
        "loader.file_version_read",
        _hexbytes(read_va, 0x1428902af, 6) == "8b0289442454",
        "0x1428902af mov eax,[rdx]; 0x1428902b1 mov [rsp+0x54],eax (FileVersion)",
    )
    check(
        "loader.file_version_ge3_branch",
        _hexbytes(read_va, 0x1428902f1, 7) == "837c2454037c10"
        and _find_ins(loader, 0x1428902f1).op_str == "dword ptr [rsp + 0x54], 3"
        and _find_ins(loader, 0x1428902f6).mnemonic == "jl"
        and _find_ins(loader, 0x1428902f6).op_str == "0x142890308",
        "0x1428902f1 cmp dword [rsp+0x54],3; 0x1428902f6 jl 0x142890308 (signed <3 -> legacy branch)",
    )
    check(
        "loader.package_version_call",
        _hexbytes(read_va, 0x1428902f8, 14) == "488d542458488d4dc0e8ba12a1fe"
        and _rel_call_target(_find_ins(loader, 0x142890301)) == 0x1412A15C0,
        "0x142890301 call 0x1412a15c0 FPackageFileVersion(UE4,UE5) serializer",
    )
    check(
        "loader.legacy_branch_lt3",
        _rel_call_target(_find_ins(loader, 0x14289036c)) == 0x141309EB0
        and _find_ins(loader, 0x14289036c).bytes.hex() == "e83f9ba7fe"
        and _hexbytes(read_va, 0x141309EB0, 13) == "8911488bc1c7410400000000c3",
        "0x14289036c call 0x141309eb0 = FPackageFileVersion{lo=[rcx]=edx, hi=[rcx+4]=0} for the single legacy i32 UE4 version (FileVersion<3 path)",
    )
    check(
        "loader.engine_version_call",
        _rel_call_target(_find_ins(loader, 0x142890382)) == 0x1412A1690,
        "0x142890382 call 0x1412a1690 FEngineVersion serializer",
    )
    v100 = _find_ins(loader, 0x142890394)
    v110 = _find_ins(loader, 0x1428903A7)
    check(
        "loader.archive_package_version_vtable_100",
        v100 is not None and v100.mnemonic == "call" and v100.op_str == "qword ptr [rax + 0x100]",
        "0x142890394 call [rax+0x100] package version forwarded to archive, no floor check before it",
    )
    check(
        "loader.archive_engine_version_vtable_110",
        v110 is not None and v110.mnemonic == "call" and v110.op_str == "qword ptr [rax + 0x110]",
        "0x1428903a7 call [rax+0x110] engine version forwarded to archive",
    )
    check(
        "loader.file_version_ge2_branch",
        _hexbytes(read_va, 0x1428903AD, 7) == "837c2454027c72"
        and _find_ins(loader, 0x1428903B2).mnemonic == "jl"
        and _find_ins(loader, 0x1428903B2).op_str == "0x142890426",
        "0x1428903ad cmp dword [rsp+0x54],2; 0x1428903b2 jl 0x142890426 (>=2 reads custom versions)",
    )
    check(
        "loader.custom_version_format_call",
        _rel_call_target(_find_ins(loader, 0x142890412)) == 0x1412FB1F0
        and _find_ins(loader, 0x142890405).op_str == "r8d, byte ptr [rbp - 0x80]"
        and _find_ins(loader, 0x142890423).op_str == "qword ptr [rax + 0x68]",
        "0x142890405 movzx r8d, byte [rbp-0x80]; 0x142890412 call 0x1412fb1f0 custom versions; 0x142890423 call [rax+0x68]",
    )

    # All comparisons that touch the FileVersion stack slot [rsp+0x54].
    fv_refs = [
        (i.address, i.mnemonic, i.op_str)
        for i in loader
        if "[rsp + 0x54]" in i.op_str
    ]
    fv_cmps = [(a, m, o) for a, m, o in fv_refs if m == "cmp"]
    check(
        "loader.file_version_only_two_signed_lower_bounds",
        fv_cmps
        == [
            (0x1428902F1, "cmp", "dword ptr [rsp + 0x54], 3"),
            (0x1428903AD, "cmp", "dword ptr [rsp + 0x54], 2"),
        ],
        "all cmp on [rsp+0x54]: "
        + "; ".join(f"0x{a:x} {m} {o}" for a, m, o in fv_cmps)
        + " (no upper-bound/equality compare on FileVersion anywhere in 0x142890130..0x1428905a1)",
    )
    # Package version stack pair is [rsp+0x58]/[rsp+0x5c]; engine version [rsp+0x60].
    pkg_cmps = [
        (i.address, i.mnemonic, i.op_str)
        for i in loader
        if i.mnemonic in ("cmp", "test")
        and (
            "[rsp + 0x58]" in i.op_str
            or "[rsp + 0x5c]" in i.op_str
            or "[rsp + 0x60]" in i.op_str
        )
    ]
    check(
        "loader.no_package_or_engine_version_floor",
        pkg_cmps == [],
        f"cmp/test touching UE4/UE5 pair [rsp+0x58]/[rsp+0x5c] or engine [rsp+0x60] = {pkg_cmps}",
    )
    floor_imms = [
        (i.address, i.mnemonic, i.op_str)
        for i in loader
        if "0x20a" in i.op_str or "0x3fa" in i.op_str
    ]
    check(
        "loader.no_522_1018_immediates",
        floor_imms == [],
        f"immediates 0x20a (522) / 0x3fa (1018) referenced in loader = {floor_imms}",
    )
    check(
        "loader.class_read_and_resolve",
        _rel_call_target(_find_ins(loader, 0x14289042E)) == 0x14115FDA0
        and _rel_call_target(_find_ins(loader, 0x14289044D)) == 0x1413DFDA0
        and _rel_call_target(_find_ins(loader, 0x142890468)) == 0x1413F7C00
        and _find_ins(loader, 0x142890470).mnemonic == "test"
        and _find_ins(loader, 0x142890473).op_str == "0x1428904f2",
        "0x14289042e ReadFString; 0x14289044d/0x142890468 resolve class; 0x142890470 test rax; jne 0x1428904f2 (null class -> failure path)",
    )

    # --------------------------------------------------------- path builder
    builder = _disasm(md, read_va, PATH_BUILDER, 0x1D2)
    builder = [i for i in builder if i.address < 0x1461B1262]
    b = {i.address: i for i in builder}

    def _lea_target(addr):
        return None

    # Resolve RIP-relative LEA targets inside a function into literal VAs.
    def rip_leas(insns):
        out = []
        for i in insns:
            if i.mnemonic == "lea" and "rip" in i.op_str:
                # op_str like "rax, [rip + 0x...]"
                try:
                    disp = int(i.op_str.split("[rip")[1].split("]")[0].replace(" ", ""), 16)
                except Exception:
                    continue
                out.append((i.address, i.address + i.size + disp))
        return out

    builder_leas = dict(rip_leas(builder))
    check(
        "builder.env_get_LOCALAPPDATA",
        builder_leas.get(0x1461B10B9) == LITERALS["LOCALAPPDATA"]
        and _rel_call_target(b.get(0x1461B10C3)) == 0x14131ACF0,
        "0x1461b10b9 lea rdx,[LOCALAPPDATA]; 0x1461b10c3 call 0x14131acf0 (GetEnvVar)",
    )
    expected_builder_leas = {
        0x1461B10CC: LITERALS["DrunkenGoddessReflux"],
        0x1461B10FC: LITERALS["dotdot"],
        0x1461B1112: LITERALS["LocalLow"],
        0x1461B112A: LITERALS["AllianceArts"],
        0x1461B113C: LITERALS["PUKEY_GODDESS_SHOT_TRICK"],
        0x1461B1156: LITERALS["slot_fmt"],
    }
    check(
        "builder.literal_leas",
        all(builder_leas.get(k) == v for k, v in expected_builder_leas.items()),
        "; ".join(
            f"0x{k:x}->0x{v:x}" for k, v in sorted(expected_builder_leas.items())
        ),
    )
    check(
        "builder.five_segment_join",
        b.get(0x1461B1124) is not None
        and b[0x1461B1124].op_str == "r8d, 5"
        and _rel_call_target(b.get(0x1461B114E)) == 0x1412C6290,
        "0x1461b1124 mov r8d,5 (segments: env, .., LocalLow, AllianceArts, PUKEY_GODDESS_SHOT_TRICK); 0x1461b114e call 0x1412c6290 join",
    )
    check(
        "builder.slot_fmt_call",
        _rel_call_target(b.get(0x1461B1161)) == 0x1411756B0,
        "0x1461b1161 call 0x1411756b0 with \"%s.sav\" and slot -> slot filename",
    )
    check(
        "builder.second_join_two_segments",
        b.get(0x1461B1172) is not None
        and b[0x1461B1172].op_str == "r8d, 2"
        and _rel_call_target(b.get(0x1461B11A1)) == 0x1412C6290,
        "0x1461b1172 mov r8d,2; 0x1461b11a1 call 0x1412c6290 join(active_root, slot.sav)",
    )
    check(
        "builder.legacy_scan_call_once",
        _rel_call_target(b.get(0x1461B1246)) == LEGACY_SCAN,
        "0x1461b1246 call 0x1461b0cf0 (legacy scan)",
    )
    check(
        "builder.legacy_scan_lazy_init_guard",
        _hexbytes(read_va, 0x1461B11B4, 0x22).startswith("8b0d36219c02")
        and b.get(0x1461B11CF) is not None
        and b[0x1461B11CF].mnemonic == "cmp"
        and b[0x1461B1221].op_str == "dword ptr [rip + 0x2986a60], -1"
        and b[0x1461B1228].mnemonic == "jne"
        and b[0x1461B1252].op_str == "byte ptr [rip + 0x2986a2c], al",
        "guard: 0x1461b11b4..0x1461b11d5 TLS init-check; 0x1461b1221 cmp [0x148b37c88],-1; jne skip; 0x1461b1246 call scan; 0x1461b1252 store result byte [0x148b37c84]; lock calls 0x1467caa68/0x1467ca9fc",
    )

    # ----------------------------------------------------------- legacy scan
    scan = _disasm(md, read_va, LEGACY_SCAN, 0x39C)
    scan = [i for i in scan if i.address < 0x1461B108A]
    s = {i.address: i for i in scan}
    scan_leas = dict(rip_leas(scan))
    check(
        "scan.strings",
        scan_leas.get(0x1461B0D95) == LITERALS["dotdot"]
        and scan_leas.get(0x1461B0DA0) == LITERALS["LocalLow"]
        and scan_leas.get(0x1461B0DAB) == LITERALS["AllianceArts"]
        and scan_leas.get(0x1461B0E74) == LITERALS["sav_wildcard"],
        "legacy scan builds .. / LocalLow / AllianceArts + arg3(DrunkenGoddessReflux) and uses \"*.sav\" (0x14705fad0)",
    )
    check(
        "scan.active_dir_exists_short_circuit",
        s.get(0x1461B0D4B) is not None
        and s[0x1461B0D4B].op_str == "rax"
        and _rel_call_target(s.get(0x1461B0D15)) == 0x1411C4810
        and s.get(0x1461B0D4D).mnemonic == "test"
        and s.get(0x1461B0D4F).op_str == "0x1461b106d"
        and s.get(0x1461B106D).op_str == "al, 1",
        "0x1461b0d4b call [rax+0x118](active_root); test al,al; jne 0x1461b106d (returns al=1 without scanning when active save dir already exists)",
    )
    check(
        "scan.legacy_path_join",
        _rel_call_target(s.get(0x1461B0DF0)) == 0x1412C6290
        and s.get(0x1461B0DDE).op_str == "r8d, 5",
        "0x1461b0dde mov r8d,5; 0x1461b0df0 call 0x1412c6290 -> %LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux",
    )
    check(
        "scan.legacy_dir_exists_check",
        s.get(0x1461B0E08).op_str == "qword ptr [rax + 0x118]"
        and s.get(0x1461B0E0E).mnemonic == "test"
        and s.get(0x1461B0E10).op_str == "0x1461b104e",
        "0x1461b0e08 call [rax+0x118](legacy_dir); test al,al; je 0x1461b104e (skip when legacy dir missing)",
    )
    check(
        "scan.enumerate_sav_and_move",
        s.get(0x1461B0EC7) is not None
        and s[0x1461B0EC7].op_str == "rbx"
        and s.get(0x1461B0E7F).op_str == "rbx, qword ptr [rcx + 0x78]"
        and s.get(0x1461B0F4C) is not None
        and _rel_call_target(s.get(0x1461B0F4C)) == 0x1412C6290
        and s.get(0x1461B0FC2).op_str == "qword ptr [rax + 0x208]"
        and s.get(0x1461B1004).op_str == "r8, qword ptr [rax + 0x1f8]"
        and s.get(0x1461B101E).op_str == "r8",
        "0x1461b0e7f load [vtable+0x78] enumerate fn; 0x1461b0ec7 call it with *.sav; per file 0x1461b0f4c join(active_root, filename); 0x1461b0fc2 call [rax+0x208] (move); 0x1461b1004 load [rax+0x1f8] delete-dir fn; 0x1461b101e call r8 when moved count>0",
    )
    scan_bytes = read_va(LEGACY_SCAN, 0x39C)
    gvas_magic_le = struct.pack("<I", 0x53415647)
    gvas_magic_be = b"GVAS"
    check(
        "scan.no_gvas_content_parse",
        gvas_magic_le not in scan_bytes and gvas_magic_be not in scan_bytes,
        "no GVAS magic (0x53415647 / 'GVAS') in 0x1461b0cf0..0x1461b108a: migration is filename-level move only",
    )

    # Whole-.text raw E8 call-site scan for the legacy scan and loader core.
    text_sec = pe.sections[0]
    text_data = text_sec.get_data()
    text_va = base + text_sec.VirtualAddress
    scan_call_sites = _raw_call_sites(text_data, text_va, LEGACY_SCAN)
    loader_call_sites = _raw_call_sites(text_data, text_va, LOADER)
    check(
        "xrefs.legacy_scan_single_call_site",
        scan_call_sites == [0x1461B1246],
        f"call 0x1461b0cf0 sites in .text: {[hex(x) for x in scan_call_sites]}",
    )
    check(
        "xrefs.loader_core_call_sites",
        loader_call_sites == [0x142877D0C],
        f"call 0x142890130 sites in .text: {[hex(x) for x in loader_call_sites]}",
    )

    # ------------------------------------------------------------- port pin
    port = {}
    try:
        sys.path.insert(0, str(repo_root / "tools" / "gameplay"))
        import bcs_save_codec as C  # type: ignore

        fv4 = (repo_root / "tests" / "gameplay" / "save_vectors" / "bcs_savegame_file_version4.sav").read_bytes()
        port["fixture_file_version4_sha256"] = hashlib.sha256(fv4).hexdigest()
        try:
            C.load_typed(fv4, C.DEFAULT_POLICY)
            strict = "ACCEPTED"
        except C.CodecError as exc:
            strict = f"{exc.code}: {exc}"
        port["python_strict_file_version4"] = strict
        tf = C.load_typed(fv4, C.ORIGINAL_TOLERANT_POLICY)
        port["python_tolerant_file_version4"] = (
            f"ACCEPTED file_version={tf.header.file_version} "
            f"roundtrip_byte_exact={C.save_typed(tf) == fv4}"
        )
        check(
            "port.python_strict_refuses_fv4",
            strict.startswith("UNSUPPORTED_VERSION"),
            f"strict={strict}",
        )
        check(
            "port.python_tolerant_accepts_fv4",
            port["python_tolerant_file_version4"].startswith("ACCEPTED file_version=4 roundtrip_byte_exact=True"),
            port["python_tolerant_file_version4"],
        )
    except Exception as exc:  # pragma: no cover
        port["python_codec_error"] = repr(exc)
        check("port.python_codec_available", False, repr(exc))

    gvas_cpp = (repo_root / "src" / "save" / "src" / "gvas.cpp").read_text(encoding="utf-8")
    gvas_hpp = (repo_root / "src" / "save" / "include" / "dg" / "save" / "gvas.hpp").read_text(encoding="utf-8")
    cpp_strict_fv = "doc.header.file_version != kGvasFileVersion" in gvas_cpp
    cpp_tolerant_api = ("LoadPolicy" in gvas_hpp) or ("tolerant" in gvas_hpp.lower())
    port["cpp_gvas_strict_file_version_check"] = cpp_strict_fv
    port["cpp_gvas_tolerant_policy_api"] = cpp_tolerant_api
    check(
        "port.cpp_strict_refuses_non3",
        cpp_strict_fv,
        "src/save/src/gvas.cpp parse_gvas: file_version != kGvasFileVersion -> UnsupportedVersion",
    )
    check(
        "port.cpp_has_no_tolerant_policy_on_base",
        not cpp_tolerant_api,
        "src/save/include/dg/save/gvas.hpp has no LoadPolicy/tolerant API on candidate a520f1f1",
    )

    bcs_paths_cpp = (repo_root / "src" / "save" / "src" / "bcs_paths.cpp").read_text(encoding="utf-8")
    ps4_builder = bcs_paths_cpp[bcs_paths_cpp.index("BcsPaths bcs_paths_for_ps4") : bcs_paths_cpp.index("BcsPaths default_bcs_paths")]
    ps4_sets_legacy = "legacy_save_root" in ps4_builder
    port["ps4_bcs_paths_sets_legacy_save_root"] = ps4_sets_legacy
    # Files that only *define* the field/helper are not consumers.
    definition_only = {
        "src/persistence/include/dg/persistence/paths.hpp",
        "src/persistence/src/paths.cpp",
        "src/save/src/bcs_paths.cpp",
        "src/save/include/dg/save/bcs_paths.hpp",
    }
    legacy_mentions = []
    legacy_consumers = []
    for rel in ("src/ps4_app", "src/runtime", "src/persistence", "src/playthrough", "src/save/src", "src/save/include"):
        root = repo_root / rel
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if p.suffix not in (".cpp", ".hpp", ".h", ".c"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            relpath = p.relative_to(repo_root).as_posix()
            for tok in ("legacy_save_root", "legacy_save_candidates"):
                if tok in txt:
                    legacy_mentions.append(f"{relpath}:{tok}")
                    if relpath not in definition_only:
                        legacy_consumers.append(f"{relpath}:{tok}")
    # Scan for a legacy-directory migration implementation outside the recovered
    # bcs_paths helpers: DrunkenGoddessReflux + *.sav + rename/copy on the PS4 path.
    legacy_scan_code = []
    for rel in ("src/ps4_app", "src/runtime", "src/persistence", "src/playthrough"):
        root = repo_root / rel
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if p.suffix not in (".cpp", ".hpp", ".h", ".c"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            if "DrunkenGoddessReflux" in txt and ("*.sav" in txt or "rename" in txt or "copy" in txt):
                legacy_scan_code.append(p.relative_to(repo_root).as_posix())
    port["legacy_save_root_mentions"] = legacy_mentions
    port["legacy_scan_consumers"] = legacy_consumers
    port["legacy_scan_code_outside_bcs_paths"] = legacy_scan_code
    check(
        "port.ps4_bcs_builder_no_legacy_root",
        not ps4_sets_legacy,
        "bcs_paths_for_ps4 leaves legacy_save_root empty (only host builder sets it)",
    )
    check(
        "port.no_runtime_legacy_scan_consumer",
        legacy_consumers == [] and legacy_scan_code == [],
        "no runtime/ps4_app/persistence/playthrough/save code consumes legacy_save_root or implements the legacy "
        f"DrunkenGoddessReflux/*.sav scan; definitions only in {legacy_mentions}; scan code {legacy_scan_code}",
    )

    evidence = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "original_exe": {
            "path": "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": len(raw),
            "sha256": exe_sha,
            "image_base": f"0x{IMAGE_BASE:x}",
        },
        "tool_versions": {
            "python": sys.version.split()[0],
            "capstone": __import__("capstone").__version__,
            "pefile": __import__("pefile").__version__,
        },
        "literals": literal_text,
        "loader": {
            "va": f"0x{LOADER:x}",
            "ends_at_ret": "0x1428905a1",
            "file_version_slot_refs": [
                {"va": f"0x{a:x}", "mnemonic": m, "op_str": o} for a, m, o in fv_refs
            ],
            "file_version_cmps": [
                {"va": f"0x{a:x}", "mnemonic": m, "op_str": o} for a, m, o in fv_cmps
            ],
            "package_version_cmps": [list(x) for x in pkg_cmps],
            "floor_immediates": [list(x) for x in floor_imms],
            "pseudocode": [
                "magic = ReadU32(); if magic != 0x53415647: file_version := 1; goto class_read",
                "file_version = ReadI32()",
                "if file_version >= 3: package_version = FPackageFileVersion(UE4,UE5) [0x1412a15c0]",
                "else: v = ReadI32(); package_version = FPackageFileVersion{UE4=v, UE5=0} [0x141309eb0: mov [rcx],edx; mov [rcx+4],0]   # FileVersion<3 legacy single-version layout",
                "engine_version = FEngineVersion() [0x1412a1690]",
                "archive.vtable[+0x100](package_version); archive.vtable[+0x110](engine_version)",
                "if file_version >= 2: fmt = ReadI32(); FCustomVersionContainer(fmt, archive) [0x1412fb1f0]; archive.vtable[+0x68]",
                "class_name = ReadFString() [0x14115fda0]; cls = ResolveClass(class_name); if cls == null: log + return null",
                "obj = NewObject(cls); serialize tagged properties via obj.vtable[+0xc8]; return obj",
            ],
            "conclusion": (
                "No FileVersion==3 check and no upper bound: FileVersion=4 follows the identical >=3 path; "
                "only signed lower-bound checks (<3 legacy branch, <2 no custom versions). "
                "No UE4/UE5 package floor compare. FileVersion<3 is a distinct legacy layout branch, not a literal reject; "
                "p73 live probe31 observed a crafted FileVersion=2 file rejected."
            ),
        },
        "path_builder": {
            "va": f"0x{PATH_BUILDER:x}",
            "leas": {f"0x{k:x}": f"0x{v:x}" for k, v in sorted(builder_leas.items())},
            "calls_legacy_scan_at": "0x1461b1246",
            "scan_guard_globals": {"scan_state": "0x148b37c88", "scan_result_byte": "0x148b37c84"},
            "conclusion": (
                "%LOCALAPPDATA% + .. + LocalLow + AllianceArts + PUKEY_GODDESS_SHOT_TRICK joined, "
                "'%s.sav' formatted with slot, then legacy scan 0x1461b0cf0 invoked once under a lazy-init lock guard."
            ),
        },
        "legacy_scan": {
            "va": f"0x{LEGACY_SCAN:x}",
            "strings": ["..", "LocalLow", "AllianceArts", "DrunkenGoddessReflux", "*.sav"],
            "call_sites_in_text": [f"0x{x:x}" for x in scan_call_sites],
            "conclusion": (
                "If active save root exists -> returns immediately. Else builds "
                "%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux; if it exists, enumerates *.sav "
                "and moves each file into the active root (filename-level move, no GVAS parse)."
            ),
        },
        "port_on_candidate_a520f1f1": port,
        "checks": checks,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
        },
    }
    return evidence


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    repo_root = args.repo_root.resolve()
    out = args.out or (repo_root / DEFAULT_OUT)
    ev = build_evidence(args.exe, repo_root)
    print(
        f"fix10 agent46 save-policy probe: {ev['summary']['passed']}/{ev['summary']['total']} checks passed"
    )
    for c in ev["checks"]:
        if not c["ok"]:
            print(f"  FAIL {c['id']}: {c['detail']}")
    text = json.dumps(ev, indent=2, sort_keys=False) + "\n"
    if args.emit:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out} ({len(text.encode('utf-8'))} bytes)")
    if args.check:
        if not out.exists():
            raise SystemExit(f"evidence file missing: {out}")
        on_disk = out.read_text(encoding="utf-8")
        if on_disk != text:
            raise SystemExit("evidence JSON differs from fresh run (stale evidence)")
        print(f"evidence check OK: {out}")
    return 0 if ev["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
