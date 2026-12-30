#!/usr/bin/env python3
"""Extract native UFunction reflection tables from the shipping executable.

UE5 UHT-generated reflection data leaves three on-disk structures in the
shipping exe that let this pipeline map a UE reflection function name to its
native exec thunk without debug symbols:

1. UFunction metadata records in the initialized part of ``.data``
   (48-byte stride): ``{name_ptr, param_info_ptr, flags1, flags2,
   class_constructor_ptr, 0}``.  There are >13k such records covering the game
   module and engine/plugin modules.
2. Sorted ``[name_ptr, getter_thunk]`` and ``[name_ptr, exec_thunk]`` tables in
   ``.rdata`` (16-byte stride).  Getter thunks load a cached ``UFunction*``
   and call the common UFunction construction helper; exec thunks implement
   the reflected native function and fetch parameters from ``FFrame``.
3. Wide class-name strings immediately following each class' exec table (e.g.
   ``BCS_PlayerProgressSubsystem``).

The script joins those records with ``analysis/gameplay/classes.json``
(class registration function VA -> runtime class name) and emits a compact
derived JSONL index.  No original bytes are copied.

Usage:
  python tools/rev/native_reflection.py --out analysis/rev/native_functions.jsonl
  python tools/rev/native_reflection.py --exe <path> --classes analysis/gameplay/classes.json \
      --summary-out analysis/rev/native_reflection_summary.json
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

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_CLASSES = Path(__file__).resolve().parents[2] / "analysis" / "gameplay" / "classes.json"
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IDENT_RE = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{0,120}\x00")
WIDE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{2,120}$")
GETTER_HELPER_VA = 0x1414EDE10


class PE:
    def __init__(self, data: bytes):
        self.data = data
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not a PE file")
        coff = e_lfanew + 4
        _, num_sections, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, coff)
        opt = coff + 20
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("expected PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.sections = []
        sec_off = opt + opt_size
        for i in range(num_sections):
            base = sec_off + i * 40
            name = data[base : base + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, base + 8)
            self.sections.append(
                {
                    "name": name,
                    "rva": vaddr,
                    "vsize": vsize,
                    "raw_offset": roff,
                    "raw_size": rsize,
                }
            )
        self.by_name = {s["name"]: s for s in self.sections}
        text = self.by_name[".text"]
        self.text_lo = self.image_base + text["rva"]
        self.text_hi = self.text_lo + text["vsize"]

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        if rva < 0:
            return None
        for s in self.sections:
            if s["rva"] <= rva < s["rva"] + max(s["vsize"], s["raw_size"]):
                delta = rva - s["rva"]
                if delta < s["raw_size"]:
                    return s["raw_offset"] + delta
                return None
        return None

    def off_to_va(self, off: int) -> int | None:
        for s in self.sections:
            if s["raw_offset"] <= off < s["raw_offset"] + s["raw_size"]:
                return self.image_base + s["rva"] + (off - s["raw_offset"])
        return None

    def in_text(self, va: int) -> bool:
        return self.text_lo <= va < self.text_hi


def parse_utf16_at(pe: PE, va: int, max_chars: int = 120) -> str | None:
    off = pe.va_to_off(va)
    if off is None:
        return None
    out = []
    for _ in range(max_chars):
        if off + 2 > len(pe.data):
            return None
        ch = struct.unpack_from("<H", pe.data, off)[0]
        if ch == 0:
            break
        if ch < 0x20 or ch > 0x7E:
            return None
        out.append(chr(ch))
        off += 2
    if not out:
        return None
    s = "".join(out)
    return s if WIDE_IDENT_RE.match(s) else None


def parse_cstr_at(pe: PE, va: int, max_len: int = 128) -> str | None:
    off = pe.va_to_off(va)
    if off is None:
        return None
    m = IDENT_RE.match(pe.data, off, min(len(pe.data), off + max_len))
    if not m:
        return None
    return m.group(0)[:-1].decode("ascii")


def is_getter_thunk(pe: PE, va: int) -> bool:
    off = pe.va_to_off(va)
    if off is None:
        return False
    head = pe.data[off : off + 0x30]
    # sub rsp, 0x28; mov rax, [rip+disp32]; test rax, rax; jne ...
    if head[:7] != b"\x48\x83\xec\x28\x48\x8b\x05":
        return False
    # call rel32 to the shared UFunction construction helper
    pos = head.find(b"\xe8")
    while pos != -1 and pos + 5 <= len(head):
        rel = struct.unpack_from("<i", head, pos + 1)[0]
        target = va + pos + 5 + rel
        if target == GETTER_HELPER_VA:
            return True
        pos = head.find(b"\xe8", pos + 1)
    return False


def extract(pe: PE, classes_path: Path) -> tuple[dict, list[dict], list[dict]]:
    data = pe.data
    name_re = IDENT_RE

    # Collect valid C identifier string VAs in .rdata (fast membership set).
    name_vas: set[int] = set()
    for sec_name in (".rdata",):
        sec = pe.by_name[sec_name]
        start = sec["raw_offset"]
        end = start + sec["raw_size"]
        for m in name_re.finditer(data, start, end):
            name_vas.add(pe.off_to_va(m.start()))

    # --- 1. UFunction metadata records (48-byte entries in .data/.rdata) ---
    meta_entries = []
    ctor_to_entries: dict[int, list[dict]] = collections.defaultdict(list)
    for sec_name in (".data", ".rdata"):
        sec = pe.by_name[sec_name]
        start = sec["raw_offset"]
        end = start + sec["raw_size"] - 0x30
        # Metadata entries are 8-byte aligned.
        for off in range(start, end, 8):
            name_va, param_va, flags1, flags2, ctor_va, zero = struct.unpack_from("<QQQQQQ", data, off)
            if zero != 0 or name_va not in name_vas:
                continue
            if (flags1 >> 32) != 0x45:
                continue
            if not pe.in_text(ctor_va):
                continue
            if flags2 == 0 or flags2 > 0xFFFFFFFF:
                continue
            param_off = pe.va_to_off(param_va)
            if param_va != 0 and param_off is None:
                continue
            name = parse_cstr_at(pe, name_va)
            if not name:
                continue
            meta_va = pe.off_to_va(off)
            entry = {
                "name": name,
                "name_va": name_va,
                "meta_va": meta_va,
                "param_va": param_va,
                "flags1": flags1,
                "flags2": flags2,
                "ctor_va": ctor_va,
            }
            meta_entries.append(entry)
            ctor_to_entries[ctor_va].append(entry)

    # --- 2. [name_ptr, text_ptr] tables (16-byte stride, 8-byte aligned) ---
    rdata = pe.by_name[".rdata"]
    pairs = []
    for off in range(rdata["raw_offset"], rdata["raw_offset"] + rdata["raw_size"] - 16, 8):
        name_va, func_va = struct.unpack_from("<QQ", data, off)
        if name_va in name_vas and pe.in_text(func_va):
            pairs.append((off, name_va, func_va))
    runs = []
    cur = []
    for p in pairs:
        if cur and p[0] == cur[-1][0] + 16:
            cur.append(p)
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = [p]
    if len(cur) >= 2:
        runs.append(cur)

    exec_tables = []
    getter_tables = []
    for run in runs:
        table_va = pe.off_to_va(run[0][0])
        end_off = run[-1][0] + 16
        end_va = pe.off_to_va(end_off)
        entries = []
        for off, name_va, func_va in run:
            entries.append(
                {
                    "name": parse_cstr_at(pe, name_va),
                    "name_va": name_va,
                    "func_va": func_va,
                }
            )
        kind = "getter" if is_getter_thunk(pe, run[0][2]) else "exec"
        after_name = None
        after_va = None
        for pad in range(0, 17, 2):
            cand = parse_utf16_at(pe, end_va + pad)
            if cand:
                after_name = cand
                after_va = end_va + pad
                break
        table = {
            "table_va": table_va,
            "end_va": end_va,
            "count": len(entries),
            "first_name": entries[0]["name"],
            "last_name": entries[-1]["name"],
            "after_wide_name": after_name,
            "after_wide_va": after_va,
            "entries": entries,
        }
        if kind == "exec":
            exec_tables.append(table)
        else:
            getter_tables.append(table)

    # --- 3. Join tables to metadata groups ---
    # Exec tables list the native functions that actually have an exec thunk
    # (compiler-generated ``*__DelegateSignature`` entries are absent).  A
    # class' exec table is immediately followed in .rdata by its UTF-16 class
    # name.  Getter tables list the UFunction constructors and mostly match
    # the metadata names exactly.  We match by best name overlap so classes
    # with one or two extra hand-registered functions still join cleanly.
    def entry_names(entries):
        return collections.Counter(e["name"] for e in entries if e["name"])

    def overlap_score(a: collections.Counter, b: collections.Counter) -> float:
        inter = sum((a & b).values())
        union = sum((a | b).values())
        return inter / union if union else 0.0

    # Load class registration function -> runtime class name (game module).
    classes_doc = json.loads(classes_path.read_text(encoding="utf-8"))
    ctor_to_class = {}
    for cls in classes_doc.get("native_classes", {}).get("classes", []):
        refl = cls.get("reflection") or {}
        rv = refl.get("registration_func_va")
        if rv:
            ctor_to_class[int(rv, 16)] = cls["name"]

    exec_table_names = [entry_names(t["entries"]) for t in exec_tables]
    getter_table_names = [entry_names(t["entries"]) for t in getter_tables]

    def best_table(names_counter, tables, table_names, want=None):
        best_idx = None
        best_score = 0.0
        for idx, tc in enumerate(table_names):
            if want is not None and tables[idx].get("after_wide_name") == want:
                return idx
            s = overlap_score(names_counter, tc)
            if s > best_score:
                best_score = s
                best_idx = idx
        if best_idx is not None and best_score >= 0.80:
            return best_idx
        return None

    ctor_to_exec_idx = {}
    ctor_to_getter_idx = {}
    ctor_names: dict[int, str] = {}
    unresolved = []
    for ctor_va, entries in ctor_to_entries.items():
        mc = entry_names(entries)
        want = ctor_to_class.get(ctor_va)
        ei = best_table(mc, exec_tables, exec_table_names, want)
        if ei is not None:
            ctor_to_exec_idx[ctor_va] = ei
        gi = best_table(mc, getter_tables, getter_table_names, want)
        if gi is not None:
            ctor_to_getter_idx[ctor_va] = gi
        cls_name = want
        if not cls_name and ei is not None and exec_tables[ei].get("after_wide_name"):
            cls_name = exec_tables[ei]["after_wide_name"]
        if not cls_name:
            cls_name = f"ctor_{ctor_va:x}"
            unresolved.append(ctor_va)
        ctor_names[ctor_va] = cls_name

    # Build lookup structures: (class_name, func_name) -> (thunk VA, table VA).
    exec_lookup: dict[tuple[str, str], tuple[int, int]] = {}
    getter_lookup: dict[tuple[str, str], tuple[int, int]] = {}
    for ctor_va, cls_name in ctor_names.items():
        ei = ctor_to_exec_idx.get(ctor_va)
        if ei is not None:
            t = exec_tables[ei]
            for te in t["entries"]:
                exec_lookup.setdefault((cls_name, te["name"]), (te["func_va"], t["table_va"]))
        gi = ctor_to_getter_idx.get(ctor_va)
        if gi is not None:
            t = getter_tables[gi]
            for te in t["entries"]:
                getter_lookup.setdefault((cls_name, te["name"]), (te["func_va"], t["table_va"]))

    def hx(v):
        return None if v is None else f"0x{v:x}"

    rows = []
    duplicate_keys = 0
    seen_keys = set()
    for entry in sorted(meta_entries, key=lambda e: (ctor_names[e["ctor_va"]].lower(), e["name"], e["meta_va"])):
        ctor_va = entry["ctor_va"]
        cls_name = ctor_names[ctor_va]
        exec_hit = exec_lookup.get((cls_name, entry["name"]))
        getter_hit = getter_lookup.get((cls_name, entry["name"]))
        key = (cls_name, entry["name"], entry["meta_va"])
        if key in seen_keys:
            duplicate_keys += 1
        seen_keys.add(key)
        rows.append(
            {
                "c": cls_name,
                "n": entry["name"],
                "e": hx(exec_hit[0]) if exec_hit else None,
                "g": hx(getter_hit[0]) if getter_hit else None,
                "t": hx(exec_hit[1]) if exec_hit else None,
                "gt": hx(getter_hit[1]) if getter_hit else None,
                "nv": hx(entry["name_va"]),
                "m": hx(entry["meta_va"]),
                "ctor": hx(ctor_va),
                "f1": f"0x{entry['flags1']:x}",
                "f2": f"0x{entry['flags2']:x}",
                "p": hx(entry["param_va"]),
            }
        )

    # Hand-registered native functions can appear in exec tables without a
    # standard FFunctionParams record (e.g. UnlockDrink, WasTrickUsedThisRound).
    # Emit them with metadata fields absent so the name->exec map is complete.
    meta_keys = {(r["c"], r["n"]) for r in rows}
    extra_exec = 0
    for (cls_name, name), (exec_va, table_va) in sorted(exec_lookup.items()):
        if (cls_name, name) in meta_keys:
            continue
        g = getter_lookup.get((cls_name, name))
        rows.append(
            {
                "c": cls_name,
                "n": name,
                "e": hx(exec_va),
                "g": hx(g[0]) if g else None,
                "t": hx(table_va),
                "gt": hx(g[1]) if g else None,
                "nv": None,
                "m": None,
                "ctor": None,
                "f1": None,
                "f2": None,
                "p": None,
            }
        )
        extra_exec += 1
    rows.sort(key=lambda r: (r["c"].lower(), r["n"], r["m"] or ""))

    out_rows = rows

    # --- 4. Per-class reflection table/registration summary ---
    # Aggregates metadata + exec/getter tables by class constructor VA so
    # downstream indexes can join class -> registration -> tables -> thunks.
    class_entries = []
    for ctor_va, entries in sorted(ctor_to_entries.items(), key=lambda kv: (ctor_names[kv[0]].lower(), kv[0])):
        ei = ctor_to_exec_idx.get(ctor_va)
        gi = ctor_to_getter_idx.get(ctor_va)
        et = exec_tables[ei] if ei is not None else None
        gt = getter_tables[gi] if gi is not None else None
        m_vas = [e["meta_va"] for e in entries]
        wide_va = None
        if et is not None:
            wide_va = et.get("after_wide_va")
        elif gt is not None:
            wide_va = gt.get("after_wide_va")
        class_entries.append(
            {
                "c": ctor_names[ctor_va],
                "ctor": hx(ctor_va),
                "from_classes_json": ctor_va in ctor_to_class,
                "meta_min": hx(min(m_vas)),
                "meta_max": hx(max(m_vas)),
                "meta_count": len(entries),
                "exec_table": hx(et["table_va"]) if et else None,
                "exec_count": et["count"] if et else 0,
                "getter_table": hx(gt["table_va"]) if gt else None,
                "getter_count": gt["count"] if gt else 0,
                "wide_name": et.get("after_wide_name") if et else (gt.get("after_wide_name") if gt else None),
                "wide_name_va": hx(wide_va) if wide_va else None,
            }
        )

    def table_row(t, owner):
        return {
            "table": hx(t["table_va"]),
            "end": hx(t["end_va"]),
            "count": t["count"],
            "first": t["first_name"],
            "last": t["last_name"],
            "after_wide_name": t.get("after_wide_name"),
            "after_wide_va": hx(t["after_wide_va"]) if t.get("after_wide_va") else None,
            "owner_class": owner,
        }

    exec_owner = {}
    getter_owner = {}
    for ctor_va, cls_name in ctor_names.items():
        if ctor_va in ctor_to_exec_idx:
            exec_owner.setdefault(exec_tables[ctor_to_exec_idx[ctor_va]]["table_va"], cls_name)
        if ctor_va in ctor_to_getter_idx:
            getter_owner.setdefault(getter_tables[ctor_to_getter_idx[ctor_va]]["table_va"], cls_name)

    tables_doc = {
        "schema": "dgps4.rev.ue_reflection_tables/1",
        "counts": {
            "classes": len(class_entries),
            "classes_from_game_json": len(ctor_to_class),
            "classes_joined_to_exec_table": sum(1 for c in class_entries if c["exec_table"]),
            "classes_joined_to_getter_table": sum(1 for c in class_entries if c["getter_table"]),
            "exec_tables": len(exec_tables),
            "getter_tables": len(getter_tables),
        },
        "classes": class_entries,
        "exec_tables": [table_row(t, exec_owner.get(t["table_va"])) for t in exec_tables],
        "getter_tables": [table_row(t, getter_owner.get(t["table_va"])) for t in getter_tables],
    }

    game_rows = [r for r in out_rows if r["c"] in set(ctor_to_class.values())]
    summary = {
        "schema": "dgps4.rev.native_reflection_summary/1",
        "counts": {
            "metadata_entries": len(meta_entries),
            "unique_ctors": len(ctor_to_entries),
            "ctor_to_class_json": len(ctor_to_class),
            "ctors_named": len(ctor_to_entries) - len(unresolved),
            "ctors_unresolved": len(unresolved),
            "exec_tables": len(exec_tables),
            "getter_tables": len(getter_tables),
            "exec_table_entries": sum(t["count"] for t in exec_tables),
            "getter_table_entries": sum(t["count"] for t in getter_tables),
            "rows_with_exec_thunk": sum(1 for r in out_rows if r["e"]),
            "rows_with_getter_thunk": sum(1 for r in out_rows if r["g"]),
            "rows_with_exec_table": sum(1 for r in out_rows if r.get("t")),
            "game_rows": len(game_rows),
            "game_rows_with_exec": sum(1 for r in game_rows if r["e"]),
            "game_rows_with_getter": sum(1 for r in game_rows if r["g"]),
            "extra_exec_rows_without_metadata": extra_exec,
            "duplicate_class_name_keys": duplicate_keys,
        },
        "methods": {
            "metadata_records": "48-byte records in .data/.rdata: {name_ptr,param_ptr,flags1,flags2,class_ctor_ptr,0}; flags1 high dword 0x45; flags2 nonzero <= 32-bit.",
            "tables": "8-byte aligned scan of .rdata for consecutive 16-byte [name_ptr,text_ptr] pairs; getter thunks classified by prologue 48 83 ec 28 48 8b 05 + call to 0x1414ede10, remaining tables are native exec thunks.",
            "class_join": "metadata ctor_va -> classes.json reflection.registration_func_va; otherwise UTF-16 class name immediately following the class exec table; remaining classes are matched by name-multiset Jaccard overlap >= 0.80.",
        },
        "unresolved_ctors": [f"0x{c:x}" for c in sorted(unresolved)[:64]],
    }
    return summary, out_rows, tables_doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Extract native UFunction reflection tables")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--classes", default=str(DEFAULT_CLASSES))
    ap.add_argument("--out", default="analysis/rev/native_functions.jsonl")
    ap.add_argument("--summary-out", default="analysis/rev/native_reflection_summary.json")
    ap.add_argument("--tables-out", default="analysis/rev/ue_reflection_tables.json")
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    data = exe.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        print(f"WARNING: exe sha256 mismatch: {digest}", file=sys.stderr)
    pe = PE(data)
    summary, rows, tables_doc = extract(pe, Path(args.classes))
    summary["inputs"] = {
        "exe_sha256": digest,
        "exe_size": len(data),
        "classes_json_sha256": hashlib.sha256(Path(args.classes).read_bytes()).hexdigest(),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    sum_path = Path(args.summary_out)
    sum_path.parent.mkdir(parents=True, exist_ok=True)
    sum_path.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    tables_path = Path(args.tables_out)
    tables_path.parent.mkdir(parents=True, exist_ok=True)
    tables_path.write_text(json.dumps(tables_doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("native_reflection:", json.dumps(summary["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
