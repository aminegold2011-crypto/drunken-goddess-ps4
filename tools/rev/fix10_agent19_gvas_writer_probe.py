#!/usr/bin/env python3
"""fix10 agent-19: original-exe GVAS writer / loader version-handling probe.

Independent static analysis of the original shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe) for board task fix10
(par07 P07-A/B/D: recover the original BCS GVAS/INI save path).

Findings pinned by this probe (all addresses are image VAs, image base
0x140000000):

* Both GVAS writer entry points -- SaveGameToMemory core 0x14289ad60 and
  SaveGameToSlot 0x1428b0590 -- hardcode FileTypeTag "GVAS" (0x53415647) and
  FileVersion 3, set CustomVersionFormat 3, call the shared FSaveGameHeader
  serializer 0x1428a2480, then serialize the save object generically through
  [vtable+0xc8] (UObject::Serialize).  Neither writer inspects or compares
  SaveDataVersion.
* The GVAS loader 0x142890130 checks the magic at 0x142890283 and branches on
  FileVersion only with signed less-than tests (`< 3` at 0x1428902f1 for the
  legacy custom-version path, `< 2` at 0x1428903ad).  There is no equality-3
  or upper-bound rejection: FileVersion 4+ is accepted by the original.
* The literal "SaveDataVersion" (0x1478e1480, .rdata) has zero RIP-relative
  code xrefs in .text; it is referenced only by two metadata records in
  .rdata (0x1478de9e0 and 0x1479273c0) which carry value 3 and a field offset
  of +0x28 (ArrayDim 1, offset 0x28).
* The GameData-region function 0x144e0608a writes literal 19 (0x13) into
  [saveobj+0x28] at 0x144e06242; the SystemData slot function 0x144dbf700
  (SystemData literal 0x14793aa88, LoadGameFromSlot 0x1428905b0, save wrapper
  0x14289af20) writes literal 1 into [newobj+0x28] at 0x144dbf86a after
  creating the object via 0x144dbc590.  These match the live original
  captures (GameData SaveDataVersion=19, SystemData SaveDataVersion=1)
  independently decoded by tools/rev/fix10_agent19_live_capture_audit.py.

Output is deterministic JSON (no timestamps).  Re-run with --check to verify
the committed evidence equals a fresh run.
"""

import argparse
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix10.agent19.gvas_writer_probe.v1"
GENERATOR = "tools/rev/fix10_agent19_gvas_writer_probe.py"
DEFAULT_OUT = Path("reports/evidence/fix10/agent19/original_gvas_writer_probe.json")
LIVE_AUDIT_OUT = Path("reports/evidence/fix10/agent19/live_capture_audit.json")
SCHEMA_JSON = Path("analysis/gameplay/save_format_recovered.json")

HERE = Path(__file__).resolve().parent


