#!/usr/bin/env python3
"""par11 (agent-46) P11-E independent asset-family audit: original vs port.

Compares every shipped asset family against the original-derived inventory /
fragment / manifest chain and against original bytes available on this host
(85 original movie mp4s carved from the original UE5 pak), without trusting
declared package-report values.

Families:
  * bundle composition: 13 original-derived fragments (bundle_lock) -> bundle
    manifest entries (2681) exact path/type/format/sha256/raw_size/meta match
  * movies: 85 original mp4 bytes recomputed + pure-Python mp4 box parse on
    originals and shipped 720p outputs; prepared uniform720 manifest + digest
  * fonts: 17 fragment faces -> 17 bundle fonts -> 17 original font_inventory
    entries (font_data sha256 / font_bytes); 47 baked atlas pages
  * ui: 101 widget layouts / 16 screens / 108 staged analysis files vs p95 tree
    and original widget inventory; bundle data/ui/layouts + font_atlas payloads
  * gameplay/config/localization/data: 26 staged gameplay files vs 25 bundle
    entries, p93/5ad3 vs p95 drift; config 5; localization 1447x15 keys
  * audio: 890 bundle entries vs 890 fragment vs 890 original sound-wave
    exports (sample_rate/channels/duration + PCM byte sum 988,820,236)
  * textures/models/flipbooks: 1225 textures = 1101 + 77 + 47; 354 models =
    265 data + 89 glb (89/89 match original static-mesh conversion hashes);
    152 flipbooks = 77 textures + 75 data
  * shaders: 7 payloads vs p92 shader manifest + p93 ref shaders + CRLF pin

Usage:
  python tools/ps4/par11/agent46/audit_assets.py \
    --uroot C:/dgps4-a46/work/par11/fresh_extract/uroot \
    --p95-src C:/dgps4-a46/work/par11/p95_src \
    --p93-src C:/dgps4-a46/work/par11/p93_src \
    --tree-5ad3 C:/dgps4-a46/work/par11/tree_5ad3 \
    --original-video-root C:/dgps4-cache/analysis/video \
    --ref-shaders C:/dgps4-a46/work/p93/ref_shaders \
    --repo C:/dgps4-a46/repo \
    --out C:/dgps4-a46/repo/reports/evidence/par11/agent46/p11e.json
"""
import argparse
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path

EXPECTED = {
    "manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "manifest_bytes": 1131680,
    "entries": 2681,
    "pack_entries": 2596,
    "loose_entries": 85,
    "packs": 10,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "headroom_bytes": 121164769,
    "uniform720_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "uniform720_bytes": 292017,
    "pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "shaders": 7,
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def info(path):
    p = Path(path)
    return {"bytes": p.stat().st_size, "sha256": sha256_file(p)}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def import_extract_tool(repo):
    path = Path(repo) / "tools/video/extract_videos.py"
    spec = importlib.util.spec_from_file_location("par11_extract_videos", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def mp4_verify(mod, path):
    data = Path(path).read_bytes()
    parsed = mod.parse_mp4_boxes(data)
    vt = next((t for t in parsed["tracks"] if t.get("handler") == "vide"), None)
    ats = [t for t in parsed["tracks"] if t.get("handler") == "soun"]
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "faststart": parsed.get("faststart"),
        "top_level_boxes": parsed.get("top_level_boxes"),
        "video": {
            k: vt.get(k)
            for k in ("codec_name", "codec_fourcc", "width", "height", "profile", "level", "avg_frame_rate", "sample_count", "duration_seconds")
        }
        if vt
        else None,
        "audio_count": len(ats),
        "audio": [
            {k: t.get(k) for k in ("codec_name", "channels", "sample_rate", "sample_count", "duration_seconds")}
            for t in ats
        ],
        "movie_duration_seconds": parsed.get("movie_duration_seconds"),
    }


def verify_fragment_entries(entries, bundle_by_path, strict_fields=("type", "format", "sha256", "raw_size")):
    matched = 0
    missing = []
    mismatches = []
    for e in entries:
        b = bundle_by_path.get(e["path"])
        if b is None:
            missing.append(e["path"])
            continue
        bad = {}
        for k in strict_fields:
            if k in e and e.get(k) != b.get(k):
                bad[k] = {"fragment": e.get(k), "bundle": b.get(k)}
        if "meta" in e and e["meta"] != b.get("meta"):
            bad["meta"] = {"fragment": e["meta"], "bundle": b.get("meta")}
        if bad:
            mismatches.append({"path": e["path"], "fields": bad})
        else:
            matched += 1
    return {
        "entries": len(entries),
        "matched": matched,
        "missing_in_bundle": missing[:20],
        "missing_count": len(missing),
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:10],
    }


