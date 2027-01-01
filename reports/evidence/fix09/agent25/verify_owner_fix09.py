#!/usr/bin/env python3
"""Independent cross-artifact verifier for the fix09 owner branch (agent-25 helper).

Checks a checkout of agent-1/fix09 (or any fix09 candidate) for:
  1. canonical prepared manifest bytes/contract (370f53cf... uniform720)
  2. video fragment consistency with manifest + single /app0/movies layout notes
  3. .gitattributes byte-preservation pin
  4. stale pins left in active tests/docs/bundle metadata
  5. scope gaps: duplicate /app0 assets/video staging, runtime loose mount
     validation, and absence of boot-logo movie parity code/tests
  6. (with --parity-json) decoded A/V logo parity summary from logo_av_parity.py

Usage:
  python reports/evidence/fix09/agent25/verify_owner_fix09.py \
      --repo <checkout> --base-ref origin/main --json-out <result.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

CANON_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_MANIFEST_BYTES = 292017
CANON_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
CANON_FRAGMENT_SHA = "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"
STALE_TOKENS = {
    "1df0c144": "stale compact manifest sha256 (pre-canonical)",
    "165744": "stale compact manifest size",
    "0ad3fad8": "stale action-policy pack digest",
    "376766973": "stale action-policy output bytes",
    "326d39c7": "stale pre-fix uniform720 fragment sha256",
    "7feb5f94": "stale CRLF uniform720 fragment sha256 in bundle lock",
    "58122": "stale pre-fix uniform720 fragment size",
}
ACTIVE_SCAN_DIRS = ["tests", "docs", "scripts", "tools", "src", ".github", "analysis/bundle"]
ACTIVE_SCAN_FILES = ["analysis/release_gaps.json"]
SCAN_EXTS = {".py", ".cpp", ".hpp", ".h", ".cc", ".c", ".sh", ".ps1", ".md", ".json", ".txt", ".yml", ".yaml"}


def git(repo: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return res.stdout


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_pack_digest(videos: list[dict]) -> str:
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        lines.append(
            "{}\t{}\t{}\t{}\t{}\n".format(
                rec["index"],
                rec["action"],
                (rec.get("input") or {}).get("sha256", ""),
                (rec.get("output") or {}).get("sha256", ""),
                (rec.get("output") or {}).get("bytes", 0),
            )
        )
    return sha256_bytes("".join(lines).encode("ascii"))


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def check_manifest(repo: Path) -> tuple[dict, list[str], list[str]]:
    errs: list[str] = []
    notes: list[str] = []
    p = repo / "analysis" / "video" / "prepared_movies_manifest.json"
    raw = read_bytes(p)
    sha = sha256_bytes(raw)
    info = {
        "path": str(p),
        "bytes": len(raw),
        "sha256": sha,
        "crlf_lines": raw.count(b"\r\n"),
        "bare_lf": raw.count(b"\n") - raw.count(b"\r\n"),
        "canonical_bytes_match": len(raw) == CANON_MANIFEST_BYTES and sha == CANON_MANIFEST_SHA,
    }
    if not info["canonical_bytes_match"]:
        errs.append(f"manifest bytes/sha {len(raw)}/{sha} != canonical {CANON_MANIFEST_BYTES}/{CANON_MANIFEST_SHA}")
    if raw.startswith(b"\xef\xbb\xbf"):
        errs.append("manifest has UTF-8 BOM")
    if info["crlf_lines"] == 0 or info["bare_lf"] != 0:
        errs.append(f"manifest line endings not pure CRLF: crlf={info['crlf_lines']} bare_lf={info['bare_lf']}")
    # Re-serialize contract: indent=2, ensure_ascii=True, CRLF, trailing CRLF.
    doc = json.loads(raw.decode("utf-8"))
    reserialized = (json.dumps(doc, indent=2, ensure_ascii=True) + "\n").replace("\n", "\r\n").encode("utf-8")
    info["reserializes_byte_exact"] = reserialized == raw
    if not info["reserializes_byte_exact"]:
        errs.append("manifest does not reserialize byte-exact with indent=2 CRLF ensure_ascii=True")

    if doc.get("schema") != "dgps4.prepared-movies.v1":
        errs.append(f"schema {doc.get('schema')!r}")
    if doc.get("policy") != "uniform720":
        errs.append(f"policy {doc.get('policy')!r} != uniform720")
    videos = doc.get("videos") or []
    summary = doc.get("summary") or {}
    recipe = doc.get("recipe") or {}
    info["videos"] = len(videos)
    info["summary_wall_seconds"] = summary.get("wall_seconds")
    info["generated_utc"] = doc.get("generated_utc")
    info["output_out_dir"] = (doc.get("output") or {}).get("out_dir")
    info["escalated"] = summary.get("escalated")
    info["actions"] = summary.get("actions")
    info["pack_digest_sha256"] = summary.get("pack_digest_sha256")

    if len(videos) != 85:
        errs.append(f"videos count {len(videos)} != 85")
    if summary.get("escalated") != 0:
        errs.append(f"summary.escalated {summary.get('escalated')!r} != 0 (runtime requires 0)")
    if summary.get("actions") != {"transcode": 85}:
        errs.append(f"summary.actions {summary.get('actions')!r} != {{'transcode': 85}}")
    for key in ("probe_ok", "faststart_ok", "decode_ok", "frames_ok", "fps_ok", "duration_ok", "audio_ok", "no_ctts_ok"):
        if (summary.get("checks") or {}).get(key) != 85:
            errs.append(f"summary.checks.{key} != 85")
    if summary.get("output_bytes") != 118386369:
        errs.append(f"summary.output_bytes {summary.get('output_bytes')!r} != 118386369")
    if summary.get("output_resolutions") != {"1280x720": 85}:
        errs.append(f"summary.output_resolutions {summary.get('output_resolutions')!r}")
    if summary.get("output_video_profiles") != {"High@L4.0": 85}:
        errs.append(f"summary.output_video_profiles {summary.get('output_video_profiles')!r}")
    recomputed = compute_pack_digest(videos)
    info["pack_digest_recomputed"] = recomputed
    if recomputed != summary.get("pack_digest_sha256") or recomputed != CANON_PACK_DIGEST:
        errs.append(f"pack digest recomputed {recomputed} != manifest/canonical")
    for key in ("uniform720_escalated_contract", "regenerated_from"):
        if not isinstance(recipe.get(key), str) or not recipe[key].strip():
            errs.append(f"recipe.{key} missing")
    bad_video = []
    for i, rec in enumerate(videos):
        out = rec.get("output") or {}
        problems = []
        if rec.get("index") != i:
            problems.append("index")
        if rec.get("action") != "transcode":
            problems.append(f"action={rec.get('action')}")
        if rec.get("app0_path") != f"/app0/movies/movie_{i:02d}.mp4":
            problems.append(f"app0_path={rec.get('app0_path')}")
        if rec.get("output_relpath") != f"movies/movie_{i:02d}.mp4":
            problems.append(f"output_relpath={rec.get('output_relpath')}")
        if (out.get("width"), out.get("height")) != (1280, 720):
            problems.append(f"res={out.get('width')}x{out.get('height')}")
        if (out.get("profile"), out.get("level")) != ("High", 40):
            problems.append(f"profile={out.get('profile')}@L{out.get('level')}")
        if not rec.get("ok") or rec.get("errors"):
            problems.append("ok/errors")
        if problems:
            bad_video.append({"index": i, "problems": problems})
    info["bad_video_entries"] = bad_video[:10]
    info["bad_video_count"] = len(bad_video)
    if bad_video:
        errs.append(f"{len(bad_video)} video entries violate uniform720/canonical path contract")
    # Non-reproducible provenance fields baked into the committed manifest.
    notes.append(
        "canonical manifest embeds generated_utc={} and summary.wall_seconds={} (p93 generator wall time; "
        "a full 85-movie x264 transcode takes ~200s on a 4-core RDP)".format(
            info["generated_utc"], info["summary_wall_seconds"]
        )
    )
    return info, errs, notes


def check_fragments(repo: Path, manifest: dict) -> tuple[dict, list[str]]:
    errs: list[str] = []
    out = {}
    manifest_videos = {v["index"]: v for v in manifest.get("videos", [])}
    for rel in ("analysis/video/video_fragment.json", "analysis/video/video_fragment_uniform720.json"):
        p = repo / rel
        raw = read_bytes(p)
        doc = json.loads(raw.decode("utf-8"))
        entries = doc.get("entries") or []
        entry_bad = []
        for e in entries:
            m = re.fullmatch(r"video/movie_(\d{2})\.mp4", e.get("path", ""))
            if not m:
                entry_bad.append({"path": e.get("path"), "why": "path"})
                continue
            idx = int(m.group(1))
            rec = manifest_videos.get(idx)
            if rec is None:
                entry_bad.append({"path": e.get("path"), "why": "no manifest entry"})
                continue
            exp = rec["output"]
            meta = e.get("meta") or {}
            if e.get("sha256") != exp["sha256"] or e.get("raw_size") != exp["bytes"]:
                entry_bad.append({"path": e.get("path"), "why": "sha/size mismatch"})
            elif (meta.get("width"), meta.get("height")) != (exp["width"], exp["height"]):
                entry_bad.append({"path": e.get("path"), "why": "meta resolution mismatch"})
            elif meta.get("video_codec") != "h264" or meta.get("container") != "mp4":
                entry_bad.append({"path": e.get("path"), "why": "meta codec mismatch"})
        notes = doc.get("notes", "")
        # Notes may mention the duplicate layout only in a negated form
        # ("no /app0/assets/video duplicate"); flag only an affirmative mapping.
        affirmative_duplicate = bool(
            re.search(r"maps to /app0/assets/video|/app0/assets/video/movie_XX", notes)
        )
        out[rel] = {
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "entries": len(entries),
            "entry_mismatches": len(entry_bad),
            "example_mismatches": entry_bad[:5],
            "source_root": doc.get("source_root"),
            "notes_mentions_app0_movies": "/app0/movies/movie_XX.mp4" in notes,
            "notes_mentions_negated_duplicate": "no /app0/assets/video duplicate" in notes,
            "notes_affirmative_duplicate_mapping": affirmative_duplicate,
        }
        if len(entries) != 85 or entry_bad:
            errs.append(f"{rel}: {len(entries)} entries, {len(entry_bad)} mismatches vs manifest")
        if affirmative_duplicate:
            errs.append(f"{rel}: notes still map assets to duplicate /app0/assets/video layout")
    fr = out["analysis/video/video_fragment_uniform720.json"]
    if fr["sha256"] != CANON_FRAGMENT_SHA:
        errs.append(f"uniform720 fragment sha {fr['sha256']} != owner-pinned canonical {CANON_FRAGMENT_SHA}")
    return out, errs


def check_gitattributes(repo: Path) -> tuple[dict, list[str]]:
    errs: list[str] = []
    path = repo / ".gitattributes"
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    match = re.search(r"^analysis/video/prepared_movies_manifest\.json\s+.*-text", text, re.M)
    info = {"pin_line": match.group(0) if match else None}
    if not match:
        errs.append(".gitattributes missing -text pin for analysis/video/prepared_movies_manifest.json")
    return info, errs


def scan_stale_pins(repo: Path) -> list[dict]:
    hits: list[dict] = []
    files: list[Path] = []
    for d in ACTIVE_SCAN_DIRS:
        base = repo / d
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix.lower() in SCAN_EXTS:
                files.append(p)
    for rel in ACTIVE_SCAN_FILES:
        p = repo / rel
        if p.is_file():
            files.append(p)
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for token, why in STALE_TOKENS.items():
                if token in line:
                    hits.append({
                        "file": str(p.relative_to(repo)).replace("\\", "/"),
                        "line": lineno,
                        "token": token,
                        "why": why,
                        "text": line.strip()[:180],
                    })
    return hits


def check_scope(repo: Path, base_ref: str) -> tuple[dict, list[str]]:
    gaps: list[str] = []
    info: dict = {}
    diff_files = [ln.strip() for ln in git(repo, "diff", "--name-only", f"{base_ref}...HEAD").splitlines() if ln.strip()]
    if not diff_files:
        # detached checkout without a HEAD ref relative to base_ref; diff working tree commit vs base
        diff_files = [ln.strip() for ln in git(repo, "diff", "--name-only", base_ref).splitlines() if ln.strip()]
    info["changed_files"] = diff_files
    src_changes = [f for f in diff_files if f.startswith("src/")]
    boot_changes = [f for f in diff_files if "bootslice" in f or "boot_logo" in f or "logo" in f.lower()]
    pkg_changes = [f for f in diff_files if f.startswith("scripts/ps4/")]
    info["src_changes"] = src_changes
    info["boot_logo_changes"] = boot_changes
    info["packaging_changes"] = pkg_changes
    if not src_changes:
        gaps.append("no src/ changes: boot logo decoding/playback parity (P01-E) not implemented in this branch")
    if not pkg_changes:
        gaps.append("no scripts/ps4 changes: duplicate /app0/assets/video layout and staged manifest copies (M6) not removed")
    pf = repo / "scripts" / "ps4" / "package_full.py"
    pf_text = pf.read_text(encoding="utf-8", errors="replace") if pf.is_file() else ""
    info["package_full_head"] = pf_text.splitlines()[:20]
    info["package_full_mentions_assets_video"] = "assets/video/*.mp4" in pf_text
    info["package_full_has_extra_file_list"] = "--extra-file-list" in pf_text
    info["package_full_has_prepared_manifest"] = "prepared_movies_manifest" in pf_text
    if "assets/video/*.mp4" in pf_text:
        gaps.append("scripts/ps4/package_full.py still mirrors bundle loose entries under <staging>/assets/ (assets/video/movie_XX.mp4)")
    if "--extra-file-list" not in pf_text:
        gaps.append("scripts/ps4/package_full.py lacks --extra-file-list (needed to stage /app0/movies + data/analysis extras)")
    if "prepared_movies_manifest" not in pf_text:
        gaps.append("scripts/ps4/package_full.py never stages prepared_movies_manifest.json")
    app_assets = repo / "src" / "runtime" / "app_assets.cpp"
    aa_text = app_assets.read_text(encoding="utf-8", errors="replace") if app_assets.is_file() else ""
    info["app_assets_validate_loose_on_mount_true"] = "options.validate_loose_on_mount = true;" in aa_text
    if info["app_assets_validate_loose_on_mount_true"]:
        gaps.append(
            "src/runtime/app_assets.cpp still sets options.validate_loose_on_mount = true; dropping "
            "/app0/assets/video loose files makes AssetRegistry::mount fail (a22 H3 hazard)"
        )
    return info, gaps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--parity-json", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    repo = Path(args.repo).resolve()

    blocking: list[str] = []
    manifest_info, e1, notes = check_manifest(repo)
    blocking.extend(e1)
    fragments_info, e2 = check_fragments(repo, json.loads((repo / "analysis/video/prepared_movies_manifest.json").read_text(encoding="utf-8")))
    blocking.extend(e2)
    attr_info, e3 = check_gitattributes(repo)
    blocking.extend(e3)
    stale = scan_stale_pins(repo)
    scope_info, gaps = check_scope(repo, args.base_ref)

    stale_by_file: dict[str, int] = {}
    for h in stale:
        stale_by_file[h["file"]] = stale_by_file.get(h["file"], 0) + 1

    result = {
        "agent": "agent-25",
        "task": "fix09",
        "repo": str(repo),
        "base_ref": args.base_ref,
        "manifest": manifest_info,
        "fragments": fragments_info,
        "gitattributes": attr_info,
        "manifest_contract_errors": e1,
        "fragment_contract_errors": e2,
        "notes": notes,
        "stale_pin_hits": len(stale),
        "stale_pin_files": stale_by_file,
        "stale_pins_sample": stale[:60],
        "scope": scope_info,
        "scope_gaps": gaps,
    }
    if args.parity_json:
        pj = json.loads(Path(args.parity_json).read_text(encoding="utf-8"))
        result["logo_av_parity"] = {
            tag: {
                "port_sha256": e["port_sha256"],
                "orig_sha256": e["orig_sha256"],
                "ssim_all": e["ssim"]["summary"]["All"] if e["ssim"]["summary"] else None,
                "ssim_frames": e["ssim"]["frames"],
                "psnr_average": e["psnr"]["summary"]["average"] if e["psnr"]["summary"] else None,
                "psnr_min": e["psnr"]["summary"]["min"] if e["psnr"]["summary"] else None,
                "psnr_frames": e["psnr"]["frames"],
                "decode_errors": [e["decode_orig"]["error_lines"], e["decode_port"]["error_lines"]],
                "audio_corr_lag0": e["audio"]["channels_detail"][0]["corr_lag0"],
                "audio_best_lag_samples": e["audio"]["channels_detail"][0]["best_lag_samples"],
                "audio_snr_db": e["audio"]["channels_detail"][0]["snr_db_best"],
            }
            for tag, e in pj.get("logos", {}).items()
        }
        result["logo_av_parity_all_ok"] = bool(pj.get("all_parity_checks_ok"))
        if not result["logo_av_parity_all_ok"]:
            blocking.append("decoded logo parity script reported failures")

    critical_reasons = list(blocking)
    if stale:
        critical_reasons.append(f"{len(stale)} stale pin references remain in active tests/docs/bundle metadata")
    if gaps:
        critical_reasons.extend(gaps)
    result["blocking_findings"] = critical_reasons
    result["verdict"] = "PASS" if not critical_reasons else "FAIL"
    text = json.dumps(result, indent=2) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({
        "verdict": result["verdict"],
        "manifest": {k: manifest_info.get(k) for k in ("bytes", "sha256", "canonical_bytes_match", "reserializes_byte_exact", "escalated", "actions", "summary_wall_seconds")},
        "fragments": fragments_info,
        "gitattributes": attr_info,
        "manifest_contract_errors": e1,
        "fragment_contract_errors": e2,
        "stale_pin_hits": len(stale),
        "stale_pin_files": stale_by_file,
        "scope_gaps": gaps,
        "blocking_findings": critical_reasons,
    }, indent=2))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
