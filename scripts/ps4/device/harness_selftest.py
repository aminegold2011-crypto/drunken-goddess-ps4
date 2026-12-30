#!/usr/bin/env python3
"""Offline self-test for emulator_probe.py and hw_run.py.

Uses loopback mock GoldHEN services (reused from selftest.py: mock FTP, mock
loader HTTP /status, mock TCP Klog sender, mock ps4debug) and synthetic
fixtures in temporary directories.  No PS4 hardware, emulator, network, or
credentials are used.  Synthetic fixtures only exercise the tooling; they are
never hardware evidence and must not be committed as console results.

Usage:
  python scripts/ps4/device/harness_selftest.py [--json]
"""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import hw_run as hw_run_mod  # noqa: E402
import selftest as device_selftest  # noqa: E402

SCHEMA_SELFTEST = "dgps4.harness_selftest.v1"
PYTHON = sys.executable or "python"
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
KLOG_LINES = (
    "2026-12-30T00:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=100 delta_ms=100 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=300 delta_ms=200 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:01Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=600 delta_ms=300 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:01Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=1000 delta_ms=400 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:01Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=1200 delta_ms=200 frames=0 mem_total_bytes=0 over_budget=0\n"
    "2026-12-30T00:00:02Z [INFO ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=8.000 min_ms=7.000 p50_ms=8.000 p95_ms=12.000 p99_ms=14.000 max_ms=15.000 fps=60.00 over_budget=0 budget_ms=16.667\n"
).encode("ascii")


