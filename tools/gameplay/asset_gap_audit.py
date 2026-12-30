#!/usr/bin/env python3
"""Deterministic evidence audit for task p59 (known original-content gaps).

Re-derives every p59 finding from committed repository artifacts and the
original Windows UE 5.8 shipping executable using only the Python standard
library (raw PE section mapping, no disassembler dependency):

  * CS_EVENT_060_00: absent cooked package + dangling RunScript in
    CS_Serach_ConfirmFinishSearch under the DemoBuild+HasKey case, with the
    native BCS_ChobiCondition_DemoBuild evaluator resolving to an always-false
    `xor al, al; ret` stub (dead reference, unreachable branch);
  * T_SRS_G_NoGradient: real cooked 512x1 white Texture2D, IoStore package,
    texture inventory/semantics, bundle manifest entry and material bindings
    (present asset, not a gap);
  * Rule 0010 (DA_FamSkillItem_0010): disabled Fam skill placeholder with no
    effects/objects, missing SYS_01RUL_10_00/01 localization, omitted from the
    main rule list, game level pools and CS_Battle_FamRule_Suggest switch;
  * legacy disabled skill placeholders DA_SkillItem_0006/0007/0008 and their
    current BCS_KeyItemDataAsset replacements;
  * native bIsEnabled filter in BCS_PlayerProgressSubsystem (registration ->
    constructor -> vtable slot -> AssetRegistry enumeration / property lookup);
  * all 20 gaps in analysis/gameplay/fam_runtime_manifest.json, classified
    with required port handling, owner routing and next probes.

Usage (from the repository root):
    python tools/gameplay/asset_gap_audit.py
    python tools/gameplay/asset_gap_audit.py --check
    python tools/gameplay/asset_gap_audit.py --exe PATH/TO/Win64-Shipping.exe

Default mode writes analysis/asset_gap_audit.json.  --check compares the
generated JSON with the committed file and never writes.  The script exits
non-zero on any failed evidence check or output mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(os.environ.get(
    "DG_ORIGINAL_EXE",
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
))
OUTPUT_REL = Path("analysis/asset_gap_audit.json")
EXPECTED_EXE_BYTES = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

CHECKS: list[dict] = []


class AuditError(Exception):
    pass


def check(cid: str, ok: bool, detail: str = "") -> bool:
    ok = bool(ok)
    CHECKS.append({"id": cid, "ok": ok, "detail": str(detail)})
    return ok


def require(cid: str, cond: bool, detail: str = "") -> None:
    if not check(cid, cond, detail):
        raise AuditError(f"{cid}: {detail}")


def load_json(rel: str):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def load_jsonl(rel: str):
    return [json.loads(line) for line in
            (REPO_ROOT / rel).read_text(encoding="utf-8").splitlines() if line.strip()]


def refs_to(va: int) -> str:
    return f"#/objects/{va}"


class PEImage:
    """Minimal read-only PE32+ image mapper anchored at ImageBase."""

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise AuditError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe:pe + 4] != b"PE\x00\x00":
            raise AuditError("not a PE file (missing PE signature)")
        self.machine = struct.unpack_from("<H", self.data, pe + 4)[0]
        nsec = struct.unpack_from("<H", self.data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", self.data, pe + 20)[0]
        opt = pe + 24
        self.magic = struct.unpack_from("<H", self.data, opt)[0]
        if self.magic != 0x20B:
            raise AuditError(f"expected PE32+ (0x20b), got {self.magic:#x}")
        self.base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.sections = []
        so = opt + opt_size
        for i in range(nsec):
            o = so + 40 * i
            name = self.data[o:o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append((name, va, vsize, rawsize, rawptr))

    def offset(self, va: int):
        rva = va - self.base
        for _name, sec_va, vsize, rawsize, rawptr in self.sections:
            if sec_va <= rva < sec_va + max(vsize, rawsize):
                delta = rva - sec_va
                if delta >= rawsize:
                    return None
                off = rawptr + delta
                return off if off < len(self.data) else None
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        if off is None:
            return b""
        return self.data[off:off + n]

    def u64(self, va: int):
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    def ascii_at(self, va: int, maxlen: int = 256) -> str:
        b = self.read(va, maxlen)
        return b.split(b"\x00", 1)[0].decode("ascii", "replace")

    def utf16_at(self, va: int, maxlen: int = 256) -> str:
        b = self.read(va, maxlen * 2)
        raw = bytearray()
        for i in range(0, len(b) - 1, 2):
            if b[i] == 0 and b[i + 1] == 0:
                break
            raw += b[i:i + 2]
        return bytes(raw).decode("utf-16le", "replace")

    def leas(self, start: int, length: int):
        """Return (insn_va, rex, target) for RIP-relative lea r64, [rip+disp32]."""
        b = self.read(start, length)
        out = []
        for i in range(len(b) - 7):
            if 0x40 <= b[i] <= 0x4F and b[i + 1] == 0x8D and (b[i + 2] & 0xC7) == 0x05:
                disp = struct.unpack_from("<i", b, i + 3)[0]
                target = (start + i + 7 + disp) & 0xFFFFFFFFFFFFFFFF
                out.append((start + i, b[i], target))
        return out

    def calls(self, start: int, length: int):
        """Return (call_va, target) for E8 rel32 calls inside [start, start+length)."""
        b = self.read(start, length)
        out = []
        for i in range(len(b) - 5):
            if b[i] == 0xE8:
                rel = struct.unpack_from("<i", b, i + 1)[0]
                out.append((start + i, (start + i + 5 + rel) & 0xFFFFFFFFFFFFFFFF))
        return out

    def text_calls_to(self, target: int):
        sec = next((s for s in self.sections if s[0] == ".text"), None)
        if sec is None:
            raise AuditError("no .text section")
        _name, va, _vsize, rawsize, rawptr = sec
        buf = self.data[rawptr:rawptr + rawsize]
        hits = []
        for i in range(len(buf) - 5):
            if buf[i] == 0xE8:
                rel = struct.unpack_from("<i", buf, i + 1)[0]
                call_va = self.base + va + i
                if call_va + 5 + rel == target:
                    hits.append(call_va)
        return hits


def resolve_thunk(img: PEImage, thunk_va: int, ctor_va: int):
    """Match the ctor tail-jump thunk (0F 85 jne or E9 jmp) to ctor_va."""
    b = img.read(thunk_va, 32)
    for i in range(len(b) - 5):
        if b[i] == 0xE9:
            target = (thunk_va + i + 5 + struct.unpack_from("<i", b, i + 1)[0]) & 0xFFFFFFFFFFFFFFFF
            if target == ctor_va:
                return True, f"jmp at {thunk_va + i:#x} -> {target:#x}"
    for i in range(len(b) - 6):
        if b[i] == 0x0F and b[i + 1] == 0x85:
            target = (thunk_va + i + 6 + struct.unpack_from("<i", b, i + 2)[0]) & 0xFFFFFFFFFFFFFFFF
            if target == ctor_va:
                return True, f"jne at {thunk_va + i:#x} -> {target:#x}"
    return False, b[:20].hex()


# --------------------------------------------------------------------------
# Native executable evidence
# --------------------------------------------------------------------------

def audit_native(exe_path: Path) -> dict:
    require("exe.exists", exe_path.is_file(), str(exe_path))
    img = PEImage(exe_path)
    raw = img.data
    size = len(raw)
    sha = hashlib.sha256(raw).hexdigest()
    require("exe.bytes", size == EXPECTED_EXE_BYTES, f"bytes={size}")
    require("exe.sha256", sha == EXPECTED_EXE_SHA256, f"sha256={sha}")
    require("exe.pe64", img.machine == 0x8664 and img.base == 0x140000000,
            f"machine={img.machine:#x} base={img.base:#x}")
    check("exe.sha256_committed", True, f"{size} bytes sha256={sha}")

    # Class registry cross-check against analysis/gameplay/classes.json.
    classes = load_json("analysis/gameplay/classes.json")
    cls = {c["name"]: c for c in classes["native_classes"]["classes"]}
    require("classes.count", len(cls) == 533, f"native_classes={len(cls)}")

    def class_entry(name: str, reg: str):
        entry = cls.get(name)
        require(f"classes.{name}", entry is not None, name)
        refl = entry.get("reflection", {})
        require(f"classes.{name}.reg", refl.get("registration_func_va") == reg,
                f"registration_func_va={refl.get('registration_func_va')} expected={reg}")
        return refl

    # --- BCS_ChobiCondition_DemoBuild: always-false evaluator -------------
    demo_reg, demo_name = 0x144CDE7F0, 0x1478966A0
    demo_thunk, demo_ctor, demo_vtable, demo_slot = 0x144CE1CC0, 0x144D90F50, 0x1478963F0, 0x144D90F80
    demo_refl = class_entry("BCS_ChobiCondition_DemoBuild", "0x144cde7f0")
    require("native.demo.record", demo_refl.get("record_file_offset") == "0x78848b0"
            and demo_refl.get("class_slot_va") == "0x148afbd90", json.dumps(demo_refl, sort_keys=True))
    reg_leas = img.leas(demo_reg, 225)
    require("native.demo.reg_name_lea", any(t == demo_name for _, _, t in reg_leas),
            f"targets={[hex(t) for _, _, t in reg_leas]}")
    require("native.demo.reg_name_text", img.utf16_at(demo_name) == "BCS_ChobiCondition_DemoBuild",
            img.utf16_at(demo_name))
    require("native.demo.reg_thunk_lea", any(t == demo_thunk for _, _, t in reg_leas),
            f"thunk={demo_thunk:#x}")
    ok, detail = resolve_thunk(img, demo_thunk, demo_ctor)
    require("native.demo.thunk", ok, detail)
    ctor_leas = img.leas(demo_ctor, 0x60)
    require("native.demo.ctor_vtable", any(t == demo_vtable for _, _, t in ctor_leas),
            f"targets={[hex(t) for _, _, t in ctor_leas]}")
    slot_val = img.u64(demo_vtable + 84 * 8)
    require("native.demo.slot84", slot_val == demo_slot,
            f"vtable={demo_vtable:#x} slot84@{demo_vtable + 84 * 8:#x}={slot_val and hex(slot_val)}")
    jmp = img.read(demo_slot, 5)
    jmp_target = demo_slot + 5 + struct.unpack_from("<i", jmp, 1)[0]
    require("native.demo.slot_jmp", jmp[0] == 0xE9 and jmp_target == 0x144480680,
            f"bytes={jmp.hex()} target={jmp_target:#x}")
    stub = img.read(0x144480680, 3)
    require("native.demo.eval_stub", stub == b"\x32\xc0\xc3",
            f"bytes@{0x144480680:#x}={stub.hex()} (xor al,al; ret)")
    stub_calls = img.text_calls_to(0x144480680)
    require("native.demo.eval_stub_callsites", len(stub_calls) == 98,
            f"call_sites={len(stub_calls)}")

    # --- BCS_ChobiCondition_HasKey: real key-list evaluator ---------------
    haskey_reg, haskey_name = 0x144CE0390, 0x147899960
    haskey_thunk, haskey_ctor, haskey_vtable, haskey_slot = 0x144CE1DD0, 0x144D91C70, 0x1478996B0, 0x144D91CB0
    haskey_refl = class_entry("BCS_ChobiCondition_HasKey", "0x144ce0390")
    require("native.haskey.record", haskey_refl.get("record_file_offset") == "0x78879a8"
            and haskey_refl.get("class_slot_va") == "0x148afc078", json.dumps(haskey_refl, sort_keys=True))
    reg_leas = img.leas(haskey_reg, 225)
    require("native.haskey.reg_name_lea", any(t == haskey_name for _, _, t in reg_leas),
            f"targets={[hex(t) for _, _, t in reg_leas]}")
    require("native.haskey.reg_name_text", img.utf16_at(haskey_name) == "BCS_ChobiCondition_HasKey",
            img.utf16_at(haskey_name))
    require("native.haskey.reg_thunk_lea", any(t == haskey_thunk for _, _, t in reg_leas),
            f"thunk={haskey_thunk:#x}")
    ok, detail = resolve_thunk(img, haskey_thunk, haskey_ctor)
    require("native.haskey.thunk", ok, detail)
    ctor_leas = img.leas(haskey_ctor, 0x60)
    require("native.haskey.ctor_vtable", any(t == haskey_vtable for _, _, t in ctor_leas),
            f"targets={[hex(t) for _, _, t in ctor_leas]}")
    slot_val = img.u64(haskey_vtable + 84 * 8)
    require("native.haskey.slot84", slot_val == haskey_slot,
            f"vtable={haskey_vtable:#x} slot84@{haskey_vtable + 84 * 8:#x}={slot_val and hex(slot_val)}")
    require("native.haskey.not_stub", img.read(haskey_slot, 3) != b"\x32\xc0\xc3",
            f"slot_bytes={img.read(haskey_slot, 12).hex()}")

    # --- BCS_PlayerProgressSubsystem: native bIsEnabled filter ------------
    pps_reg, pps_name = 0x144CFBA40, 0x147919BD0
    pps_thunk, pps_ctor, pps_vtable, pps_slot_addr = 0x144D0F5C0, 0x144D11460, 0x14790B3C0, 0x14790B668
    pps_method, filter_fn = 0x144E0C060, 0x144E06B10
    pps_refl = class_entry("BCS_PlayerProgressSubsystem", "0x144cfba40")
    require("native.pps.record", pps_refl.get("record_file_offset") == "0x78fb0b0"
            and pps_refl.get("class_slot_va") == "0x148afe418", json.dumps(pps_refl, sort_keys=True))
    item_refl = class_entry("BCS_SkillItemDataAsset", "0x144cff420")
    require("native.skillitem.record", item_refl.get("record_file_offset") == "0x78ef720",
            json.dumps(item_refl, sort_keys=True))
    blind_refl = class_entry("BCS_FamSkillAbility_BlindShuffleTricks", "0x144cea9a0")
    require("native.blindshuffle.record", blind_refl.get("record_file_offset") == "0x78aed10",
            json.dumps(blind_refl, sort_keys=True))

    reg_leas = img.leas(pps_reg, 225)
    require("native.pps.reg_name_lea", any(t == pps_name for _, _, t in reg_leas),
            f"targets={[hex(t) for _, _, t in reg_leas]}")
    require("native.pps.reg_name_text", img.utf16_at(pps_name) == "BCS_PlayerProgressSubsystem",
            img.utf16_at(pps_name))
    require("native.pps.reg_thunk_lea", any(t == pps_thunk for _, _, t in reg_leas),
            f"thunk={pps_thunk:#x}")
    ok, detail = resolve_thunk(img, pps_thunk, pps_ctor)
    require("native.pps.thunk", ok, detail)
    ctor_leas = img.leas(pps_ctor, 0x60)
    require("native.pps.ctor_vtable", any(t == pps_vtable for _, _, t in ctor_leas),
            f"targets={[hex(t) for _, _, t in ctor_leas]}")
    slot_val = img.u64(pps_slot_addr)
    require("native.pps.vtable_slot", slot_val == pps_method and
            (pps_slot_addr - pps_vtable) == 85 * 8,
            f"vtable={pps_vtable:#x} slot@{pps_slot_addr:#x}={slot_val and hex(slot_val)}")
    calls = img.calls(pps_method, 0x120)
    call_sites = [a for a, t in calls if t == filter_fn]
    require("native.pps.method_calls_filter", call_sites == [0x144E0C141],
            f"calls={[hex(a) for a in call_sites]}")
    text_calls = img.text_calls_to(filter_fn)
    require("native.filter.unique_callsite", text_calls == [0x144E0C141],
            f"text_calls={[hex(a) for a in text_calls]}")

    fn_start, fn_len = filter_fn, 0x7E2
    fn_leas = img.leas(fn_start, fn_len)
    name_va = 0x147392BC0
    name_leas = [a for a, _m, t in fn_leas if t == name_va]
    require("native.filter.bisenabled_lea_xrefs", name_leas == [0x144E06C1B, 0x144E06FAC],
            f"xrefs={[hex(a) for a in name_leas]}")
    prop_name = img.ascii_at(name_va)
    require("native.filter.bisenabled_string", prop_name == "bIsEnabled", prop_name)
    require("native.filter.bisenabled_len10", img.read(0x144E06C22, 5) == b"\xba\x0a\x00\x00\x00",
            f"bytes={img.read(0x144E06C22, 5).hex()}")
    fn_calls = img.calls(fn_start, fn_len)
    def call_sites_to(target):
        return [a for a, t in fn_calls if t == target]
    static_class_calls = call_sites_to(0x144CFF420)
    add_calls = call_sites_to(0x144E03FF0)
    guard_calls = call_sites_to(0x144480680)
    require("native.filter.class_staticcalls", static_class_calls == [0x144E06F33, 0x144E07194],
            f"calls={[hex(a) for a in static_class_calls]}")
    require("native.filter.add_calls", add_calls == [0x144E06ECB, 0x144E0726A],
            f"calls={[hex(a) for a in add_calls]}")
    require("native.filter.guard_calls", guard_calls == [0x144E06C08, 0x144E06F99],
            f"calls={[hex(a) for a in guard_calls]}")

    return {
        "path_name": "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        "bytes": size,
        "sha256": sha,
        "image_base": hex(img.base),
        "demobuild": {
            "registration_func_va": hex(demo_reg),
            "class_name_va": hex(demo_name),
            "ctor_thunk_va": hex(demo_thunk),
            "ctor_va": hex(demo_ctor),
            "vtable_va": hex(demo_vtable),
            "slot_index": 84,
            "slot_va": hex(demo_vtable + 84 * 8),
            "evaluate_va": hex(demo_slot),
            "evaluate_bytes": img.read(demo_slot, 5).hex(),
            "jmp_target_va": hex(0x144480680),
            "stub_bytes": stub.hex(),
            "stub_semantics": "xor al, al; ret (unconditionally false)",
            "stub_call_sites_in_text": len(stub_calls),
        },
        "haskey": {
            "registration_func_va": hex(haskey_reg),
            "class_name_va": hex(haskey_name),
            "ctor_thunk_va": hex(haskey_thunk),
            "ctor_va": hex(haskey_ctor),
            "vtable_va": hex(haskey_vtable),
            "slot_index": 84,
            "slot_va": hex(haskey_vtable + 84 * 8),
            "evaluate_va": hex(haskey_slot),
            "evaluate_bytes": img.read(haskey_slot, 12).hex(),
        },
        "player_progress_subsystem_bIsEnabled_filter": {
            "class": "BCS_PlayerProgressSubsystem",
            "registration_func_va": hex(pps_reg),
            "class_name_va": hex(pps_name),
            "ctor_thunk_va": hex(pps_thunk),
            "ctor_va": hex(pps_ctor),
            "vtable_va": hex(pps_vtable),
            "vtable_slot_va": hex(pps_slot_addr),
            "vtable_slot_index": 85,
            "vtable_method_va": hex(pps_method),
            "filter_function_va": hex(filter_fn),
            "filter_function_span_bytes": fn_len,
            "filter_called_from": [hex(a) for a in call_sites],
            "text_call_sites": [hex(a) for a in text_calls],
            "property_name_va": hex(name_va),
            "property_name": prop_name,
            "property_name_length": 10,
            "property_name_lea_xrefs": [hex(a) for a in name_leas],
            "property_lookup_call": "0x141303e40",
            "base_class_staticclass_call": "0x144cff420 (BCS_SkillItemDataAsset::StaticClass)",
            "base_class_staticclass_call_sites": [hex(a) for a in static_class_calls],
            "asset_add_call": "0x144e03ff0",
            "asset_add_call_sites": [hex(a) for a in add_calls],
            "editor_guard_call": "0x144480680",
            "editor_guard_call_sites": [hex(a) for a in guard_calls],
            "interpretation": "BCS_PlayerProgressSubsystem vtable method enumerates AssetRegistry entries of BCS_SkillItemDataAsset (base class of BCS_FamSkillItemDataAsset), looks up the bIsEnabled property FName and adds filtered assets to a subsystem container; disabled assets (Fam 0005/0010/0016, legacy skill 0006/0007/0008) are excluded from that enabled-item container.",
        },
    }

# --------------------------------------------------------------------------
# CS_EVENT_060_00: absent package + dangling reference under false DemoBuild
# --------------------------------------------------------------------------

def audit_cs_event_060_00() -> dict:
    pkgs = load_jsonl("analysis/iostore/packages.jsonl")
    pkg_types = Counter(r["package_type"] for r in pkgs)
    require("iostore.packages_total", len(pkgs) == 4201, f"rows={len(pkgs)}")
    require("iostore.package_types", pkg_types == Counter({"uasset": 4179, "umap": 22}),
            f"types={dict(pkg_types)}")
    require("iostore.cs_event_060_00_absent",
            not any("CS_EVENT_060_00" in r["package_path"] for r in pkgs), "0 package paths")
    event060 = [(r["package_id"], r["package_path"].rsplit("/", 1)[-1])
                for r in pkgs if "/Event/EVENT_060/" in r["package_path"]]
    require("iostore.event_060_only_060_01", event060 == [("eec75e34986ff1cf", "CS_EVENT_060_01")],
            f"event_060={event060}")

    pak_lines = (REPO_ROOT / "analysis/pak/pak_entries.tsv").read_text(
        encoding="utf-8", errors="replace").splitlines()
    require("pak.header", pak_lines and pak_lines[0].startswith("path\t"), pak_lines[0][:60] if pak_lines else "")
    pak_rows = pak_lines[1:]
    pak_hits_00 = sum(1 for line in pak_rows if "CS_EVENT_060_00" in line)
    pak_hits_01 = sum(1 for line in pak_rows if "CS_EVENT_060_01" in line)
    require("pak.rows", len(pak_rows) == 4633, f"rows={len(pak_rows)}")
    require("pak.cs_event_060_00_absent", pak_hits_00 == 0, f"hits={pak_hits_00}")
    require("pak.cs_event_060_01_absent_from_pak_table", pak_hits_01 == 0, f"hits={pak_hits_01}")

    refs = load_json("analysis/gameplay/extracted/references_report.json")
    unresolved = refs.get("unresolved", [])
    require("refs.unresolved", unresolved == [
        "/Engine/EngineResources/Black",
        "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00",
        "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
    ], json.dumps(unresolved))
    require("refs.summary", refs["summary"]["uniqueExternalReferences"] == 717
            and refs["summary"]["resolvedToUassetPackages"] == 705
            and refs["summary"]["resolvedToUmapMaps"] == 9,
            json.dumps(refs["summary"], sort_keys=True))

    decoded = load_json("analysis/gameplay/event_scripts_decoded.json")
    require("decoded.counts", decoded["counts"]["assets"] == 126
            and decoded["counts"]["exports_failed"] == 0 and decoded["counts"]["errors"] == 0,
            json.dumps(decoded["counts"], sort_keys=True))
    hit_assets = []
    for asset in decoded["assets"]:
        text = json.dumps(asset, ensure_ascii=False)
        if "CS_EVENT_060_00" in text:
            hit_assets.append((asset.get("event_script_relative_path"), asset.get("asset_path"),
                               text.count("CS_EVENT_060_00")))
    require("decoded.060_00_only_dangling_ref",
            hit_assets == [("Search/CS_Serach_ConfirmFinishSearch",
                            "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch", 2)],
            json.dumps(hit_assets))
    require("decoded.no_060_00_asset", not any(
        "CS_EVENT_060_00" in (a.get("event_script_relative_path") or "") or
        "CS_EVENT_060_00" in (a.get("asset_path") or "") for a in decoded["assets"]),
        "0 asset paths")
    hit_01 = {a.get("event_script_relative_path"): json.dumps(a, ensure_ascii=False).count("CS_EVENT_060_01")
              for a in decoded["assets"] if "CS_EVENT_060_01" in json.dumps(a, ensure_ascii=False)}
    require("decoded.060_01_refs", hit_01 == {
        "Event/EVENT_060/CS_EVENT_060_01": 3,
        "Event/EVENT_070/CS_EVENT_070_00": 2,
    }, json.dumps(hit_01, sort_keys=True))

    search = load_json("analysis/gameplay/extracted/event_scripts/search.json")
    search_asset = next(a for a in search["assets"] if a.get("name") == "CS_Serach_ConfirmFinishSearch")
    obs = search_asset["objects"]
    require("search.asset_count", len(search["assets"]) == 27 and len(obs) == 50,
            f"assets={len(search['assets'])} objects={len(obs)}")

    def ref_list(obj, key):
        return [r["$ref"] for r in (obj.get("properties") or {}).get(key, [])]

    def script_path(obj):
        return obj["properties"]["Script"]["Path"]["asset"].rsplit("/", 1)[-1]

    o43 = obs["43"]
    require("search.if43", o43["className"] == "CBS_Command_If" and
            ref_list(o43, "Conditions") == ["#/objects/11"] and
            ref_list(o43, "ThenCommands") == ["#/objects/8"] and
            "#/objects/49" in ref_list(o43, "ElseCommands"), json.dumps(o43, ensure_ascii=False))
    require("search.faminroom11", obs["11"]["className"] == "BCS_ChobiCondition_FamInRoom", obs["11"]["name"])
    o8 = obs["8"]
    require("search.blackbelt8", o8["className"] == "BCS_ChobiCommand_ShowBlackBelt" and
            o8["properties"]["Text"] == {"table": "DA_LocalizeTextData_UI", "key": "SYS_BAR_FAMROOM_STOOL"},
            json.dumps(o8["properties"], ensure_ascii=False))
    o49 = obs["49"]
    require("search.switch49", o49["className"] == "CBS_Command_Switch" and
            ref_list(o49, "Cases") == [f"#/objects/{i}" for i in (20, 21, 22, 23, 24)],
            json.dumps(o49["properties"], ensure_ascii=False))
    o20 = obs["20"]
    require("search.case0_demobuild_gold", o20["className"] == "CBS_Command_Case" and
            ref_list(o20, "Conditions") == ["#/objects/10", "#/objects/15"] and
            ref_list(o20, "Commands") == ["#/objects/37", "#/objects/44"],
            json.dumps(o20["properties"], ensure_ascii=False))
    require("search.demo_cond10", obs["10"]["className"] == "BCS_ChobiCondition_DemoBuild" and
            (obs["10"].get("properties") or {}) == {}, json.dumps(obs["10"], ensure_ascii=False))
    require("search.gold_cond15", obs["15"]["className"] == "BCS_ChobiCondition_HasKey" and
            obs["15"]["properties"].get("KeyItemID") == "KEY_GOLD", json.dumps(obs["15"]["properties"]))
    require("search.dangling_runscript44", obs["44"]["className"] == "CBS_Command_RunScript" and
            script_path(obs["44"]) == "CS_EVENT_060_00",
            json.dumps(obs["44"]["properties"], ensure_ascii=False))
    expected_cases = {
        "21": ("KEY_SILVER", 0, "CS_EVENT_040_00"),
        "22": ("KEY_GOLD", 2, "CS_EVENT_070_00"),
        "23": ("BOTH", 3, "CS_EVENT_120_00"),
        "24": ("DEFAULT", None, "CS_Search_FamTalk_Normal"),
    }
    case_evidence = {}
    for obj_id, (kind, level, target) in expected_cases.items():
        ob = obs[obj_id]
        cmds = [obs[r["$ref"].rsplit("/", 1)[-1]] for r in ob["properties"].get("Commands", [])]
        run = next(c for c in cmds if c["className"] == "CBS_Command_RunScript")
        require(f"search.case_{obj_id}_target", script_path(run) == target,
                f"obj={obj_id} target={script_path(run)} expected={target}")
        if kind == "DEFAULT":
            require("search.case24_default", (ob.get("properties") or {}).get("Conditions") is None,
                    json.dumps(ob.get("properties"), ensure_ascii=False))
        case_evidence[obj_id] = target

    event = load_json("analysis/gameplay/extracted/event_scripts/event.json")
    ev070 = next(a for a in event["assets"] if a.get("name") == "CS_EVENT_070_00")
    ev070_run = [o for o in ev070["objects"].values() if o and o.get("className") == "CBS_Command_RunScript"]
    ev070_targets = [o["properties"]["Script"]["Path"]["asset"].rsplit("/", 1)[-1] for o in ev070_run]
    require("event.070_calls_060_01", "CS_EVENT_060_01" in ev070_targets, str(ev070_targets))
    ev060 = next(a for a in event["assets"] if a.get("name") == "CS_EVENT_060_01")
    require("event.060_01_present", ev060.get("className") == "CBS_ScriptAsset", ev060.get("className"))

    return {
        "classification": "dead_reference_confirmed",
        "confidence": "confirmed",
        "summary": "CS_EVENT_060_00 is absent from the shipping Windows build; its only reference is an unreachable RunScript under the DemoBuild+HasKey case in CS_Serach_ConfirmFinishSearch because BCS_ChobiCondition_DemoBuild::Evaluate returns false unconditionally.",
        "evidence": {
            "iostore_packages_total": len(pkgs),
            "iostore_types": dict(pkg_types),
            "cs_event_060_00_package_matches": 0,
            "event_060_packages": [{"package_id": pid, "asset": name} for pid, name in event060],
            "cs_event_060_01_package_id": "eec75e34986ff1cf",
            "pak_table_rows": len(pak_rows),
            "pak_cs_event_060_00_hits": pak_hits_00,
            "references_report_unresolved": unresolved,
            "decoded_assets": 126,
            "decoded_060_00_hits": [{"script": r, "asset_path": ap, "occurrences": n} for r, ap, n in hit_assets],
            "dangling_site": {
                "script": "Search/CS_Serach_ConfirmFinishSearch",
                "asset": "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch",
                "package_id": "e4317e05c96583c7",
                "export_index": 44,
                "path": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
                "if_export": 43,
                "switch_export": 49,
                "case_export": 20,
                "conditions": ["DemoBuild (export 10)", "HasKey KEY_GOLD (export 15)"],
                "else_chain": ["FamInRoom ShowBlackBelt -> Switch 49 -> cases 20..24"],
            },
            "switch_cases": {
                "0_export20": "DemoBuild + HasKey(KEY_GOLD) -> CS_EVENT_060_00 (UNREACHABLE: DemoBuild always false)",
                "1_export21": "HasKey(KEY_SILVER) + GameLevel default -> CS_EVENT_040_00",
                "2_export22": "HasKey(KEY_GOLD) + GameLevel Value=2 -> CS_EVENT_070_00",
                "3_export23": "GameLevel Value=3 + HasKey(KEY_SILVER) + HasKey(KEY_GOLD) -> CS_EVENT_120_00",
                "4_export24": "default (no conditions) -> CS_Search_FamTalk_Normal",
            },
            "sibling_060_01_referenced_by": ["Event/EVENT_070/CS_EVENT_070_00 RunScript (export 43)"],
            "native_condition_proof": "BCS_ChobiCondition_DemoBuild vtable slot 84 = 0x144d90f80: jmp 0x144480680; 0x144480680 = 32 c0 c3 (xor al,al; ret); see native.demobuild",
        },
        "required_port_handling": [
            "Do not author, recover, or substitute CS_EVENT_060_00 content; the package does not exist in the shipping build.",
            "Implement BCS_ChobiCondition_DemoBuild Evaluate as unconditional false (native 0x144480680 xor al,al; ret), so the DemoBuild+HasKey RunScript branch of CS_Serach_ConfirmFinishSearch can never execute.",
            "Keep CS_EVENT_060_01 as the real EVENT_060 script (called by CS_EVENT_070_00); do not alias 060_00 to 060_01.",
            "Remove stale missing_asset/EventScriptMissing handling for the stool DemoBuild branch in search_collection.cpp U14 once p08 migrates the tree; no runtime error should surface for unreachable branch 0.",
        ],
        "next_probe": "None for content recovery (confirmed absent). Optional runtime confirmation: breakpoint/log at CS_Serach_ConfirmFinishSearch switch case evaluation to observe condition false; not required to unblock port.",
    }


# --------------------------------------------------------------------------
# T_SRS_G_NoGradient: present 512x1 texture, not missing
# --------------------------------------------------------------------------

def audit_nogradient() -> dict:
    pkg_path = "/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient"
    pkgs = load_jsonl("analysis/iostore/packages.jsonl")
    ng_pkgs = [r for r in pkgs if r["package_path"] == pkg_path]
    require("nogradient.iostore", len(ng_pkgs) == 1, f"matches={len(ng_pkgs)}")
    pkg = ng_pkgs[0]
    require("nogradient.package_fields",
            pkg["package_id"] == "ac42cb88106d1c54" and pkg["package_type"] == "uasset"
            and pkg["container_file"] == "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            f"package_id={pkg['package_id']} type={pkg['package_type']}")
    chunks = [(c["type"], c["offset"], c["length"], c["compressed"]) for c in pkg["chunks"]]
    require("nogradient.chunks", chunks == [
        ("ExportBundleData", 246546432, 1490, True),
        ("BulkData", 1365049344, 3584, True),
    ], str(chunks))

    ti = load_json("analysis/textures/texture_inventory.json")
    texs = [t for t in ti["textures"] if t.get("export_name") == "T_SRS_G_NoGradient"]
    require("nogradient.texture_inventory", len(texs) == 1, f"matches={len(texs)}")
    tex = texs[0]
    expected_tex = {
        "asset_path": pkg_path,
        "export_class": "UTexture2D",
        "asset_class": "Texture2D",
        "status": "extracted",
        "width": 512,
        "height": 1,
        "slices": 1,
        "output_width": 512,
        "output_height": 1,
        "container_format": "PF_B8G8R8A8",
        "decoded_pixel_format": "PF_B8G8R8A8",
        "mip_count": 10,
        "converted_filename": "_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.png",
        "converted_bytes": 99,
        "sha256": "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e",
    }
    for key, expected in expected_tex.items():
        require(f"nogradient.inventory.{key}", tex.get(key) == expected,
                f"got={tex.get(key)!r} expected={expected!r}")

    sem = load_json("analysis/textures/texture_semantics.json")
    entry = sem["entries"].get(pkg_path)
    require("nogradient.semantics", entry == {
        "srgb": True, "srgb_explicit": False, "compression": None, "lod_group": None,
        "never_stream": False, "virtual_texture": False, "pixel_format": "PF_B8G8R8A8",
        "mip_count": 10, "class": "Texture2D",
    }, json.dumps(entry, sort_keys=True))

    bundle = load_json("analysis/bundle/manifest.json")
    entries = bundle["entries"]
    require("nogradient.bundle_count", len(entries) == 2633, f"entries={len(entries)}")
    bentry = entries[1371]
    require("nogradient.bundle_entry", bentry == {
        "path": "textures/fab/stylizedrenderingsystem/textures/gradients/t_srs_g_nogradient",
        "type": "texture", "format": "bgra8", "storage": "pack", "pack": "textures",
        "offset": 1053437440, "size": 4092, "raw_size": 4092, "codec": "none",
        "align": 256, "residency": "ondemand", "priority": 128, "gpu_direct": True,
        "sha256": "aa42d1223310c839aafe27a1ef5709396349d0f6abbe4a4b3c5d991ee293dbb0",
        "meta": {"height": 1, "mip_count": 10, "pitch_bytes": 2048, "pixel_format": "bgra8",
                 "srgb": True, "width": 512},
    }, json.dumps(bentry, sort_keys=True))

    mi = load_json("analysis/models/model_inventory.json")
    mats = {m["name"]: m for m in mi["assets"]["materials"]}
    require("nogradient.materials_count", len(mats) == 305, f"materials={len(mats)}")
    material_refs = {}
    for name in ("MI_PP_SRSOutline", "MI_PP_SRSOutline_Search"):
        m = mats[name]
        require(f"nogradient.{name}.converted", m["conversion"]["status"] == "converted",
                m["conversion"]["status"])
        texparams = m["params"]["Textures"]
        require(f"nogradient.{name}.16_params", len(texparams) == 16, f"count={len(texparams)}")
        require(f"nogradient.{name}.all_bound_to_nogradient", all(
            v.get("ObjectPath") == pkg_path + ".0" for v in texparams.values()),
            f"paths={sorted({v.get('ObjectPath') for v in texparams.values()})}")
        grad_keys = sorted(k for k in texparams if k.endswith(" Gradient"))
        other_keys = sorted(k for k in texparams if not k.endswith(" Gradient"))
        require(f"nogradient.{name}.gradient_param_split",
                len(grad_keys) == 14 and other_keys == ["PM_SpecularMasks", "T_SRS_G_NoGradient"],
                f"gradient={len(grad_keys)} other={other_keys}")
        material_refs[name] = {"texture_params": 16, "bound_to_nogradient": 16,
                               "gradient_params": 14, "other_params": other_keys,
                               "conversion_status": "converted"}
    m = mats["MI_SRS_BASE_Translucent"]
    rdt = m["params"]["Properties"]["ReferencedDefaultTextures"]
    require("nogradient.MI_SRS_BASE_Translucent",
            m["conversion"]["status"] == "converted" and len(rdt) == 7 and
            "T_SRS_G_NoGradient" in json.dumps(rdt[2]),
            f"rdt_count={len(rdt)} rdt2={json.dumps(rdt[2], ensure_ascii=False)}")
    material_refs["MI_SRS_BASE_Translucent"] = {
        "referenced_default_textures": 7, "nogradient_index": 2,
        "conversion_status": "converted"}
    m = mats["M_SRS_BASE"]
    base_tex = m["params"]["Textures"]
    ng_keys = sorted(k for k, v in base_tex.items()
                     if "T_SRS_G_NoGradient" in json.dumps(v))
    require("nogradient.M_SRS_BASE",
            m["conversion"]["status"] == "converted" and len(base_tex) == 18 and
            ng_keys == ["Opacity Mask Texture"],
            f"textures={len(base_tex)} ng_keys={ng_keys}")
    material_refs["M_SRS_BASE"] = {
        "texture_params": 18, "nogradient_params": ng_keys, "conversion_status": "converted"}

    mr = load_json("analysis/gameplay/extracted/data/main_game_rule.json")
    look = mr["assets"][0]["properties"].get("LevelLookSrsOutlineMaterial")
    require("nogradient.main_rule_look", look == {
        "asset": "/Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline"}, json.dumps(look))
    refs = load_json("analysis/gameplay/extracted/references_report.json")
    refs_text = json.dumps(refs, ensure_ascii=False)
    require("nogradient.refs_outline", refs["resolvedToUassetPackages"][95] ==
            "/Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline"
            and "MI_PP_SRSOutline_Search" not in refs_text
            and "T_SRS_G_NoGradient" not in refs_text,
            "MI_PP_SRSOutline resolved at index 95; _Search and texture are material-internal only")

    return {
        "classification": "present_not_missing",
        "confidence": "confirmed",
        "summary": "T_SRS_G_NoGradient is a real shipped 512x1 PF_B8G8R8A8 Texture2D (all-white NoGradient gradient, 10 mips), extracted to a 99-byte PNG and packed in the PS4 bundle; it is bound to all 16 texture parameters of MI_PP_SRSOutline and MI_PP_SRSOutline_Search plus default/opacity slots of two shell materials.",
        "evidence": {
            "package": {"package_path": pkg_path, "package_id": pkg["package_id"],
                        "package_type": pkg["package_type"], "container_file": pkg["container_file"],
                        "chunks": [{"type": t, "offset": o, "length": l, "compressed": c}
                                   for t, o, l, c in chunks]},
            "texture_inventory": {k: tex.get(k) for k in expected_tex},
            "texture_semantics": entry,
            "bundle_manifest": {"entry_index": 1371, **bentry},
            "material_references": material_refs,
            "gameplay_references": {
                "main_game_rule.LevelLookSrsOutlineMaterial": look,
                "mi_pp_srsoutline_resolved_reference_index": 95,
                "mi_pp_srsoutline_search_external_references": 0,
                "nogradient_external_references": 0,
                "note": "SRS materials are post-process outline materials; MI_PP_SRSOutline_Search has no external reference in extracted gameplay data.",
            },
            "reextraction_check": {
                "command": "python tools/textures/extract_textures.py --filter T_SRS_G_NoGradient --out <temp> --no-sync-inventory",
                "result": "DONE partial=true textures=1 extracted=1 skipped=0 failed=0 output_files=1 output_bytes=99",
                "png_sha256": "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e",
                "pillow_mode": "RGBA", "size": [512, 1], "pixels": "512/512 (255,255,255,255)",
                "committed": False,
            },
        },
        "required_port_handling": [
            "Use the real extracted/ packed texture (bundle entry textures/fab/.../t_srs_g_nogradient, bgra8 512x1, CPU-decoded PNG sha256 11d671d5...) for all SRS post-process material bindings; do not substitute a procedural/placeholder white texture or report it missing.",
            "Generate/bind the PS4 GNM texture from bundle entry index 1371 (gpu_direct bgra8, 4092-byte GPU payload) or equivalent converted bgra8; verify sRGB sampling (srgb=true, pitch_bytes=2048) and opaque white is intentional (NoGradient means white parameter map, not absence).",
            "Keep MI_PP_SRSOutline (LevelLookSrsOutlineMaterial in DA_MainGameRule) and MI_PP_SRSOutline_Search bound to this texture for all 16 texture parameters (14 *Gradient params + PM_SpecularMasks + T_SRS_G_NoGradient); keep MI_SRS_BASE_Translucent ReferencedDefaultTextures[2] and M_SRS_BASE Textures['Opacity Mask Texture'] defaults.",
            "Correct stale U14 claims (search_collection.cpp, reports/tasks/g03.md) that describe T_SRS_G_NoGradient as missing/not modeled; no fallback is needed.",
        ],
        "next_probe": "None for asset recovery. Rendering verification remains: confirm PS4 GNM outline pass samples the real packed texture and renders the intended cel-outline look.",
    }

# --------------------------------------------------------------------------
# Rule 0010 (DA_FamSkillItem_0010) and disabled Fam skills
# --------------------------------------------------------------------------

FAM_PATH = "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/"


def audit_rule_0010(exe_bytes: bytes) -> dict:
    fam = load_json("analysis/gameplay/extracted/data/fam_skills.json")
    assets = fam["assets"]
    names = sorted(a["name"] for a in assets)
    require("rule0010.fam_assets", len(assets) == 19 and names == [
        f"DA_FamSkillItem_{i:04d}" for i in range(1, 20)], f"count={len(assets)}")
    by_name = {a["name"]: a for a in assets}
    disabled = sorted(a["name"] for a in assets if a["properties"].get("bIsEnabled") is False)
    flagged = sorted(a["name"] for a in assets if "bIsEnabled" in a["properties"])
    require("rule0010.disabled_exact", disabled == [
        "DA_FamSkillItem_0005", "DA_FamSkillItem_0010", "DA_FamSkillItem_0016"],
        str(disabled))
    require("rule0010.bisenabled_flag_only_on_three", flagged == disabled, str(flagged))

    # Main rule list: 18 entries, excludes only 0010.
    mr = load_json("analysis/gameplay/extracted/data/main_game_rule.json")
    mr_props = mr["assets"][0]["properties"]
    fam_list = [x["asset"].rsplit("/", 1)[-1] for x in mr_props["FamSkillItemDataAssets"]]
    require("rule0010.main_list_18", len(fam_list) == 18, f"count={len(fam_list)}")
    require("rule0010.main_list_excludes_only_0010",
            [n for n in names if n not in fam_list] == ["DA_FamSkillItem_0010"]
            and "DA_FamSkillItem_0005" in fam_list and "DA_FamSkillItem_0016" in fam_list,
            f"missing={[n for n in names if n not in fam_list]}")

    # Game level pools: 0005 in levels 01-05, 0016 in 04-05, 0010 nowhere.
    levels = load_json("analysis/gameplay/extracted/data/game_levels.json")
    pool_evidence = {}
    for lvl in levels["assets"]:
        lname = lvl["name"]
        pool = lvl["properties"].get("FamSkillItems") or []
        by_item = {it["SkillItem"]["asset"].rsplit("/", 1)[-1]: it for it in pool}
        pool_evidence[lname] = {k: by_item[k] for k in
                                ("DA_FamSkillItem_0005", "DA_FamSkillItem_0010",
                                 "DA_FamSkillItem_0016") if k in by_item}
        require(f"rule0010.level_{lname}_no_0010", "DA_FamSkillItem_0010" not in by_item,
                f"{lname} pool size={len(pool)}")
    expected_0005 = {
        "SkillItem": {"asset": FAM_PATH + "DA_FamSkillItem_0005"},
        "Weight": 1.0, "WeightScaling": "EBCS_FamSkillWeightScaling::None", "ChangeCost": 50,
    }
    expected_0016 = {
        "SkillItem": {"asset": FAM_PATH + "DA_FamSkillItem_0016"},
        "Weight": 1.5, "WeightScaling": "EBCS_FamSkillWeightScaling::None", "ChangeCost": 200,
    }
    require("rule0010.levels_0005", all(
        pool_evidence[f"DA_GameLevel_{i:02d}"].get("DA_FamSkillItem_0005") == expected_0005
        for i in range(1, 6)), json.dumps(pool_evidence, ensure_ascii=False))
    require("rule0010.levels_0016", all(
        pool_evidence[f"DA_GameLevel_{i:02d}"].get("DA_FamSkillItem_0016") == expected_0016
        for i in (4, 5)) and all(
        "DA_FamSkillItem_0016" not in pool_evidence[f"DA_GameLevel_{i:02d}"]
        for i in (1, 2, 3)), json.dumps(pool_evidence, ensure_ascii=False))

    # Localization table: 38 entries, 10_00/10_01 absent everywhere and in exe.
    fr = load_json("analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json")
    fr_entries = {e["key"]: e["texts"] for e in fr["entries"]}
    expected_keys = sorted(
        [f"SYS_01RUL_{i:02d}_{s:02d}" for i in range(1, 20) if i != 10 for s in (0, 1)] +
        ["SYS_01RUL_PV_00", "SYS_01RUL_PV_01"])
    require("rule0010.loc_keys", sorted(fr_entries) == expected_keys and len(fr_entries) == 38,
            f"count={len(fr_entries)}")
    require("rule0010.loc_05_16_present",
            fr_entries["SYS_01RUL_05_00"]["en"] == "Inferno Seven"
            and fr_entries["SYS_01RUL_05_01"]["en"] == "House Special drinks are twice as likely to show up."
            and fr_entries["SYS_01RUL_16_00"]["en"] == "Blind Shuffle"
            and fr_entries["SYS_01RUL_16_01"]["en"] ==
            "Your usable Drunken Deception cards are turned face down and shuffled.",
            "05_00/01 and 16_00/01 present")
    loc_10_hits = []
    all_loc_text = ""
    for path in sorted((REPO_ROOT / "analysis/gameplay/extracted/text").glob("*.json")):
        text = path.read_text(encoding="utf-8")
        all_loc_text += text
        if "SYS_01RUL_10_0" in text:
            loc_10_hits.append(path.name)
    require("rule0010.loc_10_absent_all_tables", loc_10_hits == [], str(loc_10_hits))
    exe_hits = {}
    for key in ("SYS_01RUL_10_00", "SYS_01RUL_10_01"):
        a = exe_bytes.count(key.encode("ascii"))
        u = exe_bytes.count(key.encode("utf-16le"))
        exe_hits[key] = {"ascii": a, "utf16le": u}
    require("rule0010.exe_string_absent", all(v == {"ascii": 0, "utf16le": 0}
                                              for v in exe_hits.values()), json.dumps(exe_hits))

    # 0005: disabled but carries a real effect, loc, main list and all level pools.
    p5 = by_name["DA_FamSkillItem_0005"]["properties"]
    o5 = by_name["DA_FamSkillItem_0005"]["objects"]
    require("rule0010.0005_fields", p5.get("bIsEnabled") is False and
            p5.get("RequiredUnlockedSpecialDrinkCount") == 1 and
            p5["ItemName"] == {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_05_00"}
            and p5["Icon"]["asset"].endswith("/RuleIcon_05"),
            json.dumps(p5, ensure_ascii=False)[:400])
    require("rule0010.0005_ability", list(o5) == ["1"] and
            o5["1"]["className"] == "BCS_SkillEffect_ActivateDirectorAbility_Fam" and
            "GA_FamSkillEffect_InfernoSeven" in json.dumps(o5["1"]),
            json.dumps(o5["1"], ensure_ascii=False)[:300])

    # 0016: disabled but carries a native ability, loc, main list and levels 04-05.
    p16 = by_name["DA_FamSkillItem_0016"]["properties"]
    o16 = by_name["DA_FamSkillItem_0016"]["objects"]
    active16 = p16["SkillDataMap"][0]["Value"]
    require("rule0010.0016_fields", p16.get("bIsEnabled") is False and
            p16.get("CutInCategory") == "EBCS_FamTrickCategory::Card" and
            p16["ItemName"] == {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_16_00"}
            and p16["Icon"]["asset"].endswith("/T_Bowl01_C") and active16.get("Icons") == [],
            json.dumps(p16, ensure_ascii=False)[:400])
    require("rule0010.0016_ability", list(o16) == ["1"] and
            o16["1"]["className"] == "BCS_SkillEffect_ActivateDirectorAbility_Fam" and
            "BCS_FamSkillAbility_BlindShuffleTricks" in json.dumps(o16["1"]),
            json.dumps(o16["1"], ensure_ascii=False)[:300])

    # 0010: disabled placeholder, no objects/effects, exact fields.
    a10 = by_name["DA_FamSkillItem_0010"]
    p10 = a10["properties"]
    require("rule0010.0010_shape", sorted(p10) == ["Icon", "ItemName", "SkillDataMap", "SkillItemID", "bIsEnabled"]
            and "objects" not in a10, f"keys={sorted(p10)} objects={'objects' in a10}")
    require("rule0010.0010_flags", p10["bIsEnabled"] is False and p10["SkillItemID"] == 10
            and p10["ItemName"] == {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_10_00"}
            and p10["Icon"]["asset"].endswith("/RuleIcon_10"),
            json.dumps(p10, ensure_ascii=False)[:400])
    sdm = p10["SkillDataMap"]
    require("rule0010.0010_skilldata", len(sdm) == 1 and
            sdm[0]["Key"] == "EBCS_SkillType::ActiveSkill", json.dumps(sdm, ensure_ascii=False)[:200])
    v10 = sdm[0]["Value"]
    require("rule0010.0010_active_empty",
            v10["Icons"] == [{"asset": "/Game/Bacchus/Art/Prop/Skill/Texture/Rule/RuleIcon_10"}] * 3
            and v10["SkillName"] == {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_10_00"}
            and v10["SkillType"] == "EBCS_SkillType::ActiveSkill"
            and v10["bForceMoveToSelectGlass"] is False
            and len(v10["RankDataMap"]) == 1 and v10["RankDataMap"][0]["Key"] == "0"
            and v10["RankDataMap"][0]["Value"]["SkillEffects"] == []
            and v10["RankDataMap"][0]["Value"]["SkillDescriptionMain"] ==
            {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_10_01"}
            and v10["SkillVideo"] is None and v10["SkillScript"] is None
            and v10["ReactionScript"] is None and v10["AfterCheerScript"] is None,
            json.dumps(v10, ensure_ascii=False))

    # CS_Battle_FamRule_Suggest switch has no FamSkillID 10 case.
    battle = load_json("analysis/gameplay/extracted/event_scripts/battle.json")
    require("rule0010.suggest_assets", len(battle["assets"]) == 20, str(len(battle["assets"])))
    suggest = next(a for a in battle["assets"] if a["name"] == "CS_Battle_FamRule_Suggest")
    obs = suggest["objects"]
    require("rule0010.suggest_objects", len(obs) == 160, str(len(obs)))
    sw = obs["93"]
    require("rule0010.suggest_switch", sw["className"] == "CBS_Command_Switch" and
            sw["outer"] == {"$ref": "#/objects/73"}
            and len(sw["properties"]["Cases"]) == 19 and obs["73"]["className"] == "CBS_Command_If",
            json.dumps(sw, ensure_ascii=False))
    fam_ids = []
    default_case = None
    for ref in sw["properties"]["Cases"]:
        cid = ref["$ref"].rsplit("/", 1)[-1]
        case = obs[cid]
        conds = case["properties"].get("Conditions")
        if not conds:
            default_case = {"object": cid, "name": case["name"], "properties": case["properties"]}
            continue
        cond_id = conds[0]["$ref"].rsplit("/", 1)[-1]
        cond = obs[cond_id]
        require(f"rule0010.suggest_cond_{cid}",
                cond["className"] == "CBS_Condition_ArgInt"
                and cond["properties"].get("Key") == "FamSkillID",
                json.dumps(cond, ensure_ascii=False))
        fam_ids.append(cond["properties"]["Value"])
    require("rule0010.suggest_ids", sorted(fam_ids) == list(range(1, 10)) + list(range(11, 20)),
            str(sorted(fam_ids)))
    require("rule0010.suggest_no_10", 10 not in fam_ids, "no FamSkillID=10 case")
    require("rule0010.suggest_default_case", default_case == {
        "object": "58", "name": "CBS_Command_Case_18", "properties": {}}, json.dumps(default_case))

    # Deck asset is empty (20 slots), runtime composition unresolved.
    deck = load_json("analysis/gameplay/extracted/data/fam_skill_deck.json")
    require("rule0010.deck_asset", len(deck["assets"]) == 1 and
            deck["assets"][0]["name"] == "DA_FamSkillItem_Deck", str(len(deck["assets"])))
    items = deck["assets"][0]["properties"].get("DeckItems")
    require("rule0010.deck_empty_20",
            isinstance(items, list) and len(items) == 20 and all(
                x == {"SkillItemDataAsset": None, "NeedRoundCount": 0} for x in items),
            f"slots={len(items) if isinstance(items, list) else items}")

    # Cooked package + RuleIcon_10 texture/bundle evidence.
    pkgs = load_jsonl("analysis/iostore/packages.jsonl")

    def pkg_of(name: str):
        hits = [r for r in pkgs if r["package_path"].endswith("/" + name) and r["package_type"] == "uasset"]
        require(f"pkg.{name}", len(hits) == 1, f"hits={len(hits)}")
        return hits[0]

    expected_pkg_ids = {
        "DA_FamSkillItem_0010": "a81e0c82777b1aa6",
        "DA_FamSkillItem_0005": "eb54b982fa6006ba",
        "DA_FamSkillItem_0016": "4162236d844821ba",
        "RuleIcon_10": "075548bbb274c3e0",
        "RuleIcon_05": "569aa45441e6ff9a",
    }
    pkg_ev = {}
    for pname, pid in expected_pkg_ids.items():
        row = pkg_of(pname)
        require(f"rule0010.pkg_id.{pname}", row["package_id"] == pid,
                f"{row['package_id']} expected={pid}")
        pkg_ev[pname] = {"package_id": row["package_id"], "package_path": row["package_path"]}

    ti = load_json("analysis/textures/texture_inventory.json")
    tex10 = next(t for t in ti["textures"] if t.get("export_name") == "RuleIcon_10")
    require("rule0010.ruleicon10_inventory",
            tex10["status"] == "extracted" and tex10["width"] == 704 and tex10["height"] == 436
            and tex10["container_format"] == "PF_DXT5"
            and tex10["decoded_pixel_format"] == "PF_R8G8B8A8"
            and tex10["converted_bytes"] == 61405
            and tex10["sha256"] == "0efa39e6cac4654cce1c6602a33cc2d95a777cdaa0ddb216420601a35be0f0ef",
            json.dumps({k: tex10.get(k) for k in ("status", "width", "height", "container_format",
                                                   "converted_bytes", "sha256")}))
    tex05 = next(t for t in ti["textures"] if t.get("export_name") == "RuleIcon_05")
    require("rule0010.ruleicon05_inventory",
            tex05["status"] == "extracted" and tex05["width"] == 704 and tex05["height"] == 436
            and tex05["container_format"] == "PF_DXT5", f"status={tex05.get('status')}")
    bundle = load_json("analysis/bundle/manifest.json")
    bentry = bundle["entries"][1311]
    require("rule0010.ruleicon10_bundle", bentry == {
        "path": "textures/art/prop/skill/texture/rule/ruleicon_10",
        "type": "texture", "format": "bc3", "storage": "pack", "pack": "textures",
        "offset": 938023424, "size": 306944, "raw_size": 306944, "codec": "none",
        "align": 256, "residency": "ondemand", "priority": 128, "gpu_direct": True,
        "sha256": "0edf23f1a2cf881e78b104adf71f6867a50bf1979d7977209e8a2837df46d09e",
        "meta": {"height": 436, "mip_count": 1, "pixel_format": "bc3", "srgb": True, "width": 704},
    }, json.dumps(bentry, sort_keys=True))

    # Extracted reference surface.
    refs_text = (REPO_ROOT / "analysis/gameplay/extracted/references_report.json").read_text(encoding="utf-8")
    inv_lines = (REPO_ROOT / "analysis/gameplay/extracted/inventory.tsv").read_text(
        encoding="utf-8", errors="replace").splitlines()
    inv_0010 = sum(1 for line in inv_lines if "DA_FamSkillItem_0010" in line)
    require("rule0010.refs_zero", "DA_FamSkillItem_0010" not in refs_text, "0 extracted external refs")
    require("rule0010.inventory_row", inv_0010 == 1, f"inventory rows={inv_0010}")
    main_text = json.dumps(mr, ensure_ascii=False)
    require("rule0010.main_rule_no_0010_ref", "DA_FamSkillItem_0010" not in main_text, "absent")

    return {
        "classification": "disabled_placeholder_no_content",
        "confidence": "confirmed",
        "summary": "Rule 0010 (DA_FamSkillItem_0010) is a disabled, content-less Fam skill placeholder: bIsEnabled=false, no SkillEffects/objects, empty rank effects, no script hooks, absent from the 18-entry main FamSkill list, all five level pools and the Suggest switch (no FamSkillID=10 case), and its SYS_01RUL_10_00/01 localization keys exist nowhere in the shipped tables or executable. RuleIcon_10 is present (704x436) and shares the same disabled state as enabled-but-pooled 0005/0016.",
        "evidence": {
            "fam_assets_total": 19,
            "bIsEnabled_false": disabled,
            "bIsEnabled_flag_present_on": flagged,
            "main_rule_list_count": len(fam_list),
            "main_rule_list_missing": [n for n in names if n not in fam_list],
            "level_pools_for_0005_0010_0016": pool_evidence,
            "localization": {
                "table": "DA_LocalizeTextData_FamRule",
                "entries": 38,
                "missing_keys": ["SYS_01RUL_10_00", "SYS_01RUL_10_01"],
                "all_extracted_text_tables_hits": loc_10_hits,
                "exe_string_occurrences": exe_hits,
                "present_reference_texts": {
                    "SYS_01RUL_05_00": fr_entries["SYS_01RUL_05_00"]["en"],
                    "SYS_01RUL_05_01": fr_entries["SYS_01RUL_05_01"]["en"],
                    "SYS_01RUL_16_00": fr_entries["SYS_01RUL_16_00"]["en"],
                    "SYS_01RUL_16_01": fr_entries["SYS_01RUL_16_01"]["en"],
                },
            },
            "asset_0005": {
                "bIsEnabled": False, "RequiredUnlockedSpecialDrinkCount": 1,
                "loc_keys": ["SYS_01RUL_05_00", "SYS_01RUL_05_01"],
                "loc_present": True, "effect_object_export_1":
                    "BCS_SkillEffect_ActivateDirectorAbility_Fam -> GA_FamSkillEffect_InfernoSeven",
                "in_main_rule_list": True, "in_level_pools": ["01", "02", "03", "04", "05"],
                "pool_weight": 1.0, "pool_change_cost": 50,
            },
            "asset_0016": {
                "bIsEnabled": False, "CutInCategory": "EBCS_FamTrickCategory::Card",
                "loc_keys": ["SYS_01RUL_16_00", "SYS_01RUL_16_01"],
                "loc_present": True, "effect_object_export_1":
                    "BCS_SkillEffect_ActivateDirectorAbility_Fam -> native BCS_FamSkillAbility_BlindShuffleTricks",
                "in_main_rule_list": True, "in_level_pools": ["04", "05"],
                "pool_weight": 1.5, "pool_change_cost": 200,
            },
            "asset_0010": {
                "bIsEnabled": False, "SkillItemID": 10,
                "properties": p10,
                "objects_key_present": False,
                "ability_effects": [],
                "in_main_rule_list": False, "in_level_pools": [],
            },
            "suggest_switch": {
                "script": "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_Suggest",
                "package_id": "1236ccfeedffbc43",
                "switch_object": "93", "case_count": 19,
                "FamSkillID_cases": sorted(fam_ids),
                "case_10_present": False,
                "default_case": default_case,
                "note": "Switch is inside If object 73 (PartnerFamSkillID >= 1); the 19 conditional cases are FamSkillID 1..9,11..19 and case 18 is the unconditional default.",
            },
            "deck": {"asset": "DA_FamSkillItem_Deck", "slots": 20, "all_empty": True},
            "packages": pkg_ev,
            "ruleicon_10": {
                "texture_inventory": {k: tex10.get(k) for k in (
                    "asset_path", "export_class", "status", "width", "height", "container_format",
                    "decoded_pixel_format", "converted_filename", "converted_bytes", "sha256")},
                "bundle_entry_index": 1311, "bundle_entry": bentry,
            },
            "ruleicon_05": {"package_id": expected_pkg_ids["RuleIcon_05"], "width": 704, "height": 436,
                            "container_format": "PF_DXT5", "status": "extracted"},
            "references": {"external_references": 0, "inventory_rows": inv_0010},
        },
        "required_port_handling": [
            "Treat DA_FamSkillItem_0010 as disabled/blocked: exclude it from enabled Fam skill lists, selection, level pools and UI (current bar_rules blocks it; keep that behavior). Never synthesize effects, ranks, videos, scripts or SYS_01RUL_10_00/01 text.",
            "Do not add a FamSkillID=10 case to CS_Battle_FamRule_Suggest; preserve case order 1..9,11..19 and unconditional default case 18 (export 58).",
            "Keep 0005 and 0016 data intact (real effects/abilities, localization, main list entries, level pool weights 1.0/50 and 1.5/200). Their bIsEnabled=false must be handled according to the native PlayerProgressSubsystem filter finding: they are excluded from the subsystem enabled-item container but remain present in raw pools; whether runtime selection consults filtered list vs raw pools is still an open probe (see bIsEnabled_native_filter).",
            "Correct the stale rules.h comment that places 0005 only in levels 01-04 and calls bIsEnabled meaning wholly unresolved; cite the native filter and the remaining SelectRandomFamSkillItem probe instead.",
        ],
        "next_probe": "Trace BCS_PlayerProgressSubsystem::SelectRandomFamSkillItem (0x144d279a0 -> 0x144df6c00) and the Fam rule pool caller to decide whether disabled 0005/0016 can ever be selected at runtime; until then keep both excluded from selection (conservative) or gate behind the explicit filter probe.",
    }

# --------------------------------------------------------------------------
# Legacy disabled skill placeholders DA_SkillItem_0006/0007/0008
# --------------------------------------------------------------------------

LEGACY_SPECS = {
    "DA_SkillItem_0006": {
        "id": 6, "item": "銀の鍵", "desc": "魔法の扉を開く",
        "icon": "GUI_Item_KEY_SILVER_KARI", "icon_pkg": "859c96597e5ec947",
        "pkg": "57c601368ae69803", "key_item": "DA_KeyItem_Silver",
    },
    "DA_SkillItem_0007": {
        "id": 7, "item": "金の鍵", "desc": "幸運の扉を開く",
        "icon": "GUI_Item_KEY_GOLD_KARI", "icon_pkg": "293019647d590840",
        "pkg": "de990be5a87818f5", "key_item": "DA_KeyItem_Gold",
    },
    "DA_SkillItem_0008": {
        "id": 8, "item": "ファムの鍵", "desc": "何かの扉を開く",
        "icon": "GUI_Item_KEY_FAMROOM_KARI", "icon_pkg": "b3057b8a802110f3",
        "pkg": "785b7e08d609fcec", "key_item": "DA_KeyItem_GoddessFragment",
    },
}


def audit_legacy_skills() -> dict:
    si = load_json("analysis/gameplay/extracted/data/skill_items.json")
    assets = si["assets"]
    require("legacy.skill_assets_21", len(assets) == 21, f"count={len(assets)}")
    by_name = {a["name"]: a for a in assets}
    v2 = sorted(a["name"] for a in assets if a["name"].startswith("DA_SkillItemV2_"))
    legacy = sorted(a["name"] for a in assets if a["name"] in LEGACY_SPECS)
    require("legacy.split_18_3", len(v2) == 18 and legacy == sorted(LEGACY_SPECS),
            f"v2={len(v2)} legacy={legacy}")
    v2_ids = {a["name"]: a["properties"].get("SkillItemID") for a in assets
              if a["name"].startswith("DA_SkillItemV2_")}
    require("legacy.v2_ids", sorted(v2_ids.values()) ==
            [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 101, 102, 103, 104, 201, 202, 203, 204],
            str(sorted(v2_ids.values())))
    require("legacy.v2_flag_absent",
            all("bIsEnabled" not in by_name[n]["properties"] for n in v2), "no bIsEnabled on V2")
    id_collisions = {}
    for name, spec in LEGACY_SPECS.items():
        a = by_name[name]
        p = a["properties"]
        id_collisions[name] = {
            "legacy_id": p.get("SkillItemID"),
            "v2_holder": next(n for n, i in v2_ids.items() if i == spec["id"]),
        }
        require(f"legacy.{name}.fields",
                p.get("bIsEnabled") is False and p.get("bIsSpecial") is True
                and p.get("SkillItemID") == spec["id"]
                and p.get("ItemName") == {"literal": spec["item"]}
                and p.get("Icon") == {"asset": "/Game/Bacchus/Art/Prop/Skill/Texture/" + spec["icon"]},
                json.dumps({k: p.get(k) for k in ("bIsEnabled", "bIsSpecial", "SkillItemID",
                                                  "ItemName", "Icon")}, ensure_ascii=False))
        sdm = p.get("SkillDataMap", [])
        require(f"legacy.{name}.skilldata_keys",
                [x.get("Key") for x in sdm] == ["EBCS_SkillType::ActiveSkill", "EBCS_SkillType::Immediately"],
                str([x.get("Key") for x in sdm]))
        active = sdm[0]["Value"]
        require(f"legacy.{name}.active_placeholder",
                active.get("Icons") == [] and active.get("SkillName") == {"literal": spec["desc"]}
                and active.get("SkillType") == "EBCS_SkillType::ActiveSkill"
                and active.get("bForceMoveToSelectGlass") is False
                and active.get("RankDataMap") == []
                and active.get("SkillVideo") is None and active.get("SkillScript") is None
                and active.get("ReactionScript") is None and active.get("AfterCheerScript") is None,
                json.dumps(active, ensure_ascii=False))
        require(f"legacy.{name}.fields_exact",
                sorted(p) == ["Icon", "ItemName", "SkillDataMap", "SkillItemID", "bIsEnabled", "bIsSpecial"]
                and "objects" not in a, f"props={sorted(p)} objects={'objects' in a}")

    pkgs = load_jsonl("analysis/iostore/packages.jsonl")

    def pkg_of(name: str):
        hits = [r for r in pkgs if r["package_path"].endswith("/" + name)
                and r["package_type"] == "uasset"]
        require(f"legacy.pkg_{name}", len(hits) == 1, f"hits={len(hits)}")
        return hits[0]

    pkg_ev = {}
    for name, spec in LEGACY_SPECS.items():
        row = pkg_of(name)
        require(f"legacy.pkg_id.{name}", row["package_id"] == spec["pkg"],
                f"{row['package_id']} expected={spec['pkg']}")
        prow = pkg_of(spec["icon"])
        require(f"legacy.icon_pkg_id.{name}", prow["package_id"] == spec["icon_pkg"],
                f"{prow['package_id']} expected={spec['icon_pkg']}")
        pkg_ev[name] = {
            "package_id": row["package_id"],
            "icon": spec["icon"],
            "icon_package_id": prow["package_id"],
        }

    ti = load_json("analysis/textures/texture_inventory.json")
    icon_ev = {}
    expected_icons = {
        "GUI_Item_KEY_FAMROOM_KARI": (20860, "1790aa7ae83eb949712b4f8899a53c3b914818403ae9b518bdfadc5239742c16"),
        "GUI_Item_KEY_GOLD_KARI": (31568, "ed3b350b7510a2f30f0e0175e17216633b43cc547cf686b670d08e360e72c15c"),
        "GUI_Item_KEY_SILVER_KARI": (22290, "2703bf7fcd96106c6a36fb057720a923c0fb6e98e5d0f114d9ae68c82851fa2b"),
    }
    for name, (cbytes, sha) in expected_icons.items():
        t = next(x for x in ti["textures"] if x.get("export_name") == name)
        require(f"legacy.icon_tex.{name}",
                t["status"] == "extracted" and t["width"] == 300 and t["height"] == 300
                and t["container_format"] == "PF_DXT5" and t["converted_bytes"] == cbytes
                and t["sha256"] == sha,
                json.dumps({k: t.get(k) for k in ("status", "width", "height", "container_format",
                                                   "converted_bytes", "sha256")}))
        icon_ev[name] = {
            "width": 300, "height": 300, "container_format": "PF_DXT5",
            "decoded_pixel_format": t["decoded_pixel_format"],
            "converted_filename": t["converted_filename"],
            "converted_bytes": cbytes, "sha256": sha,
        }

    # Current BCS_KeyItemDataAsset replacements.
    ki = load_json("analysis/gameplay/extracted/data/key_items.json")
    require("legacy.key_items_3", len(ki["assets"]) == 3, str(len(ki["assets"])))
    kim = {a["name"]: a["properties"] for a in ki["assets"]}
    require("legacy.key_items_names", sorted(kim) == [
        "DA_KeyItem_GoddessFragment", "DA_KeyItem_Gold", "DA_KeyItem_Silver"], str(sorted(kim)))

    def key_loc(key_id, table_key_pair):
        return ({"table": "DA_LocalizeTextData_Item", "key": table_key_pair[0]},
                {"table": "DA_LocalizeTextData_Item", "key": table_key_pair[1]})

    gold = kim["DA_KeyItem_Gold"]
    gname, gdesc = key_loc("KEY_GOLD", ("SYS_00KEY_02_00", "SYS_00KEY_02_01"))
    require("legacy.key_gold", gold.get("KeyItemID") == "KEY_GOLD"
            and gold.get("KeyItemName") == gname and gold.get("Description") == gdesc
            and gold.get("Icon") == {"asset": "/Game/Bacchus/Art/Prop/Skill/Texture/Card/Skillcard_GoldKey_KARI"}
            and gold.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::KeyItemSpot01",
            json.dumps(gold, ensure_ascii=False))
    silver = kim["DA_KeyItem_Silver"]
    sname, sdesc = key_loc("KEY_SILVER", ("SYS_00KEY_01_00", "SYS_00KEY_01_01"))
    require("legacy.key_silver", silver.get("KeyItemID") == "KEY_SILVER"
            and silver.get("KeyItemName") == sname and silver.get("Description") == sdesc
            and silver.get("Icon") == {"asset": "/Game/Bacchus/Art/Prop/Skill/Texture/Card/Skillcard_SilverKey_KARI"}
            and silver.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::KeyItemSpot00",
            json.dumps(silver, ensure_ascii=False))
    frag = kim["DA_KeyItem_GoddessFragment"]
    fname, fdesc = key_loc("KEY_GODDESS_FRAGMENT", ("SYS_00KEY_03_00", "SYS_00KEY_03_01"))
    require("legacy.key_fragment", frag.get("KeyItemID") == "KEY_GODDESS_FRAGMENT"
            and frag.get("KeyItemName") == fname and frag.get("Description") == fdesc
            and frag.get("DisplaySpotID") == "EBCS_SearchModeInteractPointID::SpecialPoint00"
            and frag.get("UnlockDrinksOnFirstGrant") == [
                {"asset": "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0120"}]
            and (frag.get("GrantOnFamDefeatedBy") or {}).get("asset", "").endswith(
                "/DA_SkillItemV2_0009"),
            json.dumps(frag, ensure_ascii=False))

    key_pkgs = {}
    for kname, kid in (("DA_KeyItem_Gold", "551972f607652045"),
                       ("DA_KeyItem_Silver", "e65960620a0e0c35"),
                       ("DA_KeyItem_GoddessFragment", "3996abcfa95057c3")):
        row = pkg_of(kname)
        require(f"legacy.pkg_id.{kname}", row["package_id"] == kid,
                f"{row['package_id']} expected={kid}")
        key_pkgs[kname] = row["package_id"]

    card_textures = {}
    for cname in ("Skillcard_GoldKey_KARI", "Skillcard_SilverKey_KARI"):
        t = next((x for x in ti["textures"] if x.get("export_name") == cname), None)
        require(f"legacy.card_tex.{cname}", t is not None and t["status"] == "extracted"
                and t["width"] == 636 and t["height"] == 832,
                json.dumps(t and {k: t.get(k) for k in (
                    "status", "width", "height", "container_format", "converted_bytes", "sha256")}))
        card_textures[cname] = {k: t.get(k) for k in (
            "status", "width", "height", "container_format", "decoded_pixel_format",
            "converted_filename", "converted_bytes", "sha256")}

    mr = load_json("analysis/gameplay/extracted/data/main_game_rule.json")
    check_skill = mr["assets"][0]["properties"].get("CheckSkillItem")
    require("legacy.main_rule_check_skill", check_skill == {
        "asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0001"},
        json.dumps(check_skill))
    mr_text = json.dumps(mr, ensure_ascii=False)
    refs_text = (REPO_ROOT / "analysis/gameplay/extracted/references_report.json").read_text(encoding="utf-8")
    inv_lines = (REPO_ROOT / "analysis/gameplay/extracted/inventory.tsv").read_text(
        encoding="utf-8", errors="replace").splitlines()
    si_text = json.dumps(si, ensure_ascii=False)
    ref_counts = {}
    for name in LEGACY_SPECS:
        inv_n = sum(1 for line in inv_lines if name in line)
        ref_n = refs_text.count(name)
        main_n = mr_text.count(name)
        si_n = si_text.count(name)
        require(f"legacy.refs.{name}", inv_n == 1 and ref_n == 0 and main_n == 0 and si_n == 2,
                f"inventory={inv_n} refs_report={ref_n} main_rule={main_n} skill_items={si_n}")
        ref_counts[name] = {"inventory_rows": inv_n, "references_report": ref_n,
                            "main_rule": main_n, "skill_items_json": si_n}

    return {
        "classification": "disabled_placeholder_replaced",
        "confidence": "confirmed",
        "summary": "DA_SkillItem_0006/0007/0008 are disabled legacy 'KARI' skill placeholders (Japanese literal names, empty RankDataMap, old GUI_Item_KEY_*_KARI icons, SkillItemIDs 6/7/8 colliding with enabled V2 skills). They carry bIsEnabled=false, have no gameplay/EventScript references, and were replaced by three BCS_KeyItemDataAsset assets (Gold/Silver/GoddessFragment). Current selectable skills are 18 V2 assets; main rule CheckSkillItem is DA_SkillItemV2_0001.",
        "evidence": {
            "skill_assets_total": 21,
            "v2_assets": 18,
            "v2_ids": sorted(v2_ids.values()),
            "v2_bIsEnabled_absent": True,
            "legacy_assets": {n: {
                "bIsEnabled": False, "bIsSpecial": True, "SkillItemID": s["id"],
                "ItemName_literal": s["item"], "SkillName_literal": s["desc"],
                "Icon": s["icon"], "RankDataMap": [], "SkillDataMap_keys":
                    ["EBCS_SkillType::ActiveSkill", "EBCS_SkillType::Immediately"],
                "objects_present": False, "package_id": s["pkg"],
            } for n, s in LEGACY_SPECS.items()},
            "id_collisions": id_collisions,
            "packages": pkg_ev,
            "legacy_icon_textures": icon_ev,
            "current_key_items": {
                "DA_KeyItem_Gold": {"KeyItemID": "KEY_GOLD", "loc": ["SYS_00KEY_02_00", "SYS_00KEY_02_01"],
                                    "Icon": "Skillcard_GoldKey_KARI", "spot": "KeyItemSpot01",
                                    "package_id": key_pkgs["DA_KeyItem_Gold"]},
                "DA_KeyItem_Silver": {"KeyItemID": "KEY_SILVER", "loc": ["SYS_00KEY_01_00", "SYS_00KEY_01_01"],
                                      "Icon": "Skillcard_SilverKey_KARI", "spot": "KeyItemSpot00",
                                      "package_id": key_pkgs["DA_KeyItem_Silver"]},
                "DA_KeyItem_GoddessFragment": {
                    "KeyItemID": "KEY_GODDESS_FRAGMENT", "loc": ["SYS_00KEY_03_00", "SYS_00KEY_03_01"],
                    "spot": "SpecialPoint00", "UnlockDrinksOnFirstGrant": ["DA_Drink_0120"],
                    "GrantOnFamDefeatedBy": "DA_SkillItemV2_0009",
                    "package_id": key_pkgs["DA_KeyItem_GoddessFragment"]},
                "key_card_textures": card_textures,
            },
            "main_rule_CheckSkillItem": check_skill["asset"],
            "references": ref_counts,
        },
        "required_port_handling": [
            "Never load DA_SkillItem_0006/0007/0008 into selectable skill cards or enabled skill lists; keep them parsed only as legacy/disabled data for audit. Resolve key-item gameplay through the three BCS_KeyItemDataAsset assets (KEY_GOLD, KEY_SILVER, KEY_GODDESS_FRAGMENT) and their localize keys, not the legacy skill placeholders.",
            "Resolve skill identity collisions by (kind/class, asset name, SkillItemID): legacy DA_SkillItem_0006/0007/0008 share IDs 6/7/8 with enabled DA_SkillItemV2_0006/0007/0008. Current find_enabled_skill_by_id / skill_card_is_selectable behavior (legacy excluded) matches the native bIsEnabled filter finding.",
            "Do not model the KARI skill placeholders as real abilities or UI cards; their 300x300 GUI_Item_KEY_*_KARI textures remain valid extracted assets if needed for archival/debug, while real key items use the 636x832 Skillcard_GoldKey_KARI / Skillcard_SilverKey_KARI cards.",
            "Treat legacy bIsEnabled=false exclusion as native-confirmed for the PlayerProgressSubsystem enabled list; any code path that bypasses that list remains subject to the open SelectRandomFamSkillItem probe.",
        ],
        "next_probe": "Same open probe as rule 0010 (SelectRandomFamSkillItem 0x144d279a0 -> 0x144df6c00) for bypass paths; content replacement itself is confirmed and needs no further recovery.",
    }

# --------------------------------------------------------------------------
# 20 Fam runtime manifest gaps
# --------------------------------------------------------------------------

# (keyword checked against the manifest gap string, classification, status,
#  confidence, evidence, required port handling, next probe, owners)
GAP_META = [
    (
        "Blueprint function bodies/bytecode",
        "runtime_behavior_inferred", "serialized_defaults_confirmed_bytecode_undecoded",
        "confirmed_serialized_data / inferred_callers",
        "fam_runtime_manifest.json gaps[0]; blueprint_probe.json scans Blueprint classes (BP_BT0000, GA_MainGame_*, animation object BPs, widgets) without bytecode; condition defaults come from native ctors/evaluators (DemoBuild stub, HasKey, FamTrickCutIn/FamTableLevel); callers inferred from serialized defaults, component graphs and SCS nodes.",
        "Do not invent Blueprint predicates. Use recovered native/serialized condition semantics and serialized request data; keep BP-driven call ordering/effect hooks explicit and blocked until bytecode/probe evidence exists.",
        "Decompile Blueprint bytecode for BP_BT0000, GA_MainGame_*, animation BPs and widgets with a UE 5.8-aware bytecode extractor, or capture original-runtime execution traces and compare command order.",
        ["p43", "p09", "p41", "p38"],
    ),
    (
        "MediaPlayer/PaperZD/PaperFlipbook C++ runtime behavior",
        "engine_behavior_inferred", "data_contract_known_engine_execution_pending",
        "inferred",
        "fam_runtime_manifest.json gaps[1]; 54 FileMediaSource movies bound to 54 mp4s (b17.binding.movies), 30 PaperFlipbooks (15 character/328 frames, 6 event_010/58 frames, 9 trick/42 frames @24fps/1.75s), 2 MediaPlayers MP_MainGame_Fam_00/01 with PlayOnOpen=false.",
        "Drive playback from serialized media/flipbook data and explicit request hooks; keep MediaPlayer/PaperZD/PaperFlipbook semantics (loop, seek, frame timing) as an engine-parity contract, not invented behaviour; PS4 playback remains unverified until runtime evidence.",
        "Verify UE 5.8 MediaPlayer / PaperZD / PaperFlipbook runtime semantics against original runtime traces or matching engine source, then validate PS4 media/flipbook playback.",
        ["p43"],
    ),
    (
        "Chooser evaluation is implemented",
        "reimplemented_data_driven_self_tested", "host_evaluator_self_tested_runtime_integration_pending",
        "inferred_resolved",
        "fam_runtime_manifest.json gaps[2]; tools/gameplay/fam_chooser_eval.py (31,207 B) implements serialized row/column evaluation with GameplayTag containment; b17 resolution b11.chooser_semantics resolved_inferred with 143/143 self-test vectors (V3 124, Demo 19); fallback DA_FamAnim_Idle_A_00; CT_MovieSource_Fam_V3.",
        "Keep the evaluator/table output parity-tested with all 143 vectors; ensure runtime selects animations through the same row-order/tag/range/fallback semantics instead of ad-hoc tables.",
        "Port or invoke the evaluator inside the PS4 sequence runtime and compare its outputs against the 143 vectors on device/host harness.",
        ["p43", "p10"],
    ),
    (
        "Raw audio payloads are not included",
        "payload_not_extracted", "metadata_confirmed_payload_and_voice_selection_pending",
        "confirmed_metadata / unresolved_voice_selection",
        "fam_runtime_manifest.json gaps[3]; fam_animations.json audio summary: 52 SoundWaves @48 kHz (15 stereo SE SC_SE, 37 mono Voice SC_Voice), 13/15 SE names referenced by PlaySE, 0/37 Voice directly referenced, 74 distinct PlaySE names (61 non-Fam); b17.binding.audio resolved.",
        "Extract/import real audio payloads for the 52 SoundWaves and map PlaySE/SoundCue names to real assets; do not synthesize or placeholder audio; keep voice selection flagged unresolved until decoded.",
        "Extract original SoundWave payloads and decode Voice clip selection (and SoundCue -> SoundWave mapping) from gameplay scripts/BP or original runtime trace.",
        ["p43"],
    ),
    (
        "template DA_FamSkillItem_Deck has 20 empty slots",
        "blocked_missing_runtime_data", "blocked_cooked_asset_empty",
        "confirmed_blocker",
        "fam_runtime_manifest.json gaps[4]; fam_skill_deck.json DA_FamSkillItem_Deck has 20 DeckItems all {SkillItemDataAsset:null, NeedRoundCount:0}; b17.open.4_deck_runtime_composition blocked; no cooked/save fixture fills slots.",
        "Keep the deck empty/blocked; do not invent starting Fam skill decks or round unlock schedules. Expose a loadout/deck contract that consumes real runtime/save data when recovered.",
        "Locate gameplay deck-building/save-data code or a live save fixture (b17.open.4); trace DA_FamSkillItem_Deck population on original runtime.",
        ["p10", "p43"],
    ),
    (
        "Runtime inputs to the cut-in conditions",
        "partially_resolved_contract", "inputs_identified_caller_trace_pending",
        "high_for_condition_shape / inferred_for_callers",
        "fam_runtime_manifest.json gaps[5]; computed EBCS_FamTrickCutIn from up to two item categories and current FamTableLevel identified from native evaluator helpers; runtime request hooks FamTrickCutInRequest::cutin_movie_branch / trailing_level_predicate in src/gameplay/fam_runtime.h.",
        "Require the caller to pass computed_trick value and current table level through FamTrickCutInRequest; evaluate cut-in branches via the resolved native helpers/defaults, never hardcoded animation names.",
        "Trace all gameplay callers and save paths that compute EBCS_FamTrickCutIn / FamTableLevel (gap 5, 8, 9) and add integration fixtures from original traces.",
        ["p43", "p38"],
    ),
    (
        "The CS_EVENT_060_00 RunScript target is absent",
        "dead_reference_confirmed", "resolved_unreachable_dead_reference",
        "confirmed",
        "fam_runtime_manifest.json gaps[6]; CS_EVENT_060_00 absent from 4,201 IoStore packages / 4,633 pak rows / 126 decoded scripts; sole dangling RunScript export 44 in CS_Serach_ConfirmFinishSearch case 0 (export 20) gated by BCS_ChobiCondition_DemoBuild (native Evaluate = 0x144d90f80 -> 0x144480680 xor al,al; ret = always false) + HasKey KEY_GOLD; EVENT_060 contains only CS_EVENT_060_01 called by CS_EVENT_070_00; b17.open.1 resolved.",
        "Do not recover/alias content. Implement DemoBuild Evaluate as unconditional false so the branch is unreachable; retain CS_EVENT_060_01 as the real EVENT_060 script; drop missing_asset error handling for the unreachable DemoBuild branch.",
        "None for recovery (confirmed absent). Optional runtime observation of the condition evaluating false in original build.",
        ["p08", "p09"],
    ),
    (
        "Blueprint function bodies/bytecode are not decompiled; animation playback and cut-in flow",
        "runtime_behavior_inferred", "flow_data_known_bytecode_undecoded",
        "inferred",
        "fam_runtime_manifest.json gaps[7]; animation playback/cut-in flow inferred from serialized props and CS_Battle_FamRule_CutIn tree; trick manifest has 9 cut-ins, 19 skill items, flow_script CS_Battle_FamRule_CutIn, entry wait 0.33s, combo threshold 4, sounds and fullscreen movie.",
        "Keep the deterministic sequence reconstructed from the serialized CS_Battle_FamRule_CutIn tree and documented hooks; do not claim BP call-order parity until bytecode/trace confirms it.",
        "Decompile BP bytecode/trace call order for animation playback and cut-in flow; compare against the recovered sequence.",
        ["p43", "p09"],
    ),
    (
        "BCS_ChobiCondition_FamTrickCutIn on the CS_Battle_FamRule_CutIn entry If",
        "resolved_native_default", "resolved_native_default",
        "confirmed_native",
        "fam_runtime_manifest.json gaps[8]; b17.open.2_cutin_condition_defaults resolved: ctor 0x144d91800 writes word [rbx+0x38]=0 (Op=Equal, Value=None; base negate false at 0x14447e970), so serialized empty props evaluate computed_trick == None; Then = fullscreen movie (no-trick), Else = in-scene DA_FamTrickCutIn flipbook.",
        "Use FamTrickCutInRequest::cutin_movie_branch with the native default (computed_trick == None -> fullscreen movie branch); override only from explicit caller input.",
        "No native probe needed; optional caller trace for computed_trick values belongs to gap 5.",
        ["p43"],
    ),
    (
        "The trailing CS_Battle_FamRule_CutIn root If stores BCS_ChobiCondition_FamTableLevel",
        "resolved_native_default", "resolved_native_default",
        "confirmed_native",
        "fam_runtime_manifest.json gaps[9]; b17.open.2 resolved: FamTableLevel ctor 0x144d916e0 defaults Op=Equal, Value=1; trailing cooked condition stores Value=4 with no Op -> current table level == 4; combo If uses Op=GreaterOrEqual Value=4; comparator tables 0x14448d34c / 0x144d6167c map ops 0..5 to sete/setne/setl/setle/setg/setge.",
        "Evaluate trailing condition as current FamTableLevel == 4 via FamTrickCutInRequest::trailing_level_predicate; do not invent an Op serialized value.",
        "No native probe needed; caller trace for current table level belongs to gap 5.",
        ["p43"],
    ),
    (
        "23 of 62 media-backed animation DAs use Loop=UseMediaPlayerSetting",
        "resolved_runtime_default_with_override", "runtime_default_documented_with_override",
        "high (loop flag unresolved natively)",
        "fam_runtime_manifest.json gaps[10]; animation loop counters: 36 media loop Enabled (media_da_enabled), 23 media loop_raw UseMediaPlayerSetting (media_player_setting_unresolved), 3 media Disabled (media_da_disabled), 6 flipbook B looping false, 4 flipbook B looping true; MP_MainGame_Fam_00/01 serialize PlayOnOpen=false and no Loop property.",
        "Default the 23 UseMediaPlayerSetting animations to loop=false with loop_source=media_player_setting_unresolved; allow per-play override and never silently default loop=true; keep loop_source visible in diagnostics.",
        "Resolve the actual MediaPlayer default Loop value on the original runtime (media trace/property inspection) and update the default if observed.",
        ["p43"],
    ),
    (
        "Curve keyframes are decoded in fam_animations.json playback.curve_vectors",
        "data_decoded_not_evaluated", "data_decoded_runtime_evaluation_pending",
        "confirmed_data / unresolved_evaluation",
        "fam_runtime_manifest.json gaps[11]; playback.curve_vectors holds 6 curve assets (3 CurveVector + 3 CurveFloat) and 13 FRichCurveKey records decoded from curves.json (4081 B sha256 cd4ecc39...); b17.open.3_curve_key_data resolved; BP_FamAnim_Timeline_C / DisplayTransform modifiers carried as data only.",
        "Carry decoded curve keys/modifiers as data; do not invent interpolation or timeline evaluation until BP timeline callers are decoded; expose curve accessors for the runtime.",
        "Decompile BP timeline callers (BP_FamAnim_Timeline_C etc.) or trace curve evaluation to determine interpolation, time scale and binding to transforms.",
        ["p43"],
    ),
    (
        "PaperFlipbook sprite/texture pixel payloads are not embedded here",
        "data_driven_external_pixels", "frame_mapping_data_driven_ps4_render_pending",
        "confirmed_data / ps4_render_pending",
        "fam_runtime_manifest.json gaps[12]; 30 PaperFlipbooks (15 character/328 frames, 6 event_010/58 frames, 9 trick/42 frames at 24 fps = 1.75 s); 10 flipbook-backed DAs reference 20 unique FRONT/BACK sprites all resolving; DA_FamAnim_Idle_C_02 flipbook 6+6 frames 0.4 s loop/keep_loaded; b17.binding.flipbooks resolved.",
        "Resolve frame textures by name through texture_inventory/bundle (real extracted sprites) and FamFlipbookTimeline::texture_at(); keep frame timing/run mapping data-driven; do not embed placeholder pixels.",
        "Validate PS4 texture upload and flipbook rendering using real sprite textures; verify frame timing against original runtime.",
        ["p43", "p06"],
    ),
    (
        "Fullscreen cut-in movie T_FAM_RULE_CUTIN",
        "runtime_interface_gap", "request_emitted_runtime_layer_pending",
        "confirmed_data / pending_runtime_layer",
        "fam_runtime_manifest.json gaps[13]; T_FAM_RULE_CUTIN: 1920x1080, 24 fps, 42 frames, 1.749958 s, 653,707 B, sha256 0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604, Main@L4.2 yuv420p, no audio, faststart false; emitted as FullscreenMovie request (chroma_key=true, wait=false); sequence runtime has no separate fullscreen movie layer but it is playable via d11 FamCharacterRuntime::open_media_player(); b17.binding.movies resolved.",
        "Keep emitting the fullscreen cut-in request with chroma_key=true, wait=false; route PS4 playback through the existing d11 media-player path or add an explicit fullscreen layer; remux faststart for PS4 if required.",
        "Implement/verify the fullscreen movie layer in the sequence runtime and PS4 playback path for T_FAM_RULE_CUTIN (42 frames, 1.75 s).",
        ["p43", "p41"],
    ),
    (
        "Audio payloads are not extracted; trick cut-in sound selection emits SoundCue names only",
        "payload_not_extracted", "cue_selection_known_payload_extraction_pending",
        "confirmed_names / payload_pending",
        "fam_runtime_manifest.json gaps[14]; trick manifest single_sounds and combo sounds emit SoundCue names FemmeTrick_Bottle/Rule/Card/Combo1/Combo2 (combo threshold 4, GreaterOrEqual; then Combo1 else Combo2); audio summary 52 SoundWaves @48 kHz, 13/15 SE names referenced.",
        "Map emitted SoundCue names to real extracted SE/SoundWave payloads on PS4; do not synthesize or stub audio; keep name->asset mapping data-driven and fail loudly if a cue has no real payload.",
        "Extract SoundCue/SoundWave payloads and verify the cue mapping for FemmeTrick_* and all 52 Fam audio waves.",
        ["p43"],
    ),
    (
        "Chooser row evaluation is implemented and self-tested",
        "runtime_parity_gap", "host_evaluator_parity_ps4_sequence_execution_pending",
        "inferred_resolved",
        "fam_runtime_manifest.json gaps[15]; fam_chooser_eval.py 143/143 self-test vectors; PS4 sequence runtime carries ordered phase DA lists from CT_MovieSource_Fam_V3 and does not execute the evaluator.",
        "Either execute the parity evaluator inside the PS4 sequence runtime or prove precomputed phase lists equal evaluator output for all 143 vectors + serialized tables; keep fallback DA_FamAnim_Idle_A_00.",
        "Integrate evaluator execution/parity validation in runtime; record outputs on host/device tests.",
        ["p43", "p10"],
    ),
    (
        "DA_FamSkillItem_Deck has 20 empty slots in the cooked asset",
        "blocked_missing_runtime_data", "blocked_cooked_asset_empty",
        "confirmed_blocker",
        "fam_runtime_manifest.json gaps[16]; duplicate of gaps[4]/b17.open.4: DA_FamSkillItem_Deck DeckItems has 20 slots all SkillItemDataAsset=null, NeedRoundCount=0; runtime deck composition absent.",
        "Do not fabricate deck slots or starting Fam skills; treat as blocked input and consume real runtime/save data when recovered.",
        "Same as gap 4: obtain deck-building code or live save fixture (b17.open.4).",
        ["p10", "p43"],
    ),
    (
        "Character rig BP_BT0000 component transforms",
        "serialized_defaults_only", "defaults_carried_construction_and_transitions_undecoded",
        "confirmed_defaults / unresolved_behavior",
        "fam_runtime_manifest.json gaps[17]; characters: rig /Game/Bacchus/Gameplay/Character/Fam/BP_BT0000, types A/B/C, root relative loc (0,0,170), scale 0.075, flipbook yaw -90, movie plane loc (0,0,170) rot (0,-90,90) scale (2.816,1.584,5.28), lip-sync DA_FamMouthTable with 11 clip names; DrinkerStatus thresholds AlcoholMax=15, LevelUpThreshold=5, offset max=2 carried as serialized defaults.",
        "Use the serialized transforms, clip names and thresholds as data; do not invent BP construction scripts, lip-sync sampling or DrinkerStatus transition rules beyond observed serialized values; mark those behaviours blocked.",
        "Decode BP_BT0000 construction scripts, lip-sync sampling (MediaPlayer/voice frames -> mouth clips) and DrinkerStatus transitions via bytecode or original runtime trace.",
        ["p43", "p41"],
    ),
    (
        "PlayFamAnimNoVoice, PlayFamAnimKeepCamera and PreloadFamAnim command parameter semantics are not decoded",
        "request_metadata_only", "flags_carried_semantics_undecoded",
        "confirmed_flags / unresolved_semantics",
        "fam_runtime_manifest.json gaps[18]; request metadata flags no_voice / keep_camera / tag are carried in src/gameplay/fam_runtime.h without inventing behaviour.",
        "Pass no_voice / keep_camera / tag as metadata flags only; do not suppress voice, freeze camera or preload based on guessed semantics until command handlers/BP callers are decoded.",
        "Locate PlayFamAnimNoVoice / PlayFamAnimKeepCamera / PreloadFamAnim native command handlers and BP call sites, then trace their effects in original runtime.",
        ["p43", "p09", "p38"],
    ),
    (
        "Blocking in-scene cut-in playback",
        "documented_reconstruction", "deterministic_reconstruction_documented",
        "inferred_reconstruction",
        "fam_runtime_manifest.json gaps[19]; in-scene cut-in DA_FamTrickCutIn flipbook 42 frames @24 fps = 1.75 s played before trailing FamTableLevel check and idle loop; no serialized wait flag on PlayFamTrickCutIn; entry wait 0.33 s; BP order not decoded.",
        "Keep the deterministic 1.75 s blocking in-scene cut-in playback before the trailing FamTableLevel == 4 check and idle loop as a documented reconstruction; isolate the duration as a parameter for later correction.",
        "Decode PlayFamTrickCutIn call order/any wait semantics via BP bytecode or original runtime trace; adjust duration/order only with evidence.",
        ["p43"],
    ),
]

MANIFEST_HEADLINE = {
    "selected_packages_union": 786, "main_assets": 537, "all_event_scripts": 189,
    "trick_assets": 29, "audio_assets": 52, "animation_das": 72, "media_backed_das": 62,
    "flipbook_backed_das": 10, "movies": 54, "flipbooks": 30, "sprites": 158,
    "textures": 186, "mouth_clips": 11, "chooser_tables": 2,
    "event_scripts_with_script": 126, "relevant_scripts": 45,
    "script_command_exports": 6054, "trick_skill_items": 19, "trick_cutin_entries": 9,
    "audio_waves": 52,
}

RESOLUTIONS = [
    ("b11.open.1_cs_event_060_00", "resolved"),
    ("b11.open.2_cutin_condition_defaults", "resolved"),
    ("b11.open.3_curve_key_data", "resolved"),
    ("b11.chooser_semantics", "resolved_inferred"),
    ("b11.binding.movies", "resolved"),
    ("b11.binding.typeb_mapping", "resolved"),
    ("b11.binding.flipbooks", "resolved"),
    ("b11.binding.audio", "resolved"),
    ("b11.open.4_deck_runtime_composition", "blocked"),
]


def audit_manifest_gaps() -> tuple[dict, list[dict]]:
    m = load_json("analysis/gameplay/fam_runtime_manifest.json")
    require("manifest.headline", m["headline"] == MANIFEST_HEADLINE, json.dumps(m["headline"], sort_keys=True))
    require("manifest.gaps_20", len(m["gaps"]) == 20 and len(GAP_META) == 20,
            f"gaps={len(m['gaps'])} meta={len(GAP_META)}")
    gap_entries = []
    for i, ((keyword, classification, status, confidence, evidence, handling,
             next_probe, owners), gap_text) in enumerate(zip(GAP_META, m["gaps"])):
        require(f"manifest.gap_{i}_keyword", keyword in gap_text,
                f"keyword={keyword!r} text={gap_text[:120]!r}")
        gap_entries.append({
            "index": i,
            "manifest_gap": gap_text,
            "classification": classification,
            "status": status,
            "confidence": confidence,
            "evidence": evidence,
            "required_port_handling": handling,
            "next_probe": next_probe,
            "owners": owners,
        })

    anims = m["animations"]
    backend = Counter(a["backend"] for a in anims)
    loop_counts = Counter((a["backend"], a["loop"], a["loop_source"], a["loop_raw"]) for a in anims)
    require("manifest.animations", len(anims) == 72 and backend == Counter({"media": 62, "flipbook": 10}),
            f"count={len(anims)} backend={dict(backend)}")
    require("manifest.loop_counts", loop_counts == Counter({
        ("media", True, "media_da_enabled", "Enabled"): 36,
        ("media", False, "media_player_setting_unresolved", "UseMediaPlayerSetting"): 23,
        ("media", False, "media_da_disabled", "Disabled"): 3,
        ("flipbook", False, "flipbook_b_looping", False): 6,
        ("flipbook", True, "flipbook_b_looping", True): 4,
    }), str(sorted((str(k), v) for k, v in loop_counts.items())))
    require("manifest.flipbooks", len(m["flipbooks"]) == 30 and Counter(
        f["area"] for f in m["flipbooks"]) == Counter({"character": 15, "trick": 9, "event_010": 6})
        and sum(f["num_frames"] for f in m["flipbooks"]) == 764,
        f"flipbooks={len(m['flipbooks'])} frames={sum(f['num_frames'] for f in m['flipbooks'])}")
    require("manifest.flipbook_backed_das", sum(1 for a in anims if a["backend"] == "flipbook") == 10,
            "10 flipbook DAs")
    require("manifest.movies", len(m["media_sources"]) == 54 and len(
        {x["mp4_filename"] for x in m["media_sources"]}) == 54,
        f"media_sources={len(m['media_sources'])}")
    cutin = next(x for x in m["media_sources"] if x["name"] == "T_FAM_RULE_CUTIN")
    require("manifest.t_fam_rule_cutin", cutin["mp4_filename"] == "T_FAM_RULE_CUTIN.mp4"
            and cutin["width"] == 1920 and cutin["height"] == 1080 and cutin["fps"] == 24.0
            and cutin["frame_count"] == 42 and cutin["duration_seconds"] == 1.749958
            and cutin["bytes"] == 653707 and cutin["has_audio"] is False
            and cutin["sha256"] == "0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604",
            json.dumps(cutin, sort_keys=True))
    trick = m["trick"]
    require("manifest.trick", len(trick["cutins"]) == 9 and len(trick["skill_items"]) == 19
            and trick["fullscreen_movie"] == "T_FAM_RULE_CUTIN"
            and trick["fullscreen_chroma_key"] is True and trick["fullscreen_wait"] is False
            and trick["trailing_level_value"] == 4 and trick["trailing_op_present"] is False
            and trick["entry_wait_seconds"] == 0.33 and trick["combo_threshold"] == 4
            and len(trick.get("single_sounds", {})) == 3,
            json.dumps({k: trick.get(k) for k in (
                "fullscreen_movie", "fullscreen_chroma_key", "fullscreen_wait",
                "trailing_level_value", "trailing_op_present", "entry_wait_seconds",
                "combo_threshold", "single_sounds")}, sort_keys=True))
    require("manifest.characters", m["characters"]["rig_asset"].endswith("/BP_BT0000")
            and m["characters"]["root_relative_location"] == {"x": 0.0, "y": 0.0, "z": 170.0}
            and m["characters"]["root_relative_scale"] == {"x": 0.075, "y": 0.075, "z": 0.075}
            and m["characters"]["mouth_clip_count"] == 11,
            json.dumps({k: m["characters"].get(k) for k in (
                "rig_asset", "root_relative_location", "root_relative_scale", "mouth_clip_count")},
                sort_keys=True))
    require("manifest.chooser", m["chooser"]["table"] == "CT_MovieSource_Fam_V3"
            and m["chooser"]["fallback_animation"] == "DA_FamAnim_Idle_A_00",
            json.dumps({k: m["chooser"].get(k) for k in ("table", "fallback_animation")}, sort_keys=True))

    fa = load_json("analysis/gameplay/fam_animations.json")
    res_items = fa["resolutions"]["items"]
    got_res = [(r["id"], r["status"]) for r in res_items]
    require("manifest.b17_resolutions", got_res == RESOLUTIONS, json.dumps(got_res))
    cv = fa["playback"]["curve_vectors"]
    require("manifest.curves", len(cv) == 6 and sum(v["key_count"] for v in cv.values()) == 13,
            f"assets={len(cv)} keys={sum(v['key_count'] for v in cv.values())}")
    audio = fa["audio"]
    require("manifest.audio", audio["summary"]["total"] == 52
            and audio["summary"]["folders"] == {"SE": 15, "Voice": 37}
            and audio["summary"]["channels"] == {"1": 37, "2": 15}
            and audio["summary"]["sound_classes"] == {"SC_SE": 15, "SC_Voice": 37},
            json.dumps({k: audio["summary"].get(k) for k in (
                "total", "folders", "channels", "sound_classes")}, sort_keys=True))
    require("manifest.audio_waves", len(audio["waves"]) == 52, str(len(audio["waves"])))

    resolutions = [{
        "id": r["id"], "status": r["status"], "question": r.get("question", ""),
        "answer": r.get("answer", ""), "evidence_level": r.get("evidence_level"),
        "remaining_unknowns": r.get("remaining_unknowns", []),
    } for r in res_items]
    manifest = {
        "classification": "mixed_resolved_and_explicit_blockers",
        "confidence": "per_entry",
        "headline": m["headline"],
        "gap_count": len(gap_entries),
        "classification_counts": dict(sorted(Counter(
            g["classification"] for g in gap_entries).items())),
        "status_counts": dict(sorted(Counter(g["status"] for g in gap_entries).items())),
        "evidence_summary": {
            "animations_total": len(anims), "media_backed": backend["media"],
            "flipbook_backed": backend["flipbook"],
            "loop_media_use_media_player_setting": 23,
            "loop_media_enabled": 36, "loop_media_disabled": 3,
            "flipbooks": len(m["flipbooks"]),
            "flipbook_frames_by_area": {
                "character": 328, "event_010": 58, "trick": 42},
            "movies": len(m["media_sources"]),
            "t_fam_rule_cutin": cutin,
            "audio_waves": 52, "audio_se": 15, "audio_voice": 37,
            "curve_assets": 6, "curve_keys": 13,
            "trick_cutins": 9, "trick_skill_items": 19,
            "deck_slots": 20, "deck_empty": True,
        },
        "gaps": gap_entries,
    }
    return manifest, resolutions

# --------------------------------------------------------------------------
# bIsEnabled native filter finding, stale claims, port snapshot, assembly
# --------------------------------------------------------------------------

def build_bisenabled_gap(native: dict, rule0010: dict, legacy: dict) -> dict:
    filt = native["player_progress_subsystem_bIsEnabled_filter"]
    return {
        "classification": "native_consumer_resolved_scope_partial",
        "confidence": "confirmed_for_subsystem_enabled_container / unresolved_for_selection_path",
        "summary": "The native bIsEnabled consumer is identified: BCS_PlayerProgressSubsystem (a UGameInstanceSubsystem) has a vtable method at 0x144e0c060 that calls 0x144e06b10. That function enumerates AssetRegistry entries, resolves BCS_SkillItemDataAsset::StaticClass (0x144cff420; base class of BCS_FamSkillItemDataAsset), looks up the property FName 'bIsEnabled' (ASCII at 0x147392bc0, length 10, lea xrefs 0x144e06c1b and 0x144e06fac) and adds filtered assets to a subsystem container. Therefore bIsEnabled=false assets (Fam 0005/0010/0016 and legacy skill 0006/0007/0008) are excluded from this enabled-item container. Whether every gameplay selection path (notably SelectRandomFamSkillItem 0x144d279a0 -> 0x144df6c00) goes through that filtered container is not yet traced and remains open.",
        "evidence": {
            "native_chain": filt,
            "native_function_summary": {
                "registration": "0x144cfba40 (BCS_PlayerProgressSubsystem, /Script/Bacchus, class_slot 0x148afe418)",
                "ctor_thunk": "0x144d0f5c0 -> jmp 0x144d11460",
                "ctor_vtable_lea": "0x144d1147e -> 0x14790b3c0",
                "vtable_slot": "0x14790b668 (= vtable + 85*8) -> 0x144e0c060",
                "filter_call": "0x144e0c141 -> 0x144e06b10 (only .text call site)",
                "property": "ASCII 'bIsEnabled' @ 0x147392bc0 (UTF-16 also @ 0x147396be0); FName lookup 0x141303e40 with length 10 (mov edx,0xa at 0x144e06c22)",
                "base_class_filter": "0x144cff420 BCS_SkillItemDataAsset::StaticClass called at 0x144e06f33 and 0x144e07194",
                "asset_add_helper": "0x144e03ff0 called at 0x144e06ecb and 0x144e0726a",
                "editor_guard": "0x144480680 (xor al,al; ret) called at 0x144e06c08 and 0x144e06f99; these guarded paths are never taken in shipping and likely represent editor-only handling (hypothesis)",
            },
            "affected_assets": {
                "fam_skills_bIsEnabled_false": rule0010["evidence"]["bIsEnabled_false"],
                "legacy_skill_bIsEnabled_false": sorted(legacy["evidence"]["legacy_assets"]),
                "fam_0005_0016_still_in_cooked_pools": {
                    "DA_FamSkillItem_0005": ["DA_GameLevel_01", "DA_GameLevel_02", "DA_GameLevel_03",
                                             "DA_GameLevel_04", "DA_GameLevel_05"],
                    "DA_FamSkillItem_0016": ["DA_GameLevel_04", "DA_GameLevel_05"],
                },
                "fam_0010_excluded_everywhere": True,
            },
            "peer_cross_checks": [
                {"agent": "agent-1 (p06)", "finding": "Confirmed BCS_ChobiCondition_DemoBuild Evaluate 0x144d90f80 -> 0x144480680 xor al,al; ret (always false) and T_SRS_G_NoGradient is a real Texture2D (not missing), in #p06/#p59."},
                {"agent": "agent-23 (p08)", "finding": "Independently confirmed CS_Battle_FamRule_Suggest has no FamSkillID 10 case, in #p08/#p59."},
            ],
        },
        "unresolved": {
            "question": "Does Fam skill selection / level pool rolling consult the BCS_PlayerProgressSubsystem enabled-item container (offset fields 0x698/0x6b0 read in helper 0x144df6c00) or the raw DA_GameLevel FamSkillItems pool?",
            "why_it_matters": "0005 (Inferno Seven) and 0016 (Blind Shuffle) are bIsEnabled=false yet serialized in the main FamSkill list and GameLevel pools with real weights/costs; current bar_rules excludes them via fam_rule_eligible (!rule.enabled). If selection bypasses the filtered container, those two may be selectable in the original game.",
            "next_probe": "Disassemble/trace BCS_PlayerProgressSubsystem::SelectRandomFamSkillItem 0x144d279a0 -> 0x144df6c00 (reads [rbx+0x6b0]/[rbx+0x698]) and its callers; identify whether it reads the filtered array or raw pool; confirm with an original-build runtime trace when a pool contains 0005/0016.",
        },
        "required_port_handling": [
            "Exclude bIsEnabled=false assets from the native-equivalent enabled item container and from selectable skill cards/UI; the current find_enabled_skill_by_id / skill_card_is_selectable / fam_rule_eligible(!enabled) behavior is consistent with the subsystem filter.",
            "Keep 0005/0016 in the cooked main list and level pools as data (do not delete or rewrite weights/costs); separate raw pool parsing from enabled-list filtering.",
            "Keep 0010 blocked/content-less and legacy 0006-0008 archived as disabled; never synthesize localization or effects.",
            "Do not claim bIsEnabled has no gameplay effect (stale comment in rules.h); until SelectRandomFamSkillItem is traced, keep disabled Fam rules excluded from selection (conservative) and track the probe as an explicit blocker.",
        ],
        "owners": ["p10", "p43", "p38"],
    }


STALE_CLAIMS = [
    {
        "id": "stale.g03_u14",
        "location": "reports/tasks/g03.md:65 (U14) and :31",
        "claim": "Flags CS_EVENT_060_00 as a missing stool branch asset and says T_SRS_G_NoGradient is not modeled/missing.",
        "corrected_fact": "CS_EVENT_060_00 is absent by design in shipping (unreachable DemoBuild+HasKey branch; DemoBuild Evaluate always false); T_SRS_G_NoGradient is a real shipped 512x1 Texture2D extracted to PNG and packed in the bundle (index 1371).",
        "evidence": ["gaps.cs_event_060_00", "gaps.t_srs_g_nogradient", "native_evidence.demobuild"],
        "owners": ["p06", "p08"],
    },
    {
        "id": "stale.search_collection_u14",
        "location": "src/gameplay/search_collection.cpp:518-522 (U14)",
        "claim": "Claims T_SRS_G_NoGradient is absent from the export and gives a flat gradient fallback; treats DemoBuild+Gold missing_asset/EventScriptMissing as a live stool-flow outcome.",
        "corrected_fact": "NoGradient exists and is white; the DemoBuild condition is unconditionally false so CS_EVENT_060_00 can never be selected at runtime; no missing_asset error path should be reachable for case 0.",
        "evidence": ["gaps.cs_event_060_00", "gaps.t_srs_g_nogradient"],
        "owners": ["p08"],
    },
    {
        "id": "stale.rules_h_bisenabled",
        "location": "src/gameplay/rules/rules.h:202-212 (comments)",
        "claim": "States bIsEnabled actual meaning is unresolved / NOT used to filter pools, and says 0005 is in GameLevel levels 01-04.",
        "corrected_fact": "Native filter found in BCS_PlayerProgressSubsystem (vtable method 0x144e0c060 -> 0x144e06b10 filters AssetRegistry BCS_SkillItemDataAsset entries on bIsEnabled). 0005 is actually present in all five GameLevel pools 01-05 (weight 1.0, cost 50); 0016 in 04-05 (weight 1.5, cost 200). Whether pool selection uses the filtered list vs raw pools is the remaining SelectRandomFamSkillItem probe.",
        "evidence": ["gaps.bIsEnabled_native_filter", "gaps.rule_0010_fam_skill"],
        "owners": ["p10", "p43"],
    },
    {
        "id": "stale.r03_bisenabled",
        "location": "reports/tasks/r03.md:49 (and open-probe line 91)",
        "claim": "Lists meaning/consumer behavior of Fam bIsEnabled:false as unresolved.",
        "corrected_fact": "Consumer identified in BCS_PlayerProgressSubsystem (filter function 0x144e06b10, property xrefs 0x144e06c1b/0x144e06fac); scope limited to enabled-item container until SelectRandomFamSkillItem is traced.",
        "evidence": ["gaps.bIsEnabled_native_filter"],
        "owners": ["p10"],
    },
]


def port_handling_snapshot() -> dict:
    def read(rel: str) -> str:
        path = REPO_ROOT / rel
        return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""

    rules_h = read("src/gameplay/rules/rules.h")
    bar_cpp = read("src/gameplay/bar_rules.cpp")
    fam_h = read("src/gameplay/fam_runtime.h")
    search_cpp = read("src/gameplay/search_collection.cpp")
    tests_cpp = read("tests/gameplay/test_rules.cpp")
    model_h = read("src/gameplay/data/model.h")
    model_cpp = read("src/gameplay/data/model.cpp")
    return {
        "note": "Informational snapshot of port source state at audit time; not used as original-game evidence and not asserted by --check.",
        "rules_h": {
            "has_unresolved_bIsEnabled_comment": "[unresolved] bIsEnabled semantics" in rules_h,
            "comment_says_0005_levels_01_04": "0005 in levels" in rules_h and "01-04" in rules_h,
            "has_fam_skill_enabled_flag": "bool fam_skill_enabled_flag" in rules_h,
            "has_fam_skill_in_level_pool": "bool fam_skill_in_level_pool" in rules_h,
        },
        "bar_rules_cpp": {
            "fam_rule_eligible_rejects_disabled": '!rule.enabled' in bar_cpp and 'fail("disabled")' in bar_cpp,
            "blocks_rule_0010_without_effects_or_loc": "Rule 0010 is typed disabled" in bar_cpp,
            "has_find_legacy_skill": "find_legacy_skill" in bar_cpp,
        },
        "gameplay_data_model": {
            "has_find_enabled_skill_by_id": "find_enabled_skill_by_id" in model_h
                and "find_enabled_skill_by_id" in model_cpp,
        },
        "fam_runtime_h": {
            "has_cutin_movie_branch": "cutin_movie_branch" in fam_h,
            "has_trailing_level_predicate": "trailing_level_predicate" in fam_h,
            "has_media_player_setting_unresolved": "media_player_setting_unresolved" in fam_h,
            "has_no_voice_flag": "no_voice" in fam_h,
            "has_keep_camera_flag": "keep_camera" in fam_h,
            "has_fullscreen_movie_request": "FullscreenMovie" in fam_h,
        },
        "search_collection_cpp": {
            "has_stale_U14_claim": "Missing CS_EVENT_060_00 and T_SRS_G_NoGradient" in search_cpp,
            "mentions_missing_asset_for_stool": "missing_asset=true" in search_cpp,
        },
        "tests_gameplay_test_rules_cpp": {
            "legacy_not_selectable_assertion": "!skill_card_is_selectable(*legacy)" in tests_cpp,
            "bIsEnabled_unresolved_comment": "bIsEnabled flags and unresolved pool semantics" in tests_cpp,
        },
    }


OWNER_ROUTING = {
    "p06": {
        "agent": "agent-1",
        "items": ["T_SRS_G_NoGradient present (use real texture in SRS materials)",
                  "flipbook sprite/texture pixels (gap 12)"],
        "notify": "Correct stale g03 U14 / material binding claims; NoGradient is a real 512x1 white texture bound to 16 params of MI_PP_SRSOutline and _Search.",
    },
    "p08": {
        "agent": "agent-23",
        "items": ["CS_EVENT_060_00 dead reference in CS_Serach_ConfirmFinishSearch (gap 6)",
                  "search_collection.cpp U14 stale claim and DemoBuild dead branch handling"],
        "notify": "DemoBuild Evaluate is always false; remove missing_asset error path for the unreachable branch and correct U14.",
    },
    "p09": {
        "agent": "agent-4",
        "items": ["EventScript VM handling of CS_EVENT_060_00 / real sibling CS_EVENT_060_01",
                  "PlayFamAnim command semantics (gap 18)", "BP bytecode gaps 0/7"],
        "notify": "Do not alias 060_00 to 060_01; implement DemoBuild false short-circuit; 060_01 is called by CS_EVENT_070_00.",
    },
    "p10": {
        "agent": "agent-12",
        "items": ["rule 0010 disabled placeholder + missing SYS_01RUL_10_00/01",
                  "legacy DA_SkillItem_0006/7/8 placeholders + KeyItem replacements",
                  "bIsEnabled native filter and SelectRandomFamSkillItem probe",
                  "deck composition (gaps 4/16)", "chooser parity (gaps 2/15)"],
        "notify": "Native filter found in BCS_PlayerProgressSubsystem (0x144e06b10); updates rules.h stale comment; keep 0010 blocked/legacy excluded; open probe SelectRandomFamSkillItem 0x144d279a0.",
    },
    "p38": {
        "agent": "agent-7",
        "items": ["native condition chains DemoBuild/HasKey/PlayerProgressSubsystem filter",
                  "ChobiScript VM/caller trace gaps 0/5/6/8/9/18"],
        "notify": "Native chain evidence for DemoBuild stub and PPS bIsEnabled filter; next probe caller trace for SelectRandomFamSkillItem and cut-in computed inputs.",
    },
    "p41": {
        "agent": "agent-28",
        "items": ["localization absence SYS_01RUL_10_00/01 (gap with rule 0010)",
                  "widget/BP bytecode gap 0", "fullscreen movie layer gap 13",
                  "rig/mouth clip UI gap 17", "SRS outline material presence"],
        "notify": "Do not invent rule 0010 text; 38 FamRule entries omit only SYS_01RUL_10_00/01 (0 exe occurrences); no Text/UI fallback should fabricate it.",
    },
    "p43": {
        "agent": "agent-20",
        "items": ["Fam skill runtime rule 0010/legacy/bIsEnabled selection",
                  "deck, cut-in sequence, animation playback, media/flipbook, audio cues, chooser, curves, rig/lip-sync, command flags (all manifest gaps)"],
        "notify": "Full classification of 20 Fam manifest gaps with required port handling and next probes; bIsEnabled filter scope and open selection probe.",
    },
}


def build_audit(exe_path: Path) -> dict:
    CHECKS.clear()
    native = audit_native(exe_path)
    exe_bytes = exe_path.read_bytes()
    cs = audit_cs_event_060_00()
    ng = audit_nogradient()
    rule0010 = audit_rule_0010(exe_bytes)
    legacy = audit_legacy_skills()
    manifest, resolutions = audit_manifest_gaps()
    bis = build_bisenabled_gap(native, rule0010, legacy)

    gaps = {
        "cs_event_060_00": cs,
        "t_srs_g_nogradient": ng,
        "rule_0010_fam_skill": rule0010,
        "legacy_disabled_skill_placeholders": legacy,
        "bIsEnabled_native_filter": bis,
    }
    failed = [c for c in CHECKS if not c["ok"]]
    require("audit.all_checks", not failed, f"failed={len(failed)}")
    open_blockers = [
        {
            "id": "bIsEnabled_selection_path",
            "scope": "rule 0010 / 0005 / 0016 / legacy selection",
            "blocker": "SelectRandomFamSkillItem (0x144d279a0 -> 0x144df6c00) not traced to filtered subsystem container vs raw level pool.",
            "next_probe": bis["unresolved"]["next_probe"],
            "owners": ["p10", "p43", "p38"],
        },
        {
            "id": "deck_runtime_composition",
            "scope": "manifest gaps 4, 16; b17.open.4",
            "blocker": "DA_FamSkillItem_Deck has 20 empty slots; no cooked asset or save fixture defines runtime composition.",
            "next_probe": "Find gameplay deck-building code or live/save fixture populating DA_FamSkillItem_Deck; trace on original runtime.",
            "owners": ["p10", "p43"],
        },
        {
            "id": "blueprint_bytecode",
            "scope": "manifest gaps 0, 7",
            "blocker": "BP_BT0000, GA_MainGame_*, animation BPs and widget function bodies/bytecode are not decompiled; callers/predicates inferred from serialized data/native ctors.",
            "next_probe": "Decompile UE 5.8 BP bytecode or capture original-runtime traces for command ordering and effects.",
            "owners": ["p43", "p09", "p41", "p38"],
        },
        {
            "id": "engine_runtime_parity",
            "scope": "manifest gaps 1, 2, 15, 19",
            "blocker": "MediaPlayer/PaperZD/PaperFlipbook runtime semantics, chooser evaluator execution in PS4 runtime, and 1.75 s cut-in wait are inferred/reconstructed or host-only.",
            "next_probe": "Validate on PS4/host harness against original runtime traces; execute chooser parity evaluator inside sequence runtime.",
            "owners": ["p43", "p10"],
        },
        {
            "id": "audio_payloads_and_voice_selection",
            "scope": "manifest gaps 3, 14",
            "blocker": "Raw audio payloads not extracted; Voice clip selection (0/37 Voice references direct) and SoundCue->SoundWave mapping not decoded.",
            "next_probe": "Extract real SoundWave payloads and decode PlaySE/SoundCue/Voice selection.",
            "owners": ["p43"],
        },
        {
            "id": "cutin_runtime_inputs_callers",
            "scope": "manifest gaps 5, 8, 9",
            "blocker": "Native condition defaults resolved, but callers/save paths computing EBCS_FamTrickCutIn and FamTableLevel are not fully traced.",
            "next_probe": "Trace gameplay callers of FamTrickCutInRequest inputs (computed_trick, current table level).",
            "owners": ["p43", "p38"],
        },
        {
            "id": "curve_timeline_evaluation",
            "scope": "manifest gap 11",
            "blocker": "6 curve assets / 13 FRichCurveKey records decoded but not evaluated; BP timeline callers not decoded.",
            "next_probe": "Decode BP_FamAnim_Timeline_C callers or trace curve sampling/interpolation.",
            "owners": ["p43"],
        },
        {
            "id": "fullscreen_movie_layer",
            "scope": "manifest gap 13",
            "blocker": "Sequence runtime has no separate fullscreen movie layer; T_FAM_RULE_CUTIN is emitted as FullscreenMovie request only (playable via d11 open_media_player).",
            "next_probe": "Route fullscreen request to d11 media player or add fullscreen layer; verify PS4 playback.",
            "owners": ["p43", "p41"],
        },
        {
            "id": "rig_lipsync_drinker_status",
            "scope": "manifest gap 17",
            "blocker": "BP_BT0000 construction scripts, lip-sync sampling and DrinkerStatus transitions not decoded; serialized transforms/clips/thresholds carried.",
            "next_probe": "Decode BP construction/lip-sync sampling/DrinkerStatus transitions or capture runtime trace.",
            "owners": ["p43", "p41"],
        },
        {
            "id": "command_flag_semantics",
            "scope": "manifest gap 18",
            "blocker": "PlayFamAnimNoVoice / PlayFamAnimKeepCamera / PreloadFamAnim parameter semantics not decoded; carried as metadata flags only.",
            "next_probe": "Locate native command handlers and BP call sites, trace flag effects.",
            "owners": ["p43", "p09", "p38"],
        },
    ]
    return {
        "schema": "dgps4.asset-gap-audit.v1",
        "task": "p59",
        "grade": "owner",
        "agent": "agent-40",
        "audit_date": "2026-12-30",
        "generated_by": "tools/gameplay/asset_gap_audit.py",
        "source_policy": "Derived evidence only (JSON/scripts/docs); no original game binaries/media committed. Original executable read locally from C:/dgps4-cache/original.",
        "classification_legend": {
            "present_not_missing": "Asset exists in cooked shipping data and is extracted/packed; not a gap.",
            "dead_reference_confirmed": "Reference exists in cooked data but target absent from shipping build and proven unreachable.",
            "disabled_placeholder_no_content": "Disabled shipped data asset with no gameplay content or localization; do not invent content.",
            "disabled_placeholder_replaced": "Legacy disabled asset superseded by a different shipped asset class; keep only as archived data.",
            "native_consumer_resolved_scope_partial": "Native consumer found; scope of effect partially resolved with explicit remaining probe.",
            "runtime_behavior_inferred": "Behavior inferred from serialized data/native ctors; BP bytecode not decoded.",
            "engine_behavior_inferred": "Engine/plugin semantics inferred; PS4 execution not verified.",
            "data_driven_external_pixels": "Pixels resolved externally via real texture inventory/bundle.",
            "blocked_missing_runtime_data": "Cooked/runtime data absent; explicit blocker with next probe.",
            "resolved_native_default": "Native constructor/evaluator resolves default semantics.",
            "resolved_runtime_default_with_override": "Documented conservative runtime default with per-play override.",
            "reimplemented_data_driven_self_tested": "Host evaluator implemented and self-tested; runtime integration parity pending.",
            "runtime_parity_gap": "Evaluator exists but PS4 sequence runtime does not execute it yet.",
            "payload_not_extracted": "Metadata/cue names known; real payload extraction pending.",
            "data_decoded_not_evaluated": "Decoded data present; runtime evaluation not implemented.",
            "partially_resolved_contract": "Input/interface contract identified; caller tracing pending.",
            "documented_reconstruction": "Deterministic runtime reconstruction from manifest data with explicit evidence label.",
            "request_metadata_only": "Command parameter flags carried as metadata; semantics undecoded.",
            "runtime_interface_gap": "Data/request exists; runtime layer or device playback path still pending.",
            "serialized_defaults_only": "Serialized defaults carried; BP construction/transition behavior undecoded.",
        },
        "original_exe": {"path_name": native["path_name"], "bytes": native["bytes"],
                         "sha256": native["sha256"]},
        "summary": {
            "core_items_audited": 5,
            "cs_event_060_00": cs["classification"],
            "t_srs_g_nogradient": ng["classification"],
            "rule_0010_fam_skill": rule0010["classification"],
            "legacy_disabled_skill_placeholders": legacy["classification"],
            "bIsEnabled_native_filter": bis["classification"],
            "manifest_gaps_audited": manifest["gap_count"],
            "manifest_classification_counts": manifest["classification_counts"],
            "open_blockers": len(open_blockers),
            "evidence_checks_total": len(CHECKS),
            "evidence_checks_passed": sum(1 for c in CHECKS if c["ok"]),
            "evidence_checks_failed": 0,
            "stale_claims_corrected": len(STALE_CLAIMS),
        },
        "gaps": gaps,
        "fam_runtime_manifest_gaps": manifest,
        "b17_resolutions": resolutions,
        "stale_claim_corrections": STALE_CLAIMS,
        "owner_routing": OWNER_ROUTING,
        "open_blockers": open_blockers,
        "port_handling_snapshot": port_handling_snapshot(),
        "native_evidence": native,
        "verification": {
            "checks_total": len(CHECKS),
            "checks_passed": sum(1 for c in CHECKS if c["ok"]),
            "checks_failed": 0,
            "checks": CHECKS,
        },
    }


def serialize_audit(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="p59 asset gap audit")
    parser.add_argument("--exe", default=str(DEFAULT_EXE),
                        help="path to original Win64 shipping executable")
    parser.add_argument("--check", action="store_true",
                        help="verify committed JSON matches generated output; never writes")
    args = parser.parse_args(argv)
    exe_path = Path(args.exe)
    try:
        data = build_audit(exe_path)
    except AuditError as exc:
        failed = [c for c in CHECKS if not c["ok"]]
        print(f"FAIL: {exc}", file=sys.stderr)
        for c in failed:
            print(f"  failed check: {c['id']}: {c['detail']}", file=sys.stderr)
        return 2
    text = serialize_audit(data)
    out_path = REPO_ROOT / OUTPUT_REL
    out_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if args.check:
        if not out_path.exists():
            print(f"FAIL: {OUTPUT_REL} does not exist", file=sys.stderr)
            return 1
        existing = out_path.read_bytes().decode("utf-8")
        if existing != text:
            print(f"FAIL: {OUTPUT_REL} differs from generated output "
                  f"(filesize={len(existing.encode('utf-8'))} generated={len(text.encode('utf-8'))})",
                  file=sys.stderr)
            return 1
        print(f"OK {OUTPUT_REL} matches generated output: {len(text.encode('utf-8'))} bytes, "
              f"{len(CHECKS)} checks, sha256={out_sha}")
        return 0
    out_path.write_bytes(text.encode("utf-8"))
    print(f"WROTE {OUTPUT_REL}: {len(text.encode('utf-8'))} bytes, "
          f"{len(CHECKS)} checks passed, sha256={out_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


