#!/usr/bin/env python3
"""Deterministic p92 delivery evidence collector (agent-54 helper).

Reads a GNM-ON PS4 build artifacts directory (as produced by
scripts/ps4/ci/build-ps4-runtime.sh), optional host ctest log, optional GNM
build log and optional strict-audit JSON files, verifies the artifacts against
their manifests, and writes a compact JSON manifest plus a Markdown summary.

Stdlib only (Python 3.10+). No toolchain or network needed.

Usage:
  python tools/ps4/p92/collect_delivery.py \
    --artifacts out/ps4-gnm \
    --host-log out/logs/host-build.log \
    --gnm-log out/logs/gnm-build.log \
    --audit-json out/logs/source_audit.json \
    --audit-json out/logs/elf_audit.json \
    --audit-json out/logs/state_audit.json \
    --repo-root . --label final \
    --out-json reports/evidence/p92-agent54/delivery.json \
    --out-md reports/evidence/p92-agent54/delivery.md

Exit codes: 0 all checks passed, 2 one or more checks failed, 1 usage/IO error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = 1
EXPECTED_GNM_SHADERS_MIN = 5
EXPECTED_PKG_CHECKS = 28


class CollectError(Exception):
    """Raised for missing arguments or unreadable inputs."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path) -> dict[str, Any]:
    return {
        "name": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def parse_sha256sums(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not m:
            raise CollectError(f"malformed SHA256SUMS line: {raw!r}")
        entries.append((m.group(1).lower(), m.group(2).strip()))
    return entries


def find_pkg(artifacts: Path) -> Path | None:
    pkgs = sorted(artifacts.glob("*.pkg"))
    return pkgs[0] if pkgs else None


def check(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def parse_ctest_log(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    total = failed = None
    m = re.search(r"(\d+)% tests passed, (\d+) tests failed out of (\d+)", text)
    if m:
        failed = int(m.group(2))
        total = int(m.group(3))
    build_failed = bool(re.search(r"\bFAILED:\s", text))
    rc_true = "HOST_RC=0" in text or "BUILD_RC=0" in text
    return {
        "path": str(path),
        "ctest_total": total,
        "ctest_failed": failed,
        "build_failed_marker": build_failed,
        "exit_marker_zero": rc_true,
        "all_passed": total is not None and failed == 0 and total > 0,
    }


def parse_gnm_log(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    complete = re.search(
        r"runtime ELF/OELF/eboot \+ fake PKG complete \((\d+) pkg_validate checks OK\)",
        text,
    )
    gnm_on = ("GNM renderer enabled" in text) or (
        "DN_RENDER_PS4_GNM=ON" in text
    ) or ("DG_RENDER_PS4_GNM=ON" in text)
    shader_manifest = "shader-manifest.json" in text
    return {
        "path": str(path),
        "gnm_enabled_marker": gnm_on,
        "shader_manifest_mentioned": shader_manifest,
        "complete_line": bool(complete),
        "pkg_checks_reported": int(complete.group(1)) if complete else None,
    }


def summarize_audit(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CollectError(f"cannot parse audit JSON {path}: {exc}") from exc
    checks = data.get("checks", [])
    failed = [c.get("name", "?") for c in checks if not c.get("ok")]
    return {
        "path": str(path),
        "command": data.get("command"),
        "passed": bool(data.get("passed", False)),
        "checks_passed": data.get("checks_passed"),
        "checks_total": data.get("checks_total"),
        "failed_checks": failed,
    }


def git_info(repo_root: Path | None) -> dict[str, Any] | None:
    if repo_root is None or not (repo_root / ".git").exists():
        return None
    def run(*args: str) -> str:
        try:
            return subprocess.check_output(
                ["git", "-C", str(repo_root), *args],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
        except Exception:
            return ""
    return {
        "head": run("rev-parse", "HEAD"),
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "subject": run("log", "-1", "--pretty=%s"),
        "status_short": run("status", "--porcelain").splitlines(),
    }


def collect(args: argparse.Namespace) -> dict[str, Any]:
    artifacts = Path(args.artifacts).resolve()
    if not artifacts.is_dir():
        raise CollectError(f"artifacts directory not found: {artifacts}")
    checks: list[dict[str, Any]] = []
    out: dict[str, Any] = {
        "schema": SCHEMA,
        "label": args.label,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "artifacts_dir": str(artifacts),
        "tree": git_info(Path(args.repo_root).resolve() if args.repo_root else None),
    }

    elf = artifacts / "drunken_goddess.elf"
    oelf = artifacts / "drunken_goddess.oelf"
    eboot = artifacts / "drunken_goddess.eboot.bin"
    pkg = find_pkg(artifacts)
    build_info_path = artifacts / "build-info.txt"
    sums_path = artifacts / "SHA256SUMS.txt"
    manifest_path = artifacts / "shader-manifest.json"
    pkg_build_path = artifacts / "drunken_goddess.pkg-build.txt"

    required = [elf, oelf, eboot, build_info_path, sums_path, manifest_path, pkg_build_path]
    missing = [p.name for p in required if not p.is_file()]
    if pkg is None:
        missing.append("*.pkg")
    checks.append(check(
        "core_files_present",
        not missing,
        f"present={len(required) - len(missing) + (1 if pkg else 0)} missing={','.join(missing) or 'none'}",
    ))
    if missing:
        out["checks"] = checks
        out["summary"] = {"passed": sum(c["ok"] for c in checks), "total": len(checks), "ok": False}
        return out

    assert pkg is not None

    # 1. Primary artifact hashes/sizes.
    files = {
        "elf": file_record(elf),
        "oelf": file_record(oelf),
        "eboot": file_record(eboot),
        "pkg": file_record(pkg),
    }
    out["artifacts"] = files

    # 2. build-info.txt.
    info = parse_kv(build_info_path.read_text(encoding="utf-8", errors="replace"))
    out["build_info"] = info

    # 3. SHA256SUMS.txt integrity.
    sum_entries = parse_sha256sums(sums_path)
    sum_mismatch: list[str] = []
    sum_missing: list[str] = []
    listed = set()
    for digest, rel in sum_entries:
        listed.add(rel)
        target = artifacts / rel
        if not target.is_file():
            sum_missing.append(rel)
            continue
        actual = sha256_file(target)
        if actual != digest:
            sum_mismatch.append(f"{rel}: expected {digest[:12]} got {actual[:12]}")
    required_listed = {elf.name, oelf.name, eboot.name, pkg.name}
    not_listed = sorted(required_listed - listed)
    checks.append(check(
        "sha256sums_integrity",
        not sum_mismatch and not sum_missing and not not_listed,
        f"entries={len(sum_entries)} mismatches={len(sum_mismatch)} missing={len(sum_missing)} "
        f"unlisted_core={','.join(not_listed) or 'none'}",
    ))
    out["sha256sums"] = {
        "entries": len(sum_entries),
        "mismatches": sum_mismatch,
        "missing_files": sum_missing,
        "unlisted_core": not_listed,
    }

    # 4. build-info vs actual hashes + GNM flags.
    bi_errors: list[str] = []
    for key, rec in (
        ("elf", files["elf"]),
        ("oelf", files["oelf"]),
        ("eboot", files["eboot"]),
        ("pkg", files["pkg"]),
    ):
        if info.get(f"{key}_sha256", "").lower() != rec["sha256"]:
            bi_errors.append(f"{key}_sha256 mismatch")
        if str(info.get(f"{key}_bytes", "")) != str(rec["bytes"]):
            bi_errors.append(f"{key}_bytes mismatch")
    flags_ok = (
        info.get("render_ps4_gnm") == "ON"
        and info.get("gnm_backend") == "opengnm"
        and info.get("packaging") == "ok"
        and info.get("pkg_validate_ok_checks") == str(EXPECTED_PKG_CHECKS)
    )
    if not flags_ok:
        bi_errors.append(
            f"flags render_ps4_gnm={info.get('render_ps4_gnm')} gnm_backend={info.get('gnm_backend')} "
            f"packaging={info.get('packaging')} pkg_validate_ok_checks={info.get('pkg_validate_ok_checks')}"
        )
    checks.append(check(
        "build_info_matches_artifacts",
        not bi_errors,
        f"errors={'; '.join(bi_errors) or 'none'}",
    ))

    # 5. Shader manifest vs staged app0 .sb files.
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    shaders = manifest.get("shaders", [])
    shader_dir = artifacts / "app0" / "assets" / "shaders"
    shader_errors: list[str] = []
    for entry in shaders:
        name = entry.get("file", "")
        target = shader_dir / name
        if not target.is_file():
            shader_errors.append(f"{name}: missing")
            continue
        if target.stat().st_size != entry.get("size"):
            shader_errors.append(f"{name}: size")
        if sha256_file(target) != str(entry.get("sha256", "")).lower():
            shader_errors.append(f"{name}: sha256")
    staged = sorted(p.name for p in shader_dir.glob("*.sb")) if shader_dir.is_dir() else []
    manifest_names = sorted(e.get("file", "") for e in shaders)
    if staged != manifest_names:
        shader_errors.append(f"staged={len(staged)} manifest={len(manifest_names)}")
    if len(shaders) < EXPECTED_GNM_SHADERS_MIN:
        shader_errors.append(f"count {len(shaders)} < {EXPECTED_GNM_SHADERS_MIN}")
    checks.append(check(
        "shaders_manifest_verified",
        not shader_errors,
        f"manifest_sb={len(shaders)} staged_sb={len(staged)} errors={'; '.join(shader_errors) or 'none'}",
    ))
    out["shaders"] = {
        "manifest_entries": len(shaders),
        "staged_sb": len(staged),
        "errors": shader_errors,
    }

    # 6. pkg_validate output.
    pkg_text = pkg_build_path.read_text(encoding="utf-8", errors="replace")
    ok_lines = len(re.findall(r"(?m)^\[OK\]", pkg_text))
    bad_lines = len(re.findall(r"(?m)^\[(?:FAIL|ERROR)\]", pkg_text))
    reported = info.get("pkg_validate_ok_checks")
    pkg_ok = ok_lines >= EXPECTED_PKG_CHECKS and bad_lines == 0 and reported == str(ok_lines)
    checks.append(check(
        "pkg_validate_clean",
        pkg_ok,
        f"ok_lines={ok_lines} fail_lines={bad_lines} build_info_reported={reported}",
    ))
    out["package"] = {"ok_lines": ok_lines, "fail_lines": bad_lines, "reported": reported}

    # 7. Optional GNM build log.
    if args.gnm_log:
        gnm_path = Path(args.gnm_log).resolve()
        if not gnm_path.is_file():
            raise CollectError(f"GNM build log not found: {gnm_path}")
        g = parse_gnm_log(gnm_path)
        out["gnm_build"] = g
        checks.append(check(
            "gnm_build_log_complete",
            g["gnm_enabled_marker"] and g["complete_line"]
            and g["pkg_checks_reported"] == EXPECTED_PKG_CHECKS,
            f"gnm_marker={g['gnm_enabled_marker']} complete={g['complete_line']} "
            f"pkg_checks={g['pkg_checks_reported']}",
        ))

    # 8. Optional host build/ctest log.
    if args.host_log:
        host_path = Path(args.host_log).resolve()
        if not host_path.is_file():
            raise CollectError(f"host log not found: {host_path}")
        h = parse_ctest_log(host_path)
        out["host"] = h
        checks.append(check(
            "host_ctest_all_passed",
            bool(h["all_passed"]) and not h["build_failed_marker"],
            f"ctest={h['ctest_total']} failed={h['ctest_failed']} "
            f"build_failed_marker={h['build_failed_marker']}",
        ))

    # 9. Optional strict audit JSON files.
    if args.audit_json:
        audits = [summarize_audit(Path(p).resolve()) for p in args.audit_json]
        out["audits"] = audits
        checks.append(check(
            "strict_audits_passed",
            all(a["passed"] for a in audits),
            "; ".join(
                f"{a['command']}={a['checks_passed']}/{a['checks_total']}"
                + (f" failed={','.join(a['failed_checks'])}" if a["failed_checks"] else "")
                for a in audits
            ),
        ))

    passed = sum(1 for c in checks if c["ok"])
    out["checks"] = checks
    out["summary"] = {"passed": passed, "total": len(checks), "ok": passed == len(checks)}
    return out


def render_markdown(data: dict[str, Any]) -> str:
    lines = [
        f"# p92 delivery evidence ({data.get('label', 'unnamed')})",
        "",
        f"- generated_utc: `{data.get('generated_utc')}`",
    ]
    tree = data.get("tree")
    if tree:
        dirty = len(tree.get("status_short", []))
        lines.append(
            f"- tree: `{tree.get('head')}` (`{tree.get('branch')}`, dirty_files={dirty}) "
            f"{tree.get('subject', '')}"
        )
    lines.append("")
    summary = data.get("summary", {})
    lines.append(
        f"**Checks: {summary.get('passed')}/{summary.get('total')} "
        f"({'PASS' if summary.get('ok') else 'FAIL'})**"
    )
    lines.append("")
    artifacts = data.get("artifacts", {})
    if artifacts:
        lines.append("| artifact | bytes | sha256 |")
        lines.append("| --- | ---: | --- |")
        for key in ("elf", "oelf", "eboot", "pkg"):
            rec = artifacts.get(key)
            if rec:
                lines.append(f"| {rec['name']} | {rec['bytes']} | `{rec['sha256']}` |")
        lines.append("")
    info = data.get("build_info", {})
    if info:
        keys = (
            "compiler", "linker", "cmake", "render_ps4_gnm", "gnm_backend",
            "psbc_bytes", "psbc_sha256", "libopengnm_bytes", "libopengnm_sha256",
            "shader_sb_count", "pkg_validate_ok_checks", "packaging",
        )
        lines.append("## Build info")
        lines.append("")
        for k in keys:
            if k in info:
                lines.append(f"- {k}: `{info[k]}`")
        lines.append("")
    checks = data.get("checks", [])
    if checks:
        lines.append("## Checks")
        lines.append("")
        for c in checks:
            lines.append(f"- [{'x' if c['ok'] else ' '}] {c['name']} — {c['detail']}")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--artifacts", required=True, help="GNM-ON artifacts directory")
    ap.add_argument("--repo-root", help="git repo root to attribute the run")
    ap.add_argument("--host-log", help="host configure/build/ctest log")
    ap.add_argument("--gnm-log", help="PS4 GNM build log")
    ap.add_argument("--audit-json", action="append", default=[], help="strict audit JSON (repeatable)")
    ap.add_argument("--label", default="run")
    ap.add_argument("--out-json", help="write JSON manifest")
    ap.add_argument("--out-md", help="write Markdown summary")
    args = ap.parse_args(argv)
    try:
        data = collect(args)
    except CollectError as exc:
        print(f"collect_delivery: {exc}", file=sys.stderr)
        return 1
    if args.out_json:
        p = Path(args.out_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    if args.out_md:
        p = Path(args.out_md)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(render_markdown(data), encoding="utf-8")
    s = data["summary"]
    for c in data["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['name']} -- {c['detail']}")
    print(f"collect_delivery: {s['passed']}/{s['total']} checks passed")
    return 0 if s["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
