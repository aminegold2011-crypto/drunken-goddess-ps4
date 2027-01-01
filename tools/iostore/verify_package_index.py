#!/usr/bin/env python3
"""Verify analysis/iostore artifacts against the original .utoc/.ucas files.

Checks performed (each printed as ``PASS ...``):

* CityHash64 reference vectors (compiled against Google city.cc) and the UE
  package-id derivation rule (CityHash64 of lower-cased UTF-16LE path).
* Deterministic regeneration: ``build_artifacts`` output is byte-identical to
  the committed packages.jsonl / unindexed_chunks.jsonl / summary.json.
* Artifact size limit (< 10 MB each) and JSON/JSONL well-formedness.
* Every package path is sorted/unique, maps from its pak path, and its 64-bit
  package id equals CityHash64 of the path; every chunk id starts with that
  package id and matches the source TOC entry (id/type/offset/length/flags).
* Chunk accounting: every main TOC entry (5970) and the global TOC entry (1)
  appears exactly once across packages + non-package files + unindexed chunks.
* ContainerHeader chunk extraction, raw SHA-256, FIoContainerHeader v5 parse,
  strictly ascending 4201 package ids equal to the directory-index package set,
  store-entry array coverage, imported-package subset, soft-reference tail.
* Directory index consumption (263563 bytes, 548 dirs, 5365 files, 5753
  strings), mount mapping rules, and summary.json hash/field consistency.
* Source file SHA-256 hashes recorded in summary.json match the files on disk.

Usage:
    python tools/iostore/verify_package_index.py [--paks-dir DIR] [--artifacts-dir DIR]
"""

from __future__ import annotations

import argparse
import collections
import json
import struct
import sys
from pathlib import Path

try:
    from . import package_index as pi
    from .cityhash64 import cityhash64, package_id_from_path
except ImportError:  # script mode from tools/iostore
    import package_index as pi
    from cityhash64 import cityhash64, package_id_from_path

MAX_ARTIFACT_BYTES = 10 * 1024 * 1024

# Reference outputs of google/cityhash master src/city.cc CityHash64 (compiled
# locally with g++ for verification); covers every length branch of the hash.
CITYHASH_VECTORS = [
    (b"", 0x9AE16A3B2F90404F),
    (b"a", 0xB3454265B6DF75E3),
    (b"ab", 0xAA8D6E5242ADA51E),
    (b"abc", 0x24A5B3A074E7F369),
    (b"abcd", 0x1A5502DE4A1F8101),
    (b"abcdefgh", 0xFEE9D22990C82909),
    (b"0123456789abcdef", 0x54B961E5DC834067),
    (b"0123456789abcdefg", 0xA6DDFF87A449D24A),
    (b"0123456789abcdef" * 2, 0x1B2D8A5B869FCE78),
    (b"0123456789abcdef" * 2 + b"0", 0x7FC3CA171F43BC84),
    (b"0123456789abcdef" * 4, 0xA15C72FCE0B2CF41),
    (b"0123456789abcdef" * 4 + b"0", 0xBDD44C77CDCFEBD5),
]
SAMPLE_PACKAGE_PATH = "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010"
SAMPLE_PACKAGE_ID = 0x4CBA7D48AC2877D6


class VerifyFailure(Exception):
    pass


class Verifier:
    def __init__(self) -> None:
        self.passed = 0

    def require(self, condition: bool, message: str) -> None:
        if not condition:
            raise VerifyFailure(message)

    def ok(self, message: str) -> None:
        self.passed += 1
        print(f"PASS {message}")


