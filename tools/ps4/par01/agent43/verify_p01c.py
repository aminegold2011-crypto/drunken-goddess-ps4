#!/usr/bin/env python3
"""P01-C (par01, helper agent-43): independent boot-pin / 321-extra / negative-control audit.

Audits a canonical PKG /app0 extraction (uroot) against the declared canonical build report
(package-report.json), the original Windows game cache, and fresh regenerations from the original
cache. Then runs boot-slice negative controls on hardlink clones of the canonical tree.

Stdlib only. Fail-closed: every comparison records expected vs actual and the process exits 1 if
any hard check fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

PIN_BLUEPRINT = ("analysis/gameplay/blueprint_probe.json", 119926,
                 "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9")
PIN_TITLE = ("analysis/gameplay/extracted/event_scripts/title.json", 8457,
             "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d")
PIN_VIDEO = ("analysis/video/video_inventory.json", 491557,
             "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817")
MANIFEST_UNIFORM720 = ("370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", 292017)
MANIFEST_STALE = ("1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab", 165744)
PACK_DIGEST_EXPECTED = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
ORIGINAL_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
CANONICAL_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
STALE_REF_TEXT = "1df0c144"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def walk_files(root: Path) -> list[Path]:
    out = []
    for r, _ds, fs in os.walk(root):
        for f in fs:
            out.append(Path(r) / f)
    return sorted(out)


def clone_tree_hardlink(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    for r, dirs, fs in os.walk(src):
        rel = os.path.relpath(r, src)
        out = dst if rel == "." else dst / rel
        out.mkdir(parents=True, exist_ok=True)
        for f in fs:
            os.link(Path(r) / f, out / f)


def read_pin_hashes(root: Path) -> dict:
    res = {}
    for rel, _size, _sha in (PIN_BLUEPRINT, PIN_TITLE, PIN_VIDEO):
        p = root / rel
        res[rel] = sha256_file(p) if p.is_file() else None
    return res


def check(errors: list, name: str, cond: bool, detail: str) -> dict:
    rec = {"check": name, "pass": bool(cond), "detail": detail}
    if not cond:
        errors.append(f"{name}: {detail}")
    return rec


def git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def audit(args) -> dict:
    uroot = Path(args.uroot)
    work = Path(args.work)
    original = Path(args.original)
    source_tree = Path(args.source_tree)
    errors: list[str] = []
    checks: list[dict] = []
    ev: dict = {"schema": "dg.par01.agent43.p01c/1", "checks": checks}

    # ---------- 1. tree identity / staging / extras / assets ----------
    report = json.loads(Path(args.package_report).read_text(encoding="utf-8"))
    st = report["staging"]
    ufiles = walk_files(uroot)
    uroot_files = len(ufiles)
    uroot_bytes = sum(p.stat().st_size for p in ufiles)
    checks.append(check(errors, "uroot_totals", uroot_files == 422 and uroot_bytes == 2762823233,
                        f"files={uroot_files} bytes={uroot_bytes} (expect 422 / 2762823233)"))
    checks.append(check(errors, "package_report_pkg_sha",
                        report.get("pkg_sha256") == "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
                        if "pkg_sha256" in report else True,
                        f"report keys sample={list(report.keys())[:8]}"))

    def verify_group(group_name: str, entries: list) -> dict:
        present = missing = mismatch = 0
        missing_list = []
        mismatch_list = []
        boot_req = set(ev.get("_boot_sources", []))
        rows = []
        for e in entries:
            rel = e["path"]
            p = uroot / rel
            ok = False
            detail = "missing"
            if p.is_file():
                if p.stat().st_size != e["bytes"]:
                    detail = f"size {p.stat().st_size} != {e['bytes']}"
                elif sha256_file(p) != e["sha256"]:
                    detail = "sha256 mismatch"
                else:
                    ok = True
            if ok:
                present += 1
            elif p.is_file():
                mismatch += 1
                mismatch_list.append(rel)
            else:
                missing += 1
                missing_list.append(rel)
            rows.append({"path": rel, "bytes": e["bytes"], "sha256": e["sha256"],
                         "present": ok, "detail": detail, "boot_required": rel in boot_req})
        return {"group": group_name, "count": len(entries),
                "bytes": sum(e["bytes"] for e in entries), "present": present,
                "missing": missing, "mismatch": mismatch,
                "missing_list": missing_list, "mismatch_list": mismatch_list, "rows": rows}

    # 321 extras (first so boot-required marking can be applied later, but verify now)
    extras_res = verify_group("extras", st["extras"])
    files_res = verify_group("files", st["files"])
    assets_res = verify_group("assets", st["assets"])
    ev["staging"] = {
        "files": {k: v for k, v in files_res.items() if k != "rows"},
        "extras": {k: v for k, v in extras_res.items() if k != "rows"},
        "assets": {k: v for k, v in assets_res.items() if k != "rows"},
    }
    checks.append(check(errors, "extras_321_present",
                        extras_res["count"] == 321 and extras_res["present"] == 321 and extras_res["bytes"] == 191388946,
                        f"count={extras_res['count']} present={extras_res['present']} bytes={extras_res['bytes']} missing={extras_res['missing_list'][:5]} mismatch={extras_res['mismatch_list'][:5]}"))
    checks.append(check(errors, "staging_files_423",
                        files_res["count"] == 423 and files_res["present"] == 421
                        and files_res["missing_list"] == ["sce_sys/icon0.png", "sce_sys/param.sfo"],
                        f"count={files_res['count']} present={files_res['present']} missing={files_res['missing_list']} mismatch={files_res['mismatch_list'][:5]}"))
    checks.append(check(errors, "assets_96_incl_10_packs",
                        assets_res["count"] == 96 and assets_res["present"] == 96,
                        f"count={assets_res['count']} present={assets_res['present']} bytes={assets_res['bytes']} mismatch={assets_res['mismatch_list'][:5]}"))
    all_staged = set(e["path"] for grp in ("files", "extras", "assets") for e in st[grp])
    uroot_set = set(p.relative_to(uroot).as_posix() for p in ufiles)
    extra_in_uroot = sorted(uroot_set - all_staged)
    missing_from_uroot = sorted(all_staged - uroot_set)
    checks.append(check(errors, "uroot_vs_staging_sets",
                        extra_in_uroot == ["sce_sys/keystone"] and missing_from_uroot == ["sce_sys/icon0.png", "sce_sys/param.sfo"],
                        f"uroot_only={extra_in_uroot} staged_not_in_uroot={missing_from_uroot}"))

    # ---------- 2. boot pins ----------
    pins = {}
    for rel, exp_size, exp_sha in (PIN_BLUEPRINT, PIN_TITLE, PIN_VIDEO):
        p = uroot / rel
        actual_sha = sha256_file(p) if p.is_file() else None
        actual_size = p.stat().st_size if p.is_file() else None
        ok = actual_sha == exp_sha and actual_size == exp_size
        checks.append(check(errors, f"pin_{Path(rel).name}", ok,
                            f"{rel} size={actual_size} sha256={actual_sha} expect size={exp_size} sha256={exp_sha}"))
        pins[rel] = {"bytes": actual_size, "sha256": actual_sha, "expected_sha256": exp_sha, "ok": ok}
    ev["boot_pins_in_uroot"] = pins

    # manifest copies
    manifest_copies = {}
    for rel in ("analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
                "movies/prepared_movies_manifest.json"):
        p = uroot / rel
        h = sha256_file(p) if p.is_file() else None
        sz = p.stat().st_size if p.is_file() else None
        manifest_copies[rel] = {"bytes": sz, "sha256": h,
                                "match_shipped": (h, sz) == MANIFEST_UNIFORM720}
    checks.append(check(errors, "uniform720_manifest_3_copies",
                        all(v["match_shipped"] for v in manifest_copies.values()),
                        json.dumps({k: (v["bytes"], v["sha256"]) for k, v in manifest_copies.items()})))
    ev["manifest_copies_shipped"] = manifest_copies

    tracked = Path(args.tracked_manifest)
    tracked_sha = sha256_file(tracked) if tracked.is_file() else None
    tracked_sz = tracked.stat().st_size if tracked.is_file() else None
    ev["tracked_manifest"] = {"path": str(tracked), "bytes": tracked_sz, "sha256": tracked_sha,
                              "is_stale": (tracked_sha, tracked_sz) == MANIFEST_STALE,
                              "matches_shipped": (tracked_sha, tracked_sz) == MANIFEST_UNIFORM720}
    checks.append(check(errors, "tracked_manifest_not_shipped_flagged",
                        ev["tracked_manifest"]["is_stale"] or ev["tracked_manifest"]["matches_shipped"],
                        f"tracked sha256={tracked_sha} bytes={tracked_sz}"))

    # ---------- 3. regenerate from original cache ----------
    orig = {}
    pak = original / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    other = {p.name: p for p in (pak.parent).glob("*") if p.is_file()}
    orig["pak"] = {"path": str(pak), "bytes": pak.stat().st_size, "sha256": sha256_file(pak)}
    checks.append(check(errors, "original_pak_sha", orig["pak"]["sha256"] == ORIGINAL_PAK_SHA,
                        f"pak sha256={orig['pak']['sha256']} bytes={orig['pak']['bytes']}"))
    orig["paks_dir_files"] = [{"name": p.name, "bytes": p.stat().st_size} for p in sorted(pak.parent.iterdir()) if p.is_file()]
    exe = original / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    if exe.is_file():
        orig["exe"] = {"path": str(exe), "bytes": exe.stat().st_size, "sha256": sha256_file(exe)}
    cache_files = walk_files(original)
    orig["cache_files"] = len(cache_files)
    orig["cache_bytes"] = sum(p.stat().st_size for p in cache_files)
    ev["original_cache"] = orig

    regen = {}
    # blueprint_probe.json regenerated via CUE4Parse tool
    rbp = work / "regen_blueprint_probe.json"
    if rbp.is_file():
        rsha = sha256_file(rbp)
        rjson = json.loads(rbp.read_text(encoding="utf-8"))
        pjson = json.loads((uroot / PIN_BLUEPRINT[0]).read_text(encoding="utf-8"))
        regen["blueprint_probe"] = {"path": str(rbp), "bytes": rbp.stat().st_size, "sha256": rsha,
                                   "byte_identical": rsha == PIN_BLUEPRINT[2], "json_equal": rjson == pjson,
                                   "packages_scanned": rjson.get("packages_scanned"), "packages_ok": rjson.get("packages_ok"),
                                   "packages_failed": rjson.get("packages_failed"), "paks_dir": rjson.get("paks_dir")}
        checks.append(check(errors, "regen_blueprint_probe_byte_identical",
                            rsha == PIN_BLUEPRINT[2] and rjson == pjson,
                            f"regen {rbp.stat().st_size} B sha256={rsha} json_equal={rjson == pjson}"))
    else:
        checks.append(check(errors, "regen_blueprint_probe_present", False, f"missing {rbp}"))

    # title.json regenerated via GameplayExtractor
    rtitle = work / "extracted" / "event_scripts" / "title.json"
    if rtitle.is_file():
        tsha = sha256_file(rtitle)
        regen["title_json"] = {"path": str(rtitle), "bytes": rtitle.stat().st_size, "sha256": tsha,
                               "byte_identical": tsha == PIN_TITLE[2]}
        checks.append(check(errors, "regen_title_byte_identical", tsha == PIN_TITLE[2],
                            f"regen {rtitle.stat().st_size} B sha256={tsha}"))
        # whole extracted dir vs the 321 extras where overlapping
        extracted_root = work / "extracted"
        extra_by_path = {e["path"]: e for e in st["extras"]}
        overlap = match = 0
        overlap_names = []
        total_regen = 0
        for p in walk_files(extracted_root):
            total_regen += 1
            rel = "analysis/gameplay/extracted/" + p.relative_to(extracted_root).as_posix()
            if rel in extra_by_path:
                overlap += 1
                if sha256_file(p) == extra_by_path[rel]["sha256"]:
                    match += 1
                overlap_names.append(rel)
        regen["gameplay_extractor"] = {"files": total_regen, "overlap_with_321_extras": overlap,
                                       "byte_identical": match, "overlap_paths": sorted(overlap_names)}
        checks.append(check(errors, "regen_gameplay_overlap", overlap > 0 and match == overlap,
                            f"regen files={total_regen} overlap={overlap} byte-identical={match}"))
    else:
        checks.append(check(errors, "regen_title_present", False, f"missing {rtitle}"))

    # video inventory: raw extract_video.py json + extracted payloads vs pin
    rvj = work / "video_extract_regen.json"
    rvdir = work / "video_regen"
    if rvj.is_file() and rvdir.is_dir():
        pinv = json.loads((uroot / PIN_VIDEO[0]).read_text(encoding="utf-8"))
        rinv = json.loads(rvj.read_text(encoding="utf-8"))
        P = {m["name"]: m for m in pinv["movies"]}
        R = {m["name"]: m for m in rinv["movies"]}
        payload_fields = ["relative_path", "extracted_path", "pak_path_relative_to_mount", "movie_package_path",
                          "encoded_entry_offset_in_index", "encoded_entry_offset_in_file", "encoded_entry_bits",
                          "entry_header_offset", "entry_header_size", "data_offset", "data_size", "compression",
                          "encrypted", "sha256", "ftyp_box", "local_header_verified"]
        field_total = field_diff = 0
        field_diff_detail = []
        for n in sorted(P):
            for f in payload_fields:
                # compare only fields emitted by both documents (canonical inventory is enriched with
                # movie_package_path/entry_header_size/etc absent from raw extract_video.py output)
                if f in ("extracted_path",):
                    continue
                if f in P[n] and f in R.get(n, {}):
                    field_total += 1
                    pv = P[n].get(f)
                    rv = R.get(n, {}).get(f)
                    if pv != rv:
                        field_diff += 1
                        if len(field_diff_detail) < 10:
                            field_diff_detail.append([n, f, pv, rv])
        ff_fields = ["codec_name", "profile", "width", "height", "pix_fmt", "r_frame_rate", "avg_frame_rate",
                     "time_base", "duration", "nb_frames", "bit_rate", "has_b_frames"]
        ff_total = ff_diff = 0
        ff_detail = []
        audio_fields = ["codec_name", "sample_rate", "channels", "nb_frames", "duration"]
        af_total = af_diff = 0
        for n in sorted(P):
            if n not in R:
                continue
            pv = P[n].get("video", {})
            streams = R[n].get("ffprobe", {}).get("streams", [])
            vstreams = [s for s in streams if s.get("codec_type") == "video"]
            if vstreams:
                v = vstreams[0]
                for f in ff_fields:
                    if f in pv:
                        ff_total += 1
                        if str(pv.get(f)) != str(v.get(f)):
                            ff_diff += 1
                            if len(ff_detail) < 10:
                                ff_detail.append([n, f, pv.get(f), v.get(f)])
            pa = P[n].get("audio")
            astreams = [s for s in streams if s.get("codec_type") == "audio"]
            if isinstance(pa, dict) and pa.get("present") and astreams:
                a = astreams[0]
                for f in audio_fields:
                    if f in pa:
                        af_total += 1
                        if str(pa.get(f)) != str(a.get(f)):
                            af_diff += 1
        payload_hash_bad = []
        ext_total = ext_bytes = 0
        for n, m in P.items():
            rel = m.get("relative_path")
            if not rel:
                continue
            fp = rvdir / rel
            if not fp.is_file():
                payload_hash_bad.append([n, "missing"])
                continue
            ext_total += 1
            ext_bytes += fp.stat().st_size
            if fp.stat().st_size != m["data_size"] or sha256_file(fp) != m["sha256"]:
                payload_hash_bad.append([n, "hash/size"])
        regen["video_inventory"] = {
            "raw_extract_json": str(rvj), "raw_extract_bytes": rvj.stat().st_size,
            "raw_extract_sha256": sha256_file(rvj),
            "raw_schema": rinv.get("schema") or list(rinv.keys())[:6],
            "pinned_document_schema": pinv.get("schema"),
            "movie_names_equal": set(P) == set(R), "movies": len(P),
            "payload_fields_compared": field_total - 0, "payload_field_diffs": field_diff,
            "payload_field_diff_example": field_diff_detail,
            "ffprobe_video_fields_compared": ff_total, "ffprobe_video_field_diffs": ff_diff,
            "ffprobe_video_diff_example": ff_detail,
            "ffprobe_audio_fields_compared": af_total, "ffprobe_audio_field_diffs": af_diff,
            "extracted_payloads": ext_total, "extracted_payload_bytes": ext_bytes,
            "extracted_payload_hash_mismatches": payload_hash_bad,
            "full_document_byte_reproduction": False,
            "note": "extract_video.py produces the raw extraction manifest (dgps4.video-extraction.v1); the pinned "
                    "analysis/video/video_inventory.json is an enriched inventory (companion_assets/reference_scan/"
                    "playback) whose enrichment builder is not committed (origin/agent-30/a11 contains only "
                    "extract_video.py + video_inventory.json). Pin verified by field/payload parity, not full-doc bytes.",
        }
        checks.append(check(errors, "regen_video_payload_parity",
                            set(P) == set(R) and field_diff == 0 and ff_diff == 0 and af_diff == 0
                            and not payload_hash_bad and ext_total == 85 and ext_bytes == 484012981,
                            f"movies={len(P)}/{len(R)} payload_field_diffs={field_diff}/{field_total} "
                            f"ffprobe_video_diffs={ff_diff}/{ff_total} audio_diffs={af_diff}/{af_total} "
                            f"extracted={ext_total} bytes={ext_bytes} bad={payload_hash_bad[:3]}"))
    else:
        checks.append(check(errors, "regen_video_present", False, f"missing {rvj} or {rvdir}"))
    ev["regeneration_from_original"] = regen

    # ---------- 4. uniform720 manifest content + stale manifest cross-check ----------
    man = json.loads((uroot / "analysis/video/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    pinv = json.loads((uroot / PIN_VIDEO[0]).read_text(encoding="utf-8"))
    inv_by_name = {m["name"]: m for m in pinv["movies"]}
    man_vids = man.get("videos", [])
    input_match = 0
    for v in man_vids:
        name = Path(v.get("input", {}).get("path", "")).stem or v.get("name") or v.get("input", {}).get("name")
        # find by input sha256+bytes against the original-pak inventory instead of name guessing
        iv = [m for m in pinv["movies"] if m["sha256"] == v["input"]["sha256"] and m["data_size"] == v["input"]["bytes"]]
        if iv:
            input_match += 1
    lines = "".join("%d\t%s\t%s\t%s\t%d\n" % (v["index"], v["action"], v["input"]["sha256"],
                                               v["output"]["sha256"], v["output"]["bytes"]) for v in man_vids)
    pack_digest = hashlib.sha256(lines.encode("ascii")).hexdigest()
    out_bytes = sum(v["output"]["bytes"] for v in man_vids)
    ev["uniform720_manifest"] = {
        "schema": man.get("schema"), "policy": (man.get("policy") or man.get("summary", {}).get("policy")),
        "videos": len(man_vids), "input_sha_matches_original_pak": input_match,
        "computed_pack_digest": pack_digest, "declared_pack_digest": man.get("summary", {}).get("pack_digest_sha256"),
        "output_bytes": out_bytes,
    }
    checks.append(check(errors, "uniform720_manifest_original_inputs",
                        len(man_vids) == 85 and input_match == 85 and pack_digest == PACK_DIGEST_EXPECTED
                        and pack_digest == man.get("summary", {}).get("pack_digest_sha256") and out_bytes == 118386369,
                        f"videos={len(man_vids)} input_sha_matches={input_match} pack_digest={pack_digest} out_bytes={out_bytes}"))
    # stale manifest vs shipped
    if tracked.is_file():
        sman = json.loads(tracked.read_text(encoding="utf-8"))
        sv = sman.get("videos", [])
        ev["stale_manifest_content"] = {
            "tracked_policy": sman.get("policy") or sman.get("summary", {}).get("policy"),
            "videos": len(sv), "output_bytes": sum(v.get("output", {}).get("bytes", 0) for v in sv),
            "stale_sha256": tracked_sha, "stale_bytes": tracked_sz,
            "differs_from_shipped": tracked_sha != MANIFEST_UNIFORM720[0],
        }

    # ---------- 5. source tree snapshot vs declared commit ----------
    snap = {"commit": CANONICAL_SOURCE_COMMIT}
    if source_tree.is_dir() and Path(args.repo).is_dir():
        ls = subprocess.run(["git", "-C", str(args.repo), "ls-tree", "-r", CANONICAL_SOURCE_COMMIT],
                            capture_output=True, text=True, check=False)
        if ls.returncode == 0:
            tbl = {}
            for ln in ls.stdout.splitlines():
                meta, path = ln.split("\t", 1)
                _mode, typ, h = meta.split()
                if typ == "blob":
                    tbl[path] = h
            match = diff = missing = 0
            diff_list = []
            for path, h in tbl.items():
                fp = source_tree / path
                if not fp.is_file():
                    missing += 1
                elif git_blob_sha1(fp) == h:
                    match += 1
                else:
                    diff += 1
                    if len(diff_list) < 10:
                        diff_list.append(path)
            snap.update({"tracked_files": len(tbl), "match": match, "diff": diff,
                         "missing": missing, "diff_sample": diff_list})
            checks.append(check(errors, "source_snapshot_matches_5ad3c14a",
                                match == len(tbl) and diff == 0 and missing == 0,
                                f"commit files={len(tbl)} match={match} diff={diff} missing={missing}"))
    ev["source_snapshot"] = snap

    # ---------- 6. extras classification (321) ----------
    # boot-required inputs from positive-control summary if provided
    boot_sources = set()
    pos_summary = Path(args.pos_summary) if args.pos_summary else None
    if pos_summary and pos_summary.is_file():
        s = json.loads(pos_summary.read_text(encoding="utf-8"))
        for a in s.get("assets", []):
            ps = a.get("primary_source")
            if ps and a.get("present"):
                boot_sources.add(ps)
    extra_by_path = {e["path"]: e for e in st["extras"]}
    source_tree_sha_cache = {}

    def src_sha(rel: str):
        if rel not in source_tree_sha_cache:
            fp = source_tree / rel
            source_tree_sha_cache[rel] = sha256_file(fp) if fp.is_file() else None
        return source_tree_sha_cache[rel]

    groups = defaultdict(lambda: {"count": 0, "bytes": 0, "in_source_tree": 0, "source_tree_match": 0,
                                   "boot_required": []})
    extras_out = []
    for e in st["extras"]:
        rel = e["path"]
        parts = rel.split("/")
        if rel.startswith("movies/"):
            grp = "movies (720p transcodes + manifest)" if rel.endswith(".mp4") else "movies/manifest"
        elif rel.startswith("analysis/"):
            grp = "/".join(parts[:2])
        elif rel.startswith("assets/"):
            grp = "/".join(parts[:2])
        elif rel.startswith("data/"):
            grp = "/".join(parts[:2])
        else:
            grp = parts[0]
        sh = src_sha(rel)
        in_src = sh is not None
        src_match = in_src and sh == e["sha256"]
        g = groups[grp]
        g["count"] += 1
        g["bytes"] += e["bytes"]
        g["in_source_tree"] += int(in_src)
        g["source_tree_match"] += int(src_match)
        if rel in boot_sources:
            g["boot_required"].append(rel)
        extras_out.append({
            "path": rel, "bytes": e["bytes"], "sha256": e["sha256"], "kind": e.get("kind"),
            "method": e.get("method"), "group": grp, "in_source_tree": in_src,
            "source_tree_match": bool(src_match), "boot_required": rel in boot_sources,
        })
    ev["extras_classification"] = {
        "count": len(extras_out), "bytes": sum(x["bytes"] for x in extras_out),
        "groups": {k: v for k, v in sorted(groups.items())},
        "in_source_tree": sum(1 for x in extras_out if x["in_source_tree"]),
        "source_tree_match": sum(1 for x in extras_out if x["source_tree_match"]),
        "not_in_source_tree": sum(1 for x in extras_out if not x["in_source_tree"]),
        "in_source_tree_hash_mismatch": [x["path"] for x in extras_out if x["in_source_tree"] and not x["source_tree_match"]],
        "boot_required_extras": sorted(x["path"] for x in extras_out if x["boot_required"]),
    }
    checks.append(check(errors, "extras_in_source_tree",
                        ev["extras_classification"]["in_source_tree"] == 180
                        and ev["extras_classification"]["source_tree_match"] == 179
                        and ev["extras_classification"]["not_in_source_tree"] == 141
                        and ev["extras_classification"]["in_source_tree_hash_mismatch"] == ["analysis/video/prepared_movies_manifest.json"],
                        f"in_source_tree={ev['extras_classification']['in_source_tree']} "
                        f"match={ev['extras_classification']['source_tree_match']} "
                        f"not_in_tree={ev['extras_classification']['not_in_source_tree']} "
                        f"mismatch={ev['extras_classification']['in_source_tree_hash_mismatch']}"))
    # full per-file TSV
    if args.extras_tsv:
        lines = ["path\tbytes\tsha256\tkind\tmethod\tgroup\tin_source_tree\tsource_tree_match\tboot_required"]
        for x in extras_out:
            lines.append("\t".join(str(x[k]).lower() if isinstance(x[k], bool) else str(x[k]) for k in
                                   ["path", "bytes", "sha256", "kind", "method", "group", "in_source_tree",
                                    "source_tree_match", "boot_required"]))
        Path(args.extras_tsv).write_text("\n".join(lines) + "\n", encoding="utf-8")

    ev["errors"] = errors
    ev["ok"] = not errors
    return ev


def run_slice(cli: Path, tree: Path, out_dir: Path, max_ticks: int = 12000) -> dict:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(cli), "--repo-root", str(tree), "--output-dir", str(out_dir), "--fresh",
           "--max-ticks", str(max_ticks)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    res = {"cmd": cmd, "rc": p.returncode, "stdout_lines": p.stdout.strip().splitlines()[-6:],
           "stderr_tail": p.stderr.strip().splitlines()[-3:] if p.stderr else []}
    sj = out_dir / "summary.json"
    if sj.is_file():
        s = json.loads(sj.read_text(encoding="utf-8"))
        trace = s.get("trace") or {}
        res.update({
            "ok": s.get("ok"), "reached_title": s.get("reached_title"), "final_phase": s.get("final_phase"),
            "ticks": s.get("ticks"), "trace_hash": trace.get("hash"), "trace_lines": trace.get("lines"),
            "error_code": s.get("error_code"), "error": (s.get("error") or "")[:300],
            "error_detail": (s.get("error_detail") or "")[:300],
            "golden_format": s.get("golden_format"), "golden_entry_count": s.get("golden_entry_count"),
            "assets_total": len(s.get("assets", [])),
            "assets_loaded": sum(1 for a in s.get("assets", []) if a.get("present") and a.get("loaded")),
            "entered_states": s.get("entered_states"),
            "logo_played": (s.get("logo") or {}).get("played"),
            "save_mode": (s.get("save") or {}).get("mode"),
        })
    else:
        res.update({"ok": None, "error": "no summary.json", "error_detail": ""})
    for name in ("trace.txt", "golden.txt"):
        fp = out_dir / name
        res[name + "_sha256"] = sha256_file(fp) if fp.is_file() else None
    return res


def run_negative_controls(args) -> dict:
    uroot = Path(args.uroot)
    cli = Path(args.boot_slice_cli)
    neg_root = Path(args.neg_dir)
    neg_root.mkdir(parents=True, exist_ok=True)
    source_pins_before = read_pin_hashes(uroot)
    results = []
    scenarios = [
        ("pos_canonical_direct", "none", "run on canonical uroot directly (no clone)"),
        ("minus_blueprint_probe", "remove:analysis/gameplay/blueprint_probe.json", "remove boot pin blueprint_probe"),
        ("minus_title", "remove:analysis/gameplay/extracted/event_scripts/title.json", "remove boot pin title.json"),
        ("minus_video_inventory", "remove:analysis/video/video_inventory.json", "remove boot pin video_inventory"),
        ("minus_boot_config", "remove:data/config/boot_config.json", "remove boot config"),
        ("minus_wboot_layout", "remove:analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json", "remove WB_Boot layout"),
        ("stale_manifest_1df0c144", "stale_manifest", "replace 3 manifest copies with tracked stale 1df0c144"),
        ("corrupt_blueprint_probe_truncated", "truncate:analysis/gameplay/blueprint_probe.json:4096", "corrupt pin: truncated JSON"),
        ("tampered_title_whitespace", "append:analysis/gameplay/extracted/event_scripts/title.json:\\n", "tamper pin: append newline"),
        ("tampered_blueprint_parent_empty", "bp_parent_empty", "tamper pin: BP_GameMode_Boot parent=''"),
        ("tampered_video_inventory_logo_sha", "inv_logo_sha_zero", "tamper pin: zero T_PRERENDER_OP_EN sha256"),
    ]
    for name, mutation, desc in scenarios:
        tree = uroot
        clone = None
        if name != "pos_canonical_direct":
            clone = neg_root / "clones" / name
            clone_tree_hardlink(uroot, clone)
            tree = clone
            if mutation.startswith("remove:"):
                rel = mutation.split(":", 1)[1]
                os.remove(clone / rel)
            elif mutation.startswith("truncate:"):
                _, rel, size = mutation.split(":")
                p = clone / rel
                data = p.read_bytes()
                p.unlink()
                p.write_bytes(data[:int(size)])
            elif mutation.startswith("append:"):
                _, rel, text = mutation.split(":", 2)
                p = clone / rel
                data = p.read_bytes()
                p.unlink()
                p.write_bytes(data + text.encode("utf-8").decode("unicode_escape").encode("utf-8"))
            elif mutation == "stale_manifest":
                stale = Path(args.tracked_manifest).read_bytes()
                for rel in ("analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
                            "movies/prepared_movies_manifest.json"):
                    p = clone / rel
                    p.unlink()
                    p.write_bytes(stale)
            elif mutation == "bp_parent_empty":
                p = clone / "analysis/gameplay/blueprint_probe.json"
                obj = json.loads(p.read_text(encoding="utf-8"))
                hit = 0
                for e in obj.get("entries", []):
                    if e.get("generated_class") == "BP_GameMode_Boot_C" or e.get("asset", "").endswith("BP_GameMode_Boot.uasset"):
                        e["parent"] = ""
                        hit += 1
                if hit == 0:
                    raise SystemExit("BP_GameMode_Boot entry not found")
                p.unlink()  # break hardlink before writing; never write through a clone hardlink
                p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            elif mutation == "inv_logo_sha_zero":
                p = clone / "analysis/video/video_inventory.json"
                obj = json.loads(p.read_text(encoding="utf-8"))
                hit = 0
                for m in obj.get("movies", []):
                    if m.get("name") == "T_PRERENDER_OP_EN":
                        m["sha256"] = "0" * 64
                        hit += 1
                if hit == 0:
                    raise SystemExit("T_PRERENDER_OP_EN not found")
                p.unlink()  # break hardlink before writing
                p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            else:
                raise SystemExit(f"unknown mutation {mutation}")
            if read_pin_hashes(uroot) != source_pins_before:
                raise SystemExit(f"hardlink leak: source pins changed during {name}")
            mutated_pin_hashes = read_pin_hashes(clone)
            # contract-level pin check (re-hash vs pinned constants)
            exp = {PIN_BLUEPRINT[0]: PIN_BLUEPRINT[2], PIN_TITLE[0]: PIN_TITLE[2], PIN_VIDEO[0]: PIN_VIDEO[2]}
            pin_contract = {k: (v == exp[k]) for k, v in mutated_pin_hashes.items()}
        else:
            mutated_pin_hashes = source_pins_before
            pin_contract = None
        out_dir = neg_root / "runs" / name
        res = run_slice(cli, tree, out_dir, max_ticks=args.max_ticks)
        res.update({"scenario": name, "mutation": mutation, "description": desc,
                    "pin_contract_match": pin_contract,
                    "mutated_pin_hashes": mutated_pin_hashes,
                    "source_pins_intact_after": read_pin_hashes(uroot) == source_pins_before})
        results.append(res)
        if clone is not None and clone.exists():
            shutil.rmtree(clone)
    source_pins_after = read_pin_hashes(uroot)
    return {"schema": "dg.par01.agent43.p01c.neg/1", "cli": str(cli),
            "cli_sha256": sha256_file(cli), "cli_bytes": cli.stat().st_size,
            "source_pins_unchanged": source_pins_before == source_pins_after,
            "source_pins_before": source_pins_before, "source_pins_after": source_pins_after,
            "results": results}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--package-report", required=True)
    ap.add_argument("--original", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--source-tree", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tracked-manifest", required=True)
    ap.add_argument("--pos-summary", default="")
    ap.add_argument("--extras-tsv", default="")
    ap.add_argument("--boot-slice-cli", default="")
    ap.add_argument("--neg-dir", default="")
    ap.add_argument("--max-ticks", type=int, default=12000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--neg-out", default="")
    ap.add_argument("--audit-only", action="store_true")
    ap.add_argument("--neg-only", action="store_true")
    args = ap.parse_args()

    result = {"schema": "dg.par01.agent43.p01c.deliverable/1"}
    exit_code = 0
    if not args.neg_only:
        ev = audit(args)
        result["audit"] = ev
        if not ev["ok"]:
            exit_code = 1
        print(f"AUDIT checks={len(ev['checks'])} pass={sum(1 for c in ev['checks'] if c['pass'])} "
              f"fail={sum(1 for c in ev['checks'] if not c['pass'])}")
        for c in ev["checks"]:
            print(("PASS " if c["pass"] else "FAIL ") + c["check"] + ": " + c["detail"])
    if args.boot_slice_cli and args.neg_dir and not args.audit_only:
        neg = run_negative_controls(args)
        result["negative_controls"] = neg
        if not neg["source_pins_unchanged"]:
            exit_code = 1
        print(f"\nNEG controls={len(neg['results'])} source_pins_unchanged={neg['source_pins_unchanged']}")
        for r in neg["results"]:
            print(f"{r['scenario']}: rc={r['rc']} ok={r.get('ok')} reached_title={r.get('reached_title')} "
                  f"ticks={r.get('ticks')} trace={r.get('trace_hash')} trace_sha={str(r.get('trace.txt_sha256'))[:16]} "
                  f"assets={r.get('assets_loaded')}/{r.get('assets_total')} error={r.get('error','')[:90]!r} "
                  f"pin_contract={r.get('pin_contract_match')}")
        if args.neg_out:
            Path(args.neg_out).write_text(json.dumps(neg, indent=2) + "\n", encoding="utf-8")
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {args.out} exit={exit_code}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
