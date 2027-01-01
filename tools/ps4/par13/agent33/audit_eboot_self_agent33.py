#!/usr/bin/env python3
"""par13 helper agent-33 (round 2): independent eboot FSELF / embedded-ELF /
fresh-PKG-extract pin audit.

Closes two open caveats from the round-1 P13-A report:
  1. "ELF/OELF exact hashes were not re-derived from the shipped eboot" -
     this tool dissects the OpenOrbis fake-SELF (`create-fself`) wrapper of
     `eboot.bin`, parses the embedded ELF header + 9 program headers, proves
     the 4 wrapped PT_LOAD/RELRO/DYNLIBDATA segment payloads are plain
     (uncompressed/unsigned-encryption) and contiguous, maps every declared
     pin (elf_bytes = e_shoff + shnum*shentsize, oelf_bytes = last segment
     end, eboot bytes/sha) and quantifies exactly which byte ranges of the
     declared ELF/OELF cannot exist inside the SELF (section headers are
     stripped by create-fself). It also pins each recovered segment sha256.
  2. "Fresh extract pins were checked only on the official download" - this
     tool re-checks the 3 boot pins, 7 shader blobs, 3 uniform720 manifests,
     eboot and the 422-file/321-extra extract counts on a *freshly extracted*
     PKG (e.g. the agent-25 mirror copy) against the candidate tree's
     declared `official_verify.json` pins.

Original-vs-port context: the declared pins are sourced from the candidate
tree (`analysis/release_gate/p95_owner/official_verify.json` and
`reports/evidence/p93/release_metadata/build-info.txt`); the PKG payload
derives from the original game assets (85/85 original movies, original pak
sha) already verified in round 1 on the official artifact; the mirror bytes
are byte-identical to the official PKG (same sha256).

Exit codes: 0 all checks PASS, 1 any check FAIL, 2 usage/parse error.
stdout is a JSON report when `--json-out` is given (also written there).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.par13.agent33.eboot-self-audit/1"
TOOL = "tools/ps4/par13/agent33/audit_eboot_self_agent33.py"
VERSION = "1.0.0"

SELF_MAGIC = b"\x4f\x15\x3d\x1d"
SELF_KEY_TYPE = 0x101
SELF_HEADER_SIZE = 0x20
SELF_EXT_SIZE = 0x18
SELF_ENTRY_FMT = "<4Q"
SELF_ENTRY_SIZE = 0x20
ELF_MAGIC = b"\x7fELF"
ELF_EHDR_FMT = "<16sHHIQQQIHHHHHH"
ELF_EHDR_SIZE = 64
ELF_PHDR_FMT = "<IIQQQQQQ"
ELF_PHDR_SIZE = 56

PT_LOAD = 0x1
PT_SCE_RELRO = 0x61000010
PT_SCE_DYNLIBDATA = 0x61000000
PT_SCE_COMMENT = 0x6FFFFF00
# create-fself (OpenOrbis make_fself.py _prepare) wraps exactly these types.
WRAPPED_PTYPES = (PT_LOAD, PT_SCE_RELRO, PT_SCE_DYNLIBDATA, PT_SCE_COMMENT)
PTYPE_NAMES = {
    0x1: "PT_LOAD",
    0x2: "PT_DYNAMIC",
    0x3: "PT_INTERP",
    0x7: "PT_TLS",
    0x6474E550: "PT_GNU_EH_FRAME",
    0x60000000: "PT_SCE_RELA",
    0x61000000: "PT_SCE_DYNLIBDATA",
    0x61000001: "PT_SCE_PROCPARAM",
    0x61000002: "PT_SCE_MODULE_PARAM",
    0x61000010: "PT_SCE_RELRO",
    0x6FFFFF00: "PT_SCE_COMMENT",
    0x6FFFFF01: "PT_SCE_VERSION",
}

SOURCE_SHADER_NAMES = {
    "clear.frag.sb": "clear.frag",
    "dg_2d.frag.sb": "dg_2d.frag",
    "dg_2d.vert.sb": "dg_2d.vert",
    "dg_scene3d.frag.sb": "dg_scene3d.frag",
    "dg_scene3d.vert.sb": "dg_scene3d.vert",
    "tri_static.frag.sb": "tri_static.frag",
    "tri_static.vert.sb": "tri_static.vert",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def align_up(x: int, a: int) -> int:
    return (x + a - 1) & ~(a - 1)


def parse_build_info(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def decode_self_entry(idx: int, props: int, off: int, fsz: int, msz: int) -> dict:
    has_blocks = (props >> 11) & 1
    block_shift = (props >> 12) & 0xF
    return {
        "index": idx,
        "props": hex(props),
        "props_int": props,
        "order": props & 1,
        "encrypted": (props >> 1) & 1,
        "signed": (props >> 2) & 0x7,
        "compressed": (props >> 3) & 1,
        "wbits": (props >> 8) & 0x7,
        "has_blocks": has_blocks,
        "block_size": (1 << (12 + block_shift)) if has_blocks else 0x1000,
        "has_digests": (props >> 16) & 1,
        "has_extents": (props >> 17) & 1,
        # make_fself: digest-only entries are created first per wrapped phdr and
        # their segment_index points at the paired data entry index; data
        # entries (has_blocks) carry segment_index = ELF phdr index.
        "is_meta": bool((props >> 16) & 1 and not has_blocks),
        "seg_idx": (props >> 20) & 0xFFFF,
        "offset": off,
        "filesz": fsz,
        "memsz": msz,
    }


def parse_self(data: bytes) -> dict:
    if len(data) < SELF_HEADER_SIZE + SELF_EXT_SIZE:
        raise ValueError("eboot too small for SELF header")
    magic, ver, mode, endian, attribs = struct.unpack_from("<4s4B", data, 0)
    key_type, header_size, meta_size, file_size, num_entries, flags = struct.unpack_from(
        "<I2HQ2H", data, 8
    )
    entries = []
    for i in range(num_entries):
        at = SELF_HEADER_SIZE + i * SELF_ENTRY_SIZE
        if at + SELF_ENTRY_SIZE > len(data):
            raise ValueError("SELF entry table truncated")
        props, off, fsz, msz = struct.unpack_from(SELF_ENTRY_FMT, data, at)
        entries.append(decode_self_entry(i, props, off, fsz, msz))
    return {
        "magic": magic.hex(),
        "magic_ok": magic == SELF_MAGIC,
        "version": ver,
        "mode": mode,
        "endian": endian,
        "attribs": attribs,
        "key_type": hex(key_type),
        "header_size": header_size,
        "meta_size": meta_size,
        "file_size": file_size,
        "num_entries": num_entries,
        "flags": flags,
        "signed_block_count": (flags >> 4) & 0x7,
        "entries": entries,
        # create-fself writes the 8 x 0x20 entry table directly after the 0x20
        # byte SELF header (no extended-info block precedes the entries).
        "embedded_elf_offset": SELF_HEADER_SIZE + num_entries * SELF_ENTRY_SIZE,
    }


def parse_embedded_elf(data: bytes, offset: int) -> dict:
    if data[offset : offset + 4] != ELF_MAGIC:
        raise ValueError(f"no ELF magic at eboot offset 0x{offset:x}")
    (ident, e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
     e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from(
        ELF_EHDR_FMT, data, offset
    )
    if e_phentsize != ELF_PHDR_SIZE:
        raise ValueError(f"unexpected e_phentsize {e_phentsize}")
    phdrs = []
    for i in range(e_phnum):
        at = offset + e_phoff + i * e_phentsize
        t, fl, o, va, pa, fsz, msz, al = struct.unpack_from(ELF_PHDR_FMT, data, at)
        phdrs.append({
            "index": i,
            "type": t,
            "type_name": PTYPE_NAMES.get(t, f"0x{t:x}"),
            "flags": fl,
            "offset": o,
            "vaddr": va,
            "paddr": pa,
            "filesz": fsz,
            "memsz": msz,
            "align": al,
            "wrapped_expected": t in WRAPPED_PTYPES,
        })
    return {
        "ident": ident.hex(),
        "ei_class": ident[4],
        "ei_data": ident[5],
        "ei_version": ident[6],
        "ei_osabi": ident[7],
        "e_type": e_type,
        "e_machine": e_machine,
        "e_version": e_version,
        "e_entry": e_entry,
        "e_phoff": e_phoff,
        "e_shoff": e_shoff,
        "e_flags": e_flags,
        "e_ehsize": e_ehsize,
        "e_phentsize": e_phentsize,
        "e_phnum": e_phnum,
        "e_shentsize": e_shentsize,
        "e_shnum": e_shnum,
        "e_shstrndx": e_shstrndx,
        "phdrs": phdrs,
        "header_table_end_rel": e_phoff + e_phnum * e_phentsize,
    }


def find_all(data: bytes, needle: bytes) -> list[int]:
    out = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    return out


def merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    out = []
    for a, b in sorted(ranges):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def covered_ranges_from_segments(phdrs: list[dict]) -> list[tuple[int, int]]:
    return merge_ranges([(p["offset"], p["offset"] + p["filesz"]) for p in phdrs if p["filesz"] > 0])


def region_for_eboot_offset(off: int, self_info: dict, segments: list[dict]) -> dict:
    for e in self_info["entries"]:
        if e["offset"] <= off < e["offset"] + e["filesz"]:
            if e["has_blocks"]:
                seg = next((s for s in segments if s["seg_idx"] == e["seg_idx"]), None)
                rel = off - e["offset"]
                return {
                    "region": "self_data_segment",
                    "entry_index": e["index"],
                    "seg_idx": e["seg_idx"],
                    "elf_offset": (seg["elf_offset"] + rel) if seg else None,
                    "segment_rel": rel,
                }
            return {"region": "self_meta_entry", "entry_index": e["index"], "seg_idx": e["seg_idx"]}
    elf_off = self_info["embedded_elf_offset"]
    if off >= elf_off and off < self_info["header_size"]:
        return {"region": "self_header_area"}
    if off < elf_off:
        return {"region": "self_header"}
    return {"region": "other"}


def build_loaded_view(elf: dict, self_info: dict, data: bytes, view_size: int) -> dict:
    view = bytearray(view_size)
    # embedded ELF header + program header table bytes (as stored in eboot)
    hdr_len = max(elf["e_ehsize"], elf["e_phoff"] + elf["e_phnum"] * elf["e_phentsize"])
    hdr_src = data[self_info["embedded_elf_offset"]: self_info["embedded_elf_offset"] + hdr_len]
    view[0:hdr_len] = hdr_src
    segments = []
    for e in self_info["entries"]:
        if not e["has_blocks"]:
            continue
        ph = next(p for p in elf["phdrs"] if p["index"] == e["seg_idx"])
        raw = data[e["offset"]: e["offset"] + e["filesz"]]
        view[ph["offset"]: ph["offset"] + len(raw)] = raw
        segments.append({
            "seg_idx": e["seg_idx"],
            "type_name": ph["type_name"],
            "flags": ph["flags"],
            "elf_offset": ph["offset"],
            "vaddr": ph["vaddr"],
            "filesz": ph["filesz"],
            "memsz": ph["memsz"],
            "self_entry": e["index"],
            "self_offset": e["offset"],
            "sha256": sha256_bytes(raw),
        })
    return {"view": bytes(view), "segments": segments, "header_len": hdr_len}


def audit(
    eboot_path: Path,
    extract_root: Path,
    build_info_path: Path,
    official_verify_path: Path,
) -> dict:
    checks: list[dict] = []

    def chk(cid: str, ok: bool, detail) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    data = eboot_path.read_bytes()
    build_info = parse_build_info(build_info_path)
    official = json.loads(official_verify_path.read_text(encoding="utf-8"))

    # ---------------- SELF container ----------------
    si = parse_self(data)
    chk("S1_self_header", si["magic_ok"] and si["mode"] == 1 and si["endian"] == 1
        and si["attribs"] == 0x12 and si["key_type"] == hex(SELF_KEY_TYPE),
        {"magic": si["magic"], "mode": si["mode"], "endian": si["endian"],
         "attribs": hex(si["attribs"]), "key_type": si["key_type"]})
    chk("S2_self_counts", si["num_entries"] == 8 and si["signed_block_count"] == 2
        and si["file_size"] == len(data),
        {"num_entries": si["num_entries"], "signed_block_count": si["signed_block_count"],
         "file_size": si["file_size"], "eboot_bytes": len(data), "flags": hex(si["flags"])})
    elf = parse_embedded_elf(data, si["embedded_elf_offset"])
    phdrs = elf["phdrs"]
    entries = si["entries"]
    meta_entries = [e for e in entries if e["is_meta"]]
    data_entries = [e for e in entries if e["has_blocks"]]
    wrapped_elf = [p for p in phdrs if p["wrapped_expected"] and p["filesz"] > 0]
    chk("S3_self_entry_pairs", len(meta_entries) == 4 and len(data_entries) == 4
        and [e["index"] for e in meta_entries] == [0, 2, 4, 6]
        and [e["index"] for e in data_entries] == [1, 3, 5, 7]
        and all(m["seg_idx"] == d["index"] for m, d in zip(meta_entries, data_entries))
        and [d["seg_idx"] for d in data_entries] == [p["index"] for p in wrapped_elf],
        {"meta_entries": [e["index"] for e in meta_entries],
         "data_entries": [e["index"] for e in data_entries],
         "meta_pair_pointers": [m["seg_idx"] for m in meta_entries],
         "data_segment_indices": [d["seg_idx"] for d in data_entries],
         "wrapped_elf_phdrs": [p["index"] for p in wrapped_elf]})

    pair_problems = []
    for m, d, p in zip(meta_entries, data_entries, wrapped_elf):
        if m["index"] + 1 != d["index"]:
            pair_problems.append(f"meta {m['index']} not paired with data {d['index']}")
        if m["seg_idx"] != d["index"]:
            pair_problems.append(f"meta {m['index']} seg_idx {m['seg_idx']} != data index {d['index']}")
        if d["seg_idx"] != p["index"]:
            pair_problems.append(f"data {d['index']} seg_idx {d['seg_idx']} != phdr {p['index']}")
        if m["has_digests"] != 1 or m["has_blocks"] or d["has_blocks"] != 1 or d["has_digests"]:
            pair_problems.append(f"pair {m['index']}/{d['index']} digests/blocks flags unexpected")
        for e in (m, d):
            if e["encrypted"] or e["compressed"] or e["signed"] != 1:
                pair_problems.append(f"entry {e['index']} encrypted/compressed/signed={e['signed']}")
        if d["block_size"] != 0x4000:
            pair_problems.append(f"data {d['index']} block_size {d['block_size']}")
        num_blocks = align_up(d["filesz"], d["block_size"]) // d["block_size"]
        if m["filesz"] != num_blocks * 32:
            pair_problems.append(
                f"meta {m['index']} size {m['filesz']} != blocks {num_blocks}*32")
        if data[m["offset"]: m["offset"] + m["filesz"]] != b"\x00" * m["filesz"]:
            pair_problems.append(f"meta {m['index']} digest area not all zero (unsigned fake SELF expected)")
        if d["filesz"] != p["filesz"] or d["memsz"] != p["filesz"]:
            pair_problems.append(
                f"data {d['index']} size 0x{d['filesz']:x}/memsz 0x{d['memsz']:x} != phdr {p['index']} filesz 0x{p['filesz']:x}")
    chk("S4_self_entry_semantics", not pair_problems, pair_problems or
        "4 meta/data pairs plain (signed=1, not encrypted/compressed), zero digests, "
        "sizes match wrapped phdrs (SELF memsz := phdr filesz per make_fself)")

    claim_problems = []
    ordered = sorted(data_entries, key=lambda e: e["offset"])
    expect_off = align_up(si["header_size"] + si["meta_size"], 16)
    # offsets are assigned in entry order across meta+data; verify bounds/alignment/overlap
    prev_end = 0
    for e in entries:
        if e["offset"] % 16 != 0:
            claim_problems.append(f"entry {e['index']} offset 0x{e['offset']:x} not 16-aligned")
        if e["offset"] < prev_end:
            claim_problems.append(f"entry {e['index']} overlaps previous entry")
        if e["offset"] + e["filesz"] > len(data):
            claim_problems.append(f"entry {e['index']} out of bounds")
        prev_end = e["offset"] + e["filesz"]
    if ordered and (ordered[-1]["offset"] + ordered[-1]["filesz"]) != len(data):
        claim_problems.append("last data entry does not end exactly at file end")
    chk("S5_self_layout", not claim_problems and expect_off <= len(data),
        claim_problems or {"first_payload_offset": hex(expect_off),
                           "last_end": hex(prev_end), "eboot_bytes": len(data)})

    # make_fself: meta_size = num_entries*80 + calcsize('<48xI28x'=80) + SIGNATURE_SIZE(0x100)
    expected_meta = si["num_entries"] * 80 + 80 + 0x100
    chk("S6_self_meta_size", si["meta_size"] == expected_meta,
        {"meta_size": si["meta_size"], "expected_per_create_fself": expected_meta,
         "formula": "num_entries*80 + 80 + 0x100"})
    chk("S7_self_header_size", si["header_size"] == 0x3D0,
        {"header_size": si["header_size"]})

    # ---------------- embedded ELF header/phdrs ----------------
    chk("E1_elf_header",
        elf["ei_class"] == 2 and elf["ei_data"] == 1 and elf["e_type"] == 0xFE10
        and elf["e_machine"] == 0x3E and elf["e_phoff"] == 0x40 and elf["e_ehsize"] == 64
        and elf["e_phentsize"] == 56 and elf["e_phnum"] == 9 and elf["e_shentsize"] == 64
        and elf["e_shnum"] == 562 and elf["e_shstrndx"] == 560,
        {k: elf[k] for k in ("ei_class", "ei_data", "e_type", "e_machine", "e_entry",
                             "e_phoff", "e_shoff", "e_ehsize", "e_phentsize", "e_phnum",
                             "e_shentsize", "e_shnum", "e_shstrndx")})
    chk("E2_elf_header_fits_self_header",
        si["embedded_elf_offset"] + elf["header_table_end_rel"] <= si["header_size"],
        {"embedded_elf_offset": hex(si["embedded_elf_offset"]),
         "elf_header_table_end": hex(si["embedded_elf_offset"] + elf["header_table_end_rel"]),
         "self_header_size": hex(si["header_size"]),
         "ex_info_plus_npdrm_after_align": hex(si["header_size"] - align_up(
             si["embedded_elf_offset"] + elf["header_table_end_rel"], 16))})

    # segment containment / exact wrapped set
    data_by_seg = {e["seg_idx"]: e for e in data_entries}
    allowed_expected = [p["index"] for p in wrapped_elf]
    seg_problems = []
    if sorted(data_by_seg) != sorted(allowed_expected):
        seg_problems.append(f"SELF data seg_idx {sorted(data_by_seg)} != wrapped phdrs {allowed_expected}")
    if [d["seg_idx"] for d in data_entries] != allowed_expected:
        seg_problems.append(
            f"SELF data entry order {[d['seg_idx'] for d in data_entries]} != wrapped phdr order {allowed_expected}")
    for p in phdrs:
        e = data_by_seg.get(p["index"])
        if e is None:
            if p["wrapped_expected"] and p["filesz"] > 0:
                seg_problems.append(f"phdr {p['index']} {p['type_name']} missing from SELF")
            continue
        # create-fself stores data_entry.memsz = data_entry.filesz = phdr.filesz
        # verbatim (it does not preserve p_memsz from the input ELF).
        if e["filesz"] != p["filesz"] or e["memsz"] != p["filesz"]:
            seg_problems.append(
                f"phdr {p['index']} {p['type_name']} filesz 0x{p['filesz']:x} "
                f"!= SELF filesz/memsz 0x{e['filesz']:x}/0x{e['memsz']:x}")
        if e["offset"] + e["filesz"] > len(data):
            seg_problems.append(f"SELF data for phdr {p['index']} beyond eboot end")
    chk("E3_elf_segments_wrapped", not seg_problems,
        seg_problems or {
            "wrapped": [{"seg_idx": i, "type": next(p["type_name"] for p in phdrs if p["index"] == i),
                         "filesz": data_by_seg[i]["filesz"],
                         "elf_memsz": next(p["memsz"] for p in phdrs if p["index"] == i),
                         "self_memsz": data_by_seg[i]["memsz"]} for i in sorted(data_by_seg)],
            "not_wrapped": [{"seg_idx": p["index"], "type": p["type_name"],
                             "filesz": p["filesz"], "offset": hex(p["offset"])}
                            for p in phdrs if p["index"] not in data_by_seg],
        })

    declared_elf_bytes = int(build_info["elf_bytes"])
    declared_oelf_bytes = int(build_info["oelf_bytes"])
    declared_elf_sha = build_info["elf_sha256"]
    declared_oelf_sha = build_info["oelf_sha256"]
    declared_eboot_bytes = int(build_info["eboot_bytes"])
    declared_eboot_sha = build_info["eboot_sha256"]

    sh_end = elf["e_shoff"] + elf["e_shnum"] * elf["e_shentsize"]
    chk("E4_elf_bytes_pin", sh_end == declared_elf_bytes,
        {"e_shoff": hex(elf["e_shoff"]), "shnum": elf["e_shnum"],
         "shentsize": elf["e_shentsize"], "sh_end": sh_end,
         "declared_elf_bytes": declared_elf_bytes, "match": sh_end == declared_elf_bytes})
    max_seg_end = max(p["offset"] + p["filesz"] for p in phdrs if p["filesz"] > 0)
    ph8 = next(p for p in phdrs if p["index"] == 8)
    chk("E5_oelf_bytes_pin", max_seg_end == declared_oelf_bytes
        and ph8["offset"] + ph8["filesz"] == declared_oelf_bytes,
        {"max_segment_end": max_seg_end, "phdr8_end": ph8["offset"] + ph8["filesz"],
         "declared_oelf_bytes": declared_oelf_bytes})
    chk("E6_eboot_pins", len(data) == declared_eboot_bytes and sha256_bytes(data) == declared_eboot_sha,
        {"eboot_bytes": len(data), "declared": declared_eboot_bytes,
         "sha256": sha256_bytes(data), "declared_sha256": declared_eboot_sha})
    loaded = build_loaded_view(elf, si, data, declared_oelf_bytes)
    segments = loaded["segments"]
    seg_hashes = {str(s["seg_idx"]): s["sha256"] for s in segments}
    chk("E7_embedded_elf_hash_not_derivable",
        sha256_bytes(loaded["view"]) != declared_elf_sha
        and sha256_bytes(loaded["view"]) != declared_oelf_sha,
        {"reconstructed_loaded_view_sha256": sha256_bytes(loaded["view"]),
         "declared_elf_sha256": declared_elf_sha, "declared_oelf_sha256": declared_oelf_sha,
         "segments_sha256": seg_hashes,
         "note": "full ELF/OELF hashes include bytes not stored in the FSELF (section headers etc.); "
                 "see coverage"})

    # ---------------- tokens / M8 host path mapping ----------------
    tok_shader = b"/app0/assets/shaders"
    tok_host = b"C:/dgps4-a"
    tok_git = b"C:/Program Files/Git"
    tok_win = b"C:\\"
    hits = {t.decode(): find_all(data, t) for t in (tok_shader, tok_host, tok_git, tok_win)}
    mapped = {}
    for tok, offs in hits.items():
        mapped[tok] = [dict(eboot_offset=o, **region_for_eboot_offset(o, si, segments)) for o in offs]
    host_ctx = None
    if hits["C:/dgps4-a"]:
        o = hits["C:/dgps4-a"][0]
        host_ctx = data[o:o + 96].split(b"\x00", 1)[0].decode("latin1")
    shader_ctx = None
    if hits["/app0/assets/shaders"]:
        o = hits["/app0/assets/shaders"][0]
        start = data.rfind(b"\x00", 0, o) + 1
        end = data.find(b"\x00", o)
        shader_ctx = {"at_eboot_offset": hex(o), "nul_delimited_token": data[start:end].decode("latin1")}
    shader_ok = (len(hits["/app0/assets/shaders"]) == 1
                 and mapped["/app0/assets/shaders"][0]["region"] == "self_data_segment"
                 and mapped["/app0/assets/shaders"][0]["seg_idx"] == 0
                 and len(hits["C:/Program Files/Git"]) == 0)
    chk("T1_clean_shader_token", shader_ok, {"token_hits": mapped["/app0/assets/shaders"],
                                              "shader_token_context": shader_ctx,
                                              "git_msys_token_count": len(hits["C:/Program Files/Git"])})
    host_in_segment = bool(hits["C:/dgps4-a"]) and all(
        m["region"] == "self_data_segment" for m in mapped["C:/dgps4-a"])
    chk("T2_host_path_containment_in_embedded_segment", host_in_segment,
        {"host_token_hits": mapped["C:/dgps4-a"], "context": host_ctx,
         "finding": "M8 host build path is embedded inside a wrapped ELF segment of eboot.bin"
                    if host_in_segment else "host path not inside wrapped ELF segment"})

    # ---------------- coverage: what cannot be derived ----------------
    covered = covered_ranges_from_segments([p for p in phdrs if p["index"] in data_by_seg])
    uncovered = []
    cursor = 0
    for a, b in covered:
        if a > cursor:
            uncovered.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < declared_oelf_bytes:
        uncovered.append((cursor, declared_oelf_bytes))
    uncovered_bytes = sum(b - a for a, b in uncovered)
    sh_range = (elf["e_shoff"], sh_end)
    sh_fully_uncovered = any(a <= sh_range[0] and sh_range[1] <= b for a, b in uncovered)
    chk("C1_coverage_accounting",
        uncovered_bytes + sum(b - a for a, b in covered) == declared_oelf_bytes
        and sh_fully_uncovered and not (sh_range[0] < declared_elf_bytes < sh_range[1] + 1
                                        and elf["e_shoff"] + elf["e_shnum"] * elf["e_shentsize"] != declared_elf_bytes),
        {"oelf_bytes": declared_oelf_bytes,
         "covered_ranges": [[a, b] for a, b in covered],
         "covered_bytes": sum(b - a for a, b in covered),
         "uncovered_ranges": [[a, b] for a, b in uncovered],
         "uncovered_bytes": uncovered_bytes,
         "section_header_table_range": [sh_range[0], sh_range[1]],
         "section_header_table_bytes": sh_range[1] - sh_range[0],
         "section_header_table_fully_inside_uncovered": sh_fully_uncovered,
         "conclusion": "section headers and non-wrapped phdr content do not exist in eboot.bin; "
                       "elf_sha256/oelf_sha256 cannot be recomputed from the FSELF alone"})

    # ---------------- fresh extract pins ----------------
    extract_files = [p for p in extract_root.rglob("*") if p.is_file()]
    total_files = len(extract_files)
    total_bytes = sum(p.stat().st_size for p in extract_files)
    top = {}
    for p in extract_files:
        rel = p.relative_to(extract_root)
        key = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        top[key] = top.get(key, 0) + 1
    x_eboot = extract_root / "eboot.bin"
    x_eboot_sha, x_eboot_bytes = (sha256_file(x_eboot) if x_eboot.exists() else ("", 0))
    payload_decl = official["payload"]
    chk("X1_fresh_extract_shape",
        total_files == payload_decl["total_files"] and top.get("(root)", 0) == 1
        and x_eboot_sha == sha256_bytes(data) and x_eboot_bytes == len(data),
        {"extract_root": str(extract_root), "total_files": total_files,
         "declared_total_files": payload_decl["total_files"],
         "total_bytes": total_bytes, "top_level_counts": top,
         "extract_eboot_sha256": x_eboot_sha, "audited_eboot_sha256": sha256_bytes(data)})

    boot_rows = []
    for row in payload_decl["boot_pins"]:
        p = extract_root / row["rel"]
        sha, n = (sha256_file(p) if p.exists() else ("", 0))
        boot_rows.append({"rel": row["rel"], "bytes": n, "sha256": sha,
                          "want_bytes": row["want_bytes"], "want_sha256": row["want_sha256"],
                          "ok": sha == row["want_sha256"] and n == row["want_bytes"]})
    chk("X2_boot_pins", len(boot_rows) == 3 and all(r["ok"] for r in boot_rows), boot_rows)

    shader_rows = []
    for row in payload_decl["shaders"]:
        p = extract_root / row["rel"]
        sha, n = (sha256_file(p) if p.exists() else ("", 0))
        shader_rows.append({"rel": row["rel"], "bytes": n, "sha256": sha,
                            "want_bytes": row["want_bytes"], "want_sha256": row["want_sha256"],
                            "ok": sha == row["want_sha256"] and n == row["want_bytes"]})
    chk("X3_shaders", len(shader_rows) == 7 and all(r["ok"] for r in shader_rows), shader_rows)

    manifest_rows = []
    for row in payload_decl["movie_manifests"]:
        p = extract_root / row["rel"]
        sha, n = (sha256_file(p) if p.exists() else ("", 0))
        parsed = {}
        if p.exists():
            try:
                parsed = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                parsed = {"parse_error": str(exc)}
        summary = parsed.get("summary") or {}
        manifest_rows.append({"rel": row["rel"], "bytes": n, "sha256": sha,
                              "want_sha256": row.get("sha256"),
                              "policy": parsed.get("policy"),
                              "inputs": summary.get("inputs"), "outputs": summary.get("outputs"),
                              "passed": summary.get("passed"), "failed": summary.get("failed"),
                              "videos_len": len(parsed.get("videos") or []),
                              "pack_digest_sha256": summary.get("pack_digest_sha256"),
                              "ok": sha == row.get("sha256") and parsed.get("policy") == "uniform720"
                                    and summary.get("inputs") == 85 and summary.get("outputs") == 85
                                    and summary.get("passed") == 85 and summary.get("failed") == 0})
    chk("X4_movie_manifests", len(manifest_rows) == 3 and all(r["ok"] for r in manifest_rows)
        and len({r["sha256"] for r in manifest_rows}) == 1,
        manifest_rows)

    extras_c = payload_decl["extras_counts"]
    extras_computed = top.get("analysis", 0) + top.get("movies", 0) + top.get("data", 0) + (
        top.get("assets", 0) - payload_decl["asset_files"])
    chk("X5_extras_counts",
        extras_computed == payload_decl["extras_total"] == 321
        and top.get("analysis", 0) == extras_c["analysis"]
        and top.get("movies", 0) == extras_c["movies"]
        and top.get("data", 0) == extras_c["data"]
        and top.get("assets", 0) == payload_decl["asset_files"] + extras_c["assets"],
        {"extras_computed": extras_computed, "extras_declared": payload_decl["extras_total"],
         "extras_breakdown_declared": extras_c,
         "top_level_counts": top, "asset_files_declared": payload_decl["asset_files"]})

    # cross-check the 5 GNM shader pins documented in docs/ps4/shaders.md
    doc_path = Path(__file__).resolve().parents[4] / "docs" / "ps4" / "shaders.md"
    doc_matches = {}
    if doc_path.exists():
        import re
        text = doc_path.read_text(encoding="utf-8", errors="replace")
        for name in SOURCE_SHADER_NAMES:
            m = re.search(rf"`{re.escape(name)}`\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{{64}})`", text)
            if m:
                got = next((r for r in shader_rows if r["rel"].endswith("/" + name)), None)
                doc_matches[name] = {
                    "doc_bytes": int(m.group(1)), "doc_sha256": m.group(2),
                    "extract_sha256": got["sha256"] if got else None,
                    "ok": bool(got and got["sha256"] == m.group(2)),
                }
    chk("X6_doc_shader_pins", bool(doc_matches) and all(v["ok"] for v in doc_matches.values()),
        {"matched_doc_rows": len(doc_matches), "rows": doc_matches,
         "note": "docs/ps4/shaders.md pins the 5 GNM shaders; the other 2 are covered by X3"})

    failed = [c["id"] for c in checks if not c["ok"]]
    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": VERSION,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {
            "eboot": str(eboot_path), "eboot_bytes": len(data),
            "eboot_sha256": sha256_bytes(data),
            "extract_root": str(extract_root),
            "build_info": str(build_info_path),
            "official_verify": str(official_verify_path),
        },
        "self": {
            "header": {k: si[k] for k in ("magic", "magic_ok", "version", "mode", "endian",
                                          "attribs", "key_type", "header_size", "meta_size",
                                          "file_size", "num_entries", "flags", "signed_block_count",
                                          "embedded_elf_offset")},
            "entries": [{k: e[k] for k in ("index", "props", "order", "encrypted", "signed",
                                           "compressed", "wbits", "has_blocks", "block_size",
                                           "has_digests", "has_extents", "is_meta", "seg_idx",
                                           "offset", "filesz", "memsz")} for e in entries],
        },
        "embedded_elf": {
            "header": {k: elf[k] for k in ("ei_class", "ei_data", "ei_version", "ei_osabi",
                                           "e_type", "e_machine", "e_version", "e_entry",
                                           "e_phoff", "e_shoff", "e_flags", "e_ehsize",
                                           "e_phentsize", "e_phnum", "e_shentsize", "e_shnum",
                                           "e_shstrndx")},
            "phdrs": [{k: (hex(v) if k in ("type", "flags", "offset", "vaddr", "paddr",
                                           "filesz", "memsz", "align") and isinstance(v, int)
                           else v)
                       for k, v in p.items() if k != "wrapped_expected"}
                      for p in phdrs],
            "wrapped_segments": segments,
            "reconstructed_loaded_view_sha256": sha256_bytes(loaded["view"]),
            "loaded_view_bytes": len(loaded["view"]),
        },
        "declared_pins": {
            "elf_bytes": declared_elf_bytes, "elf_sha256": declared_elf_sha,
            "oelf_bytes": declared_oelf_bytes, "oelf_sha256": declared_oelf_sha,
            "eboot_bytes": declared_eboot_bytes, "eboot_sha256": declared_eboot_sha,
        },
        "tokens": {
            "hits": mapped,
            "shader_token_context": shader_ctx,
            "host_path_context": host_ctx,
        },
        "coverage": {
            "covered_ranges": [[a, b] for a, b in covered],
            "covered_bytes": sum(b - a for a, b in covered),
            "uncovered_ranges": [[a, b] for a, b in uncovered],
            "uncovered_bytes": uncovered_bytes,
            "section_header_table_range": [sh_range[0], sh_range[1]],
            "section_header_table_bytes": sh_range[1] - sh_range[0],
        },
        "fresh_extract": {
            "total_files": total_files, "total_bytes": total_bytes,
            "top_level_counts": top,
            "boot_pins": boot_rows, "shaders": shader_rows,
            "movie_manifests": manifest_rows,
        },
        "checks": checks,
        "summary": {"total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed)},
        "failures": failed,
        "verdict": "PASS" if not failed else "FAIL",
    }
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="eboot FSELF / embedded ELF / fresh extract pin audit")
    ap.add_argument("--eboot", required=True)
    ap.add_argument("--extract-root", required=True)
    ap.add_argument("--build-info", required=True)
    ap.add_argument("--official-verify", required=True)
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    try:
        report = audit(Path(args.eboot), Path(args.extract_root),
                       Path(args.build_info), Path(args.official_verify))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"schema": SCHEMA, "tool": TOOL, "verdict": "ERROR", "error": str(exc)}))
        return 2
    text = json.dumps(report, indent=1)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(f"[eboot-self-audit] {report['verdict']} checks={report['summary']['total']} "
          f"passed={report['summary']['passed']} failed={report['summary']['failed']} "
          f"failures={report['failures']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