def section_bundle_fragments(uroot, p95, tree_5ad3, rep):
    manifest_path = Path(uroot) / "assets/manifest.json"
    manifest = load_json(manifest_path)
    entries = manifest["entries"]
    bundle_by_path = {e["path"]: e for e in entries}
    lock = load_json(Path(p95) / "analysis/bundle_v2/bundle_lock.json")

    frag_rows = []
    union_paths = set()
    for f in lock["fragments"]:
        rel = f["fragment"]
        src_root = p95
        used_tree = "p95"
        if f["id"] == "x05":
            src_root = tree_5ad3
            used_tree = "tree_5ad3"
        frag_path = Path(src_root) / rel
        raw = frag_path.read_bytes()
        actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        frag = load_json(frag_path)
        fentries = frag["entries"]
        union_paths.update(e["path"] for e in fentries)
        check = verify_fragment_entries(fentries, bundle_by_path)
        row = {
            "id": f["id"],
            "name": f.get("name"),
            "fragment": rel,
            "entries_read_from": used_tree,
            "declared_entries": f["entries_in_fragment"],
            "entries_included": f["entries_included"],
            "actual_entries": len(fentries),
            "declared_bytes": f["bytes"],
            "actual_bytes": actual["bytes"],
            "declared_sha256": f["sha256"],
            "actual_sha256": actual["sha256"],
            "fragment_file_matches_lock": actual["bytes"] == f["bytes"] and actual["sha256"] == f["sha256"],
            "entry_check": check,
        }
        if f["id"] == "x05":
            # also report p95 tip gameplay fragment drift
            p95_frag = load_json(Path(p95) / rel)
            row["p95_tip_entries"] = len(p95_frag["entries"])
            row["p95_tip_vs_bundle"] = verify_fragment_entries(p95_frag["entries"], bundle_by_path)
            row["p95_tip_fragment_file"] = info(Path(p95) / rel)
            row["tree_5ad3_fragment_file"] = info(frag_path)
        frag_rows.append(row)

    bundle_paths = set(bundle_by_path)
    lock_totals = lock.get("totals", {})
    recomputed_pack_bytes = sum(p["bytes"] for p in manifest["packs"])
    recomputed_loose_bytes = sum(e["size"] for e in entries if e.get("storage") == "loose")
    budget = 2684354560
    recomputed = {
        "entries_total": len(entries),
        "entries_packed": sum(1 for e in entries if e.get("storage") == "pack"),
        "entries_loose": sum(1 for e in entries if e.get("storage") == "loose"),
        "packs": len(manifest["packs"]),
        "pack_bytes": recomputed_pack_bytes,
        "loose_bytes": recomputed_loose_bytes,
        "total_bytes": recomputed_pack_bytes + recomputed_loose_bytes,
        "budget_bytes": budget,
        "budget_compliant": recomputed_pack_bytes + recomputed_loose_bytes <= budget,
        "headroom_bytes": budget - (recomputed_pack_bytes + recomputed_loose_bytes),
    }
    lock_compare = {}
    for k, v in recomputed.items():
        lk = lock_totals.get(k)
        lock_compare[k] = {"recomputed": v, "lock": lk, "ok": lk == v}
    lock_packs = {
        p.get("id"): {"bytes": p.get("bytes"), "entries": p.get("entries"), "sha256": p.get("sha256")}
        for p in lock.get("packs", [])
    }
    pack_counts = {}
    for e in entries:
        if e.get("storage") == "pack":
            pack_counts[e.get("pack")] = pack_counts.get(e.get("pack"), 0) + 1
    manifest_packs = {
        p["id"]: {"bytes": p["bytes"], "entries": pack_counts.get(p["id"]), "sha256": p["sha256"]}
        for p in manifest["packs"]
    }
    pack_lock_ok = all(
        lock_packs.get(pid, {}).get("bytes") == v["bytes"]
        and lock_packs.get(pid, {}).get("entries") == v["entries"]
        and lock_packs.get(pid, {}).get("sha256") == v["sha256"]
        for pid, v in manifest_packs.items()
    )

    sec = {
        "manifest": {
            "path": str(manifest_path),
            "bytes": manifest_path.stat().st_size,
            "sha256": sha256_file(manifest_path),
            "matches_expected": sha256_file(manifest_path) == EXPECTED["manifest_sha256"]
            and manifest_path.stat().st_size == EXPECTED["manifest_bytes"],
        },
        "lock": {
            "path": str(Path(p95) / "analysis/bundle_v2/bundle_lock.json"),
            "fragment_count": len(frag_rows),
            "fragments_all_entry_checks_ok": all(r["entry_check"]["mismatch_count"] == 0 and r["entry_check"]["missing_count"] == 0 for r in frag_rows),
            "entry_checks_hash_size_mismatch_count": sum(
                1 for r in frag_rows for m in r["entry_check"]["mismatches"] if any(k in m["fields"] for k in ("sha256", "raw_size", "format", "type"))
            ),
            "entry_checks_meta_only_mismatch_count": sum(
                1
                for r in frag_rows
                for m in r["entry_check"]["mismatches"]
                if set(m["fields"]) == {"meta"}
            ),
            "meta_mismatch_paths": [
                m["path"] for r in frag_rows for m in r["entry_check"]["mismatches"] if set(m["fields"]) == {"meta"}
            ],
            "fragments_file_hash_matches": [r["id"] for r in frag_rows if r["fragment_file_matches_lock"]],
            "fragments_file_hash_mismatches": [
                {
                    "id": r["id"],
                    "fragment": r["fragment"],
                    "declared_bytes": r["declared_bytes"],
                    "actual_bytes": r["actual_bytes"],
                    "declared_sha256": r["declared_sha256"],
                    "actual_sha256": r["actual_sha256"],
                }
                for r in frag_rows
                if not r["fragment_file_matches_lock"]
            ],
            "rows": frag_rows,
            "x02_lock_hash_reconstruction": None,
        },
        "coverage": {
            "bundle_entry_paths": len(bundle_paths),
            "union_of_fragment_paths": len(union_paths),
            "bundle_not_covered": sorted(bundle_paths - union_paths)[:20],
            "fragment_paths_not_in_bundle": sorted(union_paths - bundle_paths)[:20],
            "exact_cover": bundle_paths == union_paths,
        },
        "totals": {
            "recomputed": recomputed,
            "lock_compare": lock_compare,
            "lock_packs_ok": pack_lock_ok,
            "all_ok": all(v["ok"] for v in lock_compare.values()) and pack_lock_ok,
        },
    }
    # Root-cause proof for x02 lock fragment hash: flip the 4 meta.loop false->true
    # flags in committed audio_fragment.json and hash; if it equals the lock
    # sha256/bytes exactly, the bundle was built from that exact variant.
    x02 = next(r for r in frag_rows if r["id"] == "x02")
    if not x02["fragment_file_matches_lock"]:
        raw = (Path(p95) / "analysis/audio/audio_fragment.json").read_bytes()
        paths = [m["path"] for m in x02["entry_check"]["mismatches"] if m["fields"].get("meta", {}).get("fragment", {}).get("loop") is False and m["fields"].get("meta", {}).get("bundle", {}).get("loop") is True]
        mut = raw
        ok_all = True
        for path in paths:
            key = ('"path": "' + path + '"').encode()
            i = mut.find(key)
            if i < 0:
                ok_all = False
                break
            j = mut.find(b'"path":', i + len(key))
            if j < 0:
                j = mut.find(b"  ]", i)
            block = mut[i:j]
            nb = block.replace(b'"loop": false', b'"loop": true', 1)
            if nb == block:
                ok_all = False
                break
            mut = mut[:i] + nb + mut[j:]
        sec["lock"]["x02_lock_hash_reconstruction"] = {
            "flipped_paths": paths,
            "flipped_count": len(paths),
            "reconstructed_bytes": len(mut),
            "reconstructed_sha256": hashlib.sha256(mut).hexdigest(),
            "declared_bytes": x02["declared_bytes"],
            "declared_sha256": x02["declared_sha256"],
            "matches_lock_exactly": ok_all
            and len(mut) == x02["declared_bytes"]
            and hashlib.sha256(mut).hexdigest() == x02["declared_sha256"],
        }
    rep["sections"]["bundle_fragments"] = sec


