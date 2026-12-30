#!/usr/bin/env python3
"""Independent p29 marker-contract verifier (helper slice, agent-9).

Task p29 wires the wave-5 device markers and telemetry into the real PS4 ELF.
This tool is a read-only, stdlib-only verifier that checks the *contract* three
independent ways:

  1. emitter scan   - canonical marker/telemetry string literals must be
                      present in PS4-reachable sources or, preferably, in a
                      real ELF binary (--elf); gates 11-12 check the manifest
                      and evaluator scripts.
  2. sample check   - lines actually emitted by a host harness or captured run
                      (--samples FILE) are classified independently from the
                      frozen p82 contract regexes and compared against the live
                      device_run.evaluate_run() result on a throw-away run
                      directory (never hardware evidence).
  3. run-dir check  - an existing run directory (--run-dir DIR) is classified
                      independently and compared gate-by-gate with
                      device_run.evaluate_run() and evidence_manifest.

The frozen contract is analysis/ps4/device_markers.json (schema
dgps4.device_markers.v1, task p82, commit 26ee9962 on agent-32/p82). It is read
from the local tree when merged, otherwise from the p82 git ref (or --spec /
--spec-ref). No regex or budget is re-invented here: every marker regex comes
from the spec, and telemetry parsing uses scripts/ps4/device/telemetry_check.py.

IMPORTANT: everything here is offline contract verification. Synthetic runs,
host harness output and emulator output are NEVER console PASS evidence; the
12 hardware gates stay PENDING until a real PS4 run is recorded.

Subcommands:
  audit     Emitter scan (+ optional --elf/--samples/--run-dir checks).
  selftest  Offline self-tests of the verifier and the frozen contract.

Exit codes: 0 pass, 2 verification failure, 1 usage/IO/spec error.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SPEC_REL = "analysis/ps4/device_markers.json"
SCHEMA_SPEC = "dgps4.device_markers.v1"
SCHEMA_OUT = "dgps4.p29_marker_verify.v1"
DEFAULT_SPEC_REFS = ("origin/agent-32/p82", "agent-32/p82", "origin/done/p82")

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


class VerifyError(Exception):
    """Usage, IO or contract-loading error (exit 1)."""


# --------------------------------------------------------------------------
# Spec loading and validation
# --------------------------------------------------------------------------
def _git_show(root: Path, ref: str, rel: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", f"{ref}:{rel}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        return proc.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def load_spec(
    root: Path,
    spec_path: Optional[str] = None,
    spec_refs: Sequence[str] = (),
) -> Tuple[dict, str]:
    """Load the p82 device-marker contract JSON and return (spec, source)."""
    errors: List[str] = []
    if spec_path:
        path = Path(spec_path)
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise VerifyError(f"cannot read --spec {path}: {exc}") from exc
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise VerifyError(f"invalid JSON in --spec {path}: {exc}") from exc
        source = str(path)
    else:
        local = root / SPEC_REL
        spec = None
        source = ""
        if local.is_file():
            try:
                spec = json.loads(local.read_text(encoding="utf-8"))
                source = f"worktree:{SPEC_REL}"
            except (OSError, json.JSONDecodeError) as exc:
                raise VerifyError(f"invalid local spec {local}: {exc}") from exc
        if spec is None:
            refs: List[str] = []
            for item in spec_refs:
                refs.extend(part for part in str(item).split(",") if part)
            refs.extend(DEFAULT_SPEC_REFS)
            for ref in refs:
                raw = _git_show(root, ref, SPEC_REL)
                if raw is None:
                    errors.append(ref)
                    continue
                try:
                    spec = json.loads(raw)
                except json.JSONDecodeError:
                    errors.append(f"{ref} (bad JSON)")
                    continue
                source = f"git:{ref}:{SPEC_REL}"
                break
        if spec is None:
            raise VerifyError(
                f"spec {SPEC_REL} not found locally or in git refs "
                f"({', '.join(errors)}); pass --spec PATH or --spec-ref REF"
            )
    if not isinstance(spec, dict) or spec.get("schema") != SCHEMA_SPEC:
        raise VerifyError(
            f"unexpected spec schema {spec.get('schema') if isinstance(spec, dict) else type(spec).__name__!r}; "
            f"expected {SCHEMA_SPEC!r}"
        )
    validate_spec(spec)
    return spec, source


def validate_spec(spec: dict) -> None:
    problems: List[str] = []
    gates = spec.get("gates")
    if not isinstance(gates, list) or len(gates) != 12:
        problems.append(f"expected 12 gates, got {len(gates) if isinstance(gates, list) else type(gates).__name__}")
    else:
        for index, gate in enumerate(gates, start=1):
            if gate.get("order") != index:
                problems.append(f"gate #{index} has order={gate.get('order')}")
            if not gate.get("id"):
                problems.append(f"gate #{index} missing id")
        ids = [g.get("id") for g in gates]
        if ids[:10] != [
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
        ]:
            problems.append("first 10 gate ids/order differ from the frozen device subsystem order")
        if ids[10:] != ["evidence_manifest", "workflow_evaluation"]:
            problems.append("gates 11-12 must be evidence_manifest and workflow_evaluation")
    markers = spec.get("markers")
    if not isinstance(markers, list) or len(markers) < 40:
        problems.append(f"expected >=40 markers, got {len(markers) if isinstance(markers, list) else type(markers).__name__}")
    else:
        seen = set()
        for marker in markers:
            mid = marker.get("id")
            if not mid or mid in seen:
                problems.append(f"missing/duplicate marker id {mid!r}")
            seen.add(mid)
            kind = marker.get("kind")
            if kind in ("pass", "fail", "required_token", "record", "classifier"):
                if not marker.get("regex") and kind != "record":
                    problems.append(f"marker {mid}: kind={kind} has no regex")
                if not marker.get("sample"):
                    problems.append(f"marker {mid}: missing sample")
    if problems:
        raise VerifyError("invalid p82 spec: " + "; ".join(problems))


def marker_gate_map(spec: dict) -> Dict[str, List[dict]]:
    out: Dict[str, List[dict]] = {}
    for marker in spec.get("markers", []):
        gate = marker.get("gate")
        if gate:
            out.setdefault(gate, []).append(marker)
    return out


# --------------------------------------------------------------------------
# Frozen evaluator trigger/capture patterns (mirrors device_run.py)
# --------------------------------------------------------------------------
MARKER_GATES = (
    "gnm_firstlight",
    "ui_2d",
    "video",
    "pad",
    "saves",
    "console_commands",
    "cleanup",
)
CAPTURE_GATES = ("gnm_firstlight", "ui_2d", "video")
TRIGGER_PATTERNS: Dict[str, List[str]] = {
    "gnm_firstlight": [r"first-light:"],
    "ui_2d": [r"ui_2d:"],
    "video": [r"video:"],
    "pad": [r"pad:\s*RESULT|pad:.*failed"],
    "saves": [r"saves?:\s*RESULT|saves?:.*failed"],
    "console_commands": [r"console_commands:\s*RESULT|console_commands:.*failed"],
    "cleanup": [r"cleanup:\s*RESULT|cleanup:.*failed"],
}
CAPTURE_PATTERNS: Dict[str, List[str]] = {
    "gnm_firstlight": [
        "captures/gnm_firstlight.png",
        "captures/gnm_firstlight.jpg",
        "captures/gnm_firstlight.jpeg",
    ],
    "ui_2d": ["captures/ui_2d.png", "captures/ui_2d.jpg", "captures/ui_2d.jpeg"],
    "video": [
        "captures/video*.png",
        "captures/video*.jpg",
        "captures/video*.jpeg",
        "captures/video*.mp4",
        "captures/video*.webm",
        "captures/video*.mkv",
    ],
}
AUDIO_REQUIRED_TOKENS = [
    "open=true",
    "running=true",
    "sampleRate=48000",
    "channels=2",
    "deviceErrors=0",
]
AUDIO_FAIL_PATTERNS = [
    r"audio:\s*RESULT FAIL",
    r"deviceErrors=(?!0(?![0-9]))\d+",
]
AUDIO_TRIGGER_PATTERNS = [
    r"open=",
    r"running=",
    r"sampleRate=",
    r"deviceErrors=",
    r"audio:\s*RESULT",
]

SUBSYSTEM_ORDER = [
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


# --------------------------------------------------------------------------
# String-pool extraction (C++ sources and ELF binaries)
# --------------------------------------------------------------------------
def _decode_cxx_escapes(raw: str) -> str:
    out: List[str] = []
    i = 0
    escapes = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
    while i < len(raw):
        ch = raw[i]
        if ch != "\\" or i + 1 >= len(raw):
            out.append(ch)
            i += 1
            continue
        nxt = raw[i + 1]
        if nxt in escapes:
            out.append(escapes[nxt])
            i += 2
        elif nxt == "x" and i + 3 < len(raw):
            try:
                out.append(chr(int(raw[i + 2 : i + 4], 16)))
                i += 4
            except ValueError:
                out.append(nxt)
                i += 2
        else:
            out.append(nxt)
            i += 2
    return "".join(out)


def extract_cxx_string_literals(text: str) -> str:
    """Return all C++ string literals joined; adjacent literals are merged."""
    literals: List[Tuple[int, int, str]] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i)
            i = n if nl < 0 else nl + 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif ch == "R" and i + 1 < n and text[i + 1] == '"':
            # Raw string literal: R"delim(...)delim"
            open_paren = text.find("(", i + 2)
            if open_paren < 0:
                i += 1
                continue
            delim = text[i + 2 : open_paren]
            close = ')' + delim + '"'
            end = text.find(close, open_paren + 1)
            if end < 0:
                i = n
                continue
            literals.append((i, end + len(close), text[open_paren + 1 : end]))
            i = end + len(close)
        elif ch == '"':
            start = i
            i += 1
            raw_chars: List[str] = []
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    raw_chars.append(c)
                    raw_chars.append(text[i + 1])
                    i += 2
                    continue
                if c == '"':
                    break
                if c == "\n":
                    # Unterminated literal; stop at newline.
                    break
                raw_chars.append(c)
                i += 1
            end = i + 1 if i < n and text[i] == '"' else i
            literals.append((start, end, _decode_cxx_escapes("".join(raw_chars))))
            i = end
        elif ch == "'":
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == "'":
                    i += 1
                    break
                i += 1
        else:
            i += 1
    if not literals:
        return ""
    merged: List[str] = []
    prev_end: Optional[int] = None
    for start, end, value in literals:
        if prev_end is not None and text[prev_end:start].strip() == "":
            merged[-1] += value
        else:
            merged.append(value)
        prev_end = end
    return "\n".join(merged)


def binary_string_pool(data: bytes) -> str:
    runs = re.findall(rb"[\x20-\x7e]{4,}", data)
    return "\n".join(run.decode("ascii", errors="replace") for run in runs)


SOURCE_SUFFIXES = (".cpp", ".cc", ".cxx", ".h", ".hpp", ".hxx")
EXCLUDED_SOURCE_PARTS = (
    "/tests/",
    "/test/",
    "src/host/",
    "src/probe/ps4_probe_host_fakes",
    "host_fakes",
    "host_sources",
    "headless_host",
    "src/slice/",
)


def iter_ps4_sources(root: Path) -> List[Path]:
    src = root / "src"
    out: List[Path] = []
    if not src.is_dir():
        return out
    for path in sorted(src.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        rel = "/" + path.relative_to(root).as_posix().lower()
        if any(token in rel for token in EXCLUDED_SOURCE_PARTS):
            continue
        out.append(path)
    return out


def collect_source_pool(root: Path) -> Tuple[str, int]:
    chunks: List[str] = []
    files = iter_ps4_sources(root)
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pool = extract_cxx_string_literals(text)
        if pool:
            rel = path.relative_to(root).as_posix()
            chunks.append(f"// FILE {rel}\n{pool}")
    return "\n".join(chunks), len(files)


def strip_cxx_comments(text: str) -> str:
    """Remove // and /* */ comments while preserving string/char literals."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i)
            i = n if nl < 0 else nl
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif ch == "R" and i + 1 < n and text[i + 1] == '"':
            open_paren = text.find("(", i + 2)
            if open_paren < 0:
                out.append(ch)
                i += 1
                continue
            delim = text[i + 2 : open_paren]
            close = ")" + delim + '"'
            end = text.find(close, open_paren + 1)
            if end < 0:
                out.append(text[i:])
                break
            out.append(text[i : end + len(close)])
            i = end + len(close)
        elif ch in ('"', "'"):
            quote = ch
            start = i
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote or c == "\n":
                    i += 1
                    break
                i += 1
            out.append(text[start:i])
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def collect_ps4_app_pool(root: Path) -> Tuple[str, List[str]]:
    """Code (comments stripped) of the PS4 application entry sources.

    Used only for the scheduling checks (fatal handler + memory snapshots),
    which are identifier-based and must not be satisfied by comments.
    """
    chunks: List[str] = []
    files: List[str] = []
    app_dir = root / "src" / "ps4_app"
    if not app_dir.is_dir():
        return "", files
    for path in sorted(app_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = path.relative_to(root).as_posix()
        files.append(rel)
        chunks.append(f"// FILE {rel}\n" + strip_cxx_comments(text))
    return "\n".join(chunks), files


# --------------------------------------------------------------------------
# Emitter requirements
# --------------------------------------------------------------------------
def _req(name: str, *alternatives: str, note: str = "") -> dict:
    return {"name": name, "alternatives": list(alternatives), "note": note}


GATE_EMITTER_REQUIREMENTS: Dict[str, List[dict]] = {
    "boot": [
        _req("milestone-record-format", r"MILESTONE name="),
        _req(
            "six-milestone-names",
            r"(?s)\A(?=.*\bprocess_start\b)(?=.*\bplatform_ready\b)(?=.*\bpackage_ready\b)"
            r"(?=.*\btitle_ready\b)(?=.*\binteractive_ready\b)(?=.*\bstartup_complete\b)",
        ),
    ],
    "gnm_firstlight": [
        _req("pass", r"first-light:\s*RESULT\s*(?:PASS|%s)"),
        _req(
            "frame-presented-rejected0",
            r"first-light:\s*frame\s+(?:\d+|%[du])[^\n]*presented[^\n]*rejected=%[a-z]+",
            r"first-light:\s*frame\s+\d+[^\n]*presented[^\n]*rejected=0",
        ),
        _req(
            "fail",
            r"first-light:\s*RESULT\s*(?:FAIL|%s)",
            r"first-light:[^\n]*failed",
        ),
    ],
    "ui_2d": [
        _req(
            "pass",
            r"ui_2d:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*ui_2d:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"ui_2d:\s*RESULT\s*(?:FAIL|%s)",
            r"ui_2d:[^\n]*failed",
            r"(?s)\A(?=.*ui_2d:\s*RESULT)(?=.*\bFAIL\b)",
        ),
    ],
    "audio": [
        _req(
            "five-keys",
            r"(?s)\A(?=.*open=true|.*open=)(?=.*running=true|.*running=)"
            r"(?=.*sampleRate=48000|.*sampleRate=)(?=.*channels=2|.*channels=)"
            r"(?=.*deviceErrors=0|.*deviceErrors=)",
        ),
        _req(
            "fail",
            r"audio:\s*RESULT\s*(?:FAIL|%s)",
            r"deviceErrors=%[a-z]",
            r"audio:\s*RESULT\s*FAIL",
        ),
    ],
    "video": [
        _req(
            "pass",
            r"video:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*video:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"video:\s*RESULT\s*(?:FAIL|%s)",
            r"video:[^\n]*failed",
            r"(?s)\A(?=.*video:\s*RESULT)(?=.*\bFAIL\b)",
        ),
    ],
    "pad": [
        _req(
            "pass",
            r"pad:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*pad:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"pad:\s*RESULT\s*(?:FAIL|%s)",
            r"pad:[^\n]*failed",
            r"(?s)\A(?=.*pad:\s*RESULT)(?=.*\bFAIL\b)",
        ),
    ],
    "saves": [
        _req(
            "pass",
            r"saves?:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*saves?:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"saves?:\s*RESULT\s*(?:FAIL|%s)",
            r"saves?:[^\n]*failed",
            r"(?s)\A(?=.*saves?:\s*RESULT)(?=.*\bFAIL\b)",
        ),
    ],
    "telemetry_fatal": [
        _req(
            "frame-stats-format",
            r"FRAME_STATS frames=",
        ),
        _req("memory-total-format", r"MEMORY_TOTAL current_bytes="),
        _req("memory-category-format", r"MEMORY category="),
        _req(
            "fatal-record",
            r"FATAL message=",
        ),
        _req(
            "ps4-fatal-path",
            r"handle_fatal_message|install_fatal_handler|fatal_injection|fatalInjection|"
            r"inject_fatal|injectFatal|fatal_handler|fatalHandler|--fatal|simulate_fatal",
            note="source check in src/ps4_app (NOT checked against the ELF pool)",
        ),
        _req(
            "ps4-memory-snapshot-schedule",
            r"log_memory_snapshot|logMemorySnapshot|MEMORY_TOTAL|memory_snapshot|"
            r"memorySnapshot|record_memory|sample_memory",
            note="source check in src/ps4_app (NOT checked against the ELF pool)",
        ),
    ],
    "console_commands": [
        _req(
            "pass",
            r"console_commands:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*console_commands:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"console_commands:\s*RESULT\s*(?:FAIL|%s)",
            r"console_commands:[^\n]*failed",
            r"(?s)\A(?=.*console_commands:\s*RESULT)(?=.*\bFAIL\b)",
        ),
        _req(
            "cli-flags",
            r"(?s)\A(?=.*--version)(?=.*--help)(?=.*--self-test)"
            r"(?=.*--telemetry-file)(?=.*--no-telemetry)(?=.*--log-file)",
        ),
    ],
    "cleanup": [
        _req(
            "pass",
            r"cleanup:\s*RESULT\s*(?:PASS|%s)",
            r"(?s)\A(?=.*cleanup:\s*RESULT)(?=.*\bPASS\b)",
        ),
        _req(
            "fail",
            r"cleanup:\s*RESULT\s*(?:FAIL|%s)",
            r"cleanup:[^\n]*failed",
            r"(?s)\A(?=.*cleanup:\s*RESULT)(?=.*\bFAIL\b)",
        ),
    ],
}

PS4_APP_ONLY_REQUIREMENTS = {"ps4-fatal-path", "ps4-memory-snapshot-schedule"}

SCRIPT_REQUIREMENTS: Dict[str, List[dict]] = {
    "evidence_manifest": [
        _req("manifest-schema", r"dgps4\.evidence\.v1"),
        _req("manifest-verify-symbol", r"def verify_manifest\b"),
        _req("manifest-sha256", r"\bsha256\b"),
    ],
    "workflow_evaluation": [
        _req("run-schema", r"dgps4\.device_run\.v1"),
        _req("evaluate-symbol", r"def evaluate_run\b"),
        _req("signoff-symbols", r"(?s)\A(?=.*def render_signoff\b)(?=.*def cmd_signoff\b)"),
        _req("ten-subsystems", r"(?s)\A(?=.*\"boot\")(?=.*\"gnm_firstlight\")(?=.*\"ui_2d\")(?=.*\"audio\")"
                                r"(?=.*\"video\")(?=.*\"pad\")(?=.*\"saves\")(?=.*\"telemetry_fatal\")"
                                r"(?=.*\"console_commands\")(?=.*\"cleanup\")"),
        _req("telemetry-analyzer", r"def analyze_text\b"),
    ],
}


def _check_requirements(
    requirements: List[dict],
    pool: str,
    *,
    ps4_pool: str = "",
    script_pools: Optional[Dict[str, str]] = None,
) -> Tuple[str, List[dict], List[str], List[str]]:
    results: List[dict] = []
    missing: List[str] = []
    evidence: List[str] = []
    for requirement in requirements:
        name = requirement["name"]
        if name in PS4_APP_ONLY_REQUIREMENTS:
            target_pool = ps4_pool
        elif script_pools is not None and name.startswith(("manifest-", "run-", "evaluate-", "signoff-", "ten-", "telemetry-")):
            target_pool = script_pools.get("_script", "")
        else:
            target_pool = pool
        hit: Optional[str] = None
        for pattern in requirement["alternatives"]:
            try:
                if re.search(pattern, target_pool, re.MULTILINE):
                    hit = pattern
                    break
            except re.error as exc:  # malformed spec/tool regex is a hard error
                raise VerifyError(f"invalid verifier regex in requirement {name}: {pattern!r}: {exc}") from exc
        ok = hit is not None
        results.append({"name": name, "ok": ok, "matched_by": hit or ""})
        if ok:
            evidence.append(name)
        else:
            missing.append(name + ": no match for " + " | ".join(requirement["alternatives"]))
    status = "pass" if not missing else "fail"
    return status, results, missing, evidence


def _script_pool(root: Path, rel: str) -> Tuple[str, str]:
    path = root / rel
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "", ""
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Independent gate classification from the frozen spec
# --------------------------------------------------------------------------
def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.MULTILINE) is not None


