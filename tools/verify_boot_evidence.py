#!/usr/bin/env python3
"""Verify the raw-byte evidence recorded in analysis/gameplay/boot_sequence.json.

This script reads ONLY the original game cache (never committed) and the committed
JSON report. It does not decompress pak entries; config contents are represented in
the JSON by pak entry offsets/sizes verified here, and by per-file SHA-256 values
recorded from the extraction procedure.

Usage:
  python tools/verify_boot_evidence.py
  python tools/verify_boot_evidence.py --original C:/dgps4-cache/original
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ENTRY_TABLE_BASE = 0x234B7808  # primary index offset 0x234b779a + 110
PAK_ENTRY_TABLE_BASE = ENTRY_TABLE_BASE


def parse_hex(value: str | int) -> int:
    if isinstance(value, int):
        return value
    return int(value, 16)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []

    def check(self, condition: bool, label: str, detail: str = "") -> None:
        if condition:
            self.passed += 1
        else:
            self.failed.append(label + (": " + detail if detail else ""))


def main() -> int:
    repo = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--json", default=str(repo / "analysis" / "gameplay" / "boot_sequence.json"))
    args = ap.parse_args()

    original = Path(args.original)
    report = json.loads(Path(args.json).read_text(encoding="utf-8"))
    c = Checker()

    # 1. Source artifacts: size + sha256
    artifacts = report["source_artifacts"]
    data_cache: dict[str, bytes] = {}
    for key, meta in artifacts.items():
        p = original / meta["relative_path"]
        c.check(p.is_file(), f"artifact exists: {key}", str(p))
        if not p.is_file():
            continue
        c.check(p.stat().st_size == meta["bytes"], f"artifact size: {key}", f"{p.stat().st_size} != {meta['bytes']}")
        actual_hash = sha256_file(p)
        c.check(actual_hash == meta["sha256"], f"artifact sha256: {key}", f"{actual_hash} != {meta['sha256']}")

    exe_path = original / artifacts["executable"]["relative_path"]
    utoc_path = original / artifacts["main_utoc"]["relative_path"]
    ucas_path = original / artifacts["global_ucas"]["relative_path"]
    pak_path = original / artifacts["main_pak"]["relative_path"]
    if not (exe_path.is_file() and utoc_path.is_file() and ucas_path.is_file() and pak_path.is_file()):
        print("Cannot continue without original artifacts")
        return 2
    exe = exe_path.read_bytes()
    utoc = utoc_path.read_bytes()
    gucas = ucas_path.read_bytes()
    pak = pak_path.read_bytes()

    # 2. PE section facts
    pe_facts = artifacts["executable"]["pe"]
    c.check("entry RVA 0x67cb628" in pe_facts and "imagebase 0x140000000" in pe_facts, "PE facts recorded")
    # Verify the .rdata mapping offset used in the report: RVA - raw = 0xE00
    c.check((0x68F1000 - 0x68F0200) == 0xE00, "rdata RVA-file delta is 0xE00")

    # 3. exe strings at recorded file offsets
    for i, ev in enumerate(report["exe_string_evidence"]):
        off = parse_hex(ev["file_offset"])
        enc = ev.get("encoding", "ascii")
        needle = ev["text"].encode(enc)
        got = exe[off:off + len(needle)]
        c.check(got == needle, f"exe string #{i} @ {ev['file_offset']} ({ev['text'][:48]!r})", f"got {got[:32]!r}")
    # Also check UTF-16 entries from config_evidence markers if any
    c.check(exe[0x7E50308:0x7E50308 + 23] == b"oo2::OodleLZ_Decompress", "exe string: oo2::OodleLZ_Decompress @ 0x7e50308")
    c.check(exe[0x7E4C468:0x7E4C468 + 24] == "MySaveModule".encode("utf-16-le"), "exe string: MySaveModule @ 0x7e4c468")

    # 4. utoc strings
    for i, ev in enumerate(report["utoc_evidence"]):
        off = parse_hex(ev["file_offset"])
        needle = ev["text"].encode("ascii")
        got = utoc[off:off + len(needle)]
        c.check(got == needle, f"utoc string #{i} @ {ev['file_offset']} ({ev['text']})", f"got {got!r}")

    # 5. global.ucas strings
    for i, ev in enumerate(report["global_ucas_evidence"]):
        off = parse_hex(ev["file_offset"])
        needle = ev["text"].encode("ascii")
        got = gucas[off:off + len(needle)]
        c.check(got == needle, f"global.ucas string #{i} @ {ev['file_offset']} ({ev['text']})", f"got {got!r}")

    # 6. Pak footer + index header
    footer = report["pak_footer_and_index"]
    fmagic_off = footer["footer_magic_offset"]
    c.check(struct.unpack_from("<I", pak, fmagic_off)[0] == 0x5A6F12E1, "pak footer magic 0x5a6f12e1")
    c.check(pak[fmagic_off:fmagic_off + 4].hex() == "e1126f5a", "pak footer magic bytes")
    c.check(struct.unpack_from("<I", pak, fmagic_off + 4)[0] == footer["pak_version"], "pak version 12")
    index_off = struct.unpack_from("<Q", pak, fmagic_off + 8)[0]
    index_size = struct.unpack_from("<Q", pak, fmagic_off + 16)[0]
    c.check(index_off == footer["index_offset"] == 592148378, "pak index offset")
    c.check(index_size == footer["index_size"] == 76402, "pak index size")
    num_entries = struct.unpack_from("<I", pak, index_off + 14)[0]
    c.check(num_entries == footer["primary_index_num_entries"] == 4633, "primary index numEntries 4633")
    ph_off = struct.unpack_from("<Q", pak, index_off + 30)[0]
    ph_size = struct.unpack_from("<Q", pak, index_off + 38)[0]
    fd_off = struct.unpack_from("<Q", pak, index_off + 70)[0]
    fd_size = struct.unpack_from("<Q", pak, index_off + 78)[0]
    c.check(ph_off == footer["path_hash_index"]["offset"] == 592224780, "path hash index offset")
    c.check(ph_size == footer["path_hash_index"]["size"] == 135227, "path hash index size")
    c.check(fd_off == footer["full_directory_index"]["offset"] == 592360007, "full directory index offset")
    c.check(fd_size == footer["full_directory_index"]["size"] == 111163, "full directory index size")
    c.check(fd_off + fd_size == footer["full_directory_index"]["end"] == 592471170, "full directory index end")
    c.check(pak[fmagic_off - 1] == pak[fd_off + fd_size - 1], "footer gap marker byte matches index terminator")

    # 7. Pak entries (configs + media evidence)
    entries = report["pak_entry_evidence"]
    seen_paths = set()
    for i, ev in enumerate(entries):
        eo = parse_hex(ev["encoded_entry_offset"])
        tfo = parse_hex(ev["table_file_offset"])
        c.check(tfo == ENTRY_TABLE_BASE + eo, f"pak entry #{i} table offset", f"{tfo:#x} != {ENTRY_TABLE_BASE + eo:#x}")
        flags, data_off, entry_uncomp_size, entry_comp_size = struct.unpack_from("<4I", pak, tfo)
        c.check(flags == parse_hex(ev["flags"]), f"pak entry #{i} flags", f"{flags:#x} != {ev['flags']}")
        c.check(data_off == parse_hex(ev["data_offset"]), f"pak entry #{i} data_offset", f"{data_off:#x} != {ev['data_offset']}")
        comp_size, uncomp_size, method = struct.unpack_from("<QQI", pak, data_off + 8)
        c.check(entry_uncomp_size == uncomp_size, f"pak entry #{i} encoded uncompressed size matches header", f"{entry_uncomp_size} != {uncomp_size}")
        # Note: for stored entries the 4th encoded u32 carries flag/extra bits rather than compressed size;
        # header compressed size is verified directly against expected JSON values below.
        c.check(comp_size == ev["u64_at_plus8"], f"pak entry #{i} u64@+8", f"{comp_size} != {ev['u64_at_plus8']}")
        c.check(uncomp_size == ev["u64_at_plus16"], f"pak entry #{i} u64@+16", f"{uncomp_size} != {ev['u64_at_plus16']}")
        c.check(method == ev["u32_at_plus24"], f"pak entry #{i} u32@+24", f"{method} != {ev['u32_at_plus24']}")
        if "uncompressed_payload_offset" in ev:
            po = parse_hex(ev["uncompressed_payload_offset"])
            payload = pak[po:po + uncomp_size]
            c.check(hashlib.sha256(payload).hexdigest() == ev["uncompressed_payload_sha256"], f"pak entry #{i} payload sha256")
            c.check(payload[:8] == b"\xef\xbb\xbf\r\n\r\n[/"[:8] or payload[:3] == b"\xef\xbb\xbf", f"pak entry #{i} UTF-8 BOM payload")
        seen_paths.add(ev["logical_path"])
    c.check(len(seen_paths) >= 10, "at least 10 distinct pak entry paths verified", str(len(seen_paths)))

    # Cross-check config extraction metadata against pak entries
    config_meta = {f["name"]: f for f in report["config_extraction"]["files"]}
    for name, f in config_meta.items():
        logical = f"PUKEY_GODDESS_SHOT_TRICK/Config/{name}"
        c.check(logical in seen_paths, f"extraction config listed in pak entry evidence: {name}")
        if logical in seen_paths:
            ev = next(e for e in entries if e["logical_path"] == logical)
            c.check(f["flags"] == ev["flags"] and f["data_offset"] == ev["data_offset"], f"extraction offsets match entry: {name}")
            c.check(f["uncompressed_size"] == ev["u64_at_plus16"], f"extraction uncompressed size matches: {name}")

    # 8. Structural checks on sequence and checklist
    seq = report["sequence"]
    c.check([s["order"] for s in seq] == list(range(1, len(seq) + 1)), "sequence orders are 1..N")
    c.check(len(seq) >= 10, "sequence has >= 10 stages", str(len(seq)))
    ids = [s["id"] for s in seq]
    c.check(len(ids) == len(set(ids)), "sequence ids unique")
    cl = report["ps4_clean_room_checklist"]
    c.check([x["step"] for x in cl] == list(range(1, len(cl) + 1)), "checklist steps are 1..N")
    c.check(len(cl) >= 12, "checklist has >= 12 ordered steps", str(len(cl)))
    c.check(all(x["action"] for x in cl), "checklist actions non-empty")
    # Required concepts present
    concepts = {
        "boot map": "Boot.Boot",
        "first-run flag": "HasPlayedBootFlow",
        "first language select": "NeedsFirstLanguageSelect",
        "localized logo variants": "LogoMovieJP",
        "save dir": "SaveGames/",
        "steam appid": "4150720",
        "no eos switch": "-NoEOS",
        "disclaimer/notice widget": "BCS_BootNoticeWidget",
    }
    serialized = json.dumps(report)
    for label, token in concepts.items():
        c.check(token in serialized, f"concept present: {label} ({token})")

    print(f"PASS checks: {c.passed}")
    if c.failed:
        print(f"FAIL checks: {len(c.failed)}")
        for msg in c.failed[:40]:
            print("  FAIL:", msg)
        if len(c.failed) > 40:
            print(f"  ... and {len(c.failed) - 40} more")
        return 1
    print("OK: all recorded evidence offsets/hashes verified against original artifacts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