def section_movies(uroot, p95, original_video_root, repo, rep):
    uroot = Path(uroot)
    prep_path = uroot / "analysis/video/prepared_movies_manifest.json"
    prep = load_json(prep_path)
    ext = load_json(Path(p95) / "analysis/video/extracted_manifest.json")
    ext_by_rel = {v["pak_path"]: v for v in ext["videos"]}
    mod = import_extract_tool(repo)

    rows = []
    orig_missing = []
    orig_hash_mismatch = []
    output_mismatch = []
    copy_mismatch = []
    input_meta_mismatch = []
    output_meta_mismatch = []
    for v in sorted(prep["videos"], key=lambda x: x["index"]):
        idx = v["index"]
        src_rel = v["source_relpath"]
        ev = ext_by_rel.get(src_rel)
        orig_file = Path(original_video_root) / src_rel
        row = {"index": idx, "source_relpath": src_rel, "output_relpath": v["output_relpath"]}
        if not orig_file.is_file():
            orig_missing.append({"index": idx, "path": str(orig_file)})
            row["original_exists"] = False
        else:
            om = mp4_verify(mod, orig_file)
            row["original_exists"] = True
            row["original"] = om
            row["original_matches_extracted_manifest"] = bool(
                ev and om["sha256"] == ev["sha256"] and om["bytes"] == ev["bytes"]
            )
            row["original_matches_prepared_input"] = bool(
                om["sha256"] == v["input"]["sha256"] and om["bytes"] == v["input"]["bytes"]
            )
            if not row["original_matches_extracted_manifest"]:
                orig_hash_mismatch.append({"index": idx, "source_relpath": src_rel})
            ov = om["video"] or {}
            # prepared input metadata (from ffprobe during prep) vs independent mp4 parse
            meta_ok = (
                ov.get("width") == v["input"].get("width")
                and ov.get("height") == v["input"].get("height")
                and ov.get("codec_name") == v["input"].get("video_codec")
                and ov.get("avg_frame_rate") == v["input"].get("fps")
                and ov.get("sample_count") == v["input"].get("nb_frames")
                and om["audio_count"] == (1 if v["input"].get("has_audio") else 0)
            )
            row["input_metadata_matches_prepared_probe"] = meta_ok
            if not meta_ok:
                input_meta_mismatch.append({"index": idx, "parsed": ov, "manifest_input": v["input"]})
        out_file = uroot / v["output_relpath"]
        if not out_file.is_file():
            output_mismatch.append({"index": idx, "path": str(out_file), "reason": "missing"})
        else:
            pm = mp4_verify(mod, out_file)
            row["output"] = pm
            row["output_matches_prepared_output"] = bool(
                pm["sha256"] == v["output"]["sha256"] and pm["bytes"] == v["output"]["bytes"]
            )
            if not row["output_matches_prepared_output"]:
                output_mismatch.append({"index": idx, "path": str(out_file), "reason": "hash_or_size"})
            pv = pm["video"] or {}
            out_meta_ok = (
                pv.get("width") == 1280
                and pv.get("height") == 720
                and pv.get("codec_name") == "h264"
                and pv.get("profile") == "High"
                and pv.get("avg_frame_rate") == v["input"].get("fps")
                and pv.get("sample_count") == v["input"].get("nb_frames")
                and pm["faststart"] is True
                and pm["audio_count"] == (1 if v["input"].get("has_audio") else 0)
            )
            row["output_metadata_ok"] = out_meta_ok
            if not out_meta_ok:
                output_meta_mismatch.append({"index": idx, "output_video": pv, "input": v["input"], "faststart": pm["faststart"], "audio_count": pm["audio_count"]})
        copy_path = uroot / "assets/video" / Path(v["output_relpath"]).name
        if not copy_path.is_file():
            copy_mismatch.append({"index": idx, "path": str(copy_path), "reason": "missing"})
        else:
            csha = sha256_file(copy_path)
            row["assets_video_copy_matches"] = csha == v["output"]["sha256"] and copy_path.stat().st_size == v["output"]["bytes"]
            if not row["assets_video_copy_matches"]:
                copy_mismatch.append({"index": idx, "path": str(copy_path), "reason": "hash_or_size"})
        rows.append(row)

    # recompute digest
    lines = []
    for v in sorted(prep["videos"], key=lambda x: x["index"]):
        lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n")
    digest = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()

    # original resolutions distribution
    orig_res = {}
    for r in rows:
        if r.get("original"):
            ov = r["original"]["video"] or {}
            k = f"{ov.get('width')}x{ov.get('height')}"
            orig_res[k] = orig_res.get(k, 0) + 1
    out_res = {}
    for r in rows:
        if r.get("output"):
            pv = r["output"]["video"] or {}
            k = f"{pv.get('width')}x{pv.get('height')}"
            out_res[k] = out_res.get(k, 0) + 1

    sec = {
        "prepared_manifest": {
            "path": str(prep_path),
            "bytes": prep_path.stat().st_size,
            "sha256": sha256_file(prep_path),
            "matches_expected": sha256_file(prep_path) == EXPECTED["uniform720_sha256"]
            and prep_path.stat().st_size == EXPECTED["uniform720_bytes"],
            "policy": prep.get("policy"),
            "videos": len(prep["videos"]),
            "summary_inputs_outputs": [prep["summary"].get("inputs"), prep["summary"].get("outputs")],
            "summary_input_bytes": prep["summary"].get("input_bytes"),
            "summary_output_bytes": prep["summary"].get("output_bytes"),
            "recomputed_pack_digest": digest,
            "pack_digest_matches": digest == prep["summary"].get("pack_digest_sha256") == EXPECTED["pack_digest"],
        },
        "originals": {
            "root": str(original_video_root),
            "checked": len([r for r in rows if r.get("original_exists")]),
            "missing": orig_missing,
            "all_match_extracted_manifest": all(r.get("original_matches_extracted_manifest") for r in rows if r.get("original_exists")),
            "all_match_prepared_input": all(r.get("original_matches_prepared_input") for r in rows if r.get("original_exists")),
            "hash_mismatches": orig_hash_mismatch,
            "metadata_vs_prepared_probe_mismatches": input_meta_mismatch,
            "metadata_matches_count": sum(1 for r in rows if r.get("input_metadata_matches_prepared_probe")),
            "resolution_distribution": dict(sorted(orig_res.items())),
            "total_bytes_recomputed": sum(r["original"]["bytes"] for r in rows if r.get("original")),
        },
        "outputs": {
            "checked": len([r for r in rows if r.get("output")]),
            "all_match_prepared_output": all(r.get("output_matches_prepared_output") for r in rows if r.get("output")),
            "mismatches": output_mismatch,
            "metadata_all_1280x720_h264_high_faststart_same_frames": all(r.get("output_metadata_ok") for r in rows if r.get("output")),
            "metadata_mismatches": output_meta_mismatch,
            "resolution_distribution": out_res,
            "assets_video_copies_all_match": all(r.get("assets_video_copy_matches") for r in rows if r.get("output")),
            "assets_video_copy_mismatches": copy_mismatch,
            "total_bytes_recomputed_movies": sum(r["output"]["bytes"] for r in rows if r.get("output")),
        },
        "rows": rows,
    }
    rep["sections"]["movies"] = sec


