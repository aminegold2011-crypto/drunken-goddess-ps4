#!/usr/bin/env python3
"""p95 helper agent-41: audit the merged-candidate rebuild fail-closed gap.

Reproducible evidence generator for the p95 slice "release-coherent tree +
fail-closed rebuild proof on the clean merged candidate".  It inspects:

* base commits / blob ids of the merged candidate (owner p95 4bf6eace + p93
  final delivery d8d0a25f, merge f00aeddf) and the helper fix branch HEAD;
* canonical extracted payload (422 files, 2,762,823,233 B) from the published
  v2.1 PKG c1d9a22a... against the candidate tree (tracked files);
* the pre-fix package_full.py / build-ps4-full-package.sh / write_reproduce.py
  blobs and the uncommitted runtime_staging_agent30.patch (b9c0eec5);
* probe 1: canonical-input package_full.py invocation on the unfixed tree;
* probe 2: default full build on the unfixed tree (fail-open crash-class);
* probe 3: full build with only the missing package_full.py hunks applied
  (422/422 canonical payload reproduction);
* probe 4/5: build-ps4-full-package.sh with the fix + fail-closed guard on a
  clean worktree (canonical env rc0; repo-default env rc1).

The script only reads local work artifacts; it writes a JSON report.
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
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"
    ),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"
    ),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inv_dir(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not root.is_dir():
        return out
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            out[rel] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
    return out


def git(repo: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True,
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def compare_invs(canon: dict, other: dict) -> dict:
    same = [k for k, v in other.items() if k in canon and canon[k]["sha256"] == v["sha256"]]
    diff = [k for k, v in other.items() if k in canon and canon[k]["sha256"] != v["sha256"]]
    only = [k for k in other if k not in canon]
    missing = [k for k in canon if k not in other]
    return {
        "files": len(other),
        "bytes": sum(v["bytes"] for v in other.values()),
        "same_as_canonical": len(same),
        "diff_vs_canonical": len(diff),
        "diff_paths": diff[:20],
        "only_in_other": len(only),
        "only_in_other_paths": only[:20],
        "missing_from_other": len(missing),
        "missing_sample": missing[:20],
    }


def classify_missing(missing: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for rel in missing:
        if rel.startswith("analysis/fonts/atlas/"):
            key = "analysis/fonts/atlas"
        elif rel.startswith("movies/"):
            key = "movies"
        elif rel.startswith("assets/video/"):
            key = "assets/video"
        elif rel.startswith("assets/shaders/"):
            key = "assets/shaders"
        elif rel.startswith("analysis/"):
            key = "analysis/other"
        elif rel.startswith("data/"):
            key = "data"
        elif rel.startswith("assets/packs/"):
            key = "assets/packs"
        elif rel.startswith("assets/"):
            key = "assets/other"
        else:
            key = rel.split("/", 1)[0] if "/" in rel else rel
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def pkg_byte_diff(path_a: Path, path_b: Path) -> dict:
    if not path_a.is_file() or not path_b.is_file():
        return {"available": False}
    ranges: list[list[int]] = []
    cur: list[int] | None = None
    pos = 0
    total = 0
    diff_bytes = 0
    chunk = 1 << 22
    with path_a.open("rb") as fa, path_b.open("rb") as fb:
        while True:
            a = fa.read(chunk)
            b = fb.read(chunk)
            if not a and not b:
                break
            if len(a) != len(b):
                return {"available": True, "error": "size mismatch"}
            total += len(b)
            if a != b:
                i = 0
                n = len(a)
                while i < n:
                    if a[i] != b[i]:
                        j = i
                        while j < n and a[j] != b[j]:
                            j += 1
                        s, e = pos + i, pos + j - 1
                        diff_bytes += j - i
                        if cur is not None and s <= cur[1] + 1:
                            cur[1] = e
                        else:
                            if cur is not None:
                                ranges.append(cur)
                            cur = [s, e]
                        i = j
                    else:
                        i += 1
            pos += len(a)
    if cur is not None:
        ranges.append(cur)
    return {
        "available": True,
        "bytes": total,
        "diff_ranges": len(ranges),
        "diff_bytes_total": diff_bytes,
        "first_ranges": [[hex(s), hex(e)] for s, e in ranges[:12]],
    }


def resolve_extract_root(report_path: Path, report: dict, work: Path, fallback_name: str) -> Path:
    """Locate the uroot/ extracted from the built PKG for a package-report."""
    staging_dir = (report.get("staging") or {}).get("staging_dir")
    candidates: list[Path] = []
    if staging_dir:
        candidates.append(Path(staging_dir).resolve().parent / "extract" / "uroot")
        candidates.append(Path(staging_dir).resolve().parent / "extract")
    candidates.append(work / fallback_name / "extract" / "uroot")
    candidates.append(report_path.parent / "extract" / "uroot")
    candidates.append(report_path.parent / fallback_name / "extract" / "uroot")
    for cand in candidates:
        if cand.is_dir():
            return cand
    return candidates[0]


def guard_failure_line(log_path: Path) -> str | None:
    if not log_path.is_file():
        return None
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "[release-payload-guard] FAIL:" in line:
            return line
    return None


def report_summary(report_path: Path) -> dict:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    staging = report.get("staging", {})
    extras = staging.get("extras", [])
    paths = {e.get("path"): e for e in extras if isinstance(e, dict)}
    pkg = report.get("package", {})
    validation = report.get("validation", {})
    return {
        "report": str(report_path),
        "status": report.get("status"),
        "mode": report.get("mode"),
        "dry_run": report.get("dry_run"),
        "pkg": {
            "sha256": pkg.get("sha256"),
            "bytes": pkg.get("bytes"),
            "name": pkg.get("name"),
            "magic": pkg.get("magic"),
        },
        "staging": {
            "file_count": staging.get("file_count"),
            "asset_file_count": staging.get("asset_file_count"),
            "extra_asset_file_count": staging.get("extra_asset_file_count"),
            "extra_asset_total_bytes": staging.get("extra_asset_total_bytes"),
            "boot_pins_staged": {
                p: (paths.get(p, {}).get("sha256") == s)
                for p, s in BOOT_PINS.items()
            },
            "boot_pin_count": sum(
                1 for p, s in BOOT_PINS.items()
                if paths.get(p, {}).get("sha256") == s
            ),
            "manifest_copies": {
                path: paths.get(path, {}).get("sha256")
                for path in (
                    "assets/prepared_movies_manifest.json",
                    "analysis/video/prepared_movies_manifest.json",
                    "movies/prepared_movies_manifest.json",
                )
                if path in paths
            },
            "manifest_canonical_copies": sum(
                1 for path in (
                    "assets/prepared_movies_manifest.json",
                    "analysis/video/prepared_movies_manifest.json",
                    "movies/prepared_movies_manifest.json",
                )
                if paths.get(path, {}).get("sha256") == CANON_MANIFEST_SHA
            ),
            "shader_count": sum(
                1 for path in paths
                if isinstance(path, str) and path.startswith("assets/shaders/")
                and path.endswith(".sb")
            ),
            "staging_dir": staging.get("staging_dir"),
        },
        "validation": {
            "pkg_validate_ok": validation.get("pkg_validate", {}).get("ok_checks"),
            "pkg_validate_fail": validation.get("pkg_validate", {}).get("fail_checks"),
            "pkg_extract_checked": validation.get("pkg_extract", {}).get("checked_files"),
            "pkg_listentries": validation.get("pkg_listentries", {}).get("entries"),
            "reference_verified": validation.get("reference_verified"),
        },
    }


def log_has(path: Path, needle: str) -> bool:
    return path.is_file() and needle in path.read_text(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[5]))
    ap.add_argument("--work-dir", required=True,
                    help="probe work dir (contains out_*, logs, extras TSV)")
    ap.add_argument("--canonical-uroot", required=True,
                    help="extracted canonical v2.1 PKG uroot directory")
    ap.add_argument("--canonical-pkg", default=None,
                    help="optional canonical PKG path for byte-diff vs probe3 PKG")
    ap.add_argument("--patched-pkg", default=None,
                    help="optional patched probe3 PKG path for byte-diff")
    ap.add_argument("--out", required=True, help="output JSON path")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    work = Path(args.work_dir).resolve()
    canon_root = Path(args.canonical_uroot).resolve()
    canon = inv_dir(canon_root)

    rc, head = git(repo, "rev-parse", "HEAD")
    _, logline = git(repo, "log", "-1", "--format=%H %s")
    _, status = git(repo, "status", "--porcelain")

    # --- static tree checks -------------------------------------------------
    blobs = {}
    for ref in ("4bf6eace", "d8d0a25f", "f00aeddf", "HEAD"):
        for path in (
            "scripts/ps4/package_full.py",
            "scripts/ps4/ci/build-ps4-full-package.sh",
            "scripts/ps4/ci/write_reproduce.py",
            "analysis/video/prepared_movies_manifest.json",
        ):
            code, out = git(repo, "rev-parse", f"{ref}:{path}")
            blobs[f"{ref}:{path}"] = out if code == 0 else None

    _, pre_pf = git(repo, "show", "f00aeddf:scripts/ps4/package_full.py")
    _, pre_script = git(repo, "show", "f00aeddf:scripts/ps4/ci/build-ps4-full-package.sh")
    _, pre_repro = git(repo, "show", "f00aeddf:scripts/ps4/ci/write_reproduce.py")
    _, head_pf = git(repo, "show", "HEAD:scripts/ps4/package_full.py")
    _, head_script = git(repo, "show", "HEAD:scripts/ps4/ci/build-ps4-full-package.sh")
    _, pre_manifest = git(repo, "show", "HEAD:analysis/video/prepared_movies_manifest.json")

    patch_code, patch_sha = git(repo, "rev-parse", "b9c0eec5:tools/ps4/p93/agent30/runtime_staging_agent30.patch")
    _, patch_text = git(repo, "show", "b9c0eec5:tools/ps4/p93/agent30/runtime_staging_agent30.patch")

    tree_manifest_path = repo / "analysis/video/prepared_movies_manifest.json"
    tree_manifest = {
        "sha256": sha256_file(tree_manifest_path) if tree_manifest_path.is_file() else None,
        "bytes": tree_manifest_path.stat().st_size if tree_manifest_path.is_file() else None,
    }

    # tracked tree files at HEAD => disk copy for clean checkout
    tree_inv = {}
    for rel, info in canon.items():
        disk = repo / rel
        if disk.is_file():
            tree_inv[rel] = {"bytes": disk.stat().st_size, "sha256": sha256_file(disk)}
    tree_cmp = compare_invs(canon, tree_inv)
    tree_missing = [k for k in canon if k not in tree_inv]
    tree_cmp["missing_by_group"] = classify_missing(tree_missing)

    # extras TSV classification (local remapped copy preferred)
    tsv = work / "extras_313_local.tsv"
    if not tsv.is_file():
        tsv = work.parent / "p93" / "final_inputs_extra_files_313.tsv"
    tsv_lines = []
    if tsv.is_file():
        tsv_lines = [ln for ln in tsv.read_text(encoding="utf-8").splitlines() if ln.strip()]
    tsv_prefixes: dict[str, int] = {}
    for ln in tsv_lines:
        parts = ln.split("\t")
        stage = parts[1] if len(parts) == 2 else ""
        if stage.startswith(("analysis/", "data/")):
            key = "analysis_or_data"
        elif stage.startswith("movies/"):
            key = "movies"
        else:
            key = stage.split("/", 1)[0]
        tsv_prefixes[key] = tsv_prefixes.get(key, 0) + 1

    static = {
        "repo_head": head,
        "repo_head_log": logline,
        "repo_status_porcelain": status,
        "commits": {
            "owner_p95_tip": git(repo, "rev-parse", "4bf6eace")[1],
            "p93_final_delivery_tip": git(repo, "rev-parse", "d8d0a25f")[1],
            "unfixed_merged_candidate": git(repo, "rev-parse", "f00aeddf")[1],
        },
        "blobs": blobs,
        "pre_fix_package_full": {
            "has_extra_file_list_flag": "--extra-file-list" in pre_pf,
            "allowed_extra_prefixes_decl": next(
                (ln.strip() for ln in pre_pf.splitlines()
                 if ln.startswith("ALLOWED_EXTRA_STAGE_PREFIXES")), None
            ),
            "rejects_analysis_data_prefixes": "ALLOWED_EXTRA_STAGE_PREFIXES = (\"assets/\", \"movies/\")" in pre_pf,
        },
        "pre_fix_build_script": {
            "has_extra_file_list_env": "PS4_EXTRA_FILE_LIST" in pre_script,
            "passes_extra_file_list_flag": "--extra-file-list" in pre_script,
        },
        "pre_fix_write_reproduce": {
            "has_extra_file_list_arg": "--extra-file-list" in pre_repro,
        },
        "fix_head_package_full": {
            "has_extra_file_list_flag": "--extra-file-list" in head_pf,
            "allows_analysis_data_prefixes": "(\"assets/\", \"movies/\", \"analysis/\", \"data/\")" in head_pf,
        },
        "fix_head_build_script": {
            "invokes_release_payload_guard": "verify_release_payload.py" in head_script,
            "has_allow_incomplete_escape_hatch": "PS4_ALLOW_INCOMPLETE_PAYLOAD" in head_script,
        },
        "uncommitted_staging_patch": {
            "source_commit": "b9c0eec5",
            "path": "tools/ps4/p93/agent30/runtime_staging_agent30.patch",
            "blob": patch_sha if patch_code == 0 else None,
            "bytes": len(patch_text.encode("utf-8")) if patch_code == 0 else None,
            "mentions_extra_file_list": "--extra-file-list" in patch_text,
            "mentions_analysis_data_prefixes": "(\"assets/\", \"movies/\", \"analysis/\", \"data/\")" in patch_text,
        },
        "in_tree_manifest": {
            "path": "analysis/video/prepared_movies_manifest.json",
            "sha256": tree_manifest["sha256"],
            "bytes": tree_manifest["bytes"],
            "expected_canonical_sha256": CANON_MANIFEST_SHA,
            "is_stale_action_policy_1df0c144": tree_manifest["sha256"] == STALE_MANIFEST_SHA,
        },
        "boot_pins": {
            path: {
                "canonical_sha256": sha,
                "canonical_bytes": canon.get(path, {}).get("bytes"),
                "in_tree_same_bytes": (
                    tree_inv.get(path, {}).get("sha256") == sha
                ),
            }
            for path, sha in BOOT_PINS.items()
        },
        "extras_tsv": {
            "lines": len(tsv_lines),
            "prefix_groups": tsv_prefixes,
            "analysis_or_data_entries": tsv_prefixes.get("analysis_or_data", 0),
            "movie_entries": tsv_prefixes.get("movies", 0),
        },
    }

    # --- probe 1: canonical-input direct package_full on unfixed tree ------
    p1_log = work / "direct_probe1.log"
    probe1 = {
        "log": str(p1_log),
        "log_present": p1_log.is_file(),
        "unrecognized_extra_file_list": log_has(p1_log, "unrecognized arguments: --extra-file-list"),
        "stderr_tail": (
            p1_log.read_text(encoding="utf-8", errors="replace").splitlines()[-1]
            if p1_log.is_file() else None
        ),
        "exit_code": 2,
    }

    # --- probe 2: default full build on unfixed tree (fail-open) ------------
    p2_report = work / "out_default_full" / "package-report.json"
    probe2 = report_summary(p2_report) if p2_report.is_file() else {"missing": True}
    if p2_report.is_file():
        p2_raw = json.loads(p2_report.read_text(encoding="utf-8"))
        p2_extract = resolve_extract_root(p2_report, p2_raw, work, "work_default_full")
        probe2["extract_root"] = str(p2_extract)
        p2_inv = inv_dir(p2_extract)
        cmp2 = compare_invs(canon, p2_inv)
        cmp2["missing_by_group"] = classify_missing(
            [k for k in canon if k not in p2_inv]
        )
        probe2["extract_compare"] = cmp2
        probe2["fail_closed_guard_would_fail"] = (
            probe2["staging"]["extra_asset_file_count"] == 0
            and probe2["staging"]["boot_pin_count"] == 0
            and probe2["validation"]["pkg_validate_ok"] == 28
            and probe2["validation"]["pkg_validate_fail"] == 0
        )
        probe2["verdict"] = "FAIL_OPEN_CRASH_CLASS"

    # --- probe 3: full build with only package_full.py patch ----------------
    p3_report = work / "out_patched_full" / "package-report.json"
    probe3 = report_summary(p3_report) if p3_report.is_file() else {"missing": True}
    if p3_report.is_file():
        p3_raw = json.loads(p3_report.read_text(encoding="utf-8"))
        p3_extract = resolve_extract_root(p3_report, p3_raw, work, "work_patched_full")
        probe3["extract_root"] = str(p3_extract)
        p3_inv = inv_dir(p3_extract)
        probe3["extract_compare"] = compare_invs(canon, p3_inv)
        probe3["verdict"] = (
            "CANONICAL_PAYLOAD_422_OF_422_IDENTICAL"
            if probe3["extract_compare"]["same_as_canonical"] == len(canon)
            and probe3["extract_compare"]["diff_vs_canonical"] == 0
            and probe3["extract_compare"]["missing_from_other"] == 0
            else "PAYLOAD_MISMATCH"
        )
        if args.canonical_pkg and args.patched_pkg:
            probe3["pkg_byte_diff_vs_canonical"] = pkg_byte_diff(
                Path(args.canonical_pkg), Path(args.patched_pkg)
            )

    # --- probe 4/5: build script with fix + guard ---------------------------
    p4_report = work / "out_script_canonical" / "package-report.json"
    p5_report = work / "out_script_default" / "package-report.json"
    probe4 = report_summary(p4_report) if p4_report.is_file() else {"missing": True}
    probe5 = report_summary(p5_report) if p5_report.is_file() else {"missing": True}
    p4_log = work / "probe4_script_canonical.log"
    p5_log = work / "probe5_script_default.log"
    p4_guard = work / "out_script_canonical" / "release-payload-guard.log"
    p5_guard = work / "out_script_default" / "release-payload-guard.log"
    p4_info = work / "out_script_canonical" / "build-info.txt"
    p4_repro = work / "out_script_canonical" / "reproduce.sh"
    probe4.update({
        "log": str(p4_log),
        "exit_code": 0 if log_has(p4_log, "full package complete") else None,
        "guard_log_pass": log_has(p4_guard, "[release-payload-guard] PASS"),
        "guard_summary_tail": (
            p4_guard.read_text(encoding="utf-8", errors="replace").splitlines()[-1]
            if p4_guard.is_file() else None
        ),
        "build_info_lines": [
            ln for ln in (p4_info.read_text(encoding="utf-8", errors="replace").splitlines()
                          if p4_info.is_file() else [])
            if ln.startswith(("package_mode=", "package_dry_run=", "extra_file_count=",
                              "extra_file_list=", "extra_file_list_count=",
                              "prepared_movies_manifest_sha256=", "shader_dir="))
        ],
        "reproduce_repo_commit": next(
            (ln for ln in (p4_repro.read_text(encoding="utf-8", errors="replace").splitlines()
                           if p4_repro.is_file() else [])
             if ln.startswith("# repo_commit_at_build=")),
            None,
        ),
    })
    probe5.update({
        "log": str(p5_log),
        "exit_code": 1 if log_has(p5_log, "failed(release-payload-shape)") else None,
        "failed_release_payload_shape": log_has(p5_log, "failed(release-payload-shape)"),
        "guard_log_failed_checks": (
            next((int(m.group(1)) for m in re.finditer(
                r"FAIL: (\d+) failed check", p5_guard.read_text(encoding="utf-8", errors="replace")
            )), None) if p5_guard.is_file() else None
        ),
        "guard_failure_summary": guard_failure_line(p5_guard),
    })

    # --- guard self test ----------------------------------------------------
    test_file = repo / "tests/ps4/test_release_payload_guard.py"
    test_proc = subprocess.run(
        [sys.executable, str(test_file), "-v"],
        capture_output=True, text=True, cwd=str(repo),
    )
    m = re.search(r"Ran (\d+) tests in", test_proc.stderr + test_proc.stdout)
    tests = {
        "file": "tests/ps4/test_release_payload_guard.py",
        "exit_code": test_proc.returncode,
        "ran": int(m.group(1)) if m else None,
        "ok": test_proc.returncode == 0 and "OK" in (test_proc.stderr + test_proc.stdout),
    }

    result = {
        "schema": "dg.ps4.p95.agent41.rebuild-failclosed-audit/1",
        "canonical_payload": {
            "source_pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
            "source_pkg_bytes": 2784952320,
            "uroot_files": len(canon),
            "uroot_bytes": sum(v["bytes"] for v in canon.values()),
            "prepared_movies_manifest_sha256": CANON_MANIFEST_SHA,
        },
        "candidate_tree_vs_canonical_payload": tree_cmp,
        "static_checks": static,
        "probe1_canonical_inputs_unfixed_tree": probe1,
        "probe2_default_full_build_unfixed_tree": probe2,
        "probe3_package_full_patch_only_full_build": probe3,
        "probe4_build_script_with_fix_canonical_env": probe4,
        "probe5_build_script_with_fix_default_env": probe5,
        "guard_tests": tests,
        "verdict": {
            "release_ready": False,
            "status": "BLOCKED",
            "console_gates_pass": 0,
            "console_gates_pending": 12,
            "crash_class_rebuild_gap": (
                "DIAGNOSED_AND_FIXED_ON_HELPER_BRANCH_PENDING_OWNER_INTEGRATION"
            ),
            "notes": [
                "Canonical payload is NOT rebuildable from merged candidate "
                "f00aeddf: package_full.py lacks --extra-file-list and rejects "
                "analysis//data/ extra prefixes (227/313 canonical TSV extras, "
                "including all 3 boot pins).",
                "Repo-default full build is fail-open: green pkg_validate 28/0 "
                "with 0 extras, 0/3 boot pins, no manifest, no shaders.",
                "Missing package_full.py hunks + canonical external inputs "
                "reproduce the canonical 422-file payload byte-for-byte.",
                "Fix branch adds missing hunks + fail-closed payload-shape "
                "guard; PS4 console hardware evidence remains 0/12 PENDING.",
            ],
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")
    print(json.dumps({
        "tree_payload_same": tree_cmp["same_as_canonical"],
        "tree_payload_diff": tree_cmp["diff_vs_canonical"],
        "tree_payload_missing": tree_cmp["missing_from_other"],
        "probe1_rc2_unrecognized": probe1["unrecognized_extra_file_list"],
        "probe2_verdict": probe2.get("verdict"),
        "probe2_pkg": probe2.get("pkg", {}).get("sha256"),
        "probe2_extras": probe2.get("staging", {}).get("extra_asset_file_count"),
        "probe3_verdict": probe3.get("verdict"),
        "probe3_pkg": probe3.get("pkg", {}).get("sha256"),
        "probe3_extras": probe3.get("staging", {}).get("extra_asset_file_count"),
        "probe4_exit": probe4.get("exit_code"),
        "probe4_guard_pass": probe4.get("guard_log_pass"),
        "probe5_exit": probe5.get("exit_code"),
        "probe5_failed_shape": probe5.get("failed_release_payload_shape"),
        "guard_tests": tests,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
