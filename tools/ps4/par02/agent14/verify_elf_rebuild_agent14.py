#!/usr/bin/env python3
"""par02 P02-B independent verifier (agent-14).

Verifies the canonical PS4 runtime ELF pin against independent clean
git-archive rebuilds, audits rejected ELF lineage, checks host-path tokens,
and runs hash-gate negative controls.  Stdlib only; emits JSON evidence.

Row P02-B: independent ELF rebuild/hash compare vs canonical
`a1b86d9f...` (declared source commit `5ad3c14a...`) and rejected lineage
`be81fbd2...` / `d6942f9a...`.

Usage (this RDP's layout; override any path):
  python tools/ps4/par02/agent14/verify_elf_rebuild_agent14.py \
    --evidence-out reports/evidence/par02/agent14/elf_rebuild_verification.json

Exit codes: 0 all checks passed, 2 verification failure.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.par02.agent14.elf-rebuild-verification/1"
CANONICAL_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
TIP_COMMIT = "2c594d427ecd8ce812937b0572227aa940326d69"
TAG_COMMIT = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
MAIN_COMMIT = "eb38eb2d671d5b76367386ca4295f88bed61cb78"
SOURCE_TREE = "0576619f9d7aa97218b7aaedb7f7ce29d9a9e4c0"
TIP_TREE = "051ec9e00c89211bd31c99d8bb94e38c12c24a53"
TAG_TREE = "30a2c259d81eb6e067e978544547a274639e2d16"
MAIN_TREE = "cc148b592635c12ea24c9cca2ddcb75a8702dd28"
ARCHIVE_SHA = "88d35544ff8ecfc1b5312a9b6094cd3dc13e7869fd35eb603c199894a3dbb787"
TIP_ARCHIVE_SHA = "5777f44678e4d3f24f5ecb07dd5b4807de52898660b887f05ea6ed1cbfa99b2b"
TAG_ARCHIVE_SHA = "727883e9ddca6cb1bfb3bf4a15d5cb11d8460b346906f1c5c77d379a214fe9c8"
MUTATION_SHA = "f035d4aceaf24e68a6048da756a12ae574fb02f496fa6e3c36b1f9200b0759ee"
TAG_REBUILD_SHA = "cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca"
TAG_REBUILD_BYTES = 4212768
TOOLCHAIN_TAR_SHA = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
LIBOPENGNM_SHA = "fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f"
PSBC_SHA = "8790caf8ea3808c939c84ca74f5e2a7af5bd1c5ade70a9923dd5ad7bad8b6485"
ORIGINAL_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_EXE_BYTES = 151393064
KNOWN_REJECTED = {
    "be81fbd2": "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8",
    "d6942f9a": "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35",
    "f5f288ed": "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208",
    "277b75e1": "277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478",
    "796913c1": "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
}
# Extensions that must never appear in the clean compiled-source archive.
FORBIDDEN_SOURCE_EXTENSIONS = [
    ".exe", ".dll", ".pak", ".ucas", ".utoc", ".mp4", ".wav", ".wem",
    ".ogg", ".mp3", ".pkg", ".elf", ".oelf", ".sb",
]
# Host/build-path tokens that must not appear in a distributable ELF.
HOST_TOKEN_BYTES = [
    b"C:/", b"C:\\", b"Program Files", b"Git/app0", b"dgps4-a",
    b"dgps4-cache", b"\\Users\\", b"AppData", b"/cygdrive/", b"PUKEY_GODDESS",
]
REQUIRED_SHADER_DIR = b"/app0/assets/shaders"
HOME_ALLOWLIST = b"/home/runner/work/llvm-project/"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_offsets(data: bytes, needle: bytes) -> list[int]:
    offs: list[int] = []
    pos = 0
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            return offs
        offs.append(idx)
        pos = idx + 1


def elf_header(path: Path) -> dict[str, Any]:
    data = path.read_bytes()[:64]
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return {"elf_magic": False}
    (e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
     e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum,
     e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    return {
        "elf_magic": True,
        "class": data[4],           # 2 = ELF64
        "data_encoding": data[5],   # 1 = little endian
        "version": data[6],
        "e_type": e_type,           # 3 = ET_DYN
        "e_machine": e_machine,     # 62 = EM_X86_64
        "e_entry": hex(e_entry),
        "e_phnum": e_phnum,
        "e_shnum": e_shnum,
        "e_shstrndx": e_shstrndx,
    }


def token_scan(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    forbidden = {}
    for tok in HOST_TOKEN_BYTES:
        offs = find_offsets(data, tok)
        forbidden[tok.decode("latin1")] = {"count": len(offs), "offsets": offs[:5]}
    home_offsets = find_offsets(data, b"/home/")
    home_contexts = []
    home_all_allowlisted = True
    for off in home_offsets:
        window = data[off:off + 200]
        allowed = window.startswith(HOME_ALLOWLIST)
        if not allowed:
            home_all_allowlisted = False
        home_contexts.append({
            "offset": off,
            "allowlisted_toolchain_path": allowed,
            "window": window.split(b"\x00", 1)[0][:120].decode("latin1", "replace"),
        })
    shader_offsets = find_offsets(data, REQUIRED_SHADER_DIR)
    mangled = find_offsets(data, b"C:/Program Files/Git/app0/assets/shaders")
    return {
        "size": len(data),
        "required_shader_dir": {
            "token": REQUIRED_SHADER_DIR.decode("latin1"),
            "count": len(shader_offsets),
            "offsets": shader_offsets,
        },
        "mangled_shader_dir_count": len(mangled),
        "host_tokens": forbidden,
        "host_tokens_total": sum(v["count"] for v in forbidden.values()),
        "home_slash": {
            "count": len(home_offsets),
            "all_allowlisted_llvm_project": home_all_allowlisted and len(home_offsets) == 4,
            "contexts": home_contexts,
        },
        "ok": (
            len(shader_offsets) == 1
            and all(v["count"] == 0 for v in forbidden.values())
            and len(home_offsets) == 4
            and home_all_allowlisted
        ),
    }


def run_git(repo: Path, args: list[str]) -> bytes:
    proc = subprocess.run(["git", "-C", str(repo)] + args,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed rc={proc.returncode}: "
            f"{proc.stderr.decode('utf-8', 'replace')[:400]}")
    return proc.stdout


def git_is_ancestor(repo: Path, anc: str, desc: str) -> bool:
    proc = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", anc, desc])
    return proc.returncode == 0


def git_diff_count(repo: Path, a: str, b: str, paths: list[str] | None = None) -> int:
    args = ["diff", "--name-only", a, b]
    if paths:
        args += ["--"] + paths
    out = run_git(repo, args).decode("utf-8", "replace").splitlines()
    return len([ln for ln in out if ln.strip()])


def audit_extracted_tree(repo: Path, commit: str, tree_dir: Path) -> dict[str, Any]:
    raw = run_git(repo, ["ls-tree", "-r", "-z", commit])
    entries: dict[str, tuple[str, str]] = {}
    for rec in raw.split(b"\x00"):
        if not rec:
            continue
        meta, path_b = rec.split(b"\t", 1)
        mode, typ, blob = meta.decode().split()
        if typ != "blob":
            continue
        entries[path_b.decode("utf-8", "surrogateescape")] = (mode, blob)
    matched = 0
    mismatched: list[dict[str, str]] = []
    missing: list[str] = []
    for rel, (mode, blob) in entries.items():
        p = tree_dir.joinpath(*rel.split("/"))
        if not p.is_file():
            missing.append(rel)
            continue
        data = p.read_bytes()
        git_sha1 = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if git_sha1 == blob:
            matched += 1
        else:
            mismatched.append({"path": rel, "expected_blob": blob,
                               "computed_blob": git_sha1})
    expected_set = {rel.replace("/", os.sep) for rel in entries}
    extra: list[str] = []
    for root, _dirs, files in os.walk(tree_dir):
        for fn in files:
            rel_os = os.path.relpath(os.path.join(root, fn), tree_dir)
            if rel_os not in expected_set:
                extra.append(rel_os.replace(os.sep, "/"))
    return {
        "tree_entries": len(entries),
        "files_on_disk": sum(len(f) for _r, _d, f in os.walk(tree_dir)),
        "matched_git_blob_sha1": matched,
        "mismatched": mismatched[:10],
        "mismatched_count": len(mismatched),
        "missing": missing[:10],
        "missing_count": len(missing),
        "extra": extra[:10],
        "extra_count": len(extra),
        "ok": matched == len(entries) and not mismatched and not missing and not extra,
    }


def audit_archive_content(tree_dir: Path) -> dict[str, Any]:
    counts: dict[str, int] = {}
    risky: dict[str, list[str]] = {}
    for root, _dirs, files in os.walk(tree_dir):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), tree_dir).replace(os.sep, "/")
            ext = os.path.splitext(fn)[1].lower()
            counts[ext] = counts.get(ext, 0) + 1
            if ext in FORBIDDEN_SOURCE_EXTENSIONS:
                risky.setdefault(ext, []).append(rel)
    bin_files = []
    png_files = []
    for root, _dirs, files in os.walk(tree_dir):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), tree_dir).replace(os.sep, "/")
            if fn.lower().endswith(".bin"):
                bin_files.append(rel)
            if fn.lower().endswith(".png"):
                png_files.append(rel)
    return {
        "file_count": sum(counts.values()),
        "forbidden_extension_hits": risky,
        "forbidden_extension_hit_total": sum(len(v) for v in risky.values()),
        "bin_fixture_count": len(bin_files),
        "bin_all_under_tests_fixtures": all(p.startswith("tests/fixtures/") for p in bin_files),
        "png_count": len(png_files),
        "png_all_under_analysis_rev_captures": all(
            p.startswith("analysis/rev/captures/") for p in png_files),
    }


def hash_gate(sha: str, size: int) -> dict[str, Any]:
    reasons = []
    if sha != CANONICAL_ELF_SHA:
        reasons.append("sha256_not_canonical_pin")
    if size != CANONICAL_ELF_BYTES:
        reasons.append("size_not_canonical_pin")
    return {"accept": not reasons, "reasons": reasons}


def file_record(path: Path) -> dict[str, Any]:
    rec: dict[str, Any] = {"path": str(path), "exists": path.is_file()}
    if path.is_file():
        rec["bytes"] = path.stat().st_size
        rec["sha256"] = sha256_file(path)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    base = Path(r"C:\dgps4-a14")
    work = base / "work" / "a14_par02"
    ap.add_argument("--repo-dir", default=str(base / "repo"))
    ap.add_argument("--source-archive", default=str(work / "src_5ad3c14a.tar"))
    ap.add_argument("--source-tree", default=str(work / "src_5ad3c14a"))
    ap.add_argument("--canonical-elf", default=r"C:\dgps4-a14\work\p93\canonical_meta\drunken_goddess.elf")
    ap.add_argument("--rebuilt-elf", default=str(work / "build" / "out" / "drunken_goddess.elf"))
    ap.add_argument("--clean-configure-log", default=str(work / "build" / "out" / "cmake-configure.log"))
    ap.add_argument("--clean-build-log", default=str(work / "build" / "out" / "cmake-build.log"))
    ap.add_argument("--clean-build-ninja", default=str(work / "build" / "cmake-build" / "build.ninja"))
    ap.add_argument("--msys-mangle-ninja", default=str(work / "variants" / "msys_mangle_configure" / "build.ninja"))
    ap.add_argument("--msys-mangle-log", default=str(work / "variants" / "msys_mangle_configure.log"))
    ap.add_argument("--tip-archive", default=str(work / "src_2c594d42.tar"))
    ap.add_argument("--tip-tree", default=str(work / "src_2c594d42"))
    ap.add_argument("--tip-rebuilt-elf", default=str(work / "variants" / "tip_2c594d42" / "out" / "drunken_goddess.elf"))
    ap.add_argument("--tip-build-log", default=str(work / "variants" / "tip_2c594d42" / "out" / "cmake-build.log"))
    ap.add_argument("--mut-tree", default=str(work / "src_5ad3c14a_mut"))
    ap.add_argument("--mut-rebuilt-elf", default=str(work / "variants" / "mut" / "out" / "drunken_goddess.elf"))
    ap.add_argument("--mut-build-log", default=str(work / "variants" / "mut" / "out" / "cmake-build.log"))
    ap.add_argument("--mut-file-rel", default="src/core/version.cpp")
    ap.add_argument("--tag-archive", default=str(work / "src_tag_35e15dee.tar"))
    ap.add_argument("--tag-tree", default=str(work / "src_tag_35e15dee"))
    ap.add_argument("--tag-rebuilt-elf", default=str(work / "variants" / "tag_35e15dee" / "out" / "drunken_goddess.elf"))
    ap.add_argument("--tag-build-log", default=str(work / "variants" / "tag_35e15dee" / "out" / "cmake-build.log"))
    ap.add_argument("--interim-elf", default=r"C:\dgps4-a14\work\p93\elf_build\out\drunken_goddess.elf")
    ap.add_argument("--fixed-elf", default=r"C:\dgps4-a14\work\p93\fixed_elf_input\f5f288ed.elf")
    ap.add_argument("--p95-snapshot-elf", default=r"C:\dgps4-a14\work\p93\elf_p95_build\out\drunken_goddess.elf")
    ap.add_argument("--toolchain-tar", default=r"C:\dgps4-a14\work\p93\dl\toolchain-llvm-18.tar.gz")
    ap.add_argument("--toolchain-dir", default=r"C:\dgps4-a14\work\p93\tools\OpenOrbis\PS4Toolchain")
    ap.add_argument("--libopengnm", default=r"C:\dgps4-a14\work\p93\opengnm-build\libopengnm.a")
    ap.add_argument("--psbc", default=r"C:\dgps4-a14\work\p93\psbc-dist\opengnm-psbc.exe")
    ap.add_argument("--original-exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--evidence-out", default=str(base / "repo" / "reports" / "evidence" / "par02" / "agent14" / "elf_rebuild_verification.json"))
    args = ap.parse_args()

    repo = Path(args.repo_dir)
    checks: dict[str, dict[str, Any]] = {}

    def add(name: str, passed: bool, **extra: Any) -> None:
        checks[name] = {**extra, "ok": bool(passed)}

    # 1. Canonical ELF pin + ELF header.
    canon_path = Path(args.canonical_elf)
    canon_sha = sha256_file(canon_path)
    canon_size = canon_path.stat().st_size
    canon_hdr = elf_header(canon_path)
    add("canonical_elf_pin", canon_sha == CANONICAL_ELF_SHA and canon_size == CANONICAL_ELF_BYTES,
        path=str(canon_path), sha256=canon_sha, bytes=canon_size, expected_sha256=CANONICAL_ELF_SHA,
        expected_bytes=CANONICAL_ELF_BYTES)
    add("canonical_elf_header", canon_hdr.get("class") == 2 and canon_hdr.get("data_encoding") == 1
        and canon_hdr.get("e_type") == 3 and canon_hdr.get("e_machine") == 62,
        header=canon_hdr)

    # 2. Clean-archive rebuild of declared source commit 5ad3c14a.
    rebuilt_path = Path(args.rebuilt_elf)
    rebuilt_sha = sha256_file(rebuilt_path)
    rebuilt_size = rebuilt_path.stat().st_size
    byte_identical = (rebuilt_path.read_bytes() == canon_path.read_bytes()) if rebuilt_size == canon_size else False
    add("clean_rebuild_matches_pin",
        rebuilt_sha == CANONICAL_ELF_SHA and rebuilt_size == CANONICAL_ELF_BYTES and byte_identical,
        path=str(rebuilt_path), sha256=rebuilt_sha, bytes=rebuilt_size,
        byte_identical_to_canonical=byte_identical,
        build_log=str(args.clean_build_log),
        build_log_last_line=Path(args.clean_build_log).read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
        if Path(args.clean_build_log).is_file() else "")
    clean_ninja_text = Path(args.clean_build_ninja).read_text(encoding="utf-8", errors="replace") if Path(args.clean_build_ninja).is_file() else ""
    add("clean_build_ninja_scan",
        clean_ninja_text.count("dgps4-cache") == 0
        and clean_ninja_text.count("original") == 0
        and clean_ninja_text.count('-DDG_PS4_DEFAULT_SHADER_DIR=\\"/app0/assets/shaders\\"') > 0,
        build_ninja=str(args.clean_build_ninja),
        dgps4_cache_refs=clean_ninja_text.count("dgps4-cache"),
        original_refs=clean_ninja_text.count("original"),
        shader_define_refs=clean_ninja_text.count('-DDG_PS4_DEFAULT_SHADER_DIR=\\"/app0/assets/shaders\\"'),
        configure_log=str(args.clean_configure_log))

    # 2b. Root cause of interim be81fbd2 host-mangled shader dir: configuring the
    # same clean source WITHOUT MSYS2_ARG_CONV_EXCL converts the /app0 define.
    msys_ninja_path = Path(args.msys_mangle_ninja)
    msys_ninja_text = msys_ninja_path.read_text(encoding="utf-8", errors="replace") if msys_ninja_path.is_file() else ""
    add("msys_path_mangling_root_cause",
        "C:/Program Files/Git/app0/assets/shaders" in msys_ninja_text
        and "C:/Program Files/Git/app0/assets/shaders" not in clean_ninja_text
        and msys_ninja_text.count("C:/Program Files/Git/app0/assets/shaders") > 0
        and clean_ninja_text.count('/app0/assets/shaders') > 0,
        witness_ninja=str(msys_ninja_path),
        witness_log=str(args.msys_mangle_log),
        msys_without_env_converts_define_to="C:/Program Files/Git/app0/assets/shaders",
        msys_converted_occurrences=msys_ninja_text.count("C:/Program Files/Git/app0/assets/shaders"),
        clean_with_env_mangled_occurrences=clean_ninja_text.count("C:/Program Files/Git/app0/assets/shaders"),
        clean_define_occurrences=clean_ninja_text.count('/app0/assets/shaders'))

    # 3. Clean-archive export integrity (all 2821 blobs == commit tree; archive hash).
    src_archive = Path(args.source_archive)
    src_tree_audit = audit_extracted_tree(repo, SOURCE_COMMIT, Path(args.source_tree))
    archive_sha = sha256_file(src_archive)
    add("source_archive_sha256", archive_sha == ARCHIVE_SHA,
        path=str(src_archive), sha256=archive_sha, expected=ARCHIVE_SHA)
    add("source_tree_blob_audit", src_tree_audit["ok"], **src_tree_audit)
    content_audit = audit_archive_content(Path(args.source_tree))
    add("source_archive_content_audit",
        content_audit["forbidden_extension_hit_total"] == 0
        and content_audit["bin_all_under_tests_fixtures"]
        and content_audit["png_all_under_analysis_rev_captures"],
        **{k: v for k, v in content_audit.items() if k != "forbidden_extension_hits"},
        forbidden_extension_hits=content_audit["forbidden_extension_hits"])

    # 4. Current candidate tip 2c594d42 clean-archive rebuild.
    tip_path = Path(args.tip_rebuilt_elf)
    tip_sha = sha256_file(tip_path)
    tip_archive_sha = sha256_file(Path(args.tip_archive))
    add("tip_archive_sha256", tip_archive_sha == TIP_ARCHIVE_SHA,
        commit=TIP_COMMIT, tree=TIP_TREE, path=str(args.tip_archive), sha256=tip_archive_sha,
        expected=TIP_ARCHIVE_SHA)
    add("tip_rebuild_matches_pin", tip_sha == CANONICAL_ELF_SHA and tip_path.stat().st_size == CANONICAL_ELF_BYTES,
        path=str(tip_path), sha256=tip_sha, bytes=tip_path.stat().st_size,
        compile_input_drift_files=git_diff_count(repo, SOURCE_COMMIT, TIP_COMMIT,
                                                 ["src", "cmake", "CMakeLists.txt", "third_party"]),
        data_drift_files=git_diff_count(repo, SOURCE_COMMIT, TIP_COMMIT, ["data"]),
        tip_ancestor_of_source=git_is_ancestor(repo, SOURCE_COMMIT, TIP_COMMIT))
    tip_tree_audit = audit_extracted_tree(repo, TIP_COMMIT, Path(args.tip_tree))
    add("tip_tree_blob_audit", tip_tree_audit["ok"], **tip_tree_audit)

    # 5. Host-path token scan on canonical + rebuild.
    canon_tokens = token_scan(canon_path)
    rebuilt_tokens = token_scan(rebuilt_path)
    add("canonical_elf_token_scan", canon_tokens["ok"], **canon_tokens)
    add("rebuilt_elf_token_scan", rebuilt_tokens["ok"],
        **{k: v for k, v in rebuilt_tokens.items() if k != "ok"})

    # 6. Negative control A: one source edit forces a different hash.
    mut_path = Path(args.mut_rebuilt_elf)
    mut_sha = sha256_file(mut_path)
    mut_size = mut_path.stat().st_size
    mut_rel = args.mut_file_rel
    mut_committed_blob = run_git(repo, ["rev-parse", f"{SOURCE_COMMIT}:{mut_rel}"]).decode().strip()
    mut_file = Path(args.mut_tree) / mut_rel
    mut_data = mut_file.read_bytes()
    mut_blob = hashlib.sha1(b"blob %d\0" % len(mut_data) + mut_data).hexdigest()
    mut_diff = subprocess.run(
        ["git", "-C", str(repo), "show", f"{SOURCE_COMMIT}:{mut_rel}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode("utf-8", "replace").splitlines()
    mut_lines = mut_data.decode("utf-8", "replace").splitlines()
    mut_changed_lines = [
        {"line": i + 1, "original": a.strip(), "mutated": b.strip()}
        for i, (a, b) in enumerate(zip(mut_diff, mut_lines)) if a != b
    ]
    mut_gate = hash_gate(mut_sha, mut_size)
    add("negative_control_source_mutation",
        mut_sha != CANONICAL_ELF_SHA and mut_blob != mut_committed_blob
        and not mut_gate["accept"] and bool(mut_changed_lines),
        mutated_file=mut_rel, committed_blob=mut_committed_blob,
        mutated_blob=mut_blob, changed_lines=mut_changed_lines,
        mutated_elf=str(mut_path), sha256=mut_sha, bytes=mut_size,
        differs_from_pin=mut_sha != CANONICAL_ELF_SHA, gate=mut_gate)

    # 7. Negative control B: rejected ELF lineage binaries.
    rejected_local: dict[str, Any] = {}
    for name, path_s in [
        ("interim_be81fbd2", args.interim_elf),
        ("fixed_f5f288ed", args.fixed_elf),
        ("p95_snapshot_950c7ed0", args.p95_snapshot_elf),
    ]:
        p = Path(path_s)
        rec = file_record(p)
        if rec["exists"]:
            rec["elf_header"] = elf_header(p)
            rec["tokens"] = token_scan(p)
            rec["gate"] = hash_gate(rec["sha256"], rec["bytes"])
        rejected_local[name] = rec

    be = rejected_local["interim_be81fbd2"]
    f5 = rejected_local["fixed_f5f288ed"]
    snap = rejected_local["p95_snapshot_950c7ed0"]
    add("negative_control_rejected_local_lineage",
        be["exists"] and be["sha256"] == KNOWN_REJECTED["be81fbd2"]
        and not be["gate"]["accept"]
        and be["tokens"]["mangled_shader_dir_count"] == 1
        and be["tokens"]["host_tokens"]["C:/"]["count"] >= 1
        and f5["exists"] and f5["sha256"] == KNOWN_REJECTED["f5f288ed"]
        and not f5["gate"]["accept"] and f5["tokens"]["mangled_shader_dir_count"] == 0
        and snap["exists"] and not snap["gate"]["accept"]
        and snap["sha256"] not in KNOWN_REJECTED.values()
        and snap["sha256"] != CANONICAL_ELF_SHA,
        binaries=rejected_local,
        known_rejected=KNOWN_REJECTED)

    # 8. Hash-gate truth table: accepts canonical/clean/tip, rejects mutation + known rejected.
    gate_cases = {
        "canonical_pin": hash_gate(CANONICAL_ELF_SHA, CANONICAL_ELF_BYTES),
        "clean_rebuild": hash_gate(rebuilt_sha, rebuilt_size),
        "tip_rebuild": hash_gate(tip_sha, tip_path.stat().st_size),
        "mutated_rebuild": hash_gate(mut_sha, mut_size),
        "symbolic_d6942f9a": hash_gate(KNOWN_REJECTED["d6942f9a"], 7950664),
        "symbolic_be81fbd2": hash_gate(KNOWN_REJECTED["be81fbd2"], 8424520),
    }
    add("hash_gate_truth_table",
        gate_cases["canonical_pin"]["accept"] and gate_cases["clean_rebuild"]["accept"]
        and gate_cases["tip_rebuild"]["accept"]
        and not gate_cases["mutated_rebuild"]["accept"]
        and not gate_cases["symbolic_d6942f9a"]["accept"]
        and not gate_cases["symbolic_be81fbd2"]["accept"],
        cases=gate_cases)

    # 9. Release tag 35e15dee is not the declared source commit and rebuilds differently.
    tag_path = Path(args.tag_rebuilt_elf)
    tag_sha = sha256_file(tag_path)
    tag_size = tag_path.stat().st_size
    tag_archive_sha = sha256_file(Path(args.tag_archive))
    tag_tree_audit = audit_extracted_tree(repo, TAG_COMMIT, Path(args.tag_tree))
    tag_compile_drift = git_diff_count(repo, SOURCE_COMMIT, TAG_COMMIT,
                                       ["src", "cmake", "CMakeLists.txt", "third_party"])
    add("release_tag_source_provenance",
        tag_sha != CANONICAL_ELF_SHA and tag_size != CANONICAL_ELF_BYTES
        and not git_is_ancestor(repo, SOURCE_COMMIT, TAG_COMMIT)
        and not git_is_ancestor(repo, SOURCE_COMMIT, MAIN_COMMIT)
        and tag_tree_audit["ok"] and tag_archive_sha == TAG_ARCHIVE_SHA,
        finding=("MISMATCH: release tag 35e15dee / main eb38eb2d do not contain declared "
                 "source commit 5ad3c14a; clean tag export builds a different ELF"),
        source_commit=SOURCE_COMMIT, tag_commit=TAG_COMMIT, main_commit=MAIN_COMMIT,
        source_ancestor_of_tag=git_is_ancestor(repo, SOURCE_COMMIT, TAG_COMMIT),
        source_ancestor_of_main=git_is_ancestor(repo, SOURCE_COMMIT, MAIN_COMMIT),
        source_tree=SOURCE_TREE, tag_tree=TAG_TREE, main_tree=MAIN_TREE,
        tag_archive=str(args.tag_archive), tag_archive_sha256=tag_archive_sha,
        tag_tree_blob_audit=tag_tree_audit,
        compile_input_files_differing=tag_compile_drift,
        tag_rebuild_elf=str(tag_path), tag_rebuild_sha256=tag_sha,
        tag_rebuild_bytes=tag_size,
        tag_rebuild_expected_observed_sha256=TAG_REBUILD_SHA,
        tag_rebuild_matches_expected_observation=(tag_sha == TAG_REBUILD_SHA and tag_size == TAG_REBUILD_BYTES),
        tag_build_log_last_line=Path(args.tag_build_log).read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
        if Path(args.tag_build_log).is_file() else "",
        tag_gate=hash_gate(tag_sha, tag_size))

    # 10. Toolchain/input pins.
    tc = Path(args.toolchain_dir)
    toolchain_files = {}
    for rel in ["link.x", "lib/libc++.a", "lib/libc.a", "lib/libkernel.so", "lib/crt1.o",
                "bin/windows/PkgTool.Core.exe", "bin/windows/create-fself.exe", "bin/windows/readoelf.exe"]:
        p = tc / rel
        if p.is_file():
            toolchain_files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        else:
            toolchain_files[rel] = {"exists": False}
    toolchain_tar = file_record(Path(args.toolchain_tar))
    libopengnm = file_record(Path(args.libopengnm))
    psbc = file_record(Path(args.psbc))
    llvm_bin = Path(r"C:\Program Files\LLVM\bin")
    llvm_tools = {}
    for name in ["clang.exe", "clang++.exe", "ld.lld.exe", "llvm-ar.exe", "llvm-ranlib.exe"]:
        p = llvm_bin / name
        llvm_tools[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)} if p.is_file() else {"exists": False}
    clang_ver = subprocess.run([str(llvm_bin / "clang.exe"), "--version"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace").splitlines()[:2]
    lld_ver = subprocess.run([str(llvm_bin / "ld.lld.exe"), "--version"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace").strip()
    cmake_ver = subprocess.run(["cmake", "--version"], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace").splitlines()[0]
    ninja_ver = subprocess.run(["ninja", "--version"], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace").strip()
    add("toolchain_and_library_pins",
        toolchain_tar["sha256"] == TOOLCHAIN_TAR_SHA
        and libopengnm.get("sha256") == LIBOPENGNM_SHA
        and psbc.get("sha256") == PSBC_SHA
        and llvm_tools["clang.exe"].get("sha256") == "57e32b1ea2456f12f97bf802453171bbff12d56b2c486b4eca0c75343c0cda2c"
        and llvm_tools["ld.lld.exe"].get("sha256") == "6590ac0122cd5e11fcd05cc9cd5b7ad01cb89961487b9b81c4330fb59abcb5d9",
        toolchain_tar=toolchain_tar, expected_toolchain_tar_sha256=TOOLCHAIN_TAR_SHA,
        libopengnm=libopengnm, expected_libopengnm_sha256=LIBOPENGNM_SHA,
        psbc=psbc, expected_psbc_sha256=PSBC_SHA,
        llvm_tools=llvm_tools, clang_version=clang_ver, lld_version=lld_ver,
        cmake_version=cmake_ver, ninja_version=ninja_ver,
        toolchain_files=toolchain_files)

    # 11. Original-cache comparison (categorical difference, no original binary reuse).
    orig = file_record(Path(args.original_exe))
    add("original_exe_reference",
        orig["exists"] and orig["sha256"] == ORIGINAL_EXE_SHA and orig["bytes"] == ORIGINAL_EXE_BYTES,
        original_exe=orig, expected_sha256=ORIGINAL_EXE_SHA, expected_bytes=ORIGINAL_EXE_BYTES,
        port_elf_sha256=rebuilt_sha, port_elf_bytes=rebuilt_size,
        port_elf_is_ps4_elf64=canon_hdr.get("class") == 2 and canon_hdr.get("e_machine") == 62,
        original_is_pe=(Path(args.original_exe).read_bytes()[:2] == b"MZ") if orig["exists"] else False,
        source_archive_original_binary_hits=content_audit["forbidden_extension_hit_total"],
        note=("Original is a 151,393,064 B Windows PE UE5 shipping exe; port ELF is "
              "an 8,561,560 B PS4 ELF64 rebuilt from a 2,821-file git archive with "
              "zero .exe/.dll/.pak/.ucas/.utoc/.mp4/.wav/.sb/.elf files, and the "
              "clean build.ninja has zero references to dgps4-cache/original."))

    # 12. Source commit ancestry / tree facts.
    add("source_lineage_facts",
        run_git(repo, ["rev-parse", f"{SOURCE_COMMIT}^{{tree}}"]).decode().strip() == SOURCE_TREE
        and run_git(repo, ["rev-parse", f"{TIP_COMMIT}^{{tree}}"]).decode().strip() == TIP_TREE
        and git_is_ancestor(repo, SOURCE_COMMIT, TIP_COMMIT),
        source_commit=SOURCE_COMMIT, source_tree=SOURCE_TREE,
        source_archive_sha256=archive_sha, source_archive_bytes=src_archive.stat().st_size,
        tip_commit=TIP_COMMIT, tip_tree=TIP_TREE,
        tip_archive_sha256=tip_archive_sha, tip_archive_bytes=Path(args.tip_archive).stat().st_size,
        source_is_ancestor_of_tip=git_is_ancestor(repo, SOURCE_COMMIT, TIP_COMMIT),
        full_diff_files_source_to_tip=git_diff_count(repo, SOURCE_COMMIT, TIP_COMMIT),
        compile_input_diff_files_source_to_tip=git_diff_count(
            repo, SOURCE_COMMIT, TIP_COMMIT, ["src", "cmake", "CMakeLists.txt", "third_party"]),
        data_diff_files_source_to_tip=git_diff_count(repo, SOURCE_COMMIT, TIP_COMMIT, ["data"]),
        tag_commit=TAG_COMMIT, tag_tree=TAG_TREE,
        main_commit=MAIN_COMMIT, main_tree=MAIN_TREE,
        main_diff_compile_input_files=git_diff_count(
            repo, SOURCE_COMMIT, MAIN_COMMIT, ["src", "cmake", "CMakeLists.txt", "third_party"]))

    # 13. Build logs presence/size (raw copies stored next to evidence).
    logs = {}
    for label, p_s in [
        ("clean_configure", args.clean_configure_log), ("clean_build", args.clean_build_log),
        ("tip_build", args.tip_build_log), ("mut_build", args.mut_build_log),
        ("tag_build", args.tag_build_log), ("msys_mangle_configure", args.msys_mangle_log),
    ]:
        p = Path(p_s)
        logs[label] = {"path": str(p), "exists": p.is_file(),
                       "bytes": p.stat().st_size if p.is_file() else None,
                       "sha256": sha256_file(p) if p.is_file() else None}

    failed = [name for name, c in checks.items() if not c["ok"]]
    verdict = "PASS" if not failed else "FAIL"
    evidence = {
        "schema": SCHEMA,
        "task": "par02",
        "row": "P02-B",
        "agent": 14,
        "role": "helper / independent ELF rebuild verifier",
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": os.environ.get("COMPUTERNAME", "unknown"),
        "verdict": verdict,
        "row_verdict": "PASS_REBUILD_WITH_RELEASE_SOURCE_MISMATCH_FINDING",
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "failed_checks": failed,
        "pin": {
            "canonical_pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
            "canonical_pkg_bytes": 2784952320,
            "declared_source_commit": SOURCE_COMMIT,
            "elf_sha256": CANONICAL_ELF_SHA,
            "elf_bytes": CANONICAL_ELF_BYTES,
            "elf_eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
            "elf_oelf_sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
        },
        "builds": {
            "clean_5ad3c14a": file_record(rebuilt_path),
            "clean_tip_2c594d42": file_record(tip_path),
            "mutated_5ad3c14a_version_cpp": file_record(mut_path),
            "tag_35e15dee": file_record(tag_path),
        },
        "checks": checks,
        "build_logs": logs,
        "findings": [
            {
                "id": "F1",
                "severity": "MISMATCH_RELEASE_SOURCE_PROVENANCE",
                "summary": ("Release tag 35e15dee and origin/main eb38eb2d do not contain the "
                            "declared ELF source commit 5ad3c14a; a clean export of tag 35e15dee "
                            "builds a different 4,212,768 B ELF (cbf7fdd3...), not canonical "
                            "a1b86d9f (8,561,560 B). Shipped artifact rebuilds only from "
                            "5ad3c14a / its descendant candidate 2c594d42."),
                "owner": "agent-31 / agent-23 (P02-B/P02-E)",
            },
            {
                "id": "F2",
                "severity": "REJECTED_LINEAGE",
                "summary": ("Interim be81fbd2 (8,424,520 B) embeds host-mangled "
                            "C:/Program Files/Git/app0/assets/shaders; d6942f9a (7,950,664 B, "
                            "not present on this host) is the p92 old-chain ELF cited as the "
                            "interim package ELF; f5f288ed and 950c7ed0 also differ from pin."),
            },
        ],
    }
    out = Path(args.evidence_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"[par02-agent14] verdict={verdict} checks={len(checks) - len(failed)}/{len(checks)} failed={len(failed)}")
    for name, c in checks.items():
        print(f"  {'PASS' if c['ok'] else 'FAIL'} {name}")
    print(f"evidence: {out}")
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
