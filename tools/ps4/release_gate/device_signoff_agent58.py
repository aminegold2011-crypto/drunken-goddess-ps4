#!/usr/bin/env python3
"""p85 S3 (agent-58): independent device-evaluator / 12-gate machinery evidence.

Runs the committed offline device helpers (selftest, telemetry_check,
evidence_manifest, device_run) on deterministic synthetic run directories and
asserts the evaluator contract, including tamper negatives and PENDING/gating
semantics. Synthetic runs prove evaluator behaviour only; they are NOT PS4
hardware evidence. All hardware sign-off gates remain PENDING until a real
console run is archived.

Usage:
  python tools/ps4/release_gate/device_signoff_agent58.py \
      [--out analysis/release_gate/device_evaluator_evidence_agent58.json]

Exit codes: 0 all checks passed, 1 any check failed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEVICE_DIR = REPO_ROOT / "scripts" / "ps4" / "device"
SIGNOFF_DOC = REPO_ROOT / "docs" / "ps4" / "release_signoff.md"
DEVICE_TESTING_DOC = REPO_ROOT / "docs" / "ps4" / "device_testing.md"
DEFAULT_OUT = REPO_ROOT / "analysis" / "release_gate" / "device_evaluator_evidence_agent58.json"
DEFAULT_TRUTH_OUT = REPO_ROOT / "analysis" / "release_gate" / "signoff_12gate_truth_agent58.json"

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
]
CANONICAL_GATE_LABELS = CANONICAL_GATES + ["evidence manifest", "workflow evaluation"]

TOOL_FILES = [
    "scripts/ps4/device/device_run.py",
    "scripts/ps4/device/telemetry_check.py",
    "scripts/ps4/device/evidence_manifest.py",
    "scripts/ps4/device/selftest.py",
    "docs/ps4/release_signoff.md",
]

def _make_png(width: int = 2, height: int = 2) -> bytes:
    """Structurally valid 2x2 RGB PNG (CRCs + zlib IDAT) for hardened p36 capture validation."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x40\x60" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


PNG_MAGIC = _make_png()
SYNTHETIC_NOTE = "p85 agent-58 synthetic evaluator check (NOT hardware evidence)"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def telemetry_text(*, full: bool = False, frame_over_budget: int = 0) -> str:
    lines = [
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
    ]
    if full:
        lines += [
            "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61 frames=0 mem_total_bytes=58720256 over_budget=0",
            "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512 frames=0 mem_total_bytes=192937984 over_budget=0",
            "2026-12-29T12:00:00Z [WARN ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.678 min_ms=16.000 p50_ms=16.667 p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=%d budget_ms=16.667"
            % frame_over_budget,
            "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120 mem_total_bytes=176160768 over_budget=0",
            "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120 mem_total_bytes=176160768 over_budget=0",
            "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984",
            "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=executable current_bytes=50331648 peak_bytes=50331648",
        ]
    else:
        lines.append(
            "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0"
        )
    return "\n".join(lines) + "\n"


