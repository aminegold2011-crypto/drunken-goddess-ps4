#!/usr/bin/env python3
"""agent-25 p93: executed host boot-slice crash proof for PKG v2.1.

Reproduces, with the real host boot slice (``dg_boot_slice_cli`` built from
``src/bootslice``), why the interim TEST-ONLY PKG (sha256 ``6c411665...``)
fails on PS4 and why the final single-file v2.1 PKG (fixed shader-dir ELF +
3 pinned boot files + regenerated uniform720 manifest) reaches the title.

What it runs
------------
1. ``--baseline-318`` + ``--boot3`` (optional, enables the 4-case matrix):
   starts from the 318-extra runtime input tree and adds the 3 pinned boot
   files one at a time:

   - case A (none)            -> AssetMissing: missing asset: Boot.umap
   - case B (+blueprint_probe)-> AssetMissing: missing asset: CS_Title_NewGame
   - case C (+title.json)     -> MediaPlaybackFailed: logo ... video_inventory
   - case D (+video_inventory)-> reached_title=true ticks=2482
                                 trace_hash=f476557f2ade1144 (exit 0)

2. ``--sample LABEL=PATH:EXPECT`` (repeatable):
   runs the boot slice against an already extracted ``uroot`` (e.g. PkgTool
   ``pkg_extract`` output of the interim or final PKG).
   ``EXPECT`` is ``interim_fail`` (must exit non-zero with AssetMissing
   Boot.umap) or ``title_ok`` (must exit 0 with reached_title=true,
   ticks=2482, trace_hash=f476557f2ade1144, assets_loaded=12/12).

The tool is stdlib-only and writes machine-readable evidence JSON. Exit code
is 0 only if every requested case met its expectation.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BOOT_FILES = [
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
]
# Pinned identities of the 3 boot-slice inputs that the interim TEST PKG lacks.
EXPECTED_BOOT_PINS = {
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
TITLE_TICKS = "2482"
TITLE_TRACE_HASH = "f476557f2ade1144"
MATRIX_EXPECT = {
    "A_318_only": {
        "exit_nonzero": True,
        "error_code": "AssetMissing",
        "error_contains": "Boot.umap",
        "ticks": "1",
    },
    "B_plus_blueprint_probe": {
        "exit_nonzero": True,
        "error_code": "AssetMissing",
        "error_contains": "CS_Title_NewGame",
    },
    "C_plus_title_json": {
        "exit_nonzero": True,
        "error_code": "MediaPlaybackFailed",
        "error_contains": "video_inventory",
    },
    "D_plus_all_three": {
        "exit_zero": True,
        "reached_title": "true",
        "ticks": TITLE_TICKS,
        "trace_hash": TITLE_TRACE_HASH,
        "assets_loaded": "12/12",
    },
}
SAMPLE_EXPECT = {
    "interim_fail": {
        "exit_nonzero": True,
        "error_code": "AssetMissing",
        "error_contains": "Boot.umap",
        "ticks": "1",
    },
    "title_ok": {
        "exit_zero": True,
        "reached_title": "true",
        "ticks": TITLE_TICKS,
        "trace_hash": TITLE_TRACE_HASH,
        "assets_loaded": "12/12",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_summary(stdout: str) -> dict[str, str]:
    """Parse ``key=value`` summary lines printed by dg_boot_slice_cli."""
    out: dict[str, str] = {}
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key and all(c.isalnum() or c == "_" for c in key):
            out[key] = value.strip()
    return out


def run_slice(cli: Path, root: Path, timeout: int) -> dict:
    cmd = [
        str(cli),
        "--repo-root",
        str(root),
        "--no-write-outputs",
        "--replay-boot-flow",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "command": cmd,
            "exit_code": None,
            "timeout": True,
            "stdout_tail": (exc.stdout or "")[-2000:],
            "stderr_tail": (exc.stderr or "")[-2000:],
            "summary": {},
            "raw_sha256": None,
        }
    summary = parse_summary(proc.stdout)
    raw_path = root / "analysis" / "video" / "video_inventory.json"
    return {
        "command": cmd,
        "exit_code": proc.returncode,
        "timeout": False,
        "summary": summary,
        "stdout_sha256": hashlib.sha256(proc.stdout.encode("utf-8", "replace")).hexdigest(),
        "stdout_lines": len(proc.stdout.splitlines()),
        "stderr_tail": proc.stderr[-1000:] if proc.stderr else "",
        "video_inventory_present": raw_path.is_file(),
    }


def check_expectation(result: dict, expect: dict) -> dict:
    """Return {ok: bool, failures: [str]} comparing a slice run to ``expect``."""
    s = result.get("summary") or {}
    failures: list[str] = []
    rc = result.get("exit_code")
    if expect.get("exit_zero") and rc != 0:
        failures.append(f"expected exit 0, got {rc!r}")
    if expect.get("exit_nonzero") and (rc is None or rc == 0):
        failures.append(f"expected non-zero exit, got {rc!r}")
    if "error_code" in expect and s.get("error_code") != expect["error_code"]:
        failures.append(
            f"error_code={s.get('error_code')!r} expected {expect['error_code']!r}"
        )
    needle = expect.get("error_contains")
    if needle and needle not in s.get("error", ""):
        failures.append(f"error={s.get('error')!r} missing {needle!r}")
    for key in ("reached_title", "ticks", "trace_hash", "assets_loaded"):
        if key in expect and s.get(key) != expect[key]:
            failures.append(f"{key}={s.get(key)!r} expected {expect[key]!r}")
    return {"ok": not failures, "failures": failures}


def pin_report(boot3: Path) -> dict:
    report: dict[str, dict] = {}
    all_ok = True
    for rel, (want_sha, want_bytes) in EXPECTED_BOOT_PINS.items():
        path = boot3 / rel
        if not path.is_file():
            report[rel] = {"present": False, "ok": False}
            all_ok = False
            continue
        actual_sha = sha256_file(path)
        actual_bytes = path.stat().st_size
        ok = actual_sha == want_sha and actual_bytes == want_bytes
        report[rel] = {
            "present": True,
            "sha256": actual_sha,
            "bytes": actual_bytes,
            "expected_sha256": want_sha,
            "expected_bytes": want_bytes,
            "ok": ok,
        }
        all_ok = all_ok and ok
    return {"files": report, "all_ok": all_ok}


def copy_case(base: Path, dst: Path, adds: list[str], boot3: Path) -> None:
    shutil.copytree(base, dst)
    for rel in adds:
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(boot3 / rel, target)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cli", required=True, help="path to dg_boot_slice_cli executable")
    ap.add_argument("--baseline-318", help="runtime input tree WITHOUT the 3 boot files")
    ap.add_argument("--boot3", help="tree that contains the 3 pinned boot files")
    ap.add_argument(
        "--sample",
        action="append",
        default=[],
        metavar="LABEL=PATH:EXPECT",
        help="run slice on an extracted uroot; EXPECT=interim_fail|title_ok",
    )
    ap.add_argument("--work-dir", help="scratch dir for the matrix copies (default: temp)")
    ap.add_argument("--keep-work", action="store_true", help="keep matrix case dirs")
    ap.add_argument("--timeout", type=int, default=300, help="per-run timeout seconds")
    ap.add_argument("--out", required=True, help="output evidence JSON path")
    args = ap.parse_args()

    cli = Path(args.cli).resolve()
    if not cli.is_file():
        print(f"error: cli not found: {cli}", file=sys.stderr)
        return 2

    evidence: dict = {
        "schema": "dgps4.p93.agent25.boot-slice-proof/1",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cli": {
            "path": str(cli),
            "sha256": sha256_file(cli),
            "bytes": cli.stat().st_size,
        },
        "boot3_pins": None,
        "matrix": {},
        "samples": {},
        "overall_ok": True,
    }

    if args.baseline_318 or args.boot3:
        if not (args.baseline_318 and args.boot3):
            print("error: --baseline-318 and --boot3 must be given together", file=sys.stderr)
            return 2
        base = Path(args.baseline_318).resolve()
        boot3 = Path(args.boot3).resolve()
        if not base.is_dir() or not boot3.is_dir():
            print("error: --baseline-318/--boot3 must be directories", file=sys.stderr)
            return 2
        pins = pin_report(boot3)
        evidence["boot3_pins"] = pins
        if not pins["all_ok"]:
            evidence["overall_ok"] = False
        created: list[Path] = []
        scratch_parent = Path(args.work_dir).resolve() if args.work_dir else None
        if scratch_parent is not None:
            scratch_parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="a25_bootproof_", dir=str(scratch_parent)))
        created.append(tmp)
        try:
            cases = [
                ("A_318_only", []),
                ("B_plus_blueprint_probe", [BOOT_FILES[0]]),
                ("C_plus_title_json", [BOOT_FILES[0], BOOT_FILES[1]]),
                ("D_plus_all_three", list(BOOT_FILES)),
            ]
            for name, adds in cases:
                case_dir = tmp / name
                copy_case(base, case_dir, adds, boot3)
                res = run_slice(cli, case_dir, args.timeout)
                exp = check_expectation(res, MATRIX_EXPECT[name])
                entry = {
                    "root": str(case_dir) if args.keep_work else None,
                    "added_boot_files": adds,
                    "run": res,
                    "expected": MATRIX_EXPECT[name],
                    "check": exp,
                }
                evidence["matrix"][name] = entry
                evidence["overall_ok"] = evidence["overall_ok"] and exp["ok"]
                s = res["summary"]
                print(
                    f"[matrix] {name}: exit={res['exit_code']} "
                    f"error_code={s.get('error_code', '')!r} "
                    f"reached_title={s.get('reached_title', '')} "
                    f"ticks={s.get('ticks', '')} trace_hash={s.get('trace_hash', '')} "
                    f"=> {'PASS' if exp['ok'] else 'FAIL'}"
                )
                if not args.keep_work:
                    shutil.rmtree(case_dir, ignore_errors=True)
        finally:
            if not args.keep_work:
                shutil.rmtree(tmp, ignore_errors=True)

    for spec in args.sample:
        if "=" not in spec or ":" not in spec:
            print(f"error: bad --sample {spec!r}", file=sys.stderr)
            return 2
        label, rest = spec.split("=", 1)
        path_str, expect_name = rest.rsplit(":", 1)
        if expect_name not in SAMPLE_EXPECT:
            print(f"error: unknown sample expect {expect_name!r}", file=sys.stderr)
            return 2
        root = Path(path_str).resolve()
        if not root.is_dir():
            print(f"error: sample root not found: {root}", file=sys.stderr)
            return 2
        res = run_slice(cli, root, args.timeout)
        exp = check_expectation(res, SAMPLE_EXPECT[expect_name])
        sample = {
            "root": str(root),
            "expect": expect_name,
            "run": res,
            "check": exp,
        }
        evidence["samples"][label] = sample
        evidence["overall_ok"] = evidence["overall_ok"] and exp["ok"]
        s = res["summary"]
        print(
            f"[sample] {label} ({expect_name}): exit={res['exit_code']} "
            f"error_code={s.get('error_code', '')!r} "
            f"reached_title={s.get('reached_title', '')} ticks={s.get('ticks', '')} "
            f"trace_hash={s.get('trace_hash', '')} => {'PASS' if exp['ok'] else 'FAIL'}"
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(
        f"wrote {out_path} ({out_path.stat().st_size} B) overall_ok={evidence['overall_ok']}"
    )
    return 0 if evidence["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
