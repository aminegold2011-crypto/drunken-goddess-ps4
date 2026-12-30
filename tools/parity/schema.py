#!/usr/bin/env python3
"""Shared JSONL parity trace schema ``dg-parity-trace-v1`` (p14).

The same schema is emitted by:

* ``original`` traces: golden reference captures of the original shipping
  Windows UE 5.8 game (p02 / p49 / p50 evidence);
* ``port`` traces: the PS4/host port runtime replay runner (p51 / p20);
* ``synthetic`` traces: clearly labelled harness unit vectors (never game
  logic, never original data).

Design rules
------------
* UTF-8, LF-terminated JSONL: one canonical JSON object per line, no blank
  lines.  The first line is a ``header`` record; the last line is a
  ``summary`` record.
* No wall-clock timestamps, host names, absolute paths, process ids or
  locale-dependent text.  Time is logical: a non-negative integer ``tick``
  (fixed-step frame counter, 0-based) that never decreases.
* Unknown keys, duplicate JSON keys, NaN/Infinity and wrong scalar types are
  rejected.  This keeps diffs deterministic and catches malformed captures
  early.
* Fields named ``source`` / ``provenance`` (header) and the optional header
  metadata are *not* compared by the diff tool: a ``port`` trace is expected
  to match an ``original`` golden.  See ``tools/parity/diff.py``.

Use ``python tools/parity/run_parity.py validate --trace FILE`` to validate a
single trace, or ``python tools/parity/run_parity.py schema`` to print this
schema's canonical constants.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

TRACE_SCHEMA = "dg-parity-trace-v1"
GOLDEN_INDEX_SCHEMA = "dg-parity-golden-index"
GOLDEN_INDEX_VERSION = 1
REPLAY_SCHEMA = "dg-parity-replay-v1"
DIFF_SCHEMA = "dg-parity-diff-v1"
HARNESS_VERSION = "p14-v1"

#: SHA-256 of the original shipping Windows executable
#: ``PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``
#: (151,393,064 bytes).  Every ``source == "original"`` trace must record this
#: exact digest so a capture from a different build can never enter the corpus.
SHIPPING_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)

#: Canonical normalized screen ids used by ``state`` / ``ui`` / ``screenshot``
#: / ``summary`` records and by the golden coverage matrix.
SCREENS: Tuple[str, ...] = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "gameplay",
    "search",
    "result",
    "save",
    "load",
    "settings",
    "pause",
    "cutscene",
    "video",
    "error",
    "other",
)

#: Required feature coverage for a complete parity corpus.
REQUIRED_COVERAGE_SCREENS: Tuple[str, ...] = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "save",
    "load",
    "settings",
)

TRACE_SOURCES: Tuple[str, ...] = ("original", "port", "synthetic")
GOLDEN_SOURCES: Tuple[str, ...] = ("original", "synthetic")

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,127}$")
DATA_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REL_PATH_RE = re.compile(r"^[A-Za-z0-9_.-][A-Za-z0-9_./-]{0,255}$")

STATE_PHASES = ("enter", "exit", "push", "pop", "replace", "stay")
INPUT_DEVICES = ("keyboard", "gamepad", "ds4", "script", "action")
INPUT_STATES = ("press", "release", "hold", "repeat")
AUDIO_ACTIONS = ("play", "stop", "pause", "resume", "one_shot")
VIDEO_ACTIONS = ("play", "stop", "pause", "resume", "end", "skip")
SAVE_ACTIONS = ("save", "load", "delete")
SAVE_RESULTS = ("ok", "missing", "corrupt", "error")
SUMMARY_RESULTS = ("ok", "error", "quit", "timeout")

RECORD_TYPES: Tuple[str, ...] = (
    "header",
    "input",
    "state",
    "event",
    "rng",
    "score",
    "ui",
    "audio",
    "video",
    "save",
    "screenshot",
    "summary",
)

#: Header fields compared by the diff tool.  Every other header field is
#: provenance metadata (source, provenance, evidence, session, description,
#: capture tool, original exe hash) and is ignored when comparing a golden
#: original trace with a port trace.
HEADER_COMPARED_FIELDS: Tuple[str, ...] = ("schema", "scenario", "screens", "tick_rate")

#: Record type -> (required keys, optional keys); ``type`` is always required.
_RECORD_FIELDS: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "input": (
        ("device", "state"),
        ("key", "button", "action", "value", "action_set"),
    ),
    "state": (
        ("screen", "phase"),
        ("from", "raw", "stack_depth"),
    ),
    "event": (("name",), ("data", "detail")),
    "rng": (("stream", "draw", "value"), ("bits",)),
    "score": (("target", "value"), ("delta", "reason")),
    "ui": (("screen", "widget"), ("visible", "focus", "text", "value", "tag")),
    "audio": (("action", "cue"), ("channel", "volume", "loop")),
    "video": (("action", "asset"), ("loop", "duration_ticks")),
    "save": (("action", "slot", "result"), ("sha256", "size")),
    "screenshot": (("id", "sha256", "width", "height"), ("path", "screen")),
    "summary": (("result", "final_screen"), ("counters", "error")),
}


class TraceError(ValueError):
    """Raised when a trace file cannot be parsed or fails schema validation."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def _is_scalar(value: Any) -> bool:
    if value is None or isinstance(value, (bool, str)):
        return True
    return _is_number(value)


