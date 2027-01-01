#!/usr/bin/env python3
"""p95 helper (agent-40): independent fail-closed audit of the published v2.1
final artifact evidence on the merged release-gate candidate tree.

Purpose
-------
The p85-era evidence bundle and the refresh tool
(``tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py``) record
``release_artifacts``/``p30_release`` as BLOCKED with the blocker
"no published v2.1 PKG/bundle with final candidate runtime was independently
re-verified".  That statement was true before 2027-01-01T00:44Z, but the
canonical single-file package ``c1d9a22a...`` was published on the official
gofile link ``https://gofile.io/d/mIkbc6ge`` and recorded on tag
``ps4-fake-pkg-v2.1``.  This script independently verifies, on the merged
candidate tree, that:

* the candidate tree contains tag ``ps4-fake-pkg-v2.1`` (and records the
  tag/commit/head topology);
* the p93 release evidence files on the tree parse and agree with each other
  (final_delivery.json, release-manifest.json, SHA256SUMS.txt,
  package-report.json, verify_p30_release_v21_artifact.json, build-info.txt,
  reproduce.sh) and that every metadata file hash matches its bytes;
* a local copy of the published single-file release directory (the PKG plus
  the five release-metadata files) matches the canonical SHA-256/byte size and
  that the candidate tree's own ``verify_p30_release.py`` passes its fresh
  single-file release verification against the candidate ``analysis/bundle_v2``
  reference;
* the release ELF/eboot copies (when ``--elf-dir`` is given) match the recorded
  embedded hashes and contain no host path-conversion token
  ``C:/Program Files/Git`` and no ``C:/`` token in the ELF, while retaining the
  ``/app0/assets/shaders`` literal.

This script does NOT re-download from gofile; it audits the local published
release directory that a caller already fetched and verified.  It never claims
PS4 console evidence: all 12 hardware gates remain PENDING separately.

Exit codes: 0 = every check passed; 1 = one or more checks failed; 2 = tool
usage / missing input precondition.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

CANONICAL_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANONICAL_BYTES = 2784952320
CANONICAL_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
CANONICAL_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
CANONICAL_EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CANONICAL_OELF_SHA256 = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
CANONICAL_TAG = "ps4-fake-pkg-v2.1"
CANONICAL_TAG_COMMIT = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
CANONICAL_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
CANONICAL_MOVIES_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_METADATA_FILES = [
    "release-manifest.json",
    "SHA256SUMS.txt",
    "package-report.json",
    "build-info.txt",
    "reproduce.sh",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def git(root: Path, *args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", timeout=120,
    )
    return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, cid: str, ok: bool, detail: str) -> bool:
        self.checks.append({"id": cid, "ok": bool(ok), "detail": str(detail)[:600]})
        return bool(ok)

    @property
    def failed(self) -> list[dict]:
        return [c for c in self.checks if not c["ok"]]


def verify_sums_file(text: str, directory: Path) -> tuple[int, list[str], list[str]]:
    checked = 0
    names: list[str] = []
    errors: list[str] = []
    pattern = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = pattern.match(line)
        if not m:
            errors.append(f"unparsed SHA256SUMS line: {line[:80]}")
            continue
        digest, name = m.group(1).lower(), m.group(2).strip()
        names.append(name)
        p = directory / name
        if not p.is_file():
            errors.append(f"SHA256SUMS entry missing file: {name}")
            continue
        actual = sha256_file(p)
        if actual != digest:
            errors.append(f"SHA256SUMS mismatch {name}: file={actual} listed={digest}")
            continue
        checked += 1
    return checked, names, errors


def scan_tokens(data: bytes) -> dict:
    return {
        "program_files_git": data.count(b"C:/Program Files/Git"),
        "drive_c": data.count(b"C:/"),
        "app0_shaders": data.count(b"/app0/assets/shaders"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate-wt", required=True,
                    help="clean or refreshed merged candidate worktree (contains tag ps4-fake-pkg-v2.1)")
    ap.add_argument("--release-dir", required=True,
                    help="local copy of the published single-file release directory (PKG + 5 metadata files)")
    ap.add_argument("--elf-dir", default="",
                    help="optional directory containing drunken_goddess.elf / .eboot.bin / .oelf")
    ap.add_argument("--reference-dir", default="",
                    help="bundle_v2 reference dir (default: <candidate-wt>/analysis/bundle_v2)")
    ap.add_argument("--json-out", default="", help="write evidence JSON here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    wt = Path(args.candidate_wt).resolve()
    release_dir = Path(args.release_dir).resolve()
    if not wt.is_dir():
        print(f"ERROR: candidate worktree not found: {wt}", file=sys.stderr)
        return 2
    if not release_dir.is_dir():
        print(f"ERROR: release dir not found: {release_dir}", file=sys.stderr)
        return 2
    reference_dir = Path(args.reference_dir).resolve() if args.reference_dir else (wt / "analysis/bundle_v2")
    elf_dir = Path(args.elf_dir).resolve() if args.elf_dir else None

    a = Audit()

    # --- A. candidate tree topology
    rc, head, _ = git(wt, "rev-parse", "HEAD")
    _, branch, _ = git(wt, "rev-parse", "--abbrev-ref", "HEAD")
    _, status, _ = git(wt, "status", "--porcelain")
    rc_tag, tag_commit, _ = git(wt, "rev-list", "-n", "1", CANONICAL_TAG)
    rc_anc, _, _ = git(wt, "merge-base", "--is-ancestor", tag_commit or CANONICAL_TAG, "HEAD")
    rc_src, _, _ = git(wt, "cat-file", "-e", f"{CANONICAL_SOURCE_COMMIT}^{{commit}}")
    status_lines = status.splitlines()
    tracked_dirty = [ln for ln in status_lines if not ln.startswith("??")]
    untracked = [ln[3:] for ln in status_lines if ln.startswith("??")]
    untracked_evidence_only = all(
        p.startswith("analysis/release_gate/final") for p in untracked
    ) if untracked else True
    a.add("candidate.head_present", rc == 0 and bool(head), f"head={head} branch={branch}")
    a.add("candidate.no_tracked_modifications", not tracked_dirty,
          "no tracked source modifications" if not tracked_dirty
          else f"tracked dirty: {tracked_dirty[:5]}")
    a.add("candidate.untracked_only_evidence_bundle",
          untracked_evidence_only,
          f"untracked={untracked[:5]}" if untracked else "clean")
    a.add("tag.ps4_fake_pkg_v2_1_present", rc_tag == 0 and tag_commit == CANONICAL_TAG_COMMIT,
          f"tag_commit={tag_commit} expected={CANONICAL_TAG_COMMIT}")
    a.add("tag.is_ancestor_of_candidate_head", rc_anc == 0,
          f"merge-base --is-ancestor {tag_commit} HEAD rc={rc_anc}")
    a.add("source_commit_present_in_repo", rc_src == 0,
          f"source_commit={CANONICAL_SOURCE_COMMIT} rc={rc_src}")

    # --- B. p93 tree evidence files
    ev_root = wt / "reports/evidence/p93"
    p_delivery = ev_root / "final_delivery.json"
    p_verify_rec = ev_root / "verify_p30_release_v21_artifact.json"
    p_live_rec = ev_root / "live_release_verification_v21.json"
    meta_dir = ev_root / "release_metadata"
    p_task_p93 = wt / "reports/tasks/p93.md"

    evidence_hashes = {}
    for label, p in (("final_delivery.json", p_delivery),
                     ("verify_p30_release_v21_artifact.json", p_verify_rec),
                     ("live_release_verification_v21.json", p_live_rec),
                     ("reports/tasks/p93.md", p_task_p93)):
        exists = p.is_file()
        a.add(f"tree.file.{label}", exists, f"exists={exists} bytes={p.stat().st_size if exists else 0}")
        if exists:
            evidence_hashes[label] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}

    delivery = load_json(p_delivery) if p_delivery.is_file() else None
    if not isinstance(delivery, dict):
        delivery = {}
    a.add("delivery.schema", delivery.get("schema") == "dgps4.p93.final-delivery/1",
          f"schema={delivery.get('schema')}")
    a.add("delivery.sha256_canonical", delivery.get("sha256") == CANONICAL_SHA256,
          f"sha256={delivery.get('sha256')}")
    a.add("delivery.bytes_canonical", delivery.get("bytes") == CANONICAL_BYTES,
          f"bytes={delivery.get('bytes')}")
    a.add("delivery.md5_canonical", delivery.get("md5") == CANONICAL_MD5,
          f"md5={delivery.get('md5')}")
    a.add("delivery.magic", str(delivery.get("magic", "")).lower() == "7f434e54",
          f"magic={delivery.get('magic')}")
    a.add("delivery.single_file_release_tag",
          delivery.get("single_file") is True and delivery.get("release_tag") == CANONICAL_TAG,
          f"single_file={delivery.get('single_file')} release_tag={delivery.get('release_tag')}")
    a.add("delivery.embedded_elf",
          delivery.get("embedded_elf_sha256") == CANONICAL_ELF_SHA256
          and delivery.get("embedded_elf_bytes") == CANONICAL_ELF_BYTES,
          f"elf={delivery.get('embedded_elf_sha256')} bytes={delivery.get('embedded_elf_bytes')}")
    a.add("delivery.embedded_eboot", delivery.get("embedded_eboot_sha256") == CANONICAL_EBOOT_SHA256,
          f"eboot={delivery.get('embedded_eboot_sha256')}")
    a.add("delivery.prepared_movies_manifest",
          delivery.get("prepared_movies_manifest_sha256") == CANONICAL_MOVIES_MANIFEST_SHA256,
          f"manifest={delivery.get('prepared_movies_manifest_sha256')}")
    a.add("delivery.source_commit", delivery.get("source_commit") == CANONICAL_SOURCE_COMMIT,
          f"source_commit={delivery.get('source_commit')}")
    a.add("delivery.official_link",
          "gofile.io/d/mIkbc6ge" in str(delivery.get("downloadPage") or ""),
          f"downloadPage={delivery.get('downloadPage')}")

    # release metadata files present in tree and consistent with manifest
    manifest_tree = load_json(meta_dir / "release-manifest.json") if meta_dir.is_dir() else None
    if not isinstance(manifest_tree, dict):
        manifest_tree = {}
    pkg_meta = manifest_tree.get("package") if isinstance(manifest_tree.get("package"), dict) else {}
    a.add("manifest.schema_single", manifest_tree.get("schema") == "dg.ps4-release-single/1",
          f"schema={manifest_tree.get('schema')}")
    a.add("manifest.package_canonical",
          pkg_meta.get("sha256") == CANONICAL_SHA256 and pkg_meta.get("bytes") == CANONICAL_BYTES
          and pkg_meta.get("magic") == "7f434e54"
          and pkg_meta.get("name") == "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
          f"package={json.dumps(pkg_meta, sort_keys=True)}")
    a.add("manifest.agrees_with_final_delivery",
          pkg_meta.get("sha256") == delivery.get("sha256")
          and pkg_meta.get("bytes") == delivery.get("bytes"),
          "package sha256/bytes equal final_delivery.json")

    listed = manifest_tree.get("files") if isinstance(manifest_tree.get("files"), list) else []
    listed_names = sorted(f.get("name") for f in listed if isinstance(f, dict))
    a.add("manifest.files_cover_metadata",
          listed_names == sorted(["package-report.json", "build-info.txt", "reproduce.sh"]),
          f"manifest.files={listed_names}")
    for f in listed:
        if not isinstance(f, dict):
            continue
        name = str(f.get("name"))
        p = meta_dir / name
        ok = p.is_file() and p.stat().st_size == f.get("bytes") and sha256_file(p) == f.get("sha256")
        a.add(f"manifest.file_hash.{name}", ok,
              f"bytes={f.get('bytes')} sha256={f.get('sha256')} exists={p.is_file()}")

    p_sums = meta_dir / "SHA256SUMS.txt"
    if p_sums.is_file():
        # SHA256SUMS.txt covers the package + the metadata files it lists (not
        # itself) and lives with the full release directory; verify every listed
        # file against release_dir.
        checked, sum_names, errors = verify_sums_file(
            p_sums.read_text(encoding="utf-8", errors="replace"), release_dir)
        expected_sums_names = sorted([
            pkg_meta.get("name") or "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
            "package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json",
        ])
        a.add("sha256sums.entries_verified",
              checked == len(expected_sums_names) and sorted(sum_names) == expected_sums_names and not errors,
              f"verified={checked}/{len(expected_sums_names)} names={sorted(sum_names)} errors={errors[:4]}")
        text_sums = p_sums.read_text(encoding="utf-8", errors="replace")
        a.add("sha256sums.lists_package_sha",
              f"{CANONICAL_SHA256}  IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg" in text_sums,
              "canonical package sha256 line present")
    else:
        a.add("sha256sums.present", False, "reports/evidence/p93/release_metadata/SHA256SUMS.txt missing")

    report_tree = load_json(meta_dir / "package-report.json") if meta_dir.is_dir() else None
    if not isinstance(report_tree, dict):
        report_tree = {}
    rpkg = report_tree.get("package") if isinstance(report_tree.get("package"), dict) else {}
    validation = report_tree.get("validation") if isinstance(report_tree.get("validation"), dict) else {}
    budget = validation.get("budget") if isinstance(validation.get("budget"), dict) else {}
    a.add("package_report.mode_full_status_ok",
          report_tree.get("schema") == "dg.ps4-package-report/1"
          and report_tree.get("mode") == "full" and report_tree.get("status") == "ok"
          and report_tree.get("dry_run") is False,
          f"schema={report_tree.get('schema')} mode={report_tree.get('mode')} "
          f"status={report_tree.get('status')} dry_run={report_tree.get('dry_run')}")
    a.add("package_report.package_canonical",
          rpkg.get("sha256") == CANONICAL_SHA256 and rpkg.get("bytes") == CANONICAL_BYTES,
          f"sha256={rpkg.get('sha256')} bytes={rpkg.get('bytes')}")
    a.add("package_report.budget_compliant", budget.get("compliant") is True,
          f"budget={json.dumps(budget, sort_keys=True)[:300]}")

    recorded_verify = load_json(p_verify_rec) if p_verify_rec.is_file() else None
    if not isinstance(recorded_verify, dict):
        recorded_verify = {}
    rec_counts = recorded_verify.get("counts") if isinstance(recorded_verify.get("counts"), dict) else {}
    rec_expected = recorded_verify.get("expected") if isinstance(recorded_verify.get("expected"), dict) else {}
    a.add("tree_verify.recorded_pass",
          recorded_verify.get("ok") is True and recorded_verify.get("verdict") == "PASS"
          and rec_counts.get("failed") == 0
          and isinstance(rec_counts.get("passed"), int) and rec_counts.get("passed", 0) >= 148
          and rec_counts.get("passed") == rec_counts.get("total")
          and recorded_verify.get("mode") == "release"
          and str(recorded_verify.get("release_layout", "")).lower() in ("single-file", "single_file", ""),
          f"ok={recorded_verify.get('ok')} verdict={recorded_verify.get('verdict')} "
          f"counts={rec_counts} layout={recorded_verify.get('release_layout')}")
    a.add("tree_verify.expected_matches_canonical",
          rec_expected.get("sha256") == CANONICAL_SHA256 and rec_expected.get("bytes") == CANONICAL_BYTES,
          f"expected.sha256={rec_expected.get('sha256')} expected.bytes={rec_expected.get('bytes')}")

    # --- C. local release dir matches tree metadata and canonical package
    for name in EXPECTED_METADATA_FILES:
        tp = meta_dir / name
        rp = release_dir / name
        ok = tp.is_file() and rp.is_file() and tp.read_bytes() == rp.read_bytes()
        a.add(f"release_dir.metadata_identical.{name}", ok,
              f"tree_exists={tp.is_file()} release_exists={rp.is_file()}")
    pkg_name = pkg_meta.get("name") or "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
    pkg_path = release_dir / pkg_name
    pkg_exists = pkg_path.is_file()
    a.add("release_dir.pkg_present", pkg_exists,
          f"path_name={pkg_name} bytes={pkg_path.stat().st_size if pkg_exists else 0}")
    pkg_sha = None
    if pkg_exists:
        a.add("release_dir.pkg_bytes_canonical", pkg_path.stat().st_size == CANONICAL_BYTES,
              f"bytes={pkg_path.stat().st_size}")
        with pkg_path.open("rb") as fh:
            magic = fh.read(4).hex()
        a.add("release_dir.pkg_magic", magic == "7f434e54", f"magic={magic}")
        pkg_sha = sha256_file(pkg_path)
        a.add("release_dir.pkg_sha256_canonical", pkg_sha == CANONICAL_SHA256, f"sha256={pkg_sha}")
        md5 = hashlib.md5()
        with pkg_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                md5.update(chunk)
        a.add("release_dir.pkg_md5_canonical", md5.hexdigest() == CANONICAL_MD5,
              f"md5={md5.hexdigest()}")

    # fresh verify_p30_release.py run from the candidate tree
    verifier = wt / "tools/ps4/release_gate/verify_p30_release.py"
    fresh_verify: dict = {"ran": False}
    if pkg_exists and verifier.is_file():
        tmp_out = Path(tempfile.gettempdir()) / f"a40_fresh_verify_p30_{os.getpid()}.json"
        if tmp_out.exists():
            tmp_out.unlink()
        cmd = [sys.executable, str(verifier), "--release-dir", str(release_dir),
               "--expected-sha256", CANONICAL_SHA256,
               "--expected-bytes", str(CANONICAL_BYTES),
               "--json-out", str(tmp_out)]
        if reference_dir.is_dir():
            cmd += ["--reference-dir", str(reference_dir)]
        proc = subprocess.run(cmd, cwd=str(wt), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding="utf-8", errors="replace", timeout=1800)
        fv = load_json(tmp_out) if tmp_out.is_file() else None
        if tmp_out.exists():
            try:
                tmp_out.unlink()
            except OSError:
                pass
        if not isinstance(fv, dict):
            fv = {}
        fc = fv.get("counts") if isinstance(fv.get("counts"), dict) else {}
        f_expected = fv.get("expected") if isinstance(fv.get("expected"), dict) else {}
        fresh_verify = {
            "ran": True,
            "rc": proc.returncode,
            "ok": fv.get("ok"),
            "verdict": fv.get("verdict"),
            "mode": fv.get("mode"),
            "release_layout": fv.get("release_layout"),
            "counts": fc,
            "expected_sha256": f_expected.get("sha256"),
            "expected_bytes": f_expected.get("bytes"),
            "reference_dir": "analysis/bundle_v2" if reference_dir == (wt / "analysis/bundle_v2") else "custom",
            "reference_dir_exists": reference_dir.is_dir(),
            "errors": (fv.get("errors") or [])[:5],
            "tail": ((proc.stdout or "") + (proc.stderr or ""))[-400:],
        }
        a.add("fresh_verify.rc0", proc.returncode == 0, f"rc={proc.returncode} tail={fresh_verify['tail'][-200:]}")
        a.add("fresh_verify.ok_pass",
              fv.get("ok") is True and fv.get("verdict") == "PASS" and fc.get("failed") == 0
              and isinstance(fc.get("passed"), int) and fc.get("passed", 0) >= 148
              and fc.get("passed") == fc.get("total")
              and fv.get("mode") == "release"
              and str(fv.get("release_layout", "")).lower() in ("single-file", "single_file"),
              f"ok={fv.get('ok')} verdict={fv.get('verdict')} counts={fc} "
              f"layout={fv.get('release_layout')} mode={fv.get('mode')}")
        a.add("fresh_verify.expected_matches_canonical",
              f_expected.get("sha256") == CANONICAL_SHA256 and f_expected.get("bytes") == CANONICAL_BYTES,
              f"expected={json.dumps(f_expected, sort_keys=True)[:200]}")
    else:
        a.add("fresh_verify.ran", False,
              f"pkg_exists={pkg_exists} verifier_exists={verifier.is_file()}")

    # --- D. ELF / eboot token sanity from local release build dir (optional)
    elf_scan: dict = {"provided": bool(elf_dir)}
    if elf_dir:
        elf_info = {}
        for label, fn, exp_sha, exp_bytes in (
            ("elf", "drunken_goddess.elf", CANONICAL_ELF_SHA256, CANONICAL_ELF_BYTES),
            ("eboot", "drunken_goddess.eboot.bin", CANONICAL_EBOOT_SHA256, 6904240),
            ("oelf", "drunken_goddess.oelf", CANONICAL_OELF_SHA256, None),
        ):
            p = elf_dir / fn
            if not p.is_file():
                a.add(f"elf.{label}.present", False, f"missing {fn}")
                continue
            data = p.read_bytes()
            got_sha = hashlib.sha256(data).hexdigest()
            tokens = scan_tokens(data)
            elf_info[label] = {"bytes": len(data), "sha256": got_sha, "tokens": tokens}
            a.add(f"elf.{label}.sha256", got_sha == exp_sha, f"sha256={got_sha}")
            if exp_bytes is not None:
                a.add(f"elf.{label}.bytes", len(data) == exp_bytes, f"bytes={len(data)}")
            a.add(f"elf.{label}.no_program_files_git", tokens["program_files_git"] == 0,
                  f"C:/Program Files/Git occurrences={tokens['program_files_git']}")
            a.add(f"elf.{label}.app0_shaders_literal", tokens["app0_shaders"] >= 1,
                  f"/app0/assets/shaders occurrences={tokens['app0_shaders']}")
            if label == "elf":
                a.add("elf.elf.no_drive_c_tokens", tokens["drive_c"] == 0,
                      f"C:/ occurrences={tokens['drive_c']}")
        elf_scan["files"] = elf_info

    # --- E. evidence summary
    passed = sum(1 for c in a.checks if c["ok"])
    failed = a.failed
    result = {
        "schema": "dgps4.p95.agent40.published-artifact-closure.v1",
        "tool": "tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py",
        "tool_sha256": sha256_file(Path(__file__).resolve()),
        "generated_utc": utc_now(),
        "candidate_tree": {"head": head, "branch": branch,
                           "tracked_dirty_at_audit": bool(tracked_dirty),
                           "untracked_at_audit": untracked[:10],
                           "tag": CANONICAL_TAG, "tag_commit": tag_commit},
        "canonical_artifact": {
            "name": pkg_name, "bytes": CANONICAL_BYTES, "sha256": CANONICAL_SHA256,
            "md5": CANONICAL_MD5, "magic": "7f434e54",
            "embedded_elf_sha256": CANONICAL_ELF_SHA256,
            "embedded_elf_bytes": CANONICAL_ELF_BYTES,
            "embedded_eboot_sha256": CANONICAL_EBOOT_SHA256,
            "prepared_movies_manifest_sha256": CANONICAL_MOVIES_MANIFEST_SHA256,
            "official_download_page": "https://gofile.io/d/mIkbc6ge",
            "source_commit": CANONICAL_SOURCE_COMMIT,
        },
        "tree_evidence_files_sha256": evidence_hashes,
        "recorded_verify_summary": {
            "counts": rec_counts, "ok": recorded_verify.get("ok"),
            "verdict": recorded_verify.get("verdict"),
            "release_layout": recorded_verify.get("release_layout"),
        },
        "fresh_verify": fresh_verify,
        "elf_scan": elf_scan,
        "console_gates_note": "unchanged: 0/12 PS4 console gates PASS (12 PENDING); this audit covers host artifact evidence only",
        "checks": a.checks,
        "summary": {"passed": passed, "failed": len(failed), "total": len(a.checks)},
        "verdict": "PASS" if not failed else "FAIL",
        "failures": failed,
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if not args.quiet:
        for c in a.checks:
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
        print(f"SUMMARY verdict={result['verdict']} {passed}/{len(a.checks)} checks passed failed={len(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