def run_script(script: Path, args: list[object], timeout: float = 120.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PYTHON, str(script)] + [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def parse_json(text: str) -> Any | None:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None


def wait_for(predicate, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


def selftest(json_output: bool = False) -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        checks.append((name, bool(condition), detail))

    hw_script = HERE / "hw_run.py"
    emu_script = HERE / "emulator_probe.py"

    # static checks on the new scripts (ASCII + syntax)
    ascii_ok = True
    compile_ok = True
    for name in ("emulator_probe.py", "hw_run.py", "harness_selftest.py"):
        path = HERE / name
        raw = path.read_bytes()
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError:
            ascii_ok = False
            continue
        try:
            compile(text, str(path), "exec")
        except SyntaxError:
            compile_ok = False
    check("static:ascii", ascii_ok)
    check("static:syntax", compile_ok)

    # help / CLI smoke
    p_help = run_script(hw_script, ["--help"], timeout=20)
    p_emu_help = run_script(emu_script, ["--help"], timeout=20)
    check("cli:hw_run_help", p_help.returncode == 0 and "goldhen" in p_help.stdout, p_help.stderr)
    check("cli:emulator_probe_help", p_emu_help.returncode == 0 and "host" in p_emu_help.stdout, p_emu_help.stderr)

    # emulator_probe's own offline selftest
    p_emu = run_script(emu_script, ["selftest", "--json"], timeout=90)
    emu_json = parse_json(p_emu.stdout)
    check(
        "emulator_probe:selftest",
        p_emu.returncode == 0
        and isinstance(emu_json, dict)
        and emu_json.get("passed") == emu_json.get("total")
        and emu_json.get("total", 0) >= 15,
        p_emu.stderr + p_emu.stdout[-300:],
    )

    ftp_state = device_selftest.MockFtpState()
    ftp_state.add_file(
        "/user/av_contents/photo/GAME/CUSA00001/20261230_010000_aaaaaaaa.png", PNG_1X1
    )
    ftp_server = device_selftest.MockFtpServer(ftp_state)
    ftp_thread = threading.Thread(
        target=ftp_server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    )
    ftp_thread.start()
    loader = device_selftest.MockPayloadHttp()
    klog_sink = device_selftest.MockTcpSink(send_bytes=KLOG_LINES)
    dbg = device_selftest.MockPs4Debug()

    try:
        with tempfile.TemporaryDirectory(prefix="dg_hw_selftest_") as tmp_name:
            tmp = Path(tmp_name)
            probe_ports = f"{ftp_server.port},{klog_sink.port},{loader.port},{dbg.port}"
            pkg_path = tmp / "pkg.bin"
            pkg_bytes = b"synthetic-pkg-fixture-not-a-game-package"
            pkg_path.write_bytes(pkg_bytes)
            pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()

            # preflight dry-run writes nothing
            absent = tmp / "absent_run"
            proc = run_script(
                hw_script,
                [
                    "preflight",
                    "192.0.2.10",
                    "--run-dir",
                    absent,
                    "--run-id",
                    "pre1",
                    "--dry-run",
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            check(
                "preflight:dry_run_no_files",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("dry_run") is True
                and not absent.exists(),
                proc.stderr,
            )

            # preflight live against loopback mocks
            run1 = tmp / "run1"
            proc = run_script(
                hw_script,
                [
                    "preflight",
                    "127.0.0.1",
                    "--run-dir",
                    run1,
                    "--run-id",
                    "run1",
                    "--probe-ports",
                    probe_ports,
                    "--loader-port",
                    loader.port,
                    "--loader-timeout",
                    "2",
                    "--timeout",
                    "1",
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            reachable = set(data.get("probe", {}).get("reachable_ports", [])) if isinstance(data, dict) else set()
            check(
                "preflight:live_ok",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("ok") is True
                and {ftp_server.port, klog_sink.port, loader.port}.issubset(reachable)
                and (run1 / "preflight" / "preflight.json").is_file()
                and (run1 / "preflight" / "probe.json").is_file()
                and (run1 / "preflight" / "loader_status.json").is_file()
                and (run1 / "run_record.json").is_file(),
                proc.stdout[-500:] + proc.stderr,
            )
            loader_json = parse_json(
                (run1 / "preflight" / "loader_status.json").read_text(encoding="utf-8")
            ) if (run1 / "preflight" / "loader_status.json").is_file() else None
            check(
                "preflight:loader_status_parsed",
                isinstance(loader_json, dict) and loader_json.get("status") == "ready",
                str(loader_json),
            )
            check(
                "preflight:loader_ok_flag",
                isinstance(data, dict)
                and data.get("loader_status", {}).get("ok") is True,
                str(data.get("loader_status") if isinstance(data, dict) else data),
            )

            # preflight rejects reusing a run dir with a different run_id
            mismatch_dir = tmp / "run_mismatch"
            p_init = run_script(
                HERE / "device_run.py",
                ["init-run", mismatch_dir, "--run-id", "other", "--host", "127.0.0.1", "--json"],
            )
            proc = run_script(
                hw_script,
                [
                    "preflight",
                    "127.0.0.1",
                    "--run-dir",
                    mismatch_dir,
                    "--run-id",
                    "run1",
                    "--probe-ports",
                    probe_ports,
                    "--loader-port",
                    loader.port,
                    "--skip-loader-status",
                    "--json",
                ],
            )
            data_mm = parse_json(proc.stdout)
            check(
                "preflight:run_id_mismatch_rejected",
                p_init.returncode == 0
                and proc.returncode == 2
                and isinstance(data_mm, dict)
                and data_mm.get("ok") is False
                and "belongs to run_id" in str(data_mm.get("error", ""))
                and not (mismatch_dir / "preflight").exists(),
                proc.stderr + proc.stdout[-300:],
            )

            # live capture rejects a path-like canonical name before any I/O
            proc = run_script(
                hw_script,
                [
                    "capture",
                    "127.0.0.1",
                    "--run-dir",
                    run1,
                    "--run-id",
                    "run1",
                    "--seconds",
                    "1",
                    "--media",
                    "photo",
                    "--canonical-name",
                    "../escape.png",
                    "--anonymous",
                    "--json",
                ],
            )
            check(
                "capture:canonical_path_traversal_rejected",
                proc.returncode == 1 and not (tmp / "escape.png").exists(),
                proc.stderr + proc.stdout[-300:],
            )

            # mark dry-run and live
            proc = run_script(
                hw_script,
                ["mark", "192.0.2.10", "--text", "DGPS4 dry marker", "--dry-run", "--json"],
            )
            data = parse_json(proc.stdout)
            check(
                "mark:dry_run",
                proc.returncode == 0 and isinstance(data, dict) and data.get("dry_run") is True,
                proc.stderr,
            )
            marker_text = "DGPS4 run1 boot"
            proc = run_script(
                hw_script,
                [
                    "mark",
                    "127.0.0.1",
                    "--port",
                    dbg.port,
                    "--text",
                    marker_text,
                    "--run-dir",
                    run1,
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            wait_for(lambda: any(text == marker_text.encode() for _typ, text in dbg.notifies), 2.0)
            check(
                "mark:live_ps4debug",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("ok") is True
                and any(text == marker_text.encode() for _typ, text in dbg.notifies)
                and (run1 / "markers.jsonl").is_file(),
                proc.stdout[-400:] + proc.stderr,
            )

            # stage-pkg dry-run and live over mock FTP
            remote_pkg = "/data/pkg/pkg.bin"
            proc = run_script(
                hw_script,
                [
                    "stage-pkg",
                    "127.0.0.1",
                    pkg_path,
                    "--remote-path",
                    remote_pkg,
                    "--ftp-port",
                    ftp_server.port,
                    "--anonymous",
                    "--dry-run",
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            check(
                "stage:dry_run",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("dry_run") is True
                and data.get("sha256") == pkg_sha
                and remote_pkg not in ftp_state.files,
                proc.stderr,
            )
            proc = run_script(
                hw_script,
                [
                    "stage-pkg",
                    "127.0.0.1",
                    pkg_path,
                    "--remote-path",
                    remote_pkg,
                    "--ftp-port",
                    ftp_server.port,
                    "--anonymous",
                    "--run-dir",
                    run1,
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            check(
                "stage:live_ftp_upload",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("ok") is True
                and ftp_state.files.get(remote_pkg) == pkg_bytes
                and (run1 / "staging" / "stage_pkg.json").is_file(),
                proc.stdout[-400:] + proc.stderr,
            )

            # capture dry-run writes nothing
            absent_capture = tmp / "absent_capture"
            proc = run_script(
                hw_script,
                [
                    "capture",
                    "192.0.2.10",
                    "--run-dir",
                    absent_capture,
                    "--run-id",
                    "cap1",
                    "--seconds",
                    "5",
                    "--media",
                    "photo",
                    "--anonymous",
                    "--dry-run",
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            check(
                "capture:dry_run_no_files",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("dry_run") is True
                and not absent_capture.exists(),
                proc.stderr,
            )

            # full one-command goldhen workflow against mocks
            run_gold = tmp / "run_gold"
            archive = tmp / "run_gold_evidence.zip"
            proc = run_script(
                hw_script,
                [
                    "goldhen",
                    "127.0.0.1",
                    "--run-dir",
                    run_gold,
                    "--run-id",
                    "gold1",
                    "--probe-ports",
                    probe_ports,
                    "--loader-port",
                    loader.port,
                    "--loader-timeout",
                    "2",
                    "--timeout",
                    "1",
                    "--pkg",
                    pkg_path,
                    "--remote-path",
                    "/data/pkg/gold.pkg",
                    "--ftp-port",
                    ftp_server.port,
                    "--anonymous",
                    "--klog-port",
                    klog_sink.port,
                    "--seconds",
                    "5",
                    "--idle-timeout",
                    "5",
                    "--media",
                    "photo",
                    "--canonical-name",
                    "boot_title.png",
                    "--notify-marker",
                    "DGPS4 gold1 capture",
                    "--ps4debug-port",
                    dbg.port,
                    "--ps4debug-timeout",
                    "2",
                    "--note",
                    "offline selftest",
                    "--archive",
                    archive,
                    "--allow-pending",
                    "--json",
                ],
                timeout=120,
            )
            data = parse_json(proc.stdout)
            check("goldhen:exit0", proc.returncode == 0, proc.stderr + proc.stdout[-500:])
            check(
                "goldhen:summary",
                isinstance(data, dict)
                and data.get("ok") is True
                and data.get("gate_exit") in (0, 3)
                and data.get("overall") in ("pass", "pending", "fail")
                and bool(data.get("archive", {}).get("enabled")),
                proc.stdout[-600:] + proc.stderr,
            )
            klog_path = run_gold / "logs" / "klog.log"
            klog_bytes = klog_path.read_bytes() if klog_path.is_file() else b""
            check(
                "goldhen:klog_captured_exact",
                klog_bytes == KLOG_LINES
                and data.get("capture", {}).get("klog", {}).get("json", {}).get("sha256")
                == hashlib.sha256(klog_bytes).hexdigest(),
                f"bytes={len(klog_bytes)}",
            )
            canonical = run_gold / "captures" / "boot_title.png"
            check(
                "goldhen:media_pulled_and_renamed",
                canonical.is_file() and canonical.read_bytes() == PNG_1X1,
                str(canonical),
            )
            markers_path = run_gold / "markers.jsonl"
            markers_text = markers_path.read_text(encoding="utf-8") if markers_path.is_file() else ""
            check(
                "goldhen:marker_recorded",
                markers_path.is_file()
                and "DGPS4 gold1 capture" in markers_text
                and any(text == b"DGPS4 gold1 capture" for _typ, text in dbg.notifies),
                markers_text[:300],
            )
            check(
                "goldhen:staged_pkg_uploaded",
                ftp_state.files.get("/data/pkg/gold.pkg") == pkg_bytes
                and (run_gold / "staging" / "stage_pkg.json").is_file(),
                "",
            )
            manifest_path = run_gold / "evidence_manifest.json"
            signoff_path = run_gold / "signoff.md"
            capture_summary_path = run_gold / "capture_summary.json"
            check(
                "goldhen:artifacts_present",
                manifest_path.is_file()
                and signoff_path.is_file()
                and capture_summary_path.is_file()
                and (run_gold / "preflight" / "preflight.json").is_file(),
                "",
            )
            p_verify = run_script(
                HERE / "evidence_manifest.py", [run_gold, "--verify", "--json"], timeout=60
            )
            verify_json = parse_json(p_verify.stdout)
            check(
                "goldhen:manifest_verify",
                p_verify.returncode == 0
                and isinstance(verify_json, dict)
                and verify_json.get("ok") is True,
                p_verify.stderr + p_verify.stdout[-300:],
            )

            # archive checks: deterministic metadata, outside manifest verify after extraction
            archive_ok = archive.is_file() and isinstance(data, dict)
            zip_names: list[str] = []
            zip_fixed = False
            if archive_ok:
                with zipfile.ZipFile(archive, "r") as zf:
                    infos = zf.infolist()
                    zip_names = [info.filename for info in infos]
                    zip_fixed = bool(infos) and all(
                        info.date_time == hw_run_mod.FIXED_ZIP_TIME
                        and (info.external_attr >> 16) == 0o100644
                        for info in infos
                    )
                    bad = zf.testzip()
                archive_ok = bad is None
            check(
                "goldhen:archive_zip",
                archive_ok
                and zip_fixed
                and zip_names == sorted(zip_names)
                and "evidence_manifest.json" in zip_names
                and "logs/klog.log" in zip_names
                and "captures/boot_title.png" in zip_names,
                ",".join(zip_names[:8]),
            )
            extracted = tmp / "extracted"
            if archive.is_file():
                with zipfile.ZipFile(archive, "r") as zf:
                    zf.extractall(extracted)
            p_ext_verify = run_script(
                HERE / "evidence_manifest.py", [extracted, "--verify", "--json"], timeout=60
            )
            ext_json = parse_json(p_ext_verify.stdout)
            check(
                "goldhen:archive_extracted_manifest_verifies",
                p_ext_verify.returncode == 0
                and isinstance(ext_json, dict)
                and ext_json.get("ok") is True,
                p_ext_verify.stderr + p_ext_verify.stdout[-300:],
            )
            check(
                "goldhen:archive_sha_matches",
                isinstance(data, dict)
                and archive.is_file()
                and data.get("archive", {}).get("sha256") == hashlib.sha256(archive.read_bytes()).hexdigest(),
                "",
            )

            # finalize without --allow-pending returns the evaluator gate code (pending -> 3)
            archive2 = tmp / "run_gold_evidence2.zip"
            proc2 = run_script(
                hw_script,
                [
                    "finalize",
                    run_gold,
                    "--run-id",
                    "gold1",
                    "--archive",
                    archive2,
                    "--json",
                ],
                timeout=120,
            )
            data2 = parse_json(proc2.stdout)
            check(
                "finalize:gate_exit_propagates",
                isinstance(data2, dict)
                and data2.get("gate_exit") in (0, 3)
                and proc2.returncode == data2.get("gate_exit")
                and archive2.is_file(),
                proc2.stderr + proc2.stdout[-500:],
            )

            # finalize rejects archive inside run dir
            proc3 = run_script(
                hw_script,
                [
                    "finalize",
                    run_gold,
                    "--run-id",
                    "gold1",
                    "--archive",
                    run_gold / "inside.zip",
                    "--json",
                ],
                timeout=30,
            )
            check(
                "finalize:archive_inside_run_dir_rejected",
                proc3.returncode == 1 and not (run_gold / "inside.zip").exists(),
                proc3.stderr,
            )

            # deterministic zip function is byte-for-byte reproducible
            zsrc = tmp / "zsrc"
            (zsrc / "sub").mkdir(parents=True)
            (zsrc / "a.txt").write_bytes(b"alpha\n")
            (zsrc / "sub" / "b.bin").write_bytes(b"beta\x00gamma")
            z1 = tmp / "z1.zip"
            z2 = tmp / "z2.zip"
            r1 = hw_run_mod.deterministic_zip(zsrc, z1)
            r2 = hw_run_mod.deterministic_zip(zsrc, z2)
            same = z1.read_bytes() == z2.read_bytes() and r1["sha256"] == r2["sha256"]
            with zipfile.ZipFile(z1, "r") as zf:
                names = zf.namelist()
                fixed = all(
                    info.date_time == hw_run_mod.FIXED_ZIP_TIME for info in zf.infolist()
                )
            (zsrc / "a.txt").write_bytes(b"changed\n")
            z3 = tmp / "z3.zip"
            r3 = hw_run_mod.deterministic_zip(zsrc, z3)
            check(
                "zip:deterministic_and_content_sensitive",
                same and r1["entries"] == 2 and names == ["a.txt", "sub/b.bin"] and fixed and r3["sha256"] != r1["sha256"],
                f"{r1.get('sha256')} {r2.get('sha256')}",
            )

            # dry-run goldhen writes nothing
            absent_gold = tmp / "absent_gold"
            proc = run_script(
                hw_script,
                [
                    "goldhen",
                    "192.0.2.10",
                    "--run-dir",
                    absent_gold,
                    "--run-id",
                    "golddry",
                    "--pkg",
                    pkg_path,
                    "--seconds",
                    "5",
                    "--media",
                    "photo",
                    "--anonymous",
                    "--dry-run",
                    "--json",
                ],
            )
            data = parse_json(proc.stdout)
            check(
                "goldhen:dry_run_no_files",
                proc.returncode == 0
                and isinstance(data, dict)
                and data.get("dry_run") is True
                and not absent_gold.exists(),
                proc.stderr + proc.stdout[-300:],
            )
    finally:
        for closer in (klog_sink.close, dbg.close, loader.close):
            try:
                closer()
            except Exception:
                pass
        try:
            ftp_server.shutdown()
            ftp_server.server_close()
        except Exception:
            pass

    failed = [name for name, ok, _ in checks if not ok]
    passed = len(checks) - len(failed)
    if json_output:
        print(
            json.dumps(
                {
                    "schema": SCHEMA_SELFTEST,
                    "passed": passed,
                    "total": len(checks),
                    "failed": failed,
                    "checks": [
                        {"name": name, "ok": ok, "detail": detail if not ok else ""}
                        for name, ok, detail in checks
                    ],
                },
                indent=2,
            )
        )
    else:
        for name, ok, detail in checks:
            if not ok:
                print(f"FAIL {name} {detail}")
        print(f"HARNESS_SELFTEST {passed}/{len(checks)} checks passed")
        if failed:
            print("FAILED: " + ", ".join(failed))
    return 0 if not failed else 1


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Offline self-test for emulator_probe.py and hw_run.py.")
    parser.add_argument("--json", action="store_true", help="emit JSON summary")
    args = parser.parse_args(argv)
    return selftest(json_output=args.json)


if __name__ == "__main__":
    sys.exit(main())