class Recorder:
    def __init__(self, tmp_root: Path) -> None:
        self.tmp_root = tmp_root
        self.checks: list[dict] = []

    def shown(self, value: object) -> str:
        text = str(value)
        try:
            text = text.replace(str(self.tmp_root), "<tmp>")
        except Exception:
            pass
        return text.replace("\\", "/")

    def run_tool(self, script: str, args: list[object]) -> tuple[int, str, str, str]:
        real_cmd = [sys.executable, str(DEVICE_DIR / script), *[str(a) for a in args]]
        proc = subprocess.run(
            real_cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        shown = "python scripts/ps4/device/" + script + " " + " ".join(self.shown(a) for a in args)
        return proc.returncode, proc.stdout, proc.stderr, shown.strip()

    def check(
        self,
        cid: str,
        category: str,
        passed: bool,
        *,
        expected: object,
        observed: object,
        command: object,
        notes: str = "",
    ) -> None:
        if isinstance(command, (list, tuple)):
            command_text = " && ".join(self.shown(c) for c in command)
        else:
            command_text = self.shown(command)
        self.checks.append(
            {
                "id": cid,
                "category": category,
                "passed": bool(passed),
                "expected": expected,
                "observed": observed,
                "command": command_text,
                "notes": notes,
            }
        )


def parse_json(text: str) -> dict:
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {}
    except (json.JSONDecodeError, ValueError):
        return {}


def make_pass_run(rec: Recorder, name: str, *, full: bool = False, klog: bool = False) -> Path:
    """Create a synthetic, fully passing run directory (NOT hardware evidence)."""
    run_dir = rec.tmp_root / name
    init_args: list[object] = ["init-run", run_dir, "--run-id", name, "--host", "127.0.0.1"]
    if full:
        init_args.append("--full-startup")
    rc, out, err, _ = rec.run_tool("device_run.py", init_args)
    if rc != 0:
        raise RuntimeError(f"init-run failed for {name}: rc={rc} out={out} err={err}")
    logs = run_dir / "logs"
    caps = run_dir / "captures"
    logs.mkdir(parents=True, exist_ok=True)
    caps.mkdir(parents=True, exist_ok=True)
    tel = telemetry_text(full=full, frame_over_budget=0)
    if klog:
        (logs / "klog.log").write_text("klog noise line before launch\n" + tel, encoding="utf-8")
    else:
        (logs / "telemetry.log").write_text(tel, encoding="utf-8")
    (logs / "firstlight.log").write_text(
        "first-light: backend=ps4 1920x1080 frames=2\n"
        "first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)\n"
        "first-light: frame 1 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)\n"
        "first-light: RESULT PASS\n",
        encoding="utf-8",
    )
    (logs / "ui2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8")
    (logs / "audio.log").write_text(
        "2026-12-29T12:00:00Z [INFO ] audio: ps4_audio open=true running=true "
        "sampleRate=48000 channels=2 deviceErrors=0\n",
        encoding="utf-8",
    )
    (logs / "video.log").write_text("video: RESULT PASS 720p\n", encoding="utf-8")
    (logs / "pad.log").write_text("pad: RESULT PASS Cross=Confirm Circle=Cancel\n", encoding="utf-8")
    (logs / "saves.log").write_text("saves: RESULT PASS roundtrip ok\n", encoding="utf-8")
    (logs / "console_commands.log").write_text("console_commands: RESULT PASS\n", encoding="utf-8")
    (logs / "cleanup.log").write_text("cleanup: RESULT PASS\n", encoding="utf-8")
    (logs / "fatal_injection.log").write_text(
        "2026-12-29T12:00:00Z [FATAL] crash: FATAL message=simulated fatal: demo crash path\n",
        encoding="utf-8",
    )
    for name_png in ("gnm_firstlight.png", "ui_2d.png", "video.png"):
        (caps / name_png).write_bytes(PNG_MAGIC)
    return run_dir


def create_manifest(rec: Recorder, run_dir: Path, run_id: str) -> tuple[int, str, str, str]:
    rc, out, err, shown = rec.run_tool(
        "evidence_manifest.py", [run_dir, "--run-id", run_id, "--note", SYNTHETIC_NOTE]
    )
    return rc, out, err, shown


def evaluate(rec: Recorder, run_dir: Path, extra: list[object] | None = None) -> tuple[int, dict, str]:
    args: list[object] = ["evaluate", run_dir, "--json", *(extra or [])]
    rc, out, err, shown = rec.run_tool("device_run.py", args)
    data = parse_json(out)
    if not data:
        data = {"_parse_error": True, "_stderr": rec.shown(err)}
    return rc, data, shown


def run_selftest(rec: Recorder) -> None:
    rc, out, err, shown = rec.run_tool("selftest.py", [])
    match = re.search(r"SELFTEST (\d+)/(\d+) checks passed", out)
    passed_n = int(match.group(1)) if match else 0
    total_n = int(match.group(2)) if match else 0
    failed_lines = [line for line in out.splitlines() if line.startswith("FAIL")]
    rec.check(
        "selftest_full_helper_suite",
        "selftest",
        rc == 0 and total_n >= 90 and passed_n == total_n and not failed_lines,
        expected={"returncode": 0, "passed_equals_total": True, "total_min": 90},
        observed={
            "returncode": rc,
            "passed": passed_n,
            "total": total_n,
            "failed_lines": failed_lines[:10],
            "stderr_tail": rec.shown(err[-300:]),
        },
        command=shown,
        notes="Offline loopback/mock helper selftest; not hardware evidence.",
    )


def run_telemetry_checks(rec: Recorder) -> None:
    root = rec.tmp_root

    def tel_case(name: str, text: str, args: list[object], cid: str, category: str = "telemetry") -> tuple[int, dict, str]:
        path = root / name
        path.write_text(text, encoding="utf-8")
        rc, out, err, shown = rec.run_tool("telemetry_check.py", [path, "--json", *args])
        data = parse_json(out)
        if not data:
            data = {"_parse_error": True, "_stderr": rec.shown(err)}
        return rc, data, shown

    full_clean = telemetry_text(full=True, frame_over_budget=0)
    rc, data, shown = tel_case("tel_full.log", full_clean, ["--full-startup"], "telemetry_full_startup_pass")
    rec.check(
        "telemetry_full_startup_pass",
        "telemetry",
        rc == 0
        and data.get("ok") is True
        and data.get("profile") == "full-startup"
        and data.get("missing_milestones") == []
        and data.get("fatal_count") == 0
        and data.get("memory", {}).get("total_peak_bytes") == 192937984
        and data.get("memory", {}).get("total_cap_bytes") == 2496 * 1024 * 1024,
        expected={"returncode": 0, "ok": True, "profile": "full-startup", "missing": [], "peak": 192937984},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "profile": data.get("profile"),
            "missing_milestones": data.get("missing_milestones"),
            "fatal_count": data.get("fatal_count"),
            "milestones": len(data.get("milestones", [])),
            "total_peak_bytes": data.get("memory", {}).get("total_peak_bytes"),
        },
        command=shown,
    )

    skeleton = telemetry_text(full=False)
    rc, data, shown = tel_case("tel_skeleton.log", skeleton, [], "telemetry_skeleton_pass")
    rec.check(
        "telemetry_skeleton_pass",
        "telemetry",
        rc == 0 and data.get("ok") is True and data.get("profile") == "skeleton" and len(data.get("milestones", [])) == 3,
        expected={"returncode": 0, "ok": True, "profile": "skeleton", "milestones": 3},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "profile": data.get("profile"),
            "milestones": len(data.get("milestones", [])),
        },
        command=shown,
    )

    rc, data, shown = tel_case("tel_skeleton_full_flag.log", skeleton, ["--full-startup"], "telemetry_full_startup_missing_fails")
    rec.check(
        "telemetry_full_startup_missing_fails",
        "telemetry",
        rc == 2
        and data.get("ok") is False
        and set(data.get("missing_milestones", [])) == {"package_ready", "title_ready", "interactive_ready"},
        expected={"returncode": 2, "ok": False, "missing": ["interactive_ready", "package_ready", "title_ready"]},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "missing_milestones": data.get("missing_milestones"),
        },
        command=shown,
    )

    # over_budget=1 is tolerated by default but must fail with --strict-frames.
    tel_over = telemetry_text(full=True, frame_over_budget=1)
    rc_ok, data_ok, shown_ok = tel_case("tel_over_default.log", tel_over, ["--full-startup"], "telemetry_overbudget_default_tolerated")
    rc_strict, data_strict, shown_strict = tel_case(
        "tel_over_strict.log", tel_over, ["--full-startup", "--strict-frames"], "telemetry_strict_frames_fail"
    )
    rec.check(
        "telemetry_overbudget_default_tolerated",
        "telemetry",
        rc_ok == 0
        and data_ok.get("ok") is True
        and data_ok.get("frame_stats", {}).get("max_over_budget") == 1
        and data_ok.get("frame_stats", {}).get("budget_violation") is False,
        expected={"returncode": 0, "ok": True, "max_over_budget": 1, "budget_violation": False},
        observed={
            "returncode": rc_ok,
            "ok": data_ok.get("ok"),
            "frame_stats": data_ok.get("frame_stats"),
        },
        command=shown_ok,
    )
    rec.check(
        "telemetry_strict_frames_fail",
        "telemetry",
        rc_strict == 2
        and data_strict.get("ok") is False
        and data_strict.get("frame_stats", {}).get("budget_violation") is True,
        expected={"returncode": 2, "ok": False, "budget_violation": True},
        observed={
            "returncode": rc_strict,
            "ok": data_strict.get("ok"),
            "frame_stats": data_strict.get("frame_stats"),
            "budget_violations": data_strict.get("budget_violations"),
        },
        command=shown_strict,
    )

    fatal = skeleton + "2026-12-29T12:00:01Z [FATAL] crash: FATAL message=simulated crash\n"
    rc, data, shown = tel_case("tel_fatal.log", fatal, [], "telemetry_fatal_detected")
    rec.check(
        "telemetry_fatal_detected",
        "telemetry",
        rc == 2 and data.get("ok") is False and data.get("fatal_count") == 1,
        expected={"returncode": 2, "ok": False, "fatal_count": 1},
        observed={"returncode": rc, "ok": data.get("ok"), "fatal_count": data.get("fatal_count")},
        command=shown,
    )

    mem_over = skeleton + (
        "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=3000000000 peak_bytes=3000000000\n"
    )
    rc, data, shown = tel_case("tel_mem_over.log", mem_over, [], "telemetry_memory_total_cap_fail")
    rec.check(
        "telemetry_memory_total_cap_fail",
        "telemetry",
        rc == 2 and data.get("ok") is False and len(data.get("memory", {}).get("violations", [])) >= 1,
        expected={"returncode": 2, "ok": False, "memory_violations_min": 1},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "violations": data.get("memory", {}).get("violations"),
        },
        command=shown,
    )
    rc, data, shown = tel_case(
        "tel_mem_over_override.log", mem_over, ["--memory-cap-mib", "3000"], "telemetry_memory_cap_override_pass"
    )
    rec.check(
        "telemetry_memory_cap_override_pass",
        "telemetry",
        rc == 0 and data.get("ok") is True,
        expected={"returncode": 0, "ok": True, "memory_cap_mib": 3000},
        observed={"returncode": rc, "ok": data.get("ok")},
        command=shown,
    )

    mem_cat = skeleton + (
        "2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=textures current_bytes=1100000000 peak_bytes=1100000000\n"
    )
    rc, data, shown = tel_case("tel_mem_cat.log", mem_cat, [], "telemetry_memory_category_cap_fail")
    rec.check(
        "telemetry_memory_category_cap_fail",
        "telemetry",
        rc == 2 and data.get("ok") is False and len(data.get("memory", {}).get("violations", [])) >= 1,
        expected={"returncode": 2, "ok": False, "violation_contains": "textures"},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "violations": data.get("memory", {}).get("violations"),
        },
        command=shown,
    )

    milestone_cap = skeleton.replace(
        "name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "name=platform_ready seq=2 t_ms=500 delta_ms=500 frames=0 mem_total_bytes=56623104 over_budget=0",
    ).replace(
        "name=startup_complete seq=3 t_ms=95 delta_ms=53",
        "name=startup_complete seq=3 t_ms=553 delta_ms=53",
    )
    rc, data, shown = tel_case("tel_milestone_cap.log", milestone_cap, [], "telemetry_milestone_cap_fail")
    rec.check(
        "telemetry_milestone_cap_fail",
        "telemetry",
        rc == 2
        and data.get("ok") is False
        and any("platform_ready" in item for item in data.get("budget_violations", [])),
        expected={"returncode": 2, "ok": False, "budget_violation_contains": "platform_ready"},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "budget_violations": data.get("budget_violations"),
        },
        command=shown,
    )

    multi = (
        "2026-12-29T11:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0\n"
        "2026-12-29T11:00:00Z [FATAL] crash: FATAL message=previous run crash\n"
        + skeleton
    )
    rc, data, shown = tel_case("tel_multi.log", multi, [], "telemetry_last_session_only")
    rec.check(
        "telemetry_last_session_only",
        "telemetry",
        rc == 0 and data.get("ok") is True and data.get("sessions") == 2 and data.get("fatal_count") == 0,
        expected={"returncode": 0, "ok": True, "sessions": 2, "fatal_count": 0},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "sessions": data.get("sessions"),
            "fatal_count": data.get("fatal_count"),
        },
        command=shown,
    )

    rc, data, shown = tel_case(
        "tel_extra_missing.log", skeleton, ["--require-milestone", "custom_phase"], "telemetry_extra_required_milestone_fails"
    )
    rec.check(
        "telemetry_extra_required_milestone_fails",
        "telemetry",
        rc == 2 and data.get("ok") is False and "custom_phase" in data.get("missing_milestones", []),
        expected={"returncode": 2, "ok": False, "missing_contains": "custom_phase"},
        observed={
            "returncode": rc,
            "ok": data.get("ok"),
            "missing_milestones": data.get("missing_milestones"),
        },
        command=shown,
    )


