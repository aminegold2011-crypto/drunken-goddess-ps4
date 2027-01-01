#!/usr/bin/env python3
"""p85 S3 helper (agent-16): NEGATIVE CONTROLS for the PS4 device evaluator,
telemetry checker and evidence manifest (`scripts/ps4/device/`).

Owner plan (agent-2): S3 = agent-26 (lead) + agent-16 + agent-58.
agent-26 assignment: agent-16 independently owns negative controls on
`telemetry_check.py` + `evidence_manifest.py` and delivers
`analysis/release_gate/device_evaluator_negatives_agent16.json` + report.

Covered offline (SYNTHETIC fixtures in a temp dir, never opens a socket):
  * baselines: `selftest.py` 90/90, `probe_run.py selftest` 18/18, fresh
    PENDING run -> evaluate exit 3 / signoff --strict exit 3, synthetic 10/10
    PASS run -> evaluate --require-manifest exit 0 / signoff --strict exit 0,
    six-milestone `--full-startup` PASS run -> exit 0;
  * telemetry_check negatives: FATAL record, milestone over_budget=1,
    hard-cap violation (title_ready delta > 1500 ms), MEMORY_TOTAL cap,
    `--memory-cap-mib` override, `--strict-frames`, `--require-milestone`,
    multi-session last-session rule (both directions);
  * evidence_manifest negatives: modified listed file (mismatch), missing
    listed file, extra unlisted file, missing manifest, malformed manifest,
    modified manifest entry;
  * device_run.py negatives: failure markers, missing/invalid/truncated
    captures, audio deviceErrors, FATAL, memory cap, stale PASS record after
    post-evaluate tamper;
  * gap probes (recorded in `gaps`, expected behaviour of the current tree):
    signoff trusts run_record.json without re-verifying the manifest;
    capture validation is magic-only (9-byte truncated PNG accepted);
    manifest verify accepts `../` and absolute paths outside the run root;
  * real-evidence inventory: repository has 0 real hardware evidence manifests
    and 0 run records, `docs/ps4/release_signoff.md` has 12 gate rows all
    PENDING -> hardware gates are truthfully PENDING.

Exit 0 only when every contract check matched; gaps are reported separately.
Deterministic: running twice yields byte-identical JSON output.
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEVICE = REPO / "scripts" / "ps4" / "device"
SIGNOFF_DOC = REPO / "docs" / "ps4" / "release_signoff.md"
SUBSYSTEMS = [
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


def png_bytes(w: int = 2, h: int = 2) -> bytes:
    """Smallest dependency-free valid RGB PNG (2x2) for capture-magic fixtures."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x40\x60" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def mp4_bytes() -> bytes:
    """Minimal ISO-BMFF fixture: ftyp + non-empty moov + non-empty mdat.

    The hardened p36 capture validator (HARDEN-3) requires moov/mdat payloads,
    not just an ftyp header.
    """
    def box(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload) + 8) + tag + payload

    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 0x200) + b"isomiso2")
    moov = box(b"moov", box(b"free", b""))
    mdat = box(b"mdat", b"\x00" * 16)
    return ftyp + moov + mdat


def tline(sec: int, msg: str, level: str = "INFO ") -> str:
    return f"2026-12-30T00:00:{sec:02d}Z [{level}] telemetry: {msg}\n"


def milestone(sec: int, name: str, seq: int, t_ms: int, delta_ms: int, over_budget: int = 0) -> str:
    return tline(
        sec,
        f"MILESTONE name={name} seq={seq} t_ms={t_ms} delta_ms={delta_ms} frames={seq * 4} "
        f"mem_total_bytes=157286400 over_budget={over_budget}",
    )


def skeleton_telemetry() -> str:
    return (
        milestone(0, "process_start", 1, 0, 0)
        + milestone(0, "platform_ready", 2, 120, 120)
        + milestone(1, "startup_complete", 3, 450, 330)
        + tline(1, "MEMORY_TOTAL current_bytes=157286400 peak_bytes=167772160")
        + tline(1, "MEMORY category=textures peak_bytes=33554432")
        + tline(1, "MEMORY category=audio peak_bytes=1048576")
        + tline(1, "FRAME_STATS frames=300 mean_ms=16.6 p50_ms=16.5 p95_ms=18.1 p99_ms=19.4 max_ms=22.0 fps=60.2 budget_ms=16.67 over_budget=0")
    )


def full_startup_telemetry(title_delta: int = 950) -> str:
    platform = 120
    package = 250
    title = package + title_delta
    interactive = title + 400
    complete = interactive + 400
    return (
        milestone(0, "process_start", 1, 0, 0)
        + milestone(0, "platform_ready", 2, platform, platform)
        + milestone(0, "package_ready", 3, package, package - platform)
        + milestone(1, "title_ready", 4, title, title - package)
        + milestone(1, "interactive_ready", 5, interactive, interactive - title)
        + milestone(2, "startup_complete", 6, complete, complete - interactive)
        + tline(2, "MEMORY_TOTAL current_bytes=157286400 peak_bytes=167772160")
        + tline(2, "MEMORY category=textures peak_bytes=33554432")
        + tline(2, "FRAME_STATS frames=300 mean_ms=16.6 p50_ms=16.5 p95_ms=18.1 p99_ms=19.4 max_ms=22.0 fps=60.2 budget_ms=16.67 over_budget=0")
    )


