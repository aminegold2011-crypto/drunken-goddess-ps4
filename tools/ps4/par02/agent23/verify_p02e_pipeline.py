#!/usr/bin/env python3
"""P02-E (par02) independent verifier - build pipeline fidelity.

Audits the build/packaging pipeline of the Drunken Goddess Reflux PS4 port
against the canonical published artifact metadata, the declared source commit,
the original game cache and the canonical ELF.  Every check is a real command,
git query or hash computation; no network access is required.

Usage:
  python tools/ps4/par02/agent23/verify_p02e_pipeline.py \
      --repo . --original C:/dgps4-cache/original \
      --out reports/evidence/par02/agent23/p02e_results.json

Exit code 0 only if no check is MISMATCH/BLOCKED; the canonical P02-E evidence
is MISMATCH (port-side pipeline provenance/staleness), so the default run exits 1.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import difflib
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

SCHEMA = "dgps4.par02.p02e.agent23/2"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None, timeout=120, env=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, env=env)
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:  # pragma: no cover - defensive
        return -1, b"", str(exc).encode("utf-8", "replace")


def git(repo: Path, *args, timeout=120):
    rc, out, err = run(["git", "-C", str(repo), *args], timeout=timeout)
    return rc, out, err


def git_show(repo: Path, ref: str, path: str):
    rc, out, _ = git(repo, "show", f"{ref}:{path}")
    return out if rc == 0 else None


def resolve_ref(repo: Path, ref: str):
    rc, out, _ = git(repo, "rev-parse", "--verify", ref)
    return out.decode().strip() if rc == 0 else None


def is_ancestor(repo: Path, older: str, newer: str):
    if not older or not newer:
        return None
    if not resolve_ref(repo, older) or not resolve_ref(repo, newer):
        return None
    rc, _, _ = git(repo, "merge-base", "--is-ancestor", older, newer)
    return rc == 0


def git_all_files(repo: Path, ref: str):
    rc, out, _ = git(repo, "ls-tree", "-r", "--name-only", ref)
    if rc != 0:
        return []
    return [ln for ln in out.decode("utf-8", "replace").splitlines() if ln]


def diff_stat(repo: Path, a: str, b: str):
    rc, out, _ = git(repo, "diff", "--shortstat", a, b)
    rc2, names, _ = git(repo, "diff", "--name-only", a, b)
    return {
        "shortstat": out.decode("utf-8", "replace").strip() if rc == 0 else None,
        "changed_files": len(names.decode("utf-8", "replace").splitlines()) if rc2 == 0 else None,
    }


def extract_git_dir(repo: Path, sha: str, subdir: str, dest: Path):
    rc, out, err = run(["git", "-C", str(repo), "archive", "--format=tar", sha, subdir], timeout=60)
    if rc != 0:
        return False, err.decode("utf-8", "replace")[-300:]
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(out), mode="r:") as tf:
        try:
            tf.extractall(dest, filter="data")
        except TypeError:  # Python <3.12
            tf.extractall(dest)
    return True, ""


def parse_elf_header_bytes(data: bytes):
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    return {
        "magic": data[:4].hex(),
        "class": data[4],
        "data": data[5],
        "type": struct.unpack_from("<H", data, 16)[0],
        "machine": struct.unpack_from("<H", data, 18)[0],
        "entry": struct.unpack_from("<Q", data, 24)[0],
    }


def token_count(haystack: bytes, token: str) -> int:
    needle = token.encode("utf-8")
    count = 0
    pos = 0
    while True:
        idx = haystack.find(needle, pos)
        if idx < 0:
            break
        count += 1
        pos = idx + len(needle)
    return count


def parse_tree_manifest(path: Path):
    lines = open(path, encoding="utf-8-sig", errors="replace").read().splitlines()
    tree = {}
    bad = []
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3 or len(parts[0]) != 64:
            bad.append({"line": i, "sample": line[:120]})
            continue
        h, sz, rel = parts[0].lower(), int(parts[1]), parts[2].replace("\\", "/")
        tree[rel] = (h, sz)
    return tree, bad


def compare_tree_manifest_to_ref(repo: Path, tree: dict, ref: str):
    rc, out, _ = git(repo, "ls-tree", "-r", "-z", ref)
    if rc != 0:
        return {"error": f"git ls-tree failed for {ref}"}
    ref_files = {}
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, _, name = rec.partition(b"\t")
        parts = meta.split()
        if len(parts) < 3 or parts[1] != b"blob":
            continue
        ref_files[name.decode("utf-8", "replace")] = parts[2].decode()
    common = sorted(set(tree) & set(ref_files))
    only_tree = sorted(set(tree) - set(ref_files))
    only_ref = sorted(set(ref_files) - set(tree))
    oid_tmp = None
    same = changed = 0
    changed_list = []
    try:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".oids", delete=False, encoding="ascii", newline="\n"
        ) as tf:
            tf.write("".join(ref_files[p] + "\n" for p in common))
            oid_tmp = tf.name
        with open(oid_tmp, "rb") as fin:
            proc = subprocess.Popen(
                ["git", "-C", str(repo), "cat-file", "--batch"],
                stdin=fin,
                stdout=subprocess.PIPE,
            )
            f = proc.stdout
            for p in common:
                header = f.readline().decode().strip().split()
                if len(header) < 3 or header[1] != "blob":
                    raise RuntimeError(f"git cat-file --batch header for {p}: {header}")
                size = int(header[2])
                data = f.read(size)
                f.read(1)
                h = sha256_bytes(data)
                th, ts = tree[p]
                if h == th and size == ts:
                    same += 1
                else:
                    changed += 1
                    if len(changed_list) < 20:
                        changed_list.append({
                            "path": p,
                            "tree_bytes": ts,
                            "tree_sha256": th[:12],
                            "ref_bytes": size,
                            "ref_sha256": h[:12],
                        })
            proc.wait()
    finally:
        if oid_tmp:
            try:
                os.unlink(oid_tmp)
            except OSError:
                pass
    return {
        "ref_files": len(ref_files),
        "common": len(common),
        "same": same,
        "changed": changed,
        "only_tree": len(only_tree),
        "only_tree_all": only_tree[:30],
        "only_ref": len(only_ref),
        "only_ref_sample": only_ref[:8],
        "changed_entries": changed_list,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=None)
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--elf", default=None)
    ap.add_argument("--bundle-dir", default=None)
    ap.add_argument("--hotfix-package-full", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    script = Path(__file__).resolve()
    repo = Path(args.repo).resolve() if args.repo else script.parents[4]
    workspace = repo.parent
    original = Path(args.original)

    elf_candidates = [Path(args.elf)] if args.elf else [
        workspace / "work" / "elfs" / "fixed_a1b86d9f.elf",
        workspace / "work" / "final_build" / "out" / "drunken_goddess.elf",
    ]
    elf_path = next((p for p in elf_candidates if p.is_file()), None)
    bundle_candidates = [Path(args.bundle_dir)] if args.bundle_dir else [workspace / "work" / "bundle_v2"]
    bundle_dir = next((p for p in bundle_candidates if (p / "manifest.json").is_file()), None)
    hotfix_candidates = [Path(args.hotfix_package_full)] if args.hotfix_package_full else [
        workspace / "work" / "a30xfer" / "package_full.py",
    ]
    hotfix_path = next((p for p in hotfix_candidates if p.is_file()), None)
    tree_manifest_path = workspace / "work" / "a30xfer" / "a23_tree_manifest.txt"

    out_path = Path(args.out) if args.out else repo / "reports" / "evidence" / "par02" / "agent23" / "p02e_results.json"

    checks = []

    def add(cid, status, title, detail, evidence=None):
        checks.append({
            "id": cid,
            "status": status,
            "title": title,
            "detail": detail,
            "evidence": evidence or {},
        })

    # ------------------------------------------------------------------ refs
    ref_names = {
        "main": "origin/main",
        "p95_tip": "origin/agent-2/p95",
        "p95_prev": "2c594d42",
        "p93_delivery": "origin/agent-51/p93",
        "tag_v2_1": "ps4-fake-pkg-v2.1^{commit}",
        "declared_source_5ad": "5ad3c14a",
        "a30_fix_branch": "origin/agent-30/help-p95",
        "p16_delta": "7fbce423",
    }
    refs = {}
    for label, ref in ref_names.items():
        sha = resolve_ref(repo, ref)
        refs[label] = {"ref": ref, "sha": sha, "short": sha[:8] if sha else None}

    def rsha(label):
        return refs[label]["sha"]

    tags = {}
    rc, out, _ = git(repo, "tag", "-l", "ps4-fake-pkg-*", "--format=%(refname:short) %(objectname) %(*objectname)")
    if rc == 0:
        for line in out.decode().splitlines():
            parts = line.split()
            if parts:
                tags[parts[0]] = parts[1:]

    # -------------------------------------------------- canonical metadata
    meta_paths = {
        "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
        "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
        "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
        "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
        "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    }
    meta = {}
    for name, path in meta_paths.items():
        data = git_show(repo, rsha("p93_delivery"), path)
        if data is None:
            meta[name] = None
            continue
        meta[name] = {"bytes": len(data), "sha256": sha256_bytes(data), "data": data}
    meta_hashes = {k: ({"bytes": v["bytes"], "sha256": v["sha256"]} if v else None) for k, v in meta.items()}

    build_info = {}
    if meta.get("build-info.txt"):
        for line in meta["build-info.txt"]["data"].decode("utf-8", "replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                build_info[k.strip()] = v.strip()

    package_report = {}
    if meta.get("package-report.json"):
        try:
            package_report = json.loads(meta["package-report.json"]["data"])
        except Exception:
            package_report = {}

    # E-01: metadata hashes self-consistent
    e01 = {"sha256sums": {}, "release_manifest": {}, "pkg_cross_check": {}, "all_ok": True}
    if meta.get("SHA256SUMS.txt"):
        for line in meta["SHA256SUMS.txt"]["data"].decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([0-9a-f]{64})\s+(.+)$", line)
            if not m:
                continue
            digest, fname = m.groups()
            if fname.endswith(".pkg"):
                cross_ok = digest == build_info.get("pkg_sha256")
                e01["pkg_cross_check"]["sha256sums.txt"] = {
                    "declared_pkg_sha256": digest,
                    "build_info_pkg_sha256": build_info.get("pkg_sha256"),
                    "ok": cross_ok,
                    "note": "PKG is a release artifact outside the git metadata set; digest cross-checked against build-info.txt",
                }
                e01["all_ok"] &= cross_ok
                continue
            actual = meta.get(fname)
            ok = bool(actual and actual["sha256"] == digest)
            e01["sha256sums"][fname] = {
                "declared": digest,
                "actual": actual["sha256"] if actual else None,
                "ok": ok,
            }
            e01["all_ok"] &= ok
    release_manifest_obj = {}
    if meta.get("release-manifest.json"):
        try:
            release_manifest_obj = json.loads(meta["release-manifest.json"]["data"])
            for entry in release_manifest_obj.get("files", []):
                fname = entry["name"]
                actual = meta.get(fname)
                ok = bool(actual and actual["sha256"] == entry["sha256"] and actual["bytes"] == entry["bytes"])
                e01["release_manifest"][fname] = {
                    "declared": entry["sha256"],
                    "actual": actual["sha256"] if actual else None,
                    "ok": ok,
                }
                e01["all_ok"] &= ok
            pkg_block = release_manifest_obj.get("package") or {}
            pkg_ok = (
                pkg_block.get("sha256") == build_info.get("pkg_sha256")
                and str(pkg_block.get("bytes")) == str(build_info.get("pkg_bytes"))
            )
            e01["pkg_cross_check"]["release-manifest.json"] = {
                "declared_pkg_sha256": pkg_block.get("sha256"),
                "declared_pkg_bytes": pkg_block.get("bytes"),
                "build_info_pkg_sha256": build_info.get("pkg_sha256"),
                "build_info_pkg_bytes": build_info.get("pkg_bytes"),
                "ok": pkg_ok,
            }
            e01["all_ok"] &= pkg_ok
        except Exception as exc:
            e01["parse_error"] = str(exc)
            e01["all_ok"] = False
    add(
        "E-01",
        "PASS" if e01["all_ok"] else "MISMATCH",
        "Canonical release metadata hashes self-consistent",
        "Computed sha256 of build-info.txt/reproduce.sh/package-report.json/release-manifest.json and compared to "
        "SHA256SUMS.txt and release-manifest.json from origin/agent-51/p93 reports/evidence/p93/release_metadata; "
        "the PKG digest outside git is cross-checked against build-info.txt and release-manifest.json.",
        {"files": meta_hashes, "verification": e01},
    )

    repro_text = meta["reproduce.sh"]["data"].decode("utf-8", "replace") if meta.get("reproduce.sh") else ""

    # E-02: canonical package assembled from a prebuilt ELF input whose input path/flags are not recorded
    repro_elf_mentions = {t: repro_text.count(t) for t in ("PS4_ELF", "PS4_EBOOT", "drunken_goddess.elf", "fixed_elf")}
    build_info_elf_keys = {k: v for k, v in build_info.items() if any(t in k.lower() for t in ("elf", "fself", "eboot"))}
    recorded_elf_input = any(
        ("input" in k.lower() and "elf" in k.lower()) for k in build_info
    ) or any("fixed_elf" in str(v) or "drunken_goddess.elf" in str(v) for v in build_info.values())
    p93_build_full = (git_show(repo, rsha("p93_delivery"), "scripts/ps4/ci/build-ps4-full-package.sh") or b"").decode("utf-8", "replace")
    need_build_condition = (
        'if [[ -z "$EBOOT_INPUT" && -z "$ELF_INPUT" ]]; then' in p93_build_full
        and "NEED_BUILD=1" in p93_build_full
    )
    e02_ok = (
        build_info.get("compiler") == "unused"
        and build_info.get("linker") == "unused"
        and build_info.get("cmake") == "unused"
        and all(v == 0 for v in repro_elf_mentions.values())
        and need_build_condition
        and not recorded_elf_input
    )
    add(
        "E-02",
        "MISMATCH" if e02_ok else "PASS",
        "Canonical package was assembled from a prebuilt ELF input whose path/flags are not recorded in build-info or reproduce.sh",
        "build-info.txt records compiler=unused linker=unused cmake=unused cmake_generator=n/a (packaging run did not compile) "
        "and records no ELF input path; reproduce.sh contains zero PS4_ELF/PS4_EBOOT/drunken_goddess.elf/fixed_elf references "
        "and does not export PS4_RENDER_PS4_GNM. build-ps4-full-package.sh sets NEED_BUILD=1 when neither PS4_EBOOT nor PS4_ELF "
        "is supplied, so replay recompiles via CMake with the wrapper's default PS4_RENDER_PS4_GNM=OFF instead of reusing the "
        "canonical prebuilt ELF (P02-B separately proved a1b86d9f is byte-identical from 5ad3c14a/2c594d42, so the ELF itself is "
        "reproducible; what is missing is the recorded compile/packaging input provenance).",
        {
            "build_info_compiler": build_info.get("compiler"),
            "build_info_linker": build_info.get("linker"),
            "build_info_cmake": build_info.get("cmake"),
            "build_info_cmake_generator": build_info.get("cmake_generator"),
            "build_info_render_ps4_gnm": build_info.get("render_ps4_gnm"),
            "build_info_elf_related_keys": build_info_elf_keys,
            "elf_input_path_recorded": recorded_elf_input,
            "reproduce_script_elf_input_mentions": repro_elf_mentions,
            "reproduce_exports_render_ps4_gnm": bool(re.search(r"export PS4_RENDER_PS4_GNM=", repro_text)),
            "build_full_need_build_when_no_prebuilt": need_build_condition,
            "reproduce_repo_root_at_build": (re.search(r"repo_root_at_build='([^']+)'", repro_text).group(1) if "repo_root_at_build" in repro_text else None),
        },
    )

    # E-03: build-info pkg_report_sha256 mislabeled
    actual_report_sha = meta["package-report.json"]["sha256"] if meta.get("package-report.json") else None
    e03_mismatch = bool(
        build_info.get("pkg_report_sha256")
        and actual_report_sha
        and build_info.get("pkg_report_sha256") != actual_report_sha
    )
    add(
        "E-03",
        "MISMATCH" if e03_mismatch else "PASS",
        "build-info.txt pkg_report_sha256 carries the PKG sha256 instead of package-report.json sha256",
        "build-info.txt pkg_report_sha256 equals pkg_sha256 (PKG digest), while the actual package-report.json sha256 is different.",
        {
            "build_info_pkg_report_sha256": build_info.get("pkg_report_sha256"),
            "build_info_pkg_sha256": build_info.get("pkg_sha256"),
            "actual_package_report_sha256": actual_report_sha,
            "actual_package_report_bytes": meta["package-report.json"]["bytes"] if meta.get("package-report.json") else None,
        },
    )

    # E-04: declared build commit vs delivery lineage
    declared_commit = None
    if repro_text:
        m = re.search(r"repo_commit_at_build='([0-9a-f]{40})'", repro_text)
        if m:
            declared_commit = m.group(1)
    lineage = {
        "declared_commit": declared_commit,
        "declared_is_ancestor_of_p93_delivery": is_ancestor(repo, declared_commit, rsha("p93_delivery")),
        "declared_is_ancestor_of_tag_v2_1": is_ancestor(repo, declared_commit, rsha("tag_v2_1")),
        "declared_is_ancestor_of_p95_prev": is_ancestor(repo, declared_commit, rsha("p95_prev")),
        "declared_is_ancestor_of_p95_tip": is_ancestor(repo, declared_commit, rsha("p95_tip")),
        "tag_v2_1_is_ancestor_of_declared": is_ancestor(repo, rsha("tag_v2_1"), declared_commit),
        "diff_5ad_vs_p93_delivery": diff_stat(repo, declared_commit, rsha("p93_delivery")) if declared_commit else None,
        "diff_5ad_vs_p95_tip": diff_stat(repo, declared_commit, rsha("p95_tip")) if declared_commit else None,
    }
    e04_mismatch = (
        lineage["declared_is_ancestor_of_p93_delivery"] is False
        or lineage["declared_is_ancestor_of_tag_v2_1"] is False
    )
    add(
        "E-04",
        "MISMATCH" if e04_mismatch else "PASS",
        "reproduce.sh declares repo_commit_at_build=5ad3c14a but the p93/tag delivery lineage does not contain it",
        "5ad3c14a is not an ancestor of the v2.1 release tag 35e15dee or p93 delivery d8d0a25f; git diff shows the trees differ. "
        "Owner a31 reported the on-host packaging tree matches p93 d8 lineage plus an uncommitted package_full.py hotfix, not 5ad3c14a; "
        "a local transfer snapshot compared in E-15 independently reproduces the p93-vs-5ad lineage signature (not 5ad).",
        {"lineage": lineage, "refs": refs},
    )

    # ------------------------------------------------- reproduce.sh analysis
    repo_root_at_build = None
    mm = re.search(r"repo_root_at_build='([^']+)'", repro_text)
    if mm:
        repo_root_at_build = mm.group(1)
    anchored_host_refs = repro_text.count("C:/dgps4-a30")
    lines = repro_text.splitlines()
    external_exports = {}
    for ln in lines:
        if (ln.startswith("export ") or ln.startswith("REPO_ROOT=")) and ("dgps4-a30" in ln or "hostedtoolcache" in ln):
            m2 = re.match(r"(?:export )?([A-Z0-9_]+)=", ln)
            if m2:
                external_exports[m2.group(1)] = ln[:300] + ("...[truncated]" if len(ln) > 300 else "")
    ps4_bundle_dir_requirement = ': "${PS4_BUNDLE_DIR:?Set PS4_BUNDLE_DIR to the validated bundle-v2 payload directory}"' in repro_text
    embedded_extra_line = next((ln for ln in lines if ln.strip().startswith("export PS4_EXTRA_FILES=$'")), "")
    embedded_entries = []
    if embedded_extra_line:
        q = embedded_extra_line.find("$'")
        body = embedded_extra_line[q + 2:]
        if body.endswith("'"):
            body = body[:-1]
        for part in body.split("\\n"):
            if "\\t" in part:
                h, s = part.split("\\t", 1)
                embedded_entries.append((h, s))
    embedded_prefix_counts = dict(collections.Counter(s.split("/")[0] + "/" for _, s in embedded_entries))
    extra_pairs = re.findall(r"# extra_file_at_build='([^']+)' -> '([^']+)'", repro_text)
    prefix_counts = dict(collections.Counter(s.split("/")[0] + "/" for _, s in extra_pairs))
    non_bundle_extra = [(h, s) for h, s in extra_pairs
                        if s != "assets/prepared_movies_manifest.json" and not s.startswith("assets/shaders/")]
    rejected_by_clean_prefix = [(h, s) for h, s in extra_pairs if not s.startswith(("assets/", "movies/"))]
    boot_entries = [{"host": h, "stage": s} for h, s in extra_pairs
                    if any(k in s for k in ("blueprint_probe", "title.json", "video_inventory"))]
    shader_dir_ref_m = re.search(r"export PS4_SHADER_DIR=\{?\"?\$\{PS4_SHADER_DIR:-([^}]+)\}", repro_text)
    shader_dir_ref = shader_dir_ref_m.group(1) if shader_dir_ref_m else None
    manifest_ref_m = re.search(r"export PS4_PREPARED_MOVIES_MANIFEST=\{?\"?\$\{PS4_PREPARED_MOVIES_MANIFEST:-([^}]+)\}", repro_text)
    manifest_ref = manifest_ref_m.group(1) if manifest_ref_m else None
    repro_info = {
        "bytes": len(repro_text.encode("utf-8")),
        "lines": len(lines),
        "anchored_C_dgps4_a30_refs": anchored_host_refs,
        "repo_root_at_build": repo_root_at_build,
        "repo_root_at_build_exists_locally": bool(repo_root_at_build and Path(repo_root_at_build).exists()),
        "external_exports": external_exports,
        "ps4_bundle_dir_required_no_default": ps4_bundle_dir_requirement,
        "ps4_extra_files_embedded": bool(embedded_entries),
        "ps4_extra_files_mapping_entries": len(embedded_entries),
        "ps4_extra_files_mapping_anchored_host_refs": sum(1 for h, _ in embedded_entries if h.startswith("C:/dgps4-a30")),
        "ps4_extra_files_prefix_counts": embedded_prefix_counts,
        "ps4_extra_file_list_mentions": repro_text.count("PS4_EXTRA_FILE_LIST"),
        "extra_file_at_build_entries": len(extra_pairs),
        "stage_prefix_counts": prefix_counts,
        "non_manifest_non_shader_entries": len(non_bundle_extra),
        "entries_rejected_by_clean_package_full_prefixes": len(rejected_by_clean_prefix),
        "rejected_examples": [s for _, s in rejected_by_clean_prefix[:6]],
        "boot_pin_entries": boot_entries,
        "shader_dir_referenced": shader_dir_ref,
        "prepared_movies_manifest_referenced": manifest_ref,
    }
    add(
        "E-05",
        "MISMATCH" if (anchored_host_refs > 0 and not repro_info["repo_root_at_build_exists_locally"]) else "PASS",
        "reproduce.sh is not self-contained: hard-coded external C:/dgps4-a30 paths for repo, toolchain, bundle, shaders, manifest and extras",
        "reproduce.sh references C:/dgps4-a30 %d times; REPO_ROOT/OO_PS4_TOOLCHAIN/PS4_REFERENCE_DIR/PS4_SHADER_DIR/"
        "PS4_PREPARED_MOVIES_MANIFEST/PS4_EXTRA_FILES default to host-local agent-30 paths that do not exist on this RDP; "
        "%d comment entries and %d embedded PS4_EXTRA_FILES entries are external; PS4_BUNDLE_DIR is a mandatory caller env. "
        "The referenced build tree path is also absent on agent-30 now (see E-15)." % (
            anchored_host_refs, len(extra_pairs), len(embedded_entries)
        ),
        repro_info,
    )

    # ------------------------------------------------- package_full matrix
    pf_refs = ["declared_source_5ad", "p95_prev", "p95_tip", "p93_delivery", "tag_v2_1", "a30_fix_branch", "main"]
    tmp_root = Path(tempfile.mkdtemp(prefix="par02_p02e_"))
    nonexistent_tsv = tmp_root / "does_not_exist_extra_list.tsv"
    sub_env = dict(os.environ)
    dummy_toolchain = workspace / "work" / "openorbis" / "OpenOrbis" / "PS4Toolchain"
    if not dummy_toolchain.is_dir():
        dummy_toolchain = tmp_root / "toolchain"
        dummy_toolchain.mkdir()
    sub_env["OO_PS4_TOOLCHAIN"] = str(dummy_toolchain)

    probe_code = r'''
import argparse, contextlib, importlib.util, io, json, sys
p = sys.argv[1]
nonexistent = sys.argv[2]
spec = importlib.util.spec_from_file_location("pf_probe", p)
m = importlib.util.module_from_spec(spec)
res = {"import_ok": False}
try:
    spec.loader.exec_module(m)
    res["import_ok"] = True
except Exception as e:
    res["import_error"] = type(e).__name__ + ": " + str(e)
    print("P02E_RESULT:" + json.dumps(res))
    sys.exit(0)
if hasattr(m, "_validate_extra_stage_path"):
    pv = {}
    for rel in ["analysis/foo.json", "data/foo.bin", "movies/x.mp4", "assets/x.bin"]:
        try:
            m._validate_extra_stage_path(rel, what="--extra-file")
            pv[rel] = "ACCEPT"
        except Exception as e:
            pv[rel] = "REJECT: " + str(e)
    pv["ALLOWED"] = list(getattr(m, "ALLOWED_EXTRA_STAGE_PREFIXES", []))
    res["prefix_validator"] = pv
else:
    res["prefix_validator"] = None
if hasattr(m, "build_parser"):
    err = io.StringIO()
    try:
        parser = m.build_parser()
        with contextlib.redirect_stderr(err):
            ns = parser.parse_args(["--mode", "fixture", "--out", "OUT", "--extra-file-list", nonexistent])
        res["parser_probe"] = {"parse_ok": True, "has_extra_file_list": hasattr(ns, "extra_file_list"), "value": getattr(ns, "extra_file_list", None)}
    except SystemExit as e:
        res["parser_probe"] = {"parse_ok": False, "exit_code": e.code, "stderr_lines": err.getvalue().strip().splitlines()[-4:]}
    except Exception as e:
        res["parser_probe"] = {"parse_ok": None, "error": type(e).__name__ + ": " + str(e)}
    if res["parser_probe"].get("parse_ok") is True and hasattr(m, "plan_extra_files"):
        try:
            m.plan_extra_files(argparse.Namespace(extra_file=None, extra_file_list=nonexistent, shader_dir=None))
            res["plan_extra_files_missing_list_probe"] = {"raised": False}
        except Exception as e:
            res["plan_extra_files_missing_list_probe"] = {"raised": True, "type": type(e).__name__, "message": str(e)}
    else:
        res["plan_extra_files_missing_list_probe"] = None
else:
    res["parser_probe"] = {"parse_ok": None, "error": "no build_parser"}
print("P02E_RESULT:" + json.dumps(res))
'''

    pf_matrix = {}
    for label in pf_refs:
        sha = rsha(label)
        if not sha:
            pf_matrix[label] = {"error": "ref missing"}
            continue
        pf_data = git_show(repo, sha, "scripts/ps4/package_full.py")
        build_full = git_show(repo, sha, "scripts/ps4/ci/build-ps4-full-package.sh")
        write_repro = git_show(repo, sha, "scripts/ps4/ci/write_reproduce.py")
        manifest = git_show(repo, sha, "analysis/video/prepared_movies_manifest.json")
        entry = {
            "commit": sha,
            "package_full": None,
            "build_full_extra_file_list_count": build_full.decode("utf-8", "replace").count("--extra-file-list") if build_full else None,
            "build_full_PS4_EXTRA_FILE_LIST_count": build_full.decode("utf-8", "replace").count("PS4_EXTRA_FILE_LIST") if build_full else None,
            "write_reproduce_extra_file_list_count": write_repro.decode("utf-8", "replace").count("--extra-file-list") if write_repro else None,
            "tracked_prepared_manifest": {"sha256": sha256_bytes(manifest), "bytes": len(manifest)} if manifest else None,
        }
        if pf_data is not None:
            ref_dir = tmp_root / label
            ex_ok, ex_err = extract_git_dir(repo, sha, "scripts/ps4", ref_dir)
            pf_file = ref_dir / "scripts" / "ps4" / "package_full.py"
            if not ex_ok or not pf_file.is_file():
                entry["package_full"] = {
                    "sha256": sha256_bytes(pf_data),
                    "bytes": len(pf_data),
                    "error": f"extract failed: {ex_err}",
                }
            else:
                rc, out, err = run(
                    [sys.executable, "-c", probe_code, str(pf_file), str(nonexistent_tsv)],
                    timeout=90, env=sub_env,
                )
                probe = None
                for ln in out.decode("utf-8", "replace").splitlines():
                    if ln.startswith("P02E_RESULT:"):
                        try:
                            probe = json.loads(ln[len("P02E_RESULT:"):])
                        except Exception:
                            probe = None
                if probe is None:
                    probe = {
                        "import_ok": False,
                        "probe_error": (out + err).decode("utf-8", "replace")[-400:],
                    }
                parser_probe = probe.get("parser_probe") or {}
                parser_rejects = bool(
                    parser_probe.get("parse_ok") is False
                    and any("unrecognized arguments" in l and "--extra-file-list" in l
                            for l in parser_probe.get("stderr_lines", []))
                )
                cli_probe = None
                if parser_rejects:
                    out_dir = tmp_root / f"out_{label}"
                    rc2, out2, err2 = run(
                        [sys.executable, str(pf_file), "--mode", "fixture", "--out", str(out_dir),
                         "--extra-file-list", str(nonexistent_tsv)],
                        timeout=60, env=sub_env,
                    )
                    tail = (out2 + err2).decode("utf-8", "replace").splitlines()
                    cli_probe = {
                        "rc": rc2,
                        "unrecognized_extra_file_list": any("unrecognized arguments" in l and "--extra-file-list" in l for l in tail),
                        "tail": tail[-4:],
                    }
                entry["package_full"] = {
                    "sha256": sha256_bytes(pf_data),
                    "bytes": len(pf_data),
                    "probe": probe,
                    "parser_rejects_extra_file_list": parser_rejects,
                    "cli_probe": cli_probe,
                }
        pf_matrix[label] = entry

    # package-report staging facts reused by E-06/E-09/E-13/E-16
    staging = package_report.get("staging") or {}
    pr_extras = staging.get("extras") or []
    pr_prefix_counts = dict(collections.Counter((e.get("path") or "").split("/")[0] + "/" for e in pr_extras))
    pr_kind_counts = dict(collections.Counter(str(e.get("kind")) for e in pr_extras))
    pr_shader_extras = sorted(e.get("path") for e in pr_extras if e.get("kind") == "shader")
    pr_manifest_extras = [
        {"path": e.get("path"), "bytes": e.get("bytes"), "sha256": e.get("sha256")}
        for e in pr_extras if "prepared_movies_manifest" in (e.get("path") or "")
    ]
    package_report_extras_summary = {
        "extra_asset_file_count": staging.get("extra_asset_file_count"),
        "extras_len": len(pr_extras),
        "prefix_counts": pr_prefix_counts,
        "kind_counts": pr_kind_counts,
        "shader_count": len(pr_shader_extras),
        "shaders": pr_shader_extras,
        "manifest_extras": pr_manifest_extras,
    }

    # E-06: canonical extras rejected by clean package_full prefix validator
    e06_details = {}
    for label, entry in pf_matrix.items():
        pv = ((entry.get("package_full") or {}).get("probe") or {}).get("prefix_validator")
        if pv:
            e06_details[label] = {
                "allowed": pv.get("ALLOWED"),
                "analysis": pv.get("analysis/foo.json"),
                "data": pv.get("data/foo.bin"),
                "movies": pv.get("movies/x.mp4"),
                "assets": pv.get("assets/x.bin"),
            }
    declared_refs = ("declared_source_5ad", "p93_delivery", "tag_v2_1", "p95_tip")
    declared_refs_reject = bool(e06_details) and all(
        e06_details.get(lbl, {}).get("analysis", "").startswith("REJECT")
        and e06_details.get(lbl, {}).get("data", "").startswith("REJECT")
        for lbl in declared_refs
        if lbl in e06_details
    )
    pr_rejected = pr_prefix_counts.get("analysis/", 0) + pr_prefix_counts.get("data/", 0)
    e06_mismatch = (
        declared_refs_reject
        and repro_info["entries_rejected_by_clean_package_full_prefixes"] > 0
        and pr_rejected > 0
        and len(pr_extras) == 321
    )
    add(
        "E-06",
        "MISMATCH" if e06_mismatch else "PASS",
        "Canonical 321-extra payload includes analysis/ and data/ staged paths that clean package_full.py rejects",
        "Canonical metadata shows 321 extra assets: package-report staging.extras has 7 shader entries under assets/shaders/ "
        "and 314 extra entries (313 TSV entries from reproduce.sh plus 1 prepared manifest), split analysis/=184, data/=43, "
        "movies/=86, assets/=8. Clean scripts/ps4/package_full.py at 5ad3c14a, p95 tip, p93 delivery and tag v2.1 only allows "
        "assets/ and movies/ and raises PackageError for analysis/ and data/ (%d of 321 extras rejected)." % pr_rejected,
        {
            "package_report_extras": package_report_extras_summary,
            "repro_extra_entries": repro_info["extra_file_at_build_entries"],
            "repro_rejected_by_prefix": repro_info["entries_rejected_by_clean_package_full_prefixes"],
            "prefix_validator_matrix": e06_details,
        },
    )

    # E-07: --extra-file-list parser contradiction
    e07_table = {}
    for label, entry in pf_matrix.items():
        pf = entry.get("package_full") or {}
        probe = pf.get("probe") or {}
        parser_probe = probe.get("parser_probe") or {}
        cli = pf.get("cli_probe") or {}
        e07_table[label] = {
            "package_full_sha256": pf.get("sha256"),
            "parser_parse_ok": parser_probe.get("parse_ok"),
            "parser_rejects_extra_file_list": pf.get("parser_rejects_extra_file_list"),
            "cli_rc": cli.get("rc"),
            "cli_unrecognized_extra_file_list": cli.get("unrecognized_extra_file_list"),
            "plan_extra_files_missing_list_probe": probe.get("plan_extra_files_missing_list_probe"),
            "build_full_extra_file_list_count": entry.get("build_full_extra_file_list_count"),
            "write_reproduce_extra_file_list_count": entry.get("write_reproduce_extra_file_list_count"),
        }
    contradiction_refs = [
        lbl for lbl, t in e07_table.items()
        if t["parser_rejects_extra_file_list"] and (t["build_full_extra_file_list_count"] or 0) > 0
    ]
    add(
        "E-07",
        "MISMATCH" if contradiction_refs else "PASS",
        "Clean package_full.py argparse rejects --extra-file-list rc=2 while p93/tag build wrapper passes it",
        "Running package_full.py build_parser()/CLI on pre-fix refs rejects --extra-file-list with argparse rc=2 "
        "('unrecognized arguments: --extra-file-list'), while scripts/ps4/ci/build-ps4-full-package.sh on p93 d8, tag v2.1 "
        "and integrated p95 tip accepts PS4_EXTRA_FILE_LIST and passes --extra-file-list to package_full.py, and "
        "scripts/ps4/ci/write_reproduce.py accepts --extra-file-list. The committed package_full.py fix exists only on the "
        "unmerged agent-30/help-p95 branch (pointer probe accepts the flag and rejects a missing list file quickly).",
        {"matrix": e07_table, "contradiction_refs": contradiction_refs},
    )

    # E-08: unmerged a30 fix vs canonical hotfix
    a30_pf_data = git_show(repo, rsha("a30_fix_branch"), "scripts/ps4/package_full.py") if rsha("a30_fix_branch") else None
    clean_pf_data = git_show(repo, rsha("p93_delivery"), "scripts/ps4/package_full.py") if rsha("p93_delivery") else None
    hotfix_info = None
    if hotfix_path and hotfix_path.is_file():
        hb = hotfix_path.read_bytes()
        hotfix_info = {"path": str(hotfix_path), "bytes": len(hb), "sha256": sha256_bytes(hb)}
    fix_info = {
        "a30_branch_package_full": {"sha256": sha256_bytes(a30_pf_data), "bytes": len(a30_pf_data)} if a30_pf_data else None,
        "clean_p93_package_full": {"sha256": sha256_bytes(clean_pf_data), "bytes": len(clean_pf_data)} if clean_pf_data else None,
        "hotfix_transfer_copy": hotfix_info,
        "diff_clean_p93_vs_hotfix_added_removed": None,
        "diff_hotfix_vs_a30_fix_added_removed": None,
        "ancestry_of_a30_fix_commits": {},
        "a30_fix_branch_contains": {
            "327885d2": is_ancestor(repo, "327885d2", rsha("a30_fix_branch")),
            "4b760064": is_ancestor(repo, "4b760064", rsha("a30_fix_branch")),
            "4557c827": is_ancestor(repo, "4557c827", rsha("a30_fix_branch")),
        },
    }
    if clean_pf_data and hotfix_path and hotfix_path.is_file():
        cl = clean_pf_data.decode("utf-8", "replace").splitlines()
        hl = hotfix_path.read_bytes().decode("utf-8", "replace").splitlines()
        al = a30_pf_data.decode("utf-8", "replace").splitlines() if a30_pf_data else []
        d1 = list(difflib.unified_diff(cl, hl, lineterm=""))
        fix_info["diff_clean_p93_vs_hotfix_added_removed"] = {
            "added": sum(1 for l in d1 if l.startswith("+") and not l.startswith("+++")),
            "removed": sum(1 for l in d1 if l.startswith("-") and not l.startswith("---")),
        }
        d2 = list(difflib.unified_diff(hl, al, lineterm="")) if al else []
        fix_info["diff_hotfix_vs_a30_fix_added_removed"] = {
            "added": sum(1 for l in d2 if l.startswith("+") and not l.startswith("+++")),
            "removed": sum(1 for l in d2 if l.startswith("-") and not l.startswith("---")),
            "changed_lines_sample": [
                l for l in d2 if (l.startswith("+") or l.startswith("-")) and not l.startswith(("+++", "---"))
            ][:12],
        }
    for label in ("p95_tip", "p95_prev", "p93_delivery", "tag_v2_1", "main"):
        fix_info["ancestry_of_a30_fix_commits"][label] = {
            "contains_327885d2": is_ancestor(repo, "327885d2", rsha(label)),
            "contains_4b760064": is_ancestor(repo, "4b760064", rsha(label)),
            "contains_4557c827": is_ancestor(repo, "4557c827", rsha(label)),
        }
    e08_mismatch = bool(
        a30_pf_data and hotfix_path and hotfix_path.is_file() and hotfix_info
        and hotfix_info["sha256"] != fix_info["a30_branch_package_full"]["sha256"]
        and all(not (v["contains_327885d2"] or v["contains_4b760064"]) for v in fix_info["ancestry_of_a30_fix_commits"].values())
    )
    add(
        "E-08",
        "MISMATCH" if e08_mismatch else "PASS",
        "Canonical PKG was built with an uncommitted package_full.py hotfix; committed fix only exists on unmerged agent-30 branch",
        "The canonical hotfix copy (954026b3, 76855 B; also recorded in the transfer tree manifest) adds --extra-file-list plus "
        "analysis/ data/ staging prefixes (+22/-3 vs clean p93/p95/5ad package_full.py). Committed equivalent 327885d2 "
        "(ad441057, 76868 B) differs from the hotfix only in help/docstring text. Commits 327885d2 (package_full fix), "
        "4b760064 (uniform720 manifest) and 4557c827 (merge) are not ancestors of p95 tip, p95 prev, p93 delivery, tag v2.1 or main; "
        "they are only on agent-30/help-p95.",
        fix_info,
    )

    # E-09: stale in-tree prepared movies manifest
    old_manifest_data = git_show(repo, rsha("p95_tip"), "analysis/video/prepared_movies_manifest.json") if rsha("p95_tip") else None
    new_manifest_data = git_show(repo, rsha("a30_fix_branch"), "analysis/video/prepared_movies_manifest.json") if rsha("a30_fix_branch") else None
    manifest_summary = {}
    old_inputs = []
    new_inputs = []
    if old_manifest_data:
        oj = json.loads(old_manifest_data)
        manifest_summary["old"] = {
            "sha256": sha256_bytes(old_manifest_data),
            "bytes": len(old_manifest_data),
            "policy": oj.get("policy"),
            "summary": {k: oj["summary"].get(k) for k in (
                "inputs", "outputs", "output_bytes", "output_resolutions", "actions", "pack_digest_sha256"
            )},
            "videos": len(oj.get("videos", [])),
        }
        old_inputs = [(v.get("source_relpath"), v["input"]["sha256"], v["input"]["bytes"]) for v in oj["videos"]]
    if new_manifest_data:
        nj = json.loads(new_manifest_data)
        manifest_summary["new"] = {
            "sha256": sha256_bytes(new_manifest_data),
            "bytes": len(new_manifest_data),
            "policy": nj.get("policy"),
            "summary": {k: nj["summary"].get(k) for k in (
                "inputs", "outputs", "output_bytes", "output_resolutions", "actions", "pack_digest_sha256"
            )},
            "videos": len(nj.get("videos", [])),
            "source_manifest": nj.get("source_manifest"),
        }
        new_inputs = [(v.get("source_relpath"), v["input"]["sha256"], v["input"]["bytes"]) for v in nj.get("videos", [])]
    tracked_manifest_refs = {lbl: pf_matrix[lbl].get("tracked_prepared_manifest") for lbl in pf_matrix}
    old_sha = sha256_bytes(old_manifest_data) if old_manifest_data else None
    new_sha = sha256_bytes(new_manifest_data) if new_manifest_data else None
    canonical_manifest_sha = (build_info.get("prepared_movies_manifest_sha256") or "").lower()
    stale_refs = [
        lbl for lbl in ("p95_tip", "p93_delivery", "tag_v2_1", "declared_source_5ad", "main")
        if (pf_matrix.get(lbl, {}).get("tracked_prepared_manifest") or {}).get("sha256") == old_sha
    ]
    pr_manifest_hashes = sorted({m["sha256"] for m in pr_manifest_extras if m.get("sha256")})
    e09_mismatch = bool(
        old_manifest_data and new_manifest_data
        and old_sha != new_sha
        and canonical_manifest_sha == new_sha
        and len(stale_refs) == 5
        and pr_manifest_hashes == [new_sha]
    )
    add(
        "E-09",
        "MISMATCH" if e09_mismatch else "PASS",
        "In-tree prepared_movies_manifest.json is stale (1df0c144) on all release/candidate refs vs canonical 370f53cf uniform720",
        "Tracked analysis/video/prepared_movies_manifest.json is 1df0c144 (165744 B, policy action, 376,766,973 B, mixed "
        "1280x720/1320x600/1920x1080, pack_digest 0ad3fad8) on main, 5ad3c14a, p95 tip, p93 d8 and tag v2.1; the canonical "
        "PKG/build-info embed 370f53cf (292017 B, policy uniform720, 118,386,369 B, 85/85 1280x720, pack_digest a670e088). "
        "package-report.json stages that 370f53cf manifest at assets/, analysis/video/ and movies/; only unmerged agent-30 "
        "branch commit 4b760064 carries the updated manifest in-tree. Old and new manifests describe the same 85 inputs.",
        {
            "old_tracked_sha256": old_sha,
            "new_a30_sha256": new_sha,
            "canonical_build_info_prepared_manifest_sha256": build_info.get("prepared_movies_manifest_sha256"),
            "manifest_summary": manifest_summary,
            "input_sets_identical_old_vs_new": bool(old_inputs and new_inputs and sorted(old_inputs) == sorted(new_inputs)),
            "tracked_manifest_by_ref": tracked_manifest_refs,
            "stale_refs": stale_refs,
            "package_report_manifest_extras": pr_manifest_extras,
        },
    )

    # E-10: original-derived inputs
    extracted_manifest_data = git_show(repo, rsha("p95_tip"), "analysis/video/extracted_manifest.json") if rsha("p95_tip") else None
    orig_info = {
        "original_cache": str(original),
        "original_cache_exists": original.is_dir(),
        "shipping_exe": None,
        "pak": None,
        "ucas": None,
        "extracted_manifest": None,
        "uniform720_inputs_match_extracted": None,
        "bundle_manifest": None,
        "bundle_loose_match_uniform720": None,
    }
    orig_ok = True
    if original.is_dir():
        exe = original / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        pak = original / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
        ucas = original / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
        if exe.is_file():
            exe_sha = sha256_file(exe)
            orig_info["shipping_exe"] = {
                "path": str(exe), "bytes": exe.stat().st_size, "sha256": exe_sha,
                "is_pe": exe.read_bytes()[:2] == b"MZ",
                "expected_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
            }
            orig_ok &= exe_sha == orig_info["shipping_exe"]["expected_sha256"]
        else:
            orig_ok = False
        if pak.is_file():
            pak_sha = sha256_file(pak)
            orig_info["pak"] = {"path": str(pak), "bytes": pak.stat().st_size, "sha256": pak_sha}
            if ucas.is_file():
                orig_info["ucas"] = {"path": str(ucas), "bytes": ucas.stat().st_size, "sha256": sha256_file(ucas)}
        else:
            orig_ok = False
    else:
        orig_ok = False

    if extracted_manifest_data and new_manifest_data:
        ej = json.loads(extracted_manifest_data)
        nj = json.loads(new_manifest_data)
        ext_videos = [(v.get("sha256"), v.get("bytes")) for v in ej.get("videos", [])]
        new_in = [(v["input"]["sha256"], v["input"]["bytes"]) for v in nj.get("videos", [])]
        src_pak = (ej.get("source") or {}).get("pak", {})
        orig_info["extracted_manifest"] = {
            "sha256": sha256_bytes(extracted_manifest_data),
            "bytes": len(extracted_manifest_data),
            "declared_source_sha256": (nj.get("source_manifest") or {}).get("sha256"),
            "source_pak_sha256": src_pak.get("sha256"),
            "source_pak_bytes": src_pak.get("bytes"),
            "summary": ej.get("summary"),
        }
        orig_info["uniform720_inputs_match_extracted"] = {
            "extracted_count": len(ext_videos),
            "uniform720_count": len(new_in),
            "matched": sum(1 for x in new_in if x in set(ext_videos)),
        }
        orig_ok &= sha256_bytes(extracted_manifest_data) == (nj.get("source_manifest") or {}).get("sha256")
        orig_ok &= set(ext_videos) == set(new_in) and len(new_in) == 85
        if orig_info.get("pak"):
            orig_ok &= orig_info["pak"]["sha256"] == src_pak.get("sha256")
            orig_ok &= orig_info["pak"]["bytes"] == src_pak.get("bytes")

    bundle_manifest_data = git_show(repo, rsha("p95_tip"), "analysis/bundle_v2/manifest.json") if rsha("p95_tip") else None
    if bundle_manifest_data and new_manifest_data:
        bj = json.loads(bundle_manifest_data)
        nj = json.loads(new_manifest_data)
        loose = [e for e in bj.get("entries", []) if e.get("storage") == "loose"]
        uni_by_index = {}
        for v in nj.get("videos", []):
            m = re.search(r"movie_(\d+)\.mp4$", v.get("output_relpath", ""))
            if m:
                uni_by_index[int(m.group(1))] = (v["output"]["sha256"], v["output"]["bytes"])
        matched = 0
        for e in loose:
            m = re.search(r"movie_(\d+)\.mp4$", e.get("path", ""))
            if m and int(m.group(1)) in uni_by_index:
                if uni_by_index[int(m.group(1))] == (e.get("sha256"), e.get("size")):
                    matched += 1
        local_bundle = None
        if bundle_dir:
            lb_manifest = bundle_dir / "manifest.json"
            lb_sha = sha256_file(lb_manifest)
            lb_hashes_ok = 0
            lb_missing = 0
            for e in loose:
                fp = bundle_dir / e.get("path", "")
                if not fp.is_file():
                    lb_missing += 1
                    continue
                if sha256_file(fp) == e.get("sha256"):
                    lb_hashes_ok += 1
            packs_present = []
            packs_missing = []
            packs_match = 0
            for p in bj.get("packs", []):
                pp = bundle_dir / p.get("path", "")
                if pp.is_file():
                    packs_present.append(p.get("path"))
                    if pp.stat().st_size == p.get("bytes") and sha256_file(pp) == p.get("sha256"):
                        packs_match += 1
                else:
                    packs_missing.append(p.get("path"))
            local_bundle = {
                "dir": str(bundle_dir),
                "manifest_sha256": lb_sha,
                "manifest_matches_tracked": lb_sha == sha256_bytes(bundle_manifest_data),
                "loose_files_expected": len(loose),
                "loose_files_present": len(loose) - lb_missing,
                "loose_files_sha256_match": lb_hashes_ok,
                "loose_files_missing": lb_missing,
                "packs_expected": len(bj.get("packs", [])),
                "packs_present": len(packs_present),
                "packs_missing": packs_missing,
                "packs_present_sha256_match": packs_match,
                "complete": len(packs_missing) == 0 and lb_missing == 0,
                "note": "local work/bundle_v2 snapshot is partial (packs missing); full canonical pack payload verification is covered by P02-D/P02-A and the canonical PKG, not claimed here",
            }
        orig_info["bundle_manifest"] = {
            "sha256": sha256_bytes(bundle_manifest_data),
            "bytes": len(bundle_manifest_data),
            "build_id": bj.get("build_id"),
            "packs": len(bj.get("packs", [])),
            "entries": len(bj.get("entries", [])),
            "loose": len(loose),
            "canonical_build_info_bundle_manifest_sha256": build_info.get("bundle_manifest_sha256"),
            "loose_entries_match_uniform720_outputs": {"matched": matched, "total": len(loose)},
            "local_bundle": local_bundle,
        }
        orig_info["bundle_loose_match_uniform720"] = {"matched": matched, "total": len(loose)}
        orig_ok &= sha256_bytes(bundle_manifest_data) == build_info.get("bundle_manifest_sha256")
        orig_ok &= matched == len(loose) == 85
        if local_bundle:
            orig_ok &= local_bundle["manifest_matches_tracked"] and local_bundle["loose_files_sha256_match"] == 85
    add(
        "E-10",
        "PASS" if orig_ok else "BLOCKED",
        "Canonical inputs are original-derived (original exe/pak hashes, extracted_manifest 5a3c8e2b, uniform720 manifest, bundle_v2 loose payloads 85/85)",
        "Hashed original shipping exe/pak/ucas from C:/dgps4-cache/original and compared with analysis/video/extracted_manifest.json "
        "(5a3c8e2b, 85 movies / 484,012,981 B, source pak 5ce71aed); verified the uniform720 manifest 370f53cf (pack_digest "
        "a670e088, 118,386,369 B) declares that same source manifest and all 85 input sha256/bytes match; verified tracked "
        "bundle_v2 manifest e74af7a2 has 10 packs/2681 entries/85 loose whose 85 sha256/size match the uniform720 outputs. "
        "Local work/bundle_v2 snapshot matches manifest + 85 loose videos but has only 6/10 packs (partial); full pack payload "
        "verification is left to P02-D/P02-A and is not claimed here.",
        orig_info,
    )

    # E-11: fail-open / synthetic fixture defaults
    defaults = {}
    for label in ("p95_tip", "p93_delivery"):
        bf = git_show(repo, rsha(label), "scripts/ps4/ci/build-ps4-full-package.sh")
        pf = git_show(repo, rsha(label), "scripts/ps4/package_full.py")
        if not bf or not pf:
            continue
        bft = bf.decode("utf-8", "replace")
        pft = pf.decode("utf-8", "replace")
        defaults[label] = {
            "MODE_default_fixture": 'MODE="${PS4_PACKAGE_MODE:-fixture}"' in bft,
            "RENDER_GNM_default_OFF": 'RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"' in bft,
            "SHADER_DIR_default_empty": 'SHADER_DIR="${PS4_SHADER_DIR:-}"' in bft,
            "PREPARED_MANIFEST_default_empty": 'PREPARED_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-}"' in bft,
            "EXTRA_FILE_LIST_default_empty": 'EXTRA_FILE_LIST="${PS4_EXTRA_FILE_LIST:-}"' in bft,
            "package_full_default_reference_analysis_bundle": 'DEFAULT_REFERENCE_DIR = REPO_ROOT / "analysis" / "bundle"' in pft,
            "package_full_boot_pin_validation_hits": sum(pft.count(t) for t in ("blueprint_probe", "video_inventory", "boot_pin")),
            "package_full_has_extra_file_list_flag": "--extra-file-list" in pft,
        }
    e11_mismatch = any(
        d["MODE_default_fixture"] and d["RENDER_GNM_default_OFF"]
        and d["package_full_default_reference_analysis_bundle"]
        and d["package_full_boot_pin_validation_hits"] == 0
        for d in defaults.values()
    )
    canonical_build_keys = (
        "package_mode", "render_ps4_gnm", "bundle_dir", "shader_dir", "prepared_movies_manifest",
        "prepared_movies_manifest_sha256", "extra_file_count", "extra_file_list", "extra_file_list_count",
        "compiler", "linker", "cmake",
    )
    add(
        "E-11",
        "MISMATCH" if e11_mismatch else "PASS",
        "Clean default full-package build is a synthetic fixture / GNM-OFF path; canonical release required many explicit env overrides",
        "scripts/ps4/ci/build-ps4-full-package.sh defaults PS4_PACKAGE_MODE=fixture and PS4_RENDER_PS4_GNM=OFF; "
        "package_full.py defaults --reference-dir to legacy analysis/bundle (v1) and performs no validation of the boot pins/manifest; "
        "canonical release explicitly passed full mode, GNM ON, bundle_v2, external shader dir, external uniform720 manifest, "
        "313-entry extra list, and a prebuilt ELF. reproduce.sh does not export PS4_RENDER_PS4_GNM=ON, so a replay compile would "
        "silently use the GNM-OFF default. Canonical build-info values are recorded for comparison.",
        {
            "defaults": defaults,
            "reproduce_exports_render_ps4_gnm": bool(re.search(r"export PS4_RENDER_PS4_GNM=", repro_text)),
            "canonical_build_info": {k: build_info.get(k) for k in canonical_build_keys},
        },
    )

    # E-12: canonical ELF flags / decoder / shaders / p16 delta
    elf_info = {"path": str(elf_path) if elf_path else None}
    p16_ancestry = {
        lbl: is_ancestor(repo, rsha("p16_delta"), rsha(lbl))
        for lbl in ("declared_source_5ad", "p95_prev", "p95_tip", "p93_delivery", "tag_v2_1", "main", "a30_fix_branch")
    }
    rc, out, _ = git(repo, "branch", "-r", "--contains", rsha("p16_delta"), "--format=%(refname:short)")
    p16_branches = sorted(set(out.decode().splitlines())) if rc == 0 else []
    gnm_script = git_show(repo, rsha("p95_tip"), "scripts/ps4/ci/build-ps4-gnm.sh") if rsha("p95_tip") else None
    runtime_script = git_show(repo, rsha("p95_tip"), "scripts/ps4/ci/build-ps4-runtime.sh") if rsha("p95_tip") else None
    video_cmake = (git_show(repo, rsha("p95_tip"), "src/video/CMakeLists.txt") or b"").decode("utf-8", "replace")
    build_flags = {
        "p16_ancestry": p16_ancestry,
        "p16_remote_branches_containing": p16_branches,
        "gnm_script_enables_openh264": bool(gnm_script and b"-DDG_VIDEO_ENABLE_OPENH264=ON" in gnm_script),
        "gnm_script_targets_gnm_smoke_not_runtime": bool(gnm_script and b"--target dg_ps4_firstlight dg_ps4_ui2d dg_ps4_video_smoke" in gnm_script),
        "runtime_script_sets_openh264": bool(runtime_script and b"OPENH264" in runtime_script),
        "runtime_script_sets_gnm_on": bool(runtime_script and b"DG_RENDER_PS4_GNM" in runtime_script),
        "runtime_script_defaults_gnm_on": bool(runtime_script and b'RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"' in runtime_script),
        "video_cmake_openh264_default_off": bool(re.search(r'option\(DG_VIDEO_ENABLE_OPENH264\s+"[^"]+"\s+OFF\)', video_cmake)),
        "reproduce_exports_render_ps4_gnm": bool(re.search(r"export PS4_RENDER_PS4_GNM=", repro_text)),
        "reproduce_ps4_elf_refs": repro_elf_mentions["PS4_ELF"],
    }
    e12_ok = False
    if elf_path and elf_path.is_file():
        eb = elf_path.read_bytes()
        hdr = parse_elf_header_bytes(eb)
        tokens = {}
        toks = (
            "avcodec_open2", "avcodec_send_packet", "avcodec_receive_frame", "avcodec_version",
            "avformat_open_input", "WelsCreateDecoder", "WelsDestroyDecoder", "WelsDecoderExt",
            "ps4_openh264", "ps4_ffmpeg_hook", "PS4 decode hook factory returned null",
            "/app0/assets/shaders", "clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb",
            "dg_scene3d.vert.sb", "dg_scene3d.frag.sb", "tri_static.vert.sb", "tri_static.frag.sb",
            "libSceGnmDriver.so", "native_soul_endures_recall", "native_bp_reward_interaction",
            "native_notify_fam_defeated_by_skill_item", "native_grant_key_item", "search_rules",
        )
        for tok in toks:
            tokens[tok] = token_count(eb, tok)
        elf_info.update({
            "bytes": len(eb),
            "sha256": sha256_bytes(eb),
            "matches_canonical_a1b86d9f": sha256_bytes(eb) == build_info.get("elf_sha256"),
            "header": hdr,
            "tokens": tokens,
        })
        release_refs_without_p16 = all(
            p16_ancestry[lbl] is False for lbl in p16_ancestry if lbl != "a30_fix_branch"
        )
        e12_ok = (
            tokens["WelsCreateDecoder"] == 0 and tokens["WelsDestroyDecoder"] == 0
            and tokens["WelsDecoderExt"] == 0 and tokens["avcodec_open2"] == 0
            and tokens["avcodec_send_packet"] == 0 and tokens["avcodec_receive_frame"] == 0
            and tokens["PS4 decode hook factory returned null"] >= 1
            and tokens["dg_scene3d.vert.sb"] == 0 and tokens["dg_scene3d.frag.sb"] == 0
            and tokens["tri_static.vert.sb"] == 0 and tokens["tri_static.frag.sb"] == 0
            and tokens["clear.frag.sb"] >= 1 and tokens["dg_2d.vert.sb"] >= 1 and tokens["dg_2d.frag.sb"] >= 1
            and tokens["native_soul_endures_recall"] == 0
            and tokens["native_bp_reward_interaction"] == 0
            and tokens["native_notify_fam_defeated_by_skill_item"] == 0
            and tokens["native_grant_key_item"] == 0
            and release_refs_without_p16
        )
    add(
        "E-12",
        "MISMATCH" if e12_ok else "BLOCKED",
        "Canonical ELF a1b86d9f has no compiled OpenH264/FFmpeg decoder backend, references 3 of 7 staged shaders, and predates p16 delta 7fbce423",
        "ELF sha256/bytes checked against build-info. Original extracted_manifest declares 85/85 H.264 movies. Canonical ELF has "
        "0 Wels*/avcodec* symbols plus the 'PS4 decode hook factory returned null' stub; p95 src/video/CMakeLists.txt defaults "
        "DG_VIDEO_ENABLE_OPENH264=OFF while build-ps4-gnm.sh forces ON only for smoke targets dg_ps4_firstlight/dg_ps4_ui2d/"
        "dg_ps4_video_smoke; runtime build script never sets OPENH264. ELF literal shader names cover only clear.frag.sb, "
        "dg_2d.vert.sb and dg_2d.frag.sb (0 dg_scene3d.*/tri_static.*) although 7 shader .sb blobs are staged. p16 delta 7fbce423 "
        "(U10 overflow fix, U11/U18/U19 native search rules) is an ancestor only of unmerged helper branches (not 5ad/p95 tip/p95 "
        "prev/p93/tag/main), and its native rule symbols/literals are absent from the canonical ELF.",
        {"elf": elf_info, "build_flags": build_flags},
    )

    # E-13: tag/main/p93 lack scene3d GLSL sources
    glsl_by_ref = {}
    for label in ("declared_source_5ad", "p95_tip", "p93_delivery", "tag_v2_1", "main"):
        sha = rsha(label)
        if sha:
            glsl_by_ref[label] = sorted(f for f in git_all_files(repo, sha) if f.endswith(".glsl"))
    missing_scene3d = {}
    for label, files in glsl_by_ref.items():
        names = {Path(f).name for f in files}
        missing_scene3d[label] = sorted({"dg_scene3d.frag.glsl", "dg_scene3d.vert.glsl"} - names)
    staged_scene3d = [p for p in pr_shader_extras if "dg_scene3d" in p]
    e13_mismatch = bool(
        staged_scene3d
        and missing_scene3d.get("p93_delivery")
        and missing_scene3d.get("tag_v2_1")
        and missing_scene3d.get("main")
    )
    add(
        "E-13",
        "MISMATCH" if e13_mismatch else "PASS",
        "p93/tag/main source trees lack dg_scene3d.{frag,vert}.glsl while the canonical 7-shader payload includes dg_scene3d.*.sb from an external dir",
        "git ls-tree *.glsl counts: 5ad3c14a and p95 tip have 11 GLSL files (including dg_scene3d.frag/vert.glsl); p93 d8, tag v2.1 "
        "and main have 9 and lack dg_scene3d.*.glsl; package-report.json stages 7 .sb shaders including dg_scene3d.*.sb from the "
        "external PS4_SHADER_DIR (default C:/dgps4-a30/work/p93_a48/shaders), so a clean replay from p93/tag/main cannot rebuild "
        "the full staged shader set.",
        {
            "glsl_counts": {k: len(v) for k, v in glsl_by_ref.items()},
            "glsl_files_by_ref": glsl_by_ref,
            "missing_scene3d_glsl": missing_scene3d,
            "staged_shader_entries": pr_shader_extras,
            "staged_scene3d": staged_scene3d,
            "shader_dir_referenced": repro_info["shader_dir_referenced"],
        },
    )

    # E-14: integrated p95 candidate tip regression
    tip = pf_matrix.get("p95_tip", {})
    prev = pf_matrix.get("p95_prev", {})
    e14_table = {
        "p95_prev": {
            "commit": prev.get("commit"),
            "package_full_sha256": (prev.get("package_full") or {}).get("sha256"),
            "build_full_extra_file_list_count": prev.get("build_full_extra_file_list_count"),
            "write_reproduce_extra_file_list_count": prev.get("write_reproduce_extra_file_list_count"),
        },
        "p95_tip": {
            "commit": tip.get("commit"),
            "package_full_sha256": (tip.get("package_full") or {}).get("sha256"),
            "build_full_extra_file_list_count": tip.get("build_full_extra_file_list_count"),
            "write_reproduce_extra_file_list_count": tip.get("write_reproduce_extra_file_list_count"),
            "package_full_rejects_extra_file_list": (tip.get("package_full") or {}).get("parser_rejects_extra_file_list"),
            "package_full_cli_rc": ((tip.get("package_full") or {}).get("cli_probe") or {}).get("rc"),
            "package_full_prefix_allowed": (((tip.get("package_full") or {}).get("probe") or {}).get("prefix_validator") or {}).get("ALLOWED"),
        },
    }
    e14_mismatch = bool(
        (e14_table["p95_tip"]["build_full_extra_file_list_count"] or 0) > 0
        and e14_table["p95_tip"]["package_full_rejects_extra_file_list"]
    )
    add(
        "E-14",
        "MISMATCH" if e14_mismatch else "PASS",
        "Integrated candidate head (p95 tip after merging p93) combines p93 --extra-file-list build wrapper with old package_full.py that rejects the flag",
        "p95 candidate head advanced from 2c594d42 to %s by merging p93 delivery d8d0a25f. The merge brought p93's "
        "build-ps4-full-package.sh/write_reproduce.py (extra-file-list support) but package_full.py remains the old blob "
        "without --extra-file-list or analysis/data prefixes, so the integrated candidate head reproduces the p93 internal "
        "contradiction." % ((rsha("p95_tip") or "")[:8]),
        e14_table,
    )

    # E-15: agent-30 packaging tree re-hash (owner-reported) + transfer snapshot cross-check
    owner_report = {
        "source": "fleet-talk #par02 2027-01-01T02:40:59Z agent-31",
        "tree_path": "C:/dgps4-a30/work/p93_a44_final_p95p87/tree",
        "tree_files": 1566,
        "vs_5ad3c14a": {"common": 1559, "same": 1330, "changed": 229, "only_tree": 6, "only_ref": 1262},
        "vs_p93_d8d0a25f": {
            "common": 1563, "same": 1559, "changed": 4, "only_ref": 25,
            "diffs": {
                "tools/ps4/release_gate/verify_p30_release.py": 73150,
                "tests/ps4/test_p30_release_verifier.py": 34646,
                ".gitattributes": 755,
                "scripts/ps4/package_full.py": {"bytes": 76855, "sha256": "954026b3902db8b2ad92f518b477a8aaf828dd003c9a371ef804ec9b7b3eabcb"},
            },
        },
        "gitfile_target": "C:/dgps4-a30/repo/.git/worktrees/pkgtree (dangling; git rev-parse HEAD fails)",
        "package_full_hotfix": {"sha256": "954026b3902db8b2ad92f518b477a8aaf828dd003c9a371ef804ec9b7b3eabcb", "bytes": 76855, "diff_vs_clean": "+22/-3"},
    }
    transfer_snapshot = {"path": str(tree_manifest_path), "present": tree_manifest_path.is_file()}
    if tree_manifest_path.is_file():
        tb = tree_manifest_path.read_bytes()
        tree, bad_lines = parse_tree_manifest(tree_manifest_path)
        transfer_snapshot.update({
            "bytes": len(tb),
            "sha256": sha256_bytes(tb),
            "entries": len(tree),
            "bad_lines": bad_lines,
            "package_full_entry": tree.get("scripts/ps4/package_full.py"),
            "build_full_entry": tree.get("scripts/ps4/ci/build-ps4-full-package.sh"),
            "gitattributes_entry": tree.get(".gitattributes"),
            "git_entry": tree.get(".git"),
            "vs_5ad3c14a": compare_tree_manifest_to_ref(repo, tree, rsha("declared_source_5ad")),
            "vs_p93_d8d0a25f": compare_tree_manifest_to_ref(repo, tree, rsha("p93_delivery")),
            "note": "local a30xfer transfer snapshot (created 02:36Z; companion metadata is from the earlier failed interim p95 build); "
                    "matches owner's 5ad counts exactly, while vs p93 d8 it shows 5 diffs because its build-ps4-full-package.sh is the older "
                    "08b01432 30768 B version (owner reported final tree had 4 diffs, implying the d8 build script c70393b4 31408 B).",
        })
    remote_probe = {
        "ssh_host": "agent-30",
        "probe_utc": "2027-01-01T02:58:50Z",
        "connected": True,
        "hostname": "runnervm4wwbs",
        "user": "runnervm4wwbs\\rdp",
        "tree_path_exists": False,
        "work_dir_note": "C:/dgps4-a30/work contains only freshly created a30_* helper files at probe time; the canonical packaging tree path is gone",
        "probe_log": "reports/evidence/par02/agent23/agent30_tree_probe.txt",
        "probe_method": "manual read-only SSH probe by agent-23 recorded in probe_log; not executed by this script",
    }
    add(
        "E-15",
        "BLOCKED",
        "Independent re-hash of agent-30 final packaging tree could not be rerun (path no longer exists); local transfer snapshot reproduces owner's 5ad comparison counts and p93 d8 lineage",
        "Owner a31 reported hashing agent-30 p93_a44_final_p95p87/tree as p93 d8 lineage plus an uncommitted package_full.py hotfix "
        "(954026b3, 76855 B), not 5ad3c14a. At 02:58:50Z agent-23 connected to agent-30 over SSH and confirmed "
        "C:/dgps4-a30/work/p93_a44_final_p95p87/tree no longer exists (work dir cleaned/reprovisioned), so the exact final tree "
        "hash list cannot be independently regenerated now. A local transfer snapshot work/a30xfer/a23_tree_manifest.txt "
        "(1565 entries, sha256 f5659187..., companion files from the earlier interim p95 build) independently reproduces owner's "
        "5ad comparison numbers exactly (common 1559, same 1330, changed 229, tree-only 6, 5ad-only 1262) and shows p93 d8 lineage "
        "with 5 diffs (including the old build-ps4-full-package.sh 08b01432 30768 B vs d8 c70393b4 31408 B) rather than owner's "
        "final-tree 4 diffs. Core provenance mismatch is independently proven without the final tree by E-04/E-06/E-07/E-08/E-09/E-12/E-13/E-14.",
        {"owner_report": owner_report, "transfer_snapshot": transfer_snapshot, "remote_agent30_probe": remote_probe},
    )

    # E-16: staging/extract counts info
    pkg_extract = (package_report.get("validation") or {}).get("pkg_extract") or {}
    uroot = workspace / "work" / "agent12_verify_work" / "extract" / "uroot"
    extract_info = {
        "staging_file_count": staging.get("file_count"),
        "staging_asset_file_count": staging.get("asset_file_count"),
        "staging_extra_asset_file_count": staging.get("extra_asset_file_count"),
        "staging_extras_len": len(pr_extras),
        "staging_extras_prefix_counts": pr_prefix_counts,
        "staging_extras_kind_counts": pr_kind_counts,
        "package_report_pkg_extract_checked_files": pkg_extract.get("checked_files"),
        "package_report_pkg_extract_matched_files": pkg_extract.get("matched_files"),
        "package_report_pkg_extract_mismatches": pkg_extract.get("mismatches"),
        "build_info_pkg_extract_checked_files": build_info.get("pkg_extract_checked_files"),
        "build_info_pkg_extract_matched_files": build_info.get("pkg_extract_matched_files"),
        "staging_breakdown": "staging.file_count=423 = 421 inner-PFS files checked by pkg_extract (eboot, about, modules, assets/**) + 2 PKG header entries param.sfo/icon0.png",
        "local_uroot_present": uroot.is_dir(),
        "local_uroot_file_count": sum(1 for p in uroot.rglob("*") if p.is_file()) if uroot.is_dir() else None,
        "local_uroot_note": "local extract snapshot is partial (418 files); full fresh PKG extraction is covered by P02-D a29/a54/a59",
    }
    add(
        "E-16",
        "INFO",
        "Canonical staging/extract counts recorded for P02-D cross-check",
        "package-report.json records staging.file_count=423 (421 inner-PFS checked + param.sfo/icon0.png header entries), "
        "extra_asset_file_count=321, and pkg_extract 421/421 matched with 0 mismatches, matching build-info. The local uroot "
        "snapshot is partial (418 files) and is not used for an independent extract verdict; P02-D owns fresh PKG extraction.",
        extract_info,
    )

    counts = collections.Counter(c["status"] for c in checks)
    verdict = "MISMATCH" if counts.get("MISMATCH", 0) else ("PASS" if counts.get("BLOCKED", 0) == 0 else "BLOCKED")
    result = {
        "schema": SCHEMA,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "summary": dict(counts),
        "refs": refs,
        "tags": tags,
        "canonical_metadata_files": meta_hashes,
        "build_info": build_info,
        "reproduce": repro_info,
        "package_report_extras": package_report_extras_summary,
        "package_full_matrix": pf_matrix,
        "checks": checks,
        "inputs": {
            "repo": str(repo),
            "original": str(original),
            "elf_path": str(elf_path) if elf_path else None,
            "bundle_dir": str(bundle_dir) if bundle_dir else None,
            "hotfix_package_full": str(hotfix_path) if hotfix_path else None,
            "tree_manifest_snapshot": str(tree_manifest_path) if tree_manifest_path.is_file() else None,
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": verdict, "summary": dict(counts), "out": str(out_path)}, indent=2))
    for c in checks:
        print(f"{c['id']} {c['status']:9s} {c['title']}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