def spec_gate_patterns(spec: dict, gate: str) -> Tuple[List[str], List[str], List[str]]:
    passes: List[str] = []
    fails: List[str] = []
    tokens: List[str] = []
    for marker in spec.get("markers", []):
        if marker.get("gate") != gate:
            continue
        kind = marker.get("kind")
        regex = marker.get("regex")
        if not regex:
            continue
        if kind == "pass":
            passes.append(regex)
        elif kind == "fail":
            fails.append(regex)
        elif kind == "required_token":
            tokens.append(regex)
    return passes, fails, tokens


def classify_marker_gate(
    spec: dict, gate: str, text: str, capture_state: str = "valid"
) -> dict:
    """Independent implementation of the frozen _marker_evaluate semantics.

    capture_state is only consulted for capture-bearing gates:
      "valid"   - a matching capture file exists with a valid magic
      "invalid" - a matching capture exists but fails the magic check
      "absent"  - no matching capture exists
    """
    passes, fails, _tokens = spec_gate_patterns(spec, gate)
    fail_hits = [p for p in fails if _has(p, text)]
    pass_hits = [p for p in passes if _has(p, text)]
    trigger_patterns = TRIGGER_PATTERNS.get(gate, [])
    trigger_hits = fail_hits or pass_hits or [p for p in trigger_patterns if _has(p, text)]
    needs_capture = gate in CAPTURE_GATES
    matched_valid = (capture_state == "valid") if needs_capture else False
    capture_problem = (capture_state == "invalid") if needs_capture else False
    if not trigger_hits and not matched_valid and not capture_problem:
        return {"state": "pending", "reasons": ["no trigger text or capture"], "pass_hits": [], "fail_hits": []}
    reasons: List[str] = []
    if fail_hits:
        reasons.append("failure marker matched: " + ", ".join(fail_hits))
    for pattern in passes:
        if not _has(pattern, text):
            reasons.append(f"missing required marker: {pattern}")
    if needs_capture:
        if capture_problem and not matched_valid:
            reasons.append("invalid capture")
        elif not matched_valid:
            reasons.append("missing valid capture")
    if reasons:
        return {"state": "fail", "reasons": reasons, "pass_hits": pass_hits, "fail_hits": fail_hits}
    return {"state": "pass", "reasons": [], "pass_hits": pass_hits, "fail_hits": fail_hits}


