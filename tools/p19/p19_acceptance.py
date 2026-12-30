#!/usr/bin/env python3
"""Independent acceptance/parity harness for p19 (agent-43 helper slice).

Exercises the wired host runtime binary through its public CLI and compares
real outputs/traces/artifacts against the pure-Python oracles in
``p19_oracles.py`` plus observed recovered-contract constants.  This harness is
read-only with respect to runtime sources: it writes only into its temporary
``--work-dir`` and optional ``--json-out`` report.

Usage:
  python tools/p19/p19_acceptance.py \\
      --runtime path/to/dg_runtime.exe \\
      --repo path/to/repo-worktree \\
      [--work-dir DIR] [--json-out FILE] [--scope GROUP,...] [--keep-work]

Scope groups: self_test,save,input,replay,audio,gates (default: all).
Exit codes: 0 all checks pass, 1 one or more checks fail, 2 usage/setup error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import p19_oracles as O  # noqa: E402

ALL_GROUPS = ["self_test", "save", "input", "replay", "audio", "gates"]
BASE_WIDTH = 64
BASE_HEIGHT = 36
FLOW_SCRIPT_TEXT = (
    "idle 4\n"
    "press confirm\n"
    "press confirm\n"
    "press confirm\n"
    "press menu\n"
    "press down\n"
    "press confirm\n"
    "press down\n"
    "press confirm\n"
    "press cancel\n"
    "press confirm\n"
    "idle 2\n"
)
AUDIO_SCRIPT_TEXT = "idle 2\npress confirm\nidle 8\npress cancel\nidle 8\n"
BOOT_SCRIPT_TEXT = "idle 52\n" + "press confirm\n" * 22
CLEAN_SAVE_SHA256 = "4f779c2556ab23f669b610600fbe303cbce2785cd7659bbf0017f3d672686be1"
DEFAULT_INI_SHA256 = O.DEFAULT_SETTINGS_SHA256
UNKNOWN_REWRITE_SHA256 = (
    "fa465983accbe8863c0bae77b0acd998e2320f7965c18d6536e01c668260a9ca"
)
FLOW_BINARY_SHA256 = (
    "b3d3e95bf0d4bc6ff43d25cd6a70f9f2bd5b4b61e5a9ba8cb6c5e5cad7f3e67c"
)
FLOW_TRACE_HASH = (
    "daa94b0008201bdba57163e13c748acd939cec3a20421f6f8f5a18124bccf536"
)
PARITY_MANIFEST_SHA256 = (
    "5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637"
)
HOST_SMOKE_SHA256 = (
    "275419f34d64688bfe1a2c052a031bd10d0125152ffbde6f5d0b74a6628ee67d"
)
AUDIO_MANIFEST_SHA256 = (
    "2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3"
)
REPLAY_GOLDEN = {
    "placeholder_demo": (
        "9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93"
    ),
    "avsync_manual_scheduler": (
        "92342fcab34cb0dbc93b6eea80a9d8bb4da5eade302a736066dbd454fe8180b4"
    ),
}


class AcceptanceRunner:
    def __init__(self, runtime: Path, repo: Path, work: Path, groups: Sequence[str]):
        self.runtime = runtime.resolve()
        self.repo = repo.resolve()
        self.work = work.resolve()
        self.groups = list(groups)
        self.checks: list[dict[str, Any]] = []
        self.work.mkdir(parents=True, exist_ok=True)
        self.runtime_bytes = self.runtime.stat().st_size
        self.runtime_sha256 = O.sha256_hex(self.runtime.read_bytes())
        fixture = self.repo / "src" / "save" / "tests" / "fixtures" / "bcs_system_default.sav"
        if not fixture.is_file():
            raise RuntimeError(f"missing recovered BCS GVAS fixture: {fixture}")
        raw = fixture.read_bytes()
        if len(raw) < O.GVAS_HEADER_LENGTH:
            raise RuntimeError("BCS fixture shorter than recovered 1756-byte GVAS header")
        self.gvas_header = raw[: O.GVAS_HEADER_LENGTH]
        O._parse_gvas_header(self.gvas_header, O.GVAS_HEADER_LENGTH)
        self.flow_script = self._write_script("flow.script", FLOW_SCRIPT_TEXT)
        self.boot_script = self._write_script("boot.script", BOOT_SCRIPT_TEXT)
        self.audio_script = self._write_script("audio.script", AUDIO_SCRIPT_TEXT)

    # -- infrastructure ----------------------------------------------------
    def _write_script(self, name: str, text: str) -> Path:
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def _write_text(self, rel: str, text: str, newline: str = "\n") -> Path:
        path = self.work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline=newline) as fh:
            fh.write(text)
        return path

    def _display_cmd(self, args: Sequence[Any]) -> list[str]:
        out: list[str] = []
        replacements = [
            (str(self.work), "$WORK"),
            (str(self.repo), "$REPO"),
            (str(self.runtime), "dg_runtime.exe"),
        ]
        for item in args:
            text = str(item)
            for old, new in replacements:
                text = text.replace(old, new)
            out.append(text)
        return out

    def run_cmd(
        self,
        args: Sequence[Any],
        cwd: Path | None = None,
        timeout: int = 180,
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        cmd = [str(self.runtime)] + [str(a) for a in args]
        merged_env = os.environ.copy()
        merged_env.pop("P19_RUNTIME", None)
        if env:
            merged_env.update(env)
        return subprocess.run(
            cmd,
            cwd=str(cwd or self.repo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=merged_env,
        )

    def base_args(self, width: int = BASE_WIDTH, height: int = BASE_HEIGHT) -> list[Any]:
        return [
            "--no-telemetry",
            "--data-root",
            str(self.repo),
            "--width",
            str(width),
            "--height",
            str(height),
        ]

    def run_runtime(
        self,
        args: Sequence[Any],
        cwd: Path | None = None,
        timeout: int = 180,
    ) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        proc = self.run_cmd(args, cwd=cwd, timeout=timeout)
        return proc, self._display_cmd(["dg_runtime.exe"] + list(args))

    def _sanitize(self, value: Any) -> Any:
        """Replace machine-specific absolute paths so results JSON is portable."""
        if isinstance(value, str):
            replacements = [
                (str(self.work), "$WORK"),
                (str(self.repo), "$REPO"),
                (str(self.runtime), "dg_runtime.exe"),
            ]
            text = value
            for old, new in replacements:
                text = text.replace(old, new)
                text = text.replace(old.replace("\\", "/"), new)
            return text
        if isinstance(value, dict):
            return {k: self._sanitize(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self._sanitize(v) for v in value]
        return value

    def add(
        self,
        group: str,
        check_id: str,
        ok: bool,
        expected: Any,
        observed: Any,
        command: Sequence[str] | None = None,
        detail: str = "",
    ) -> bool:
        expected = self._sanitize(expected)
        observed = self._sanitize(observed)
        detail = self._sanitize(detail)
        if not isinstance(expected, (dict, list, str, int, float, bool)) and expected is not None:
            expected = repr(expected)
        if not isinstance(observed, (dict, list, str, int, float, bool)) and observed is not None:
            observed = repr(observed)
        entry: dict[str, Any] = {
            "id": check_id,
            "group": group,
            "status": "pass" if ok else "fail",
            "expected": expected,
            "observed": observed,
        }
        if command:
            entry["command"] = list(command)
        if detail:
            entry["detail"] = detail
        self.checks.append(entry)
        short = "" if ok else f" expected={expected!r} observed={observed!r}"
        if detail and not ok:
            short += f" detail={detail}"
        print(f"[{'PASS' if ok else 'FAIL'}] {check_id}{short}", flush=True)
        return ok

    def run_check(self, group: str, check_id: str, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - acceptance must keep running
            detail = "".join(traceback.format_exception_only(type(exc), exc)).strip()
            last_cmd = getattr(self, "_last_command", None)
            self.add(group, check_id, False, "check did not raise", detail,
                     command=last_cmd, detail=detail)

    def _trace(self, path: Path) -> tuple[str, dict[str, Any]]:
        text = path.read_text(encoding="utf-8")
        return text, O.parse_trace_text(text)

    def _file_hash(self, path: Path) -> str:
        return O.sha256_hex(path.read_bytes())

    # -- self_test group ---------------------------------------------------
    def group_self_test(self) -> None:
        def self_test_binary() -> None:
            proc, cmd = self.run_runtime(["--self-test"])
            self._last_command = cmd
            text = proc.stdout.strip()
            passed = 0
            failed = -1
            for token in text.replace("\n", " ").split():
                if token.startswith("passed="):
                    passed = int(token.split("=", 1)[1])
                elif token.startswith("failed="):
                    failed = int(token.split("=", 1)[1])
            ok = proc.returncode == 0 and failed == 0 and passed >= 14 and "self-test:" in text
            self.add("self_test", "self_test.binary", ok,
                     {"exit": 0, "failed": 0, "passed_min": 14},
                     {"exit": proc.returncode, "failed": failed, "passed": passed,
                      "stdout": text}, cmd, proc.stderr.strip())

        def help_options() -> None:
            proc, cmd = self.run_runtime(["--help"])
            self._last_command = cmd
            needed = ["--config-dir", "--local-app-data", "--audio-assets",
                      "--record-replay", "--replay", "--audio-manifest"]
            missing = [opt for opt in needed if opt not in proc.stdout]
            ok = proc.returncode == 0 and not missing
            self.add("self_test", "self_test.help_options", ok,
                     {"exit": 0, "required_options_present": needed},
                     {"exit": proc.returncode, "missing": missing}, cmd)

        def usage_conflict(name: str, extra: list[Any], expected_err: str) -> None:
            proc, cmd = self.run_runtime(self.base_args() + extra)
            self._last_command = cmd
            err = proc.stderr.strip()
            ok = proc.returncode == 2 and expected_err in err
            self.add("self_test", f"self_test.usage_{name}", ok,
                     {"exit": 2, "stderr_contains": expected_err},
                     {"exit": proc.returncode, "stderr": err}, cmd)

        def missing_audio_manifest() -> None:
            missing = self.work / "does_not_exist_manifest.json"
            proc, cmd = self.run_runtime(
                self.base_args()
                + ["--skip-boot-flow", "--skip-splash", "--ticks", "3",
                   "--audio-manifest", str(missing)]
            )
            self._last_command = cmd
            err = proc.stderr.strip()
            expected = "dg_runtime: error: audio cue manifest error: cannot open manifest file:"
            ok = proc.returncode == 1 and expected in err
            self.add("self_test", "self_test.missing_audio_manifest", ok,
                     {"exit": 1, "stderr_starts_with": expected},
                     {"exit": proc.returncode, "stderr": err}, cmd)

        self.run_check("self_test", "self_test.binary", self_test_binary)
        self.run_check("self_test", "self_test.help_options", help_options)
        self.run_check(
            "self_test", "self_test.usage_skip_boot_with_save_dir",
            lambda: usage_conflict(
                "skip_boot_with_save_dir",
                ["--skip-boot-flow", "--save-dir", str(self.work / "unused_save")],
                "error: --skip-boot-flow seeds an in-memory save and cannot be combined with --save-dir or --local-app-data",
            ),
        )
        self.run_check(
            "self_test", "self_test.usage_replay_with_script",
            lambda: usage_conflict(
                "replay_with_script",
                ["--replay", str(self.work / "x.dgrp"), "--script", str(self.flow_script)],
                "error: --replay supplies recorded input and cannot be combined with --script",
            ),
        )
        self.run_check(
            "self_test", "self_test.usage_record_with_replay",
            lambda: usage_conflict(
                "record_with_replay",
                ["--record-replay", str(self.work / "a.dgrp"),
                 "--replay", str(self.work / "b.dgrp")],
                "error: --record-replay and --replay cannot be combined",
            ),
        )
        self.run_check("self_test", "self_test.missing_audio_manifest", missing_audio_manifest)

    # -- input group -------------------------------------------------------
    def group_input(self) -> None:
        cases = [
            ("60hz", "0.016666666666666666", 1.0 / 60.0, 80, 60, "repeat60.script",
             "idle 4\npress menu\nhold down 60\nidle 10\n"),
            ("50hz", "0.02", 0.02, 80, 60, "repeat50.script",
             "idle 4\npress menu\nhold down 60\nidle 10\n"),
            ("100hz", "0.01", 0.01, 140, 120, "repeat100.script",
             "idle 4\npress menu\nhold down 120\nidle 10\n"),
            ("large_dt_0.15", "0.15", 0.15, 40, 10, "repeat150.script",
             "idle 4\npress menu\nhold down 10\nidle 10\n"),
        ]

        def check_case(tag: str, dt_text: str, dt: float, ticks: int,
                       hold_ticks: int, script_name: str, script_text: str) -> None:
            script = self._write_script(script_name, script_text)
            trace_path = self.work / "input" / f"repeat_{tag}.trace"
            trace_path.parent.mkdir(parents=True, exist_ok=True)
            args = self.base_args() + [
                "--skip-boot-flow", "--skip-splash",
                "--ticks", str(ticks), "--fixed-dt", dt_text,
                "--script", str(script), "--trace", str(trace_path),
            ]
            proc, cmd = self.run_runtime(args)
            self._last_command = cmd
            text, trace = self._trace(trace_path)
            held, pushes = O.repeat_pushes_from_trace(trace["ticks"], "Down")
            escape_pushes = O.repeat_pushes_from_trace(trace["ticks"], "Escape")[1]
            expected_pushes = O.oracle_script_repeat_pushes(7, hold_ticks, dt)
            expected_held = list(range(7, 7 + hold_ticks))
            expected = {
                "exit": 0,
                "down_held_ticks": expected_held,
                "down_push_ticks": expected_pushes,
                "escape_push_ticks": [5],
            }
            observed = {
                "exit": proc.returncode,
                "down_held_ticks": held,
                "down_push_ticks": pushes,
                "escape_push_ticks": escape_pushes,
            }
            ok = (
                proc.returncode == 0
                and held == expected_held
                and pushes == expected_pushes
                and escape_pushes == [5]
                and len(trace["ticks"]) == ticks
            )
            self.add("input", f"input.repeat_{tag}", ok, expected, observed, cmd,
                     proc.stderr.strip())

        for case in cases:
            self.run_check(
                "input", f"input.repeat_{case[0]}",
                lambda c=case: check_case(*c),
            )

        def repeat_release_resets() -> None:
            # Two separated holds prove release resets both timer and state.
            script = self._write_script(
                "repeat_reset.script",
                "idle 4\nhold down 3\nidle 2\nhold down 3\nidle 4\n",
            )
            trace_path = self.work / "input" / "repeat_reset.trace"
            args = self.base_args() + [
                "--skip-boot-flow", "--skip-splash", "--ticks", "20",
                "--fixed-dt", "0.15", "--script", str(script),
                "--trace", str(trace_path),
            ]
            proc, cmd = self.run_runtime(args)
            self._last_command = cmd
            _, trace = self._trace(trace_path)
            # Hold 1 ticks 5..7: press tick 5, first wait fires at tick 7
            # (0.15*4=0.6? actually 4 ticks needed: ticks 5,6,7 only 3 -> no fire).
            # Hold 2 ticks 10..12: press tick 10, timer restarts from 0 -> no repeat.
            held, pushes = O.repeat_pushes_from_trace(trace["ticks"], "Down")
            expected = {"exit": 0, "held": [5, 6, 7, 10, 11, 12], "pushes": [5, 10]}
            observed = {"exit": proc.returncode, "held": held, "pushes": pushes}
            ok = proc.returncode == 0 and held == expected["held"] and pushes == expected["pushes"]
            self.add("input", "input.repeat_release_resets", ok, expected, observed, cmd,
                     proc.stderr.strip())

        self.run_check("input", "input.repeat_release_resets", repeat_release_resets)


def _pick(source: Mapping[str, Any], keys: Sequence[str]) -> dict[str, Any]:
    return {k: source.get(k) for k in keys}


SAVE_SUMMARY_KEYS = [
    "kind", "loads", "saves", "system_present", "system_version", "refused_newer",
    "settings_found", "settings_parse_ok", "settings_recovered",
    "settings_written", "settings_unknown", "last_detail",
]
AUDIO_BUS_KEYS = ["bus_master", "bus_bgm", "bus_sfx", "bus_voice"]


def _save_clean_boot(runner: AcceptanceRunner) -> None:
    save_dir = runner.work / "save" / "clean"
    trace_path = runner.work / "save" / "clean.trace"
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    args = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    out = O.parse_stdout_fields(proc.stdout)
    sav = save_dir / "SystemData.sav"
    ini = save_dir / "GameUserSettings.ini"
    expected_save_summary = {
        "kind": "disk", "loads": "1", "saves": "2", "system_present": "1",
        "system_version": "3", "refused_newer": "0", "settings_found": "0",
        "settings_parse_ok": "0", "settings_recovered": "0",
        "settings_written": "1", "settings_unknown": "0",
        "last_detail": "bcs:SystemData.sav version=3 culture=en",
    }
    expected_stdout = {
        "final_state": "gameplay", "final_stack": "gameplay",
        "score": "60", "boot_error": "None", "boot_trace_hash": "4e8ffbb06986c863",
    }
    observed: dict[str, Any] = {
        "exit": proc.returncode,
        "stdout_fields": _pick(out, expected_stdout.keys()),
        "summary_save": _pick(trace["summary_save"], SAVE_SUMMARY_KEYS),
        "sav_exists": sav.is_file(), "ini_exists": ini.is_file(),
    }
    if sav.is_file():
        data = sav.read_bytes()
        observed["sav_bytes"] = len(data)
        observed["sav_sha256"] = O.sha256_hex(data)
        observed["sav_header_matches_fixture"] = data[: O.GVAS_HEADER_LENGTH] == runner.gvas_header
        try:
            parsed = O.parse_gvas(data)
            observed["sav_properties"] = [
                [p["name"], p["value"]] for p in parsed["properties"]
            ]
        except ValueError as exc:
            observed["sav_properties"] = f"parse-error: {exc}"
    if ini.is_file():
        raw = ini.read_bytes()
        observed["ini_bytes"] = len(raw)
        observed["ini_sha256"] = O.sha256_hex(raw)
        observed["ini_matches_default_oracle"] = raw == O.DEFAULT_SETTINGS_BYTES
    expected: dict[str, Any] = {
        "exit": 0,
        "stdout_fields": expected_stdout,
        "summary_save": expected_save_summary,
        "sav_exists": True, "ini_exists": True,
        "sav_bytes": 1866, "sav_sha256": CLEAN_SAVE_SHA256,
        "sav_header_matches_fixture": True,
        "sav_properties": [["SaveDataVersion", 3], ["CultureName", "en"]],
        "ini_bytes": 464, "ini_sha256": DEFAULT_INI_SHA256,
        "ini_matches_default_oracle": True,
    }
    runner.add("save", "save.clean_boot_creates_defaults",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_clean_rerun(runner: AcceptanceRunner) -> None:
    save_dir = runner.work / "save" / "clean"
    sav = save_dir / "SystemData.sav"
    ini = save_dir / "GameUserSettings.ini"
    before_sav = sav.read_bytes() if sav.is_file() else b""
    before_ini = ini.read_bytes() if ini.is_file() else b""
    trace_path = runner.work / "save" / "clean_rerun.trace"
    args = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    out = O.parse_stdout_fields(proc.stdout)
    expected_summary = {
        "kind": "disk", "loads": "1", "saves": "0", "system_present": "1",
        "system_version": "3", "refused_newer": "0", "settings_found": "1",
        "settings_parse_ok": "1", "settings_recovered": "0",
        "settings_written": "0", "settings_unknown": "0", "last_detail": "-",
    }
    observed = {
        "exit": proc.returncode,
        "final_state": out.get("final_state"),
        "score": out.get("score"),
        "summary_save": _pick(trace["summary_save"], SAVE_SUMMARY_KEYS),
        "sav_unchanged": sav.is_file() and sav.read_bytes() == before_sav,
        "ini_unchanged": ini.is_file() and ini.read_bytes() == before_ini,
        "sav_sha256": O.sha256_hex(sav.read_bytes()) if sav.is_file() else None,
        "ini_sha256": O.sha256_hex(ini.read_bytes()) if ini.is_file() else None,
    }
    expected = {
        "exit": 0, "final_state": "gameplay", "score": "210",
        "summary_save": expected_summary,
        "sav_unchanged": True, "ini_unchanged": True,
        "sav_sha256": CLEAN_SAVE_SHA256, "ini_sha256": DEFAULT_INI_SHA256,
    }
    runner.add("save", "save.clean_rerun_idempotent",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_fixture_ini(runner: AcceptanceRunner) -> None:
    cfg = runner.work / "save" / "fixture_cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    ini = cfg / "GameUserSettings.ini"
    ini.write_bytes(O.FIXTURE_SETTINGS_BYTES)
    trace_path = runner.work / "save" / "fixture_ini.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    summary = _pick(trace["summary_save"], SAVE_SUMMARY_KEYS)
    buses = _pick(trace["summary_audio"], AUDIO_BUS_KEYS)
    doc = O.parse_ini(O.FIXTURE_SETTINGS_TEXT)
    expected = {
        "exit": 0,
        "settings_found": "1", "settings_parse_ok": "1",
        "settings_recovered": "0", "settings_written": "0", "settings_unknown": "11",
        "buses": {"bus_master": "0.8000", "bus_bgm": "0.7000",
                  "bus_sfx": "0.6000", "bus_voice": "0.9000"},
        "ini_sha256": O.FIXTURE_SETTINGS_SHA256,
        "ini_bytes": 1386,
        "oracle_unknown_count": 11,
    }
    observed = {
        "exit": proc.returncode,
        "settings_found": summary.get("settings_found"),
        "settings_parse_ok": summary.get("settings_parse_ok"),
        "settings_recovered": summary.get("settings_recovered"),
        "settings_written": summary.get("settings_written"),
        "settings_unknown": summary.get("settings_unknown"),
        "buses": buses,
        "ini_sha256": runner._file_hash(ini),
        "ini_bytes": ini.stat().st_size,
        "oracle_unknown_count": len(O.bcs_unknown_keys(doc)),
    }
    runner.add("save", "save.fixture_ini_import_and_buses",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_minimal_ini(runner: AcceptanceRunner) -> None:
    cfg = runner.work / "save" / "minimal_cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    raw = b"[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeMaster=55\n"
    ini = cfg / "GameUserSettings.ini"
    ini.write_bytes(raw)
    trace_path = runner.work / "save" / "minimal_ini.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    summary = trace["summary_save"]
    observed = {
        "exit": proc.returncode,
        "found": summary.get("settings_found"),
        "parse_ok": summary.get("settings_parse_ok"),
        "written": summary.get("settings_written"),
        "unknown": summary.get("settings_unknown"),
        "buses": _pick(trace["summary_audio"], AUDIO_BUS_KEYS),
        "ini_unchanged": ini.read_bytes() == raw,
    }
    expected = {
        "exit": 0, "found": "1", "parse_ok": "1", "written": "0", "unknown": "0",
        "buses": {"bus_master": "0.5500", "bus_bgm": "1.0000",
                  "bus_sfx": "1.0000", "bus_voice": "1.0000"},
        "ini_unchanged": True,
    }
    runner.add("save", "save.minimal_ini_partial_defaults",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_clamped_ini(runner: AcceptanceRunner) -> None:
    cfg = runner.work / "save" / "clamp_cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    text = (
        "[/Script/Bacchus.BCS_GameUserSettings]\n"
        "SoundVolumeMaster=150\nSoundVolumeBGM=70\n"
        "SoundVolumeSE=-20\nSoundVolumeVoice=90\n"
    )
    raw = text.encode("ascii")
    ini = cfg / "GameUserSettings.ini"
    ini.write_bytes(raw)
    trace_path = runner.work / "save" / "clamp_ini.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    observed = {
        "exit": proc.returncode,
        "found": trace["summary_save"].get("settings_found"),
        "parse_ok": trace["summary_save"].get("settings_parse_ok"),
        "unknown": trace["summary_save"].get("settings_unknown"),
        "buses": _pick(trace["summary_audio"], AUDIO_BUS_KEYS),
        "ini_unchanged": ini.read_bytes() == raw,
    }
    expected = {
        "exit": 0, "found": "1", "parse_ok": "1", "unknown": "0",
        "buses": {"bus_master": "1.0000", "bus_bgm": "0.7000",
                  "bus_sfx": "0.0000", "bus_voice": "0.9000"},
        "ini_unchanged": True,
    }
    runner.add("save", "save.clamped_ini_bus_gains",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_missing_ini(runner: AcceptanceRunner) -> None:
    cfg = runner.work / "save" / "missing_cfg"
    if cfg.exists():
        shutil.rmtree(cfg)
    cfg.mkdir(parents=True)
    trace1 = runner.work / "save" / "missing_ini1.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace1),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace1)
    ini = cfg / "GameUserSettings.ini"
    created_bytes = ini.read_bytes() if ini.is_file() else b""
    observed1 = {
        "exit": proc.returncode,
        "found": trace["summary_save"].get("settings_found"),
        "parse_ok": trace["summary_save"].get("settings_parse_ok"),
        "recovered": trace["summary_save"].get("settings_recovered"),
        "written": trace["summary_save"].get("settings_written"),
        "unknown": trace["summary_save"].get("settings_unknown"),
        "buses": _pick(trace["summary_audio"], AUDIO_BUS_KEYS),
        "ini_exists": ini.is_file(),
        "ini_bytes": len(created_bytes),
        "ini_sha256": O.sha256_hex(created_bytes),
        "ini_matches_default": created_bytes == O.DEFAULT_SETTINGS_BYTES,
    }
    expected1 = {
        "exit": 0, "found": "0", "parse_ok": "0", "recovered": "0",
        "written": "1", "unknown": "0",
        "buses": {"bus_master": "1.0000", "bus_bgm": "1.0000",
                  "bus_sfx": "1.0000", "bus_voice": "1.0000"},
        "ini_exists": True, "ini_bytes": 464, "ini_sha256": DEFAULT_INI_SHA256,
        "ini_matches_default": True,
    }
    runner.add("save", "save.missing_ini_creates_default",
               proc.returncode == 0 and observed1 == expected1,
               expected1, observed1, cmd, proc.stderr.strip())

    trace2 = runner.work / "save" / "missing_ini2.trace"
    args2 = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace2),
    ]
    proc2, cmd2 = runner.run_runtime(args2)
    runner._last_command = cmd2
    _, trace2d = runner._trace(trace2)
    observed2 = {
        "exit": proc2.returncode,
        "found": trace2d["summary_save"].get("settings_found"),
        "parse_ok": trace2d["summary_save"].get("settings_parse_ok"),
        "written": trace2d["summary_save"].get("settings_written"),
        "ini_unchanged": ini.is_file() and ini.read_bytes() == created_bytes,
    }
    expected2 = {"exit": 0, "found": "1", "parse_ok": "1",
                 "written": "0", "ini_unchanged": True}
    runner.add("save", "save.missing_ini_reloads_clean",
               proc2.returncode == 0 and observed2 == expected2,
               expected2, observed2, cmd2, proc2.stderr.strip())


def _save_corrupt_ini(runner: AcceptanceRunner) -> None:
    cfg = runner.work / "save" / "corrupt_cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    ini = cfg / "GameUserSettings.ini"
    ini.write_text(
        "[ScalabilityGroups]\nsg.ResolutionQuality=100\nthis line has no equals sign\n",
        encoding="utf-8",
    )
    trace1 = runner.work / "save" / "corrupt_ini1.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace1),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace1)
    rewritten = ini.read_bytes()
    observed1 = {
        "exit": proc.returncode,
        "found": trace["summary_save"].get("settings_found"),
        "parse_ok": trace["summary_save"].get("settings_parse_ok"),
        "recovered": trace["summary_save"].get("settings_recovered"),
        "written": trace["summary_save"].get("settings_written"),
        "unknown": trace["summary_save"].get("settings_unknown"),
        "buses": _pick(trace["summary_audio"], AUDIO_BUS_KEYS),
        "ini_bytes": len(rewritten),
        "ini_sha256": O.sha256_hex(rewritten),
        "matches_default": rewritten == O.DEFAULT_SETTINGS_BYTES,
    }
    expected1 = {
        "exit": 0, "found": "1", "parse_ok": "0", "recovered": "1",
        "written": "1", "unknown": "0",
        "buses": {"bus_master": "1.0000", "bus_bgm": "1.0000",
                  "bus_sfx": "1.0000", "bus_voice": "1.0000"},
        "ini_bytes": 464, "ini_sha256": DEFAULT_INI_SHA256,
        "matches_default": True,
    }
    runner.add("save", "save.corrupt_ini_recovers_default",
               proc.returncode == 0 and observed1 == expected1,
               expected1, observed1, cmd, proc.stderr.strip())

    trace2 = runner.work / "save" / "corrupt_ini2.trace"
    args2 = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", "5",
        "--config-dir", str(cfg), "--trace", str(trace2),
    ]
    proc2, cmd2 = runner.run_runtime(args2)
    runner._last_command = cmd2
    _, trace2d = runner._trace(trace2)
    observed2 = {
        "exit": proc2.returncode,
        "found": trace2d["summary_save"].get("settings_found"),
        "parse_ok": trace2d["summary_save"].get("settings_parse_ok"),
        "recovered": trace2d["summary_save"].get("settings_recovered"),
        "written": trace2d["summary_save"].get("settings_written"),
        "ini_unchanged": ini.read_bytes() == rewritten,
    }
    expected2 = {"exit": 0, "found": "1", "parse_ok": "1",
                 "recovered": "0", "written": "0", "ini_unchanged": True}
    runner.add("save", "save.corrupt_ini_rerun_clean",
               proc2.returncode == 0 and observed2 == expected2,
               expected2, observed2, cmd2, proc2.stderr.strip())


def _save_local_app_data(runner: AcceptanceRunner) -> None:
    root_arg = runner.work / "save" / "lad" / "root"
    trace_path = runner.work / "save" / "lad.trace"
    args = runner.base_args() + [
        "--local-app-data", str(root_arg), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    save_base = root_arg.parent / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK"
    sav = save_base / "SystemData.sav"
    ini = (root_arg / "PUKEY_GODDESS_SHOT_TRICK" / "Saved" / "Config" /
           "Windows" / "GameUserSettings.ini")
    observed = {
        "exit": proc.returncode,
        "final_state": O.parse_stdout_fields(proc.stdout).get("final_state"),
        "score": O.parse_stdout_fields(proc.stdout).get("score"),
        "sav_exists": sav.is_file(),
        "sav_bytes": sav.stat().st_size if sav.is_file() else None,
        "sav_sha256": O.sha256_hex(sav.read_bytes()) if sav.is_file() else None,
        "ini_exists": ini.is_file(),
        "ini_bytes": ini.stat().st_size if ini.is_file() else None,
        "ini_sha256": O.sha256_hex(ini.read_bytes()) if ini.is_file() else None,
        "summary_save": _pick(trace["summary_save"], SAVE_SUMMARY_KEYS),
    }
    expected = {
        "exit": 0, "final_state": "gameplay", "score": "60",
        "sav_exists": True, "sav_bytes": 1866, "sav_sha256": CLEAN_SAVE_SHA256,
        "ini_exists": True, "ini_bytes": 464, "ini_sha256": DEFAULT_INI_SHA256,
        "summary_save": {
            "kind": "disk", "loads": "1", "saves": "2", "system_present": "1",
            "system_version": "3", "refused_newer": "0", "settings_found": "0",
            "settings_parse_ok": "0", "settings_recovered": "0",
            "settings_written": "1", "settings_unknown": "0",
            "last_detail": "bcs:SystemData.sav version=3 culture=en",
        },
    }
    runner.add("save", "save.local_app_data_roots",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_local_app_data_override(runner: AcceptanceRunner) -> None:
    root_arg = runner.work / "save" / "lad2" / "root"
    cfg = runner.work / "save" / "lad2_cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    trace_path = runner.work / "save" / "lad2.trace"
    args = runner.base_args() + [
        "--local-app-data", str(root_arg), "--config-dir", str(cfg),
        "--ticks", "100", "--script", str(runner.boot_script),
        "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    save_base = root_arg.parent / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK"
    sav = save_base / "SystemData.sav"
    ini_override = cfg / "GameUserSettings.ini"
    lad_ini = (root_arg / "PUKEY_GODDESS_SHOT_TRICK" / "Saved" / "Config" /
               "Windows" / "GameUserSettings.ini")
    observed = {
        "exit": proc.returncode,
        "final_state": O.parse_stdout_fields(proc.stdout).get("final_state"),
        "sav_bytes": sav.stat().st_size if sav.is_file() else None,
        "sav_sha256": O.sha256_hex(sav.read_bytes()) if sav.is_file() else None,
        "override_ini_bytes": ini_override.stat().st_size if ini_override.is_file() else None,
        "override_ini_sha256": O.sha256_hex(ini_override.read_bytes()) if ini_override.is_file() else None,
        "lad_ini_created": lad_ini.exists(),
    }
    expected = {
        "exit": 0, "final_state": "gameplay",
        "sav_bytes": 1866, "sav_sha256": CLEAN_SAVE_SHA256,
        "override_ini_bytes": 464, "override_ini_sha256": DEFAULT_INI_SHA256,
        "lad_ini_created": False,
    }
    runner.add("save", "save.local_app_data_config_override",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_newer_refused(runner: AcceptanceRunner) -> None:
    save_dir = runner.work / "save" / "newer"
    save_dir.mkdir(parents=True, exist_ok=True)
    seed = O.gvas_system_bytes(runner.gvas_header, version=7, culture="en")
    sav = save_dir / "SystemData.sav"
    sav.write_bytes(seed)
    trace_path = runner.work / "save" / "newer.trace"
    args = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    out = O.parse_stdout_fields(proc.stdout)
    refusal = "SaveWriteFailed: boot flow flag: refusing to overwrite newer SystemData.sav (SaveDataVersion > 3)"
    boot_has_refusal = any(refusal in line for line in trace["lines"])
    ini = save_dir / "GameUserSettings.ini"
    observed = {
        "exit": proc.returncode,
        "final_state": out.get("final_state"),
        "final_stack": out.get("final_stack"),
        "score": out.get("score"),
        "boot_error": out.get("boot_error"),
        "summary_save": _pick(trace["summary_save"], SAVE_SUMMARY_KEYS),
        "trace_has_refusal_boot_line": boot_has_refusal,
        "seed_unchanged": sav.read_bytes() == seed,
        "ini_sha256": O.sha256_hex(ini.read_bytes()) if ini.is_file() else None,
    }
    expected = {
        "exit": 0, "final_state": "boot_notice", "final_stack": "boot_notice",
        "score": "0", "boot_error": "None",
        "summary_save": {
            "kind": "disk", "loads": "2", "saves": "1", "system_present": "1",
            "system_version": "0", "refused_newer": "1", "settings_found": "0",
            "settings_parse_ok": "0", "settings_recovered": "0",
            "settings_written": "1", "settings_unknown": "0",
            "last_detail": "refusing to overwrite newer SystemData.sav (SaveDataVersion > 3)",
        },
        "trace_has_refusal_boot_line": True,
        "seed_unchanged": True,
        "ini_sha256": DEFAULT_INI_SHA256,
    }
    runner.add("save", "save.newer_version_refused",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _save_corrupt_save_recovered(runner: AcceptanceRunner) -> None:
    save_dir = runner.work / "save" / "corrupt_save"
    save_dir.mkdir(parents=True, exist_ok=True)
    sav = save_dir / "SystemData.sav"
    sav.write_bytes(b"not a gvas file")
    trace1 = runner.work / "save" / "corrupt_save1.trace"
    args = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace1),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace1)
    out = O.parse_stdout_fields(proc.stdout)
    data = sav.read_bytes()
    observed1 = {
        "exit": proc.returncode,
        "final_state": out.get("final_state"),
        "score": out.get("score"),
        "summary_save": _pick(trace["summary_save"], SAVE_SUMMARY_KEYS),
        "sav_bytes": len(data), "sav_sha256": O.sha256_hex(data),
        "valid_gvas": False,
    }
    try:
        parsed = O.parse_gvas(data)
        observed1["valid_gvas"] = [
            p["value"] for p in parsed["properties"]
        ] == [3, "en"] and data[: O.GVAS_HEADER_LENGTH] == runner.gvas_header
    except ValueError:
        pass
    expected1 = {
        "exit": 0, "final_state": "gameplay", "score": "60",
        "summary_save": {
            "kind": "disk", "loads": "1", "saves": "2", "system_present": "1",
            "system_version": "3", "refused_newer": "0", "settings_found": "0",
            "settings_parse_ok": "0", "settings_recovered": "0",
            "settings_written": "1", "settings_unknown": "0",
            "last_detail": "bcs:SystemData.sav version=3 culture=en",
        },
        "sav_bytes": 1866, "sav_sha256": CLEAN_SAVE_SHA256,
        "valid_gvas": True,
    }
    runner.add("save", "save.corrupt_save_recovered",
               proc.returncode == 0 and observed1 == expected1,
               expected1, observed1, cmd, proc.stderr.strip())

    trace2 = runner.work / "save" / "corrupt_save2.trace"
    args2 = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace2),
    ]
    proc2, cmd2 = runner.run_runtime(args2)
    runner._last_command = cmd2
    _, trace2d = runner._trace(trace2)
    out2 = O.parse_stdout_fields(proc2.stdout)
    observed2 = {
        "exit": proc2.returncode,
        "final_state": out2.get("final_state"),
        "score": out2.get("score"),
        "loads": trace2d["summary_save"].get("loads"),
        "saves": trace2d["summary_save"].get("saves"),
        "settings_found": trace2d["summary_save"].get("settings_found"),
        "settings_parse_ok": trace2d["summary_save"].get("settings_parse_ok"),
        "settings_written": trace2d["summary_save"].get("settings_written"),
        "last_detail": trace2d["summary_save"].get("last_detail"),
        "sav_unchanged": sav.read_bytes() == data,
    }
    expected2 = {
        "exit": 0, "final_state": "gameplay", "score": "210",
        "loads": "1", "saves": "0", "settings_found": "1",
        "settings_parse_ok": "1", "settings_written": "0", "last_detail": "-",
        "sav_unchanged": True,
    }
    runner.add("save", "save.corrupt_save_rerun_clean",
               proc2.returncode == 0 and observed2 == expected2,
               expected2, observed2, cmd2, proc2.stderr.strip())


def _save_unknown_property_rewrite(runner: AcceptanceRunner) -> None:
    save_dir = runner.work / "save" / "unknown_props"
    save_dir.mkdir(parents=True, exist_ok=True)
    seed = O.gvas_system_bytes(runner.gvas_header, version=3, culture="en-US",
                               extra_int=("FutureField", 4242))
    sav = save_dir / "SystemData.sav"
    sav.write_bytes(seed)
    trace1 = runner.work / "save" / "unknown_props1.trace"
    args = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace1),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace1)
    out = O.parse_stdout_fields(proc.stdout)
    data = sav.read_bytes()
    parsed_props: Any
    try:
        parsed = O.parse_gvas(data)
        parsed_props = [[p["name"], p["value"]] for p in parsed["properties"]]
    except ValueError as exc:
        parsed_props = f"parse-error: {exc}"
    summary = trace["summary_save"]
    observed1 = {
        "exit": proc.returncode,
        "final_state": out.get("final_state"),
        "score": out.get("score"),
        "loads": summary.get("loads"), "saves": summary.get("saves"),
        "system_version": summary.get("system_version"),
        "last_detail": summary.get("last_detail"),
        "sav_bytes": len(data), "sav_sha256": O.sha256_hex(data),
        "properties": parsed_props,
    }
    expected1 = {
        "exit": 0, "final_state": "gameplay", "score": "200",
        "loads": "1", "saves": "1", "system_version": "3",
        "last_detail": "bcs:SystemData.sav version=3 culture=en",
        "sav_bytes": 1911, "sav_sha256": UNKNOWN_REWRITE_SHA256,
        "properties": [["SaveDataVersion", 3], ["CultureName", "en"],
                       ["FutureField", 4242]],
    }
    runner.add("save", "save.unknown_property_culture_rewrite",
               proc.returncode == 0 and observed1 == expected1,
               expected1, observed1, cmd, proc.stderr.strip())

    trace2 = runner.work / "save" / "unknown_props2.trace"
    args2 = runner.base_args() + [
        "--save-dir", str(save_dir), "--ticks", "100",
        "--script", str(runner.boot_script), "--trace", str(trace2),
    ]
    proc2, cmd2 = runner.run_runtime(args2)
    runner._last_command = cmd2
    _, trace2d = runner._trace(trace2)
    out2 = O.parse_stdout_fields(proc2.stdout)
    observed2 = {
        "exit": proc2.returncode,
        "final_state": out2.get("final_state"),
        "score": out2.get("score"),
        "loads": trace2d["summary_save"].get("loads"),
        "saves": trace2d["summary_save"].get("saves"),
        "settings_found": trace2d["summary_save"].get("settings_found"),
        "settings_parse_ok": trace2d["summary_save"].get("settings_parse_ok"),
        "settings_written": trace2d["summary_save"].get("settings_written"),
        "last_detail": trace2d["summary_save"].get("last_detail"),
        "sav_unchanged": sav.read_bytes() == data,
    }
    expected2 = {
        "exit": 0, "final_state": "gameplay", "score": "210",
        "loads": "1", "saves": "0", "settings_found": "1",
        "settings_parse_ok": "1", "settings_written": "0", "last_detail": "-",
        "sav_unchanged": True,
    }
    runner.add("save", "save.unknown_property_rerun_idempotent",
               proc2.returncode == 0 and observed2 == expected2,
               expected2, observed2, cmd2, proc2.stderr.strip())


def group_save(runner: AcceptanceRunner) -> None:
    checks: list[tuple[str, Callable[[AcceptanceRunner], None]]] = [
        ("save.clean_boot_creates_defaults", _save_clean_boot),
        ("save.clean_rerun_idempotent", _save_clean_rerun),
        ("save.fixture_ini_import_and_buses", _save_fixture_ini),
        ("save.minimal_ini_partial_defaults", _save_minimal_ini),
        ("save.clamped_ini_bus_gains", _save_clamped_ini),
        ("save.missing_ini_creates_default", _save_missing_ini),
        ("save.corrupt_ini_recovers_default", _save_corrupt_ini),
        ("save.local_app_data_roots", _save_local_app_data),
        ("save.local_app_data_config_override", _save_local_app_data_override),
        ("save.newer_version_refused", _save_newer_refused),
        ("save.corrupt_save_recovered", _save_corrupt_save_recovered),
        ("save.unknown_property_culture_rewrite", _save_unknown_property_rewrite),
    ]
    # Note: save.missing_ini and save.corrupt_ini each add a second follow-up
    # check inside their function; registering here covers the primary check
    # and exception guards for both stages via the same wrapper.
    for check_id, fn in checks:
        before = len(runner.checks)
        runner.run_check("save", check_id, lambda f=fn: f(runner))
        if len(runner.checks) == before:
            pass  # exception fallback already recorded by run_check


# ---------------------------------------------------------------------------
# Replay group
# ---------------------------------------------------------------------------

FLOW_PRESSES = [
    (4, "Confirm", 0x40000000),   # Enter
    (6, "Confirm", 0x40000000),
    (8, "Confirm", 0x40000000),
    (10, "Menu", 0x80000000),     # Escape
    (12, "Down", 0x08000000),     # Down arrow (key id 27)
    (14, "Confirm", 0x40000000),
    (16, "Down", 0x08000000),
    (18, "Confirm", 0x40000000),
    (20, "Cancel", 0x100000000),  # Backspace (key id 32)
    (22, "Confirm", 0x40000000),
]
FLOW_RAW_BITS = {frame: bit for frame, _, bit in FLOW_PRESSES}


def expected_flow_model() -> dict[str, Any]:
    """Independently derived DGRP v1 model for the 30-tick flow script."""
    press_by_frame = {frame: action for frame, action, _ in FLOW_PRESSES}
    frames: list[dict[str, Any]] = []
    for i in range(30):
        ts = int(round(i * 1_000_000_000 / 60))
        events: list[dict[str, Any]] = []
        # RawKeyboard snapshots: key press on even script frames, release
        # snapshot (bits=0) on the following idle frame.
        if i in FLOW_RAW_BITS:
            events.append({"t_ns": ts, "kind": "keyboard", "bits": FLOW_RAW_BITS[i]})
        elif 5 <= i <= 23 and (i - 5) % 2 == 0:
            events.append({"t_ns": ts, "kind": "keyboard", "bits": 0})
        # Logical actions: press at frame f, release at f+1, and a decay
        # (all flags clear, held_frames=0) at f+2 unless the same action is
        # pressed again on that frame.  Same-frame logical events are emitted
        # in ascending logical-action enum order.
        logical: list[tuple[int, dict[str, Any]]] = []
        if i in press_by_frame:
            action = press_by_frame[i]
            logical.append((O.ACTION_IDS[action], {
                "t_ns": ts, "kind": "logical", "action": action, "set": "GameControls",
                "held": True, "just_pressed": True, "just_released": False,
                "repeated": False, "held_frames": 1,
                "x": 0.0, "y": 0.0, "magnitude": 0.0,
            }))
        release_action = press_by_frame.get(i - 1)
        if release_action is not None:
            logical.append((O.ACTION_IDS[release_action], {
                "t_ns": ts, "kind": "logical", "action": release_action,
                "set": "GameControls", "held": False, "just_pressed": False,
                "just_released": True, "repeated": False, "held_frames": 0,
                "x": 0.0, "y": 0.0, "magnitude": 0.0,
            }))
        decay_action = press_by_frame.get(i - 2)
        if decay_action is not None and press_by_frame.get(i) != decay_action:
            logical.append((O.ACTION_IDS[decay_action], {
                "t_ns": ts, "kind": "logical", "action": decay_action,
                "set": "GameControls", "held": False, "just_pressed": False,
                "just_released": False, "repeated": False, "held_frames": 0,
                "x": 0.0, "y": 0.0, "magnitude": 0.0,
            }))
        logical.sort(key=lambda pair: pair[0])
        events.extend(ev for _, ev in logical)
        frames.append({
            "t_ns": ts,
            "real_dt": 1.0 / 60.0,
            "paused": False,
            "events": events,
        })
    return {
        "format": "dg-replay",
        "version": 1,
        "scenario": "flow",
        "config": {
            "fixed_dt": 1.0 / 60.0,
            "max_fixed_steps_per_frame": 8,
            "max_frame_dt": 0.25,
            "stop_on_empty_stack": True,
            "input": {
                "stick_deadzone": O.f32(0.2),
                "stick_outer_deadzone": O.f32(0.95),
                "stick_as_dpad_threshold": O.f32(0.5),
                "trigger_deadzone": O.f32(0.1),
                "repeat_delay_frames": 12,
                "repeat_interval_frames": 4,
            },
        },
        "expected_trace_hash": FLOW_TRACE_HASH,
        "frames": frames,
    }


def _replay_base(runner: AcceptanceRunner) -> list[Any]:
    return runner.base_args(160, 90) + ["--skip-boot-flow", "--skip-splash"]


def _flow_record_binary(runner: AcceptanceRunner) -> dict[str, Any]:
    """Run the binary record scenario; returns artifacts used by later checks."""
    out_dir = runner.work / "replay"
    out_dir.mkdir(parents=True, exist_ok=True)
    dgrp = out_dir / "flow.dgrp"
    trace = out_dir / "flow_record.trace"
    args = _replay_base(runner) + [
        "--ticks", "30", "--script", str(runner.flow_script),
        "--record-replay", str(dgrp), "--trace", str(trace),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    return {"proc": proc, "cmd": cmd, "dgrp": dgrp, "trace": trace}


def _replay_record_binary_check(runner: AcceptanceRunner, state: dict[str, Any]) -> None:
    proc = state["proc"]
    dgrp = state["dgrp"]
    trace_path = state["trace"]
    cmd = state["cmd"]
    expected_model = expected_flow_model()
    expected_binary = O.encode_dgrp_binary(expected_model)
    trace_text, trace = runner._trace(trace_path)
    out = O.parse_stdout_fields(proc.stdout)
    data = dgrp.read_bytes()
    try:
        parsed = O.parse_dgrp_binary(data)
        parsed_sha = O.sha256_hex(O.encode_dgrp_binary(parsed))
        binary_matches_model = parsed == expected_model
        event_counts = {
            "keyboard": sum(1 for f in parsed["frames"] for e in f["events"]
                            if e["kind"] == "keyboard"),
            "logical": sum(1 for f in parsed["frames"] for e in f["events"]
                           if e["kind"] == "logical"),
            "frames": len(parsed["frames"]),
            "events": sum(len(f["events"]) for f in parsed["frames"]),
        }
    except ValueError as exc:
        binary_matches_model = False
        parsed_sha = f"parse-error: {exc}"
        event_counts = {}
    expected_stdout = {
        "ticks_run": "30", "final_state": "gameplay", "final_stack": "gameplay",
        "score": "30", "boot_error": "None", "boot_trace_hash": "2b8c6beb61a230ed",
        "replay": "recorded", "replay_format": "binary",
        "replay_frames": "30", "replay_events": "48",
    }
    observed = {
        "exit": proc.returncode,
        "stdout_fields": _pick(out, expected_stdout.keys()),
        "trace_lines": len(trace["lines"]),
        "trace_digest": O.sha256_nonconfig_trace(trace_text),
        "trace_file_sha256": O.sha256_hex(trace_path.read_bytes()),
        "stdout_trace_sha256_matches_file": out.get("trace_sha256") == O.sha256_hex(trace_path.read_bytes()),
        "dgrp_bytes": len(data),
        "dgrp_sha256": O.sha256_hex(data),
        "binary_matches_independent_encoder": data == expected_binary,
        "parsed_matches_independent_model": binary_matches_model,
        "event_counts": event_counts,
        "stored_expected_hash": parsed.get("expected_trace_hash") if isinstance(parsed, dict) else None,
        "stored_hash_equals_trace_digest": (
            isinstance(parsed, dict)
            and parsed.get("expected_trace_hash") == O.sha256_nonconfig_trace(trace_text)
        ),
    }
    expected = {
        "exit": 0,
        "stdout_fields": expected_stdout,
        "trace_lines": 50,
        "trace_digest": FLOW_TRACE_HASH,
        "trace_file_sha256": "83756adb5822543d5a7260101be379a580c59c919a1e61ca8ee379aea0e103f4",
        "stdout_trace_sha256_matches_file": True,
        "dgrp_bytes": len(expected_binary),
        "dgrp_sha256": FLOW_BINARY_SHA256,
        "binary_matches_independent_encoder": True,
        "parsed_matches_independent_model": True,
        "event_counts": {"keyboard": 20, "logical": 28, "frames": 30, "events": 48},
        "stored_expected_hash": FLOW_TRACE_HASH,
        "stored_hash_equals_trace_digest": True,
    }
    runner.add("replay", "replay.record_binary_matches_independent_model",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _replay_record_json(runner: AcceptanceRunner, state: dict[str, Any]) -> None:
    out_dir = runner.work / "replay"
    jpath = out_dir / "flow.json"
    trace_path = out_dir / "flow_json_record.trace"
    args = _replay_base(runner) + [
        "--ticks", "30", "--script", str(runner.flow_script),
        "--record-replay", str(jpath), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    expected_model = expected_flow_model()
    expected_json = O.encode_replay_json(expected_model).encode("ascii")
    raw = jpath.read_bytes() if jpath.is_file() else b""
    trace_text, trace = runner._trace(trace_path)
    binary_bytes = state["dgrp"].read_bytes()
    record_trace_text = state["trace"].read_text(encoding="utf-8")
    observed: dict[str, Any] = {
        "exit": proc.returncode,
        "replay_format": O.parse_stdout_fields(proc.stdout).get("replay_format"),
        "replay_frames": O.parse_stdout_fields(proc.stdout).get("replay_frames"),
        "replay_events": O.parse_stdout_fields(proc.stdout).get("replay_events"),
        "json_bytes": len(raw),
        "json_ascii_single_line": raw.isascii() and raw.count(b"\n") <= 1,
        "json_matches_independent_encoder": raw == expected_json,
        "json_sha256": O.sha256_hex(raw) if raw else None,
        "json_trace_matches_binary_record_trace": trace_text == record_trace_text,
        "digest": O.sha256_nonconfig_trace(trace_text),
    }
    try:
        parsed_json = O.parse_dgrp_json(raw)
        observed["json_root_keys"] = list(json.loads(raw.decode("ascii")).keys())
        observed["json_to_binary_equals_recorded_dgrp"] = (
            O.encode_dgrp_binary(parsed_json) == binary_bytes
        )
    except ValueError as exc:
        observed["json_root_keys"] = f"parse-error: {exc}"
        observed["json_to_binary_equals_recorded_dgrp"] = False
    expected = {
        "exit": 0, "replay_format": "json", "replay_frames": "30",
        "replay_events": "48", "json_bytes": len(expected_json),
        "json_ascii_single_line": True,
        "json_matches_independent_encoder": True,
        "json_sha256": O.sha256_hex(expected_json),
        "json_trace_matches_binary_record_trace": True,
        "digest": FLOW_TRACE_HASH,
        "json_root_keys": O.DGRP_JSON_ROOT_KEYS,
        "json_to_binary_equals_recorded_dgrp": True,
    }
    runner.add("replay", "replay.record_json_matches_independent_model",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _replay_reverify(runner: AcceptanceRunner, state: dict[str, Any],
                     fmt: str, path: Path, ticks_arg: str) -> None:
    out_dir = runner.work / "replay"
    trace_path = out_dir / f"flow_{fmt}_replay.trace"
    args = _replay_base(runner) + [
        "--ticks", ticks_arg, "--replay", str(path), "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    out = O.parse_stdout_fields(proc.stdout)
    trace_text, trace = runner._trace(trace_path)
    record_lines = [line for line in state["trace"].read_text(encoding="utf-8").splitlines()
                    if not line.startswith("config ")]
    replay_lines = [line for line in trace["lines"] if not line.startswith("config ")]
    expected_stdout = {
        "replay": "verified", "replay_format": fmt, "replay_frames": "30",
        "replay_events": "48", "final_state": "gameplay", "final_stack": "gameplay",
        "score": "30",
    }
    observed = {
        "exit": proc.returncode,
        "stdout_fields": _pick(out, expected_stdout.keys()),
        "tick_lines": len(trace["ticks"]),
        "nonconfig_lines_equal_record": replay_lines == record_lines,
        "nonconfig_line_count": len(replay_lines),
        "trace_digest": O.sha256_nonconfig_trace(trace_text),
    }
    expected = {
        "exit": 0,
        "stdout_fields": expected_stdout,
        "tick_lines": 30,
        "nonconfig_lines_equal_record": True,
        "nonconfig_line_count": 49,
        "trace_digest": FLOW_TRACE_HASH,
    }
    runner.add("replay", f"replay.replay_{fmt}_verified_ignores_ticks",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _replay_rerecord_deterministic(runner: AcceptanceRunner, state: dict[str, Any]) -> None:
    dgrp2 = runner.work / "replay" / "flow2.dgrp"
    args = _replay_base(runner) + [
        "--ticks", "30", "--script", str(runner.flow_script),
        "--record-replay", str(dgrp2),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    first = state["dgrp"].read_bytes()
    second = dgrp2.read_bytes() if dgrp2.is_file() else b""
    observed = {
        "exit": proc.returncode,
        "bytes_equal_first_record": second == first,
        "sha256": O.sha256_hex(second) if second else None,
        "replay_format": O.parse_stdout_fields(proc.stdout).get("replay_format"),
        "replay_frames": O.parse_stdout_fields(proc.stdout).get("replay_frames"),
        "replay_events": O.parse_stdout_fields(proc.stdout).get("replay_events"),
    }
    expected = {
        "exit": 0, "bytes_equal_first_record": True,
        "sha256": FLOW_BINARY_SHA256, "replay_format": "binary",
        "replay_frames": "30", "replay_events": "48",
    }
    runner.add("replay", "replay.binary_rerecord_byte_identical",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _replay_tamper_checks(runner: AcceptanceRunner, state: dict[str, Any]) -> None:
    out_dir = runner.work / "replay"
    jpath = out_dir / "flow.json"
    canonical_json = jpath.read_text(encoding="utf-8")

    def tampered_json_hash() -> None:
        root = json.loads(canonical_json)
        h = root["expected_trace_hash"]
        root["expected_trace_hash"] = ("1" if h[0] != "1" else "2") + h[1:]
        bad_hash = root["expected_trace_hash"]
        path = out_dir / "tamper_hash.json"
        path.write_text(json.dumps(root, separators=(",", ":")), encoding="utf-8")
        args = _replay_base(runner) + ["--replay", str(path)]
        proc, cmd = runner.run_runtime(args)
        runner._last_command = cmd
        out = O.parse_stdout_fields(proc.stdout)
        err = proc.stderr.strip()
        expected_err = (
            "dg_runtime: replay verification failed: replay trace mismatch: "
            f"expected={bad_hash} actual={FLOW_TRACE_HASH}"
        )
        observed = {
            "exit": proc.returncode,
            "stderr": err,
            "replay": out.get("replay"),
            "replay_format": out.get("replay_format"),
            "replay_frames": out.get("replay_frames"),
            "replay_events": out.get("replay_events"),
        }
        expected = {
            "exit": 6, "stderr": expected_err, "replay": "mismatch",
            "replay_format": "json", "replay_frames": "30", "replay_events": "48",
        }
        runner.add("replay", "replay.tampered_expected_hash_exit6",
                   proc.returncode == 6 and observed == expected,
                   expected, observed, cmd)

    def tampered_binary_raw_key() -> None:
        model = expected_flow_model()
        ev = model["frames"][4]["events"][0]
        assert ev["kind"] == "keyboard"
        ev["bits"] = 0x40000001  # Enter + A: valid bits, changed derived logical state
        path = out_dir / "tamper_raw.dgrp"
        path.write_bytes(O.encode_dgrp_binary(model))
        args = _replay_base(runner) + ["--replay", str(path)]
        proc, cmd = runner.run_runtime(args)
        runner._last_command = cmd
        out = O.parse_stdout_fields(proc.stdout)
        err = proc.stderr.strip()
        observed = {
            "exit": proc.returncode,
            "stderr": err,
            "stdout_ticks_run": out.get("ticks_run"),
            "stdout_final_state": out.get("final_state"),
            "stdout_has_replay_fields": any(k.startswith("replay") for k in out),
        }
        expected = {
            "exit": 6,
            "stderr": (
                "dg_runtime: replay verification failed: replay frame 4 logical input "
                "mismatch: replay records 1 logical event(s), derived state changed 2"
            ),
            # Binary logical mismatch aborts inside ReplayPlayer before the
            # stdout summary adds replay=... fields; only the ticks_run line prints.
            "stdout_ticks_run": "4", "stdout_final_state": "-",
            "stdout_has_replay_fields": False,
        }
        runner.add("replay", "replay.tampered_binary_raw_mismatch_exit6",
                   proc.returncode == 6 and observed == expected,
                   expected, observed, cmd)

    runner.run_check("replay", "replay.tampered_expected_hash_exit6", tampered_json_hash)
    runner.run_check("replay", "replay.tampered_binary_raw_mismatch_exit6", tampered_binary_raw_key)


def _replay_negative_cases(runner: AcceptanceRunner, state: dict[str, Any]) -> None:
    out_dir = runner.work / "replay"
    base = _replay_base(runner)
    binary = state["dgrp"].read_bytes()
    canonical_json = (out_dir / "flow.json").read_text(encoding="utf-8")
    cases: list[tuple[str, Path, int, list[str], dict[str, str] | None]] = []

    def add_case(name: str, path: Path, exit_code: int,
                 err_contains: list[str], stdout_expect: dict[str, str] | None = None) -> None:
        cases.append((name, path, exit_code, err_contains, stdout_expect))

    add_case("missing_file", out_dir / "missing_replay.dgrp", 1,
             ["replay load error: cannot open replay file:"])
    p = out_dir / "bad_magic.bin"
    m = bytearray(binary); m[0:4] = b"XXXX"; p.write_bytes(m)
    add_case("bad_magic_treated_as_json", p, 1,
             ["replay load error: json at offset 0"])
    p = out_dir / "truncated_body.bin"
    p.write_bytes(binary[: len(binary) // 2])
    add_case("truncated_body", p, 1, ["replay load error: binary: truncated body"])
    p = out_dir / "bad_crc.bin"
    m = bytearray(binary); m[-10] ^= 0x55; p.write_bytes(m)
    add_case("bad_body_crc", p, 1, ["replay load error: binary: body CRC-32 mismatch"])
    p = out_dir / "bad_version.bin"
    m = bytearray(binary); struct.pack_into("<H", m, 4, 2); p.write_bytes(m)
    add_case("binary_version_2", p, 1, ["replay load error: binary: unsupported version 2"])
    p = out_dir / "bad_reserved.bin"
    m = bytearray(binary); struct.pack_into("<H", m, 6, 1); p.write_bytes(m)
    add_case("binary_reserved_nonzero", p, 1,
             ["replay load error: binary: header reserved field must be 0"])
    p = out_dir / "bad_end.bin"
    m = bytearray(binary); m[-1] = 0x41; p.write_bytes(m)
    add_case("bad_end_marker", p, 1,
             ["replay load error: binary: missing or corrupt end marker"])
    p = out_dir / "trailing.bin"
    p.write_bytes(binary + b"JUNK")
    add_case("trailing_bytes", p, 1,
             ["replay load error: binary: trailing bytes after end marker"])

    root = json.loads(canonical_json)
    p = out_dir / "json_extra_root.json"
    root_extra = dict(root); root_extra["extra"] = 1
    p.write_text(json.dumps(root_extra, separators=(",", ":")), encoding="utf-8")
    add_case("json_extra_root_key", p, 1,
             ["replay load error: json: root: wrong number of keys"])
    p = out_dir / "json_dup_version.json"
    p.write_text(canonical_json.replace('"version":1', '"version":1,"version":1', 1),
                 encoding="utf-8")
    add_case("json_duplicate_version", p, 1,
             ["replay load error: json at offset", "duplicate object key 'version'"])
    p = out_dir / "json_version_2.json"
    p.write_text(canonical_json.replace('"version":1', '"version":2', 1), encoding="utf-8")
    add_case("json_version_2", p, 1,
             ["replay load error: json: unsupported version 2"])
    root_empty = json.loads(canonical_json)
    root_empty["expected_trace_hash"] = ""
    p = out_dir / "json_empty_hash.json"
    p.write_text(json.dumps(root_empty, separators=(",", ":")), encoding="utf-8")
    add_case("json_empty_expected_hash", p, 1,
             ["dg_runtime: error: replay has no expected trace digest"])
    root_bad = json.loads(canonical_json)
    root_bad["expected_trace_hash"] = "xyz"
    p = out_dir / "json_bad_hash_format.json"
    p.write_text(json.dumps(root_bad, separators=(",", ":")), encoding="utf-8")
    add_case("json_bad_expected_hash_format", p, 1,
             ["replay load error:", "expected_trace_hash"])

    for name, path, exit_code, err_contains, stdout_expect in cases:
        def run_one(name: str = name, path: Path = path, exit_code: int = exit_code,
                    err_contains: list[str] = err_contains,
                    stdout_expect: dict[str, str] | None = stdout_expect) -> None:
            args = base + ["--replay", str(path)]
            proc, cmd = runner.run_runtime(args)
            runner._last_command = cmd
            err = proc.stderr.strip()
            missing_substrings = [s for s in err_contains if s not in err]
            out = O.parse_stdout_fields(proc.stdout)
            stdout_ok = True
            observed_stdout: dict[str, Any] = {}
            if stdout_expect is not None:
                observed_stdout = _pick(out, stdout_expect.keys())
                stdout_ok = observed_stdout == stdout_expect
            observed = {
                "exit": proc.returncode,
                "missing_stderr_substrings": missing_substrings,
                "stderr": err,
            }
            if stdout_expect is not None:
                observed["stdout_fields"] = observed_stdout
            expected: dict[str, Any] = {
                "exit": exit_code, "missing_stderr_substrings": [],
                "stderr_contains": err_contains,
            }
            if stdout_expect is not None:
                expected["stdout_fields"] = stdout_expect
            ok = (proc.returncode == exit_code and not missing_substrings and stdout_ok)
            runner.add("replay", f"replay.reject_{name}", ok, expected, observed, cmd)

        runner.run_check("replay", f"replay.reject_{name}", run_one)


def _replay_verify_golden(runner: AcceptanceRunner) -> None:
    args = ["--verify-replay-golden"]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    observed_entries: dict[str, dict[str, str]] = {}
    for line in lines:
        if line.startswith("replay-golden: entry="):
            fields = O.parse_kv_tokens(line.replace("replay-golden: ", ""))
            observed_entries[fields.get("entry", "")] = {
                k: fields.get(k) for k in ("passed", "expected", "actual")
            }
    summary_line = next(
        (line for line in lines if line.startswith("replay-golden: total=")), ""
    )
    observed = {
        "exit": proc.returncode,
        "entries": observed_entries,
        "summary_line": summary_line,
    }
    expected = {
        "exit": 0,
        "entries": {
            name: {"passed": "1", "expected": digest, "actual": digest}
            for name, digest in REPLAY_GOLDEN.items()
        },
        "summary_line": "replay-golden: total=2 checked=2 passed=2 failed=0 ok=1",
    }
    runner.add("replay", "replay.verify_replay_golden",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def group_replay(runner: AcceptanceRunner) -> None:
    state = _flow_record_binary(runner)
    _replay_record_binary_check(runner, state)
    _replay_record_json(runner, state)
    for fmt, path, ticks_arg in (
        ("binary", state["dgrp"], "7"),
        ("json", runner.work / "replay" / "flow.json", "30"),
    ):
        runner.run_check(
            "replay", f"replay.replay_{fmt}_verified_ignores_ticks",
            lambda f=fmt, p=path, t=ticks_arg: _replay_reverify(runner, state, f, p, t),
        )
    runner.run_check(
        "replay", "replay.binary_rerecord_byte_identical",
        lambda: _replay_rerecord_deterministic(runner, state),
    )
    _replay_tamper_checks(runner, state)
    _replay_negative_cases(runner, state)
    _replay_verify_golden(runner)


# ---------------------------------------------------------------------------
# Audio group
# ---------------------------------------------------------------------------

AUDIO_SUMMARY_KEYS = [
    "blocks", "nonzero_blocks", "frames", "one_shots", "voices_started",
    "voices_finished", "peak", "manifest", "cue_requests", "missing_assets",
    "bgm_started", "voice_started", "last_cue", "last_status",
    "bus_master", "bus_bgm", "bus_sfx", "bus_voice",
]
AUDIO_NZ_TICKS = [3, 4, 5, 6, 7, 8, 13, 14, 15, 16, 17, 18]


def _audio_assets(runner: AcceptanceRunner) -> dict[str, Any]:
    root = runner.work / "audio" / "wavroot"
    click = O.write_pcm16_tone(root / "se" / "ClickButton.wav", 440.0, 0.5, 4800)
    cancel = O.write_pcm16_tone(root / "se" / "CancelSelected.wav", 660.0, 0.5, 4800)
    return {"root": root, "click": click, "cancel": cancel}


def _write_audio_cfg(runner: AcceptanceRunner, name: str, text: str) -> Path:
    cfg = runner.work / "audio" / name
    if cfg.exists():
        shutil.rmtree(cfg)
    cfg.mkdir(parents=True)
    (cfg / "GameUserSettings.ini").write_bytes(text.encode("ascii"))
    return cfg


def _audio_run(runner: AcceptanceRunner, tag: str, cfg: Path, assets: Path,
               ticks: int = 20) -> tuple[subprocess.CompletedProcess[str], list[str],
                                         Path, dict[str, Any]]:
    trace_path = runner.work / "audio" / f"{tag}.trace"
    args = runner.base_args() + [
        "--skip-boot-flow", "--skip-splash", "--ticks", str(ticks),
        "--script", str(runner.audio_script),
        "--config-dir", str(cfg), "--audio-assets", str(assets),
        "--trace", str(trace_path),
    ]
    proc, cmd = runner.run_runtime(args)
    runner._last_command = cmd
    _, trace = runner._trace(trace_path)
    return proc, cmd, trace_path, trace


def _audio_expected_summary(master: float, bgm: float, sfx: float, voice: float,
                            wav_peak: float, **overrides: str) -> dict[str, str]:
    base = {
        "blocks": "20", "nonzero_blocks": "12", "frames": "16000",
        "one_shots": "2", "voices_started": "2", "voices_finished": "2",
        "peak": f"{O.expected_peak_output(wav_peak, master, sfx):.4f}",
        "manifest": "loaded", "cue_requests": "2", "missing_assets": "0",
        "bgm_started": "0", "voice_started": "0",
        "last_cue": "se/CancelSelected", "last_status": "Ok",
        "bus_master": f"{master:.4f}", "bus_bgm": f"{bgm:.4f}",
        "bus_sfx": f"{sfx:.4f}", "bus_voice": f"{voice:.4f}",
    }
    base.update(overrides)
    return base


def _audio_check_fixture(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    wav_click = assets["click"]
    wav_cancel = assets["cancel"]
    expected_wav = {
        "format": 1, "channels": 2, "sample_rate": 48000, "bits": 16,
        "frames": 4800, "samples": 9600, "peak_sample": 16384,
        "peak_amplitude": 0.5,
    }
    observed_click = {
        "format": wav_click["fmt"]["format"], "channels": wav_click["fmt"]["channels"],
        "sample_rate": wav_click["fmt"]["sample_rate"], "bits": wav_click["fmt"]["bits"],
        "frames": wav_click["frames"], "samples": wav_click["samples"],
        "peak_sample": wav_click["peak_sample"],
        "peak_amplitude": wav_click["peak_amplitude"],
    }
    observed_cancel = {
        "format": wav_cancel["fmt"]["format"], "channels": wav_cancel["fmt"]["channels"],
        "sample_rate": wav_cancel["fmt"]["sample_rate"], "bits": wav_cancel["fmt"]["bits"],
        "frames": wav_cancel["frames"], "samples": wav_cancel["samples"],
        "peak_sample": wav_cancel["peak_sample"],
        "peak_amplitude": wav_cancel["peak_amplitude"],
    }
    runner.add("audio", "audio.fixture_wav_oracle",
               observed_click == expected_wav and observed_cancel == expected_wav,
               {"click": expected_wav, "cancel": expected_wav},
               {"click": observed_click, "cancel": observed_cancel},
               detail="test-generated 48 kHz stereo PCM16 sine fixtures (not game assets)")

    cfg = _write_audio_cfg(runner, "cfg_fixture", O.FIXTURE_SETTINGS_BYTES.decode("ascii"))
    proc, cmd, trace_path, trace = _audio_run(runner, "tone_fixture", cfg, assets["root"])
    wav_peak = wav_click["peak_amplitude"]
    expected_summary = _audio_expected_summary(0.8, 0.7, 0.6, 0.9, wav_peak)
    observed_summary = _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS)
    observed = {
        "exit": proc.returncode,
        "summary_audio": observed_summary,
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
        "audio_frames": sorted(set(O.trace_audio_frames(trace))),
        "tick_lines": len(trace["ticks"]),
    }
    expected = {
        "exit": 0,
        "summary_audio": expected_summary,
        "audio_nz_ticks": AUDIO_NZ_TICKS,
        "audio_frames": [800],
        "tick_lines": 20,
    }
    runner.add("audio", "audio.tone_fixture_buses_peak",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_check_attenuated(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    text = (
        "[/Script/Bacchus.BCS_GameUserSettings]\n"
        "SoundVolumeMaster=50\nSoundVolumeBGM=70\n"
        "SoundVolumeSE=50\nSoundVolumeVoice=90\n"
    )
    cfg = _write_audio_cfg(runner, "cfg_att", text)
    gains = O.settings_bus_gains(O.parse_ini(text))
    proc, cmd, _, trace = _audio_run(runner, "tone_att", cfg, assets["root"])
    wav_peak = assets["click"]["peak_amplitude"]
    expected_summary = _audio_expected_summary(
        gains["bus_master"], gains["bus_bgm"], gains["bus_sfx"], gains["bus_voice"], wav_peak
    )
    observed = {
        "exit": proc.returncode,
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
    }
    expected = {
        "exit": 0, "summary_audio": expected_summary,
        "audio_nz_ticks": AUDIO_NZ_TICKS,
    }
    runner.add("audio", "audio.attenuated_bus_gains_peak",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_check_clamp(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    text = (
        "[/Script/Bacchus.BCS_GameUserSettings]\n"
        "SoundVolumeMaster=150\nSoundVolumeBGM=70\n"
        "SoundVolumeSE=-20\nSoundVolumeVoice=90\n"
    )
    cfg = _write_audio_cfg(runner, "cfg_clamp", text)
    gains = O.settings_bus_gains(O.parse_ini(text))
    proc, cmd, _, trace = _audio_run(runner, "tone_clamp", cfg, assets["root"])
    expected_summary = _audio_expected_summary(
        gains["bus_master"], gains["bus_bgm"], gains["bus_sfx"], gains["bus_voice"],
        assets["click"]["peak_amplitude"],
        nonzero_blocks="0", peak="0.0000", voices_started="2",
        voices_finished="2", one_shots="2", last_status="Ok",
    )
    observed = {
        "exit": proc.returncode,
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
    }
    expected = {
        "exit": 0, "summary_audio": expected_summary, "audio_nz_ticks": [],
    }
    runner.add("audio", "audio.clamped_gains_silence",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_check_missing_ini(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    cfg = runner.work / "audio" / "cfg_missing_audio"
    if cfg.exists():
        shutil.rmtree(cfg)
    cfg.mkdir(parents=True)
    proc, cmd, _, trace = _audio_run(runner, "tone_missing_ini", cfg, assets["root"])
    ini = cfg / "GameUserSettings.ini"
    created = ini.read_bytes() if ini.is_file() else b""
    expected_summary = _audio_expected_summary(1.0, 1.0, 1.0, 1.0,
                                               assets["click"]["peak_amplitude"])
    observed1 = {
        "exit": proc.returncode,
        "settings_found": trace["summary_save"].get("settings_found"),
        "settings_parse_ok": trace["summary_save"].get("settings_parse_ok"),
        "settings_recovered": trace["summary_save"].get("settings_recovered"),
        "settings_written": trace["summary_save"].get("settings_written"),
        "settings_unknown": trace["summary_save"].get("settings_unknown"),
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
        "ini_bytes": len(created),
        "ini_sha256": O.sha256_hex(created),
        "ini_matches_default": created == O.DEFAULT_SETTINGS_BYTES,
    }
    expected1 = {
        "exit": 0, "settings_found": "0", "settings_parse_ok": "0",
        "settings_recovered": "0", "settings_written": "1",
        "settings_unknown": "0", "summary_audio": expected_summary,
        "audio_nz_ticks": AUDIO_NZ_TICKS, "ini_bytes": 464,
        "ini_sha256": DEFAULT_INI_SHA256, "ini_matches_default": True,
    }
    runner.add("audio", "audio.missing_ini_defaults_mix",
               proc.returncode == 0 and observed1 == expected1,
               expected1, observed1, cmd, proc.stderr.strip())

    proc2, cmd2, _, trace2 = _audio_run(runner, "tone_missing_ini_reload", cfg, assets["root"])
    observed2 = {
        "exit": proc2.returncode,
        "settings_found": trace2["summary_save"].get("settings_found"),
        "settings_parse_ok": trace2["summary_save"].get("settings_parse_ok"),
        "settings_written": trace2["summary_save"].get("settings_written"),
        "summary_audio": _pick(trace2["summary_audio"], AUDIO_SUMMARY_KEYS),
        "ini_unchanged": ini.is_file() and ini.read_bytes() == created,
    }
    expected2 = {
        "exit": 0, "settings_found": "1", "settings_parse_ok": "1",
        "settings_written": "0", "summary_audio": expected_summary,
        "ini_unchanged": True,
    }
    runner.add("audio", "audio.missing_ini_reload_mix",
               proc2.returncode == 0 and observed2 == expected2,
               expected2, observed2, cmd2, proc2.stderr.strip())


def _audio_check_missing_assets(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    empty = runner.work / "audio" / "empty_assets"
    if empty.exists():
        shutil.rmtree(empty)
    empty.mkdir(parents=True)
    cfg = _write_audio_cfg(runner, "cfg_fixture2", O.FIXTURE_SETTINGS_BYTES.decode("ascii"))
    proc, cmd, _, trace = _audio_run(runner, "missing_assets", cfg, empty)
    expected_summary = _audio_expected_summary(
        0.8, 0.7, 0.6, 0.9, assets["click"]["peak_amplitude"],
        nonzero_blocks="0", one_shots="0", voices_started="0",
        voices_finished="0", peak="0.0000", cue_requests="2",
        missing_assets="2", last_cue="se/CancelSelected",
        last_status="AssetUnavailable",
    )
    # Missing assets still advance 800 frames/tick; only check non-zero frames.
    observed = {
        "exit": proc.returncode,
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
        "tick_lines": len(trace["ticks"]),
    }
    expected = {
        "exit": 0, "summary_audio": expected_summary, "audio_nz_ticks": [],
        "tick_lines": 20,
    }
    runner.add("audio", "audio.missing_assets_silent_unavailable",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_check_corrupt_asset(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    root = runner.work / "audio" / "corrupt_assets"
    if root.exists():
        shutil.rmtree(root)
    (root / "se").mkdir(parents=True)
    (root / "se" / "ClickButton.wav").write_bytes(b"not a wav file")
    O.write_pcm16_tone(root / "se" / "CancelSelected.wav", 660.0, 0.5, 4800)
    cfg = _write_audio_cfg(runner, "cfg_fixture3", O.FIXTURE_SETTINGS_BYTES.decode("ascii"))
    proc, cmd, _, trace = _audio_run(runner, "corrupt_click", cfg, root)
    expected_summary = _audio_expected_summary(
        0.8, 0.7, 0.6, 0.9, assets["cancel"]["peak_amplitude"],
        nonzero_blocks="6", one_shots="1", voices_started="1",
        voices_finished="1", missing_assets="1", last_cue="se/CancelSelected",
        last_status="Ok",
    )
    observed = {
        "exit": proc.returncode,
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
    }
    expected = {
        "exit": 0, "summary_audio": expected_summary,
        "audio_nz_ticks": [13, 14, 15, 16, 17, 18],
    }
    runner.add("audio", "audio.corrupt_asset_partial_play",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_check_silent_assets(runner: AcceptanceRunner, assets: dict[str, Any]) -> None:
    root = runner.work / "audio" / "silent_assets"
    if root.exists():
        shutil.rmtree(root)
    O.write_pcm16_tone(root / "se" / "ClickButton.wav", 440.0, 0.0, 4800)
    O.write_pcm16_tone(root / "se" / "CancelSelected.wav", 660.0, 0.0, 4800)
    cfg = _write_audio_cfg(runner, "cfg_fixture4", O.FIXTURE_SETTINGS_BYTES.decode("ascii"))
    proc, cmd, _, trace = _audio_run(runner, "silent_valid", cfg, root)
    expected_summary = _audio_expected_summary(
        0.8, 0.7, 0.6, 0.9, 0.0,
        nonzero_blocks="0", one_shots="2", voices_started="2",
        voices_finished="2", peak="0.0000", missing_assets="0", last_status="Ok",
    )
    observed = {
        "exit": proc.returncode,
        "summary_audio": _pick(trace["summary_audio"], AUDIO_SUMMARY_KEYS),
        "audio_nz_ticks": O.audio_nonzero_tick_numbers(trace),
    }
    expected = {
        "exit": 0, "summary_audio": expected_summary, "audio_nz_ticks": [],
    }
    runner.add("audio", "audio.silent_valid_assets_vs_missing",
               proc.returncode == 0 and observed == expected,
               expected, observed, cmd, proc.stderr.strip())


def _audio_manifest_schema(runner: AcceptanceRunner) -> None:
    path = runner.repo / "data" / "audio" / "audio_cue_manifest.json"
    raw = path.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    assets = manifest.get("assets", {})
    summary = manifest.get("summary", {})
    mix = manifest.get("mix", {})
    observed = {
        "sha256": O.sha256_hex(raw),
        "schema": manifest.get("schema"),
        "assets_count": len(assets),
        "cues_count": len(manifest.get("cues", {})),
        "click_entry": assets.get("se/ClickButton"),
        "cancel_entry": assets.get("se/CancelSelected"),
        "summary_b12_assets": summary.get("b12_assets"),
        "summary_waves": summary.get("waves"),
        "summary_playable_assets": summary.get("playable_assets"),
        "summary_total_cues": summary.get("total_cues"),
        "mix_sample_rate": mix.get("sample_rate"),
        "mix_channels": mix.get("channels"),
        "top_level_sample_rate_present": "sample_rate" in manifest,
    }
    expected = {
        "sha256": AUDIO_MANIFEST_SHA256,
        "schema": "dgps4.audio_cue_manifest/v1",
        "assets_count": 890,
        "cues_count": 100,
        "click_entry": {"cat": "se", "fam": "ui", "prio": "P0", "conf": "high"},
        "cancel_entry": {"cat": "se", "fam": "ui", "prio": "P0", "conf": "high"},
        "summary_b12_assets": 906,
        "summary_waves": 890,
        "summary_playable_assets": 890,
        "summary_total_cues": 100,
        "mix_sample_rate": 48000,
        "mix_channels": 2,
        "top_level_sample_rate_present": False,
    }
    runner.add("audio", "audio.manifest_schema_and_cues",
               observed == expected, expected, observed)


def group_audio(runner: AcceptanceRunner) -> None:
    assets = _audio_assets(runner)
    _audio_check_fixture(runner, assets)
    runner.run_check("audio", "audio.attenuated_bus_gains_peak",
                     lambda: _audio_check_attenuated(runner, assets))
    runner.run_check("audio", "audio.clamped_gains_silence",
                     lambda: _audio_check_clamp(runner, assets))
    runner.run_check("audio", "audio.missing_ini_defaults_mix",
                     lambda: _audio_check_missing_ini(runner, assets))
    runner.run_check("audio", "audio.missing_assets_silent_unavailable",
                     lambda: _audio_check_missing_assets(runner, assets))
    runner.run_check("audio", "audio.corrupt_asset_partial_play",
                     lambda: _audio_check_corrupt_asset(runner, assets))
    runner.run_check("audio", "audio.silent_valid_assets_vs_missing",
                     lambda: _audio_check_silent_assets(runner, assets))
    runner.run_check("audio", "audio.manifest_schema_and_cues",
                     lambda: _audio_manifest_schema(runner))


# ---------------------------------------------------------------------------
# Gates group (existing repo parity gate + host smoke)
# ---------------------------------------------------------------------------


def _run_repo_tool(runner: AcceptanceRunner, args: list[str]) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(runner.repo / "tools" / "parity" / "run_parity.py")] + args
    return subprocess.run(
        cmd, cwd=str(runner.repo), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=300,
    )


def _gate_parity(runner: AcceptanceRunner) -> None:
    manifest_rel = "tools/parity/goldens/manifest.json"
    manifest = runner.repo / manifest_rel
    manifest_sha = O.sha256_hex(manifest.read_bytes()) if manifest.is_file() else None
    proc = _run_repo_tool(runner, ["gate", "--manifest", manifest_rel])
    output = proc.stdout + proc.stderr
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    pass_entries = []
    for line in lines:
        if line.startswith("[PASS] "):
            pass_entries.append(line.split()[1])
    observed = {
        "exit": proc.returncode,
        "manifest_sha256": manifest_sha,
        "has_gate_pass": "PARITY GATE PASS" in lines,
        "entries_line": next((line for line in lines if line.startswith("entries:")), ""),
        "coverage_line": next((line for line in lines if line.startswith("coverage_ok=")), ""),
        "pass_entries": pass_entries,
    }
    expected = {
        "exit": 0,
        "manifest_sha256": PARITY_MANIFEST_SHA256,
        "has_gate_pass": True,
        "entries_line": (
            "entries: total=6 gate_passed=6 gate_failed=0 loaded_only=0 "
            "sources={'original': 0, 'synthetic': 6}"
        ),
        "coverage_line": "coverage_ok=True coverage_gaps=[]",
        "pass_entries": [
            "synthetic.bar_round", "synthetic.boot_title_menu", "synthetic.result",
            "synthetic.save_load", "synthetic.search", "synthetic.settings",
        ],
    }
    runner.add("gates", "gates.parity_gate", proc.returncode == 0 and observed == expected,
               expected, observed,
               ["python", "tools/parity/run_parity.py", "gate",
                "--manifest", manifest_rel],
               proc.stderr.strip())


def _gate_host_smoke(runner: AcceptanceRunner) -> None:
    proc = _run_repo_tool(runner, [
        "host-smoke", "--host-binary", str(runner.runtime), "--ticks", "30",
    ])
    lines = [line.strip() for line in (proc.stdout + proc.stderr).splitlines() if line.strip()]
    smoke_line = next((line for line in lines if line.startswith("HOST SMOKE ")), "")
    observed = {"exit": proc.returncode, "smoke_line": smoke_line}
    expected = {
        "exit": 0,
        "smoke_line": (
            f"HOST SMOKE PASS ticks=30 records=41 sha256={HOST_SMOKE_SHA256} "
            "screens=boot,title,gameplay final=gameplay"
        ),
    }
    runner.add("gates", "gates.host_smoke", proc.returncode == 0 and observed == expected,
               expected, observed,
               ["python", "tools/parity/run_parity.py", "host-smoke",
                "--host-binary", "dg_runtime.exe", "--ticks", "30"],
               proc.stderr.strip())


def group_gates(runner: AcceptanceRunner) -> None:
    runner.run_check("gates", "gates.parity_gate", lambda: _gate_parity(runner))
    runner.run_check("gates", "gates.host_smoke", lambda: _gate_host_smoke(runner))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _repo_head(repo: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo), capture_output=True,
            text=True, timeout=30,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def parse_scope(text: str) -> list[str]:
    if text.strip().lower() in ("", "all", "*"):
        return list(ALL_GROUPS)
    requested = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [part for part in requested if part not in ALL_GROUPS]
    if unknown:
        raise ValueError(f"unknown scope group(s): {', '.join(unknown)}")
    return [group for group in ALL_GROUPS if group in requested]


def build_result(runner: AcceptanceRunner) -> dict[str, Any]:
    group_stats: dict[str, dict[str, int]] = {}
    for group in ALL_GROUPS:
        entries = [c for c in runner.checks if c["group"] == group]
        if not entries:
            continue
        group_stats[group] = {
            "checks": len(entries),
            "passed": sum(1 for c in entries if c["status"] == "pass"),
            "failed": sum(1 for c in entries if c["status"] == "fail"),
        }
    return {
        "schema": O.SCHEMA,
        "task": "p19",
        "agent": "agent-43",
        "runtime": {
            "file": runner.runtime.name,
            "bytes": runner.runtime_bytes,
            "sha256": runner.runtime_sha256,
        },
        "repo_head": _repo_head(runner.repo),
        "scope": runner.groups,
        "groups": group_stats,
        "summary": {
            "checks": len(runner.checks),
            "passed": sum(1 for c in runner.checks if c["status"] == "pass"),
            "failed": sum(1 for c in runner.checks if c["status"] == "fail"),
        },
        "checks": runner.checks,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent p19 acceptance/parity harness (agent-43 helper slice)",
    )
    parser.add_argument("--runtime", required=True, type=Path,
                        help="path to built dg_runtime.exe under test")
    parser.add_argument("--repo", type=Path,
                        default=Path(__file__).resolve().parents[2],
                        help="repo worktree containing runtime data/goldens/fixtures")
    parser.add_argument("--work-dir", type=Path, default=None,
                        help="scratch directory (default: fresh temp directory)")
    parser.add_argument("--json-out", type=Path, default=None,
                        help="write deterministic check results JSON here")
    parser.add_argument("--scope", default="all",
                        help="comma-separated groups or 'all': " + ",".join(ALL_GROUPS))
    parser.add_argument("--keep-work", action="store_true",
                        help="keep auto-created temp work directory after completion")
    args = parser.parse_args(argv)
    try:
        groups = parse_scope(args.scope)
    except ValueError as exc:
        print(f"p19_acceptance: {exc}", file=sys.stderr)
        return 2
    runtime = args.runtime
    repo = args.repo
    if not runtime.is_file():
        print(f"p19_acceptance: runtime binary not found: {runtime}", file=sys.stderr)
        return 2
    if not repo.is_dir():
        print(f"p19_acceptance: repo/worktree not found: {repo}", file=sys.stderr)
        return 2
    auto_work = args.work_dir is None
    work = Path(tempfile.mkdtemp(prefix="p19_acceptance_")) if auto_work else args.work_dir
    try:
        runner = AcceptanceRunner(runtime, repo, work, groups)
        runners: dict[str, Callable[[AcceptanceRunner], None]] = {
            "self_test": lambda r: r.group_self_test(),
            "save": group_save,
            "input": lambda r: r.group_input(),
            "replay": group_replay,
            "audio": group_audio,
            "gates": group_gates,
        }
        for group in groups:
            print(f"== p19 acceptance group: {group} ==", flush=True)
            runners[group](runner)
        result = build_result(runner)
        summary = result["summary"]
        ok = summary["failed"] == 0 and summary["checks"] > 0
        print(
            f"p19 acceptance: total={summary['checks']} passed={summary['passed']} "
            f"failed={summary['failed']} ok={1 if ok else 0}",
            flush=True,
        )
        if args.json_out is not None:
            out_path = args.json_out
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(result, indent=2, ensure_ascii=True) + "\n",
                encoding="utf-8", newline="\n",
            )
            print(f"p19 acceptance json: {out_path}", flush=True)
        return 0 if ok else 1
    except Exception as exc:  # noqa: BLE001
        print(f"p19_acceptance: setup/runtime exception: {exc}", file=sys.stderr)
        return 2
    finally:
        if auto_work and not args.keep_work:
            json_out_inside = False
            if args.json_out is not None:
                try:
                    args.json_out.resolve().relative_to(work.resolve())
                    json_out_inside = True
                except ValueError:
                    pass
            if not json_out_inside:
                shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())



