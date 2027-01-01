#!/usr/bin/env python3
"""P02-E independent verification - build pipeline fidelity for canonical PKG c1d9a22a.

Agent-3 helper evidence for par02 row P02-E (build scripts / compile flags / input
tree / stale objects / provenance). Every value below is recomputed from git
objects, the local canonical PKG extract, original game cache, and agent-30 handoff
copies on this RDP. It does not rely on another agent's verdict.

Usage (Windows, from anywhere):
  python tools/ps4/par02/agent3/verify_p02e_pipeline.py \
    --repo C:/dgps4-a3/repo \
    --pkg C:/dgps4-a3/work/par01_owner/dl/canonical_mIkbc6ge.pkg \
    --uroot C:/dgps4-a3/work/par01_owner/uroot_extract/uroot \
    --original C:/dgps4-cache/original \
    --incoming C:/dgps4-a3/work/incoming \
    --out reports/evidence/par02/agent3/p02e_pipeline_verification.json

Verdict vocabulary per check: PASS | MISMATCH | BLOCKED | NOTE.
Exit code 0 when the audit completes (read the JSON verdict); 2 on fatal setup.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

TAG = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
A8FC = "a8fc9f2a99a2a44a6eb0f12235395ec40e551abf"
D8 = "d8d0a25f634d0058f6997891dc3a73ffde1f6945"
SRC_5AD3 = "5ad3c14af19980e608cbaf7f840f82773c52d967"
P95_TIP = "a520f1f10b4615923f5560f90e2937974afea171"
MAIN = "b2ebf335ecd81101451d895c05157fc30f6a312b"
HOTFIX_A30 = "327885d25d1b2cb16d2cc2852abacc0d2c242a04"
P16_MERGE = "7fbce423"

PKG_PIN = {
    "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "bytes": 2784952320,
}
ELF_PIN = {
    "sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "bytes": 8561560,
}
EBOOT_PIN = {
    "sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "bytes": 6904240,
}
MANIFEST_OLD = {
    "sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
    "bytes": 165744,
}
MANIFEST_NEW = {
    "sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "bytes": 292017,
}
REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
ORIG_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIG_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
EXTRA_AGENT12_SHA = "235801ac2d1d903fec488544516365f499b36a6d5a4cc4448a3ddea96d3ee52d"
EXTRA_PLAIN_SHA = "190d87308f92813cafe42704a112ac21ed4e7e5e0e1bd44d90d94b69bc52d865"
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, bufsize: int = 1 << 22) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(bufsize)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def git_blob_sha1_for_file(path: Path) -> tuple[str, int]:
    size = path.stat().st_size
    h = hashlib.sha1()
    h.update(f"blob {size}\0".encode("ascii"))
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 22)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest(), size


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, sort_keys=False)
        fh.write("\n")


def count_prefixes(items):
    d = {}
    for it in items:
        d[it] = d.get(it, 0) + 1
    return d


def utc_now() -> str:
    import datetime

    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="C:/dgps4-a3/repo")
    ap.add_argument("--pkg", default="C:/dgps4-a3/work/par01_owner/dl/canonical_mIkbc6ge.pkg")
    ap.add_argument("--uroot", default="C:/dgps4-a3/work/par01_owner/uroot_extract/uroot")
    ap.add_argument("--original", default="C:/dgps4-cache/original")
    ap.add_argument("--incoming", default="C:/dgps4-a3/work/incoming")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    pkg = Path(args.pkg)
    uroot = Path(args.uroot)
    original = Path(args.original)
    incoming = Path(args.incoming)
    out_path = (
        Path(args.out)
        if args.out
        else repo / "reports/evidence/par02/agent3/p02e_pipeline_verification.json"
    )
    for label, p in (("repo", repo), ("pkg", pkg), ("uroot", uroot), ("original", original)):
        if not p.exists():
            print(f"fatal: {label} path missing: {p}", file=sys.stderr)
            return 2

    checks: list[dict] = []

    def add(cid: str, status: str, detail: str, data=None):
        checks.append({"id": cid, "status": status, "detail": detail, "data": data})

    def git(*gargs: str, check: bool = True):
        r = subprocess.run(["git", "-C", str(repo), *gargs], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if check and r.returncode != 0:
            raise RuntimeError(f"git {' '.join(gargs)} failed rc={r.returncode}: {r.stderr[:400]!r}")
        return r

    def git_out(*gargs: str) -> str:
        return git(*gargs).stdout.decode("utf-8", errors="replace").strip()

    def git_blob(rev_path: str) -> bytes:
        return git("show", rev_path).stdout

    def git_size(rev_path: str):
        r = git("cat-file", "-s", rev_path, check=False)
        return int(r.stdout.decode().strip()) if r.returncode == 0 else None

    def git_tree_paths(rev: str) -> list[str]:
        return [x for x in git("ls-tree", "-r", "--name-only", rev).stdout.decode("utf-8").splitlines() if x]

    def git_tree_map(rev: str) -> dict[str, str]:
        m = {}
        for line in git("ls-tree", "-r", rev).stdout.decode("utf-8").splitlines():
            if "\t" not in line:
                continue
            meta, path = line.split("\t", 1)
            parts = meta.split()
            if len(parts) >= 3 and parts[1] == "blob":
                m[path] = parts[2]
        return m

    def blob_text(rev: str, path: str):
        r = git("show", f"{rev}:{path}", check=False)
        return None if r.returncode != 0 else r.stdout.decode("utf-8", errors="replace")

    def cap(rev: str, path: str, tokens: list[str]) -> dict:
        raw_r = git("show", f"{rev}:{path}", check=False)
        if raw_r.returncode != 0:
            return {"present": False}
        raw = raw_r.stdout
        txt = raw.decode("utf-8", errors="replace")
        m = re.search(r"ALLOWED_EXTRA_STAGE_PREFIXES\s*=\s*\(([^)]*)\)", txt, re.S)
        prefixes = re.findall(r"[\"']([^\"']+)[\"']", m.group(1)) if m else None
        return {
            "present": True,
            "blob": git_out("rev-parse", f"{rev}:{path}"),
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "tokens": {t: (t in txt) for t in tokens},
            "allowed_extra_stage_prefixes": prefixes,
        }

    # ------------------------------------------------------------------
    # 1. Local candidate pins (PKG + extracted uroot)
    # ------------------------------------------------------------------
    pkg_sha, pkg_bytes = sha256_file(pkg)
    with open(pkg, "rb") as fh:
        pkg_magic = fh.read(4).hex()
    add(
        "pins.canonical_pkg",
        "PASS"
        if (pkg_sha == PKG_PIN["sha256"] and pkg_bytes == PKG_PIN["bytes"] and pkg_magic == "7f434e54")
        else "MISMATCH",
        f"canonical PKG sha256={pkg_sha} bytes={pkg_bytes} magic={pkg_magic}",
        {"path": str(pkg), "sha256": pkg_sha, "bytes": pkg_bytes, "magic": pkg_magic, "pin": PKG_PIN},
    )

    uroot_files = sorted(p for p in uroot.rglob("*") if p.is_file())
    uroot_rel = {p.relative_to(uroot).as_posix() for p in uroot_files}
    uroot_total = sum(p.stat().st_size for p in uroot_files)
    eboot_sha, eboot_bytes = sha256_file(uroot / "eboot.bin")
    keystone = uroot / "sce_sys/keystone"
    keystone_info = (
        {"sha256": sha256_file(keystone)[0], "bytes": keystone.stat().st_size} if keystone.exists() else None
    )
    manifest_files = {}
    for rel in (
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
    ):
        p = uroot / rel
        if p.exists():
            manifest_files[rel] = {"sha256": sha256_file(p)[0], "bytes": p.stat().st_size}
    add(
        "pins.extract",
        "PASS"
        if (
            len(uroot_files) == 422
            and uroot_total == 2762823233
            and eboot_sha == EBOOT_PIN["sha256"]
            and eboot_bytes == EBOOT_PIN["bytes"]
            and len(manifest_files) == 3
            and all(v["sha256"] == MANIFEST_NEW["sha256"] for v in manifest_files.values())
            and keystone_info is not None
            and keystone_info["bytes"] == 96
        )
        else "MISMATCH",
        f"uroot files={len(uroot_files)} bytes={uroot_total} eboot={eboot_sha[:8]} ({eboot_bytes} B) "
        f"manifest copies={[(k, v['sha256'][:8]) for k, v in manifest_files.items()]} "
        f"keystone={keystone_info}",
        {
            "uroot_files": len(uroot_files),
            "uroot_bytes": uroot_total,
            "eboot": {"sha256": eboot_sha, "bytes": eboot_bytes, "pin": EBOOT_PIN},
            "prepared_manifest_copies": manifest_files,
            "keystone": keystone_info,
        },
    )

    # ------------------------------------------------------------------
    # 2. Git provenance: tag vs a8fc/A8FC vs d8 vs declared source 5ad3c14a
    # ------------------------------------------------------------------
    tag_parents = git_out("rev-list", "--parents", "-n", "1", TAG).split()[1:]
    d8_parents = git_out("rev-list", "--parents", "-n", "1", D8).split()[1:]
    tag_vs_d8 = git("diff", "--name-status", D8, TAG).stdout.decode().splitlines()
    anc_5ad3_tag = git("merge-base", "--is-ancestor", SRC_5AD3, TAG, check=False).returncode == 0
    anc_5ad3_d8 = git("merge-base", "--is-ancestor", SRC_5AD3, D8, check=False).returncode == 0
    anc_a8fc_tag = git("merge-base", "--is-ancestor", A8FC, TAG, check=False).returncode == 0
    anc_5ad3_tip = git("merge-base", "--is-ancestor", SRC_5AD3, P95_TIP, check=False).returncode == 0
    tag_paths = git_tree_paths(TAG)
    src_paths = git_tree_paths(SRC_5AD3)
    tag_map = git_tree_map(TAG)
    src_map = git_tree_map(SRC_5AD3)
    tag_tree = git_out("rev-parse", f"{TAG}^{{tree}}")
    d8_tree = git_out("rev-parse", f"{D8}^{{tree}}")
    src_tree = git_out("rev-parse", f"{SRC_5AD3}^{{tree}}")
    lineage_expected = (
        tag_parents == [A8FC]
        and d8_parents == [TAG]
        and tag_vs_d8 == ["M\treports/tasks/p93.md"]
        and anc_a8fc_tag
        and not anc_5ad3_tag
        and not anc_5ad3_d8
        and anc_5ad3_tip
    )
    add(
        "provenance.tag_lineage",
        "PASS" if lineage_expected else "MISMATCH",
        f"tag {TAG[:8]} (=ps4-fake-pkg-v2.1) parent={tag_parents[0][:8] if tag_parents else None}; "
        f"d8d0a25f parent={d8_parents[0][:8] if d8_parents else None} (d8 = tag + {tag_vs_d8}); "
        f"a8fc9f2a ancestor of tag={anc_a8fc_tag}; 5ad3c14a ancestor of tag={anc_5ad3_tag} d8d0a25f={anc_5ad3_d8} "
        f"p95tip={anc_5ad3_tip}; trees tag={tag_tree[:12]} d8={d8_tree[:12]} 5ad3={src_tree[:12]}; "
        f"expected_lineage_shape={lineage_expected}; NOTE: release tag is NOT a descendant of declared source "
        f"5ad3c14a (tag-vs-source tree divergence is scored in provenance.tree_divergence)",
        {
            "tag": TAG,
            "tag_parents": tag_parents,
            "tag_tree": tag_tree,
            "a8fc": A8FC,
            "d8": D8,
            "d8_parents": d8_parents,
            "d8_tree": d8_tree,
            "tag_vs_d8": tag_vs_d8,
            "src_5ad3": SRC_5AD3,
            "src_tree": src_tree,
            "ancestor": {
                "a8fc_in_tag": anc_a8fc_tag,
                "5ad3_in_tag": anc_5ad3_tag,
                "5ad3_in_d8": anc_5ad3_d8,
                "5ad3_in_p95tip": anc_5ad3_tip,
            },
            "expected_lineage_shape": lineage_expected,
        },
    )

    compiled_paths = ["src", "cmake", "CMakeLists.txt", "third_party"]
    compiled_diff = git("diff", "--name-only", SRC_5AD3, TAG, "--", *compiled_paths).stdout.decode().splitlines()
    all_diff = git("diff", "--name-only", SRC_5AD3, TAG).stdout.decode().splitlines()
    common_paths = set(tag_map) & set(src_map)
    same_paths = sum(1 for p in common_paths if tag_map[p] == src_map[p])
    diff_paths = sum(1 for p in common_paths if tag_map[p] != src_map[p])
    tag_only = len(set(tag_map) - set(src_map))
    src_only = len(set(src_map) - set(tag_map))
    tag_glsl = sorted(p for p in tag_paths if p.endswith(".glsl"))
    src_glsl = sorted(p for p in src_paths if p.endswith(".glsl"))
    missing_glsl = sorted(set(src_glsl) - set(tag_glsl))
    add(
        "provenance.tree_divergence",
        "MISMATCH"
        if (len(compiled_diff) == 299 and len(tag_paths) == 1588 and len(src_paths) == 2821)
        else "NOTE",
        f"declared source 5ad3c14a tree={len(src_paths)} files; tag 35e15dee tree={len(tag_paths)} files; "
        f"tag/common same={same_paths} diff={diff_paths} tag_only={tag_only} 5ad3_only={src_only}; "
        f"git diff 5ad3..tag compiled inputs (src/cmake/CMakeLists.txt/third_party)={len(compiled_diff)} files, "
        f"all paths={len(all_diff)}; tag glsl={len(tag_glsl)} vs 5ad3={len(src_glsl)} missing={missing_glsl}",
        {
            "tag_file_count": len(tag_paths),
            "src_file_count": len(src_paths),
            "common": len(common_paths),
            "same": same_paths,
            "diff": diff_paths,
            "tag_only": tag_only,
            "src_5ad3_only": src_only,
            "compiled_input_diff_count": len(compiled_diff),
            "compiled_input_diff_sample": compiled_diff[:30],
            "all_diff_count": len(all_diff),
            "glsl": {"tag": len(tag_glsl), "src_5ad3": len(src_glsl), "missing_in_tag": missing_glsl},
        },
    )

    # ------------------------------------------------------------------
    # 3. Pipeline script capability matrix across commits + hotfix
    # ------------------------------------------------------------------
    pf_tokens = [
        "--extra-file-list",
        "extra_file_list",
        '"analysis/"',
        '"data/"',
        "ALLOWED_EXTRA_STAGE_PREFIXES",
        "--extra-file",
    ]
    sh_tokens = [
        "PS4_EXTRA_FILE_LIST",
        "PS4_EXTRA_FILES",
        "--extra-file-list",
        "PS4_REPO_COMMIT",
        "PS4_RENDER_PS4_GNM",
        "NEED_BUILD",
    ]
    wr_tokens = ["--extra-file-list", "extra_file_list", "PS4_EXTRA_FILES", "PS4_EXTRA_FILE_LIST", "PS4_REPO_COMMIT"]
    matrix = {}
    for name, rev in (
        ("src_5ad3c14a", SRC_5AD3),
        ("p93_d8d0a25f", D8),
        ("tag_35e15dee", TAG),
        ("p95_tip_a520f1f1", P95_TIP),
        ("main_b2ebf335", MAIN),
    ):
        matrix[name] = {
            "package_full.py": cap(rev, "scripts/ps4/package_full.py", pf_tokens),
            "ci/build-ps4-full-package.sh": cap(rev, "scripts/ps4/ci/build-ps4-full-package.sh", sh_tokens),
            "ci/write_reproduce.py": cap(rev, "scripts/ps4/ci/write_reproduce.py", wr_tokens),
        }
    hotfix_raw = git_blob(f"{HOTFIX_A30}:scripts/ps4/package_full.py")
    hotfix_blob = git_out("rev-parse", f"{HOTFIX_A30}:scripts/ps4/package_full.py")
    hotfix_txt = hotfix_raw.decode("utf-8", errors="replace")
    hotfix_numstat = git_out("diff", "--numstat", TAG, HOTFIX_A30, "--", "scripts/ps4/package_full.py")
    a41_blob = None
    if git("rev-parse", "--verify", "origin/agent-41/help-p95", check=False).returncode == 0:
        a41_blob = git_out("rev-parse", "origin/agent-41/help-p95:scripts/ps4/package_full.py")
    hm = re.search(r"ALLOWED_EXTRA_STAGE_PREFIXES\s*=\s*\(([^)]*)\)", hotfix_txt, re.S)
    hotfix_prefixes = re.findall(r"[\"']([^\"']+)[\"']", hm.group(1)) if hm else None
    hotfix = {
        "commit_a30": HOTFIX_A30,
        "blob": hotfix_blob,
        "bytes": len(hotfix_raw),
        "sha256": sha256_bytes(hotfix_raw),
        "a41_blob": a41_blob,
        "a41_blob_identical": a41_blob == hotfix_blob,
        "diff_numstat_vs_tag": hotfix_numstat,
        "tokens": {t: (t in hotfix_txt) for t in pf_tokens},
        "allowed_extra_stage_prefixes": hotfix_prefixes,
        "merged_into_tag": git("merge-base", "--is-ancestor", HOTFIX_A30, TAG, check=False).returncode == 0,
        "merged_into_d8": git("merge-base", "--is-ancestor", HOTFIX_A30, D8, check=False).returncode == 0,
        "merged_into_main": git("merge-base", "--is-ancestor", HOTFIX_A30, MAIN, check=False).returncode == 0,
    }
    owner_tree_hotfix = {
        "reported_bytes": 76855,
        "reported_sha256_prefix": "954026b3",
        "reported_diff": "+22/-3",
        "independently_verifiable": False,
        "note": "packaging tree C:/dgps4-a30/work/p93_a44_final_p95p87/tree is absent on this RDP and on agent-30; "
                "tree variant not on any git ref; only committed helper blobs can be hashed",
    }
    tag_pf = matrix["tag_35e15dee"]["package_full.py"]
    tag_sh = matrix["tag_35e15dee"]["ci/build-ps4-full-package.sh"]
    src_sh = matrix["src_5ad3c14a"]["ci/build-ps4-full-package.sh"]
    tag_wr = matrix["tag_35e15dee"]["ci/write_reproduce.py"]
    src_wr = matrix["src_5ad3c14a"]["ci/write_reproduce.py"]
    matrix_broken = (
        tag_pf.get("tokens", {}).get("--extra-file-list") is False
        and tag_pf.get("allowed_extra_stage_prefixes") == ["assets/", "movies/"]
        and tag_sh.get("tokens", {}).get("--extra-file-list") is True
        and tag_sh.get("tokens", {}).get("PS4_EXTRA_FILE_LIST") is True
        and tag_wr.get("tokens", {}).get("--extra-file-list") is True
        and src_sh.get("tokens", {}).get("PS4_EXTRA_FILE_LIST") is False
        and src_wr.get("tokens", {}).get("--extra-file-list") is False
        and hotfix["tokens"]["--extra-file-list"] is True
        and hotfix_prefixes == ["assets/", "movies/", "analysis/", "data/"]
    )
    add(
        "pipeline.capability_matrix",
        "MISMATCH" if matrix_broken else "NOTE",
        f"clean package_full.py blob={tag_pf.get('blob','')[:8]} ({tag_pf.get('bytes')} B, sha256={tag_pf.get('sha256','')[:16]}) "
        f"is identical at 5ad3/d8/tag/p95tip/main; tokens --extra-file-list=False, extra_file_list=False, analysis/data prefix "
        f"literals=False, ALLOWED_EXTRA_STAGE_PREFIXES={tag_pf.get('allowed_extra_stage_prefixes')}; "
        f"d8/tag build script PS4_EXTRA_FILE_LIST=True PS4_EXTRA_FILES=True --extra-file-list=True PS4_REPO_COMMIT=True "
        f"PS4_RENDER_PS4_GNM=True NEED_BUILD=True; 5ad3 build script PS4_EXTRA_FILE_LIST=False PS4_REPO_COMMIT=False; "
        f"d8/tag write_reproduce --extra-file-list=True; 5ad3 write_reproduce --extra-file-list=False; "
        f"committed hotfix {HOTFIX_A30[:8]} blob={hotfix_blob[:8]} {len(hotfix_raw)} B sha256={hotfix['sha256']} "
        f"adds --extra-file-list + prefixes {hotfix_prefixes}; diff-vs-tag numstat={hotfix_numstat}; "
        f"a41_blob_identical={hotfix['a41_blob_identical']}; hotfix merged into tag={hotfix['merged_into_tag']} "
        f"d8={hotfix['merged_into_d8']} main={hotfix['merged_into_main']}; owner-reported tree variant "
        f"{owner_tree_hotfix['reported_bytes']} B/{owner_tree_hotfix['reported_sha256_prefix']} vs committed hotfix "
        f"{len(hotfix_raw)} B (diff {len(hotfix_raw)-76855:+d} B) is not independently verifiable (tree gone, not on any ref)",
        {"matrix": matrix, "hotfix": hotfix, "owner_reported_tree_hotfix": owner_tree_hotfix},
    )

    # ------------------------------------------------------------------
    # 4. Live test of clean tag scripts + committed hotfix in temp exports
    # ------------------------------------------------------------------
    tmp = Path(tempfile.mkdtemp(prefix="p02e_agent3_"))
    clean_evidence = {}
    try:
        exports = {}
        for label, rev in (("tag", TAG), ("src5ad", SRC_5AD3)):
            tdir = tmp / label
            tdir.mkdir(parents=True, exist_ok=True)
            tar_bytes = git("archive", rev, "scripts/ps4").stdout
            with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
                try:
                    tf.extractall(tdir, filter="data")
                except TypeError:
                    tf.extractall(tdir)
            exports[label] = tdir

        def load_pf(modname: str, pf_path: Path):
            ps4dir = str(pf_path.parent)
            sys.path.insert(0, ps4dir)
            try:
                sys.modules.pop("build_pkg", None)
                spec = importlib.util.spec_from_file_location(modname, str(pf_path))
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod
            finally:
                sys.path.remove(ps4dir)

        env_clean = dict(os.environ)
        env_clean.pop("OO_PS4_TOOLCHAIN", None)
        clean_pf = exports["tag"] / "scripts/ps4/package_full.py"
        tsv = tmp / "dummy.tsv"
        tsv.write_text("C:/nonexistent/a\tanalysis/fonts/atlas/x.r8\n", encoding="utf-8")
        outdir = tmp / "out_tag"
        outdir.mkdir()
        r = subprocess.run(
            [sys.executable, str(clean_pf), "--mode", "fixture", "--out", str(outdir), "--extra-file-list", str(tsv)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env_clean,
        )
        clean_evidence["tag_package_full_extra_file_list_cli"] = {
            "rc": r.returncode,
            "stderr_tail": (r.stderr or "").strip().splitlines()[-3:],
            "unrecognized": ("--extra-file-list" in (r.stderr or "")) and ("unrecognized" in (r.stderr or "")),
        }
        tag_mod = load_pf("p02e_tag_pf", clean_pf)
        probe_rels = [
            "analysis/fonts/atlas/font_atlas_000.r8",
            "analysis/video/prepared_movies_manifest.json",
            "data/gameplay/scoring.json",
            "assets/shaders/clear.frag.sb",
            "movies/movie_00.mp4",
        ]
        tag_probe = {}
        for rel in probe_rels:
            try:
                got = tag_mod._validate_extra_stage_path(rel, what="--extra-file")
                tag_probe[rel] = {"ok": True, "normalized": got}
            except Exception as exc:  # PackageError
                tag_probe[rel] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        clean_evidence["tag_validate_extra_stage_path"] = tag_probe
        clean_evidence["tag_allowed_extra_stage_prefixes"] = list(
            getattr(tag_mod, "ALLOWED_EXTRA_STAGE_PREFIXES", ())
        )

        # write_reproduce --help capability
        for label, tdir in exports.items():
            wr = tdir / "scripts/ps4/ci/write_reproduce.py"
            rh = subprocess.run(
                [sys.executable, str(wr), "--help"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
            )
            clean_evidence[f"{label}_write_reproduce_help_has_extra_file_list"] = "--extra-file-list" in (rh.stdout or "")
            clean_evidence[f"{label}_write_reproduce_help_rc"] = rh.returncode

        # committed hotfix 327885d2: tag full scripts tree with hotfix package_full.py swapped in
        hdir = tmp / "hotfix"
        shutil.copytree(exports["tag"] / "scripts", hdir / "scripts")
        (hdir / "scripts/ps4/package_full.py").write_bytes(hotfix_raw)
        hpf = hdir / "scripts/ps4/package_full.py"
        hout = tmp / "out_hotfix"
        hout.mkdir()
        hr = subprocess.run(
            [sys.executable, str(hpf), "--mode", "fixture", "--out", str(hout), "--extra-file-list", str(tsv)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env_clean,
        )
        clean_evidence["hotfix_package_full_extra_file_list_cli"] = {
            "rc": hr.returncode,
            "unrecognized": ("unrecognized arguments" in (hr.stderr or "")),
            "stderr_tail": (hr.stderr or "").strip().splitlines()[-3:],
        }
        hotfix_mod = load_pf("p02e_hotfix_pf", hpf)
        hotfix_probe = {}
        for rel in probe_rels:
            try:
                got = hotfix_mod._validate_extra_stage_path(rel, what="--extra-file")
                hotfix_probe[rel] = {"ok": True, "normalized": got}
            except Exception as exc:
                hotfix_probe[rel] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        clean_evidence["hotfix_validate_extra_stage_path"] = hotfix_probe
        clean_evidence["hotfix_allowed_extra_stage_prefixes"] = list(
            getattr(hotfix_mod, "ALLOWED_EXTRA_STAGE_PREFIXES", ())
        )
        hh = subprocess.run(
            [sys.executable, str(hpf), "--help"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        clean_evidence["hotfix_help_has_extra_file_list"] = "--extra-file-list" in (hh.stdout or "")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    tag_cli = clean_evidence["tag_package_full_extra_file_list_cli"]
    hot_cli = clean_evidence["hotfix_package_full_extra_file_list_cli"]
    tag_probe = clean_evidence["tag_validate_extra_stage_path"]
    hot_probe = clean_evidence["hotfix_validate_extra_stage_path"]
    ok_live = (
        tag_cli["rc"] == 2
        and tag_cli["unrecognized"]
        and tag_probe["analysis/fonts/atlas/font_atlas_000.r8"]["ok"] is False
        and tag_probe["data/gameplay/scoring.json"]["ok"] is False
        and tag_probe["assets/shaders/clear.frag.sb"]["ok"] is True
        and tag_probe["movies/movie_00.mp4"]["ok"] is True
        and clean_evidence["tag_write_reproduce_help_has_extra_file_list"] is True
        and clean_evidence["src5ad_write_reproduce_help_has_extra_file_list"] is False
        and hot_cli["rc"] != 2
        and hot_cli["unrecognized"] is False
        and hot_probe["analysis/fonts/atlas/font_atlas_000.r8"]["ok"] is True
        and hot_probe["data/gameplay/scoring.json"]["ok"] is True
        and hot_probe["assets/shaders/clear.frag.sb"]["ok"] is True
        and hot_probe["movies/movie_00.mp4"]["ok"] is True
        and clean_evidence["hotfix_help_has_extra_file_list"] is True
    )
    add(
        "pipeline.clean_tag_live_test",
        "PASS" if ok_live else "MISMATCH",
        f"clean tag package_full.py --extra-file-list -> rc={tag_cli['rc']} unrecognized={tag_cli['unrecognized']}; "
        f"clean tag allowed prefixes={clean_evidence['tag_allowed_extra_stage_prefixes']} "
        f"analysis/ ok={tag_probe['analysis/fonts/atlas/font_atlas_000.r8']['ok']} "
        f"data/ ok={tag_probe['data/gameplay/scoring.json']['ok']} assets/ ok={tag_probe['assets/shaders/clear.frag.sb']['ok']}; "
        f"committed hotfix allowed prefixes={clean_evidence['hotfix_allowed_extra_stage_prefixes']} "
        f"analysis/ ok={hot_probe['analysis/fonts/atlas/font_atlas_000.r8']['ok']} "
        f"hotfix --help has --extra-file-list={clean_evidence['hotfix_help_has_extra_file_list']} "
        f"CLI rc={hot_cli['rc']} unrecognized={hot_cli['unrecognized']} stderr_tail={hot_cli['stderr_tail']}; "
        f"tag write_reproduce --help has --extra-file-list={clean_evidence['tag_write_reproduce_help_has_extra_file_list']}; "
        f"5ad3 write_reproduce --help has --extra-file-list={clean_evidence['src5ad_write_reproduce_help_has_extra_file_list']}",
        clean_evidence,
    )

    # ------------------------------------------------------------------
    # 5. Delivered release metadata hashes + build-info fields
    # ------------------------------------------------------------------
    rm = "reports/evidence/p93/release_metadata"
    rep_raw = git_blob(f"{TAG}:{rm}/reproduce.sh")
    bi_raw = git_blob(f"{TAG}:{rm}/build-info.txt")
    pr_raw = git_blob(f"{TAG}:{rm}/package-report.json")
    fd_raw = git_blob(f"{TAG}:reports/evidence/p93/final_delivery.json")
    sums_raw = git_blob(f"{TAG}:{rm}/SHA256SUMS.txt")
    rep_txt = rep_raw.decode("utf-8", errors="replace")
    rep_lines = rep_txt.splitlines()
    bi_txt = bi_raw.decode("utf-8", errors="replace")
    pr = json.loads(pr_raw)
    fd = json.loads(fd_raw)
    sums_txt = sums_raw.decode("utf-8", errors="replace")
    bi_fields = {}
    for line in bi_txt.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            bi_fields[k.strip()] = v.strip()
    pr_pkg_sha = pr.get("package", {}).get("sha256")
    pr_actual_sha = sha256_bytes(pr_raw)
    local_a44 = {}
    for name, raw in (("build-info.txt", bi_raw), ("package-report.json", pr_raw)):
        p = incoming / "a44" / name
        if p.exists():
            local_a44[name] = {"sha256": sha256_file(p)[0], "bytes": p.stat().st_size, "matches_tag": sha256_file(p)[0] == sha256_bytes(raw)}
    elf_local = incoming / "a44" / "drunken_goddess.elf"
    if elf_local.exists():
        es, eb = sha256_file(elf_local)
        local_a44["drunken_goddess.elf"] = {"sha256": es, "bytes": eb, "matches_elf_pin": es == ELF_PIN["sha256"] and eb == ELF_PIN["bytes"]}
    add(
        "release.metadata_hashes",
        "PASS"
        if (
            sha256_bytes(rep_raw) == REPRODUCE_SHA
            and len(rep_raw) == 96268
            and sha256_bytes(bi_raw) == BUILD_INFO_SHA
            and sha256_bytes(pr_raw) == REPORT_SHA
            and len(pr_raw) == 272190
            and fd.get("package_report_sha256") == REPORT_SHA
            and REPRODUCE_SHA in sums_txt
            and REPORT_SHA in sums_txt
            and BUILD_INFO_SHA in sums_txt
            and fd.get("sha256") == PKG_PIN["sha256"]
            and fd.get("source_commit") == SRC_5AD3
            and fd.get("embedded_elf_sha256") == ELF_PIN["sha256"]
        )
        else "MISMATCH",
        f"reproduce.sh {len(rep_raw)} B sha={sha256_bytes(rep_raw)[:12]}; build-info {len(bi_raw)} B sha={sha256_bytes(bi_raw)[:12]}; "
        f"package-report {len(pr_raw)} B sha={sha256_bytes(pr_raw)[:12]}; final_delivery source_commit={fd.get('source_commit','')[:8]} "
        f"package_report_sha256={fd.get('package_report_sha256','')[:12]} embedded_elf={fd.get('embedded_elf_sha256','')[:12]}; "
        f"incoming/a44 local copies match tag={ {k: v.get('matches_tag', v.get('matches_elf_pin')) for k, v in local_a44.items()} }",
        {
            "reproduce_sh": {"bytes": len(rep_raw), "sha256": sha256_bytes(rep_raw)},
            "build_info": {"bytes": len(bi_raw), "sha256": sha256_bytes(bi_raw)},
            "package_report": {"bytes": len(pr_raw), "sha256": sha256_bytes(pr_raw)},
            "final_delivery_source_commit": fd.get("source_commit"),
            "sha256sums_mentions": {
                "reproduce": REPRODUCE_SHA in sums_txt,
                "package_report": REPORT_SHA in sums_txt,
                "build_info": BUILD_INFO_SHA in sums_txt,
            },
            "incoming_a44_local_copies": local_a44,
        },
    )

    bi_host_fields = {
        k: v for k, v in bi_fields.items() if ("dgps4-a30" in v or "hostedtoolcache" in v)
    }
    add(
        "release.build_info_fields",
        "MISMATCH" if bi_fields.get("pkg_report_sha256") != pr_actual_sha else "PASS",
        f"build-info pkg_report_sha256={bi_fields.get('pkg_report_sha256','')[:12]} equals PKG sha ({str(pr_pkg_sha)[:12]})="
        f"{bi_fields.get('pkg_report_sha256') == pr_pkg_sha} but actual package-report.json sha256={pr_actual_sha[:12]} "
        f"(mislabeled field: it is the PKG hash, not report hash); compiler/linker/cmake="
        f"{bi_fields.get('compiler')}/{bi_fields.get('linker')}/{bi_fields.get('cmake')}; cmake_generator={bi_fields.get('cmake_generator')}; "
        f"render_ps4_gnm={bi_fields.get('render_ps4_gnm')}; app_fself={bi_fields.get('app_fself')}; packaging={bi_fields.get('packaging')}; "
        f"elf={bi_fields.get('elf_sha256','')[:12]} ({bi_fields.get('elf_bytes')} B); pkg_extract={bi_fields.get('pkg_extract_matched_files')}/"
        f"{bi_fields.get('pkg_extract_checked_files')}; extra_file_count={bi_fields.get('extra_file_count')} "
        f"extra_file_list_count={bi_fields.get('extra_file_list_count')} extra_asset_file_count={bi_fields.get('extra_asset_file_count')}; "
        f"bundle_total_bytes={bi_fields.get('bundle_total_bytes')} extra_asset_total_bytes={bi_fields.get('extra_asset_total_bytes')}; "
        f"host-absolute build-info fields={len(bi_host_fields)} ({sorted(bi_host_fields)})",
        {
            "pkg_report_sha256_field": bi_fields.get("pkg_report_sha256"),
            "actual_package_report_sha256": pr_actual_sha,
            "field_equals_pkg_sha": bi_fields.get("pkg_report_sha256") == pr_pkg_sha,
            "compiler": bi_fields.get("compiler"),
            "linker": bi_fields.get("linker"),
            "cmake": bi_fields.get("cmake"),
            "cmake_generator": bi_fields.get("cmake_generator"),
            "cmake_target": bi_fields.get("cmake_target"),
            "render_ps4_gnm": bi_fields.get("render_ps4_gnm"),
            "packaging": bi_fields.get("packaging"),
            "app_fself": bi_fields.get("app_fself"),
            "elf_sha256": bi_fields.get("elf_sha256"),
            "elf_bytes": bi_fields.get("elf_bytes"),
            "eboot_sha256": bi_fields.get("eboot_sha256"),
            "oelf_sha256": bi_fields.get("oelf_sha256"),
            "pkg_sha256": bi_fields.get("pkg_sha256"),
            "pkg_extract_checked_files": bi_fields.get("pkg_extract_checked_files"),
            "pkg_extract_matched_files": bi_fields.get("pkg_extract_matched_files"),
            "extra_file_count": bi_fields.get("extra_file_count"),
            "extra_file_list_count": bi_fields.get("extra_file_list_count"),
            "extra_asset_file_count": bi_fields.get("extra_asset_file_count"),
            "extra_asset_total_bytes": bi_fields.get("extra_asset_total_bytes"),
            "bundle_total_bytes": bi_fields.get("bundle_total_bytes"),
            "shader_dir": bi_fields.get("shader_dir"),
            "prepared_movies_manifest": bi_fields.get("prepared_movies_manifest"),
            "extra_file_list": bi_fields.get("extra_file_list"),
            "toolchain_root": bi_fields.get("toolchain_root"),
            "host": bi_fields.get("host"),
            "python": bi_fields.get("python"),
            "host_absolute_fields": bi_host_fields,
            "all_field_names": sorted(bi_fields),
        },
    )

    compile_unrecorded = (
        bi_fields.get("compiler") == "unused"
        and bi_fields.get("linker") == "unused"
        and bi_fields.get("cmake") == "unused"
        and bi_fields.get("cmake_generator") == "n/a"
        and bi_fields.get("app_fself") == "created-from-elf"
        and bi_fields.get("render_ps4_gnm") == "ON"
    )
    add(
        "release.compile_flags_provenance",
        "MISMATCH" if compile_unrecorded else "NOTE",
        f"build-info records packaging only: compiler={bi_fields.get('compiler')} linker={bi_fields.get('linker')} "
        f"cmake={bi_fields.get('cmake')} cmake_generator={bi_fields.get('cmake_generator')} cmake_target={bi_fields.get('cmake_target')} "
        f"render_ps4_gnm={bi_fields.get('render_ps4_gnm')} app_fself={bi_fields.get('app_fself')} elf_sha256={bi_fields.get('elf_sha256','')[:12]} "
        f"({bi_fields.get('elf_bytes')} B). Release metadata contains no compiler version/CMAKE flags/defines/build command for the shipped "
        f"ELF; p93.md residual gap #1 attributes DG_VIDEO_ENABLE_OPENH264=OFF to 'a1b86d9f' but no flag record is in release_metadata. "
        f"Compile-flag reproducibility of ELF a1b86d9f is therefore NOT established by the released pipeline metadata "
        f"(independent ELF rebuild is row P02-B).",
        {
            "compiler": bi_fields.get("compiler"),
            "linker": bi_fields.get("linker"),
            "cmake": bi_fields.get("cmake"),
            "cmake_generator": bi_fields.get("cmake_generator"),
            "cmake_target": bi_fields.get("cmake_target"),
            "render_ps4_gnm": bi_fields.get("render_ps4_gnm"),
            "app_fself": bi_fields.get("app_fself"),
            "elf_sha256": bi_fields.get("elf_sha256"),
            "elf_bytes": bi_fields.get("elf_bytes"),
            "fields_not_present": [
                "compiler_version/clang_version",
                "cxx_flags/ld_flags",
                "cmake_defines (e.g. DG_VIDEO_ENABLE_OPENH264)",
                "elf_build_command",
            ],
            "p93_gap1_states": "DG_VIDEO_ENABLE_OPENH264=OFF in final ELF a1b86d9f",
        },
    )

    # ------------------------------------------------------------------
    # 6. reproduce.sh ELF/flags completeness + reproduce.sh audit
    # ------------------------------------------------------------------
    exported_keys = sorted(
        {
            line.strip()[len("export ") :].split("=", 1)[0]
            for line in rep_lines
            if line.strip().startswith("export ") and "=" in line
        }
    )
    repro_has_elf = any(tok in rep_txt for tok in ("PS4_ELF", "PS4_EBOOT"))
    repro_has_gnm = "PS4_RENDER_PS4_GNM" in rep_txt
    repro_has_elf_sha = ELF_PIN["sha256"][:8] in rep_txt
    app_elf_path = (pr.get("app", {}).get("elf") or {}).get("path")
    add(
        "pipeline.reproduce_elf_and_flags",
        "MISMATCH" if (not repro_has_elf or not repro_has_gnm or not repro_has_elf_sha) else "PASS",
        f"build-info app_fself={bi_fields.get('app_fself')} elf_sha256={bi_fields.get('elf_sha256','')[:12]} "
        f"compiler/linker/cmake={bi_fields.get('compiler')}/{bi_fields.get('linker')}/{bi_fields.get('cmake')} "
        f"render_ps4_gnm={bi_fields.get('render_ps4_gnm')}; package-report app.elf.path={app_elf_path} "
        f"app.elf.sha256={str((pr.get('app',{}).get('elf') or {}).get('sha256'))[:12]}; "
        f"reproduce.sh exports PS4_ELF/PS4_EBOOT={repro_has_elf} PS4_RENDER_PS4_GNM={repro_has_gnm} "
        f"contains elf sha prefix a1b86d9f={repro_has_elf_sha}; build script defaults: RENDER_GNM=OFF (line 89), "
        f"NEED_BUILD=1 when PS4_ELF/PS4_EBOOT unset (lines 234-237). Replay from reproduce.sh defaults would not use the "
        f"prebuilt ELF a1b86d9f nor GNM=ON.",
        {
            "reproduce_exports_elf_or_eboot": repro_has_elf,
            "reproduce_exports_render_ps4_gnm": repro_has_gnm,
            "reproduce_contains_elf_sha": repro_has_elf_sha,
            "build_info_elf_sha256": bi_fields.get("elf_sha256"),
            "build_info_render_ps4_gnm": bi_fields.get("render_ps4_gnm"),
            "build_info_compiler_linker_cmake": [
                bi_fields.get("compiler"),
                bi_fields.get("linker"),
                bi_fields.get("cmake"),
            ],
            "package_report_elf_path": app_elf_path,
            "package_report_elf_sha256": (pr.get("app", {}).get("elf") or {}).get("sha256"),
            "build_script_defaults": {
                "RENDER_GNM_line89": (blob_text(TAG, "scripts/ps4/ci/build-ps4-full-package.sh") or "").splitlines()[88],
                "NEED_BUILD_lines234_237": (blob_text(TAG, "scripts/ps4/ci/build-ps4-full-package.sh") or "").splitlines()[233:237],
                "PKG_ARGS_extra_file_list_line457": (blob_text(TAG, "scripts/ps4/ci/build-ps4-full-package.sh") or "").splitlines()[456],
            },
        },
    )

    extra_comment = [l for l in rep_lines if l.startswith("# extra_file_at_build=")]
    export_line = next((l.strip() for l in rep_lines if l.strip().startswith("export PS4_EXTRA_FILES=")), "")
    inline_pairs = []
    if export_line:
        s = export_line.find("$'")
        e = export_line.rfind("'")
        inner = export_line[s + 2 : e]
        for row in inner.split("\\n"):
            if "\\t" in row:
                host, stage = row.split("\\t", 1)
                inline_pairs.append((host, stage))
    comment_pairs = []
    for l in extra_comment:
        m = l[len("# extra_file_at_build=") :]
        if "' -> '" in m:
            host, stage = m.split("' -> '", 1)
            comment_pairs.append((host.strip("'"), stage.strip("'")))
    host_path_lines = Counter()
    host_path_lines_detail = []
    for idx, l in enumerate(rep_lines, 1):
        has_host = ("C:/dgps4-a30" in l) or ("C:/hostedtoolcache" in l) or ("/c/dgps4-a30" in l)
        if not has_host:
            continue
        if l.startswith("# extra_file_at_build="):
            host_path_lines["extra_comment"] += 1
            continue
        if l.startswith("#"):
            cat = "other_comment"
        elif l.strip().startswith("export "):
            cat = "export"
        else:
            cat = "other"
        host_path_lines[cat] += 1
        host_path_lines_detail.append({"line": idx, "category": cat, "text": l.strip()[:220]})
    host_roots = Counter("/".join(h.split("/")[:5]) for h, _ in inline_pairs)
    stage_prefix_counts = Counter(s.split("/")[0] for _, s in inline_pairs)
    repo_root_at_build = next((l.split("=", 1)[1].strip("'") for l in rep_lines if l.startswith("# repo_root_at_build=")), None)
    repo_commit_at_build = next((l.split("=", 1)[1].strip("'") for l in rep_lines if l.startswith("# repo_commit_at_build=")), None)
    gen_utc = next((l.split("=", 1)[1].strip() for l in rep_lines if l.startswith("# generated_utc=")), None)
    tsv_all_a30 = len(inline_pairs) == 313 and all(h.startswith("C:/dgps4-a30/") for h, _ in inline_pairs)
    exported_key_set = set(exported_keys)
    key_presence = {
        k: (k in exported_key_set)
        for k in (
            "PS4_ELF",
            "PS4_EBOOT",
            "PS4_RENDER_PS4_GNM",
            "PS4_REPO_COMMIT",
            "PS4_EXTRA_FILE_LIST",
            "PS4_EXTRA_FILES",
            "PS4_PREPARED_MOVIES_MANIFEST",
            "PS4_SHADER_DIR",
            "PS4_REFERENCE_DIR",
            "PS4_BUNDLE_DIR",
            "PS4_PACKAGE_KEEP_EXTRACT",
        )
    }
    pr_extras = pr["staging"]["extras"]
    staged_extra_paths = {e["path"] for e in pr_extras if e.get("kind") == "extra"}
    staged_shader_paths = {e["path"] for e in pr_extras if e.get("kind") == "shader"}
    tsv_stage_set = {s for _, s in inline_pairs}
    extra_not_in_tsv = sorted(staged_extra_paths - tsv_stage_set)
    tsv_not_staged = sorted(tsv_stage_set - staged_extra_paths)
    shaders_in_tsv = sorted(staged_shader_paths & tsv_stage_set)
    repro_problems = []
    if tsv_all_a30:
        repro_problems.append(
            "313 PS4_EXTRA_FILES rows reference absolute C:/dgps4-a30 host paths absent outside agent-30"
        )
    if not repro_has_elf:
        repro_problems.append("PS4_ELF/PS4_EBOOT not exported and ELF a1b86d9f not pinned")
    if not repro_has_gnm:
        repro_problems.append("PS4_RENDER_PS4_GNM not exported; build-script default is OFF")
    if not key_presence["PS4_EXTRA_FILE_LIST"]:
        repro_problems.append("PS4_EXTRA_FILE_LIST not exported (inline PS4_EXTRA_FILES used)")
    non_tsv_host_counts = {
        k: v for k, v in host_path_lines.items() if k != "extra_comment"
    }
    bundle_dir_lines = [
        f"L{i}: {l.strip()}" for i, l in enumerate(rep_lines, 1) if "PS4_BUNDLE_DIR" in l
    ]
    if host_path_lines_detail:
        repro_problems.append(
            f"{sum(non_tsv_host_counts.values())} non-TSV host-path lines {non_tsv_host_counts} default to "
            "agent-30/hostedtoolcache paths"
        )
    if bundle_dir_lines and not key_presence["PS4_BUNDLE_DIR"]:
        repro_problems.append(
            f"build script consumes PS4_BUNDLE_DIR ({bundle_dir_lines[0]}) but reproduce.sh does not export it"
        )
    if extra_not_in_tsv != ["assets/prepared_movies_manifest.json"] or tsv_not_staged or shaders_in_tsv:
        repro_problems.append(
            f"unexpected extras/TSV reconciliation: extra_not_in_tsv={extra_not_in_tsv} tsv_not_staged={tsv_not_staged}"
        )
    add(
        "release.reproduce_sh_audit",
        "MISMATCH" if repro_problems else "PASS",
        f"reproduce.sh repo_commit_at_build={repo_commit_at_build} repo_root_at_build={repo_root_at_build} generated_utc={gen_utc}; "
        f"extra comment lines={len(extra_comment)} inline PS4_EXTRA_FILES rows={len(inline_pairs)} "
        f"comment_pairs={len(comment_pairs)} comment==inline={comment_pairs == inline_pairs}; "
        f"inline stage prefixes={dict(sorted(stage_prefix_counts.items()))}; host roots={dict(host_roots.most_common(6))}; "
        f"all 313 rows use absolute C:/dgps4-a30 host paths={tsv_all_a30}; "
        f"exported keys={exported_keys}; key presence={key_presence}; host-path lines={dict(host_path_lines)} "
        f"({[(h['line'], h['category']) for h in host_path_lines_detail]}); PS4_BUNDLE_DIR lines={bundle_dir_lines}; "
        f"staged extras reconciliation: staged kind=extra={len(staged_extra_paths)}, TSV={len(tsv_stage_set)}, "
        f"extra_not_in_tsv={extra_not_in_tsv} (assets manifest added via build script --extra-file from "
        f"PS4_PREPARED_MOVIES_MANIFEST line 449), tsv_not_staged={tsv_not_staged}, 7 shader .sb staged via --shader-dir "
        f"(in TSV={len(shaders_in_tsv)}); problems={repro_problems}",
        {
            "repo_commit_at_build": repo_commit_at_build,
            "repo_root_at_build": repo_root_at_build,
            "generated_utc": gen_utc,
            "extra_file_comment_lines": len(extra_comment),
            "ps4_extra_files_tsv_rows": len(inline_pairs),
            "comment_tsv_matches_export_tsv": comment_pairs == inline_pairs,
            "tsv_stage_prefix_counts": dict(sorted(stage_prefix_counts.items())),
            "tsv_host_roots": dict(host_roots.most_common(10)),
            "tsv_rows_all_a30_absolute": tsv_all_a30,
            "exported_env_keys": exported_keys,
            "exported_key_presence": key_presence,
            "host_path_line_counts": dict(host_path_lines),
            "non_tsv_host_path_line_counts": non_tsv_host_counts,
            "host_path_lines_detail": host_path_lines_detail,
            "ps4_bundle_dir_lines": bundle_dir_lines,
            "host_paths_inside_inline_export": len(inline_pairs),
            "staged_extra_paths_count": len(staged_extra_paths),
            "staged_shader_paths": sorted(staged_shader_paths),
            "extra_not_in_tsv": extra_not_in_tsv,
            "tsv_not_staged": tsv_not_staged,
            "shaders_in_tsv": shaders_in_tsv,
            "script_hermetic": False,
            "problems": repro_problems,
        },
    )

    # ------------------------------------------------------------------
    # 6b. clean tag replay flow using reproduce.sh inline PS4_EXTRA_FILES
    # ------------------------------------------------------------------
    tag_build_txt = blob_text(TAG, "scripts/ps4/ci/build-ps4-full-package.sh") or ""
    tag_build_lines = tag_build_txt.splitlines()
    host_guard_lines = [
        f"L{i}: {l.strip()}" for i, l in enumerate(tag_build_lines, 1) if "host file not found" in l
    ]
    extra_pass_lines = [
        f"L{i}: {l.strip()}"
        for i, l in enumerate(tag_build_lines, 1)
        if "PKG_ARGS+=(--extra-file" in l and "EXTRA_HOSTS" in l
    ]
    extra_list_pass_lines = [
        f"L{i}: {l.strip()}" for i, l in enumerate(tag_build_lines, 1) if "PKG_ARGS+=(--extra-file-list" in l
    ]
    doc_scope_lines = [
        f"L{i}: {l.strip()}" for i, l in enumerate(tag_build_lines, 1) if "assets/ or movies/" in l
    ][:3]
    missing_local_hosts = sum(1 for h, _ in inline_pairs if not Path(h).exists())
    a30_root_present = Path("C:/dgps4-a30").exists()
    rejected_rows = stage_prefix_counts.get("analysis", 0) + stage_prefix_counts.get("data", 0)
    allowed_rows = stage_prefix_counts.get("movies", 0)
    replay_flow_expected = (
        len(inline_pairs) == 313
        and missing_local_hosts == 313
        and not a30_root_present
        and dict(stage_prefix_counts) == {"analysis": 184, "data": 43, "movies": 86}
        and rejected_rows == 227
        and allowed_rows == 86
        and bool(host_guard_lines)
        and bool(extra_pass_lines)
        and bool(extra_list_pass_lines)
        and key_presence["PS4_EXTRA_FILE_LIST"] is False
    )
    add(
        "pipeline.clean_replay_extra_files",
        "MISMATCH" if replay_flow_expected else "NOTE",
        f"reproduce.sh exports inline PS4_EXTRA_FILES (313 rows: analysis 184, data 43, movies 86) and never exports "
        f"PS4_EXTRA_FILE_LIST; tag build script iterates PS4_EXTRA_FILES ({extra_pass_lines}) with hard host-file guard "
        f"({host_guard_lines}); {missing_local_hosts}/313 host paths are missing on this RDP (C:/dgps4-a30 exists={a30_root_present}); "
        f"if hosts were supplied, {rejected_rows} analysis/data rows would be rejected by clean package_full.py "
        f"(ALLOWED_EXTRA_STAGE_PREFIXES={tag_pf.get('allowed_extra_stage_prefixes')}; only {allowed_rows} movies rows allowed); "
        f"PS4_EXTRA_FILE_LIST branch exists ({extra_list_pass_lines}) but is unused by reproduce.sh and clean package_full.py "
        f"rejects --extra-file-list (rc=2); build-script doc scope lines={doc_scope_lines}",
        {
            "inline_rows": len(inline_pairs),
            "inline_stage_prefix_counts": dict(sorted(stage_prefix_counts.items())),
            "missing_local_host_paths": missing_local_hosts,
            "a30_root_present_locally": a30_root_present,
            "rows_rejected_by_clean_package_full": rejected_rows,
            "rows_allowed_by_clean_package_full": allowed_rows,
            "tag_build_script_host_guard": host_guard_lines,
            "tag_build_script_extra_file_loop": extra_pass_lines,
            "tag_build_script_extra_file_list": extra_list_pass_lines,
            "tag_build_script_doc_scope": doc_scope_lines,
            "ps4_extra_file_list_exported_by_reproduce": key_presence["PS4_EXTRA_FILE_LIST"],
        },
    )

    # ------------------------------------------------------------------
    # 7. Staging manifest vs local canonical extract (423 staged vs 422 uroot)
    # ------------------------------------------------------------------
    staged = pr["staging"]["files"]
    staged_map = {e["path"]: e for e in staged}
    extras = pr["staging"]["extras"]
    expected_extract = [
        rec for rec in staged if rec.get("kind") != "icon" and rec.get("header_entry") is not True
    ]
    header_excluded = [rec for rec in staged if rec not in expected_extract]
    matched = 0
    staged_mismatch = []
    missing_in_uroot = []
    for rec in expected_extract:
        p = uroot / rec["path"]
        if not p.exists():
            missing_in_uroot.append(rec["path"])
            continue
        got_sha, got_bytes = sha256_file(p)
        if got_sha != rec["sha256"] or got_bytes != rec["bytes"]:
            staged_mismatch.append(
                {"path": rec["path"], "expected": [rec["sha256"], rec["bytes"]], "got": [got_sha, got_bytes]}
            )
        else:
            matched += 1
    expected_uroot_rels = {rec["path"] for rec in expected_extract}
    extra_uroot_files = sorted(uroot_rel - expected_uroot_rels)
    missing_expected_dir = sorted(expected_uroot_rels - uroot_rel)
    extraction_ok = (
        len(staged) == 423
        and len(expected_extract) == 421
        and matched == 421
        and not staged_mismatch
        and not missing_in_uroot
        and not missing_expected_dir
        and extra_uroot_files == ["sce_sys/keystone"]
        and len(extras) == 321
        and sum(e["bytes"] for e in extras) == 191388946
        and pr.get("validation", {}).get("pkg_extract", {}).get("checked_files") == 421
        and pr.get("validation", {}).get("pkg_extract", {}).get("matched_files") == 421
    )
    add(
        "staging.extract_vs_report",
        "PASS" if extraction_ok else "MISMATCH",
        f"package-report staged files={len(staged)} = inner-PFS expected {len(expected_extract)} + header-only "
        f"{len(header_excluded)} ({[(r['path'], r.get('kind'), r['bytes']) for r in header_excluded]}); "
        f"local uroot files={len(uroot_rel)} = {matched}/{len(expected_extract)} inner-PFS files matched by size+sha256 "
        f"+ extra uroot file(s) {extra_uroot_files} ({keystone_info}); report pkg_extract checked/matched="
        f"{pr.get('validation',{}).get('pkg_extract',{}).get('checked_files')}/"
        f"{pr.get('validation',{}).get('pkg_extract',{}).get('matched_files')}; extras={len(extras)} bytes={sum(e['bytes'] for e in extras)}. "
        f"Owner-noted 421 vs 422 uroot difference is explained by 2 PKG header entries (param.sfo/icon0.png) not extracted "
        f"by pkg_extract plus 96 B sce_sys/keystone header file; not a missing staged payload.",
        {
            "staged_file_count": len(staged),
            "staged_total_bytes": sum(e["bytes"] for e in staged),
            "extras_count": len(extras),
            "extras_bytes": sum(e["bytes"] for e in extras),
            "expected_inner_pfs_count": len(expected_extract),
            "header_only_excluded": [
                {"path": r["path"], "kind": r.get("kind"), "bytes": r["bytes"], "sha256": r.get("sha256")}
                for r in header_excluded
            ],
            "matched_expected_count": matched,
            "staged_mismatch": staged_mismatch[:20],
            "missing_in_uroot": missing_in_uroot[:20],
            "missing_expected_in_uroot": missing_expected_dir[:20],
            "uroot_file_count": len(uroot_rel),
            "uroot_files_not_expected": extra_uroot_files,
            "keystone": keystone_info,
            "report_pkg_extract": pr.get("validation", {}).get("pkg_extract", {}),
        },
    )

    # ------------------------------------------------------------------
    # 8. Extras accounting vs declared source tree + stale manifest + shaders + p16
    # ------------------------------------------------------------------
    extra_entries = [e for e in extras if e.get("kind") == "extra"]
    shader_entries = [e for e in extras if e.get("kind") == "shader"]
    tree_identical = []
    tree_diff = []
    absent_r8 = []
    absent_movies = []
    absent_manifest_copies = []
    absent_other = []
    for e in extra_entries:
        rel = e["path"]
        if rel in src_map:
            got_blob, _ = git_blob_sha1_for_file(uroot / rel)
            if got_blob == src_map[rel]:
                tree_identical.append(rel)
            else:
                tree_diff.append(
                    {
                        "path": rel,
                        "staged_sha256": e["sha256"],
                        "staged_bytes": e["bytes"],
                        "src_5ad3_blob": src_map[rel],
                        "staged_blob_sha1": got_blob,
                    }
                )
        elif rel.endswith(".r8"):
            absent_r8.append(e)
        elif rel.startswith("movies/movie_") and rel.endswith(".mp4"):
            absent_movies.append(rel)
        elif rel in ("assets/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"):
            absent_manifest_copies.append(e)
        else:
            absent_other.append(rel)

    # tracked font atlas manifest pins the 47 .r8 shard hashes
    font_manifest_raw = git_blob(f"{SRC_5AD3}:analysis/fonts/font_atlas_manifest.json")
    font_manifest_sha = sha256_bytes(font_manifest_raw)
    font_manifest_blob = src_map.get("analysis/fonts/font_atlas_manifest.json")
    tag_font_manifest_blob = tag_map.get("analysis/fonts/font_atlas_manifest.json")
    staged_font_manifest = next((e for e in extras if e["path"] == "analysis/fonts/font_atlas_manifest.json"), None)
    font_manifest = json.loads(font_manifest_raw.decode("utf-8"))
    shard_records = font_manifest.get("pages", [])
    page_by_file = {r.get("file"): r for r in shard_records}
    staged_r8_shas = {e["sha256"] for e in absent_r8}
    shard_shas = {r.get("sha256") for r in shard_records}
    r8_file_set = {e["path"].split("/")[-1] for e in absent_r8}
    r8_set_equal = r8_file_set == set(page_by_file)
    r8_records_ok = (
        len(absent_r8) == 47
        and len(shard_records) == 47
        and all(
            e["path"].split("/")[-1] in page_by_file
            and page_by_file[e["path"].split("/")[-1]].get("sha256") == e["sha256"]
            and page_by_file[e["path"].split("/")[-1]].get("bytes") == e["bytes"]
            for e in absent_r8
        )
    )
    r8_total_bytes = sum(e["bytes"] for e in absent_r8)
    r8_total_matches_manifest = (
        r8_total_bytes == font_manifest.get("total_page_bytes")
        and r8_total_bytes == font_manifest.get("summary", {}).get("total_page_bytes")
    )
    r8_pinned = r8_records_ok and r8_set_equal and r8_total_matches_manifest
    r8_in_tag = sum(1 for e in absent_r8 if e["path"] in tag_map)
    manifest_copy_paths = {e["path"] for e in absent_manifest_copies}
    manifest_copies_ok = (
        len(absent_manifest_copies) == 2
        and manifest_copy_paths == {"assets/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"}
        and all(
            e["sha256"] == MANIFEST_NEW["sha256"] and e["bytes"] == MANIFEST_NEW["bytes"]
            for e in absent_manifest_copies
        )
    )

    # boot pins vs 5ad3 tree + staged + inline TSV
    boot_pin_rows = {}
    inline_stage_set = {s for _, s in inline_pairs}
    for rel, (nbytes, pin) in BOOT_PINS.items():
        staged_p = uroot / rel
        src_blob = git_blob(f"{SRC_5AD3}:{rel}") if rel in src_map else None
        tag_blob = git_blob(f"{TAG}:{rel}") if rel in tag_map else None
        boot_pin_rows[rel] = {
            "staged_sha256": sha256_file(staged_p)[0] if staged_p.exists() else None,
            "staged_bytes": staged_p.stat().st_size if staged_p.exists() else None,
            "pin": pin,
            "in_5ad3_tree": rel in src_map,
            "5ad3_sha256": sha256_bytes(src_blob) if src_blob is not None else None,
            "5ad3_matches_pin": (sha256_bytes(src_blob) == pin and len(src_blob) == nbytes) if src_blob is not None else False,
            "in_tag_tree": rel in tag_map,
            "tag_matches_pin": (sha256_bytes(tag_blob) == pin and len(tag_blob) == nbytes) if tag_blob is not None else False,
            "in_ps4_extra_files_tsv": rel in inline_stage_set,
            "staged_matches_pin": staged_p.exists() and sha256_file(staged_p)[0] == pin and staged_p.stat().st_size == nbytes,
        }
    boot_pins_ok = all(
        v["5ad3_matches_pin"] and v["tag_matches_pin"] and v["in_ps4_extra_files_tsv"] and v["staged_matches_pin"]
        for v in boot_pin_rows.values()
    )

    # external shader .sb files vs agent-30 handoff shader dir
    shader_local = {}
    shader_dir = incoming / "a30" / "shaders"
    for e in sorted(shader_entries, key=lambda x: x["path"]):
        name = e["path"].split("/")[-1]
        p = shader_dir / name
        if p.exists():
            h = sha256_file(p)[0]
            shader_local[name] = {"sha256": h, "bytes": p.stat().st_size, "matches_staged": h == e["sha256"]}
        else:
            shader_local[name] = {"present": False, "staged_sha256": e["sha256"]}
    shaders_local_ok = len(shader_entries) == 7 and all(v.get("matches_staged") for v in shader_local.values())

    extras_accounted = (
        len(extra_entries) == 314
        and len(shader_entries) == 7
        and len(tree_identical) == 179
        and [d["path"] for d in tree_diff] == ["analysis/video/prepared_movies_manifest.json"]
        and len(absent_r8) == 47
        and r8_pinned
        and len(absent_movies) == 85
        and manifest_copies_ok
        and not absent_other
        and boot_pins_ok
        and sha256_bytes(font_manifest_raw) == (staged_font_manifest or {}).get("sha256")
        and shaders_local_ok
    )
    add(
        "source.extras_accounting",
        "PASS" if extras_accounted else "MISMATCH",
        f"extras total={len(extras)} = kind extra {len(extra_entries)} + shader {len(shader_entries)}; kind=extra: "
        f"identical to 5ad3 tree={len(tree_identical)}, diff={len(tree_diff)} ({[d['path'] for d in tree_diff]}), "
        f"absent={len(absent_r8)+len(absent_movies)+len(absent_manifest_copies)+len(absent_other)} "
        f"= 47 font .r8 + 85 movies/movie_*.mp4 + 2 prepared_movies_manifest.json copies (assets/, movies/) + {len(absent_other)} other; "
        f"47 .r8 shards all file/sha256/bytes-pinned by tracked analysis/fonts/font_atlas_manifest.json "
        f"(blob {str(font_manifest_blob)[:8]}, sha256 {font_manifest_sha[:12]}, staged==tracked="
        f"{sha256_bytes(font_manifest_raw) == (staged_font_manifest or {}).get('sha256')}, records_ok={r8_records_ok}, "
        f"file_set_equal={r8_set_equal}, total_bytes_matches={r8_total_matches_manifest}, .r8 in tag tree={r8_in_tag}); "
        f"manifest copies sha={MANIFEST_NEW['sha256'][:12]} x2 ok={manifest_copies_ok}; "
        f"3 boot pins match 5ad3+tag+staged+TSV={boot_pins_ok}; 7 external shader .sb local handoff match staged={shaders_local_ok}; "
        f"separate checks flag stale tracked manifest, missing GLSL sources and external host dependencies",
        {
            "extras_kind_counts": dict(Counter(e.get("kind", "?") for e in extras)),
            "kind_extra_total": len(extra_entries),
            "tree_identical": len(tree_identical),
            "tree_diff": tree_diff,
            "absent_font_r8": {
                "count": len(absent_r8),
                "bytes": r8_total_bytes,
                "pinned_by_tracked_manifest": r8_pinned,
                "records_ok": r8_records_ok,
                "file_set_equal": r8_set_equal,
                "total_bytes_matches": r8_total_matches_manifest,
                "in_tag_tree": r8_in_tag,
            },
            "absent_movies": {"count": len(absent_movies), "note": "outputs verified against prepared manifest in original.media_lineage"},
            "absent_manifest_copies": [
                {"path": e["path"], "sha256": e["sha256"], "bytes": e["bytes"]} for e in absent_manifest_copies
            ],
            "manifest_copies_ok": manifest_copies_ok,
            "absent_other": absent_other,
            "font_atlas_manifest": {
                "src_5ad3_blob": font_manifest_blob,
                "tag_blob": tag_font_manifest_blob,
                "sha256": font_manifest_sha,
                "staged_sha256": (staged_font_manifest or {}).get("sha256"),
                "shard_records": len(shard_records),
                "staged_r8": len(absent_r8),
                "sha_set_equal": staged_r8_shas == shard_shas,
                "records_ok": r8_records_ok,
                "file_set_equal": r8_set_equal,
                "total_bytes_matches": r8_total_matches_manifest,
            },
            "boot_pins": boot_pin_rows,
            "shaders": {"local_dir": str(shader_dir), "files": shader_local, "all_match": shaders_local_ok},
        },
    )

    # 8b. stale tracked prepared manifest vs staged uniform720 override
    old_manifest_raw = git_blob(f"{SRC_5AD3}:analysis/video/prepared_movies_manifest.json")
    tag_manifest_raw = git_blob(f"{TAG}:analysis/video/prepared_movies_manifest.json")
    old_manifest = json.loads(old_manifest_raw.decode("utf-8"))
    new_manifest_p = uroot / "movies/prepared_movies_manifest.json"
    new_manifest = json.loads(new_manifest_p.read_text(encoding="utf-8"))
    add(
        "source.tracked_manifest_stale",
        "MISMATCH"
        if (sha256_bytes(old_manifest_raw) == MANIFEST_OLD["sha256"] and sha256_bytes(tag_manifest_raw) == MANIFEST_OLD["sha256"])
        else "NOTE",
        f"tracked repo default analysis/video/prepared_movies_manifest.json at 5ad3c14a sha256={sha256_bytes(old_manifest_raw)[:12]} "
        f"({len(old_manifest_raw)} B, policy={old_manifest.get('policy')!r}, summary actions={old_manifest.get('summary',{}).get('actions')}, "
        f"output_bytes={old_manifest.get('summary',{}).get('output_bytes')}); tag keeps same stale blob={sha256_bytes(tag_manifest_raw)[:12]}; "
        f"canonical package stages external override {MANIFEST_NEW['sha256'][:12]} ({new_manifest_p.stat().st_size} B, policy={new_manifest.get('policy')!r}, "
        f"output_bytes={new_manifest.get('summary',{}).get('output_bytes')}) at movies/, assets/, analysis/video/. A repo-default rebuild "
        f"would embed the stale 1df0c144 manifest (p93.md residual gap #4 admits this).",
        {
            "tracked_5ad3": {"sha256": sha256_bytes(old_manifest_raw), "bytes": len(old_manifest_raw), "policy": old_manifest.get("policy"), "summary": old_manifest.get("summary")},
            "tracked_tag": {"sha256": sha256_bytes(tag_manifest_raw), "bytes": len(tag_manifest_raw)},
            "staged": {"sha256": MANIFEST_NEW["sha256"], "bytes": new_manifest_p.stat().st_size, "policy": new_manifest.get("policy"), "summary": new_manifest.get("summary")},
        },
    )

    # 8c. tag missing GLSL sources for external dg_scene3d .sb shaders
    tag_sb = sorted(p for p in tag_paths if p.endswith(".sb"))
    src_sb = sorted(p for p in src_paths if p.endswith(".sb"))
    tag_glsl_basenames = {p.split("/")[-1] for p in tag_glsl}
    shader_names = sorted(e["path"].split("/")[-1] for e in shader_entries)
    mapped_to_tag_glsl = [n for n in shader_names if (n[:-3] + ".glsl") in tag_glsl_basenames]
    unmapped_in_tag = [n for n in shader_names if (n[:-3] + ".glsl") not in tag_glsl_basenames]
    shader_gap_expected = (
        len(missing_glsl) == 2
        and len(shader_entries) == 7
        and len(tag_sb) == 0
        and len(src_sb) == 0
        and len(mapped_to_tag_glsl) == 5
        and unmapped_in_tag == ["dg_scene3d.frag.sb", "dg_scene3d.vert.sb"]
    )
    add(
        "source.shaders_tag_glsl_gap",
        "MISMATCH" if shader_gap_expected else "NOTE",
        f"tag tree has {len(tag_glsl)} .glsl files vs 5ad3 {len(src_glsl)}; missing in tag: {missing_glsl}; "
        f"tag and 5ad3 each track 0 .sb binaries ({len(tag_sb)}/{len(src_sb)}); package extras include 7 external .sb shaders "
        f"({shader_names}) from external --shader-dir C:/dgps4-a30/work/p93_a48/shaders; {len(mapped_to_tag_glsl)}/7 have matching "
        f"<name>.glsl in tag ({mapped_to_tag_glsl}); {unmapped_in_tag} have no GLSL source in the release tag "
        f"(dg_scene3d.frag.sb=3bde9545, dg_scene3d.vert.sb=78423400). A clean tag checkout cannot rebuild these two shader binaries.",
        {
            "tag_glsl": tag_glsl,
            "src_5ad3_glsl": src_glsl,
            "missing_in_tag": missing_glsl,
            "tag_sb_count": len(tag_sb),
            "src_5ad3_sb_count": len(src_sb),
            "shader_names": shader_names,
            "mapped_to_tag_glsl": mapped_to_tag_glsl,
            "unmapped_in_tag": unmapped_in_tag,
            "shader_entries": [{"path": e["path"], "sha256": e["sha256"], "bytes": e["bytes"]} for e in sorted(shader_entries, key=lambda x: x["path"])],
        },
    )

    # 8d. p16 post-closure delta not in 5ad3c14a (canonical ELF source)
    p16_5ad3_in_p16 = git("merge-base", "--is-ancestor", SRC_5AD3, P16_MERGE, check=False).returncode == 0
    p16_in_5ad3 = git("merge-base", "--is-ancestor", P16_MERGE, SRC_5AD3, check=False).returncode == 0
    p16_in_tag = git("merge-base", "--is-ancestor", P16_MERGE, TAG, check=False).returncode == 0
    p16_in_tip = git("merge-base", "--is-ancestor", P16_MERGE, P95_TIP, check=False).returncode == 0
    p16_parents = git_out("rev-list", "--parents", "-n", "1", P16_MERGE).split()[1:]
    p16_src_diff = git("diff", "--name-status", SRC_5AD3, P16_MERGE, "--", *compiled_paths).stdout.decode().splitlines()
    p16_search_files_in_5ad3 = [p for p in src_paths if "search_native_rules" in p]
    p16_subject = git_out("log", "-1", "--format=%s", P16_MERGE)
    p93_d8 = git("show", f"{D8}:reports/tasks/p93.md", check=False)
    p93_admits = False
    p93_p16_snippet = None
    if p93_d8.returncode == 0:
        txt = p93_d8.stdout.decode("utf-8", errors="replace")
        p93_admits = ("p16 post-closure delta not in" in txt) or ("search_native_rules" in txt and "5ad3c14a" in txt)
        lines = txt.splitlines()
        for i, l in enumerate(lines):
            if "p16 post-closure delta not in" in l:
                p93_p16_snippet = " | ".join(x.strip() for x in lines[i : i + 4])
                break
    p16_expected = (
        p16_5ad3_in_p16
        and not p16_in_5ad3
        and not p16_in_tag
        and not p16_in_tip
        and not p16_search_files_in_5ad3
        and len(p16_src_diff) == 4
        and p93_admits
    )
    add(
        "source.p16_delta",
        "MISMATCH" if p16_expected else "NOTE",
        f"merge {P16_MERGE} (parents={[p[:8] for p in p16_parents]}) subject={p16_subject!r}; "
        f"5ad3c14a ancestor of p16={p16_5ad3_in_p16}, p16 ancestor of 5ad3c14a={p16_in_5ad3} tag={p16_in_tag} "
        f"p95 tip={p16_in_tip}; src/cmake diff 5ad3..p16={p16_src_diff}; search_native_rules files in 5ad3 tree="
        f"{p16_search_files_in_5ad3}; d8 p93 report admits p16 gap={p93_admits} (snippet={p93_p16_snippet!r}). "
        f"Canonical ELF a1b86d9f / PKG c1d9a22a were built from declared source 5ad3c14a (final_delivery source_commit), "
        f"so the U10 overflow fix + U11/U18/U19 native search rules in {P16_MERGE} are not in the shipped source/binary.",
        {
            "p16": P16_MERGE,
            "subject": p16_subject,
            "parents": p16_parents,
            "5ad3_ancestor_of_p16": p16_5ad3_in_p16,
            "p16_ancestor_of_5ad3": p16_in_5ad3,
            "p16_ancestor_of_tag": p16_in_tag,
            "p16_ancestor_of_p95tip": p16_in_tip,
            "p16_src_cmake_diff": p16_src_diff,
            "search_native_rules_in_5ad3": p16_search_files_in_5ad3,
            "p93_report_admits_p16_gap": p93_admits,
            "p93_p16_snippet": p93_p16_snippet,
        },
    )

    # ------------------------------------------------------------------
    # 9. eboot host-path embedding + incoming ELF check
    # ------------------------------------------------------------------
    eboot_data = (uroot / "eboot.bin").read_bytes()
    eb_ascii = eboot_data.decode("latin-1")
    needles = [
        "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf",
        "dgps4-a30",
        "/app0/assets/shaders",
        "/app0/movies",
        "C:/Program Files/Git",
    ]
    occ = {n: eb_ascii.find(n) for n in needles}
    elf_host = {}
    if elf_local.exists():
        elf_ascii = elf_local.read_bytes().decode("latin-1")
        for n in ("C:/dgps4-a30", "dgps4-a30", "p93_a44_final_p95p87", "drunken_goddess.elf", "/app0/assets/shaders"):
            elf_host[n] = elf_ascii.find(n)
    add(
        "eboot.host_paths",
        "MISMATCH" if occ["dgps4-a30"] >= 0 else "PASS",
        f"eboot.bin embeds build-host path at offset {occ['C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf']} "
        f"('C:/dgps4-a30' at {occ['C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf']}); "
        f"/app0/assets/shaders @{occ['/app0/assets/shaders']}; /app0/movies @{occ['/app0/movies']}; "
        f"host shader path C:/Program Files/Git present={occ['C:/Program Files/Git'] >= 0}; "
        f"incoming/a44 ELF host-string offsets={elf_host} (host-path strings "
        f"{['C:/dgps4-a30','dgps4-a30','p93_a44_final_p95p87','drunken_goddess.elf']} all absent="
        f"{all(elf_host.get(k, -1) < 0 for k in ('C:/dgps4-a30','dgps4-a30','p93_a44_final_p95p87','drunken_goddess.elf')) if elf_host else None}; "
        f"expected runtime /app0/assets/shaders @{elf_host.get('/app0/assets/shaders')}); "
        f"non-hermetic build path is embedded by create-fself into the fSELF/PKG (benign for runtime, breaks path independence).",
        {
            "offsets": occ,
            "eboot_sha256": eboot_sha,
            "eboot_bytes": eboot_bytes,
            "incoming_elf_offsets": elf_host,
            "incoming_elf_host_path_strings_absent": all(
                elf_host.get(k, -1) < 0
                for k in ("C:/dgps4-a30", "dgps4-a30", "p93_a44_final_p95p87", "drunken_goddess.elf")
            )
            if elf_host
            else None,
        },
    )

    # ------------------------------------------------------------------
    # 10. Original-game lineage: original exe/pak -> 85 movies -> packaged outputs
    # ------------------------------------------------------------------
    orig_exe = original / "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    orig_pak = original / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    exe_sha, exe_bytes = sha256_file(orig_exe) if orig_exe.exists() else (None, 0)
    pak_sha, pak_bytes = sha256_file(orig_pak) if orig_pak.exists() else (None, 0)
    inv = json.loads((uroot / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    pm = json.loads(new_manifest_p.read_text(encoding="utf-8"))
    inv_by_rel = {m["pak_path_relative_to_mount"]: m for m in inv["movies"]}
    inv_pak_sha = (inv.get("source", {}).get("pak") or {}).get("sha256")
    inv_pak_size = (inv.get("source", {}).get("pak") or {}).get("size_bytes")
    pak_slice_ok = inv_match = out_ok = bundle_video_ok = 0
    in_sum = out_sum = 0
    digest_lines = []
    error_rows = []
    with open(orig_pak, "rb") as pfh:
        for v in sorted(pm["videos"], key=lambda x: x["index"]):
            idx = v["index"]
            src_rel = v["source_relpath"]
            im = inv_by_rel.get(src_rel)
            row_err = []
            if im is None:
                row_err.append("not_in_video_inventory")
            else:
                if im["sha256"] == v["input"]["sha256"] and im["data_size"] == v["input"]["bytes"]:
                    inv_match += 1
                else:
                    row_err.append("inventory_vs_manifest_input_mismatch")
                pfh.seek(im["data_offset"])
                blob = pfh.read(im["data_size"])
                got = sha256_bytes(blob)
                if got == im["sha256"] and len(blob) == im["data_size"]:
                    pak_slice_ok += 1
                else:
                    row_err.append(f"original_pak_slice_sha_mismatch got={got}")
            out_p = uroot / "movies" / f"movie_{idx:02d}.mp4"
            sha_o, bytes_o = sha256_file(out_p)
            if (
                sha_o == v["output"]["sha256"]
                and bytes_o == v["output"]["bytes"]
                and v["output_relpath"] == f"movies/movie_{idx:02d}.mp4"
            ):
                out_ok += 1
            else:
                row_err.append("packaged_loose_movie_vs_manifest_output_mismatch")
            bv = uroot / "assets/video" / f"movie_{idx:02d}.mp4"
            if bv.exists() and sha256_file(bv)[0] == v["output"]["sha256"]:
                bundle_video_ok += 1
            else:
                row_err.append("bundle_asset_video_vs_manifest_output_mismatch")
            in_sum += v["input"]["bytes"]
            out_sum += v["output"]["bytes"]
            digest_lines.append(f"{idx}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n")
            if row_err:
                error_rows.append({"index": idx, "source": src_rel, "errors": row_err})
    pack_digest = sha256_bytes("".join(digest_lines).encode("ascii"))
    media_ok = (
        exe_sha == ORIG_EXE_SHA
        and exe_bytes == 151393064
        and pak_sha == ORIG_PAK_SHA
        and pak_bytes == 592471391
        and inv_pak_sha == ORIG_PAK_SHA
        and inv_pak_size == 592471391
        and pak_slice_ok == 85
        and inv_match == 85
        and out_ok == 85
        and bundle_video_ok == 85
        and pack_digest == pm.get("summary", {}).get("pack_digest_sha256")
        and in_sum == 484012981
        and out_sum == 118386369
    )
    add(
        "original.media_lineage",
        "PASS" if media_ok else "MISMATCH",
        f"original exe={str(exe_sha)[:12]} ({exe_bytes} B pin {ORIG_EXE_SHA[:12]}); original pak={str(pak_sha)[:12]} ({pak_bytes} B pin {ORIG_PAK_SHA[:12]}); "
        f"video_inventory.source.pak.sha256={str(inv_pak_sha)[:12]} size={inv_pak_size}; 85 movie input slices read from original pak at "
        f"video_inventory offsets sha-match={pak_slice_ok}/85; inventory==uniform720 manifest input={inv_match}/85; "
        f"packaged uroot/movies/movie_XX.mp4==manifest output={out_ok}/85; packaged assets/video/movie_XX.mp4==manifest output={bundle_video_ok}/85; "
        f"input_bytes={in_sum} output_bytes={out_sum}; pack_digest={pack_digest[:16]} expected={str(pm.get('summary',{}).get('pack_digest_sha256'))[:16]}",
        {
            "original_exe": {"sha256": exe_sha, "bytes": exe_bytes, "pin": ORIG_EXE_SHA},
            "original_pak": {"sha256": pak_sha, "bytes": pak_bytes, "pin": ORIG_PAK_SHA},
            "video_inventory_source_pak": {"sha256": inv_pak_sha, "size_bytes": inv_pak_size},
            "movies_total": 85,
            "pak_slice_sha_ok": pak_slice_ok,
            "inventory_manifest_input_ok": inv_match,
            "packaged_loose_output_ok": out_ok,
            "packaged_asset_video_output_ok": bundle_video_ok,
            "input_bytes_sum": in_sum,
            "output_bytes_sum": out_sum,
            "pack_digest_sha256": pack_digest,
            "pack_digest_expected": pm.get("summary", {}).get("pack_digest_sha256"),
            "error_rows": error_rows[:20],
        },
    )

    # ------------------------------------------------------------------
    # 11. agent-30 handoff build scripts/inputs (local copies) vs reproduce.sh
    # ------------------------------------------------------------------
    a30 = incoming / "a30"
    a30_scripts = {}
    for name in ("run_final_a13.sh", "run_final_a50.sh", "run.sh"):
        p = a30 / name
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace")
            exports = {}
            comments = []
            for line in txt.splitlines():
                if line.strip().startswith("#"):
                    comments.append(line.strip()[:200])
                if line.strip().startswith("export ") and "=" in line:
                    k, v = line.strip()[len("export ") :].split("=", 1)
                    exports[k] = v
            a30_scripts[name] = {
                "sha256": sha256_file(p)[0],
                "bytes": p.stat().st_size,
                "exports": exports,
                "comments": comments,
            }
    a30_elves = {}
    for rel in ("elf/drunken_goddess.elf", "elf_fixed/drunken_goddess.elf"):
        p = a30 / rel
        if p.exists():
            h, n = sha256_file(p)
            a30_elves[rel] = {
                "sha256": h,
                "bytes": n,
                "matches_canonical_elf_pin": h == ELF_PIN["sha256"] and n == ELF_PIN["bytes"],
            }
    a44_build_scripts_in_tag = [
        p for p in tag_paths if p.endswith(".sh") and ("run_final" in p or "a44" in p)
    ]
    manifest_variants = {}
    for name in (
        "prepared_movies_manifest.uniform720.json",
        "prepared_movies_manifest.uniform720.agent12-370f53cf.json",
    ):
        p = a30 / name
        if p.exists():
            h, n = sha256_file(p)
            manifest_variants[name] = {"sha256": h, "bytes": n, "matches_staged_manifest": h == MANIFEST_NEW["sha256"] and n == MANIFEST_NEW["bytes"]}
    tsv_agent12 = a30 / "extra_files_313.agent12.tsv"
    tsv_plain = a30 / "extra_files_313.tsv"
    tsv_check = {}
    if tsv_agent12.exists():
        txt = tsv_agent12.read_text(encoding="utf-8")
        pairs = [tuple(x.split("\t", 1)) for x in txt.splitlines() if x.strip() and "\t" in x]
        tsv_check["agent12"] = {
            "sha256": sha256_file(tsv_agent12)[0],
            "bytes": tsv_agent12.stat().st_size,
            "rows": len(pairs),
            "equals_reproduce_inline": pairs == inline_pairs,
            "matches_pin": sha256_file(tsv_agent12)[0] == EXTRA_AGENT12_SHA,
        }
    if tsv_plain.exists():
        txt_p = tsv_plain.read_text(encoding="utf-8")
        pairs_p = [tuple(x.split("\t", 1)) for x in txt_p.splitlines() if x.strip() and "\t" in x]
        a12_txt = tsv_agent12.read_text(encoding="utf-8") if tsv_agent12.exists() else ""
        pairs_a = [tuple(x.split("\t", 1)) for x in a12_txt.splitlines() if x.strip() and "\t" in x]
        diffs = [{"row": i + 1, "plain": list(x), "agent12": list(y)} for i, (x, y) in enumerate(zip(pairs_p, pairs_a)) if x != y]
        tsv_check["plain"] = {
            "sha256": hashlib.sha256(txt_p.encode("utf-8")).hexdigest(),
            "bytes": tsv_plain.stat().st_size,
            "rows": len(pairs_p),
            "equals_reproduce_inline": pairs_p == inline_pairs,
            "matches_pin": hashlib.sha256(txt_p.encode("utf-8")).hexdigest() == EXTRA_PLAIN_SHA,
            "diff_rows_vs_agent12": diffs,
        }
    a13_exports = a30_scripts.get("run_final_a13.sh", {}).get("exports", {})
    missing_in_repro = [k for k in a13_exports if k not in exported_keys]
    a30_scripts_mismatch = bool(a30_scripts) and bool(missing_in_repro) and bool(a30_elves) and not any(
        v["matches_canonical_elf_pin"] for v in a30_elves.values()
    )
    add(
        "pipeline.a30_build_scripts",
        "MISMATCH" if a30_scripts_mismatch else ("NOTE" if not a30_scripts else "PASS"),
        f"agent-30 handoff scripts present={list(a30_scripts)} (closest surviving build-command copies; these target a48 independent "
        f"builds with comment 'GNM-ON ELF be81fbd2', NOT the canonical a44 build): run_final_a13.sh exports PS4_ELF="
        f"{a13_exports.get('PS4_ELF')} PS4_RENDER_PS4_GNM={a13_exports.get('PS4_RENDER_PS4_GNM')} "
        f"PS4_EXTRA_FILE_LIST={a13_exports.get('PS4_EXTRA_FILE_LIST')} PS4_PREPARED_MOVIES_MANIFEST="
        f"{a13_exports.get('PS4_PREPARED_MOVIES_MANIFEST')} PS4_PACKAGE_KEEP_EXTRACT={a13_exports.get('PS4_PACKAGE_KEEP_EXTRACT')}; "
        f"exports in run_final_a13.sh absent from reproduce.sh={missing_in_repro}; a30 ELFs={ {k: (v['sha256'][:12], v['bytes'], v['matches_canonical_elf_pin']) for k, v in a30_elves.items()} } "
        f"(canonical ELF pin a1b86d9f 8561560 B); canonical a44 build script in tag tree={a44_build_scripts_in_tag}; "
        f"manifest variants={ {k: (v['sha256'][:12], v['bytes'], v['matches_staged_manifest']) for k, v in manifest_variants.items()} }; "
        f"extra_files_313.agent12.tsv sha={tsv_check.get('agent12',{}).get('sha256','')[:12]} bytes={tsv_check.get('agent12',{}).get('bytes')} "
        f"rows={tsv_check.get('agent12',{}).get('rows')} equals reproduce inline={tsv_check.get('agent12',{}).get('equals_reproduce_inline')} "
        f"pin_ok={tsv_check.get('agent12',{}).get('matches_pin')}; plain extra_files_313.tsv sha={tsv_check.get('plain',{}).get('sha256','')[:12]} "
        f"bytes={tsv_check.get('plain',{}).get('bytes')} rows={tsv_check.get('plain',{}).get('rows')} pin_ok={tsv_check.get('plain',{}).get('matches_pin')} "
        f"diff rows vs agent12={[d['row'] for d in tsv_check.get('plain',{}).get('diff_rows_vs_agent12',[])]} "
        f"(host filename plain uniform720 vs agent12 uniform720.agent12-370f53cf, stage columns identical); "
        f"handoff script paths use /c/dgps4-a30/work/p93_a48/tree while canonical build-info/package-report record "
        f"p93_a44_final_p95p87 (path drift); incoming/a44 build-info/package-report/ELF match tag pins in release.metadata_hashes.",
        {
            "a30_scripts": a30_scripts,
            "a30_elves": a30_elves,
            "canonical_elf_pin": ELF_PIN,
            "a44_build_scripts_in_tag": a44_build_scripts_in_tag,
            "manifest_variants": manifest_variants,
            "extra_files_tsv": tsv_check,
            "run_final_a13_exports_absent_from_reproduce": missing_in_repro,
        },
    )

    # ------------------------------------------------------------------
    # 12. Verdict roll-up
    # ------------------------------------------------------------------
    mismatches = [c["id"] for c in checks if c["status"] == "MISMATCH"]
    passes = [c["id"] for c in checks if c["status"] == "PASS"]
    notes = [c["id"] for c in checks if c["status"] == "NOTE"]
    blocked = [c["id"] for c in checks if c["status"] == "BLOCKED"]
    overall = "MISMATCH" if mismatches else ("PASS" if not notes and not blocked else "PASS_WITH_NOTES")
    result = {
        "schema": "dgps4.par02.agent3.p02e.v4",
        "row": "P02-E",
        "agent": "agent-3",
        "role": "helper",
        "generated_utc": utc_now(),
        "verdict": overall,
        "summary": {
            "checks": len(checks),
            "PASS": passes,
            "MISMATCH": mismatches,
            "NOTE": notes,
            "BLOCKED": blocked,
        },
        "inputs": {
            "repo": str(repo),
            "pkg": {"path": str(pkg), "sha256": pkg_sha, "bytes": pkg_bytes},
            "uroot": {"path": str(uroot), "files": len(uroot_rel), "bytes": uroot_total},
            "original": str(original),
            "incoming": str(incoming),
            "pins": {
                "tag": TAG,
                "a8fc": A8FC,
                "d8": D8,
                "src_5ad3c14a": SRC_5AD3,
                "p95_tip": P95_TIP,
                "main": MAIN,
                "hotfix_a30": HOTFIX_A30,
                "p16_merge": P16_MERGE,
            },
        },
        "checks": checks,
    }
    write_json(out_path, result)
    print(
        f"P02-E agent-3 verdict={overall} checks={len(checks)} PASS={len(passes)} "
        f"MISMATCH={len(mismatches)} NOTE={len(notes)} BLOCKED={len(blocked)}"
    )
    for c in checks:
        print(f"  [{c['status']:8s}] {c['id']}: {c['detail'][:240]}")
    print(f"evidence -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