def _load_base():
    spec = importlib.util.spec_from_file_location(
        "fix10_agent19_legacy_scan_probe", HERE / "fix10_agent19_legacy_scan_probe.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


base = _load_base()

# Image anchors (original exe).
GVAS_MAGIC = 0x53415647  # "GVAS" little-endian file tag
WRITER_CORE = 0x14289AD60
WRITER_SLOT = 0x1428B0590
WRAPPER_SAVE = 0x14289AF20
HEADER_SERIALIZER = 0x1428A2480
LOADER = 0x142890130
LOAD_SLOT = 0x1428905B0
PACKAGE_FILE_VERSION_SER = 0x1412A15C0
CREATE_OBJ_HELPER = 0x144DBC590
SYSTEM_SAVE_CLASS = 0x144D2D340

WRITER_CORE_MAGIC_VA = 0x14289AE36
WRITER_CORE_VERSION_VA = 0x14289AE3E
WRITER_CORE_CUSTOMFMT_VA = 0x14289AE6F
WRITER_CORE_HEADER_CALL_VA = 0x14289AEA1
WRITER_CORE_SERIALIZE_CALL_VA = 0x14289AEC0
WRITER_CORE_VT_LOAD_VA = 0x14289AEB6

WRITER_SLOT_MAGIC_VA = 0x1428B074B
WRITER_SLOT_VERSION_VA = 0x1428B0753
WRITER_SLOT_CUSTOMFMT_VA = 0x1428B0783
WRITER_SLOT_HEADER_CALL_VA = 0x1428B07B3
WRITER_SLOT_SERIALIZE_CALL_VA = 0x1428B07D2
WRITER_SLOT_VT_LOAD_VA = 0x1428B07C8

LOADER_MAGIC_CMP_VA = 0x142890283
LOADER_MAGIC_JE_VA = 0x14289028B
LOADER_FILEVER_STORE_VA = 0x1428902B1
LOADER_FILEVER_CMP3_VA = 0x1428902F1
LOADER_FILEVER_JL3_VA = 0x1428902F6
LOADER_FILEVER_MODERN_CALL_VA = 0x142890301
LOADER_FILEVER_CMP2_VA = 0x1428903AD
LOADER_FILEVER_JL2_VA = 0x1428903B2

SAVEDATA_VERSION_STR = 0x1478E1480
SAVEDATA_VERSION_META_REFS = (0x1478DE9E0, 0x1479273C0)

GAMEDATA_DEFAULT_WRITE_VA = 0x144E06242
GAMEDATA_DEFAULT_WRITE_FN = 0x144E0608A
SYSTEMDATA_SLOT_FN = 0x144DBF700
SYSTEMDATA_DEFAULT_WRITE_VA = 0x144DBF86A
SYSTEMDATA_U16_LITERAL = 0x14793AA88

EXPECTED_BOUNDS = {
    "writer_core_0x14289ad60": (WRITER_CORE, 0x14289AF20),
    "writer_save_game_to_slot_0x1428b0590": (WRITER_SLOT, 0x1428B08AC),
    "save_wrapper_0x14289af20": (WRAPPER_SAVE, 0x14289AFCE),
    "header_serializer_0x1428a2480": (HEADER_SERIALIZER, 0x1428A25B9),
    "gvas_loader_0x142890130": (LOADER, 0x1428905A2),
    "load_slot_0x1428905b0": (LOAD_SLOT, 0x1428905C3),
    "systemdata_slot_fn_0x144dbf700": (SYSTEMDATA_SLOT_FN, 0x144DBFB4F),
    "gamedata_default_fn_0x144e0608a": (GAMEDATA_DEFAULT_WRITE_FN, 0x144E062DF),
}


def load_deps():
    capstone, pefile, md = base.load_deps()
    from capstone.x86 import X86_OP_MEM, X86_REG_RIP

    return capstone, pefile, md, X86_OP_MEM, X86_REG_RIP


class Pdata:
    """PE x64 RUNTIME_FUNCTION table: exact function bounds for .text."""

    def __init__(self, img, pefile):
        pe = pefile.PE(str(img.path), fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
        )
        self.funcs = sorted(
            (e.struct.BeginAddress + img.ib, e.struct.EndAddress + img.ib)
            for e in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", [])
        )
        self._los = [f[0] for f in self.funcs]
        pe.close()

    def find(self, va):
        import bisect

        i = bisect.bisect_right(self._los, va) - 1
        if 0 <= i < len(self.funcs) and self.funcs[i][0] <= va < self.funcs[i][1]:
            return self.funcs[i]
        return None


def insn_at(img, md, va):
    raw = img.read(va, 16)
    insns = list(md.disasm(raw, va))
    if not insns or insns[0].address != va:
        return None
    ins = insns[0]
    rip = None
    from capstone.x86 import X86_OP_MEM, X86_REG_RIP

    for op in ins.operands:
        if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
            rip = ins.address + ins.size + op.mem.disp
    return {
        "va": ins.address,
        "bytes": ins.bytes.hex(),
        "mnem": ins.mnemonic,
        "ops": ins.op_str,
        "rip": rip,
    }


def offset_to_va(img, off):
    for lo, hi, delta, name in img.sections:
        va = off - delta
        if lo <= va < hi:
            return va, name
    return None, None


def rip_xrefs_to(img, target):
    """Scan .text for RIP-relative memory operands resolving to `target`."""
    text = next(((lo, hi) for lo, hi, _d, n in img.sections if n == ".text"), None)
    if text is None:
        return []
    lo, hi = text
    start = img.va2off(lo)
    region = img.data[start:start + (hi - lo)]
    hits = set()
    n = len(region)
    # Common RIP-relative opcodes: lea/mov/movzx/cmp/test with mod=00 rm=101.
    for i in range(n - 5):
        op = region[i]
        if op not in (0x8D, 0x8B, 0x89, 0x8A, 0x88, 0x3B, 0x39, 0x03, 0x01):
            continue
        if (region[i + 1] & 0xC7) != 0x05:
            continue
        disp = struct.unpack_from("<i", region, i + 2)[0]
        for end in (lo + i + 6, lo + i + 7):
            if end + disp == target:
                hits.add(lo + i)
    return sorted(hits)


def scan_pointer_occurrences(img, target):
    pat = struct.pack("<Q", target)
    out = []
    i = 0
    while True:
        j = img.data.find(pat, i)
        if j < 0:
            break
        va, sec = offset_to_va(img, j)
        if va is not None:
            out.append({"va": va, "section": sec})
        i = j + 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", type=Path, default=base.DEFAULT_EXE)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--emit", action="store_true", help="write evidence JSON to --out")
    ap.add_argument("--check", action="store_true", help="verify committed JSON equals fresh run")
    args = ap.parse_args(argv)

    capstone, pefile, md, X86_OP_MEM, X86_REG_RIP = load_deps()
    img = base.Image(args.exe, pefile, md)
    pdata = Pdata(img, pefile)
    repo = args.repo

    exe_sha = hashlib.sha256(img.data).hexdigest()
    ev = {
        "exe": {
            "path": str(args.exe),
            "size": len(img.data),
            "sha256": exe_sha,
            "image_base": hex(img.ib),
        }
    }
    checks = []

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    check(
        "exe_sha256_matches_pinned_original",
        exe_sha == base.EXE_SHA256 and len(img.data) == base.EXE_SIZE,
        {"size": len(img.data), "sha256": exe_sha, "expected_size": base.EXE_SIZE},
    )

    # ------------------------------------------------------------------ A. pdata function bounds
    bounds = {}
    bounds_ok = True
    for name, (lo, hi) in EXPECTED_BOUNDS.items():
        got = pdata.find(lo)
        ok = got == (lo, hi)
        bounds_ok = bounds_ok and ok
        bounds[name] = {"begin": hex(got[0]) if got else None,
                        "end": hex(got[1]) if got else None, "expected_end": hex(hi), "ok": ok}
    ev["pdata_function_bounds"] = bounds
    check("pdata_function_bounds", bounds_ok, bounds)

    def fn_insns(va):
        lo, hi = pdata.find(va)
        return lo, hi, img.insns(lo, hi)

    # ------------------------------------------------------------------ B. writer core 0x14289ad60
    core_lo, core_hi, core_insns = fn_insns(WRITER_CORE)
    core = {}
    core["bounds"] = [hex(core_lo), hex(core_hi)]
    core["magic_store"] = insn_at(img, md, WRITER_CORE_MAGIC_VA)
    core["file_version_store"] = insn_at(img, md, WRITER_CORE_VERSION_VA)
    core["custom_format_store"] = insn_at(img, md, WRITER_CORE_CUSTOMFMT_VA)
    core["header_serializer_call"] = insn_at(img, md, WRITER_CORE_HEADER_CALL_VA)
    core["vtable_load"] = insn_at(img, md, WRITER_CORE_VT_LOAD_VA)
    core["serialize_dispatch"] = insn_at(img, md, WRITER_CORE_SERIALIZE_CALL_VA)
    ev["writer_core"] = core

    magic_ok = (
        core["magic_store"] is not None
        and core["magic_store"]["bytes"] == "c744242047564153"
        and core["magic_store"]["mnem"] == "mov"
        and "0x53415647" in core["magic_store"]["ops"]
    )
    ver_ok = (
        core["file_version_store"] is not None
        and core["file_version_store"]["bytes"] == "c744242403000000"
        and core["file_version_store"]["mnem"] == "mov"
        and core["file_version_store"]["ops"].endswith(", 3")
    )
    check(
        "writer_core_magic_and_file_version_stores",
        magic_ok and ver_ok,
        {
            "magic": core["magic_store"],
            "file_version": core["file_version_store"],
            "note": "adjacent stores [rsp+0x20]='GVAS', [rsp+0x24]=3 into the FSaveGameHeader",
        },
    )
    custom_ok = (
        core["custom_format_store"] is not None
        and core["custom_format_store"]["bytes"] == "c744245003000000"
        and core["custom_format_store"]["mnem"] == "mov"
        and core["custom_format_store"]["ops"].endswith(", 3")
    )
    check(
        "writer_core_custom_version_format_store",
        custom_ok,
        {"custom_format": core["custom_format_store"],
         "note": "CustomVersionFormat=3 written at [rsp+0x50] before header serialization"},
    )
    hdr_call_ok = (
        core["header_serializer_call"] is not None
        and core["header_serializer_call"]["mnem"] == "call"
        and core["header_serializer_call"]["ops"] == hex(HEADER_SERIALIZER)
    )
    check(
        "writer_core_calls_header_serializer",
        hdr_call_ok,
        {"call": core["header_serializer_call"], "target": hex(HEADER_SERIALIZER)},
    )
    ser_ok = (
        core["vtable_load"] is not None
        and core["vtable_load"]["bytes"] == "488b03"
        and core["vtable_load"]["mnem"] == "mov"
        and core["vtable_load"]["ops"] == "rax, qword ptr [rbx]"
        and core["serialize_dispatch"] is not None
        and core["serialize_dispatch"]["mnem"] == "call"
        and core["serialize_dispatch"]["ops"] == "qword ptr [rax + 0xc8]"
    )
    check(
        "writer_core_serializes_object_via_vtable_c8",
        ser_ok,
        {
            "vtable_load": core["vtable_load"],
            "dispatch": core["serialize_dispatch"],
            "note": "header serializer call at 0x14289aea1 is followed by generic UObject::Serialize dispatch [vtable+0xc8]; no SaveDataVersion-specific store",
        },
    )
    core_sdv_refs = [
        i for i in core_insns
        if i["rip"] in {SAVEDATA_VERSION_STR, *SAVEDATA_VERSION_META_REFS}
        or (i["mnem"] == "call" and i["ops"] == hex(LOADER))
    ]
    check(
        "writer_core_no_savedata_version_logic",
        core_sdv_refs == [],
        {"refs": core_sdv_refs, "note": "no reference to the SaveDataVersion literal/metadata and no call to the loader in 0x14289ad60"},
    )

    # ------------------------------------------------------------------ C. SaveGameToSlot 0x1428b0590
    slot_lo, slot_hi, slot_insns = fn_insns(WRITER_SLOT)
    slot = {}
    slot["bounds"] = [hex(slot_lo), hex(slot_hi)]
    slot["magic_store"] = insn_at(img, md, WRITER_SLOT_MAGIC_VA)
    slot["file_version_store"] = insn_at(img, md, WRITER_SLOT_VERSION_VA)
    slot["custom_format_store"] = insn_at(img, md, WRITER_SLOT_CUSTOMFMT_VA)
    slot["header_serializer_call"] = insn_at(img, md, WRITER_SLOT_HEADER_CALL_VA)
    slot["vtable_load"] = insn_at(img, md, WRITER_SLOT_VT_LOAD_VA)
    slot["serialize_dispatch"] = insn_at(img, md, WRITER_SLOT_SERIALIZE_CALL_VA)
    ev["writer_slot"] = slot

    smagic_ok = (
        slot["magic_store"] is not None
        and slot["magic_store"]["bytes"] == "c744245047564153"
        and slot["magic_store"]["mnem"] == "mov"
        and "0x53415647" in slot["magic_store"]["ops"]
    )
    sver_ok = (
        slot["file_version_store"] is not None
        and slot["file_version_store"]["bytes"] == "c744245403000000"
        and slot["file_version_store"]["mnem"] == "mov"
        and slot["file_version_store"]["ops"].endswith(", 3")
    )
    check(
        "writer_slot_magic_and_file_version_stores",
        smagic_ok and sver_ok,
        {"magic": slot["magic_store"], "file_version": slot["file_version_store"],
         "note": "adjacent stores [rsp+0x50]='GVAS', [rsp+0x54]=3"},
    )
    scustom_ok = (
        slot["custom_format_store"] is not None
        and slot["custom_format_store"]["bytes"] == "c7458003000000"
        and slot["custom_format_store"]["mnem"] == "mov"
        and slot["custom_format_store"]["ops"].endswith(", 3")
    )
    check(
        "writer_slot_custom_version_format_store",
        scustom_ok,
        {"custom_format": slot["custom_format_store"]},
    )
    shdr_ok = (
        slot["header_serializer_call"] is not None
        and slot["header_serializer_call"]["mnem"] == "call"
        and slot["header_serializer_call"]["ops"] == hex(HEADER_SERIALIZER)
    )
    check(
        "writer_slot_calls_header_serializer",
        shdr_ok,
        {"call": slot["header_serializer_call"], "target": hex(HEADER_SERIALIZER)},
    )
    sser_ok = (
        slot["vtable_load"] is not None
        and slot["vtable_load"]["bytes"] == "488b03"
        and slot["vtable_load"]["mnem"] == "mov"
        and slot["vtable_load"]["ops"] == "rax, qword ptr [rbx]"
        and slot["serialize_dispatch"] is not None
        and slot["serialize_dispatch"]["mnem"] == "call"
        and slot["serialize_dispatch"]["ops"] == "qword ptr [rax + 0xc8]"
    )
    check(
        "writer_slot_serializes_object_via_vtable_c8",
        sser_ok,
        {"vtable_load": slot["vtable_load"], "dispatch": slot["serialize_dispatch"]},
    )
    slot_sdv_refs = [
        i for i in slot_insns
        if i["rip"] in {SAVEDATA_VERSION_STR, *SAVEDATA_VERSION_META_REFS}
        or (i["mnem"] == "call" and i["ops"] == hex(LOADER))
    ]
    check(
        "writer_slot_no_savedata_version_logic",
        slot_sdv_refs == [],
        {"refs": slot_sdv_refs},
    )
    both_ok = (
        magic_ok and ver_ok and custom_ok and hdr_call_ok and ser_ok
        and smagic_ok and sver_ok and scustom_ok and shdr_ok and sser_ok
    )
    check(
        "both_writers_share_identical_header_constants",
        both_ok,
        {
            "core": {"magic": core["magic_store"]["bytes"], "file_version": core["file_version_store"]["bytes"],
                     "custom_format": core["custom_format_store"]["bytes"]},
            "slot": {"magic": slot["magic_store"]["bytes"], "file_version": slot["file_version_store"]["bytes"],
                     "custom_format": slot["custom_format_store"]["bytes"]},
            "meaning": "both writer paths emit FileVersion=3 / CustomVersionFormat=3 / GVAS tag unconditionally",
        },
    )

    # ------------------------------------------------------------------ D. loader 0x142890130
    load_lo, load_hi, load_insns = fn_insns(LOADER)
    loader = {"bounds": [hex(load_lo), hex(load_hi)]}
    loader["magic_cmp"] = insn_at(img, md, LOADER_MAGIC_CMP_VA)
    loader["magic_je"] = insn_at(img, md, LOADER_MAGIC_JE_VA)
    loader["file_version_store"] = insn_at(img, md, LOADER_FILEVER_STORE_VA)
    loader["file_version_cmp3"] = insn_at(img, md, LOADER_FILEVER_CMP3_VA)
    loader["file_version_jl3"] = insn_at(img, md, LOADER_FILEVER_JL3_VA)
    loader["modern_path_call"] = insn_at(img, md, LOADER_FILEVER_MODERN_CALL_VA)
    loader["file_version_cmp2"] = insn_at(img, md, LOADER_FILEVER_CMP2_VA)
    loader["file_version_jl2"] = insn_at(img, md, LOADER_FILEVER_JL2_VA)
    ev["loader"] = loader

    magic_cmp_ok = (
        loader["magic_cmp"] is not None
        and loader["magic_cmp"]["bytes"] == "817c245047564153"
        and loader["magic_cmp"]["mnem"] == "cmp"
        and "0x53415647" in loader["magic_cmp"]["ops"]
        and loader["magic_je"] is not None
        and loader["magic_je"]["mnem"] == "je"
        and loader["magic_je"]["ops"] == "0x14289029e"
    )
    check(
        "loader_magic_compare_and_branch",
        magic_cmp_ok,
        {"cmp": loader["magic_cmp"], "je": loader["magic_je"]},
    )
    fv_store_ok = (
        loader["file_version_store"] is not None
        and loader["file_version_store"]["bytes"] == "89442454"
        and loader["file_version_store"]["mnem"] == "mov"
        and loader["file_version_store"]["ops"] == "dword ptr [rsp + 0x54], eax"
    )
    check(
        "loader_file_version_read_into_rsp54",
        fv_store_ok,
        {"store": loader["file_version_store"], "note": "4-byte FileVersion read from the header stream stored at [rsp+0x54]"},
    )
    cmp3_ok = (
        loader["file_version_cmp3"] is not None
        and loader["file_version_cmp3"]["bytes"] == "837c245403"
        and loader["file_version_cmp3"]["mnem"] == "cmp"
        and loader["file_version_cmp3"]["ops"] == "dword ptr [rsp + 0x54], 3"
        and loader["file_version_jl3"] is not None
        and loader["file_version_jl3"]["bytes"] == "7c10"
        and loader["file_version_jl3"]["mnem"] == "jl"
        and loader["file_version_jl3"]["ops"] == "0x142890308"
        and loader["modern_path_call"] is not None
        and loader["modern_path_call"]["mnem"] == "call"
        and loader["modern_path_call"]["ops"] == hex(PACKAGE_FILE_VERSION_SER)
    )
    check(
        "loader_file_version_branch_ge3",
        cmp3_ok,
        {
            "cmp": loader["file_version_cmp3"],
            "jcc": loader["file_version_jl3"],
            "modern_path_call": loader["modern_path_call"],
            "note": "signed jl takes FileVersion<3 to the legacy branch 0x142890308; FileVersion>=3 falls through to FPackageFileVersion serializer 0x1412a15c0 (no upper bound)",
        },
    )
    cmp2_ok = (
        loader["file_version_cmp2"] is not None
        and loader["file_version_cmp2"]["bytes"] == "837c245402"
        and loader["file_version_cmp2"]["mnem"] == "cmp"
        and loader["file_version_cmp2"]["ops"] == "dword ptr [rsp + 0x54], 2"
        and loader["file_version_jl2"] is not None
        and loader["file_version_jl2"]["bytes"] == "7c72"
        and loader["file_version_jl2"]["mnem"] == "jl"
        and loader["file_version_jl2"]["ops"] == "0x142890426"
    )
    check(
        "loader_file_version_branch_ge2",
        cmp2_ok,
        {"cmp": loader["file_version_cmp2"], "jcc": loader["file_version_jl2"],
         "note": "second signed <2 legacy branch; neither branch rejects newer FileVersion values"},
    )

    # Enumerate every compare against [rsp+0x54] in the loader function.
    fv_cmps = []
    for idx, ins in enumerate(load_insns):
        if ins["mnem"] != "cmp" or "dword ptr [rsp + 0x54]" not in ins["ops"]:
            continue
        nxt = load_insns[idx + 1] if idx + 1 < len(load_insns) else None
        fv_cmps.append(
            {
                "va": hex(ins["va"]),
                "bytes": ins["bytes"],
                "cmp": f"{ins['mnem']} {ins['ops']}",
                "next": None if nxt is None else {"va": hex(nxt["va"]), "insn": f"{nxt['mnem']} {nxt['ops']}"},
            }
        )
    no_upper_reject = (
        len(fv_cmps) == 2
        and fv_cmps[0]["va"] == hex(LOADER_FILEVER_CMP3_VA)
        and fv_cmps[0]["next"]["insn"] == "jl 0x142890308"
        and fv_cmps[1]["va"] == hex(LOADER_FILEVER_CMP2_VA)
        and fv_cmps[1]["next"]["insn"] == "jl 0x142890426"
    )
    fv_refs = [
        {"va": hex(i["va"]), "insn": f"{i['mnem']} {i['ops']}", "bytes": i["bytes"]}
        for i in load_insns
        if "[rsp + 0x54]" in i["ops"]
    ]
    loader["file_version_compares"] = fv_cmps
    loader["file_version_slot_refs"] = fv_refs
    check(
        "loader_no_upper_bound_file_version_reject",
        no_upper_reject,
        {
            "cmp_count": len(fv_cmps),
            "compares": fv_cmps,
            "note": "only two FileVersion compares exist; both are signed less-than branches for legacy formats; no je/jne/jg/ja rejection of FileVersion>3",
        },
    )
    load_sdv_refs = [
        i for i in load_insns
        if i["rip"] in {SAVEDATA_VERSION_STR, *SAVEDATA_VERSION_META_REFS}
        or (i["mnem"] == "call" and i["ops"] == hex(WRITER_CORE))
    ]
    check(
        "loader_no_savedata_version_logic",
        load_sdv_refs == [],
        {"refs": load_sdv_refs,
         "note": "loader never looks up SaveDataVersion and never calls the writer; it accepts whatever property values the stream contains"},
    )

    # ------------------------------------------------------------------ E. SaveDataVersion string / metadata
    sdv_raw = img.read(SAVEDATA_VERSION_STR, 16)
    sdv_sec = img.section_of(SAVEDATA_VERSION_STR)
    sdv_ok = sdv_raw == b"SaveDataVersion\x00" and sdv_sec == ".rdata"
    sdv_code_xrefs = rip_xrefs_to(img, SAVEDATA_VERSION_STR)
    sdv_ptr_scan = scan_pointer_occurrences(img, SAVEDATA_VERSION_STR)
    sdv = {
        "string_va": hex(SAVEDATA_VERSION_STR),
        "string_section": sdv_sec,
        "string_bytes": sdv_raw.hex(),
        "rip_code_xrefs_in_text": [hex(v) for v in sdv_code_xrefs],
        "pointer_occurrences": [{"va": hex(p["va"]), "section": p["section"]} for p in sdv_ptr_scan],
        "metadata_records": [],
    }
    ev["savedata_version"] = sdv
    check(
        "savedata_version_literal_in_rdata",
        sdv_ok,
        {"va": hex(SAVEDATA_VERSION_STR), "section": sdv_sec, "bytes": sdv_raw.hex()},
    )
    check(
        "savedata_version_no_code_xref",
        sdv_code_xrefs == [],
        {"rip_code_xrefs": [hex(v) for v in sdv_code_xrefs],
         "note": "no instruction in .text addresses the SaveDataVersion literal directly"},
    )
    meta_vas = [p["va"] for p in sdv_ptr_scan]
    ptrs_ok = (
        meta_vas == list(SAVEDATA_VERSION_META_REFS)
        and all(p["section"] == ".rdata" for p in sdv_ptr_scan)
    )
    meta_records = []
    for ref in SAVEDATA_VERSION_META_REFS:
        rec = img.read(ref, 0x58)
        val_at_18 = struct.unpack_from("<Q", rec, 0x18)[0]
        array_dim = struct.unpack_from("<H", rec, 0x30)[0]
        offset_field = struct.unpack_from("<i", rec, 0x32)[0]
        meta_records.append(
            {
                "ref_va": hex(ref),
                "name_ptr": hex(struct.unpack_from("<Q", rec, 0x00)[0]),
                "value_at_plus_0x18": hex(val_at_18),
                "array_dim_at_plus_0x30": array_dim,
                "offset_at_plus_0x32": offset_field,
                "record_hex_0x58": rec.hex(),
            }
        )
    sdv["metadata_records"] = meta_records
    check(
        "savedata_version_metadata_pointers",
        ptrs_ok,
        {"pointers": sdv["pointer_occurrences"], "expected": [hex(v) for v in SAVEDATA_VERSION_META_REFS]},
    )
    offset_ok = all(
        r["name_ptr"] == hex(SAVEDATA_VERSION_STR)
        and r["value_at_plus_0x18"] == "0x3"
        and r["array_dim_at_plus_0x30"] == 1
        and r["offset_at_plus_0x32"] == 0x28
        for r in meta_records
    )
    check(
        "savedata_version_metadata_offset_0x28",
        offset_ok,
        {"records": meta_records,
         "note": "two .rdata metadata records point at the literal, carry value 3, ArrayDim=1 and field offset 0x28 (40)"},
    )

    # ------------------------------------------------------------------ F. default writes 19 / 1
    gd_lo, gd_hi, _gd_insns = fn_insns(GAMEDATA_DEFAULT_WRITE_FN)
    gd_ins = insn_at(img, md, GAMEDATA_DEFAULT_WRITE_VA)
    gd_load = insn_at(img, md, 0x144E06232)
    gd_ok = (
        gd_ins is not None
        and gd_ins["bytes"] == "c7402813000000"
        and gd_ins["mnem"] == "mov"
        and gd_ins["ops"] == "dword ptr [rax + 0x28], 0x13"
        and gd_load is not None
        and gd_load["bytes"] == "488b83d8030000"
        and gd_load["ops"] == "rax, qword ptr [rbx + 0x3d8]"
        and pdata.find(GAMEDATA_DEFAULT_WRITE_VA) == (GAMEDATA_DEFAULT_WRITE_FN, 0x144E062DF)
    )
    ev["gamedata_default"] = {
        "fn": hex(GAMEDATA_DEFAULT_WRITE_FN),
        "fn_bounds": [hex(gd_lo), hex(gd_hi)],
        "object_load": gd_load,
        "write": gd_ins,
        "note": "GameData/BCS_SaveGame sync path writes literal 19 (0x13) into [saveobj+0x28] (saveobj = [rbx+0x3d8])",
    }
    check(
        "gamedata_path_writes_literal_19_at_offset_0x28",
        gd_ok,
        {"fn": hex(GAMEDATA_DEFAULT_WRITE_FN), "object_load": gd_load, "write": gd_ins},
    )

    sd_lo, sd_hi, sd_insns = fn_insns(SYSTEMDATA_SLOT_FN)
    sd_ins = insn_at(img, md, SYSTEMDATA_DEFAULT_WRITE_VA)
    sd_create = insn_at(img, md, 0x144DBF862)
    sd_save = insn_at(img, md, 0x144DBF8A6)
    sd_load_slot = insn_at(img, md, 0x144DBF7C0)
    sd_class = insn_at(img, md, 0x144DBF7CF)
    sd_lit_vas = [i["va"] for i in sd_insns if i["rip"] == SYSTEMDATA_U16_LITERAL]
    lit_txt = img.read(SYSTEMDATA_U16_LITERAL, 22).decode("utf-16-le", "replace").split("\x00")[0]
    ctor_ok = (
        sd_ins is not None
        and sd_ins["bytes"] == "c7402801000000"
        and sd_ins["mnem"] == "mov"
        and sd_ins["ops"] == "dword ptr [rax + 0x28], 1"
        and sd_create is not None
        and sd_create["mnem"] == "call"
        and sd_create["ops"] == hex(CREATE_OBJ_HELPER)
        and sd_save is not None
        and sd_save["mnem"] == "call"
        and sd_save["ops"] == hex(WRAPPER_SAVE)
        and sd_load_slot is not None
        and sd_load_slot["mnem"] == "call"
        and sd_load_slot["ops"] == hex(LOAD_SLOT)
        and sd_class is not None
        and sd_class["mnem"] == "call"
        and sd_class["ops"] == hex(SYSTEM_SAVE_CLASS)
        and 0x144DBF777 in sd_lit_vas
        and 0x144DBF88C in sd_lit_vas
        and lit_txt == "SystemData"
        and pdata.find(SYSTEMDATA_DEFAULT_WRITE_VA) == (SYSTEMDATA_SLOT_FN, 0x144DBFB4F)
    )
    ev["systemdata_default"] = {
        "fn": hex(SYSTEMDATA_SLOT_FN),
        "fn_bounds": [hex(sd_lo), hex(sd_hi)],
        "systemdata_literal": {"va": hex(SYSTEMDATA_U16_LITERAL), "text": lit_txt, "lea_vas": [hex(v) for v in sd_lit_vas]},
        "create_helper_call": sd_create,
        "write": sd_ins,
        "save_wrapper_call": sd_save,
        "load_slot_call": sd_load_slot,
        "system_save_class_call": sd_class,
        "note": "SystemData slot function: loads SystemData.sav (0x1428905b0), creates new BCS_SystemSaveGame via 0x144dbc590 when absent, writes literal 1 into [newobj+0x28], then saves via 0x14289af20",
    }
    check(
        "systemdata_slot_fn_writes_literal_1_at_offset_0x28",
        ctor_ok,
        {
            "fn": hex(SYSTEMDATA_SLOT_FN),
            "create_helper_call": sd_create,
            "write": sd_ins,
            "save_wrapper_call": sd_save,
            "load_slot_call": sd_load_slot,
            "literal": {"va": hex(SYSTEMDATA_U16_LITERAL), "text": lit_txt, "lea_vas": [hex(v) for v in sd_lit_vas]},
        },
    )
    check(
        "metadata_offset_matches_default_write_offset",
        offset_ok and gd_ok and ctor_ok
        and all(r["offset_at_plus_0x32"] == 0x28 for r in meta_records)
        and gd_ins["ops"].startswith("dword ptr [rax + 0x28]")
        and sd_ins["ops"].startswith("dword ptr [rax + 0x28]"),
        {
            "metadata_offset": [r["offset_at_plus_0x32"] for r in meta_records],
            "gamedata_write": gd_ins["ops"],
            "systemdata_write": sd_ins["ops"],
            "inference": "offset +0x28 is the SaveDataVersion IntProperty field; defaults 19 (GameData) and 1 (SystemData) are set by game code, not by the generic writer",
        },
    )

    # ------------------------------------------------------------------ G. recovered schema + live capture cross-refs
    schema_path = repo / SCHEMA_JSON
    schema_rel = {}
    schema_ok = False
    if schema_path.is_file():
        sj = json.loads(schema_path.read_text(encoding="utf-8"))
        wd = sj.get("gvas_header", {}).get("writer_defaults", {})
        vp = sj.get("validation_policy", {})
        schema_rel = {
            "file": SCHEMA_JSON.as_posix(),
            "writer_defaults": wd,
            "strict_policy": vp.get("strict_policy"),
            "tolerant_policy": vp.get("tolerant_policy"),
        }
        schema_ok = (
            wd.get("file_version") == 3
            and wd.get("custom_version_format") == 3
            and vp.get("strict_policy", {}).get("file_version") == "exactly 3"
            and vp.get("tolerant_policy", {}).get("max_file_version_sanity") is None
        )
    ev["recovered_schema_cross_ref"] = schema_rel
    check(
        "recovered_schema_matches_exe_writer_defaults",
        schema_ok,
        schema_rel,
    )

    audit_path = repo / LIVE_AUDIT_OUT
    audit_rel = {}
    audit_ok = False
    if audit_path.is_file():
        raw_audit = audit_path.read_bytes()
        aj = json.loads(raw_audit.decode("utf-8"))
        g = aj.get("gvas", {})

        def sdv_value(name):
            for p in g.get(name, {}).get("independent", {}).get("properties", []):
                if p.get("name") == "SaveDataVersion":
                    return p.get("value")
            return None

        def hdr_fv(name):
            return g.get(name, {}).get("independent", {}).get("file_version")

        audit_rel = {
            "file": LIVE_AUDIT_OUT.as_posix(),
            "sha256": hashlib.sha256(raw_audit).hexdigest(),
            "GameData_live.sav": {"SaveDataVersion": sdv_value("GameData_live.sav"), "file_version": hdr_fv("GameData_live.sav")},
            "GameData_live_run2.sav": {"SaveDataVersion": sdv_value("GameData_live_run2.sav"), "file_version": hdr_fv("GameData_live_run2.sav")},
            "SystemData.sav": {"SaveDataVersion": sdv_value("SystemData.sav"), "file_version": hdr_fv("SystemData.sav")},
        }
        audit_ok = (
            sdv_value("GameData_live.sav") == 19
            and sdv_value("GameData_live_run2.sav") == 19
            and sdv_value("SystemData.sav") == 1
            and hdr_fv("GameData_live.sav") == 3
            and hdr_fv("SystemData.sav") == 3
        )
    ev["live_capture_cross_ref"] = audit_rel
    check(
        "live_original_captures_match_default_writes",
        audit_ok,
        audit_rel,
    )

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
    print(f"fix10 agent19 GVAS writer probe: {passed}/{len(checks)} checks passed")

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
