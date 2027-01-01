#!/usr/bin/env python3
"""par09 original-vs-port parity audit: movie manifest, metadata, decoded audio, PKG/staging.

Rows (docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md section par09):
  P09-A  uniform720 manifest regeneration vs original media inventory
  P09-B  media metadata / streams / decoded audio samples vs original media
  P09-D  staging/PKG movie freshness + stale-manifest negative control

P09-C (host playback/decode/sync) lives in ``par09_playback.py`` + ``par09_ps4_backend.py``;
P09-E (all-frame visual comparison) lives in ``par09_frames.py``.

Nothing from the original game is embedded or committed by this tool: it reads
``C:\\dgps4-cache\\original`` (or --pak), the candidate PKG extraction
(--candidate-uroot), the freshly regenerated uniform720 pack
(--regen-manifest/--regen-movies) and a fresh extraction of the canonical PKG
(--fresh-extract-uroot) for P09-D.

Usage (agent-4 RDP):
  python tools/ps4/par09/par09_audit.py row-a --candidate-uroot ... --regen-manifest ... --regen-movies ...
  python tools/ps4/par09/par09_audit.py row-b --candidate-uroot ... --jobs 4
  python tools/ps4/par09/par09_audit.py row-d --candidate-uroot ... --successor-uroot ... --pkg ... --fresh-extract-uroot ...
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

FFMPEG_DEFAULT = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
FFPROBE_DEFAULT = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe"
PAK_DEFAULT = (r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks"
               r"\PUKEY_GODDESS_SHOT_TRICK-Windows.pak")
FRESH_ORIG_MANIFEST_DEFAULT = r"C:\dgps4-cache\analysis\par09_extracted_manifest.json"

PACK_DIGEST_RECIPE = (
    "sha256 over ASCII lines 'index\\taction\\tinput_sha256\\toutput_sha256\\toutput_bytes\\n' "
    "for index 0..84 in ascending order"
)
EXPECTED_ORIGINAL_COUNT = 85
EXPECTED_ORIGINAL_BYTES = 484012981
EXPECTED_UNIFORM_BYTES = 118386369
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_SHIPPED_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_PAK_SHA256 = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
EXPECTED_SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
EXPECTED_INTREE_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
EXPECTED_INTREE_PACK = "0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d"
EXPECTED_INTREE_BYTES = 376766973
EXPECTED_CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECTED_CANON_PKG_BYTES = 2784952320
EXPECTED_CANON_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EXPECTED_CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
EXPECTED_CAND961_PKG_SHA = "961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb"
EXPECTED_CAND961_EBOOT_SHA = "18424a6ae4c02387e4dcac7ec5e8486aec6a426417641ec3412767ed307118dd"
EXPECTED_CAND961_ELF_SHA = "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d"


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_json(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path | str, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def pack_digest(videos: list[dict[str, Any]]) -> str:
    """Independent implementation of the manifest pack_digest recipe."""
    ordered = sorted(videos, key=lambda v: v["index"])
    lines = "".join(
        f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
        f"{v['output']['sha256']}\t{v['output']['bytes']}\n"
        for v in ordered
    )
    return hashlib.sha256(lines.encode("ascii")).hexdigest()


def check(checks: list[dict[str, Any]], name: str, ok: bool, detail: str = "") -> bool:
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def summarize_checks(checks: list[dict[str, Any]]) -> dict[str, Any]:
    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    return {"total": len(checks), "passed": passed, "failed": len(failed),
            "failed_checks": failed}


def mp4_top_level_boxes(path: Path, max_boxes: int = 32) -> list[str]:
    boxes: list[str] = []
    total = path.stat().st_size
    off = 0
    with path.open("rb") as f:
        while off + 8 <= total and len(boxes) < max_boxes:
            f.seek(off)
            hdr = f.read(16)
            if len(hdr) < 8:
                break
            size = struct.unpack(">I", hdr[:4])[0]
            typ = hdr[4:8].decode("latin-1")
            boxes.append(typ)
            if size == 1:
                if len(hdr) < 16:
                    break
                size = struct.unpack(">Q", hdr[8:16])[0]
                if size < 16:
                    break
            elif size == 0:
                break
            elif size < 8:
                break
            off += size
    return boxes


def faststart_from_boxes(boxes: list[str]) -> bool | None:
    if "moov" not in boxes or "mdat" not in boxes:
        return None
    return boxes.index("moov") < boxes.index("mdat")


def deep_diff(a: Any, b: Any, path: str = "", out: list[dict[str, Any]] | None = None,
              max_items: int = 200) -> list[dict[str, Any]]:
    """Return leaf-level differences between two JSON values (a=shipped, b=regen)."""
    if out is None:
        out = []
    if len(out) >= max_items:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{path}.{k}" if path else k
            if k not in a:
                out.append({"path": p, "shipped": "<absent>", "regen": b[k]})
            elif k not in b:
                out.append({"path": p, "shipped": a[k], "regen": "<absent>"})
            else:
                deep_diff(a[k], b[k], p, out, max_items)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(
            not isinstance(x, (dict, list)) for x in a + b):
        if a != b:
            out.append({"path": path, "shipped": a, "regen": b})
    elif a != b:
        out.append({"path": path, "shipped": a, "regen": b})
    return out


# --------------------------------------------------------------------------- P09-A

def cmd_row_a(args: argparse.Namespace) -> int:
    t0 = time.time()
    checks: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    repo = Path(args.repo)
    orig_manifest_path = repo / "analysis" / "video" / "extracted_manifest.json"
    intree_path = repo / "analysis" / "video" / "prepared_movies_manifest.json"
    cand_uroot = Path(args.candidate_uroot)
    cand_manifest_path = cand_uroot / "movies" / "prepared_movies_manifest.json"

    # ---- Original media inventory
    orig = load_json(orig_manifest_path)
    orig_manifest_sha = sha256_file(orig_manifest_path)
    check(checks, "originals.committed_manifest_sha256_5a3c8e2b",
          orig_manifest_sha == EXPECTED_SOURCE_MANIFEST_SHA256, f"sha256={orig_manifest_sha}")
    ov = sorted(orig["videos"], key=lambda v: v["index"])
    check(checks, "originals.count_85", len(ov) == EXPECTED_ORIGINAL_COUNT, f"count={len(ov)}")
    orig_total_bytes = sum(int(v["bytes"]) for v in ov)
    check(checks, "originals.total_bytes_484012981", orig_total_bytes == EXPECTED_ORIGINAL_BYTES,
          f"bytes={orig_total_bytes}")

    pak_path = Path(args.pak)
    if pak_path.exists():
        pak_sha = sha256_file(pak_path)
        check(checks, "originals.pak_sha256_5ce71aed", pak_sha == EXPECTED_PAK_SHA256,
              f"path={pak_path} bytes={pak_path.stat().st_size} sha256={pak_sha}")
    else:
        check(checks, "originals.pak_sha256_5ce71aed", False, f"missing pak {pak_path}")

    exists_bad, bytes_bad, sha_bad, box_bad = [], [], [], []
    orig_sha = {}
    for v in ov:
        p = Path(v["extracted_path"])
        if not p.exists():
            exists_bad.append(v["index"])
            continue
        if p.stat().st_size != int(v["bytes"]):
            bytes_bad.append(v["index"])
        s = sha256_file(p)
        orig_sha[v["index"]] = s
        if s != v["sha256"]:
            sha_bad.append(v["index"])
        boxes = mp4_top_level_boxes(p)
        if not boxes or boxes[0] != "ftyp":
            box_bad.append((v["index"], boxes[:3]))
    check(checks, "originals.extracted_files_exist_85", not exists_bad, f"missing={exists_bad[:5]}")
    check(checks, "originals.extracted_bytes_match_manifest_85", not bytes_bad, f"mismatch={bytes_bad[:5]}")
    check(checks, "originals.extracted_sha256_match_manifest_85", not sha_bad, f"mismatch={sha_bad[:5]}")
    check(checks, "originals.mp4_ftyp_first_box_85", not box_bad, f"bad={box_bad[:5]}")

    fresh_orig_manifest = Path(args.fresh_orig_manifest)
    fresh_cmp = {"path": str(fresh_orig_manifest), "present": fresh_orig_manifest.exists()}
    if fresh_orig_manifest.exists():
        fm = load_json(fresh_orig_manifest)
        fv = {v["index"]: v for v in fm["videos"]}
        diffs = []
        for v in ov:
            w = fv.get(v["index"])
            if w is None or w.get("sha256") != v["sha256"] or int(w.get("bytes", -1)) != int(v["bytes"]):
                diffs.append(v["index"])
        fresh_cmp.update({"videos": len(fm["videos"]), "diffs_vs_committed": diffs})
        check(checks, "originals.fresh_pak_extraction_matches_manifest_85",
              len(fm["videos"]) == EXPECTED_ORIGINAL_COUNT and not diffs, f"diffs={diffs[:5]}")
    else:
        check(checks, "originals.fresh_pak_extraction_matches_manifest_85", False,
              "fresh extraction manifest not found")

    # ---- Candidate /app0 shipped manifest + payloads
    cand_manifest_sha = sha256_file(cand_manifest_path)
    cand = load_json(cand_manifest_path)
    cv = sorted(cand["videos"], key=lambda v: v["index"])
    check(checks, "candidate.manifest_sha256_370f53cf",
          cand_manifest_sha == EXPECTED_SHIPPED_MANIFEST_SHA256, f"sha256={cand_manifest_sha}")
    check(checks, "candidate.manifest_schema_policy_uniform720",
          cand.get("schema") == "dgps4.prepared-movies.v1" and cand.get("policy") == "uniform720",
          f"schema={cand.get('schema')} policy={cand.get('policy')}")
    check(checks, "candidate.manifest_count_85", len(cv) == EXPECTED_ORIGINAL_COUNT, f"count={len(cv)}")
    cand_pack_recomputed = pack_digest(cv)
    check(checks, "candidate.pack_digest_recomputed_matches_recorded",
          cand_pack_recomputed == cand["summary"]["pack_digest_sha256"],
          f"recomputed={cand_pack_recomputed} recorded={cand['summary']['pack_digest_sha256']}")
    check(checks, "candidate.pack_digest_equals_a670e088",
          cand_pack_recomputed == EXPECTED_PACK_DIGEST, f"pack_digest={cand_pack_recomputed}")

    c_exists_bad, c_sha_bad, c_bytes_bad, c_faststart_bad = [], [], [], []
    cand_payload_sha = {}
    cand_total_bytes = 0
    for v in cv:
        p = cand_uroot / v["output_relpath"]
        if not p.exists():
            c_exists_bad.append(v["index"])
            continue
        cand_total_bytes += p.stat().st_size
        if p.stat().st_size != int(v["output"]["bytes"]):
            c_bytes_bad.append(v["index"])
        s = sha256_file(p)
        cand_payload_sha[v["index"]] = s
        if s != v["output"]["sha256"]:
            c_sha_bad.append(v["index"])
        boxes = mp4_top_level_boxes(p)
        if faststart_from_boxes(boxes) is not True:
            c_faststart_bad.append((v["index"], boxes[:5]))
    check(checks, "candidate.payloads_exist_85", not c_exists_bad, f"missing={c_exists_bad[:5]}")
    check(checks, "candidate.payloads_sha256_match_manifest_85", not c_sha_bad, f"mismatch={c_sha_bad[:5]}")
    check(checks, "candidate.payloads_bytes_match_manifest_85", not c_bytes_bad, f"mismatch={c_bytes_bad[:5]}")
    check(checks, "candidate.payloads_total_bytes_118386369", cand_total_bytes == EXPECTED_UNIFORM_BYTES,
          f"bytes={cand_total_bytes}")
    check(checks, "candidate.payloads_faststart_moov_before_mdat_85", not c_faststart_bad,
          f"bad={c_faststart_bad[:5]}")

    assets_manifest = cand_uroot / "assets" / "prepared_movies_manifest.json"
    assets_manifest_sha = sha256_file(assets_manifest) if assets_manifest.exists() else None
    check(checks, "candidate.assets_prepared_manifest_identical_to_movies_manifest",
          assets_manifest_sha == cand_manifest_sha,
          f"assets_sha={assets_manifest_sha} movies_sha={cand_manifest_sha}")
    eboot = cand_uroot / "eboot.bin"
    eboot_refs = eboot.read_bytes().count(b"prepared_movies_manifest.json") if eboot.exists() else -1
    check(checks, "candidate.eboot_references_prepared_movies_manifest", eboot_refs > 0,
          f"refs={eboot_refs} eboot_sha256={sha256_file(eboot) if eboot.exists() else None}")

    # ---- Fresh independent uniform720 regeneration
    regen_path = Path(args.regen_manifest)
    regen_movies = Path(args.regen_movies)
    regen = load_json(regen_path)
    regen_sha = sha256_file(regen_path)
    rv = sorted(regen["videos"], key=lambda v: v["index"])
    regen_pack_recomputed = pack_digest(rv)
    check(checks, "regen.manifest_policy_uniform720_and_count_85",
          regen.get("policy") == "uniform720" and len(rv) == EXPECTED_ORIGINAL_COUNT,
          f"policy={regen.get('policy')} count={len(rv)}")
    check(checks, "regen.pack_digest_equals_candidate",
          regen_pack_recomputed == cand_pack_recomputed, f"regen={regen_pack_recomputed}")
    rs = regen["summary"]
    check(checks, "regen.summary_inputs_outputs_passed_85_failed_0",
          rs.get("inputs") == 85 and rs.get("outputs") == 85 and rs.get("passed") == 85
          and rs.get("failed") == 0,
          f"inputs={rs.get('inputs')} outputs={rs.get('outputs')} passed={rs.get('passed')} failed={rs.get('failed')}")
    check(checks, "regen.summary_input_bytes_484012981",
          rs.get("input_bytes") == EXPECTED_ORIGINAL_BYTES, f"input_bytes={rs.get('input_bytes')}")
    check(checks, "regen.summary_output_bytes_118386369",
          rs.get("output_bytes") == EXPECTED_UNIFORM_BYTES, f"output_bytes={rs.get('output_bytes')}")
    checks_all85 = all(v == 85 for v in rs.get("checks", {}).values()) if isinstance(rs.get("checks"), dict) else False
    check(checks, "regen.verify_checks_all_85", checks_all85,
          f"checks={json.dumps(rs.get('checks'), separators=(',', ':'))}")

    r_rec_diffs = []
    cand_by_idx = {v["index"]: v for v in cv}
    for r in rv:
        c = cand_by_idx.get(r["index"])
        if c is None:
            r_rec_diffs.append({"index": r["index"], "diff": "missing in candidate"})
            continue
        d = deep_diff(c, r, f"videos[{r['index']}]", [], 10)
        # run metadata fields that legitimately vary between runs
        d = [x for x in d if not x["path"].endswith(".generated_utc")]
        if d:
            r_rec_diffs.append({"index": r["index"], "diffs": d[:4]})
    check(checks, "regen.per_video_records_identical_to_candidate_85", not r_rec_diffs,
          f"diff_count={len(r_rec_diffs)} first={r_rec_diffs[:2]}")

    r_file_bad, r_vs_c_bad = [], []
    regen_total_bytes = 0
    for r in rv:
        p = regen_movies / f"movie_{r['index']:02d}.mp4"
        if not p.exists():
            r_file_bad.append(r["index"])
            continue
        regen_total_bytes += p.stat().st_size
        s = sha256_file(p)
        if s != r["output"]["sha256"] or p.stat().st_size != int(r["output"]["bytes"]):
            r_file_bad.append(r["index"])
        if s != cand_payload_sha.get(r["index"]):
            r_vs_c_bad.append(r["index"])
    check(checks, "regen.payload_files_on_disk_match_manifest_85", not r_file_bad, f"bad={r_file_bad[:5]}")
    check(checks, "regen.payloads_byte_identical_to_shipped_payloads_85", not r_vs_c_bad,
          f"mismatch={r_vs_c_bad[:5]}")
    check(checks, "regen.payload_bytes_total_118386369", regen_total_bytes == EXPECTED_UNIFORM_BYTES,
          f"bytes={regen_total_bytes}")

    top_diffs = deep_diff({k: v for k, v in cand.items() if k != "videos"},
                          {k: v for k, v in regen.items() if k != "videos"})
    # Keep evidence compact: summarize differences below the summary/recipe/tools blocks.
    top_diff_summary = {
        "generated_utc": {"shipped": cand.get("generated_utc"), "regen": regen.get("generated_utc")},
        "regen_manifest_sha256": regen_sha,
        "shipped_manifest_sha256": cand_manifest_sha,
        "shipped_summary_escalated": cand["summary"].get("escalated"),
        "regen_summary_escalated": regen["summary"].get("escalated"),
        "shipped_recipe_keys": sorted(cand["recipe"].keys()),
        "regen_recipe_keys": sorted(regen["recipe"].keys()),
        "leaf_differences": top_diffs[:60],
        "leaf_difference_count": len(top_diffs),
    }
    run_meta_paths = ("generated_utc", "summary.wall_seconds", "summary.escalated", "output.out_dir",
                      "recipe.regenerated_from", "recipe.uniform720_escalated_contract")
    unexpected_diffs = [d for d in top_diffs if d["path"] not in run_meta_paths]
    check(checks, "regen.videos_identical_records_and_only_run_metadata_differs",
          not unexpected_diffs and not r_rec_diffs and not r_vs_c_bad,
          f"leaf_diff_paths={[d['path'] for d in top_diffs]} unexpected={unexpected_diffs[:5]}")

    # ---- In-tree tracked manifest (stale tracked-tree MISMATCH)
    intree = load_json(intree_path)
    intree_sha = sha256_file(intree_path)
    intree_pack = intree["summary"].get("pack_digest_sha256")
    intree_info = {
        "path": "analysis/video/prepared_movies_manifest.json",
        "sha256": intree_sha,
        "policy": intree.get("policy"),
        "generated_utc": intree.get("generated_utc"),
        "pack_digest": intree_pack,
        "output_bytes": intree["summary"].get("output_bytes"),
        "actions": intree["summary"].get("actions"),
        "stale_vs_candidate": intree_sha != cand_manifest_sha,
        "matches_known_stale_1df0c144": intree_sha == EXPECTED_INTREE_SHA256,
    }
    check(checks, "intree.tracked_manifest_is_known_stale_1df0c144",
          intree_sha == EXPECTED_INTREE_SHA256 and intree_pack == EXPECTED_INTREE_PACK
          and intree["summary"].get("output_bytes") == EXPECTED_INTREE_BYTES,
          f"sha256={intree_sha} pack={intree_pack} output_bytes={intree['summary'].get('output_bytes')}")

    mismatches.append({
        "id": "P09-A-M1",
        "severity": "tracked-tree-staleness",
        "summary": "repo analysis/video/prepared_movies_manifest.json is the stale action-policy manifest, "
                   "not the shipped uniform720 manifest inside the candidate /app0",
        "in_tree": {"sha256": intree_sha, "policy": intree.get("policy"), "pack_digest": intree_pack,
                    "output_bytes": intree["summary"].get("output_bytes")},
        "shipped": {"sha256": cand_manifest_sha, "policy": cand.get("policy"), "pack_digest": cand_pack_recomputed,
                    "output_bytes": cand_total_bytes},
        "action": "regenerate/commit the uniform720 manifest (or point tools at the /app0 manifest) before release",
    })
    mismatches.append({
        "id": "P09-A-M2",
        "severity": "run-metadata-only",
        "summary": "fresh regeneration differs from the shipped manifest only in run metadata: generated_utc, "
                   "summary.wall_seconds, output.out_dir (local regen directory), summary.escalated=19 vs shipped "
                   "normalized 0, and the shipped manifest's extra recipe keys (regenerated_from, "
                   "uniform720_escalated_contract); per-video records, payloads and pack_digest are identical",
        "shipped_escalated": cand["summary"].get("escalated"),
        "regen_escalated": regen["summary"].get("escalated"),
        "shipped_recipe_keys": sorted(cand["recipe"].keys()),
        "regen_recipe_keys": sorted(regen["recipe"].keys()),
        "leaf_diff_paths": [d["path"] for d in top_diffs],
    })

    summary = summarize_checks(checks)
    verdict = "PASS" if summary["failed"] == 0 else "FAIL"
    out = {
        "row": "P09-A",
        "title": "uniform720 movie manifest regeneration vs original media inventory",
        "verdict": verdict,
        "candidate_label": args.candidate_label,
        "candidate_uroot": str(cand_uroot),
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "pack_digest_recipe": PACK_DIGEST_RECIPE,
        "originals": {
            "manifest_path": str(orig_manifest_path),
            "manifest_sha256": orig_manifest_sha,
            "pak_sha256": EXPECTED_PAK_SHA256,
            "count": len(ov),
            "total_bytes": orig_total_bytes,
            "total_duration_seconds": orig.get("summary", {}).get("total_duration_seconds"),
            "resolutions": orig.get("summary", {}).get("resolutions"),
            "h264_profile_level": orig.get("summary", {}).get("h264_profile_level"),
            "frame_rates": orig.get("summary", {}).get("frame_rates"),
            "audio_tracks": orig.get("summary", {}).get("audio_tracks"),
            "fresh_extraction_manifest": fresh_cmp,
        },
        "candidate_manifest": {
            "path": str(cand_manifest_path),
            "sha256": cand_manifest_sha,
            "policy": cand.get("policy"),
            "generated_utc": cand.get("generated_utc"),
            "videos": len(cv),
            "output_bytes": cand_total_bytes,
            "pack_digest_recorded": cand["summary"].get("pack_digest_sha256"),
            "pack_digest_recomputed": cand_pack_recomputed,
            "payloads_match_manifest": len(cv) - len(c_sha_bad) - len(c_exists_bad),
            "payloads_faststart": len(cv) - len(c_faststart_bad) - len(c_exists_bad),
            "assets_manifest_identical": assets_manifest_sha == cand_manifest_sha,
            "eboot_manifest_refs": eboot_refs,
        },
        "regeneration": {
            "manifest_path": str(regen_path),
            "manifest_sha256": regen_sha,
            "manifest_bytes": regen_path.stat().st_size,
            "policy": regen.get("policy"),
            "videos": len(rv),
            "output_bytes": regen_total_bytes,
            "pack_digest_recomputed": regen_pack_recomputed,
            "wall_seconds": rs.get("wall_seconds"),
            "summary_escalated": rs.get("escalated"),
            "summary_actions": rs.get("actions"),
            "verify_checks": rs.get("checks"),
            "per_video_record_diffs_vs_candidate": r_rec_diffs[:10],
            "payloads_byte_identical_to_shipped": not r_vs_c_bad,
            "top_level_differences_vs_shipped": top_diff_summary,
            "command": ("python tools/ps4/prepare_movies.py --source-manifest analysis/video/extracted_manifest.json "
                        "--out-dir C:/dgps4-cache/analysis/video_prepared_720_par09 "
                        "--output-manifest C:/dgps4-cache/analysis/par09_prepared_manifest.json --policy uniform720 "
                        "--ffmpeg <ffmpeg 9.1> --ffprobe <ffprobe 9.1> --x264-threads 1 --jobs 4"),
        },
        "in_tree_repo_default": intree_info,
        "mismatches": mismatches,
        "checks": checks,
        "summary": summary,
        "tool_wall_seconds": round(time.time() - t0, 2),
    }
    out_path = Path(args.out_dir) / "par09_row_a.json"
    write_json(out_path, out)
    print(f"P09-A verdict={verdict} checks={summary['passed']}/{summary['total']} "
          f"pack_digest={cand_pack_recomputed} payloads={cand_total_bytes}B "
          f"regen_identical={not r_rec_diffs and not r_vs_c_bad} intree_stale={intree_info['stale_vs_candidate']}")
    for c in summary["failed_checks"]:
        print(f"  FAIL {c['check']}: {c['detail'][:240]}")
    return 0 if verdict == "PASS" else 1


# --------------------------------------------------------------------------- P09-B

def ffprobe_json(ffprobe: str, path: str) -> dict:
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        stderr=subprocess.DEVNULL, timeout=120)
    return json.loads(out.decode("utf-8", "replace"))


def vstream(probe: dict) -> dict:
    for s in probe.get("streams", []):
        if s.get("codec_type") == "video":
            return s
    return {}


def astream(probe: dict) -> dict:
    for s in probe.get("streams", []):
        if s.get("codec_type") == "audio":
            return s
    return {}


def decode_check(ffmpeg: str, path: str) -> dict:
    p = subprocess.run(
        [ffmpeg, "-v", "error", "-nostdin", "-i", path, "-map", "0:v:0", "-map", "0:a:0?",
         "-f", "null", "-"], capture_output=True, text=True, timeout=300)
    err = p.stderr.strip()
    return {"rc": p.returncode, "clean": p.returncode == 0 and err == "", "stderr_tail": err[-300:]}


def decode_pcm(ffmpeg: str, path: str) -> bytes:
    return subprocess.check_output(
        [ffmpeg, "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0",
         "-f", "s16le", "-ac", "2", "-ar", "48000", "pipe:1"],
        stderr=subprocess.DEVNULL, timeout=300)


def correlate(orig: np.ndarray, play: np.ndarray, max_lag: int = 2400) -> dict:
    """Compare prepared (or played) decoded track against the decoded original track."""
    o = orig.mean(axis=1).astype(np.float64)
    p = play.mean(axis=1).astype(np.float64)
    n = min(len(o), len(p))
    o, p = o[:n], p[:n]
    if n == 0:
        return {"lag_samples": 0, "correlation": 0.0, "snr_db": 0.0, "compared_samples": 0}
    nfft = 1 << int(math.ceil(math.log2(2 * n)))
    fo = np.fft.rfft(o, nfft)
    fp = np.fft.rfft(p, nfft)
    xc = np.fft.irfft(np.conj(fo) * fp, nfft)
    best_lag, best_val = 0, -1e300
    for lag in list(range(0, max_lag + 1)) + list(range(-max_lag, 0)):
        v = xc[lag % nfft]
        if v > best_val:
            best_val, best_lag = v, lag
    if best_lag >= 0:
        a = o[: n - best_lag]
        b = p[best_lag:n]
    else:
        a = o[-best_lag:n]
        b = p[: n + best_lag]
    m = min(len(a), len(b))
    a, b = a[:m], b[:m]
    sig = float(np.sum(a * a))
    res = float(np.sum((a - b) ** 2))
    snr = 10.0 * math.log10(sig / res) if res > 0 and sig > 0 else float("inf")
    den = float(math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b))))
    corr = float(np.sum(a * b) / den) if den > 0 else 0.0
    return {"lag_samples": int(best_lag), "correlation": round(corr, 6),
            "snr_db": round(snr, 3), "compared_samples": int(m)}


def _row_b_one(task: tuple) -> dict:
    (idx, filename, category, orig_path, prep_path, ffmpeg, ffprobe) = task
    rec: dict[str, Any] = {"index": idx, "filename": filename, "category": category}
    try:
        op = ffprobe_json(ffprobe, orig_path)
        pp = ffprobe_json(ffprobe, prep_path)
        ovs, pvs = vstream(op), vstream(pp)
        oas, pas = astream(op), astream(pp)
        rec["original"] = {
            "path": orig_path,
            "bytes": Path(orig_path).stat().st_size,
            "format_duration": float(op["format"]["duration"]),
            "has_audio_stream": bool(oas),
            "video_codec": ovs.get("codec_name"), "video_profile": ovs.get("profile"),
            "video_level": ovs.get("level"), "width": ovs.get("width"), "height": ovs.get("height"),
            "pix_fmt": ovs.get("pix_fmt"), "fps": ovs.get("r_frame_rate"),
            "nb_frames": int(ovs.get("nb_frames", 0)),
            "video_duration": float(ovs.get("duration", op["format"]["duration"])),
            "audio_codec": oas.get("codec_name"), "audio_profile": oas.get("profile"),
            "audio_sample_rate": int(oas["sample_rate"]) if oas.get("sample_rate") else None,
            "audio_channels": int(oas["channels"]) if oas.get("channels") else None,
            "audio_duration": float(oas.get("duration", 0.0)) if oas else None,
            "audio_bit_rate": int(oas["bit_rate"]) if oas.get("bit_rate") else None,
        }
        rec["prepared"] = {
            "path": prep_path,
            "bytes": Path(prep_path).stat().st_size,
            "format_duration": float(pp["format"]["duration"]),
            "has_audio_stream": bool(pas),
            "video_codec": pvs.get("codec_name"), "video_profile": pvs.get("profile"),
            "video_level": pvs.get("level"), "width": pvs.get("width"), "height": pvs.get("height"),
            "pix_fmt": pvs.get("pix_fmt"), "fps": pvs.get("r_frame_rate"),
            "nb_frames": int(pvs.get("nb_frames", 0)),
            "video_duration": float(pvs.get("duration", pp["format"]["duration"])),
            "audio_codec": pas.get("codec_name"), "audio_profile": pas.get("profile"),
            "audio_sample_rate": int(pas["sample_rate"]) if pas.get("sample_rate") else None,
            "audio_channels": int(pas["channels"]) if pas.get("channels") else None,
            "audio_duration": float(pas.get("duration", 0.0)) if pas else None,
            "audio_bit_rate": int(pas["bit_rate"]) if pas.get("bit_rate") else None,
        }
        rec["video_duration_delta_ms"] = round(
            abs(rec["prepared"]["video_duration"] - rec["original"]["video_duration"]) * 1000.0, 4)
        if oas and pas:
            rec["audio_duration_delta_ms"] = round(
                abs(rec["prepared"]["audio_duration"] - rec["original"]["audio_duration"]) * 1000.0, 4)
        else:
            rec["audio_duration_delta_ms"] = None
        rec["decode_original"] = decode_check(ffmpeg, orig_path)
        rec["decode_prepared"] = decode_check(ffmpeg, prep_path)
        if oas and pas:
            opcm = decode_pcm(ffmpeg, orig_path)
            ppcm = decode_pcm(ffmpeg, prep_path)
            oa = np.frombuffer(opcm, dtype="<i2").astype(np.float32).reshape(-1, 2)
            pa = np.frombuffer(ppcm, dtype="<i2").astype(np.float32).reshape(-1, 2)
            o_rms = float(np.sqrt(np.mean(oa.astype(np.float64) ** 2))) if oa.size else 0.0
            p_rms = float(np.sqrt(np.mean(pa.astype(np.float64) ** 2))) if pa.size else 0.0
            identical = opcm == ppcm
            silent = o_rms == 0.0 and p_rms == 0.0
            stats = {
                "original_samples": int(oa.shape[0]), "prepared_samples": int(pa.shape[0]),
                "samples_delta": int(pa.shape[0] - oa.shape[0]),
                "original_rms": round(o_rms, 3), "prepared_rms": round(p_rms, 3),
                "silent_in_both": silent, "sample_identical": identical,
                "original_pcm_sha256": hashlib.sha256(opcm).hexdigest(),
                "prepared_pcm_sha256": hashlib.sha256(ppcm).hexdigest(),
            }
            if not silent:
                c = correlate(oa, pa)
                stats.update({"best_lag_samples": c["lag_samples"], "snr_db": c["snr_db"],
                              "correlation": c["correlation"], "compared_samples": c["compared_samples"]})
            else:
                stats.update({"best_lag_samples": 0, "snr_db": None, "correlation": None})
            rec["decoded_audio_samples"] = stats
    except Exception as exc:  # noqa: BLE001
        rec["error"] = f"{type(exc).__name__}: {exc}"
    return rec


def cmd_row_b(args: argparse.Namespace) -> int:
    t0 = time.time()
    checks: list[dict[str, Any]] = []
    repo = Path(args.repo)
    orig = load_json(repo / "analysis" / "video" / "extracted_manifest.json")
    cand_uroot = Path(args.candidate_uroot)
    cand = load_json(cand_uroot / "movies" / "prepared_movies_manifest.json")
    orig_by_idx = {v["index"]: v for v in orig["videos"]}
    tasks = []
    for v in sorted(cand["videos"], key=lambda x: x["index"]):
        idx = v["index"]
        ov = orig_by_idx[idx]
        tasks.append((idx, v["filename"], v.get("category", ov.get("category")),
                      ov["extracted_path"], str(cand_uroot / v["output_relpath"]),
                      args.ffmpeg, args.ffprobe))
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        videos = list(ex.map(_row_b_one, tasks))
    videos.sort(key=lambda r: r["index"])
    errs = [v for v in videos if "error" in v]
    check(checks, "inventory.all_85_probed_without_error",
          len(videos) == EXPECTED_ORIGINAL_COUNT and not errs,
          f"count={len(videos)} errors={[(v['index'], v.get('error')) for v in errs][:3]}")
    ok_v = [v for v in videos if "error" not in v]

    check(checks, "decode.original_all_85_clean",
          all(v["decode_original"]["clean"] for v in ok_v) and len(ok_v) == 85,
          f"bad={[(v['index'], v['decode_original']['stderr_tail'][:80]) for v in ok_v if not v['decode_original']['clean']][:3]}")
    check(checks, "decode.prepared_all_85_clean",
          all(v["decode_prepared"]["clean"] for v in ok_v) and len(ok_v) == 85,
          f"bad={[(v['index'], v['decode_prepared']['stderr_tail'][:80]) for v in ok_v if not v['decode_prepared']['clean']][:3]}")
    check(checks, "prepared.all_1280x720_h264_high_L4.0_yuv420p",
          all(v["prepared"]["video_codec"] == "h264" and v["prepared"]["width"] == 1280
              and v["prepared"]["height"] == 720 and v["prepared"]["video_profile"] == "High"
              and int(v["prepared"]["video_level"]) == 40 and v["prepared"]["pix_fmt"] == "yuv420p"
              for v in ok_v),
          f"distinct={sorted({(v['prepared']['width'], v['prepared']['height'], v['prepared']['video_profile'], v['prepared']['video_level'], v['prepared']['pix_fmt']) for v in ok_v})}")
    check(checks, "video.codec_h264_both_all",
          all(v["original"]["video_codec"] == "h264" and v["prepared"]["video_codec"] == "h264" for v in ok_v), "")
    fps_bad = [(v["index"], v["original"]["fps"], v["prepared"]["fps"]) for v in ok_v
               if v["original"]["fps"] != v["prepared"]["fps"]]
    check(checks, "video.fps_identical_all", not fps_bad, f"bad={fps_bad[:5]}")
    nf_bad = [(v["index"], v["original"]["nb_frames"], v["prepared"]["nb_frames"]) for v in ok_v
              if v["original"]["nb_frames"] != v["prepared"]["nb_frames"]]
    check(checks, "video.nb_frames_identical_all", not nf_bad, f"bad={nf_bad[:5]}")
    vdur_deltas = [v["video_duration_delta_ms"] for v in ok_v]
    vdur_bad = [(v["index"], v["video_duration_delta_ms"]) for v in ok_v if v["video_duration_delta_ms"] > 1.0]
    check(checks, "video.duration_delta_le_1ms_all", not vdur_bad,
          f"max_delta_ms={max(vdur_deltas):.4f} bad={vdur_bad[:5]}")

    audio_v = [v for v in ok_v if v["original"]["has_audio_stream"]]
    noaudio_v = [v for v in ok_v if not v["original"]["has_audio_stream"]]
    presence_bad = [v["index"] for v in ok_v if v["original"]["has_audio_stream"] != v["prepared"]["has_audio_stream"]]
    check(checks, "audio.stream_presence_matches_all", not presence_bad,
          f"audio_tracks={len(audio_v)} video_only={[v['index'] for v in noaudio_v]} bad={presence_bad[:5]}")
    aac_bad = []
    for v in audio_v:
        oa, pa = v["original"], v["prepared"]
        if not (pa["audio_codec"] == "aac" and str(pa["audio_profile"]).upper() == "LC"
                and pa["audio_sample_rate"] == 48000 and pa["audio_channels"] == 2):
            aac_bad.append((v["index"], pa["audio_codec"], pa["audio_profile"],
                            pa["audio_sample_rate"], pa["audio_channels"]))
    check(checks, "audio.prepared_all_aac_lc_48k_stereo", not aac_bad, f"bad={aac_bad[:5]}")
    check(checks, "audio.original_all_aac_lc_48k_stereo",
          all(v["original"]["audio_codec"] == "aac" and str(v["original"]["audio_profile"]).upper() == "LC"
              and v["original"]["audio_sample_rate"] == 48000 and v["original"]["audio_channels"] == 2
              for v in audio_v),
          f"distinct_orig={sorted({(v['original']['audio_codec'], v['original']['audio_profile'], v['original']['audio_sample_rate'], v['original']['audio_channels']) for v in audio_v})}")
    adur_deltas = [v["audio_duration_delta_ms"] for v in audio_v if v["audio_duration_delta_ms"] is not None]
    adur_bad = [(v["index"], v["audio_duration_delta_ms"]) for v in audio_v if (v["audio_duration_delta_ms"] or 0) > 1.0]
    check(checks, "audio.duration_delta_le_1ms_all", not adur_bad,
          f"max_delta_ms={max(adur_deltas) if adur_deltas else None} bad={adur_bad[:5]}")

    sample_deltas = [abs(v["decoded_audio_samples"]["samples_delta"]) for v in audio_v if "decoded_audio_samples" in v]
    sample_bad = [(v["index"], v["decoded_audio_samples"]["samples_delta"]) for v in audio_v
                  if abs(v["decoded_audio_samples"]["samples_delta"]) > 96]
    check(checks, "audio.decoded_sample_counts_within_2ms_all", not sample_bad and len(sample_deltas) == len(audio_v),
          f"max_delta_samples={max(sample_deltas) if sample_deltas else None} bad={sample_bad[:5]}")
    silent_recs = [v for v in audio_v if v["decoded_audio_samples"]["silent_in_both"]]
    audible_recs = [v for v in audio_v if not v["decoded_audio_samples"]["silent_in_both"]]
    silent_bad = [v["index"] for v in silent_recs if not v["decoded_audio_samples"]["sample_identical"]]
    check(checks, "audio.silent_tracks_preserved_silent_identical_zero_pcm",
          not silent_bad, f"silent={len(silent_recs)} bad={silent_bad[:5]}")
    audible_idx = sorted(v["index"] for v in audible_recs)
    check(checks, "audio.audible_tracks_are_3_op_movies_68_69_70", audible_idx == [68, 69, 70],
          f"audible_indices={audible_idx}")
    check(checks, "audio.audible_tracks_transcoded_lossy_but_aligned",
          all((not v["decoded_audio_samples"]["sample_identical"])
              and v["decoded_audio_samples"]["original_rms"] > 100.0
              and v["decoded_audio_samples"]["prepared_rms"] > 100.0
              and v["decoded_audio_samples"]["best_lag_samples"] == 0
              for v in audible_recs),
          str([(v["index"], v["decoded_audio_samples"]["original_rms"], v["decoded_audio_samples"]["prepared_rms"],
                v["decoded_audio_samples"]["best_lag_samples"]) for v in audible_recs]))
    if audible_recs:
        corrs = [v["decoded_audio_samples"]["correlation"] for v in audible_recs]
        snrs = [v["decoded_audio_samples"]["snr_db"] for v in audible_recs]
        check(checks, "audio.audible_tracks_correlation_ge_0.95",
              all(c >= 0.95 for c in corrs),
              f"min={min(corrs)} per_track={[(v['index'], v['decoded_audio_samples']['correlation']) for v in audible_recs]}")
        check(checks, "audio.audible_tracks_snr_ge_15db", all(s >= 15.0 for s in snrs),
              f"per_track={[(v['index'], v['decoded_audio_samples']['snr_db']) for v in audible_recs]}")
    else:
        corrs, snrs = [], []
        check(checks, "audio.audible_tracks_correlation_ge_0.95", False, "no audible tracks")
        check(checks, "audio.audible_tracks_snr_ge_15db", False, "no audible tracks")

    # Original inventory summary from fresh probes
    res_counts: dict[str, int] = {}
    prof_counts: dict[str, int] = {}
    fps_counts: dict[str, int] = {}
    for v in ok_v:
        o = v["original"]
        rk = f"{o['width']}x{o['height']}"
        res_counts[rk] = res_counts.get(rk, 0) + 1
        pk = f"{o['video_profile']}@L{int(o['video_level']) / 10:.1f}"
        prof_counts[pk] = prof_counts.get(pk, 0) + 1
        fps_counts[o["fps"]] = fps_counts.get(o["fps"], 0) + 1
    summary = summarize_checks(checks)
    verdict = "PASS" if summary["failed"] == 0 else "FAIL"
    out = {
        "row": "P09-B",
        "title": "movie metadata / streams / decoded audio samples original vs prepared",
        "verdict": verdict,
        "candidate_label": args.candidate_label,
        "candidate_uroot": str(cand_uroot),
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "original_inventory": {
            "count": len(ok_v), "resolutions": res_counts, "video_profile_level": prof_counts,
            "fps": fps_counts, "audio_tracks": len(audio_v),
            "video_only_indices": [v["index"] for v in noaudio_v],
            "total_duration_seconds": round(sum(v["original"]["format_duration"] for v in ok_v), 5),
            "video_only_detail": [
                {"index": v["index"], "filename": v["filename"], "duration_s": v["original"]["format_duration"],
                 "nb_frames": v["original"]["nb_frames"]} for v in noaudio_v],
        },
        "decoded_audio_summary": {
            "tracks_with_audio": len(audio_v),
            "silent_in_both_count": len(silent_recs),
            "silent_indices": [v["index"] for v in silent_recs],
            "audible_indices": audible_idx,
            "audible_detail": [
                {"index": v["index"], "filename": v["filename"],
                 "original_rms": v["decoded_audio_samples"]["original_rms"],
                 "prepared_rms": v["decoded_audio_samples"]["prepared_rms"],
                 "correlation": v["decoded_audio_samples"]["correlation"],
                 "snr_db": v["decoded_audio_samples"]["snr_db"],
                 "best_lag_samples": v["decoded_audio_samples"]["best_lag_samples"],
                 "original_samples": v["decoded_audio_samples"]["original_samples"],
                 "prepared_samples": v["decoded_audio_samples"]["prepared_samples"],
                 "original_pcm_sha256": v["decoded_audio_samples"]["original_pcm_sha256"],
                 "prepared_pcm_sha256": v["decoded_audio_samples"]["prepared_pcm_sha256"]}
                for v in audible_recs],
            "correlation_min": min(corrs) if corrs else None,
            "snr_db_min": min(snrs) if snrs else None,
            "lag_samples_unique": sorted({v["decoded_audio_samples"]["best_lag_samples"] for v in audio_v}),
            "max_abs_samples_delta": max(sample_deltas) if sample_deltas else None,
            "original_media_finding": (
                "81 of 84 original movie AAC-LC 48 kHz stereo tracks decode to digital silence (all-zero PCM) "
                "despite declared bitrates; only movies 68/69/70 (T_PRERENDER_OP_EN/JP/SC) carry audible audio. "
                "The prepared pack preserves this classification exactly: 81 silent bit-identical zero-PCM tracks, "
                "3 audible lossy AAC 128k transcodes aligned at lag 0."),
        },
        "max_video_duration_delta_ms": max(vdur_deltas) if vdur_deltas else None,
        "max_audio_duration_delta_ms": max(adur_deltas) if adur_deltas else None,
        "expected_transcode_differences": [
            "prepared resolution uniformly 1280x720 (original: 2560x1440 x66, 1920x1080 x18, 1320x600 x1)",
            "prepared profile/level High@L4.0 (original: Main@L5.0 x66, High@L4.2 x17, Main@L4.2 x1, Main@L3.1 x1)",
            "prepared bitrates lower (libx264 CRF23 preset fast + AAC 128k)",
            (f"audible tracks ({'/'.join(str(i) for i in audible_idx)}) are lossy AAC re-encodes: "
             f"not bit-identical, lag 0, corr {min(corrs):.6f}, SNR {min(snrs):.3f} dB")
            if audible_recs else "no audible tracks",
        ],
        "checks": checks,
        "summary": summary,
        "videos": videos,
        "tool_wall_seconds": round(time.time() - t0, 2),
    }
    out_path = Path(args.out_dir) / "par09_row_b.json"
    write_json(out_path, out)
    print(f"P09-B verdict={verdict} checks={summary['passed']}/{summary['total']} "
          f"decode_clean={all(v['decode_original']['clean'] and v['decode_prepared']['clean'] for v in ok_v)} "
          f"audio_snr[min/med/max]={snrs} corr_min={min(corrs) if corrs else None} "
          f"lag={sorted({v['decoded_audio_samples']['best_lag_samples'] for v in audio_v})} "
          f"silent={len(silent_recs)} audible={audible_idx} max_vdur_delta_ms={max(vdur_deltas):.4f}")
    for c in summary["failed_checks"]:
        print(f"  FAIL {c['check']}: {c['detail'][:240]}")
    return 0 if verdict == "PASS" else 1


# --------------------------------------------------------------------------- P09-D

def validate_stage(uroot: Path, expected_manifest_sha: str | None = None) -> dict:
    """Validate an extracted /app0 movie stage against its own manifest and the
    known-good uniform720 contract.  Returns a dict with per-aspect checks and
    an overall ``stage_ok`` boolean (used for the stale-manifest negative control)."""
    mp = uroot / "movies" / "prepared_movies_manifest.json"
    out: dict[str, Any] = {"uroot": str(uroot), "manifest_path": str(mp), "manifest_exists": mp.exists()}
    if not mp.exists():
        out.update({"stage_ok": False, "failures": ["manifest missing"]})
        return out
    msha = sha256_file(mp)
    man = load_json(mp)
    vids = sorted(man.get("videos", []), key=lambda v: v["index"])
    recomputed = pack_digest(vids) if vids else None
    failures: list[str] = []
    if expected_manifest_sha and msha != expected_manifest_sha:
        failures.append(f"manifest sha256 {msha} != expected {expected_manifest_sha}")
    if man.get("schema") != "dgps4.prepared-movies.v1":
        failures.append(f"schema {man.get('schema')}")
    if man.get("policy") != "uniform720":
        failures.append(f"policy {man.get('policy')} != uniform720")
    if len(vids) != EXPECTED_ORIGINAL_COUNT:
        failures.append(f"video count {len(vids)} != 85")
    if recomputed != man.get("summary", {}).get("pack_digest_sha256"):
        failures.append("pack_digest mismatch manifest summary")
    if recomputed != EXPECTED_PACK_DIGEST:
        failures.append(f"pack_digest {recomputed} != {EXPECTED_PACK_DIGEST}")
    missing, sha_bad, bytes_bad = [], [], []
    total = 0
    payload_sha = {}
    for v in vids:
        p = uroot / v.get("output_relpath", f"movies/movie_{v['index']:02d}.mp4")
        if not p.exists():
            missing.append(v["index"])
            continue
        total += p.stat().st_size
        if p.stat().st_size != int(v["output"]["bytes"]):
            bytes_bad.append(v["index"])
        s = sha256_file(p)
        payload_sha[v["index"]] = s
        if s != v["output"]["sha256"]:
            sha_bad.append(v["index"])
    if missing:
        failures.append(f"payloads missing: {missing[:5]}")
    if sha_bad:
        failures.append(f"payload sha mismatch: {sha_bad[:5]}")
    if bytes_bad:
        failures.append(f"payload byte mismatch: {bytes_bad[:5]}")
    if total != EXPECTED_UNIFORM_BYTES:
        failures.append(f"total payload bytes {total} != {EXPECTED_UNIFORM_BYTES}")
    assets_m = uroot / "assets" / "prepared_movies_manifest.json"
    assets_sha = sha256_file(assets_m) if assets_m.exists() else None
    eboot = uroot / "eboot.bin"
    eboot_refs = eboot.read_bytes().count(b"prepared_movies_manifest.json") if eboot.exists() else -1
    out.update({
        "manifest_sha256": msha,
        "policy": man.get("policy"),
        "generated_utc": man.get("generated_utc"),
        "videos": len(vids),
        "pack_digest_recorded": man.get("summary", {}).get("pack_digest_sha256"),
        "pack_digest_recomputed": recomputed,
        "escalated": man.get("summary", {}).get("escalated"),
        "actions": man.get("summary", {}).get("actions"),
        "payloads_present": len(vids) - len(missing),
        "payloads_sha_match": len(vids) - len(missing) - len(sha_bad),
        "total_payload_bytes": total,
        "assets_manifest_sha256": assets_sha,
        "assets_manifest_identical": assets_sha == msha,
        "eboot_manifest_refs": eboot_refs,
        "payload_sha256": payload_sha,
        "failures": failures,
        "stage_ok": not failures,
    })
    return out


def _pin_artifact(path: Path, expected_sha: str, expected_bytes: int | None = None) -> dict:
    if not path.exists():
        return {"path": str(path), "exists": False, "pin_match": False}
    size = path.stat().st_size
    sha = sha256_file(path)
    return {"path": str(path), "exists": True, "bytes": size, "sha256": sha,
            "pin_match": sha == expected_sha and (expected_bytes is None or size == expected_bytes)}


def cmd_row_d(args: argparse.Namespace) -> int:
    t0 = time.time()
    checks: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    cand_uroot = Path(args.candidate_uroot)
    succ_uroot = Path(args.successor_uroot)

    stage = validate_stage(cand_uroot, EXPECTED_SHIPPED_MANIFEST_SHA256)
    check(checks, "canonical.stage_fresh_uniform720_manifest_payloads",
          stage["stage_ok"], "; ".join(stage.get("failures", []))[:300])
    check(checks, "canonical.stage_manifest_sha256_370f53cf",
          stage.get("manifest_sha256") == EXPECTED_SHIPPED_MANIFEST_SHA256, str(stage.get("manifest_sha256")))
    check(checks, "canonical.stage_payloads_85_match_118386369B",
          stage.get("payloads_sha_match") == 85 and stage.get("total_payload_bytes") == EXPECTED_UNIFORM_BYTES,
          f"matched={stage.get('payloads_sha_match')} bytes={stage.get('total_payload_bytes')}")
    check(checks, "canonical.stage_pack_digest_a670e088",
          stage.get("pack_digest_recomputed") == EXPECTED_PACK_DIGEST, str(stage.get("pack_digest_recomputed")))
    check(checks, "canonical.stage_escalated_0_normalized",
          stage.get("escalated") == 0, f"escalated={stage.get('escalated')}")
    check(checks, "canonical.assets_video_manifest_identical",
          stage.get("assets_manifest_identical") is True, str(stage.get("assets_manifest_sha256")))
    check(checks, "canonical.eboot_references_prepared_movies_manifest",
          (stage.get("eboot_manifest_refs") or 0) > 0, f"refs={stage.get('eboot_manifest_refs')}")

    # Successor /app0 stage
    succ = validate_stage(succ_uroot, EXPECTED_SHIPPED_MANIFEST_SHA256)
    check(checks, "successor.stage_fresh_uniform720_manifest_payloads",
          succ["stage_ok"], "; ".join(succ.get("failures", []))[:300])
    succ_vs_can_bad = []
    if succ["stage_ok"]:
        for i in range(85):
            if succ["payload_sha256"].get(i) != stage["payload_sha256"].get(i):
                succ_vs_can_bad.append(i)
    else:
        succ_vs_can_bad = list(range(85))
    check(checks, "successor.payloads_byte_identical_to_canonical_85", not succ_vs_can_bad,
          f"mismatch={succ_vs_can_bad[:5]}")

    # Canonical PKG + ELF/eboot pins
    pkg = _pin_artifact(Path(args.pkg), EXPECTED_CANON_PKG_SHA, EXPECTED_CANON_PKG_BYTES)
    check(checks, "canonical.pkg_sha256_c1d9a22a_bytes_2784952320", pkg["pin_match"],
          f"exists={pkg['exists']} bytes={pkg.get('bytes')} sha256={pkg.get('sha256')}")
    elf = _pin_artifact(Path(args.elf), EXPECTED_CANON_ELF_SHA, 8561560)
    check(checks, "canonical.elf_sha256_a1b86d9f_bytes_8561560", elf["pin_match"],
          f"bytes={elf.get('bytes')} sha256={elf.get('sha256')}")
    eboot = _pin_artifact(Path(args.eboot), EXPECTED_CANON_EBOOT_SHA, 6904240)
    check(checks, "canonical.eboot_sha256_38ff5b9e_bytes_6904240", eboot["pin_match"],
          f"bytes={eboot.get('bytes')} sha256={eboot.get('sha256')}")

    # Fresh extraction straight from the verified canonical PKG
    fresh_info: dict[str, Any] = {"uroot": args.fresh_extract_uroot, "present": False}
    if args.fresh_extract_uroot and Path(args.fresh_extract_uroot).exists():
        fresh = validate_stage(Path(args.fresh_extract_uroot), EXPECTED_SHIPPED_MANIFEST_SHA256)
        fresh_vs_can_bad = [i for i in range(85)
                            if fresh.get("payload_sha256", {}).get(i) != stage["payload_sha256"].get(i)]
        fresh_info = {
            "uroot": args.fresh_extract_uroot, "present": True,
            "stage_ok": fresh["stage_ok"], "manifest_sha256": fresh.get("manifest_sha256"),
            "payloads_sha_match": fresh.get("payloads_sha_match"),
            "total_payload_bytes": fresh.get("total_payload_bytes"),
            "pack_digest_recomputed": fresh.get("pack_digest_recomputed"),
            "payloads_identical_to_canonical": not fresh_vs_can_bad,
            "failures": fresh.get("failures", []),
        }
        check(checks, "fresh_pkg_extract.stage_fresh_and_identical_to_canonical",
              fresh["stage_ok"] and not fresh_vs_can_bad,
              f"stage_ok={fresh['stage_ok']} mismatched={fresh_vs_can_bad[:5]} failures={fresh.get('failures', [])[:2]}")
    else:
        check(checks, "fresh_pkg_extract.stage_fresh_and_identical_to_canonical", False,
              "fresh extraction uroot not available")

    # Successor metadata pins (PKG binary not staged on this RDP; SHA256SUMS.txt in build dir)
    succ_pkg_file = Path(args.successor_pkg)
    succ_elf = _pin_artifact(Path(args.successor_elf), EXPECTED_CAND961_ELF_SHA, 9092056)
    succ_eboot = _pin_artifact(Path(args.successor_eboot), EXPECTED_CAND961_EBOOT_SHA, 7382464)
    succ_sums = {}
    for label, name in (("canonical", Path(args.canon_sums)), ("candidate961", Path(args.successor_sums))):
        if name.exists():
            txt = name.read_text(encoding="utf-8", errors="replace")
            parsed = {}
            for line in txt.splitlines():
                parts = line.split(" *", 1)
                if len(parts) == 2:
                    parsed[parts[1].strip()] = parts[0].strip()
            succ_sums[label] = {"path": str(name), "sha256": sha256_file(name),
                                "pkg": parsed.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"),
                                "elf": parsed.get("drunken_goddess.elf"),
                                "eboot": parsed.get("drunken_goddess.eboot.bin")}
    check(checks, "candidate961.metadata_pins_in_SHA256SUMS",
          succ_sums.get("candidate961", {}).get("pkg") == EXPECTED_CAND961_PKG_SHA
          and succ_sums.get("candidate961", {}).get("elf") == EXPECTED_CAND961_ELF_SHA
          and succ_sums.get("candidate961", {}).get("eboot") == EXPECTED_CAND961_EBOOT_SHA,
          f"pkg={succ_sums.get('candidate961', {}).get('pkg')}")
    check(checks, "candidate961.elf_and_eboot_pins",
          succ_elf["pin_match"] and succ_eboot["pin_match"],
          f"elf={succ_elf.get('sha256')} eboot={succ_eboot.get('sha256')}")
    succ_pkg_exists = succ_pkg_file.exists()
    succ_pkg_note = ("candidate961 PKG binary not staged on this RDP; SHA256SUMS.txt metadata pin "
                     f"{EXPECTED_CAND961_PKG_SHA} recorded (build dir {succ_pkg_file.parent})")
    if succ_pkg_exists:
        sp = _pin_artifact(succ_pkg_file, EXPECTED_CAND961_PKG_SHA, 2785411072)
        check(checks, "candidate961.pkg_sha256_961a4c82", sp["pin_match"],
              f"bytes={sp.get('bytes')} sha256={sp.get('sha256')}")

    # Stale-manifest negative control: same validator must reject a tree carrying the
    # stale in-tree action-policy manifest (1df0c144...) even if the payloads exist.
    neg_uroot = Path(args.neg_uroot)
    neg = validate_stage(neg_uroot, EXPECTED_SHIPPED_MANIFEST_SHA256)
    neg_manifest_sha = neg.get("manifest_sha256")
    check(checks, "negative_control.stale_tree_manifest_is_1df0c144",
          neg_manifest_sha == EXPECTED_INTREE_SHA256,
          f"manifest_sha256={neg_manifest_sha}")
    check(checks, "negative_control.validator_rejects_stale_manifest_tree",
          neg["stage_ok"] is False and neg.get("policy") == "action",
          f"stage_ok={neg['stage_ok']} policy={neg.get('policy')} failures={neg.get('failures', [])[:3]}")
    mismatches.append({
        "id": "P09-D-M1",
        "severity": "tracked-tree-staleness",
        "summary": "the in-tree repo manifest (1df0c144..., action policy) staged as a tree is rejected by the "
                   "same validator that accepts the candidate /app0 stage; candidate payloads are the uniform720 set",
        "validator_rejected_stale_tree": neg["stage_ok"] is False,
        "stale_failures": neg.get("failures", []),
    })
    if not succ_pkg_exists:
        mismatches.append({
            "id": "P09-D-M2",
            "severity": "candidate-binary-unavailable-local",
            "summary": "candidate961 PKG binary (961a4c82...) is not staged on agent-4 RDP; its /app0 stage, ELF and "
                       "eboot were verified and its PKG pin is checked against the build SHA256SUMS.txt metadata only",
            "note": succ_pkg_note,
        })

    summary = summarize_checks(checks)
    verdict = "PASS" if summary["failed"] == 0 else "FAIL"
    out = {
        "row": "P09-D",
        "title": "staging/PKG movie freshness + stale-manifest negative control",
        "verdict": verdict,
        "candidate_label": args.candidate_label,
        "successor_label": args.successor_label,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "canonical_stage": {k: v for k, v in stage.items() if k != "payload_sha256"},
        "successor_stage": {k: v for k, v in succ.items() if k != "payload_sha256"},
        "successor_payloads_identical_to_canonical": not succ_vs_can_bad,
        "fresh_pkg_extraction": fresh_info,
        "artifacts": {
            "canonical_pkg": pkg, "canonical_elf": elf, "canonical_eboot": eboot,
            "candidate961_pkg": {"path": str(succ_pkg_file), "exists": succ_pkg_exists,
                                 "metadata_pin_from_SHA256SUMS": EXPECTED_CAND961_PKG_SHA,
                                 "note": succ_pkg_note},
            "candidate961_elf": succ_elf, "candidate961_eboot": succ_eboot,
            "sha256sums": succ_sums,
        },
        "negative_control": {
            "description": "hardlink tree of the candidate /app0 movies but with the stale in-tree manifest "
                           "(1df0c144..., policy=action) at movies/prepared_movies_manifest.json",
            "uroot": str(neg_uroot),
            "manifest_sha256": neg_manifest_sha,
            "validator_stage_ok": neg["stage_ok"],
            "rejected": neg["stage_ok"] is False,
            "failures": neg.get("failures", []),
            "policy": neg.get("policy"),
            "pack_digest_recomputed": neg.get("pack_digest_recomputed"),
        },
        "mismatches": mismatches,
        "checks": checks,
        "summary": summary,
        "tool_wall_seconds": round(time.time() - t0, 2),
    }
    out_path = Path(args.out_dir) / "par09_row_d.json"
    write_json(out_path, out)
    print(f"P09-D verdict={verdict} checks={summary['passed']}/{summary['total']} "
          f"cand_stage_ok={stage['stage_ok']} manifest={(stage.get('manifest_sha256') or '')[:8]} "
          f"neg_rejected={neg['stage_ok'] is False} "
          f"fresh_extract_ok={fresh_info.get('stage_ok') if fresh_info.get('present') else None} "
          f"succ_pkg_present={succ_pkg_exists}")
    for c in summary["failed_checks"]:
        print(f"  FAIL {c['check']}: {c['detail'][:240]}")
    return 0 if verdict == "PASS" else 1


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="row", required=True)

    a = sub.add_parser("row-a")
    a.add_argument("--repo", default=".")
    a.add_argument("--candidate-uroot", default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot")
    a.add_argument("--candidate-label", default="canonical-v2.1-c1d9a22a")
    a.add_argument("--pak", default=PAK_DEFAULT)
    a.add_argument("--fresh-orig-manifest", default=FRESH_ORIG_MANIFEST_DEFAULT)
    a.add_argument("--regen-manifest", default=r"C:\dgps4-cache\analysis\par09_prepared_manifest.json")
    a.add_argument("--regen-movies", default=r"C:\dgps4-cache\analysis\video_prepared_720_par09\movies")
    a.add_argument("--out-dir", default="reports/evidence/par09")
    a.set_defaults(func=cmd_row_a)

    b = sub.add_parser("row-b")
    b.add_argument("--repo", default=".")
    b.add_argument("--candidate-uroot", default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot")
    b.add_argument("--candidate-label", default="canonical-v2.1-c1d9a22a")
    b.add_argument("--ffmpeg", default=FFMPEG_DEFAULT)
    b.add_argument("--ffprobe", default=FFPROBE_DEFAULT)
    b.add_argument("--jobs", type=int, default=4)
    b.add_argument("--out-dir", default="reports/evidence/par09")
    b.set_defaults(func=cmd_row_b)

    d = sub.add_parser("row-d")
    d.add_argument("--candidate-uroot", default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot")
    d.add_argument("--candidate-label", default="canonical-v2.1-c1d9a22a")
    d.add_argument("--successor-uroot", default=r"C:\dgps4-a4\work\p93_a4\cand961_extract\uroot")
    d.add_argument("--successor-label", default="a19-successor-961a4c82")
    d.add_argument("--pkg", default=r"C:\dgps4-a4\work\p93_a4\canon\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    d.add_argument("--elf", default=r"C:\dgps4-a4\work\p93_a4\canon\drunken_goddess.elf")
    d.add_argument("--eboot", default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot\eboot.bin")
    d.add_argument("--successor-pkg", default=r"C:\dgps4-a4\work\p93_a4\cand961\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    d.add_argument("--successor-elf", default=r"C:\dgps4-a4\work\p93_a4\cand961\drunken_goddess.elf")
    d.add_argument("--successor-eboot", default=r"C:\dgps4-a4\work\p93_a4\cand961\drunken_goddess.eboot.bin")
    d.add_argument("--canon-sums", default=r"C:\dgps4-a4\work\p93_a4\canon\SHA256SUMS.txt")
    d.add_argument("--successor-sums", default=r"C:\dgps4-a4\work\p93_a4\cand961\SHA256SUMS.txt")
    d.add_argument("--neg-uroot", default=r"C:\dgps4-a4\work\par09\neg_stale_uroot")
    d.add_argument("--fresh-extract-uroot", default=r"C:\dgps4-a4\work\par09\pkg_fresh\uroot")
    d.add_argument("--out-dir", default="reports/evidence/par09")
    d.set_defaults(func=cmd_row_d)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
