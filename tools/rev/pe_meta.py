#!/usr/bin/env python3
"""Stdlib PE metadata extractor for the p01 decompilation pipeline.

Reads the original Windows shipping executable (never committed) and emits
compact, deterministic derived metadata:

  pe_meta.json       headers, sections, data directories, .pdata summary
  imports.json       DLL imports with IAT RVAs/VAs and names/ordinals
  exports.json       PE export table entries (may be empty)
  vtables_rtti.json  MSVC RTTI type descriptors, CompleteObjectLocators and
                     vtables (UE itself is built /GR-; retained RTTI covers
                     third-party/std C++ classes)

Only derived metadata is written. No original bytes are copied.

Usage:
  python tools/rev/pe_meta.py --exe <path> --out-dir analysis/rev
"""
from __future__ import annotations

import argparse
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
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
SCHEMA_PREFIX = "dgps4.rev"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PEImage:
    """Minimal PE32+ image parser (no external dependencies)."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not a PE file (missing PE signature)")
        self.e_lfanew = e_lfanew
        coff = e_lfanew + 4
        self.machine, self.num_sections, self.timestamp, self.ptr_symbols, self.num_symbols, opt_size, self.characteristics = struct.unpack_from(
            "<HHIIIHH", data, coff
        )
        opt = coff + 20
        self.opt_offset = opt
        self.magic = struct.unpack_from("<H", data, opt)[0]
        if self.magic != 0x20B:
            raise ValueError(f"expected PE32+ (0x20b), got {self.magic:#x}")
        self.entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.section_alignment = struct.unpack_from("<I", data, opt + 32)[0]
        self.file_alignment = struct.unpack_from("<I", data, opt + 36)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
        self.subsystem = struct.unpack_from("<H", data, opt + 68)[0]
        self.dll_characteristics = struct.unpack_from("<H", data, opt + 70)[0]
        self.num_data_dirs = struct.unpack_from("<I", data, opt + 108)[0]
        self.data_dirs = []
        for i in range(min(self.num_data_dirs, 16)):
            rva, size = struct.unpack_from("<II", data, opt + 112 + i * 8)
            self.data_dirs.append({"index": i, "rva": rva, "size": size})
        self.sections = []
        sec_off = opt + opt_size
        for i in range(self.num_sections):
            base = sec_off + i * 40
            raw_name = data[base : base + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, base + 8)
            chars = struct.unpack_from("<I", data, base + 36)[0]
            self.sections.append(
                {
                    "name": raw_name,
                    "rva": vaddr,
                    "vsize": vsize,
                    "raw_offset": roff,
                    "raw_size": rsize,
                    "characteristics": chars,
                }
            )
        self.by_name = {s["name"]: s for s in self.sections}

    def rva_to_offset(self, rva: int) -> int | None:
        for s in self.sections:
            span = max(s["vsize"], s["raw_size"])
            if s["rva"] <= rva < s["rva"] + span:
                delta = rva - s["rva"]
                if delta < s["raw_size"]:
                    return s["raw_offset"] + delta
                return None
        return None

    def offset_to_rva(self, off: int) -> int | None:
        for s in self.sections:
            if s["raw_offset"] <= off < s["raw_offset"] + s["raw_size"]:
                return s["rva"] + (off - s["raw_offset"])
        return None

    def read_cstr_rva(self, rva: int, max_len: int = 512) -> str | None:
        off = self.rva_to_offset(rva)
        if off is None:
            return None
        end = self.data.find(b"\0", off, min(len(self.data), off + max_len))
        if end < 0:
            return None
        try:
            return self.data[off:end].decode("ascii")
        except UnicodeDecodeError:
            return None

    def read_utf16z_rva(self, rva: int, max_chars: int = 256) -> str | None:
        off = self.rva_to_offset(rva)
        if off is None:
            return None
        chunk = self.data[off : off + max_chars * 2]
        end = 0
        while end + 1 < len(chunk):
            if chunk[end] == 0 and chunk[end + 1] == 0:
                break
            end += 2
        if end + 1 >= len(chunk):
            return None
        try:
            return chunk[:end].decode("utf-16le")
        except UnicodeDecodeError:
            return None

    def rva_in_section(self, rva: int, name: str) -> bool:
        s = self.by_name.get(name)
        if not s:
            return False
        return s["rva"] <= rva < s["rva"] + max(s["vsize"], s["raw_size"])


def parse_headers(pe: PEImage) -> tuple[dict, list[dict], list[dict]]:
    dir_names = [
        "export",
        "import",
        "resource",
        "exception",
        "security",
        "basereloc",
        "debug",
        "architecture",
        "globalptr",
        "tls",
        "load_config",
        "bound_import",
        "iat",
        "delay_import",
        "clr_runtime",
        "reserved",
    ]
    dirs = []
    for d in pe.data_dirs:
        nm = dir_names[d["index"]] if d["index"] < len(dir_names) else f"dir{d['index']}"
        dirs.append({"name": nm, "rva": f"0x{d['rva']:x}", "size": d["size"]} if d["rva"] else {"name": nm, "rva": None, "size": 0})
    meta = {
        "schema": f"{SCHEMA_PREFIX}.pe_meta/1",
        "machine": f"0x{pe.machine:04x}",
        "pe_magic": f"0x{pe.magic:04x}",
        "timestamp": pe.timestamp,
        "image_base": f"0x{pe.image_base:x}",
        "entry_rva": f"0x{pe.entry_rva:x}",
        "entry_va": f"0x{pe.image_base + pe.entry_rva:x}",
        "size_of_image": f"0x{pe.size_of_image:x}",
        "size_of_headers": f"0x{pe.size_of_headers:x}",
        "subsystem": pe.subsystem,
        "dll_characteristics": f"0x{pe.dll_characteristics:x}",
        "section_alignment": pe.section_alignment,
        "file_alignment": pe.file_alignment,
        "sections": [
            {
                "name": s["name"],
                "rva": f"0x{s['rva']:x}",
                "vsize": f"0x{s['vsize']:x}",
                "raw_offset": f"0x{s['raw_offset']:x}",
                "raw_size": f"0x{s['raw_size']:x}",
                "characteristics": f"0x{s['characteristics']:x}",
            }
            for s in pe.sections
        ],
        "data_directories": dirs,
    }
    imports = parse_imports(pe)
    exports = parse_exports(pe)
    return meta, imports, exports


def parse_imports(pe: PEImage) -> list[dict]:
    d = pe.data_dirs[1]
    if not d["rva"]:
        return []
    data = pe.data
    off = pe.rva_to_offset(d["rva"])
    if off is None:
        return []
    by_dll: dict[str, dict] = {}
    while True:
        oft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, off)
        if not name_rva:
            break
        dll = pe.read_cstr_rva(name_rva)
        if not dll:
            break
        thunk_rva = oft if oft else ft
        thunk_off = pe.rva_to_offset(thunk_rva)
        funcs = []
        if thunk_off is not None:
            k = 0
            while True:
                val = struct.unpack_from("<Q", data, thunk_off + k * 8)[0]
                if val == 0:
                    break
                iat_rva = ft + k * 8
                entry = {"dll": dll, "iat_rva": f"0x{iat_rva:x}", "iat_va": f"0x{pe.image_base + iat_rva:x}"}
                if val & (1 << 63):
                    entry["ordinal"] = val & 0xFFFF
                    entry["name"] = f"ord#{entry['ordinal']}"
                else:
                    hint_name_rva = val & 0x7FFFFFFF
                    nm = pe.read_cstr_rva(hint_name_rva + 2)
                    if nm is None:
                        nm = f"rva_{hint_name_rva:x}"
                    entry["name"] = nm
                funcs.append(entry)
                k += 1
        by_dll[dll] = {"dll": dll, "functions": funcs}
        off += 20
    result = []
    for dll in sorted(by_dll, key=lambda s: s.lower()):
        entry = by_dll[dll]
        entry["functions"].sort(key=lambda e: (e["name"], e["iat_va"]))
        entry["count"] = len(entry["functions"])
        result.append(entry)
    return result


def parse_exports(pe: PEImage) -> dict:
    d = pe.data_dirs[0]
    out = {"schema": f"{SCHEMA_PREFIX}.exports/1", "count": 0, "dll_name": None, "functions": []}
    if not d["rva"]:
        return out
    data = pe.data
    off = pe.rva_to_offset(d["rva"])
    if off is None:
        return out
    (flags, ts, major, minor, name_rva, base, num_funcs, num_names, funcs_rva, names_rva, ords_rva) = struct.unpack_from("<IIHHIIIIIII", data, off)
    out["dll_name"] = pe.read_cstr_rva(name_rva) if name_rva else None
    out["ordinal_base"] = base
    out["declared_functions"] = num_funcs
    out["declared_names"] = num_names
    name_by_index = {}
    names_off = pe.rva_to_offset(names_rva) if names_rva else None
    ords_off = pe.rva_to_offset(ords_rva) if ords_rva else None
    for i in range(num_names if names_off is not None and ords_off is not None else 0):
        nrva = struct.unpack_from("<I", data, names_off + i * 4)[0]
        ord_idx = struct.unpack_from("<H", data, ords_off + i * 2)[0]
        nm = pe.read_cstr_rva(nrva) if nrva else None
        if nm:
            name_by_index[ord_idx] = nm
    funcs_off = pe.rva_to_offset(funcs_rva) if funcs_rva else None
    entries = []
    if funcs_off is not None:
        for i in range(num_funcs):
            frva = struct.unpack_from("<I", data, funcs_off + i * 4)[0]
            if not frva:
                continue
            entries.append(
                {
                    "ordinal": base + i,
                    "name": name_by_index.get(i),
                    "rva": f"0x{frva:x}",
                    "va": f"0x{pe.image_base + frva:x}",
                }
            )
    entries.sort(key=lambda e: (e["name"] or "", e["ordinal"]))
    out["functions"] = entries
    out["count"] = len(entries)
    return out


def parse_pdata(pe: PEImage) -> dict:
    pdata = pe.by_name.get(".pdata")
    text = pe.by_name[".text"]
    if not pdata:
        return {"entry_count": 0, "unique_ranges": 0, "text_bytes_covered": 0}
    data = pe.data
    n = pdata["raw_size"] // 12
    text_lo, text_hi = text["rva"], text["rva"] + text["vsize"]
    ranges = set()
    valid = 0
    primary = 0
    chained = 0
    unreadable = 0
    for i in range(n):
        begin, end, unwind = struct.unpack_from("<III", data, pdata["raw_offset"] + i * 12)
        if begin == 0 and end == 0 and unwind == 0:
            continue
        if text_lo <= begin < end <= text_hi:
            valid += 1
            ranges.add((begin, end))
            # UNWIND_INFO byte 0: version in bits 0-2, flags in bits 3-7.
            # UNW_FLAG_CHAININFO (0x4) marks a secondary unwind fragment
            # (prologue/epilogue/funclet chunk), not a function entry point.
            uoff = pe.rva_to_offset(unwind)
            if uoff is None or uoff >= len(data):
                unreadable += 1
            elif ((data[uoff] >> 3) & 0x4) != 0:
                chained += 1
            else:
                primary += 1
    covered = sum(e - b for b, e in ranges)
    return {
        "entry_count": n,
        "valid_text_ranges": valid,
        "unique_ranges": len(ranges),
        "primary_function_starts": primary,
        "chained_unwind_fragments": chained,
        "unwind_info_unreadable": unreadable,
        "text_bytes_covered": covered,
        "text_vsize": text["vsize"],
        "coverage_ratio": round(covered / text["vsize"], 6),
        "ranges_sha256": hashlib.sha256(
            b"".join(struct.pack("<II", b, e) for b, e in sorted(ranges))
        ).hexdigest(),
        "note": "valid_text_ranges counts every .pdata RUNTIME_FUNCTION in .text; MSVC chained-unwind entries (UNW_FLAG_CHAININFO) are contiguous prologue/epilogue/funclet fragments of a primary function and are not separate function starts.",
    }


def _parse_type_descriptor_name(raw: str) -> dict:
    # raw is MSVC mangled RTTI type descriptor e.g. ".?AVFoo@Bar@@"
    kind_code = raw[3:4] if len(raw) >= 5 else ""
    kind = {"V": "class", "U": "struct", "W": "enum"}.get(kind_code, "other")
    body = raw[4:]
    if body.endswith("@@"):
        body = body[:-2]
    # Unqualified (last component before @@ in MSVC is the class itself)
    parts = body.split("@")
    simple = parts[0] if parts else body
    return {"kind": kind, "simple_name": simple, "qualified_components": parts}


def parse_rtti(pe: PEImage) -> dict:
    """Extract MSVC RTTI type descriptors, CompleteObjectLocators and vtables."""
    data = pe.data
    ib = pe.image_base
    text = pe.by_name[".text"]
    rdata = pe.by_name[".rdata"]
    text_lo = ib + text["rva"]
    text_hi = ib + text["rva"] + text["vsize"]

    descriptors: dict[int, dict] = {}
    # MSVC puts RTTI type descriptors / COLs in the initialized tail of .data
    # as well as .rdata; scan every initialized data section.
    for sec in pe.sections:
        if sec["name"] not in (".rdata", ".data", "_RDATA"):
            continue
        chunk = data[sec["raw_offset"] : sec["raw_offset"] + sec["raw_size"]]
        base_rva = sec["rva"]
        for m in re.finditer(rb"\.\?AW?[VUW][\x20-\x7e]{1,300}?\x00", chunk):
            name_off = m.start()
            if name_off < 16:
                continue
            prev_ptr, spare = struct.unpack_from("<QQ", chunk, name_off - 16)
            if spare != 0:
                continue
            if not (ib <= prev_ptr < ib + pe.size_of_image):
                continue
            raw = chunk[name_off : m.end() - 1].decode("latin1")
            if not raw.startswith((".?AV", ".?AU", ".?AW4")):
                continue
            name_rva = base_rva + name_off
            td_rva = name_rva - 16
            descriptors[td_rva] = {
                "type_descriptor_rva": f"0x{td_rva:x}",
                "type_descriptor_va": f"0x{ib + td_rva:x}",
                "name_rva": f"0x{name_rva:x}",
                "raw_name": raw,
                **_parse_type_descriptor_name(raw),
            }

    def name_at_descriptor_rva(rva: int) -> str | None:
        if rva in descriptors:
            return descriptors[rva]["raw_name"]
        off = pe.rva_to_offset(rva + 16)
        if off is None:
            return None
        end = data.find(b"\0", off, off + 320)
        if end < 0:
            return None
        try:
            s = data[off:end].decode("latin1")
        except Exception:
            return None
        return s if s.startswith((".?AV", ".?AU", ".?AW4")) else None

    # CompleteObjectLocator scan (signature 1, 4-byte aligned)
    cols: dict[int, dict] = {}
    for sec in pe.sections:
        if sec["name"] not in (".rdata", ".data", "_RDATA"):
            continue
        chunk = data[sec["raw_offset"] : sec["raw_offset"] + sec["raw_size"]]
        base_rva = sec["rva"]
        for m in re.finditer(rb"\x01\x00\x00\x00", chunk):
            off = m.start()
            if off % 4 != 0 or off + 24 > len(chunk):
                continue
            sig, offset, cd_offset, td_rva, chd_rva, self_rva = struct.unpack_from("<IIIIII", chunk, off)
            if td_rva not in descriptors:
                continue
            col_rva = base_rva + off
            if self_rva not in (0, col_rva):
                continue
            if offset > 0x100000 or cd_offset > 0x100000:
                continue
            chd_off = pe.rva_to_offset(chd_rva)
            if chd_off is None or chd_off + 16 > len(data):
                continue
            chd_sig, chd_attrs, num_base, base_array_rva = struct.unpack_from("<IIII", data, chd_off)
            if chd_sig not in (0, 1) or num_base == 0 or num_base > 128:
                continue
            bases = []
            ba_off = pe.rva_to_offset(base_array_rva)
            if ba_off is not None:
                for i in range(num_base):
                    if ba_off + (i + 1) * 4 > len(data):
                        break
                    bcd_rva = struct.unpack_from("<I", data, ba_off + i * 4)[0]
                    bcd_off = pe.rva_to_offset(bcd_rva)
                    if bcd_off is None or bcd_off + 24 > len(data):
                        break
                    btd_rva = struct.unpack_from("<I", data, bcd_off)[0]
                    nm = name_at_descriptor_rva(btd_rva)
                    if nm:
                        bases.append(nm)
            cols[col_rva] = {
                "col_rva": f"0x{col_rva:x}",
                "col_va": f"0x{ib + col_rva:x}",
                "signature": sig,
                "offset": offset,
                "cd_offset": cd_offset,
                "type_descriptor_rva": f"0x{td_rva:x}",
                "raw_name": descriptors[td_rva]["raw_name"],
                "class_hierarchy": bases,
            }

    # Find pointer slots referencing COLs (vtable[-1]) in .rdata and .data
    col_va_map = {ib + rva: rva for rva in cols}
    vtable_slots: dict[int, dict] = {}
    for sec_name in (".rdata", ".data"):
        sec = pe.by_name.get(sec_name)
        if not sec:
            continue
        sec_chunk = data[sec["raw_offset"] : sec["raw_offset"] + sec["raw_size"]]
        base_rva = sec["rva"]
        limit = len(sec_chunk) - 7
        for off in range(0, limit, 8):
            val = struct.unpack_from("<Q", sec_chunk, off)[0]
            if val in col_va_map:
                col_rva = col_va_map[val]
                slot_rva = base_rva + off
                vt_rva = slot_rva + 8
                if vt_rva not in vtable_slots:
                    vtable_slots[vt_rva] = {"slot_rva": slot_rva, "col_rva": col_rva}

    vtables = []
    for vt_rva in sorted(vtable_slots):
        info = vtable_slots[vt_rva]
        entries = []
        off = pe.rva_to_offset(vt_rva)
        if off is not None:
            for k in range(128):
                p = off + k * 8
                if p + 8 > len(data):
                    break
                val = struct.unpack_from("<Q", data, p)[0]
                if not (text_lo <= val < text_hi):
                    break
                entries.append(f"0x{val:x}")
        col = cols[info["col_rva"]]
        vtables.append(
            {
                "vtable_va": f"0x{ib + vt_rva:x}",
                "vtable_rva": f"0x{vt_rva:x}",
                "col_va": col["col_va"],
                "class_name": col["raw_name"],
                "base_classes": col["class_hierarchy"],
                "entry_count": len(entries),
                "entries": entries,
            }
        )

    td_list = [descriptors[k] for k in sorted(descriptors)]
    return {
        "schema": f"{SCHEMA_PREFIX}.vtables_rtti/1",
        "note": "MSVC RTTI retained for third-party/std C++ classes; Unreal classes are compiled without RTTI and are indexed via UE reflection records instead.",
        "type_descriptor_count": len(td_list),
        "complete_object_locator_count": len(cols),
        "vtable_count": len(vtables),
        "type_descriptors": td_list,
        "vtables": vtables,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Extract PE metadata/RTTI for p01")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out-dir", default="analysis/rev")
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = exe.read_bytes()
    size = len(data)
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256 or size != EXPECTED_SIZE:
        print(
            f"WARNING: exe mismatch size={size} sha256={digest} (expected {EXPECTED_SIZE} / {EXPECTED_SHA256})",
            file=sys.stderr,
        )
    pe = PEImage(data)
    meta, imports, exports = parse_headers(pe)
    meta["input"] = {"size_bytes": size, "sha256": digest}
    meta["pdata"] = parse_pdata(pe)

    def dump(name: str, obj) -> None:
        p = out_dir / name
        p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    dump("pe_meta.json", meta)
    dump(
        "imports.json",
        {
            "schema": f"{SCHEMA_PREFIX}.imports/1",
            "dll_count": len(imports),
            "function_count": sum(d["count"] for d in imports),
            "dlls": imports,
        },
    )
    dump("exports.json", exports)
    rtti = parse_rtti(pe)
    dump("vtables_rtti.json", rtti)
    print(
        f"pe_meta: entry=0x{pe.image_base + pe.entry_rva:x} sections={len(pe.sections)} "
        f"imports={len(imports)} dlls/{sum(d['count'] for d in imports)} funcs exports={exports['count']} "
        f"pdata_ranges={meta['pdata']['unique_ranges']} rtti_td={rtti['type_descriptor_count']} "
        f"cols={rtti['complete_object_locator_count']} vtables={rtti['vtable_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
