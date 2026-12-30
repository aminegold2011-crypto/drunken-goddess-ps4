#!/usr/bin/env python3
"""p85 S3 device-evaluator / 12-gate machinery gate (agent-26).

Independent, offline, stdlib-only release-gate verification for the PS4 device
run workflow in scripts/ps4/device/:

  * runs the shipped device helper selftest (selftest.py),
  * exercises device_run.py (init-run / evaluate / signoff --strict) on hand-built
    synthetic evidence: empty PENDING runs, fully PASSING full-startup runs,
    manifest tamper/add/delete negatives, corrupt capture magic, semantic marker
    failures, fatal injection, strict-frame and memory-cap controls,
  * runs telemetry_check.py directly on synthetic full/skeleton/violation logs,
  * audits docs/ps4/release_signoff.md (12 canonical gates, no unbacked PASS,
    placeholder hardware record) and docs/ps4/device_testing.md section 2.4,
  * inventories real on-console evidence (expected 0) and static marker emitters
    in the main tree, classifying packaged-ELF vs standalone binaries.

All synthetic evidence lives in a temporary directory and is removed at exit.
The emitted JSON never embeds the temporary path (normalized to ``<WORK>``).

It also reproduces three gate-script hardening gaps (stale run_record accepted by
signoff --strict, manifest verify accepting ../ and absolute-path entries, and
magic-only capture validation) and records them under ``hardening_gaps``.

Exit codes:
  0  all offline contract checks PASS, the signoff table is truthful, and no
     hardening gap is open (or --allow-open-hardening-gaps for a baseline run)
  2  a contract check failed, the signoff table has a truth violation, or a
     gate-script hardening gap remains open

Note: with no physical PS4 console evidence the correct hardware verdict is
12/12 gates PENDING (never PASS). Open hardening gaps do not turn PENDING into
PASS; they are fail-closed defects to fix before signing off a real PASS run.

Usage:
  python tools/ps4/release_gate/device_evaluator_gate_agent26.py \
      --out analysis/release_gate/device_evaluator_evidence.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA = "dgps4.p85.device_evaluator_evidence.v1"

DEVICE_FILES = [
    "scripts/ps4/device/selftest.py",
    "scripts/ps4/device/device_run.py",
    "scripts/ps4/device/evidence_manifest.py",
    "scripts/ps4/device/telemetry_check.py",
    "scripts/ps4/device/probe_run.py",
    "docs/ps4/release_signoff.md",
    "docs/ps4/device_testing.md",
]

CANONICAL_GATES = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "workflow_evaluation",
]

# Valid 1x1 transparent PNG (used as the capture payload; magic + real image).
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
# Minimal JPEG-looking payload accepted by device_run.capture_magic_status (magic only).
# Structurally valid 1x1 baseline JPEG (SOI/APP0/DQT/SOF0/DHT?/SOS/EOI) so the
# hardened capture validator on p36 (HARDEN-3) accepts it. Replaces the former
# magic-only blob which structural validation correctly rejects.
TINY_JPG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffc0000b080001000101011100"
    "ffda0008010100003f001234ffd9"
)

FULL_TELEMETRY = "\n".join(
    [
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61 frames=0 mem_total_bytes=58720256 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512 frames=0 mem_total_bytes=192937984 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.000 min_ms=16.000 p50_ms=16.000 p95_ms=16.667 p99_ms=16.667 max_ms=16.667 fps=60.00 over_budget=0 budget_ms=16.667",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120 mem_total_bytes=176160768 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120 mem_total_bytes=176160768 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MEMORY category=executable current_bytes=50331648 peak_bytes=50331648",
    ]
) + "\n"

SKELETON_TELEMETRY = "\n".join(
    [
        "klog noise line before telemetry",
        "2026-12-30T13:01:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-30T13:01:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-30T13:01:00Z [INFO ] app: drunken_goddess starting",
        "2026-12-30T13:01:00Z [INFO ] app: startup complete",
        "2026-12-30T13:01:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0",
    ]
) + "\n"

BUDGET_TELEMETRY = "\n".join(
    [
        "2026-12-30T13:02:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-30T13:02:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=500 delta_ms=500 frames=0 mem_total_bytes=56623104 over_budget=1",
        "2026-12-30T13:02:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=553 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0",
    ]
) + "\n"

MEMORY_TELEMETRY = "\n".join(
    [
        "2026-12-30T13:03:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-30T13:03:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-30T13:03:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-30T13:03:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=3000000000 peak_bytes=3000000000",
    ]
) + "\n"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_cmd(args: list[str], cwd: Path, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def parse_json(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {}
    except (json.JSONDecodeError, ValueError):
        return {}


class Recorder:
    def __init__(self, work: Path, repo: Path) -> None:
        self.work = work
        self.repo = repo
        self.checks: list[dict[str, Any]] = []

    def norm(self, text: str) -> str:
        out = text.replace(str(self.work), "<WORK>")
        out = out.replace(str(self.work).replace("\\", "/"), "<WORK>")
        return out

    def add(
        self,
        cid: str,
        group: str,
        args: list[str],
        rc: int,
        expect: str,
        ok: bool,
        observed: dict[str, Any],
    ) -> None:
        self.checks.append(
            {
                "id": cid,
                "group": group,
                "command": self.norm(" ".join(args)),
                "expected": expect,
                "exit_code": rc,
                "status": "PASS" if ok else "FAIL",
                "observed": observed,
            }
        )
        print(f"{'PASS' if ok else 'FAIL'} {cid}")


def script(repo: Path, name: str) -> str:
    return str(repo / "scripts" / "ps4" / "device" / name)


def write_run(repo: Path, run_dir: Path, *, run_id: str) -> None:
    """Create a full synthetic passing evidence run (hand-built from the documented contract)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("logs", "captures"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    (run_dir / "logs" / "telemetry.log").write_text(FULL_TELEMETRY, encoding="utf-8")
    (run_dir / "logs" / "firstlight.log").write_text(
        "\n".join(
            [
                "first-light: backend=ps4 1920x1080 frames=2",
                "first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)",
                "first-light: frame 1 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)",
                "first-light: RESULT PASS",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "ui2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8")
    (run_dir / "logs" / "audio.log").write_text(
        "2026-12-30T13:00:05Z [INFO ] audio: ps4_audio open=true running=true "
        "sampleRate=48000 channels=2 deviceErrors=0\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "video.log").write_text("video: RESULT PASS 720p h264/aac\n", encoding="utf-8")
    (run_dir / "logs" / "pad.log").write_text(
        "pad: RESULT PASS Cross=Confirm Circle=Cancel D-pad=OK L1/R1=OK OPTIONS=OK sticks=OK\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "saves.log").write_text("saves: RESULT PASS roundtrip+corrupt-recovery ok\n", encoding="utf-8")
    (run_dir / "logs" / "fatal_injection.log").write_text(
        "2026-12-30T13:00:10Z [FATAL] crash: FATAL message=simulated fatal: demo crash path\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "console_commands.log").write_text(
        "console_commands: RESULT PASS version/help/self-test/telemetry-file/no-telemetry/log-file\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "cleanup.log").write_text("cleanup: RESULT PASS staging removed XMB restored\n", encoding="utf-8")
    (run_dir / "captures" / "gnm_firstlight.png").write_bytes(TINY_PNG)
    (run_dir / "captures" / "ui_2d.png").write_bytes(TINY_PNG)
    (run_dir / "captures" / "video.png").write_bytes(TINY_PNG)


def make_manifest(repo: Path, run_dir: Path, run_id: str) -> subprocess.CompletedProcess[str]:
    return run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(run_dir), "--run-id", run_id], repo)


def evaluate(repo: Path, run_dir: Path, *extra: str) -> tuple[int, dict[str, Any]]:
    proc = run_cmd(
        [sys.executable, script(repo, "device_run.py"), "evaluate", str(run_dir), "--json", *extra], repo
    )
    return proc.returncode, parse_json(proc.stdout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p85 S3 device evaluator / 12-gate machinery gate (agent-26)")
    parser.add_argument("--out", help="write evidence JSON to this path (relative to repo root if not absolute)")
    parser.add_argument("--repo-root", default=None, help="repository root (default: two levels above tools/ps4/release_gate)")
    parser.add_argument("--skip-selftest", action="store_true", help="skip the shipped selftest.py (debug only)")
    parser.add_argument(
        "--allow-open-hardening-gaps",
        action="store_true",
        help="exit 0 even when open gate-hardening gaps are reproduced (evidence still records them)",
    )
    parser.add_argument("--keep-work", action="store_true", help="keep the temporary synthetic evidence directory")
    args = parser.parse_args(argv)

    here = Path(__file__).resolve()
    repo = Path(args.repo_root).resolve() if args.repo_root else here.parents[3]
    if not (repo / "scripts" / "ps4" / "device" / "device_run.py").is_file():
        print(f"ERROR: repo root does not contain scripts/ps4/device: {repo}", file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="p85-a26-device-"))
    rec = Recorder(work, repo)
    selftest_summary: dict[str, Any] = {}

    try:
        # ------------------------------------------------------------------ selftest.py
        if not args.skip_selftest:
            st_proc = run_cmd([sys.executable, script(repo, "selftest.py")], repo, timeout=600)
            lines = [ln.strip() for ln in st_proc.stdout.splitlines() if ln.strip()]
            pass_lines = [ln for ln in lines if ln.startswith("PASS ")]
            fail_lines = [ln for ln in lines if ln.startswith("FAIL ")]
            last = lines[-1] if lines else ""
            m = re.match(r"SELFTEST (\d+)/(\d+) checks passed", last)
            passed_n = int(m.group(1)) if m else 0
            total_n = int(m.group(2)) if m else 0
            groups: dict[str, int] = {}
            for ln in pass_lines:
                name = ln.split(" ", 1)[1]
                group = name.split(":", 1)[0]
                groups[group] = groups.get(group, 0) + 1
            ok = (
                st_proc.returncode == 0
                and m is not None
                and total_n >= 90
                and passed_n == total_n
                and not fail_lines
            )
            selftest_summary = {
                "command": "python scripts/ps4/device/selftest.py",
                "exit_code": st_proc.returncode,
                "pass_lines": len(pass_lines),
                "fail_lines": len(fail_lines),
                "checks_passed": passed_n,
                "checks_total": total_n,
                "last_line": last,
                "pass_counts_by_group": dict(sorted(groups.items())),
                "stdout_sha256": sha256_bytes(st_proc.stdout.encode("utf-8")),
            }
            rec.add(
                "selftest_suite",
                "selftest",
                ["python", "scripts/ps4/device/selftest.py"],
                st_proc.returncode,
                "exit 0, SELFTEST N/N checks passed (N>=90), zero FAIL lines",
                ok,
                {
                    "checks_passed": passed_n,
                    "checks_total": total_n,
                    "fail_lines": len(fail_lines),
                    "last_line": last,
                },
            )

        # ------------------------------------------------------------------ empty/PENDING run
        empty = work / "empty-run"
        args_display = [sys.executable, script(repo, "device_run.py"), "init-run", str(empty), "--run-id", "p85-a26-empty", "--host", "127.0.0.1", "--json"]
        proc = run_cmd(args_display, repo)
        init_json = parse_json(proc.stdout)
        record_file = empty / "run_record.json"
        record = parse_json(record_file.read_text(encoding="utf-8")) if record_file.is_file() else {}
        ok = (
            proc.returncode == 0
            and init_json.get("run_id") == "p85-a26-empty"
            and record.get("schema") == "dgps4.device_run.v1"
            and record.get("overall") == "pending"
            and len(record.get("subsystems", {})) == 10
            and all(v.get("status") == "pending" for v in record.get("subsystems", {}).values())
            and (empty / "checklist.md").is_file()
            and (empty / "captures").is_dir()
        )
        rec.add(
            "init_run_creates_pending_record",
            "empty_run",
            args_display,
            proc.returncode,
            "init-run exit 0; dgps4.device_run.v1 record; overall pending; 10/10 subsystems pending; checklist+captures created",
            ok,
            {
                "schema": record.get("schema"),
                "overall": record.get("overall"),
                "subsystem_count": len(record.get("subsystems", {})),
                "pending": sum(1 for v in record.get("subsystems", {}).values() if v.get("status") == "pending"),
            },
        )

        rc, ev = evaluate(repo, empty)
        summary = ev.get("summary", {})
        ok = (
            rc == 3
            and ev.get("overall") == "pending"
            and summary == {"pass": 0, "fail": 0, "pending": 10, "total": 10}
            and ev.get("manifest", {}).get("status") == "missing"
        )
        rec.add(
            "empty_evaluate_pending_exit3",
            "empty_run",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/empty-run", "--json"],
            rc,
            "exit 3; overall pending; pass=0 fail=0 pending=10 total=10; manifest missing",
            ok,
            {"overall": ev.get("overall"), "summary": summary, "manifest_status": ev.get("manifest", {}).get("status")},
        )

        sign_args = [sys.executable, script(repo, "device_run.py"), "signoff", str(empty), "--strict"]
        proc = run_cmd(sign_args, repo)
        out = proc.stdout
        ok = (
            proc.returncode == 3
            and "**PENDING**" in out
            and "| `boot` | PENDING |" in out
            and "| PASS |" not in out
            and len(re.findall(r"^\| `[a-z0-9_]+` \| PENDING \|", out, re.MULTILINE)) == 10
        )
        rec.add(
            "empty_signoff_strict_exit3",
            "empty_run",
            ["python", "scripts/ps4/device/device_run.py", "signoff", "<WORK>/empty-run", "--strict"],
            proc.returncode,
            "exit 3; **PENDING**; 10 subsystem rows PENDING; zero PASS rows",
            ok,
            {
                "pending_rows": len(re.findall(r"^\| `[a-z0-9_]+` \| PENDING \|", out, re.MULTILINE)),
                "pass_rows": out.count("| PASS |"),
            },
        )

        proc = run_cmd([sys.executable, script(repo, "device_run.py"), "signoff", str(empty)], repo)
        ok = proc.returncode == 0 and "**PENDING**" in proc.stdout and "| PASS |" not in proc.stdout
        rec.add(
            "empty_signoff_nonstrict_exit0_still_pending",
            "empty_run",
            ["python", "scripts/ps4/device/device_run.py", "signoff", "<WORK>/empty-run"],
            proc.returncode,
            "without --strict exit 0, output remains PENDING (no PASS rows)",
            ok,
            {"contains_pending": "**PENDING**" in proc.stdout, "pass_rows": proc.stdout.count("| PASS |")},
        )

        # ------------------------------------------------------------------ full PASS run
        full = work / "full-run"
        write_run(repo, full, run_id="p85-a26-full")
        proc = make_manifest(repo, full, "p85-a26-full")
        manifest = parse_json((full / "evidence_manifest.json").read_text(encoding="utf-8")) if (full / "evidence_manifest.json").is_file() else {}
        ok = proc.returncode == 0 and manifest.get("run_id") == "p85-a26-full" and len(manifest.get("files", [])) >= 12
        rec.add(
            "manifest_create_full_run",
            "full_pass_run",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--run-id", "p85-a26-full"],
            proc.returncode,
            "exit 0; evidence_manifest.json lists >=12 hashed evidence files",
            ok,
            {"run_id": manifest.get("run_id"), "hashed_files": len(manifest.get("files", []))},
        )

        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver = parse_json(proc.stdout)
        ok = proc.returncode == 0 and ver.get("ok") is True and ver.get("checked", 0) >= 12
        rec.add(
            "manifest_verify_full_run",
            "full_pass_run",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "exit 0; ok=true; checked>=12",
            ok,
            {"ok": ver.get("ok"), "checked": ver.get("checked")},
        )

        rc, ev = evaluate(repo, full)
        summary = ev.get("summary", {})
        statuses = {k: v.get("status") for k, v in ev.get("subsystems", {}).items()}
        ok = (
            rc == 0
            and ev.get("overall") == "pass"
            and summary == {"pass": 10, "fail": 0, "pending": 0, "total": 10}
            and ev.get("manifest", {}).get("status") == "ok"
            and all(statuses.get(g) == "pass" for g in statuses)
            and len(statuses) == 10
        )
        rec.add(
            "evaluate_full_run_pass_exit0",
            "full_pass_run",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 0; overall pass; 10/10 pass; manifest ok; telemetry logs/telemetry.log",
            ok,
            {
                "overall": ev.get("overall"),
                "summary": summary,
                "manifest_status": ev.get("manifest", {}).get("status"),
                "telemetry_file": ev.get("telemetry_file"),
            },
        )

        rc, ev = evaluate(repo, full, "--full-startup", "--require-manifest")
        ok = rc == 0 and ev.get("overall") == "pass" and ev.get("summary", {}).get("pass") == 10 and ev.get("full_startup") is True
        rec.add(
            "evaluate_full_run_full_startup_exit0",
            "full_pass_run",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--full-startup", "--require-manifest", "--json"],
            rc,
            "exit 0; full-startup six milestones pass; require-manifest ok; 10/10 pass",
            ok,
            {"overall": ev.get("overall"), "summary": ev.get("summary"), "full_startup": ev.get("full_startup")},
        )

        proc = run_cmd([sys.executable, script(repo, "device_run.py"), "signoff", str(full), "--strict"], repo)
        out = proc.stdout
        ok = (
            proc.returncode == 0
            and "**PASS**" in out
            and "| `boot` | PASS |" in out
            and "| Evidence manifest | OK |" in out
            and len(re.findall(r"^\| `[a-z0-9_]+` \| PASS \|", out, re.MULTILINE)) == 10
        )
        rec.add(
            "full_run_signoff_strict_exit0",
            "full_pass_run",
            ["python", "scripts/ps4/device/device_run.py", "signoff", "<WORK>/full-run", "--strict"],
            proc.returncode,
            "exit 0; **PASS**; 10 subsystem PASS rows; manifest OK",
            ok,
            {
                "pass_rows": len(re.findall(r"^\| `[a-z0-9_]+` \| PASS \|", out, re.MULTILINE)),
                "manifest_ok": "| Evidence manifest | OK |" in out,
            },
        )

        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver = parse_json(proc.stdout)
        ok = proc.returncode == 0 and ver.get("ok") is True
        rec.add(
            "manifest_verify_after_evaluate_signoff",
            "full_pass_run",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "exit 0; ok=true (control files run_record/checklist ignored)",
            ok,
            {"ok": ver.get("ok"), "checked": ver.get("checked"), "extra": len(ver.get("extra", []))},
        )

        # ------------------------------------------------------------------ manifest tamper negatives
        pad_path = full / "logs" / "pad.log"
        pad_orig = pad_path.read_bytes()
        with pad_path.open("ab") as handle:
            handle.write(b"tampered line\n")
        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver = parse_json(proc.stdout)
        mism = [m.get("path") for m in ver.get("mismatched", []) if isinstance(m, dict)]
        ok = proc.returncode == 2 and ver.get("ok") is False and "logs/pad.log" in mism
        rec.add(
            "append_file_detected_by_manifest",
            "tamper_manifest",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "exit 2; ok=false; mismatched includes logs/pad.log",
            ok,
            {"ok": ver.get("ok"), "checked": ver.get("checked"), "mismatched": mism},
        )
        rc, ev = evaluate(repo, full)
        ok = (
            rc == 2
            and ev.get("overall") == "fail"
            and ev.get("manifest", {}).get("status") == "failed"
            and ev.get("manifest", {}).get("mismatched", 0) >= 1
        )
        rec.add(
            "append_file_fails_evaluate_exit2",
            "tamper_manifest",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; overall fail; manifest failed with >=1 mismatch",
            ok,
            {"overall": ev.get("overall"), "manifest": {k: ev.get("manifest", {}).get(k) for k in ("status", "mismatched", "missing", "extra")}},
        )
        pad_path.write_bytes(pad_orig)
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        ok = rc == 0 and ev.get("overall") == "pass" and ev.get("manifest", {}).get("status") == "ok"
        rec.add(
            "restore_rehash_recovers_pass",
            "tamper_manifest",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 0; overall pass after restoring bytes and re-hashing manifest",
            ok,
            {"overall": ev.get("overall"), "manifest_status": ev.get("manifest", {}).get("status")},
        )

        extra = full / "logs" / "extra.txt"
        extra.write_text("unlisted evidence file\n", encoding="utf-8")
        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver = parse_json(proc.stdout)
        extra_list = ver.get("extra", [])
        # evaluate without rehashing: extra file + manifest mismatch/failure
        rc, ev = evaluate(repo, full)
        ok = (
            proc.returncode == 2
            and ver.get("ok") is False
            and "logs/extra.txt" in extra_list
            and rc == 2
            and ev.get("manifest", {}).get("status") == "failed"
            and ev.get("manifest", {}).get("extra", 0) >= 1
        )
        rec.add(
            "extra_file_detected_manifest_and_evaluate",
            "tamper_manifest",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "manifest verify exit 2 with extra=logs/extra.txt; evaluate exit 2 manifest failed extra>=1",
            ok,
            {"verify_exit": proc.returncode, "extra": extra_list, "evaluate_exit": rc, "manifest": {k: ev.get("manifest", {}).get(k) for k in ("status", "mismatched", "extra")}},
        )
        extra.unlink()
        make_manifest(repo, full, "p85-a26-full")
        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ok = proc.returncode == 0 and parse_json(proc.stdout).get("ok") is True
        rec.add(
            "remove_extra_rehash_recovers",
            "tamper_manifest",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "exit 0; ok=true after deleting extra file and re-hashing",
            ok,
            {"ok": parse_json(proc.stdout).get("ok")},
        )

        cleanup_log = full / "logs" / "cleanup.log"
        stash = work / "cleanup.log.stash"
        shutil.move(str(cleanup_log), str(stash))
        proc = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver = parse_json(proc.stdout)
        rc, ev = evaluate(repo, full)
        ok = (
            proc.returncode == 2
            and "logs/cleanup.log" in ver.get("missing", [])
            and rc == 2
            and ev.get("manifest", {}).get("status") == "failed"
            and ev.get("manifest", {}).get("missing", 0) >= 1
        )
        rec.add(
            "missing_file_detected_manifest_and_evaluate",
            "tamper_manifest",
            ["python", "scripts/ps4/device/evidence_manifest.py", "<WORK>/full-run", "--verify", "--json"],
            proc.returncode,
            "manifest verify exit 2 missing=logs/cleanup.log; evaluate exit 2 manifest failed missing>=1",
            ok,
            {"verify_exit": proc.returncode, "missing": ver.get("missing", []), "evaluate_exit": rc},
        )
        shutil.move(str(stash), str(cleanup_log))
        make_manifest(repo, full, "p85-a26-full")

        # ------------------------------------------------------------------ capture magic + alias
        png_path = full / "captures" / "gnm_firstlight.png"
        png_orig = png_path.read_bytes()
        png_path.write_bytes(b"NOT-A-PNG-CAPTURE" + b"\x00" * 16)
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        gnm = ev.get("subsystems", {}).get("gnm_firstlight", {})
        reason_blob = " ".join(gnm.get("reasons", []))
        ok = (
            rc == 2
            and ev.get("manifest", {}).get("status") == "ok"
            and gnm.get("status") == "fail"
            and "invalid capture" in reason_blob
            and ev.get("summary", {}).get("fail") == 1
        )
        rec.add(
            "corrupt_png_magic_fails_gnm_firstlight",
            "render_capture_contract",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; manifest ok; gnm_firstlight fail with invalid capture; exactly 1 failure",
            ok,
            {"gnm_status": gnm.get("status"), "reasons": gnm.get("reasons", [])[:2], "fail_count": ev.get("summary", {}).get("fail")},
        )
        # jpg alias accepted when the .png capture is absent
        png_path.unlink()
        (full / "captures" / "gnm_firstlight.jpg").write_bytes(TINY_JPG)
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        ok = (
            rc == 0
            and ev.get("overall") == "pass"
            and ev.get("subsystems", {}).get("gnm_firstlight", {}).get("status") == "pass"
            and "captures/gnm_firstlight.jpg" in ev.get("subsystems", {}).get("gnm_firstlight", {}).get("evidence", [])
        )
        rec.add(
            "jpeg_capture_alias_accepted",
            "render_capture_contract",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 0; gnm_firstlight pass with valid captures/gnm_firstlight.jpg",
            ok,
            {"overall": ev.get("overall"), "evidence": ev.get("subsystems", {}).get("gnm_firstlight", {}).get("evidence", [])},
        )
        (full / "captures" / "gnm_firstlight.jpg").unlink()
        png_path.write_bytes(png_orig)
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        if rc != 0:
            rec.add("restore_capture_pass", "render_capture_contract", ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"], rc, "restore pass", False, {"overall": ev.get("overall")})

        # ------------------------------------------------------------------ semantic marker negatives
        fl_path = full / "logs" / "firstlight.log"
        fl_orig = fl_path.read_bytes()
        fl_path.write_text("first-light: RESULT FAIL reason=missing sb shader\n", encoding="utf-8")
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        gnm = ev.get("subsystems", {}).get("gnm_firstlight", {})
        ok = rc == 2 and ev.get("manifest", {}).get("status") == "ok" and gnm.get("status") == "fail" and ev.get("summary", {}).get("fail") == 1
        rec.add(
            "firstlight_fail_marker",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; manifest ok; gnm_firstlight fail; fail count 1",
            ok,
            {"gnm_status": gnm.get("status"), "fail_count": ev.get("summary", {}).get("fail"), "reasons": gnm.get("reasons", [])[:1]},
        )
        fl_path.write_bytes(fl_orig)
        make_manifest(repo, full, "p85-a26-full")

        audio_path = full / "logs" / "audio.log"
        audio_orig = audio_path.read_bytes()
        audio_path.write_text(
            "2026-12-30T13:00:05Z [INFO ] audio: ps4_audio open=true running=true sampleRate=44100 channels=1 deviceErrors=3\n",
            encoding="utf-8",
        )
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        audio = ev.get("subsystems", {}).get("audio", {})
        ok = rc == 2 and audio.get("status") == "fail" and ev.get("summary", {}).get("fail") == 1
        rec.add(
            "audio_wrong_format_and_device_errors_fail",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; audio fail (44100/1ch/deviceErrors=3); other 9 parse/subsystems unaffected",
            ok,
            {"audio_status": audio.get("status"), "fail_count": ev.get("summary", {}).get("fail"), "reasons": audio.get("reasons", [])[:3]},
        )
        audio_path.write_bytes(audio_orig)
        make_manifest(repo, full, "p85-a26-full")

        tel_path = full / "logs" / "telemetry.log"
        tel_orig = tel_path.read_bytes()
        tel_path.write_bytes(tel_orig + b"2026-12-30T13:00:20Z [FATAL] crash: FATAL message=simulated crash in gate\n")
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        boot = ev.get("subsystems", {}).get("boot", {})
        tf = ev.get("subsystems", {}).get("telemetry_fatal", {})
        ok = rc == 2 and boot.get("status") == "fail" and tf.get("status") == "fail" and ev.get("summary", {}).get("fail") == 2
        rec.add(
            "fatal_record_fails_boot_and_telemetry_fatal",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; boot fail + telemetry_fatal fail (2 failures) on FATAL record",
            ok,
            {"boot": boot.get("status"), "telemetry_fatal": tf.get("status"), "fail_count": ev.get("summary", {}).get("fail")},
        )
        tel_path.write_bytes(tel_orig)
        make_manifest(repo, full, "p85-a26-full")

        inj_path = full / "logs" / "fatal_injection.log"
        inj_orig = inj_path.read_bytes()
        inj_path.write_text("crash happened but no fatal marker\n", encoding="utf-8")
        make_manifest(repo, full, "p85-a26-full")
        rc, ev = evaluate(repo, full)
        tf = ev.get("subsystems", {}).get("telemetry_fatal", {})
        ok = rc == 2 and tf.get("status") == "fail" and ev.get("summary", {}).get("fail") == 1 and any("fatal_injection.log" in r for r in tf.get("reasons", []))
        rec.add(
            "fatal_injection_missing_marker_fails",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"],
            rc,
            "exit 2; telemetry_fatal fail citing logs/fatal_injection.log",
            ok,
            {"telemetry_fatal": tf.get("status"), "reasons": tf.get("reasons", [])[:2]},
        )
        inj_path.write_bytes(inj_orig)
        make_manifest(repo, full, "p85-a26-full")

        frame_line = [ln for ln in FULL_TELEMETRY.splitlines() if "FRAME_STATS" in ln][0]
        over_line = frame_line.replace("over_budget=0", "over_budget=1").replace("[INFO ]", "[WARN ]")
        tel_over = FULL_TELEMETRY.replace(frame_line, over_line).encode("utf-8")
        tel_path.write_bytes(tel_over)
        make_manifest(repo, full, "p85-a26-full")
        rc_default, ev_default = evaluate(repo, full)
        rc_strict, ev_strict = evaluate(repo, full, "--strict-frames")
        ok = (
            rc_default == 0
            and ev_default.get("overall") == "pass"
            and rc_strict == 2
            and ev_strict.get("overall") == "fail"
            and ev_strict.get("subsystems", {}).get("boot", {}).get("status") == "fail"
            and ev_strict.get("subsystems", {}).get("telemetry_fatal", {}).get("status") == "fail"
        )
        rec.add(
            "strict_frames_flag_fails_on_over_budget",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--strict-frames", "--json"],
            rc_strict,
            "default evaluate exit 0; --strict-frames exit 2 with boot+telemetry_fatal fail",
            ok,
            {
                "default_exit": rc_default,
                "strict_exit": rc_strict,
                "boot": ev_strict.get("subsystems", {}).get("boot", {}).get("status"),
                "telemetry_fatal": ev_strict.get("subsystems", {}).get("telemetry_fatal", {}).get("status"),
            },
        )
        tel_path.write_bytes(tel_orig)
        make_manifest(repo, full, "p85-a26-full")

        # ------------------------------------------------------------------ skeleton profile
        skel = work / "skeleton-run"
        write_run(repo, skel, run_id="p85-a26-skeleton")
        (skel / "logs" / "telemetry.log").write_text(SKELETON_TELEMETRY, encoding="utf-8")
        make_manifest(repo, skel, "p85-a26-skeleton")
        rc_skel, ev_skel = evaluate(repo, skel)
        rc_skel_full, ev_skel_full = evaluate(repo, skel, "--full-startup")
        boot_reasons = " ".join(ev_skel_full.get("subsystems", {}).get("boot", {}).get("reasons", []))
        ok = (
            rc_skel == 0
            and ev_skel.get("overall") == "pass"
            and rc_skel_full == 2
            and ev_skel_full.get("overall") == "fail"
            and ev_skel_full.get("subsystems", {}).get("boot", {}).get("status") == "fail"
            and "package_ready" in boot_reasons
            and "title_ready" in boot_reasons
            and "interactive_ready" in boot_reasons
        )
        rec.add(
            "skeleton_run_full_startup_fails_boot",
            "semantic_failures",
            ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/skeleton-run", "--full-startup", "--json"],
            rc_skel_full,
            "skeleton 3-milestone run passes default; --full-startup exit 2 boot fail (missing package_ready/title_ready/interactive_ready)",
            ok,
            {
                "skeleton_default_exit": rc_skel,
                "full_startup_exit": rc_skel_full,
                "boot_status": ev_skel_full.get("subsystems", {}).get("boot", {}).get("status"),
                "boot_reasons": ev_skel_full.get("subsystems", {}).get("boot", {}).get("reasons", [])[:2],
            },
        )

        # ------------------------------------------------------------------ hardening gap probes
        # These reproduce three false-PASS vectors in the shipped gate scripts that were
        # independently reported by agent-16 (branch agent-16/help-p85). They are recorded
        # as hardening gaps, not counted as documented-contract checks.
        rc_reset, ev_reset = evaluate(repo, full)
        if rc_reset != 0:
            rec.add("hardening_precondition_full_run_pass", "hardening_gaps", ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"], rc_reset, "full synthetic run evaluates PASS before hardening probes", False, {"overall": ev_reset.get("overall")})

        # HARDEN-1: signoff --strict trusts a stale run_record.json after evidence is tampered
        cleanup_path = full / "logs" / "cleanup.log"
        cleanup_orig = cleanup_path.read_bytes()
        with cleanup_path.open("ab") as handle:
            handle.write(b"post-evaluate-tamper\n")
        proc_sv = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver_stale = parse_json(proc_sv.stdout)
        proc_ss = run_cmd([sys.executable, script(repo, "device_run.py"), "signoff", str(full), "--strict"], repo)
        gap1 = proc_sv.returncode == 2 and ver_stale.get("ok") is False and proc_ss.returncode == 0
        hardening_gaps: list[dict[str, Any]] = [
            {
                "id": "HARDEN-1",
                "title": "signoff --strict trusts stale run_record.json and does not re-verify evidence_manifest.json",
                "severity": "high",
                "gap_detected": gap1,
                "observed": {
                    "manifest_verify_exit": proc_sv.returncode,
                    "manifest_verify_ok": ver_stale.get("ok"),
                    "manifest_mismatched": len(ver_stale.get("mismatched", [])),
                    "signoff_strict_exit": proc_ss.returncode,
                    "signoff_stdout_first_line": (proc_ss.stdout.splitlines() or [""])[0],
                },
                "recommended_fix": "In device_run.cmd_signoff, re-verify evidence_manifest.json for the run dir (or re-run evaluate) when --strict and overall==pass; return 2 if manifest verify fails. Add a selftest negative control for post-evaluate tamper.",
                "source": "independently reproduced on 1a767a9; also reported by agent-16 (#p85 2026-12-30T13:48:22Z)",
            }
        ]
        cleanup_path.write_bytes(cleanup_orig)
        make_manifest(repo, full, "p85-a26-full")
        rc_restore, _ev_restore = evaluate(repo, full)
        if rc_restore != 0:
            rec.add("hardening_restore_after_gap1", "hardening_gaps", ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"], rc_restore, "full run restored PASS after HARDEN-1 probe", False, {})

        # HARDEN-2: evidence_manifest.py verify accepts ../ and absolute-path entries
        outside = work / "outside_evidence.txt"
        outside.write_text("outside file content not inside run root\n", encoding="utf-8")
        out_stat = outside.stat()
        out_sha = sha256_file(outside)
        manifest_path = full / "evidence_manifest.json"
        original_manifest_text = manifest_path.read_text(encoding="utf-8")
        mdata = json.loads(original_manifest_text)
        entries = list(mdata.get("files", []))
        entries.append({"path": "../outside_evidence.txt", "bytes": out_stat.st_size, "sha256": out_sha})
        entries.append({"path": str(outside.resolve()), "bytes": out_stat.st_size, "sha256": out_sha})
        mdata["files"] = entries
        manifest_path.write_text(json.dumps(mdata, indent=2) + "\n", encoding="utf-8")
        proc_tv = run_cmd([sys.executable, script(repo, "evidence_manifest.py"), str(full), "--verify", "--json"], repo)
        ver_trav = parse_json(proc_tv.stdout)
        rc_tv, ev_tv = evaluate(repo, full)
        gap2 = (
            proc_tv.returncode == 0
            and ver_trav.get("ok") is True
            and rc_tv == 0
            and ev_tv.get("overall") == "pass"
            and ver_trav.get("checked", 0) > len(entries) - 2
        )
        hardening_gaps.append(
            {
                "id": "HARDEN-2",
                "title": "evidence_manifest.py verify accepts ../ parent and absolute-path manifest entries and hashes files outside the run root",
                "severity": "high",
                "gap_detected": gap2,
                "observed": {
                    "manifest_verify_exit": proc_tv.returncode,
                    "manifest_verify_ok": ver_trav.get("ok"),
                    "checked": ver_trav.get("checked"),
                    "evaluate_exit": rc_tv,
                    "evaluate_overall": ev_tv.get("overall"),
                    "crafted_entry_paths": ["../outside_evidence.txt", "<WORK>/outside_evidence.txt (absolute)"],
                },
                "recommended_fix": "In verify_manifest/build_manifest, reject any entry path that is absolute/anchored, contains a drive/UNC prefix, contains '..' components or backslashes, or whose (root/rel).resolve() is not relative to root.resolve(); append an error and fail closed (ok=false, exit 2). Also reject listed entries that do not map to an actual root-relative scanned file.",
                "source": "independently reproduced on 1a767a9; also reported by agent-16 (#p85 2026-12-30T13:48:22Z)",
            }
        )
        manifest_path.write_text(original_manifest_text, encoding="utf-8")

        # HARDEN-3: capture_magic_status is magic-only; 9-byte truncated PNG accepted
        ui_path = full / "captures" / "ui_2d.png"
        ui_orig = ui_path.read_bytes()
        ui_path.write_bytes(b"\x89PNG\r\n\x1a\n\x00")
        make_manifest(repo, full, "p85-a26-full")
        rc_png, ev_png = evaluate(repo, full)
        ui = ev_png.get("subsystems", {}).get("ui_2d", {})
        gap3 = (
            rc_png == 0
            and ev_png.get("overall") == "pass"
            and ui.get("status") == "pass"
            and ui_path.stat().st_size == 9
        )
        hardening_gaps.append(
            {
                "id": "HARDEN-3",
                "title": "capture_magic_status is magic-only; a 9-byte truncated PNG passes ui_2d/gnm_firstlight/video capture validation",
                "severity": "medium",
                "gap_detected": gap3,
                "observed": {
                    "truncated_png_bytes": 9,
                    "evaluate_exit": rc_png,
                    "evaluate_overall": ev_png.get("overall"),
                    "ui_2d_status": ui.get("status"),
                    "ui_2d_evidence": ui.get("evidence", []),
                },
                "recommended_fix": "Replace magic-only capture_magic_status with structural image validation: PNG signature + IHDR first chunk (13 bytes, width/height>0) + at least one IDAT + IEND with valid chunk bounds/CRC (stdlib zlib.crc32); JPEG SOI+SOF+EOI; MP4 ftyp+box size; EBML header; plus minimum size thresholds. Add truncated/9-byte fixture negatives to selftest.",
                "source": "independently reproduced on 1a767a9; also reported by agent-16 (#p85 2026-12-30T13:48:22Z)",
            }
        )
        ui_path.write_bytes(ui_orig)
        make_manifest(repo, full, "p85-a26-full")
        rc_restore, _ev_restore = evaluate(repo, full)
        if rc_restore != 0:
            rec.add("hardening_restore_after_gap3", "hardening_gaps", ["python", "scripts/ps4/device/device_run.py", "evaluate", "<WORK>/full-run", "--json"], rc_restore, "full run restored PASS after HARDEN-3 probe", False, {})
        open_gaps = [g["id"] for g in hardening_gaps if g["gap_detected"]]

        # ------------------------------------------------------------------ telemetry_check CLI
        tdir = work / "telemetry"
        tdir.mkdir(parents=True, exist_ok=True)
        skel_log = tdir / "skeleton.log"
        full_log = tdir / "full.log"
        budget_log = tdir / "budget.log"
        memory_log = tdir / "memory.log"
        skel_log.write_text(SKELETON_TELEMETRY, encoding="utf-8")
        full_log.write_text(FULL_TELEMETRY, encoding="utf-8")
        budget_log.write_text(BUDGET_TELEMETRY, encoding="utf-8")
        memory_log.write_text(MEMORY_TELEMETRY, encoding="utf-8")

        proc = run_cmd([sys.executable, script(repo, "telemetry_check.py"), str(skel_log), "--json"], repo)
        data = parse_json(proc.stdout)
        ok = proc.returncode == 0 and data.get("ok") is True and data.get("profile") == "skeleton" and len(data.get("milestones", [])) == 3
        rec.add(
            "telemetry_check_skeleton_pass",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/skeleton.log", "--json"],
            proc.returncode,
            "exit 0; ok=true; profile skeleton; 3 milestones",
            ok,
            {"ok": data.get("ok"), "profile": data.get("profile"), "milestones": len(data.get("milestones", []))},
        )

        proc = run_cmd([sys.executable, script(repo, "telemetry_check.py"), str(skel_log), "--full-startup", "--json"], repo)
        data = parse_json(proc.stdout)
        ok = proc.returncode == 2 and data.get("ok") is False and set(data.get("missing_milestones", [])) == {"package_ready", "title_ready", "interactive_ready"}
        rec.add(
            "telemetry_check_skeleton_full_startup_fail",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/skeleton.log", "--full-startup", "--json"],
            proc.returncode,
            "exit 2; ok=false; missing exactly package_ready,title_ready,interactive_ready",
            ok,
            {"ok": data.get("ok"), "missing_milestones": data.get("missing_milestones", [])},
        )

        proc = run_cmd([sys.executable, script(repo, "telemetry_check.py"), str(full_log), "--full-startup", "--json"], repo)
        data = parse_json(proc.stdout)
        ok = (
            proc.returncode == 0
            and data.get("ok") is True
            and data.get("profile") == "full-startup"
            and data.get("missing_milestones") == []
            and data.get("fatal_count") == 0
            and len(data.get("milestones", [])) == 6
        )
        rec.add(
            "telemetry_check_full_startup_pass",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/full.log", "--full-startup", "--json"],
            proc.returncode,
            "exit 0; ok=true; profile full-startup; 6 milestones; fatal_count 0",
            ok,
            {"ok": data.get("ok"), "profile": data.get("profile"), "milestones": len(data.get("milestones", [])), "fatal_count": data.get("fatal_count")},
        )

        proc = run_cmd([sys.executable, script(repo, "telemetry_check.py"), str(budget_log), "--json"], repo)
        data = parse_json(proc.stdout)
        ok = proc.returncode == 2 and data.get("ok") is False and len(data.get("budget_violations", [])) >= 1
        rec.add(
            "telemetry_check_budget_violation",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/budget.log", "--json"],
            proc.returncode,
            "exit 2; ok=false; budget_violations>=1 for platform_ready over budget",
            ok,
            {"ok": data.get("ok"), "budget_violations": data.get("budget_violations", [])[:2]},
        )

        proc = run_cmd([sys.executable, script(repo, "telemetry_check.py"), str(memory_log), "--json"], repo)
        data = parse_json(proc.stdout)
        mem_viol = data.get("memory", {}).get("violations", [])
        ok = proc.returncode == 2 and data.get("ok") is False and len(mem_viol) >= 1
        rec.add(
            "telemetry_check_memory_cap_violation",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/memory.log", "--json"],
            proc.returncode,
            "exit 2; ok=false; memory violations>=1 for 3,000,000,000 byte peak > 2496 MiB cap",
            ok,
            {"ok": data.get("ok"), "violations": mem_viol[:2]},
        )

        proc = run_cmd(
            [sys.executable, script(repo, "telemetry_check.py"), str(memory_log), "--memory-cap-mib", "3000", "--json"], repo
        )
        data = parse_json(proc.stdout)
        ok = proc.returncode == 0 and data.get("ok") is True and data.get("memory", {}).get("total_cap_bytes") == 3000 * 1024 * 1024
        rec.add(
            "telemetry_check_memory_cap_override",
            "telemetry_cli",
            ["python", "scripts/ps4/device/telemetry_check.py", "<WORK>/telemetry/memory.log", "--memory-cap-mib", "3000", "--json"],
            proc.returncode,
            "exit 0 with --memory-cap-mib 3000 override; cap bytes = 3145728000",
            ok,
            {"ok": data.get("ok"), "total_cap_bytes": data.get("memory", {}).get("total_cap_bytes")},
        )

        # ------------------------------------------------------------------ docs signoff table audit
        signoff_doc = (repo / "docs" / "ps4" / "release_signoff.md").read_text(encoding="utf-8")
        gate_rows: list[dict[str, Any]] = []
        in_gate_table = False
        for line in signoff_doc.splitlines():
            if line.startswith("| # | Gate | Status |"):
                in_gate_table = True
                continue
            if in_gate_table:
                if not line.strip().startswith("|"):
                    break
                if set(line.replace("|", "").replace("-", "").strip()) == set():
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < 5 or not cells[0].isdigit():
                    continue
                token = re.search(r"`([a-z0-9_]+)`", cells[1])
                if token:
                    gate_key = token.group(1)
                else:
                    gate_key = re.sub(r"[^a-z0-9]+", "_", cells[1].lower()).strip("_")
                gate_rows.append(
                    {
                        "index": int(cells[0]),
                        "gate": gate_key,
                        "label": cells[1],
                        "status": cells[2].upper(),
                        "evidence_hash_cell": cells[4],
                    }
                )

        gate_ids = [r["gate"] for r in gate_rows]
        ok = len(gate_rows) == 12 and gate_ids == CANONICAL_GATES and [r["index"] for r in gate_rows] == list(range(1, 13))
        rec.add(
            "signoff_table_12_canonical_gates",
            "signoff_table_audit",
            ["parse", "docs/ps4/release_signoff.md"],
            0,
            "12 gate rows in canonical order: " + ",".join(CANONICAL_GATES),
            ok,
            {"row_count": len(gate_rows), "gate_ids": gate_ids},
        )

        status_counts: dict[str, int] = {}
        for row in gate_rows:
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        pass_rows = [r for r in gate_rows if r["status"] == "PASS"]
        pass_rows_with_hash = [r for r in pass_rows if re.search(r"\b[0-9a-f]{64}\b", r["evidence_hash_cell"].lower())]
        # Truth rule: PASS is only acceptable with a 64-hex evidence hash AND real console evidence present.
        truth_ok = len(pass_rows) == 0 or len(pass_rows_with_hash) == len(pass_rows)
        rec.add(
            "signoff_table_pass_rows_require_evidence_hash",
            "signoff_table_audit",
            ["audit", "docs/ps4/release_signoff.md"],
            0,
            "any PASS row carries a 64-hex manifest/run SHA-256 in its evidence column",
            truth_ok,
            {
                "status_counts": status_counts,
                "pass_rows": len(pass_rows),
                "pass_rows_with_sha256": len(pass_rows_with_hash),
            },
        )

        # hardware record table: fields between "## Hardware release sign-off record" and "## Change log"
        record_fields: dict[str, str] = {}
        in_record = False
        for line in signoff_doc.splitlines():
            if line.startswith("## Hardware release sign-off record"):
                in_record = True
                continue
            if in_record and line.startswith("## "):
                break
            if in_record and line.strip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) == 2 and cells[0] not in ("Field", "---") and not set(cells[0]) <= {"-", " "}:
                    record_fields[cells[0]] = cells[1]
        def _is_unfilled(value: str) -> bool:
            if "<" in value and ">" in value:
                return True
            # template enum hint for Startup profile: `skeleton` / `full-startup`
            return "skeleton" in value and "full-startup" in value

        placeholder_fields = [k for k, v in record_fields.items() if _is_unfilled(v)]
        ok = len(record_fields) >= 10 and len(placeholder_fields) == len(record_fields) and len(pass_rows) == 0
        rec.add(
            "signoff_hardware_record_placeholders_consistent",
            "signoff_table_audit",
            ["audit", "docs/ps4/release_signoff.md"],
            0,
            "hardware sign-off record fields remain placeholders while all gates PENDING",
            ok,
            {"record_fields": len(record_fields), "placeholder_fields": len(placeholder_fields), "artifact_sha_field_filled": not any("<" in v for k, v in record_fields.items() if "SHA-256" in k)},
        )

        honest_para = "No physical PS4 hardware run has been executed yet" in signoff_doc
        ok = honest_para and "PENDING" in signoff_doc and len(pass_rows) == 0
        rec.add(
            "signoff_status_paragraph_honest_pending",
            "signoff_table_audit",
            ["audit", "docs/ps4/release_signoff.md"],
            0,
            "status paragraph states no physical PS4 hardware run executed yet; PENDING consistent with 0 PASS rows",
            ok,
            {"no_hardware_run_statement": honest_para, "pass_rows": len(pass_rows)},
        )

        # device_testing.md section 2.4 on-console status table must not claim PASS
        device_doc = (repo / "docs" / "ps4" / "device_testing.md").read_text(encoding="utf-8")
        sec_lines: list[str] = []
        in_24 = False
        for line in device_doc.splitlines():
            if line.startswith("### 2.4"):
                in_24 = True
                continue
            if in_24 and line.startswith("## "):
                break
            if in_24:
                sec_lines.append(line)
        sec_rows = []
        for line in sec_lines:
            if line.strip().startswith("|") and not re.match(r"^\|\s*-+", line.strip()) and "On-console status" not in line:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) >= 3:
                    sec_rows.append({"area": cells[0], "console_status": cells[2]})
        all_pending = bool(sec_rows) and all("PENDING" in r["console_status"] for r in sec_rows) and not any("PASS" in r["console_status"] for r in sec_rows)
        rec.add(
            "device_testing_2_4_console_status_all_pending",
            "signoff_table_audit",
            ["audit", "docs/ps4/device_testing.md#2.4"],
            0,
            "every section 2.4 on-console status cell says PENDING and none claims PASS",
            all_pending,
            {"rows": len(sec_rows), "rows_with_pending": sum(1 for r in sec_rows if "PENDING" in r["console_status"]), "rows_claiming_pass": sum(1 for r in sec_rows if "PASS" in r["console_status"])},
        )

        # ------------------------------------------------------------------ hardware evidence + emitter inventory
        repo_manifests = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("evidence_manifest.json") if ".git" not in p.parts)
        repo_records = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("run_record.json") if ".git" not in p.parts)
        cache_dirs = [Path("C:/dgps4-cache/device-evidence"), Path("C:/dgps4-cache/runs")]
        cache_present = [str(p) for p in cache_dirs if p.exists()]
        real_runs = len(repo_manifests)
        ok = real_runs == 0 and len(repo_records) == 0 and not cache_present
        rec.add(
            "hardware_evidence_inventory_zero_real_runs",
            "truth_inventory",
            ["inventory", "repo/**/evidence_manifest.json", "C:/dgps4-cache/device-evidence"],
            0,
            "0 real console evidence_manifest.json / run_record.json in repo and no cache device-evidence dir",
            ok,
            {"repo_evidence_manifests": repo_manifests[:5], "manifest_count": len(repo_manifests), "run_record_count": len(repo_records), "cache_present": cache_present},
        )

        # static marker emitter matrix for the main tree (packaged ELF vs standalone tools)
        src_root = repo / "src"
        marker_specs = {
            "boot_milestones(MILESTONE name=)": r"MILESTONE name=",
            "boot_milestones(StartupMilestone::)": r"StartupMilestone::",
            "firstlight_pass": r"first-light:\s*RESULT PASS",
            "firstlight_frame": r"first-light:\s*frame %d presented",
            "ui_2d_marker": r"ui_2d:\s*RESULT (PASS|FAIL)|ui_2d:",
            "audio_keys": r"open=true running=true sampleRate=48000 channels=2",
            "video_marker": r"video:\s*RESULT (PASS|FAIL)",
            "pad_marker": r"pad:\s*RESULT (PASS|FAIL)",
            "saves_marker": r"saves?:\s*RESULT (PASS|FAIL)",
            "fatal_message": r"FATAL message=",
            "console_commands_marker": r"console_commands:\s*RESULT",
            "cleanup_marker": r"cleanup:\s*RESULT (PASS|FAIL)",
        }
        emitter_hits: dict[str, list[dict[str, Any]]] = {k: [] for k in marker_specs}
        for path in sorted(src_root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in (".cpp", ".h", ".hpp", ".c"):
                continue
            rel = path.relative_to(repo).as_posix()
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for mname, pattern in marker_specs.items():
                for lineno, line in enumerate(content.splitlines(), start=1):
                    if re.search(pattern, line):
                        if rel.startswith("src/ps4_app/"):
                            binary = "packaged_elf_ps4_entry"
                        elif "firstlight" in rel:
                            binary = "standalone_dg_ps4_firstlight"
                        elif "probe" in rel:
                            binary = "standalone_dg_ps4_probe"
                        elif rel.startswith("src/core/"):
                            binary = "shared_core_linked_into_packaged_elf"
                        else:
                            binary = "other_source"
                        if len(emitter_hits[mname]) < 60:
                            emitter_hits[mname].append({"file": rel, "line": lineno, "binary": binary})

        def emit_count(name: str, allowed_binaries: set[str]) -> int:
            return sum(1 for h in emitter_hits[name] if h["binary"] in allowed_binaries)

        boot_ok = emit_count("boot_milestones(MILESTONE name=)", {"shared_core_linked_into_packaged_elf"}) >= 1 and emit_count(
            "boot_milestones(StartupMilestone::)", {"packaged_elf_ps4_entry"}
        ) >= 4
        rec.add(
            "packaged_entry_emits_boot_milestones",
            "static_emitter_inventory",
            ["scan", "src/ps4_app/*", "src/core/telemetry.cpp"],
            0,
            "packaged entry/core emits MILESTONE records and references process/platform/package/title/interactive/startup milestones",
            boot_ok,
            {
                "milestone_format_hits": emitter_hits["boot_milestones(MILESTONE name=)"],
                "milestone_enum_hits": emitter_hits["boot_milestones(StartupMilestone::)"],
            },
        )

        console_markers = ["ui_2d_marker", "saves_marker", "console_commands_marker", "video_marker", "pad_marker", "cleanup_marker", "audio_keys", "firstlight_pass"]
        packaged_hits = [
            {"marker": m, "hit": h}
            for m in console_markers
            for h in emitter_hits[m]
            if h["binary"] in ("packaged_elf_ps4_entry", "shared_core_linked_into_packaged_elf")
        ]
        standalone_hits = [
            {"marker": m, "hit": h}
            for m in console_markers
            for h in emitter_hits[m]
            if h["binary"].startswith("standalone_")
        ]
        rec.add(
            "packaged_entry_missing_console_gate_markers",
            "static_emitter_inventory",
            ["scan", "src/ps4_app/*", "src/core/*", "src/probe/*", "src/render/ps4/ps4_firstlight_main.cpp"],
            0,
            "main-tree packaged ELF emits 0 of ui_2d/audio/video/pad/saves/console_commands/cleanup/first-light gate markers; markers exist only in standalone probe/firstlight binaries (documented gap)",
            len(packaged_hits) == 0 and len(standalone_hits) >= 4,
            {
                "packaged_elf_marker_hits": len(packaged_hits),
                "standalone_binary_marker_hits": len(standalone_hits),
                "standalone_markers_present": sorted({h["marker"] for h in standalone_hits}),
                "standalone_files": sorted({h["hit"]["file"] for h in standalone_hits}),
                "markers_absent_from_all_src": sorted(m for m in ("ui_2d_marker", "saves_marker", "console_commands_marker") if not emitter_hits[m]),
            },
        )

        # ------------------------------------------------------------------ partner references
        partner_files = {
            "agent-16_negatives": [
                "analysis/release_gate/device_evaluator_negatives_agent16.json",
            ],
            "agent-58_independent_evidence": [
                "analysis/release_gate/device_evaluator_evidence_agent58.json",
                "analysis/release_gate/signoff_12gate_truth_agent58.json",
            ],
        }
        partner_evidence: dict[str, Any] = {}
        for key, candidates in partner_files.items():
            found = next((repo / rel for rel in candidates if (repo / rel).is_file()), None)
            if found is not None:
                rel = found.relative_to(repo).as_posix()
                partner_evidence[key] = {"path": rel, "present": True, "sha256": sha256_file(found)}
            else:
                partner_evidence[key] = {
                    "candidate_paths": candidates,
                    "present_in_agent26_tree": False,
                    "status": "separate helper branch: check reports/helpers/p85-agent-16.md and p85-agent-58.md",
                }
        partner_evidence["agent-16_negatives"]["reported_in_thread"] = {
            "branch": "agent-16/help-p85",
            "reported_file": "analysis/release_gate/device_evaluator_negatives_agent16.json",
            "reported_sha256": "b3f04f708ce35449f6947345066c64d18fc2d5a02eb89020ef09e7126a9aa15c",
            "reported_result": "44/44 synthetic contract checks PASS on main 1a767a9; selftest 90/90; 3 hardening gaps (stale signoff record, manifest path traversal, magic-only capture)",
            "note": "as posted by agent-16 in #p85 2026-12-30T13:48:22Z; file lives on agent-16's helper branch and is not in the agent-26 tree; the three gaps were independently reproduced by this runner (hardening_gaps)",
        }
        partner_evidence["agent-58_independent_evidence"]["status"] = (
            "assigned independent re-run + adversarial cases (malformed/wrong-schema run_record, traversal/duplicate manifest entries, control-file tamper, full-startup+strict-frames); check #p85 / reports/helpers/p85-agent-58.md for its branch sha"
        )

        # ------------------------------------------------------------------ assemble evidence
        failed = [c for c in rec.checks if c["status"] != "PASS"]
        overall_pass_count = status_counts.get("PASS", 0)
        pending_count = status_counts.get("PENDING", 0)
        hardware_verified = real_runs > 0 and overall_pass_count == 12 and len(pass_rows_with_hash) == 12
        if hardware_verified:
            hw_verdict = "PASS"
        elif len(pass_rows) > 0 or not truth_ok:
            hw_verdict = "FAIL_TRUTH_VIOLATION"
        else:
            hw_verdict = "PENDING_NO_CONSOLE_EVIDENCE"
        contract_ok = len(failed) == 0
        gate_clean = contract_ok and hw_verdict in ("PENDING_NO_CONSOLE_EVIDENCE", "PASS") and not open_gaps
        exit_code = 0 if (gate_clean or (args.allow_open_hardening_gaps and contract_ok and hw_verdict == "PENDING_NO_CONSOLE_EVIDENCE")) else 2

        evidence: dict[str, Any] = {
            "schema": SCHEMA,
            "task": "p85",
            "slice": "S3-device-evaluator-12gate-machinery",
            "agent": "agent-26",
            "role": "helper/S3-lead",
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repo_root_note": "all commands run from repo root; <WORK> is a temporary directory removed after run",
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "sys_executable_basename": Path(sys.executable).name,
            },
            "base": {
                "branch": run_cmd(["git", "branch", "--show-current"], repo).stdout.strip(),
                "commit": run_cmd(["git", "rev-parse", "HEAD"], repo).stdout.strip(),
            },
            "file_hashes_sha256": {rel: sha256_file(repo / rel) for rel in DEVICE_FILES if (repo / rel).is_file()},
            "selftest": selftest_summary,
            "checks": rec.checks,
            "summary": {
                "checks_total": len(rec.checks),
                "checks_passed": len(rec.checks) - len(failed),
                "checks_failed": len(failed),
                "failed_ids": [c["id"] for c in failed],
                "groups": sorted({c["group"] for c in rec.checks}),
            },
            "signoff_table_audit": {
                "doc": "docs/ps4/release_signoff.md",
                "gate_rows": gate_rows,
                "status_counts": status_counts,
                "canonical_order_ok": gate_ids == CANONICAL_GATES,
                "pass_rows": len(pass_rows),
                "pass_rows_with_sha256": len(pass_rows_with_hash),
                "hardware_record_fields": len(record_fields),
                "hardware_record_placeholders": len(placeholder_fields),
                "no_hardware_run_statement_present": honest_para,
            },
            "synthetic_evidence_contract": {
                "telemetry_full_milestones": ["process_start", "platform_ready", "package_ready", "title_ready", "interactive_ready", "startup_complete"],
                "telemetry_skeleton_milestones": ["process_start", "platform_ready", "startup_complete"],
                "captures": ["captures/gnm_firstlight.png", "captures/ui_2d.png", "captures/video.png"],
                "fatal_injection_marker": "[FATAL] crash: FATAL message=",
                "note": "synthetic marker text is hand-built from docs/ps4/device_testing.md criteria and never presented as console evidence",
            },
            "static_emitter_inventory": {
                "scope": "src/**/*.{c,cpp,h,hpp} in main tree",
                "hits_by_marker": emitter_hits,
                "packaged_elf_console_marker_hits": len(packaged_hits),
                "standalone_binary_marker_hits": len(standalone_hits),
                "truth_note": "standalone dg_ps4_probe / dg_ps4_firstlight markers are not emitted by the packaged drunken_goddess game ELF; no on-console run exists for any binary",
            },
            "hardware_evidence_inventory": {
                "repo_evidence_manifests": repo_manifests,
                "repo_run_records": repo_records,
                "cache_device_evidence_dirs": cache_present,
                "real_console_runs_found": 0 if real_runs == 0 and not cache_present else real_runs,
            },
            "hardening_gaps": hardening_gaps,
            "partner_evidence": partner_evidence,
            "verdict": {
                "offline_contract_checks_ok": contract_ok,
                "offline_contract_checks": f"{len(rec.checks) - len(failed)}/{len(rec.checks)}",
                "selftest": f"{selftest_summary.get('checks_passed', 0)}/{selftest_summary.get('checks_total', 0)}",
                "hardening_gaps_detected": len(hardening_gaps),
                "hardening_gaps_open": open_gaps,
                "hardening_gaps_status": "OPEN" if open_gaps else "NONE_DETECTED",
                "offline_machinery_verified": contract_ok and not open_gaps,
                "hardware_12_gate_status": hw_verdict,
                "gates_pass": overall_pass_count,
                "gates_pending": pending_count,
                "gates_fail": status_counts.get("FAIL", 0),
                "gate_clean": gate_clean,
                "summary": (
                    f"Offline contract checks {len(rec.checks) - len(failed)}/{len(rec.checks)} PASS, selftest "
                    f"{selftest_summary.get('checks_passed', 0)}/{selftest_summary.get('checks_total', 0)} PASS; "
                    f"hardening gaps OPEN={len(open_gaps)} {open_gaps}; 12-gate hardware signoff "
                    f"{pending_count} PENDING / {overall_pass_count} PASS / 0 FAIL (no physical PS4 console evidence; never signed off offline)."
                    if contract_ok and hw_verdict == "PENDING_NO_CONSOLE_EVIDENCE"
                    else f"GATE INCONSISTENT: contract_failed={len(failed)} open_gaps={open_gaps} hardware_status={hw_verdict}"
                ),
                "release_gate_implication": (
                    "Hardware gates remain PENDING (BLK-HW-01): final release cannot be signed off until a real "
                    "GoldHEN PS4 run produces a verified evidence manifest and all 12 gates PASS. Before signing off "
                    "a PASS run, fix the open gate-script hardening gaps so tampered/truncated evidence cannot pass."
                ),
                "exit_code": exit_code,
                "exit_code_note": "0 only if all contract checks pass, signoff table is truthful, and no hardening gaps are open (or --allow-open-hardening-gaps for a baseline run); 2 otherwise",
            },
        }

        text = json.dumps(evidence, indent=2) + "\n"
        if args.out:
            out_path = Path(args.out)
            if not out_path.is_absolute():
                out_path = repo / out_path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {out_path}")

        print(
            f"SUMMARY checks={evidence['summary']['checks_passed']}/{evidence['summary']['checks_total']} "
            f"selftest={selftest_summary.get('checks_passed', 0)}/{selftest_summary.get('checks_total', 0)} "
            f"hardening_gaps_open={len(open_gaps)}:{','.join(open_gaps) or '-'} "
            f"hardware={hw_verdict} gates_pass={overall_pass_count} gates_pending={pending_count}"
        )
        return evidence["verdict"]["exit_code"]
    finally:
        if args.keep_work:
            print(f"kept work dir: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
