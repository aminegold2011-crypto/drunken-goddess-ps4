#!/usr/bin/env python3
"""P95 agent-54 independent release-tag / artifact provenance audit.

Fail-closed audit of the published ``ps4-fake-pkg-v2.1`` release tag against
the declared artifact source commit and against the p95 owner candidate.

Motivation (observed 2027-01-01): the release metadata declares the final PKG
``c1d9a22a...`` / ELF ``a1b86d9f...`` was built from source commit
``5ad3c14a...`` (p95+p87 merged candidate), but the git tag
``ps4-fake-pkg-v2.1`` was created on the p93 owner branch whose base excludes
the integrated wave-5 work.  This tool proves/disproves provenance with git
object facts and artifact bytes; it never trusts report prose.

Checks (FAIL = provenance broken; WARN = metadata inconsistency):
  * tag ref resolves and is recorded; tag commit recorded
  * declared source commit is an ancestor of the tag (T04)
  * tag tree contains the exact final-gate tools required by the release
    procedure: tools/ps4/release_gate/release_gate.py,
    tools/ci/release_truth_gate.py, tools/ci/check_wave5_no_placeholders.py
    and the final evidence bundle (T05/T06)
  * tag tree contains the integrated recovered source files and the same
    src/ tests/ file inventory as the candidate (T07/T08/T09)
  * tag tree tracks the shipped uniform720 movie manifest 370f53cf and not
    the stale action-policy manifest 1df0c144 (T10)
  * tag tree boot pins are the exact 3 crash-fix pins (T11)
  * tag tree committed release metadata pins the canonical ELF
    a1b86d9f / eboot 38ff5b9e and never be81fbd2 (T12)
  * tag tree's reproduce.sh declares the declared source commit (T13) and
    records external host paths outside git (T14, WARN)
  * declared source commit is an ancestor of the candidate and candidate
    src/CMake/scripts are byte-identical to declared source (T15/T16)
  * tag commit is an ancestor of the candidate / tag tree equals candidate
    tree (T17/T18)
  * local PKG bytes equal final_delivery sha256/bytes and magic (T19)
  * local ELF sha256 equals declared ELF, has zero host-mangled shader
    tokens, exactly one clean /app0/assets/shaders, and contains code
    emitted from source files absent from the tag tree (T20/T21) --
    proving the tagged tree cannot produce the shipped ELF
  * published release assets equal tag blobs (byte or line-ending
    normalised) and SHA256SUMS covers the published assets (T22/T23/T24)
  * GitHub release API snapshot targets the tag and lists the assets (T25)

Selftest (``--selftest``) exercises the pure evaluation routine on a
synthetic PASS fixture and on one negative mutation per fail-closed check.

Exit codes: 0 all checks PASS (warnings allowed), 1 provenance FAIL,
2 usage/input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

FFFFFF = "f" * 0  # placeholder to keep lint quiet about unused symbols

EXPECTED_BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json":
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json":
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json":
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
UNIFORM720_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_TREE_PATH = "analysis/video/prepared_movies_manifest.json"
GATE_TOOLS = [
    "tools/ps4/release_gate/release_gate.py",
    "tools/ci/release_truth_gate.py",
    "tools/ci/check_wave5_no_placeholders.py",
]
FINAL_BUNDLE_FILES = [
    "analysis/release_gate/final/components.json",
    "analysis/release_gate/final/evidence_manifest.json",
    "analysis/release_gate/final/truth_gate.json",
]
KEY_SOURCES = [
    "src/gameplay/scoring_recovered.cpp",
    "src/gameplay/p87_agent43_fam_level_state.cpp",
    "src/gameplay/fam_skill_runtime.cpp",
    "src/gameplay/native_script_effects.cpp",
    "src/ps4_app/runtime_engine.cpp",
    "src/boot_harness/boot_harness.cpp",
]
# ELF bytes that can only be emitted by compiling source files that are absent
# from the tagged tree.
ELF_SOURCE_PROBES = [
    ("scoring_recovered", "src/gameplay/scoring_recovered.cpp"),
    ("p87_agent43_fam_level_state", "src/gameplay/p87_agent43_fam_level_state.cpp"),
    ("RuntimeEngine", "src/ps4_app/runtime_engine.cpp"),
    ("search_native_placement", "src/gameplay/search_native_placement.cpp"),
    ("fam_skill_runtime", "src/gameplay/fam_skill_runtime.cpp"),
    ("p16_agent39_level_data", "src/gameplay/p16_agent39_level_data.cpp"),
]
EXPECTED_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
EXPECTED_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EXPECTED_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECTED_PKG_BYTES = 2784952320
REJECTED_ELF_SHA = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
RELEASE_SHA256SUMS_NAME = "SHA256SUMS.txt"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_git(repo: Path, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True, timeout=180)


def git_text(repo: Path, args: list[str]) -> str | None:
    cp = run_git(repo, args)
    if cp.returncode != 0:
        return None
    return cp.stdout.decode("utf-8", "replace")


def git_bytes(repo: Path, args: list[str]) -> bytes | None:
    cp = run_git(repo, args)
    if cp.returncode != 0:
        return None
    return cp.stdout


def git_is_ancestor(repo: Path, older: str, newer: str) -> bool | None:
    cp = run_git(repo, ["merge-base", "--is-ancestor", older, newer])
    if cp.returncode == 0:
        return True
    if cp.returncode == 1:
        return False
    return None


def git_ls_files(repo: Path, ref: str, pathspec: str | None = None) -> set[str]:
    args = ["ls-tree", "-r", "--name-only", ref]
    if pathspec:
        args += ["--", pathspec]
    out = git_text(repo, args)
    if out is None:
        return set()
    return {line.strip() for line in out.splitlines() if line.strip()}


def git_show_sha(repo: Path, ref: str, path: str) -> tuple[str | None, int]:
    data = git_bytes(repo, ["show", f"{ref}:{path}"])
    if data is None:
        return None, 0
    return sha256_bytes(data), len(data)


def git_diff_counts(repo: Path, a: str, b: str, pathspec: str | None = None) -> dict:
    args = ["diff", "--name-status", a, b]
    if pathspec:
        args += ["--", pathspec]
    out = git_text(repo, args)
    counts = {"A": 0, "D": 0, "M": 0, "T": 0, "total": 0}
    if out:
        for line in out.splitlines():
            if not line.strip():
                continue
            code = line.split("\t")[0][:1]
            counts[code] = counts.get(code, 0) + 1
            counts["total"] += 1
    return counts


def normalize_eol(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def collect_facts(args) -> dict:
    repo = Path(args.repo).resolve()
    facts: dict = {"inputs": {"repo": str(repo), "tag": args.tag}}
    errors: list[str] = []
    if not (repo / ".git").exists() and git_text(repo, ["rev-parse", "--git-dir"]) is None:
        errors.append(f"not a git repository: {repo}")
    tag_type = git_text(repo, ["cat-file", "-t", f"refs/tags/{args.tag}"])
    facts["tag_object_type"] = (tag_type or "").strip() or None
    tag_commit = git_text(repo, ["rev-parse", "--verify", f"refs/tags/{args.tag}^{{commit}}"])
    tag_commit = tag_commit.strip() if tag_commit else None
    facts["tag_commit"] = tag_commit
    if not tag_commit:
        errors.append(f"tag {args.tag} does not resolve to a commit")
    tag_files = git_ls_files(repo, tag_commit) if tag_commit else set()
    tag_src = {f for f in tag_files if f.startswith("src/")}
    facts["tag_file_count"] = len(tag_files)
    facts["tag_src_files"] = sorted(tag_src)
    facts["tag_src_code_files"] = sum(1 for f in tag_src
                                      if f.endswith((".cpp", ".cc", ".c", ".h", ".hpp")))
    facts["tag_gate_tools_present"] = {p: (p in tag_files) for p in GATE_TOOLS}
    facts["tag_final_bundle_present"] = {p: (p in tag_files) for p in FINAL_BUNDLE_FILES}
    facts["tag_key_sources_present"] = {p: (p in tag_files) for p in KEY_SOURCES}
    manifest_sha, manifest_len = git_show_sha(repo, tag_commit, MANIFEST_TREE_PATH) if tag_commit else (None, 0)
    facts["tag_manifest"] = {"path": MANIFEST_TREE_PATH, "sha256": manifest_sha, "bytes": manifest_len}
    pins = {}
    for path, expected in EXPECTED_BOOT_PINS.items():
        sha, size = git_show_sha(repo, tag_commit, path) if tag_commit else (None, 0)
        pins[path] = {"sha256": sha, "bytes": size, "expected_sha256": expected}
    facts["tag_boot_pins"] = pins

    # release metadata committed in the tag tree
    tag_delivery_raw = git_bytes(repo, ["show", f"{tag_commit}:reports/evidence/p93/final_delivery.json"]) if tag_commit else None
    tag_build_info = git_text(repo, ["show", f"{tag_commit}:reports/evidence/p93/release_metadata/build-info.txt"]) if tag_commit else None
    tag_reproduce = git_bytes(repo, ["show", f"{tag_commit}:reports/evidence/p93/release_metadata/reproduce.sh"]) if tag_commit else None
    tag_sha_sums = git_bytes(repo, ["show", f"{tag_commit}:reports/evidence/p93/release_metadata/{RELEASE_SHA256SUMS_NAME}"]) if tag_commit else None
    tag_delivery = None
    if tag_delivery_raw is not None:
        try:
            tag_delivery = json.loads(tag_delivery_raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"tag final_delivery.json unparsable: {exc}")
    facts["tag_final_delivery"] = tag_delivery
    facts["tag_build_info"] = {
        "sha256": sha256_bytes(tag_build_info.encode("utf-8")) if tag_build_info else None,
        "bytes": len(tag_build_info.encode("utf-8")) if tag_build_info else 0,
        "elf_sha256": None, "eboot_sha256": None, "oelf_sha256": None,
        "pkg_sha256": None, "pkg_bytes": None, "extra_file_count": None,
        "manifest_sha256": None, "contains_be81fbd2": None,
    }
    if tag_build_info:
        kv = {}
        for line in tag_build_info.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        bi = facts["tag_build_info"]
        bi["elf_sha256"] = kv.get("elf_sha256")
        bi["eboot_sha256"] = kv.get("eboot_sha256")
        bi["oelf_sha256"] = kv.get("oelf_sha256")
        bi["pkg_sha256"] = kv.get("pkg_sha256")
        bi["pkg_bytes"] = int(kv["pkg_bytes"]) if kv.get("pkg_bytes", "").isdigit() else None
        bi["extra_file_count"] = int(kv["extra_file_count"]) if kv.get("extra_file_count", "").isdigit() else None
        bi["manifest_sha256"] = kv.get("prepared_movies_manifest_sha256")
        bi["contains_be81fbd2"] = REJECTED_ELF_SHA in tag_build_info or "be81fbd2" in tag_build_info
    facts["tag_reproduce"] = {"sha256": sha256_bytes(tag_reproduce) if tag_reproduce else None,
                              "bytes": len(tag_reproduce) if tag_reproduce else 0}
    repro_text = tag_reproduce.decode("utf-8", "replace") if tag_reproduce else ""
    m = re.search(r"repo_commit_at_build=['\"]?([0-9a-f]{40})", repro_text)
    facts["tag_reproduce"]["declared_commit"] = m.group(1) if m else None
    host_re = r"(?:[A-Za-z]:/|/c/)dgps4-a\d+/[A-Za-z0-9_./-]+"
    facts["tag_reproduce"]["external_host_paths"] = sorted(set(
        re.findall(host_re, repro_text)))[:12]
    facts["tag_reproduce"]["external_host_path_count"] = len(re.findall(host_re, repro_text))
    facts["tag_reproduce"]["external_host_refs_by_host"] = {
        h: len(re.findall(rf"(?:[A-Za-z]:/|/c/){re.escape(h)}/", repro_text))
        for h in sorted(set(re.findall(r"dgps4-a\d+", repro_text)))
    }
    facts["tag_sha256sums"] = {"sha256": sha256_bytes(tag_sha_sums) if tag_sha_sums else None,
                               "bytes": len(tag_sha_sums) if tag_sha_sums else 0}
    entries = []
    if tag_sha_sums:
        for line in tag_sha_sums.decode("utf-8", "replace").splitlines():
            line = line.strip()
            mm = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line)
            if mm:
                entries.append({"sha256": mm.group(1), "name": mm.group(2).strip()})
    facts["tag_sha256sums"]["entries"] = entries

    # declared source commit (from final_delivery asset or flag)
    declared = args.declared_source
    if not declared and tag_delivery:
        declared = tag_delivery.get("source_commit")
    facts["declared_source"] = declared
    candidate = args.candidate
    facts["candidate"] = candidate
    facts["declared_is_ancestor_of_tag"] = git_is_ancestor(repo, declared, tag_commit) if declared and tag_commit else None
    facts["tag_is_ancestor_of_candidate"] = git_is_ancestor(repo, tag_commit, candidate) if tag_commit and candidate else None
    facts["declared_is_ancestor_of_candidate"] = git_is_ancestor(repo, declared, candidate) if declared and candidate else None
    cand_files = git_ls_files(repo, candidate) if candidate else set()
    cand_src = {f for f in cand_files if f.startswith("src/")}
    facts["candidate_file_count"] = len(cand_files)
    facts["candidate_src_files"] = sorted(cand_src)
    facts["candidate_src_code_files"] = sum(1 for f in cand_src
                                            if f.endswith((".cpp", ".cc", ".c", ".h", ".hpp")))
    facts["candidate_tests_file_count"] = sum(1 for f in cand_files if f.startswith("tests/"))
    facts["tag_tests_file_count"] = sum(1 for f in tag_files if f.startswith("tests/"))
    facts["tag_vs_candidate"] = git_diff_counts(repo, candidate, tag_commit) if candidate and tag_commit else None
    facts["tag_vs_declared"] = git_diff_counts(repo, declared, tag_commit) if declared and tag_commit else None
    facts["candidate_vs_declared_source_paths"] = None
    if candidate and declared:
        out = git_text(repo, ["diff", "--name-only", declared, candidate, "--",
                              "src", "CMakeLists.txt", "cmake", "scripts/ps4/ci"])
        facts["candidate_vs_declared_source_paths"] = [x for x in (out or "").splitlines() if x.strip()]
    facts["candidate_contains_5ad3_tree"] = None
    if candidate and declared:
        facts["candidate_contains_5ad3_tree"] = git_is_ancestor(repo, declared, candidate)

    # local artifact bytes
    pkg = Path(args.pkg) if args.pkg else None
    if pkg and pkg.is_file():
        with pkg.open("rb") as fh:
            magic = fh.read(4).hex()
        facts["pkg"] = {"path": str(pkg), "bytes": pkg.stat().st_size,
                        "sha256": sha256_file(pkg), "magic": magic}
    else:
        facts["pkg"] = None
    elf = Path(args.elf) if args.elf else None
    if elf and elf.is_file():
        data = elf.read_bytes()
        facts["elf"] = {
            "path": str(elf), "bytes": len(data), "sha256": sha256_bytes(data),
            "host_mangled_count": data.count(b"C:/Program Files/Git"),
            "clean_shader_token_count": data.count(b"/app0/assets/shaders"),
            "drive_path_count": len(re.findall(rb"[A-Za-z]:/", data)),
            "source_probe_counts": {tok: data.count(tok.encode()) for tok, _ in ELF_SOURCE_PROBES},
        }
    else:
        facts["elf"] = None

    # release assets (GitHub release uploads)
    assets_dir = Path(args.release_assets_dir) if args.release_assets_dir else None
    facts["release_assets"] = None
    if assets_dir and assets_dir.is_dir():
        ra = {"dir": str(assets_dir), "files": {}}
        sums = []
        for f in sorted(assets_dir.iterdir()):
            if not f.is_file():
                continue
            raw = f.read_bytes()
            ra["files"][f.name] = {"bytes": len(raw), "sha256": sha256_bytes(raw),
                                   "lines": raw.count(b"\n")}
            if f.name == RELEASE_SHA256SUMS_NAME:
                for line in raw.decode("utf-8", "replace").splitlines():
                    mm = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line.strip())
                    if mm:
                        sums.append({"sha256": mm.group(1), "name": mm.group(2).strip()})
        ra["sha256sums_entries"] = sums
        ra["sha256sums_files"] = [e["name"] for e in sums
                                  if e["name"] in ra["files"]]
        ra["assets_not_in_sha256sums"] = sorted(
            n for n in ra["files"] if n not in {e["name"] for e in sums})
        # compare with tag blobs
        tag_blob_dir = "reports/evidence/p93/release_metadata"
        mapping = {
            "build-info.txt": f"{tag_blob_dir}/build-info.txt",
            "package-report.json": f"{tag_blob_dir}/package-report.json",
            "reproduce.sh": f"{tag_blob_dir}/reproduce.sh",
            "release-manifest.json": f"{tag_blob_dir}/release-manifest.json",
            "SHA256SUMS.txt": f"{tag_blob_dir}/{RELEASE_SHA256SUMS_NAME}",
            "final_delivery.json": "reports/evidence/p93/final_delivery.json",
            "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
            "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
        }
        cmp = {}
        for name, tpath in mapping.items():
            local = assets_dir / name
            if not local.is_file():
                cmp[name] = {"asset": False, "tag": tpath in tag_files}
                continue
            araw = local.read_bytes()
            braw = git_bytes(repo, ["show", f"{tag_commit}:{tpath}"]) if tag_commit else None
            cmp[name] = {
                "asset": True, "tag": braw is not None,
                "byte_equal": braw is not None and araw == braw,
                "eol_normalized_equal": braw is not None and normalize_eol(araw) == normalize_eol(braw),
                "asset_sha256": sha256_bytes(araw),
                "tag_sha256": sha256_bytes(braw) if braw is not None else None,
            }
        ra["vs_tag"] = cmp
        facts["release_assets"] = ra

    # GitHub release API snapshot
    gh = Path(args.release_api_json) if args.release_api_json else None
    facts["github_release"] = None
    if gh and gh.is_file():
        try:
            j = json.loads(gh.read_text(encoding="utf-8"))
            facts["github_release"] = {
                "tag_name": j.get("tag_name"),
                "target_commitish": j.get("target_commitish"),
                "name": j.get("name"),
                "draft": j.get("draft"),
                "prerelease": j.get("prerelease"),
                "published_at": j.get("published_at"),
                "asset_names": sorted(a.get("name", "") for a in j.get("assets", [])),
                "asset_count": len(j.get("assets", [])),
            }
        except Exception as exc:  # noqa: BLE001
            errors.append(f"github release snapshot unparsable: {exc}")
    errors_list = errors
    facts["errors"] = errors_list
    return facts


def evaluate(facts: dict, expected_tag_commit: str | None = None) -> dict:
    checks: list[dict] = []

    def add(cid: str, ok: bool | None, detail: str, severity: str = "FAIL") -> None:
        status = "PASS" if ok is True else ("WARN" if ok is None else ("PASS" if ok else severity))
        if ok is None:
            status = "WARN"
        checks.append({"id": cid, "ok": bool(ok) if ok is not None else False,
                       "status": status, "severity": severity, "detail": detail})

    tag_commit = facts.get("tag_commit")
    declared = facts.get("declared_source")
    candidate = facts.get("candidate")
    add("T01_tag_resolves", bool(tag_commit),
        f"tag {facts['inputs']['tag']} -> {tag_commit} (object type {facts.get('tag_object_type')})")
    if expected_tag_commit:
        add("T02_tag_commit_expected", bool(tag_commit and tag_commit.startswith(expected_tag_commit)),
            f"expected {expected_tag_commit}, got {tag_commit}")
    tag_files = set()
    # reconstruct presence facts
    tools = facts.get("tag_gate_tools_present") or {}
    add("T05_tag_has_release_gate_tools", bool(tools) and all(tools.values()),
        "present=" + ",".join(f"{k}:{v}" for k, v in tools.items()))
    bundle = facts.get("tag_final_bundle_present") or {}
    add("T06_tag_has_final_gate_bundle", bool(bundle) and all(bundle.values()),
        "present=" + ",".join(f"{k}:{v}" for k, v in bundle.items()))
    keysrc = facts.get("tag_key_sources_present") or {}
    missing_keys = [k for k, v in keysrc.items() if not v]
    add("T07_tag_has_integrated_sources", bool(keysrc) and not missing_keys,
        f"missing {len(missing_keys)}/{len(keysrc)}: {missing_keys[:6]}")
    add("T08_tag_src_inventory_equals_candidate",
        facts.get("tag_src_code_files") == facts.get("candidate_src_code_files") and
        facts.get("candidate_src_code_files") is not None,
        f"tag src code files={facts.get('tag_src_code_files')} candidate={facts.get('candidate_src_code_files')} "
        f"(all src tag={len(facts.get('tag_src_files') or [])} candidate={len(facts.get('candidate_src_files') or [])})")
    add("T09_tag_tests_inventory_equals_candidate",
        facts.get("tag_tests_file_count") == facts.get("candidate_tests_file_count") and
        facts.get("candidate_tests_file_count") is not None,
        f"tag tests files={facts.get('tag_tests_file_count')} candidate={facts.get('candidate_tests_file_count')}")
    man = facts.get("tag_manifest") or {}
    add("T10_tag_tracks_shipped_uniform720_manifest",
        man.get("sha256") == UNIFORM720_MANIFEST_SHA,
        f"{MANIFEST_TREE_PATH} sha={man.get('sha256')} bytes={man.get('bytes')} expected={UNIFORM720_MANIFEST_SHA} "
        f"(stale action-policy 1df0c144={man.get('sha256') == STALE_MANIFEST_SHA})")
    pins = facts.get("tag_boot_pins") or {}
    bad_pins = {k: v for k, v in pins.items() if v.get("sha256") != v.get("expected_sha256")}
    add("T11_tag_boot_pins_exact_3", bool(pins) and not bad_pins,
        f"{len(pins) - len(bad_pins)}/{len(pins)} exact; bad={list(bad_pins)}")
    bi = facts.get("tag_build_info") or {}
    add("T12_tag_build_info_pins_canonical_elf",
        bi.get("elf_sha256") == EXPECTED_ELF_SHA and bi.get("eboot_sha256") == EXPECTED_EBOOT_SHA
        and bi.get("contains_be81fbd2") is False and bi.get("manifest_sha256") == UNIFORM720_MANIFEST_SHA
        and bi.get("extra_file_count") == 321,
        f"elf={bi.get('elf_sha256')} eboot={bi.get('eboot_sha256')} manifest={bi.get('manifest_sha256')} "
        f"extras={bi.get('extra_file_count')} mentions_be81fbd2={bi.get('contains_be81fbd2')}")
    fd = facts.get("tag_final_delivery") or {}
    add("T12b_tag_final_delivery_source_commit_declared",
        bool(declared) and fd.get("source_commit") == declared,
        f"final_delivery.source_commit={fd.get('source_commit')} declared={declared}")
    repro = facts.get("tag_reproduce") or {}
    add("T13_reproduce_declares_source_commit",
        bool(declared) and repro.get("declared_commit") == declared,
        f"reproduce.sh repo_commit_at_build={repro.get('declared_commit')} declared={declared}")
    add("T14_reproduce_uses_only_in_repo_inputs",
        repro.get("external_host_path_count") == 0,
        f"external host paths in reproduce.sh: {repro.get('external_host_path_count')} "
        f"examples={repro.get('external_host_paths')}",
        severity="WARN")
    add("T04_declared_source_is_ancestor_of_tag",
        facts.get("declared_is_ancestor_of_tag") is True,
        f"is_ancestor({str(declared)[:12]}, tag {str(tag_commit)[:12]})={facts.get('declared_is_ancestor_of_tag')}")
    add("T15_declared_source_is_ancestor_of_candidate",
        facts.get("declared_is_ancestor_of_candidate") is True,
        f"is_ancestor({str(declared)[:12]}, candidate {str(candidate)[:12]})={facts.get('declared_is_ancestor_of_candidate')}")
    cv = facts.get("candidate_vs_declared_source_paths")
    add("T16_candidate_sources_identical_to_declared",
        cv == [],
        f"src/CMake/scripts/ps4/ci paths differing declared->candidate: {cv if cv is not None else 'n/a'}")
    add("T17_candidate_contains_tag_commit",
        facts.get("tag_is_ancestor_of_candidate") is True,
        f"is_ancestor(tag {str(tag_commit)[:12]}, candidate {str(candidate)[:12]})="
        f"{facts.get('tag_is_ancestor_of_candidate')}")
    tc = facts.get("tag_vs_candidate") or {}
    add("T18_tag_tree_equals_candidate_tree", tc.get("total") == 0,
        f"git diff --name-status candidate tag: {tc}")
    tved = facts.get("tag_vs_declared") or {}
    add("T18b_tag_tree_equals_declared_source_tree", tved.get("total") == 0,
        f"git diff --name-status declared tag: {tved}")

    pkg = facts.get("pkg")
    if pkg is not None:
        add("T19_pkg_bytes_match_final_delivery",
            pkg.get("sha256") == fd.get("sha256") == EXPECTED_PKG_SHA and
            pkg.get("bytes") == fd.get("bytes") == EXPECTED_PKG_BYTES and
            pkg.get("magic") == "7f434e54",
            f"pkg sha={pkg.get('sha256')} bytes={pkg.get('bytes')} magic={pkg.get('magic')} "
            f"final_delivery sha={fd.get('sha256')} bytes={fd.get('bytes')}")
    elf = facts.get("elf")
    if elf is not None:
        add("T20_elf_identity_and_token_hygiene",
            elf.get("sha256") == fd.get("embedded_elf_sha256") == EXPECTED_ELF_SHA and
            elf.get("host_mangled_count") == 0 and elf.get("clean_shader_token_count") == 1,
            f"elf sha={elf.get('sha256')} bytes={elf.get('bytes')} host_mangled={elf.get('host_mangled_count')} "
            f"clean_shader_tokens={elf.get('clean_shader_token_count')} drive_paths={elf.get('drive_path_count')}")
        tag_files = set((facts.get("tag_src_files") or [])) | set(facts.get("tag_non_src_files") or [])
        probes = elf.get("source_probe_counts") or {}
        probe_fail = []
        for tok, srcpath in ELF_SOURCE_PROBES:
            present_in_elf = probes.get(tok, 0) > 0
            in_tag = srcpath in set(facts.get("tag_src_files") or [])
            if present_in_elf and not in_tag:
                probe_fail.append({"token": tok, "elf_count": probes.get(tok), "source": srcpath})
        add("T21_elf_cannot_be_built_from_tagged_tree", not probe_fail,
            "ELF contains code emitted by source files absent from the tagged tree: "
            + json.dumps(probe_fail))
    ra = facts.get("release_assets")
    if ra:
        cmpmap = ra.get("vs_tag") or {}
        core = ["build-info.txt", "package-report.json", "reproduce.sh", "release-manifest.json", RELEASE_SHA256SUMS_NAME]
        core_bad = [n for n in core if not (cmpmap.get(n) or {}).get("byte_equal")]
        add("T22_release_core_assets_byte_equal_tag_blobs", not core_bad,
            f"mismatch core assets: {core_bad}; details=" +
            json.dumps({n: {k: (cmpmap.get(n) or {}).get(k) for k in ("byte_equal", "asset_sha256", "tag_sha256")}
                        for n in core}))
        norm_bad = [n for n, v in cmpmap.items()
                    if not (v.get("byte_equal") or v.get("eol_normalized_equal"))]
        eol_only = [n for n, v in cmpmap.items()
                    if v.get("asset") and not v.get("byte_equal") and v.get("eol_normalized_equal")]
        add("T23_release_assets_semantically_equal_tag_blobs", not norm_bad,
            f"semantic mismatch={norm_bad}; eol-only differences={eol_only}", severity="WARN")
        uncovered = ra.get("assets_not_in_sha256sums") or []
        add("T24_sha256sums_covers_published_assets", not uncovered,
            f"published assets not listed in {RELEASE_SHA256SUMS_NAME}: {uncovered}", severity="WARN")
    gh = facts.get("github_release")
    if gh:
        asset_names_expected = sorted([
            "build-info.txt", "final_delivery.json", "live_release_verification_v21.json",
            "package-report.json", "release-manifest.json", "reproduce.sh",
            "SHA256SUMS.txt", "verify_p30_release_v21_artifact.json"])
        add("T25_github_release_targets_tag_and_assets",
            (gh.get("target_commitish") or "").startswith(str(tag_commit)[:40] or "?") and
            gh.get("draft") is False and sorted(gh.get("asset_names") or []) == asset_names_expected,
            f"tag={gh.get('tag_name')} target={gh.get('target_commitish')} prerelease={gh.get('prerelease')} "
            f"assets={gh.get('asset_names')}")

    failed = [c for c in checks if c["status"] == "FAIL"]
    warned = [c for c in checks if c["status"] == "WARN"]
    passed = [c for c in checks if c["status"] == "PASS"]
    verdict = "PASS" if not failed else "FAIL"
    return {
        "schema": "dgps4.p95.agent54.release-tag-provenance.v1",
        "verdict": verdict,
        "ok": verdict == "PASS",
        "counts": {"total": len(checks), "passed": len(passed), "failed": len(failed), "warnings": len(warned)},
        "checks": checks,
        "facts": facts,
    }


def selftest() -> int:
    """Synthetic PASS fixture + one negative mutation per fail-closed check."""
    base = {
        "inputs": {"repo": "<synthetic>", "tag": "ps4-fake-pkg-v2.1"},
        "tag_object_type": "commit",
        "tag_commit": "a" * 40,
        "tag_gate_tools_present": {p: True for p in GATE_TOOLS},
        "tag_final_bundle_present": {p: True for p in FINAL_BUNDLE_FILES},
        "tag_key_sources_present": {p: True for p in KEY_SOURCES},
        "tag_src_files": sorted({p for _, p in ELF_SOURCE_PROBES} | {"src/main.cpp"}),
        "candidate_src_files": sorted({p for _, p in ELF_SOURCE_PROBES} | {"src/main.cpp"}),
        "tag_src_code_files": 7, "candidate_src_code_files": 7,
        "tag_tests_file_count": 10, "candidate_tests_file_count": 10,
        "tag_manifest": {"sha256": UNIFORM720_MANIFEST_SHA, "bytes": 292017},
        "tag_boot_pins": {k: {"sha256": v, "expected_sha256": v} for k, v in EXPECTED_BOOT_PINS.items()},
        "tag_build_info": {"elf_sha256": EXPECTED_ELF_SHA, "eboot_sha256": EXPECTED_EBOOT_SHA,
                           "manifest_sha256": UNIFORM720_MANIFEST_SHA, "extra_file_count": 321,
                           "contains_be81fbd2": False},
        "tag_final_delivery": {"source_commit": "b" * 40, "sha256": EXPECTED_PKG_SHA,
                               "bytes": EXPECTED_PKG_BYTES, "embedded_elf_sha256": EXPECTED_ELF_SHA},
        "declared_source": "b" * 40, "candidate": "c" * 40,
        "tag_reproduce": {"declared_commit": "b" * 40, "external_host_path_count": 0, "external_host_paths": []},
        "declared_is_ancestor_of_tag": True, "declared_is_ancestor_of_candidate": True,
        "tag_is_ancestor_of_candidate": True,
        "candidate_vs_declared_source_paths": [],
        "tag_vs_candidate": {"total": 0}, "tag_vs_declared": {"total": 0},
        "pkg": {"sha256": EXPECTED_PKG_SHA, "bytes": EXPECTED_PKG_BYTES, "magic": "7f434e54"},
        "elf": {"sha256": EXPECTED_ELF_SHA, "bytes": 8561560, "host_mangled_count": 0,
                "clean_shader_token_count": 1, "drive_path_count": 0,
                "source_probe_counts": {tok: 1 for tok, _ in ELF_SOURCE_PROBES}},
        "release_assets": {
            "vs_tag": {n: {"asset": True, "tag": True, "byte_equal": True, "eol_normalized_equal": True}
                       for n in ["build-info.txt", "package-report.json", "reproduce.sh",
                                 "release-manifest.json", RELEASE_SHA256SUMS_NAME, "final_delivery.json",
                                 "live_release_verification_v21.json", "verify_p30_release_v21_artifact.json"]},
            "assets_not_in_sha256sums": [],
        },
        "github_release": {
            "tag_name": "ps4-fake-pkg-v2.1", "target_commitish": "a" * 40, "draft": False,
            "prerelease": True,
            "asset_names": sorted([
                "build-info.txt", "final_delivery.json", "live_release_verification_v21.json",
                "package-report.json", "release-manifest.json", "reproduce.sh",
                "SHA256SUMS.txt", "verify_p30_release_v21_artifact.json"]),
        },
        "errors": [],
    }
    base_eval = evaluate(base)
    failures = []
    if base_eval["verdict"] != "PASS":
        failures.append(("positive_fixture", [c["id"] for c in base_eval["checks"] if c["status"] == "FAIL"]))

    def mutate(cid: str, fn) -> None:
        f = json.loads(json.dumps(base))
        fn(f)
        ev = evaluate(f)
        bad = {c["id"] for c in ev["checks"] if c["status"] == "FAIL"}
        if cid not in bad:
            failures.append((f"negative:{cid}", sorted(bad)))

    mutate("T04_declared_source_is_ancestor_of_tag", lambda f: f.update(declared_is_ancestor_of_tag=False))
    mutate("T05_tag_has_release_gate_tools",
           lambda f: f["tag_gate_tools_present"].update({"tools/ps4/release_gate/release_gate.py": False}))
    mutate("T06_tag_has_final_gate_bundle",
           lambda f: f["tag_final_bundle_present"].update({"analysis/release_gate/final/components.json": False}))
    mutate("T07_tag_has_integrated_sources",
           lambda f: f["tag_key_sources_present"].update({"src/gameplay/scoring_recovered.cpp": False}))
    mutate("T08_tag_src_inventory_equals_candidate", lambda f: f.update(tag_src_code_files=477))
    mutate("T09_tag_tests_inventory_equals_candidate", lambda f: f.update(tag_tests_file_count=1))
    mutate("T10_tag_tracks_shipped_uniform720_manifest",
           lambda f: f["tag_manifest"].update(sha256=STALE_MANIFEST_SHA))
    mutate("T11_tag_boot_pins_exact_3",
           lambda f: f["tag_boot_pins"]["analysis/video/video_inventory.json"].update(sha256="0" * 64))
    mutate("T12_tag_build_info_pins_canonical_elf", lambda f: f["tag_build_info"].update(elf_sha256=REJECTED_ELF_SHA))
    mutate("T13_reproduce_declares_source_commit",
           lambda f: f["tag_reproduce"].update(declared_commit="d" * 40))
    mutate("T16_candidate_sources_identical_to_declared",
           lambda f: f.update(candidate_vs_declared_source_paths=["src/x.cpp"]))
    mutate("T17_candidate_contains_tag_commit", lambda f: f.update(tag_is_ancestor_of_candidate=False))
    mutate("T18_tag_tree_equals_candidate_tree", lambda f: f.update(tag_vs_candidate={"total": 1540}))
    mutate("T19_pkg_bytes_match_final_delivery", lambda f: f["pkg"].update(sha256="e" * 64))
    mutate("T20_elf_identity_and_token_hygiene",
           lambda f: f["elf"].update(host_mangled_count=1, clean_shader_token_count=0))
    # T21 only fails when the probe source is absent from tag: test that combo
    def t21_combo(f):
        f["elf"]["source_probe_counts"]["scoring_recovered"] = 2
        f["tag_src_files"] = [x for x in f["tag_src_files"] if x != "src/gameplay/scoring_recovered.cpp"]
    mutate("T21_elf_cannot_be_built_from_tagged_tree", t21_combo)
    mutate("T22_release_core_assets_byte_equal_tag_blobs",
           lambda f: f["release_assets"]["vs_tag"]["build-info.txt"].update(byte_equal=False))
    mutate("T25_github_release_targets_tag_and_assets",
           lambda f: f["github_release"].update(target_commitish="f" * 40))
    # WARN-only mutations must not fail the verdict
    f = json.loads(json.dumps(base))
    f["release_assets"]["assets_not_in_sha256sums"] = ["final_delivery.json"]
    f["tag_reproduce"]["external_host_path_count"] = 7
    if evaluate(f)["verdict"] != "PASS":
        failures.append(("warn_only_mutation_should_stay_PASS", []))
    print(json.dumps({"selftest": "PASS" if not failures else "FAIL",
                      "positive_checks": base_eval["counts"], "failures": failures}, indent=2))
    return 0 if not failures else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--tag", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--expected-tag-commit", default="")
    ap.add_argument("--declared-source", default="")
    ap.add_argument("--candidate", default="")
    ap.add_argument("--pkg", default="")
    ap.add_argument("--elf", default="")
    ap.add_argument("--release-assets-dir", default="")
    ap.add_argument("--release-api-json", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    facts = collect_facts(args)
    if facts.get("errors"):
        print("INPUT ERRORS: " + "; ".join(facts["errors"]), file=sys.stderr)
        return 2
    res = evaluate(facts, expected_tag_commit=args.expected_tag_commit or None)
    res["generated_utc"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    for c in res["checks"]:
        print(f"[{c['status']}] {c['id']}: {c['detail']}")
    print(f"VERDICT {res['verdict']} passed={res['counts']['passed']} "
          f"failed={res['counts']['failed']} warnings={res['counts']['warnings']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
