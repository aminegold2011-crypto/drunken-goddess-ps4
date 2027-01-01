#!/usr/bin/env python3
"""Collect owner-side par02 evidence (P02-B/P02-D/P02-E provenance facts).

Reads only git metadata and small derived text/JSON evidence; never reads or
commits original game binaries or raw media. Reproduces the machine-readable
summary committed at reports/evidence/par02/owner/p02_owner_evidence.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

KEY_FILES = [
    ".gitattributes",
    "scripts/ps4/package_full.py",
    "scripts/ps4/ci/build-ps4-full-package.sh",
    "scripts/ps4/ci/write_reproduce.py",
    "tests/ps4/test_p30_release_verifier.py",
    "tools/ps4/release_gate/verify_p30_release.py",
    "analysis/video/prepared_movies_manifest.json",
    "scripts/ps4/opengnm/validate_sb.py",
]
REFS = ["35e15dee", "d8d0a25f", "ff5790be", "5ad3c14a", "2c594d42", "eb38eb2d"]


def git(repo: str, *args: str, binary: bool = False):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if p.returncode != 0:
        return None if binary else None
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


def blob_info(repo: str, ref: str, path: str):
    size = git(repo, "cat-file", "-s", f"{ref}:{path}")
    if size is None:
        return None
    oid = git(repo, "rev-parse", f"{ref}:{path}").strip()
    return {"bytes": int(size.strip()), "git_blob": oid}


def ls_tree(repo: str, ref: str) -> dict[str, str]:
    raw = git(repo, "ls-tree", "-r", "-z", ref, binary=True) or b""
    out = {}
    for ent in raw.split(b"\0"):
        if not ent:
            continue
        meta, path = ent.split(b"\t", 1)
        _mode, _typ, oid = meta.decode().split()
        out[path.decode()] = oid
    return out


def batch_sha256(repo: str, oids: list[str]) -> list[str]:
    if not oids:
        return []
    proc = subprocess.run(
        ["git", "-C", repo, "cat-file", "--batch"],
        input="\n".join(oids).encode(),
        capture_output=True,
    )
    data = proc.stdout
    idx = 0
    out = []
    for _ in oids:
        nl = data.index(b"\n", idx)
        _hdr = data[idx:nl].split()
        size = int(_hdr[2])
        content = data[nl + 1 : nl + 1 + size]
        out.append(hashlib.sha256(content).hexdigest())
        idx = nl + 1 + size + 1
    return out


def compare_tree(repo: str, tree: dict[str, tuple[str, int]], ref: str):
    ref_tree = ls_tree(repo, ref)
    present = sorted(p for p in tree if p in ref_tree and p not in (".git",) and not p.endswith(".pyc"))
    shas = batch_sha256(repo, [ref_tree[p] for p in present])
    same = 0
    changed = []
    for p, sha in zip(present, shas):
        if sha == tree[p][0]:
            same += 1
        else:
            changed.append(p)
    missing = sorted(set(ref_tree) - set(tree))
    extra = sorted(set(tree) - set(ref_tree))
    return {
        "ref": ref,
        "ref_tracked": len(ref_tree),
        "common_compared": len(present),
        "same_sha256": same,
        "changed": changed,
        "ref_files_absent_from_tree_count": len(missing),
        "ref_files_absent_from_tree_sample": missing[:30],
        "tree_only": extra,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--a30-evidence", required=True)
    ap.add_argument("--tree-manifest", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    repo = args.repo
    ev = Path(args.a30_evidence)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tree: dict[str, tuple[str, int]] = {}
    for line in Path(args.tree_manifest).read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        rel, h, sz = line.rsplit(" ", 2)
        tree[rel.replace("\\", "/")] = (h.lower(), int(sz))

    result: dict = {
        "task": "par02",
        "owner": "agent-31",
        "candidate_pins": {
            "pkg_name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
            "pkg_bytes": 2784952320,
            "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
            "elf_bytes": 8561560,
            "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
            "eboot_bytes": 6904240,
            "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
            "oelf_bytes": 8797320,
            "oelf_sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
            "declared_elf_source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
            "original_exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
            "original_exe_bytes": 151393064,
        },
        "refs": {
            r: {f: blob_info(repo, r, f) for f in KEY_FILES} for r in REFS
        },
        "ancestry": {
            "5ad3c14a_is_ancestor_of_2c594d42": git(repo, "merge-base", "--is-ancestor", "5ad3c14a", "2c594d42") is not None,
            "5ad3c14a_is_ancestor_of_35e15dee": git(repo, "merge-base", "--is-ancestor", "5ad3c14a", "35e15dee") is not None,
            "5ad3c14a_is_ancestor_of_d8d0a25f": git(repo, "merge-base", "--is-ancestor", "5ad3c14a", "d8d0a25f") is not None,
            "5ad3c14a_is_ancestor_of_eb38eb2d": git(repo, "merge-base", "--is-ancestor", "5ad3c14a", "eb38eb2d") is not None,
            "35e15dee_is_ancestor_of_d8d0a25f": git(repo, "merge-base", "--is-ancestor", "35e15dee", "d8d0a25f") is not None,
            "p16_7fbce423_exists": git(repo, "cat-file", "-t", "7fbce423") is not None,
            "p16_7fbce423_is_ancestor_of_5ad3c14a": git(repo, "merge-base", "--is-ancestor", "7fbce423", "5ad3c14a") is not None,
            "p16_7fbce423_is_ancestor_of_2c594d42": git(repo, "merge-base", "--is-ancestor", "7fbce423", "2c594d42") is not None,
            "p16_7fbce423_full": (git(repo, "rev-parse", "7fbce423") or "").strip(),
        },
        "packaging_tree_manifest": {
            "entries_including_git_and_pyc": len(tree),
            "non_git_non_pyc": len([p for p in tree if p != ".git" and not p.endswith(".pyc")]),
            "key_files": {f: tree.get(f) for f in KEY_FILES},
            "vs_5ad3c14a": compare_tree(repo, tree, "5ad3c14a"),
            "vs_d8d0a25f": compare_tree(repo, tree, "d8d0a25f"),
        },
    }

    # a30 released metadata / build log evidence (small derived files copied before agent-30 dir was removed)
    ev_files = {}
    for p in sorted(ev.iterdir()):
        if p.is_file():
            b = p.read_bytes()
            ev_files[p.name] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    result["a30_evidence_files"] = ev_files

    repro = (ev / "reproduce.sh").read_bytes()
    needle = b"repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'"
    repro_unknown = repro.replace(needle, b"repo_commit_at_build='unknown'") if needle in repro else None
    header_lines = [
        ln for ln in repro.decode("utf-8", "replace").splitlines()
        if ln.startswith("# ") and ("_at_build=" in ln or "generated_utc=" in ln)
    ]
    result["reproduce_sh"] = {
        "bytes": len(repro),
        "sha256": hashlib.sha256(repro).hexdigest(),
        "header_at_build_lines": header_lines[:12],
        "unknown_commit_variant_bytes": len(repro_unknown) if repro_unknown is not None else None,
        "unknown_commit_variant_sha256": hashlib.sha256(repro_unknown).hexdigest() if repro_unknown is not None else None,
        "occ_of_c_dgps4_a30": repro.count(b"C:/dgps4-a30"),
        "occ_of_PS4_ELF": repro.count(b"PS4_ELF"),
        "occ_of_PS4_EXTRA_FILE_LIST": repro.count(b"PS4_EXTRA_FILE_LIST"),
        "occ_of_extra_file_at_build": repro.count(b"extra_file_at_build="),
    }

    build_info = {}
    for ln in (ev / "build-info.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            build_info[k.strip()] = v.strip()
    result["build_info_selected"] = {
        k: build_info.get(k)
        for k in [
            "compiler", "linker", "cmake", "cmake_generator", "cmake_target",
            "render_ps4_gnm", "package_mode", "split_release",
            "elf_bytes", "elf_sha256", "eboot_bytes", "app_eboot_sha256",
            "oelf_bytes", "oelf_sha256", "pkg_bytes", "pkg_sha256",
            "pkg_report_sha256", "prepared_movies_manifest_sha256",
            "extra_file_count", "extra_file_list", "extra_file_list_count",
            "extra_asset_file_count", "extra_asset_total_bytes",
            "bundle_build_id", "bundle_manifest_sha256", "bundle_packs",
            "bundle_entries", "bundle_loose_entries", "pkg_validate_ok_checks",
            "pkg_validate_fail_checks", "pkg_listentries_entries",
            "pkg_extract_checked_files", "pkg_extract_matched_files",
        ]
    }
    result["build_attempt_log"] = {
        "bytes": (ev / "build_attempt.log").stat().st_size,
        "sha256": hashlib.sha256((ev / "build_attempt.log").read_bytes()).hexdigest(),
        "logged_reproduce_sh_sha256": "b4e44eb0e1b133184a1d559965fd0289ffacd5f14693169cf9781e8181f4797a",
        "logged_reproduce_sh_bytes": 96235,
        "note": "in-build SHA256SUMS recorded reproduce.sh b4e44eb0 96,235 B (= delivered 7f539d3a with 5ad3c14a replaced by 'unknown'); delivered file is 96,268 B",
    }

    pkg_report = json.loads((ev / "package-report.json").read_text(encoding="utf-8"))
    st = pkg_report.get("staging", {})
    extras = st.get("extras", [])
    from collections import Counter
    kinds = Counter(e.get("kind") for e in extras)
    prefixes = Counter(str(e.get("path", "")).split("/")[0] for e in extras)
    result["package_report_selected"] = {
        "status": pkg_report.get("status"),
        "package_sha256": pkg_report.get("package", {}).get("sha256"),
        "package_bytes": pkg_report.get("package", {}).get("bytes"),
        "staging_file_count": st.get("file_count"),
        "asset_file_count": st.get("asset_file_count"),
        "extra_asset_file_count": st.get("extra_asset_file_count"),
        "extra_asset_total_bytes": st.get("extra_asset_total_bytes"),
        "extras_len": len(extras),
        "extras_kinds": dict(kinds),
        "extras_prefixes": dict(prefixes),
        "extra_names_outside_assets_shaders": [
            e.get("path") for e in extras
            if not (str(e.get("path", "")).startswith("assets/shaders/") and str(e.get("path", "")).endswith(".sb"))
        ][:3],
        "has_reproduce_sha_field": "reproduce_script_sha256" in json.dumps(pkg_report),
    }
    result["a30_evidence_path_status"] = (
        "agent-30 dir C:/dgps4-a30/work/p93_a44_final_p95p87 was deleted/emptied before finalization; "
        "owner copies above were downloaded earlier; agent-23 independently probed the path as absent"
    )
    out_path.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out_path), "bytes": out_path.stat().st_size,
                      "tree_vs_5ad": {k: result["packaging_tree_manifest"]["vs_5ad3c14a"][k] for k in ("common_compared", "same_sha256", "ref_files_absent_from_tree_count")},
                      "tree_vs_d8": {k: result["packaging_tree_manifest"]["vs_d8d0a25f"][k] for k in ("common_compared", "same_sha256", "ref_files_absent_from_tree_count")}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
