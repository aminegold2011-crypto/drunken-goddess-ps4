#!/usr/bin/env python3
"""fix11 helper (agent-23): independent release-source provenance verifier.

Checks three evidence groups and writes a JSON report plus a readable summary:

1. Git ref audit (``--ref``): declared-source ancestry, RuntimeEngine presence,
   package_full.py ``--extra-file-list`` support, uniform720 manifest hash, and
   whether the fix11 portable-provenance fixes are present in the tree.
2. Canonical metadata audit (``--metadata-dir``): build-info.txt vs
   package-report.json (pkg_report_sha256 bug, PKG/eboot pins, 321 extras,
   3 boot pins, 7 shaders, uniform720 manifest), reproduce.sh executed-line
   host-path leaks.
3. Artifact audit (``--eboot/--oelf/--elf`` + optional ``--create-fself``):
   magic/size/sha256, host-path token scan (canonical eboot must leak, relative
   ``-in=drunken_goddess.elf`` rebuild must be path-free + deterministic).

Statuses: PASS, MISMATCH (provenance/claim mismatch, expected on baseline),
FAIL (tool/IO error), SKIP (input missing), INFO (informational).
Exit code: 0 unless a FAIL occurred (or ``--fail-on-mismatch`` with MISMATCH).

Usage (baseline):
  python tools/ps4/fix11/agent23/verify_provenance.py \
    --repo . \
    --ref origin/main --ref refs/tags/ps4-fake-pkg-v2.1 \
    --ref 5ad3c14af19980e608cbaf7f840f82773c52d967 \
    --ref origin/agent-51/p93 --ref origin/agent-2/p95 \
    --metadata-dir reports/evidence/fix11/agent23/canonical_metadata \
    --eboot <canonical eboot> --oelf <canonical oelf> --elf <canonical elf> \
    --create-fself <OO_PS4_TOOLCHAIN>/bin/windows/create-fself.exe \
    --out reports/evidence/fix11/agent23/baseline_provenance.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

DECLARED_DEFAULT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
DEFAULT_REFS = [
    "origin/main",
    "refs/tags/ps4-fake-pkg-v2.1",
    DECLARED_DEFAULT,
    "2c594d42",
    "origin/agent-51/p93",
    "origin/agent-2/p95",
]

CANONICAL = {
    "pkg": {
        "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
        "bytes": 2784952320,
        "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    },
    "elf": {
        "bytes": 8561560,
        "sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    },
    "eboot_host_path": {
        "bytes": 6904240,
        "sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    },
    "oelf_host_path": {
        "bytes": 8797320,
        "sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
    },
    "eboot_path_free": {
        "bytes": 6904208,
        "sha256": "438d8177371f31b20999a993441f80e4d8367d48a06a05ad7ca3b5f91a5c508b",
    },
    "oelf_path_free": {
        "bytes": 8797288,
        "sha256": "a4e1caf39470541f4ad2afd1c8fc53fd78064fff7f26b0a27ed0d9890de69ad6",
    },
    "bundle_manifest": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "uniform720_manifest": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "uniform720_manifest_bytes": 292017,
    "extra_count": 321,
    "extra_bytes": 191388946,
    "file_count": 423,
    "asset_file_count": 96,
    "asset_total_bytes": 2564321471,
}

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        119926,
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        8457,
    ),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
        491557,
    ),
}

SHADERS = {
    "assets/shaders/clear.frag.sb": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    "assets/shaders/dg_2d.frag.sb": None,
    "assets/shaders/dg_2d.vert.sb": None,
    "assets/shaders/dg_scene3d.frag.sb": None,
    "assets/shaders/dg_scene3d.vert.sb": None,
    "assets/shaders/tri_static.frag.sb": None,
    "assets/shaders/tri_static.vert.sb": None,
}

# Host-path patterns checked in artifacts / executed reproduce.sh lines.
HOST_PATTERNS: list[tuple[str, bytes]] = [
    ("drive_C_slash", b"C:/"),
    ("drive_C_backslash", b"C:\\"),
    ("drive_D_slash", b"D:/"),
    ("drive_D_backslash", b"D:\\"),
    ("msys_c_root", b"/c/"),
    ("msys_d_root", b"/d/"),
    ("user_home", b"/Users/"),
    ("win_users", b"\\Users\\"),
    ("dgps4_host", b"dgps4-a"),
]

# Upstream LLVM/libc++ objects built for OpenOrbis legitimately embed public
# LLVM source paths (/home/runner/work/llvm-project/...); they are not this
# project's build host and are reported separately.
UPSTREAM_LLVM_RE = re.compile(rb"/home/runner/work/llvm-project/[ -~]{0,120}")

HOST_TEXT_RE = re.compile(
    r"""(?:[A-Za-z]:[/\\]|/c/|/d/|/Users/|\\Users\\|dgps4-a\d+)"""
)


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: Path, *args: str) -> tuple[int, bytes]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True
    )
    return proc.returncode, proc.stdout


def git_show(repo: Path, spec: str) -> bytes | None:
    rc, out = git(repo, "show", spec)
    return out if rc == 0 else None


class Recorder:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(
        self,
        check_id: str,
        status: str,
        detail: str,
        *,
        data: Any = None,
    ) -> None:
        entry: dict[str, Any] = {"id": check_id, "status": status, "detail": detail}
        if data is not None:
            entry["data"] = data
        self.checks.append(entry)

    def ok(self, check_id: str, cond: bool, detail: str, *, data: Any = None) -> bool:
        self.add(check_id, "PASS" if cond else "MISMATCH", detail, data=data)
        return cond

    def info(self, check_id: str, detail: str, *, data: Any = None) -> None:
        self.add(check_id, "INFO", detail, data=data)

    def skip(self, check_id: str, detail: str) -> None:
        self.add(check_id, "SKIP", detail)

    def fail(self, check_id: str, detail: str) -> None:
        self.add(check_id, "FAIL", detail)


def scan_host_tokens(data: bytes) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    for name, token in HOST_PATTERNS:
        count = data.count(token)
        if count:
            offsets = []
            start = 0
            for _ in range(min(count, 3)):
                idx = data.find(token, start)
                offsets.append(idx)
                start = idx + 1
            hits.append({"pattern": name, "count": count, "offsets": offsets})
    upstream = [m.group(0).decode("latin1") for m in UPSTREAM_LLVM_RE.finditer(data)]
    generic_home = data.count(b"/home/") - len(upstream)
    if generic_home:
        hits.append({"pattern": "home_root", "count": generic_home, "offsets": []})
    context = ""
    for name in ("drive_C_slash", "drive_C_backslash", "msys_c_root"):
        token = dict(HOST_PATTERNS)[name]
        idx = data.find(token)
        if idx >= 0:
            lo = max(0, idx - 48)
            hi = min(len(data), idx + 112)
            chunk = data[lo:hi]
            context = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            break
    return {
        "host_hits": hits,
        "host_hit_total": sum(h["count"] for h in hits),
        "upstream_llvm_paths": sorted(set(upstream)),
        "upstream_llvm_count": len(upstream),
        "context_sample": context,
    }


def audit_ref(repo: Path, ref: str, declared: str, rec: Recorder) -> dict[str, Any]:
    info: dict[str, Any] = {"ref": ref}
    rc, out = git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}")
    if rc != 0:
        info["resolved"] = False
        rec.skip(f"ref:{ref}:resolve", f"ref '{ref}' not present in local repo")
        return info
    sha = out.decode().strip()
    info["commit"] = sha
    info["subject"] = git(repo, "log", "-1", "--format=%s", sha)[1].decode("utf-8", "replace").strip()
    info["declared"] = declared

    rc, _ = git(repo, "merge-base", "--is-ancestor", declared, sha)
    info["declared_is_ancestor"] = rc == 0
    rec.ok(
        f"ref:{ref}:declared_ancestor",
        rc == 0,
        f"declared {declared[:12]} ancestor of {ref} ({sha[:12]}): {'yes' if rc == 0 else 'NO'}",
    )

    # RuntimeEngine (runtime_engine.cpp/.h + RuntimeEngine references) under src/.
    rc, out = git(repo, "ls-tree", "-r", "--name-only", sha, "--", "src")
    tree_files = out.decode("utf-8", "replace").splitlines() if rc == 0 else []
    rt_paths = [f for f in tree_files if "runtime_engine" in f.lower()]
    rc_grep, out_grep = git(repo, "grep", "-l", "RuntimeEngine", sha, "--", "src")
    rt_refs = (
        [line.split(":", 1)[1] for line in out_grep.decode("utf-8", "replace").splitlines() if ":" in line]
        if rc_grep == 0
        else []
    )
    ps4_app_files = [f for f in tree_files if f.startswith("src/ps4_app/")]
    info["runtime_engine"] = {
        "paths": rt_paths,
        "reference_files": rt_refs,
        "src_ps4_app_files": len(ps4_app_files),
    }
    rec.ok(
        f"ref:{ref}:runtime_engine_present",
        len(rt_refs) > 0 and len(rt_paths) > 0,
        f"{len(rt_paths)} runtime_engine file(s), {len(rt_refs)} src file(s) referencing "
        f"RuntimeEngine, {len(ps4_app_files)} src/ps4_app file(s) on {ref}",
        data={"paths": rt_paths, "reference_files": rt_refs},
    )

    # package_full.py.
    pf = git_show(repo, f"{sha}:scripts/ps4/package_full.py")
    if pf is None:
        info["package_full"] = None
        rec.add(f"ref:{ref}:package_full_extra_file_list", "MISMATCH", "scripts/ps4/package_full.py missing")
    else:
        blob = git(repo, "rev-parse", f"{sha}:scripts/ps4/package_full.py")[1].decode().strip()
        has_list = b"--extra-file-list" in pf
        has_analysis_prefix = b"analysis/" in pf and b"data/" in pf
        info["package_full"] = {
            "blob": blob,
            "bytes": len(pf),
            "sha256": sha256_bytes(pf),
            "has_extra_file_list": has_list,
            "has_analysis_data_prefixes": has_analysis_prefix,
        }
        rec.ok(
            f"ref:{ref}:package_full_extra_file_list",
            has_list and has_analysis_prefix,
            f"blob {blob[:10]} {len(pf)}B sha256={sha256_bytes(pf)[:12]} "
            f"--extra-file-list={has_list} analysis/data prefixes={has_analysis_prefix}",
        )

    # uniform720 manifest in tree.
    man = git_show(repo, f"{sha}:analysis/video/prepared_movies_manifest.json")
    if man is None:
        info["prepared_movies_manifest"] = None
        rec.add(
            f"ref:{ref}:uniform720_manifest",
            "MISMATCH",
            "analysis/video/prepared_movies_manifest.json missing from tree",
        )
    else:
        digest = sha256_bytes(man)
        info["prepared_movies_manifest"] = {"bytes": len(man), "sha256": digest}
        rec.ok(
            f"ref:{ref}:uniform720_manifest",
            digest == CANONICAL["uniform720_manifest"],
            f"prepared_movies_manifest sha256={digest[:12]} bytes={len(man)} "
            f"(expected uniform720 370f53cf, 292017 B)",
        )

    # fix11 code fixes presence.
    build = git_show(repo, f"{sha}:scripts/ps4/ci/build-ps4-full-package.sh")
    if build is not None:
        rel_in = b'"-in=$APP_ELF_NAME"' in build
        abs_in = b'"-in=$(native "$APP_ELF")"' in build
        report_sha_fix = (
            b'emit("pkg_report_sha256", hashlib.sha256(report_raw).hexdigest())' in build
        )
        info["build_script"] = {
            "bytes": len(build),
            "sha256": sha256_bytes(build),
            "create_fself_relative_in": rel_in,
            "create_fself_host_in": abs_in,
            "pkg_report_sha256_fixed": report_sha_fix,
        }
        rec.ok(
            f"ref:{ref}:create_fself_path_free",
            rel_in and not abs_in,
            f"path-free relative -in fix: {rel_in}, legacy host -in present: {abs_in}",
        )
        rec.ok(
            f"ref:{ref}:pkg_report_sha256_fixed",
            report_sha_fix,
            f"pkg_report_sha256 hashes package-report.json: {report_sha_fix}",
        )
    else:
        info["build_script"] = None

    wr = git_show(repo, f"{sha}:scripts/ps4/ci/write_reproduce.py")
    if wr is not None:
        portable = b"def repo_relative" in wr and b"DG_REPO_ROOT:-$PWD" in wr
        info["write_reproduce"] = {
            "bytes": len(wr),
            "sha256": sha256_bytes(wr),
            "portable_defaults": portable,
        }
        rec.ok(
            f"ref:{ref}:write_reproduce_portable",
            portable,
            f"write_reproduce.py portable defaults (no author-host defaults): {portable}",
        )
    else:
        info["write_reproduce"] = None
    return info


def audit_metadata_dir(rec: Recorder, metadata_dir: Path, declared: str) -> dict[str, Any]:
    info: dict[str, Any] = {"dir": str(metadata_dir)}
    build_info_path = metadata_dir / "build-info.txt"
    report_path = metadata_dir / "package-report.json"
    reproduce_path = metadata_dir / "reproduce.sh"
    for label, path in (
        ("build-info.txt", build_info_path),
        ("package-report.json", report_path),
        ("reproduce.sh", reproduce_path),
    ):
        if not path.is_file():
            rec.fail(f"metadata:{label}", f"missing {path}")
    if not (build_info_path.is_file() and report_path.is_file() and reproduce_path.is_file()):
        return info

    bi_text = build_info_path.read_text(encoding="utf-8")
    bi: dict[str, str] = {}
    for line in bi_text.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            bi.setdefault(key.strip(), value.strip())
    info["build_info_keys"] = len(bi)
    info["build_info"] = {
        k: bi.get(k)
        for k in (
            "repo_commit_at_build",
            "pkg_sha256",
            "pkg_bytes",
            "pkg_report_sha256",
            "eboot_sha256",
            "eboot_bytes",
            "elf_sha256",
            "oelf_sha256",
            "extra_file_count",
            "extra_asset_file_count",
            "packaging",
            "toolchain_root",
            "python",
        )
        if k in bi
    }

    report_raw = report_path.read_bytes()
    report_sha = sha256_bytes(report_raw)
    report = json.loads(report_raw.decode("utf-8"))
    info["report_sha256"] = report_sha
    info["report"] = {
        "status": report.get("status"),
        "package": report.get("package", {}).get("sha256"),
        "package_bytes": report.get("package", {}).get("bytes"),
        "app_eboot": (report.get("app") or {}).get("eboot", {}).get("sha256"),
        "app_elf": (report.get("app") or {}).get("elf", {}).get("sha256"),
        "extra_asset_file_count": (report.get("staging") or {}).get("extra_asset_file_count"),
    }

    # pkg_report_sha256 bug: build-info emits package.sha256 instead of report digest.
    emitted = bi.get("pkg_report_sha256", "")
    pkg_sha = str((report.get("package") or {}).get("sha256", ""))
    if emitted == report_sha:
        rec.add(
            "metadata:pkg_report_sha256",
            "PASS",
            f"build-info pkg_report_sha256={emitted[:12]} equals sha256(package-report.json)",
        )
    elif emitted == pkg_sha:
        rec.add(
            "metadata:pkg_report_sha256",
            "MISMATCH",
            f"build-info pkg_report_sha256={emitted[:12]} duplicates pkg_sha256 (PKG digest); "
            f"actual package-report.json sha256={report_sha[:12]}",
        )
    else:
        rec.add(
            "metadata:pkg_report_sha256",
            "MISMATCH",
            f"build-info pkg_report_sha256={emitted[:12] or '<missing>'} matches neither report "
            f"{report_sha[:12]} nor pkg {pkg_sha[:12]}",
        )

    rec.ok(
        "metadata:package_sha_consistent",
        bi.get("pkg_sha256") == pkg_sha and pkg_sha == CANONICAL["pkg"]["sha256"],
        f"build-info pkg_sha256={str(bi.get('pkg_sha256'))[:12]} report={pkg_sha[:12]} "
        f"canonical={CANONICAL['pkg']['sha256'][:12]}",
    )
    rec.ok(
        "metadata:eboot_sha_consistent",
        bi.get("eboot_sha256") == (report.get("app") or {}).get("eboot", {}).get("sha256")
        == CANONICAL["eboot_host_path"]["sha256"],
        f"build-info eboot={str(bi.get('eboot_sha256'))[:12]} matches report + canonical 38ff5b9e",
    )
    rec.ok(
        "metadata:elf_sha_consistent",
        bi.get("elf_sha256") == (report.get("app") or {}).get("elf", {}).get("sha256")
        == CANONICAL["elf"]["sha256"],
        f"build-info elf={str(bi.get('elf_sha256'))[:12]} matches report + canonical a1b86d9f",
    )

    staging = report.get("staging") or {}
    extras = staging.get("extras") or []
    rec.ok(
        "metadata:extra_count_321",
        len(extras) == CANONICAL["extra_count"]
        and staging.get("extra_asset_file_count") == CANONICAL["extra_count"]
        and bi.get("extra_file_count") == str(CANONICAL["extra_count"]),
        f"extras={len(extras)} staging.extra_asset_file_count={staging.get('extra_asset_file_count')} "
        f"build-info.extra_file_count={bi.get('extra_file_count')}",
    )
    rec.ok(
        "metadata:extra_bytes",
        staging.get("extra_asset_total_bytes") == CANONICAL["extra_bytes"],
        f"extra_asset_total_bytes={staging.get('extra_asset_total_bytes')} expected {CANONICAL['extra_bytes']}",
    )
    rec.ok(
        "metadata:staging_counts",
        staging.get("file_count") == CANONICAL["file_count"]
        and staging.get("asset_file_count") == CANONICAL["asset_file_count"]
        and staging.get("asset_total_bytes") == CANONICAL["asset_total_bytes"],
        f"files={staging.get('file_count')} (423) assets={staging.get('asset_file_count')} "
        f"asset_bytes={staging.get('asset_total_bytes')}",
    )

    by_path = {e.get("path"): e for e in extras}
    pin_ok = True
    pin_detail = []
    for path, (digest, size) in BOOT_PINS.items():
        entry = by_path.get(path)
        ok = entry is not None and entry.get("sha256") == digest and entry.get("bytes") == size
        pin_ok = pin_ok and ok
        pin_detail.append(f"{path.split('/')[-1]}={entry.get('sha256', '')[:8] if entry else 'missing'}")
    rec.ok("metadata:boot_pins_3", pin_ok, "boot pins: " + ", ".join(pin_detail))

    shader_entries = {e.get("path"): e for e in extras if str(e.get("path", "")).startswith("assets/shaders/")}
    shader_ok = (
        len(shader_entries) == 7
        and set(shader_entries) == set(SHADERS)
        and all(shader_entries[p].get("sha256") for p in SHADERS)
    )
    for path, expected in SHADERS.items():
        if expected is not None and shader_entries.get(path, {}).get("sha256") != expected:
            shader_ok = False
    rec.ok(
        "metadata:shaders_7",
        shader_ok,
        f"shader extras={len(shader_entries)} kinds={sorted({e.get('kind') for e in shader_entries.values()})}",
        data={p: shader_entries.get(p, {}).get("sha256", "")[:12] for p in sorted(SHADERS)},
    )

    manifest_entries = [e for e in extras if str(e.get("path", "")).endswith("prepared_movies_manifest.json")]
    manifest_ok = any(
        e.get("sha256") == CANONICAL["uniform720_manifest"]
        and e.get("bytes") == CANONICAL["uniform720_manifest_bytes"]
        for e in manifest_entries
    )
    rec.ok(
        "metadata:uniform720_manifest",
        manifest_ok,
        f"{len(manifest_entries)} prepared_movies_manifest extra copies: "
        + ", ".join(f"{e.get('path')}={str(e.get('sha256'))[:8]}" for e in manifest_entries),
    )

    bundle_manifest = ((report.get("bundle") or {}).get("manifest") or {}).get("sha256")
    rec.ok(
        "metadata:bundle_manifest",
        bundle_manifest == CANONICAL["bundle_manifest"],
        f"bundle.manifest.sha256={str(bundle_manifest)[:12]} expected e74af7a2",
    )

    # reproduce.sh audit.
    repro_text = reproduce_path.read_text(encoding="utf-8")
    repro_lines = repro_text.splitlines()
    executed = [(i + 1, ln) for i, ln in enumerate(repro_lines) if not ln.lstrip().startswith("#")]
    leaks = []
    for lineno, ln in executed:
        for m in HOST_TEXT_RE.finditer(ln):
            leaks.append({"line": lineno, "token": m.group(0), "excerpt": ln[:140]})
    comment_host_lines = [
        i + 1
        for i, ln in enumerate(repro_lines)
        if ln.lstrip().startswith("#") and HOST_TEXT_RE.search(ln)
    ]
    extra_at_build = [ln for ln in repro_lines if ln.startswith("# extra_file_at_build=")]
    commit_line = next((ln for ln in repro_lines if ln.startswith("# repo_commit_at_build=")), "")
    commit_match = re.search(r"'([0-9a-f]{7,40})'", commit_line)
    repro_commit = commit_match.group(1) if commit_match else None
    info["reproduce"] = {
        "lines": len(repro_lines),
        "executed_lines": len(executed),
        "executed_host_leaks": len(leaks),
        "executed_host_leak_lines": sorted({x["line"] for x in leaks}),
        "executed_host_leak_sample": leaks[:5],
        "comment_host_lines": len(comment_host_lines),
        "extra_file_at_build_comments": len(extra_at_build),
        "repo_commit_at_build": repro_commit,
        "repo_commit_matches_declared": bool(
            repro_commit and declared.startswith(repro_commit[:12])
        ),
        "portable_repo_root_default": 'REPO_ROOT="${DG_REPO_ROOT:-$PWD}"' in repro_text,
        "has_legacy_literal_extra_files": "PS4_EXTRA_FILES=$'" in repro_text,
    }
    rec.ok(
        "reproduce:no_executed_host_paths",
        len(leaks) == 0,
        f"executed lines with host-path tokens: {len(leaks)} "
        f"(lines {sorted({x['line'] for x in leaks})[:12]}), comment host lines={len(comment_host_lines)}",
        data=leaks[:8],
    )
    rec.add(
        "reproduce:repo_commit_pin",
        "PASS" if (repro_commit and declared.startswith(repro_commit[:12])) else "MISMATCH",
        f"reproduce.sh repo_commit_at_build={repro_commit} vs declared {declared[:12]}",
    )
    rec.ok(
        "reproduce:portable_repo_root_default",
        info["reproduce"]["portable_repo_root_default"],
        'executed REPO_ROOT default is ${DG_REPO_ROOT:-$PWD}: '
        f"{info['reproduce']['portable_repo_root_default']}",
    )
    rec.info(
        "reproduce:provenance_comments",
        f"{len(extra_at_build)} # extra_file_at_build comments, {len(comment_host_lines)} comment lines with host paths",
    )
    return info


def audit_artifact(rec: Recorder, label: str, path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"label": label, "path": str(path)}
    if not path.is_file():
        rec.fail(f"artifact:{label}:present", f"missing {path}")
        return info
    data = path.read_bytes()
    scan = scan_host_tokens(data)
    info.update(
        {
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "magic": data[:4].hex(),
            **scan,
        }
    )
    expected_magic = "4f153d1d" if label == "eboot" else "7f454c46"
    rec.ok(
        f"artifact:{label}:magic_size_sha",
        info["magic"] == expected_magic,
        f"{path.name}: {len(data)} B magic={info['magic']} sha256={info['sha256'][:16]}",
        data={"bytes": len(data), "sha256": info["sha256"], "magic": info["magic"]},
    )
    for key in ("eboot_host_path", "oelf_host_path"):
        if label in ("eboot", "oelf") and info["sha256"] == CANONICAL[key]["sha256"]:
            info["matches_canonical"] = key
    for key in ("eboot_path_free", "oelf_path_free"):
        if label in ("eboot", "oelf") and info["sha256"] == CANONICAL[key]["sha256"]:
            info["matches_canonical"] = key
    if label == "elf" and info["sha256"] == CANONICAL["elf"]["sha256"]:
        info["matches_canonical"] = "elf"
    rec.add(
        f"artifact:{label}:host_path_scan",
        "PASS" if scan["host_hit_total"] == 0 else "MISMATCH",
        f"host-path tokens={scan['host_hit_total']} "
        f"({', '.join(h['pattern'] + 'x' + str(h['count']) for h in scan['host_hits']) or 'none'}); "
        f"upstream LLVM paths={scan['upstream_llvm_count']}",
        data={"host_hits": scan["host_hits"], "context_sample": scan["context_sample"]},
    )
    return info


def audit_build_dir(rec: Recorder, out_dir: Path) -> dict[str, Any]:
    """Audit an arbitrary build output dir (e.g. clean rebuild or fixture run)."""
    info: dict[str, Any] = {"dir": str(out_dir)}
    bi_path = out_dir / "build-info.txt"
    report_path = out_dir / "package-report.json"
    reproduce_path = out_dir / "reproduce.sh"
    if not bi_path.is_file() or not report_path.is_file():
        rec.fail(
            "build_out:inputs",
            f"missing build-info.txt/package-report.json under {out_dir}",
        )
        return info
    bi: dict[str, str] = {}
    for line in bi_path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            bi.setdefault(key.strip(), value.strip())
    report_raw = report_path.read_bytes()
    report_sha = sha256_bytes(report_raw)
    report = json.loads(report_raw.decode("utf-8"))
    pkg_sha = str((report.get("package") or {}).get("sha256", ""))
    emitted = bi.get("pkg_report_sha256", "")
    info["build_info"] = {
        k: bi.get(k)
        for k in (
            "pkg_report_sha256",
            "pkg_sha256",
            "pkg_bytes",
            "elf_sha256",
            "eboot_sha256",
            "oelf_sha256",
            "extra_file_count",
            "packaging",
        )
    }
    info["report"] = {
        "sha256": report_sha,
        "status": report.get("status"),
        "package": pkg_sha,
        "extra_asset_file_count": (report.get("staging") or {}).get("extra_asset_file_count"),
    }
    rec.ok(
        "build_out:pkg_report_sha256",
        emitted == report_sha,
        f"build-info pkg_report_sha256={emitted[:12] or '<missing>'} vs sha256(package-report.json)="
        f"{report_sha[:12]} (pkg_sha256={pkg_sha[:12]})",
    )
    rec.ok(
        "build_out:report_status",
        report.get("status") in ("ok", "dry-run-ok"),
        f"package-report status={report.get('status')}",
    )
    rec.ok(
        "build_out:extra_count_consistent",
        str((report.get("staging") or {}).get("extra_asset_file_count")) == bi.get("extra_file_count"),
        f"report extra_asset_file_count={((report.get('staging') or {}).get('extra_asset_file_count'))} "
        f"build-info extra_file_count={bi.get('extra_file_count')}",
    )
    for name, key, filename in (
        ("elf", "elf_sha256", "drunken_goddess.elf"),
        ("eboot", "eboot_sha256", "drunken_goddess.eboot.bin"),
        ("oelf", "oelf_sha256", "drunken_goddess.oelf"),
    ):
        path = out_dir / filename
        if path.is_file():
            data = path.read_bytes()
            digest = sha256_bytes(data)
            scan = scan_host_tokens(data)
            info[name] = {"bytes": len(data), "sha256": digest, "host_hit_total": scan["host_hit_total"]}
            rec.ok(
                f"build_out:{name}_sha_matches_build_info",
                bi.get(key) == digest,
                f"{path.name} sha256={digest[:16]} ({len(data)} B) build-info {key}={str(bi.get(key))[:16]}",
            )
            if name in ("eboot", "oelf"):
                rec.ok(
                    f"build_out:{name}_path_free",
                    scan["host_hit_total"] == 0,
                    f"{path.name} host-path tokens={scan['host_hit_total']} "
                    f"({', '.join(h['pattern'] + 'x' + str(h['count']) for h in scan['host_hits']) or 'none'})",
                )
        else:
            rec.skip(f"build_out:{name}_sha_matches_build_info", f"{path.name} not in output dir")
    pkg_path = out_dir / str((report.get("package") or {}).get("name", ""))
    if pkg_path.is_file():
        actual = sha256_file(pkg_path)
        info["pkg"] = {"bytes": pkg_path.stat().st_size, "sha256": actual}
        rec.ok(
            "build_out:pkg_sha",
            actual == pkg_sha == bi.get("pkg_sha256"),
            f"PKG sha256={actual[:16]} ({pkg_path.stat().st_size} B) matches report+build-info",
        )
    else:
        rec.skip("build_out:pkg_sha", f"{pkg_path.name} not in output dir")
    if reproduce_path.is_file():
        repro = reproduce_path.read_text(encoding="utf-8")
        executed = [
            (i + 1, ln)
            for i, ln in enumerate(repro.splitlines())
            if not ln.lstrip().startswith("#")
        ]
        leaks = [
            {"line": n, "token": m.group(0)}
            for n, ln in executed
            for m in HOST_TEXT_RE.finditer(ln)
        ]
        info["reproduce"] = {
            "executed_host_leaks": len(leaks),
            "portable_repo_root_default": 'REPO_ROOT="${DG_REPO_ROOT:-$PWD}"' in repro,
        }
        rec.ok(
            "build_out:reproduce_no_executed_host_paths",
            len(leaks) == 0,
            f"executed host-path tokens={len(leaks)}",
            data=leaks[:8],
        )
        rec.ok(
            "build_out:reproduce_portable_repo_root",
            info["reproduce"]["portable_repo_root_default"],
            'executed REPO_ROOT default is ${DG_REPO_ROOT:-$PWD}',
        )
    return info


def run_create_fself(
    rec: Recorder, create_fself: Path, elf: Path, toolchain_root: Path | None
) -> dict[str, Any]:
    info: dict[str, Any] = {"tool": str(create_fself), "elf": str(elf)}
    if not create_fself.is_file():
        rec.fail("create_fself:tool_present", f"create-fself not found: {create_fself}")
        return info
    if not elf.is_file():
        rec.fail("create_fself:elf_present", f"ELF not found: {elf}")
        return info
    if toolchain_root is None:
        # .../PS4Toolchain/bin/windows/create-fself.exe -> PS4Toolchain
        toolchain_root = create_fself.resolve().parents[2]
    info["toolchain_root"] = str(toolchain_root)
    env = {
        "OO_PS4_TOOLCHAIN": str(toolchain_root),
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        "PATH": __import__("os").environ.get("PATH", ""),
    }
    with tempfile.TemporaryDirectory(prefix="dg-fix11-fself-") as td:
        tmp = Path(td)
        shutil.copyfile(elf, tmp / "drunken_goddess.elf")
        proc = subprocess.run(
            [
                str(create_fself),
                "-in=drunken_goddess.elf",
                "-out=drunken_goddess.oelf",
                "-eboot=drunken_goddess.eboot.bin",
                "--paid",
                "0x3800000000000011",
            ],
            cwd=str(tmp),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        info["returncode"] = proc.returncode
        if proc.returncode != 0:
            rec.fail("create_fself:run", f"create-fself rc={proc.returncode}: {proc.stdout}{proc.stderr}")
            return info
        eboot = (tmp / "drunken_goddess.eboot.bin").read_bytes()
        oelf = (tmp / "drunken_goddess.oelf").read_bytes()
        eboot_scan = scan_host_tokens(eboot)
        oelf_scan = scan_host_tokens(oelf)
        info["eboot"] = {
            "bytes": len(eboot),
            "sha256": sha256_bytes(eboot),
            "host_hit_total": eboot_scan["host_hit_total"],
        }
        info["oelf"] = {
            "bytes": len(oelf),
            "sha256": sha256_bytes(oelf),
            "host_hit_total": oelf_scan["host_hit_total"],
        }
        elf_sha = sha256_file(elf)
        info["elf_sha256"] = elf_sha
        expected = None
        if elf_sha == CANONICAL["elf"]["sha256"]:
            expected = {
                "eboot": CANONICAL["eboot_path_free"],
                "oelf": CANONICAL["oelf_path_free"],
            }
            info["expected"] = expected
        path_free = eboot_scan["host_hit_total"] == 0 and oelf_scan["host_hit_total"] == 0
        rec.ok(
            "create_fself:path_free_outputs",
            path_free,
            f"relative -in=drunken_goddess.elf -> eboot {info['eboot']['sha256'][:16]} ({len(eboot)} B), "
            f"oelf {info['oelf']['sha256'][:16]} ({len(oelf)} B); host tokens="
            f"{eboot_scan['host_hit_total']}/{oelf_scan['host_hit_total']}",
        )
        if expected is not None:
            match = (
                info["eboot"]["sha256"] == expected["eboot"]["sha256"]
                and info["eboot"]["bytes"] == expected["eboot"]["bytes"]
                and info["oelf"]["sha256"] == expected["oelf"]["sha256"]
                and info["oelf"]["bytes"] == expected["oelf"]["bytes"]
            )
            rec.ok(
                "create_fself:deterministic_pin",
                match,
                f"relative wrap of canonical ELF reproduces path-free pins "
                f"eboot=438d8177 (6,904,208 B) oelf=a4e1caf3 (8,797,288 B): {match}",
            )
    return info


def main(argv: list[str] | None = None) -> int:
    repo_default = Path(__file__).resolve().parents[4]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(repo_default))
    parser.add_argument("--declared", default=DECLARED_DEFAULT)
    parser.add_argument("--ref", action="append", default=None, help="git ref to audit (repeatable)")
    parser.add_argument("--no-refs", action="store_true", help="skip the git ref audit")
    parser.add_argument("--metadata-dir", default=None)
    parser.add_argument("--build-out", default=None, help="audit an arbitrary build output directory")
    parser.add_argument("--eboot", default=None)
    parser.add_argument("--oelf", default=None)
    parser.add_argument("--elf", default=None)
    parser.add_argument("--create-fself", default=None)
    parser.add_argument("--toolchain-root", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--fail-on-mismatch", action="store_true")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    refs = [] if args.no_refs else (args.ref if args.ref else DEFAULT_REFS)
    rec = Recorder()
    result: dict[str, Any] = {
        "schema": "dg.fix11.provenance-verification/1",
        "agent": "agent-23",
        "generated_utc": utc_now(),
        "repo": str(repo),
        "declared_source": args.declared,
    }

    # 1. refs
    ref_infos = []
    for ref in refs:
        ref_infos.append(audit_ref(repo, ref, args.declared, rec))
    result["refs"] = ref_infos

    # 2. metadata
    if args.metadata_dir:
        md = Path(args.metadata_dir)
        if not md.is_absolute():
            md = (Path.cwd() / md).resolve()
        result["metadata"] = audit_metadata_dir(rec, md, args.declared)

    # 2b. arbitrary build output dir audit
    if args.build_out:
        bo = Path(args.build_out)
        if not bo.is_absolute():
            bo = (Path.cwd() / bo).resolve()
        result["build_out"] = audit_build_dir(rec, bo)

    # 3. artifacts
    artifacts: dict[str, Any] = {}
    for label, path_str in (("eboot", args.eboot), ("oelf", args.oelf), ("elf", args.elf)):
        if path_str:
            p = Path(path_str)
            if not p.is_absolute():
                p = (Path.cwd() / p).resolve()
            artifacts[label] = audit_artifact(rec, label, p)
        else:
            rec.skip(f"artifact:{label}:host_path_scan", f"no --{label} provided")
    if artifacts:
        result["artifacts"] = artifacts

    # 3b. create-fself reproduction
    if args.create_fself:
        cf = Path(args.create_fself)
        elf_path = Path(args.elf) if args.elf else None
        if elf_path is not None and not elf_path.is_absolute():
            elf_path = (Path.cwd() / elf_path).resolve()
        if elf_path is None:
            rec.fail("create_fself:elf_present", "--create-fself requires --elf")
        else:
            tr = Path(args.toolchain_root).resolve() if args.toolchain_root else None
            result["create_fself"] = run_create_fself(rec, cf, elf_path, tr)
    else:
        rec.skip("create_fself:path_free_outputs", "no --create-fself provided")

    # summary
    checks = rec.checks
    counts: dict[str, int] = {}
    for c in checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    if counts.get("FAIL"):
        overall = "FAIL"
    elif counts.get("MISMATCH"):
        overall = "MISMATCH"
    else:
        overall = "PASS"
    result["checks"] = checks
    result["counts"] = counts
    result["overall"] = overall

    for c in checks:
        detail = c["detail"]
        print(f"[{c['status']}] {c['id']}: {detail}")
    print(f"OVERALL: {overall} {counts}")
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = (Path.cwd() / out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        print(f"wrote {out}")
    if counts.get("FAIL"):
        return 1
    if args.fail_on_mismatch and counts.get("MISMATCH"):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
