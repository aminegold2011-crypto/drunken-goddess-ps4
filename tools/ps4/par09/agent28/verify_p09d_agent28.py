#!/usr/bin/env python3
"""par09 P09-D (agent-28): independent staged-movie / manifest freshness verifier.

Compares an extracted PS4 candidate tree (``uroot``) against the canonical
uniform720 movie staging contract and the ORIGINAL game movie inventory
(freshly extracted from the shipping UE5 pak):

  * the three staged manifest copies must all be the canonical uniform720
    manifest bytes (sha256 370f53cf..., 292017 B) and reject the stale tracked
    action-policy manifest (sha256 1df0c144..., 165744 B);
  * the manifest must be semantically valid (schema/policy/85 transcode
    entries/verify flags/summary counts) and recompute pack_digest
    a670e088... from (index, action, input_sha256, output_sha256, bytes);
  * both staged payload directories (movies/ and assets/video/) must contain
    exactly movie_00..84.mp4 whose sha256/bytes equal the manifest outputs,
    118386369 B total, and recompute the same pack digest from disk bytes;
  * assets/manifest.json must list all 85 loose video/movie_XX.mp4 entries
    with matching sha256/size and video meta;
  * manifest input records (85/85) must equal the freshly extracted ORIGINAL
    movie files (bytes + sha256) and the committed original inventory pins
    (extracted_manifest 5a3c8e2b, video_inventory a706f8b9);
  * eboot.bin / ELF must be the canonical pins and reference the staged
    manifest paths;
  * optional fresh ffprobe + full decode pass over the 85 extracted movies/.

This tool is independent of peer verifiers (own implementation). Exit code 0
only when every executed check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.par09.agent28.p09d-freshness/1"
TOOL = "tools/ps4/par09/agent28/verify_p09d_agent28.py"

EXPECTED_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_MANIFEST_BYTES = 292017
STALE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_MANIFEST_BYTES = 165744
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_OUTPUT_BYTES = 118386369
EXPECTED_INPUT_BYTES = 484012981
EXPECTED_OUTPUT_RESOLUTION = {"1280x720": 85}
EXPECTED_OUTPUT_PROFILES = {"High@L4.0": 85}
EXPECTED_MOVIES = 85

EXPECTED_ORIGINAL_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
EXPECTED_VIDEO_INVENTORY_SHA256 = "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"
EXPECTED_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
EXPECTED_EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"

# canonical PKG (per-session override possible for successor builds)
DEFAULT_PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
DEFAULT_PKG_BYTES = 2784952320

MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
STAGED_ORIGINAL_ARTIFACTS = (
    ("analysis/video/video_inventory.json", EXPECTED_VIDEO_INVENTORY_SHA256),
)

REQUIRED_REF_STRINGS = {
    "eboot": (
        b"/app0/movies/prepared_movies_manifest.json",
        b"/app0/assets/prepared_movies_manifest.json",
        b"analysis/video/prepared_movies_manifest.json",
    ),
    "elf": (
        b"/app0/movies/prepared_movies_manifest.json",
        b"/app0/assets/prepared_movies_manifest.json",
        b"analysis/video/prepared_movies_manifest.json",
    ),
}

VERIFY_FLAGS = ("probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_pack_digest(records: list[dict[str, Any]]) -> str:
    """sha256 over ASCII lines index\\taction\\tinput_sha\\toutput_sha\\toutput_bytes\\n."""
    lines = []
    for rec in sorted(records, key=lambda r: r["index"]):
        lines.append(
            "{}\t{}\t{}\t{}\t{}\n".format(
                rec["index"], rec["action"], rec["input_sha256"], rec["output_sha256"], rec["output_bytes"]
            )
        )
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def _strip_volatile(manifest: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(manifest))
    out.pop("generated_utc", None)
    ext = out.get("extraction")
    if isinstance(ext, dict):
        ext.pop("out_dir", None)
        ext.pop("stale_files_in_out_dir", None)
    for v in out.get("videos", []):
        v.pop("extracted_path", None)
    return out


def run_verification(
    uroot: Path,
    *,
    original_video_dir: Path | None = None,
    original_manifest_fresh: Path | None = None,
    committed_extracted_manifest: Path | None = None,
    stale_manifest: Path | None = None,
    pkg: Path | None = None,
    pkg_sha256: str = DEFAULT_PKG_SHA256,
    pkg_bytes: int = DEFAULT_PKG_BYTES,
    elf_path: Path | None = None,
    ffmpeg: str | None = None,
    ffprobe: str | None = None,
    decode_check: bool = False,
    skip_original: bool = False,
    skip_eboot: bool = False,
) -> dict[str, Any]:
    t0 = time.time()
    checks: list[dict[str, Any]] = []

    def add(cid: str, ok: bool, **detail: Any) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    # --- 1. PKG identity (optional) -------------------------------------------------
    if pkg is not None:
        if pkg.is_file():
            got_bytes = pkg.stat().st_size
            got_sha = sha256_file(pkg)
            add(
                "pkg_identity",
                got_bytes == pkg_bytes and got_sha == pkg_sha256,
                path=str(pkg),
                bytes=got_bytes,
                sha256=got_sha,
                expected_bytes=pkg_bytes,
                expected_sha256=pkg_sha256,
            )
        else:
            add("pkg_identity", False, path=str(pkg), error="pkg missing")

    # --- 2. manifest copies ---------------------------------------------------------
    copy_rows = []
    copies_ok = True
    for rel in MANIFEST_COPIES:
        p = uroot / rel
        if not p.is_file():
            copies_ok = False
            copy_rows.append({"rel": rel, "present": False})
            continue
        b = p.read_bytes()
        sh = sha256_bytes(b)
        ok = len(b) == EXPECTED_MANIFEST_BYTES and sh == EXPECTED_MANIFEST_SHA256
        if not ok:
            copies_ok = False
        copy_rows.append(
            {
                "rel": rel,
                "present": True,
                "bytes": len(b),
                "sha256": sh,
                "is_canonical_uniform720": ok,
                "is_stale_1df0c144": sh == STALE_MANIFEST_SHA256,
            }
        )
    # runtime candidate #3 (/app0/prepared_movies_manifest.json) is optional; record if present
    alt = uroot / "prepared_movies_manifest.json"
    add(
        "manifest_copies",
        copies_ok,
        copies=copy_rows,
        expected_sha256=EXPECTED_MANIFEST_SHA256,
        expected_bytes=EXPECTED_MANIFEST_BYTES,
        stale_sha256=STALE_MANIFEST_SHA256,
        alt_root_copy_present=alt.is_file(),
    )

    # --- 3. manifest semantics ------------------------------------------------------
    manifest: dict[str, Any] | None = None
    semantics_ok = False
    sem_errors: list[str] = []
    sem_detail: dict[str, Any] = {}
    mp = uroot / MANIFEST_COPIES[0]
    if not mp.is_file():
        mp = uroot / MANIFEST_COPIES[1]
    if mp.is_file():
        try:
            manifest = json.loads(mp.read_text(encoding="utf-8"))
        except Exception as exc:  # pragma: no cover
            sem_errors.append(f"manifest parse error: {exc}")
    else:
        sem_errors.append("no manifest copy present")

    if manifest is not None:
        def want(cond: bool, msg: str) -> None:
            if not cond:
                sem_errors.append(msg)

        want(manifest.get("schema") == "dgps4.prepared-movies.v1", "schema != dgps4.prepared-movies.v1")
        want(manifest.get("policy") == "uniform720", f"policy != uniform720 ({manifest.get('policy')!r})")
        videos = manifest.get("videos")
        want(isinstance(videos, list) and len(videos) == EXPECTED_MOVIES, "videos len != 85")
        videos = videos if isinstance(videos, list) else []
        idxs = [v.get("index") for v in videos if isinstance(v, dict)]
        want(idxs == list(range(EXPECTED_MOVIES)), "video index sequence != 0..84")
        summary = manifest.get("summary") or {}
        want(isinstance(summary, dict), "summary missing")
        if isinstance(summary, dict):
            want(summary.get("inputs") == EXPECTED_MOVIES, "summary.inputs != 85")
            want(summary.get("outputs") == EXPECTED_MOVIES, "summary.outputs != 85")
            want(summary.get("passed") == EXPECTED_MOVIES, "summary.passed != 85")
            want(summary.get("failed") == 0, "summary.failed != 0")
            want(summary.get("actions") == {"transcode": 85}, "summary.actions != {transcode:85}")
            want(summary.get("input_bytes") == EXPECTED_INPUT_BYTES, "summary.input_bytes != 484012981")
            want(summary.get("output_bytes") == EXPECTED_OUTPUT_BYTES, "summary.output_bytes != 118386369")
            want(summary.get("pack_digest_sha256") == EXPECTED_PACK_DIGEST, "summary.pack_digest_sha256 != a670e088")
            want(summary.get("output_resolutions") == EXPECTED_OUTPUT_RESOLUTION, "summary.output_resolutions != 1280x720:85")
            want(summary.get("output_video_profiles") == EXPECTED_OUTPUT_PROFILES, "summary.output_video_profiles != High@L4.0:85")
            chk = summary.get("checks") or {}
            for k in ("probe_ok", "faststart_ok", "decode_ok", "frames_ok", "fps_ok", "duration_ok", "audio_ok", "no_ctts_ok"):
                want(chk.get(k) == EXPECTED_MOVIES, f"summary.checks.{k} != 85")
        out_bytes_sum = 0
        in_bytes_sum = 0
        recs: list[dict[str, Any]] = []
        for i, v in enumerate(videos):
            if not isinstance(v, dict):
                sem_errors.append(f"videos[{i}] not object")
                continue
            want(v.get("index") == i, f"videos[{i}].index != {i}")
            want(v.get("action") == "transcode", f"videos[{i}].action != transcode ({v.get('action')!r})")
            want(v.get("output_relpath") == f"movies/movie_{i:02d}.mp4", f"videos[{i}].output_relpath wrong")
            want(v.get("app0_path") == f"/app0/movies/movie_{i:02d}.mp4", f"videos[{i}].app0_path wrong")
            inp = v.get("input") or {}
            outp = v.get("output") or {}
            ver = v.get("verify") or {}
            for f in VERIFY_FLAGS:
                if ver.get(f) is not True:
                    sem_errors.append(f"videos[{i}].verify.{f} not true")
            if ver.get("errors") not in ([], None):
                sem_errors.append(f"videos[{i}].verify.errors non-empty")
            if v.get("ok") is not True or v.get("errors") not in ([], None):
                sem_errors.append(f"videos[{i}].ok/errors not clean")
            if outp.get("width") != 1280 or outp.get("height") != 720:
                sem_errors.append(f"videos[{i}].output resolution != 1280x720")
            if outp.get("profile") != "High" or outp.get("level") != 40:
                sem_errors.append(f"videos[{i}].output profile/level != High@L4.0")
            if outp.get("faststart") is not True or outp.get("has_ctts") is not False:
                sem_errors.append(f"videos[{i}].output faststart/no_ctts wrong")
            if not (isinstance(inp.get("sha256"), str) and len(inp["sha256"]) == 64):
                sem_errors.append(f"videos[{i}].input.sha256 malformed")
            if not (isinstance(outp.get("sha256"), str) and len(outp["sha256"]) == 64):
                sem_errors.append(f"videos[{i}].output.sha256 malformed")
            out_bytes_sum += int(outp.get("bytes") or 0)
            in_bytes_sum += int(inp.get("bytes") or 0)
            recs.append(
                {
                    "index": i,
                    "action": v.get("action"),
                    "input_sha256": inp.get("sha256"),
                    "output_sha256": outp.get("sha256"),
                    "output_bytes": int(outp.get("bytes") or 0),
                    "input_bytes": int(inp.get("bytes") or 0),
                }
            )
        want(out_bytes_sum == EXPECTED_OUTPUT_BYTES, f"sum(output.bytes)={out_bytes_sum} != 118386369")
        want(in_bytes_sum == EXPECTED_INPUT_BYTES, f"sum(input.bytes)={in_bytes_sum} != 484012981")
        recomputed = compute_pack_digest(recs) if len(recs) == EXPECTED_MOVIES else ""
        want(recomputed == EXPECTED_PACK_DIGEST, f"recomputed pack_digest {recomputed[:16]} != a670e088")
        sem_detail = {
            "manifest_path": str(mp),
            "schema": manifest.get("schema"),
            "policy": manifest.get("policy"),
            "videos": len(videos),
            "summary_escalated": summary.get("escalated") if isinstance(summary, dict) else None,
            "summary_output_bytes": out_bytes_sum,
            "summary_input_bytes": in_bytes_sum,
            "recomputed_pack_digest": recomputed,
            "source_manifest": manifest.get("source_manifest"),
            "generated_utc": manifest.get("generated_utc"),
        }
        semantics_ok = not sem_errors
    add(
        "manifest_semantics",
        semantics_ok,
        errors=sem_errors[:30],
        error_count=len(sem_errors),
        **sem_detail,
    )

    # --- 4. payload staging (movies/ + assets/video/) --------------------------------
    payload_errors: list[str] = []
    payload_detail: dict[str, Any] = {}
    disk_records: list[dict[str, Any]] = []
    by_index: dict[int, dict[str, Any]] = {}
    if manifest is not None and isinstance(manifest.get("videos"), list):
        for v in manifest["videos"]:
            if isinstance(v, dict) and isinstance(v.get("index"), int):
                by_index[v["index"]] = v
    for sub in ("movies", "assets/video"):
        d = uroot / sub
        if not d.is_dir():
            payload_errors.append(f"{sub}: directory missing")
            continue
        mp4s = sorted(p.name for p in d.iterdir() if p.is_file() and p.name.lower().endswith(".mp4"))
        expected_names = [f"movie_{i:02d}.mp4" for i in range(EXPECTED_MOVIES)]
        missing = [n for n in expected_names if n not in mp4s]
        extra = [n for n in mp4s if n not in expected_names]
        if missing:
            payload_errors.append(f"{sub}: missing {missing[:10]}")
        if extra:
            payload_errors.append(f"{sub}: extra mp4 {extra[:10]}")
        total = 0
        sha_by_idx: dict[int, str] = {}
        for i in range(EXPECTED_MOVIES):
            p = d / f"movie_{i:02d}.mp4"
            if not p.is_file():
                continue
            size = p.stat().st_size
            sh = sha256_file(p)
            total += size
            sha_by_idx[i] = sh
            v = by_index.get(i)
            if v is None:
                payload_errors.append(f"{sub}: no manifest video record for index {i}")
                continue
            outp = v.get("output") or {}
            if size != outp.get("bytes"):
                payload_errors.append(f"{sub}/movie_{i:02d}.mp4 bytes {size} != manifest {outp.get('bytes')}")
            if sh != outp.get("sha256"):
                payload_errors.append(f"{sub}/movie_{i:02d}.mp4 sha256 {sh[:16]} != manifest {str(outp.get('sha256'))[:16]}")
        if sub == "movies":
            # digest from extracted disk bytes + manifest inputs/actions
            if len(sha_by_idx) == EXPECTED_MOVIES:
                for i in range(EXPECTED_MOVIES):
                    v = by_index.get(i, {})
                    disk_records.append(
                        {
                            "index": i,
                            "action": v.get("action"),
                            "input_sha256": (v.get("input") or {}).get("sha256"),
                            "output_sha256": sha_by_idx[i],
                            "output_bytes": (d / f"movie_{i:02d}.mp4").stat().st_size,
                        }
                    )
                dd = compute_pack_digest(disk_records)
                if dd != EXPECTED_PACK_DIGEST:
                    payload_errors.append(f"pack_digest recomputed from extracted movies/ = {dd} != a670e088")
            else:
                payload_errors.append(f"movies: only {len(sha_by_idx)}/85 payloads hashed")
        if total != EXPECTED_OUTPUT_BYTES:
            payload_errors.append(f"{sub}: total bytes {total} != 118386369")
        payload_detail[sub] = {"mp4_count": len(mp4s), "total_bytes": total, "missing": missing[:10], "extra": extra[:10]}
    # cross-dir equality
    if payload_detail.get("movies", {}).get("mp4_count") == 85 and payload_detail.get("assets/video", {}).get("mp4_count") == 85:
        eq_mismatch = 0
        for i in range(EXPECTED_MOVIES):
            a = uroot / "movies" / f"movie_{i:02d}.mp4"
            b = uroot / "assets" / "video" / f"movie_{i:02d}.mp4"
            if sha256_file(a) != sha256_file(b):
                eq_mismatch += 1
                payload_errors.append(f"movies/movie_{i:02d}.mp4 != assets/video/movie_{i:02d}.mp4")
        payload_detail["movies_vs_assets_video_mismatch"] = eq_mismatch
    if disk_records:
        payload_detail["pack_digest_from_extracted_disk"] = compute_pack_digest(disk_records)
    add(
        "payload_staging",
        not payload_errors,
        errors=payload_errors[:30],
        error_count=len(payload_errors),
        **payload_detail,
    )

    # --- 5. bundle manifest (assets/manifest.json) movie entries --------------------
    bundle_errors: list[str] = []
    bundle_detail: dict[str, Any] = {}
    bm = uroot / "assets" / "manifest.json"
    if not bm.is_file():
        bundle_errors.append("assets/manifest.json missing")
    else:
        try:
            bdoc = json.loads(bm.read_text(encoding="utf-8"))
            entries = bdoc.get("entries") or []
            ventries = [e for e in entries if isinstance(e, dict) and str(e.get("path", "")).startswith("video/")]
            bundle_detail["bundle_manifest_sha256"] = sha256_file(bm)
            bundle_detail["total_entries"] = len(entries)
            bundle_detail["video_entries"] = len(ventries)
            if len(ventries) != EXPECTED_MOVIES:
                bundle_errors.append(f"video entries {len(ventries)} != 85")
            seen = set()
            for e in ventries:
                m = e.get("path", "")
                name = Path(m).name
                seen.add(name)
                if not (name.startswith("movie_") and name.endswith(".mp4")):
                    bundle_errors.append(f"unexpected video entry {m}")
                    continue
                idx = int(name[6:8])
                disk = uroot / "assets" / "video" / name
                v = by_index.get(idx)
                if not disk.is_file():
                    bundle_errors.append(f"bundle entry {m} missing on disk")
                    continue
                if e.get("storage") != "loose":
                    bundle_errors.append(f"bundle entry {m} storage {e.get('storage')!r} != loose")
                dsh = sha256_file(disk)
                if e.get("sha256") != dsh:
                    bundle_errors.append(f"bundle entry {m} sha256 != disk {dsh[:16]}")
                if v is not None:
                    outp = v.get("output") or {}
                    if e.get("sha256") != outp.get("sha256"):
                        bundle_errors.append(f"bundle entry {m} sha256 != uniform720 manifest output")
                    if e.get("size") != outp.get("bytes") or e.get("raw_size") != outp.get("bytes"):
                        bundle_errors.append(f"bundle entry {m} size/raw_size != manifest output bytes")
                    meta = e.get("meta") or {}
                    if meta.get("width") != 1280 or meta.get("height") != 720:
                        bundle_errors.append(f"bundle entry {m} meta resolution != 1280x720")
                    if meta.get("video_codec") != "h264":
                        bundle_errors.append(f"bundle entry {m} meta video_codec != h264")
                    if bool(meta.get("has_audio")) != bool(outp.get("has_audio")):
                        bundle_errors.append(f"bundle entry {m} meta has_audio != manifest output")
            expected_names = {f"movie_{i:02d}.mp4" for i in range(EXPECTED_MOVIES)}
            if seen != expected_names:
                bundle_errors.append(f"bundle video names diff missing={sorted(expected_names - seen)[:5]} extra={sorted(seen - expected_names)[:5]}")
        except Exception as exc:
            bundle_errors.append(f"bundle manifest parse error: {exc}")
    add(
        "bundle_manifest_movies",
        not bundle_errors,
        errors=bundle_errors[:30],
        error_count=len(bundle_errors),
        **bundle_detail,
    )

    # --- 6. staged original-derived artifacts ---------------------------------------
    art_errors: list[str] = []
    art_rows = []
    for rel, exp_sha in STAGED_ORIGINAL_ARTIFACTS:
        p = uroot / rel
        if not p.is_file():
            art_errors.append(f"{rel} missing")
            art_rows.append({"rel": rel, "present": False})
            continue
        sh = sha256_file(p)
        ok = sh == exp_sha
        if not ok:
            art_errors.append(f"{rel} sha256 {sh[:16]} != {exp_sha[:16]}")
        art_rows.append({"rel": rel, "present": True, "sha256": sh, "bytes": p.stat().st_size, "matches_pin": ok})
    add("staged_original_artifacts", not art_errors, errors=art_errors, artifacts=art_rows)

    # --- 7. eboot / ELF identity + manifest path references -------------------------
    if skip_eboot:
        add("eboot_elf_manifest_refs", True, skipped=True)
    else:
        ee_errors: list[str] = []
        ee_detail: dict[str, Any] = {}
        targets: list[tuple[str, Path]] = [("eboot", uroot / "eboot.bin")]
        if elf_path is not None:
            targets.append(("elf", Path(elf_path)))
        elif (uroot / "drunken_goddess.elf").is_file():
            targets.append(("elf", uroot / "drunken_goddess.elf"))
        for name, p in targets:
            if not p.is_file():
                ee_errors.append(f"{p.name} missing")
                continue
            data = p.read_bytes()
            sh = sha256_bytes(data)
            exp = EXPECTED_EBOOT_SHA256 if name == "eboot" else EXPECTED_ELF_SHA256
            refs = {pat.decode("ascii"): data.count(pat) for pat in REQUIRED_REF_STRINGS[name]}
            for pat, cnt in refs.items():
                if cnt < 1:
                    ee_errors.append(f"{p.name} missing reference string {pat}")
            if sh != exp:
                ee_errors.append(f"{p.name} sha256 {sh} != expected {exp}")
            ee_detail[name] = {"path": str(p), "sha256": sh, "bytes": len(data), "ref_counts": refs, "matches_pin": sh == exp}
        ee_detail["elf_checked"] = any(t[0] == "elf" for t in targets)
        add("eboot_elf_manifest_refs", not ee_errors, errors=ee_errors, **ee_detail)

    # --- 8. original inventory parity (the ORIGINAL game comparison) ----------------
    if skip_original or original_video_dir is None or original_manifest_fresh is None:
        add("original_inventory_parity", True, skipped=True)
    else:
        op_errors: list[str] = []
        op_detail: dict[str, Any] = {}
        fresh_man = json.loads(original_manifest_fresh.read_text(encoding="utf-8"))
        fresh_videos = sorted(fresh_man.get("videos", []), key=lambda e: e.get("index", -1))
        op_detail["fresh_extracted_manifest_sha256"] = sha256_file(original_manifest_fresh)
        op_detail["fresh_extracted_manifest_videos"] = len(fresh_videos)
        op_detail["fresh_total_bytes"] = sum(int(v.get("bytes") or 0) for v in fresh_videos)
        if len(fresh_videos) != EXPECTED_MOVIES:
            op_errors.append(f"fresh original manifest videos {len(fresh_videos)} != 85")
        if op_detail["fresh_total_bytes"] != EXPECTED_INPUT_BYTES:
            op_errors.append(f"fresh original total bytes {op_detail['fresh_total_bytes']} != 484012981")
        # 8a. disk files freshly extracted from original shipping pak vs manifest inputs
        disk_mismatch = 0
        for i in range(EXPECTED_MOVIES):
            v = by_index.get(i)
            fv = fresh_videos[i] if i < len(fresh_videos) else {}
            if v is None:
                op_errors.append(f"manifest missing index {i}")
                continue
            inp = v.get("input") or {}
            if fv.get("index") != i:
                op_errors.append(f"fresh original index mismatch at {i}")
            if fv.get("sha256") != inp.get("sha256") or fv.get("bytes") != inp.get("bytes"):
                op_errors.append(f"index {i}: fresh original manifest sha/bytes != port manifest input")
            if v.get("filename") != fv.get("filename") or v.get("source_relpath") != fv.get("pak_path"):
                op_errors.append(f"index {i}: filename/pak_path differs from fresh original manifest")
            src = original_video_dir / str(v.get("source_relpath"))
            if not src.is_file():
                op_errors.append(f"index {i}: fresh original file missing {src}")
                continue
            dsize = src.stat().st_size
            if dsize != inp.get("bytes"):
                op_errors.append(f"index {i}: fresh original file bytes {dsize} != manifest input {inp.get('bytes')}")
            dsh = sha256_file(src)
            if dsh != inp.get("sha256"):
                disk_mismatch += 1
                op_errors.append(f"index {i}: fresh original file sha256 {dsh[:16]} != manifest input {str(inp.get('sha256'))[:16]}")
        op_detail["fresh_original_disk_mismatches"] = disk_mismatch
        # 8b. committed e04 manifest pin vs fresh extraction (path/time fields stripped)
        if committed_extracted_manifest is not None and committed_extracted_manifest.is_file():
            csha = sha256_file(committed_extracted_manifest)
            op_detail["committed_extracted_manifest_sha256"] = csha
            if csha != EXPECTED_ORIGINAL_MANIFEST_SHA256:
                op_errors.append(f"committed extracted manifest sha {csha[:16]} != 5a3c8e2b")
            committed = json.loads(committed_extracted_manifest.read_text(encoding="utf-8"))
            if _strip_volatile(committed) != _strip_volatile(fresh_man):
                # report which top-level keys differ
                a = _strip_volatile(committed)
                b = _strip_volatile(fresh_man)
                diff_keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
                # videos compare individually
                vdiff = 0
                for i in range(min(len(a.get("videos", [])), len(b.get("videos", [])))):
                    if a["videos"][i] != b["videos"][i]:
                        vdiff += 1
                op_errors.append(f"committed vs fresh extracted manifest differs keys={diff_keys} videos_diff={vdiff}")
                op_detail["manifest_diff_keys"] = diff_keys
                op_detail["manifest_videos_diff"] = vdiff
            else:
                op_detail["committed_vs_fresh_manifest_semantic_equal"] = True
        # 8c. original video_inventory pin vs manifest inputs
        invp = committed_extracted_manifest.parent / "video_inventory.json" if committed_extracted_manifest else None
        if invp is not None and invp.is_file():
            inv = json.loads(invp.read_text(encoding="utf-8"))
            imovies = inv.get("movies") or []
            op_detail["video_inventory_sha256"] = sha256_file(invp)
            op_detail["video_inventory_movies"] = len(imovies)
            if len(imovies) != EXPECTED_MOVIES:
                op_errors.append(f"video_inventory movies {len(imovies)} != 85")
            inv_by_rel = {m.get("pak_path_relative_to_mount"): m for m in imovies}
            inv_missing = 0
            for i in range(EXPECTED_MOVIES):
                v = by_index.get(i, {})
                inp = v.get("input") or {}
                m = inv_by_rel.get(v.get("source_relpath"))
                if m is None:
                    inv_missing += 1
                    op_errors.append(f"index {i}: not in original video_inventory")
                    continue
                if m.get("sha256") != inp.get("sha256") or m.get("data_size") != inp.get("bytes"):
                    op_errors.append(f"index {i}: original video_inventory sha/bytes != manifest input")
            op_detail["video_inventory_missing"] = inv_missing
            extra_inv = sorted(set(inv_by_rel) - {by_index.get(i, {}).get("source_relpath") for i in range(EXPECTED_MOVIES)})
            if extra_inv:
                op_errors.append(f"original inventory has extra movies not in manifest: {extra_inv[:5]}")
        add(
            "original_inventory_parity",
            not op_errors,
            errors=op_errors[:30],
            error_count=len(op_errors),
            **op_detail,
        )

    # --- 9. optional fresh ffprobe + full decode on extracted movies/ ----------------
    if decode_check and ffprobe and ffmpeg:
        dc_errors: list[str] = []
        prof_counts: dict[str, int] = {}
        res_counts: dict[str, int] = {}
        for i in range(EXPECTED_MOVIES):
            p = uroot / "movies" / f"movie_{i:02d}.mp4"
            if not p.is_file():
                dc_errors.append(f"movie_{i:02d}.mp4 missing")
                continue
            r = subprocess.run(
                [ffprobe, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)],
                capture_output=True, text=True, timeout=120,
            )
            if r.returncode != 0:
                dc_errors.append(f"movie_{i:02d}.mp4 ffprobe rc={r.returncode}")
                continue
            info = json.loads(r.stdout)
            vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
            aus = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
            if len(vs) != 1:
                dc_errors.append(f"movie_{i:02d}.mp4 video streams {len(vs)} != 1")
                continue
            v = vs[0]
            res = f"{v.get('width')}x{v.get('height')}"
            prof = f"{v.get('profile')}@L{int(v.get('level', 0)) / 10:.1f}".replace(".0", ".0")
            prof = f"{v.get('profile')}@L{int(v.get('level', 0)) // 10}.{int(v.get('level', 0)) % 10}"
            res_counts[res] = res_counts.get(res, 0) + 1
            prof_counts[prof] = prof_counts.get(prof, 0) + 1
            if res != "1280x720":
                dc_errors.append(f"movie_{i:02d}.mp4 resolution {res}")
            if v.get("pix_fmt") != "yuv420p":
                dc_errors.append(f"movie_{i:02d}.mp4 pix_fmt {v.get('pix_fmt')}")
            if prof != "High@L4.0":
                dc_errors.append(f"movie_{i:02d}.mp4 profile {prof}")
            if i == 51:
                if aus:
                    dc_errors.append("movie_51.mp4 unexpectedly has audio")
            else:
                if len(aus) != 1 or aus[0].get("codec_name") != "aac" or int(aus[0].get("sample_rate", 0)) != 48000 or aus[0].get("channels") != 2:
                    dc_errors.append(f"movie_{i:02d}.mp4 audio stream not aac 48k stereo")
            rd = subprocess.run(
                [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-i", str(p), "-f", "null", "-"],
                capture_output=True, text=True, timeout=300,
            )
            if rd.returncode != 0 or rd.stderr.strip():
                dc_errors.append(f"movie_{i:02d}.mp4 decode rc={rd.returncode} stderr={rd.stderr.strip()[:120]}")
        add(
            "payload_decode_probe",
            not dc_errors,
            errors=dc_errors[:30],
            error_count=len(dc_errors),
            resolution_counts=res_counts,
            profile_counts=prof_counts,
        )

    failed = [c["id"] for c in checks if not c["ok"]]
    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "inputs": {
            "uroot": str(uroot),
            "original_video_dir": str(original_video_dir) if original_video_dir else None,
            "original_manifest_fresh": str(original_manifest_fresh) if original_manifest_fresh else None,
            "committed_extracted_manifest": str(committed_extracted_manifest) if committed_extracted_manifest else None,
            "stale_manifest": str(stale_manifest) if stale_manifest else None,
            "pkg": str(pkg) if pkg else None,
        },
        "verdict": "PASS" if not failed else "FAIL",
        "summary": {"checks_total": len(checks), "checks_passed": len(checks) - len(failed), "checks_failed": len(failed), "failed_ids": failed},
        "checks": checks,
        "wall_seconds": round(time.time() - t0, 3),
    }
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--original-video-dir", default=None)
    ap.add_argument("--original-manifest-fresh", default=None)
    ap.add_argument("--committed-extracted-manifest", default=None)
    ap.add_argument("--stale-manifest", default=None)
    ap.add_argument("--pkg", default=None)
    ap.add_argument("--pkg-sha256", default=DEFAULT_PKG_SHA256)
    ap.add_argument("--pkg-bytes", type=int, default=DEFAULT_PKG_BYTES)
    ap.add_argument("--elf", default=None, help="optional raw ELF path to pin-check (a1b86d9f)")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--ffprobe", default=None)
    ap.add_argument("--decode-check", action="store_true")
    ap.add_argument("--skip-original", action="store_true")
    ap.add_argument("--skip-eboot", action="store_true")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    res = run_verification(
        Path(args.uroot),
        original_video_dir=Path(args.original_video_dir) if args.original_video_dir else None,
        original_manifest_fresh=Path(args.original_manifest_fresh) if args.original_manifest_fresh else None,
        committed_extracted_manifest=Path(args.committed_extracted_manifest) if args.committed_extracted_manifest else None,
        stale_manifest=Path(args.stale_manifest) if args.stale_manifest else None,
        pkg=Path(args.pkg) if args.pkg else None,
        pkg_sha256=args.pkg_sha256,
        pkg_bytes=args.pkg_bytes,
        elf_path=Path(args.elf) if args.elf else None,
        ffmpeg=args.ffmpeg,
        ffprobe=args.ffprobe,
        decode_check=args.decode_check,
        skip_original=args.skip_original,
        skip_eboot=args.skip_eboot,
    )
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    s = res["summary"]
    print(f"VERDICT {res['verdict']} checks={s['checks_total']} passed={s['checks_passed']} failed={s['checks_failed']} failed_ids={s['failed_ids']}")
    for c in res["checks"]:
        print(f"  [{'OK' if c['ok'] else 'FAIL'}] {c['id']}")
        if not c["ok"]:
            det = c["detail"]
            errs = det.get("errors") or []
            for e in (errs[:10] if isinstance(errs, list) else []):
                print(f"        - {e}")
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
