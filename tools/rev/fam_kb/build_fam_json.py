#!/usr/bin/env python3
"""Deterministic p43 builder: enriches hand-curated KB records with PE anchors.

Reads the original Shipping executable locally (DG_ORIGINAL_EXE or the standard
cache path), disassembles every anchored function with capstone 5.0.7, verifies
call sites/vtables/thunks/constants, and emits analysis/rev/fam_functions.json.
The pure-stdlib verifier tools/rev/fam_runtime_probe.py independently re-checks
every emitted anchor and cooked-data cross-reference.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import revlib  # noqa: E402
from capstone import x86  # noqa: E402

import kb_fam_meta as META  # noqa: E402
import kb_fam_meta_b17 as META_B17  # noqa: E402
import kb_fam_meta_maps as META_MAPS  # noqa: E402
import kb_fam_meta_flows as META_FLOWS  # noqa: E402
import kb_fam_functions_a as FA  # noqa: E402
import kb_fam_functions_b as FB  # noqa: E402
import kb_fam_functions_c as FC  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "analysis" / "rev" / "fam_functions.json"
EXE = revlib.EXE_PATH


def linear_prefix(e: revlib.Exe, va: int):
    end = e.function_end(va)
    code = e.read_va(va, min(end - va, 0x400))
    insns = []
    for i in e.md.disasm(code, va):
        insns.append(i)
        if i.mnemonic in ("ret", "int3"):
            break
        if i.mnemonic == "jmp":
            break
        if len(insns) >= 64:
            break
    if not insns:
        raise RuntimeError(f"no instructions at {va:#x}")
    return insns


def enrich(e: revlib.Exe, raw: dict, names_by_va: dict[int, str]) -> dict:
    va = int(raw["va"], 16) if isinstance(raw["va"], str) else raw["va"]
    hit = e.containing_function(va)
    if hit and hit[0] == va:
        size = hit[1] - va
        insns = e.disasm(va, size)
        anchor_kind = "pdata_full_function"
    else:
        insns = linear_prefix(e, va)
        size = insns[-1].address + insns[-1].size - va
        anchor_kind = "linear_entry_prefix"
    blob = e.read_va(va, size)
    if len(blob) != size:
        raise RuntimeError(f"short read at {va:#x}")
    call_sites = []
    direct = []
    for i in insns:
        if i.mnemonic == "call":
            if i.operands and i.operands[0].type == x86.X86_OP_IMM:
                tgt = i.operands[0].imm & 0xFFFFFFFFFFFFFFFF
                off = i.address - va
                site = {"offset": off, "target": f"{tgt:#x}"}
                if tgt in names_by_va:
                    site["callee"] = names_by_va[tgt]
                call_sites.append(site)
                direct.append(tgt)
            elif i.operands and i.operands[0].type == x86.X86_OP_MEM and i.operands[0].mem.base == x86.X86_REG_RIP:
                tgt = i.address + i.size + i.operands[0].mem.disp
                site = {"offset": i.address - va, "indirect_rip": f"{tgt:#x}"}
                call_sites.append(site)
    rec = {
        "id": raw["id"],
        "name": raw["name"],
        "va": f"{va:#x}",
        "group": raw["group"],
        "role": raw["role"],
        "confidence": raw.get("confidence", "confirmed-static"),
        "anchor_kind": anchor_kind,
        "size": size,
        "anchor_sha256": hashlib.sha256(blob).hexdigest(),
        "entry_bytes_hex": blob[:16].hex(),
        "call_sites": call_sites,
        "pseudocode": raw["pseudocode"],
        "fields": raw.get("fields", []),
        "vectors": raw.get("vectors", []),
        "blockers": raw.get("blockers", []),
    }
    if raw.get("links"):
        rec["links"] = raw["links"]
    if raw.get("notes"):
        rec["notes"] = raw["notes"]
    return rec


def enrich_classes(e: revlib.Exe, classes: list[dict]) -> list[dict]:
    out = []
    for c in classes:
        c = dict(c)
        vt = int(c["vtable_va"], 16)
        slots = {}
        for s in c["verified_slots"]:
            slot = int(s)
            q = int.from_bytes(e.read_va(vt + slot * 8, 8), "little")
            slots[str(slot)] = f"{q:#x}"
        c["verified_slots"] = slots
        # registration anchor
        rva = int(c["registration_va"], 16)
        hit = e.containing_function(rva)
        rsize = (hit[1] - rva) if hit and hit[0] == rva else 0x40
        rb = e.read_va(rva, rsize)
        c["registration"] = {
            "va": f"{rva:#x}",
            "size": rsize,
            "anchor_sha256": hashlib.sha256(rb).hexdigest(),
            "entry_bytes_hex": rb[:16].hex(),
        }
        # thunk anchor: mov rcx,[rcx]; test rcx,rcx; jne ctor; ret
        tva = int(c["thunk_va"], 16)
        tb = e.read_va(tva, 13)
        if not (tb[:8] == bytes.fromhex("488b094885c90f85") and tb[12] == 0xC3):
            raise RuntimeError(f"unexpected thunk bytes at {tva:#x}: {tb.hex()}")
        disp = int.from_bytes(tb[8:12], "little", signed=True)
        target = tva + 12 + disp
        ctor = int(c["constructor_va"], 16)
        if target != ctor:
            raise RuntimeError(f"thunk {tva:#x} -> {target:#x}, expected {ctor:#x}")
        c["thunk"] = {
            "va": f"{tva:#x}",
            "bytes_hex": tb.hex(),
            "jump_target": f"{target:#x}",
            "matches_constructor": True,
        }
        out.append(c)
    return out


def main():
    e = revlib.Exe()
    assert e.sha256 == META.EXE_SHA256, e.sha256
    all_raw = FA.FUNCTIONS + FB.FUNCTIONS + FC.FUNCTIONS
    ids = [r["id"] for r in all_raw]
    if len(ids) != len(set(ids)):
        dup = sorted({x for x in ids if ids.count(x) > 1})
        raise SystemExit(f"duplicate ids: {dup}")
    vas = [int(r["va"], 16) for r in all_raw]
    if len(vas) != len(set(vas)):
        dup = sorted({hex(x) for x in vas if vas.count(x) > 1})
        raise SystemExit(f"duplicate vas: {dup}")
    names_by_va = {int(r["va"], 16): r["id"] for r in all_raw}
    funcs = [enrich(e, r, names_by_va) for r in all_raw]
    funcs.sort(key=lambda r: (r["group"], int(r["va"], 16)))
    classes = enrich_classes(e, META.CLASSES)

    # Verify constants we cite from data memory.
    const_checks = []
    for c in META.CONSTANTS:
        va = int(c["va"], 16)
        blob = e.read_va(va, c["size"])
        h = hashlib.sha256(blob).hexdigest()
        if "hex" in c and blob.hex() != c["hex"]:
            raise SystemExit(f"constant mismatch {c['name']} at {va:#x}: {blob.hex()} != {c['hex']}")
        if "sha256" in c and h != c["sha256"]:
            raise SystemExit(f"constant hash mismatch {c['name']}")
        cc = dict(c)
        cc["anchor_sha256"] = h
        cc["bytes_hex"] = blob.hex()
        const_checks.append(cc)

    # Verify b17 check mapping covers exactly 133 distinct checks.
    b17_ids = []
    for cat in META_B17.B17_CHECK_MAPPING:
        if len(cat["check_ids"]) != cat["check_count"]:
            raise SystemExit(f"b17 category count mismatch {cat['category']}: {len(cat['check_ids'])} != {cat['check_count']}")
        b17_ids.extend(cat["check_ids"])
    if len(b17_ids) != 133 or len(set(b17_ids)) != 133:
        raise SystemExit(f"b17 mapping must cover 133 unique checks, got {len(b17_ids)}/{len(set(b17_ids))}")

    # Verify manifest 20-gap alignment and hashes.
    manifest = json.loads((REPO / "analysis" / "gameplay" / "fam_runtime_manifest.json").read_text(encoding="utf-8"))
    if "triggers" in manifest:
        raise SystemExit("unexpected top-level manifest triggers key")
    manifest_gaps = manifest["gaps"]
    if len(manifest_gaps) != 20 or len(META_MAPS.MANIFEST_GAP_CROSSREF) != 20:
        raise SystemExit("manifest gap count mismatch")
    gap_out = []
    for i, (mg, xr) in enumerate(zip(manifest_gaps, META_MAPS.MANIFEST_GAP_CROSSREF)):
        if xr["index"] != i:
            raise SystemExit(f"gap index mismatch at {i}")
        if xr["manifest_gap"] != mg:
            raise SystemExit(f"gap text mismatch at {i}:\n{mg!r}\n{xr['manifest_gap']!r}")
        g = dict(xr)
        g["gap_sha256"] = hashlib.sha256(mg.encode("utf-8")).hexdigest()
        gap_out.append(g)

    # Verify all VAs referenced by runtime_flows/b17 mapping/maps exist in the exe text.
    ref_vas = set()
    for fl in META_FLOWS.RUNTIME_FLOWS:
        for v in fl.get("entry_functions", []) + fl.get("related_functions", []):
            ref_vas.add(v)
    for cat in META_B17.B17_CHECK_MAPPING:
        for fn in cat.get("exe_functions", []):
            ref_vas.add(fn["va"])
    for xr in gap_out:
        for v in xr.get("resolved_by", []):
            ref_vas.add(v)
    for b in META_MAPS.BLOCKERS:
        for v in b.get("related_functions", []):
            ref_vas.add(v)
    known_vas = {r["va"] for r in funcs}
    missing = sorted(v for v in ref_vas if v not in known_vas)
    if missing:
        raise SystemExit(f"referenced VAs not in function records: {missing}")

    out = {
        "schema": META.SCHEMA,
        "generator": "tools/rev/fam_kb/build_fam_json.py",
        "verifier": "tools/rev/fam_runtime_probe.py",
        "generator_version": META.GENERATOR_VERSION,
        "task": "p43",
        "agent": "agent-20",
        "source_policy": META.SOURCE_POLICY,
        "original_exe": {
            "path_name": META.EXE_NAME,
            "bytes": EXE.stat().st_size,
            "sha256": META.EXE_SHA256,
            "image_base": f"{e.base:#x}",
            "machine": f"{e.pe.FILE_HEADER.Machine:#x}",
            "optional_magic": f"{e.pe.OPTIONAL_HEADER.Magic:#x}",
            "sections": [s["name"] for s in e.sections],
        },
        "confidence_legend": META.CONFIDENCE_LEGEND,
        "evidence_scope": META.EVIDENCE_SCOPE,
        "commands": classes,
        "data_layouts": META.DATA_LAYOUTS,
        "constants": const_checks,
        "functions": funcs,
        "runtime_flows": META_FLOWS.RUNTIME_FLOWS,
        "rule_0010_and_legacy": META_FLOWS.RULE_0010_AND_LEGACY,
        "b17_check_mapping": META_B17.B17_CHECK_MAPPING,
        "manifest_trigger_mapping": META_MAPS.MANIFEST_TRIGGER_MAPPING,
        "manifest_gap_crossref": gap_out,
        "blockers": META_MAPS.BLOCKERS,
        "p08_corrections": META_MAPS.P08_CORRECTIONS,
        "crosscheck": META_MAPS.CROSSCHECK,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT} bytes={OUT.stat().st_size} functions={len(funcs)} classes={len(classes)} constants={len(const_checks)}")
    print("sha256", hashlib.sha256(OUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