def run_manifest_checks(rec: Recorder) -> None:
    root = rec.tmp_root / "manifest_case"
    root.mkdir(parents=True, exist_ok=True)
    (root / "a.txt").write_text("alpha\n", encoding="utf-8")
    (root / "sub").mkdir(exist_ok=True)
    (root / "sub" / "b.bin").write_bytes(b"bravo\x00\x01")

    # Dry run writes nothing.
    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--dry-run", "--json"])
    rec.check(
        "manifest_dry_run_no_write",
        "manifest",
        rc == 0 and not (root / "evidence_manifest.json").exists(),
        expected={"returncode": 0, "manifest_written": False},
        observed={"returncode": rc, "manifest_exists": (root / "evidence_manifest.json").exists()},
        command=shown,
    )

    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--run-id", "m1", "--note", SYNTHETIC_NOTE, "--json"])
    manifest_path = root / "evidence_manifest.json"
    manifest = parse_json(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    rec.check(
        "manifest_create",
        "manifest",
        rc == 0
        and manifest.get("schema") == "dgps4.evidence.v1"
        and manifest.get("run_id") == "m1"
        and manifest.get("file_count") == 2
        and sorted(item.get("path") for item in manifest.get("files", [])) == ["a.txt", "sub/b.bin"],
        expected={"returncode": 0, "schema": "dgps4.evidence.v1", "file_count": 2, "paths": ["a.txt", "sub/b.bin"]},
        observed={
            "returncode": rc,
            "schema": manifest.get("schema"),
            "file_count": manifest.get("file_count"),
            "paths": sorted(item.get("path") for item in manifest.get("files", [])),
        },
        command=shown,
    )

    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--verify", "--json"])
    data = parse_json(out)
    rec.check(
        "manifest_verify_ok",
        "manifest",
        rc == 0 and data.get("ok") is True and data.get("checked") == 2,
        expected={"returncode": 0, "ok": True, "checked": 2},
        observed={"returncode": rc, "ok": data.get("ok"), "checked": data.get("checked")},
        command=shown,
    )

    original = (root / "a.txt").read_bytes()
    (root / "a.txt").write_bytes(b"tampered\n")
    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--verify", "--json"])
    data = parse_json(out)
    mismatched_paths = [item.get("path") for item in data.get("mismatched", []) if isinstance(item, dict)]
    rec.check(
        "manifest_verify_tamper_mismatch",
        "manifest",
        rc == 2 and data.get("ok") is False and "a.txt" in mismatched_paths,
        expected={"returncode": 2, "ok": False, "mismatched_contains": "a.txt"},
        observed={"returncode": rc, "ok": data.get("ok"), "mismatched": mismatched_paths},
        command=shown,
    )
    (root / "a.txt").write_bytes(original)

    (root / "extra.txt").write_bytes(b"extra\n")
    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--verify", "--json"])
    data = parse_json(out)
    rec.check(
        "manifest_verify_extra_detected",
        "manifest",
        rc == 2 and data.get("ok") is False and "extra.txt" in data.get("extra", []),
        expected={"returncode": 2, "ok": False, "extra_contains": "extra.txt"},
        observed={"returncode": rc, "ok": data.get("ok"), "extra": data.get("extra")},
        command=shown,
    )
    (root / "extra.txt").unlink()

    (root / "sub" / "b.bin").unlink()
    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--verify", "--json"])
    data = parse_json(out)
    rec.check(
        "manifest_verify_missing_detected",
        "manifest",
        rc == 2 and data.get("ok") is False and "sub/b.bin" in data.get("missing", []),
        expected={"returncode": 2, "ok": False, "missing_contains": "sub/b.bin"},
        observed={"returncode": rc, "ok": data.get("ok"), "missing": data.get("missing")},
        command=shown,
    )
    (root / "sub" / "b.bin").write_bytes(b"bravo\x00\x01")

    # Root control files written by device_run must not invalidate the manifest.
    (root / "run_record.json").write_text("{}\n", encoding="utf-8")
    (root / "checklist.md").write_text("# checklist\n", encoding="utf-8")
    (root / "signoff.md").write_text("# signoff\n", encoding="utf-8")
    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [root, "--verify", "--json"])
    data = parse_json(out)
    rec.check(
        "manifest_verify_ignores_root_control_files",
        "manifest",
        rc == 0 and data.get("ok") is True and data.get("checked") == 2,
        expected={"returncode": 0, "ok": True, "checked": 2},
        observed={"returncode": rc, "ok": data.get("ok"), "checked": data.get("checked")},
        command=shown,
    )