def _check_rel_path(value: str) -> bool:
    if not isinstance(value, str) or not REL_PATH_RE.match(value):
        return False
    if value.startswith("/") or "\\" in value or ":" in value:
        return False
    parts = value.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON number literal {token!r} is not allowed")


def _no_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key {key!r}")
        out[key] = value
    return out


def dumps_record(record: Dict[str, Any]) -> str:
    """Canonical single-line JSON encoding (sorted keys, compact, ASCII)."""
    return json.dumps(
        record,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def canonical_trace_text(records: Sequence[Dict[str, Any]]) -> str:
    """Canonical LF-terminated JSONL text for a validated record list."""
    return "".join(dumps_record(record) + "\n" for record in records)


def trace_sha256(records: Sequence[Dict[str, Any]]) -> str:
    return hashlib.sha256(canonical_trace_text(records).encode("utf-8")).hexdigest()


def parse_trace_text(text: str, origin: str = "<text>") -> List[Dict[str, Any]]:
    """Parse ``text`` strictly; returns the record list or raises TraceError."""
    if "\r" in text:
        raise TraceError(f"{origin}: CR characters are not allowed (LF-only JSONL)")
    if not text:
        raise TraceError(f"{origin}: empty trace")
    if not text.endswith("\n"):
        raise TraceError(f"{origin}: trace must end with a newline")
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.split("\n")[:-1], 1):
        if not line:
            raise TraceError(f"{origin}:{lineno}: blank line is not allowed")
        try:
            value = json.loads(
                line,
                object_pairs_hook=_no_duplicate_keys,
                parse_constant=_reject_constant,
            )
        except Exception as exc:  # noqa: BLE001 - surface deterministic error
            raise TraceError(f"{origin}:{lineno}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise TraceError(f"{origin}:{lineno}: record must be a JSON object")
        records.append(value)
    errors = validate_trace(records)
    if errors:
        first = errors[0]
        more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
        raise TraceError(f"{origin}: invalid trace: {first}{more}")
    return records


def parse_trace_file(path: Path) -> List[Dict[str, Any]]:
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise TraceError(f"{path}: cannot read trace: {exc}") from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise TraceError(f"{path}: trace is not valid UTF-8: {exc}") from exc
    return parse_trace_text(text, origin=str(path))


def write_trace_file(path: Path, records: Sequence[Dict[str, Any]]) -> str:
    """Validate and write canonical JSONL; returns the written sha256."""
    errors = validate_trace(records)
    if errors:
        raise TraceError(f"refusing to write invalid trace: {errors[0]}")
    text = canonical_trace_text(records)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(text.encode("utf-8"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _check_keys(
    record: Dict[str, Any],
    required: Iterable[str],
    optional: Iterable[str],
    ctx: str,
    errors: List[str],
) -> bool:
    allowed = {"type", "tick"}
    allowed.update(required)
    allowed.update(optional)
    ok = True
    for key in required:
        if key not in record:
            errors.append(f"{ctx}: missing required field '{key}'")
            ok = False
    for key in record:
        if key not in allowed:
            errors.append(f"{ctx}: unknown field '{key}'")
            ok = False
    return ok


def _validate_identifier(
    value: Any,
    field: str,
    ctx: str,
    errors: List[str],
    pattern: re.Pattern = ID_RE,
) -> bool:
    if not isinstance(value, str) or not pattern.match(value):
        errors.append(
            f"{ctx}: field '{field}' must match {pattern.pattern} (got {value!r})"
        )
        return False
    return True


def _validate_optional_str(
    record: Dict[str, Any],
    field: str,
    ctx: str,
    errors: List[str],
    max_len: int = 2000,
    allow_empty: bool = False,
) -> None:
    if field not in record:
        return
    value = record[field]
    if not isinstance(value, str):
        errors.append(f"{ctx}: field '{field}' must be a string")
        return
    if not allow_empty and not value:
        errors.append(f"{ctx}: field '{field}' must not be empty")
    if len(value) > max_len:
        errors.append(f"{ctx}: field '{field}' exceeds {max_len} characters")


def _validate_scalar_map(
    value: Any,
    field: str,
    ctx: str,
    errors: List[str],
    *,
    max_keys: int = 32,
    max_str_len: int = 2000,
) -> None:
    if not isinstance(value, dict):
        errors.append(f"{ctx}: field '{field}' must be a JSON object")
        return
    if len(value) > max_keys:
        errors.append(f"{ctx}: field '{field}' has more than {max_keys} keys")
    for key, item in value.items():
        if not isinstance(key, str) or not DATA_KEY_RE.match(key):
            errors.append(f"{ctx}: field '{field}' has invalid key {key!r}")
            continue
        if isinstance(item, str):
            if len(item) > max_str_len:
                errors.append(
                    f"{ctx}: field '{field}.{key}' exceeds {max_str_len} characters"
                )
        elif not _is_scalar(item):
            errors.append(
                f"{ctx}: field '{field}.{key}' must be a finite scalar value"
            )


def _validate_header(record: Dict[str, Any], errors: List[str]) -> None:
    ctx = "header"
    required = (
        "schema",
        "scenario",
        "source",
        "provenance",
        "screens",
        "tick_rate",
    )
    optional = (
        "session",
        "description",
        "evidence",
        "capture_tool",
        "capture_session",
        "original_exe_sha256",
    )
    if not _check_keys(record, required, optional, ctx, errors):
        # Keep validating the fields we have for actionable diagnostics.
        pass
    if record.get("schema") != TRACE_SCHEMA:
        errors.append(
            f"{ctx}: field 'schema' must be {TRACE_SCHEMA!r} (got {record.get('schema')!r})"
        )
    var = record.get("scenario")
    if not isinstance(var, str) or not ID_RE.match(var):
        errors.append(f"{ctx}: field 'scenario' must match {ID_RE.pattern}")
    source = record.get("source")
    if source not in TRACE_SOURCES:
        errors.append(
            f"{ctx}: field 'source' must be one of {list(TRACE_SOURCES)} (got {source!r})"
        )
    provenance = record.get("provenance")
    if not isinstance(provenance, str) or not provenance.strip():
        errors.append(f"{ctx}: field 'provenance' must be a non-empty string")
    elif len(provenance) > 512:
        errors.append(f"{ctx}: field 'provenance' exceeds 512 characters")
    screens = record.get("screens")
    if not isinstance(screens, list) or not screens:
        errors.append(f"{ctx}: field 'screens' must be a non-empty list")
    else:
        seen = set()
        for item in screens:
            if item not in SCREENS:
                errors.append(
                    f"{ctx}: field 'screens' contains unknown screen {item!r}; "
                    f"expected one of {list(SCREENS)}"
                )
            elif item in seen:
                errors.append(f"{ctx}: field 'screens' contains duplicate screen {item!r}")
            else:
                seen.add(item)
        if len(screens) > len(SCREENS):
            errors.append(f"{ctx}: field 'screens' has too many entries")
    tick_rate = record.get("tick_rate")
    if not _is_int(tick_rate) or not (1 <= tick_rate <= 1000):
        errors.append(f"{ctx}: field 'tick_rate' must be an integer in [1, 1000]")
    for field in ("session", "capture_tool", "capture_session"):
        if field in record:
            value = record[field]
            if not isinstance(value, str) or not value or len(value) > 256:
                errors.append(
                    f"{ctx}: field '{field}' must be a non-empty string <= 256 characters"
                )
    for field, limit in (("description", 2000), ("evidence", 4000)):
        if field in record:
            value = record[field]
            if not isinstance(value, str) or len(value) > limit:
                errors.append(
                    f"{ctx}: field '{field}' must be a string <= {limit} characters"
                )
    exe_hash = record.get("original_exe_sha256")
    if source == "original":
        if not isinstance(exe_hash, str) or not SHA256_RE.match(exe_hash):
            errors.append(
                f"{ctx}: field 'original_exe_sha256' is required for source 'original'"
            )
        elif exe_hash != SHIPPING_EXE_SHA256:
            errors.append(
                f"{ctx}: field 'original_exe_sha256' must equal the shipping exe hash "
                f"{SHIPPING_EXE_SHA256} (got {exe_hash})"
            )
    elif exe_hash is not None:
        if not isinstance(exe_hash, str) or not SHA256_RE.match(exe_hash):
            errors.append(
                f"{ctx}: field 'original_exe_sha256' must be 64 lowercase hex characters"
            )


def _validate_input(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["input"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("device") not in INPUT_DEVICES:
        errors.append(
            f"{ctx}: field 'device' must be one of {list(INPUT_DEVICES)}"
        )
    if record.get("state") not in INPUT_STATES:
        errors.append(
            f"{ctx}: field 'state' must be one of {list(INPUT_STATES)}"
        )
    present = [field for field in ("key", "button", "action") if field in record]
    if not present:
        errors.append(f"{ctx}: input requires at least one of 'key', 'button', 'action'")
    for field in present:
        _validate_identifier(record.get(field), field, ctx, errors, NAME_RE)
    if "value" in record and not _is_number(record["value"]):
        errors.append(f"{ctx}: field 'value' must be a finite number")
    if "action_set" in record:
        _validate_identifier(record.get("action_set"), "action_set", ctx, errors)


def _validate_state(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["state"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("screen") not in SCREENS:
        errors.append(f"{ctx}: field 'screen' must be one of {list(SCREENS)}")
    if record.get("phase") not in STATE_PHASES:
        errors.append(f"{ctx}: field 'phase' must be one of {list(STATE_PHASES)}")
    if "from" in record and record["from"] not in SCREENS:
        errors.append(f"{ctx}: field 'from' must be one of {list(SCREENS)}")
    _validate_optional_str(record, "raw", ctx, errors, max_len=128)
    if "stack_depth" in record:
        value = record["stack_depth"]
        if not _is_int(value) or value < 0:
            errors.append(f"{ctx}: field 'stack_depth' must be a non-negative integer")


def _validate_event(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["event"]
    _check_keys(record, required, optional, ctx, errors)
    _validate_identifier(record.get("name"), "name", ctx, errors)
    if "data" in record:
        _validate_scalar_map(record["data"], "data", ctx, errors)
    _validate_optional_str(record, "detail", ctx, errors)


def _validate_rng(record: Dict[str, Any], ctx: str, errors: List[str]) -> None:
    required, optional = _RECORD_FIELDS["rng"]
    _check_keys(record, required, optional, ctx, errors)
    _validate_identifier(record.get("stream"), "stream", ctx, errors)
    draw = record.get("draw")
    if not _is_int(draw) or draw < 0:
        errors.append(f"{ctx}: field 'draw' must be a non-negative integer")
    bits = record.get("bits", 32)
    bits_ok = _is_int(bits) and 1 <= bits <= 64
    if not bits_ok:
        errors.append(f"{ctx}: field 'bits' must be an integer in [1, 64]")
    value = record.get("value")
    if not _is_int(value) or value < 0:
        errors.append(f"{ctx}: field 'value' must be a non-negative integer")
    elif bits_ok and value >= (1 << bits):
        errors.append(f"{ctx}: field 'value' must fit in {bits} bits")


def _validate_score(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["score"]
    _check_keys(record, required, optional, ctx, errors)
    _validate_identifier(record.get("target"), "target", ctx, errors)
    if "value" in record and not _is_number(record["value"]):
        errors.append(f"{ctx}: field 'value' must be a finite number")
    if "delta" in record and not _is_number(record["delta"]):
        errors.append(f"{ctx}: field 'delta' must be a finite number")
    _validate_optional_str(record, "reason", ctx, errors, max_len=128)


def _validate_ui(record: Dict[str, Any], ctx: str, errors: List[str]) -> None:
    required, optional = _RECORD_FIELDS["ui"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("screen") not in SCREENS:
        errors.append(f"{ctx}: field 'screen' must be one of {list(SCREENS)}")
    _validate_identifier(record.get("widget"), "widget", ctx, errors, NAME_RE)
    for field in ("visible", "focus"):
        if field in record and not isinstance(record[field], bool):
            errors.append(f"{ctx}: field '{field}' must be a boolean")
    if "text" in record and (
        not isinstance(record["text"], str) or len(record["text"]) > 2000
    ):
        errors.append(f"{ctx}: field 'text' must be a string <= 2000 characters")
    if "value" in record:
        value = record["value"]
        if isinstance(value, str):
            if len(value) > 2000:
                errors.append(f"{ctx}: field 'value' string exceeds 2000 characters")
        elif not _is_scalar(value):
            errors.append(f"{ctx}: field 'value' must be a finite scalar or string")
    if "tag" in record:
        _validate_identifier(record.get("tag"), "tag", ctx, errors, NAME_RE)


def _validate_audio(record: Dict[str, Any], ctx: str, errors: List[str]) -> None:
    required, optional = _RECORD_FIELDS["audio"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("action") not in AUDIO_ACTIONS:
        errors.append(f"{ctx}: field 'action' must be one of {list(AUDIO_ACTIONS)}")
    _validate_identifier(record.get("cue"), "cue", ctx, errors, NAME_RE)
    if "channel" in record:
        _validate_identifier(record.get("channel"), "channel", ctx, errors, NAME_RE)
    if "volume" in record:
        value = record["volume"]
        if not _is_number(value) or not (0.0 <= float(value) <= 2.0):
            errors.append(f"{ctx}: field 'volume' must be a finite number in [0, 2]")
    if "loop" in record and not isinstance(record["loop"], bool):
        errors.append(f"{ctx}: field 'loop' must be a boolean")


def _validate_video(record: Dict[str, Any], ctx: str, errors: List[str]) -> None:
    required, optional = _RECORD_FIELDS["video"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("action") not in VIDEO_ACTIONS:
        errors.append(f"{ctx}: field 'action' must be one of {list(VIDEO_ACTIONS)}")
    _validate_identifier(record.get("asset"), "asset", ctx, errors, NAME_RE)
    if "loop" in record and not isinstance(record["loop"], bool):
        errors.append(f"{ctx}: field 'loop' must be a boolean")
    if "duration_ticks" in record:
        value = record["duration_ticks"]
        if not _is_int(value) or value < 0:
            errors.append(f"{ctx}: field 'duration_ticks' must be a non-negative integer")


def _validate_save(record: Dict[str, Any], ctx: str, errors: List[str]) -> None:
    required, optional = _RECORD_FIELDS["save"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("action") not in SAVE_ACTIONS:
        errors.append(f"{ctx}: field 'action' must be one of {list(SAVE_ACTIONS)}")
    _validate_identifier(record.get("slot"), "slot", ctx, errors, NAME_RE)
    if record.get("result") not in SAVE_RESULTS:
        errors.append(f"{ctx}: field 'result' must be one of {list(SAVE_RESULTS)}")
    if "sha256" in record:
        value = record["sha256"]
        if not isinstance(value, str) or not SHA256_RE.match(value):
            errors.append(f"{ctx}: field 'sha256' must be 64 lowercase hex characters")
    if "size" in record:
        value = record["size"]
        if not _is_int(value) or value < 0:
            errors.append(f"{ctx}: field 'size' must be a non-negative integer")


def _validate_screenshot(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["screenshot"]
    _check_keys(record, required, optional, ctx, errors)
    _validate_identifier(record.get("id"), "id", ctx, errors, NAME_RE)
    sha = record.get("sha256")
    if not isinstance(sha, str) or not SHA256_RE.match(sha):
        errors.append(f"{ctx}: field 'sha256' must be 64 lowercase hex characters")
    for field in ("width", "height"):
        value = record.get(field)
        if not _is_int(value) or not (1 <= value <= 16384):
            errors.append(f"{ctx}: field '{field}' must be an integer in [1, 16384]")
    if "path" in record and not _check_rel_path(record["path"]):
        errors.append(f"{ctx}: field 'path' must be a safe relative POSIX path")
    if "screen" in record and record["screen"] not in SCREENS:
        errors.append(f"{ctx}: field 'screen' must be one of {list(SCREENS)}")


def _validate_summary(
    record: Dict[str, Any], ctx: str, errors: List[str]
) -> None:
    required, optional = _RECORD_FIELDS["summary"]
    _check_keys(record, required, optional, ctx, errors)
    if record.get("result") not in SUMMARY_RESULTS:
        errors.append(f"{ctx}: field 'result' must be one of {list(SUMMARY_RESULTS)}")
    if record.get("final_screen") not in SCREENS:
        errors.append(f"{ctx}: field 'final_screen' must be one of {list(SCREENS)}")
    if "counters" in record:
        _validate_scalar_map(record["counters"], "counters", ctx, errors, max_keys=128)
    _validate_optional_str(record, "error", ctx, errors, max_len=500)


_BODY_VALIDATORS = {
    "input": _validate_input,
    "state": _validate_state,
    "event": _validate_event,
    "rng": _validate_rng,
    "score": _validate_score,
    "ui": _validate_ui,
    "audio": _validate_audio,
    "video": _validate_video,
    "save": _validate_save,
    "screenshot": _validate_screenshot,
    "summary": _validate_summary,
}


def validate_trace(records: Sequence[Dict[str, Any]]) -> List[str]:
    """Validate a record list; returns deterministic error strings (empty=ok)."""
    errors: List[str] = []
    if not isinstance(records, list) or not records:
        return ["trace must contain at least a header and a summary record"]
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"record {index}: must be a JSON object")
    if errors:
        return errors
    if records[0].get("type") != "header":
        errors.append("record 0: first record must have type 'header'")
    else:
        _validate_header(records[0], errors)
    if len(records) < 3 and records[0].get("type") == "header":
        # header + summary is allowed only if summary is present; still need 2 records.
        pass
    header_screens: List[str] = []
    header = records[0]
    if isinstance(header.get("screens"), list):
        header_screens = [s for s in header["screens"] if isinstance(s, str)]
    prev_tick: Optional[int] = None
    summary_count = 0
    for index, record in enumerate(records):
        if index == 0:
            continue
        ctx = f"record {index}"
        rec_type = record.get("type")
        if rec_type == "header":
            errors.append(f"{ctx}: header is only allowed as the first record")
            continue
        if rec_type not in _BODY_VALIDATORS:
            errors.append(
                f"{ctx}: unknown record type {rec_type!r}; expected one of "
                f"{list(_BODY_VALIDATORS)}"
            )
            continue
        if rec_type == "summary":
            summary_count += 1
            if index != len(records) - 1:
                errors.append(f"{ctx}: summary must be the last record")
        elif index == len(records) - 1:
            errors.append(f"{ctx}: last record must be type 'summary'")
        tick = record.get("tick")
        if not _is_int(tick) or tick < 0:
            errors.append(f"{ctx}: field 'tick' must be a non-negative integer")
        else:
            if prev_tick is not None and tick < prev_tick:
                errors.append(
                    f"{ctx}: tick {tick} is lower than previous tick {prev_tick}"
                )
            prev_tick = tick
        _BODY_VALIDATORS[rec_type](record, ctx, errors)
        # Cross-check screen references against header.screens.
        refs: List[Tuple[str, Any]] = []
        if rec_type in ("state",):
            refs.append(("screen", record.get("screen")))
            if "from" in record:
                refs.append(("from", record.get("from")))
        elif rec_type in ("ui", "screenshot"):
            if "screen" in record:
                refs.append(("screen", record.get("screen")))
        elif rec_type == "summary":
            refs.append(("final_screen", record.get("final_screen")))
        for field, value in refs:
            if (
                isinstance(value, str)
                and value in SCREENS
                and header_screens
                and value not in header_screens
            ):
                errors.append(
                    f"{ctx}: field '{field}' screen {value!r} is not listed in "
                    "header.screens"
                )
    if summary_count == 0:
        errors.append("trace is missing the final 'summary' record")
    elif summary_count > 1:
        errors.append(f"trace has {summary_count} summary records; exactly one is allowed")
    return errors


def describe_schema() -> Dict[str, Any]:
    """Machine-readable summary of schema constants for docs/tests."""
    return {
        "schema": TRACE_SCHEMA,
        "sources": list(TRACE_SOURCES),
        "golden_sources": list(GOLDEN_SOURCES),
        "screens": list(SCREENS),
        "required_coverage_screens": list(REQUIRED_COVERAGE_SCREENS),
        "header_compared_fields": list(HEADER_COMPARED_FIELDS),
        "record_types": list(RECORD_TYPES),
        "record_fields": {
            key: {"required": list(req), "optional": list(opt)}
            for key, (req, opt) in _RECORD_FIELDS.items()
        },
        "shipping_exe_sha256": SHIPPING_EXE_SHA256,
    }


def load_trace(path: Path) -> List[Dict[str, Any]]:
    """Load and validate a trace file (alias of parse_trace_file)."""
    return parse_trace_file(path)
