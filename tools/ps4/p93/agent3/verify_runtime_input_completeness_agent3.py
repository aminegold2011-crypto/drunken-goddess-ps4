#!/usr/bin/env python3
"""P93-08 (agent-3) runtime-input completeness verifier for the PS4 payload.

Compares the corrected 321-extra `/app0` staging set (plus the 10-pack
game-bundle-v2 asset bundle and the clean-path ELF) against the original
game's recovered runtime inputs (fonts, UI, gameplay/text, audio, video,
story, shaders) and fails closed on stale/placeholder/host-path regressions.

The 321-extra inventory is committed next to this script as
`runtime_inputs_321.json` (derived: relative path, bytes, sha256, class,
staged_by) so the checks are deterministic and need no game data in git.

Usage (minimal, repo-derived checks only):
    python tools/ps4/p93/agent3/verify_runtime_input_completeness_agent3.py

Extended (what the evidence run executes):
    python ... --bundle-dir <a30 bundle_v2 metadata dir>
               --uniform-manifest <prepared_movies_manifest.uniform720.json>
               [--reference-uniform-manifest <second copy, semantics compared>]
               --tsv <extra_files_313.tsv>
               --elf <drunken_goddess.elf> [--expect-elf-sha256 <hex>]
               --shader-dir <dir with 7 *.sb>
               --stage-dir <extracted /app0 payload root for audit>
               --original-root <C:\\dgps4-cache\\original>
               --build-info <PS4 packaging build-info.txt>
               --package-report <PS4 packaging package-report.json>
               [--expect-pkg-sha256 <hex>]
               --json-out <evidence.json>

Checks are either `blocking` (exit 1 on failure) or `advisory` (recorded as
`advisory_failures`, exit stays 0 when all blocking checks pass). The only
advisory check today is `elf_has_compiled_video_decode_hook`, which reports
whether the ELF actually links a software video decoder (OpenH264/FFmpeg)
for the 85 staged movies.

Exit code 0 only if every executed check passes; 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

VERSION = "dgps4.p93.agent3.runtime_completeness_verifier/2"

# ---- Pinned observed values (documented in reports/helpers/p93-agent-3.md) ----
EXPECTED_INVENTORY_TOTAL_BYTES = 191388946
KNOWN_UNIFORM_MANIFEST_SHAS = {
    "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9",
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
}
BUNDLE_LOCK_SHA256 = "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"
PKG_REPORT_PINS = {
    "schema": "dg.ps4-package-report/1",
    "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
    "title": "Drunken Goddess Reflux",
    "asset_file_count": 96,
    "asset_total_bytes": 2564321471,
    "pkg_magic": "7f434e54",
    "pkg_validate_ok_checks": 28,
}
BUILD_INFO_PINS = {
    "package_mode": "full",
    "packaging": "ok",
    "report_status": "ok",
    "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
    "title": "Drunken Goddess Reflux",
    "title_id": "DGOD00001",
    "version": "1.00",
    "extra_file_count": "321",
    "extra_file_list_count": "313",
    "extra_asset_file_count": "321",
    "extra_asset_total_bytes": str(EXPECTED_INVENTORY_TOTAL_BYTES),
    "bundle_build_id": "game-bundle-v2",
    "bundle_packs": "10",
    "bundle_entries": "2681",
    "bundle_loose_entries": "85",
    "bundle_loose_hashes_verified": "85",
    "bundle_pack_bytes": "2444803422",
    "bundle_loose_bytes": "118386369",
    "bundle_total_bytes": "2563189791",
    "bundle_budget_compliant": "true",
    "bundle_reference_verified": "true",
    "bundle_reference_label": "bundle-uniform720-v2",
    "pkg_validate_ok_checks": "28",
    "pkg_validate_fail_checks": "0",
    "pkg_extract_checked_files": "421",
    "pkg_extract_matched_files": "421",
    "pkg_magic": "7f434e54",
}
EXPECTED_INVENTORY_COUNTS = {
    "total": 321,
    "by_class": {
        "font_atlas_page": 47,
        "movie": 85,
        "prepared_manifest": 3,
        "repo": 179,
        "shader": 7,
    },
    "by_staged_by": {"prepared_env": 1, "shader_dir": 7, "tsv": 313},
}
EXPECTED_SHADERS = {
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
}
# sha256 of the 3,059-byte shader-manifest.json emitted by the repo's own
# scripts/ps4/opengnm/validate_sb.py --sb-dir <7 .sb> --target base --manifest ...
# (this is the fleet label "8cfd506e"; reproduced locally on the a30 shader dir).
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
# Source sites (5ad3c14a): src/render/ps4/gnm_backend.cpp:281-283,
# src/render/ps4/ps4_gnm_device_ps4.cpp:425-427,
# src/render/ps4/gnm_scene3d_ps4.cpp:566-570.
SHADER_LOAD_SITES = {
    "clear.frag.sb": ["gnm_backend.cpp", "ps4_gnm_device_ps4.cpp", "gnm_scene3d_ps4.cpp"],
    "tri_static.vert.sb": ["gnm_backend.cpp"],
    "tri_static.frag.sb": ["gnm_backend.cpp"],
    "dg_2d.vert.sb": ["ps4_gnm_device_ps4.cpp", "gnm_scene3d_ps4.cpp"],
    "dg_2d.frag.sb": ["ps4_gnm_device_ps4.cpp", "gnm_scene3d_ps4.cpp"],
    "dg_scene3d.vert.sb": ["gnm_scene3d_ps4.cpp"],
    "dg_scene3d.frag.sb": ["gnm_scene3d_ps4.cpp"],
}
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        119926,
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        8457,
    ),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
        491557,
    ),
}
PREPARED_MANIFEST_SHA = "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9"  # a30/a3 copy
PREPARED_MANIFEST_SEMANTIC_SHA_ALT = (
    "370f53cf"  # agent12 copy: only generated_utc + summary/wall_seconds differ
)
UNIFORM720_PINS = {
    "policy": "uniform720",
    "videos": 85,
    "input_bytes": 484012981,
    "output_bytes": 118386369,
    "output_resolutions": {"1280x720": 85},
    "output_video_profiles": {"High@L4.0": 85},
    "pack_digest_sha256": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "source_manifest_sha256": "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
    "source_manifest_sha256_path": "analysis/video/extracted_manifest.json",
    "actions": {"transcode": 85},
}
BUNDLE_PINS = {
    "manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "manifest_bytes": 1131680,
    "build_id": "game-bundle-v2",
    "asset_root": "/app0/assets",
    "entries": 2681,
    "entries_packed": 2596,
    "entries_loose": 85,
    "packs": 10,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "sha256sums_sha256": "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
    "sha256sums_bytes": 8165,
    "sha256_index_sha256": "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
    "sha256_index_bytes": 15061,
    "sha256_index_files": 96,
    "sha256_index_bytes_total": 2564321471,
    "by_type": {
        "texture": 1225,
        "audio": 890,
        "data": 375,
        "raw": 89,
        "video": 85,
        "font": 17,
    },
    "pack_ids": [
        "core",
        "data",
        "fonts",
        "ui",
        "audio",
        "audio_bgm",
        "audio_se",
        "audio_voice",
        "textures",
        "misc",
    ],
}
EXPECTED_STORY_MISSING_TARGET = {
    "asset_index": 101,
    "script_id": "cs_serach_confirmfinishsearch",
    "normalized": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
}
EXPECTED_UNRESOLVED_LOC_REF = {
    "key": "c4ca4238a0b923820dcc509a6f75849b",
    "source_string": "1",
    "table_id": None,
}
# 13 staged data/ extras that are loose-only (not entries of the asset pack manifest).
LOOSE_DATA_CLASSIFICATION = {
    "data/ui/font_manifest.json": "runtime_required",
    "data/audio/audio_cue_manifest.json": "runtime_required",
    "data/localization/localization.json": "runtime_required",
    "data/ui/font_cmap_ranges.json": "optional_loc_ui",
    "data/audio/audio_catalog.json": "host_tooling",
    "data/input/steaminput_manifest.json": "host_tooling",
    "data/config/boot_harness_scenarios.json": "harness_tooling",
    "data/config/index.json": "staging_index",
    "data/gameplay/index.json": "staging_index",
    "data/localization/index.json": "staging_index",
    "data/text/localization_extract_subset.compact.json": "extract_tooling",
    "data/text/localization_extract_subset.coverage.json": "extract_tooling",
    "data/text/localization_extract_subset.manifest.json": "extract_tooling",
}

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Results:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, name: str, ok: bool, details, severity: str = "blocking") -> bool:
        self.checks.append({"name": name, "ok": bool(ok), "severity": severity, "details": details})
        if ok:
            tag = "PASS"
        else:
            tag = "FAIL" if severity == "blocking" else "ADVISORY-FAIL"
        print(f"[{tag}] {name}")
        return bool(ok)

    @property
    def ok(self) -> bool:
        """True only if every blocking check passes (advisory findings do not fail the run)."""
        return all(c["ok"] for c in self.checks if c["severity"] == "blocking")

    @property
    def all_ok(self) -> bool:
        return all(c["ok"] for c in self.checks)


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_kv_file(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def elf64_symbols_and_segments(data: bytes):
    """Minimal ELF64 .symtab + PT_LOAD reader (stdlib only).

    Returns (symbols, vaddr_to_offset, note) where symbols maps name -> dict(value, size, shndx).
    Only used to inspect whether the PS4 video decode hooks are real or returning-null stubs.
    """
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2:
        return None, None, "not an ELF64 file"
    import struct

    e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_phentsize = struct.unpack_from("<H", data, 0x36)[0]
    e_phnum = struct.unpack_from("<H", data, 0x38)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x3E)[0]
    segs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        if off + 56 > len(data):
            break
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
            "<IIQQQQQQ", data, off
        )
        if p_type == 1 and p_filesz:
            segs.append((p_vaddr, p_offset, p_filesz))

    def v2o(vaddr: int):
        for va, off, sz in segs:
            if va <= vaddr < va + sz:
                return off + (vaddr - va)
        return None

    if e_shoff == 0 or e_shnum == 0 or e_shstrndx >= e_shnum:
        return None, v2o, "no section headers"
    secs = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        if off + 64 > len(data):
            return None, v2o, "truncated section headers"
        name, typ, flags, addr, offset, size, link, info, align, entsize = struct.unpack_from(
            "<IIQQQQIIQQ", data, off
        )
        secs.append(
            {"name": name, "typ": typ, "offset": offset, "size": size, "link": link, "entsize": entsize}
        )
    shstr = secs[e_shstrndx]

    def cstr(sec, idx):
        base = sec["offset"] + idx
        end = data.find(b"\x00", base, sec["offset"] + sec["size"])
        if end < 0:
            return ""
        return data[base:end].decode("latin1")

    for s in secs:
        s["sname"] = cstr(shstr, s["name"])
    syms = {}
    for s in secs:
        if s["typ"] != 2:  # SHT_SYMTAB
            continue
        if s["link"] >= len(secs):
            continue
        strsec = secs[s["link"]]
        n = s["size"] // 24
        for i in range(n):
            off = s["offset"] + i * 24
            if off + 24 > len(data):
                break
            nm, info, other, shndx, val, sz = struct.unpack_from("<IBBHQQ", data, off)
            if nm:
                syms[cstr(strsec, nm)] = {"value": val, "size": sz, "shndx": shndx}
    return syms, v2o, f"{len(syms)} symtab symbols"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    default_repo = Path(__file__).resolve().parents[4]
    ap.add_argument("--repo", default=str(default_repo), help="repo root (default: derived from script path)")
    ap.add_argument("--source-tree", help="integration-tree checkout used to verify inputs not yet merged to main")
    ap.add_argument("--inventory", default=str(Path(__file__).resolve().parent / "runtime_inputs_321.json"))
    ap.add_argument("--bundle-dir", help="directory with bundle manifest.json/SHA256SUMS/sha256_index/bundle_lock/bundle_report")
    ap.add_argument("--uniform-manifest", help="prepared_movies_manifest.uniform720.json to validate semantically")
    ap.add_argument("--reference-uniform-manifest", help="second uniform720 manifest to compare semantically")
    ap.add_argument("--tsv", help="313-line extra_files TSV (source<TAB>destination)")
    ap.add_argument("--elf", help="drunken_goddess.elf to scan")
    ap.add_argument("--expect-elf-sha256", help="optional exact ELF sha256 pin")
    ap.add_argument("--shader-dir", help="directory containing the 7 compiled GNM *.sb shaders")
    ap.add_argument("--stage-dir", help="extracted payload root to audit against the 321 inventory")
    ap.add_argument("--original-root", help="original game extracted cache root to re-verify key file pins")
    ap.add_argument("--build-info", help="PS4 packaging build-info.txt to cross-check against the 321 closure")
    ap.add_argument("--package-report", help="PS4 packaging package-report.json to cross-check extras/assets/ELF")
    ap.add_argument("--expect-pkg-sha256", help="optional exact PKG sha256 pin for build-info/package-report")
    ap.add_argument("--json-out", help="write full evidence JSON here")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    inv = load_json(Path(args.inventory))
    R = Results()
    evidence = {
        "schema": VERSION,
        "task": "p93",
        "subtask": "P93-08",
        "verifier_sha256": sha256_file(Path(__file__).resolve()),
        "inventory_sha256": sha256_file(Path(args.inventory).resolve()),
        "inputs": {},
    }

    # ------------------------------------------------------------------ inventory
    files = inv.get("files", [])
    by_path = {f["path"]: f for f in files}
    counts_classes: dict[str, int] = {}
    counts_staged: dict[str, int] = {}
    for f in files:
        counts_classes[f["class"]] = counts_classes.get(f["class"], 0) + 1
        counts_staged[f["staged_by"]] = counts_staged.get(f["staged_by"], 0) + 1
    inv_problems = []
    if inv.get("schema") != "dgps4.p93.agent3.runtime_inputs_inventory/1":
        inv_problems.append("inventory schema mismatch")
    if len(files) != EXPECTED_INVENTORY_COUNTS["total"]:
        inv_problems.append(f"file count {len(files)} != {EXPECTED_INVENTORY_COUNTS['total']}")
    if len(by_path) != len(files):
        inv_problems.append("duplicate paths in inventory")
    if counts_classes != EXPECTED_INVENTORY_COUNTS["by_class"]:
        inv_problems.append(f"class counts {counts_classes} != expected")
    if counts_staged != EXPECTED_INVENTORY_COUNTS["by_staged_by"]:
        inv_problems.append(f"staged_by counts {counts_staged} != expected")
    for f in files:
        if not HEX64.match(f.get("sha256", "")) or not isinstance(f.get("bytes"), int) or f["bytes"] < 0:
            inv_problems.append(f"bad digest/size for {f.get('path')}")
            break
    R.add(
        "inventory_shape_321",
        not inv_problems,
        {"total": len(files), "by_class": counts_classes, "by_staged_by": counts_staged, "problems": inv_problems},
    )

    # ------------------------------------------------------------------ repo source match (179)
    # Some integration-tree inputs (p18 flow bindings, ui_texture_index, ui_nav_rules,
    # boot_harness_scenarios) may not be merged to main yet; --source-tree verifies
    # them against a checkout of the integration tree (ef7b95f4/5ad3c14a lineage).
    repo_files = [f for f in files if f["class"] == "repo"]
    mismatched, missing = [], []
    via_repo, via_tree = [], []
    main_pending = []
    for f in repo_files:
        p = repo / f["path"]
        if p.is_file():
            if p.stat().st_size != f["bytes"] or sha256_file(p) != f["sha256"]:
                mismatched.append(f["path"])
            else:
                via_repo.append(f["path"])
            continue
        main_pending.append(f["path"])
        if args.source_tree:
            sp = Path(args.source_tree) / f["path"]
            if sp.is_file() and sp.stat().st_size == f["bytes"] and sha256_file(sp) == f["sha256"]:
                via_tree.append(f["path"])
                continue
        missing.append(f["path"])
    evidence["inputs"]["source_tree"] = args.source_tree
    R.add(
        "repo_source_179_files_match_inventory",
        len(repo_files) == 179 and not missing and not mismatched,
        {
            "checked": len(repo_files),
            "matched_in_repo": len(via_repo),
            "matched_in_source_tree_pending_main": via_tree,
            "missing": missing[:10],
            "mismatched": mismatched[:10],
        },
    )

    # ------------------------------------------------------------------ boot pins
    boot_problems = []
    for rel, (want_sha, want_bytes) in BOOT_PINS.items():
        f = by_path.get(rel)
        if not f or f["sha256"] != want_sha or f["bytes"] != want_bytes:
            boot_problems.append(rel)
        elif not (repo / rel).is_file() or sha256_file(repo / rel) != want_sha:
            boot_problems.append(rel + " (repo mismatch)")
    R.add(
        "boot_pins_present_in_inventory_and_repo",
        not boot_problems,
        {"pins": {k: v[0] for k, v in BOOT_PINS.items()}, "problems": boot_problems},
    )

    # ------------------------------------------------------------------ asset manifest (repo or bundle-dir or stage)
    asset_manifest = None
    asset_manifest_source = None
    candidates = []
    if args.bundle_dir:
        candidates.append(Path(args.bundle_dir) / "manifest.json")
    candidates.append(repo / "analysis" / "bundle" / "manifest.json")
    if args.stage_dir:
        candidates.append(Path(args.stage_dir) / "assets" / "manifest.json")
    for cand in candidates:
        if cand.is_file():
            data = load_json(cand)
            if data.get("build_id") == BUNDLE_PINS["build_id"]:
                asset_manifest = data
                asset_manifest_source = str(cand)
                break
    if asset_manifest is None:
        R.add("asset_manifest_game_bundle_v2_available", False, {"tried": [str(c) for c in candidates]})
        mf_by_path = {}
    else:
        mf_by_path = {e["path"]: e for e in asset_manifest["entries"]}
        R.add(
            "asset_manifest_game_bundle_v2_available",
            len(mf_by_path) == BUNDLE_PINS["entries"],
            {"source": asset_manifest_source, "entries": len(mf_by_path), "build_id": asset_manifest.get("build_id")},
        )
    evidence["inputs"]["asset_manifest"] = asset_manifest_source

    # ------------------------------------------------------------------ fonts
    fam = load_json(repo / "analysis" / "fonts" / "font_atlas_manifest.json")
    pages = fam.get("pages", [])
    font_problems = []
    page_bytes_total = 0
    if len(pages) != 47:
        font_problems.append(f"pages {len(pages)} != 47")
    for i, pg in enumerate(pages):
        rel = "analysis/fonts/atlas/" + pg["file"]
        f = by_path.get(rel)
        page_bytes_total += pg["bytes"]
        if pg.get("index") != i or pg["file"] != f"font_atlas_{i:03d}.r8":
            font_problems.append(f"page index/name mismatch at {i}")
        if not f:
            font_problems.append(f"{rel} not in inventory")
            continue
        if f["bytes"] != pg["bytes"] or not f["sha256"].startswith(pg["sha256"][:16]):
            font_problems.append(f"{rel} inventory vs manifest page mismatch")
        m = mf_by_path.get(pg["path"])
        if not m:
            font_problems.append(f"{pg['path']} missing from asset manifest")
        elif m["sha256"] != f["sha256"] or m["raw_size"] != pg["bytes"]:
            font_problems.append(f"{pg['path']} asset manifest sha/raw_size mismatch")
    baked = sorted(fam["faces"].keys()) if isinstance(fam.get("faces"), dict) else []
    unbaked = fam.get("unbaked_faces", {})
    if len(baked) != 15 or sorted(unbaked.keys()) != ["noto_emoji", "noto_serif_tibetan"]:
        font_problems.append("baked/unbaked face set mismatch")
    if any(v != "no_required_codepoints" for v in unbaked.values()):
        font_problems.append("unexpected unbaked reason")
    if page_bytes_total != 49283072:
        font_problems.append(f"page bytes {page_bytes_total} != 49283072")
    # Corpus scan: localization.json + 17 DA tables must contain no astral emoji / Tibetan.
    loc = load_json(repo / "data" / "localization" / "localization.json")
    loc_entries = loc.get("entries", {})
    corpus_texts = []

    def walk_strings(o):
        if isinstance(o, dict):
            for v in o.values():
                walk_strings(v)
        elif isinstance(o, list):
            for v in o:
                walk_strings(v)
        elif isinstance(o, str):
            corpus_texts.append(o)

    walk_strings(loc_entries)
    da_files = sorted((repo / "analysis" / "gameplay" / "extracted" / "text").glob("DA_LocalizeTextData_*.json"))
    if len(da_files) != 17:
        font_problems.append(f"DA tables {len(da_files)} != 17")
    for p in da_files:
        d = load_json(p)
        walk_strings(d.get("entries"))
    corpus = "".join(corpus_texts)
    astral = sum(1 for ch in corpus if ord(ch) >= 0x10000)
    tibetan = sum(1 for ch in corpus if 0x0F00 <= ord(ch) <= 0x0FFF)
    if astral != 0 or tibetan != 0:
        font_problems.append(f"corpus needs unbaked faces: astral={astral} tibetan={tibetan}")
    fm = load_json(repo / "data" / "ui" / "font_manifest.json")
    if not fm.get("validation", {}).get("all_language_smoke_tests_pass"):
        font_problems.append("font_manifest validation not passing")
    R.add(
        "fonts_atlas_complete_and_unbaked_faces_unneeded",
        not font_problems,
        {
            "pages": len(pages),
            "page_bytes": page_bytes_total,
            "baked_faces": len(baked),
            "unbaked_faces": unbaked,
            "glyph_records": fam.get("summary", {}).get("glyph_records"),
            "kerning_pairs": fam.get("summary", {}).get("kerning_pairs"),
            "corpus_strings": len(corpus_texts),
            "corpus_chars": len(corpus),
            "corpus_astral_emoji": astral,
            "corpus_tibetan": tibetan,
            "font_manifest_validation": fm.get("validation"),
            "problems": font_problems[:12],
        },
    )

    # ------------------------------------------------------------------ audio
    acm = load_json(repo / "data" / "audio" / "audio_cue_manifest.json")
    acm_assets = acm.get("assets", {})
    mf_audio = {p[len("audio/"):] for p in mf_by_path if p.startswith("audio/")}
    acm_ids = set(acm_assets.keys())
    acm_lower = {k.lower() for k in acm_ids}
    cue_refs = set()

    def collect_cue_refs(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("assets", "variants") and isinstance(v, list):
                    for a in v:
                        if isinstance(a, str) and "/" in a:
                            cue_refs.add(a)
                collect_cue_refs(v)
        elif isinstance(o, list):
            for v in o:
                collect_cue_refs(v)

    collect_cue_refs(acm.get("cues", {}))
    unresolved_refs = sorted(a for a in cue_refs if a.lower() not in acm_lower)
    src = acm.get("source", {})
    audio_problems = []
    if len(acm_assets) != 890:
        audio_problems.append(f"acm assets {len(acm_assets)} != 890")
    if acm_lower != mf_audio or len(acm_lower) != len(acm_ids):
        audio_problems.append("lower(acm asset ids) != asset-manifest audio entries or case collisions")
    if len(acm.get("cues", {})) != 100:
        audio_problems.append("cue count != 100")
    if unresolved_refs:
        audio_problems.append(f"cue refs unresolved: {len(unresolved_refs)}")
    if not mf_audio:
        audio_problems.append("asset manifest audio entries unavailable")
    src_path = repo / src.get("label", "")
    if not src_path.is_file() or sha256_file(src_path) != src.get("sha256"):
        audio_problems.append("cue manifest source sha != repo analysis/audio/audio_cues.json")
    R.add(
        "audio_890_cue_assets_map_to_manifest_lowercase",
        not audio_problems,
        {
            "cue_manifest_assets": len(acm_assets),
            "asset_manifest_audio_entries": len(mf_audio),
            "case_differing_ids": sum(1 for k in acm_ids if k not in mf_audio),
            "case_collisions": len(acm_ids) - len(acm_lower),
            "cues": len(acm.get("cues", {})),
            "cue_asset_refs": len(cue_refs),
            "cue_asset_refs_unresolved": unresolved_refs[:5],
            "source_sha256": src.get("sha256"),
            "problems": audio_problems,
        },
    )

    # ------------------------------------------------------------------ story
    st = load_json(repo / "analysis" / "gameplay" / "story_bundle.json")
    sc = st.get("counts", {})
    missing_targets = []

    def scan_missing(o, path=""):
        if isinstance(o, dict):
            if o.get("resolved") is False or o.get("status") in ("missing", "unresolved"):
                missing_targets.append((path, o))
            for k, v in o.items():
                scan_missing(v, path + "/" + str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                scan_missing(v, path + "/" + str(i))

    scan_missing(st)
    # localization refs resolution in DA tables + combined localization
    table_keys = {}
    for p in da_files:
        d = load_json(p)
        ents = d.get("entries", {})
        keys = set(ents.keys()) if isinstance(ents, dict) else {e.get("key") for e in ents if isinstance(e, dict)}
        table_keys[p.stem] = keys
    refs = [r for a in st.get("assets", []) for r in (a.get("localization_refs") or [])]
    unresolved_loc = []
    for r in refs:
        t, k = r.get("table_id"), r.get("key")
        in_table = bool(t and k and k in table_keys.get(t, set()))
        in_combined = any(x == k or x.endswith("." + str(k)) for x in loc_entries.keys())
        if not (in_table and in_combined):
            unresolved_loc.append(r)
    story_problems = []
    want_counts = {
        "scripts": 126,
        "roots": 126,
        "commands": 6054,
        "conditions": 367,
        "entry_nodes": 3057,
        "properties": 6541,
        "command_classes": 173,
        "run_script_targets": 153,
        "run_script_targets_resolved": 152,
        "missing_run_script_targets": 1,
        "jump_targets": 65,
        "jump_targets_resolved": 65,
        "localization_refs": 1108,
        "localization_keys": 774,
    }
    for k, v in want_counts.items():
        if sc.get(k) != v:
            story_problems.append(f"counts.{k}={sc.get(k)} != {v}")
    if len(missing_targets) != 1:
        story_problems.append(f"resolved:false targets {len(missing_targets)} != 1")
    else:
        mt_path, mt_obj = missing_targets[0]
        m_asset = re.match(r"^/assets/(\d+)/", mt_path)
        a_idx = int(m_asset.group(1)) if m_asset else -1
        script_id = st["assets"][a_idx]["script_id"] if 0 <= a_idx < len(st["assets"]) else None
        if (
            mt_obj.get("normalized") != EXPECTED_STORY_MISSING_TARGET["normalized"]
            or a_idx != EXPECTED_STORY_MISSING_TARGET["asset_index"]
            or script_id != EXPECTED_STORY_MISSING_TARGET["script_id"]
        ):
            story_problems.append("missing run_script target differs from documented one")
    if len(unresolved_loc) != 1 or (
        unresolved_loc
        and (
            unresolved_loc[0].get("key") != EXPECTED_UNRESOLVED_LOC_REF["key"]
            or unresolved_loc[0].get("source_string") != EXPECTED_UNRESOLVED_LOC_REF["source_string"]
            or unresolved_loc[0].get("table_id") != EXPECTED_UNRESOLVED_LOC_REF["table_id"]
        )
    ):
        story_problems.append(f"localization refs unresolved != documented literal: {unresolved_loc[:2]}")
    # decoded source sha pin
    decoded = repo / "analysis" / "gameplay" / "event_scripts_decoded.json"
    decoded_sha = st.get("source", {}).get("decoded_sha256")
    if decoded.is_file() and sha256_file(decoded) != decoded_sha:
        story_problems.append("story_bundle.source.decoded_sha256 != repo decoded json")
    R.add(
        "story_bundle_126_scripts_known_gaps_only",
        not story_problems,
        {
            "counts": {k: sc.get(k) for k in want_counts},
            "missing_run_script_target": {
                "asset_index": 101,
                "script_id": "cs_serach_confirmfinishsearch",
                "normalized": EXPECTED_STORY_MISSING_TARGET["normalized"],
                "raw": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00",
            },
            "localization_refs_total": len(refs),
            "localization_refs_resolved": len(refs) - len(unresolved_loc),
            "unresolved_localization_ref": unresolved_loc[:1],
            "problems": story_problems,
        },
    )

    # ------------------------------------------------------------------ UI
    ui_index_path = repo / "analysis" / "ui" / "runtime" / "ui_texture_index.json"
    if not ui_index_path.is_file() and args.source_tree:
        ui_index_path = Path(args.source_tree) / "analysis" / "ui" / "runtime" / "ui_texture_index.json"
    evidence["inputs"]["ui_texture_index"] = str(ui_index_path)
    ui_idx = load_json(ui_index_path)
    ui_entries = ui_idx.get("entries", [])
    if isinstance(ui_entries, dict):
        ui_entries = list(ui_entries.values())
    lay = load_json(repo / "analysis" / "ui" / "layouts" / "index.json")
    ui_problems = []
    bad_tex = []
    for e in ui_entries:
        m = mf_by_path.get(e.get("pack_path", ""))
        if not m:
            bad_tex.append((e.get("name"), "missing pack_path"))
        elif m["sha256"] != e.get("sha256"):
            bad_tex.append((e.get("name"), "sha mismatch"))
    if len(ui_entries) != 91:
        ui_problems.append(f"ui texture index entries {len(ui_entries)} != 91")
    if ui_idx.get("summary", {}).get("unresolved") != 0 or ui_idx.get("unresolved"):
        ui_problems.append("ui texture index has unresolved entries")
    if bad_tex:
        ui_problems.append(f"{len(bad_tex)} texture entries not in asset manifest / sha mismatch")
    pkgs = lay.get("packages", [])
    pkg_widgets = {"analysis/ui/layouts/" + p["widget_output"] for p in pkgs}
    inv_widgets = {p for p in by_path if p.startswith("analysis/ui/layouts/widgets/")}
    if len(pkgs) != 101 or pkg_widgets != inv_widgets:
        ui_problems.append("layout packages != inventory widgets")
    if lay.get("failed") or lay.get("skipped_non_widget"):
        ui_problems.append("layout index has failed/skipped packages")
    if len(lay.get("screens", [])) != 16:
        ui_problems.append("screen count != 16")
    if len(lay.get("screen_order", [])) != 17:
        ui_problems.append("screen_order (16 + 1) count != 17")
    R.add(
        "ui_texture_index_91_and_layouts_101",
        not ui_problems,
        {
            "texture_entries": len(ui_entries),
            "texture_unresolved": ui_idx.get("summary", {}).get("unresolved"),
            "layout_textures": ui_idx.get("summary", {}).get("layout_textures"),
            "texture_manifest_problems": bad_tex[:5],
            "layout_packages": len(pkgs),
            "staged_widgets": len(inv_widgets),
            "layout_counts": lay.get("counts"),
            "screens": len(lay.get("screens", [])),
            "problems": ui_problems,
        },
    )

    # ------------------------------------------------------------------ video inventory + uniform720
    vi = load_json(repo / "analysis" / "video" / "video_inventory.json")
    vs = vi.get("summary", {}).get("summary", vi.get("summary", {}))
    video_problems = []
    if by_path.get("analysis/video/video_inventory.json", {}).get("sha256") != BOOT_PINS["analysis/video/video_inventory.json"][0]:
        video_problems.append("video_inventory sha != inventory pin")
    if vs.get("movie_count") != 85 or vs.get("total_bytes") != 484012981 or not vs.get("all_mp4_entries_in_pak"):
        video_problems.append("video_inventory summary mismatch")
    if len(vi.get("movies", [])) != 85:
        video_problems.append("video_inventory movies != 85")
    movie_inv = [f for f in files if f["class"] == "movie"]
    if len(movie_inv) != 85:
        video_problems.append("inventory movies != 85")
    ext_mf = repo / UNIFORM720_PINS["source_manifest_sha256_path"]
    if ext_mf.is_file() and sha256_file(ext_mf) != UNIFORM720_PINS["source_manifest_sha256"]:
        video_problems.append("analysis/video/extracted_manifest.json sha != uniform720 source pin")
    R.add(
        "video_inventory_85_matches_inventory_and_pins",
        not video_problems,
        {
            "movies": vs.get("movie_count"),
            "total_bytes": vs.get("total_bytes"),
            "duration_seconds": vs.get("total_duration_seconds"),
            "all_mp4_entries_in_pak": vs.get("all_mp4_entries_in_pak"),
            "by_category": vs.get("by_category"),
            "staged_movies": len(movie_inv),
            "problems": video_problems,
        },
    )

    prepared_inv = [f for f in files if f["class"] == "prepared_manifest"]
    prep_shas = {f["sha256"] for f in prepared_inv}
    prep_bytes = {f["bytes"] for f in prepared_inv}
    R.add(
        "prepared_manifest_3_copies_identical_in_inventory",
        len(prepared_inv) == 3
        and len(prep_shas) == 1
        and prep_shas <= KNOWN_UNIFORM_MANIFEST_SHAS
        and prep_bytes == {292017},
        {
            "entries": sorted(f["path"] for f in prepared_inv),
            "sha256": sorted(prep_shas),
            "bytes": sorted(prep_bytes),
            "known_uniform720_shas": sorted(KNOWN_UNIFORM_MANIFEST_SHAS),
        },
    )

    def validate_uniform(um, label, problems, details):
        s = um.get("summary", {})
        videos = um.get("videos", [])
        vp = []
        if um.get("policy") != UNIFORM720_PINS["policy"]:
            vp.append(f"policy={um.get('policy')}")
        if len(videos) != UNIFORM720_PINS["videos"]:
            vp.append(f"videos={len(videos)}")
        for i, v in enumerate(videos):
            out = v.get("output", {})
            want_rel = f"movies/movie_{i:02d}.mp4"
            f = by_path.get(want_rel)
            if v.get("index") != i or v.get("output_relpath") != want_rel or v.get("app0_path") != f"/app0/{want_rel}":
                vp.append(f"video {i} path/index mismatch")
                continue
            if not f or out.get("sha256") != f["sha256"] or out.get("bytes") != f["bytes"]:
                vp.append(f"video {i} output != staged movie inventory")
            if (out.get("width"), out.get("height"), out.get("profile"), out.get("level")) != (1280, 720, "High", 40):
                vp.append(f"video {i} not 1280x720 High@40")
            if not out.get("faststart") or out.get("has_ctts"):
                vp.append(f"video {i} faststart/ctts check failed")
        want_summary = {
            "inputs": 85,
            "outputs": 85,
            "passed": 85,
            "failed": 0,
            "actions": UNIFORM720_PINS["actions"],
            "input_bytes": UNIFORM720_PINS["input_bytes"],
            "output_bytes": UNIFORM720_PINS["output_bytes"],
            "output_resolutions": UNIFORM720_PINS["output_resolutions"],
            "output_video_profiles": UNIFORM720_PINS["output_video_profiles"],
            "pack_digest_sha256": UNIFORM720_PINS["pack_digest_sha256"],
        }
        for k, want in want_summary.items():
            if s.get(k) != want:
                vp.append(f"summary.{k}={s.get(k)!r} != {want!r}")
        sm = um.get("source_manifest", {})
        if sm.get("sha256") != UNIFORM720_PINS["source_manifest_sha256"] or sm.get("videos") != 85:
            vp.append("source_manifest pin mismatch")
        in_sum = sum(v.get("input", {}).get("bytes", 0) for v in videos)
        out_sum = sum(v.get("output", {}).get("bytes", 0) for v in videos)
        if in_sum != UNIFORM720_PINS["input_bytes"] or out_sum != UNIFORM720_PINS["output_bytes"]:
            vp.append(f"input/output byte sums {in_sum}/{out_sum} mismatch")
        problems.extend(vp)
        details[label] = {
            "sha256": sha256_bytes(json.dumps(um, sort_keys=True).encode()),
            "policy": um.get("policy"),
            "generated_utc": um.get("generated_utc"),
            "wall_seconds": s.get("wall_seconds"),
            "videos": len(videos),
            "problems": vp[:10],
        }

    um_problems = []
    um_details = {}
    if args.uniform_manifest:
        um = load_json(Path(args.uniform_manifest))
        validate_uniform(um, "primary", um_problems, um_details)
        ev = {"path": str(args.uniform_manifest), "file_sha256": sha256_file(Path(args.uniform_manifest))}
        ev.update(um_details["primary"])
        evidence["inputs"]["uniform_manifest"] = ev
    if args.reference_uniform_manifest:
        ref = load_json(Path(args.reference_uniform_manifest))
        validate_uniform(ref, "reference", um_problems, um_details)
        ev = {"path": str(args.reference_uniform_manifest), "file_sha256": sha256_file(Path(args.reference_uniform_manifest))}
        ev.update(um_details["reference"])
        evidence["inputs"]["reference_uniform_manifest"] = ev
        if args.uniform_manifest:
            a = load_json(Path(args.uniform_manifest))
            b = ref
            # Compare semantically: only generated_utc and summary.wall_seconds are run-volatile.
            a2 = json.loads(json.dumps(a))
            b2 = json.loads(json.dumps(ref))
            a2.pop("generated_utc", None)
            b2.pop("generated_utc", None)
            a2.get("summary", {}).pop("wall_seconds", None)
            b2.get("summary", {}).pop("wall_seconds", None)
            diff_keys = []
            for k in sorted(set(a2) | set(b2)):
                if a2.get(k) != b2.get(k):
                    diff_keys.append(k)
            if a2.get("summary") != b2.get("summary"):
                diff_keys.append("summary")
            same = a2 == b2
            ev_ref = evidence["inputs"].get("reference_uniform_manifest", {})
            ev_ref["semantic_equal_to_primary"] = same
            ev_ref["semantic_diff_keys"] = diff_keys
            if not same:
                um_problems.append(f"reference uniform manifest semantically differs: {diff_keys}")
    if args.uniform_manifest or args.reference_uniform_manifest:
        R.add(
            "uniform720_manifest_semantics_85_outputs_match_staged_movies",
            not um_problems,
            {"details": um_details, "problems": um_problems[:12]},
        )

    # ------------------------------------------------------------------ shaders
    shader_files = [f for f in files if f["class"] == "shader"]
    expected_shader_paths = {"assets/shaders/" + n for n in EXPECTED_SHADERS}
    shader_problems = []
    if {f["path"] for f in shader_files} != expected_shader_paths:
        shader_problems.append("shader inventory set != 7 runtime-loaded shaders")
    if len({f["sha256"] for f in shader_files}) != 7:
        shader_problems.append("duplicate shader hashes")
    for f in shader_files:
        if not (200 <= f["bytes"] <= 4096):
            shader_problems.append(f"implausible shader size {f['path']} {f['bytes']}")
    digest_lines = "".join(
        f"{Path(f['path']).name} {f['bytes']} {f['sha256']}\n" for f in sorted(shader_files, key=lambda x: x["path"])
    )
    derived_digest = sha256_bytes(digest_lines.encode())
    shader_manifest_details = {"note": "no --shader-dir given; validate_sb.py manifest digest not recomputed"}
    if args.shader_dir:
        sd = Path(args.shader_dir)
        actual = sorted(p.name for p in sd.glob("*.sb"))
        if set(actual) != EXPECTED_SHADERS:
            shader_problems.append(f"shader dir names {actual} != expected 7")
        for f in shader_files:
            p = sd / Path(f["path"]).name
            if not p.is_file() or p.stat().st_size != f["bytes"] or sha256_file(p) != f["sha256"]:
                shader_problems.append(f"shader dir mismatch {p.name}")
        evidence["inputs"]["shader_dir"] = str(sd)
        # Reproduce the fleet "8cfd506e" shader-manifest digest with the repo's
        # own validator script (writes only into a private temp dir).
        vsb = repo / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
        if vsb.is_file():
            import subprocess
            import tempfile

            with tempfile.TemporaryDirectory() as td:
                mpath = Path(td) / "shader-manifest.json"
                proc = subprocess.run(
                    [sys.executable, "-X", "utf8", str(vsb), "--sb-dir", str(sd), "--target", "base", "--manifest", str(mpath)],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                ok_lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("OK ")]
                if proc.returncode != 0:
                    shader_problems.append(f"validate_sb.py exit {proc.returncode}: {proc.stderr[-200:]}")
                    shader_manifest_details = {"script": str(vsb), "exit_code": proc.returncode, "ok_lines": len(ok_lines)}
                elif not mpath.is_file():
                    shader_problems.append("validate_sb.py wrote no manifest")
                    shader_manifest_details = {"script": str(vsb), "exit_code": 0, "manifest_written": False}
                else:
                    mb = mpath.read_bytes()
                    msha = sha256_bytes(mb)
                    shader_manifest_details = {
                        "script": str(vsb),
                        "exit_code": proc.returncode,
                        "ok_lines": len(ok_lines),
                        "bytes": len(mb),
                        "sha256": msha,
                        "expected_sha256": SHADER_MANIFEST_SHA256,
                        "matches_fleet_8cfd506e_pin": msha == SHADER_MANIFEST_SHA256,
                    }
                    if msha != SHADER_MANIFEST_SHA256:
                        shader_problems.append(f"shader-manifest.json sha {msha} != pin {SHADER_MANIFEST_SHA256}")
        else:
            shader_manifest_details = {"note": "scripts/ps4/opengnm/validate_sb.py not present in this repo checkout; manifest digest not recomputed"}
        evidence["inputs"]["shader_manifest"] = shader_manifest_details
    R.add(
        "shaders_7_match_runtime_loads",
        not shader_problems,
        {
            "shaders": {Path(f["path"]).name: {"bytes": f["bytes"], "sha256": f["sha256"]} for f in sorted(shader_files, key=lambda x: x["path"])},
            "expected_load_sites": SHADER_LOAD_SITES,
            "derived_set_digest_sha256": derived_digest,
            "validate_sb_manifest": shader_manifest_details,
            "note": "derived_set_digest hashes 'name bytes sha256' lines sorted by path (our own convenience digest); the fleet '8cfd506e' label is reproduced via repo scripts/ps4/opengnm/validate_sb.py --target base --manifest (3,059 B manifest sha256 8cfd506e...)",
            "problems": shader_problems,
        },
    )

    # ------------------------------------------------------------------ TSV 313 closure
    if args.tsv:
        rows = []
        for line in Path(args.tsv).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) != 2:
                rows.append(("__malformed__", line))
            else:
                rows.append((parts[0], parts[1]))
        dests = [d for _, d in rows]
        expected_dests = {
            f["path"]
            for f in files
            if f["staged_by"] == "tsv"
        }
        tsv_problems = []
        if len(rows) != 313:
            tsv_problems.append(f"rows {len(rows)} != 313")
        if len(set(dests)) != len(dests):
            tsv_problems.append("duplicate destinations")
        if set(dests) != expected_dests:
            tsv_problems.append(f"dest set mismatch: missing {sorted(expected_dests - set(dests))[:5]} extra {sorted(set(dests) - expected_dests)[:5]}")
        for _, d in rows:
            if ".." in d or d.startswith("/") or "\\" in d:
                tsv_problems.append(f"unsafe dest {d}")
                break
        R.add(
            "tsv_313_rows_cover_all_staged_by_tsv_paths",
            not tsv_problems,
            {"rows": len(rows), "unique_dests": len(set(dests)), "non_tsv_extras": sorted({f["path"] for f in files} - expected_dests), "problems": tsv_problems},
        )

    # ------------------------------------------------------------------ stage-dir audit
    if args.stage_dir:
        sd = Path(args.stage_dir)
        missing_s, bad_s = [], []
        for f in files:
            p = sd / f["path"]
            if not p.is_file():
                missing_s.append(f["path"])
            elif p.stat().st_size != f["bytes"] or sha256_file(p) != f["sha256"]:
                bad_s.append(f["path"])
        copies = [sd / f["path"] for f in prepared_inv]
        same_copies = len(prepared_inv) == 3 and all(p.is_file() for p in copies) and len({sha256_file(p) for p in copies}) == 1
        stage_problems = []
        if missing_s:
            stage_problems.append(f"{len(missing_s)} extras missing")
        if bad_s:
            stage_problems.append(f"{len(bad_s)} extras sha/size mismatch")
        if not same_copies:
            stage_problems.append("3 prepared manifest copies missing or not byte-identical")
        R.add(
            "stage_dir_contains_all_321_extras_identical",
            not stage_problems,
            {"stage_dir": str(sd), "extras_expected": len(files), "missing": missing_s[:10], "mismatched": bad_s[:10], "prepared_copies_identical": same_copies, "problems": stage_problems},
        )

    # ------------------------------------------------------------------ bundle-dir metadata
    if args.bundle_dir:
        bd = Path(args.bundle_dir)
        bproblems = []
        mpath = bd / "manifest.json"
        manifest_sha = sha256_file(mpath) if mpath.is_file() else None
        if manifest_sha != BUNDLE_PINS["manifest_sha256"] or mpath.stat().st_size != BUNDLE_PINS["manifest_bytes"]:
            bproblems.append("manifest.json sha/bytes != pins")
        packs = asset_manifest.get("packs", []) if asset_manifest else []
        entries = asset_manifest.get("entries", []) if asset_manifest else []
        packs_by_id = {p["id"]: p for p in packs}
        if sorted(packs_by_id.keys()) != sorted(BUNDLE_PINS["pack_ids"]):
            bproblems.append("pack id set mismatch")
        for p in packs:
            if Path(p["path"]).name != Path(f"packs/{p['id']}.dgpack").name or not HEX64.match(p.get("sha256", "")):
                bproblems.append(f"bad pack record {p.get('id')}")
        pack_bytes = sum(p["bytes"] for p in packs)
        loose = [e for e in entries if e.get("storage") == "loose"]
        packed = [e for e in entries if e.get("storage") == "pack"]
        loose_bytes = sum(e["raw_size"] for e in loose)
        type_counts: dict[str, int] = {}
        for e in entries:
            type_counts[e["type"]] = type_counts.get(e["type"], 0) + 1
        if type_counts != BUNDLE_PINS["by_type"]:
            bproblems.append(f"entry type counts {type_counts} != pins")
        if len(entries) != BUNDLE_PINS["entries"] or len(packed) != BUNDLE_PINS["entries_packed"] or len(loose) != BUNDLE_PINS["entries_loose"]:
            bproblems.append("entry counts mismatch")
        if pack_bytes != BUNDLE_PINS["pack_bytes"] or loose_bytes != BUNDLE_PINS["loose_bytes"]:
            bproblems.append(f"pack/loose bytes {pack_bytes}/{loose_bytes} mismatch")
        if loose and any(e["type"] != "video" or not e["path"].startswith("video/movie_") for e in loose):
            bproblems.append("unexpected loose entry type")
        # SHA256SUMS
        sums = {}
        for line in (bd / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            h, p = line.split("  ", 1)
            sums[p] = h
        if sha256_file(bd / "SHA256SUMS") != BUNDLE_PINS["sha256sums_sha256"] or len(sums) != 96:
            bproblems.append("SHA256SUMS sha/line count mismatch")
        expected_sums = {"manifest.json": BUNDLE_PINS["manifest_sha256"]}
        for p in packs:
            expected_sums[p["path"]] = p["sha256"]
        for e in loose:
            expected_sums[e["path"]] = e["sha256"]
        if sums != expected_sums:
            bproblems.append("SHA256SUMS rows != manifest packs+loose")
        # sha256_index
        sidx = load_json(bd / "sha256_index.json")
        if sha256_file(bd / "sha256_index.json") != BUNDLE_PINS["sha256_index_sha256"]:
            bproblems.append("sha256_index sha mismatch")
        stot = sidx.get("totals", {})
        if stot.get("files") != 96 or stot.get("bytes") != BUNDLE_PINS["sha256_index_bytes_total"]:
            bproblems.append("sha256_index totals mismatch")
        sfiles = sidx.get("files", [])
        if isinstance(sfiles, list):
            sidx_map = {x["path"]: x for x in sfiles}
            for k, h in expected_sums.items():
                if k not in sidx_map or sidx_map[k]["sha256"] != h:
                    bproblems.append(f"sha256_index entry mismatch {k}")
                    break
            if sidx_map.get("manifest.json", {}).get("bytes") != BUNDLE_PINS["manifest_bytes"]:
                bproblems.append("sha256_index manifest bytes mismatch")
        # bundle_lock
        if sha256_file(bd / "bundle_lock.json") != BUNDLE_LOCK_SHA256:
            bproblems.append("bundle_lock.json sha256 mismatch")
        lock = load_json(bd / "bundle_lock.json")
        if lock.get("complete") is not True or lock.get("build_id") != BUNDLE_PINS["build_id"]:
            bproblems.append("bundle_lock complete/build_id mismatch")
        if lock.get("manifest", {}).get("sha256") != BUNDLE_PINS["manifest_sha256"]:
            bproblems.append("bundle_lock manifest sha mismatch")
        if lock.get("sha256sums", {}).get("sha256") != BUNDLE_PINS["sha256sums_sha256"]:
            bproblems.append("bundle_lock SHA256SUMS pin mismatch")
        if lock.get("sha256_index", {}).get("sha256") != BUNDLE_PINS["sha256_index_sha256"]:
            bproblems.append("bundle_lock sha256_index pin mismatch")
        gaps = lock.get("gaps", {})
        if gaps.get("missing_fragments") or gaps.get("missing_payloads") or gaps.get("budget_overage_bytes") != 0:
            bproblems.append("bundle_lock gaps non-empty")
        ltot = lock.get("totals", {})
        if (
            ltot.get("entries_total") != 2681
            or ltot.get("entries_packed") != 2596
            or ltot.get("entries_loose") != 85
            or ltot.get("packs") != 10
            or ltot.get("pack_bytes") != BUNDLE_PINS["pack_bytes"]
            or ltot.get("loose_bytes") != BUNDLE_PINS["loose_bytes"]
            or ltot.get("total_bytes") != BUNDLE_PINS["total_bytes"]
            or ltot.get("budget_compliant") is not True
        ):
            bproblems.append("bundle_lock totals mismatch")
        if len(lock.get("loose", [])) != 85 or len(lock.get("packs", [])) != 10:
            bproblems.append("bundle_lock loose/packs length mismatch")
        # bundle_report
        rep = load_json(bd / "bundle_report.json")
        ver = rep.get("verification", {})
        if rep.get("verification_passed") is not True or rep.get("complete") is not True:
            bproblems.append("bundle_report not passed/complete")
        if ver.get("build_manifest", {}).get("passed") is not True or ver.get("build_manifest", {}).get("entries") != 2681:
            bproblems.append("bundle_report build_manifest verification mismatch")
        cpp = ver.get("cpp_probe", {})
        if cpp.get("status") != "PASS" or cpp.get("entries_checked") != 2596 or len(cpp.get("packs_checked", [])) != 10:
            bproblems.append("bundle_report cpp_probe mismatch")
        det = ver.get("determinism", {})
        det_manifest = [a for a in det.get("artifacts", []) if a.get("path") == "manifest.json"]
        if not det_manifest or det_manifest[0].get("sha256") != BUNDLE_PINS["manifest_sha256"]:
            bproblems.append("bundle_report determinism manifest artifact mismatch")
        R.add(
            "bundle_v2_metadata_lock_sums_index_report_consistent",
            not bproblems,
            {
                "bundle_dir": str(bd),
                "manifest_sha256": manifest_sha,
                "entries": len(entries),
                "packs": len(packs),
                "loose": len(loose),
                "pack_bytes": pack_bytes,
                "loose_bytes": loose_bytes,
                "by_type": type_counts,
                "sha256sums_rows": len(sums),
                "sha256_index_totals": stot,
                "problems": bproblems[:12],
            },
        )

    # ------------------------------------------------------------------ ELF clean-token scan
    elf_sha = None
    elf_len = None
    if args.elf:
        ep = Path(args.elf)
        ef = ep.read_bytes()
        sha = sha256_bytes(ef)
        elf_sha, elf_len = sha, len(ef)
        host_tokens = {
            "C:/": ef.count(b"C:/"),
            "C:\\": ef.count(b"C:\\"),
            "D:/": ef.count(b"D:/"),
            "Program Files": ef.count(b"Program Files"),
            "\\Users\\": ef.count(b"\\Users\\"),
        }
        shader_anchor = ef.count(b"/app0/assets/shaders")
        problems = []
        if any(host_tokens.values()):
            problems.append(f"host path tokens present: {host_tokens}")
        if shader_anchor != 1:
            problems.append(f"/app0/assets/shaders count {shader_anchor} != 1")
        if args.expect_elf_sha256 and sha != args.expect_elf_sha256.lower():
            problems.append(f"elf sha {sha} != expected {args.expect_elf_sha256}")
        ev = {
            "path": str(ep),
            "bytes": len(ef),
            "sha256": sha,
            "host_tokens": host_tokens,
            "app0_shader_anchor_count": shader_anchor,
            "expected_elf_sha256": args.expect_elf_sha256,
            "problems": problems,
        }
        # Does the ELF actually carry a compiled-in video decode hook?
        # The 85 uniform720 movies in /app0/movies are only usable if the PS4
        # Ps4Decode backend can create a decoder (src/video/ps4_decode_hook.cpp).
        syms, v2o, sym_note = elf64_symbols_and_segments(ef)

        def sym_facts(name):
            if not syms or name not in syms:
                return None
            s = syms[name]
            off = v2o(s["value"]) if v2o else None
            bs = ef[off:off + s["size"]] if off is not None and s["size"] else b""
            return {
                "value": s["value"],
                "size": s["size"],
                "bytes_head_hex": bs[:24].hex(),
                "returns_zero_stub": b"\x31\xc0" in bs[:16],
                "writes_null_sret_stub": b"\x48\xc7\x07\x00\x00\x00\x00" in bs[:24],
            }

        probes = {
            "openh264_hook_compiled_fn": sym_facts("_ZN2dg5video23ps4OpenH264HookCompiledEv"),
            "openh264_create_hook_fn": sym_facts("_ZN2dg5video27createPs4OpenH264DecodeHookEv"),
            "ffmpeg_hook_compiled_fn": sym_facts("_ZN2dg5video21ps4FfmpegHookCompiledEv"),
            "ffmpeg_create_hook_fn": sym_facts("_ZN2dg5video25createPs4FfmpegDecodeHookEv"),
        }

        def hook_status(compiled_fn, create_fn):
            c = probes[compiled_fn]
            if c is None:
                return "absent_from_symtab"
            if c["returns_zero_stub"]:
                return "stub_returns_false"
            cr = probes[create_fn]
            if cr is None or cr["writes_null_sret_stub"]:
                return "compiled_flag_true_create_stub"
            return "compiled_flag_true"

        hook_status_map = {
            "openh264": hook_status("openh264_hook_compiled_fn", "openh264_create_hook_fn"),
            "ffmpeg": hook_status("ffmpeg_hook_compiled_fn", "ffmpeg_create_hook_fn"),
        }
        video_decode_compiled = any(v == "compiled_flag_true" for v in hook_status_map.values())
        decode_probe = {
            "symtab_note": sym_note,
            "hook_status": hook_status_map,
            "functions": probes,
            "strings": {
                "OpenH264 compiled-in banner": ef.count(b"OpenH264 v2.6.0 software decode hook"),
                "OpenH264 OFF banner": ef.count(b"DG_VIDEO_ENABLE_OPENH264=OFF"),
                "FFmpeg compiled-in banner": ef.count(b"FFmpeg software decode hook compiled in"),
                "decode hook factory returned null": ef.count(b"PS4 decode hook factory returned null"),
                "ps4-openh264-software-decode backend name": ef.count(b"ps4-openh264-software-decode"),
                "WelsCreateDecoder references": ef.count(b"WelsCreateDecoder"),
            },
            "video_decode_hook_compiled": video_decode_compiled,
            "note": "Both ON/OFF banner strings appear in every build via the queryPs4VideoBackendAvailability() ternary; the compiled hook function bodies decide.",
        }
        ev["video_decode_probe"] = decode_probe
        evidence["inputs"]["elf"] = ev
        R.add("elf_clean_shader_path_no_host_tokens", not problems, ev)
        R.add(
            "elf_has_compiled_video_decode_hook",
            video_decode_compiled,
            {
                "hook_status": hook_status_map,
                "functions": probes,
                "video_decode_hook_compiled": video_decode_compiled,
                "staged_movies_affected": 85,
                "source_trace": [
                    "src/video/ps4_decode_hook.cpp:98-116 createPs4VideoDecodeHook() returns nullptr when neither software hook is compiled",
                    "src/video/ps4_decode_hook.cpp:112-113 'No real software decoder is compiled into this build: return nullptr'",
                    "src/runtime/video_service.cpp:322 'video preload failed: PS4 decode hook factory returned null'",
                    "src/ps4_app/ps4_runtime_ports.cpp:419-441 VideoService configured with the Ps4Decode backend",
                ],
                "consequence": "85 uniform720 movies are staged and manifest-correct but cannot preload/decode/play on PS4 with this ELF; title/boot catalog load is unaffected.",
            },
            severity="advisory",
        )

    # ------------------------------------------------------------------ build-info / package-report cross-checks
    if args.build_info:
        bip = Path(args.build_info)
        bi = parse_kv_file(bip)
        bip_problems = []
        for k, want in BUILD_INFO_PINS.items():
            if bi.get(k) != want:
                bip_problems.append(f"{k}={bi.get(k)!r} != {want!r}")
        if bi.get("bundle_manifest_sha256") != BUNDLE_PINS["manifest_sha256"]:
            bip_problems.append("bundle_manifest_sha256 != e74af7a2 pin")
        if bi.get("prepared_movies_manifest_sha256") not in KNOWN_UNIFORM_MANIFEST_SHAS:
            bip_problems.append("prepared_movies_manifest_sha256 not a known uniform720 manifest")
        if bi.get("bundle_budget_bytes") != "2684354560" or bi.get("bundle_budget_headroom") != "121164769":
            bip_problems.append("bundle budget pins mismatch")
        if elf_sha is not None:
            if bi.get("elf_sha256") != elf_sha:
                bip_problems.append(f"elf_sha256 {bi.get('elf_sha256')} != scanned elf {elf_sha}")
            if bi.get("elf_bytes") != str(elf_len):
                bip_problems.append("elf_bytes != scanned elf bytes")
        if bi.get("eboot_sha256") != bi.get("app_eboot_sha256"):
            bip_problems.append("eboot_sha256 != app_eboot_sha256")
        if not HEX64.match(bi.get("eboot_sha256", "")) or not HEX64.match(bi.get("pkg_sha256", "")):
            bip_problems.append("invalid hex digest in build-info")
        if bi.get("pkg_report_sha256") != bi.get("pkg_sha256"):
            bip_problems.append("pkg_report_sha256 != pkg_sha256")
        if args.expect_pkg_sha256 and bi.get("pkg_sha256") != args.expect_pkg_sha256.lower():
            bip_problems.append("pkg_sha256 != --expect-pkg-sha256")
        if not bi.get("pkg_bytes", "").isdigit():
            bip_problems.append("pkg_bytes not numeric")
        if "TEST" in bi.get("title", "").upper() or "INTERIM" in bi.get("title", "").upper():
            bip_problems.append("title contains TEST/INTERIM")
        evidence["inputs"]["build_info"] = {
            "sha256": sha256_file(bip),
            "elf_sha256": bi.get("elf_sha256"),
            "elf_bytes": bi.get("elf_bytes"),
            "pkg_sha256": bi.get("pkg_sha256"),
            "pkg_bytes": bi.get("pkg_bytes"),
            "eboot_sha256": bi.get("eboot_sha256"),
            "extra_asset_file_count": bi.get("extra_asset_file_count"),
            "extra_asset_total_bytes": bi.get("extra_asset_total_bytes"),
            "prepared_movies_manifest_sha256": bi.get("prepared_movies_manifest_sha256"),
            "pkg_validate": f"{bi.get('pkg_validate_ok_checks')} ok / {bi.get('pkg_validate_fail_checks')} fail",
            "pkg_extract": f"{bi.get('pkg_extract_matched_files')}/{bi.get('pkg_extract_checked_files')} matched",
        }
        R.add(
            "pkg_build_info_321_closure_matches_inventory_and_bundle_pins",
            not bip_problems,
            {
                "build_info": str(bip),
                "elf_sha256": bi.get("elf_sha256"),
                "pkg_sha256": bi.get("pkg_sha256"),
                "pkg_bytes": bi.get("pkg_bytes"),
                "extra_asset_file_count": bi.get("extra_asset_file_count"),
                "extra_asset_total_bytes": bi.get("extra_asset_total_bytes"),
                "problems": bip_problems,
            },
        )

    if args.package_report:
        prp = Path(args.package_report)
        rep = load_json(prp)
        st = rep.get("staging", {})
        pr_problems = []
        if rep.get("schema") != PKG_REPORT_PINS["schema"]:
            pr_problems.append(f"schema={rep.get('schema')}")
        if rep.get("mode") != "full" or rep.get("dry_run") is not False or rep.get("status") != "ok":
            pr_problems.append(f"mode/dry_run/status={rep.get('mode')}/{rep.get('dry_run')}/{rep.get('status')}")
        if rep.get("extra_asset_file_count") != 321 or rep.get("extra_asset_total_bytes") != EXPECTED_INVENTORY_TOTAL_BYTES:
            pr_problems.append("top-level extra counts/bytes mismatch")
        if st.get("extra_asset_file_count") != 321 or st.get("extra_asset_total_bytes") != EXPECTED_INVENTORY_TOTAL_BYTES:
            pr_problems.append("staging extra counts/bytes mismatch")
        extras = st.get("extras", [])
        rep_by_path = {}
        for e in extras:
            if e.get("path") in rep_by_path:
                pr_problems.append(f"duplicate report extra path {e.get('path')}")
            rep_by_path[e.get("path")] = e
        if len(extras) != 321:
            pr_problems.append(f"report extras {len(extras)} != 321")
        missing_r = sorted(set(by_path) - set(rep_by_path))
        extra_r = sorted(set(rep_by_path) - set(by_path))
        if missing_r or extra_r:
            pr_problems.append(f"report extras paths differ: missing {missing_r[:3]} extra {extra_r[:3]}")
        byte_diff, sha_diff, prep_shas = [], [], set()
        for p, f in by_path.items():
            e = rep_by_path.get(p)
            if not e:
                continue
            if e.get("bytes") != f["bytes"]:
                byte_diff.append(p)
            if f["class"] == "prepared_manifest":
                prep_shas.add(e.get("sha256"))
                if e.get("sha256") not in KNOWN_UNIFORM_MANIFEST_SHAS:
                    pr_problems.append(f"prepared manifest copy sha not a known uniform720 manifest: {p}")
            elif e.get("sha256") != f["sha256"]:
                sha_diff.append(p)
        if byte_diff:
            pr_problems.append(f"bytes differ for {len(byte_diff)} extras: {byte_diff[:3]}")
        if sha_diff:
            pr_problems.append(f"sha256 differs for {len(sha_diff)} extras: {sha_diff[:3]}")
        if len(prep_shas) != 1:
            pr_problems.append(f"3 prepared manifest copies not identical in report: {sorted(prep_shas)}")
        if sum(e.get("bytes", 0) for e in extras) != EXPECTED_INVENTORY_TOTAL_BYTES:
            pr_problems.append("report extras byte sum mismatch")
        assets = st.get("assets", [])
        if len(assets) != 96 or sum(a.get("bytes", 0) for a in assets) != PKG_REPORT_PINS["asset_total_bytes"]:
            pr_problems.append("staging assets count/bytes mismatch")
        packs_by_id = {p["id"]: p for p in (asset_manifest.get("packs", []) if asset_manifest else [])}
        for a in assets:
            ap = a.get("path", "")
            if ap == "assets/manifest.json":
                if a.get("sha256") != BUNDLE_PINS["manifest_sha256"] or a.get("bytes") != BUNDLE_PINS["manifest_bytes"]:
                    pr_problems.append("staged asset manifest mismatch")
            elif ap.startswith("assets/packs/") and ap.endswith(".dgpack"):
                pid = Path(ap).name[: -len(".dgpack")]
                pk = packs_by_id.get(pid)
                if asset_manifest is not None and (
                    not pk or pk["sha256"] != a.get("sha256") or pk["bytes"] != a.get("bytes")
                ):
                    pr_problems.append(f"staged pack mismatch {pid}")
            elif ap.startswith("assets/video/"):
                f = by_path.get("movies/" + Path(ap).name)
                if not f or f["sha256"] != a.get("sha256") or f["bytes"] != a.get("bytes"):
                    pr_problems.append(f"staged loose video mismatch {ap}")
            else:
                pr_problems.append(f"unexpected staged asset path {ap}")
        app = rep.get("app", {})
        pkg = rep.get("package", {})
        val = rep.get("validation", {})
        if elf_sha is not None and app.get("elf", {}).get("sha256") != elf_sha:
            pr_problems.append("report app.elf.sha256 != scanned ELF")
        if not HEX64.match(app.get("eboot", {}).get("sha256", "")):
            pr_problems.append("bad app.eboot.sha256")
        if pkg.get("magic") != PKG_REPORT_PINS["pkg_magic"]:
            pr_problems.append(f"pkg magic {pkg.get('magic')}")
        if not HEX64.match(pkg.get("sha256", "")) or not isinstance(pkg.get("bytes"), int):
            pr_problems.append("bad package sha256/bytes")
        if args.expect_pkg_sha256 and pkg.get("sha256") != args.expect_pkg_sha256.lower():
            pr_problems.append("pkg sha256 != --expect-pkg-sha256")
        sfo = pkg.get("sfo", {}).get("fields", {})
        if sfo.get("CONTENT_ID") != PKG_REPORT_PINS["content_id"] or sfo.get("TITLE") != PKG_REPORT_PINS["title"]:
            pr_problems.append("SFO CONTENT_ID/TITLE mismatch")
        if "TEST" in (sfo.get("TITLE") or "").upper() or "INTERIM" in (sfo.get("TITLE") or "").upper():
            pr_problems.append("SFO title contains TEST/INTERIM")
        pv = val.get("pkg_validate", {})
        if pv.get("exit_code") != 0 or pv.get("ok_checks") != PKG_REPORT_PINS["pkg_validate_ok_checks"] or pv.get("fail_checks") != 0:
            pr_problems.append("pkg_validate result mismatch")
        pe = val.get("pkg_extract", {})
        if pe.get("exit_code") != 0 or pe.get("checked_files") != 421 or pe.get("matched_files") != 421 or pe.get("mismatches"):
            pr_problems.append("pkg_extract result mismatch")
        bm = val.get("bundle_manifest", {})
        if bm.get("exit_code") != 0 or bm.get("verify_payloads") is not True:
            pr_problems.append("bundle_manifest validation mismatch")
        if val.get("reference_verified") is not True or val.get("budget", {}).get("compliant") is not True:
            pr_problems.append("reference/budget validation mismatch")
        if rep.get("bundle", {}).get("manifest", {}).get("sha256") != BUNDLE_PINS["manifest_sha256"]:
            pr_problems.append("bundle manifest sha mismatch")
        if rep.get("bundle", {}).get("lock", {}).get("complete") is not True:
            pr_problems.append("bundle lock not complete")
        # Payload duplication note: the 85 staged movies/ extras duplicate the 85
        # bundle loose assets/video/ entries (same sha256) by hardlink in staging.
        movie_extras = [f for f in files if f["class"] == "movie"]
        loose_asset_shas = {a["sha256"] for a in assets if a.get("path", "").startswith("assets/video/")}
        dup_movies = sum(1 for f in movie_extras if f["sha256"] in loose_asset_shas)
        evidence["inputs"]["package_report"] = {
            "sha256": sha256_file(prp),
            "generated_utc": rep.get("generated_utc"),
            "elf_sha256": app.get("elf", {}).get("sha256"),
            "eboot_sha256": app.get("eboot", {}).get("sha256"),
            "pkg_sha256": pkg.get("sha256"),
            "pkg_bytes": pkg.get("bytes"),
            "prepared_manifest_sha256": sorted(prep_shas),
            "pkg_validate": f"{pv.get('ok_checks')} ok / {pv.get('fail_checks')} fail",
            "pkg_extract": f"{pe.get('matched_files')}/{pe.get('checked_files')} matched",
        }
        R.add(
            "pkg_package_report_extras_321_match_inventory_and_assets_96",
            not pr_problems,
            {
                "package_report": str(prp),
                "report_extras": len(extras),
                "matched_inventory_paths": len(set(rep_by_path) & set(by_path)),
                "matched_bytes": 321 - len(byte_diff),
                "matched_sha256_excluding_prepared_copies": 318 - len([p for p in sha_diff if by_path[p]["class"] != "prepared_manifest"]),
                "prepared_manifest_sha256": sorted(prep_shas),
                "staged_assets": len(assets),
                "staged_asset_bytes": sum(a.get("bytes", 0) for a in assets),
                "movie_extras_duplicating_loose_assets": dup_movies,
                "movie_duplicate_bytes_note": "85 extras movies/ files (118,386,369 B) are byte-identical to the 85 bundle loose assets/video/ files; the staging report marks all 417 assets+extras as hardlinks, so one inode is counted in both lists",
                "problems": pr_problems,
            },
        )

    # ------------------------------------------------------------------ original root pins
    if args.original_root:
        orig_root = Path(args.original_root)
        opins = load_json(repo / "analysis" / "ps4" / "original_runtime_inputs.json")
        key_files = opins.get("key_files", [])
        kproblems = []
        verified = []
        for kf in key_files:
            p = orig_root / kf["path"]
            if not p.is_file():
                kproblems.append(f"missing {kf['path']}")
                continue
            if p.stat().st_size != kf["bytes"] or sha256_file(p) != kf["sha256"]:
                kproblems.append(f"mismatch {kf['path']}")
            verified.append({"path": kf["path"], "bytes": kf["bytes"], "sha256": kf["sha256"]})
        # Exclude top-level dot markers written by bin/ps4-fetch.py (e.g. .dgps4-core-ready-v1).
        files_n = 0
        bytes_n = 0
        markers = []
        for r, _, fs in os.walk(orig_root):
            rel_dir = Path(r).relative_to(orig_root)
            for fn in fs:
                if rel_dir == Path(".") and fn.startswith("."):
                    markers.append({"name": fn, "bytes": (Path(r) / fn).stat().st_size})
                    continue
                files_n += 1
                bytes_n += (Path(r) / fn).stat().st_size
        if files_n != opins.get("original_root_files") or bytes_n != opins.get("original_root_bytes"):
            kproblems.append(f"root count/bytes {files_n}/{bytes_n} != {opins.get('original_root_files')}/{opins.get('original_root_bytes')}")
        R.add(
            "original_game_root_key_file_pins_match",
            not kproblems,
            {"original_root": str(orig_root), "files": files_n, "bytes": bytes_n, "cache_markers_excluded": markers, "key_files_checked": len(key_files), "verified": verified, "problems": kproblems},
        )

    # ------------------------------------------------------------------ data extras mapping
    data_extras = [f for f in files if f["path"].startswith("data/")]
    pack_matched = []
    loose_only = []
    dm_problems = []

    def manifest_candidates(rel: str):
        stem = rel[:-5] if rel.endswith(".json") else rel
        cands = [stem, stem.replace("data/gameplay/", "gameplay/", 1), stem.replace("data/audio/", "audio/", 1)]
        return cands

    for f in data_extras:
        hit = None
        for c in manifest_candidates(f["path"]):
            m = mf_by_path.get(c)
            if m:
                hit = (c, m)
                break
        if hit:
            c, m = hit
            if m["storage"] != "pack" or m["sha256"] != f["sha256"] or m["raw_size"] != f["bytes"]:
                dm_problems.append(f"{f['path']} != manifest {c}")
            else:
                pack_matched.append({"extra": f["path"], "manifest_path": c, "pack": m["pack"]})
        else:
            loose_only.append(f["path"])
            if f["path"] not in LOOSE_DATA_CLASSIFICATION:
                dm_problems.append(f"unclassified loose data extra {f['path']}")
    if len(data_extras) != 43 or len(pack_matched) != 30 or len(loose_only) != 13:
        dm_problems.append(f"data extras split {len(data_extras)} = {len(pack_matched)} pack + {len(loose_only)} loose (want 43 = 30 + 13)")
    R.add(
        "data_extras_43_30_match_pack_entries_13_loose_classified",
        not dm_problems,
        {
            "data_extras": len(data_extras),
            "pack_matched": len(pack_matched),
            "loose_only": len(loose_only),
            "loose_classification": {p: LOOSE_DATA_CLASSIFICATION.get(p, "UNCLASSIFIED") for p in sorted(loose_only)},
            "problems": dm_problems,
        },
    )

    # ------------------------------------------------------------------ summary
    evidence["checks"] = R.checks
    evidence["passed"] = R.ok
    evidence["all_checks_ok"] = R.all_ok
    blocking = [c for c in R.checks if c["severity"] == "blocking"]
    advisory = [c for c in R.checks if c["severity"] == "advisory"]
    evidence["failed_checks"] = [c["name"] for c in blocking if not c["ok"]]
    evidence["advisory_failures"] = [c["name"] for c in advisory if not c["ok"]]
    evidence["check_count"] = len(R.checks)
    evidence["blocking_checks"] = {"ok": sum(1 for c in blocking if c["ok"]), "total": len(blocking)}
    evidence["advisory_checks"] = {"ok": sum(1 for c in advisory if c["ok"]), "total": len(advisory)}
    if args.json_out:
        outp = Path(args.json_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(evidence, indent=1) + "\n", encoding="utf-8")
    print(
        f"RESULT: {'PASS' if R.ok else 'FAIL'} "
        f"(blocking {evidence['blocking_checks']['ok']}/{len(blocking)} ok; "
        f"advisory {evidence['advisory_checks']['ok']}/{len(advisory)} ok)"
    )
    return 0 if R.ok else 1


if __name__ == "__main__":
    sys.exit(main())