def run_device_checks(rec: Recorder) -> None:
    root = rec.tmp_root

    # --- pending run (no evidence) -------------------------------------
    pending = root / "run_pending"
    rc, out, err, shown_init = rec.run_tool(
        "device_run.py", ["init-run", pending, "--run-id", "p85-pending", "--host", "127.0.0.1"]
    )
    record = parse_json((pending / "run_record.json").read_text(encoding="utf-8")) if (pending / "run_record.json").is_file() else {}
    checklist = (pending / "checklist.md").read_text(encoding="utf-8") if (pending / "checklist.md").is_file() else ""
    subsystems = record.get("subsystems", {})
    rec.check(
        "device_init_run_pending_record",
        "device_run",
        rc == 0
        and record.get("schema") == "dgps4.device_run.v1"
        and record.get("overall") == "pending"
        and len(subsystems) == 10
        and all(entry.get("status") == "pending" for entry in subsystems.values())
        and "gnm_firstlight" in checklist
        and "PENDING" in checklist
        and (pending / "captures").is_dir(),
        expected={"returncode": 0, "schema": "dgps4.device_run.v1", "overall": "pending", "subsystems": 10, "all_pending": True},
        observed={
            "returncode": rc,
            "schema": record.get("schema"),
            "overall": record.get("overall"),
            "subsystems": len(subsystems),
            "statuses": sorted({entry.get("status") for entry in subsystems.values()}),
            "checklist_mentions_firstlight": "gnm_firstlight" in checklist,
        },
        command=shown_init,
    )

    rc, data, shown = evaluate(rec, pending)
    rec.check(
        "device_evaluate_empty_pending_exit3",
        "device_run",
        rc == 3
        and data.get("overall") == "pending"
        and data.get("summary", {}).get("pending") == 10
        and data.get("summary", {}).get("fail") == 0
        and data.get("manifest", {}).get("status") == "missing",
        expected={"returncode": 3, "overall": "pending", "pending": 10, "fail": 0, "manifest": "missing"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "manifest_status": data.get("manifest", {}).get("status"),
        },
        command=shown,
    )

    # Signoff is evaluated on the persisted run_record while it is still pending.
    rc, out, err, shown = rec.run_tool("device_run.py", ["signoff", pending, "--strict"])
    rec.check(
        "device_signoff_pending_strict_exit3",
        "device_run",
        rc == 3 and "PENDING" in out and "| `boot` | PENDING |" in out and "**PENDING**" in out,
        expected={"returncode": 3, "stdout_contains": ["**PENDING**", "| `boot` | PENDING |"]},
        observed={"returncode": rc, "stdout_head": rec.shown(out[:400])},
        command=shown,
    )

    rc, out, err, shown = rec.run_tool("device_run.py", ["signoff", pending])
    rec.check(
        "device_signoff_pending_non_strict_exit0",
        "device_run",
        rc == 0 and "PENDING" in out,
        expected={"returncode": 0, "stdout_contains": "PENDING"},
        observed={"returncode": rc, "stdout_has_pending": "PENDING" in out},
        command=shown,
    )

    rc, data, shown = evaluate(rec, pending, ["--require-manifest"])
    rec.check(
        "device_evaluate_require_manifest_missing_fails_exit2",
        "device_run",
        rc == 2 and data.get("overall") == "fail" and data.get("manifest", {}).get("status") == "missing",
        expected={"returncode": 2, "overall": "fail", "manifest": "missing"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "manifest_status": data.get("manifest", {}).get("status"),
        },
        command=shown,
        notes="Persisted run_record becomes overall=fail when --require-manifest is given without a manifest.",
    )

    # --- synthetic fully passing skeleton run --------------------------
    pass_run = make_pass_run(rec, "run_pass_skeleton")
    rc_m, out_m, err_m, shown_m = create_manifest(rec, pass_run, "p85-pass-skeleton")
    rec.check(
        "device_pass_manifest_created",
        "device_run",
        rc_m == 0 and (pass_run / "evidence_manifest.json").is_file(),
        expected={"returncode": 0, "manifest_exists": True},
        observed={"returncode": rc_m, "manifest_exists": (pass_run / "evidence_manifest.json").is_file()},
        command=shown_m,
    )

    rc, data, shown = evaluate(rec, pass_run)
    statuses = {k: v.get("status") for k, v in data.get("subsystems", {}).items()}
    rec.check(
        "device_evaluate_synthetic_pass_exit0",
        "device_run",
        rc == 0
        and data.get("overall") == "pass"
        and data.get("summary", {}).get("pass") == 10
        and data.get("summary", {}).get("fail") == 0
        and data.get("manifest", {}).get("status") == "ok"
        and all(value == "pass" for value in statuses.values()),
        expected={"returncode": 0, "overall": "pass", "pass": 10, "fail": 0, "manifest": "ok"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "manifest_status": data.get("manifest", {}).get("status"),
            "subsystem_statuses": statuses,
        },
        command=shown,
        notes="Synthetic evaluator pass only; NOT PS4 hardware evidence.",
    )

    signoff_path = pass_run / "signoff.md"
    rc, out, err, shown = rec.run_tool("device_run.py", ["signoff", pass_run, "--out", signoff_path, "--strict"])
    sign_text = signoff_path.read_text(encoding="utf-8") if signoff_path.is_file() else ""
    rec.check(
        "device_signoff_synthetic_pass_strict_exit0",
        "device_run",
        rc == 0
        and "**PASS**" in sign_text
        and "| `boot` | PASS |" in sign_text
        and "| Evidence manifest | OK |" in sign_text,
        expected={"returncode": 0, "contains": ["**PASS**", "| `boot` | PASS |", "| Evidence manifest | OK |"]},
        observed={"returncode": rc, "signoff_bytes": len(sign_text), "has_pass": "**PASS**" in sign_text},
        command=shown,
    )

    rc, out, err, shown = rec.run_tool("evidence_manifest.py", [pass_run, "--verify", "--json"])
    data = parse_json(out)
    rec.check(
        "device_manifest_verify_after_evaluate_signoff",
        "device_run",
        rc == 0 and data.get("ok") is True and data.get("checked", 0) >= 12,
        expected={"returncode": 0, "ok": True, "checked_min": 12},
        observed={"returncode": rc, "ok": data.get("ok"), "checked": data.get("checked")},
        command=shown,
        notes="run_record.json/checklist.md/signoff.md are excluded control files at run root.",
    )

    # --- full-startup profile: skeleton telemetry must fail boot -------
    rc, data, shown = evaluate(rec, pass_run, ["--full-startup"])
    boot = data.get("subsystems", {}).get("boot", {})
    boot_reasons = " | ".join(boot.get("reasons", []))
    rec.check(
        "device_full_startup_profile_skeleton_fails_boot",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and data.get("summary", {}).get("fail") == 1
        and data.get("summary", {}).get("pass") == 9
        and boot.get("status") == "fail"
        and "package_ready" in boot_reasons
        and "title_ready" in boot_reasons
        and "interactive_ready" in boot_reasons,
        expected={"returncode": 2, "overall": "fail", "fail": 1, "pass": 9, "boot": "fail"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "boot_status": boot.get("status"),
            "boot_reasons": boot.get("reasons"),
        },
        command=shown,
        notes="run_record.json is rewritten as overall=fail after this evaluation.",
    )

    # --- synthetic fully passing full-startup run -----------------------
    full_run = make_pass_run(rec, "run_pass_full", full=True)
    rc_m, out_m, err_m, shown_m = create_manifest(rec, full_run, "p85-pass-full")
    rc, data, shown = evaluate(
        rec, full_run, ["--full-startup", "--strict-frames", "--require-manifest"]
    )
    statuses = {k: v.get("status") for k, v in data.get("subsystems", {}).items()}
    rec.check(
        "device_full_startup_synthetic_pass_strict_exit0",
        "device_run",
        rc_m == 0
        and rc == 0
        and data.get("overall") == "pass"
        and data.get("full_startup") is True
        and data.get("summary", {}).get("pass") == 10
        and data.get("manifest", {}).get("status") == "ok"
        and all(value == "pass" for value in statuses.values()),
        expected={"returncode": 0, "overall": "pass", "pass": 10, "full_startup": True},
        observed={
            "returncode": rc,
            "manifest_create_rc": rc_m,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "full_startup": data.get("full_startup"),
            "run_record_keys": sorted(data.keys()),
            "subsystem_statuses": statuses,
        },
        command=[shown_m, shown],
        notes=(
            "Synthetic full-startup profile evaluator pass only; NOT PS4 hardware evidence. "
            "CLI evaluate invoked with --full-startup --strict-frames --require-manifest; run_record.json persists "
            "full_startup but not the strict_frames/require_manifest flags (cmd_evaluate record keys observed above)."
        ),
    )

    # --- klog.log fallback instead of telemetry.log ----------------------
    klog_run = make_pass_run(rec, "run_pass_klog", klog=True)
    rc_m, out_m, err_m, shown_m = create_manifest(rec, klog_run, "p85-pass-klog")
    rc, data, shown = evaluate(rec, klog_run, ["--require-manifest"])
    rec.check(
        "device_klog_fallback_telemetry_file",
        "device_run",
        rc_m == 0
        and rc == 0
        and data.get("overall") == "pass"
        and data.get("telemetry_file") == "logs/klog.log"
        and data.get("subsystems", {}).get("boot", {}).get("status") == "pass",
        expected={"returncode": 0, "overall": "pass", "telemetry_file": "logs/klog.log"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "telemetry_file": data.get("telemetry_file"),
            "boot_status": data.get("subsystems", {}).get("boot", {}).get("status"),
        },
        command=[shown_m, shown],
    )

    # --- fatal injection log content check -------------------------------
    bad_fatal_run = make_pass_run(rec, "run_bad_fatal_injection")
    (bad_fatal_run / "logs" / "fatal_injection.log").write_text("no fatal marker in this file\n", encoding="utf-8")
    create_manifest(rec, bad_fatal_run, "p85-bad-fatal-injection")
    rc, data, shown = evaluate(rec, bad_fatal_run)
    tf = data.get("subsystems", {}).get("telemetry_fatal", {})
    rec.check(
        "device_bad_fatal_injection_marker_fails_telemetry_fatal",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and tf.get("status") == "fail"
        and any("fatal_injection.log" in reason for reason in tf.get("reasons", [])),
        expected={"returncode": 2, "overall": "fail", "telemetry_fatal": "fail"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "telemetry_fatal_status": tf.get("status"),
            "telemetry_fatal_reasons": tf.get("reasons"),
        },
        command=shown,
    )

    # --- FATAL record in telemetry.log fails boot + telemetry_fatal -------
    fatal_run = make_pass_run(rec, "run_fatal_telemetry")
    with (fatal_run / "logs" / "telemetry.log").open("a", encoding="utf-8") as handle:
        handle.write("2026-12-29T12:00:01Z [FATAL] crash: FATAL message=simulated crash\n")
    create_manifest(rec, fatal_run, "p85-fatal-telemetry")
    rc, data, shown = evaluate(rec, fatal_run)
    boot = data.get("subsystems", {}).get("boot", {})
    tf = data.get("subsystems", {}).get("telemetry_fatal", {})
    rec.check(
        "device_fatal_in_telemetry_fails_boot_and_fatal",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and boot.get("status") == "fail"
        and any("FATAL" in reason for reason in boot.get("reasons", []))
        and tf.get("status") == "fail",
        expected={"returncode": 2, "overall": "fail", "boot": "fail", "telemetry_fatal": "fail"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "boot_status": boot.get("status"),
            "boot_reasons": boot.get("reasons"),
            "telemetry_fatal_status": tf.get("status"),
        },
        command=shown,
    )

    # --- audio format / deviceErrors failure ------------------------------
    audio_run = make_pass_run(rec, "run_bad_audio")
    (audio_run / "logs" / "audio.log").write_text(
        "audio: open=true running=true sampleRate=44100 channels=1 deviceErrors=3\n", encoding="utf-8"
    )
    create_manifest(rec, audio_run, "p85-bad-audio")
    rc, data, shown = evaluate(rec, audio_run)
    audio = data.get("subsystems", {}).get("audio", {})
    rec.check(
        "device_bad_audio_fails_audio_only",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and audio.get("status") == "fail"
        and data.get("summary", {}).get("fail") == 1
        and data.get("subsystems", {}).get("boot", {}).get("status") == "pass",
        expected={"returncode": 2, "audio": "fail", "fail_count": 1, "boot": "pass"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "audio_status": audio.get("status"),
            "audio_reasons": audio.get("reasons"),
        },
        command=shown,
    )

    # --- wrong marker namespaces must never produce false PASS -----------
    # (a) with captures present: triggered but required marker missing -> FAIL.
    ns_run = make_pass_run(rec, "run_wrong_marker_namespaces")
    (ns_run / "logs" / "video.log").write_text("video-smoke: RESULT PASS 720p\n", encoding="utf-8")
    (ns_run / "logs" / "ui2d.log").write_text("ui2d: RESULT PASS\n", encoding="utf-8")
    create_manifest(rec, ns_run, "p85-wrong-namespaces")
    rc, data, shown = evaluate(rec, ns_run)
    vid = data.get("subsystems", {}).get("video", {})
    ui = data.get("subsystems", {}).get("ui_2d", {})
    rec.check(
        "device_wrong_marker_namespaces_with_captures_fail_not_pass",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and vid.get("status") == "fail"
        and ui.get("status") == "fail"
        and data.get("summary", {}).get("pass") == 8
        and data.get("summary", {}).get("fail") == 2
        and any("missing required marker" in reason for reason in vid.get("reasons", []))
        and any("missing required marker" in reason for reason in ui.get("reasons", [])),
        expected={"returncode": 2, "overall": "fail", "video": "fail", "ui_2d": "fail", "pass": 8, "fail": 2},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "video_status": vid.get("status"),
            "video_reasons": vid.get("reasons"),
            "ui_2d_status": ui.get("status"),
            "ui_2d_reasons": ui.get("reasons"),
        },
        command=shown,
        notes="Proves 'video-smoke:' / 'ui2d:' markers from older probes do not satisfy the canonical gates.",
    )

    # (b) without captures: not even triggered -> PENDING, never PASS.
    ns_pending_run = make_pass_run(rec, "run_wrong_marker_namespaces_nocap")
    (ns_pending_run / "logs" / "video.log").write_text("video-smoke: RESULT PASS 720p\n", encoding="utf-8")
    (ns_pending_run / "logs" / "ui2d.log").write_text("ui2d: RESULT PASS\n", encoding="utf-8")
    (ns_pending_run / "captures" / "video.png").unlink()
    (ns_pending_run / "captures" / "ui_2d.png").unlink()
    create_manifest(rec, ns_pending_run, "p85-wrong-namespaces-nocap")
    rc, data, shown = evaluate(rec, ns_pending_run)
    vid = data.get("subsystems", {}).get("video", {})
    ui = data.get("subsystems", {}).get("ui_2d", {})
    rec.check(
        "device_wrong_marker_namespaces_without_captures_pending",
        "device_run",
        rc == 3
        and data.get("overall") == "pending"
        and vid.get("status") == "pending"
        and ui.get("status") == "pending"
        and data.get("summary", {}).get("pass") == 8
        and data.get("summary", {}).get("pending") == 2
        and data.get("summary", {}).get("fail") == 0,
        expected={"returncode": 3, "overall": "pending", "video": "pending", "ui_2d": "pending", "pass": 8, "pending": 2},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "summary": data.get("summary"),
            "video_status": vid.get("status"),
            "ui_2d_status": ui.get("status"),
        },
        command=shown,
    )

    # --- tamper negative: modify a manifested file ------------------------
    tamper_run = make_pass_run(rec, "run_tamper")
    create_manifest(rec, tamper_run, "p85-tamper")
    rc_pass, data_pass, _shown = evaluate(rec, tamper_run)
    with (tamper_run / "logs" / "pad.log").open("a", encoding="utf-8") as handle:
        handle.write("tampered line\n")
    rc, data, shown = evaluate(rec, tamper_run)
    manifest = data.get("manifest", {})
    rec.check(
        "device_tamper_manifest_mismatch_fails_exit2",
        "device_run",
        rc_pass == 0
        and data_pass.get("overall") == "pass"
        and rc == 2
        and data.get("overall") == "fail"
        and manifest.get("status") == "failed"
        and manifest.get("mismatched", 0) >= 1
        and any("logs/pad.log" in reason for reason in manifest.get("reasons", [])),
        expected={"returncode": 2, "overall": "fail", "manifest": "failed", "mismatched_min": 1},
        observed={
            "pre_tamper_rc": rc_pass,
            "returncode": rc,
            "overall": data.get("overall"),
            "manifest": {
                "status": manifest.get("status"),
                "mismatched": manifest.get("mismatched"),
                "reasons": manifest.get("reasons"),
            },
        },
        command=shown,
    )
    rc_s, out_s, err_s, shown_s = rec.run_tool("device_run.py", ["signoff", tamper_run, "--strict"])
    rec.check(
        "device_tamper_signoff_strict_exit2",
        "device_run",
        rc_s == 2 and "FAIL" in out_s and "**FAIL**" in out_s,
        expected={"returncode": 2, "stdout_contains": "**FAIL**"},
        observed={"returncode": rc_s, "stdout_has_fail": "**FAIL**" in out_s},
        command=shown_s,
    )

    # --- manifest extra file negative ------------------------------------
    extra_run = make_pass_run(rec, "run_extra")
    create_manifest(rec, extra_run, "p85-extra")
    evaluate(rec, extra_run)
    (extra_run / "logs" / "extra_evidence.txt").write_text("unmanifested\n", encoding="utf-8")
    rc, data, shown = evaluate(rec, extra_run)
    manifest = data.get("manifest", {})
    rec.check(
        "device_extra_file_fails_manifest_exit2",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and manifest.get("status") == "failed"
        and manifest.get("extra", 0) >= 1
        and any("extra_evidence.txt" in reason for reason in manifest.get("reasons", [])),
        expected={"returncode": 2, "overall": "fail", "manifest": "failed", "extra_min": 1},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "manifest": {
                "status": manifest.get("status"),
                "extra": manifest.get("extra"),
                "reasons": manifest.get("reasons"),
            },
        },
        command=shown,
    )

    # --- manifest missing file negative ----------------------------------
    missing_run = make_pass_run(rec, "run_missing")
    create_manifest(rec, missing_run, "p85-missing")
    evaluate(rec, missing_run)
    (missing_run / "logs" / "cleanup.log").unlink()
    rc, data, shown = evaluate(rec, missing_run)
    manifest = data.get("manifest", {})
    rec.check(
        "device_missing_file_fails_manifest_exit2",
        "device_run",
        rc == 2
        and data.get("overall") == "fail"
        and manifest.get("status") == "failed"
        and manifest.get("missing", 0) >= 1
        and data.get("subsystems", {}).get("cleanup", {}).get("status") == "pending",
        expected={"returncode": 2, "overall": "fail", "manifest": "failed", "missing_min": 1, "cleanup": "pending"},
        observed={
            "returncode": rc,
            "overall": data.get("overall"),
            "manifest": {
                "status": manifest.get("status"),
                "missing": manifest.get("missing"),
                "reasons": manifest.get("reasons"),
            },
            "cleanup_status": data.get("subsystems", {}).get("cleanup", {}).get("status"),
        },
        command=shown,
    )

    # --- unmanifested complete run stays PENDING (truthfulness) -----------
    nomanifest_run = make_pass_run(rec, "run_no_manifest")
    rc, data, shown = evaluate(rec, nomanifest_run)
    record1 = {
        "returncode": rc,
        "overall": data.get("overall"),
        "summary": data.get("summary"),
        "manifest_status": data.get("manifest", {}).get("status"),
    }
    rc_req, data_req, shown_req = evaluate(rec, nomanifest_run, ["--require-manifest"])
    rec.check(
        "device_unmanifested_complete_run_pending_then_require_manifest_fails",
        "device_run",
        rc == 3
        and data.get("overall") == "pending"
        and data.get("summary", {}).get("pass") == 10
        and data.get("manifest", {}).get("status") == "missing"
        and rc_req == 2
        and data_req.get("overall") == "fail",
        expected={"evaluate_rc": 3, "overall": "pending", "pass": 10, "manifest": "missing", "require_manifest_rc": 2},
        observed={
            "evaluate": record1,
            "require_manifest": {
                "returncode": rc_req,
                "overall": data_req.get("overall"),
                "manifest_status": data_req.get("manifest", {}).get("status"),
            },
        },
        command=[shown, shown_req],
        notes="Unhashed evidence cannot produce a PASS: manifest missing keeps overall PENDING.",
    )


