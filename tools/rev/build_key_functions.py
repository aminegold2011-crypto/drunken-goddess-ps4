#!/usr/bin/env python3
"""Build analysis/rev/key_functions.json from the curated spec + observed artifacts.

The curated spec (tools/rev/key_functions_spec.json) names the selected key
functions, their category, confidence, role and static evidence notes.  This
script never trusts the notes blindly: it looks every address up in the derived
indexes produced by build_indexes.py and enriches each entry with observed
evidence:

  * PE section check (.text) from pe_meta.json
  * function inventory row (size / custom name) from functions_index.jsonl
  * UE reflection rows (exec/getter thunk, metadata, name VA) from
    native_functions.jsonl; duplicate exec-thunk mappings are surfaced
  * reflection call-graph row (callers/callees/name_refs) from
    reflection_callgraph.jsonl
  * referenced string records for watched strings and UFunction name VAs from
    strings_xrefs.jsonl
  * deployed pseudo-C file size / SHA-256 from decompiled/decompile_manifest.jsonl
  * cross-reference hashes for the named reports and cooked JSON export

Output is deterministic (no timestamps) so verify_indexes.py can pin its hash.

Usage:
  python tools/rev/build_key_functions.py
  python tools/rev/build_key_functions.py --dir analysis/rev --spec tools/rev/key_functions_spec.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "dgps4.rev.key_functions/1"
DEFAULT_SPEC = REPO_ROOT / "tools" / "rev" / "key_functions_spec.json"
DEFAULT_DIR = REPO_ROOT / "analysis" / "rev"
VALID_CONFIDENCE = ("confirmed", "high", "medium", "low", "inferred", "hypothesis")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_hex(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(s, 16)
    except ValueError:
        return None


def hx(value: int) -> str:
    return f"0x{value:x}"


def dataset_parts(base_dir: Path, manifest: dict, logical_name: str) -> list[Path]:
    for ds in manifest.get("datasets", []):
        if ds.get("logical_name") == logical_name:
            return [base_dir / p["path"] for p in ds.get("parts", [])]
    raise SystemExit(f"dataset not found in index_manifest.json: {logical_name}")


def iter_dataset(base_dir: Path, manifest: dict, logical_name: str):
    parts = dataset_parts(base_dir, manifest, logical_name)
    for path in parts:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    yield json.loads(line)


def load_pe_text(base_dir: Path) -> tuple[int, int, dict]:
    pe = json.loads((base_dir / "pe_meta.json").read_text(encoding="utf-8"))
    image_base = int(pe["image_base"], 16)
    text = next(s for s in pe["sections"] if s["name"] == ".text")
    lo = image_base + int(text["rva"], 16)
    hi = lo + int(text["vsize"], 16)
    return lo, hi, pe


def load_decompile_manifest(base_dir: Path) -> dict[int, dict]:
    path = base_dir / "decompiled" / "decompile_manifest.jsonl"
    out: dict[int, dict] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        addr = parse_hex(r.get("requested"))
        if addr is not None:
            out[addr] = r
    return out


def report_facts(repo_root: Path, report_ids: list[str]) -> list[dict]:
    facts = []
    for rid in report_ids:
        p = repo_root / "reports" / "tasks" / f"{rid}.md"
        if not p.exists():
            raise SystemExit(f"cross-reference report missing: {p}")
        b = p.read_bytes()
        facts.append({"report": f"reports/tasks/{rid}.md", "bytes": len(b), "sha256": sha256_bytes(b)})
    return facts


def cooked_facts(repo_root: Path) -> dict:
    p = repo_root / "analysis" / "gameplay" / "cooked_export_manifest.json"
    if not p.exists():
        raise SystemExit(f"cooked export manifest missing: {p}")
    b = p.read_bytes()
    doc = json.loads(b.decode("utf-8"))
    summary = doc.get("summary", {})
    return {
        "manifest": "analysis/gameplay/cooked_export_manifest.json",
        "bytes": len(b),
        "sha256": sha256_bytes(b),
        "packages_total": summary.get("packages_total"),
        "packages_succeeded": summary.get("succeeded"),
        "json_bytes": summary.get("total_json_bytes"),
        "report": "reports/tasks/a14.md",
        "extracted_dir": r"C:\dgps4-cache\extracted\cooked_json",
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build key_functions.json from spec + indexes")
    ap.add_argument("--dir", default=str(DEFAULT_DIR), help="analysis/rev directory")
    ap.add_argument("--spec", default=str(DEFAULT_SPEC), help="curated key-functions spec JSON")
    ap.add_argument("--strict", action="store_true", help="exit non-zero if any enrichment warning is emitted")
    args = ap.parse_args(argv)

    base_dir = Path(args.dir)
    if not base_dir.is_absolute():
        base_dir = REPO_ROOT / base_dir
    spec_path = Path(args.spec)
    if not spec_path.is_absolute():
        spec_path = REPO_ROOT / spec_path
    repo_root = base_dir.parents[1]

    manifest_path = base_dir / "index_manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"missing {manifest_path} (run build_indexes.py first)")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    entries = spec.get("functions")
    if not isinstance(entries, list) or not entries:
        raise SystemExit("spec has no functions array")

    text_lo, text_hi, pe = load_pe_text(base_dir)
    pe_meta_sha = sha256_file(base_dir / "pe_meta.json")

    # Canonicalize + validate spec addresses early.
    wanted: dict[int, dict] = {}
    seen_ids: set[str] = set()
    for ent in entries:
        addr_raw = ent.get("address")
        va = parse_hex(addr_raw)
        if va is None or not str(addr_raw).strip().lower().startswith("0x"):
            raise SystemExit(f"bad spec address {addr_raw!r} for {ent.get('id')}")
        canonical = hx(va)
        if va in wanted:
            raise SystemExit(f"duplicate address {canonical} ({wanted[va]['id']} and {ent.get('id')})")
        if ent.get("id") in seen_ids:
            raise SystemExit(f"duplicate id {ent.get('id')}")
        conf = ent.get("confidence")
        if conf not in VALID_CONFIDENCE:
            raise SystemExit(f"bad confidence {conf!r} for {ent.get('id')}")
        for req in ("id", "name", "category", "role", "evidence"):
            if not ent.get(req):
                raise SystemExit(f"{ent.get('id')} missing {req}")
        if not (text_lo <= va < text_hi):
            raise SystemExit(f"{ent.get('id')} address {canonical} outside .text [{hx(text_lo)},{hx(text_hi)})")
        seen_ids.add(ent["id"])
        wanted[va] = ent

    # Watched strings: explicit spec strings + UFunction name VAs discovered below.
    watched_values: set[str] = set(spec.get("string_watch", []))
    string_watch_by_value: dict[str, list[dict]] = {}
    watched_vas: set[int] = set()

    # Inventory lookup (stream all function rows, keep wanted addresses).
    functions: dict[int, dict] = {}
    for rec in iter_dataset(base_dir, manifest, "functions_index.jsonl"):
        a = parse_hex(rec.get("a"))
        if a in wanted:
            functions[a] = rec

    # Reflection rows matching selected addresses (exec or getter) or containing them.
    reflection_by_addr: dict[int, list[dict]] = {va: [] for va in wanted}
    reflection_meta_targets: dict[int, list[dict]] = {}
    for row in iter_dataset(base_dir, manifest, "native_functions.jsonl"):
        e = parse_hex(row.get("e"))
        g = parse_hex(row.get("g"))
        if e in wanted:
            reflection_by_addr[e].append(row)
        if g in wanted and g != e:
            reflection_by_addr[g].append(row)
        if e in wanted or g in wanted:
            nv = parse_hex(row.get("nv"))
            if nv is not None:
                watched_vas.add(nv)

    # Call-graph rows keyed by exec address (fall back to getter/caller match later).
    callgraph_by_addr: dict[int, dict] = {}
    for rec in iter_dataset(base_dir, manifest, "reflection_callgraph.jsonl"):
        e = parse_hex(rec.get("e"))
        if e in wanted:
            callgraph_by_addr[e] = rec
        g = parse_hex(rec.get("g"))
        if g in wanted and g not in callgraph_by_addr:
            callgraph_by_addr[g] = rec

    # Strings: watch VAs (UFunction names) and spec string values.
    strings_by_va: dict[int, dict] = {}
    for rec in iter_dataset(base_dir, manifest, "strings_xrefs.jsonl"):
        a = parse_hex(rec.get("a"))
        v = rec.get("v")
        if a in watched_vas:
            strings_by_va[a] = rec
        if isinstance(v, str) and v in watched_values:
            string_watch_by_value.setdefault(v, []).append(rec)

    decomp = load_decompile_manifest(base_dir)
    out_funcs: list[dict] = []
    warnings: list[str] = []
    absent_on_demand: list[str] = []
    for va in sorted(wanted, key=lambda x: int(wanted[x]["address"], 16)):
        ent = wanted[va]
        canonical = hx(va)
        ev: list[dict] = []
        for item in ent.get("evidence", []):
            if isinstance(item, str):
                ev.append({"kind": "curated", "detail": item})
            elif isinstance(item, dict):
                ev.append(dict(item))
            else:
                raise SystemExit(f"{ent['id']} has non-string/dict evidence item")

        # PE check
        image_base = int(pe["image_base"], 16)
        pe_sec = next(
            (
                s
                for s in pe["sections"]
                if image_base + int(s["rva"], 16)
                <= va
                < image_base + int(s["rva"], 16) + int(s["vsize"], 16)
            ),
            None,
        )
        ev.append({
            "kind": "pe_section",
            "detail": f"VA {canonical} in {pe_sec['name'] if pe_sec else 'unknown'} (.text range {hx(text_lo)}..{hx(text_hi)}); pe_meta.json sha256 {pe_meta_sha}",
        })

        entry: dict[str, Any] = {
            "id": ent["id"],
            "name": ent["name"],
            "category": ent["category"],
            "address": canonical,
            "role": ent["role"],
            "confidence": ent["confidence"],
        }
        if ent.get("symbol") or ent.get("reflection_class"):
            entry["symbol"] = ent.get("reflection_class", "")
            if ent.get("reflection_class") and ent.get("reflection_function"):
                entry["symbol"] = f"{ent['reflection_class']}::{ent['reflection_function']}"
        if functions.get(va):
            fr = functions[va]
            entry["function_inventory"] = {
                "size": fr.get("s"),
                "custom_name": fr.get("n"),
                "thunk": bool(fr.get("t")),
                "pdata_only": bool(fr.get("p")),
                "reflection_only": bool(fr.get("r")),
            }
            ev.append({
                "kind": "function_inventory",
                "detail": f"functions_index.jsonl row: size={fr.get('s')} name={fr.get('n', 'FUN_' + canonical[2:])}"
                          + (" thunk" if fr.get("t") else "") + (" pdata-only" if fr.get("p") else "")
                          + (" reflection-only" if fr.get("r") else ""),
            })
        else:
            dm_pre = decomp.get(va)
            if (
                dm_pre
                and dm_pre.get("ok")
                and parse_hex(dm_pre.get("entry")) == va
                and (base_dir / "decompiled" / str(dm_pre.get("file", ""))).exists()
            ):
                # Ghidra auto-analysis can miss unreferenced code-pointer stubs
                # (e.g. when Create Address Tables is disabled).  Accept the
                # function only when DecompileTargets decompiled it at exactly
                # this entry address and the pseudo-C file exists.
                absent_on_demand.append(ent["id"])
                entry["function_inventory"] = {
                    "in_functions_index": False,
                    "note": "Absent from Ghidra auto-analysis functions_index.jsonl; "
                            "created on demand by DecompileTargets at this exact entry address "
                            "and verified by the decompiled pseudo-C file.",
                }
                ev.append({
                    "kind": "function_inventory_on_demand",
                    "detail": f"not in functions_index.jsonl; function entry {canonical} created on demand "
                              f"for targeted decompilation (decompile_manifest.jsonl ok, "
                              f"created_on_demand={bool(dm_pre.get('created_on_demand'))})",
                })
            else:
                warnings.append(f"{ent['id']} {canonical} absent from functions_index.jsonl")

        rows = reflection_by_addr.get(va, [])
        claimed = (ent.get("reflection_class"), ent.get("reflection_function"))
        if all(claimed):
            claimed_label = f"{claimed[0]}::{claimed[1]}"
            found_labels = {f"{r.get('c')}::{r.get('n')}" for r in rows}
            if claimed_label not in found_labels:
                warnings.append(
                    f"{ent['id']} claims {claimed_label} at {canonical} but reflection rows are {sorted(found_labels)}"
                )
        elif rows and len(rows) == 1:
            pass
        if rows:
            refl_out = []
            for r in rows:
                refl_out.append({
                    "class": r.get("c"),
                    "function": r.get("n"),
                    "exec": r.get("e"),
                    "getter": r.get("g"),
                    "metadata": r.get("m"),
                    "name_string": r.get("nv"),
                    "exec_table": r.get("t"),
                    "getter_table": r.get("gt"),
                })
                ev.append({
                    "kind": "ue_reflection_row",
                    "detail": f"native_functions.jsonl: {r.get('c')}::{r.get('n')} "
                              f"exec={r.get('e')} getter={r.get('g')} metadata={r.get('m')} name_va={r.get('nv')}",
                })
            entry["reflection_rows"] = refl_out
            if len(rows) > 1:
                dup_names = sorted({f"{r.get('c')}::{r.get('n')}" for r in rows})
                entry["reflection_duplicate_mapping"] = {
                    "count": len(rows),
                    "mappings": dup_names,
                    "note": "This exec/getter address is shared by multiple UFunction metadata rows; exact attribution to one UFunction must be treated cautiously.",
                }
                ev.append({
                    "kind": "reflection_duplicate_mapping",
                    "detail": f"address shared by {len(rows)} reflection mappings: {', '.join(dup_names)}",
                })
            # UFunction name string xrefs (from strings index).
            for r in rows:
                nv = parse_hex(r.get("nv"))
                if nv is not None and nv in strings_by_va:
                    sr = strings_by_va[nv]
                    entry.setdefault("reflection_name_strings", []).append({
                        "class": r.get("c"),
                        "function": r.get("n"),
                        "string_va": sr.get("a"),
                        "encoding": sr.get("e"),
                        "value": sr.get("v"),
                        "code_xrefs": sr.get("r", []),
                        "data_xrefs": sr.get("d", []),
                    })

        cg = callgraph_by_addr.get(va)
        if cg:
            entry["callgraph"] = {
                "callers": cg.get("callers", []),
                "getter_callers": cg.get("getter_callers", []),
                "callees": cg.get("callees", []),
                "external_calls": cg.get("ext", []),
                "name_refs": cg.get("name_refs", []),
            }
            ev.append({
                "kind": "reflection_callgraph",
                "detail": f"reflection_callgraph.jsonl: callers={len(cg.get('callers', []))} "
                          f"getter_callers={len(cg.get('getter_callers', []))} "
                          f"callees={len(cg.get('callees', []))} name_refs={len(cg.get('name_refs', []))}",
            })

        # Spec watched strings (e.g. ExecuteUbergraph, RunScript)
        sw = ent.get("string_watch") or []
        if sw:
            sw_out = []
            for val in sw:
                recs = string_watch_by_value.get(val, [])
                if not recs:
                    warnings.append(f"{ent['id']} watched string {val!r} not present in strings_xrefs.jsonl")
                for sr in recs:
                    sw_out.append({
                        "value": sr.get("v"),
                        "string_va": sr.get("a"),
                        "encoding": sr.get("e"),
                        "code_xrefs": sr.get("r", []),
                        "data_xrefs": sr.get("d", []),
                    })
                    ev.append({
                        "kind": "string_xref",
                        "detail": f"strings_xrefs.jsonl: {sr.get('e')} {sr.get('v')!r} @ {sr.get('a')} "
                                  f"code_xrefs={sr.get('r', [])} data_xrefs={sr.get('d', [])}",
                    })
            if sw_out:
                entry["string_xrefs"] = sw_out

        # Decompiled pseudo-C file.
        dm = decomp.get(va)
        if dm is None:
            warnings.append(f"{ent['id']} {canonical} missing from decompile_manifest.jsonl")
        elif not dm.get("ok"):
            warnings.append(f"{ent['id']} {canonical} decompile failed: {dm.get('error')}")
            entry["decompile"] = {"ok": False, "error": dm.get("error")}
        else:
            fp = base_dir / "decompiled" / dm["file"]
            if not fp.exists():
                warnings.append(f"{ent['id']} decomposed file missing: {fp}")
            else:
                fb = fp.read_bytes()
                fsha = sha256_bytes(fb)
                entry["decompile"] = {
                    "file": f"analysis/rev/decompiled/{dm['file']}",
                    "bytes": len(fb),
                    "chars": dm.get("chars"),
                    "sha256": fsha,
                    "ghidra_function": dm.get("ghidra_name"),
                    "created_on_demand": bool(dm.get("created_on_demand")),
                    "body_addresses": dm.get("size"),
                }
                ev.append({
                    "kind": "decompiled_pseudo_c",
                    "detail": f"analysis/rev/decompiled/{dm['file']} ({len(fb)} bytes, sha256 {fsha}); "
                              f"Ghidra function {dm.get('ghidra_name')} body={dm.get('size')} addresses",
                })

        if ent.get("cross_refs"):
            entry["cross_refs"] = list(ent["cross_refs"])
        entry["evidence"] = ev
        out_funcs.append(entry)

    if warnings:
        for w in warnings:
            print(f"[build_key_functions] WARNING: {w}", file=sys.stderr)

    categories: dict[str, int] = {}
    for f in out_funcs:
        categories[f["category"]] = categories.get(f["category"], 0) + 1
    cross_reports = report_facts(repo_root, spec.get("cross_reference_reports", []))
    doc = {
        "schema": SCHEMA,
        "spec": "tools/rev/key_functions_spec.json",
        "spec_sha256": sha256_file(spec_path),
        "source_index_manifest_sha256": sha256_file(manifest_path),
        "exe_sha256": manifest.get("exe_sha256"),
        "address_convention": "Lowercase 0x-prefixed absolute virtual addresses (PE image base 0x140000000).",
        "confidence_levels": {
            "confirmed": "Direct PE/reflection/string evidence at this exact address; semantics corroborated by call chain or decompiled body.",
            "high": "Direct disassembly/reflection evidence at this address with a clear call-chain role; minor labelling uncertainty.",
            "medium": "Address and body observed, but role or exact UFunction attribution is inferred or shared with another mapping.",
            "low": "Supporting/accessor evidence only; role largely inferred.",
            "inferred": "Derived from callers/callees or string context without a distinctive body.",
            "hypothesis": "Candidate identified by a nearby string/accessor; not confirmed as the named UE routine.",
        },
        "counts": {
            "functions": len(out_funcs),
            "categories": categories,
            "decompiled": sum(1 for f in out_funcs if f.get("decompile", {}).get("sha256")),
            "with_reflection_rows": sum(1 for f in out_funcs if f.get("reflection_rows")),
            "with_reflection_duplicate_mapping": sum(1 for f in out_funcs if f.get("reflection_duplicate_mapping")),
            "absent_from_functions_index": absent_on_demand,
            "decompiled_created_on_demand": sum(
                1 for f in out_funcs if f.get("decompile", {}).get("created_on_demand")
            ),
        },
        "cross_references": {
            "cooked_export": cooked_facts(repo_root),
            "reports": cross_reports,
        },
        "limitations": [
            "Shipping exe is stripped: no PDB/public symbols; names come from UE reflection metadata and curated evidence.",
            "ProcessEvent is anchored structurally (UObject vtable 0x146978150 slot 74 -> 0x1414cf160 -> UFunction::Invoke 0x1413ee620 -> call [UFunction+0xd8]), not by a literal string, because ProcessEvent/ProcessInternal/ProcessLocalScriptFunction strings do not occur in the stripped exe. The ExecuteUbergraph-referencing entries remain supporting FName-registration/string-helper evidence only (p37 corrected 0x141304920 as UnrealNames.cpp hardcoded FName registration, not BP dispatch).",
            "Some exec-thunk addresses are shared by multiple UFunction metadata rows (e.g. 0x144c55110, 0x144481480); such entries carry reflection_duplicate_mapping and lower confidence.",
            "Ghidra auto-analysis ran with Create Address Tables, x86 Constant Reference Analyzer and Decompiler Parameter ID disabled (memory/time on the 16 GB host). Unreferenced code-pointer stubs can therefore be absent from functions_index.jsonl; entries listed in counts.absent_from_functions_index were created on demand at their exact entry address by DecompileTargets and are documented with function_inventory.in_functions_index=false.",
            "Ghidra auto-analysis names are mostly FUN_*; decompiled C is pseudo-C for analysis, not buildable source.",
            "Evidence notes in the spec are curated from disassembly/inspection; the builder appends observed index lookup evidence so claims can be re-verified.",
        ],
        "functions": out_funcs,
    }
    out_path = base_dir / "key_functions.json"
    text = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"[build_key_functions] wrote {out_path} ({len(text.encode('utf-8'))} bytes), functions={len(out_funcs)} categories={categories} decompiled={doc['counts']['decompiled']} warnings={len(warnings)}")
    if warnings and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