def classify_audio(spec: dict, text: str) -> dict:
    _passes, fails, tokens = spec_gate_patterns(spec, "audio")
    token_patterns = tokens if tokens else [
        r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])" for tok in AUDIO_REQUIRED_TOKENS
    ]
    fail_patterns = fails if fails else AUDIO_FAIL_PATTERNS
    fail_hits = [p for p in fail_patterns if _has(p, text)]
    trigger_hits = [p for p in AUDIO_TRIGGER_PATTERNS if _has(p, text)]
    if not trigger_hits:
        return {"state": "pending", "reasons": ["no audio telemetry keys"], "missing_tokens": list(AUDIO_REQUIRED_TOKENS)}
    reasons: List[str] = []
    if fail_hits:
        reasons.append("audio failure marker or non-zero deviceErrors")
    missing = []
    for pattern in token_patterns:
        if not _has(pattern, text):
            missing.append(pattern)
    if missing:
        reasons.append("missing audio tokens: " + ", ".join(missing))
    if reasons:
        return {"state": "fail", "reasons": reasons, "missing_tokens": missing}
    return {"state": "pass", "reasons": [], "missing_tokens": []}


def independent_marker_states(
    spec: dict,
    text: str,
    capture_states: Optional[Dict[str, str]] = None,
) -> Dict[str, dict]:
    """Classify all marker gates; capture_states maps capture gate -> valid/invalid/absent.

    When capture_states is None every capture gate is assumed to have a valid
    capture (matches a fully provisioned run directory).
    """
    out: Dict[str, dict] = {}
    for gate in MARKER_GATES:
        if capture_states is None:
            state = "valid"
        else:
            state = capture_states.get(gate, "absent")
        out[gate] = classify_marker_gate(spec, gate, text, capture_state=state)
    out["audio"] = classify_audio(spec, text)
    return out


def independent_sample_states(spec: dict, text: str) -> Dict[str, dict]:
    """Classify marker gates the way the synthetic sample fixture in
    validate_samples is built: a valid capture is synthesized exactly for the
    gates that pass text classification under a valid capture, and absent for
    all other gates (which mirrors the evaluator's final state)."""
    out: Dict[str, dict] = {}
    for gate in MARKER_GATES:
        pre = classify_marker_gate(spec, gate, text, capture_state="valid")
        if gate in CAPTURE_GATES and pre["state"] != "pass":
            pre = classify_marker_gate(spec, gate, text, capture_state="absent")
        out[gate] = pre
    out["audio"] = classify_audio(spec, text)
    return out


def independent_telemetry_states(spec: dict, telemetry_result: dict) -> Dict[str, dict]:
    """Mirror the boot/telemetry_fatal derivation from telemetry_check output."""
    boot_reasons: List[str] = []
    if not telemetry_result.get("telemetry_records"):
        boot_reasons.append("no telemetry records parsed")
    if telemetry_result.get("missing_milestones"):
        boot_reasons.append("missing milestones: " + ", ".join(telemetry_result["missing_milestones"]))
    if not telemetry_result.get("order_ok"):
        boot_reasons.append("milestone order invalid")
    if not telemetry_result.get("seq_ok"):
        boot_reasons.append("milestone seq invalid")
    if not telemetry_result.get("delta_consistent"):
        boot_reasons.append("milestone delta/t_ms inconsistent")
    if telemetry_result.get("fatal_count"):
        boot_reasons.append(f"{telemetry_result['fatal_count']} FATAL record(s)")
    for item in telemetry_result.get("budget_violations", []):
        boot_reasons.append("budget: " + item)
    for item in telemetry_result.get("errors", []):
        boot_reasons.append("error: " + item)
    tele_reasons: List[str] = []
    if telemetry_result.get("fatal_count"):
        tele_reasons.append(f"{telemetry_result['fatal_count']} FATAL record(s)")
    for item in telemetry_result.get("budget_violations", []):
        tele_reasons.append("budget: " + item)
    for item in telemetry_result.get("memory", {}).get("violations", []):
        tele_reasons.append("memory: " + item)
    for item in telemetry_result.get("errors", []):
        tele_reasons.append("error: " + item)
    return {
        "boot": {"state": "fail" if boot_reasons else "pass", "reasons": boot_reasons},
        "telemetry_fatal": {"state": "fail" if tele_reasons else "pass", "reasons": tele_reasons},
    }