def write_pass_evidence(run_dir: Path, *, telemetry: str | None = None) -> None:
    """Write a clearly SYNTHETIC 10/10 pass evidence tree (never real hardware evidence)."""
    logs = run_dir / "logs"
    caps = run_dir / "captures"
    logs.mkdir(parents=True, exist_ok=True)
    caps.mkdir(parents=True, exist_ok=True)
    (logs / "telemetry.log").write_text(telemetry if telemetry is not None else skeleton_telemetry(), encoding="utf-8", newline="\n")
    (logs / "firstlight.log").write_text(
        "first-light: RESULT PASS\nfirst-light: frame 3 presented 1280x720 rejected=0\n", encoding="utf-8", newline="\n"
    )
    (logs / "ui_2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "audio.log").write_text(
        "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0\n", encoding="utf-8", newline="\n"
    )
    (logs / "video.log").write_text("video: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "pad.log").write_text("pad: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "saves.log").write_text("saves: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "console_commands.log").write_text("console_commands: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "cleanup.log").write_text("cleanup: RESULT PASS\n", encoding="utf-8", newline="\n")
    (logs / "fatal_injection.log").write_text(
        "2026-12-30T00:00:05Z [FATAL] crash: FATAL message=synthetic fatal-path fixture\n", encoding="utf-8", newline="\n"
    )
    (caps / "gnm_firstlight.png").write_bytes(png_bytes())
    (caps / "ui_2d.png").write_bytes(png_bytes())
    (caps / "video_frame.mp4").write_bytes(mp4_bytes())


class Runner:
    def __init__(self, workdir: Path) -> None:
        self.workdir = workdir
        self.checks: list[dict] = []
        self.gaps: list[dict] = []

    def run(self, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, *args],
            cwd=str(cwd or REPO),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def check(self, check_id: str, args: list[str], expect_exit: int, *, detail: str = "", cwd: Path | None = None):
        proc = self.run(args, cwd=cwd)
        shown = "python " + " ".join(
            str(a).replace(str(self.workdir), "$WORK").replace(str(REPO), ".").replace("\\", "/") for a in args
        )
        wd = str(self.workdir)
        entry = {
            "id": check_id,
            "argv": shown,
            "expect_exit": expect_exit,
            "exit": proc.returncode,
            "ok": proc.returncode == expect_exit,
            "detail": detail.replace(wd, "$WORK"),
        }
        if not entry["ok"]:
            entry["stdout_tail"] = proc.stdout[-800:].replace(wd, "$WORK")
            entry["stderr_tail"] = proc.stderr[-800:].replace(wd, "$WORK")
        self.checks.append(entry)
        return proc

    def device(self, *args: str) -> list[str]:
        return [str(DEVICE / "device_run.py"), *args]


def _rel_argv_impl(args: list[str], workdir: Path | None = None) -> list[str]:
    out = []
    for a in args:
        s = str(a)
        if workdir is not None:
            s = s.replace(str(workdir), "$WORK")
        out.append(s.replace(str(REPO) + "\\", "").replace(str(REPO) + "/", ""))
    return out


