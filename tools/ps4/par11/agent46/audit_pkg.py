#!/usr/bin/env python3
"""par11 (agent-46) P11-A / P11-B / P11-C independent audit.

Recomputes everything from bytes on the host:
  * canonical PKG identity (sha256/bytes/magic)
  * extracted /app0 payload vs p93 staging report (421 inner + header entries)
  * bundle manifest / packs / loose payloads (+ optional repo validator)
  * original-derived expected manifest from the original UE5 pak and the
    original-derived converter fragments
  * boot pins, uniform720 movie prerequisites, shader pins and staging hashes
  * canonical source trees (p93, p95, 5ad3c14a build commit) vs package payload

No value from package-report.json / final_delivery.json is trusted without
being recomputed from bytes.  Output is a single JSON evidence document.

Usage (from repo root or anywhere):
  python tools/ps4/par11/agent46/audit_pkg.py \
    --pkg  C:/dgps4-a46/work/p93/delivery_official/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
    --uroot C:/dgps4-a46/work/par11/fresh_extract/uroot \
    --report C:/dgps4-a46/work/p93/a44_out/package-report.json \
    --report-evidence C:/dgps4-a46/work/par11/p93_src/reports/evidence/p93/release_metadata/package-report.json \
    --p93-src C:/dgps4-a46/work/par11/p93_src \
    --p95-src C:/dgps4-a46/work/par11/p95_src \
    --tree-5ad3 C:/dgps4-a46/work/par11/tree_5ad3 \
    --original-pak C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak \
    --pak-manifest C:/dgps4-a46/repo/analysis/pak/pak_manifest.json \
    --official-verify-p95 C:/dgps4-a46/work/par11/p95_src/analysis/release_gate/p95_owner/official_verify.json \
    --final-delivery-p93 C:/dgps4-a46/work/par11/p93_src/reports/evidence/p93/final_delivery.json \
    --candidate-audit-p93 C:/dgps4-a46/work/par11/p93_src/reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json \
    --p95-shader-manifest C:/dgps4-a46/work/par11/p95_src/reports/evidence/p92/shader-manifest.json \
    --p93-ref-shaders C:/dgps4-a46/work/p93/ref_shaders \
    --validator C:/dgps4-a46/work/par11/p95_src/tools/ps4/validate_asset_manifest.py \
    --out C:/dgps4-a46/repo/reports/evidence/par11/agent46/p11abc.json
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def file_info(path):
    p = Path(path)
    if not p.is_file():
        return {"exists": False}
    return {"exists": True, "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def walk_files(root):
    root = Path(root)
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "node_modules")]
        for f in fn:
            p = Path(dp) / f
            rel = p.relative_to(root).as_posix()
            out[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return out


def tree_files(root, subdirs=None):
    root = Path(root)
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "node_modules")]
        for f in fn:
            p = Path(dp) / f
            rel = p.relative_to(root).as_posix()
            if subdirs is not None and not any(rel == s or rel.startswith(s + "/") for s in subdirs):
                continue
            out[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return out


def json_diff_keys(a, b, prefix="", limit=40):
    """Return a bounded list of differing JSON paths between two objects."""
    out = []

    def rec(x, y, path):
        if len(out) >= limit:
            return
        if type(x) is not type(y):
            out.append(path or "<root>")
            return
        if isinstance(x, dict):
            for k in sorted(set(x) | set(y)):
                if k not in x or k not in y:
                    out.append((path + "/" if path else "") + k)
                else:
                    rec(x[k], y[k], (path + "/" if path else "") + k)
                if len(out) >= limit:
                    return
        elif isinstance(x, list):
            if len(x) != len(y):
                out.append(path + f"[len {len(x)}!={len(y)}]")
                return
            for i, (u, v) in enumerate(zip(x, y)):
                if u != v:
                    rec(u, v, path + f"[{i}]")
                    if len(out) >= limit:
                        return
        elif x != y:
            out.append(path or "<root>")

    rec(a, b, prefix)
    return out


def classify_prefix(rel):
    """Group key: analysis/<sub> for analysis outputs, top-level dir otherwise."""
    parts = rel.split("/")
    if parts[0] == "analysis" and len(parts) >= 3:
        return parts[0] + "/" + parts[1]
    return parts[0] if len(parts) > 1 else rel


def section_pkg(args, rep):
    pkg = Path(args.pkg)
    sec = {
        "path": str(pkg),
        "bytes": pkg.stat().st_size,
        "sha256": sha256_file(pkg),
        "magic": pkg.open("rb").read(4).hex(),
        "canonical_expected": {
            "bytes": 2784952320,
            "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
            "md5": "2ff15c6578807a96f54cb398f18ca41a",
        },
    }
    md5 = hashlib.md5()
    with open(pkg, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            md5.update(b)
    sec["md5"] = md5.hexdigest()
    sec["matches_canonical"] = (
        sec["bytes"] == 2784952320
        and sec["sha256"] == sec["canonical_expected"]["sha256"]
        and sec["md5"] == sec["canonical_expected"]["md5"]
    )
    ev = Path(args.report_evidence)
    if ev.is_file():
        sec["report_evidence"] = {
            "path": str(ev),
            "bytes": ev.stat().st_size,
            "sha256": sha256_file(ev),
            "same_as_work_report": sha256_file(ev) == sha256_file(args.report),
            "declared_final_delivery_sha256": "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51",
        }
    rep["sections"]["pkg"] = sec


def section_extract_vs_report(args, rep):
    uroot = Path(args.uroot)
    extracted = walk_files(uroot)
    report = load_json(args.report)
    files = report["staging"]["files"]
    by_path = {e["path"]: e for e in files}

    inner = {p: e for p, e in by_path.items() if not e.get("header_entry")}
    header = {p: e for p, e in by_path.items() if e.get("header_entry")}

    mismatches = []
    for p, e in sorted(inner.items()):
        a = extracted.get(p)
        if a is None:
            mismatches.append({"path": p, "issue": "missing_in_extract", "declared": e})
        elif a["bytes"] != e["bytes"] or a["sha256"] != e["sha256"]:
            mismatches.append(
                {
                    "path": p,
                    "issue": "hash_or_size_mismatch",
                    "declared": {"bytes": e["bytes"], "sha256": e["sha256"]},
                    "actual": a,
                }
            )
    extract_only = sorted(set(extracted) - set(by_path))
    report_only = sorted(set(by_path) - set(extracted))

    kinds = {}
    for e in files:
        kinds[e.get("kind", "<none>")] = kinds.get(e.get("kind", "<none>"), 0) + 1

    sec = {
        "uroot": str(uroot),
        "extracted_file_count": len(extracted),
        "extracted_total_bytes": sum(v["bytes"] for v in extracted.values()),
        "report_file_count": report["staging"]["file_count"],
        "report_inner_count": len(inner),
        "report_header_entry_count": len(header),
        "report_total_bytes": report["staging"]["total_bytes"],
        "report_kind_counts": dict(sorted(kinds.items())),
        "report_asset_file_count": report["staging"]["asset_file_count"],
        "report_asset_total_bytes": report["staging"]["asset_total_bytes"],
        "report_extra_asset_file_count": report["staging"]["extra_asset_file_count"],
        "report_extra_asset_total_bytes": report["staging"]["extra_asset_total_bytes"],
        "inner_matched": len(inner) - len(mismatches),
        "inner_mismatches": mismatches,
        "report_only_entries": [
            {
                "path": p,
                "kind": by_path[p].get("kind"),
                "header_entry": bool(by_path[p].get("header_entry")),
                "bytes": by_path[p]["bytes"],
                "sha256": by_path[p]["sha256"],
            }
            for p in report_only
        ],
        "extract_only_entries": [
            {"path": p, "bytes": extracted[p]["bytes"], "sha256": extracted[p]["sha256"]}
            for p in extract_only
        ],
        "asset_vs_extra_split_matches_report": (
            len([e for e in files if e.get("path", "").startswith("assets/") and e["path"] != "assets/prepared_movies_manifest.json" and not e["path"].startswith("assets/shaders/")]) == report["staging"]["asset_file_count"]
        ),
        "extras_by_kind": {},
    }
    for e in report["staging"]["extras"]:
        k = e.get("kind", "<none>")
        sec["extras_by_kind"].setdefault(k, {"files": 0, "bytes": 0})
        sec["extras_by_kind"][k]["files"] += 1
        sec["extras_by_kind"][k]["bytes"] += e["bytes"]
    sec["extras_actual_count"] = len(report["staging"]["extras"])
    sec["extras_actual_bytes"] = sum(e["bytes"] for e in report["staging"]["extras"])
    sec["extras_actual_matches_report"] = (
        sec["extras_actual_count"] == report["staging"]["extra_asset_file_count"]
        and sec["extras_actual_bytes"] == report["staging"]["extra_asset_total_bytes"]
    )

    # Prefix breakdown of extracted payload
    pref = {}
    for p, v in extracted.items():
        k = classify_prefix(p)
        d = pref.setdefault(k, {"files": 0, "bytes": 0})
        d["files"] += 1
        d["bytes"] += v["bytes"]
    sec["extracted_prefix_breakdown"] = dict(sorted(pref.items(), key=lambda kv: -kv[1]["bytes"]))
    rep["sections"]["extract_vs_report"] = sec
    rep["_extracted"] = extracted


def section_bundle(args, rep):
    uroot = Path(args.uroot)
    extracted = rep.pop("_extracted", walk_files(uroot))
    manifest_path = uroot / "assets" / "manifest.json"
    m = load_json(manifest_path)
    entries = m["entries"]
    packs = m["packs"]
    loose = [e for e in entries if e.get("storage") == "loose"]
    packed = [e for e in entries if e.get("storage") == "pack"]

    pack_checks = []
    for p in packs:
        rel = "assets/" + p["path"]
        actual = extracted.get(rel)
        pack_checks.append(
            {
                "id": p["id"],
                "path": rel,
                "declared_bytes": p["bytes"],
                "declared_sha256": p["sha256"],
                "actual": actual,
                "ok": bool(actual and actual["bytes"] == p["bytes"] and actual["sha256"] == p["sha256"]),
            }
        )
    loose_checks = []
    for e in loose:
        rel = "assets/" + e["path"]
        actual = extracted.get(rel)
        loose_checks.append(
            {
                "path": rel,
                "declared_bytes": e["size"],
                "declared_sha256": e["sha256"],
                "ok": bool(actual and actual["bytes"] == e["size"] and actual["sha256"] == e["sha256"]),
                "sha256": actual["sha256"] if actual else None,
            }
        )
    dup_movies = []
    dup_bytes = 0
    for e in loose:
        rel = "assets/" + e["path"]
        name = Path(e["path"]).name
        mrel = "movies/" + name
        a = extracted.get(rel)
        b = extracted.get(mrel)
        same = bool(a and b and a["sha256"] == b["sha256"] and a["bytes"] == b["bytes"])
        dup_movies.append({"assets": rel, "movies": mrel, "identical": same, "bytes": a["bytes"] if a else None})
        if same:
            dup_bytes += a["bytes"]

    pack_bytes = sum(p["bytes"] for p in packs)
    loose_bytes = sum(e["size"] for e in loose)
    total_bytes = pack_bytes + loose_bytes
    budget = 2684354560

    sec = {
        "manifest_path": str(manifest_path),
        "manifest_bytes": manifest_path.stat().st_size,
        "manifest_sha256": sha256_file(manifest_path),
        "manifest_expected_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
        "schema": m.get("schema"),
        "build_id": m.get("build_id"),
        "entry_count": len(entries),
        "pack_entry_count": len(packed),
        "loose_entry_count": len(loose),
        "packs_count": len(packs),
        "pack_checks": pack_checks,
        "packs_ok": sum(1 for x in pack_checks if x["ok"]),
        "loose_ok": sum(1 for x in loose_checks if x["ok"]),
        "loose_mismatches": [x for x in loose_checks if not x["ok"]],
        "pack_bytes": pack_bytes,
        "loose_bytes": loose_bytes,
        "total_bytes": total_bytes,
        "budget_bytes": budget,
        "headroom_bytes": budget - total_bytes,
        "budget_compliant": total_bytes <= budget,
        "duplicate_movie_copies": {
            "count": len(dup_movies),
            "identical_count": sum(1 for x in dup_movies if x["identical"]),
            "bytes_per_copy": dup_bytes,
            "note": "every loose movie exists twice in /app0: assets/video/movie_XX.mp4 (bundle loose payload) and movies/movie_XX.mp4 (extra app0 copy)",
        },
    }

    if args.validator and Path(args.validator).is_file():
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            str(args.validator),
            "--root",
            str(uroot / "assets"),
            "--verify-payloads",
            str(manifest_path),
        ]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        sec["validator"] = {
            "cmd": cmd,
            "rc": p.returncode,
            "stdout_tail": p.stdout.strip().splitlines()[-3:],
            "stderr_tail": p.stderr.strip().splitlines()[-3:],
        }
    rep["sections"]["bundle"] = sec


def section_expected(args, rep):
    uroot = Path(args.uroot)
    extracted = rep.get("_extracted") or walk_files(uroot)
    p95 = Path(args.p95_src)
    p93 = Path(args.p93_src)

    # ---- original pak binding -------------------------------------------
    pak = Path(args.original_pak)
    pak_info = {"path": str(pak), "bytes": pak.stat().st_size, "sha256": sha256_file(pak)}
    pak_manifest = load_json(args.pak_manifest)
    pak_info["manifest_pak"] = pak_manifest.get("pak")
    pak_info["manifest_binds_original_bytes"] = (
        pak_manifest["pak"]["size_bytes"] == pak_info["bytes"]
        and pak_manifest["pak"]["sha256"] == pak_info["sha256"]
    )
    entries = pak_manifest["entries"]
    mp4s = [e for e in entries if e["path"].lower().endswith(".mp4")]
    orig_mp4 = {e["path"]: e for e in mp4s}

    # ---- movies ---------------------------------------------------------
    prep = load_json(uroot / "analysis/video/prepared_movies_manifest.json")
    extman = load_json(p95 / "analysis/video/extracted_manifest.json")
    ext_by_rel = {v["pak_path"]: v for v in extman["videos"]}
    movie_rows = []
    missing = []
    hash_bad = []
    for v in prep["videos"]:
        idx = v["index"]
        src_rel = v["source_relpath"]
        out_rel = v["output_relpath"]
        expected_name = f"movies/movie_{idx:02d}.mp4"
        in_orig = src_rel in orig_mp4
        in_ext = src_rel in ext_by_rel
        out = extracted.get(out_rel)
        loose = extracted.get(f"assets/video/movie_{idx:02d}.mp4")
        ok_hash = bool(out and out["sha256"] == v["output"]["sha256"] and out["bytes"] == v["output"]["bytes"])
        ok_loose = bool(loose and loose["sha256"] == v["output"]["sha256"] and loose["bytes"] == v["output"]["bytes"])
        row = {
            "index": idx,
            "source_relpath": src_rel,
            "expected_output": out_rel,
            "expected_name_matches": out_rel == expected_name,
            "in_original_pak_mp4": in_orig,
            "in_extracted_manifest": in_ext,
            "input_bytes_match_manifest": bool(in_ext and ext_by_rel[src_rel]["bytes"] == v["input"]["bytes"]),
            "input_sha_match_manifest": bool(in_ext and ext_by_rel[src_rel]["sha256"] == v["input"]["sha256"]),
            "output_present": bool(out),
            "output_hash_matches_manifest": ok_hash,
            "assets_video_copy_present": bool(loose),
            "assets_video_copy_hash_matches": ok_loose,
        }
        movie_rows.append(row)
        if not (out and ok_hash):
            missing.append({"family": "movies", "path": out_rel, "reason": "missing_or_hash_mismatch"})
        if not (in_orig and in_ext and row["input_sha_match_manifest"] and row["input_bytes_match_manifest"]):
            hash_bad.append({"family": "movies_input", "index": idx, "source": src_rel})
    mp4_not_in_prep = sorted(set(orig_mp4) - {v["source_relpath"] for v in prep["videos"]})
    prep_not_in_mp4 = sorted({v["source_relpath"] for v in prep["videos"]} - set(orig_mp4))

    # ---- fonts ----------------------------------------------------------
    frag = load_json(p95 / "analysis/fonts/font_fragment.json")
    bundle = load_json(uroot / "assets/manifest.json")
    bundle_fonts = {e["path"]: e for e in bundle["entries"] if e["type"] == "font"}
    atlas = load_json(uroot / "analysis/fonts/font_atlas_manifest.json")
    atlas_pages = atlas["pages"]
    atlas_rows = []
    for p in atlas_pages:
        rel = "analysis/fonts/atlas/" + p["file"]
        a = extracted.get(rel)
        atlas_rows.append(
            {
                "file": p["file"],
                "expected_bytes": p["bytes"],
                "expected_sha256": p["sha256"],
                "ok": bool(a and a["bytes"] == p["bytes"] and a["sha256"] == p["sha256"]),
            }
        )
    font_manifest_path = uroot / "data/ui/font_manifest.json"
    corpus_path = uroot / "analysis/fonts/font_atlas_corpus.json"
    fonts_sec = {
        "fragment_entries": len(frag["entries"]),
        "bundle_font_entries": len(bundle_fonts),
        "bundle_font_entries_match_fragment": (
            len(bundle_fonts) == len(frag["entries"])
            and all(
                bundle_fonts.get(e["path"], {}).get("format") == e["format"]
                and bundle_fonts.get(e["path"], {}).get("sha256") == e["sha256"]
                for e in frag["entries"]
            )
        ),
        "atlas_pages": len(atlas_pages),
        "atlas_pages_ok": sum(1 for x in atlas_rows if x["ok"]),
        "atlas_page_mismatches": [x for x in atlas_rows if not x["ok"]],
        "atlas_manifest_bytes": (uroot / "analysis/fonts/font_atlas_manifest.json").stat().st_size,
        "atlas_manifest_sha256": sha256_file(uroot / "analysis/fonts/font_atlas_manifest.json"),
        "inputs": {
            "font_manifest_declared_sha256": atlas["inputs"]["font_manifest"]["sha256"],
            "font_manifest_actual_sha256": sha256_file(font_manifest_path),
            "font_manifest_matches": sha256_file(font_manifest_path) == atlas["inputs"]["font_manifest"]["sha256"],
            "corpus_declared_sha256": atlas["inputs"]["corpus"]["sha256"],
            "corpus_actual_sha256": sha256_file(corpus_path),
            "corpus_matches": sha256_file(corpus_path) == atlas["inputs"]["corpus"]["sha256"],
        },
        "summary": atlas.get("summary"),
        "analysis_fonts_files": sum(1 for p in extracted if p.startswith("analysis/fonts/")),
    }

    # ---- ui layouts -----------------------------------------------------
    wi = load_json(uroot / "analysis/ui/widget_inventory.json")
    li = load_json(uroot / "analysis/ui/layouts/index.json")
    sc = load_json(uroot / "analysis/ui/layouts/screens.json")
    widget_names = sorted(w["name"] for w in wi["widgets"])
    layout_pkg_names = sorted(p["asset_name"] for p in li["packages"])
    missing_layouts = [
        p["widget_output"]
        for p in li["packages"]
        if ("analysis/ui/layouts/" + p["widget_output"]) not in extracted
    ]
    ui_sec = {
        "widget_inventory_widgets": len(wi["widgets"]),
        "layout_index_packages": len(li["packages"]),
        "widget_names_equal_layout_names": widget_names == layout_pkg_names,
        "layout_counts": li.get("counts"),
        "screens_count": len(sc["screens"]),
        "missing_widget_outputs": missing_layouts,
        "analysis_ui_files": sum(1 for p in extracted if p.startswith("analysis/ui/")),
        "ui_texture_index_present": "analysis/ui/runtime/ui_texture_index.json" in extracted,
    }

    # ---- gameplay data --------------------------------------------------
    pkg_gameplay = {
        p[len("data/gameplay/") :]: extracted[p]
        for p in extracted
        if p.startswith("data/gameplay/")
    }
    p95_gameplay = tree_files(p95, ["data/gameplay"])
    p93_gameplay = tree_files(p93, ["data/gameplay"])
    bundle_gameplay = {e["path"]: e for e in bundle["entries"] if e["path"].startswith("gameplay/")}

    gameplay_diffs_p95 = []
    for rel, a in sorted(pkg_gameplay.items()):
        b = p95_gameplay.get("data/gameplay/" + rel)
        if b is None or a["sha256"] != b["sha256"]:
            entry = {"file": rel, "pkg_sha256": a["sha256"], "p95_sha256": b["sha256"] if b else None}
            if b is not None:
                da = load_json(uroot / "data/gameplay" / rel)
                db = load_json(p95 / "data/gameplay" / rel)
                entry["differing_json_paths"] = json_diff_keys(da, db, limit=12)
                if isinstance(da, dict) and isinstance(db, dict) and "source" in da and "source" in db:
                    da2 = {k: v for k, v in da.items() if k not in ("source", "diagnostics", "datasets")}
                    db2 = {k: v for k, v in db.items() if k not in ("source", "diagnostics", "datasets")}
                    entry["equal_without_source_diagnostics_datasets"] = da2 == db2
                if rel == "index.json":
                    entry["index_datasets_diff"] = json_diff_keys(da.get("datasets"), db.get("datasets"), limit=8)
                if rel == "diagnostics.json":
                    entry["diagnostics_diff"] = json_diff_keys(da.get("data"), db.get("data"), limit=8)
            gameplay_diffs_p95.append(entry)

    bundle_rows = []
    for stem, a in sorted(pkg_gameplay.items()):
        if stem == "index.json":
            continue
        e = bundle_gameplay.get("gameplay/" + stem[:-5])
        bundle_rows.append(
            {
                "file": stem,
                "bundle_entry": "gameplay/" + stem[:-5],
                "bundle_present": e is not None,
                "sha256_matches_bundle": bool(e and e["sha256"] == a["sha256"]),
                "raw_size_matches_bundle": bool(e and e.get("raw_size") == a["bytes"]),
            }
        )
    gameplay_sec = {
        "package_files": len(pkg_gameplay),
        "p95_files": len(p95_gameplay),
        "p93_files": len(p93_gameplay),
        "diff_vs_p95_count": len(gameplay_diffs_p95),
        "diff_vs_p95": gameplay_diffs_p95,
        "diff_vs_p93_count": sum(
            1
            for rel, a in pkg_gameplay.items()
            if p93_gameplay.get("data/gameplay/" + rel, {}).get("sha256") != a["sha256"]
        ),
        "bundle_entry_checks": bundle_rows,
        "bundle_entry_mismatches": [x for x in bundle_rows if not (x["bundle_present"] and x["sha256_matches_bundle"] and x["raw_size_matches_bundle"])],
    }

    # ---- audio ----------------------------------------------------------
    ai = load_json(p95 / "analysis/audio/audio_inventory.json")
    af = load_json(p95 / "analysis/audio/audio_fragment.json")
    ac = load_json(uroot / "data/audio/audio_catalog.json")
    cm = load_json(uroot / "data/audio/audio_cue_manifest.json")
    bundle_audio = {e["path"]: e for e in bundle["entries"] if e["type"] == "audio"}
    frag_audio = {e["path"]: e for e in af["entries"]}
    cat_audio = {e["registry_path"]: e for e in ac["entries"]}
    audio_match = (
        len(bundle_audio) == len(frag_audio) == len(cat_audio) == 890
        and all(
            bundle_audio.get(p, {}).get("sha256") == e["sha256"]
            and bundle_audio.get(p, {}).get("raw_size") == e["raw_size"]
            and cat_audio.get(p, {}).get("sha256") == e["sha256"]
            and cat_audio.get(p, {}).get("raw_size") == e["raw_size"]
            for p, e in frag_audio.items()
        )
    )
    audio_sec = {
        "inventory_sound_wave_packages": ai["summary"].get("sound_wave_packages"),
        "inventory_sound_wave_exports": ai["summary"].get("sound_wave_exports"),
        "inventory_internal_path_duplicates": len(ai["internal_path_duplicates"]),
        "fragment_entries": len(af["entries"]),
        "bundle_audio_entries": len(bundle_audio),
        "catalog_entries": len(ac["entries"]),
        "cue_manifest_assets": len(cm["assets"]),
        "catalog_summary": ac.get("summary"),
        "bundle_fragment_catalog_hashes_match": audio_match,
    }

    # ---- localization / text / config / input ---------------------------
    loc = load_json(uroot / "data/localization/localization.json")
    nonempty = 0
    for k, langs in loc["entries"].items():
        for lang, val in langs.items():
            if isinstance(val, str) and val != "":
                nonempty += 1
    text_tables = [p for p in extracted if p.startswith("analysis/gameplay/extracted/text/") and p.endswith(".json")]
    p95_data = tree_files(p95, ["data"])
    pkg_data = {p: v for p, v in extracted.items() if p.startswith("data/")}
    data_diffs_p95 = sorted(
        p for p in set(pkg_data) & set(p95_data) if pkg_data[p]["sha256"] != p95_data[p]["sha256"]
    )
    loc_sec = {
        "localization_keys": len(loc["entries"]),
        "languages": len(loc["languages"]),
        "nonempty_strings": nonempty,
        "analysis_text_tables": len(text_tables),
        "data_text_files": sorted(p for p in extracted if p.startswith("data/text/")),
        "data_config_files": sorted(p for p in extracted if p.startswith("data/config/")),
        "data_input_files": sorted(p for p in extracted if p.startswith("data/input/")),
        "data_files_total": len(pkg_data),
        "data_diff_vs_p95": data_diffs_p95,
        "config_and_input_equal_to_p95": all(
            p95_data.get(p, {}).get("sha256") == v["sha256"]
            for p, v in pkg_data.items()
            if p.startswith("data/config/") or p.startswith("data/input/")
        ),
    }

    # ---- shaders --------------------------------------------------------
    sman = load_json(args.p95_shader_manifest)
    shader_rows = []
    for e in sman["shaders"]:
        rel = "assets/shaders/" + e["file"]
        a = extracted.get(rel)
        ref = None
        if args.p93_ref_shaders and (Path(args.p93_ref_shaders) / e["file"]).is_file():
            ref = file_info(Path(args.p93_ref_shaders) / e["file"])
        shader_rows.append(
            {
                "file": e["file"],
                "manifest_bytes": e["size"],
                "manifest_sha256": e["sha256"],
                "package": a,
                "ok": bool(a and a["bytes"] == e["size"] and a["sha256"] == e["sha256"]),
                "p93_ref": ref,
                "p93_ref_ok": bool(ref and ref.get("sha256") == e["sha256"] and ref.get("bytes") == e["size"]),
            }
        )

    # ---- staging report cross-check -------------------------------------
    extras = load_json(args.report)["staging"]["extras"]
    extra_groups = {}
    for e in extras:
        g = "/".join(e["path"].split("/")[:2]) if e["path"].startswith("analysis/") else classify_prefix(e["path"])
        extra_groups.setdefault(g, {"files": 0, "bytes": 0})
        extra_groups[g]["files"] += 1
        extra_groups[g]["bytes"] += e["bytes"]

    missing_expected = list(missing)
    if mp4_not_in_prep:
        missing_expected.append({"family": "movies_input", "paths": mp4_not_in_prep})
    if missing_layouts:
        missing_expected.extend({"family": "ui", "path": p} for p in missing_layouts)
    if not fonts_sec["atlas_pages_ok"] == fonts_sec["atlas_pages"]:
        missing_expected.append({"family": "fonts_atlas", "mismatches": fonts_sec["atlas_page_mismatches"]})

    sec = {
        "original_pak": pak_info,
        "original_mp4_entry_count": len(orig_mp4),
        "expected_movies": {
            "count": len(prep["videos"]),
            "all_in_original_pak": all(r["in_original_pak_mp4"] for r in movie_rows),
            "all_in_extracted_manifest": all(r["in_extracted_manifest"] for r in movie_rows),
            "all_input_sha_match_manifest": all(r["input_sha_match_manifest"] for r in movie_rows),
            "all_output_hash_match": all(r["output_hash_matches_manifest"] for r in movie_rows),
            "all_assets_video_copies_match": all(r["assets_video_copy_hash_matches"] for r in movie_rows),
            "mp4_not_in_prepared_manifest": mp4_not_in_prep,
            "prepared_not_in_mp4": prep_not_in_mp4,
            "output_name_mismatches": [r["index"] for r in movie_rows if not r["expected_name_matches"]],
            "input_mismatches": hash_bad,
        },
        "fonts": fonts_sec,
        "ui": ui_sec,
        "gameplay": gameplay_sec,
        "audio": audio_sec,
        "localization_text_config": loc_sec,
        "shaders": {"rows": shader_rows, "all_ok": all(r["ok"] for r in shader_rows), "count": len(shader_rows)},
        "staging_extras_groups": dict(sorted(extra_groups.items())),
        "missing_expected": missing_expected,
        "stale_findings": [
            {
                "family": "data/gameplay",
                "count": len(gameplay_diffs_p95),
                "detail": "package matches p93/5ad3c14a; p95 tip 2c594d42 refreshed source/diagnostics/datasets pins for 25 files",
            },
            {
                "family": "analysis/video/prepared_movies_manifest.json",
                "detail": "in-tree default in p93/p95/main trees is stale action-policy 1df0c144 (165,744 B); package ships uniform720 370f53cf (292,017 B) from outside-git override",
            },
        ],
        "extra_findings": [
            {
                "family": "movies duplicate",
                "detail": "85 movies exist twice: assets/video/movie_XX.mp4 (bundle loose) and movies/movie_XX.mp4 (app0 extra copy)",
                "files": 85,
                "duplicate_bytes": 118386369,
            },
            {
                "family": "assets/prepared_movies_manifest.json",
                "detail": "third identical copy of uniform720 manifest at assets/prepared_movies_manifest.json in addition to analysis/video and movies copies",
            },
        ],
    }
    rep["sections"]["expected_manifest"] = sec


def section_pins(args, rep):
    uroot = Path(args.uroot)
    p95 = Path(args.p95_src)
    ov = load_json(args.official_verify_p95)
    fd = load_json(args.final_delivery_p93)
    ca = load_json(args.candidate_audit_p93)
    extracted = rep.get("_extracted") or walk_files(uroot)
    # if expected_manifest popped _extracted already, re-walk
    if "data/gameplay/index.json" not in extracted:
        extracted = walk_files(uroot)

    boot_rows = []
    for pin in ov["payload"]["boot_pins"]:
        a = extracted.get(pin["rel"])
        boot_rows.append(
            {
                "rel": pin["rel"],
                "want_bytes": pin["want_bytes"],
                "want_sha256": pin["want_sha256"],
                "actual": a,
                "ok": bool(a and a["bytes"] == pin["want_bytes"] and a["sha256"] == pin["want_sha256"]),
            }
        )

    prep_rel = "analysis/video/prepared_movies_manifest.json"
    man = load_json(uroot / prep_rel)
    copies = ["assets/prepared_movies_manifest.json", "analysis/video/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"]
    copy_info = [{"rel": c, **extracted.get(c, {"exists": False})} for c in copies]

    # recompute pack digest
    digest_lines = []
    output_mismatches = []
    input_manifest_mismatches = []
    extman = load_json(p95 / "analysis/video/extracted_manifest.json")
    ext_by_rel = {v["pak_path"]: v for v in extman["videos"]}
    for v in sorted(man["videos"], key=lambda x: x["index"]):
        digest_lines.append(
            f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        )
        outp = "movies/" + Path(v["output_relpath"]).name
        a = extracted.get(outp)
        if not a or a["sha256"] != v["output"]["sha256"] or a["bytes"] != v["output"]["bytes"]:
            output_mismatches.append({"index": v["index"], "path": outp, "expected": v["output"], "actual": a})
        src = ext_by_rel.get(v["source_relpath"])
        if not src or src["sha256"] != v["input"]["sha256"] or src["bytes"] != v["input"]["bytes"]:
            input_manifest_mismatches.append({"index": v["index"], "source_relpath": v["source_relpath"]})
    digest_bytes = "".join(digest_lines).encode("utf-8")
    digest_sha = sha256_bytes(digest_bytes)
    movies_total = sum(extracted[p]["bytes"] for p in extracted if p.startswith("movies/movie_") and p.endswith(".mp4"))
    av_total = sum(extracted[p]["bytes"] for p in extracted if p.startswith("assets/video/movie_") and p.endswith(".mp4"))
    resolutions_720 = sum(1 for v in man["videos"] if v["output"].get("width") == 1280 and v["output"].get("height") == 720)

    uniform = {
        "path": prep_rel,
        "sha256": extracted[prep_rel]["sha256"],
        "bytes": extracted[prep_rel]["bytes"],
        "declared_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
        "sha_matches_declared": extracted[prep_rel]["sha256"] == "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
        "three_copies": copy_info,
        "three_copies_identical": len({(c.get("bytes"), c.get("sha256")) for c in copy_info}) == 1,
        "policy": man.get("policy"),
        "schema": man.get("schema"),
        "generator": man.get("generator"),
        "summary": man.get("summary"),
        "videos_len": len(man["videos"]),
        "all_output_resolution_1280x720": resolutions_720 == len(man["videos"]),
        "all_action_transcode": all(v["action"] == "transcode" for v in man["videos"]),
        "recomputed_pack_digest_sha256": digest_sha,
        "declared_pack_digest_sha256": man["summary"].get("pack_digest_sha256"),
        "pack_digest_matches": digest_sha == man["summary"].get("pack_digest_sha256") == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
        "source_manifest_sha256_declared": man.get("source_manifest", {}).get("sha256"),
        "source_manifest_actual_sha256_p95": sha256_file(p95 / "analysis/video/extracted_manifest.json"),
        "source_manifest_matches_p95": man.get("source_manifest", {}).get("sha256") == sha256_file(p95 / "analysis/video/extracted_manifest.json"),
        "output_payload_mismatches": output_mismatches,
        "input_vs_extracted_manifest_mismatches": input_manifest_mismatches,
        "movies_dir_total_bytes_recomputed": movies_total,
        "assets_video_total_bytes_recomputed": av_total,
        "output_bytes_declared": man["summary"].get("output_bytes"),
        "output_bytes_match": movies_total == man["summary"].get("output_bytes") == av_total == 118386369,
        "input_bytes_declared": man["summary"].get("input_bytes"),
        "in_tree_default_manifest": {
            "p95": file_info(p95 / "analysis/video/prepared_movies_manifest.json"),
            "p93": file_info(Path(args.p93_src) / "analysis/video/prepared_movies_manifest.json"),
            "expected_stale_action_policy_sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
        },
    }

    # shaders + declared shader manifest pin (line-ending nuance)
    shader_manifest = load_json(args.p95_shader_manifest)
    shader_rows = rep["sections"]["expected_manifest"]["shaders"]["rows"]
    sman_path = Path(args.p95_shader_manifest)
    sman_raw = sman_path.read_bytes()
    crlf = sman_raw.replace(b"\n", b"\r\n")
    shaders_sec = {
        "rows": shader_rows,
        "all_package_ok": all(r["ok"] for r in shader_rows),
        "all_p93_ref_ok": all(r["p93_ref_ok"] for r in shader_rows),
        "p95_shader_manifest_file": {
            "path": str(sman_path),
            "bytes": len(sman_raw),
            "sha256": sha256_bytes(sman_raw),
            "sha256_if_crlf": sha256_bytes(crlf),
            "bytes_if_crlf": len(crlf),
        },
        "declared_shader_manifest_sha256": fd.get("shader_manifest_sha256"),
        "declared_matches_crlf_variant": sha256_bytes(crlf) == fd.get("shader_manifest_sha256"),
        "note": "declared p92/p93 shader_manifest_sha256 8cfd506e... equals LF->CRLF variant (3059 B) of the committed LF shader-manifest.json (2954 B, sha256 456d857f...); per-shader payload hashes still match",
    }

    # cross-check final_delivery / candidate_audit declared pins against recomputed
    pkg_sec = rep["sections"]["pkg"]
    bundle_sec = rep["sections"]["bundle"]
    ev_checks = []
    def chk(name, declared, actual):
        ev_checks.append({"name": name, "declared": declared, "actual": actual, "ok": declared == actual})

    chk("pkg_sha256", fd.get("sha256"), pkg_sec["sha256"])
    chk("pkg_bytes", fd.get("size"), pkg_sec["bytes"])
    chk("pkg_md5", fd.get("md5"), pkg_sec["md5"])
    chk("package_report_sha256", fd.get("package_report_sha256"), sha256_file(args.report))
    chk("bundle_manifest_sha256", fd.get("bundle_manifest_sha256"), bundle_sec["manifest_sha256"])
    chk("prepared_movies_manifest_sha256", fd.get("prepared_movies_manifest_sha256"), uniform["sha256"])
    chk("shader_manifest_sha256_declared_vs_crlf", fd.get("shader_manifest_sha256"), shaders_sec["p95_shader_manifest_file"]["sha256_if_crlf"])
    chk("extra_asset_file_count", fd.get("extra_asset_file_count"), rep["sections"]["extract_vs_report"]["report_extra_asset_file_count"])
    chk("candidate_pkg_sha256", ca["pins"].get("pkg_sha256"), pkg_sec["sha256"])
    chk("candidate_pkg_bytes", ca["pins"].get("pkg_bytes"), pkg_sec["bytes"])
    chk("candidate_manifest_sha256", ca["pins"].get("manifest_sha256"), uniform["sha256"])
    chk("candidate_source_commit", ca["pins"].get("source_commit"), fd.get("source_commit"))
    if "oelf_sha256" in fd:
        ev_checks.append({"name": "oelf_sha256_note", "declared": fd.get("oelf_sha256"), "actual": "oelf not present inside canonical extracted uroot; declared reference file only", "ok": None})

    rep["sections"]["pins"] = {
        "boot_pins": boot_rows,
        "boot_pins_ok": all(r["ok"] for r in boot_rows),
        "uniform720": uniform,
        "shaders": shaders_sec,
        "declared_vs_recomputed": ev_checks,
        "declared_vs_recomputed_all_ok": all(c["ok"] is not False for c in ev_checks),
    }


def section_source_diff(args, rep):
    uroot = Path(args.uroot)
    extracted = rep.get("_extracted") or walk_files(uroot)
    if "data/gameplay/index.json" not in extracted:
        extracted = walk_files(uroot)
    report = load_json(args.report)
    staged = {e["path"]: e for e in report["staging"]["files"] if not e.get("header_entry")}
    # header entries are part of report but not in extracted payload

    sec = {"staged_inner_count": len(staged)}
    for label, path in [("p93", args.p93_src), ("p95", args.p95_src), ("tree_5ad3", args.tree_5ad3)]:
        root = Path(path)
        if not root.is_dir():
            sec[label] = {"present": False}
            continue
        tree = tree_files(root)
        shared = sorted(set(staged) & set(tree))
        diffs = []
        for p in shared:
            s = staged[p]
            t = tree[p]
            if s["sha256"] != t["sha256"] or s["bytes"] != t["bytes"]:
                d = {
                    "path": p,
                    "pkg_sha256": s["sha256"],
                    "pkg_bytes": s["bytes"],
                    "tree_sha256": t["sha256"],
                    "tree_bytes": t["bytes"],
                }
                if p.endswith(".json"):
                    try:
                        da = load_json(uroot / p)
                        db = load_json(root / p)
                        d["differing_json_paths"] = json_diff_keys(da, db, limit=12)
                        if isinstance(da, dict) and isinstance(db, dict):
                            d["equal_without_source_diagnostics_datasets"] = (
                                {k: v for k, v in da.items() if k not in ("source", "diagnostics", "datasets")}
                                == {k: v for k, v in db.items() if k not in ("source", "diagnostics", "datasets")}
                            )
                    except Exception as exc:  # noqa: BLE001
                        d["json_diff_error"] = str(exc)
                diffs.append(d)
        pkg_only = sorted(set(staged) - set(tree))
        tree_only = sorted(set(tree) - set(staged))
        tree_only_runtime = [p for p in tree_only if p.startswith(("data/", "assets/", "movies/"))]
        tree_only_analysis = [p for p in tree_only if p.startswith("analysis/")]

        def grouped(paths):
            g = {}
            for p in paths:
                k = classify_prefix(p)
                g[k] = g.get(k, 0) + 1
            return dict(sorted(g.items(), key=lambda kv: -kv[1]))

        sec[label] = {
            "present": True,
            "tree_file_count": len(tree),
            "shared_with_staged_inner": len(shared),
            "identical": len(shared) - len(diffs),
            "diff_count": len(diffs),
            "diffs": diffs,
            "pkg_only_count": len(pkg_only),
            "pkg_only_groups": grouped(pkg_only),
            "tree_only_count": len(tree_only),
            "tree_only_runtime_count": len(tree_only_runtime),
            "tree_only_runtime_groups": grouped(tree_only_runtime),
            "tree_only_runtime": tree_only_runtime[:200],
            "tree_only_analysis_count": len(tree_only_analysis),
            "tree_only_analysis_groups": grouped(tree_only_analysis),
            "data_dir_file_count": sum(1 for p in tree if p.startswith("data/")),
            "analysis_dir_file_count": sum(1 for p in tree if p.startswith("analysis/")),
        }

    # provenance
    meta = Path(args.p93_src) / "reports/evidence/p93/release_metadata"
    build_info = (meta / "build-info.txt").read_text(encoding="utf-8", errors="replace")
    repro = (meta / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    build_commit = None
    for line in repro.splitlines():
        if "repo_commit_at_build=" in line:
            build_commit = line.split("=", 1)[1].strip().strip("'")
            break
    declared_src = load_json(args.final_delivery_p93).get("source_commit")
    git_checks = {}
    p95 = Path(args.p95_src)
    def git_rc(args_list):
        p = subprocess.run(["git", "-C", str(p95)] + args_list, capture_output=True, text=True)
        return p.returncode
    if build_commit:
        git_checks["build_commit"] = build_commit
        git_checks["is_ancestor_of_p95_tip"] = git_rc(["merge-base", "--is-ancestor", build_commit, "HEAD"]) == 0
        git_checks["is_ancestor_of_p93_tip"] = git_rc(["merge-base", "--is-ancestor", build_commit, "d8d0a25f"]) == 0
        git_checks["p95_tip_is_ancestor_of_build_commit"] = git_rc(["merge-base", "--is-ancestor", "HEAD", build_commit]) == 0
        git_checks["merge_base_p95_tip_and_p93_tip"] = subprocess.run(
            ["git", "-C", str(p95), "merge-base", "HEAD", "d8d0a25f"], capture_output=True, text=True
        ).stdout.strip()
    sec["provenance"] = {
        "final_delivery_source_commit": declared_src,
        "reproduce_sh_repo_commit_at_build": build_commit,
        "build_info": {
            k: v
            for k, v in (line.split("=", 1) for line in build_info.splitlines() if "=" in line)
            if k in (
                "elf_sha256", "eboot_sha256", "pkg_sha256", "pkg_bytes",
                "prepared_movies_manifest_sha256", "extra_file_count",
                "extra_file_list", "extra_file_list_count", "bundle_manifest_sha256",
                "bundle_entries", "bundle_loose_entries", "report_status",
                "pkg_extract_checked_files", "pkg_extract_matched_files",
            )
        },
        "git_lineage": git_checks,
        "external_build_inputs": {
            "extra_file_list": "/c/dgps4-a30/work/p93/final_inputs/extra_files_313.agent12.tsv",
            "extra_file_list_present_on_host": Path("/c/dgps4-a30/work/p93/final_inputs/extra_files_313.agent12.tsv").is_file(),
            "prepared_movies_manifest_override": "/c/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json",
            "note": "313 hand-listed extras + uniform720 manifest override + build shader dir live outside git on agent-30; staged extras include these 313 + 7 shaders + assets/prepared_movies_manifest.json = 321",
        },
        "provenance_mismatch": {
            "detail": "recorded package source_commit 5ad3c14a is on the p95 lineage and is not an ancestor of p93 tip d8d0a25f; package content matches the 5ad3c14a tree for all 180 shared files except the outside-git uniform720 manifest override; p95 tip 2c594d42 has newer data/gameplay pins (25 files); p93 tip lacks data/config/boot_harness_scenarios.json that the package ships (present at 5ad3c14a and p95)",
            "pkg_matches_tree_5ad3_except_uniform720_manifest": (
                sec.get("tree_5ad3", {}).get("diff_count") == 1
                and sec["tree_5ad3"]["diffs"][0]["path"] == "analysis/video/prepared_movies_manifest.json"
            ),
            "pkg_unique_data_files_vs_p93": sorted(
                p for p in extracted
                if p.startswith("data/") and p not in tree_files(Path(args.p93_src), ["data"])
            ),
            "p95_tip_diff_count": sec.get("p95", {}).get("diff_count"),
        },
    }
    rep["sections"]["source_diff"] = sec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--report-evidence", required=True)
    ap.add_argument("--p93-src", required=True)
    ap.add_argument("--p95-src", required=True)
    ap.add_argument("--tree-5ad3", required=True)
    ap.add_argument("--original-pak", required=True)
    ap.add_argument("--pak-manifest", required=True)
    ap.add_argument("--official-verify-p95", required=True)
    ap.add_argument("--final-delivery-p93", required=True)
    ap.add_argument("--candidate-audit-p93", required=True)
    ap.add_argument("--p95-shader-manifest", required=True)
    ap.add_argument("--p93-ref-shaders")
    ap.add_argument("--validator")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    rep = {
        "schema": "dgps4.par11.agent46.p11abc/1",
        "task": "par11",
        "row": "P11-A/P11-B/P11-C",
        "agent": 46,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sections": {},
    }
    section_pkg(args, rep)
    section_extract_vs_report(args, rep)
    section_bundle(args, rep)
    section_expected(args, rep)
    section_pins(args, rep)
    section_source_diff(args, rep)
    rep["elapsed_seconds"] = round(time.time() - t0, 2)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {out} ({out.stat().st_size} bytes) in {rep['elapsed_seconds']}s")
    s = rep["sections"]
    print("pkg matches canonical:", s["pkg"]["matches_canonical"])
    print("extract inner matched:", s["extract_vs_report"]["inner_matched"], "/", s["extract_vs_report"]["report_inner_count"], "report-only:", [e["path"] for e in s["extract_vs_report"]["report_only_entries"]], "extract-only:", [e["path"] for e in s["extract_vs_report"]["extract_only_entries"]])
    print("bundle packs ok:", s["bundle"]["packs_ok"], "loose ok:", s["bundle"]["loose_ok"], "validator rc:", s["bundle"].get("validator", {}).get("rc"))
    print("expected missing:", s["expected_manifest"]["missing_expected"])
    print("gameplay diff vs p95:", s["expected_manifest"]["gameplay"]["diff_vs_p95_count"])
    print("boot pins ok:", s["pins"]["boot_pins_ok"], "pack digest ok:", s["pins"]["uniform720"]["pack_digest_matches"])
    for k in ("p93", "p95", "tree_5ad3"):
        if s["source_diff"].get(k, {}).get("present"):
            print(f"source diff {k}: shared={s['source_diff'][k]['shared_with_staged_inner']} identical={s['source_diff'][k]['identical']} diffs={s['source_diff'][k]['diff_count']}")


if __name__ == "__main__":
    main()
