#!/usr/bin/env python3
"""Offline self-test for the wave-5 PS4 device marker contract (p82).

Uses synthetic streams only; no PS4 hardware, network or credentials. Runs the
real device_run.py / telemetry_check.py / evidence_manifest.py / probe_run.py
code against synthetic fixtures emitted from analysis/ps4/device_markers.json
and verifies pass, pending, fail and mismatch cases.

Usage:
  python scripts/ps4/device/marker_selftest.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import device_markers as dm  # noqa: E402
import device_run  # noqa: E402
import evidence_manifest  # noqa: E402
import probe_run  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []
PNG = dm.PNG_BYTES
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 16


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    if condition:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}: {detail}")


def run_script(script: str, *args: object, timeout: float = 60.0) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / script), *[str(a) for a in args]],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def copy_run(base: Path, tmp: Path, name: str) -> Path:
    target = tmp / name
    shutil.copytree(base, target)
    return target


def evaluate(run_dir: Path, **kwargs) -> dict:
    return device_run.evaluate_run(run_dir, **kwargs)


def gate(ev: dict, name: str) -> str:
    return ev["subsystems"][name]["status"]


def reasons(ev: dict, name: str) -> str:
    return "; ".join(ev["subsystems"][name]["reasons"])


def rebuild_manifest(run_dir: Path, run_id: str = "selftest") -> None:
    manifest_path = run_dir / "evidence_manifest.json"
    data = evidence_manifest.build_manifest(
        run_dir,
        manifest_path,
        run_id=run_id,
        note="SYNTHETIC p82 selftest fixture",
    )
    write(manifest_path, json.dumps(data, indent=2) + "\n")


def replace_in(run_dir: Path, rel: str, old: str, new: str) -> bool:
    path = run_dir / rel
    text = read(path)
    if old not in text:
        return False
    write(path, text.replace(old, new, 1))
    return True


def remove_line_containing(run_dir: Path, rel: str, needle: str) -> bool:
    path = run_dir / rel
    lines = read(path).splitlines()
    kept = [line for line in lines if needle not in line]
    if len(kept) == len(lines):
        return False
    write(path, "\n".join(kept) + "\n")
    return True


def telemetry_text(points: list[tuple], extra: list[str] | None = None) -> str:
    lines: list[str] = []
    prev = 0
    for index, point in enumerate(points, start=1):
        name = point[0]
        t_ms = point[1]
        over = point[2] if len(point) > 2 else 0
        level = point[3] if len(point) > 3 else "INFO "
        delta = t_ms - prev
        lines.append(
            f"2026-12-30T00:00:00Z [{level}] telemetry: MILESTONE name={name} seq={index} "
            f"t_ms={t_ms} delta_ms={delta} frames=0 mem_total_bytes=0 over_budget={over}"
        )
        prev = t_ms
    if extra:
        lines.extend(extra)
    return "\n".join(lines) + "\n"


FULL_POINTS = [
    ("process_start", 0),
    ("platform_ready", 120),
    ("package_ready", 210),
    ("title_ready", 1010),
    ("interactive_ready", 1310),
    ("startup_complete", 1910),
]


def main() -> int:
    spec = dm.load_spec()
    markers = dm.marker_by_id(spec)

    # ---------------------------------------------------------------- spec
    validation = dm.validate_spec(spec)
    check(
        "spec.validate_live_ok",
        validation["ok"] and validation["failed"] == 0,
        f"passed={validation['passed']} failed={validation['failed']}",
    )
    raw_spec = dm.DEFAULT_SPEC_PATH.read_bytes()
    spec_ascii = True
    try:
        raw_spec.decode("ascii")
    except UnicodeDecodeError:
        spec_ascii = False
    check("spec.ascii_json", spec_ascii and json.loads(raw_spec)["schema"] == dm.SPEC_SCHEMA, "spec must be ASCII JSON")
    check(
        "spec.counts",
        len(spec["gates"]) == 12
        and len(spec["markers"]) == 48
        and len(spec["stale_wave1_4"]) == 16
        and len(spec["current_emitters"]) >= 6,
        f"gates={len(spec['gates'])} markers={len(spec['markers'])} stale={len(spec['stale_wave1_4'])}",
    )
    kinds = [g["kind"] for g in spec["gates"]]
    check(
        "spec.gate_kinds",
        kinds == ["subsystem"] * 10 + ["manifest", "workflow"],
        f"kinds={kinds}",
    )
    high = [s["id"] for s in spec["stale_wave1_4"] if s["severity"] == "high"]
    check("spec.stale_high_severity", len(high) == 4, f"high={high}")
    stale_blob = json.dumps(spec["stale_wave1_4"])
    check(
        "spec.stale_covers_key_mismatches",
        "ui2d:" in stale_blob
        and "video-smoke:" in stale_blob
        and "dg_telemetry_demo --fatal" in stale_blob
        and "DGR-PS4" in stale_blob
        and "DrunkenGoddessReflux" in stale_blob,
        "stale table must cover ui2d/video-smoke/dg_telemetry_demo/save-root drift",
    )
    check(
        "spec.marker_kinds",
        sum(1 for m in spec["markers"] if m["kind"] == "required_token") == 5
        and sum(1 for m in spec["markers"] if m["kind"] == "capture") == 3
        and sum(1 for m in spec["markers"] if m["kind"] == "fail") >= 16,
        "expected 5 audio tokens, 3 captures and >=16 fail markers",
    )

    # ---------------------------------------------------------------- CLI validate-spec
    proc = run_script("device_markers.py", "validate-spec")
    check(
        "cli.validate_spec",
        proc.returncode == 0 and "VALIDATE-SPEC OK" in proc.stdout,
        f"rc={proc.returncode} out={proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ''}",
    )

    with tempfile.TemporaryDirectory(prefix="dgps4-marker-selftest-") as tmp_name:
        tmp = Path(tmp_name)

        # ------------------------------------------------------------ emit + evaluate
        full = tmp / "full"
        dm.emit_run(full, spec=spec, profile="full-startup", status="pass", manifest=True)
        ev_full = evaluate(full, full_startup=True, strict_frames=True, require_manifest=True)
        check(
            "emit.full_strict_require_manifest_pass",
            ev_full["overall"] == "pass"
            and ev_full["summary"] == {"pass": 10, "fail": 0, "pending": 0, "total": 10}
            and ev_full["manifest"]["status"] == "ok",
            f"overall={ev_full['overall']} summary={ev_full['summary']} manifest={ev_full['manifest']['status']}",
        )
        check(
            "emit.synthetic_warning_file",
            (full / "SYNTHETIC_FIXTURE.txt").is_file()
            and "NOT HARDWARE EVIDENCE" in read(full / "SYNTHETIC_FIXTURE.txt"),
            "fixture must carry explicit synthetic warning",
        )

        skeleton = tmp / "skeleton"
        dm.emit_run(skeleton, spec=spec, profile="skeleton", status="pass", manifest=True)
        ev_skel = evaluate(skeleton, full_startup=False, strict_frames=True, require_manifest=True)
        check(
            "emit.skeleton_pass",
            ev_skel["overall"] == "pass" and ev_skel["summary"]["pass"] == 10,
            f"overall={ev_skel['overall']} summary={ev_skel['summary']}",
        )
        ev_skel_full = evaluate(skeleton, full_startup=True, strict_frames=True, require_manifest=True)
        check(
            "skeleton.fails_full_startup",
            gate(ev_skel_full, "boot") == "fail"
            and "package_ready" in reasons(ev_skel_full, "boot")
            and "interactive_ready" in reasons(ev_skel_full, "boot"),
            f"boot={gate(ev_skel_full, 'boot')} reasons={reasons(ev_skel_full, 'boot')}",
        )

        pending = tmp / "pending"
        dm.emit_run(pending, spec=spec, profile="full-startup", status="pending", manifest=False)
        ev_pending = evaluate(pending, full_startup=True)
        check(
            "emit.pending_all_pending",
            ev_pending["overall"] == "pending"
            and ev_pending["summary"] == {"pass": 0, "fail": 0, "pending": 10, "total": 10}
            and ev_pending["manifest"]["status"] == "missing",
            f"overall={ev_pending['overall']} summary={ev_pending['summary']} manifest={ev_pending['manifest']['status']}",
        )
        ev_pending_req = evaluate(pending, full_startup=True, require_manifest=True)
        check(
            "pending.require_manifest_fails",
            ev_pending_req["overall"] == "fail" and ev_pending_req["summary"]["pending"] == 10,
            f"overall={ev_pending_req['overall']}",
        )

        # check-run CLI exit codes + gate list
        proc = run_script(
            "device_markers.py", "check-run", full,
            "--full-startup", "--strict-frames", "--require-manifest", "--json",
        )
        data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
        check(
            "cli.check_run_pass_exit0",
            proc.returncode == 0
            and data.get("overall") == "pass"
            and [g["id"] for g in data.get("gates", [])] == [g["id"] for g in spec["gates"]]
            and all(g["status"] == "pass" for g in data.get("gates", [])),
            f"rc={proc.returncode} overall={data.get('overall')}",
        )
        proc = run_script("device_markers.py", "check-run", pending, "--full-startup", "--json")
        check(
            "cli.check_run_pending_exit3",
            proc.returncode == 3 and json.loads(proc.stdout).get("overall") == "pending",
            f"rc={proc.returncode}",
        )
        fail_run = copy_run(full, tmp, "fail_ui2d")
        write(fail_run / "logs" / "zz_fail.log", "ui_2d: RESULT FAIL reason=selftest\n")
        proc = run_script("device_markers.py", "check-run", fail_run, "--full-startup", "--json")
        check(
            "cli.check_run_fail_exit2",
            proc.returncode == 2 and json.loads(proc.stdout).get("overall") == "fail",
            f"rc={proc.returncode}",
        )

        # ------------------------------------------------------------ evaluate/signoff exit codes
        pass_eval = copy_run(full, tmp, "cli_pass")
        proc = run_script(
            "device_run.py", "evaluate", pass_eval,
            "--full-startup", "--strict-frames", "--require-manifest", "--json",
        )
        check(
            "cli.evaluate_pass_exit0",
            proc.returncode == 0 and json.loads(proc.stdout)["overall"] == "pass",
            f"rc={proc.returncode} stderr={proc.stderr.strip()[:120]}",
        )
        proc = run_script("device_run.py", "signoff", pass_eval, "--strict", "--out", pass_eval / "signoff.md")
        signoff_text = read(pass_eval / "signoff.md") if (pass_eval / "signoff.md").is_file() else ""
        check(
            "cli.signoff_strict_pass_exit0",
            proc.returncode == 0
            and "Overall: **PASS**" in signoff_text
            and "Summary: pass=10 fail=0 pending=0 total=10." in signoff_text
            and signoff_text.count("| PASS |") == 10,
            f"rc={proc.returncode} overall_pass={'Overall: **PASS**' in signoff_text}",
        )
        proc = run_script("device_run.py", "evaluate", pending, "--full-startup", "--json")
        check("cli.evaluate_pending_exit3", proc.returncode == 3 and json.loads(proc.stdout)["overall"] == "pending", f"rc={proc.returncode}")
        proc = run_script("device_run.py", "signoff", pending, "--strict", "--out", pending / "signoff.md")
        pend_text = read(pending / "signoff.md") if (pending / "signoff.md").is_file() else ""
        check(
            "cli.signoff_strict_pending_exit3",
            proc.returncode == 3
            and "Overall: **PENDING**" in pend_text
            and "Summary: pass=0 fail=0 pending=10 total=10." in pend_text,
            f"rc={proc.returncode}",
        )
        fail_cli = copy_run(full, tmp, "cli_fail")
        write(fail_cli / "logs" / "zz_fail.log", "saves: RESULT FAIL reason=selftest\n")
        proc = run_script("device_run.py", "evaluate", fail_cli, "--full-startup", "--json")
        check("cli.evaluate_fail_exit2", proc.returncode == 2 and json.loads(proc.stdout)["overall"] == "fail", f"rc={proc.returncode}")
        proc = run_script("device_run.py", "signoff", fail_cli, "--strict", "--out", fail_cli / "signoff.md")
        fail_text = read(fail_cli / "signoff.md") if (fail_cli / "signoff.md").is_file() else ""
        check(
            "cli.signoff_strict_fail_exit2",
            proc.returncode == 2 and "Overall: **FAIL**" in fail_text,
            f"rc={proc.returncode}",
        )

        # ------------------------------------------------------------ telemetry / boot
        # missing milestone
        run = copy_run(full, tmp, "boot_missing")
        replace_in(run, "logs/telemetry.log", "MILESTONE name=package_ready seq=3 t_ms=210 delta_ms=90", "NOTMILESTONE name=package_ready seq=3 t_ms=210 delta_ms=90")
        ev = evaluate(run, full_startup=True)
        check("boot.missing_milestone_fail", gate(ev, "boot") == "fail" and "package_ready" in reasons(ev, "boot"), reasons(ev, "boot"))

        # order invalid: swap title_ready / interactive_ready lines (seq stays 4/5 -> order only)
        run = copy_run(full, tmp, "boot_order")
        text = read(run / "logs" / "telemetry.log").splitlines()
        idx4 = next(i for i, line in enumerate(text) if "name=title_ready " in line)
        idx5 = next(i for i, line in enumerate(text) if "name=interactive_ready " in line)
        text[idx4], text[idx5] = text[idx5], text[idx4]
        write(run / "logs" / "telemetry.log", "\n".join(text) + "\n")
        ev = evaluate(run, full_startup=True)
        check("boot.order_invalid_fail", gate(ev, "boot") == "fail" and "order" in reasons(ev, "boot"), reasons(ev, "boot"))

        # seq invalid
        run = copy_run(full, tmp, "boot_seq")
        replace_in(run, "logs/telemetry.log", "name=platform_ready seq=2", "name=platform_ready seq=5")
        ev = evaluate(run, full_startup=True)
        check("boot.seq_invalid_fail", gate(ev, "boot") == "fail" and "seq invalid" in reasons(ev, "boot"), reasons(ev, "boot"))

        # delta invalid
        run = copy_run(full, tmp, "boot_delta")
        replace_in(run, "logs/telemetry.log", "name=platform_ready seq=2 t_ms=120 delta_ms=120", "name=platform_ready seq=2 t_ms=120 delta_ms=130")
        ev = evaluate(run, full_startup=True)
        check(
            "boot.delta_inconsistent_fail",
            gate(ev, "boot") == "fail" and "delta" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # WARN milestone
        run = copy_run(full, tmp, "boot_warn")
        write(run / "logs" / "telemetry.log", telemetry_text([p + (0, "WARN ") if p[0] == "title_ready" else p for p in FULL_POINTS]))
        ev = evaluate(run, full_startup=True)
        check(
            "boot.warn_milestone_budget_fail",
            gate(ev, "boot") == "fail" and "over_budget" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # over_budget flag
        run = copy_run(full, tmp, "boot_over")
        write(run / "logs" / "telemetry.log", telemetry_text([p + (1,) if p[0] == "interactive_ready" else p for p in FULL_POINTS]))
        ev = evaluate(run, full_startup=True)
        check(
            "boot.over_budget_flag_fail",
            gate(ev, "boot") == "fail" and "over_budget" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # hard cap boundaries
        run = copy_run(full, tmp, "boot_caps_ok")
        write(
            run / "logs" / "telemetry.log",
            telemetry_text([
                ("process_start", 0),
                ("platform_ready", 400),
                ("package_ready", 650),
                ("title_ready", 2150),
                ("interactive_ready", 2850),
                ("startup_complete", 3000),
            ]),
        )
        ev = evaluate(run, full_startup=True)
        check("boot.hard_caps_at_limit_pass", gate(ev, "boot") == "pass" and gate(ev, "telemetry_fatal") == "pass", reasons(ev, "boot"))

        run = copy_run(full, tmp, "boot_caps_platform")
        write(
            run / "logs" / "telemetry.log",
            telemetry_text([
                ("process_start", 0),
                ("platform_ready", 401),
                ("package_ready", 402),
                ("title_ready", 403),
                ("interactive_ready", 404),
                ("startup_complete", 405),
            ]),
        )
        ev = evaluate(run, full_startup=True)
        check(
            "boot.platform_ready_cap_fail",
            gate(ev, "boot") == "fail" and "platform_ready" in reasons(ev, "boot") and "exceeds hard cap 400" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        run = copy_run(full, tmp, "boot_caps_startup")
        write(
            run / "logs" / "telemetry.log",
            telemetry_text([
                ("process_start", 0),
                ("platform_ready", 100),
                ("package_ready", 200),
                ("title_ready", 500),
                ("interactive_ready", 800),
                ("startup_complete", 3001),
            ]),
        )
        ev = evaluate(run, full_startup=True)
        check(
            "boot.startup_complete_cap_fail",
            gate(ev, "boot") == "fail" and "startup_complete" in reasons(ev, "boot") and "exceeds hard cap 3000" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # empty telemetry
        run = copy_run(full, tmp, "boot_empty")
        write(run / "logs" / "telemetry.log", "")
        ev = evaluate(run, full_startup=True)
        check("boot.empty_telemetry_fail", gate(ev, "boot") == "fail" and "no telemetry records" in reasons(ev, "boot"), reasons(ev, "boot"))

        # malformed telemetry line
        run = copy_run(full, tmp, "boot_parse_err")
        with open(run / "logs" / "telemetry.log", "a", encoding="utf-8", newline="\n") as handle:
            handle.write("garbage telemetry: not a record\n")
        ev = evaluate(run, full_startup=True)
        check(
            "boot.parse_error_fail",
            gate(ev, "boot") == "fail" and gate(ev, "telemetry_fatal") == "fail" and "unparseable" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # fatal in telemetry
        run = copy_run(full, tmp, "boot_fatal")
        with open(run / "logs" / "telemetry.log", "a", encoding="utf-8", newline="\n") as handle:
            handle.write(markers["telemetry.fatal"]["sample"] + "\n")
        ev = evaluate(run, full_startup=True)
        check(
            "boot.fatal_record_fail",
            gate(ev, "boot") == "fail" and gate(ev, "telemetry_fatal") == "fail" and "FATAL" in reasons(ev, "boot"),
            f"boot={reasons(ev, 'boot')} telemetry={reasons(ev, 'telemetry_fatal')}",
        )

        # last session only
        run = copy_run(full, tmp, "boot_sessions")
        old_session = telemetry_text([
            ("process_start", 0),
            ("platform_ready", 5000, 1),
            ("package_ready", 5001),
            ("title_ready", 5002),
            ("interactive_ready", 5003),
            ("startup_complete", 5004),
        ]) + markers["telemetry.fatal"]["sample"] + "\n"
        write(run / "logs" / "telemetry.log", old_session + read(run / "logs" / "telemetry.log"))
        ev = evaluate(run, full_startup=True)
        check(
            "boot.last_session_only_pass",
            gate(ev, "boot") == "pass" and gate(ev, "telemetry_fatal") == "pass",
            f"boot={reasons(ev, 'boot')} telemetry={reasons(ev, 'telemetry_fatal')}",
        )
        # malformed line in an earlier session still fails (bad_lines is whole-file)
        run = copy_run(full, tmp, "boot_badline_old")
        write(run / "logs" / "telemetry.log", old_session + "garbage telemetry: old\n" + read(run / "logs" / "telemetry.log"))
        ev = evaluate(run, full_startup=True)
        check(
            "boot.malformed_line_anywhere_fails",
            gate(ev, "boot") == "fail" and "unparseable" in reasons(ev, "boot"),
            reasons(ev, "boot"),
        )

        # klog fallback + telemetry.log preference
        run = copy_run(full, tmp, "boot_klog")
        (run / "logs" / "telemetry.log").rename(run / "logs" / "klog.txt")
        ev = evaluate(run, full_startup=True, require_manifest=False)
        check(
            "telemetry.klog_txt_fallback",
            gate(ev, "boot") == "pass" and gate(ev, "telemetry_fatal") == "pass",
            f"boot={reasons(ev, 'boot')} file={ev['telemetry_file']}",
        )
        run = copy_run(full, tmp, "boot_prefer_telemetry")
        write(run / "logs" / "klog.log", "garbage telemetry: invalid klog\n")
        ev = evaluate(run, full_startup=True, require_manifest=False)
        check(
            "telemetry.prefer_telemetry_log",
            gate(ev, "boot") == "pass" and ev["telemetry_file"] == "logs/telemetry.log",
            f"file={ev['telemetry_file']} boot={reasons(ev, 'boot')}",
        )
        (run / "logs" / "telemetry.log").unlink()
        ev = evaluate(run, full_startup=True, require_manifest=False)
        check(
            "telemetry.klog_fallback_used_when_telemetry_missing",
            ev["telemetry_file"] == "logs/klog.log" and gate(ev, "boot") == "fail",
            f"file={ev['telemetry_file']} boot={reasons(ev, 'boot')}",
        )

        # ------------------------------------------------------------ telemetry_fatal / memory / frames
        run = copy_run(full, tmp, "frame_over")
        replace_in(run, "logs/telemetry.log", "fps=60.24 over_budget=0", "fps=20.00 over_budget=2")
        ev_nonstrict = evaluate(run, full_startup=True, strict_frames=False)
        ev_strict = evaluate(run, full_startup=True, strict_frames=True)
        check(
            "fatal.frame_over_budget_nonstrict_pass",
            gate(ev_nonstrict, "telemetry_fatal") == "pass" and gate(ev_strict, "telemetry_fatal") == "fail",
            f"nonstrict={gate(ev_nonstrict, 'telemetry_fatal')} strict={gate(ev_strict, 'telemetry_fatal')}",
        )

        run = copy_run(full, tmp, "mem_total")
        over_bytes = (2496 + 1) * 1024 * 1024
        replace_in(run, "logs/telemetry.log", "peak_bytes=192937984", f"peak_bytes={over_bytes}")
        ev = evaluate(run, full_startup=True)
        ev_raised = evaluate(run, full_startup=True, memory_cap_mib=4096)
        check(
            "fatal.memory_total_over_cap",
            gate(ev, "telemetry_fatal") == "fail" and "MEMORY_TOTAL" in reasons(ev, "telemetry_fatal") and gate(ev_raised, "telemetry_fatal") == "pass",
            f"default={gate(ev, 'telemetry_fatal')} raised={gate(ev_raised, 'telemetry_fatal')}",
        )

        run = copy_run(full, tmp, "mem_cat")
        cat_over = (1024 + 1) * 1024 * 1024
        replace_in(run, "logs/telemetry.log", "category=textures current_bytes=50331648 peak_bytes=67108864", f"category=textures current_bytes=50331648 peak_bytes={cat_over}")
        ev = evaluate(run, full_startup=True)
        check(
            "fatal.memory_category_over_cap",
            gate(ev, "telemetry_fatal") == "fail" and "textures" in reasons(ev, "telemetry_fatal"),
            reasons(ev, "telemetry_fatal"),
        )

        run = copy_run(full, tmp, "mem_unknown")
        replace_in(run, "logs/telemetry.log", "category=textures current_bytes=50331648 peak_bytes=67108864", f"category=mystery current_bytes=1 peak_bytes={10 * 1024 * 1024 * 1024}")
        ev = evaluate(run, full_startup=True)
        check("fatal.memory_unknown_category_allowed", gate(ev, "telemetry_fatal") == "pass", reasons(ev, "telemetry_fatal"))

        # fatal_injection optional / valid / malformed
        run = copy_run(full, tmp, "inj_absent")
        (run / "logs" / "fatal_injection.log").unlink()
        ev = evaluate(run, full_startup=True)
        check("fatal.injection_optional", gate(ev, "telemetry_fatal") == "pass", reasons(ev, "telemetry_fatal"))
        run = copy_run(full, tmp, "inj_bad")
        write(run / "logs" / "fatal_injection.log", "something went wrong\n")
        ev = evaluate(run, full_startup=True)
        check(
            "fatal.injection_malformed_fail",
            gate(ev, "telemetry_fatal") == "fail" and "fatal_injection.log" in reasons(ev, "telemetry_fatal"),
            reasons(ev, "telemetry_fatal"),
        )
        run = copy_run(full, tmp, "inj_nested")
        (run / "logs" / "fatal_injection.log").rename(run / "logs" / "nested.log")
        (run / "logs" / "captures2").mkdir(exist_ok=True)
        (run / "logs" / "captures2" / "fatal_injection.log").write_text("bogus\n", encoding="utf-8")
        ev = evaluate(run, full_startup=True)
        check("fatal.injection_found_by_basename", gate(ev, "telemetry_fatal") == "fail", reasons(ev, "telemetry_fatal"))

        # ------------------------------------------------------------ subsystem markers
        run = copy_run(full, tmp, "gnm_missing_pass")
        remove_line_containing(run, "logs/firstlight.log", "RESULT PASS")
        ev = evaluate(run, full_startup=True)
        check("gnm.missing_pass_fail", gate(ev, "gnm_firstlight") == "fail" and "missing required marker" in reasons(ev, "gnm_firstlight"), reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_missing_frame")
        remove_line_containing(run, "logs/firstlight.log", "presented")
        ev = evaluate(run, full_startup=True)
        check("gnm.missing_frame_fail", gate(ev, "gnm_firstlight") == "fail" and "presented" in reasons(ev, "gnm_firstlight"), reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_rejected")
        replace_in(run, "logs/firstlight.log", "rejected=0", "rejected=1")
        ev = evaluate(run, full_startup=True)
        check("gnm.rejected_nonzero_fail", gate(ev, "gnm_firstlight") == "fail" and "presented" in reasons(ev, "gnm_firstlight"), reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_failed")
        write(run / "logs" / "firstlight_extra.log", "first-light: Renderer::initialize(Ps4Gcm 1920x1080) failed: missing shader binary\n")
        ev = evaluate(run, full_startup=True)
        check("gnm.failed_line_fail", gate(ev, "gnm_firstlight") == "fail" and "failure marker" in reasons(ev, "gnm_firstlight"), reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_bad_png")
        (run / "captures" / "gnm_firstlight.png").write_bytes(b"not a png")
        ev = evaluate(run, full_startup=True)
        check("gnm.bad_capture_magic_fail", gate(ev, "gnm_firstlight") == "fail" and "invalid capture" in reasons(ev, "gnm_firstlight"), reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_jpeg")
        (run / "captures" / "gnm_firstlight.png").unlink()
        (run / "captures" / "gnm_firstlight.jpg").write_bytes(JPEG)
        ev = evaluate(run, full_startup=True)
        check("gnm.jpeg_capture_accepted", gate(ev, "gnm_firstlight") == "pass", reasons(ev, "gnm_firstlight"))

        run = copy_run(full, tmp, "gnm_nested_capture")
        (run / "captures" / "gnm_firstlight.png").unlink()
        (run / "captures" / "screens").mkdir()
        (run / "captures" / "screens" / "gnm_firstlight.png").write_bytes(PNG)
        ev = evaluate(run, full_startup=True)
        check("gnm.capture_matched_by_basename_in_subdir", gate(ev, "gnm_firstlight") == "pass", reasons(ev, "gnm_firstlight"))

        # ui2d: vs ui_2d: namespace mismatch
        run = copy_run(full, tmp, "ui2d_namespace_pending")
        write(run / "logs" / "ui_2d.log", "ui2d: RESULT PASS\n")
        (run / "captures" / "ui_2d.png").unlink()
        ev = evaluate(run, full_startup=True)
        check(
            "ui2d.namespace_mismatch_stays_pending",
            gate(ev, "ui_2d") == "pending",
            f"status={gate(ev, 'ui_2d')} reasons={reasons(ev, 'ui_2d')}",
        )
        run = copy_run(full, tmp, "ui2d_namespace_capture")
        write(run / "logs" / "ui_2d.log", "ui2d: RESULT PASS\n")
        ev = evaluate(run, full_startup=True)
        check(
            "ui2d.namespace_mismatch_with_capture_fails",
            gate(ev, "ui_2d") == "fail" and "missing required marker" in reasons(ev, "ui_2d"),
            reasons(ev, "ui_2d"),
        )
        run = copy_run(full, tmp, "ui_2d_fail_failed")
        write(run / "logs" / "ui_2d.log", "ui_2d: RESULT PASS\nui_2d: renderFrame(0) failed: backend error\n")
        ev = evaluate(run, full_startup=True)
        check("ui2d.canonical_failed_fails", gate(ev, "ui_2d") == "fail" and "failure marker" in reasons(ev, "ui_2d"), reasons(ev, "ui_2d"))
        run = copy_run(full, tmp, "ui_2d_bad_capture")
        (run / "captures" / "ui_2d.png").write_bytes(b"GIF89a")
        ev = evaluate(run, full_startup=True)
        check("ui2d.bad_capture_magic_fail", gate(ev, "ui_2d") == "fail" and "invalid capture" in reasons(ev, "ui_2d"), reasons(ev, "ui_2d"))

        # video-smoke: vs video: namespace mismatch
        run = copy_run(full, tmp, "vsmoke_pending")
        remove_line_containing(run, "logs/probe.log", "video: RESULT PASS")
        write(run / "logs" / "video_smoke.log", "video-smoke: RESULT PASS\n")
        (run / "captures" / "video.png").unlink()
        ev = evaluate(run, full_startup=True)
        check(
            "video.smoke_namespace_stays_pending",
            gate(ev, "video") == "pending",
            f"status={gate(ev, 'video')} reasons={reasons(ev, 'video')}",
        )
        run = copy_run(full, tmp, "vsmoke_capture")
        remove_line_containing(run, "logs/probe.log", "video: RESULT PASS")
        write(run / "logs" / "video_smoke.log", "video-smoke: RESULT PASS\n")
        ev = evaluate(run, full_startup=True)
        check(
            "video.smoke_namespace_with_capture_fails",
            gate(ev, "video") == "fail" and "missing required marker" in reasons(ev, "video"),
            reasons(ev, "video"),
        )
        run = copy_run(full, tmp, "video_failed_text")
        write(run / "logs" / "video_extra.log", "video: decode failed: unsupported profile\n")
        ev = evaluate(run, full_startup=True)
        check("video.failed_text_fail", gate(ev, "video") == "fail" and "failure marker" in reasons(ev, "video"), reasons(ev, "video"))
        run = copy_run(full, tmp, "video_mp4")
        (run / "captures" / "video.png").unlink()
        (run / "captures" / "video_clip.mp4").write_bytes(MP4)
        ev = evaluate(run, full_startup=True)
        check("video.mp4_capture_accepted", gate(ev, "video") == "pass", reasons(ev, "video"))
        run = copy_run(full, tmp, "video_bad_mp4")
        (run / "captures" / "video.png").unlink()
        (run / "captures" / "video_clip.mp4").write_bytes(b"\x00\x00\x00\x18junk" + b"\x00" * 8)
        ev = evaluate(run, full_startup=True)
        check("video.bad_mp4_capture_fail", gate(ev, "video") == "fail" and "invalid capture" in reasons(ev, "video"), reasons(ev, "video"))

        # audio token boundary/failure
        run = copy_run(full, tmp, "audio_boundary")
        replace_in(run, "logs/probe.log", "open=true", "reopen=true")
        ev = evaluate(run, full_startup=True)
        check(
            "audio.token_boundary_prefix_not_accepted",
            gate(ev, "audio") == "fail" and "open=true" in reasons(ev, "audio"),
            reasons(ev, "audio"),
        )
        run = copy_run(full, tmp, "audio_nonzero")
        replace_in(run, "logs/probe.log", "deviceErrors=0", "deviceErrors=1")
        ev = evaluate(run, full_startup=True)
        check("audio.device_errors_nonzero_fail", gate(ev, "audio") == "fail", reasons(ev, "audio"))
        run = copy_run(full, tmp, "audio_double_zero")
        replace_in(run, "logs/probe.log", "deviceErrors=0", "deviceErrors=00")
        ev = evaluate(run, full_startup=True)
        check("audio.device_errors_double_zero_fail", gate(ev, "audio") == "fail", reasons(ev, "audio"))
        run = copy_run(full, tmp, "audio_underscore")
        replace_in(run, "logs/probe.log", "deviceErrors=0", "device_errors=0")
        ev = evaluate(run, full_startup=True)
        check("audio.underscore_key_does_not_satisfy", gate(ev, "audio") == "fail" and "deviceErrors=0" in reasons(ev, "audio"), reasons(ev, "audio"))
        run = copy_run(full, tmp, "audio_fail")
        write(run / "logs" / "audio_fail.log", "audio: RESULT FAIL reason=selftest\n")
        ev = evaluate(run, full_startup=True)
        check("audio.result_fail_marker_fail", gate(ev, "audio") == "fail" and "failure marker" in reasons(ev, "audio"), reasons(ev, "audio"))
        run = copy_run(full, tmp, "audio_missing_token")
        replace_in(run, "logs/probe.log", " channels=2", "")
        ev = evaluate(run, full_startup=True)
        check("audio.missing_token_fail", gate(ev, "audio") == "fail" and "channels=2" in reasons(ev, "audio"), reasons(ev, "audio"))

        # save singular namespace
        run = copy_run(full, tmp, "save_singular")
        replace_in(run, "logs/saves.log", "saves: RESULT PASS", "save: RESULT PASS")
        ev = evaluate(run, full_startup=True)
        check("saves.singular_save_namespace_pass", gate(ev, "saves") == "pass", reasons(ev, "saves"))
        run = copy_run(full, tmp, "save_missing")
        (run / "logs" / "saves.log").unlink()
        ev = evaluate(run, full_startup=True)
        check("saves.missing_evidence_pending", gate(ev, "saves") == "pending", reasons(ev, "saves"))

        # systematic: every fail marker fails its gate
        marker_files = {
            "firstlight": "logs/firstlight.log",
            "ui_2d": "logs/ui_2d.log",
            "audio": "logs/probe.log",
            "video": "logs/probe.log",
            "pad": "logs/probe.log",
            "saves": "logs/saves.log",
            "console_commands": "logs/console_commands.log",
            "cleanup": "logs/probe.log",
        }
        gate_by_marker_gate = {}
        for gate_entry in spec["gates"]:
            for mid in gate_entry.get("marker_ids", []):
                gate_by_marker_gate[mid] = gate_entry["id"]
        fail_markers = [m for m in spec["markers"] if m["kind"] == "fail"]
        for marker in fail_markers:
            mid = marker["id"]
            target_gate = gate_by_marker_gate.get(mid)
            if target_gate == "telemetry_fatal":
                target_rel = "logs/telemetry.log"
            else:
                target_rel = marker_files.get(target_gate, "logs/probe.log")
            run = copy_run(full, tmp, "failmark_" + mid.replace(".", "_"))
            with open(run / target_rel, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(marker["sample"] + "\n")
            ev = evaluate(run, full_startup=True, strict_frames=True)
            status = "error" if target_gate is None else gate(ev, target_gate)
            check(
                f"fail_marker.{mid}",
                status == "fail",
                f"gate={target_gate} status={status} reasons={reasons(ev, target_gate) if target_gate else ''}",
            )

        # systematic: every required audio token is necessary
        for marker in [m for m in spec["markers"] if m["kind"] == "required_token"]:
            token = marker["token"]
            run = copy_run(full, tmp, "tok_" + marker["id"].replace(".", "_"))
            replace_in(run, "logs/probe.log", token, token + "X")
            ev = evaluate(run, full_startup=True)
            check(
                f"required_token.{marker['id']}",
                gate(ev, "audio") == "fail" and token in reasons(ev, "audio"),
                f"status={gate(ev, 'audio')} reasons={reasons(ev, 'audio')}",
            )

        # systematic: removing a pass marker sample stops the gate passing
        for marker in [m for m in spec["markers"] if m["kind"] == "pass" and m["id"] != "fatal_injection.marker"]:
            mid = marker["id"]
            target_gate = gate_by_marker_gate.get(mid)
            run = copy_run(full, tmp, "passmark_" + mid.replace(".", "_"))
            removed = False
            for log_path in sorted((run / "logs").glob("*.log")):
                if marker["sample"] in read(log_path):
                    lines = [line for line in read(log_path).splitlines() if marker["sample"] not in line]
                    write(log_path, "\n".join(lines) + "\n")
                    removed = True
                    break
            ev = evaluate(run, full_startup=True)
            status = gate(ev, target_gate) if target_gate else "error"
            check(
                f"pass_marker_removed.{mid}",
                removed and status != "pass",
                f"removed={removed} gate={target_gate} status={status}",
            )

        # ------------------------------------------------------------ manifest
        proc = run_script("evidence_manifest.py", full, "--verify", "--json")
        verify_ok = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
        check("manifest.cli_verify_pass_exit0", proc.returncode == 0 and verify_ok.get("ok") is True, f"rc={proc.returncode} ok={verify_ok.get('ok')}")

        run = copy_run(full, tmp, "manifest_tamper")
        with open(run / "logs" / "ui_2d.log", "a", encoding="utf-8", newline="\n") as handle:
            handle.write("ui_2d: extra line\n")
        proc = run_script("evidence_manifest.py", run, "--verify", "--json")
        vt = json.loads(proc.stdout)
        ev = evaluate(run, full_startup=True, require_manifest=True)
        check(
            "manifest.tamper_fails_verify_and_eval",
            proc.returncode == 2
            and vt["ok"] is False
            and any(m.get("path") == "logs/ui_2d.log" for m in vt["mismatched"])
            and ev["manifest"]["status"] == "failed"
            and ev["overall"] == "fail",
            f"rc={proc.returncode} mismatched={[m.get('path') for m in vt.get('mismatched', [])]}",
        )

        run = copy_run(full, tmp, "manifest_extra")
        write(run / "logs" / "extra.log", "unlisted\n")
        proc = run_script("evidence_manifest.py", run, "--verify", "--json")
        ve = json.loads(proc.stdout)
        check(
            "manifest.extra_file_fails",
            proc.returncode == 2 and ve["ok"] is False and "logs/extra.log" in ve["extra"],
            f"rc={proc.returncode} extra={ve.get('extra')}",
        )

        run = copy_run(full, tmp, "manifest_missing_file")
        (run / "logs" / "saves.log").unlink()
        proc = run_script("evidence_manifest.py", run, "--verify", "--json")
        vm = json.loads(proc.stdout)
        check(
            "manifest.missing_file_fails",
            proc.returncode == 2 and vm["ok"] is False and "logs/saves.log" in vm["missing"],
            f"rc={proc.returncode} missing={vm.get('missing')}",
        )

        run = copy_run(full, tmp, "manifest_controls")
        write(run / "run_record.json", "{}\n")
        write(run / "checklist.md", "# checklist\n")
        write(run / "signoff.md", "# signoff\n")
        proc = run_script("evidence_manifest.py", run, "--verify", "--json")
        check(
            "manifest.root_control_files_excluded",
            proc.returncode == 0 and json.loads(proc.stdout).get("ok") is True,
            f"rc={proc.returncode}",
        )
        write(run / "logs" / "run_record.json", "{}\n")
        proc = run_script("evidence_manifest.py", run, "--verify", "--json")
        vn = json.loads(proc.stdout)
        check(
            "manifest.nested_control_name_is_hashed",
            proc.returncode == 2 and "logs/run_record.json" in vn["extra"],
            f"rc={proc.returncode} extra={vn.get('extra')}",
        )

        run = copy_run(full, tmp, "manifest_removed")
        (run / "evidence_manifest.json").unlink()
        ev_no = evaluate(run, full_startup=True, strict_frames=True, require_manifest=False)
        ev_req = evaluate(run, full_startup=True, strict_frames=True, require_manifest=True)
        check(
            "manifest.missing_without_require_is_pending",
            ev_no["overall"] == "pending" and ev_no["summary"] == {"pass": 10, "fail": 0, "pending": 0, "total": 10} and ev_no["manifest"]["status"] == "missing",
            f"overall={ev_no['overall']} summary={ev_no['summary']}",
        )
        check(
            "manifest.missing_with_require_is_fail",
            ev_req["overall"] == "fail" and ev_req["summary"]["pass"] == 10,
            f"overall={ev_req['overall']} summary={ev_req['summary']}",
        )
        run = copy_run(full, tmp, "manifest_rebuild")
        write(run / "logs" / "ui_2d.log", "ui_2d: RESULT PASS\n")
        rebuild_manifest(run)
        ev = evaluate(run, full_startup=True, require_manifest=True)
        check(
            "manifest.rebuild_after_edit_ok",
            ev["overall"] == "pass" and ev["manifest"]["status"] == "ok",
            f"overall={ev['overall']} manifest={ev['manifest']['status']}",
        )

        # ------------------------------------------------------------ probe classifier
        probe_text = dm.emit_probe_text(spec)
        analysis = probe_run.analyze_text(probe_text)
        check(
            "probe.canonical_text_classifies_hardware_pass",
            analysis["classification"] == "hardware-pass"
            and analysis["hardware_evidence"] is True
            and not analysis["issues"],
            f"classification={analysis['classification']} issues={analysis['issues']}",
        )
        offline_text = (
            "probe: schema=dgps4.probe.v1\n"
            "probe: mode=offline platform=windows-host device_backends=0 skip_video=0\n"
            "probe: offline audio PASS\n"
            "probe: offline pad PASS\n"
            "probe: offline video PASS\n"
            "probe: offline cleanup PASS\n"
            "probe: RESULT PASS\n"
        )
        analysis = probe_run.analyze_text(offline_text)
        check(
            "probe.offline_is_non_evidence",
            analysis["classification"] == "offline-non-evidence"
            and analysis["hardware_evidence"] is False
            and analysis["marker_leak"] is False,
            f"classification={analysis['classification']} leak={analysis['marker_leak']}",
        )
        refusal = (
            "probe: schema=dgps4.probe.v1\n"
            "probe: mode=offline platform=windows-host device_backends=0 skip_video=0\n"
            "probe: RESULT FAIL reason=device-backends-unavailable\n"
        )
        analysis = probe_run.analyze_text(refusal)
        check(
            "probe.host_refusal_is_non_evidence",
            analysis["hardware_evidence"] is False and analysis["classification"] != "hardware-pass",
            f"classification={analysis['classification']}",
        )

        # ------------------------------------------------------------ synthetic safety / static
        check(
            "safety.synthetic_disclaimer",
            all(
                "SYNTHETIC" in read(path)
                for path in [full / "SYNTHETIC_FIXTURE.txt", full / "evidence_manifest.json"]
            ),
            "synthetic fixtures must carry explicit non-evidence labels",
        )
        emit_dir = tmp / "emit_refuse_nonempty"
        emit_dir.mkdir()
        write(emit_dir / "existing.txt", "x\n")
        proc = run_script("device_markers.py", "emit", "--out", emit_dir)
        check("cli.emit_refuses_nonempty_without_force", proc.returncode == 1 and not (emit_dir / "logs").exists(), f"rc={proc.returncode}")

        ascii_ok = True
        compile_ok = True
        for script_name in ("device_markers.py", "marker_selftest.py"):
            raw = (HERE / script_name).read_bytes()
            try:
                text = raw.decode("ascii")
            except UnicodeDecodeError:
                ascii_ok = False
                continue
            try:
                compile(text, script_name, "exec")
            except SyntaxError:
                compile_ok = False
        check("static.ascii_and_syntax", ascii_ok and compile_ok, f"ascii={ascii_ok} compile={compile_ok}")

        # ensure markers dict is used (spec marker IDs align with fail markers tested)
        check(
            "spec.marker_count_stable",
            len(markers) == len(spec["markers"]) and len(fail_markers) == 18,
            f"markers={len(markers)} fail_markers={len(fail_markers)}",
        )

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nMARKER-SELFTEST {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    if failed:
        print("FAILED: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