def load_json(text: str) -> dict:
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return {}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="p85 agent-16 offline 12-gate sign-off machinery verification")
    p.add_argument("--json", action="store_true", help="emit the machine-readable summary to stdout")
    p.add_argument("--out", help="write the JSON summary to this file")
    p.add_argument("--workdir", help="keep synthetic fixtures in this directory (default: temp, removed)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tmp_ctx = None
    if args.workdir:
        workdir = Path(args.workdir).resolve()
        if workdir.exists():
            shutil.rmtree(workdir)
        workdir.mkdir(parents=True, exist_ok=True)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="dgps4_p85_a16_")
        workdir = Path(tmp_ctx.name)
    try:
        return run_checks(args, workdir)
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def run_checks(args: argparse.Namespace, workdir: Path) -> int:
    r = Runner(workdir)
    rname = lambda name: str(workdir / name)  # noqa: E731
    rel_argv = lambda args: list(args)  # display normalisation happens in Runner.check  # noqa: E731

    # --- A. offline helper baselines ----------------------------------------
    p = r.check("selftest_full", [str(DEVICE / "selftest.py")], 0)
    line = [ln for ln in p.stdout.splitlines() if ln.startswith("SELFTEST ")]
    ok_counts = False
    if line:
        parts = line[-1].replace("checks passed", "").strip().split(" ")[-1].split("/")
        ok_counts = len(parts) == 2 and parts[0] == parts[1] and int(parts[0]) >= 90
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ok_counts
    r.checks[-1]["detail"] = line[-1] if line else "missing SELFTEST summary line"

    p = r.check("probe_run_selftest", [str(DEVICE / "probe_run.py"), "selftest"], 0)
    line = [ln for ln in p.stdout.splitlines() if "checks passed" in ln]
    r.checks[-1]["detail"] = line[-1].strip() if line else "missing probe_run summary"
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and any(ln.strip().endswith("18/18 checks passed") for ln in line)

    # --- B. empty pending skeleton run --------------------------------------
    pending_dir = workdir / "pending_skeleton"
    r.check("pending_init_run", rel_argv(r.device("init-run", rname("pending_skeleton"), "--run-id", "synth-pending", "--host", "192.0.2.10", "--json")), 0)
    rec = load_json((pending_dir / "run_record.json").read_text(encoding="utf-8")) if (pending_dir / "run_record.json").is_file() else {}
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and (pending_dir / "run_record.json").is_file()
        and (pending_dir / "checklist.md").is_file()
        and rec.get("schema") == "dgps4.device_run.v1"
        and rec.get("run_id") == "synth-pending"
        and rec.get("summary") == {"pass": 0, "fail": 0, "pending": 10, "total": 10}
    )
    r.checks[-1]["detail"] = f"schema={rec.get('schema')} run_id={rec.get('run_id')} summary={rec.get('summary')}"

    p = r.check("pending_evaluate_exit3", rel_argv(r.device("evaluate", rname("pending_skeleton"), "--json")), 3)
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and ev.get("overall") == "pending"
        and ev.get("summary") == {"pass": 0, "fail": 0, "pending": 10, "total": 10}
        and ev.get("manifest", {}).get("status") == "missing"
    )
    r.checks[-1]["detail"] = f"overall={ev.get('overall')} summary={ev.get('summary')} manifest={ev.get('manifest', {}).get('status')}"

    p = r.check(
        "pending_signoff_strict_exit3",
        rel_argv(r.device("signoff", rname("pending_skeleton"), "--out", rname("pending_skeleton/signoff.md"), "--strict")),
        3,
    )
    md = (pending_dir / "signoff.md").read_text(encoding="utf-8") if (pending_dir / "signoff.md").is_file() else ""
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and "Overall: **PENDING**" in md and "pass=0 fail=0 pending=10 total=10" in md
    r.checks[-1]["detail"] = "signoff.md rendered PENDING 12-item table (10 subsystems + manifest)"

    r.check(
        "pending_signoff_nonstrict_exit0",
        rel_argv(r.device("signoff", rname("pending_skeleton"), "--out", rname("pending_skeleton/signoff_nonstrict.md"))),
        0,
        detail="non-strict signoff renders pending table and exits 0",
    )

    # --- C. synthetic skeleton PASS run -------------------------------------
    pass_dir = workdir / "pass_skeleton"
    p = r.check("pass_init_run", rel_argv(r.device("init-run", rname("pass_skeleton"), "--run-id", "synth-pass", "--host", "192.0.2.10", "--json")), 0)
    r.checks[-1]["detail"] = "init-run for synthetic pass fixture"
    write_pass_evidence(pass_dir)

    p = r.check("pass_evaluate_no_manifest_exit3", rel_argv(r.device("evaluate", rname("pass_skeleton"), "--json")), 3)
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and ev.get("overall") == "pending"
        and ev.get("summary") == {"pass": 10, "fail": 0, "pending": 0, "total": 10}
        and ev.get("manifest", {}).get("status") == "missing"
    )
    r.checks[-1]["detail"] = (
        "10/10 subsystems pass but missing manifest keeps overall PENDING (exit 3): "
        f"overall={ev.get('overall')} manifest={ev.get('manifest', {}).get('status')}"
    )

    p = r.check(
        "pass_require_manifest_missing_exit2",
        rel_argv(r.device("evaluate", rname("pass_skeleton"), "--require-manifest", "--no-write", "--json")),
        2,
    )
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ev.get("overall") == "fail"
    r.checks[-1]["detail"] = f"overall={ev.get('overall')} (--require-manifest with no manifest -> fail)"

    p = r.check(
        "pass_manifest_create",
        [
            str(DEVICE / "evidence_manifest.py"),
            rname("pass_skeleton"),
            "--run-id",
            "synth-pass",
            "--note",
            "SYNTHETIC offline fixture - not hardware evidence",
            "--json",
        ],
        0,
    )
    man = load_json(p.stdout)
    p2 = r.check(
        "pass_manifest_verify",
        [str(DEVICE / "evidence_manifest.py"), rname("pass_skeleton"), "--verify", "--json"],
        0,
    )
    ver = load_json(p2.stdout)
    checked = ver.get("checked")
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is True and checked == 13 and not ver.get("missing") and not ver.get("mismatched") and not ver.get("extra")
    r.checks[-1]["detail"] = f"checked={checked} ok={ver.get('ok')} (10 logs + 3 captures)"

    p = r.check(
        "pass_evaluate_require_manifest_exit0",
        rel_argv(r.device("evaluate", rname("pass_skeleton"), "--require-manifest", "--json")),
        0,
    )
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and ev.get("overall") == "pass"
        and ev.get("summary") == {"pass": 10, "fail": 0, "pending": 0, "total": 10}
        and ev.get("manifest", {}).get("status") == "ok"
        and ev.get("manifest", {}).get("checked") == 13
    )
    r.checks[-1]["detail"] = f"overall={ev.get('overall')} summary={ev.get('summary')} manifest={ev.get('manifest', {}).get('status')} checked={ev.get('manifest', {}).get('checked')}"

    p = r.check(
        "pass_signoff_strict_exit0",
        rel_argv(r.device("signoff", rname("pass_skeleton"), "--out", rname("pass_skeleton/signoff.md"), "--strict")),
        0,
    )
    md = (pass_dir / "signoff.md").read_text(encoding="utf-8") if (pass_dir / "signoff.md").is_file() else ""
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and "Overall: **PASS**" in md
        and "pass=10 fail=0 pending=0 total=10" in md
        and "Startup profile: skeleton" in md
    )
    r.checks[-1]["detail"] = "strict sign-off renders PASS table for synthetic 10/10 skeleton run"

    p = r.check(
        "pass_manifest_still_ok_after_evaluate_signoff",
        [str(DEVICE / "evidence_manifest.py"), rname("pass_skeleton"), "--verify", "--json"],
        0,
        detail="control files (run_record.json/checklist.md/signoff.md) excluded from manifest",
    )
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and load_json(p.stdout).get("ok") is True

    # --- D. full-startup profile --------------------------------------------
    p = r.check(
        "full_startup_rejects_skeleton_telemetry",
        rel_argv(r.device("evaluate", rname("pass_skeleton"), "--full-startup", "--require-manifest", "--no-write", "--json")),
        2,
    )
    ev = load_json(p.stdout)
    boot = ev.get("subsystems", {}).get("boot", {})
    missing = " ".join(boot.get("reasons", []))
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and boot.get("status") == "fail"
        and all(m in missing for m in ("package_ready", "title_ready", "interactive_ready"))
    )
    r.checks[-1]["detail"] = f"boot={boot.get('status')} reasons={boot.get('reasons')}"

    full_dir = workdir / "pass_full_startup"
    r.check("full_startup_init_run", rel_argv(r.device("init-run", rname("pass_full_startup"), "--run-id", "synth-full", "--host", "192.0.2.10", "--full-startup", "--json")), 0)
    write_pass_evidence(full_dir, telemetry=full_startup_telemetry())
    r.check(
        "full_startup_manifest_create",
        [str(DEVICE / "evidence_manifest.py"), rname("pass_full_startup"), "--run-id", "synth-full", "--note", "SYNTHETIC full-startup fixture"],
        0,
    )
    p = r.check(
        "full_startup_pass_exit0",
        rel_argv(r.device("evaluate", rname("pass_full_startup"), "--full-startup", "--require-manifest", "--json")),
        0,
    )
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ev.get("overall") == "pass" and ev.get("full_startup") is True and ev.get("summary", {}).get("pass") == 10
    r.checks[-1]["detail"] = f"overall={ev.get('overall')} full_startup={ev.get('full_startup')} summary={ev.get('summary')}"

    p = r.check(
        "full_startup_signoff_strict_exit0",
        rel_argv(r.device("signoff", rname("pass_full_startup"), "--out", rname("pass_full_startup/signoff.md"), "--strict")),
        0,
    )
    md = (full_dir / "signoff.md").read_text(encoding="utf-8") if (full_dir / "signoff.md").is_file() else ""
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and "Startup profile: full-startup" in md and "Overall: **PASS**" in md
    r.checks[-1]["detail"] = "strict sign-off PASS on six-milestone full-startup fixture"

    cap_dir = workdir / "neg_full_cap"
    write_pass_evidence(cap_dir, telemetry=full_startup_telemetry(title_delta=1600))
    p = r.check(
        "full_startup_cap_violation_exit2",
        rel_argv(r.device("evaluate", rname("neg_full_cap"), "--full-startup", "--no-write", "--json")),
        2,
    )
    ev = load_json(p.stdout)
    boot = ev.get("subsystems", {}).get("boot", {})
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and boot.get("status") == "fail"
        and any("exceeds hard cap 1500" in x for x in boot.get("reasons", []))
    )
    r.checks[-1]["detail"] = f"boot reasons={boot.get('reasons')}"

    # --- E. negative controls -----------------------------------------------
    def fresh(name: str, *, telemetry: str | None = None, manifest: bool = False) -> Path:
        d = workdir / name
        write_pass_evidence(d, telemetry=telemetry)
        if manifest:
            r.run([str(DEVICE / "evidence_manifest.py"), str(d), "--run-id", name, "--note", "SYNTHETIC negative-control fixture"])
        return d

    tamper_dir = workdir / "neg_tamper_log"
    shutil.copytree(pass_dir, tamper_dir)
    with (tamper_dir / "logs" / "ui_2d.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("tampered-by-p85-agent16-negative-control\n")
    p = r.check("neg_tamper_log_evaluate_exit2", rel_argv(r.device("evaluate", rname("neg_tamper_log"), "--json")), 2)
    ev = load_json(p.stdout)
    man = ev.get("manifest", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ev.get("overall") == "fail" and man.get("status") == "failed" and man.get("mismatched") == 1
    r.checks[-1]["detail"] = f"manifest={man.get('status')} mismatched={man.get('mismatched')} reasons={man.get('reasons')}"
    r.check(
        "neg_tamper_log_signoff_strict_exit2",
        rel_argv(r.device("signoff", rname("neg_tamper_log"), "--strict")),
        2,
        detail="strict signoff exits 2 after evaluate marked the tampered run FAIL",
    )

    extra_dir = workdir / "neg_extra_file"
    shutil.copytree(pass_dir, extra_dir)
    (extra_dir / "logs" / "extra.log").write_text("unlisted evidence file\n", encoding="utf-8", newline="\n")
    p = r.check("neg_extra_file_evaluate_exit2", rel_argv(r.device("evaluate", rname("neg_extra_file"), "--json")), 2)
    ev = load_json(p.stdout)
    man = ev.get("manifest", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ev.get("overall") == "fail" and man.get("status") == "failed" and man.get("extra") == 1
    r.checks[-1]["detail"] = f"manifest={man.get('status')} extra={man.get('extra')} reasons={man.get('reasons')}"

    # Stale-record gap probe: tamper AFTER evaluate/signoff recorded PASS, then run signoff --strict
    # WITHOUT re-evaluating. Documents whether signoff re-verifies the manifest itself.
    stale_dir = workdir / "neg_stale_record"
    shutil.copytree(pass_dir, stale_dir)
    with (stale_dir / "logs" / "cleanup.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("tampered-after-evaluate\n")
    p = r.check(
        "probe_signoff_stale_record_after_tamper",
        rel_argv(r.device("signoff", rname("neg_stale_record"), "--strict")),
        -999,  # observed, not a pass/fail contract check
    )
    r.checks.pop()  # recorded as a gap finding below instead of a contract check
    stale_exit = p.returncode
    verify_after = r.run([str(DEVICE / "evidence_manifest.py"), str(stale_dir), "--verify", "--json"])
    tamper_detected_by_verify = verify_after.returncode != 0
    r.gaps.append(
        {
            "id": "signoff_stale_record_no_reverify",
            "found": stale_exit == 0 and tamper_detected_by_verify,
            "observed": {
                "signoff_strict_exit_after_post_evaluate_tamper": stale_exit,
                "manifest_verify_exit_after_post_evaluate_tamper": verify_after.returncode,
            },
            "detail": (
                "device_run.py signoff trusts run_record.json and does not re-verify evidence_manifest.json: "
                f"after tampering a log post-evaluate, signoff --strict exit={stale_exit} while "
                f"evidence_manifest.py --verify exit={verify_after.returncode}. "
                "The documented gate rule (release_signoff.md) requires the manifest to still verify at "
                "sign-off time: harden signoff or mandate evaluate --require-manifest immediately before signoff."
            ) if (stale_exit == 0 and tamper_detected_by_verify) else "stale-record tamper not reproducible in this run",
            "recommended_fix": "device_run.py signoff should run evaluate --require-manifest --no-write (or evidence_manifest.verify_manifest) and refuse PASS on mismatch.",
        }
    )

    d = fresh("neg_firstlight_fail")
    (d / "logs" / "firstlight.log").write_text("first-light: RESULT FAIL\n", encoding="utf-8", newline="\n")
    p = r.check("neg_firstlight_fail_exit2", rel_argv(r.device("evaluate", rname("neg_firstlight_fail"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    sub = ev.get("subsystems", {}).get("gnm_firstlight", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and sub.get("status") == "fail" and any("failure marker" in x for x in sub.get("reasons", []))
    r.checks[-1]["detail"] = f"gnm_firstlight={sub.get('status')} reasons={sub.get('reasons')}"

    d = fresh("neg_missing_capture")
    (d / "captures" / "ui_2d.png").unlink()
    p = r.check("neg_missing_capture_exit2", rel_argv(r.device("evaluate", rname("neg_missing_capture"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    sub = ev.get("subsystems", {}).get("ui_2d", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and sub.get("status") == "fail" and any("missing valid capture" in x for x in sub.get("reasons", []))
    r.checks[-1]["detail"] = f"ui_2d={sub.get('status')} reasons={sub.get('reasons')}"

    d = fresh("neg_invalid_capture")
    (d / "captures" / "ui_2d.png").write_bytes(b"not a png")
    p = r.check("neg_invalid_capture_exit2", rel_argv(r.device("evaluate", rname("neg_invalid_capture"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    sub = ev.get("subsystems", {}).get("ui_2d", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and sub.get("status") == "fail" and any("invalid capture" in x for x in sub.get("reasons", []))
    r.checks[-1]["detail"] = f"ui_2d={sub.get('status')} reasons={sub.get('reasons')}"

    d = fresh("neg_fatal")
    with (d / "logs" / "telemetry.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(tline(9, "FATAL message=synthetic injected fatal", "FATAL"))
    p = r.check("neg_fatal_telemetry_check_exit2", [str(DEVICE / "telemetry_check.py"), rname("neg_fatal/logs/telemetry.log"), "--json"], 2)
    tc = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and tc.get("ok") is False and tc.get("fatal_count") == 1
    r.checks[-1]["detail"] = f"fatal_count={tc.get('fatal_count')} ok={tc.get('ok')}"
    p = r.check("neg_fatal_evaluate_exit2", rel_argv(r.device("evaluate", rname("neg_fatal"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = (
        r.checks[-1]["ok"]
        and ev.get("subsystems", {}).get("boot", {}).get("status") == "fail"
        and ev.get("subsystems", {}).get("telemetry_fatal", {}).get("status") == "fail"
    )
    r.checks[-1]["detail"] = f"boot={ev.get('subsystems', {}).get('boot', {}).get('status')} telemetry_fatal={ev.get('subsystems', {}).get('telemetry_fatal', {}).get('status')}"

    d = fresh("neg_audio")
    (d / "logs" / "audio.log").write_text("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=1\n", encoding="utf-8", newline="\n")
    p = r.check("neg_audio_device_errors_exit2", rel_argv(r.device("evaluate", rname("neg_audio"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    sub = ev.get("subsystems", {}).get("audio", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and sub.get("status") == "fail"
    r.checks[-1]["detail"] = f"audio={sub.get('status')} reasons={sub.get('reasons')}"

    d = fresh("neg_memory_cap")
    with (d / "logs" / "telemetry.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(tline(8, "MEMORY_TOTAL current_bytes=3000000000 peak_bytes=3000000000"))
    p = r.check("neg_memory_cap_exit2", rel_argv(r.device("evaluate", rname("neg_memory_cap"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    sub = ev.get("subsystems", {}).get("telemetry_fatal", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and sub.get("status") == "fail" and any("memory" in x for x in sub.get("reasons", []))
    r.checks[-1]["detail"] = f"telemetry_fatal={sub.get('status')} reasons={sub.get('reasons')}"

    d = fresh("neg_strict_frames")
    with (d / "logs" / "telemetry.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(tline(8, "FRAME_STATS frames=120 mean_ms=24.0 p50_ms=23.0 p95_ms=31.0 p99_ms=35.0 max_ms=40.0 fps=41.7 budget_ms=16.67 over_budget=3"))
    r.check(
        "neg_frame_over_budget_default_and_manifest_create",
        [str(DEVICE / "evidence_manifest.py"), rname("neg_strict_frames"), "--run-id", "neg-strict-frames"],
        0,
    )
    p = r.check("neg_strict_frames_default_exit0", rel_argv(r.device("evaluate", rname("neg_strict_frames"), "--require-manifest", "--no-write", "--json")), 0)
    ev = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ev.get("overall") == "pass" and ev.get("summary", {}).get("pass") == 10
    r.checks[-1]["detail"] = "over_budget>0 tolerated without --strict-frames (documented default)"
    p = r.check(
        "neg_strict_frames_enabled_exit2",
        rel_argv(r.device("evaluate", rname("neg_strict_frames"), "--require-manifest", "--strict-frames", "--no-write", "--json")),
        2,
    )
    ev = load_json(p.stdout)
    boot = ev.get("subsystems", {}).get("boot", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and boot.get("status") == "fail" and any("frame stats" in x for x in boot.get("reasons", []))
    r.checks[-1]["detail"] = f"boot={boot.get('status')} reasons={boot.get('reasons')}"

    d = fresh("neg_milestone_budget")
    txt = (d / "logs" / "telemetry.log").read_text(encoding="utf-8").replace(
        "name=platform_ready seq=2 t_ms=120 delta_ms=120 frames=8 mem_total_bytes=157286400 over_budget=0",
        "name=platform_ready seq=2 t_ms=120 delta_ms=120 frames=8 mem_total_bytes=157286400 over_budget=1",
    )
    (d / "logs" / "telemetry.log").write_text(txt, encoding="utf-8", newline="\n")
    p = r.check("neg_milestone_over_budget_exit2", rel_argv(r.device("evaluate", rname("neg_milestone_budget"), "--no-write", "--json")), 2)
    ev = load_json(p.stdout)
    boot = ev.get("subsystems", {}).get("boot", {})
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and boot.get("status") == "fail" and any("over_budget" in x for x in boot.get("reasons", []))
    r.checks[-1]["detail"] = f"boot={boot.get('status')} reasons={boot.get('reasons')}"

    # --- E2. telemetry_check.py negative controls ---------------------------
    # multi-session log: the last session alone is evaluated (both directions).
    d = fresh("neg_multisession_bad_then_good")
    bad_session = skeleton_telemetry() + tline(9, "FATAL message=earlier session crashed", "FATAL")
    good_session = skeleton_telemetry()
    (d / "logs" / "telemetry.log").write_text(bad_session + good_session, encoding="utf-8", newline="\n")
    p = r.check("telemetry_multisession_bad_then_good_exit0", [str(DEVICE / "telemetry_check.py"), rname("neg_multisession_bad_then_good/logs/telemetry.log"), "--json"], 0)
    tc = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and tc.get("ok") is True and tc.get("sessions") == 2 and tc.get("fatal_count") == 0
    r.checks[-1]["detail"] = f"sessions={tc.get('sessions')} fatal_count={tc.get('fatal_count')} milestones={len(tc.get('milestones', []))} (earlier crashed session ignored)"

    d = fresh("neg_multisession_good_then_bad")
    (d / "logs" / "telemetry.log").write_text(skeleton_telemetry() + skeleton_telemetry() + tline(9, "FATAL message=last session crashed", "FATAL"), encoding="utf-8", newline="\n")
    p = r.check("telemetry_multisession_good_then_bad_exit2", [str(DEVICE / "telemetry_check.py"), rname("neg_multisession_good_then_bad/logs/telemetry.log"), "--json"], 2)
    tc = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and tc.get("ok") is False and tc.get("sessions") == 2 and tc.get("fatal_count") == 1
    r.checks[-1]["detail"] = f"sessions={tc.get('sessions')} fatal_count={tc.get('fatal_count')} (last crashed session fails)"

    d = fresh("neg_require_milestone")
    p = r.check(
        "telemetry_require_milestone_missing_exit2",
        [str(DEVICE / "telemetry_check.py"), rname("neg_require_milestone/logs/telemetry.log"), "--require-milestone", "custom_stage", "--json"],
        2,
    )
    tc = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and tc.get("missing_milestones") == ["custom_stage"]
    r.checks[-1]["detail"] = f"missing_milestones={tc.get('missing_milestones')}"

    d = fresh("neg_memory_override")
    p = r.check(
        "telemetry_memory_cap_override_exit2",
        [str(DEVICE / "telemetry_check.py"), rname("neg_memory_override/logs/telemetry.log"), "--memory-cap-mib", "100", "--json"],
        2,
    )
    tc = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and tc.get("ok") is False and any("exceeds cap" in v for v in tc.get("memory", {}).get("violations", []))
    r.checks[-1]["detail"] = f"violations={tc.get('memory', {}).get('violations')} (peak 160 MiB > override 100 MiB)"

    # --- E3. evidence_manifest.py negative controls -------------------------
    # (mismatch and extra are already covered by neg_tamper_log / neg_extra_file.)
    miss_dir = workdir / "neg_manifest_missing_file"
    shutil.copytree(pass_dir, miss_dir)
    (miss_dir / "logs" / "pad.log").unlink()
    p = r.check("manifest_missing_listed_file_exit2", [str(DEVICE / "evidence_manifest.py"), rname("neg_manifest_missing_file"), "--verify", "--json"], 2)
    ver = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is False and ver.get("missing") == ["logs/pad.log"]
    r.checks[-1]["detail"] = f"missing={ver.get('missing')} ok={ver.get('ok')}"

    nomf_dir = workdir / "neg_manifest_absent"
    shutil.copytree(pass_dir, nomf_dir)
    (nomf_dir / "evidence_manifest.json").unlink()
    p = r.check("manifest_absent_verify_exit2", [str(DEVICE / "evidence_manifest.py"), rname("neg_manifest_absent"), "--verify", "--json"], 2)
    ver = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is False and any("manifest not found" in e for e in ver.get("errors", []))
    r.checks[-1]["detail"] = f"errors={[str(e).replace(str(workdir), '$WORK') for e in ver.get('errors', [])]}"

    mal_dir = workdir / "neg_manifest_malformed"
    shutil.copytree(pass_dir, mal_dir)
    (mal_dir / "evidence_manifest.json").write_text("{not valid json", encoding="utf-8", newline="\n")
    p = r.check("manifest_malformed_verify_exit2", [str(DEVICE / "evidence_manifest.py"), rname("neg_manifest_malformed"), "--verify", "--json"], 2)
    ver = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is False and any("cannot parse manifest" in e for e in ver.get("errors", []))
    r.checks[-1]["detail"] = f"errors={ver.get('errors')}"

    mod_dir = workdir / "neg_manifest_modified_entry"
    shutil.copytree(pass_dir, mod_dir)
    mf = json.loads((mod_dir / "evidence_manifest.json").read_text(encoding="utf-8"))
    for entry in mf["files"]:
        if entry["path"] == "logs/pad.log":
            entry["bytes"] = int(entry["bytes"]) + 1
    (mod_dir / "evidence_manifest.json").write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8", newline="\n")
    p = r.check("manifest_modified_entry_exit2", [str(DEVICE / "evidence_manifest.py"), rname("neg_manifest_modified_entry"), "--verify", "--json"], 2)
    ver = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is False and len(ver.get("mismatched", [])) == 1
    r.checks[-1]["detail"] = f"mismatched={[m.get('path') for m in ver.get('mismatched', [])]} ok={ver.get('ok')}"

    # gap probe: malformed schema version on an otherwise valid manifest.
    sch_dir = workdir / "neg_manifest_schema"
    shutil.copytree(pass_dir, sch_dir)
    mf = json.loads((sch_dir / "evidence_manifest.json").read_text(encoding="utf-8"))
    mf["schema"] = "dgps4.evidence.v0"
    (sch_dir / "evidence_manifest.json").write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8", newline="\n")
    p = r.check("manifest_wrong_schema_exit2", [str(DEVICE / "evidence_manifest.py"), rname("neg_manifest_schema"), "--verify", "--json"], 2)
    ver = load_json(p.stdout)
    r.checks[-1]["ok"] = r.checks[-1]["ok"] and ver.get("ok") is False and any("unexpected manifest schema" in e for e in ver.get("errors", []))
    r.checks[-1]["detail"] = f"errors={ver.get('errors')}"

    # --- E4. gap probes on manifest path scope ------------------------------
    # Parent-traversal and absolute-path entries: a manifest that lists a file
    # outside the run root must not verify OK.
    outside = workdir / "outside_root_secret_16.txt"
    outside.write_text("outside-root fixture for p85 agent-16 manifest path probe\n", encoding="utf-8", newline="\n")
    import hashlib as _hashlib
    outside_bytes = outside.stat().st_size
    outside_sha = _hashlib.sha256(outside.read_bytes()).hexdigest()

    trav_dir = workdir / "probe_manifest_traversal"
    shutil.copytree(pass_dir, trav_dir)
    mf = json.loads((trav_dir / "evidence_manifest.json").read_text(encoding="utf-8"))
    mf["files"].append({"path": "../outside_root_secret_16.txt", "bytes": outside_bytes, "sha256": outside_sha})
    (trav_dir / "evidence_manifest.json").write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8", newline="\n")
    p_trav = r.run([str(DEVICE / "evidence_manifest.py"), str(trav_dir), "--verify", "--json"])
    ver_trav = load_json(p_trav.stdout)

    abs_dir = workdir / "probe_manifest_absolute"
    shutil.copytree(pass_dir, abs_dir)
    mf = json.loads((abs_dir / "evidence_manifest.json").read_text(encoding="utf-8"))
    mf["files"].append({"path": str(outside).replace("\\", "/"), "bytes": outside_bytes, "sha256": outside_sha})
    (abs_dir / "evidence_manifest.json").write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8", newline="\n")
    p_abs = r.run([str(DEVICE / "evidence_manifest.py"), str(abs_dir), "--verify", "--json"])
    ver_abs = load_json(p_abs.stdout)

    path_scope_gap = p_trav.returncode == 0 or p_abs.returncode == 0
    r.gaps.append(
        {
            "id": "manifest_verify_accepts_outside_root_paths",
            "found": path_scope_gap,
            "observed": {
                "traversal_entry_verify_exit": p_trav.returncode,
                "traversal_entry_ok": ver_trav.get("ok"),
                "absolute_entry_verify_exit": p_abs.returncode,
                "absolute_entry_ok": ver_abs.get("ok"),
                "checked_with_traversal_entry": ver_trav.get("checked"),
            },
            "detail": (
                "evidence_manifest.py verify_manifest does `root / rel` without rejecting '..' or absolute "
                "entries: a manifest augmented with '../../outside' or an absolute path to an existing file "
                "still verifies ok=true (hashes the outside file outside the evidence root). "
                "Gate integrity: manifests must be confined to the run directory."
            ) if path_scope_gap else "outside-root manifest entries rejected in this run",
            "recommended_fix": "In verify_manifest reject rel paths that are absolute, contain drive/UNC prefixes, or whose resolved path is not inside root.resolve() (PurePosixPath parts validation + resolve().is_relative_to(root.resolve())).",
        }
    )

    # --- E5. gap probe: capture validation depth -----------------------------
    trunc_dir = workdir / "probe_truncated_png"
    write_pass_evidence(trunc_dir)
    (trunc_dir / "captures" / "ui_2d.png").write_bytes(b"\x89PNG\r\n\x1a\nx")  # 9 bytes: magic + 1 byte, not a decodable PNG
    p = r.run([str(DEVICE / "device_run.py"), "evaluate", str(trunc_dir), "--no-write", "--json"])
    ev = load_json(p.stdout)
    ui2d = ev.get("subsystems", {}).get("ui_2d", {})
    trunc_gap = ui2d.get("status") == "pass"
    r.gaps.append(
        {
            "id": "capture_validation_magic_only",
            "found": trunc_gap,
            "observed": {
                "ui_2d_status_with_9byte_truncated_png": ui2d.get("status"),
                "fixture_bytes": 9,
            },
            "detail": (
                "device_run.py capture_magic_status validates only the first bytes (PNG signature / JPEG / ftyp / EBML) "
                "and file size > 0: a 9-byte file (PNG magic + 1 byte, undecodable) is accepted as a valid capture, "
                "and ui_2d PASSES. 'Valid capture' in docs/ps4/device_testing.md implies a real image/video; "
                "a corrupted or truncated capture on the console would be signed off PASS."
            ) if trunc_gap else "truncated PNG rejected in this run",
            "recommended_fix": "Validate structure: PNG IHDR + IEND chunks / zlib decode via stdlib (or Pillow when present), JPEG parse to EOI/SOF, MP4 box walk with mdat, size floor, and optional min width/height; reject magic-only files.",
        }
    )

    # --- F. real hardware evidence inventory --------------------------------
    manifests: list[str] = []
    run_records: list[str] = []
    for path in REPO.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO).as_posix()
        if rel.startswith(".git/"):
            continue
        if path.name == "evidence_manifest.json":
            manifests.append(rel)
        elif path.name == "run_record.json":
            run_records.append(rel)

    doc = SIGNOFF_DOC.read_text(encoding="utf-8") if SIGNOFF_DOC.is_file() else ""
    gate_rows = [ln for ln in doc.splitlines() if ln.startswith("| ") and ln.split("|")[1].strip().isdigit()]
    statuses = []
    for ln in gate_rows:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        statuses.append(cells[2] if len(cells) > 2 else "")
    pending_rows = sum(1 for s in statuses if s.upper() == "PENDING")
    pass_rows = sum(1 for s in statuses if s.upper() == "PASS")
    fail_rows = sum(1 for s in statuses if s.upper() == "FAIL")

    inventory = {
        "real_evidence_manifests_in_repo": manifests,
        "real_run_records_in_repo": run_records,
        "release_signoff_rows": len(gate_rows),
        "release_signoff_pending": pending_rows,
        "release_signoff_pass": pass_rows,
        "release_signoff_fail": fail_rows,
        "release_signoff_mentions_clean_room": "clean-room" in doc.lower(),
        "release_signoff_mentions_wave5": "wave 5" in doc.lower() or "wave-5" in doc.lower(),
    }
    inv_ok = len(gate_rows) == 12 and (pending_rows + pass_rows + fail_rows == 12)
    inv_ok = inv_ok and (pass_rows == 0 or len(manifests) > 0)
    r.checks.append(
        {
            "id": "real_evidence_inventory_consistent",
            "argv": "repository scan + docs/ps4/release_signoff.md gate table parse",
            "expect_exit": 0,
            "exit": 0 if inv_ok else 1,
            "ok": inv_ok,
            "detail": (
                f"repo evidence manifests={len(manifests)} run_records={len(run_records)}; "
                f"signoff rows={len(gate_rows)} PENDING={pending_rows} PASS={pass_rows} FAIL={fail_rows}; "
                "0 real hardware runs exist so all 12 hardware gates legitimately remain PENDING"
            ),
        }
    )

    total = len(r.checks)
    passed = sum(1 for c in r.checks if c["ok"])
    gaps_found = [g for g in r.gaps if g["found"]]
    summary = {
        "schema": "dgps4.p85_agent16_device_evaluator_negatives.v1",
        "scope": "S3 negative controls: telemetry_check.py + evidence_manifest.py + device_run.py evaluate/signoff",
        "owner_task": "p85",
        "agent": 16,
        "verified_tree": "origin/main 1a767a9",
        "synthetic_fixtures": True,
        "hardware_evidence_claimed": False,
        "checks_total": total,
        "checks_passed": passed,
        "ok": passed == total,
        "gaps": r.gaps,
        "gaps_found": len(gaps_found),
        "inventory": inventory,
        "checks": r.checks,
    }
    text = json.dumps(summary, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    if args.json:
        print(text, end="")
    else:
        print(f"DEVICE-NEGATIVES-CHECK {passed}/{total} checks passed ok={summary['ok']} gaps_found={len(gaps_found)}")
        for c in r.checks:
            mark = "PASS" if c["ok"] else "FAIL"
            print(f"  {mark} {c['id']} exit={c['exit']} expect={c['expect_exit']} :: {c['detail'][:200]}")
        for g in r.gaps:
            print(f"  GAP {'FOUND' if g['found'] else 'not-reproduced'} {g['id']} :: {g['detail'][:200]}")
        print(
            f"INVENTORY real_manifests={len(manifests)} real_run_records={len(run_records)} "
            f"signoff_rows={len(gate_rows)} pending={pending_rows} pass={pass_rows} fail={fail_rows} "
            f"mentions_clean_room={inventory['release_signoff_mentions_clean_room']}"
        )
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