def _git_output(args: list[str]) -> str:
    try:
        proc = subprocess.run(
            args,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        return proc.stdout if proc.returncode == 0 else ""
    except Exception:
        return ""


def _git_tracked_files() -> list[str]:
    return _git_output(["git", "ls-files"]).splitlines()


def _walk_evidence_files() -> list[str]:
    hits: list[str] = []
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "third_party", "__pycache__", ".pytest_cache", "build")]
        for name in files:
            if name in ("evidence_manifest.json", "run_record.json"):
                try:
                    rel = (Path(root) / name).relative_to(REPO_ROOT)
                except ValueError:
                    continue
                hits.append(rel.as_posix())
    return sorted(hits)


def audit_signoff_truth(rec: Recorder) -> tuple[dict, dict, list[dict]]:
    """Parse release_signoff.md, audit stale wave-4 status text, inventory console evidence."""
    text = SIGNOFF_DOC.read_text(encoding="utf-8")
    normalized = re.sub(r"\s+", " ", text)
    dt_text = DEVICE_TESTING_DOC.read_text(encoding="utf-8") if DEVICE_TESTING_DOC.is_file() else ""
    dev_text = (DEVICE_DIR / "device_run.py").read_text(encoding="utf-8")

    match = re.search(r"SUBSYSTEM_ORDER\s*=\s*\[(.*?)\]", dev_text, re.S)
    subsystem_order = re.findall(r'"([^"]+)"', match.group(1)) if match else []

    rows: list[dict] = []
    for line in text.splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not cells[0].isdigit():
            continue
        rows.append(
            {
                "number": int(cells[0]),
                "gate": cells[1],
                "status": cells[2],
                "required_evidence": cells[3],
                "verified_run_manifest_sha256": cells[4],
            }
        )

    statuses = [row["status"] for row in rows]
    pass_count = statuses.count("PASS")
    pending_count = statuses.count("PENDING")
    fail_count = statuses.count("FAIL")
    numbers = [row["number"] for row in rows]

    alignment: list[bool] = []
    for idx, row in enumerate(rows):
        if idx >= len(CANONICAL_GATE_LABELS):
            alignment.append(False)
            continue
        label = CANONICAL_GATE_LABELS[idx]
        gate_text = row["gate"]
        if idx < 10:
            alignment.append(f"(`{label}`)" in gate_text)
        else:
            alignment.append(label in gate_text.lower())
    required_non_empty = all(bool(row["required_evidence"]) for row in rows)
    verified_all_dash = all(row["verified_run_manifest_sha256"] in ("-", "—", "") for row in rows)

    rec.check(
        "signoff_table_12_canonical_gates_all_pending_no_false_pass",
        "signoff_truth",
        numbers == list(range(1, 13))
        and pass_count == 0
        and fail_count == 0
        and pending_count == 12
        and all(alignment)
        and subsystem_order == CANONICAL_GATES
        and required_non_empty
        and verified_all_dash,
        expected={
            "gate_numbers": list(range(1, 13)),
            "PASS": 0,
            "FAIL": 0,
            "PENDING": 12,
            "gates_aligned_to_device_run_subsystems_1_10": True,
            "verified_sha_column_dash_for_all": True,
        },
        observed={
            "gate_numbers": numbers,
            "PASS": pass_count,
            "FAIL": fail_count,
            "PENDING": pending_count,
            "alignment": alignment,
            "device_run_subsystem_order": subsystem_order,
            "required_evidence_all_present": required_non_empty,
            "verified_sha_column_all_dash": verified_all_dash,
        },
        command="parse docs/ps4/release_signoff.md gate table + device_run.py SUBSYSTEM_ORDER",
        notes="No physical PS4 console evidence exists; any PASS row or filled run hash would need verification.",
    )

    record_rows: list[dict] = []
    in_record = False
    for line in text.splitlines():
        if line.startswith("## Hardware release sign-off record"):
            in_record = True
            continue
        if in_record and line.startswith("## "):
            break
        if in_record and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0] not in ("Field",) and not set(cells[0]) <= set("-: "):
                record_rows.append({"field": cells[0], "value": cells[1]})
    hex64 = re.compile(r"\b[0-9a-fA-F]{64}\b")

    def placeholder_ok(value: str) -> bool:
        v = value.strip()
        if "<" in v and ">" in v:
            return True
        return v == "`skeleton` / `full-startup`"

    record_all_placeholders = len(record_rows) == 12 and all(placeholder_ok(row["value"]) for row in record_rows)
    record_no_real_hashes = all(not hex64.search(row["value"]) for row in record_rows)
    rec.check(
        "signoff_record_section_unfilled_placeholders",
        "signoff_truth",
        record_all_placeholders and record_no_real_hashes,
        expected={"fields": 12, "all_placeholder_values": True, "real_sha256_values": 0},
        observed={
            "fields": len(record_rows),
            "all_placeholder_values": record_all_placeholders,
            "real_sha256_values": record_no_real_hashes is False,
            "record": record_rows,
        },
        command="parse docs/ps4/release_signoff.md hardware sign-off record section",
        notes="All 12 sign-off record fields must remain unfilled until a real console run exists.",
    )

    statements = {
        "no_physical_ps4_hardware_run_statement": "No physical PS4 hardware run has been executed yet." in normalized,
        "pending_is_not_a_pass": "PENDING is not a pass." in normalized,
        "do_not_sign_off_on_offline_selftests": "Do not sign off a release on offline selftests alone." in normalized,
        "tampered_missing_extra_fails_exit2": "A tampered, missing or extra evidence file makes evaluation fail (exit `2`)." in normalized,
    }
    rec.check(
        "signoff_required_truth_statements_present",
        "signoff_truth",
        all(statements.values()),
        expected={key: True for key in statements},
        observed=statements,
        command="search normalized docs/ps4/release_signoff.md sign-off rules",
        notes="The sign-off doc must keep its explicit PENDING-is-not-PASS and offline-is-not-sign-off rules.",
    )

    tracked = _git_tracked_files()
    normalized_tracked = [p.replace("\\", "/") for p in tracked]
    tracked_manifests = [p for p in normalized_tracked if p.endswith("/evidence_manifest.json")]
    tracked_run_records = [p for p in normalized_tracked if p.endswith("/run_record.json")]
    tracked_runs_dirs = [p for p in normalized_tracked if "/runs/" in p]
    fs_evidence_files = _walk_evidence_files()
    tracked_set = set(normalized_tracked)
    untracked_fs_hits = [p for p in fs_evidence_files if p not in tracked_set]
    rec.check(
        "signoff_zero_real_console_evidence_inventory",
        "signoff_truth",
        not tracked_manifests
        and not tracked_run_records
        and not tracked_runs_dirs
        and not fs_evidence_files,
        expected={
            "tracked_evidence_manifest_json": 0,
            "tracked_run_record_json": 0,
            "tracked_runs_dir_files": 0,
            "filesystem_evidence_files": 0,
        },
        observed={
            "tracked_evidence_manifest_json": tracked_manifests,
            "tracked_run_record_json": tracked_run_records,
            "tracked_runs_dir_files": tracked_runs_dirs,
            "filesystem_evidence_files": fs_evidence_files,
            "untracked_filesystem_hits": untracked_fs_hits,
        },
        command="git ls-files + filesystem scan for evidence_manifest.json / run_record.json",
        notes="No real console evidence archive exists anywhere in the repo tree.",
    )

    # Stale wave-1..4 status wording audit (observational; for p29/p31/p33 doc reconciliation).
    stale_findings: list[dict] = []
    markers: list[tuple[str, str, object, str]] = [
        (
            "wave4_baseline_header",
            "docs/ps4/device_testing.md",
            lambda low, raw: "c12 workflow baseline" in raw or "hardened by `q06`" in raw,
            "Update status header for wave-5 p29/p31 device marker/signoff work (keep offline-only caveat until console run).",
        ),
        (
            "clean_room_wording",
            "*",
            lambda low, raw: "clean-room" in low,
            "Replace obsolete clean-room wording with wave-5 real reverse-engineered port wording.",
        ),
        (
            "runtime_skeleton_main_cpp",
            "*",
            lambda low, raw: "runtime skeleton" in low or "src/main.cpp" in low,
            "Update after p28 wires the real runtime into the PS4 entry (replace service-shell skeleton references).",
        ),
        (
            "psbc_pending",
            "*",
            lambda low, raw: "psbc" in low and ("pending" in low or "not generated" in low or "no `opengnm-psbc` build yet" in low),
            "Reconcile with p21/p29 PSBC .sb build status once shaders are produced/merged.",
        ),
        (
            "device_harness_pending_wiring",
            "docs/ps4/device_testing.md",
            lambda low, raw: any(
                token in low
                for token in (
                    "not yet wired",
                    "pending wiring",
                    "wiring pending",
                    "root cmake wiring pending",
                    "wire into ps4 elf",
                    "device ui harness/wiring",
                    "integration pending",
                )
            ),
            "Reconcile section 2.4 table with wave-5 p22/p26/p27/p28/p29 wiring evidence.",
        ),
        (
            "host_only_fatal_demo",
            "*",
            lambda low, raw: "dg_telemetry_demo --fatal" in low,
            "Wave-5 p82/p29 note: fatal injection must use the PS4 ELF path, not the host-only telemetry demo.",
        ),
        (
            "three_milestone_skeleton",
            "*",
            lambda low, raw: "emits 3 milestones" in low or "skeleton: `process_start`" in low,
            "Reconcile with full-startup six-milestone runtime telemetry once p28/p29 emit them.",
        ),
    ]
    for rel_path in ("docs/ps4/device_testing.md", "docs/ps4/release_signoff.md"):
        path = REPO_ROOT / rel_path
        if not path.is_file():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            low = line.lower()
            for marker_id, target, predicate, wave5_note in markers:
                if target not in ("*", rel_path):
                    continue
                if predicate(low, line):
                    stale_findings.append(
                        {
                            "marker": marker_id,
                            "file": rel_path,
                            "line": line_no,
                            "excerpt": line.strip()[:220],
                            "wave5_note": wave5_note,
                        }
                    )

    tracked_marker_files = [
        "analysis/ps4/device_markers.json",
        "docs/ps4/device_markers_wave5.md",
        "scripts/ps4/device/device_markers.py",
    ]
    marker_presence = {rel: (REPO_ROOT / rel).is_file() for rel in tracked_marker_files}

    verdict = {
        "truthful_pending": bool(
            numbers == list(range(1, 13))
            and pass_count == 0
            and fail_count == 0
            and pending_count == 12
            and record_all_placeholders
            and all(statements.values())
            and not fs_evidence_files
        ),
        "release_signoff_allowed": False,
        "hardware_gates_pass": pass_count,
        "hardware_gates_pending": pending_count,
        "hardware_gates_fail": fail_count,
        "real_console_evidence_found": bool(fs_evidence_files or tracked_manifests or tracked_run_records),
        "summary": "ALL 12 HARDWARE GATES PENDING - no physical PS4 console evidence; table, record placeholders and statements are truthful; offline evaluator checks only",
    }

    audit = {
        "schema": "dgps4.p85.signoff_12gate_truth.v1",
        "agent": "agent-58",
        "task": "p85",
        "slice": "S3 12-gate signoff table truth audit (assigned by agent-26)",
        "evidence_class": "static doc/table audit + evidence inventory (NOT PS4 hardware evidence)",
        "verdict": verdict,
        "source_docs_sha256": {
            rel: (sha256_file(REPO_ROOT / rel) if (REPO_ROOT / rel).is_file() else "MISSING")
            for rel in (
                "docs/ps4/release_signoff.md",
                "docs/ps4/device_testing.md",
                "scripts/ps4/device/device_run.py",
            )
        },
        "gate_table": rows,
        "gate_table_alignment": {
            "device_run_subsystem_order": subsystem_order,
            "canonical_gate_labels": CANONICAL_GATE_LABELS,
            "per_gate_alignment": alignment,
            "all_12_canonical": len(rows) == 12 and all(alignment),
            "subsystems_1_10_match_device_run_order": subsystem_order == CANONICAL_GATES,
        },
        "hardware_signoff_record": {
            "field_count": len(record_rows),
            "all_placeholder_values": record_all_placeholders,
            "no_real_sha256_values": record_no_real_hashes,
            "fields": record_rows,
        },
        "required_statements": statements,
        "evidence_inventory": {
            "tracked_evidence_manifest_json": tracked_manifests,
            "tracked_run_record_json": tracked_run_records,
            "tracked_runs_dir_files": tracked_runs_dirs,
            "filesystem_evidence_files": fs_evidence_files,
            "note": "No console run evidence; synthetic temp-dir runs from the evaluator evidence are not counted as console evidence.",
        },
        "stale_doc_audit": {
            "stale_finding_count": len(stale_findings),
            "findings": stale_findings,
            "wave5_marker_contract_files_present_on_this_tree": marker_presence,
            "note": (
                "docs/ps4/device_testing.md and docs/ps4/release_signoff.md are wave-4 (q06/s15) status text on main "
                "1a767a9; the PENDING/hardware caveats remain accurate, but clean-room/skeleton/PSBC/wiring wording "
                "must be reconciled by p29/p31/p33 after wave-5 merges. No console evidence exists yet."
            ),
        },
    }
    truth_checks = [c for c in rec.checks if c["category"] == "signoff_truth"]
    audit["checks"] = truth_checks
    audit["checks_summary"] = {
        "total": len(truth_checks),
        "passed": sum(1 for c in truth_checks if c["passed"]),
        "failed": [c["id"] for c in truth_checks if not c["passed"]],
    }
    hardware_summary = {
        "gate_rows_parsed": len(rows),
        "gates_pass": pass_count,
        "gates_fail": fail_count,
        "gates_pending": pending_count,
        "no_hardware_statement_present": bool(statements["no_physical_ps4_hardware_run_statement"]),
        "tracked_evidence_manifest_json": tracked_manifests,
        "tracked_run_record_json": tracked_run_records,
        "gate_table": rows,
        "verdict": "ALL 12 HARDWARE GATES PENDING - no physical PS4 console evidence; offline evaluator checks only",
    }
    return audit, hardware_summary, stale_findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="evaluator evidence JSON output path")
    parser.add_argument(
        "--truth-out", default=str(DEFAULT_TRUTH_OUT), help="12-gate signoff truth audit JSON output path"
    )
    parser.add_argument("--keep-tmp", action="store_true", help="keep the temporary synthetic run directory")
    args = parser.parse_args()

    tmp_root = Path(tempfile.mkdtemp(prefix="dg_p85_agent58_"))
    rec = Recorder(tmp_root)
    try:
        run_selftest(rec)
        run_telemetry_checks(rec)
        run_manifest_checks(rec)
        run_device_checks(rec)
        truth_audit, hardware, _stale = audit_signoff_truth(rec)
    finally:
        if args.keep_tmp:
            print(f"kept temp dir: {tmp_root}")
        else:
            shutil.rmtree(tmp_root, ignore_errors=True)

    passed = sum(1 for c in rec.checks if c["passed"])
    failed = [c["id"] for c in rec.checks if not c["passed"]]
    head = _git_output(["git", "rev-parse", "HEAD"]).strip()
    base = _git_output(["git", "merge-base", "HEAD", "origin/main"]).strip() or head
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    files_sha = {}
    for rel in TOOL_FILES:
        path = REPO_ROOT / rel
        files_sha[rel] = sha256_file(path) if path.is_file() else "MISSING"

    marker_contract_files = [
        "analysis/ps4/device_markers.json",
        "docs/ps4/device_markers_wave5.md",
        "scripts/ps4/device/device_markers.py",
    ]

    evidence = {
        "schema": "dgps4.p85.device_evaluator_evidence.v1",
        "agent": "agent-58",
        "task": "p85",
        "slice": "S3 device evaluator / telemetry / evidence-manifest / 12-gate signoff machinery",
        "evidence_class": "synthetic-offline evaluator evidence (NOT PS4 hardware evidence)",
        "generated_utc": generated_utc,
        "base_head": base,
        "git_head_at_run": head,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "files_tested_sha256": files_sha,
        "summary": {
            "checks_total": len(rec.checks),
            "checks_passed": passed,
            "checks_failed": len(failed),
            "failed_check_ids": failed,
            "all_checks_passed": len(failed) == 0,
        },
        "hardware_signoff": hardware,
        "observations": {
            "wave5_marker_contract_files_present_on_this_tree": {
                rel: (REPO_ROOT / rel).is_file() for rel in marker_contract_files
            },
            "synthetic_runs_note": "All PASS results above are synthetic evaluator fixtures in a temp directory; they do not satisfy any hardware sign-off gate.",
            "hardware_console_run_executed": False,
            "signoff_truth_audit_file": "analysis/release_gate/signoff_12gate_truth_agent58.json",
        },
        "checks": rec.checks,
    }

    truth_audit.update(
        {
            "generated_utc": generated_utc,
            "base_head": base,
            "git_head_at_run": head,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        }
    )

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = REPO_ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8", newline="\n")

    truth_path = Path(args.truth_out)
    if not truth_path.is_absolute():
        truth_path = REPO_ROOT / truth_path
    truth_path.parent.mkdir(parents=True, exist_ok=True)
    truth_path.write_text(json.dumps(truth_audit, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(
        "P85-AGENT58 device evaluator evidence: "
        f"checks={passed}/{len(rec.checks)} failed={len(failed)} "
        f"hardware_gates pass={hardware['gates_pass']} pending={hardware['gates_pending']} fail={hardware['gates_fail']}"
    )
    print(
        "P85-AGENT58 signoff truth audit: "
        f"checks={truth_audit['checks_summary']['passed']}/{truth_audit['checks_summary']['total']} "
        f"truthful_pending={truth_audit['verdict']['truthful_pending']} "
        f"stale_doc_findings={truth_audit['stale_doc_audit']['stale_finding_count']}"
    )
    for cid in failed:
        print(f"FAILED {cid}")
    print(f"wrote {out_path} sha256={sha256_file(out_path)}")
    print(f"wrote {truth_path} sha256={sha256_file(truth_path)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
