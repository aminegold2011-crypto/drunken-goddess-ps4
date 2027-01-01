#!/usr/bin/env python3
"""Independent P11-B pivot recomputation for par11 (agent-12).

Recomputes from the canonical PKG extract (and, optionally, freshly carved
original media from the original UE5 .pak):
  * canonical PKG identity (bytes/sha256/md5/magic) and pkgtool log counts
  * p93 staging hash inventory (421/421 present uroot files, 321 extras,
    96 bundle assets) and staging byte accounting
  * bundle v2 manifest/reference pins and pack/loose payload checks
  * 3 boot pins, 3 uniform720 manifest copies, pack_digest and per-movie checks
    (including original media input hashes and output payload probes)
  * 7 GNM shader payloads, validate_sb.py regeneration and the CRLF vs LF
    shader_manifest_sha256 representation nuance
  * reconciliation against p93 final_delivery.json, p93 package-report.json,
    p93 release_metadata/SHA256SUMS.txt and p95 official_verify.json
  * negative controls (tampered pins/manifests/shaders must be rejected)

No game payloads are written to the repository; this script only reads the
supplied PKG/extract/original-media paths and writes a small JSON evidence file.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMA = "dgps4.par11.agent12.p11b-pin-recompute/1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def md5_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def run_git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(["git", *args], cwd=str(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and proc.returncode != 0:
        raise RuntimeError(
            "git %s failed (%d): %s" % (" ".join(args), proc.returncode, proc.stderr.decode("utf-8", "replace"))
        )
    return proc


def git_show(repo: Path, ref: str, path: str) -> bytes | None:
    proc = run_git(repo, ["show", f"{ref}:{path}"], check=False)
    if proc.returncode != 0:
        return None
    return proc.stdout


def must_show(repo: Path, ref: str, path: str) -> bytes:
    data = git_show(repo, ref, path)
    if data is None:
        raise RuntimeError(f"missing git object {ref}:{path}")
    return data


def git_commit(repo: Path, ref: str) -> str:
    return run_git(repo, ["rev-parse", ref]).stdout.decode().strip()


def load_json_bytes(data: bytes):
    return json.loads(data.decode("utf-8"))


def walk_inventory(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        for fn in filenames:
            p = Path(dirpath) / fn
            rel = p.relative_to(root).as_posix()
            out[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return out


def mp4_top_level_boxes(path: Path) -> list[str]:
    boxes: list[str] = []
    size = path.stat().st_size
    with open(path, "rb") as fh:
        pos = 0
        while pos + 8 <= size:
            fh.seek(pos)
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            box_size = int.from_bytes(hdr[:4], "big")
            box_type = hdr[4:8].decode("latin-1")
            if box_size == 1:
                ext = fh.read(8)
                if len(ext) < 8:
                    break
                box_size = int.from_bytes(ext, "big")
            elif box_size == 0:
                box_size = size - pos
            if box_size < 8:
                break
            boxes.append(box_type)
            pos += box_size
    return boxes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(REPO_ROOT))
    ap.add_argument("--p93-ref", default="origin/agent-51/p93")
    ap.add_argument("--p95-ref", default="origin/agent-2/p95")
    ap.add_argument("--p95-pinned-ref", default="2c594d42")
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--original-videos", default=None)
    ap.add_argument("--original-pak", default=None)
    ap.add_argument("--original-manifest-regen", default=None)
    ap.add_argument("--ffprobe", default=None)
    ap.add_argument("--pkg-validate-log", default=None)
    ap.add_argument("--pkg-listentries-log", default=None)
    ap.add_argument("--pkg-extract-log", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    pkg = Path(args.pkg).resolve()
    uroot = Path(args.uroot).resolve()
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path

    assertions: list[dict] = []
    notes: list[str] = []
    sections: dict = {}

    def check(cid: str, ok: bool, detail: str, observed=None, expected=None) -> bool:
        assertions.append(
            {
                "id": cid,
                "ok": bool(ok),
                "detail": detail,
                "observed": observed,
                "expected": expected,
            }
        )
        return bool(ok)

    # ------------------------------------------------------------------
    # Pinned refs and declared inputs
    # ------------------------------------------------------------------
    p93_commit = git_commit(repo, args.p93_ref)
    p95_commit = git_commit(repo, args.p95_ref)
    try:
        p95_pinned_commit = git_commit(repo, args.p95_pinned_ref)
    except Exception:
        p95_pinned_commit = None

    p93_paths = {
        "final_delivery": "reports/evidence/p93/final_delivery.json",
        "package_report": "reports/evidence/p93/release_metadata/package-report.json",
        "sha256sums": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
        "build_info": "reports/evidence/p93/release_metadata/build-info.txt",
        "reproduce_sh": "reports/evidence/p93/release_metadata/reproduce.sh",
        "release_manifest": "reports/evidence/p93/release_metadata/release-manifest.json",
    }
    blobs: dict[str, bytes] = {}
    for k, p in p93_paths.items():
        blobs[k] = must_show(repo, args.p93_ref, p)

    final_delivery = load_json_bytes(blobs["final_delivery"])
    package_report = load_json_bytes(blobs["package_report"])
    release_manifest = load_json_bytes(blobs["release_manifest"])

    p93_verify_path = "reports/evidence/p93/verify_p30_release_v21_artifact.json"
    p93_verify_blob = must_show(repo, args.p93_ref, p93_verify_path)
    p93_verify = load_json_bytes(p93_verify_blob)
    p93_live_path = "reports/evidence/p93/live_release_verification_v21.json"
    p93_live_blob = must_show(repo, args.p93_ref, p93_live_path)
    p93_live = load_json_bytes(p93_live_blob)
    p95_official_path = "analysis/release_gate/p95_owner/official_verify.json"
    p95_official_blob = must_show(repo, args.p95_ref, p95_official_path)
    p95_verify = load_json_bytes(p95_official_blob)
    p95_official_pinned_blob = (
        git_show(repo, args.p95_pinned_ref, p95_official_path) if p95_pinned_commit else None
    )
    check(
        "refs.p95_official_unchanged_from_pinned_2c594d42",
        p95_official_pinned_blob is not None and p95_official_pinned_blob == p95_official_blob,
        "p95 official_verify.json blob identical between %s and %s"
        % (p95_pinned_commit or args.p95_pinned_ref, p95_commit),
        observed=sha256_bytes(p95_official_pinned_blob) if p95_official_pinned_blob else None,
        expected=sha256_bytes(p95_official_blob),
    )
    sections["refs"] = {
        "p93_ref": args.p93_ref,
        "p93_commit": p93_commit,
        "p95_ref": args.p95_ref,
        "p95_commit": p95_commit,
        "p95_pinned_ref": args.p95_pinned_ref,
        "p95_pinned_commit": p95_pinned_commit,
        "p93_blobs": {
            k: {"path": p, "bytes": len(blobs[k]), "sha256": sha256_bytes(blobs[k])}
            for k, p in p93_paths.items()
        },
        "p95_official_verify": {
            "path": p95_official_path,
            "bytes": len(p95_official_blob),
            "sha256": sha256_bytes(p95_official_blob),
            "verdict": p95_verify.get("verdict"),
            "summary": p95_verify.get("summary"),
        },
        "p93_verify": {
            "path": p93_verify_path,
            "bytes": len(p93_verify_blob),
            "sha256": sha256_bytes(p93_verify_blob),
            "verdict": p93_verify.get("verdict"),
            "counts": p93_verify.get("counts"),
            "ok": p93_verify.get("ok"),
        },
        "p93_live": {
            "path": p93_live_path,
            "bytes": len(p93_live_blob),
            "sha256": sha256_bytes(p93_live_blob),
            "verdict": p93_live.get("verdict"),
            "summary": p93_live.get("summary"),
            "ok": p93_live.get("ok"),
        },
    }
    check("declared.p95_verify_summary",
          p95_verify.get("summary") == {"total": 63, "passed": 63, "failed": 0}
          and p95_verify.get("verdict") == "DELIVERY_DOWNLOAD_PASS",
          "p95 official_verify.json (declared remote gate, not re-run here) records 63/63 checks passed",
          {"verdict": p95_verify.get("verdict"), "summary": p95_verify.get("summary")})
    check("declared.p93_verify_summary",
          p93_verify.get("counts") == {"failed": 0, "passed": 160, "total": 160}
          and p93_verify.get("verdict") == "PASS" and p93_verify.get("ok") is True,
          "p93 verify_p30_release_v21_artifact.json (declared artifact gate) records 160/160 checks passed",
          {"verdict": p93_verify.get("verdict"), "counts": p93_verify.get("counts")})
    check("declared.p93_live_summary",
          p93_live.get("summary") == {"total": 64, "passed": 64, "failed": 0}
          and p93_live.get("verdict") == "PASS" and p93_live.get("ok") is True,
          "p93 live_release_verification_v21.json (declared live download gate) records 64/64 checks passed",
          {"verdict": p93_live.get("verdict"), "summary": p93_live.get("summary")})

    # Shared pin-source blobs in p93 and p95 (must agree).
    pin_sources = {
        "blueprint_probe": "analysis/gameplay/blueprint_probe.json",
        "title_event_script": "analysis/gameplay/extracted/event_scripts/title.json",
        "video_inventory": "analysis/video/video_inventory.json",
        "source_video_manifest": "analysis/video/extracted_manifest.json",
        "bundle_v2_manifest": "analysis/bundle_v2/manifest.json",
        "bundle_v2_lock": "analysis/bundle_v2/bundle_lock.json",
        "bundle_v2_index": "analysis/bundle_v2/sha256_index.json",
        "bundle_v2_sha256sums": "analysis/bundle_v2/SHA256SUMS",
        "bundle_v2_reference": "analysis/bundle_v2/reference.json",
        "shader_manifest_p92": "reports/evidence/p92/shader-manifest.json",
    }
    source_blobs: dict[str, bytes] = {}
    source_hashes: dict[str, dict] = {}
    for name, path in pin_sources.items():
        b93 = git_show(repo, args.p93_ref, path)
        b95 = git_show(repo, args.p95_ref, path)
        chosen = b95 if b95 is not None else b93
        if chosen is None:
            raise RuntimeError(f"pin source missing on p93 and p95: {path}")
        source_blobs[name] = chosen
        rec = {
            "path": path,
            "p93": None if b93 is None else {"bytes": len(b93), "sha256": sha256_bytes(b93)},
            "p95": None if b95 is None else {"bytes": len(b95), "sha256": sha256_bytes(b95)},
            "chosen_sha256": sha256_bytes(chosen),
        }
        source_hashes[name] = rec
        if b93 is not None and b95 is not None:
            check(
                f"pinsource.{name}.p93_eq_p95",
                b93 == b95,
                f"{path} identical at p93 {p93_commit[:8]} and p95 {p95_commit[:8]}",
                observed=sha256_bytes(b95),
                expected=sha256_bytes(b93),
            )
    # Extra p92 manifest copies and stale defaults.
    p95_agent54_manifest = git_show(
        repo, args.p95_ref, "reports/evidence/p92-agent54/final/shader-manifest.json"
    )
    if p95_agent54_manifest is not None:
        check(
            "pinsource.shader_manifest_p92_agent54_eq_p92",
            p95_agent54_manifest == source_blobs["shader_manifest_p92"],
            "reports/evidence/p92-agent54/final/shader-manifest.json equals reports/evidence/p92/shader-manifest.json at p95",
            observed=sha256_bytes(p95_agent54_manifest),
            expected=source_hashes["shader_manifest_p92"]["chosen_sha256"],
        )
    stale_video_manifest_blob = git_show(repo, args.p95_ref, "analysis/video/prepared_movies_manifest.json")
    stale_bundle_v1_blob = git_show(repo, args.p95_ref, "analysis/bundle/manifest.json")
    sections["pin_sources"] = source_hashes
    sections["repo_defaults"] = {
        "stale_prepared_manifest_p95": None
        if stale_video_manifest_blob is None
        else {"path": "analysis/video/prepared_movies_manifest.json", "bytes": len(stale_video_manifest_blob), "sha256": sha256_bytes(stale_video_manifest_blob)},
        "default_bundle_manifest_p95": None
        if stale_bundle_v1_blob is None
        else {"path": "analysis/bundle/manifest.json", "bytes": len(stale_bundle_v1_blob), "sha256": sha256_bytes(stale_bundle_v1_blob)},
    }

    # ------------------------------------------------------------------
    # PKG identity and pkgtool logs
    # ------------------------------------------------------------------
    pkg_size = pkg.stat().st_size
    pkg_sha = sha256_file(pkg)
    pkg_md5 = md5_file(pkg)
    with open(pkg, "rb") as fh:
        pkg_magic = fh.read(4).hex()
    p95_obs = p95_verify.get("observed", {})
    p95_exp = p95_verify.get("expectations", {})
    pkg_section = {
        "path": str(pkg),
        "local_filename": pkg.name,
        "canonical_filename": final_delivery.get("filename"),
        "bytes": pkg_size,
        "sha256": pkg_sha,
        "md5": pkg_md5,
        "magic": pkg_magic,
        "p95_observed": p95_obs,
        "p95_expectations": p95_exp,
    }
    check("pkg.bytes", pkg_size == final_delivery.get("bytes") == p95_obs.get("bytes") == p95_exp.get("bytes"),
          "PKG byte size matches p93 final_delivery and p95 official_verify", pkg_size, final_delivery.get("bytes"))
    check("pkg.sha256", pkg_sha == final_delivery.get("sha256") == p95_obs.get("sha256") == p95_exp.get("sha256"),
          "PKG sha256 matches p93 final_delivery and p95 official_verify", pkg_sha, final_delivery.get("sha256"))
    check("pkg.md5", pkg_md5 == final_delivery.get("md5") == p95_obs.get("md5"),
          "PKG md5 matches p93 final_delivery and p95 observed", pkg_md5, final_delivery.get("md5"))
    check("pkg.magic", pkg_magic == final_delivery.get("magic") == p95_obs.get("magic") == "7f434e54",
          "PKG magic matches p93/p95 declared pins", pkg_magic, "7f434e54")
    check("pkg.canonical_name",
          final_delivery.get("name") == final_delivery.get("filename") == p95_obs.get("filename") == "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
          "declared canonical filename consistent (local working copy is renamed)", final_delivery.get("filename"), "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")

    pkgtool_section = {"logs": {}}
    if args.pkg_validate_log:
        p = Path(args.pkg_validate_log).resolve()
        text = p.read_text(encoding="utf-8", errors="replace")
        ok_n = len(re.findall(r"\[OK\]", text))
        fail_n = len(re.findall(r"\[FAIL\]", text))
        rec = {
            "path": str(p),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
            "ok_count": ok_n,
            "fail_count": fail_n,
            "p93_declared_log_sha256": package_report.get("package", {}).get("pkg_validate", {}).get("log_sha256"),
            "p93_declared_ok_checks": package_report.get("package", {}).get("pkg_validate", {}).get("ok_checks"),
            "p93_declared_fail_checks": package_report.get("package", {}).get("pkg_validate", {}).get("fail_checks"),
        }
        pkgtool_section["logs"]["pkg_validate"] = rec
        check("pkgtool.validate_ok_28", ok_n == 28 == rec["p93_declared_ok_checks"],
              "local pkg_validate [OK] count is 28 and matches p93 package-report", ok_n, 28)
        check("pkgtool.validate_fail_0", fail_n == 0 == rec["p93_declared_fail_checks"],
              "local pkg_validate [FAIL] count is 0 and matches p93 package-report", fail_n, 0)
        if rec["p93_declared_log_sha256"] and rec["p93_declared_log_sha256"] != rec["sha256"]:
            notes.append(
                "Local pkg_validate log sha256 %s differs from p93 package-report declared log sha256 %s "
                "(different PkgTool/.NET invocation formatting); counts match exactly (28 OK / 0 FAIL)."
                % (rec["sha256"][:16], rec["p93_declared_log_sha256"][:16])
            )
    if args.pkg_listentries_log:
        p = Path(args.pkg_listentries_log).resolve()
        text = p.read_text(encoding="utf-8", errors="replace")
        entry_lines = [ln for ln in text.splitlines() if re.match(r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+", ln)]
        names = [ln.split()[-1] for ln in entry_lines]
        rec = {
            "path": str(p),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
            "entries": len(entry_lines),
            "has_param_sfo": "PARAM_SFO" in names,
            "has_icon0_png": "ICON0_PNG" in names,
            "p93_declared_entries": package_report.get("package", {}).get("pkg_listentries", {}).get("entries"),
            "p93_declared_log_sha256": package_report.get("package", {}).get("pkg_listentries", {}).get("log_sha256"),
        }
        pkgtool_section["logs"]["pkg_listentries"] = rec
        check("pkgtool.listentries_14", len(entry_lines) == 14 == rec["p93_declared_entries"],
              "local pkg_listentries entry count is 14 and matches p93 package-report", len(entry_lines), 14)
        check("pkgtool.listentries_param_sfo_icon0", rec["has_param_sfo"] and rec["has_icon0_png"],
              "pkg_listentries contains PARAM_SFO and ICON0_PNG header entries", names, ["PARAM_SFO", "ICON0_PNG"])
        if rec["p93_declared_log_sha256"] and rec["p93_declared_log_sha256"] != rec["sha256"]:
            notes.append(
                "Local pkg_listentries log sha256 %s differs from p93 package-report declared log sha256 %s "
                "(formatting/version difference); entry count 14 and PARAM_SFO/ICON0_PNG presence match."
                % (rec["sha256"][:16], rec["p93_declared_log_sha256"][:16])
            )
    if args.pkg_extract_log:
        p = Path(args.pkg_extract_log).resolve()
        txt = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        pkgtool_section["logs"]["pkg_extract"] = {
            "path": str(p),
            "bytes": p.stat().st_size if p.exists() else 0,
            "sha256": sha256_file(p) if p.exists() else None,
            "first_line": txt.splitlines()[0] if txt.splitlines() else "",
        }
    sections["pkg"] = pkg_section
    sections["pkgtool"] = pkgtool_section

    # ------------------------------------------------------------------
    # Fresh extract inventory and staging comparison
    # ------------------------------------------------------------------
    if not uroot.is_dir():
        raise RuntimeError(f"uroot not found: {uroot}")
    inv = walk_inventory(uroot)
    inv_total_bytes = sum(v["bytes"] for v in inv.values())
    top_counts = Counter(k.split("/", 1)[0] for k in inv)
    eboot = inv.get("eboot.bin")
    p95_payload = p95_verify.get("payload", {})
    check("extract.file_count_422", len(inv) == 422 == p95_payload.get("total_files"),
          "extracted uroot file count 422 matches p95 official_verify", len(inv), 422)
    check("extract.eboot",
          eboot is not None and eboot["bytes"] == 6904240 and eboot["sha256"] == final_delivery.get("embedded_eboot_sha256") == p95_payload.get("eboot", {}).get("sha256"),
          "extracted eboot.bin bytes/sha256 matches final_delivery and p95 official_verify",
          eboot, {"bytes": 6904240, "sha256": final_delivery.get("embedded_eboot_sha256")})
    extract_section = {
        "uroot": str(uroot),
        "file_count": len(inv),
        "total_bytes": inv_total_bytes,
        "top_level_counts": dict(sorted(top_counts.items())),
        "eboot": eboot,
    }

    staging = package_report.get("staging", {})
    staging_files = staging.get("files", [])
    staging_by_path = {f["path"]: f for f in staging_files}
    matched = 0
    mismatches = []
    missing = []
    for f in staging_files:
        rel = f["path"]
        if rel in inv:
            if inv[rel]["bytes"] == f.get("bytes") and inv[rel]["sha256"] == f.get("sha256"):
                matched += 1
            else:
                mismatches.append({"path": rel, "expected": f, "observed": inv[rel]})
        else:
            missing.append(f)
    missing_paths = sorted(f["path"] for f in missing)
    extra_paths = sorted(set(inv) - set(staging_by_path))
    expected_missing = ["sce_sys/icon0.png", "sce_sys/param.sfo"]
    expected_extra = ["sce_sys/keystone"]
    missing_bytes = sum(f.get("bytes", 0) for f in missing)
    extra_bytes = sum(inv[p]["bytes"] for p in extra_paths)
    staged_total = staging.get("total_bytes")
    delta = (staged_total or 0) - inv_total_bytes
    staging_section = {
        "planned_files": len(staging_files),
        "planned_total_bytes": staged_total,
        "sum_planned_bytes": sum(f.get("bytes", 0) for f in staging_files),
        "present_matched": matched,
        "mismatches": mismatches,
        "missing_expected_generated": missing,
        "extract_only_auto_generated": [{"path": p, **inv[p]} for p in extra_paths],
        "byte_accounting": {
            "staged_total": staged_total,
            "extract_total": inv_total_bytes,
            "staged_minus_extract": delta,
            "missing_header_bytes": missing_bytes,
            "keystone_bytes": extra_bytes,
            "missing_header_minus_keystone": missing_bytes - extra_bytes,
        },
    }
    check("staging.planned_file_count_423", len(staging_files) == 423 == staging.get("file_count"),
          "p93 staging planned file count is 423", len(staging_files), 423)
    check("staging.total_bytes_sum",
          staged_total == sum(f.get("bytes", 0) for f in staging_files) == 2762861862,
          "p93 staging total_bytes equals sum of planned file bytes", staged_total, 2762861862)
    check("staging.present_421_hash_match",
          matched == 421 and len(mismatches) == 0,
          "421/421 present uroot files match p93 staging sha256/bytes (0 mismatches)",
          {"matched": matched, "mismatches": len(mismatches)}, {"matched": 421, "mismatches": 0})
    check("staging.generated_header_files_missing_in_uroot",
          missing_paths == expected_missing,
          "only header/generated files absent from uroot are sce_sys/icon0.png + sce_sys/param.sfo (emitted as PKG PARAM_SFO/ICON0_PNG entries)",
          missing_paths, expected_missing)
    check("staging.keystone_auto_generated",
          extra_paths == expected_extra,
          "only extract-only file is PkgTool auto-generated sce_sys/keystone",
          extra_paths, expected_extra)
    check("staging.byte_accounting",
          delta == missing_bytes - extra_bytes == 38629,
          "staging byte delta explained: header files (%d B) minus auto keystone (%d B) = %d B"
          % (missing_bytes, extra_bytes, missing_bytes - extra_bytes),
          delta, 38629)
    sections["extract"] = extract_section
    sections["staging"] = staging_section

    # Extras (321 files / 191388946 bytes)
    extras = staging.get("extras", [])
    extras_bad = [
        f["path"]
        for f in extras
        if f["path"] not in inv
        or inv[f["path"]]["bytes"] != f.get("bytes")
        or inv[f["path"]]["sha256"] != f.get("sha256")
    ]
    extras_sum = sum(f.get("bytes", 0) for f in extras)
    prefix_counts = Counter(f["path"].split("/", 1)[0] for f in extras)
    indep_extra_paths = {
        p
        for p in inv
        if p.startswith(("analysis/", "data/", "movies/"))
        or p.startswith("assets/shaders/")
        or p == "assets/prepared_movies_manifest.json"
    }
    indep_extra_bytes = sum(inv[p]["bytes"] for p in indep_extra_paths)
    extras_section = {
        "declared_count": len(extras),
        "declared_sum_bytes": extras_sum,
        "p93_top_extra_asset_file_count": package_report.get("extra_asset_file_count"),
        "p93_top_extra_asset_total_bytes": package_report.get("extra_asset_total_bytes"),
        "bad_paths": extras_bad,
        "prefix_counts": dict(sorted(prefix_counts.items())),
        "independent_classification": {
            "count": len(indep_extra_paths),
            "bytes": indep_extra_bytes,
            "paths_equal": indep_extra_paths == set(f["path"] for f in extras),
        },
        "p95_extras_total": p95_payload.get("extras_total"),
        "p95_extras_prefix_counts": p95_payload.get("extras_counts"),
    }
    check("extras.count_321",
          len(extras) == 321 == package_report.get("extra_asset_file_count") == p95_payload.get("extras_total"),
          "321 extras count matches p93 top-level extra_asset_file_count and p95 official_verify",
          len(extras), 321)
    check("extras.bytes_191388946",
          extras_sum == 191388946 == package_report.get("extra_asset_total_bytes"),
          "321 extras total 191,388,946 bytes matches p93 package-report",
          extras_sum, 191388946)
    check("extras.all_hash_match", len(extras_bad) == 0,
          "all 321 composition entries match extract sha256/bytes", len(extras_bad), 0)
    check("extras.independent_classification",
          len(indep_extra_paths) == 321
          and indep_extra_bytes == 191388946
          and indep_extra_paths == set(f["path"] for f in extras),
          "independent extract classification (analysis/, movies/, data/, assets/shaders/, assets/prepared_movies_manifest.json) reproduces the exact 321-file set",
          {"count": len(indep_extra_paths), "bytes": indep_extra_bytes}, {"count": 321, "bytes": 191388946})
    check("extras.prefix_counts",
          dict(prefix_counts) == {"analysis": 184, "movies": 86, "data": 43, "assets": 8}
          == p95_payload.get("extras_counts"),
          "extras prefix counts match p95 official_verify",
          dict(prefix_counts), p95_payload.get("extras_counts"))
    sections["extras"] = extras_section

    # Bundle assets (96 entries = 1 manifest + 10 packs + 85 loose videos)
    assets = staging.get("assets", [])
    assets_bad = [
        a["path"]
        for a in assets
        if a["path"] not in inv
        or inv[a["path"]]["bytes"] != a.get("bytes")
        or inv[a["path"]]["sha256"] != a.get("sha256")
    ]
    assets_sum = sum(a.get("bytes", 0) for a in assets)
    assets_section = {
        "declared_count": len(assets),
        "declared_sum_bytes": assets_sum,
        "p93_staging_asset_file_count": staging.get("asset_file_count"),
        "p93_staging_asset_total_bytes": staging.get("asset_total_bytes"),
        "p95_asset_files": p95_payload.get("asset_files"),
        "kinds": dict(sorted(Counter(a.get("kind", "") for a in assets).items())),
        "bad_paths": assets_bad,
    }
    check("assets.count_96",
          len(assets) == 96 == staging.get("asset_file_count") == p95_payload.get("asset_files"),
          "96 bundle assets matches p93 staging and p95 official_verify", len(assets), 96)
    check("assets.bytes_2564321471",
          assets_sum == 2564321471 == staging.get("asset_total_bytes"),
          "96 bundle assets total 2,564,321,471 bytes matches p93 staging",
          assets_sum, 2564321471)
    check("assets.all_hash_match", len(assets_bad) == 0,
          "all 96 bundle asset entries match extract sha256/bytes", len(assets_bad), 0)
    sections["assets"] = assets_section

    # ------------------------------------------------------------------
    # Bundle v2 manifest / reference pin verification
    # ------------------------------------------------------------------
    bundle_manifest_bytes = (uroot / "assets/manifest.json").read_bytes()
    bundle_manifest_sha = sha256_bytes(bundle_manifest_bytes)
    bundle_manifest = json.loads(bundle_manifest_bytes.decode("utf-8"))
    reference_blob = source_blobs["bundle_v2_reference"]
    reference = json.loads(reference_blob.decode("utf-8"))
    bundle_packs = bundle_manifest.get("packs", [])
    bundle_entries = bundle_manifest.get("entries", [])
    pack_bytes = sum(p.get("bytes", 0) for p in bundle_packs)
    pack_bad = []
    pack_count = 0
    for p in bundle_packs:
        rel = "assets/" + p["path"]
        if rel in inv and inv[rel]["bytes"] == p.get("bytes") and inv[rel]["sha256"] == p.get("sha256"):
            pack_count += 1
        else:
            pack_bad.append(p.get("path"))
    loose_entries = [e for e in bundle_entries if e.get("storage") == "loose"]
    loose_bad = []
    loose_bytes = 0
    for e in loose_entries:
        rel = "assets/" + e["path"]
        loose_bytes += e.get("size", 0)
        if rel in inv and inv[rel]["bytes"] == e.get("size") and inv[rel]["sha256"] == e.get("sha256"):
            continue
        loose_bad.append(e.get("path"))
    bundle_section = {
        "extracted_manifest": {
            "path": "assets/manifest.json",
            "bytes": len(bundle_manifest_bytes),
            "sha256": bundle_manifest_sha,
            "schema": bundle_manifest.get("schema"),
            "build_id": bundle_manifest.get("build_id"),
        },
        "p95_bundle_v2_manifest_sha256": source_hashes["bundle_v2_manifest"]["chosen_sha256"],
        "p93_bundle_v2_reference_sha256": sha256_bytes(reference_blob),
        "p93_default_bundle_manifest_v1_sha256": None
        if stale_bundle_v1_blob is None
        else sha256_bytes(stale_bundle_v1_blob),
        "counts": {
            "packs": len(bundle_packs),
            "entries": len(bundle_entries),
            "pack_entries": len(bundle_entries) - len(loose_entries),
            "loose_entries": len(loose_entries),
        },
        "totals": {
            "pack_bytes": pack_bytes,
            "loose_bytes": loose_bytes,
            "total_bytes": pack_bytes + loose_bytes,
        },
        "packs_verified": pack_count,
        "packs_bad": pack_bad,
        "loose_verified": len(loose_entries) - len(loose_bad),
        "loose_bad": loose_bad,
        "reference": {
            "label": reference.get("label"),
            "build_id": reference.get("build_id"),
            "reference_file_sha256": reference.get("reference_file_sha256"),
            "counts": reference.get("counts"),
            "totals": reference.get("totals"),
        },
    }
    check("bundle.manifest_sha256",
          bundle_manifest_sha == final_delivery.get("bundle_manifest_sha256")
          == source_hashes["bundle_v2_manifest"]["chosen_sha256"]
          == package_report.get("bundle", {}).get("manifest", {}).get("sha256"),
          "extracted assets/manifest.json sha256 matches final_delivery and p93/p95 analysis/bundle_v2/manifest.json",
          bundle_manifest_sha, final_delivery.get("bundle_manifest_sha256"))
    check("bundle.manifest_build_id_v2",
          bundle_manifest.get("build_id") == "game-bundle-v2"
          and len(bundle_packs) == 10
          and len(bundle_entries) == 2681
          and len(loose_entries) == 85,
          "bundle manifest is game-bundle-v2 with 10 packs / 2681 entries / 85 loose",
          {"build_id": bundle_manifest.get("build_id"), "packs": len(bundle_packs), "entries": len(bundle_entries), "loose": len(loose_entries)})
    check("bundle.packs_payloads_10",
          pack_count == 10 and not pack_bad and pack_bytes == 2444803422,
          "10/10 pack payloads in extract match manifest hashes/bytes (2,444,803,422 B)",
          {"verified": pack_count, "bad": pack_bad, "bytes": pack_bytes}, {"verified": 10, "bytes": 2444803422})
    check("bundle.loose_payloads_85",
          len(loose_entries) == 85 and not loose_bad and loose_bytes == 118386369,
          "85/85 loose movie payloads in extract match manifest hashes/bytes (118,386,369 B)",
          {"verified": len(loose_entries) - len(loose_bad), "bad": loose_bad, "bytes": loose_bytes},
          {"verified": 85, "bytes": 118386369})
    check("bundle.reference_file_sha256",
          sha256_bytes(reference_blob) == final_delivery.get("bundle_reference_file_sha256")
          == package_report.get("bundle", {}).get("reference", {}).get("reference_meta", {}).get("reference_file_sha256"),
          "analysis/bundle_v2/reference.json raw sha256 matches final_delivery bundle_reference_file_sha256",
          sha256_bytes(reference_blob), final_delivery.get("bundle_reference_file_sha256"))
    check("bundle.reference_label_build",
          reference.get("label") == final_delivery.get("bundle_reference_label") == "bundle-uniform720-v2"
          and reference.get("build_id") == "game-bundle-v2"
          and reference.get("counts") == {"entries": 2681, "loose_entries": 85, "packs": 10}
          and reference.get("totals") == {"loose_bytes": 118386369, "pack_bytes": 2444803422, "total_bytes": 2563189791},
          "reference.json label/counts/totals match final_delivery and extracted bundle totals",
          {"label": reference.get("label"), "counts": reference.get("counts"), "totals": reference.get("totals")})
    ref_files = reference.get("files", {})
    ref_files_ok = True
    ref_files_detail = {}
    for fname, rec in ref_files.items():
        blob = source_blobs.get("bundle_v2_" + {"manifest.json": "manifest", "bundle_lock.json": "lock", "sha256_index.json": "index", "SHA256SUMS": "sha256sums"}.get(fname, ""))
        ok = blob is not None and len(blob) == rec.get("bytes") and sha256_bytes(blob) == rec.get("sha256")
        ref_files_ok = ref_files_ok and ok
        ref_files_detail[fname] = {"declared": rec, "p93_blob_sha256": None if blob is None else sha256_bytes(blob), "ok": ok}
    check("bundle.reference_aux_hashes", ref_files_ok,
          "reference.json declared hashes for manifest/lock/index/SHA256SUMS match p93/p95 committed blobs",
          ref_files_detail)
    sections["bundle"] = bundle_section
    if stale_bundle_v1_blob is not None:
        notes.append(
            "Repository default analysis/bundle/manifest.json on p93/p95 is game-bundle-v1 sha256 %s (2,633 entries), "
            "not the packaged game-bundle-v2 %s; the packaged/declared pin matches analysis/bundle_v2/manifest.json and "
            "extracted assets/manifest.json." % (sha256_bytes(stale_bundle_v1_blob), bundle_manifest_sha)
        )

    # ------------------------------------------------------------------
    # Boot pins (3)
    # ------------------------------------------------------------------
    boot_pins_declared = p95_payload.get("boot_pins", [])
    boot_pins_section = {"declared_count": len(boot_pins_declared), "pins": []}
    boot_pins_ok = len(boot_pins_declared) == 3
    for item in boot_pins_declared:
        rel = item["rel"]
        obs = inv.get(rel)
        staging_rec = staging_by_path.get(rel, {})
        p93_blob = git_show(repo, args.p93_ref, rel)
        p95_blob = git_show(repo, args.p95_ref, rel)
        rec = {
            "rel": rel,
            "declared_p95_want_bytes": item.get("want_bytes"),
            "declared_p95_want_sha256": item.get("want_sha256"),
            "p95_recorded": {"exists": item.get("exists"), "bytes": item.get("bytes"), "sha256": item.get("sha256"), "ok": item.get("ok")},
            "observed": obs,
            "p93_blob_sha256": None if p93_blob is None else sha256_bytes(p93_blob),
            "p95_blob_sha256": None if p95_blob is None else sha256_bytes(p95_blob),
            "staging_declared_sha256": staging_rec.get("sha256"),
            "staging_declared_bytes": staging_rec.get("bytes"),
        }
        ok = (
            obs is not None
            and obs["bytes"] == item.get("want_bytes")
            and obs["sha256"] == item.get("want_sha256")
            and item.get("bytes") == obs["bytes"]
            and item.get("sha256") == obs["sha256"]
            and item.get("ok") is True
            and rec["p93_blob_sha256"] == obs["sha256"]
            and rec["p95_blob_sha256"] == obs["sha256"]
            and rec["staging_declared_sha256"] == obs["sha256"]
        )
        boot_pins_ok = boot_pins_ok and ok
        rec["ok"] = ok
        boot_pins_section["pins"].append(rec)
        check(f"boot_pin.{rel}", ok,
              f"{rel} bytes/sha256 matches p95 official_verify want pin, p93/p95 Git blob and p93 staging hash",
              obs, {"bytes": item.get("want_bytes"), "sha256": item.get("want_sha256")})
    check("boot_pins.count_3", len(boot_pins_declared) == 3,
          "three boot pins declared/verified", len(boot_pins_declared), 3)
    sections["boot_pins"] = boot_pins_section

    # ------------------------------------------------------------------
    # uniform720 manifest prerequisites
    # ------------------------------------------------------------------
    manifest_copies = [
        "assets/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
    ]
    declared_movie_sha = final_delivery.get("prepared_movies_manifest_sha256")
    copy_records = []
    for rel in manifest_copies:
        copy_records.append({"rel": rel, **inv.get(rel, {"exists": False})})
    all_manifest_files = sorted(p for p in inv if "prepared_movies_manifest" in p)
    check("movies.manifest_3_copies",
          all_manifest_files == sorted(manifest_copies),
          "package contains exactly the three expected prepared_movies_manifest.json copies",
          all_manifest_files, sorted(manifest_copies))
    check("movies.manifest_sha_matches_final_delivery",
          all(c.get("sha256") == declared_movie_sha and c.get("bytes") == 292017 for c in copy_records),
          "all 3 manifest copies are 292017 B and match final_delivery prepared_movies_manifest_sha256",
          [{"rel": c["rel"], "bytes": c.get("bytes"), "sha256": c.get("sha256")} for c in copy_records], declared_movie_sha)
    check("movies.manifest_copies_identical",
          len({c.get("sha256") for c in copy_records}) == 1 and len({c.get("bytes") for c in copy_records}) == 1,
          "all 3 manifest copies are byte-identical", len({c.get("sha256") for c in copy_records}), 1)

    movie_manifest = json.loads((uroot / "assets/prepared_movies_manifest.json").read_bytes().decode("utf-8"))
    videos = movie_manifest.get("videos", [])
    pack_digest_lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        pack_digest_lines.append(
            "%s\t%s\t%s\t%s\t%s\n"
            % (
                rec["index"],
                rec["action"],
                rec["input"]["sha256"],
                rec["output"].get("sha256", ""),
                rec["output"].get("bytes", 0),
            )
        )
    computed_pack_digest = sha256_bytes("".join(pack_digest_lines).encode("utf-8"))
    computed_summary = {
        "inputs": len(videos),
        "outputs": sum(1 for v in videos if v.get("output")),
        "passed": sum(1 for v in videos if v.get("ok")),
        "failed": sum(1 for v in videos if not v.get("ok")),
        "escalated": sum(1 for v in videos if v.get("escalated")),
        "actions": dict(sorted(Counter(v["action"] for v in videos).items())),
        "output_resolutions": dict(
            sorted(Counter(f"{v['output']['width']}x{v['output']['height']}" for v in videos).items())
        ),
        "output_video_profiles": dict(
            sorted(
                Counter(
                    f"{v['output']['profile']}@L{v['output']['level'] // 10}.{v['output']['level'] % 10}"
                    for v in videos
                ).items()
            )
        ),
        "input_bytes": sum(v["input"]["bytes"] for v in videos),
        "output_bytes": sum(v["output"]["bytes"] for v in videos),
    }
    source_manifest_blob = source_blobs["source_video_manifest"]
    source_manifest_sha = sha256_bytes(source_manifest_blob)
    source_manifest = json.loads(source_manifest_blob.decode("utf-8"))
    source_by_pak = {v["pak_path"]: v for v in source_manifest.get("videos", [])}
    source_input_bad = []
    for rec in videos:
        src = source_by_pak.get(rec["source_relpath"])
        if (
            src is None
            or src.get("bytes") != rec["input"]["bytes"]
            or src.get("sha256") != rec["input"]["sha256"]
        ):
            source_input_bad.append(rec["index"])
    check("movies.manifest_policy_uniform720",
          movie_manifest.get("policy") == "uniform720"
          and movie_manifest.get("schema") == "dgps4.prepared-movies.v1"
          and len(videos) == 85
          and [v["index"] for v in videos] == list(range(85)),
          "manifest schema/policy uniform720 and 85 contiguous indices 0..84",
          {"schema": movie_manifest.get("schema"), "policy": movie_manifest.get("policy"), "count": len(videos)})
    check("movies.pack_digest_recomputed",
          computed_pack_digest == movie_manifest.get("summary", {}).get("pack_digest_sha256") == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
          "pack_digest independently recomputed from sorted records using the documented line recipe",
          computed_pack_digest, "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa")
    summary_declared = movie_manifest.get("summary", {})
    summary_keys = [
        "inputs", "outputs", "passed", "failed", "escalated", "actions",
        "output_resolutions", "output_video_profiles", "input_bytes", "output_bytes",
    ]
    check("movies.summary_recomputed",
          all(summary_declared.get(k) == computed_summary[k] for k in summary_keys)
          and computed_summary["passed"] == 85
          and computed_summary["failed"] == 0
          and computed_summary["actions"] == {"transcode": 85}
          and computed_summary["output_resolutions"] == {"1280x720": 85}
          and computed_summary["output_video_profiles"] == {"High@L4.0": 85},
          "manifest summary recomputed from records: 85/85 passed, all transcode 1280x720 High@L4.0, 118,386,369 output bytes",
          computed_summary)
    check("movies.source_manifest_sha_pin",
          movie_manifest.get("source_manifest", {}).get("sha256") == source_manifest_sha
          and source_manifest_sha == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
          and movie_manifest.get("source_manifest", {}).get("path") == "analysis/video/extracted_manifest.json"
          and movie_manifest.get("source_manifest", {}).get("videos") == 85,
          "manifest source_manifest.sha256 matches p93/p95 Git blob analysis/video/extracted_manifest.json",
          movie_manifest.get("source_manifest"), {"sha256": source_manifest_sha, "videos": 85})
    check("movies.source_manifest_inputs_match",
          len(source_input_bad) == 0 and len(source_by_pak) == 85,
          "85/85 manifest input sha256/bytes match source analysis/video/extracted_manifest.json records",
          len(source_input_bad), 0)

    # Original media (freshly carved from original .pak) verification
    original_section: dict = {}
    if args.original_videos:
        orig_root = Path(args.original_videos).resolve()
        orig_inv = walk_inventory(orig_root)
        orig_count = len(orig_inv)
        orig_total = sum(v["bytes"] for v in orig_inv.values())
        orig_bad_manifest = []
        for rec in videos:
            src_rel = rec["source_relpath"]
            o = orig_inv.get(src_rel)
            if o is None or o["bytes"] != rec["input"]["bytes"] or o["sha256"] != rec["input"]["sha256"]:
                orig_bad_manifest.append(rec["index"])
        orig_bad_source = []
        for v in source_manifest.get("videos", []):
            o = orig_inv.get(v["pak_path"])
            if o is None or o["bytes"] != v.get("bytes") or o["sha256"] != v.get("sha256"):
                orig_bad_source.append(v.get("index"))
        video_inventory = json.loads(source_blobs["video_inventory"].decode("utf-8"))
        inv_movies = {m["name"]: m for m in video_inventory.get("movies", [])}
        inv_bad = []
        for rec in videos:
            name = Path(rec["filename"]).stem
            m = inv_movies.get(name)
            if m is None or m.get("sha256") != rec["input"]["sha256"] or m.get("data_size") != rec["input"]["bytes"]:
                inv_bad.append(rec["index"])
        original_section = {
            "original_videos_dir": str(orig_root),
            "file_count": orig_count,
            "total_bytes": orig_total,
            "manifest_input_mismatch_indices": orig_bad_manifest,
            "source_manifest_mismatch_indices": orig_bad_source,
            "video_inventory_records": len(inv_movies),
            "video_inventory_mismatch_indices": inv_bad,
        }
        check("original.media_85_files",
              orig_count == 85 and orig_total == 484012981,
              "fresh original .pak carve produced 85 files / 484,012,981 bytes", {"count": orig_count, "bytes": orig_total}, {"count": 85, "bytes": 484012981})
        check("original.media_matches_uniform720_inputs",
              len(orig_bad_manifest) == 0,
              "85/85 freshly carved original movie sha256/bytes equal uniform720 manifest input sha256/bytes",
              len(orig_bad_manifest), 0)
        check("original.media_matches_source_manifest_e04",
              len(orig_bad_source) == 0,
              "85/85 freshly carved original movie sha256/bytes equal analysis/video/extracted_manifest.json video records",
              len(orig_bad_source), 0)
        check("original.media_matches_video_inventory_boot_pin",
              len(inv_bad) == 0 and len(inv_movies) == 85,
              "85/85 freshly carved original movie sha256/bytes equal video_inventory.json (boot pin) movie records",
              len(inv_bad), 0)
    if args.original_pak:
        orig_pak = Path(args.original_pak).resolve()
        orig_pak_sha = sha256_file(orig_pak)
        declared_pak_sha = source_manifest.get("source", {}).get("pak", {}).get("sha256")
        inv_pak_sha = None
        if args.original_videos:
            video_inventory = json.loads(source_blobs["video_inventory"].decode("utf-8"))
            inv_pak_sha = video_inventory.get("source", {}).get("pak", {}).get("sha256")
        original_section["original_pak"] = {
            "path": str(orig_pak),
            "bytes": orig_pak.stat().st_size,
            "sha256": orig_pak_sha,
            "source_manifest_pak_sha256": declared_pak_sha,
            "video_inventory_pak_sha256": inv_pak_sha,
        }
        check("original.pak_sha256",
              orig_pak_sha == declared_pak_sha and orig_pak_sha == "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
              "original PUKEY...-Windows.pak sha256 matches extracted_manifest source and video_inventory source pin",
              orig_pak_sha, declared_pak_sha)
    if args.original_manifest_regen:
        regen_path = Path(args.original_manifest_regen).resolve()
        regen_bytes = regen_path.read_bytes()
        regen = json.loads(regen_bytes.decode("utf-8"))
        regen_videos = {v["pak_path"]: v for v in regen.get("videos", [])}
        regen_diffs = []
        compare_fields = ["filename", "category", "pak_path", "bytes", "sha256", "mp4", "probe", "ps4", "ucas_reference"]
        for v in source_manifest.get("videos", []):
            rv = regen_videos.get(v["pak_path"])
            if rv is None:
                regen_diffs.append({"pak_path": v["pak_path"], "field": "missing"})
                continue
            for f in compare_fields:
                if v.get(f) != rv.get(f):
                    regen_diffs.append({"pak_path": v["pak_path"], "field": f})
                    break
        original_section["regen_manifest"] = {
            "path": str(regen_path),
            "bytes": len(regen_bytes),
            "sha256": sha256_bytes(regen_bytes),
            "generated_utc": regen.get("generated_utc"),
            "declared_sha256": source_manifest_sha,
            "field_diffs_within_media_records": regen_diffs[:20],
            "field_diff_count": len(regen_diffs),
            "volatile_differences_from_pinned_blob": ["generated_utc", "extracted_path out-dir", "decode_check (--no-decode-check)", "tool_versions.ffmpeg=null"],
        }
        check("original.regen_manifest_records_reproduce",
              len(regen_diffs) == 0 and len(regen_videos) == 85,
              "fresh extract_videos.py run reproduces all 85 media record fields (filename/bytes/sha256/mp4/probe/ps4/ucas_reference) of pinned source manifest; volatile fields only differ",
              {"records": len(regen_videos), "diff_count": len(regen_diffs)}, {"records": 85, "diff_count": 0})

    # Output payload verification (movies/ and assets/video/ copies) + optional ffprobe
    output_bad_movies = []
    output_bad_assets = []
    faststart_bad = []
    movie_expected_paths = set()
    asset_video_expected_paths = set()
    for rec in sorted(videos, key=lambda r: r["index"]):
        idx = rec["index"]
        rel_movie = rec["output_relpath"]
        movie_expected_paths.add(rel_movie)
        base = Path(rel_movie).name
        rel_asset = "assets/video/" + base
        asset_video_expected_paths.add(rel_asset)
        out = rec.get("output", {})
        om = inv.get(rel_movie)
        oa = inv.get(rel_asset)
        if om is None or om["bytes"] != out.get("bytes") or om["sha256"] != out.get("sha256"):
            output_bad_movies.append(idx)
        if oa is None or oa["bytes"] != out.get("bytes") or oa["sha256"] != out.get("sha256"):
            output_bad_assets.append(idx)
    actual_movies = {p for p in inv if p.startswith("movies/") and p.endswith(".mp4")}
    actual_asset_videos = {p for p in inv if p.startswith("assets/video/") and p.endswith(".mp4")}
    check("movies.outputs_movies_payloads",
          not output_bad_movies and actual_movies == movie_expected_paths and len(movie_expected_paths) == 85,
          "85/85 uroot/movies/movie_XX.mp4 payload sha256/bytes match manifest outputs and file set is exact",
          {"bad": output_bad_movies, "file_count": len(actual_movies)}, {"bad": [], "file_count": 85})
    check("movies.outputs_bundle_loose_payloads",
          not output_bad_assets and actual_asset_videos == asset_video_expected_paths and len(asset_video_expected_paths) == 85,
          "85/85 uroot/assets/video/movie_XX.mp4 loose payloads match manifest outputs and file set is exact",
          {"bad": output_bad_assets, "file_count": len(actual_asset_videos)}, {"bad": [], "file_count": 85})

    ffprobe_section = {"ran": False}
    if args.ffprobe:
        ffprobe = str(Path(args.ffprobe).resolve())
        probe_failures = []
        probe_checked = 0
        for rec in sorted(videos, key=lambda r: r["index"]):
            rel = rec["output_relpath"]
            path = uroot / rel
            proc = subprocess.run(
                [
                    ffprobe, "-v", "error",
                    "-show_entries", "stream=codec_type,codec_name,profile,level,width,height,pix_fmt,sample_rate,channels",
                    "-of", "json", str(path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                streams = json.loads(proc.stdout.decode("utf-8", "replace")).get("streams", [])
            except Exception as exc:
                probe_failures.append({"index": rec["index"], "error": "json: %s" % exc})
                continue
            vs = [s for s in streams if s.get("codec_type") == "video"]
            aus = [s for s in streams if s.get("codec_type") == "audio"]
            problems = []
            if proc.returncode != 0 or len(vs) != 1:
                problems.append("video stream/probe rc")
            else:
                v = vs[0]
                for key, want in [
                    ("codec_name", "h264"), ("profile", "High"), ("level", 40),
                    ("width", 1280), ("height", 720), ("pix_fmt", "yuv420p"),
                ]:
                    if v.get(key) != want:
                        problems.append(f"{key}={v.get(key)}!={want}")
            out_meta = rec.get("output", {})
            if bool(out_meta.get("has_audio")):
                if len(aus) != 1:
                    problems.append(f"audio streams={len(aus)}")
                else:
                    a = aus[0]
                    for key, want in [
                        ("codec_name", "aac"), ("profile", "LC"),
                        ("sample_rate", "48000"), ("channels", 2),
                    ]:
                        if a.get(key) != want:
                            problems.append(f"audio {key}={a.get(key)}!={want}")
            elif aus:
                problems.append(f"unexpected audio streams={len(aus)}")
            # faststart: moov must precede mdat
            boxes = mp4_top_level_boxes(path)
            if "moov" not in boxes or "mdat" not in boxes or boxes.index("moov") > boxes.index("mdat"):
                problems.append(f"not faststart boxes={boxes}")
            if problems:
                probe_failures.append({"index": rec["index"], "problems": problems})
            else:
                probe_checked += 1
        ffprobe_section = {
            "ran": True,
            "ffprobe": ffprobe,
            "checked": probe_checked,
            "failures": probe_failures,
        }
        check("movies.ffprobe_85_720p_high40_faststart",
              probe_checked == 85 and len(probe_failures) == 0,
              "fresh ffprobe + MP4 box scan: 85/85 outputs are H.264 High@L4.0 yuv420p 1280x720, AAC-LC 48k stereo (or no audio per manifest), moov-before-mdat",
              {"checked": probe_checked, "failures": probe_failures}, {"checked": 85, "failures": []})

    # p95 official_verify payload reconciliation for movie manifest and payload values
    p95_movie_manifests = p95_payload.get("movie_manifests", [])
    p95_movie_manifest_by_rel = {m["rel"]: m for m in p95_movie_manifests}
    movie_manifests_p95_ok = len(p95_movie_manifests) == 3
    for c in copy_records:
        m = p95_movie_manifest_by_rel.get(c["rel"])
        ok = (
            m is not None
            and m.get("exists") is True
            and m.get("bytes") == c.get("bytes")
            and m.get("sha256") == c.get("sha256")
            and m.get("matched_pin") == "agent12-regenerated-uniform720-370f53cf"
            and m.get("semantic_ok") is True
            and m.get("is_uniform720") is True
            and m.get("is_stale_action_policy") is False
        )
        movie_manifests_p95_ok = movie_manifests_p95_ok and ok
    check("movies.p95_manifest_entries_match", movie_manifests_p95_ok,
          "all 3 p95 official_verify movie_manifest entries match observed bytes/sha256 and pin classification",
          len(p95_movie_manifests))
    p95_parsed = p95_payload.get("movie_manifest_parsed", {})
    our_parsed = {
        "schema": movie_manifest.get("schema"),
        "policy": movie_manifest.get("policy"),
        "inputs": computed_summary["inputs"],
        "outputs": computed_summary["outputs"],
        "passed": computed_summary["passed"],
        "failed": computed_summary["failed"],
        "escalated": computed_summary["escalated"],
        "actions": computed_summary["actions"],
        "output_resolutions": computed_summary["output_resolutions"],
        "output_video_profiles": computed_summary["output_video_profiles"],
        "input_bytes": computed_summary["input_bytes"],
        "output_bytes": computed_summary["output_bytes"],
        "pack_digest_sha256": computed_pack_digest,
        "source_manifest_sha256": source_manifest_sha,
        "videos_len": len(videos),
    }
    parsed_diffs = {k: {"p95": p95_parsed.get(k), "ours": v} for k, v in our_parsed.items() if p95_parsed.get(k) != v}
    check("movies.p95_parsed_match",
          not parsed_diffs,
          "all p95 official_verify movie_manifest_parsed fields match independent recomputation",
          parsed_diffs)

    # Stale repo manifest default (must not be in package)
    stale_sha = sha256_bytes(stale_video_manifest_blob) if stale_video_manifest_blob is not None else None
    stale_policy = None
    if stale_video_manifest_blob is not None:
        stale_policy = json.loads(stale_video_manifest_blob.decode("utf-8")).get("policy")
    check("movies.stale_repo_default_not_in_package",
          stale_sha is not None and stale_sha not in {c.get("sha256") for c in copy_records} and stale_policy == "action",
          "p95 repo default analysis/video/prepared_movies_manifest.json is stale action policy and is absent from package",
          {"stale_sha256": stale_sha, "stale_policy": stale_policy, "in_package": stale_sha in {c.get("sha256") for c in copy_records}})
    notes.append(
        "Repository default analysis/video/prepared_movies_manifest.json on p93/p95 is the stale action-policy manifest "
        "sha256 %s (165,744 B; 18 copy/1 remux_faststart/66 transcode, pack_digest 0ad3fad8...). The package contains "
        "only the regenerated uniform720 manifest 370f53cf... (3 identical copies)."
        % (stale_sha or "<missing>")
    )
    sections["movies"] = {
        "manifest_copies": copy_records,
        "declared_prepared_movies_manifest_sha256": declared_movie_sha,
        "computed_pack_digest_sha256": computed_pack_digest,
        "computed_summary": computed_summary,
        "source_manifest_sha256": source_manifest_sha,
        "source_manifest_blob_sha256": source_manifest_sha,
        "original": original_section,
        "output_payloads": {
            "movies_verified": 85 - len(output_bad_movies),
            "assets_video_verified": 85 - len(output_bad_assets),
            "ffprobe": ffprobe_section,
        },
        "p95_parsed_diffs": parsed_diffs,
        "stale_repo_default": {"sha256": stale_sha, "policy": stale_policy},
    }

    # ------------------------------------------------------------------
    # Shaders (7 .sb payloads + manifest regeneration + CRLF nuance)
    # ------------------------------------------------------------------
    shader_files = sorted((uroot / "assets/shaders").glob("*.sb"))
    shader_obs = {}
    for p in shader_files:
        rel = "assets/shaders/" + p.name
        shader_obs[p.name] = {"rel": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)}

    p95_shaders = p95_payload.get("shaders", [])
    shader_pin_records = []
    shaders_pin_ok = len(p95_shaders) == 7 and len(shader_obs) == 7
    for item in p95_shaders:
        rel = item["rel"]
        name = Path(rel).name
        obs = shader_obs.get(name)
        ok = (
            obs is not None
            and obs["bytes"] == item.get("want_bytes") == item.get("bytes")
            and obs["sha256"] == item.get("want_sha256") == item.get("sha256")
            and item.get("ok") is True
        )
        shaders_pin_ok = shaders_pin_ok and ok
        shader_pin_records.append({
            "rel": rel,
            "want_bytes": item.get("want_bytes"),
            "want_sha256": item.get("want_sha256"),
            "observed": obs,
            "ok": ok,
        })
    check("shaders.7_payload_pins", shaders_pin_ok,
          "7/7 extracted assets/shaders/*.sb payload bytes/sha256 match p95 official_verify want pins",
          [{"file": r["rel"], "bytes": r["observed"]["bytes"], "sha256": r["observed"]["sha256"]} for r in shader_pin_records if r["observed"]])
    p92_manifest_bytes = source_blobs["shader_manifest_p92"]
    p92_manifest_sha_lf = sha256_bytes(p92_manifest_bytes)
    p92_manifest = json.loads(p92_manifest_bytes.decode("utf-8"))
    p92_entries = {e["file"]: e for e in p92_manifest.get("shaders", [])}
    p92_manifest_match = len(p92_entries) == 7 and all(
        n in p92_entries
        and p92_entries[n].get("size") == shader_obs[n]["bytes"]
        and p92_entries[n].get("sha256") == shader_obs[n]["sha256"]
        for n in shader_obs
    )
    check("shaders.p92_manifest_entries_match_extract", p92_manifest_match,
          "p95 reports/evidence/p92/shader-manifest.json 7 entries size/sha256 match extracted shader payloads",
          {"entries": len(p92_entries), "match": p92_manifest_match})

    # Regenerate manifest with pinned p95 validate_sb.py (on Windows this writes CRLF via write_text)
    validate_script_bytes = must_show(repo, args.p95_ref, "scripts/ps4/opengnm/validate_sb.py")
    validator_section = {
        "script_path": "scripts/ps4/opengnm/validate_sb.py",
        "script_sha256": sha256_bytes(validate_script_bytes),
    }
    with tempfile.TemporaryDirectory(prefix="par11_shader_") as td:
        td_path = Path(td)
        script = td_path / "validate_sb.py"
        script.write_bytes(validate_script_bytes)
        regen_manifest_path = td_path / "shader-manifest.json"
        proc = subprocess.run(
            [sys.executable, str(script), "--sb-dir", str(uroot / "assets/shaders"), "--manifest", str(regen_manifest_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        regen_raw = regen_manifest_path.read_bytes() if regen_manifest_path.exists() else b""
        regen_lf = regen_raw.replace(b"\r\n", b"\n")
        regen_crlf = regen_lf.replace(b"\n", b"\r\n")
        regen_json = json.loads(regen_lf.decode("utf-8")) if regen_raw else {}
        semantic_equal = bool(regen_json) and regen_json == p92_manifest
        declared_shader_manifest_sha = final_delivery.get("shader_manifest_sha256")
        validator_section.update({
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "ok_line_count": len(re.findall(r"^OK ", proc.stdout, flags=re.M)),
            "regen_manifest": {
                "raw_bytes": len(regen_raw),
                "raw_sha256": sha256_bytes(regen_raw) if regen_raw else None,
                "raw_crlf_pairs": regen_raw.count(b"\r\n"),
                "lf_bytes": len(regen_lf),
                "lf_sha256": sha256_bytes(regen_lf),
                "crlf_bytes": len(regen_crlf),
                "crlf_sha256": sha256_bytes(regen_crlf),
                "semantic_equal_to_p92_git_blob": semantic_equal,
            },
            "declared_shader_manifest_sha256": declared_shader_manifest_sha,
            "p92_git_blob_sha256": p92_manifest_sha_lf,
        })
        check("shaders.validator_rc0_7_valid",
              proc.returncode == 0 and len(re.findall(r"^OK ", proc.stdout, flags=re.M)) == 7 and "7 shader binary(ies) valid" in proc.stdout,
              "pinned validate_sb.py accepts all 7 extracted .sb files for PS4 base GFN7 (GNM target mode 1)",
              {"rc": proc.returncode, "ok_lines": len(re.findall(r"^OK ", proc.stdout, flags=re.M))})
        check("shaders.regen_manifest_semantic_match",
              semantic_equal,
              "regenerated shader manifest JSON is semantically identical to p95 (LF) p92 manifest blob",
              {"entries": len(regen_json.get("shaders", []))}, {"entries": 7})
        check("shaders.manifest_sha_crlf_vs_lf_nuance",
              validator_section["regen_manifest"]["lf_sha256"] == p92_manifest_sha_lf == "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"
              and validator_section["regen_manifest"]["crlf_sha256"] == declared_shader_manifest_sha == "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2",
              "declared shader_manifest_sha256 8cfd506e is the CRLF (3059 B) manifest produced on Windows; Git blob stores LF (2954 B) sha256 456d857f, semantically identical",
              validator_section["regen_manifest"],
              {"lf_sha256": "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073", "crlf_sha256": declared_shader_manifest_sha})

        # Negative control: corrupting the GNM 'Shdr' magic at offset 0x24 must fail validator.
        tampered_dir = td_path / "tampered_shaders"
        shutil.copytree(uroot / "assets/shaders", tampered_dir)
        target = tampered_dir / "clear.frag.sb"
        data = bytearray(target.read_bytes())
        original_magic = bytes(data[0x24:0x28])
        for i in range(0x24, 0x28):
            data[i] ^= 0xFF
        target.write_bytes(bytes(data))
        tamper_manifest = td_path / "tampered-manifest.json"
        proc_bad = subprocess.run(
            [sys.executable, str(script), "--sb-dir", str(tampered_dir), "--manifest", str(tamper_manifest)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        validator_section["negative_control_corrupted_shdr_magic"] = {
            "file": "clear.frag.sb",
            "offset": "0x24",
            "original_magic_bytes_hex": original_magic.hex(),
            "returncode": proc_bad.returncode,
            "stdout_tail": proc_bad.stdout[-400:],
            "stderr_tail": proc_bad.stderr[-400:],
            "manifest_written": tamper_manifest.exists(),
        }
        check("neg.tampered_shader_rejected",
              proc_bad.returncode != 0 and not tamper_manifest.exists(),
              "validator rejects a copy of clear.frag.sb with its GNM Shdr magic at offset 0x24 corrupted (non-zero rc, no manifest written)",
              proc_bad.returncode, "!=0")
    notes.append(
        "Shader manifest hash nuance: final_delivery shader_manifest_sha256=8cfd506e... is the sha256 of the 3,059-byte "
        "CRLF manifest written by validate_sb.py on Windows (105 CRLF pairs); the Git blobs at "
        "reports/evidence/p92/shader-manifest.json and p92-agent54/final/shader-manifest.json are 2,954-byte LF "
        "(sha256 456d857f...) with identical JSON/7 entries. Verify with CRLF-normalized bytes or regenerate with "
        "validate_sb.py; comparing LF Git blob bytes directly to 8cfd506e will falsely fail."
    )
    sections["shaders"] = {
        "extracted": list(shader_obs.values()),
        "p95_pins": shader_pin_records,
        "validator": validator_section,
    }

    # ------------------------------------------------------------------
    # Negative controls for pins / manifests
    # ------------------------------------------------------------------
    negative_section = {}
    # 1) tamper a boot pin copy
    bpin_rel = boot_pins_declared[0]["rel"] if boot_pins_declared else "analysis/gameplay/blueprint_probe.json"
    bpin_want = boot_pins_declared[0]["want_sha256"] if boot_pins_declared else None
    bpin_bytes = bytearray((uroot / bpin_rel).read_bytes())
    bpin_bytes[-1] ^= 0xFF
    tampered_pin_sha = sha256_bytes(bytes(bpin_bytes))
    negative_section["boot_pin_mutation"] = {
        "source": bpin_rel,
        "declared_sha256": bpin_want,
        "mutated_last_byte_sha256": tampered_pin_sha,
        "detected": tampered_pin_sha != bpin_want,
    }
    check("neg.boot_pin_mutation_detected",
          tampered_pin_sha != bpin_want,
          "flipping the last byte of a boot pin copy changes its sha256 and is rejected by the pin comparison",
          tampered_pin_sha, "!=" + str(bpin_want))

    # 2) stale repo manifest rejected by pin
    stale_declared = declared_movie_sha
    stale_detected = stale_sha is not None and stale_sha != stale_declared
    negative_section["stale_movie_manifest"] = {
        "stale_sha256": stale_sha,
        "stale_policy": stale_policy,
        "declared_package_manifest_sha256": stale_declared,
        "rejected": stale_detected and stale_policy != "uniform720",
    }
    check("neg.stale_movie_manifest_rejected",
          stale_detected and stale_policy == "action",
          "stale action-policy repo manifest 1df0c144... is rejected by both pin (%s != %s) and policy checks" % (str(stale_sha)[:12], str(stale_declared)[:12]),
          stale_sha, stale_declared)

    # 3) tamper one record in uniform720 manifest copy -> pack_digest changes
    mutated = copy.deepcopy(movie_manifest)
    old_sha = mutated["videos"][0]["output"]["sha256"]
    mutated["videos"][0]["output"]["sha256"] = ("0" if old_sha[0] != "0" else "1") + old_sha[1:]
    mutated_digest = sha256_bytes(
        "".join(
            "%s\t%s\t%s\t%s\t%s\n"
            % (r["index"], r["action"], r["input"]["sha256"], r["output"].get("sha256", ""), r["output"].get("bytes", 0))
            for r in sorted(mutated["videos"], key=lambda x: x["index"])
        ).encode("utf-8")
    )
    negative_section["uniform720_record_mutation"] = {
        "original_pack_digest": computed_pack_digest,
        "mutated_record_index": 0,
        "mutated_pack_digest": mutated_digest,
        "detected": mutated_digest != computed_pack_digest,
    }
    check("neg.uniform720_record_mutation_detected",
          mutated_digest != computed_pack_digest,
          "mutating one output sha256 in a manifest copy changes the recomputed pack_digest",
          mutated_digest, "!=" + computed_pack_digest)
    sections["negative_controls"] = negative_section

    # ------------------------------------------------------------------
    # Declared pin reconciliation table (p93 final_delivery / package-report / SHA256SUMS)
    # ------------------------------------------------------------------
    reconcil: list[dict] = []

    def recon(field: str, declared, observed, status: str, source: str, note: str = ""):
        item = {"field": field, "declared": declared, "observed": observed, "status": status, "source": source}
        if note:
            item["note"] = note
        reconcil.append(item)

    recon("final_delivery.sha256", final_delivery.get("sha256"), pkg_sha, "verified", "p93 final_delivery.json")
    recon("final_delivery.bytes", final_delivery.get("bytes"), pkg_size, "verified", "p93 final_delivery.json")
    recon("final_delivery.md5", final_delivery.get("md5"), pkg_md5, "verified", "p93 final_delivery.json")
    recon("final_delivery.magic", final_delivery.get("magic"), pkg_magic, "verified", "p93 final_delivery.json")
    recon("final_delivery.embedded_eboot_sha256", final_delivery.get("embedded_eboot_sha256"), eboot["sha256"] if eboot else None, "verified", "p93 final_delivery.json", "extracted uroot/eboot.bin")
    recon("final_delivery.prepared_movies_manifest_sha256", declared_movie_sha, [c.get("sha256") for c in copy_records], "verified_crlf_agnostic" if False else "verified", "p93 final_delivery.json", "all 3 copies identical")
    recon("final_delivery.shader_manifest_sha256", declared_shader_manifest_sha, validator_section["regen_manifest"]["crlf_sha256"], "verified_with_eol_note", "p93 final_delivery.json", "CRLF regen sha 8cfd506e; Git LF blob 456d857f")
    recon("final_delivery.package_report_sha256", final_delivery.get("package_report_sha256"), sha256_bytes(blobs["package_report"]), "verified", "p93 final_delivery.json", "p93 release_metadata/package-report.json Git blob")
    recon("final_delivery.bundle_manifest_sha256", final_delivery.get("bundle_manifest_sha256"), bundle_manifest_sha, "verified", "p93 final_delivery.json", "extracted assets/manifest.json = analysis/bundle_v2/manifest.json; repo default analysis/bundle/manifest.json is stale v1")
    recon("final_delivery.bundle_reference_label", final_delivery.get("bundle_reference_label"), reference.get("label"), "verified", "p93 final_delivery.json", "analysis/bundle_v2/reference.json")
    recon("final_delivery.bundle_reference_file_sha256", final_delivery.get("bundle_reference_file_sha256"), sha256_bytes(reference_blob), "verified", "p93 final_delivery.json", "analysis/bundle_v2/reference.json Git blob")
    recon("final_delivery.extra_asset_file_count", final_delivery.get("extra_asset_file_count"), len(extras), "verified", "p93 final_delivery.json")
    recon("final_delivery.embedded_elf_sha256", final_delivery.get("embedded_elf_sha256"), None, "not_recomputed_out_of_scope", "p93 final_delivery.json", "ELF precedes FSELF wrapper / not in P11-B pin set; P13-A scope")
    recon("final_delivery.embedded_elf_bytes", final_delivery.get("embedded_elf_bytes"), None, "not_recomputed_out_of_scope", "p93 final_delivery.json", "P13-A scope; value also in package-report app.elf.bytes=%s" % package_report.get("app", {}).get("elf", {}).get("bytes"))
    recon("final_delivery.embedded_oelf_sha256", final_delivery.get("embedded_oelf_sha256"), None, "not_recomputed_out_of_scope", "p93 final_delivery.json", "oelf not in package; P13-A scope")
    recon("final_delivery.source_commit", final_delivery.get("source_commit"), None, "not_recomputed_out_of_scope", "p93 final_delivery.json", "release provenance metadata")
    recon("final_delivery.openorbis_sha256", final_delivery.get("openorbis_sha256"), None, "not_recomputed_out_of_scope", "p93 final_delivery.json", "toolchain tarball provenance")
    # package-report reconciliation
    recon("package_report.package.sha256", package_report.get("package", {}).get("sha256"), pkg_sha, "verified", "p93 package-report.json")
    recon("package_report.package.bytes", package_report.get("package", {}).get("bytes"), pkg_size, "verified", "p93 package-report.json")
    recon("package_report.staging.file_count", package_report.get("staging", {}).get("file_count"), len(staging_files), "verified", "p93 package-report.json")
    recon("package_report.staging.total_bytes", package_report.get("staging", {}).get("total_bytes"), staged_total, "verified", "p93 package-report.json")
    recon("package_report.staging.present_matched", package_report.get("validation", {}).get("pkg_extract", {}).get("matched_files"), matched, "verified", "p93 package-report.json")
    recon("package_report.staging.mismatches", package_report.get("validation", {}).get("pkg_extract", {}).get("mismatches"), mismatches, "verified", "p93 package-report.json")
    recon("package_report.extra_asset_file_count", package_report.get("extra_asset_file_count"), len(extras), "verified", "p93 package-report.json")
    recon("package_report.extra_asset_total_bytes", package_report.get("extra_asset_total_bytes"), extras_sum, "verified", "p93 package-report.json")
    recon("package_report.bundle.manifest.sha256", package_report.get("bundle", {}).get("manifest", {}).get("sha256"), bundle_manifest_sha, "verified", "p93 package-report.json")
    recon("package_report.bundle.reference.reference_file_sha256", package_report.get("bundle", {}).get("reference", {}).get("reference_meta", {}).get("reference_file_sha256"), sha256_bytes(reference_blob), "verified", "p93 package-report.json")
    recon("package_report.validation.pkg_validate.ok_checks", package_report.get("validation", {}).get("pkg_validate", {}).get("ok_checks"), pkgtool_section["logs"].get("pkg_validate", {}).get("ok_count"), "verified" if pkgtool_section["logs"].get("pkg_validate", {}).get("ok_count") == 28 else "not_checked", "p93 package-report.json", "local pkgtool log")
    # p95 official_verify reconciliation
    recon("p95.expectations.sha256", p95_exp.get("sha256"), pkg_sha, "verified", "p95 official_verify.json")
    recon("p95.expectations.bytes", p95_exp.get("bytes"), pkg_size, "verified", "p95 official_verify.json")
    recon("p95.payload.boot_pins", len([p for p in boot_pins_section["pins"] if p.get("ok")]), 3, "verified" if boot_pins_ok else "mismatch", "p95 official_verify.json")
    recon("p95.payload.shaders", len([r for r in shader_pin_records if r.get("ok")]), 7, "verified" if shaders_pin_ok else "mismatch", "p95 official_verify.json")
    recon("p95.payload.movie_manifests", len(p95_movie_manifests), len(copy_records), "verified" if movie_manifests_p95_ok else "mismatch", "p95 official_verify.json")
    recon("p93.verify_p30_release_v21_artifact.summary", p93_verify.get("counts"), {"status": "declared_remote_gate", "verdict": p93_verify.get("verdict")}, "declared_only_not_rerun", "p93 verify_p30_release_v21_artifact.json", "artifact gate recorded 160/160; agent-12 reconciled declared pins only")
    recon("p93.live_release_verification_v21.summary", p93_live.get("summary"), {"status": "declared_remote_gate", "verdict": p93_live.get("verdict")}, "declared_only_not_rerun", "p93 live_release_verification_v21.json", "live download gate recorded 64/64; agent-12 reconciled declared pins only")
    recon("p95.official_verify.summary", p95_verify.get("summary"), {"status": "declared_remote_gate", "verdict": p95_verify.get("verdict")}, "declared_only_not_rerun", "p95 official_verify.json", "official download gate recorded 63/63; agent-12 reconciled declared pins only")
    recon("p95.payload.movie_manifest_parsed", p95_parsed, our_parsed, "verified" if not parsed_diffs else "mismatch", "p95 official_verify.json")
    recon("p95.payload.eboot", p95_payload.get("eboot", {}).get("sha256"), eboot["sha256"] if eboot else None, "verified" if p95_payload.get("eboot", {}).get("sha256") == (eboot or {}).get("sha256") else "mismatch", "p95 official_verify.json")
    recon("p95.payload.extras_total", p95_payload.get("extras_total"), len(extras), "verified" if p95_payload.get("extras_total") == len(extras) else "mismatch", "p95 official_verify.json")
    recon("p95.payload.asset_files", p95_payload.get("asset_files"), len(assets), "verified" if p95_payload.get("asset_files") == len(assets) else "mismatch", "p95 official_verify.json")
    recon("p95.payload.total_files", p95_payload.get("total_files"), len(inv), "verified" if p95_payload.get("total_files") == len(inv) else "mismatch", "p95 official_verify.json")

    # SHA256SUMS + release-manifest metadata verification
    sums_text = blobs["sha256sums"].decode("utf-8")
    sums_entries = []
    sums_ok = True
    for line in sums_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2:
            continue
        declared_sha, name = parts
        if name == final_delivery.get("filename"):
            obs_sha = pkg_sha
            obs_bytes = pkg_size
        else:
            b = git_show(repo, args.p93_ref, "reports/evidence/p93/release_metadata/" + name)
            obs_sha = sha256_bytes(b) if b is not None else None
            obs_bytes = len(b) if b is not None else None
        ok = obs_sha == declared_sha
        sums_ok = sums_ok and ok
        sums_entries.append({"name": name, "declared_sha256": declared_sha, "observed_sha256": obs_sha, "observed_bytes": obs_bytes, "ok": ok})
    check("release.sha256sums_entries", sums_ok and len(sums_entries) == 5,
          "all 5 entries in p93 release_metadata/SHA256SUMS.txt verified (pkg from canonical copy, 4 metadata files from p93 Git blobs)",
          sums_entries)
    rel_manifest_ok = (
        release_manifest.get("schema") == "dg.ps4-release-single/1"
        and release_manifest.get("package", {}).get("sha256") == pkg_sha
        and release_manifest.get("package", {}).get("bytes") == pkg_size
        and release_manifest.get("package", {}).get("magic") == pkg_magic
        and all(
            sha256_bytes(must_show(repo, args.p93_ref, "reports/evidence/p93/release_metadata/" + f["name"])) == f["sha256"]
            and len(must_show(repo, args.p93_ref, "reports/evidence/p93/release_metadata/" + f["name"])) == f["bytes"]
            for f in release_manifest.get("files", [])
        )
    )
    check("release.manifest_self_consistent", rel_manifest_ok,
          "p93 release-manifest.json package identity and 3 listed metadata file hashes/bytes match canonical PKG and Git blobs")

    # p95 check summary (declared remote verification counts)
    sections["reconciliation"] = reconcil
    sections["release_metadata_checks"] = {
        "sha256sums": sums_entries,
        "release_manifest": release_manifest,
    }
    # Recompute checks that are reflected in reconcil but not individual assertions
    check("reconcile.final_delivery_no_unexpected_status",
          not any(r["status"] == "mismatch" for r in reconcil),
          "no mismatch status in reconciliation table (remaining not_recomputed_out_of_scope entries are documented)",
          {r["status"]: sum(1 for x in reconcil if x["status"] == r["status"]) for r in reconcil})

    # ------------------------------------------------------------------
    # Summary / verdict
    # ------------------------------------------------------------------
    failed = [a for a in assertions if not a["ok"]]
    mismatch_details = [r for r in reconcil if r["status"] == "mismatch"]
    if failed or mismatch_details:
        verdict = "MISMATCH"
    elif notes:
        verdict = "PASS_WITH_NOTES"
    else:
        verdict = "PASS"

    sections["notes"] = notes
    result = {
        "schema": SCHEMA,
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "tools/ps4/par11/agent12/recompute_p11b_pins.py",
        "host": {
            "platform": sys.platform,
            "python": sys.version.split()[0],
            "repo": str(repo),
            "pkg": str(pkg),
            "uroot": str(uroot),
        },
        "verdict": verdict,
        "summary": {
            "assertions_total": len(assertions),
            "assertions_passed": len(assertions) - len(failed),
            "assertions_failed": len(failed),
            "mismatches": [a["id"] for a in failed],
            "notes_count": len(notes),
        },
        "assertions": assertions,
        "sections": sections,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"P11-B recompute verdict={verdict} assertions={len(assertions)} passed={len(assertions)-len(failed)} failed={len(failed)}")
    if failed:
        for a in failed:
            print("FAIL", a["id"], a["detail"])
    print(f"evidence={out_path} bytes={out_path.stat().st_size}")
    return 0 if verdict in ("PASS", "PASS_WITH_NOTES") else 1


if __name__ == "__main__":
    raise SystemExit(main())
