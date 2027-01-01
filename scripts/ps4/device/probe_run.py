#!/usr/bin/env python3
"""Offline runner and evidence harness for the standalone dg_ps4_probe payload.

Subcommands:
  offline   Run a host-built dg_ps4_probe binary and validate the offline
            contract (schema, marker-safe lines, JSON/text determinism,
            --skip-video, honest --mode device refusal). No console/network.
  plan      Build a deterministic, network-free dry-run hardware runbook for a
            console host and optional dg_ps4_probe.elf (validates ELF magic and
            SHA-256). Hardware execution is always marked PENDING.
  parse     Classify a captured probe log or JSON report. Only output from a
            PS4 device build (mode=device, device_backends=true, non-host
            platform) is hardware evidence; host offline/refusal output is
            rejected as non-evidence.
  ingest    Parse a captured probe log and, only for genuine hardware
            evidence, write canonical probe lines to <run-dir>/logs/probe.log
            for device_run.py evaluate. Refuses host/offline output.
  selftest  Offline self-test of the parser/classifier/planner using synthetic
            fixtures (no console, no network). With --probe PATH it also runs
            the host-binary offline checks.

Exit codes:
  offline:  0 all host checks passed, 2 probe contract check failed, 1 usage/IO
  plan:     0 plan built (or --out written), 1 validation/usage error
  parse:    0 hardware-pass, 2 hardware-fail or invalid report, 3 non-evidence
            (host offline/refusal), 1 usage/IO error
  ingest:   0 hardware-pass evidence written, 2 hardware-fail written,
            3 non-evidence refused (nothing written), 1 usage/IO error
  selftest: 0 all checks passed, 1 a check failed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PROBE_SCHEMA = "dgps4.probe.v1"
RUN_SCHEMA = "dgps4.probe_run.v1"
PLAN_SCHEMA = "dgps4.probe_plan.v1"

DEFAULT_FTP_PORT = 2121
DEFAULT_LOADER_PORT = 9090
DEFAULT_KLOG_PORT = 3232
DEFAULT_REMOTE_PATH = "/data/dg_probe/dg_ps4_probe.elf"

SUBSYSTEMS = ("audio", "pad", "video", "cleanup")

RE_SCHEMA = re.compile(r"probe:\s*schema=(\S+)")
RE_MODE = re.compile(
    r"probe:\s*mode=(offline|device)\s+platform=(\S+)\s+device_backends=([01])"
    r"(?:\s+skip_video=([01]))?"
)
RE_OFFLINE_CHECK = re.compile(
    r"probe:\s*offline\s+(audio|pad|video|cleanup)\s+(PASS|FAIL|SKIPPED)\b"
)
RE_SKIP_VIDEO = re.compile(r"probe:\s*video check skipped by flag")
RE_RESULT = re.compile(r"probe:\s*RESULT\s+(PASS|FAIL)(?:\s+reason=(\S+))?")
RE_AUDIO = re.compile(r"(?<![A-Za-z0-9_])audio:\s+(.+)$")
RE_SUBSYSTEM = {
    "pad": re.compile(r"(?<![A-Za-z0-9_])pad:\s+RESULT\s+(PASS|FAIL)(?:\s+(.*))?$"),
    "video": re.compile(
        r"(?<![A-Za-z0-9_])video:\s+RESULT\s+(PASS|FAIL)(?:\s+(.*))?$"
    ),
    "cleanup": re.compile(
        r"(?<![A-Za-z0-9_])cleanup:\s+RESULT\s+(PASS|FAIL)(?:\s+(.*))?$"
    ),
}

# Canonical markers that must never appear in offline/host-refused output.
TRIGGER_RE = re.compile(
    r"(?:^|\s)(?:audio|pad|video|cleanup):\s*(?:RESULT|open=)"
    r"|(?<![A-Za-z0-9_])(?:open|running|sampleRate|channels|deviceErrors)="
)

CANONICAL_PATTERNS = (
    RE_SCHEMA,
    RE_MODE,
    RE_OFFLINE_CHECK,
    RE_SKIP_VIDEO,
    RE_RESULT,
    RE_AUDIO,
    RE_SUBSYSTEM["pad"],
    RE_SUBSYSTEM["video"],
    RE_SUBSYSTEM["cleanup"],
)


def fail(message: str, code: int = 1) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def write_text_lf(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_bytes_lf(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_host(host: str) -> str:
    host = host.strip()
    if (
        not host
        or any(ch.isspace() for ch in host)
        or "://" in host
        or "/" in host
        or "\\" in host
    ):
        raise ValueError(
            "host must be a bare IP address or hostname (no scheme, spaces, or path)"
        )
    return host


def normalize_newlines(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text and not text.endswith("\n"):
        text += "\n"
    return text


# --------------------------------------------------------------------------- parsing
def canonical_from_line(line: str) -> str | None:
    """Return the probe-owned marker slice of one (possibly Klog-prefixed) line."""
    best = None
    for pattern in CANONICAL_PATTERNS:
        match = pattern.search(line)
        if match is None:
            continue
        if best is None or match.start() < best:
            best = match.start()
    if best is None:
        return None
    return line[best:].rstrip()


def extract_canonical_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        extracted = canonical_from_line(line)
        if extracted is not None:
            out.append(extracted)
    return out


def _reason_token(tokens: list[str]) -> str:
    for token in tokens:
        if token.startswith("reason="):
            return token[len("reason=") :]
    return ""


def _parse_audio_line(payload: str) -> tuple[str, str]:
    tokens = payload.split()
    if tokens and tokens[0] == "RESULT":
        if len(tokens) >= 2 and tokens[1] == "FAIL":
            return "fail", _reason_token(tokens[2:]) or "audio-failed"
        # The probe emits pass evidence as the canonical key=value markers,
        # never as a bare "audio: RESULT PASS".
        return "fail", "audio-marker-malformed"
    required = {
        "open": "true",
        "running": "true",
        "sampleRate": "48000",
        "channels": "2",
        "deviceErrors": "0",
    }
    observed: dict[str, list[str]] = {}
    for token in tokens:
        if "=" not in token:
            continue
        key, _, value = token.partition("=")
        observed.setdefault(key, []).append(value)
    if all(observed.get(key) == [value] for key, value in required.items()):
        return "pass", ""
    return "fail", "audio-marker-malformed"


def _check_consistency(
    observations: list[str], name: str, issues: list[str]
) -> None:
    distinct = sorted(set(observations))
    if len(distinct) > 1:
        issues.append(f"conflicting {name} markers: {', '.join(distinct)}")


def analyze_lines(raw_lines: list[str]) -> dict:
    """Classify probe output lines as hardware evidence or non-evidence."""
    lines = [line.rstrip("\r") for line in raw_lines]
    issues: list[str] = []
    warnings: list[str] = []

    schema_values: list[str] = []
    mode_values: list[tuple[str, str, str, bool]] = []
    offline_obs: dict[str, list[str]] = {name: [] for name in SUBSYSTEMS}
    subsystem_obs: dict[str, list[tuple[str, str, str]]] = {
        name: [] for name in SUBSYSTEMS
    }
    result_values: list[tuple[str, str]] = []
    skip_marker_seen = False
    markers: dict[str, str] = {}

    for line in lines:
        match = RE_SCHEMA.search(line)
        if match:
            schema_values.append(match.group(1))
        match = RE_MODE.search(line)
        if match:
            mode_values.append(
                (
                    match.group(1),
                    match.group(2),
                    match.group(3),
                    match.group(4) == "1",
                )
            )
        match = RE_OFFLINE_CHECK.search(line)
        if match:
            offline_obs[match.group(1)].append(match.group(2).lower())
        if RE_SKIP_VIDEO.search(line):
            skip_marker_seen = True
        match = RE_RESULT.search(line)
        if match:
            result_values.append((match.group(1), match.group(2) or ""))
        match = RE_AUDIO.search(line)
        if match:
            status, reason = _parse_audio_line(match.group(1))
            subsystem_obs["audio"].append(
                (status, match.group(0).strip(), reason)
            )
        for name, pattern in RE_SUBSYSTEM.items():
            match = pattern.search(line)
            if not match:
                continue
            tokens = (match.group(2) or "").split()
            status = "pass" if match.group(1) == "PASS" else "fail"
            reason = ""
            if status == "fail":
                reason = _reason_token(tokens) or f"{name}-failed"
            subsystem_obs[name].append(
                (status, match.group(0).strip(), reason)
            )

    canonical_lines = extract_canonical_lines(lines)

    probe_schema = schema_values[-1] if schema_values else ""
    if not schema_values:
        issues.append("missing probe schema line")
    elif any(value != PROBE_SCHEMA for value in schema_values):
        issues.append("unexpected probe schema: " + ",".join(sorted(set(schema_values))))
    if len(set(schema_values)) > 1:
        _check_consistency(schema_values, "probe schema", issues)

    mode = ""
    platform = ""
    device_backends = False
    skip_video = False
    if not mode_values:
        issues.append("missing probe mode line")
    else:
        distinct_modes = sorted(
            {(m, p, b, s) for m, p, b, s in mode_values}
        )
        if len(distinct_modes) > 1:
            issues.append("conflicting probe mode lines")
        mode, platform, backend_flag, skip_video = mode_values[-1]
        device_backends = backend_flag == "1"

    final = ""
    final_reason = ""
    if not result_values:
        issues.append("missing probe result line")
    else:
        statuses = {status for status, _ in result_values}
        if len(statuses) > 1:
            issues.append("conflicting probe result lines")
        final, final_reason = result_values[-1]
        final = final.upper()

    checks: dict[str, dict] = {}
    marker_leak = False
    physical_mapping_manual = False
    video_skipped = False

    if mode == "offline":
        for name in SUBSYSTEMS:
            observed = offline_obs[name]
            if not observed:
                checks[name] = {"status": "missing"}
                continue
            _check_consistency(observed, f"offline {name}", issues)
            checks[name] = {"status": observed[-1]}
            if observed[-1] in ("fail", "skipped"):
                reasons = [
                    line
                    for line in canonical_lines
                    if line.startswith(f"probe: offline {name} ")
                ]
                if observed[-1] == "fail":
                    checks[name]["reason"] = "offline-check-failed"
                elif reasons:
                    checks[name]["reason"] = "skipped"
        for name in SUBSYSTEMS:
            if subsystem_obs[name]:
                markers[name] = subsystem_obs[name][-1][1]
        if any(TRIGGER_RE.search(line) for line in lines):
            marker_leak = True
            issues.append("device marker detected in offline output")
        classification = "invalid" if not final else "offline-non-evidence"
        hardware_evidence = False
        if device_backends:
            issues.append("offline report claims device backends")
            classification = "invalid"
        video_skipped = skip_video
    elif mode == "device":
        for name in SUBSYSTEMS:
            observations = subsystem_obs[name]
            if not observations:
                checks[name] = {"status": "missing"}
                continue
            statuses = [status for status, _, _ in observations]
            _check_consistency(statuses, name, issues)
            status, raw, reason = observations[-1]
            markers[name] = raw
            entry: dict = {"status": status}
            if reason:
                entry["reason"] = reason
            checks[name] = entry
        if skip_video:
            if not skip_marker_seen:
                issues.append("skip_video=1 without 'video check skipped' line")
            if subsystem_obs["video"]:
                issues.append("video RESULT marker present with skip_video=1")
            checks["video"] = {
                "status": "skipped" if skip_marker_seen else "missing",
                "reason": "skipped-by-flag",
            }
            video_skipped = bool(skip_marker_seen)
            warnings.append(
                "video check was skipped (--skip-video); full device validation "
                "still requires video evidence"
            )
        elif skip_marker_seen:
            issues.append("skip-video line present but skip_video=0")

        if checks["pad"]["status"] == "pass":
            pad_raw = markers.get("pad", "")
            if "physical_mapping=manual" in pad_raw.split():
                physical_mapping_manual = True
                warnings.append(
                    "pad physical mapping is manual; complete the DS4 mapping "
                    "checklist separately"
                )
            else:
                warnings.append(
                    "pad pass line lacks physical_mapping=manual; verify physical "
                    "mapping separately"
                )

        if not device_backends:
            if (
                platform.endswith("-host")
                and final == "FAIL"
                and final_reason == "device-backends-unavailable"
                and not any(subsystem_obs[name] for name in SUBSYSTEMS)
            ):
                classification = "device-refused-non-evidence"
                hardware_evidence = False
            else:
                issues.append(
                    "device mode without device backends is not hardware evidence"
                )
                classification = "invalid"
                hardware_evidence = False
        elif platform.endswith("-host"):
            issues.append("device_backends=true on host platform")
            classification = "invalid"
            hardware_evidence = False
        elif issues:
            classification = "invalid"
            hardware_evidence = False
        elif final == "PASS":
            required = ["audio", "pad", "cleanup"]
            if not skip_video:
                required.append("video")
            all_pass = all(checks[name]["status"] == "pass" for name in required)
            if all_pass:
                classification = "hardware-pass"
                hardware_evidence = True
            else:
                issues.append(
                    "RESULT PASS is inconsistent with check statuses: "
                    + ", ".join(
                        f"{name}={checks[name]['status']}" for name in required
                    )
                )
                classification = "invalid"
                hardware_evidence = False
        elif final == "FAIL":
            required = ["audio", "pad", "cleanup"]
            if not skip_video:
                required.append("video")
            present = all(
                checks[name]["status"] in ("pass", "fail") for name in required
            )
            any_fail = any(checks[name]["status"] == "fail" for name in required)
            if present and any_fail:
                classification = "hardware-fail"
                hardware_evidence = True
            else:
                issues.append(
                    "RESULT FAIL is inconsistent with check statuses: "
                    + ", ".join(
                        f"{name}={checks[name]['status']}" for name in required
                    )
                )
                classification = "invalid"
                hardware_evidence = False
        else:
            issues.append("missing probe result line")
            classification = "invalid"
            hardware_evidence = False
    else:
        classification = "invalid"
        hardware_evidence = False

    status = "pending"
    if classification == "hardware-pass":
        status = "pass"
    elif classification in ("hardware-fail", "invalid"):
        status = "fail"

    probe_schema_ok = bool(schema_values) and all(
        value == PROBE_SCHEMA for value in schema_values
    )
    return {
        "probe_schema": probe_schema,
        "probe_schema_ok": probe_schema_ok,
        "mode": mode,
        "platform": platform,
        "device_backends": device_backends,
        "skip_video": skip_video,
        "video_skipped": video_skipped,
        "checks": checks,
        "markers": markers,
        "final": final,
        "final_reason": final_reason,
        "reported_passed": final == "PASS",
        "classification": classification,
        "hardware_evidence": hardware_evidence,
        "status": status,
        "issues": issues,
        "warnings": warnings,
        "marker_leak": marker_leak,
        "physical_mapping_manual": physical_mapping_manual,
        "canonical_lines": canonical_lines,
    }


def analyze_text(text: str) -> dict:
    result = analyze_lines(text.splitlines())
    result["source_format"] = "text"
    return result


def _json_check_status(entry: dict) -> str:
    if entry.get("skipped") and not entry.get("executed"):
        return "skipped"
    if entry.get("passed"):
        return "pass"
    if entry.get("executed"):
        return "fail"
    return "missing"


def analyze_json_data(data: object) -> dict:
    if not isinstance(data, dict):
        result = analyze_lines([])
        result["source_format"] = "json"
        result["classification"] = "invalid"
        result["hardware_evidence"] = False
        result["status"] = "fail"
        result["issues"] = ["JSON report is not an object"]
        return result
    lines = data.get("lines")
    json_issues: list[str] = []
    if data.get("schema") != PROBE_SCHEMA:
        json_issues.append(
            f"JSON schema mismatch: {data.get('schema')!r} != {PROBE_SCHEMA!r}"
        )
    if not isinstance(lines, list) or not all(
        isinstance(item, str) for item in lines
    ):
        json_issues.append("JSON report lacks a string 'lines' array")
        result = analyze_lines([])
    else:
        result = analyze_lines(lines)
    result["source_format"] = "json"

    def mismatch(field: str, actual: object, expected: object) -> None:
        if actual != expected:
            json_issues.append(
                f"JSON field {field}={actual!r} disagrees with lines ({expected!r})"
            )

    mismatch("mode", data.get("mode"), result["mode"])
    mismatch("platform", data.get("platform"), result["platform"])
    for field in ("device_backends", "skip_video", "passed"):
        if not isinstance(data.get(field), bool):
            json_issues.append(f"JSON field {field} is not a boolean")
    if isinstance(data.get("device_backends"), bool):
        mismatch("device_backends", data["device_backends"], result["device_backends"])
    if isinstance(data.get("skip_video"), bool):
        mismatch("skip_video", data["skip_video"], result["skip_video"])
    if isinstance(data.get("passed"), bool):
        mismatch("passed", data["passed"], result["reported_passed"])

    checks = data.get("checks")
    if not isinstance(checks, list):
        json_issues.append("JSON report lacks a 'checks' array")
    else:
        json_checks: dict[str, str] = {}
        for entry in checks:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                json_issues.append("JSON check entry is malformed")
                continue
            name = entry["name"]
            if name in json_checks:
                json_issues.append(f"duplicate JSON check entry: {name}")
            json_checks[name] = _json_check_status(entry)
        line_checks = {
            name: result["checks"][name]["status"]
            for name in SUBSYSTEMS
            if result["checks"].get(name, {}).get("status", "missing") != "missing"
        }
        if set(json_checks) != set(line_checks):
            json_issues.append(
                "JSON check names disagree with lines "
                f"(json={sorted(json_checks)}, lines={sorted(line_checks)})"
            )
        for name in sorted(set(json_checks) & set(line_checks)):
            if json_checks[name] != line_checks[name]:
                json_issues.append(
                    f"JSON check {name}={json_checks[name]} disagrees with lines "
                    f"({line_checks[name]})"
                )

    if json_issues:
        for issue in json_issues:
            if issue not in result["issues"]:
                result["issues"].append(issue)
        result["classification"] = "invalid"
        result["hardware_evidence"] = False
        result["status"] = "fail"
    return result


def analyze_bytes(raw: bytes) -> dict:
    text = raw.decode("utf-8", errors="replace")
    stripped = text.lstrip()
    if stripped.startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            result = analyze_lines([])
            result["source_format"] = "json"
            result["classification"] = "invalid"
            result["hardware_evidence"] = False
            result["status"] = "fail"
            result["issues"] = [f"invalid JSON report: {exc}"]
            return result
        return analyze_json_data(data)
    result = analyze_text(text)
    result["source_format"] = "text"
    return result


def analyze_file(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    result = analyze_bytes(raw)
    result["source"] = str(path)
    result["source_bytes"] = len(raw)
    result["source_sha256"] = sha256_bytes(raw)
    return result, raw


def classification_exit(classification: str) -> int:
    if classification == "hardware-pass":
        return 0
    if classification in ("hardware-fail", "invalid"):
        return 2
    return 3


def build_parse_summary(result: dict, source: str) -> dict:
    return {
        "schema": RUN_SCHEMA,
        "command": "parse",
        "source": source,
        "source_format": result.get("source_format", "text"),
        "source_bytes": result.get("source_bytes", 0),
        "source_sha256": result.get("source_sha256", ""),
        "classification": result["classification"],
        "hardware_evidence": result["hardware_evidence"],
        "status": result["status"],
        "mode": result["mode"],
        "platform": result["platform"],
        "device_backends": result["device_backends"],
        "skip_video": result["skip_video"],
        "video_skipped": result["video_skipped"],
        "reported_passed": result["reported_passed"],
        "probe_schema": result["probe_schema"],
        "final_line": (
            f"probe: RESULT {result['final']}"
            + (f" reason={result['final_reason']}" if result["final_reason"] else "")
            if result["final"]
            else ""
        ),
        "checks": {
            name: dict(result["checks"].get(name, {"status": "missing"}))
            for name in SUBSYSTEMS
        },
        "markers": dict(result["markers"]),
        "canonical_lines": list(result["canonical_lines"]),
        "issues": list(result["issues"]),
        "warnings": list(result["warnings"]),
        "marker_leak": result["marker_leak"],
        "physical_mapping_manual": result["physical_mapping_manual"],
    }


# --------------------------------------------------------------------------- offline runner
def _probe_run(probe: Path, args: list[str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(probe), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
    )


def run_host_offline(probe: Path, timeout: float = 30.0) -> dict:
    """Run and validate a host-built dg_ps4_probe binary (no console/network)."""
    checks: list[dict] = []
    artifacts: dict[str, bytes] = {}

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def decode(data: bytes) -> str:
        return data.decode("utf-8", errors="replace")

    try:
        offline1 = _probe_run(probe, ["--mode", "offline"], timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        record("offline.exec", False, str(exc))
        summary = {
            "schema": RUN_SCHEMA,
            "command": "offline",
            "dry_run": False,
            "hardware_evidence": False,
            "probe": {"path": str(probe)},
            "ok": False,
            "checks": checks,
            "summary": {"checks": 1, "passed": 0, "failed": 1},
            "runs": {},
        }
        return summary

    offline1_text = decode(offline1.stdout)
    offline1_err = decode(offline1.stderr)
    artifacts["offline.txt"] = offline1.stdout
    record(
        "offline.exit_zero",
        offline1.returncode == 0,
        f"rc={offline1.returncode} stderr={offline1_err.strip()[:200]}",
    )
    analysis = analyze_text(offline1_text)
    record(
        "offline.schema_mode",
        analysis["classification"] == "offline-non-evidence"
        and analysis["probe_schema"] == PROBE_SCHEMA
        and analysis["mode"] == "offline"
        and analysis["device_backends"] is False,
        f"classification={analysis['classification']} schema={analysis['probe_schema']} "
        f"mode={analysis['mode']} device_backends={analysis['device_backends']}",
    )
    record(
        "offline.checks_pass",
        all(
            analysis["checks"].get(name, {}).get("status") == "pass"
            for name in SUBSYSTEMS
        )
        and analysis["reported_passed"],
        "checks="
        + ",".join(
            f"{name}={analysis['checks'].get(name, {}).get('status')}"
            for name in SUBSYSTEMS
        ),
    )
    record(
        "offline.marker_safe",
        not analysis["marker_leak"] and not TRIGGER_RE.search(offline1_text),
        f"marker_leak={analysis['marker_leak']}",
    )
    record(
        "offline.lf_only",
        b"\r" not in offline1.stdout and offline1.stdout.endswith(b"\n"),
        "output must be LF-terminated with no CR bytes",
    )

    offline2 = _probe_run(probe, ["--mode", "offline"], timeout)
    artifacts["offline_repeat.txt"] = offline2.stdout
    record(
        "offline.text_deterministic",
        offline2.returncode == 0 and offline2.stdout == offline1.stdout,
        f"rc={offline2.returncode} bytes={len(offline2.stdout)}",
    )

    json1 = _probe_run(probe, ["--mode", "offline", "--json"], timeout)
    artifacts["offline.json"] = json1.stdout
    json1_text = decode(json1.stdout)
    json_data: object = None
    json_ok = json1.returncode == 0
    try:
        json_data = json.loads(json1_text)
    except json.JSONDecodeError as exc:
        json_ok = False
        record("json.valid", False, str(exc))
    else:
        record("json.valid", json1.returncode == 0, f"rc={json1.returncode}")
    if isinstance(json_data, dict):
        expected_lines = offline1_text.splitlines()
        data_checks = {
            entry.get("name"): entry
            for entry in json_data.get("checks", [])
            if isinstance(entry, dict)
        }
        record(
            "json.fields",
            json_data.get("schema") == PROBE_SCHEMA
            and json_data.get("mode") == "offline"
            and json_data.get("device_backends") is False
            and json_data.get("skip_video") is False
            and json_data.get("passed") is True
            and len(data_checks) == 4
            and all(
                data_checks.get(name, {}).get("passed") is True
                and data_checks.get(name, {}).get("executed") is True
                and data_checks.get(name, {}).get("skipped") is False
                for name in SUBSYSTEMS
            )
            and analysis["platform"] == json_data.get("platform"),
            f"schema={json_data.get('schema')} mode={json_data.get('mode')} "
            f"passed={json_data.get('passed')} checks={sorted(k for k in data_checks if k)}",
        )
        record(
            "json.lines_match_text",
            json_data.get("lines") == expected_lines,
            f"json_lines={len(json_data.get('lines', []))} text_lines={len(expected_lines)}",
        )
    else:
        record("json.fields", False, "JSON report is not an object")
        record("json.lines_match_text", False, "JSON report is not an object")
    record(
        "json.marker_safe",
        not TRIGGER_RE.search(json1_text),
        "offline JSON report must not contain device markers",
    )
    json2 = _probe_run(probe, ["--mode", "offline", "--json"], timeout)
    artifacts["offline_repeat.json"] = json2.stdout
    record(
        "json.deterministic",
        json2.returncode == 0 and json2.stdout == json1.stdout,
        f"rc={json2.returncode} bytes={len(json2.stdout)}",
    )

    skip1 = _probe_run(probe, ["--mode", "offline", "--skip-video"], timeout)
    artifacts["skip_video.txt"] = skip1.stdout
    skip1_text = decode(skip1.stdout)
    skip_analysis = analyze_text(skip1_text)
    record(
        "skip_video.text",
        skip1.returncode == 0
        and "probe: offline video SKIPPED" in skip1_text
        and "probe: offline video PASS" not in skip1_text
        and skip_analysis["skip_video"] is True
        and skip_analysis["checks"]["video"]["status"] == "skipped"
        and all(
            skip_analysis["checks"][name]["status"] == "pass"
            for name in ("audio", "pad", "cleanup")
        )
        and skip_analysis["reported_passed"]
        and not skip_analysis["marker_leak"]
        and not TRIGGER_RE.search(skip1_text),
        f"rc={skip1.returncode} video={skip_analysis['checks']['video']['status']}",
    )
    skip_json1 = _probe_run(
        probe, ["--mode", "offline", "--skip-video", "--json"], timeout
    )
    artifacts["skip_video.json"] = skip_json1.stdout
    skip_json_text = decode(skip_json1.stdout)
    skip_json_ok = False
    try:
        skip_json = json.loads(skip_json_text)
    except json.JSONDecodeError:
        skip_json = None
    if isinstance(skip_json, dict):
        video_entry = next(
            (
                entry
                for entry in skip_json.get("checks", [])
                if isinstance(entry, dict) and entry.get("name") == "video"
            ),
            {},
        )
        skip_json_ok = (
            skip_json1.returncode == 0
            and skip_json.get("schema") == PROBE_SCHEMA
            and skip_json.get("mode") == "offline"
            and skip_json.get("skip_video") is True
            and skip_json.get("passed") is True
            and video_entry.get("skipped") is True
            and video_entry.get("executed") is False
            and video_entry.get("passed") is False
            and not TRIGGER_RE.search(skip_json_text)
        )
    record(
        "skip_video.json",
        skip_json_ok,
        f"rc={skip_json1.returncode} skip_video="
        f"{skip_json.get('skip_video') if isinstance(skip_json, dict) else None}",
    )
    skip_json2 = _probe_run(
        probe, ["--mode", "offline", "--skip-video", "--json"], timeout
    )
    record(
        "skip_video.deterministic",
        skip_json2.returncode == 0 and skip_json2.stdout == skip_json1.stdout,
        f"rc={skip_json2.returncode} bytes={len(skip_json2.stdout)}",
    )

    refusal = _probe_run(probe, ["--mode", "device"], timeout)
    artifacts["device_refusal.txt"] = refusal.stdout
    refusal_text = decode(refusal.stdout)
    refusal_analysis = analyze_text(refusal_text)
    record(
        "device.refusal_honest",
        refusal.returncode == 2
        and refusal_analysis["classification"] == "device-refused-non-evidence"
        and refusal_analysis["mode"] == "device"
        and refusal_analysis["device_backends"] is False
        and refusal_analysis["final"] == "FAIL"
        and refusal_analysis["final_reason"] == "device-backends-unavailable"
        and "RESULT PASS" not in refusal_text
        and not TRIGGER_RE.search(refusal_text)
        and not refusal_analysis["marker_leak"],
        f"rc={refusal.returncode} classification={refusal_analysis['classification']}",
    )

    usage = _probe_run(probe, ["--not-a-flag"], timeout)
    record(
        "usage.error_exit_1",
        usage.returncode == 1 and "usage error" in decode(usage.stderr),
        f"rc={usage.returncode}",
    )
    help_run = _probe_run(probe, ["--help"], timeout)
    record(
        "usage.help_exit_0",
        help_run.returncode == 0
        and "Usage: dg_ps4_probe" in decode(help_run.stdout),
        f"rc={help_run.returncode}",
    )

    with tempfile.TemporaryDirectory(prefix="dg_probe_log_") as tmp:
        log_path = Path(tmp) / "probe.log"
        log_run = _probe_run(
            probe, ["--mode", "offline", "--log-file", str(log_path)], timeout
        )
        log_bytes = log_path.read_bytes() if log_path.is_file() else b""
        artifacts["offline.log-file.txt"] = log_bytes
        record(
            "log_file.matches_stdout",
            log_run.returncode == 0
            and log_run.stdout == offline1.stdout
            and log_bytes == offline1.stdout,
            f"rc={log_run.returncode} file_bytes={len(log_bytes)}",
        )

    failed = [entry for entry in checks if not entry["ok"]]
    summary = {
        "schema": RUN_SCHEMA,
        "command": "offline",
        "dry_run": False,
        "hardware_evidence": False,
        "probe": {
            "path": str(probe),
            "bytes": probe.stat().st_size if probe.is_file() else 0,
            "sha256": sha256_file(probe) if probe.is_file() else "",
        },
        "platform": analysis["platform"],
        "ok": not failed,
        "checks": checks,
        "summary": {
            "checks": len(checks),
            "passed": len(checks) - len(failed),
            "failed": len(failed),
        },
        "runs": {
            "offline_text_sha256": sha256_bytes(offline1.stdout),
            "offline_json_sha256": sha256_bytes(json1.stdout),
            "skip_video_json_sha256": sha256_bytes(skip_json1.stdout),
            "device_refusal_sha256": sha256_bytes(refusal.stdout),
        },
        "artifacts": artifacts,
    }
    return summary


def cmd_offline(args: argparse.Namespace) -> int:
    probe_text = args.probe or os.environ.get("DG_PS4_PROBE")
    if not probe_text:
        return fail("--probe PATH (or DG_PS4_PROBE) is required for offline checks")
    if args.timeout <= 0:
        return fail("--timeout must be positive")
    probe = Path(probe_text)
    if not probe.is_file():
        return fail(f"probe binary not found: {probe}")
    summary = run_host_offline(probe, args.timeout)
    artifacts = summary.pop("artifacts", {})
    if args.out_dir:
        out_dir = Path(args.out_dir)
        try:
            for name, data in artifacts.items():
                write_bytes_lf(out_dir / name, data)
            write_text_lf(
                out_dir / "summary.json", json.dumps(summary, indent=2) + "\n"
            )
        except OSError as exc:
            return fail(f"cannot write --out-dir {out_dir}: {exc}")
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for entry in summary["checks"]:
            verdict = "PASS" if entry["ok"] else "FAIL"
            line = f"{verdict} {entry['name']}"
            if entry["detail"] and not entry["ok"]:
                line += f": {entry['detail']}"
            print(line)
        counts = summary["summary"]
        print(
            f"probe_run offline: {counts['passed']}/{counts['checks']} checks passed "
            f"(host binary {summary['probe']['path']} sha256={summary['probe']['sha256']})"
        )
    return 0 if summary["ok"] else 2


# --------------------------------------------------------------------------- plan
def inspect_elf_artifact(path_text: str) -> dict:
    path = Path(path_text)
    if not path.is_file():
        raise ValueError(f"ELF artifact not found: {path}")
    size = path.stat().st_size
    if size == 0:
        raise ValueError(f"ELF artifact is empty: {path}")
    with path.open("rb") as handle:
        head = handle.read(4)
    if head != b"\x7fELF":
        raise ValueError(
            f"not an ELF (expected magic 7f 45 4c 46): {path}"
        )
    return {
        "path": str(path),
        "bytes": size,
        "sha256": sha256_file(path),
        "magic_ok": True,
    }


def build_plan(
    host: str,
    run_id: str,
    run_dir: str,
    elf: dict | None,
    ftp_port: int,
    loader_port: int,
    klog_port: int,
    remote_path: str,
    seconds: float,
) -> dict:
    elf_path = elf["path"] if elf else "<path-to-dg_ps4_probe.elf>"
    steps = [
        {
            "phase": "0-preflight",
            "id": "0.1",
            "title": (
                "Record console facts (model, firmware, GoldHEN build, LAN IP, "
                "exploit, recovery, FTP/BinLoader/Klog ports)"
            ),
            "hardware": True,
            "commands": [],
            "expected_evidence": "docs/ps4/device_run_checklist.md filled in",
        },
        {
            "phase": "0-preflight",
            "id": "0.2",
            "title": "TCP reachability probe for FTP, loader and Klog ports",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_probe.py {host} "
                f"--ports {ftp_port},{loader_port},{klog_port} --json"
            ],
            "expected_evidence": "connect-only probe JSON recorded in run notes",
        },
        {
            "phase": "0-preflight",
            "id": "0.3",
            "title": "Query PayLoader/BinLoader HTTP status endpoint",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_payload.py {host} "
                f"--port {loader_port} --status --mode http --json"
            ],
            "expected_evidence": "loader status JSON (HTTP 200 / ready state)",
        },
        {
            "phase": "1-artifacts",
            "id": "1.1",
            "title": (
                "Verify dg_ps4_probe.elf from the PS4 cross-compile matrix "
                "(ELF magic + SHA-256 against SHA256SUMS.txt)"
            ),
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/device_run.py plan {host} "
                f"--run-id {run_id} --elf {elf_path} --json"
            ],
            "expected_evidence": "artifacts.elf.magic_ok=true and matching sha256",
        },
        {
            "phase": "1-artifacts",
            "id": "1.2",
            "title": (
                "Confirm the console launch route accepts the ELF payload "
                "(GoldHEN BinLoader raw/ELF support or confirmed ELF launcher); "
                "do not assume direct ELF loading"
            ),
            "hardware": True,
            "commands": [],
            "expected_evidence": "confirmed launch route recorded in run notes",
        },
        {
            "phase": "2-deploy",
            "id": "2.1",
            "title": "Create device-run evidence directory and pending run record",
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/device_run.py init-run {run_dir} "
                f"--run-id {run_id} --host {host}"
            ],
            "expected_evidence": f"{run_dir}/run_record.json and {run_dir}/checklist.md",
        },
        {
            "phase": "2-deploy",
            "id": "2.2",
            "title": "Upload the PS4 probe ELF to the console over FTP",
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py put {host} {elf_path} "
                f"{remote_path} --anonymous --makedirs --json"
            ],
            "expected_evidence": f"ps4_ftp.py summary shows {remote_path} bytes/sha256",
        },
        {
            "phase": "2-deploy",
            "id": "2.3",
            "title": (
                "Start Klog capture in a second terminal BEFORE launching the "
                "probe (stop with --seconds or Ctrl+C after the probe exits)"
            ),
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_log_capture.py {host} "
                f"--port {klog_port} --out {run_dir}/logs/klog_probe.log "
                f"--seconds {seconds:g} --json"
            ],
            "expected_evidence": f"{run_dir}/logs/klog_probe.log (raw bytes + sha256)",
        },
        {
            "phase": "2-deploy",
            "id": "2.4",
            "title": (
                "Launch the probe on the console through the confirmed route "
                "(payload send is one candidate: only if the GoldHEN loader "
                "accepts the ELF; never retry automatically after connect). "
                "Probe defaults to --mode device on a PS4 payload build and "
                "drives AudioOut tone, scePad/UserService poll and 720p "
                "VideoOut upload/flip/present checks, then releases resources."
            ),
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_payload.py {host} {elf_path} "
                f"--port {loader_port} --mode tcp --framing raw --json"
            ],
            "expected_evidence": (
                "Klog shows probe: schema=dgps4.probe.v1, mode=device "
                "platform=ps4-orbis device_backends=1 and probe: RESULT PASS"
            ),
        },
        {
            "phase": "2-deploy",
            "id": "2.5",
            "title": (
                "Capture console visual evidence for the VideoOut test frame "
                "(Share screenshot or confirmed capture device), pull it over "
                "FTP and rename it to captures/video.png (device_run.py video "
                "evaluation requires a valid video capture in addition to the "
                "video: RESULT PASS marker)"
            ),
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py pull-latest {host} "
                f"--dest {run_dir}/captures --kind photo --anonymous --json",
                f"rename downloaded file to {run_dir}/captures/video.png (or .jpg)",
            ],
            "expected_evidence": f"{run_dir}/captures/video*.png|jpg valid image",
        },
        {
            "phase": "3-parse",
            "id": "3.1",
            "title": "Parse and classify the captured probe output offline",
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/probe_run.py parse "
                f"{run_dir}/logs/klog_probe.log --json"
            ],
            "expected_evidence": (
                "classification=hardware-pass, hardware_evidence=true, exit 0 "
                "(host/offline output is rejected as non-evidence)"
            ),
        },
        {
            "phase": "3-parse",
            "id": "3.2",
            "title": (
                "Ingest genuine hardware output into logs/probe.log for the "
                "device-run evaluator (refuses offline/host output)"
            ),
            "hardware": False,
            "commands": [
                f"python scripts/ps4/device/probe_run.py ingest "
                f"{run_dir}/logs/klog_probe.log --run-dir {run_dir} --json"
            ],
            "expected_evidence": f"{run_dir}/logs/probe.log written with canonical lines",
        },
        {
            "phase": "4-verify",
            "id": "4.1",
            "title": (
                "Hash evidence, evaluate subsystems and render the strict "
                "sign-off (probe covers audio/pad/video/cleanup only; other "
                "subsystems stay PENDING unless validated separately)"
            ),
            "hardware": False,
            "commands": [
                f'python scripts/ps4/device/evidence_manifest.py {run_dir} '
                f'--run-id {run_id} --note "dg_ps4_probe run {run_id}"',
                f"python scripts/ps4/device/device_run.py evaluate {run_dir} --json",
                f"python scripts/ps4/device/device_run.py signoff {run_dir} "
                f"--out {run_dir}/signoff.md --strict",
            ],
            "expected_evidence": (
                f"{run_dir}/run_record.json: audio/pad/video/cleanup pass, "
                "other subsystems pending unless separately evidenced"
            ),
        },
        {
            "phase": "5-cleanup",
            "id": "5.1",
            "title": (
                "Remove the uploaded ELF from the console and leave it at XMB; "
                "record manual DS4 physical mapping results in run notes"
            ),
            "hardware": True,
            "commands": [
                f"python scripts/ps4/device/ps4_ftp.py rm {host} {remote_path} "
                f"--anonymous --json",
                f"python scripts/ps4/device/ps4_ftp.py rmdir {host} "
                f"/data/dg_probe --anonymous --json",
            ],
            "expected_evidence": (
                "probe cleanup: RESULT PASS marker in logs/probe.log; staging "
                "path removed; manual physical mapping checklist completed"
            ),
        },
    ]
    test_matrix = [
        {
            "id": "T0",
            "scope": "host",
            "check": "dg_ps4_probe --mode offline",
            "expected": (
                "exit 0, marker-safe probe: lines, audio/pad/video/cleanup pass, "
                "probe: RESULT PASS (NOT hardware evidence)"
            ),
            "hardware_status": "NOT_REQUIRED",
        },
        {
            "id": "T1",
            "scope": "host",
            "check": "dg_ps4_probe --mode offline --skip-video --json",
            "expected": "exit 0, valid dgps4.probe.v1 JSON, video SKIPPED",
            "hardware_status": "NOT_REQUIRED",
        },
        {
            "id": "T2",
            "scope": "host",
            "check": "dg_ps4_probe --mode device",
            "expected": (
                "exit 2, device_backends=0, probe: RESULT FAIL "
                "reason=device-backends-unavailable, no device markers"
            ),
            "hardware_status": "NOT_REQUIRED",
        },
        {
            "id": "T3",
            "scope": "host",
            "check": "probe_run.py selftest + scripts/ps4/device/selftest.py",
            "expected": "offline self-tests pass, no network",
            "hardware_status": "NOT_REQUIRED",
        },
        {
            "id": "D1",
            "scope": "PS4",
            "check": "AudioOut 48 kHz stereo runtime tone and teardown",
            "expected": (
                "audio: open=true running=true sampleRate=48000 channels=2 "
                "deviceErrors=0"
            ),
            "hardware_status": "PENDING",
        },
        {
            "id": "D2",
            "scope": "PS4",
            "check": "scePad/UserService session plus manual DS4 mapping",
            "expected": (
                "pad: RESULT PASS mapping=automated physical_mapping=manual; "
                "manual DS4 mapping checklist"
            ),
            "hardware_status": "PENDING",
        },
        {
            "id": "D3",
            "scope": "PS4",
            "check": "720p VideoOut upload/flip/pixel check plus screenshot",
            "expected": "video: RESULT PASS and captures/video*.png|jpg",
            "hardware_status": "PENDING",
        },
        {
            "id": "D4",
            "scope": "PS4",
            "check": "Resource teardown after device checks",
            "expected": (
                "cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1"
            ),
            "hardware_status": "PENDING",
        },
        {
            "id": "D5",
            "scope": "PS4",
            "check": "Overall device probe result",
            "expected": (
                "probe: RESULT PASS with mode=device platform=ps4-orbis "
                "device_backends=1"
            ),
            "hardware_status": "PENDING",
        },
    ]
    return {
        "schema": PLAN_SCHEMA,
        "dry_run": True,
        "network_attempted": False,
        "hardware_executed": False,
        "status": "PENDING_HARDWARE",
        "host": host,
        "run_id": run_id,
        "run_dir": run_dir,
        "ports": {"ftp": ftp_port, "loader": loader_port, "klog": klog_port},
        "remote_path": remote_path,
        "seconds": seconds,
        "artifact": elf,
        "probe_schema": PROBE_SCHEMA,
        "expected_evidence": {
            "text_markers": [
                "probe: schema=dgps4.probe.v1",
                "probe: mode=device platform=ps4-orbis device_backends=1",
                "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0",
                "pad: RESULT PASS",
                "video: RESULT PASS",
                "cleanup: RESULT PASS",
                "probe: RESULT PASS",
            ],
            "capture": f"{run_dir}/captures/video*.png|jpg (manual console capture)",
            "evidence_log": f"{run_dir}/logs/probe.log",
            "classification": (
                "hardware-pass requires mode=device, device_backends=true, "
                "non-host platform and consistent pass markers"
            ),
            "non_evidence": (
                "host --mode offline and host --mode device refusal output is "
                "rejected by parse/ingest"
            ),
        },
        "test_matrix": test_matrix,
        "steps": steps,
    }


def _port_value(name: str, value: int) -> int:
    if not 1 <= value <= 65535:
        raise ValueError(f"{name} must be between 1 and 65535")
    return value


def cmd_plan(args: argparse.Namespace) -> int:
    try:
        host = validate_host(args.host)
        ftp_port = _port_value("--ftp-port", args.ftp_port)
        loader_port = _port_value("--loader-port", args.loader_port)
        klog_port = _port_value("--klog-port", args.klog_port)
        if args.seconds <= 0:
            raise ValueError("--seconds must be positive")
        if not args.remote_path.startswith("/"):
            raise ValueError("--remote-path must be an absolute console path")
        run_id = args.run_id.strip()
        if not run_id or any(ch.isspace() for ch in run_id):
            raise ValueError("--run-id must be non-empty without whitespace")
        run_dir = args.run_dir or f"runs/{run_id}"
        elf = inspect_elf_artifact(args.elf) if args.elf else None
    except ValueError as exc:
        return fail(str(exc), 1)
    plan = build_plan(
        host,
        run_id,
        run_dir,
        elf,
        ftp_port,
        loader_port,
        klog_port,
        args.remote_path,
        args.seconds,
    )
    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            write_text_lf(out_path, json.dumps(plan, indent=2) + "\n")
        except OSError as exc:
            return fail(f"cannot write plan {out_path}: {exc}", 1)
    if args.json:
        print(json.dumps(plan, indent=2))
    else:
        print(
            f"DRY-RUN PLAN command=probe_run.py plan host={host} run_id={run_id} "
            f"run_dir={run_dir} steps={len(plan['steps'])} "
            f"status={plan['status']} no network operations"
        )
        if elf:
            print(
                f"ARTIFACT elf {elf['path']} bytes={elf['bytes']} "
                f"sha256={elf['sha256']} magic_ok={elf['magic_ok']}"
            )
        print("TEST MATRIX")
        for entry in plan["test_matrix"]:
            print(
                f"  [{entry['id']}] ({entry['scope']}, {entry['hardware_status']}) "
                f"{entry['check']}: {entry['expected']}"
            )
        print("STEPS")
        for step in plan["steps"]:
            print(f"[{step['id']}] {step['title']} (hardware={step['hardware']})")
            for command in step["commands"]:
                print(f"    $ {command}")
            print(f"    evidence: {step['expected_evidence']}")
        if args.out:
            print(f"PLAN WRITTEN {args.out}")
    return 0


# --------------------------------------------------------------------------- parse / ingest
def _print_parse_human(summary: dict) -> None:
    print(
        f"CLASSIFICATION {summary['classification']} "
        f"hardware_evidence={str(summary['hardware_evidence']).lower()} "
        f"exit={classification_exit(summary['classification'])}"
    )
    if summary["mode"]:
        print(
            f"REPORT mode={summary['mode']} platform={summary['platform'] or '-'} "
            f"device_backends={str(summary['device_backends']).lower()} "
            f"skip_video={str(summary['skip_video']).lower()}"
        )
    check_text = " ".join(
        f"{name}={summary['checks'][name]['status']}"
        for name in SUBSYSTEMS
    )
    print(f"CHECKS {check_text}")
    if summary["final_line"]:
        print(f"RESULT {summary['final_line']}")
    for warning in summary["warnings"]:
        print(f"WARNING {warning}")
    for issue in summary["issues"]:
        print(f"ISSUE {issue}")


def cmd_parse(args: argparse.Namespace) -> int:
    if args.file == "-":
        raw = sys.stdin.buffer.read()
        result = analyze_bytes(raw)
        result["source"] = "<stdin>"
        result["source_bytes"] = len(raw)
        result["source_sha256"] = sha256_bytes(raw)
    else:
        path = Path(args.file)
        if not path.is_file():
            return fail(f"capture file not found: {path}", 1)
        try:
            result, _ = analyze_file(path)
        except OSError as exc:
            return fail(f"cannot read capture {path}: {exc}", 1)
    summary = build_parse_summary(result, result["source"])
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        _print_parse_human(summary)
    return classification_exit(result["classification"])


def cmd_ingest(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        return fail(f"capture file not found: {path}", 1)
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        return fail(
            f"run directory not found: {run_dir} (run device_run.py init-run first)",
            1,
        )
    name = args.name
    if (
        not name
        or Path(name).name != name
        or name in (".", "..")
        or Path(name).suffix.lower() not in (".log", ".txt")
    ):
        return fail("--name must be a plain .log or .txt file name", 1)
    try:
        result, raw = analyze_file(path)
    except OSError as exc:
        return fail(f"cannot read capture {path}: {exc}", 1)
    summary = build_parse_summary(result, str(path))
    summary["command"] = "ingest"
    summary["run_dir"] = str(run_dir)
    summary["written"] = None
    summary["refused"] = False
    if not result["hardware_evidence"]:
        summary["refused"] = True
        summary["warnings"].append(
            "refusing to ingest non-hardware evidence (classification="
            + result["classification"]
            + ")"
        )
        if args.json:
            print(json.dumps(summary, indent=2))
        print(
            f"ERROR: refusing to ingest non-evidence capture "
            f"(classification={result['classification']}); no file written",
            file=sys.stderr,
        )
        return 3
    dest = run_dir / "logs" / name
    if dest.exists() and not args.force:
        return fail(f"evidence file already exists (use --force to replace): {dest}", 1)
    canonical = result["canonical_lines"]
    if not canonical:
        return fail("capture contains no probe marker lines to ingest", 2)
    payload = ("\n".join(canonical) + "\n").encode("utf-8")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as handle:
            handle.write(payload)
    except OSError as exc:
        return fail(f"cannot write {dest}: {exc}", 1)
    summary["written"] = str(dest)
    summary["written_bytes"] = len(payload)
    summary["written_sha256"] = sha256_bytes(payload)
    summary["lines_written"] = len(canonical)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"INGEST {result['classification']} lines={len(canonical)} "
            f"bytes={len(payload)} sha256={summary['written_sha256']} -> {dest}"
        )
        for warning in summary["warnings"]:
            print(f"WARNING {warning}")
        for issue in summary["issues"]:
            print(f"ISSUE {issue}")
    return 0 if result["classification"] == "hardware-pass" else 2


# --------------------------------------------------------------------------- selftest
DEVICE_PASS_LINES = [
    "probe: schema=dgps4.probe.v1",
    "probe: mode=device platform=ps4-orbis device_backends=1 skip_video=0",
    (
        "audio: open=true running=true sampleRate=48000 channels=2 "
        "deviceErrors=0 callbacks=5 blocks_submitted=4 frames_rendered=5120 "
        "device_errors=0 media_frames=5120"
    ),
    (
        "pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 "
        "fresh_frames=3 user_resolved=1 user_id=2 initial_user_calls=1 "
        "foreground_user_calls=0 user_init_calls=0 read_ok=3 read_failures=0 "
        "open_attempts=1 pad_close_calls=1 pad_close_failures=0 "
        "user_terminate_calls=0 user_terminate_failures=0"
    ),
    (
        "video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 "
        "upload_failures=0 flips_submitted=4 flips_completed=3 "
        "buffer_allocations=1 buffer_releases=1 allocator_releases=1"
    ),
    "cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1",
    "probe: RESULT PASS",
]

HOST_OFFLINE_LINES = [
    "probe: schema=dgps4.probe.v1",
    "probe: mode=offline platform=windows-host device_backends=0 skip_video=0",
    (
        "probe: offline audio PASS detail=host fake runtime rendered and "
        "submitted blocks callbacks=5 blocks_submitted=4 frames_rendered=5120 "
        "device_errors=0 media_frames=5120"
    ),
    (
        "probe: offline pad PASS detail=faked DS4 Cross/Circle mapped through "
        "integration polls=3 fresh_frames=3 user_id=2 pad_close_calls=1 "
        "user_terminate_calls=1"
    ),
    (
        "probe: offline video PASS detail=faked VideoOut uploaded frames and "
        "completed flips uploads=4 uploaded_frames=4 upload_failures=0 "
        "flips_submitted=4 flips_completed=3"
    ),
    "probe: offline cleanup PASS detail=host fake resources released resources_held=0",
    "probe: RESULT PASS",
]

HOST_REFUSAL_LINES = [
    "probe: schema=dgps4.probe.v1",
    "probe: mode=device platform=windows-host device_backends=0",
    "probe: RESULT FAIL reason=device-backends-unavailable",
]


def _device_pass_json(lines: list[str]) -> dict:
    return {
        "schema": PROBE_SCHEMA,
        "requested_mode": "auto",
        "mode": "device",
        "platform": "ps4-orbis",
        "device_backends": True,
        "skip_video": False,
        "passed": True,
        "error": "unknown",
        "checks": [
            {
                "name": name,
                "executed": True,
                "skipped": False,
                "passed": True,
                "detail": "",
                "metrics": [],
            }
            for name in SUBSYSTEMS
        ],
        "lines": list(lines),
    }


def run_selftest(probe: Path | None) -> dict:
    checks: list[dict] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(condition), "detail": detail})

    text = "\n".join(DEVICE_PASS_LINES) + "\n"
    result = analyze_text(text)
    check(
        "parse.device_pass_text",
        result["classification"] == "hardware-pass"
        and result["hardware_evidence"] is True
        and all(result["checks"][name]["status"] == "pass" for name in SUBSYSTEMS)
        and result["reported_passed"] is True
        and len(result["canonical_lines"]) == len(DEVICE_PASS_LINES),
        f"classification={result['classification']} issues={result['issues']}",
    )

    klog_text = "\n".join(
        f"[Klog] 2026-12-29T12:00:00Z [INFO ] {line}"
        for line in DEVICE_PASS_LINES
    ) + "\n"
    result = analyze_text(klog_text)
    check(
        "parse.device_pass_klog_prefixed",
        result["classification"] == "hardware-pass"
        and result["hardware_evidence"] is True
        and result["canonical_lines"] == DEVICE_PASS_LINES,
        f"classification={result['classification']} issues={result['issues']}",
    )

    fail_lines = list(DEVICE_PASS_LINES)
    fail_lines[2] = "audio: RESULT FAIL reason=device-errors callbacks=1"
    fail_lines[-1] = "probe: RESULT FAIL reason=checks-failed"
    fail_result = analyze_text("\n".join(fail_lines) + "\n")
    check(
        "parse.device_fail_text",
        fail_result["classification"] == "hardware-fail"
        and fail_result["hardware_evidence"] is True
        and fail_result["checks"]["audio"]["status"] == "fail"
        and fail_result["checks"]["pad"]["status"] == "pass"
        and classification_exit(fail_result["classification"]) == 2,
        f"classification={fail_result['classification']} issues={fail_result['issues']}",
    )

    skip_lines = [
        "probe: schema=dgps4.probe.v1",
        "probe: mode=device platform=ps4-orbis device_backends=1 skip_video=1",
        DEVICE_PASS_LINES[2],
        DEVICE_PASS_LINES[3],
        "probe: video check skipped by flag",
        DEVICE_PASS_LINES[5],
        "probe: RESULT PASS",
    ]
    skip_result = analyze_text("\n".join(skip_lines) + "\n")
    check(
        "parse.device_skip_video",
        skip_result["classification"] == "hardware-pass"
        and skip_result["hardware_evidence"] is True
        and skip_result["video_skipped"] is True
        and skip_result["checks"]["video"]["status"] == "skipped"
        and any("skipped" in warning for warning in skip_result["warnings"]),
        f"classification={skip_result['classification']} issues={skip_result['issues']}",
    )

    offline_text = "\n".join(HOST_OFFLINE_LINES) + "\n"
    offline_result = analyze_text(offline_text)
    check(
        "parse.host_offline_non_evidence",
        offline_result["classification"] == "offline-non-evidence"
        and offline_result["hardware_evidence"] is False
        and classification_exit(offline_result["classification"]) == 3
        and not offline_result["marker_leak"],
        f"classification={offline_result['classification']} issues={offline_result['issues']}",
    )

    refusal_result = analyze_text("\n".join(HOST_REFUSAL_LINES) + "\n")
    check(
        "parse.host_device_refusal_non_evidence",
        refusal_result["classification"] == "device-refused-non-evidence"
        and refusal_result["hardware_evidence"] is False
        and classification_exit(refusal_result["classification"]) == 3,
        f"classification={refusal_result['classification']} issues={refusal_result['issues']}",
    )

    leak_lines = [
        "probe: schema=dgps4.probe.v1",
        "probe: mode=offline platform=linux-host device_backends=0 skip_video=0",
        "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0",
        "probe: offline audio PASS detail=fake",
        "probe: RESULT PASS",
    ]
    leak_result = analyze_text("\n".join(leak_lines) + "\n")
    check(
        "parse.offline_marker_leak_flagged",
        leak_result["marker_leak"] is True
        and leak_result["classification"] == "offline-non-evidence"
        and leak_result["hardware_evidence"] is False
        and any("device marker" in issue for issue in leak_result["issues"]),
        f"classification={leak_result['classification']} issues={leak_result['issues']}",
    )

    inconsistent_lines = list(DEVICE_PASS_LINES)
    inconsistent_lines[2] = "audio: RESULT FAIL reason=device-errors callbacks=1"
    inconsistent = analyze_text("\n".join(inconsistent_lines) + "\n")
    check(
        "parse.device_inconsistent_pass_invalid",
        inconsistent["classification"] == "invalid"
        and inconsistent["hardware_evidence"] is False
        and classification_exit(inconsistent["classification"]) == 2,
        f"classification={inconsistent['classification']} issues={inconsistent['issues']}",
    )

    host_backends_lines = list(DEVICE_PASS_LINES)
    host_backends_lines[1] = (
        "probe: mode=device platform=windows-host device_backends=1 skip_video=0"
    )
    host_backends = analyze_text("\n".join(host_backends_lines) + "\n")
    check(
        "parse.device_host_platform_rejected",
        host_backends["classification"] == "invalid"
        and host_backends["hardware_evidence"] is False,
        f"classification={host_backends['classification']} issues={host_backends['issues']}",
    )

    missing_cleanup_lines = [
        line for line in DEVICE_PASS_LINES if not line.startswith("cleanup:")
    ]
    missing_cleanup = analyze_text("\n".join(missing_cleanup_lines) + "\n")
    check(
        "parse.device_missing_cleanup_invalid",
        missing_cleanup["classification"] == "invalid"
        and missing_cleanup["hardware_evidence"] is False
        and missing_cleanup["checks"]["cleanup"]["status"] == "missing",
        f"classification={missing_cleanup['classification']} issues={missing_cleanup['issues']}",
    )

    bad_audio_lines = list(DEVICE_PASS_LINES)
    bad_audio_lines[2] = "audio: open=true running=true sampleRate=44100 channels=2 deviceErrors=0"
    bad_audio = analyze_text("\n".join(bad_audio_lines) + "\n")
    check(
        "parse.device_audio_format_invalid",
        bad_audio["classification"] == "invalid"
        and bad_audio["hardware_evidence"] is False
        and bad_audio["checks"]["audio"]["status"] == "fail",
        f"classification={bad_audio['classification']} issues={bad_audio['issues']}",
    )

    bare_audio_pass_lines = list(DEVICE_PASS_LINES)
    bare_audio_pass_lines[2] = "audio: RESULT PASS"
    bare_audio_pass = analyze_text("\n".join(bare_audio_pass_lines) + "\n")
    check(
        "parse.device_audio_bare_result_pass_rejected",
        bare_audio_pass["classification"] == "invalid"
        and bare_audio_pass["hardware_evidence"] is False
        and bare_audio_pass["checks"]["audio"]["status"] == "fail",
        f"classification={bare_audio_pass['classification']} issues={bare_audio_pass['issues']}",
    )

    json_result = analyze_json_data(_device_pass_json(DEVICE_PASS_LINES))
    check(
        "parse.json_device_pass",
        json_result["classification"] == "hardware-pass"
        and json_result["hardware_evidence"] is True
        and json_result["source_format"] == "json",
        f"classification={json_result['classification']} issues={json_result['issues']}",
    )
    tampered_json = _device_pass_json(DEVICE_PASS_LINES)
    tampered_json["passed"] = False
    tampered_result = analyze_json_data(tampered_json)
    check(
        "parse.json_tamper_invalid",
        tampered_result["classification"] == "invalid"
        and tampered_result["hardware_evidence"] is False
        and any("passed" in issue for issue in tampered_result["issues"]),
        f"classification={tampered_result['classification']} issues={tampered_result['issues']}",
    )

    garbage = analyze_text("hello world\nnot a probe report\n")
    check(
        "parse.garbage_invalid",
        garbage["classification"] == "invalid"
        and garbage["hardware_evidence"] is False
        and classification_exit(garbage["classification"]) == 2,
        f"classification={garbage['classification']} issues={garbage['issues']}",
    )

    with tempfile.TemporaryDirectory(prefix="dg_probe_selftest_") as tmp:
        good_elf = Path(tmp) / "dg_ps4_probe.elf"
        good_elf.write_bytes(b"\x7fELF" + b"\x00" * 60)
        elf_info = inspect_elf_artifact(str(good_elf))
        check(
            "plan.elf_validation",
            elf_info["magic_ok"] is True
            and elf_info["bytes"] == 64
            and elf_info["sha256"] == sha256_bytes(good_elf.read_bytes()),
            f"elf={elf_info}",
        )
        bad_elf = Path(tmp) / "bad.elf"
        bad_elf.write_bytes(b"not-an-elf")
        bad_rejected = False
        try:
            inspect_elf_artifact(str(bad_elf))
        except ValueError:
            bad_rejected = True
        missing_rejected = False
        try:
            inspect_elf_artifact(str(Path(tmp) / "missing.elf"))
        except ValueError:
            missing_rejected = True
        check(
            "plan.elf_rejects_non_elf_and_missing",
            bad_rejected and missing_rejected,
            f"bad_rejected={bad_rejected} missing_rejected={missing_rejected}",
        )
        plan_a = build_plan(
            "192.0.2.10",
            "selftest",
            "runs/selftest",
            elf_info,
            DEFAULT_FTP_PORT,
            DEFAULT_LOADER_PORT,
            DEFAULT_KLOG_PORT,
            DEFAULT_REMOTE_PATH,
            30.0,
        )
        plan_b = build_plan(
            "192.0.2.10",
            "selftest",
            "runs/selftest",
            elf_info,
            DEFAULT_FTP_PORT,
            DEFAULT_LOADER_PORT,
            DEFAULT_KLOG_PORT,
            DEFAULT_REMOTE_PATH,
            30.0,
        )
        plan_text = json.dumps(plan_a)
        check(
            "plan.deterministic_dry_run",
            plan_a == plan_b
            and plan_a["dry_run"] is True
            and plan_a["network_attempted"] is False
            and plan_a["hardware_executed"] is False
            and plan_a["status"] == "PENDING_HARDWARE"
            and plan_a["schema"] == PLAN_SCHEMA
            and all(step["hardware"] is False for step in plan_a["steps"]
                    if step["id"] in ("1.1", "2.1", "3.1", "3.2", "4.1"))
            and "ps4_log_capture.py" in plan_text
            and "probe_run.py ingest" in plan_text
            and "device_run.py evaluate" in plan_text
            and "deviceErrors=0" in plan_text
            and "PENDING" in plan_text,
            f"status={plan_a['status']} steps={len(plan_a['steps'])}",
        )

    if probe is not None:
        offline_summary = run_host_offline(probe)
        check(
            "offline.host_binary",
            offline_summary["ok"] is True,
            f"path={probe} summary={offline_summary['summary']}",
        )

    failed = [entry for entry in checks if not entry["ok"]]
    return {
        "schema": RUN_SCHEMA,
        "command": "selftest",
        "dry_run": True,
        "network_attempted": False,
        "ok": not failed,
        "checks": checks,
        "summary": {
            "checks": len(checks),
            "passed": len(checks) - len(failed),
            "failed": len(failed),
        },
    }


def cmd_selftest(args: argparse.Namespace) -> int:
    probe: Path | None = None
    if args.probe:
        probe = Path(args.probe)
        if not probe.is_file():
            return fail(f"probe binary not found: {probe}", 1)
    summary = run_selftest(probe)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for entry in summary["checks"]:
            verdict = "PASS" if entry["ok"] else "FAIL"
            line = f"{verdict} {entry['name']}"
            if entry["detail"] and not entry["ok"]:
                line += f": {entry['detail']}"
            print(line)
        counts = summary["summary"]
        print(
            f"probe_run selftest: {counts['passed']}/{counts['checks']} checks passed"
        )
    return 0 if summary["ok"] else 1


# --------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Offline runner, planner and evidence harness for dg_ps4_probe "
            "(host offline checks, dry-run hardware runbook, strict parse/ingest)."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_offline = sub.add_parser(
        "offline",
        help="run a host-built dg_ps4_probe binary and validate offline checks",
    )
    p_offline.add_argument(
        "--probe", help="host dg_ps4_probe binary (or set DG_PS4_PROBE)"
    )
    p_offline.add_argument(
        "--timeout", type=float, default=30.0, help="per-run timeout seconds (default: 30)"
    )
    p_offline.add_argument(
        "--out-dir", help="optional directory for captured raw outputs and summary.json"
    )
    p_offline.add_argument("--json", action="store_true", help="emit JSON summary")
    p_offline.set_defaults(func=cmd_offline)

    p_plan = sub.add_parser(
        "plan", help="build a deterministic, network-free hardware runbook plan"
    )
    p_plan.add_argument("host", help="console IP address or hostname")
    p_plan.add_argument("--run-id", default="run1", help="run identifier (default: run1)")
    p_plan.add_argument(
        "--run-dir", help="evidence run directory (default: runs/<run-id>)"
    )
    p_plan.add_argument(
        "--elf", help="optional dg_ps4_probe.elf to validate (ELF magic + SHA-256)"
    )
    p_plan.add_argument("--ftp-port", type=int, default=DEFAULT_FTP_PORT)
    p_plan.add_argument("--loader-port", type=int, default=DEFAULT_LOADER_PORT)
    p_plan.add_argument("--klog-port", type=int, default=DEFAULT_KLOG_PORT)
    p_plan.add_argument(
        "--remote-path",
        default=DEFAULT_REMOTE_PATH,
        help=f"console path for the uploaded ELF (default: {DEFAULT_REMOTE_PATH})",
    )
    p_plan.add_argument(
        "--seconds",
        type=float,
        default=30.0,
        help="Klog capture duration seconds (default: 30)",
    )
    p_plan.add_argument("--out", help="optional file to write the JSON plan")
    p_plan.add_argument("--json", action="store_true", help="emit JSON plan")
    p_plan.set_defaults(func=cmd_plan)

    p_parse = sub.add_parser(
        "parse", help="classify a captured probe log/JSON report (strict evidence rules)"
    )
    p_parse.add_argument("file", help="captured text/Xlog log or JSON report ('-' for stdin)")
    p_parse.add_argument("--json", action="store_true", help="emit JSON summary")
    p_parse.set_defaults(func=cmd_parse)

    p_ingest = sub.add_parser(
        "ingest",
        help="write canonical probe lines to <run-dir>/logs/probe.log for device_run.py",
    )
    p_ingest.add_argument("file", help="captured probe log or JSON report")
    p_ingest.add_argument("--run-dir", required=True, help="device_run.py run directory")
    p_ingest.add_argument(
        "--name", default="probe.log", help="target file name under logs/ (default: probe.log)"
    )
    p_ingest.add_argument(
        "--force", action="store_true", help="replace an existing evidence log"
    )
    p_ingest.add_argument("--json", action="store_true", help="emit JSON summary")
    p_ingest.set_defaults(func=cmd_ingest)

    p_self = sub.add_parser(
        "selftest", help="offline self-test of parser/classifier/planner"
    )
    p_self.add_argument(
        "--probe", help="optional host dg_ps4_probe binary to also validate offline"
    )
    p_self.add_argument("--json", action="store_true", help="emit JSON summary")
    p_self.set_defaults(func=cmd_selftest)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