# --------------------------------------------------------------------------
# Capture helpers
# --------------------------------------------------------------------------
def make_valid_png(width: int = 8, height: int = 8, rgb: Tuple[int, int, int] = (32, 64, 128)) -> bytes:
    """Build a genuinely valid RGB PNG (structural checks beyond magic pass)."""
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def capture_magic_valid(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size == 0:
            return False
        with path.open("rb") as handle:
            head = handle.read(16)
    except OSError:
        return False
    suffix = path.suffix.lower()
    if suffix == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if suffix in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if suffix == ".mp4":
        return len(head) >= 8 and head[4:8] == b"ftyp"
    if suffix in (".webm", ".mkv"):
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if suffix == ".mov":
        return len(head) >= 8 and head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide")
    return False


def _matches_capture(rel: str, patterns: Sequence[str]) -> bool:
    lower = rel.lower()
    base = lower.rsplit("/", 1)[-1]
    for pattern in patterns:
        pat = pattern.lower()
        pat_base = pat.rsplit("/", 1)[-1]
        if fnmatch.fnmatch(lower, pat) or fnmatch.fnmatch(base, pat_base):
            return True
    return False


def scan_run_dir(run_dir: Path) -> dict:
    """Collect text, telemetry selection and capture validity from a run dir."""
    files = sorted(p for p in run_dir.rglob("*") if p.is_file())
    text_files = [p for p in files if p.suffix.lower() in (".log", ".txt")]
    text_chunks: List[str] = []
    for path in text_files:
        try:
            text_chunks.append(path.read_text(encoding="utf-8", errors="replace").rstrip("\r\n"))
        except OSError:
            continue
    text = "\n".join(text_chunks) + ("\n" if text_chunks else "")

    telemetry_file: Optional[Path] = None
    for wanted in ("telemetry.log", "klog.log", "klog.txt"):
        candidates = sorted(
            (p for p in files if p.name.lower() == wanted),
            key=lambda p: (len(p.relative_to(run_dir).as_posix().split("/")), p.relative_to(run_dir).as_posix()),
        )
        if candidates:
            telemetry_file = candidates[0]
            break

    captures = [p for p in files if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".mp4", ".webm", ".mkv", ".mov")]
    valid_captures: Dict[str, bool] = {}
    capture_states: Dict[str, str] = {}
    capture_files: Dict[str, List[str]] = {}
    for gate in CAPTURE_GATES:
        matched: List[str] = []
        valid = False
        for path in captures:
            rel = path.relative_to(run_dir).as_posix()
            if _matches_capture(rel, CAPTURE_PATTERNS[gate]):
                matched.append(rel)
                if capture_magic_valid(path):
                    valid = True
        valid_captures[gate] = valid
        if valid:
            capture_states[gate] = "valid"
        elif matched:
            capture_states[gate] = "invalid"
        else:
            capture_states[gate] = "absent"
        capture_files[gate] = matched
    return {
        "files": files,
        "text": text,
        "telemetry_file": telemetry_file,
        "captures": captures,
        "valid_captures": valid_captures,
        "capture_states": capture_states,
        "capture_files": capture_files,
    }


# --------------------------------------------------------------------------
# Audit: emitter scan
# --------------------------------------------------------------------------
def audit_emitters(root: Path, spec: dict, elf_path: Optional[str]) -> Tuple[List[dict], dict]:
    gates = spec["gates"]
    ps4_pool, ps4_files = collect_ps4_app_pool(root)
    source_pool, source_files = collect_source_pool(root)

    elf_info: Optional[dict] = None
    if elf_path:
        path = Path(elf_path)
        if not path.is_file():
            raise VerifyError(f"--elf not found: {path}")
        data = path.read_bytes()
        if len(data) < 64 or data[:4] != b"\x7fELF":
            raise VerifyError(f"--elf is not an ELF binary (bad magic): {path}")
        elf_info = {
            "path": str(path),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "magic": "7f 45 4c 46",
        }
        pool = binary_string_pool(data)
        pool_kind = "elf"
        pool_files = 1
    else:
        pool = source_pool
        pool_kind = "source"
        pool_files = source_files

    # Scripts for gates 11-12.
    evidence_text, evidence_sha = _script_pool(root, "scripts/ps4/device/evidence_manifest.py")
    device_run_text, device_run_sha = _script_pool(root, "scripts/ps4/device/device_run.py")
    telemetry_text, telemetry_sha = _script_pool(root, "scripts/ps4/device/telemetry_check.py")

    gate_reports: List[dict] = []
    for gate in gates:
        gid = gate["id"]
        if gid == "evidence_manifest":
            reqs = SCRIPT_REQUIREMENTS[gid]
            combined = evidence_text
            status, results, missing, evidence = _check_requirements(reqs, combined, ps4_pool=ps4_pool)
            script_meta = {"evidence_manifest.py": {"sha256": evidence_sha, "bytes": len(evidence_text)}}
        elif gid == "workflow_evaluation":
            reqs = SCRIPT_REQUIREMENTS[gid]
            combined = device_run_text + "\n" + telemetry_text
            status, results, missing, evidence = _check_requirements(reqs, combined, ps4_pool=ps4_pool)
            script_meta = {
                "device_run.py": {"sha256": device_run_sha, "bytes": len(device_run_text)},
                "telemetry_check.py": {"sha256": telemetry_sha, "bytes": len(telemetry_text)},
            }
        else:
            reqs = GATE_EMITTER_REQUIREMENTS[gid]
            status, results, missing, evidence = _check_requirements(
                reqs, pool, ps4_pool=ps4_pool
            )
            script_meta = {}
            if gid == "telemetry_fatal":
                script_meta["ps4_app_source_files"] = ps4_files
        report = {
            "order": gate["order"],
            "id": gid,
            "kind": gate.get("kind"),
            "status": status,
            "requirements": results,
            "missing": missing,
            "evidence": evidence,
        }
        if script_meta:
            report["meta"] = script_meta
        gate_reports.append(report)

    meta = {
        "evidence_pool": {
            "kind": pool_kind,
            "files_scanned": pool_files,
            "source_files_scanned": source_files,
            "elf": elf_info,
        },
        "ps4_app_source_files": ps4_files,
    }
    return gate_reports, meta