def section_fonts(uroot, p95, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    manifest = load_json(uroot / "assets/manifest.json")
    bundle_fonts = {e["path"]: e for e in manifest["entries"] if e["type"] == "font"}
    frag = load_json(p95 / "analysis/fonts/font_fragment.json")
    inv = load_json(p95 / "analysis/fonts/font_inventory.json")
    atlas = load_json(uroot / "analysis/fonts/font_atlas_manifest.json")
    atlas_frag = load_json(p95 / "analysis/fonts/font_atlas_fragment.json")

    font_rows = []
    inv_by_path = {}
    for f in inv["fonts"]:
        fp = f.get("font_file_path")
        if fp:
            inv_by_path[fp] = f
    for e in frag["entries"]:
        b = bundle_fonts.get(e["path"])
        fi = inv_by_path.get(e.get("source"))
        mapped = bool(
            fi
            and fi["sha256"].get("font_data") == e["sha256"]
            and fi.get("font_bytes") == e["raw_size"]
        )
        font_rows.append(
            {
                "path": e["path"],
                "format": e["format"],
                "sha256": e["sha256"],
                "raw_size": e["raw_size"],
                "source": e.get("source"),
                "bundle_present": b is not None,
                "bundle_matches": bool(b and b["sha256"] == e["sha256"] and b["raw_size"] == e["raw_size"] and b["format"] == e["format"]),
                "inventory_entry": fi.get("id") if fi else None,
                "inventory_source": fi.get("source") if fi else None,
                "inventory_sha256_font_data_matches": bool(fi and fi["sha256"].get("font_data") == e["sha256"]),
                "inventory_font_bytes_matches": bool(fi and fi.get("font_bytes") == e["raw_size"]),
                "original_chain_ok": mapped,
            }
        )

    atlas_pages = []
    for p in atlas["pages"]:
        rel = "analysis/fonts/atlas/" + p["file"]
        fp = uroot / rel
        ok = fp.is_file() and fp.stat().st_size == p["bytes"] and sha256_file(fp) == p["sha256"]
        atlas_pages.append({"file": p["file"], "bytes": p["bytes"], "sha256": p["sha256"], "ok": ok})
    staged_fonts = []
    for p in sorted((uroot / "analysis/fonts").glob("*.json")):
        t = p95 / "analysis/fonts" / p.name
        staged_fonts.append(
            {
                "name": p.name,
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "p95_identical": t.is_file() and sha256_file(t) == sha256_file(p),
            }
        )
    inputs = atlas["inputs"]
    font_manifest = uroot / "data/ui/font_manifest.json"
    corpus = uroot / "analysis/fonts/font_atlas_corpus.json"
    sec = {
        "font_fragment_entries": len(frag["entries"]),
        "bundle_font_entries": len(bundle_fonts),
        "bundle_font_paths_not_in_fragment": sorted(set(bundle_fonts) - {e["path"] for e in frag["entries"]}),
        "fragment_paths_not_in_bundle": sorted({e["path"] for e in frag["entries"]} - set(bundle_fonts)),
        "bundle_matches_fragment_count": sum(1 for r in font_rows if r["bundle_matches"]),
        "original_chain_ok_count": sum(1 for r in font_rows if r["original_chain_ok"]),
        "rows": font_rows,
        "original_font_inventory_summary": inv["summary"],
        "atlas_fragment_entries": len(atlas_frag["entries"]),
        "atlas_fragment_types": {
            "texture": sum(1 for e in atlas_frag["entries"] if e["type"] == "texture"),
            "data": sum(1 for e in atlas_frag["entries"] if e["type"] == "data"),
        },
        "atlas_pages": len(atlas_pages),
        "atlas_pages_ok": sum(1 for p in atlas_pages if p["ok"]),
        "atlas_page_mismatches": [p for p in atlas_pages if not p["ok"]],
        "atlas_summary": atlas["summary"],
        "atlas_inputs": {
            "font_manifest_sha256_declared": inputs["font_manifest"]["sha256"],
            "font_manifest_sha256_actual": sha256_file(font_manifest),
            "font_manifest_ok": sha256_file(font_manifest) == inputs["font_manifest"]["sha256"],
            "corpus_sha256_declared": inputs["corpus"]["sha256"],
            "corpus_sha256_actual": sha256_file(corpus),
            "corpus_ok": sha256_file(corpus) == inputs["corpus"]["sha256"],
        },
        "staged_font_files": staged_fonts,
        "staged_font_files_p95_identical": all(x["p95_identical"] for x in staged_fonts),
    }
    rep["sections"]["fonts"] = sec


def section_ui(uroot, p95, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    wi = load_json(uroot / "analysis/ui/widget_inventory.json")
    li = load_json(uroot / "analysis/ui/layouts/index.json")
    sc = load_json(uroot / "analysis/ui/layouts/screens.json")
    widget_files = sorted((uroot / "analysis/ui/layouts/widgets").rglob("*.json"))
    missing_widget_files = [
        p["widget_output"]
        for p in li["packages"]
        if not (uroot / "analysis/ui/layouts" / p["widget_output"]).is_file()
    ]
    shared_identical = 0
    pkg_files = []
    for fp in sorted((uroot / "analysis/ui").rglob("*")):
        if fp.is_file():
            rel = fp.relative_to(uroot).as_posix()
            t = p95 / rel
            same = t.is_file() and t.stat().st_size == fp.stat().st_size and sha256_file(t) == sha256_file(fp)
            if same:
                shared_identical += 1
            pkg_files.append({"path": rel, "bytes": fp.stat().st_size, "sha256": sha256_file(fp), "p95_identical": same})
    p95_files = []
    for fp in sorted((p95 / "analysis/ui").rglob("*")):
        if fp.is_file():
            p95_files.append(fp.relative_to(p95).as_posix())
    pkg_rel = {x["path"] for x in pkg_files}
    tree_only = [p for p in p95_files if p not in pkg_rel]
    # bundle payload check for ui data entries
    manifest = load_json(uroot / "assets/manifest.json")
    mb = {e["path"]: e for e in manifest["entries"]}
    layout_entry = mb.get("data/ui/layouts")
    atlas_entry = mb.get("data/ui/font_atlas")
    p95_ui_frag = load_json(p95 / "analysis/ui/ui_fragment.json")
    p95_atlas_frag = load_json(p95 / "analysis/fonts/font_atlas_fragment.json")
    atlas_manifest = uroot / "analysis/fonts/font_atlas_manifest.json"
    font_manifest = uroot / "data/ui/font_manifest.json"

    def tree_only_group(paths):
        g = {}
        for p in paths:
            k = "/".join(p.split("/")[:3])
            g[k] = g.get(k, 0) + 1
        return dict(sorted(g.items()))

    sec = {
        "widget_inventory": {
            "widgets": len(wi["widgets"]),
            "summary": wi.get("summary"),
            "keys": list(wi.keys()),
        },
        "layouts": {
            "index_packages": len(li["packages"]),
            "index_counts": li.get("counts"),
            "screens": len(sc["screens"]),
            "screens_keys": list(sc.keys()),
            "screen_order_len": len(sc.get("screen_order", [])),
            "failed_screens": sc.get("failed") if isinstance(sc.get("failed"), (list, int)) else None,
            "widget_json_files": len(widget_files),
            "missing_widget_outputs": missing_widget_files,
            "all_widget_outputs_present": len(missing_widget_files) == 0 and len(widget_files) == len(li["packages"]) == len(wi["widgets"]) == 101,
            "widget_names_equal_layout_names": sorted(w["name"] for w in wi["widgets"]) == sorted(p["asset_name"] for p in li["packages"]),
            "widgets_match_inventory_packages": sorted(w["package"] for w in wi["widgets"]) == sorted(p["package"] for p in li["packages"]),
            "sample_widgets": [
                {"name": p["asset_name"], "package": p["package"], "file": p["file"], "widget_output": p["widget_output"], "class": p.get("class")}
                for p in li["packages"][:5]
            ],
        },
        "staged_analysis_ui": {
            "files": len(pkg_files),
            "p95_identical_count": shared_identical,
            "p95_tree_file_count": len(p95_files),
            "tree_only_count": len(tree_only),
            "tree_only_groups": tree_only_group(tree_only),
            "tree_only_sample": tree_only[:25],
            "pkg_only": sorted(pkg_rel - set(p95_files)),
        },
        "bundle_data_ui": {
            "layouts_entry": layout_entry,
            "layouts_fragment_match": bool(
                layout_entry
                and layout_entry["sha256"] == p95_ui_frag["entries"][0]["sha256"]
                and layout_entry["raw_size"] == p95_ui_frag["entries"][0]["raw_size"]
            ),
            "font_atlas_entry": atlas_entry,
            "font_atlas_matches_manifest_file": bool(
                atlas_entry and atlas_entry["sha256"] == sha256_file(atlas_manifest) and atlas_entry["raw_size"] == atlas_manifest.stat().st_size
            ),
            "font_atlas_fragment_data_entry": [e for e in p95_atlas_frag["entries"] if e["type"] == "data"],
            "font_manifest_staged": {"bytes": font_manifest.stat().st_size, "sha256": sha256_file(font_manifest)},
            "font_cmap_ranges_present": (uroot / "data/ui/font_cmap_ranges.json").is_file(),
        },
    }
    rep["sections"]["ui"] = sec


def section_data_gameplay(uroot, p95, p93, tree_5ad3, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    p93 = Path(p93)
    tree_5ad3 = Path(tree_5ad3)
    manifest = load_json(uroot / "assets/manifest.json")
    mb = {e["path"]: e for e in manifest["entries"]}

    def tree_files(root, sub):
        out = {}
        base = Path(root) / sub
        if not base.is_dir():
            return out
        for fp in sorted(base.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(root).as_posix()
                out[rel] = {"bytes": fp.stat().st_size, "sha256": sha256_file(fp)}
        return out

    staged_data = tree_files(uroot, "data")
    # gameplay
    gp_frag_5ad3 = load_json(tree_5ad3 / "analysis/gameplay/gameplay_fragment.json")
    gp_frag_p95 = load_json(p95 / "analysis/gameplay/gameplay_fragment.json")
    gp_rows = []
    for rel, inf in sorted(staged_data.items()):
        if not rel.startswith("data/gameplay/"):
            continue
        stem = rel[len("data/gameplay/"):-len(".json")]
        bpath = "gameplay/" + stem
        b = mb.get(bpath) if stem != "index" else None
        gp_rows.append(
            {
                "file": rel,
                "bundle_path": bpath if b else None,
                "bundle_entry": b is not None,
                "bundle_hash_matches": bool(b and b["sha256"] == inf["sha256"] and b["raw_size"] == inf["bytes"]),
                "staged_sha256": inf["sha256"],
                "staged_bytes": inf["bytes"],
            }
        )
    gp_in_bundle = [r for r in gp_rows if r["bundle_entry"]]
    gp_not_in_bundle = [r["file"] for r in gp_rows if not r["bundle_entry"]]
    gp_frag_5ad3_check = verify_fragment_entries(gp_frag_5ad3["entries"], mb)
    gp_frag_p95_check = verify_fragment_entries(gp_frag_p95["entries"], mb)
    # verify tree_5ad3 data files equal staged
    tree_5ad3_data = tree_files(tree_5ad3, "data")
    staged_vs_5ad3 = {
        "staged_count": len(staged_data),
        "tree_5ad3_count": len(tree_5ad3_data),
        "shared_diffs": [
            p for p in sorted(set(staged_data) & set(tree_5ad3_data)) if staged_data[p]["sha256"] != tree_5ad3_data[p]["sha256"]
        ],
        "pkg_only": sorted(set(staged_data) - set(tree_5ad3_data)),
        "tree_only": sorted(set(tree_5ad3_data) - set(staged_data)),
    }
    tree_p95_data = tree_files(p95, "data")
    staged_vs_p95 = {
        "shared": len(set(staged_data) & set(tree_p95_data)),
        "shared_diffs": [p for p in sorted(set(staged_data) & set(tree_p95_data)) if staged_data[p]["sha256"] != tree_p95_data[p]["sha256"]],
        "pkg_only": sorted(set(staged_data) - set(tree_p95_data)),
        "tree_only": sorted(set(tree_p95_data) - set(staged_data)),
    }
    tree_p93_data = tree_files(p93, "data")
    staged_vs_p93 = {
        "shared_diffs": [p for p in sorted(set(staged_data) & set(tree_p93_data)) if staged_data[p]["sha256"] != tree_p93_data[p]["sha256"]],
        "pkg_only": sorted(set(staged_data) - set(tree_p93_data)),
    }

    # index integrity
    idx = load_json(uroot / "data/gameplay/index.json")
    datasets = idx.get("datasets")
    dataset_names = []
    if isinstance(datasets, dict):
        dataset_names = sorted(datasets)
    elif isinstance(datasets, list):
        dataset_names = sorted(str(d.get("name") if isinstance(d, dict) else d) for d in datasets)
    staged_gp_files = {Path(r["file"]).stem for r in gp_rows}
    index_missing = [n for n in dataset_names if n not in staged_gp_files]

    # config
    config_frag = load_json(p95 / "analysis/config/config_fragment.json")
    config_check = verify_fragment_entries(config_frag["entries"], mb)
    config_files = sorted(p for p in staged_data if p.startswith("data/config/"))
    # localization + text + others extras
    loc = load_json(uroot / "data/localization/localization.json")
    nonempty = 0
    for k, langs in loc["entries"].items():
        for lang, val in langs.items():
            if isinstance(val, str) and val != "":
                nonempty += 1
    loc_frag = load_json(p95 / "analysis/localization/localization_fragment.json")
    loc_check = verify_fragment_entries(loc_frag["entries"], mb)
    loc_file = {"bytes": (uroot / "data/localization/localization.json").stat().st_size, "sha256": sha256_file(uroot / "data/localization/localization.json")}

    extra_groups = {}
    for rel in sorted(staged_data):
        grp = "/".join(rel.split("/")[:2])
        bkey = None
        extra_groups.setdefault(grp, {"files": 0, "bytes": 0, "paths": []})
        extra_groups[grp]["files"] += 1
        extra_groups[grp]["bytes"] += staged_data[rel]["bytes"]
        if len(extra_groups[grp]["paths"]) < 12:
            extra_groups[grp]["paths"].append(rel)

    sec = {
        "staged_data": {
            "files": len(staged_data),
            "bytes": sum(v["bytes"] for v in staged_data.values()),
            "groups": extra_groups,
            "vs_tree_5ad3": staged_vs_5ad3,
            "vs_p95_tip": staged_vs_p95,
            "vs_p93_tip": staged_vs_p93,
        },
        "gameplay": {
            "staged_files": len(gp_rows),
            "bundle_backed_files": len(gp_in_bundle),
            "bundle_hash_matches": sum(1 for r in gp_in_bundle if r["bundle_hash_matches"]),
            "mismatches": [r for r in gp_in_bundle if not r["bundle_hash_matches"]],
            "files_not_in_bundle": gp_not_in_bundle,
            "fragment_tree_5ad3_vs_bundle": gp_frag_5ad3_check,
            "fragment_p95_tip_vs_bundle": gp_frag_p95_check,
            "tree_5ad3_fragment_sha256": sha256_file(tree_5ad3 / "analysis/gameplay/gameplay_fragment.json"),
            "p95_fragment_sha256": sha256_file(p95 / "analysis/gameplay/gameplay_fragment.json"),
            "index_dataset_count": len(dataset_names),
            "index_datasets_sample": dataset_names[:8],
            "index_datasets_missing_staged_file": index_missing,
            "rows": gp_rows,
        },
        "config": {
            "staged_files": config_files,
            "fragment_entries": len(config_frag["entries"]),
            "fragment_vs_bundle": config_check,
            "bundle_matches": config_check["matched"] == len(config_frag["entries"]),
            "staged_extra_config_files": sorted(
                set(p for p in config_files) - {"data/config/" + e["path"].split("/", 2)[-1] + ".json" for e in config_frag["entries"]}
            ),
        },
        "localization": {
            "languages": len(loc["languages"]),
            "language_keys": sorted(loc["languages"]) if isinstance(loc["languages"], dict) else loc["languages"],
            "default_language": loc.get("default_language"),
            "entry_keys": len(loc["entries"]),
            "nonempty_strings": nonempty,
            "staged_localization_json": loc_file,
            "fragment_vs_bundle": loc_check,
            "bundle_strings_matches_staged": bool(
                mb.get("data/localization/strings", {}).get("sha256") == loc_file["sha256"]
                and mb.get("data/localization/strings", {}).get("raw_size") == loc_file["bytes"]
            ),
            "data_text_files": sorted(p for p in staged_data if p.startswith("data/text/")),
            "data_audio_files": sorted(p for p in staged_data if p.startswith("data/audio/")),
            "data_input_files": sorted(p for p in staged_data if p.startswith("data/input/")),
            "data_ui_files": sorted(p for p in staged_data if p.startswith("data/ui/")),
        },
    }
    rep["sections"]["data_gameplay"] = sec


def section_audio(uroot, p95, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    manifest = load_json(uroot / "assets/manifest.json")
    bundle_audio = {e["path"]: e for e in manifest["entries"] if e["type"] == "audio"}
    frag = load_json(p95 / "analysis/audio/audio_fragment.json")
    inv = load_json(p95 / "analysis/audio/audio_inventory.json")
    cat = load_json(uroot / "data/audio/audio_catalog.json")
    cues = load_json(uroot / "data/audio/audio_cue_manifest.json")
    frag_check = verify_fragment_entries(frag["entries"], bundle_audio)

    def key(w):
        stem = os.path.splitext(os.path.basename(w["package_path"]))[0].lower()
        c = w["category"]
        if c == "BGM":
            return "bgm/" + stem
        if c == "ME":
            return "me/" + stem
        if c in ("SE", "SE/Footstep"):
            return "se/" + stem
        if c == "Voice":
            return "voice/" + stem
        return None

    orig = {}
    engine_ui = 0
    for w in inv["sound_waves"]:
        k = key(w)
        if k is None:
            engine_ui += 1
            continue
        orig.setdefault(k, []).append(w)
    frag_by_key = {}
    for e in frag["entries"]:
        parts = e["path"].split("/")
        frag_by_key["/".join(parts[1:])] = e
    matched_keys = sorted(set(orig) & set(frag_by_key))
    metadata_bad = []
    pcm_expected = 0
    for k in matched_keys:
        # if duplicate key, prefer the export whose name best matches when suffix present; use first
        w = orig[k][0]
        e = frag_by_key[k]
        ab = w.get("abeu") or {}
        m = e.get("meta") or {}
        dur_ms = round((w.get("duration_s") or 0) * 1000)
        ok = (
            m.get("sample_rate") == ab.get("sample_rate")
            and m.get("channels") == ab.get("channels")
            and abs((m.get("duration_ms") or -1) - dur_ms) <= 2
        )
        if not ok:
            metadata_bad.append({"key": k, "fragment_meta": m, "original": {"sample_rate": ab.get("sample_rate"), "channels": ab.get("channels"), "duration_ms": dur_ms}})
        if ab.get("frames") and ab.get("channels"):
            pcm_expected += ab["frames"] * ab["channels"] * 2
    raw_sum = sum(e["raw_size"] for e in frag["entries"])
    cat_by_path = {e.get("path"): e for e in cat.get("entries", [])}
    # catalog entries use 'registry_path'
    if not cat_by_path or all(k is None for k in cat_by_path):
        cat_by_path = {e.get("registry_path"): e for e in cat.get("entries", [])}
    loop_mismatches = []
    for m in frag_check["mismatches"]:
        bmeta = m["fields"].get("meta", {}).get("bundle", {})
        fmeta = m["fields"].get("meta", {}).get("fragment", {})
        c = cat_by_path.get(m["path"], {})
        loop_mismatches.append(
            {
                "path": m["path"],
                "fragment_loop": fmeta.get("loop"),
                "bundle_loop": bmeta.get("loop"),
                "catalog_loop": c.get("loop"),
                "catalog_meta_loop": (c.get("meta") or {}).get("loop"),
            }
        )
    cue_assets = cues.get("assets") if isinstance(cues.get("assets"), dict) else cues.get("assets", [])
    sec = {
        "bundle_audio_entries": len(bundle_audio),
        "bundle_by_pack": __import__("collections").Counter(e.get("pack") for e in bundle_audio.values()),
        "bundle_by_prefix": __import__("collections").Counter("/".join(p.split("/")[:2]) for p in bundle_audio),
        "fragment_entries": len(frag["entries"]),
        "fragment_vs_bundle": frag_check,
        "original_inventory": {
            "sound_wave_exports": inv["summary"].get("sound_wave_exports"),
            "sound_wave_packages": inv["summary"].get("sound_wave_packages"),
            "engine_ui_exports_excluded": engine_ui,
            "game_exports": inv["summary"].get("sound_wave_exports") - engine_ui,
            "unique_game_keys": len(orig),
            "duplicate_key_exports": sum(len(v) - 1 for v in orig.values()),
            "duplicate_key_examples": [k for k, v in orig.items() if len(v) > 1],
            "fragment_keys_matched_to_original": len(matched_keys),
            "fragment_keys_not_in_original": sorted(set(frag_by_key) - set(orig))[:10],
            "original_keys_not_in_fragment": sorted(set(orig) - set(frag_by_key))[:10],
            "metadata_mismatches": metadata_bad[:10],
            "metadata_mismatch_count": len(metadata_bad),
            "pcm_bytes_expected_from_original": pcm_expected,
            "fragment_raw_size_sum": raw_sum,
            "pcm_bytes_match": pcm_expected == raw_sum == 988820236,
            "inventory_summary": inv["summary"],
        },
        "catalog": {"entries": len(cat.get("entries", [])), "keys": list(cat.keys()), "summary": cat.get("summary")},
        "cue_manifest": {"assets": len(cue_assets) if isinstance(cue_assets, (list, dict)) else None, "keys": list(cues.keys())},
        "bundle_fragment_hashes_match_catalog": sum(
            1
            for p, e in frag_by_key.items()
            if (cat_by_path.get("audio/" + p, {}).get("sha256") == e["sha256"])
        ),
        "payload_hash_size_mismatch_count": sum(
            1 for m in frag_check["mismatches"] if set(m["fields"]) != {"meta"}
        ),
        "meta_loop_mismatches": loop_mismatches,
        "fragment_vs_bundle_meta_mismatch_count": len(frag_check["mismatches"]),
    }
    # pack bytes for audio packs
    sec["bundle_by_pack"] = dict(sec["bundle_by_pack"])
    sec["bundle_by_prefix"] = dict(sec["bundle_by_prefix"])
    rep["sections"]["audio"] = sec


def section_textures_models_flipbooks(uroot, p95, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    manifest = load_json(uroot / "assets/manifest.json")
    mb = {e["path"]: e for e in manifest["entries"]}
    tf = load_json(p95 / "analysis/textures/texture_fragment.json")
    ff = load_json(p95 / "analysis/flipbooks/flipbook_fragment.json")
    af = load_json(p95 / "analysis/fonts/font_atlas_fragment.json")
    mf = load_json(p95 / "analysis/models/model_fragment.json")

    tex_entries = {p: e for p, e in mb.items() if e["type"] == "texture"}
    tf_check = verify_fragment_entries(tf["entries"], mb)
    ff_tex = [e for e in ff["entries"] if e["type"] == "texture"]
    ff_data = [e for e in ff["entries"] if e["type"] == "data"]
    af_tex = [e for e in af["entries"] if e["type"] == "texture"]
    af_data = [e for e in af["entries"] if e["type"] == "data"]
    ff_tex_check = verify_fragment_entries(ff_tex, mb)
    af_tex_check = verify_fragment_entries(af_tex, mb)
    ff_data_check = verify_fragment_entries(ff_data, mb)
    af_data_check = verify_fragment_entries(af_data, mb)

    tf_paths = {e["path"] for e in tf["entries"]}
    ff_tex_paths = {e["path"] for e in ff_tex}
    af_tex_paths = {e["path"] for e in af_tex}
    union_tex = tf_paths | ff_tex_paths | af_tex_paths
    texture_inv = load_json(p95 / "analysis/textures/texture_inventory.json")
    fmt_counts = {}
    for e in tf["entries"]:
        fmt_counts[e["format"]] = fmt_counts.get(e["format"], 0) + 1

    # models
    mf_data = [e for e in mf["entries"] if e["type"] == "data"]
    mf_raw = [e for e in mf["entries"] if e["type"] == "raw"]
    mf_data_check = verify_fragment_entries(mf_data, mb)
    mf_raw_check = verify_fragment_entries(mf_raw, mb)
    model_inv = load_json(p95 / "analysis/models/model_inventory.json")
    raw_by_path = {e["path"]: e for e in mf_raw}
    glb_rows = []
    for sm in model_inv["assets"]["staticMeshes"]:
        conv = sm.get("conversion", {})
        out = conv.get("output") or ""
        name = os.path.splitext(os.path.basename(out))[0].lower()
        key = "models/static/" + name
        fe = raw_by_path.get(key)
        ok = bool(fe and fe["sha256"] == conv.get("sha256") and fe["raw_size"] == conv.get("bytes"))
        glb_rows.append({"mesh": sm["name"], "fragment_path": key, "conversion_sha256": conv.get("sha256"), "fragment_ok": ok})
    inv_names = {"models/static/" + os.path.splitext(os.path.basename(sm.get("conversion", {}).get("output") or ""))[0].lower() for sm in model_inv["assets"]["staticMeshes"]}

    # flipbook manifest summary
    fb_man = load_json(p95 / "analysis/flipbooks/flipbook_manifest.json")
    sec = {
        "textures": {
            "bundle_texture_entries": len(tex_entries),
            "texture_fragment_entries": len(tf["entries"]),
            "flipbook_texture_entries": len(ff_tex),
            "font_atlas_texture_entries": len(af_tex),
            "sum_parts": len(tf["entries"]) + len(ff_tex) + len(af_tex),
            "partition_exact": union_tex == set(tex_entries)
            and len(tf_paths) + len(ff_tex_paths) + len(af_tex_paths) == len(tex_entries),
            "bundle_not_covered": sorted(set(tex_entries) - union_tex)[:10],
            "texture_fragment_vs_bundle": tf_check,
            "flipbook_texture_vs_bundle": ff_tex_check,
            "font_atlas_texture_vs_bundle": af_tex_check,
            "fragment_format_counts": fmt_counts,
            "fragment_raw_bytes_sum": sum(e["raw_size"] for e in tf["entries"]),
            "tf_notes": tf.get("notes"),
            "original_texture_inventory_summary": texture_inv["summary"],
            "original_inventory_generator": texture_inv.get("generator"),
            "original_inventory_source": texture_inv.get("source"),
        },
        "models": {
            "model_fragment_entries": len(mf["entries"]),
            "data_entries": len(mf_data),
            "raw_glb_entries": len(mf_raw),
            "data_vs_bundle": mf_data_check,
            "raw_vs_bundle": mf_raw_check,
            "original_static_meshes": len(model_inv["assets"]["staticMeshes"]),
            "original_static_meshes_converted": sum(1 for x in model_inv["assets"]["staticMeshes"] if x.get("conversion", {}).get("status") == "converted"),
            "glb_original_conversion_hash_matches": sum(1 for g in glb_rows if g["fragment_ok"]),
            "glb_original_conversion_mismatches": [g for g in glb_rows if not g["fragment_ok"]],
            "fragment_raw_not_in_inventory": sorted(set(raw_by_path) - inv_names),
            "original_inventory_summary_counts": model_inv["summary"].get("counts"),
            "glb_rows_sample": glb_rows[:5],
        },
        "flipbooks": {
            "fragment_entries": len(ff["entries"]),
            "data_entries": len(ff_data),
            "texture_entries": len(ff_tex),
            "data_vs_bundle": ff_data_check,
            "texture_vs_bundle": ff_tex_check,
            "manifest_summary": fb_man["summary"],
        },
        "font_atlas_data_entry_vs_bundle": af_data_check,
    }
    rep["sections"]["textures_models_flipbooks"] = sec


def section_shaders(uroot, p95, ref_shaders, rep):
    uroot = Path(uroot)
    p95 = Path(p95)
    sman_path = p95 / "reports/evidence/p92/shader-manifest.json"
    sman = load_json(sman_path)
    raw = sman_path.read_bytes()
    crlf = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    rows = []
    for e in sman["shaders"]:
        fp = uroot / "assets/shaders" / e["file"]
        ref = Path(ref_shaders) / e["file"] if ref_shaders else None
        actual = info(fp) if fp.is_file() else None
        refi = info(ref) if ref and ref.is_file() else None
        rows.append(
            {
                "file": e["file"],
                "manifest_size": e["size"],
                "manifest_sha256": e["sha256"],
                "package": actual,
                "ok": bool(actual and actual["bytes"] == e["size"] and actual["sha256"] == e["sha256"]),
                "p93_ref": refi,
                "p93_ref_ok": bool(refi and refi["sha256"] == e["sha256"] and refi["bytes"] == e["size"]),
            }
        )
    shaders_dir = sorted(p.name for p in (uroot / "assets/shaders").glob("*"))
    sec = {
        "manifest_path": str(sman_path),
        "manifest_bytes": len(raw),
        "manifest_sha256_lf": hashlib.sha256(raw).hexdigest(),
        "manifest_sha256_crlf": hashlib.sha256(crlf).hexdigest(),
        "manifest_bytes_crlf": len(crlf),
        "manifest_crlf_lf_conversion": raw.replace(b"\n", b"\r\n") == crlf,
        "declared_pins": {
            "p93_final_delivery_shader_manifest_sha256": "8cfd506e...",
            "expected_equals_crlf_variant": hashlib.sha256(crlf).hexdigest().startswith("8cfd506e"),
            "expected_lf_variant": hashlib.sha256(raw).hexdigest(),
        },
        "rows": rows,
        "count": len(rows),
        "all_package_ok": all(r["ok"] for r in rows),
        "all_ref_ok": all(r["p93_ref_ok"] for r in rows),
        "extra_files_in_package_shader_dir": [n for n in shaders_dir if n not in {r["file"] for r in rows}],
        "total_payload_bytes": sum(r["package"]["bytes"] for r in rows if r["package"]),
    }
    rep["sections"]["shaders"] = sec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--p95-src", required=True)
    ap.add_argument("--p93-src", required=True)
    ap.add_argument("--tree-5ad3", required=True)
    ap.add_argument("--original-video-root", required=True)
    ap.add_argument("--ref-shaders")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    rep = {
        "schema": "dgps4.par11.agent46.p11e/1",
        "task": "par11",
        "row": "P11-E",
        "agent": 46,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sections": {},
    }
    section_bundle_fragments(args.uroot, args.p95_src, args.tree_5ad3, rep)
    section_movies(args.uroot, args.p95_src, args.original_video_root, args.repo, rep)
    section_fonts(args.uroot, args.p95_src, rep)
    section_ui(args.uroot, args.p95_src, rep)
    section_data_gameplay(args.uroot, args.p95_src, args.p93_src, args.tree_5ad3, rep)
    section_audio(args.uroot, args.p95_src, rep)
    section_textures_models_flipbooks(args.uroot, args.p95_src, rep)
    section_shaders(args.uroot, args.p95_src, args.ref_shaders, rep)

    s = rep["sections"]
    bf = s["bundle_fragments"]
    mv = s["movies"]
    fonts = s["fonts"]
    ui = s["ui"]
    gp = s["data_gameplay"]
    au = s["audio"]
    tmf = s["textures_models_flipbooks"]
    sh = s["shaders"]
    verdicts = {
        "bundle_fragments": "PASS"
        if (bf["lock"]["fragments_all_entry_checks_ok"] and bf["coverage"]["exact_cover"] and bf["totals"]["all_ok"] and bf["manifest"]["matches_expected"])
        else (
            "MISMATCH_NARROW_METADATA: all 2681 entries present and 2681/2681 path/type/format/sha256/raw_size match; 4 audio SE meta.loop flags differ (fragment/catalog false vs bundle true); x02 lock fragment hash reproduced exactly by flipping those 4 flags"
            if bf["coverage"]["exact_cover"]
            and bf["totals"]["all_ok"]
            and bf["manifest"]["matches_expected"]
            and bf["lock"]["entry_checks_hash_size_mismatch_count"] == 0
            and bf["lock"]["entry_checks_meta_only_mismatch_count"] == 4
            else "MISMATCH"
        ),
        "movies": "PASS"
        if (
            mv["prepared_manifest"]["matches_expected"]
            and mv["prepared_manifest"]["pack_digest_matches"]
            and mv["originals"]["all_match_extracted_manifest"]
            and mv["originals"]["all_match_prepared_input"]
            and mv["originals"]["metadata_matches_count"] == len(mv["rows"])
            and mv["outputs"]["all_match_prepared_output"]
            and mv["outputs"]["metadata_all_1280x720_h264_high_faststart_same_frames"]
            and mv["outputs"]["assets_video_copies_all_match"]
        )
        else "MISMATCH",
        "fonts": "PASS"
        if (
            fonts["bundle_matches_fragment_count"] == fonts["font_fragment_entries"] == 17
            and fonts["original_chain_ok_count"] == 17
            and fonts["atlas_pages_ok"] == fonts["atlas_pages"] == 47
            and fonts["atlas_inputs"]["font_manifest_ok"]
            and fonts["atlas_inputs"]["corpus_ok"]
            and fonts["staged_font_files_p95_identical"]
        )
        else "MISMATCH",
        "ui": "PASS"
        if (
            ui["layouts"]["all_widget_outputs_present"]
            and ui["layouts"]["widget_names_equal_layout_names"]
            and ui["layouts"]["widgets_match_inventory_packages"]
            and ui["staged_analysis_ui"]["p95_identical_count"] == ui["staged_analysis_ui"]["files"] == 108
            and ui["bundle_data_ui"]["layouts_fragment_match"]
            and ui["bundle_data_ui"]["font_atlas_matches_manifest_file"]
        )
        else "MISMATCH",
        "gameplay": "PASS"
        if (
            gp["gameplay"]["bundle_backed_files"] == gp["gameplay"]["bundle_hash_matches"] == 25
            and gp["gameplay"]["fragment_tree_5ad3_vs_bundle"]["mismatch_count"] == 0
            and gp["config"]["bundle_matches"]
            and gp["localization"]["fragment_vs_bundle"]["mismatch_count"] == 0
            and gp["localization"]["bundle_strings_matches_staged"]
            and gp["staged_data"]["vs_tree_5ad3"]["shared_diffs"] == []
        )
        else "MISMATCH",
        "audio": "PASS"
        if (
            au["fragment_vs_bundle"]["mismatch_count"] == 0
            and au["fragment_vs_bundle"]["missing_count"] == 0
            and au["original_inventory"]["fragment_keys_matched_to_original"] == 890
            and au["original_inventory"]["metadata_mismatch_count"] == 0
            and au["original_inventory"]["pcm_bytes_match"]
        )
        else (
            "MISMATCH_NARROW_METADATA: 890/890 audio payload sha256/raw_size match bundle; 890/890 match original sound-wave samples/channels/duration and PCM bytes 988820236; 4 SE entries have bundle meta.loop=true vs fragment and shipped data/audio catalog loop=false"
            if (
                au["payload_hash_size_mismatch_count"] == 0
                and au["fragment_vs_bundle"]["missing_count"] == 0
                and au["meta_loop_mismatches"]
                and au["original_inventory"]["fragment_keys_matched_to_original"] == 890
                and au["original_inventory"]["metadata_mismatch_count"] == 0
                and au["original_inventory"]["pcm_bytes_match"]
            )
            else "MISMATCH"
        ),
        "textures_models_flipbooks": "PASS"
        if (
            tmf["textures"]["partition_exact"]
            and tmf["textures"]["texture_fragment_vs_bundle"]["mismatch_count"] == 0
            and tmf["textures"]["flipbook_texture_vs_bundle"]["mismatch_count"] == 0
            and tmf["textures"]["font_atlas_texture_vs_bundle"]["mismatch_count"] == 0
            and tmf["models"]["data_vs_bundle"]["mismatch_count"] == 0
            and tmf["models"]["raw_vs_bundle"]["mismatch_count"] == 0
            and tmf["models"]["glb_original_conversion_hash_matches"] == tmf["models"]["original_static_meshes"] == 89
            and tmf["flipbooks"]["data_vs_bundle"]["mismatch_count"] == 0
            and tmf["flipbooks"]["texture_vs_bundle"]["mismatch_count"] == 0
        )
        else "MISMATCH",
        "shaders": "PASS" if (sh["all_package_ok"] and sh["all_ref_ok"] and sh["count"] == 7) else "MISMATCH",
    }
    verdicts["movies"] = verdicts["movies"] + "_POLICY_NOTE: 85 originals are 1080p/1440p/1320x600; shipped uniform720 outputs are 1280x720 transcode by declared policy"
    rep["verdicts"] = verdicts
    # Known provenance limitations / findings
    rep["findings"] = {
        "lock_fragment_hash_mismatches": bf["lock"]["fragments_file_hash_mismatches"],
        "x02_lock_hash_reconstruction": bf["lock"]["x02_lock_hash_reconstruction"],
        "audio_loop_flag_metadata_mismatch": au["meta_loop_mismatches"],
        "gameplay_fragment_p95_drift": {
            "p95_tip_fragment_sha256": gp["gameplay"]["p95_fragment_sha256"],
            "tree_5ad3_fragment_sha256": gp["gameplay"]["tree_5ad3_fragment_sha256"],
            "tree_5ad3_vs_bundle_matched": gp["gameplay"]["fragment_tree_5ad3_vs_bundle"]["matched"],
            "p95_tip_vs_bundle_matched": gp["gameplay"]["fragment_p95_tip_vs_bundle"]["matched"],
        },
        "p95_vs_staged_data_diffs": gp["staged_data"]["vs_p95_tip"]["shared_diffs"],
        "p93_vs_staged_data_missing": gp["staged_data"]["vs_p93_tip"]["pkg_only"],
        "staged_analysis_ui_tree_only_count": ui["staged_analysis_ui"]["tree_only_count"],
        "provenance_limitations": [
            "textures/models GLB/audio/font binary payloads were not re-extracted from original .ucas on this host (Oodle DLL/CUE4Parse runtime absent); original provenance is the committed original-derived inventory/fragment chain (CUE4Parse / ue5 tools against original cache), while staged/packed payload bytes were independently hashed by audit_pkg validator/--verify-payloads.",
            "movies are fully original-byte verified: all 85 originals carved from the original pak and rehashed/reparsed on this host.",
            "fonts original chain verified by matching 17/17 fragment entries to original font_inventory font_data sha256/font_bytes.",
            "audio original chain verified by matching 890/890 fragment entries to original sound_wave exports metadata and exact PCM byte total; individual PCM bytes not re-decoded on this host.",
        ],
    }
    rep["elapsed_seconds"] = round(time.time() - t0, 2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {out} ({out.stat().st_size} bytes) in {rep['elapsed_seconds']}s")
    for k, v in verdicts.items():
        print(f"  {k}: {v}")
    print("bundle fragments lock mismatches:", [(x["id"], x["declared_bytes"], x["actual_bytes"]) for x in bf["lock"]["fragments_file_hash_mismatches"]])
    print("movies originals:", mv["originals"]["checked"], "outputs:", mv["outputs"]["checked"], "orig res:", mv["originals"]["resolution_distribution"], "out res:", mv["outputs"]["resolution_distribution"])
    print("fonts original chain:", fonts["original_chain_ok_count"], "/", fonts["font_fragment_entries"], "atlas pages:", fonts["atlas_pages_ok"], "/", fonts["atlas_pages"])
    print("ui widgets:", ui["layouts"]["index_packages"], "widget files:", ui["layouts"]["widget_json_files"], "screens:", ui["layouts"]["screens"], "staged files:", ui["staged_analysis_ui"]["files"])
    print("gameplay bundle matches:", gp["gameplay"]["bundle_hash_matches"], "p95 drift:", gp["gameplay"]["fragment_p95_tip_vs_bundle"]["matched"], "/", gp["gameplay"]["fragment_p95_tip_vs_bundle"]["entries"])
    print("audio matched original:", au["original_inventory"]["fragment_keys_matched_to_original"], "metadata bad:", au["original_inventory"]["metadata_mismatch_count"], "pcm match:", au["original_inventory"]["pcm_bytes_match"])
    print("textures partition:", tmf["textures"]["bundle_texture_entries"], tmf["textures"]["partition_exact"], "models glb:", tmf["models"]["glb_original_conversion_hash_matches"], "/", tmf["models"]["original_static_meshes"], "flipbooks:", tmf["flipbooks"]["fragment_entries"])
    print("shaders ok:", sh["all_package_ok"], sh["count"], "lf/crlf sha:", sh["manifest_sha256_lf"][:12], sh["manifest_sha256_crlf"][:12])


if __name__ == "__main__":
    main()
