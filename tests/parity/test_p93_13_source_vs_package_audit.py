#!/usr/bin/env python3
"""Tests for tools/parity/p93_13_source_vs_package_audit.py (P93-13, agent-52).

Pure standard library. Builds an in-memory repository fixture (via the tool's
MemoryRepo) whose bundle_v2 metadata, package source tree, staged package
manifest and extracted /app0 are fully consistent, then mutates individual
components to prove each audit section rejects real drift and that the
documented regenerated-manifest override is recorded rather than misflagged.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p93_13_source_vs_package_audit as audit  # noqa: E402

BUNDLE = "bundle-rev"
PKG = "pkg-rev"
SRC = "src-rev"
CAND = "cand-rev"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_BYTES = 12345678
PKG_MAGIC = "7f434e54"

BOOT = b'{"boot": true}\n'
GCONFIG = b'{"gameplay": "config"}\n'
DRINKS = b'{"gameplay": "drinks"}\n'
CENSUS = b'{"pins": "v1"}\n'
EXTRA_NOTE = b'{"note": 1}\n'
STORY_BUNDLE = b'{"story": 1}\n'
STORY_INDEX = b'{"story": "index"}\n'
LOCALIZATION = b'{"loc": 1}\n'
UI_LAYOUTS = b'{"ui": 1}\n'
OLD_PREP = b'{"prepared": "old"}\n'
NEW_PREP = b'{"prepared": "uniform720"}\n'
P20_TRACE = b'{"trace": 1}\n'
MOVIE = b"MOVIE-BYTES-0001"
CORE_PACK = b"CORE-PACK"
DATA_PACK = b"DATA-PACK"


def h64(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def jbytes(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def entries_for_bundle(repo_files: dict[str, bytes]):
    """Minimal bundle manifest entries mapped to the fixture repo files."""
    frag = {
        "gameplay": repo_files["analysis/gameplay/gameplay_fragment.json"],
        "config": repo_files["analysis/config/config_fragment.json"],
        "story": repo_files["analysis/gameplay/story_fragment.json"],
        "localization": repo_files["analysis/localization/localization_fragment.json"],
        "ui": repo_files["analysis/ui/ui_fragment.json"],
    }
    entries = [
        {
            "path": "data/config/boot_config",
            "type": "data",
            "storage": "pack",
            "pack": "core",
            "offset": 0,
            "size": len(BOOT),
            "raw_size": len(BOOT),
            "codec": "none",
            "sha256": sha(BOOT),
        },
        {
            "path": "gameplay/config",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": len(GCONFIG),
            "raw_size": len(GCONFIG),
            "codec": "none",
            "sha256": sha(GCONFIG),
        },
        {
            "path": "gameplay/drinks",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": 40,
            "raw_size": len(DRINKS),
            "codec": "zlib",
            "sha256": sha(b"zlib-drinks"),
        },
        {
            "path": "data/story/scripts",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": 30,
            "raw_size": len(STORY_BUNDLE),
            "codec": "zlib",
            "sha256": sha(b"zlib-story"),
        },
        {
            "path": "data/story/index",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": 30,
            "raw_size": len(STORY_INDEX),
            "codec": "zlib",
            "sha256": sha(b"zlib-story-index"),
        },
        {
            "path": "data/localization/strings",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": 30,
            "raw_size": len(LOCALIZATION),
            "codec": "zlib",
            "sha256": sha(b"zlib-loc"),
        },
        {
            "path": "data/ui/layouts",
            "type": "data",
            "storage": "pack",
            "pack": "data",
            "offset": 0,
            "size": 30,
            "raw_size": len(UI_LAYOUTS),
            "codec": "zlib",
            "sha256": sha(b"zlib-ui"),
        },
        {
            "path": "video/movie_00.mp4",
            "type": "video",
            "storage": "loose",
            "pack": None,
            "offset": None,
            "size": len(MOVIE),
            "raw_size": len(MOVIE),
            "codec": "none",
            "sha256": sha(MOVIE),
        },
    ]
    assert frag  # silence unused warning; fragments are used for lock records
    return entries


def make_fixture():
    revs: dict[str, dict[str, bytes]] = {BUNDLE: {}, PKG: {}, SRC: {}, CAND: {}}

    # --- repo-sourced payload files (identical at SRC and CAND in baseline) ---
    repo_files: dict[str, bytes] = {
        "data/config/boot_config.json": BOOT,
        "data/gameplay/config.json": GCONFIG,
        "data/gameplay/drinks.json": DRINKS,
        "data/gameplay/asset_census.json": CENSUS,
        "analysis/gameplay/extra_note.json": EXTRA_NOTE,
        "analysis/gameplay/story_bundle.json": STORY_BUNDLE,
        "analysis/gameplay/story_index.json": STORY_INDEX,
        "data/localization/localization.json": LOCALIZATION,
        "analysis/ui/runtime/ui_layouts_bundle.json": UI_LAYOUTS,
        "analysis/video/prepared_movies_manifest.json": OLD_PREP,
        "analysis/parity/p20_trace.jsonl": P20_TRACE,
    }
    repo_files["analysis/config/config_fragment.json"] = jbytes(
        {
            "schema": "dg.asset-fragment/1",
            "entries": [
                {"path": "data/config/boot_config", "sha256": sha(BOOT), "raw_size": len(BOOT)}
            ],
        }
    )
    repo_files["analysis/gameplay/gameplay_fragment.json"] = jbytes(
        {
            "schema": "dg.asset-fragment/1",
            "entries": [
                {"path": "gameplay/config", "sha256": sha(GCONFIG), "raw_size": len(GCONFIG)},
                {"path": "gameplay/drinks", "sha256": sha(DRINKS), "raw_size": len(DRINKS)},
            ],
        }
    )
    repo_files["analysis/gameplay/story_fragment.json"] = jbytes(
        {
            "schema": "dg.asset-fragment/1",
            "entries": [{"path": "data/story/scripts"}, {"path": "data/story/index"}],
        }
    )
    repo_files["analysis/localization/localization_fragment.json"] = jbytes(
        {
            "schema": "dg.asset-fragment/1",
            "entries": [
                {"path": "data/localization/strings", "sha256": sha(LOCALIZATION), "raw_size": len(LOCALIZATION)}
            ],
        }
    )
    repo_files["analysis/ui/ui_fragment.json"] = jbytes(
        {
            "schema": "dg.asset-fragment/1",
            "entries": [
                {"path": "data/ui/layouts", "sha256": sha(UI_LAYOUTS), "raw_size": len(UI_LAYOUTS)}
            ],
        }
    )

    # --- bundle v2 metadata ---
    entries = entries_for_bundle(repo_files)
    packs = [
        {"id": "core", "path": "packs/core.dgpack", "bytes": len(CORE_PACK), "sha256": sha(CORE_PACK)},
        {"id": "data", "path": "packs/data.dgpack", "bytes": len(DATA_PACK), "sha256": sha(DATA_PACK)},
    ]
    manifest = {
        "schema": "dg.asset-manifest/1",
        "build_id": "game-bundle-v2",
        "packs": packs,
        "entries": entries,
    }
    manifest_bytes = jbytes(manifest)
    loose = [entries[-1]]
    pack_bytes = sum(p["bytes"] for p in packs)
    loose_bytes = sum(e["size"] for e in loose)
    totals = {"pack_bytes": pack_bytes, "loose_bytes": loose_bytes, "total_bytes": pack_bytes + loose_bytes}
    sums_text = "".join(
        f"{sha(manifest_bytes)}  manifest.json\n".splitlines(True)
        + [f"{p['sha256']}  {p['path']}\n" for p in packs]
        + [f"{e['sha256']}  {e['path']}\n" for e in loose]
    )
    sums_bytes = sums_text.encode("ascii")
    index_bytes = jbytes(
        {
            "algorithm": "sha256",
            "schema": "dg.bundle-sha256-index/1",
            "files": [
                {"bytes": len(manifest_bytes), "path": "manifest.json", "sha256": sha(manifest_bytes)}
            ]
            + [{"bytes": p["bytes"], "path": p["path"], "sha256": p["sha256"]} for p in packs]
            + [{"bytes": e["size"], "path": e["path"], "sha256": e["sha256"]} for e in loose],
        }
    )
    frag_records = [
        {
            "id": "x03",
            "fragment": "analysis/config/config_fragment.json",
            "bytes": len(repo_files["analysis/config/config_fragment.json"]),
            "sha256": sha(repo_files["analysis/config/config_fragment.json"]),
            "entries_in_fragment": 1,
            "entries_included": 1,
        },
        {
            "id": "x05",
            "fragment": "analysis/gameplay/gameplay_fragment.json",
            "bytes": len(repo_files["analysis/gameplay/gameplay_fragment.json"]),
            "sha256": sha(repo_files["analysis/gameplay/gameplay_fragment.json"]),
            "entries_in_fragment": 2,
            "entries_included": 2,
        },
    ]
    lock = {
        "schema": "dg.game-bundle-lock/1",
        "build_id": "game-bundle-v2",
        "complete": True,
        "fragments": frag_records,
        "loose": [{"bytes": e["size"], "path": e["path"], "sha256": e["sha256"]} for e in loose],
        "manifest": {"bytes": len(manifest_bytes), "path": "manifest.json", "sha256": sha(manifest_bytes)},
        "packs": [
            {
                "id": p["id"],
                "path": p["path"],
                "bytes": p["bytes"],
                "sha256": p["sha256"],
                "entries": 3,
                "stored_entries": 3,
                "zlib_entries": 0,
            }
            for p in packs
        ],
        "sha256_index": {"bytes": len(index_bytes), "path": "sha256_index.json", "sha256": sha(index_bytes)},
        "sha256sums": {"bytes": len(sums_bytes), "path": "SHA256SUMS", "sha256": sha(sums_bytes)},
        "totals": {
            "packs": len(packs),
            "entries_total": len(entries),
            "entries_packed": len(entries) - len(loose),
            "entries_loose": len(loose),
            "budget_bytes": 100000,
            "budget_compliant": True,
            "headroom_bytes": 100000 - totals["total_bytes"],
            **totals,
        },
    }
    lock_bytes = jbytes(lock)
    ref = {
        "schema": "dg.ps4-bundle-reference/1",
        "label": "bundle-test-v2",
        "build_id": "game-bundle-v2",
        "counts": {"entries": len(entries), "loose_entries": len(loose), "packs": len(packs)},
        "files": {
            "manifest.json": {"bytes": len(manifest_bytes), "sha256": sha(manifest_bytes)},
            "SHA256SUMS": {"bytes": len(sums_bytes), "sha256": sha(sums_bytes)},
            "bundle_lock.json": {"bytes": len(lock_bytes), "sha256": sha(lock_bytes)},
            "sha256_index.json": {"bytes": len(index_bytes), "sha256": sha(index_bytes)},
        },
        "totals": totals,
    }
    ref_bytes = jbytes(ref)

    common = dict(repo_files)
    common.update(
        {
            "analysis/bundle_v2/manifest.json": manifest_bytes,
            "analysis/bundle_v2/SHA256SUMS": sums_bytes,
            "analysis/bundle_v2/bundle_lock.json": lock_bytes,
            "analysis/bundle_v2/sha256_index.json": index_bytes,
            "analysis/bundle_v2/reference.json": ref_bytes,
        }
    )
    for rev, files in revs.items():
        for path, data in common.items():
            files[path] = data

    # --- package staging ---
    staged = {
        "assets/manifest.json": manifest_bytes,
        "assets/packs/core.dgpack": CORE_PACK,
        "assets/packs/data.dgpack": DATA_PACK,
        "assets/video/movie_00.mp4": MOVIE,
        # extras
        "movies/movie_00.mp4": MOVIE,
        "movies/prepared_movies_manifest.json": NEW_PREP,
        "assets/prepared_movies_manifest.json": NEW_PREP,
        "analysis/video/prepared_movies_manifest.json": NEW_PREP,
        "data/gameplay/config.json": GCONFIG,
        "data/gameplay/drinks.json": DRINKS,
        "data/gameplay/asset_census.json": CENSUS,
        "analysis/gameplay/extra_note.json": EXTRA_NOTE,
        "assets/shaders/test.frag.sb": b"SHADER",
        "analysis/fonts/atlas/font_atlas_000.r8": b"ATLAS",
        # aux
        "eboot.bin": b"EBOOT-BYTES",
        "sce_sys/icon0.png": b"ICON",
        "sce_sys/param.sfo": b"SFO",
        "sce_module/libc.prx": b"LIBC",
        "sce_module/libSceFios2.prx": b"FIOS",
        "sce_sys/about/right.sprx": b"RIGHT",
    }
    fx = {
        "revs": revs,
        "staged": staged,
        "asset_paths": ["assets/manifest.json", "assets/packs/core.dgpack", "assets/packs/data.dgpack", "assets/video/movie_00.mp4"],
        "extra_paths": [
            "movies/movie_00.mp4",
            "movies/prepared_movies_manifest.json",
            "assets/prepared_movies_manifest.json",
            "analysis/video/prepared_movies_manifest.json",
            "data/gameplay/config.json",
            "data/gameplay/drinks.json",
            "data/gameplay/asset_census.json",
            "analysis/gameplay/extra_note.json",
            "assets/shaders/test.frag.sb",
            "analysis/fonts/atlas/font_atlas_000.r8",
        ],
        "aux_paths": [
            ("eboot.bin", "app"),
            ("sce_sys/icon0.png", "icon"),
            ("sce_sys/param.sfo", "generated-sfo"),
            ("sce_module/libc.prx", "toolchain-sample"),
            ("sce_module/libSceFios2.prx", "toolchain-sample"),
            ("sce_sys/about/right.sprx", "toolchain-sample"),
        ],
        "consts": {
            "elf_bytes": 600,
            "elf_sha256": h64("elf-bytes"),
            "oelf_bytes": 700,
            "oelf_sha256": h64("oelf-bytes"),
            "pkg_bytes": PKG_BYTES,
            "pkg_sha256": h64("pkg-bytes"),
            "openorbis_sha256": h64("openorbis"),
            "gp4_sha256": h64("gp4"),
            "reproduce": b"#!/bin/sh\necho reproduce\n",
        },
        "manifest_bytes": manifest_bytes,
    }
    refresh_package(fx)
    return fx


def refresh_package(fx):
    """Re-serialize package-report/final_delivery/build-info/release-manifest."""
    revs = fx["revs"]
    staged = fx["staged"]
    c = fx["consts"]

    assets = [
        {"bytes": len(staged[p]), "kind": "asset", "path": p, "sha256": sha(staged[p])}
        for p in fx["asset_paths"]
    ]
    extras = [
        {"bytes": len(staged[p]), "kind": "extra", "method": "hardlink", "path": p, "sha256": sha(staged[p])}
        for p in fx["extra_paths"]
    ]
    files = list(assets) + list(extras) + [
        {"bytes": len(staged[p]), "kind": kind, "path": p, "sha256": sha(staged[p])}
        for p, kind in fx["aux_paths"]
    ]
    # attach the staged kind for the two known special asset kinds
    for a in assets:
        if a["path"] == "assets/manifest.json":
            a["kind"] = "manifest"
        elif a["path"].startswith("assets/packs/"):
            a["kind"] = "pack"
        elif a["path"].startswith("assets/video/"):
            a["kind"] = "loose"

    bundle_meta = {
        "SHA256SUMS": revs[BUNDLE]["analysis/bundle_v2/SHA256SUMS"],
        "bundle_lock.json": revs[BUNDLE]["analysis/bundle_v2/bundle_lock.json"],
        "sha256_index.json": revs[BUNDLE]["analysis/bundle_v2/sha256_index.json"],
    }
    lock = json.loads(bundle_meta["bundle_lock.json"].decode("utf-8"))
    manifest = json.loads(revs[BUNDLE]["analysis/bundle_v2/manifest.json"].decode("utf-8"))
    ref = json.loads(revs[BUNDLE]["analysis/bundle_v2/reference.json"].decode("utf-8"))

    ax = {
        "bytes": len(staged["analysis/video/prepared_movies_manifest.json"]),
        "sha256": sha(staged["analysis/video/prepared_movies_manifest.json"]),
    }
    assert ax["sha256"] == sha(staged["movies/prepared_movies_manifest.json"])
    pr = {
        "schema": "dg.ps4-package-report/1",
        "status": "ok",
        "mode": "full",
        "dry_run": False,
        "package": {
            "name": PKG_NAME,
            "bytes": c["pkg_bytes"],
            "sha256": c["pkg_sha256"],
            "magic": PKG_MAGIC,
            "gp4": {"sha256": c["gp4_sha256"]},
            "pkg_validate": {"ok_checks": 28, "fail_checks": 0, "exit_code": 0},
            "pkg_listentries": {"entries": 14, "has_icon0_png": True, "has_param_sfo": True},
            "sfo": {"sha256": sha(staged["sce_sys/param.sfo"]), "fields": {"CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00"}},
        },
        "app": {
            "elf": {"bytes": c["elf_bytes"], "sha256": c["elf_sha256"]},
            "eboot": {"bytes": len(staged["eboot.bin"]), "sha256": sha(staged["eboot.bin"])},
            "fself": "created-from-elf",
            "oelf": None,
        },
        "bundle": {
            "counts": {
                "entries": len(manifest["entries"]),
                "loose_entries": len(lock["loose"]),
                "loose_hashes_verified": len(lock["loose"]),
                "packed_entries": len(manifest["entries"]) - len(lock["loose"]),
                "packs": len(manifest["packs"]),
            },
            "aux": {
                name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in bundle_meta.items()
            },
            "lock": {
                "build_id": lock["build_id"],
                "complete": True,
                "fragment_count": len(lock["fragments"]),
                "sha256": sha(bundle_meta["bundle_lock.json"]),
            },
            "manifest": {
                "bytes": len(revs[BUNDLE]["analysis/bundle_v2/manifest.json"]),
                "sha256": sha(revs[BUNDLE]["analysis/bundle_v2/manifest.json"]),
                "schema": manifest["schema"],
            },
            "reference": {
                "reference_label": ref["label"],
                "expected_hashes": {
                    "bundle_lock.json": sha(bundle_meta["bundle_lock.json"]),
                    "manifest.json": sha(revs[BUNDLE]["analysis/bundle_v2/manifest.json"]),
                },
                "reference_meta": {
                    "reference_file_sha256": sha(revs[BUNDLE]["analysis/bundle_v2/reference.json"])
                },
                "reference_verified": True,
            },
            "packs": manifest["packs"],
            "loose": lock["loose"],
        },
        "extra_asset_file_count": len(extras),
        "staging": {
            "asset_file_count": len(assets),
            "extra_asset_file_count": len(extras),
            "file_count": len(files),
            "assets": assets,
            "extras": extras,
            "files": files,
        },
        "validation": {
            "pkg_validate": {"ok_checks": 28, "fail_checks": 0, "exit_code": 0},
            "pkg_listentries": {"entries": 14},
            "pkg_extract": {
                "checked_files": len(files) - 1,
                "matched_files": len(files) - 1,
                "mismatches": [],
                "exit_code": 0,
            },
            "bundle_manifest": {"exit_code": 0},
            "reference_verified": True,
        },
    }
    pr_bytes = jbytes(pr)
    bi = "\n".join(
        [
            f"openorbis_sha256={c['openorbis_sha256']}",
            f"pkg_name={PKG_NAME}",
            f"pkg_bytes={c['pkg_bytes']}",
            f"pkg_sha256={c['pkg_sha256']}",
            f"elf_bytes={c['elf_bytes']}",
            f"elf_sha256={c['elf_sha256']}",
            f"eboot_bytes={len(staged['eboot.bin'])}",
            f"eboot_sha256={sha(staged['eboot.bin'])}",
            f"oelf_bytes={c['oelf_bytes']}",
            f"oelf_sha256={c['oelf_sha256']}",
            f"prepared_movies_manifest_sha256={ax['sha256']}",
            "",
        ]
    ).encode("utf-8")
    fd = {
        "schema": "dgps4.p93.final-delivery/1",
        "name": PKG_NAME,
        "bytes": c["pkg_bytes"],
        "sha256": c["pkg_sha256"],
        "magic": PKG_MAGIC,
        "source_commit": SRC,
        "embedded_elf_sha256": c["elf_sha256"],
        "embedded_elf_bytes": c["elf_bytes"],
        "embedded_eboot_sha256": sha(staged["eboot.bin"]),
        "embedded_oelf_sha256": c["oelf_sha256"],
        "prepared_movies_manifest_sha256": ax["sha256"],
        "package_report_sha256": sha(pr_bytes),
        "bundle_reference_label": ref["label"],
        "bundle_manifest_sha256": sha(revs[BUNDLE]["analysis/bundle_v2/manifest.json"]),
        "bundle_reference_file_sha256": sha(revs[BUNDLE]["analysis/bundle_v2/reference.json"]),
        "openorbis_sha256": c["openorbis_sha256"],
        "extra_asset_file_count": len(extras),
    }
    rm = {
        "schema": "dg.ps4-release-single/1",
        "package": {"name": PKG_NAME, "bytes": c["pkg_bytes"], "sha256": c["pkg_sha256"], "magic": PKG_MAGIC},
        "files": [
            {"name": "package-report.json", "bytes": len(pr_bytes), "sha256": sha(pr_bytes)},
            {"name": "build-info.txt", "bytes": len(bi), "sha256": sha(bi)},
            {"name": "reproduce.sh", "bytes": len(c["reproduce"]), "sha256": sha(c["reproduce"])},
        ],
    }
    revs[PKG][audit.PACKAGE_REPORT_PATH] = pr_bytes
    revs[PKG][audit.BUILD_INFO_PATH] = bi
    revs[PKG][audit.REPRODUCE_PATH] = c["reproduce"]
    revs[PKG][audit.FINAL_DELIVERY_PATH] = jbytes(fd)
    revs[PKG][audit.RELEASE_MANIFEST_PATH] = jbytes(rm)
    fx["pr"] = pr
    fx["fd"] = fd
    fx["rm"] = rm


def fixture_repo(fx):
    return audit.MemoryRepo(fx["revs"])


def run(fx, app0_root=None):
    return audit.run_audit(
        fixture_repo(fx),
        package_rev=PKG,
        bundle_rev=BUNDLE,
        candidate_rev=CAND,
        source_commit=SRC,
        app0_root=app0_root,
    )


def failed_ids(result):
    out = list(result["verdict"]["failed_check_ids"])
    if result["source_vs_bundle"].get("status") == "FAIL":
        out.append("source_vs_bundle")
    return out


class P93SourceVsPackageAuditTests(unittest.TestCase):
    def test_baseline_passes_with_blocked_app0(self):
        fx = make_fixture()
        result = run(fx)
        self.assertEqual(result["verdict"]["overall"], "PASS")
        self.assertEqual(result["verdict"]["executed_checks_fail"], 0)
        self.assertEqual(result["source_vs_bundle"]["status"], "PASS")
        self.assertEqual(result["source_vs_bundle"]["entries_mapped"], 7)
        self.assertEqual(result["source_vs_bundle"]["source_commit"]["pin_checked"], 5)
        self.assertEqual(result["source_vs_bundle"]["candidate_status"], "PASS")
        self.assertEqual(result["extracted_app0"]["status"], "BLOCKED")
        self.assertIn("extracted_app0_byte_diff", result["verdict"]["blocked"])
        self.assertEqual(result["bundle_metadata"]["lock_fragments"]["matched"], 2)
        details = result["package_content"]["details"]
        self.assertEqual(details["extras_breakdown"]["total"], 10)
        self.assertEqual(details["extras_breakdown"]["movies"], 1)
        self.assertEqual(details["extras_breakdown"]["prepared_manifest_copies"], 2)
        self.assertEqual(details["extras_breakdown"]["prepared_manifest_override"], 1)
        self.assertEqual(details["extras_breakdown"]["repo_files"], 4)
        self.assertEqual(details["extras_breakdown"]["shader_binaries"], 1)
        self.assertEqual(details["extras_breakdown"]["font_atlas_pages"], 1)
        self.assertEqual(len(details["prepared_manifest_override"]), 1)
        ov = details["prepared_manifest_override"][0]
        self.assertEqual(ov["sha256"], sha(NEW_PREP))
        self.assertEqual(ov["source_commit_sha256"], sha(OLD_PREP))
        self.assertEqual(ov["candidate"], "same")
        self.assertEqual(details["p16_p20_outputs"]["not_in_package"], 1)
        self.assertTrue(any("staged package overrides repo-tracked" in f for f in result["findings"]))
        self.assertTrue(any("extracted /app0 byte-level diff: BLOCKED" in f for f in result["findings"]))

    def test_baseline_json_is_deterministic_and_host_path_free(self):
        fx = make_fixture()
        a = json.dumps(run(fx), indent=2, sort_keys=True, ensure_ascii=True)
        b = json.dumps(run(fx), indent=2, sort_keys=True, ensure_ascii=True)
        self.assertEqual(a, b)
        self.assertNotIn("C:\\", a)
        self.assertNotIn("C:/", a)
        self.assertNotIn("dgps4-a", a)

    def test_lock_fragment_mismatch_detected(self):
        fx = make_fixture()
        fx["revs"][BUNDLE]["analysis/config/config_fragment.json"] = (
            fx["revs"][BUNDLE]["analysis/config/config_fragment.json"] + b" "
        )
        result = run(fx)
        self.assertIn("lock.fragment_records_match_tree", failed_ids(result))
        self.assertEqual(result["bundle_metadata"]["lock_fragments"]["matched"], 1)
        self.assertEqual(len(result["bundle_metadata"]["lock_fragments"]["mismatches"]), 1)
        self.assertEqual(result["verdict"]["overall"], "MISMATCH")

    def test_repo_extra_mismatch_detected(self):
        fx = make_fixture()
        fx["staged"]["data/gameplay/asset_census.json"] = b'{"pins": "tampered"}\n'
        refresh_package(fx)
        result = run(fx)
        self.assertIn("package.repo_extras_at_source_commit", failed_ids(result))
        self.assertEqual(result["package_content"]["details"]["repo_extras"]["source_commit_mismatch"][0]["path"], "data/gameplay/asset_census.json")

    def test_movie_extra_mismatch_detected(self):
        fx = make_fixture()
        fx["staged"]["movies/movie_00.mp4"] = b"DIFFERENT-MOVIE"
        refresh_package(fx)
        result = run(fx)
        self.assertIn("package.movie_extras_match_loose", failed_ids(result))

    def test_release_manifest_tamper_detected(self):
        fx = make_fixture()
        rm = copy.deepcopy(fx["rm"])
        rm["files"][0]["sha256"] = "0" * 64
        fx["revs"][PKG][audit.RELEASE_MANIFEST_PATH] = jbytes(rm)
        result = run(fx)
        self.assertIn("release_manifest.files", failed_ids(result))

    def test_embedded_eboot_tamper_detected(self):
        fx = make_fixture()
        fd = copy.deepcopy(fx["fd"])
        fd["embedded_eboot_sha256"] = "0" * 64
        fx["revs"][PKG][audit.FINAL_DELIVERY_PATH] = jbytes(fd)
        result = run(fx)
        self.assertIn("embedded_eboot", failed_ids(result))

    def test_prepared_manifest_sha_chain_tamper_detected(self):
        fx = make_fixture()
        fd = copy.deepcopy(fx["fd"])
        fd["prepared_movies_manifest_sha256"] = "0" * 64
        fx["revs"][PKG][audit.FINAL_DELIVERY_PATH] = jbytes(fd)
        result = run(fx)
        self.assertIn("prepared_movies_manifest", failed_ids(result))

    def test_candidate_drift_is_reported_without_failing_source(self):
        fx = make_fixture()
        fx["revs"][CAND]["data/gameplay/config.json"] = b'{"gameplay": "config-v2"}\n'
        fx["revs"][CAND]["analysis/parity/p20_trace.jsonl"] = b'{"trace": 2}\n'
        result = run(fx)
        svb = result["source_vs_bundle"]
        self.assertEqual(svb["status"], "PASS")
        self.assertEqual(svb["candidate_status"], "CHANGED")
        drifted = {d["source"] for d in svb["drift"]}
        self.assertEqual(drifted, {"data/gameplay/config.json"})
        self.assertEqual(len(svb["candidate"]["sha_mismatch"]), 1)
        self.assertEqual(svb["candidate"]["sha_mismatch"][0]["bundle_path"], "gameplay/config")
        self.assertEqual(result["package_content"]["details"]["p16_p20_outputs"]["changed_since_package"], 1)
        self.assertEqual(result["package_content"]["details"]["repo_extras"]["changed_in_candidate"][0]["path"], "data/gameplay/config.json")
        self.assertEqual(result["verdict"]["overall"], "PASS")

    def test_candidate_fragment_pin_drift_detected(self):
        fx = make_fixture()
        frag = json.loads(fx["revs"][CAND]["analysis/gameplay/gameplay_fragment.json"].decode("utf-8"))
        frag["entries"][0]["sha256"] = "1" * 64
        fx["revs"][CAND]["analysis/gameplay/gameplay_fragment.json"] = jbytes(frag)
        result = run(fx)
        svb = result["source_vs_bundle"]
        self.assertEqual(svb["candidate_status"], "CHANGED")
        self.assertEqual(
            svb["fragment_pins"]["analysis/gameplay/gameplay_fragment.json"]["candidate"], "diff"
        )
        self.assertEqual(
            svb["fragment_pins"]["analysis/gameplay/gameplay_fragment.json"]["source_commit"], "match"
        )

    def test_extracted_app0_pass(self):
        fx = make_fixture()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "uroot"
            for rel, data in fx["staged"].items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            (root / "sce_sys" / "keystone").write_bytes(b"KEYSTONE-ALLOWED-EXTRA")
            result = run(fx, app0_root=root)
        a0 = result["extracted_app0"]
        self.assertEqual(a0["status"], "PASS", a0)
        self.assertEqual(a0["matched"], len(fx["staged"]))
        self.assertEqual(a0["missing_count"], 0)
        self.assertEqual(a0["mismatch_count"], 0)
        self.assertEqual(a0["extra_count"], 1)
        self.assertEqual(a0["unexpected_extra_count"], 0)
        self.assertEqual(result["verdict"]["overall"], "PASS")
        self.assertEqual(result["verdict"]["blocked"], [])

    def test_extracted_app0_mismatch_and_missing(self):
        fx = make_fixture()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "uroot"
            for rel, data in fx["staged"].items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            (root / "data" / "gameplay" / "config.json").write_bytes(b"tampered")
            (root / "assets" / "packs" / "core.dgpack").unlink()
            (root / "rogue.bin").write_bytes(b"unexpected")
            result = run(fx, app0_root=root)
        a0 = result["extracted_app0"]
        self.assertEqual(a0["status"], "FAIL")
        self.assertEqual(a0["mismatch_count"], 1)
        self.assertEqual(a0["mismatches"][0]["path"], "data/gameplay/config.json")
        self.assertEqual(a0["missing_count"], 1)
        self.assertEqual(a0["missing"][0], "assets/packs/core.dgpack")
        self.assertEqual(a0["unexpected_extra_count"], 1)
        self.assertEqual(a0["unexpected_extra"], ["rogue.bin"])
        self.assertEqual(result["verdict"]["overall"], "MISMATCH")

    def test_recorded_p93_evidence_summarized(self):
        fx = make_fixture()
        lv = {
            "verdict": "PASS",
            "ok": True,
            "passed": True,
            "sha256": "a" * 64,
            "bytes": PKG_BYTES,
            "md5": "b" * 32,
            "magic": PKG_MAGIC,
            "checks_total": 3,
            "checks_passed": 3,
            "checks_failed": 0,
            "unrelated_host_path": "C:\\dgps4-a30\\secret",
        }
        le = {
            "all_ok": True,
            "file_count": 5,
            "total_bytes": 10,
            "expected_count": 5,
            "missing": [],
            "mismatch": [],
            "extra": ["sce_sys/keystone"],
            "shader_count": 7,
            "manifests": {
                "movies/prepared_movies_manifest.json": {
                    "ok": True,
                    "sha256": sha(NEW_PREP),
                    "bytes": len(NEW_PREP),
                }
            },
            "uroot": "local_verify\\extract\\uroot",
        }
        fx["revs"][PKG][audit.LIVE_VERIFY_PATH] = jbytes(lv)
        fx["revs"][PKG][audit.LOCAL_EXTRACT_VERIFY_PATH] = jbytes(le)
        result = run(fx)
        rec = result["extracted_app0"]["recorded_evidence"]
        self.assertEqual(rec["live_release_verification"]["checks_passed"], 3)
        self.assertNotIn("unrelated_host_path", rec["live_release_verification"])
        self.assertEqual(rec["local_extract_verify"]["file_count"], 5)
        self.assertNotIn("uroot", rec["local_extract_verify"])
        self.assertTrue(rec["local_extract_verify"]["manifests"]["movies/prepared_movies_manifest.json"]["ok"])
        self.assertNotIn("C:", json.dumps(result))
        self.assertTrue(any("recorded p93 evidence (not re-executed here)" in f for f in result["findings"]))

    def test_missing_app0_root_dir_is_blocked_not_fail(self):
        fx = make_fixture()
        with tempfile.TemporaryDirectory() as td:
            result = run(fx, app0_root=Path(td) / "does-not-exist")
        self.assertEqual(result["extracted_app0"]["status"], "BLOCKED")
        self.assertIn("does not exist", result["extracted_app0"]["detail"])
        self.assertEqual(result["verdict"]["overall"], "PASS")

    def test_bundle_metadata_identity_mismatch_detected(self):
        fx = make_fixture()
        fx["revs"][BUNDLE]["analysis/bundle_v2/reference.json"] = fx["revs"][BUNDLE][
            "analysis/bundle_v2/reference.json"
        ].replace(b"bundle-test-v2", b"bundle-test-v3")
        result = run(fx)
        self.assertIn("bundle_meta.reference.json.identical", failed_ids(result))
        self.assertGreater(result["verdict"]["executed_checks_fail"], 0)
        self.assertEqual(result["verdict"]["overall"], "MISMATCH")


if __name__ == "__main__":
    unittest.main()
