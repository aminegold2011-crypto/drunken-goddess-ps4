#!/usr/bin/env python3
"""Compact + split raw p01 extractor outputs into committed indexes.

Inputs (never committed):
  <exe>                          original shipping exe (SHA-256 pinned)
  <raw>/functions.jsonl          Ghidra ExportDerived.java
  <raw>/call_edges.jsonl         Ghidra ExportDerived.java
  <raw>/strings.jsonl            Ghidra ExportDerived.java
  <raw>/export_summary.json      Ghidra ExportDerived.java
  <work>/native_functions.jsonl  native_reflection.py (raw rows)
  analysis/rev/pe_meta.json, imports.json, exports.json, vtables_rtti.json
  analysis/rev/ue_reflection_tables.json, native_reflection_summary.json
  analysis/gameplay/classes.json

Outputs under analysis/rev/:
  functions_index.jsonl(.part-NNN)   complete function inventory (entry/size/name/ns)
  strings_xrefs.jsonl(.part-NNN)     referenced strings + code/data xrefs
  native_functions.jsonl(.part-NNN)  UE native UFunction reflection rows
  reflection_callgraph.jsonl(.part-NNN)  reflection function callers/callees
  ue_classes_index.json              game UClass -> tables -> functions
  functions_summary.json
  strings_summary.json
  call_graph_summary.json
  reflection_callgraph_summary.json
  index_manifest.json                deterministic split/concat manifest

Any JSONL logical file > 4 MiB is split at LF line boundaries into parts
< 5 MiB (target < 4 MiB) named <base>.part-001.jsonl ...; concatenating the
parts in manifest order reproduces the logical file byte-for-byte.

Usage:
  python tools/rev/build_indexes.py
  python tools/rev/build_indexes.py --raw C:\\dgps4-cache\\rev-work\\raw \
      --work C:\\dgps4-cache\\rev-work --out analysis/rev
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pe_meta  # noqa: E402

IMAGE_BASE = 0x140000000
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
SPLIT_TRIGGER = 4 * 1024 * 1024          # logical JSONL > 4 MiB must be split
PART_TARGET = 4 * 1024 * 1024 - 65536    # keep parts below 4 MiB (< 5 MiB rule)


def hx(v: int | None) -> str | None:
    return None if v is None else f"0x{v:x}"


def parse_hex(s: str | None) -> int | None:
    if s is None:
        return None
    s = s.strip()
    if not s:
        return None
    return int(s, 16)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def write_dataset(out_dir: Path, logical_name: str, schema: str, records, notes: str = "") -> dict:
    """Write a JSONL dataset, splitting at line boundaries if > SPLIT_TRIGGER."""
    if not logical_name.endswith(".jsonl"):
        raise ValueError("logical_name must end with .jsonl")
    base = logical_name[: -len(".jsonl")]
    for old in [out_dir / logical_name, *out_dir.glob(base + ".part-*.jsonl")]:
        if old.exists():
            old.unlink()
    tmp = out_dir / (logical_name + ".tmp")
    h = hashlib.sha256()
    total_bytes = 0
    total_lines = 0
    with tmp.open("wb") as fh:
        for rec in records:
            if isinstance(rec, str):
                line = rec.rstrip("\n")
            else:
                line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
            b = (line + "\n").encode("utf-8")
            fh.write(b)
            h.update(b)
            total_bytes += len(b)
            total_lines += 1
    digest = h.hexdigest()
    parts = []
    if total_bytes <= SPLIT_TRIGGER:
        tmp.replace(out_dir / logical_name)
        split = False
        parts.append({"path": logical_name, "bytes": total_bytes, "lines": total_lines, "sha256": digest})
    else:
        split = True
        part_idx = 1
        out_fh = None
        ph = None
        consumed = 0
        plines = 0
        part_path = None

        def open_part(idx: int):
            p = out_dir / f"{base}.part-{idx:03d}.jsonl"
            return p, p.open("wb"), hashlib.sha256()

        part_path, out_fh, ph = open_part(part_idx)
        with tmp.open("rb") as src:
            for line in src:
                if consumed and consumed + len(line) > PART_TARGET:
                    out_fh.close()
                    parts.append(
                        {"path": part_path.name, "bytes": consumed, "lines": plines, "sha256": ph.hexdigest()}
                    )
                    if consumed >= 5 * 1024 * 1024:
                        raise RuntimeError(f"part unexpectedly large: {part_path}")
                    part_idx += 1
                    consumed = 0
                    plines = 0
                    part_path, out_fh, ph = open_part(part_idx)
                out_fh.write(line)
                ph.update(line)
                consumed += len(line)
                plines += 1
        out_fh.close()
        if consumed:
            parts.append({"path": part_path.name, "bytes": consumed, "lines": plines, "sha256": ph.hexdigest()})
        tmp.unlink()
        concat_bytes = sum(p["bytes"] for p in parts)
        concat_lines = sum(p["lines"] for p in parts)
        if concat_bytes != total_bytes or concat_lines != total_lines:
            raise RuntimeError(f"split accounting mismatch for {logical_name}")
        if any(p["bytes"] >= 5 * 1024 * 1024 for p in parts):
            raise RuntimeError(f"split part >= 5 MiB for {logical_name}")

    entry = {
        "logical_name": logical_name,
        "schema": schema,
        "split": split,
        "bytes": total_bytes,
        "lines": total_lines,
        "sha256": digest,
        "parts": parts,
        "concat_order": [p["path"] for p in parts],
        "concat_command": f"python tools/rev/concat_index.py {logical_name}",
    }
    if notes:
        entry["notes"] = notes
    return entry


def load_pdata(exe_path: Path) -> dict:
    """Parse .pdata RUNTIME_FUNCTIONs and separate primary functions from
    MSVC chained-unwind fragments (UNW_FLAG_CHAININFO, flags bit 2).

    Chained fragments cover contiguous prologue/epilogue/funclet pieces of an
    existing function; only non-chained entries are function entry points.
    For each primary entry, contiguous chained fragments that immediately
    follow it are merged into the reported extent.
    """
    data = exe_path.read_bytes()
    pe = pe_meta.PEImage(data)
    pdata = pe.by_name[".pdata"]
    text = pe.by_name[".text"]
    text_lo, text_hi = text["rva"], text["rva"] + text["vsize"]
    entries: list[tuple[int, int, bool]] = []
    for i in range(pdata["raw_size"] // 12):
        b, e, u = struct.unpack_from("<III", data, pdata["raw_offset"] + i * 12)
        if b == 0 and e == 0:
            continue
        if text_lo <= b < e <= text_hi:
            uoff = pe.rva_to_offset(u)
            chained = bool(uoff is not None and uoff < len(data) and (((data[uoff] >> 3) & 0x4) != 0))
            entries.append((IMAGE_BASE + b, IMAGE_BASE + e, chained))
    entries.sort()
    all_ranges = [(b, e) for b, e, _c in entries]
    primary: list[tuple[int, int]] = []
    i = 0
    n = len(entries)
    while i < n:
        b, e, chained = entries[i]
        if chained:
            i += 1
            continue
        end = e
        j = i + 1
        while j < n and entries[j][2] and entries[j][0] == end:
            end = entries[j][1]
            j += 1
        primary.append((b, end))
        i = j
    return {
        "all_ranges": all_ranges,
        "primary_functions": primary,
        "primary_starts": {b for b, _e in primary},
        "chained_fragments": sum(1 for _b, _e, c in entries if c),
    }


def is_auto_name(name: str, addr: int) -> bool:
    low = name.lower()
    a = f"{addr:x}"
    return low in (f"fun_{a}", f"sub_{a}", f"thunk_fun_{a}", f"thunk_sub_{a}")


def build_functions(raw: Path, exe_path: Path, native_rows: list[dict] | None = None):
    """Merge Ghidra functions, .pdata ranges and UE reflection thunk entries."""
    ghidra = {}
    gh_summary = {}
    fpath = raw / "functions.jsonl"
    if fpath.exists():
        with fpath.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                a = parse_hex(r["a"])
                ghidra[a] = r
    es = raw / "export_summary.json"
    if es.exists():
        gh_summary = json.loads(es.read_text(encoding="utf-8"))
    pdata_info = load_pdata(exe_path)
    pdata = pdata_info["primary_functions"]

    merged: dict[int, dict] = {}
    for a, r in ghidra.items():
        name = r.get("n") or ""
        rec = {"a": hx(a), "s": int(r.get("s") or 0)}
        if name and not is_auto_name(name, a):
            rec["n"] = name
        ns = (r.get("ns") or "").strip()
        if ns and ns != "Global":
            rec["ns"] = ns
        if r.get("t"):
            rec["t"] = 1
        if r.get("nr"):
            rec["nr"] = 1
        merged[a] = rec
    pdata_only = 0
    pdata_starts = {b for b, _e in pdata}
    for b, e in pdata:
        if b not in merged:
            merged[b] = {"a": hx(b), "s": e - b, "p": 1}
            pdata_only += 1

    # Exec/getter thunks referenced by UE reflection tables are sometimes
    # omitted from .pdata (leaf jmp thunks without unwind info) and can be
    # missed by auto-analysis if never called directly.  Add them as entries
    # flagged r=1 so the inventory covers every reflected native function.
    reflection_only = 0
    if native_rows:
        pstarts = [b for b, _e in pdata_info["all_ranges"]]
        pends = [e for _b, e in pdata_info["all_ranges"]]

        def in_pdata(va: int) -> bool:
            import bisect
            i = bisect.bisect_right(pstarts, va) - 1
            return i >= 0 and pstarts[i] <= va < pends[i]

        for row in native_rows:
            for field, prefix in (("e", ""), ("g", "get_")):
                va = parse_hex(row.get(field))
                if va is None or va in merged or in_pdata(va):
                    continue
                label = f"{row['c']}::{prefix}{row['n']}"
                merged[va] = {"a": hx(va), "s": 0, "n": label, "r": 1}
                reflection_only += 1

    records = [merged[a] for a in sorted(merged)]

    named = sum(1 for r in records if "n" in r)
    summary = {
        "schema": "dgps4.rev.functions_summary/1",
        "counts": {
            "functions_total": len(records),
            "from_ghidra": len(ghidra),
            "pdata_only_fill": pdata_only,
            "reflection_only_fill": reflection_only,
            "pdata_unique_ranges": len(pdata_info["all_ranges"]),
            "pdata_primary_functions": len(pdata),
            "pdata_chained_unwind_fragments": pdata_info["chained_fragments"],
            "custom_named": named,
            "default_named_implicit": len(records) - named,
            "thunks": sum(1 for r in records if r.get("t")),
            "no_return": sum(1 for r in records if r.get("nr")),
            "with_namespace": sum(1 for r in records if r.get("ns")),
        },
        "ghidra_export_summary": gh_summary,
        "name_convention": "Records omit 'n' when the name is Ghidra's auto name; consumers must synthesize 'FUN_' + '0x' + a[2:]. Records with 'p'=1 are primary .pdata function starts (non-chained UNWIND_INFO) missing from Ghidra, with contiguous chained-unwind fragments merged into their size. MSVC chained-unwind fragments alone are not emitted as functions. Records with 'r'=1 are UE reflection exec/getter thunks missing from both Ghidra functions and .pdata; their 'n' is Class::Func (Class::get_Func for getters) and size is 0 (unknown).",
        "address_convention": "All addresses are lowercase 0x-prefixed absolute virtual addresses in the PE image (image base 0x140000000).",
    }
    return records, summary, {a: r for a, r in merged.items() if "n" in r}


def load_native_rows(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def string_encoding(dt: str, value: str) -> str:
    low = (dt or "").lower()
    if "unicode" in low or "utf16" in low or "utf-16" in low or "wchar" in low:
        return "w"
    if any(ord(c) > 0x2E7F for c in value):
        return "w"
    return "a"


def build_strings(raw: Path, text_lo: int, text_hi: int, watch_names: set[str]):
    """Stream raw/strings.jsonl -> referenced string records + watched refs."""
    referenced = []
    watched_by_va: dict[int, list[str]] = {}
    watched_by_val: dict[str, list[str]] = collections.defaultdict(list)
    total = 0
    with_refs = 0
    code_refs_total = 0
    data_refs_total = 0
    by_enc = collections.Counter()
    truncated = 0
    spath = raw / "strings.jsonl"
    if spath.exists():
        with spath.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                total += 1
                value = r.get("v") or ""
                enc = string_encoding(r.get("dt") or "", value)
                by_enc[enc] += 1
                if r.get("tr"):
                    truncated += 1
                a = parse_hex(r.get("a"))
                refs_code = []
                refs_data = []
                ref_types = collections.Counter()
                for rr in r.get("r") or []:
                    if not rr:
                        continue
                    from_va = parse_hex(rr[0])
                    rtype = rr[2] if len(rr) > 2 else ""
                    if rtype:
                        ref_types[rtype] += 1
                    if from_va is None:
                        continue
                    if text_lo <= from_va < text_hi:
                        refs_code.append(from_va)
                    else:
                        refs_data.append(from_va)
                refs_code = sorted(set(refs_code))
                refs_data = sorted(set(refs_data))
                if a is not None and value in watch_names:
                    watched_by_va[a] = refs_code + refs_data
                    watched_by_val[value].append(a)
                if refs_code or refs_data:
                    with_refs += 1
                    code_refs_total += len(refs_code)
                    data_refs_total += len(refs_data)
                    rec = {"a": hx(a), "e": enc, "v": value}
                    if r.get("tr"):
                        rec["tr"] = 1
                    if refs_code:
                        rec["r"] = [hx(x) for x in refs_code]
                    if refs_data:
                        rec["d"] = [hx(x) for x in refs_data]
                    referenced.append(rec)
    referenced.sort(key=lambda rec: int(rec["a"], 16))
    summary = {
        "schema": "dgps4.rev.strings_summary/1",
        "counts": {
            "strings_defined": total,
            "strings_with_xrefs": with_refs,
            "strings_without_xrefs_omitted": total - with_refs,
            "code_xrefs": code_refs_total,
            "data_xrefs": data_refs_total,
            "truncated_at_source": truncated,
            "encoding_ascii": by_enc.get("a", 0),
            "encoding_wide": by_enc.get("w", 0),
        },
        "notes": "Only strings with >=1 direct xref are indexed. 'r' holds xrefs whose from-address is inside .text; 'd' holds data/other xrefs. Non-ASCII/wide strings use e='w'. Xrefs come from Ghidra's reference manager on defined data.",
    }
    return referenced, summary, watched_by_va, watched_by_val


def build_callgraph(
    raw: Path,
    native_rows: list[dict],
    custom_names: dict[int, str],
    game_class_names: set[str],
    in_text_range: tuple[int, int],
    watched_refs: dict[int, list[int]] | None = None,
):
    """Reflection-name call graph + global call-graph summary."""
    # resolve reflection addresses -> names
    refl_name: dict[int, str] = {}
    interesting: set[int] = set()
    for r in native_rows:
        e = parse_hex(r.get("e"))
        g = parse_hex(r.get("g"))
        label = f"{r['c']}::{r['n']}"
        if e:
            refl_name.setdefault(e, label)
            interesting.add(e)
        if g:
            refl_name.setdefault(g, label)
            interesting.add(g)

    def resolve(addr: int) -> str | None:
        if addr in refl_name:
            return refl_name[addr]
        return custom_names.get(addr)

    # Map reflection pairs for graph construction.
    edge_out: dict[int, tuple[list[int], list[str]]] = {}
    callers_in: dict[int, list[int]] = collections.defaultdict(list)
    callee_in_count: collections.Counter[int] = collections.Counter()
    ext_counts: collections.Counter[str] = collections.Counter()
    out_degree_top: list[tuple[int, int]] = []
    total_edges = 0
    internal_edges = 0
    external_calls = 0
    functions_with_edges = 0
    cpath = raw / "call_edges.jsonl"
    top_caller_heap: list[tuple[int, int]] = []
    import heapq

    if cpath.exists():
        with cpath.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                functions_with_edges += 1
                a = parse_hex(r.get("a"))
                cs = [int(x, 16) for x in (r.get("c") or [])]
                xs = r.get("x") or []
                total_edges += len(cs)
                internal_edges += len(cs)
                external_calls += len(xs)
                for x in xs:
                    ext_counts[x] += 1
                for c in cs:
                    callee_in_count[c] += 1
                if a is not None:
                    if a in interesting or any(c in interesting for c in cs):
                        edge_out[a] = (cs, xs)
                    if cs:
                        for c in cs:
                            if c in interesting:
                                callers_in[c].append(a)
                    # top callers by out-degree (keep 64)
                    if len(top_caller_heap) < 64:
                        heapq.heappush(top_caller_heap, (len(cs), -a))
                    elif len(cs) > top_caller_heap[0][0]:
                        heapq.heapreplace(top_caller_heap, (len(cs), -a))

    def named_pair(a: int):
        nm = resolve(a)
        return [hx(a), nm] if nm else [hx(a)]

    graph_rows = []
    name_xref_total = 0
    rows_with_name_xrefs = 0
    watched_refs = watched_refs or {}
    for r in native_rows:
        cls = r["c"]
        name = r["n"]
        e = parse_hex(r.get("e"))
        g = parse_hex(r.get("g"))
        m = parse_hex(r.get("m"))
        nv = parse_hex(r.get("nv"))
        name_refs = sorted(set(watched_refs.get(nv, []))) if nv else []
        is_game = cls in game_class_names or cls.startswith(("BCS_", "CBS_", "UBCS_", "ABCS_"))
        exec_callers = callers_in.get(e, []) if e else []
        getter_callers = callers_in.get(g, []) if g else []
        cs, xs = edge_out.get(e, ([], [])) if e else ([], [])
        if not is_game and not exec_callers and not getter_callers and not cs and not xs and not name_refs:
            continue
        rec = {"c": cls, "n": name}
        if e:
            rec["e"] = hx(e)
        if g:
            rec["g"] = hx(g)
        if m:
            rec["m"] = hx(m)
        if r.get("t"):
            rec["t"] = r["t"]
        if r.get("nv"):
            rec["nv"] = r["nv"]
        if exec_callers:
            rec["callers"] = [named_pair(x) for x in sorted(set(exec_callers))]
        if getter_callers:
            rec["getter_callers"] = [named_pair(x) for x in sorted(set(getter_callers))]
        if cs:
            rec["callees"] = [named_pair(c) for c in sorted(set(cs))]
        if xs:
            rec["ext"] = sorted(set(xs))
        if name_refs:
            rec["name_refs"] = [named_pair(x) for x in name_refs]
            name_xref_total += len(name_refs)
            rows_with_name_xrefs += 1
        graph_rows.append(rec)
    graph_rows.sort(key=lambda rec: (rec["c"].lower(), rec["n"], rec.get("e", "")))

    # per-class summary
    by_class: dict[str, list[dict]] = collections.defaultdict(list)
    for rec in graph_rows:
        by_class[rec["c"]].append(rec)
    top_callees = []
    for addr, cnt in callee_in_count.most_common(48):
        nm = resolve(addr)
        top_callees.append({"a": hx(addr), "name": nm, "callers_direct": cnt})
    top_callers = []
    for deg, neg_a in sorted(top_caller_heap, reverse=True)[:48]:
        a = -neg_a
        top_callers.append({"a": hx(a), "name": resolve(a), "callees": deg})
    refl_counts = {
        "reflection_functions_with_graph_row": len(graph_rows),
        "reflection_classes_with_graph_row": len(by_class),
        "reflection_edges_callers_exec": sum(len(x.get("callers", [])) for x in graph_rows),
        "reflection_edges_callers_getter": sum(len(x.get("getter_callers", [])) for x in graph_rows),
        "reflection_edges_callees": sum(len(x.get("callees", [])) for x in graph_rows),
        "reflection_name_xrefs": name_xref_total,
        "reflection_rows_with_name_xrefs": rows_with_name_xrefs,
    }
    summary = {
        "schema": "dgps4.rev.call_graph_summary/1",
        "counts": {
            "functions_with_outgoing_edges": functions_with_edges,
            "internal_call_edges": internal_edges,
            "external_import_calls": external_calls,
            **refl_counts,
        },
        "top_callees_by_direct_callers": top_callees,
        "top_callers_by_out_degree": top_callers,
        "top_external_imports": [{"name": k, "v": v} for k, v in ext_counts.most_common(48)],
        "reflection_graph_schema": "Rows sorted by (class.lower(), name, exec_va). callers/getter_callers/callees are arrays of [hex_va] or [hex_va, resolved_name]; ext lists external import names called by the exec thunk; name_refs lists direct code/data xrefs to the UFunction name string at nv.",
    }
    refl_summary = {
        "schema": "dgps4.rev.reflection_callgraph_summary/1",
        "counts": refl_counts,
        "top_reflection_by_callers": [
            {"c": x["c"], "n": x["n"], "e": x.get("e"), "callers": len(x.get("callers", [])) + len(x.get("getter_callers", []))}
            for x in sorted(
                graph_rows,
                key=lambda x: (-(len(x.get("callers", [])) + len(x.get("getter_callers", []))), x["c"], x["n"]),
            )[:32]
            if x.get("callers") or x.get("getter_callers")
        ],
        "top_reflection_by_callees": [
            {"c": x["c"], "n": x["n"], "e": x.get("e"), "callees": len(x.get("callees", []))}
            for x in sorted(graph_rows, key=lambda x: (-len(x.get("callees", [])), x["c"], x["n"]))[:32]
            if x.get("callees")
        ],
    }
    return graph_rows, summary, refl_summary


def build_ue_classes(
    classes_path: Path,
    native_rows: list[dict],
    tables_doc: dict,
    watched_by_val: dict[str, list[str]],
    watched_refs: dict[int, list[int]],
    raw_strings_summary: dict,
):
    classes_doc = json.loads(classes_path.read_text(encoding="utf-8"))
    tables_by_ctor = {}
    for c in tables_doc.get("classes", []):
        ctor = parse_hex(c.get("ctor"))
        if ctor is not None:
            tables_by_ctor[ctor] = c
    rows_by_class: dict[str, list[dict]] = collections.defaultdict(list)
    for r in native_rows:
        rows_by_class[r["c"]].append(r)
    out_classes = []
    for cls in classes_doc.get("native_classes", {}).get("classes", []):
        name = cls["name"]
        refl = cls.get("reflection") or {}
        ctor = parse_hex(refl.get("registration_func_va"))
        t = tables_by_ctor.get(ctor, {})
        wide_va = parse_hex(t.get("wide_name_va"))
        wide_refs = watched_refs.get(wide_va, []) if wide_va else []
        funcs = []
        for r in sorted(rows_by_class.get(name, []), key=lambda x: (x["n"], x.get("m") or "")):
            f = {"n": r["n"]}
            if r.get("e"):
                f["e"] = r["e"]
            if r.get("g"):
                f["g"] = r["g"]
            if r.get("m"):
                f["m"] = r["m"]
            funcs.append(f)
        rec = {
            "name": name,
            "record_name": cls.get("record_name"),
            "kind": cls.get("kind"),
            "parent": cls.get("parent"),
            "module": cls.get("module"),
            "registration_func_va": refl.get("registration_func_va"),
            "class_slot_va": refl.get("class_slot_va"),
            "wide_name_va": t.get("wide_name_va"),
            "wide_name_refs": [hx(x) for x in wide_refs],
            "meta_range": [t.get("meta_min"), t.get("meta_max")] if t.get("meta_min") else None,
            "metadata_count": t.get("meta_count", 0),
            "exec_table": t.get("exec_table"),
            "exec_count": t.get("exec_count", 0),
            "getter_table": t.get("getter_table"),
            "getter_count": t.get("getter_count", 0),
            "functions": funcs,
        }
        out_classes.append(rec)
    summary = {
        "schema": "dgps4.rev.ue_classes_index/1",
        "counts": {
            "classes": len(out_classes),
            "classes_with_exec_table": sum(1 for c in out_classes if c["exec_table"]),
            "classes_with_getter_table": sum(1 for c in out_classes if c["getter_table"]),
            "classes_with_metadata": sum(1 for c in out_classes if c["metadata_count"]),
            "functions_listed": sum(len(c["functions"]) for c in out_classes),
            "functions_with_exec": sum(1 for c in out_classes for f in c["functions"] if f.get("e")),
            "functions_with_getter": sum(1 for c in out_classes for f in c["functions"] if f.get("g")),
        },
        "notes": "Game native classes from analysis/gameplay/classes.json joined to native UFunction metadata/tables by registration_func_va. wide_name_refs are direct xrefs to the UTF-16 class-name string; per-function name-string xrefs are in strings_xrefs.jsonl (nv VA).",
    }
    return {"schema": summary["schema"], "summary": summary["counts"], "classes": out_classes}, summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build compact/derived rev indexes for p01")
    ap.add_argument("--exe", default=str(pe_meta.DEFAULT_EXE))
    ap.add_argument("--raw", default=r"C:\dgps4-cache\rev-work\raw")
    ap.add_argument("--work", default=r"C:\dgps4-cache\rev-work")
    ap.add_argument("--out", default="analysis/rev")
    ap.add_argument("--classes", default="analysis/gameplay/classes.json")
    args = ap.parse_args(argv)

    exe_path = Path(args.exe)
    raw = Path(args.raw)
    work = Path(args.work)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    classes_path = Path(args.classes)
    if not classes_path.is_absolute():
        classes_path = REPO_ROOT / classes_path

    exe_sha = hashlib.sha256(exe_path.read_bytes()).hexdigest()
    if exe_sha != EXPECTED_EXE_SHA256:
        print(f"WARNING: exe sha256 mismatch: {exe_sha}", file=sys.stderr)
    pe = pe_meta.PEImage(exe_path.read_bytes())
    text = pe.by_name[".text"]
    text_lo = pe.image_base + text["rva"]
    text_hi = text_lo + text["vsize"]

    for req in ["functions.jsonl", "call_edges.jsonl", "strings.jsonl", "export_summary.json"]:
        if not (raw / req).exists():
            raise SystemExit(f"missing raw Ghidra export: {raw / req} (run ExportDerived.java first)")
    native_raw = work / "native_functions.jsonl"
    if not native_raw.exists():
        raise SystemExit(f"missing {native_raw} (run native_reflection.py first)")

    native_rows = load_native_rows(native_raw)
    classes_doc = json.loads(classes_path.read_text(encoding="utf-8"))
    game_class_names = {c["name"] for c in classes_doc.get("native_classes", {}).get("classes", [])}
    watch_names = set(game_class_names)
    for r in native_rows:
        watch_names.add(r["n"])
    # also watch all class wide names from reflection tables
    tables_path = out_dir / "ue_reflection_tables.json"
    tables_doc = json.loads(tables_path.read_text(encoding="utf-8")) if tables_path.exists() else {"classes": [], "counts": {}}

    print("[build_indexes] functions ...")
    functions, functions_summary, custom_names = build_functions(raw, exe_path, native_rows)
    f_entry = write_dataset(
        out_dir,
        "functions_index.jsonl",
        "dgps4.rev.functions_index/1",
        functions,
        notes="Complete function inventory from Ghidra plus .pdata gap fill and UE reflection thunk fill. Fields: a=VA, s=size (0 unknown), n=custom name (implicit FUN_<a> if absent), ns=namespace, t=thunk, nr=no-return, p=pdata-only, r=reflection-only thunk.",
    )
    write_json(out_dir / "functions_summary.json", functions_summary)

    print("[build_indexes] strings ...")
    strings, strings_summary, watched_refs, watched_by_val = build_strings(raw, text_lo, text_hi, watch_names)
    s_entry = write_dataset(
        out_dir,
        "strings_xrefs.jsonl",
        "dgps4.rev.strings_xrefs/1",
        strings,
        notes="Referenced strings: a=VA, e=encoding (a=ascii/narrow, w=wide), v=value, r=code xref from-VAs, d=data xref from-VAs, tr=truncated at source.",
    )
    write_json(out_dir / "strings_summary.json", strings_summary)

    print("[build_indexes] native reflection rows ...")
    n_entry = write_dataset(
        out_dir,
        "native_functions.jsonl",
        "dgps4.rev.native_functions/1",
        native_rows,
        notes="One row per UFunction metadata/exec-table entry: c=class, n=name, e=exec thunk VA, g=getter thunk VA, t=exec table VA, gt=getter table VA, nv=name string VA, m=metadata VA, ctor=class registration VA, f1/f2=UFunction flags, p=param struct VA.",
    )

    print("[build_indexes] reflection call graph ...")
    graph_rows, graph_summary, refl_summary = build_callgraph(
        raw, native_rows, custom_names, game_class_names, (text_lo, text_hi), watched_refs
    )
    g_entry = write_dataset(
        out_dir,
        "reflection_callgraph.jsonl",
        "dgps4.rev.reflection_callgraph/1",
        graph_rows,
        notes="Native UFunction reflection rows with direct callers of exec/getter thunks, callees of exec thunks, and name_refs (xrefs to the UFunction name string at nv). Edge pairs are [va] or [va,name]; ext lists external imports.",
    )
    write_json(out_dir / "call_graph_summary.json", graph_summary)
    write_json(out_dir / "reflection_callgraph_summary.json", refl_summary)

    print("[build_indexes] ue classes index ...")
    ue_classes, ue_classes_summary = build_ue_classes(
        classes_path, native_rows, tables_doc, watched_by_val, watched_refs, strings_summary
    )
    write_json(out_dir / "ue_classes_index.json", ue_classes)
    write_json(out_dir / "ue_classes_summary.json", ue_classes_summary)

    datasets = [f_entry, s_entry, n_entry, g_entry]
    # refresh hashes of auxiliary JSON files if present
    aux_names = [
        "pe_meta.json",
        "imports.json",
        "exports.json",
        "vtables_rtti.json",
        "ue_reflection_tables.json",
        "native_reflection_summary.json",
        "functions_summary.json",
        "strings_summary.json",
        "call_graph_summary.json",
        "reflection_callgraph_summary.json",
        "ue_classes_index.json",
        "ue_classes_summary.json",
    ]
    aux = []
    for name in aux_names:
        p = out_dir / name
        if p.exists():
            b = p.read_bytes()
            aux.append({"path": name, "bytes": len(b), "sha256": sha256_bytes(b)})
    manifest = {
        "schema": "dgps4.rev.index_manifest/1",
        "image_base": hx(IMAGE_BASE),
        "exe_sha256": exe_sha,
        "split_policy": {
            "trigger_bytes": SPLIT_TRIGGER,
            "part_target_bytes": PART_TARGET,
            "max_part_bytes": 5 * 1024 * 1024,
            "boundary": "LF line boundaries; concatenating parts in concat_order reproduces the logical file byte-for-byte (utf-8, LF).",
            "concat": "python tools/rev/concat_index.py <logical_name> [--out <file>]",
        },
        "datasets": datasets,
        "auxiliary_json": aux,
    }
    write_json(out_dir / "index_manifest.json", manifest)
    print("[build_indexes] datasets:", json.dumps({d["logical_name"]: {"bytes": d["bytes"], "lines": d["lines"], "split": d["split"], "parts": len(d["parts"])} for d in datasets}))
    print("[build_indexes] done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