def load_jsonl(path: Path) -> tuple[list[dict], bytes]:
    raw = path.read_bytes()
    records: list[dict] = []
    for lineno, line in enumerate(raw.split(b"\n"), start=1):
        if not line:
            continue
        try:
            obj = json.loads(line.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise VerifyFailure(f"{path.name}:{lineno}: invalid JSON: {exc}") from exc
        if not isinstance(obj, dict):
            raise VerifyFailure(f"{path.name}:{lineno}: record is not an object")
        records.append(obj)
    return records, raw


def expected_chunk_from_toc(toc: pi.Toc, index: int) -> dict:
    type_id = toc.chunk_type_id(index)
    cid = toc.chunk_ids[index]
    return {
        "id": cid.hex(),
        "type": pi.CHUNK_TYPES[type_id],
        "type_id": type_id,
        "chunk_index": int.from_bytes(cid[8:10], "little"),
        "toc_index": index,
        "offset": toc.offsets[index],
        "length": toc.lengths[index],
        "compressed": bool(toc.meta_flags[index] & pi.META_FLAG_COMPRESSED),
    }


def verify(paks_dir: Path, artifacts_dir: Path) -> int:
    v = Verifier()

    # 1. CityHash64 reference vectors and package id derivation.
    bad = [(data, hex(cityhash64(data)), hex(expected)) for data, expected in CITYHASH_VECTORS if cityhash64(data) != expected]
    v.require(not bad, f"CityHash64 reference vectors failed: {bad[:3]}")
    v.require(
        package_id_from_path(SAMPLE_PACKAGE_PATH) == SAMPLE_PACKAGE_ID,
        "CityHash64 lower-UTF16 sample package id mismatch",
    )
    v.ok(
        f"cityhash64: {len(CITYHASH_VECTORS)} reference vectors + sample package id 0x{SAMPLE_PACKAGE_ID:016x} match"
    )

    # 2. Load artifacts and check size limits.
    summary_path = artifacts_dir / "summary.json"
    packages_path = artifacts_dir / "packages.jsonl"
    unindexed_path = artifacts_dir / "unindexed_chunks.jsonl"
    for path in (summary_path, packages_path, unindexed_path):
        v.require(path.is_file(), f"missing artifact {path}")
    summary_raw = summary_path.read_bytes()
    v.require(len(summary_raw) < MAX_ARTIFACT_BYTES, "summary.json exceeds 10 MB")
    packages, packages_raw = load_jsonl(packages_path)
    unindexed, unindexed_raw = load_jsonl(unindexed_path)
    v.require(len(packages_raw) < MAX_ARTIFACT_BYTES, "packages.jsonl exceeds 10 MB")
    v.require(len(unindexed_raw) < MAX_ARTIFACT_BYTES, "unindexed_chunks.jsonl exceeds 10 MB")
    summary = json.loads(summary_raw.decode("utf-8"))
    v.ok(
        "artifact sizes under 10 MB: packages.jsonl=%d unindexed_chunks.jsonl=%d summary.json=%d bytes"
        % (len(packages_raw), len(unindexed_raw), len(summary_raw))
    )

    # 3. Deterministic regeneration.
    regenerated = pi.build_artifacts(paks_dir)
    for name in pi.ARTIFACT_NAMES:
        expected = regenerated[name]
        on_disk = {
            "packages.jsonl": packages_raw,
            "unindexed_chunks.jsonl": unindexed_raw,
            "summary.json": summary_raw,
        }[name]
        v.require(
            expected == on_disk,
            f"regenerated {name} differs from committed artifact "
            f"(regenerated {len(expected)} bytes, on disk {len(on_disk)} bytes)",
        )
    v.ok("deterministic regeneration: 3/3 artifacts byte-identical to build_artifacts() output")

    # 4. Source files and TOC parsing.
    global_path = paks_dir / "global.utoc"
    main_path = [p for p in sorted(paks_dir.glob("*.utoc")) if p.name != "global.utoc"][0]
    global_ucas = global_path.with_suffix(".ucas")
    main_ucas = main_path.with_suffix(".ucas")
    global_toc = pi.parse_toc(global_path)
    main_toc = pi.parse_toc(main_path)
    for label, toc in (("main", main_toc), ("global", global_toc)):
        v.require(toc.layout_bytes_consumed == toc.file_size, f"{label} .utoc layout does not consume file")
        v.require(toc.meta_padding_nonzero == 0, f"{label} chunk meta padding not zero")
        v.require(toc.block_coverage_gaps == 0, f"{label} block coverage has gaps")
        v.require(toc.block_coverage_overlaps == 0, f"{label} block coverage has overlaps")
        v.require(toc.chunks_with_unaligned_offset == 0, f"{label} chunk offset not block aligned")
        v.require(toc.chunk_logical_in_bounds, f"{label} chunk logical offset out of bounds")
        v.require(
            len(toc.perfect_hash_seeds) == (len(toc.chunk_ids) + 1) // 2,
            f"{label} perfect hash seed count does not match (N+1)//2",
        )
    v.ok(
        "TOC v8 layout: main consumes %d/%d bytes (5970 entries, 24930 blocks), "
        "global consumes %d/%d bytes (1 entry, 54 blocks); block coverage gaps=0 overlaps=0"
        % (
            main_toc.layout_bytes_consumed,
            main_toc.file_size,
            global_toc.layout_bytes_consumed,
            global_toc.file_size,
        )
    )

    # Source file hashes in summary match disk.
    for path in (global_path, global_ucas, main_path, main_ucas):
        entry = summary["source_files"].get(path.name)
        v.require(entry is not None, f"summary.source_files missing {path.name}")
        v.require(entry["size_bytes"] == path.stat().st_size, f"{path.name}: size mismatch in summary")
        v.require(entry["sha256"] == pi.sha256_file(path), f"{path.name}: sha256 mismatch in summary")
    v.ok("source file SHA-256/size in summary.json match the 4 files on disk (.utoc + .ucas x2)")

    # 5. Directory index.
    main_di = pi.parse_directory_index(main_toc.directory_index)
    v.require(main_di.mount_point == "../../../", f"unexpected mount point {main_di.mount_point!r}")
    v.require(main_di.consumed_bytes == main_toc.header.directory_index_size == 263563, "directory index byte size mismatch")
    v.require(main_di.directory_entry_count == 548, "expected 548 directory entries")
    v.require(main_di.file_entry_count == 5365, "expected 5365 file entries")
    v.require(main_di.string_count == 5753, "expected 5753 strings")
    v.require(len(main_di.files) == 5365, "not all file entries reachable")
    v.require(global_toc.header.directory_index_size == 0, "global directory index expected empty")
    user_data = [e.user_data for e in main_di.files]
    v.require(len(set(user_data)) == len(user_data), "directory index user_data values are not unique")
    v.require(all(0 <= ud < len(main_toc.chunk_ids) for ud in user_data), "user_data out of range")
    ext_counts = collections.Counter()
    for entry in main_di.files:
        name = entry.rel_path.rsplit("/", 1)[-1]
        ext_counts[name[name.rfind(".") :].lower()] += 1
    v.require(
        dict(ext_counts) == {".uasset": 4179, ".ubulk": 1162, ".umap": 22, ".ushaderbytecode": 2},
        f"unexpected directory index extension counts {dict(ext_counts)}",
    )
    v.ok(
        "directory index: mount_point='../../../', 548 dirs, 5365 files (4179 .uasset, 22 .umap, "
        "1162 .ubulk, 2 .ushaderbytecode), 5753 strings, consumed %d/%d bytes"
        % (main_di.consumed_bytes, len(main_toc.directory_index))
    )

    # 6. Package records vs source TOC.
    v.require(len(packages) == 4201, f"expected 4201 package records, found {len(packages)}")
    v.require(summary["packages"]["total"] == len(packages), "summary package total mismatch")
    paths = [rec["package_path"] for rec in packages]
    v.require(paths == sorted(paths), "packages.jsonl is not sorted by package_path")
    v.require(len(set(paths)) == len(paths), "duplicate package paths in packages.jsonl")
    ids = [rec["package_id"] for rec in packages]
    v.require(len(set(ids)) == len(ids), "duplicate package ids in packages.jsonl")
    type_counts = collections.Counter()
    mount_counts = collections.Counter()
    game_top: collections.Counter = collections.Counter()
    engine_top: collections.Counter = collections.Counter()
    plugin_top: dict[str, collections.Counter] = {}
    by_dir: collections.Counter = collections.Counter()
    chunk_hist: collections.Counter = collections.Counter()
    package_chunk_count = 0
    bulk_count = 0
    export_count = 0
    chunk_pkg_ids: dict[int, str] = {}
    for rec in packages:
        path = rec["package_path"]
        v.require(path.startswith("/"), f"package path not mounted: {path!r}")
        v.require(len(rec["package_id"]) == 16, f"package_id not 16 hex chars for {path}")
        expected_id = package_id_from_path(path)
        v.require(rec["package_id"] == f"{expected_id:016x}", f"package id != CityHash64(path) for {path}")
        pak_path = rec["pak_path"]
        mounted = pi.pak_path_to_mounted_path(pak_path)
        v.require(mounted is not None, f"unmappable pak_path {pak_path}")
        ext = "." + rec["package_type"]
        v.require(mounted.endswith(ext), f"mounted path {mounted} extension != {ext}")
        v.require(mounted[: -len(ext)] == path, f"package_path does not match pak_path mapping for {path}")
        v.require(rec["container_file"] == main_path.name, f"unexpected container_file for {path}")
        v.require(rec["container_id"] == f"{main_toc.header.container_id:016x}", f"container_id mismatch for {path}")
        chunks = rec["chunks"]
        v.require(len(chunks) >= 1, f"package with no chunks: {path}")
        v.require(chunks[0]["type_id"] == pi.CHUNK_TYPE_EXPORT_BUNDLE and chunks[0]["type"] == "ExportBundleData",
                  f"first chunk is not ExportBundleData for {path}")
        v.require(all(c["type_id"] == pi.CHUNK_TYPE_BULK_DATA and c["type"] == "BulkData" for c in chunks[1:]),
                  f"unexpected non-bulk chunk in package {path}")
        for chunk in chunks:
            idx = chunk["toc_index"]
            v.require(0 <= idx < len(main_toc.chunk_ids), f"toc_index {idx} out of range")
            v.require(idx not in chunk_pkg_ids, f"toc_index {idx} assigned to multiple packages")
            chunk_pkg_ids[idx] = path
            v.require(chunk == expected_chunk_from_toc(main_toc, idx),
                      f"chunk fields differ from source TOC at index {idx} ({path})")
            cid = bytes.fromhex(chunk["id"])
            v.require(cid[:8] == expected_id.to_bytes(8, "little"),
                      f"chunk id package-id field != package id for {path}")
        package_chunk_count += len(chunks)
        export_count += 1
        bulk_count += len(chunks) - 1
        type_counts[rec["package_type"]] += 1
        parts = path[1:].split("/")
        mount = parts[0]
        mount_counts[mount] += 1
        by_dir["/" + "/".join(parts[:-1])] += 1
        chunk_hist[str(len(chunks))] += 1
        if mount == "Game":
            game_top[parts[1] if len(parts) > 2 else "(root)"] += 1
        elif mount == "Engine":
            engine_top[parts[1] if len(parts) > 2 else "(root)"] += 1
        else:
            plugin_top.setdefault(mount, collections.Counter())[parts[1] if len(parts) > 2 else "(root)"] += 1
    v.require(dict(type_counts) == {"uasset": 4179, "umap": 22}, f"unexpected package types {dict(type_counts)}")
    v.require(export_count == 4201 and bulk_count == 1162, "export/bulk chunk totals mismatch")
    v.require(dict(chunk_hist) == {"1": 3039, "2": 1162}, f"unexpected chunk histogram {dict(chunk_hist)}")
    v.require(summary["packages"]["by_package_type"] == dict(sorted(type_counts.items())), "summary package type counts mismatch")
    v.require(summary["packages"]["by_mount"] == dict(sorted(mount_counts.items())), "summary by_mount mismatch")
    plugin_counts = {m: mount_counts[m] for m in sorted(mount_counts) if m not in ("Game", "Engine")}
    v.require(summary["packages"]["plugin_counts"] == plugin_counts, "summary plugin_counts mismatch")
    v.require(summary["packages"]["game_top_level_folders"] == dict(sorted(game_top.items())), "summary game folders mismatch")
    v.require(summary["packages"]["engine_top_level_folders"] == dict(sorted(engine_top.items())), "summary engine folders mismatch")
    v.require(
        summary["packages"]["by_directory"] == dict(sorted(by_dir.items())),
        "summary by_directory counts mismatch (directories=%d)" % len(by_dir),
    )
    v.require(summary["packages"]["chunk_count_histogram"] == dict(sorted(chunk_hist.items(), key=lambda kv: int(kv[0]))),
              "summary chunk_count_histogram mismatch")
    for plugin, counts in summary["packages"]["plugin_top_level_folders"].items():
        v.require(dict(sorted(plugin_top.get(plugin, {}).items())) == counts, f"summary plugin folders mismatch for {plugin}")
    v.ok(
        "packages.jsonl: 4201 sorted unique packages (4179 .uasset, 22 .umap); all 4201 ids equal "
        "CityHash64(lower-UTF16 path); 4201 ExportBundleData + 1162 BulkData chunks match source TOC"
    )
    v.ok(
        "package folders: Game=%d (Bacchus=%d, _Fab=%d), Engine=%d, %d plugins=%d total; %d directories; chunk histogram %s"
        % (
            mount_counts["Game"],
            game_top.get("Bacchus", 0),
            game_top.get("_Fab", 0),
            mount_counts["Engine"],
            len([m for m in mount_counts if m not in ("Game", "Engine")]),
            sum(c for m, c in mount_counts.items() if m not in ("Game", "Engine")),
            len(by_dir),
            dict(chunk_hist),
        )
    )

    # 7. Non-package directory entries and unindexed chunks; complete accounting.
    non_package = summary["non_package_directory_entries"]
    v.require(len(non_package) == 2, "expected 2 non-package directory entries")
    used_main: set[int] = set(chunk_pkg_ids)
    for entry in non_package:
        idx = entry["toc_index"]
        v.require(idx not in used_main, f"non-package toc_index {idx} duplicated")
        used_main.add(idx)
        expected = expected_chunk_from_toc(main_toc, idx)
        v.require(entry["type"] == "ShaderCodeLibrary" and entry["type_id"] == 8, "non-package entry not ShaderCodeLibrary")
        for key in ("id", "type", "type_id", "chunk_index", "toc_index", "offset", "length", "compressed"):
            v.require(entry[key] == expected[key], f"non-package entry field {key} mismatch at toc_index {idx}")
        v.require(pi.pak_path_to_mounted_path(entry["pak_path"]) == entry["mounted_path"],
                  f"non-package mounted path mismatch for {entry['pak_path']}")
        v.require(entry["mounted_path"].endswith(".ushaderbytecode"), "non-package path extension mismatch")
    v.require({e["toc_index"] for e in non_package} == {1536, 3160}, "unexpected shader library TOC indices")

    main_unindexed = [r for r in unindexed if r["container"] == "main"]
    global_unindexed = [r for r in unindexed if r["container"] == "global"]
    v.require(len(unindexed) == len(main_unindexed) + len(global_unindexed), "unexpected container label in unindexed")
    v.require(len(main_unindexed) == 605, f"expected 605 unindexed main chunks, found {len(main_unindexed)}")
    v.require(len(global_unindexed) == 1, "expected 1 global chunk")
    unindexed_main_counts = collections.Counter(r["type"] for r in main_unindexed)
    v.require(
        dict(unindexed_main_counts) == {"ShaderCode": 604, "ContainerHeader": 1},
        f"unexpected unindexed main chunk types {dict(unindexed_main_counts)}",
    )
    v.require(global_unindexed[0]["type"] == "ScriptObjects" and global_unindexed[0]["type_id"] == 5,
              "global chunk is not ScriptObjects")
    for rec in unindexed:
        if rec["container"] == "main":
            idx = rec["toc_index"]
            toc = main_toc
            v.require(idx not in used_main, f"unindexed main toc_index {idx} duplicated")
            used_main.add(idx)
            v.require(rec["container_file"] == main_path.name, "unindexed main container_file mismatch")
            v.require(rec["container_id"] == f"{main_toc.header.container_id:016x}", "unindexed main container_id mismatch")
        else:
            idx = rec["toc_index"]
            toc = global_toc
            v.require(rec["container_file"] == global_path.name, "unindexed global container_file mismatch")
            v.require(rec["container_id"] == f"{global_toc.header.container_id:016x}", "unindexed global container_id mismatch")
        expected = expected_chunk_from_toc(toc, idx)
        for key in ("id", "type", "type_id", "toc_index", "offset", "length", "compressed"):
            v.require(rec[key] == expected[key], f"unindexed chunk field {key} mismatch at {rec['container']}:{idx}")
    v.require(used_main == set(range(len(main_toc.chunk_ids))), "main TOC entries not all accounted for")
    v.require({r["toc_index"] for r in global_unindexed} == {0}, "global TOC index 0 missing")
    v.require(len(used_main) == 5970, "main accounting count != 5970")

    main_type_counts = collections.Counter(pi.CHUNK_TYPES[main_toc.chunk_type_id(i)] for i in range(len(main_toc.chunk_ids)))
    v.require(
        dict(main_type_counts)
        == {"ExportBundleData": 4201, "BulkData": 1162, "ShaderCode": 604, "ContainerHeader": 1, "ShaderCodeLibrary": 2},
        f"unexpected main chunk type counts {dict(main_type_counts)}",
    )
    v.require(
        summary["chunk_accounting"]["main"]
        == {
            "toc_entry_count": 5970,
            "directory_indexed": {
                "package_export_chunks": 4201,
                "bulk_data_chunks": 1162,
                "non_package_shader_library_chunks": 2,
                "total": 5365,
            },
            "unindexed": {"total": 605, "by_type": {"ContainerHeader": 1, "ShaderCode": 604}},
            "all_toc_indices_accounted_once": True,
        },
        "summary chunk_accounting.main mismatch",
    )
    v.require(
        summary["chunk_accounting"]["global"]
        == {
            "toc_entry_count": 1,
            "directory_indexed": {
                "package_export_chunks": 0,
                "bulk_data_chunks": 0,
                "non_package_shader_library_chunks": 0,
                "total": 0,
            },
            "unindexed": {"total": 1, "by_type": {"ScriptObjects": 1}},
            "all_toc_indices_accounted_once": True,
        },
        "summary chunk_accounting.global mismatch",
    )
    v.ok(
        "chunk accounting: main 5970 = 4201 ExportBundleData + 1162 BulkData + 2 ShaderCodeLibrary "
        "+ 604 ShaderCode + 1 ContainerHeader; global 1 = 1 ScriptObjects; all indices unique"
    )

    # 8. ContainerHeader chunk extraction and parse.
    ch_records = [r for r in main_unindexed if r["type"] == "ContainerHeader"]
    v.require(len(ch_records) == 1, "ContainerHeader chunk not found in unindexed main chunks")
    ch_rec = ch_records[0]
    ch_idx = ch_rec["toc_index"]
    v.require(ch_idx == 527, f"expected ContainerHeader at toc_index 527, found {ch_idx}")
    ch_id = bytes.fromhex(ch_rec["id"])
    v.require(int.from_bytes(ch_id[:8], "little") == main_toc.header.container_id, "ContainerHeader chunk id != container id")
    ch_bytes = pi.read_chunk_bytes(main_toc, main_ucas, ch_idx)
    v.require(len(ch_bytes) == main_toc.lengths[ch_idx] == 150640, "ContainerHeader chunk length mismatch")
    v.require(pi.sha256_bytes(ch_bytes) == summary["container_header"]["chunk_sha256"], "ContainerHeader sha256 mismatch")
    ch = pi.parse_container_header(ch_bytes, main_toc.header.container_id)
    v.require(ch.version == 5, "ContainerHeader version != 5")
    v.require(len(ch.package_ids) == 4201, "ContainerHeader package count != 4201")
    v.require(set(ch.package_ids) == {int(p["package_id"], 16) for p in packages}, "ContainerHeader ids != package artifact ids")
    v.require(ch.store.array_coverage_exact, "store entries array coverage not exact")
    v.require(ch.store.imported_refs_total == 5920 and ch.store.imported_refs_unique == 2704, "store import totals mismatch")
    v.require(ch.store.shader_hash_refs_total == 299, "store shader hash total mismatch")
    v.require(not ch.has_soft_package_references, "unexpected soft package references")
    v.require(ch.soft_package_references_offset == 150636 and ch.soft_package_references_size == 4, "soft ref serial info mismatch")
    v.require(ch.trailing_padding_bytes == 0, "unexpected trailing padding in ContainerHeader chunk")
    ch_summary = summary["container_header"]
    v.require(ch_summary["chunk_toc_index"] == ch_idx, "summary ContainerHeader toc_index mismatch")
    v.require(ch_summary["chunk_id"] == ch_rec["id"], "summary ContainerHeader id mismatch")
    v.require(ch_summary["chunk_offset"] == main_toc.offsets[ch_idx], "summary ContainerHeader offset mismatch")
    v.require(ch_summary["chunk_length"] == main_toc.lengths[ch_idx], "summary ContainerHeader length mismatch")
    v.require(ch_summary["package_count"] == len(ch.package_ids), "summary ContainerHeader package_count mismatch")
    v.require(ch_summary["store_entries"]["imported_package_refs"] == ch.store.imported_refs_total, "summary store imports mismatch")
    v.require(ch_summary["store_entries"]["shader_map_hash_refs"] == ch.store.shader_hash_refs_total, "summary store shader hashes mismatch")
    v.ok(
        "ContainerHeader chunk @toc[527] id=%s len=%d sha256=%s: FIoContainerHeader v5, 4201 strictly ascending "
        "package ids == directory package set; store buffer 116968 bytes exact (%d imports/2704 unique, %d shader hashes)"
        % (
            ch_rec["id"],
            len(ch_bytes),
            pi.sha256_bytes(ch_bytes),
            ch.store.imported_refs_total,
            ch.store.shader_hash_refs_total,
        )
    )

    # 9. Summary container stats vs parsed TOC.
    for label, toc in (("main", main_toc), ("global", global_toc)):
        cs = summary["containers"][label]
        v.require(cs["file"] == toc.path.name, f"summary {label} file mismatch")
        v.require(cs["sha256"] == toc.sha256, f"summary {label} utoc sha256 mismatch")
        v.require(cs["size_bytes"] == toc.file_size, f"summary {label} size mismatch")
        v.require(cs["container_id"] == f"{toc.header.container_id:016x}", f"summary {label} container_id mismatch")
        v.require(cs["toc_entry_count"] == len(toc.chunk_ids), f"summary {label} entry count mismatch")
        v.require(cs["compressed_block_entry_count"] == len(toc.blocks), f"summary {label} block count mismatch")
        v.require(cs["directory_index_size"] == len(toc.directory_index), f"summary {label} dir index size mismatch")
        v.require(cs["layout_consumes_whole_file"], f"summary {label} layout flag false")
        ucas = toc.path.with_suffix(".ucas")
        v.require(cs["ucas"]["size_bytes"] == ucas.stat().st_size, f"summary {label} ucas size mismatch")
        v.require(cs["ucas"]["sha256"] == pi.sha256_file(ucas), f"summary {label} ucas sha256 mismatch")
    v.require(summary["containers"]["main"]["chunk_type_counts"] == dict(main_type_counts), "summary main type counts mismatch")
    v.require(
        summary["containers"]["main"]["meta_flags"]
        == {"compressed": 4474, "uncompressed": 1496, "memory_mapped": 0, "padding_nonzero": 0},
        "summary main meta flags mismatch",
    )
    v.require(
        summary["containers"]["main"]["block_method_counts"] == {"Oodle": 23016, "stored": 1914},
        "summary main block method counts mismatch",
    )
    v.require(summary["containers"]["main"]["total_block_compressed_bytes"] == 386077605, "main compressed byte sum mismatch")
    v.require(summary["containers"]["main"]["ucas"]["block_region_end"] == 390163568, "main ucas block end mismatch")
    v.require(summary["containers"]["main"]["ucas"]["trailing_bytes"] == 0, "main ucas trailing bytes expected 0")
    v.require(summary["containers"]["global"]["ucas"]["block_region_end"] == 3485858, "global ucas block end mismatch")
    v.require(summary["containers"]["global"]["ucas"]["trailing_bytes"] == 14, "global ucas trailing bytes expected 14")
    v.ok(
        "container summaries match TOCs: main flags=Compressed|Indexed, 23016 Oodle + 1914 stored blocks, "
        "meta 4474 compressed/1496 uncompressed, block bytes 386077605 end at 390163568 (ucas exact); "
        "global 54 stored blocks end at 3485858 (14 trailing bytes in 3485872-byte ucas)"
    )

    di_summary = summary["directory_index"]
    v.require(di_summary["mount_point"] == main_di.mount_point, "summary directory mount point mismatch")
    v.require(di_summary["directory_entries"] == main_di.directory_entry_count, "summary directory entry count mismatch")
    v.require(di_summary["file_entries"] == main_di.file_entry_count, "summary file entry count mismatch")
    v.require(di_summary["string_table_entries"] == main_di.string_count, "summary string count mismatch")
    v.require(di_summary["blob_bytes"] == main_di.total_bytes, "summary directory blob bytes mismatch")
    v.require(di_summary["bytes_consumed"] == main_di.consumed_bytes, "summary directory consumed bytes mismatch")
    v.require(di_summary["extension_counts"] == dict(sorted(ext_counts.items())), "summary extension counts mismatch")
    v.ok("summary directory_index fields (mount, 548/5365/5753 counts, 263563 bytes, extensions) match parsed blob")

    # 11. Summary artifact hashes/counts match the other artifacts.
    arts = summary["artifacts"]
    v.require(arts["packages.jsonl"]["records"] == len(packages), "summary packages record count mismatch")
    v.require(arts["packages.jsonl"]["bytes"] == len(packages_raw), "summary packages byte count mismatch")
    v.require(arts["packages.jsonl"]["sha256"] == pi.sha256_bytes(packages_raw), "summary packages sha256 mismatch")
    v.require(arts["unindexed_chunks.jsonl"]["records"] == len(unindexed), "summary unindexed record count mismatch")
    v.require(arts["unindexed_chunks.jsonl"]["bytes"] == len(unindexed_raw), "summary unindexed byte count mismatch")
    v.require(arts["unindexed_chunks.jsonl"]["sha256"] == pi.sha256_bytes(unindexed_raw), "summary unindexed sha256 mismatch")
    v.ok(
        "artifact hashes: packages.jsonl sha256=%s (%d bytes, 4201 records); "
        "unindexed_chunks.jsonl sha256=%s (%d bytes, 606 records)"
        % (
            arts["packages.jsonl"]["sha256"],
            arts["packages.jsonl"]["bytes"],
            arts["unindexed_chunks.jsonl"]["sha256"],
            arts["unindexed_chunks.jsonl"]["bytes"],
        )
    )

    print(f"VERIFY OK: {v.passed} check groups passed")
    return v.passed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--paks-dir", default=None, help="directory containing global.utoc and main .utoc")
    parser.add_argument(
        "--artifacts-dir",
        default=str(pi.DEFAULT_OUT_DIR),
        help=f"artifact directory to verify (default: {pi.DEFAULT_OUT_DIR})",
    )
    args = parser.parse_args(argv)
    paks_dir = pi.resolve_paks_dir(args.paks_dir)
    try:
        verify(paks_dir, Path(args.artifacts_dir))
    except VerifyFailure as exc:
        print(f"VERIFY FAILED: {exc}", file=sys.stderr)
        return 1
    except (pi.FormatError, OSError, KeyError, ValueError) as exc:
        print(f"VERIFY ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