# --------------------------------------------------------------------------
# Stale doc-anchor scan (informational; p82 stale_wave1_4 list)
# --------------------------------------------------------------------------
def _norm_anchor_text(text: str) -> str:
    text = text.lower().replace("`", "").replace("*", "")
    text = re.sub(r"[^a-z0-9_./:+-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def scan_stale_anchors(root: Path, spec: dict) -> dict:
    """Heuristically check whether each p82 stale_wave1_4 quote fragment is
    still present in its target file.

    Quotes in the spec are abbreviated with '...', so each non-trivial
    fragment (>=12 normalized chars) is matched case-insensitively against the
    whitespace/markdown-normalized file text. A hit means the stale wording (or
    an unedited sentence of it) is still present. This is advisory evidence,
    not a gate and not a PASS/FAIL authority on its own.
    """
    entries: List[dict] = []
    for item in spec.get("stale_wave1_4", []):
        rel = item.get("file", "")
        path = root / rel
        row: dict = {
            "id": item.get("id"),
            "severity": item.get("severity"),
            "file": rel,
            "owner": item.get("owner"),
            "status": "clear",
            "hits": [],
        }
        if not rel or not path.is_file():
            row["status"] = "missing_file"
            entries.append(row)
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            row["status"] = "unreadable"
            row["detail"] = str(exc)
            entries.append(row)
            continue
        norm_file = _norm_anchor_text(raw)
        for fragment in str(item.get("quote", "")).split("..."):
            norm_frag = _norm_anchor_text(fragment)
            if len(norm_frag) < 12:
                continue
            if norm_frag in norm_file:
                row["hits"].append(fragment.strip()[:80])
        if row["hits"]:
            row["status"] = "present"
        entries.append(row)
    present = [e["id"] for e in entries if e["status"] == "present"]
    clear = [e["id"] for e in entries if e["status"] == "clear"]
    missing = [e["id"] for e in entries if e["status"] not in ("present", "clear")]
    return {
        "heuristic": True,
        "note": "Normalized abbreviated-quote fragment match from p82 stale_wave1_4; advisory only.",
        "total": len(entries),
        "clear": len(clear),
        "present": len(present),
        "present_ids": present,
        "clear_ids": clear,
        "other_ids": missing,
        "entries": entries,
    }


# --------------------------------------------------------------------------
# Samples validation
# --------------------------------------------------------------------------
def validate_samples(
    spec: dict,
    samples_path: Path,
    *,
    full_startup: bool,
    expect_pass: bool,
) -> dict:
    text = samples_path.read_text(encoding="utf-8", errors="replace")
    import device_run  # lazy import
    import telemetry_check

    independent = independent_sample_states(spec, text)

    telemetry_summary: Optional[dict] = None
    telemetry_states: Dict[str, dict] = {}
    looks_like_telemetry = bool(telemetry_check.RECORD_RE.search(text)) if hasattr(telemetry_check, "RECORD_RE") else False
    if looks_like_telemetry:
        result = telemetry_check.analyze_text(text, full_startup=full_startup, strict_frames=True)
        telemetry_states = independent_telemetry_states(spec, result)
        telemetry_summary = {
            "telemetry_records": result.get("telemetry_records", 0),
            "fatal_count": result.get("fatal_count", 0),
            "missing_milestones": result.get("missing_milestones", []),
            "memory_violations": list(result.get("memory", {}).get("violations", [])),
            "budget_violations": list(result.get("budget_violations", [])),
            "errors": list(result.get("errors", [])),
            "states": {k: v["state"] for k, v in telemetry_states.items()},
        }
    else:
        telemetry_summary = {"skipped": "no timestamped telemetry records in samples"}

    evaluator_states: Dict[str, str] = {}
    mismatches: List[str] = []
    with tempfile.TemporaryDirectory(prefix="dgps4_p29_samples_") as tmp_name:
        tmp = Path(tmp_name)
        logs = tmp / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        (logs / "samples.log").write_text(text, encoding="utf-8")
        png = make_valid_png()
        for gate in CAPTURE_GATES:
            if independent[gate]["state"] == "pass":
                target = tmp / "captures" / {
                    "gnm_firstlight": "gnm_firstlight.png",
                    "ui_2d": "ui_2d.png",
                    "video": "video.png",
                }[gate]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(png)
        evaluation = device_run.evaluate_run(
            tmp,
            full_startup=full_startup,
            strict_frames=True,
            require_manifest=False,
        )
        for gate, info in independent.items():
            ev_state = evaluation["subsystems"][gate]["status"]
            evaluator_states[gate] = ev_state
            if ev_state != info["state"]:
                mismatches.append(
                    f"{gate}: independent={info['state']} evaluator={ev_state} "
                    f"(indep reasons={info.get('reasons')}; eval reasons={evaluation['subsystems'][gate].get('reasons')})"
                )

    gate_states = {gate: info["state"] for gate, info in independent.items()}
    not_pass = sorted(g for g, s in gate_states.items() if s != "pass")
    failed = sorted(g for g, s in gate_states.items() if s == "fail")
    status = "pass"
    if mismatches:
        status = "fail"
    if expect_pass and not_pass:
        status = "fail"
    return {
        "status": status,
        "samples_file": str(samples_path),
        "bytes": len(text.encode("utf-8")),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "independent_states": gate_states,
        "independent_details": independent,
        "evaluator_states": evaluator_states,
        "mismatches": mismatches,
        "telemetry": telemetry_summary,
        "not_pass_gates": not_pass,
        "failed_gates": failed,
        "expect_pass": expect_pass,
        "note": "Contract check only. Host-harness or synthetic sample lines are never hardware evidence.",
    }


# --------------------------------------------------------------------------
# Run-directory validation
# --------------------------------------------------------------------------
def validate_run_dir(
    spec: dict,
    run_dir: Path,
    *,
    full_startup: bool,
    require_manifest: bool,
) -> dict:
    if not run_dir.is_dir():
        raise VerifyError(f"--run-dir not found: {run_dir}")
    import device_run
    import evidence_manifest
    import telemetry_check

    scan = scan_run_dir(run_dir)
    text = scan["text"]
    independent: Dict[str, dict] = {}
    for gate in MARKER_GATES:
        independent[gate] = classify_marker_gate(
            spec, gate, text, capture_state=scan["capture_states"].get(gate, "absent")
        )
    independent["audio"] = classify_audio(spec, text)

    telemetry_info: dict
    if scan["telemetry_file"] is not None:
        tele = telemetry_check.analyze_file(
            scan["telemetry_file"],
            full_startup=full_startup,
            strict_frames=True,
        )
        independent.update(independent_telemetry_states(spec, tele))
        inj_candidates = [p for p in scan["files"] if p.name.lower() == "fatal_injection.log"]
        inj_ok: Optional[bool] = None
        if inj_candidates:
            inj_text = "\n".join(
                p.read_text(encoding="utf-8", errors="replace") for p in sorted(inj_candidates)
            )
            inj_ok = _has(r"\[FATAL\]\s+crash:\s+FATAL message=", inj_text)
            if not inj_ok:
                independent["telemetry_fatal"]["state"] = "fail"
                independent["telemetry_fatal"]["reasons"].append("fatal_injection.log missing FATAL record")
        telemetry_info = {
            "file": scan["telemetry_file"].relative_to(run_dir).as_posix(),
            "telemetry_records": tele.get("telemetry_records", 0),
            "fatal_count": tele.get("fatal_count", 0),
            "fatal_injection_present": bool(inj_candidates),
            "fatal_injection_ok": inj_ok,
        }
    else:
        independent["boot"] = {"state": "pending", "reasons": ["no telemetry file"]}
        independent["telemetry_fatal"] = {"state": "pending", "reasons": ["no telemetry file"]}
        telemetry_info = {"file": "", "telemetry_records": 0}

    evaluation = device_run.evaluate_run(
        run_dir,
        full_startup=full_startup,
        strict_frames=True,
        require_manifest=require_manifest,
    )
    mismatches: List[str] = []
    gate_rows: List[dict] = []
    for gate in SUBSYSTEM_ORDER:
        ind_state = independent[gate]["state"]
        ev_state = evaluation["subsystems"][gate]["status"]
        if ind_state != ev_state:
            mismatches.append(
                f"{gate}: independent={ind_state} evaluator={ev_state} "
                f"(indep={independent[gate].get('reasons')}; eval={evaluation['subsystems'][gate].get('reasons')})"
            )
        gate_rows.append(
            {
                "gate": gate,
                "independent": ind_state,
                "evaluator": ev_state,
                "independent_reasons": independent[gate].get("reasons", []),
                "evaluator_reasons": evaluation["subsystems"][gate].get("reasons", []),
            }
        )

    manifest_info = dict(evaluation.get("manifest", {}))
    status = "pass" if not mismatches else "fail"
    return {
        "status": status,
        "run_dir": str(run_dir),
        "full_startup": full_startup,
        "require_manifest": require_manifest,
        "telemetry": telemetry_info,
        "captures": scan["capture_files"],
        "valid_captures": scan["valid_captures"],
        "gates": gate_rows,
        "mismatches": mismatches,
        "evaluator_overall": evaluation.get("overall"),
        "evaluator_summary": evaluation.get("summary"),
        "manifest": manifest_info,
        "note": "Consistency check only; a PASS here still requires verified real console evidence for release sign-off.",
    }


# --------------------------------------------------------------------------
# Selftests
# --------------------------------------------------------------------------
def _compose_pass_texts(spec: dict) -> Tuple[str, str]:
    """Return (telemetry_text, markers_text) built from frozen spec samples."""
    markers = {m["id"]: m for m in spec["markers"]}
    milestone_ids = [
        "telemetry.milestone.process_start",
        "telemetry.milestone.platform_ready",
        "telemetry.milestone.package_ready",
        "telemetry.milestone.title_ready",
        "telemetry.milestone.interactive_ready",
        "telemetry.milestone.startup_complete",
    ]
    telemetry_lines = [markers[mid]["sample"] for mid in milestone_ids]
    telemetry_lines.append(markers["telemetry.frame_stats"]["sample"])
    telemetry_lines.append(markers["telemetry.memory_total"]["sample"])
    telemetry_lines.append(markers["telemetry.memory_category"]["sample"])
    telemetry_text = "\n".join(telemetry_lines) + "\n"

    marker_lines = [
        markers["firstlight.pass"]["sample"],
        markers["firstlight.frame"]["sample"],
        markers["ui_2d.pass"]["sample"],
        markers["audio.key.open"]["sample"],
        markers["video.pass"]["sample"],
        markers["pad.pass"]["sample"],
        markers["saves.pass"]["sample"],
        markers["console_commands.pass"]["sample"],
        markers["cleanup.pass"]["sample"],
    ]
    return telemetry_text, "\n".join(marker_lines) + "\n"


def _write_pass_run(run_dir: Path, spec: dict) -> None:
    import evidence_manifest

    telemetry_text, markers_text = _compose_pass_texts(spec)
    logs = run_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "telemetry.log").write_text(telemetry_text, encoding="utf-8")
    (logs / "device.log").write_text(markers_text, encoding="utf-8")
    fid = next(m for m in spec["markers"] if m["id"] == "fatal_injection.marker")
    (logs / "fatal_injection.log").write_text(fid["sample"] + "\n", encoding="utf-8")
    caps = run_dir / "captures"
    caps.mkdir(parents=True, exist_ok=True)
    png = make_valid_png()
    for name in ("gnm_firstlight.png", "ui_2d.png", "video.png"):
        (caps / name).write_bytes(png)
    manifest_path = run_dir / "evidence_manifest.json"
    manifest = evidence_manifest.build_manifest(
        run_dir,
        manifest_path,
        run_id="selftest-fixture",
        note="offline selftest fixture",
    )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def run_selftest(root: Path, spec: dict) -> Tuple[bool, List[dict]]:
    import device_run
    import evidence_manifest
    import telemetry_check

    checks: List[dict] = []

    def record(name: str, passed: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    # 1. Spec sanity (load_spec already validated structure).
    record("spec.schema_and_12_gates", True, f"{len(spec['gates'])} gates, {len(spec['markers'])} markers")

    # 2. Every spec sample matches its own regex.
    sample_bad: List[str] = []
    for marker in spec["markers"]:
        regex = marker.get("regex")
        sample = marker.get("sample", "")
        if not regex or not sample:
            continue
        if marker.get("kind") in ("pass", "fail", "required_token", "classifier"):
            if not re.search(regex, sample, re.MULTILINE):
                sample_bad.append(f"{marker['id']}: sample !~ regex")
    record("spec.samples_match_own_regex", not sample_bad, "; ".join(sample_bad) or "all regex-bearing markers match their sample")

    telemetry_text, markers_text = _compose_pass_texts(spec)
    full_text = telemetry_text + markers_text

    # 3. Independent state machine on composed pass samples.
    states = independent_marker_states(spec, full_text)
    all_marker_pass = all(v["state"] == "pass" for v in states.values())
    record(
        "independent.all_marker_gates_pass_on_spec_samples",
        all_marker_pass,
        ", ".join(f"{k}={v['state']}" for k, v in sorted(states.items())),
    )

    # 4. Telemetry full-startup samples pass telemetry_check; negative controls fail.
    tele_ok = telemetry_check.analyze_text(telemetry_text, full_startup=True, strict_frames=True)
    tele_ok_pass = (
        not tele_ok["errors"]
        and not tele_ok["fatal_count"]
        and not tele_ok["missing_milestones"]
        and tele_ok["order_ok"]
        and tele_ok["seq_ok"]
        and tele_ok["delta_consistent"]
        and not tele_ok["budget_violations"]
        and not tele_ok["memory"]["violations"]
    )
    record(
        "telemetry.full_startup_samples_pass",
        tele_ok_pass,
        f"records={tele_ok['telemetry_records']} errors={tele_ok['errors']} violations={tele_ok['budget_violations']}",
    )

    fatal_marker = next(m for m in spec["markers"] if m["id"] == "telemetry.fatal")
    tele_fatal = telemetry_check.analyze_text(
        telemetry_text + fatal_marker["sample"] + "\n", full_startup=True, strict_frames=True
    )
    record(
        "telemetry.fatal_record_detected",
        tele_fatal["fatal_count"] >= 1,
        f"fatal_count={tele_fatal['fatal_count']}",
    )

    over_mem = telemetry_text.replace(
        "peak_bytes=192937984", "peak_bytes=3221225472"
    )
    tele_mem = telemetry_check.analyze_text(over_mem, full_startup=True, strict_frames=True)
    record(
        "telemetry.memory_cap_violation_detected",
        bool(tele_mem["memory"]["violations"]),
        "; ".join(tele_mem["memory"]["violations"])[:160],
    )

    # 5. Evaluator agreement on a composed full pass run.
    with tempfile.TemporaryDirectory(prefix="dgps4_p29_selftest_") as tmp_name:
        tmp = Path(tmp_name)
        run_dir = tmp / "pass-run"
        run_dir.mkdir()
        _write_pass_run(run_dir, spec)
        evaluation = device_run.evaluate_run(
            run_dir, full_startup=True, strict_frames=True, require_manifest=True
        )
        ev_pass = (
            evaluation["overall"] == "pass"
            and evaluation["summary"] == {"pass": 10, "fail": 0, "pending": 0, "total": 10}
            and evaluation["manifest"]["status"] == "ok"
        )
        record(
            "evaluator.full_pass_fixture_10_of_10",
            ev_pass,
            f"overall={evaluation['overall']} summary={evaluation['summary']} manifest={evaluation['manifest']['status']}",
        )

        # 6. sample validator agrees with evaluator on composed sample text.
        samples_file = tmp / "samples.txt"
        samples_file.write_text(full_text, encoding="utf-8")
        sample_report = validate_samples(
            spec, samples_file, full_startup=True, expect_pass=False
        )
        record(
            "samples.validator_agrees_with_evaluator",
            sample_report["status"] == "pass" and not sample_report["mismatches"],
            "; ".join(sample_report["mismatches"]) or "0 mismatches",
        )

        # 7. run-dir validator (with manifest) agrees 10/10 + manifest ok.
        run_report = validate_run_dir(spec, run_dir, full_startup=True, require_manifest=True)
        record(
            "run_dir.validator_agrees_and_manifest_ok",
            run_report["status"] == "pass"
            and not run_report["mismatches"]
            and run_report["evaluator_overall"] == "pass"
            and run_report["manifest"].get("status") == "ok",
            "; ".join(run_report["mismatches"])
            or f"overall={run_report['evaluator_overall']} manifest={run_report['manifest'].get('status')}",
        )

        # 8. Per-gate negative controls: append each fail sample -> fail in both.
        fail_ids = {
            "gnm_firstlight": "firstlight.fail.result",
            "ui_2d": "ui_2d.fail.result",
            "video": "video.fail.result",
            "pad": "pad.fail.result",
            "saves": "saves.fail.result",
            "console_commands": "console_commands.fail.result",
            "cleanup": "cleanup.fail.result",
        }
        markers_by_id = {m["id"]: m for m in spec["markers"]}
        bad_gates: List[str] = []
        for gate, marker_id in fail_ids.items():
            neg_text = full_text + markers_by_id[marker_id]["sample"] + "\n"
            neg_states = independent_marker_states(spec, neg_text)
            if neg_states[gate]["state"] != "fail":
                bad_gates.append(f"{gate}: independent={neg_states[gate]['state']}")
                continue
            with tempfile.TemporaryDirectory(prefix="dgps4_p29_neg_") as neg_name:
                neg_dir = Path(neg_name)
                logs = neg_dir / "logs"
                logs.mkdir(parents=True)
                (logs / "telemetry.log").write_text(telemetry_text, encoding="utf-8")
                (logs / "device.log").write_text(neg_text, encoding="utf-8")
                caps = neg_dir / "captures"
                caps.mkdir()
                png = make_valid_png()
                for name in ("gnm_firstlight.png", "ui_2d.png", "video.png"):
                    (caps / name).write_bytes(png)
                neg_eval = device_run.evaluate_run(neg_dir, full_startup=True, strict_frames=True)
                if neg_eval["subsystems"][gate]["status"] != "fail":
                    bad_gates.append(f"{gate}: evaluator={neg_eval['subsystems'][gate]['status']}")
        record("negative_controls.each_fail_marker_fails_both", not bad_gates, "; ".join(bad_gates) or "7/7 gates fail in both")

        # 9. Legacy namespace strings must stay invisible to the canonical gates.
        legacy_text = "ui2d: RESULT PASS\nvideo-smoke: RESULT PASS\n"
        legacy_states = independent_marker_states(spec, legacy_text, capture_states={"ui_2d": "absent", "video": "absent"})
        legacy_eval_ok = True
        legacy_detail: List[str] = []
        with tempfile.TemporaryDirectory(prefix="dgps4_p29_legacy_") as legacy_name:
            legacy_dir = Path(legacy_name)
            (legacy_dir / "logs").mkdir(parents=True)
            (legacy_dir / "logs" / "legacy.log").write_text(legacy_text, encoding="utf-8")
            legacy_eval = device_run.evaluate_run(legacy_dir, full_startup=True, strict_frames=True)
            for gate in ("ui_2d", "video"):
                if legacy_states[gate]["state"] != "pending":
                    legacy_eval_ok = False
                    legacy_detail.append(f"{gate}: independent={legacy_states[gate]['state']}")
                if legacy_eval["subsystems"][gate]["status"] != "pending":
                    legacy_eval_ok = False
                    legacy_detail.append(f"{gate}: evaluator={legacy_eval['subsystems'][gate]['status']}")
            # With a capture but no canonical pass marker the gate must fail.
            (legacy_dir / "captures").mkdir()
            (legacy_dir / "captures" / "ui_2d.png").write_bytes(make_valid_png())
            legacy_cap_eval = device_run.evaluate_run(legacy_dir, full_startup=True, strict_frames=True)
            legacy_cap_ind = classify_marker_gate(spec, "ui_2d", legacy_text, capture_state="valid")
            if legacy_cap_eval["subsystems"]["ui_2d"]["status"] != "fail" or legacy_cap_ind["state"] != "fail":
                legacy_eval_ok = False
                legacy_detail.append(
                    f"ui_2d+capture: indep={legacy_cap_ind['state']} eval={legacy_cap_eval['subsystems']['ui_2d']['status']}"
                )
        record("negative_controls.legacy_namespaces_not_matched", legacy_eval_ok, "; ".join(legacy_detail) or "ui2d:/video-smoke: pending; capture-without-marker fails")

        # 10. Audio negatives.
        audio_missing = independent_marker_states(
            spec, "audio: open=true running=true sampleRate=48000 channels=2\n"
        )["audio"]
        audio_nonzero = independent_marker_states(
            spec,
            "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=3\n",
        )["audio"]
        audio_ok = audio_missing["state"] == "fail" and audio_nonzero["state"] == "fail"
        record("negative_controls.audio_missing_token_and_nonzero_errors_fail", audio_ok, f"missing={audio_missing['state']} nonzero={audio_nonzero['state']}")

        # 11. Saves alias and fail negative.
        saves_alias = independent_marker_states(spec, "save: RESULT PASS\n")["saves"]
        saves_fail = independent_marker_states(spec, "saves: corrupt-save recovery failed\n")["saves"]
        record(
            "negative_controls.saves_alias_and_failure",
            saves_alias["state"] == "pass" and saves_fail["state"] == "fail",
            f"alias={saves_alias['state']} failed={saves_fail['state']}",
        )

        # 12. Manifest tamper detection.
        manifest_path = run_dir / "evidence_manifest.json"
        before = evidence_manifest.verify_manifest(run_dir, manifest_path)
        with (run_dir / "logs" / "device.log").open("a", encoding="utf-8") as handle:
            handle.write("tamper\n")
        after = evidence_manifest.verify_manifest(run_dir, manifest_path)
        record(
            "manifest.verify_detects_tamper",
            bool(before.get("ok")) and not bool(after.get("ok")) and len(after.get("mismatched", [])) >= 1,
            f"before={before.get('ok')} after={after.get('ok')} mismatched={len(after.get('mismatched', []))}",
        )

        # 13. Emitter scan positive: a synthetic source tree carrying all
        # canonical literals must pass 12/12; legacy-only must fail ui_2d.
        fake_root = tmp / "fake-root"
        (fake_root / "src" / "ps4_app").mkdir(parents=True)
        (fake_root / "src" / "ui" / "ps4").mkdir(parents=True)
        (fake_root / "scripts" / "ps4" / "device").mkdir(parents=True)
        for rel in ("evidence_manifest.py", "device_run.py", "telemetry_check.py"):
            shutil.copyfile(root / "scripts" / "ps4" / "device" / rel, fake_root / "scripts" / "ps4" / "device" / rel)
        fake_markers = r'''
            std::string dump = R"MARK(
            MILESTONE name= process_start platform_ready package_ready title_ready interactive_ready startup_complete
            first-light: RESULT PASS
            first-light: frame %d presented (frame_index=%u rejected=%llu)
            first-light: RESULT FAIL
            ui_2d: RESULT PASS
            ui_2d: RESULT FAIL reason=scene-init
            audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0
            audio: RESULT FAIL reason=open-failed
            video: RESULT PASS
            video: RESULT FAIL reason=upload-failed
            pad: RESULT PASS
            pad: RESULT FAIL reason=no-fresh-pad-samples
            saves: RESULT PASS roundtrip=ok recovery=ok
            saves: RESULT FAIL reason=roundtrip-mismatch
            console_commands: RESULT PASS --version --help --self-test --telemetry-file --no-telemetry --log-file
            console_commands: RESULT FAIL reason=self-test
            cleanup: RESULT PASS audio_closed=1
            cleanup: RESULT FAIL reason=teardown-incomplete
            FRAME_STATS frames= MEMORY_TOTAL current_bytes= MEMORY category= FATAL message=
            )MARK";
            void wire_telemetry(Telemetry& telemetry) {
              telemetry.log_memory_snapshot();
              install_fatal_handler();
            }
        '''
        fake_markers_file = fake_root / "src" / "ps4_app" / "device_markers.cpp"
        fake_markers_file.write_text(fake_markers, encoding="utf-8")
        fake_gates, fake_meta = audit_emitters(fake_root, spec, elf_path=None)
        fake_bad = [f"{g['id']}({','.join(g['missing'])})" for g in fake_gates if g["status"] != "pass"]
        record("emitter_scan.synthetic_positive_tree_12_of_12", not fake_bad, "; ".join(fake_bad) or "12/12 pass")

        # Comment-only schedule must NOT satisfy the telemetry_fatal source checks.
        fake_markers_file.write_text(
            fake_markers.replace(
                "void wire_telemetry(Telemetry& telemetry) {\n"
                "              telemetry.log_memory_snapshot();\n"
                "              install_fatal_handler();\n"
                "            }",
                "// telemetry.log_memory_snapshot(); install_fatal_handler();",
            ),
            encoding="utf-8",
        )
        comment_gates, _ = audit_emitters(fake_root, spec, elf_path=None)
        comment_tele = next(g for g in comment_gates if g["id"] == "telemetry_fatal")
        record(
            "emitter_scan.comment_only_schedule_fails",
            comment_tele["status"] == "fail",
            f"telemetry_fatal={comment_tele['status']} missing={comment_tele['missing']}",
        )

        fake_markers_file.write_text(
            'std::printf("ui2d: RESULT PASS\\n");\n', encoding="utf-8"
        )
        legacy_gates, _ = audit_emitters(fake_root, spec, elf_path=None)
        legacy_gate = next(g for g in legacy_gates if g["id"] == "ui_2d")
        record(
            "emitter_scan.legacy_ui2d_only_fails",
            legacy_gate["status"] == "fail",
            f"ui_2d={legacy_gate['status']} missing={legacy_gate['missing']}",
        )

        # 14. ELF binary string scan: synthetic ELF magic + canonical literals
        # passes; removing the saves namespace fails only the saves gate.
        elf_payload = (
            b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 56
            + b"\x00".join(
                token.encode("ascii")
                for token in [
                    "MILESTONE name=", "process_start", "platform_ready", "package_ready",
                    "title_ready", "interactive_ready", "startup_complete",
                    "first-light: RESULT PASS", "first-light: frame %d presented rejected=%llu",
                    "first-light: RESULT FAIL", "ui_2d: RESULT PASS", "ui_2d: RESULT FAIL",
                    "open=true running=true sampleRate=48000 channels=2 deviceErrors=0",
                    "audio: RESULT FAIL", "video: RESULT PASS", "video: RESULT FAIL",
                    "pad: RESULT PASS", "pad: RESULT FAIL", "saves: RESULT PASS",
                    "saves: RESULT FAIL", "console_commands: RESULT PASS", "console_commands: RESULT FAIL",
                    "--version", "--help", "--self-test", "--telemetry-file", "--no-telemetry", "--log-file",
                    "cleanup: RESULT PASS", "cleanup: RESULT FAIL", "FRAME_STATS frames=",
                    "MEMORY_TOTAL current_bytes=", "MEMORY category=", "FATAL message=",
                ]
            )
            + b"\x00"
        )
        elf_file = tmp / "fake.elf"
        elf_file.write_bytes(elf_payload)
        elf_gates, elf_meta = audit_emitters(fake_root, spec, elf_path=str(elf_file))
        elf_bad = [f"{g['id']}({','.join(g['missing'])})" for g in elf_gates if g["status"] != "pass"]
        # fake_root src only has the legacy ui2d line and no ps4_app schedule calls now,
        # so telemetry_fatal ps4 source requirements fail by design; all other gates
        # must be satisfied by the ELF string pool.
        elf_non_ps4_bad = [
            item for item in elf_bad if not item.startswith("telemetry_fatal(")
        ]
        record(
            "elf_scan.synthetic_elf_literals_satisfy_gates",
            not elf_non_ps4_bad and elf_meta["evidence_pool"]["kind"] == "elf",
            "; ".join(elf_bad) or "12/12 pass from ELF strings",
        )
        bad_elf = tmp / "not_elf.bin"
        bad_elf.write_bytes(b"not an elf")
        try:
            audit_emitters(fake_root, spec, elf_path=str(bad_elf))
            bad_elf_rejected = False
        except VerifyError:
            bad_elf_rejected = True
        record("elf_scan.rejects_non_elf_input", bad_elf_rejected, "bad magic rejected")

        # 15. Stale doc-anchor scan (advisory): detects a verbatim stale quote
        # and clears once the wording is replaced.
        anchor_spec = next(
            (x for x in spec.get("stale_wave1_4", []) if x.get("id") == "STALE-01"),
            None,
        )
        anchor_root = tmp / "anchor-root"
        anchor_file = anchor_root / "docs" / "ps4" / "device_testing.md"
        anchor_file.parent.mkdir(parents=True, exist_ok=True)
        if anchor_spec is not None:
            anchor_file.write_text(anchor_spec["quote"] + "\n", encoding="utf-8")
            present_scan = scan_stale_anchors(anchor_root, spec)
            present_ok = "STALE-01" in present_scan["present_ids"]
            anchor_file.write_text("wave-5 refreshed wording\n", encoding="utf-8")
            clear_scan = scan_stale_anchors(anchor_root, spec)
            clear_ok = "STALE-01" in clear_scan["clear_ids"]
            record(
                "docs_anchors.advisory_scan_detects_and_clears",
                present_ok and clear_ok,
                f"present={present_ok} clear={clear_ok}",
            )
        else:
            record("docs_anchors.advisory_scan_detects_and_clears", True, "spec has no stale_wave1_4 list")

        # 16. Run-dir negative controls through the same validator: an invalid
        # capture magic and an audio non-zero deviceErrors line must fail in
        # both independent classification and device_run.evaluate_run, with 0
        # classifier mismatches reported.
        pass_png = make_valid_png()
        (run_dir / "captures" / "ui_2d.png").write_bytes(b"not a png file")
        with (run_dir / "logs" / "device.log").open("a", encoding="utf-8") as handle:
            handle.write("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=3\n")
        neg_run = validate_run_dir(spec, run_dir, full_startup=True, require_manifest=False)
        by_gate = {row["gate"]: row for row in neg_run["gates"]}
        neg_ok = (
            neg_run["status"] == "pass"
            and not neg_run["mismatches"]
            and by_gate["ui_2d"]["independent"] == "fail"
            and by_gate["ui_2d"]["evaluator"] == "fail"
            and by_gate["audio"]["independent"] == "fail"
            and by_gate["audio"]["evaluator"] == "fail"
        )
        (run_dir / "captures" / "ui_2d.png").write_bytes(pass_png)
        record(
            "run_dir.negative_controls_invalid_capture_and_audio_errors",
            neg_ok,
            f"status={neg_run['status']} ui_2d={by_gate['ui_2d']['independent']}/{by_gate['ui_2d']['evaluator']} "
            f"audio={by_gate['audio']['independent']}/{by_gate['audio']['evaluator']} mismatches={neg_run['mismatches']}",
        )

    overall = all(c["passed"] for c in checks)
    return overall, checks


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def cmd_audit(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    spec, spec_source = load_spec(root, args.spec, args.spec_ref)
    gate_reports, meta = audit_emitters(root, spec, args.elf)
    docs_anchors = scan_stale_anchors(root, spec)

    samples_report = None
    if args.samples:
        samples_path = Path(args.samples)
        if not samples_path.is_file():
            raise VerifyError(f"--samples not found: {samples_path}")
        samples_report = validate_samples(
            spec,
            samples_path,
            full_startup=args.full_startup,
            expect_pass=args.samples_expect_pass,
        )

    run_report = None
    if args.run_dir:
        run_report = validate_run_dir(
            spec,
            Path(args.run_dir),
            full_startup=args.full_startup,
            require_manifest=args.require_manifest,
        )

    passed = sum(1 for g in gate_reports if g["status"] == "pass")
    failed = len(gate_reports) - passed
    overall = "pass"
    if failed:
        overall = "fail"
    if samples_report is not None and samples_report["status"] != "pass":
        overall = "fail"
    if run_report is not None and run_report["status"] != "pass":
        overall = "fail"

    result = {
        "schema": SCHEMA_OUT,
        "task": "p29",
        "mode": "audit",
        "root": str(root),
        "spec": {
            "source": spec_source,
            "schema": spec.get("schema"),
            "task": spec.get("task"),
            "gates": len(spec.get("gates", [])),
            "markers": len(spec.get("markers", [])),
        },
        "evidence": meta,
        "gates": gate_reports,
        "docs_anchors": docs_anchors,
        "samples": samples_report,
        "run_dir": run_report,
        "summary": {
            "gates_total": len(gate_reports),
            "gates_pass": passed,
            "gates_fail": failed,
            "docs_anchors_clear": docs_anchors["clear"],
            "docs_anchors_present": docs_anchors["present"],
            "samples_status": samples_report["status"] if samples_report else "not-run",
            "run_dir_status": run_report["status"] if run_report else "not-run",
        },
        "overall": overall,
        "hardware_status": "PENDING",
        "note": (
            "Offline marker-contract verification only. Source/ELF literal presence, "
            "host harness samples and synthetic runs are never PS4 console PASS evidence; "
            "all 12 release gates remain PENDING until a real console run is recorded."
        ),
    }

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"p29 marker verify: spec={spec_source} schema={spec.get('schema')}")
        pool = meta["evidence_pool"]
        if pool.get("elf"):
            print(f"evidence pool: ELF {pool['elf']['path']} bytes={pool['elf']['bytes']} sha256={pool['elf']['sha256']}")
        else:
            print(f"evidence pool: source ({pool['files_scanned']} PS4-reachable files; no --elf supplied)")
        for gate in gate_reports:
            mark = "PASS" if gate["status"] == "pass" else "FAIL"
            detail = "" if gate["status"] == "pass" else " :: " + " | ".join(gate["missing"])
            print(f"  [{mark}] {gate['order']:>2} {gate['id']}{detail}")
        print(
            f"docs anchors (advisory heuristic): {docs_anchors['clear']}/{docs_anchors['total']} clear; "
            f"present={','.join(docs_anchors['present_ids']) or 'none'}; "
            f"other={','.join(docs_anchors['other_ids']) or 'none'}"
        )
        if samples_report is not None:
            print(
                f"samples: {samples_report['status']} states={samples_report['independent_states']} "
                f"mismatches={len(samples_report['mismatches'])}"
            )
            for item in samples_report["mismatches"]:
                print(f"  [MISMATCH] {item}")
        if run_report is not None:
            print(
                f"run_dir: {run_report['status']} evaluator_overall={run_report['evaluator_overall']} "
                f"summary={run_report['evaluator_summary']} manifest={run_report['manifest'].get('status')}"
            )
            for item in run_report["mismatches"]:
                print(f"  [MISMATCH] {item}")
        print(f"summary: gates {passed}/{len(gate_reports)} pass, {failed} fail")
        print(f"OVERALL: {overall.upper()} (hardware_status=PENDING; offline contract check only)")
    return 0 if overall == "pass" else 2


def cmd_selftest(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    spec, spec_source = load_spec(root, args.spec, args.spec_ref)
    overall, checks = run_selftest(root, spec)
    if args.json:
        print(
            json.dumps(
                {
                    "schema": SCHEMA_OUT,
                    "mode": "selftest",
                    "root": str(root),
                    "spec_source": spec_source,
                    "checks": checks,
                    "passed": sum(1 for c in checks if c["passed"]),
                    "total": len(checks),
                    "overall": "pass" if overall else "fail",
                },
                indent=2,
            )
        )
    else:
        print(f"p29 marker verify selftest: spec={spec_source}")
        for check in checks:
            mark = "PASS" if check["passed"] else "FAIL"
            line = f"  [{mark}] {check['name']}"
            if check["detail"]:
                line += f" -- {check['detail']}"
            print(line)
        print(
            f"SELFTEST {sum(1 for c in checks if c['passed'])}/{len(checks)} checks passed"
        )
    return 0 if overall else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Independent p29 marker-contract verifier (offline; never hardware evidence)."
    )
    sub = parser.add_subparsers(dest="command")

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--root", default=str(REPO_ROOT), help="repository root (default: detected)")
        p.add_argument("--spec", default=None, help=f"path to {SPEC_REL}")
        p.add_argument(
            "--spec-ref",
            action="append",
            default=[],
            help="git ref to read the spec from when not in the worktree (repeatable)",
        )
        p.add_argument("--json", action="store_true", help="print JSON")

    audit = sub.add_parser("audit", help="emitter scan + optional samples/run-dir checks")
    add_common(audit)
    audit.add_argument("--elf", default=None, help="built PS4 ELF to scan for marker literals")
    audit.add_argument("--samples", default=None, help="file with emitted marker lines to validate")
    audit.add_argument(
        "--samples-expect-pass",
        action="store_true",
        help="require every marker/audio gate to be PASS in --samples",
    )
    audit.add_argument("--run-dir", default=None, help="existing device run directory to cross-check")
    audit.add_argument("--full-startup", action="store_true", help="require all six milestones")
    audit.add_argument("--require-manifest", action="store_true", help="require evidence_manifest.json in --run-dir")
    audit.add_argument("--out", default=None, help="write JSON result to path")
    audit.set_defaults(func=cmd_audit)

    selftest = sub.add_parser("selftest", help="run offline self-tests")
    add_common(selftest)
    selftest.set_defaults(func=cmd_selftest)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    try:
        return args.func(args)
    except VerifyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
