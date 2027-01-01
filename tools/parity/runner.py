#!/usr/bin/env python3
"""Input replay runner and trace producers for the parity harness (p14).

A replay spec is a JSON document (``dg-parity-replay-v1``)::

    {
      "schema": "dg-parity-replay-v1",
      "id": "synthetic.boot_title_menu",
      "scenario": "boot_title_menu",
      "producer": "synthetic-vector",
      "tick_rate": 60,
      "ticks": 140,
      "screens": ["boot", "title", "menu"],
      "description": "...",
      "vector": [ ... full trace records except header/summary ... ],
      "summary": { "type": "summary", "tick": 139, ... }
    }

Supported producers:

``synthetic-vector``
    Deterministic fixture emitter for the clearly labelled synthetic unit
    vectors.  It is *not* a game model; it expands the vector script into the
    shared JSONL schema so CI exercises the complete load -> execute -> diff
    pipeline before original captures and real port logic exist.

``dg-runtime``
    Runs the real port host runtime executable (``dg_runtime``) with a
    generated predetermined input script file and converts its deterministic
    ``dg_runtime_trace_v1`` text trace into the shared JSONL schema
    (``source: "port"``).  This is the port input replay path for the r11 host
    shell and remains valid when p51/p20 extend the runtime trace fields.

``command``
    Generic external producer contract for the p51/p20 JSONL emitter: runs
    ``argv`` (list, never a shell) with ``{replay}``/``{out}``/``{repo}``
    placeholders and reads the emitted ``dg-parity-trace-v1`` JSONL trace from
    the ``{out}`` file (or stdout when no ``{out}`` placeholder is present).

Nothing here invents original-game values: ``dg-runtime`` only transcribes
what the host runtime actually prints; synthetic vectors are labelled
``source: "synthetic"`` in every header and manifest entry.
"""
from __future__ import annotations

import copy
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from tools.parity import schema

REPLAY_SCHEMA = schema.REPLAY_SCHEMA

PRODUCERS = ("synthetic-vector", "dg-runtime", "command")

_SCRIPT_KEY_ALLOW = re.compile(r"^[A-Za-z0-9_]+$")
_HOST_EXTRA_FLAG_RE = re.compile(
    r"^--(skip-boot-flow|skip-splash|replay-boot-flow|backend=(software|null)|"
    r"width=[1-9][0-9]{0,4}|height=[1-9][0-9]{0,4}|"
    r"system-language=[A-Za-z0-9_-]{1,16})$"
)
_HOST_BINARY_CANDIDATES = (
    "build/host/bin/dg_runtime",
    "build/host/bin/dg_runtime.exe",
    "build/host/bin/Release/dg_runtime.exe",
    "build/host/bin/Release/dg_runtime",
    "build/host-msvc/bin/Release/dg_runtime.exe",
)


class RunnerError(ValueError):
    """Raised when a replay spec is invalid or a producer fails."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_id(value: Any) -> bool:
    return isinstance(value, str) and bool(schema.ID_RE.match(value))


def validate_replay_spec(spec: Any, origin: str = "<replay>") -> List[str]:
    errors: List[str] = []
    if not isinstance(spec, dict):
        return [f"{origin}: replay spec must be a JSON object"]
    if spec.get("schema") != REPLAY_SCHEMA:
        errors.append(
            f"{origin}: schema must be {REPLAY_SCHEMA!r} (got {spec.get('schema')!r})"
        )
    if not _is_id(spec.get("id")):
        errors.append(f"{origin}: 'id' must match {schema.ID_RE.pattern}")
    if not _is_id(spec.get("scenario")):
        errors.append(f"{origin}: 'scenario' must match {schema.ID_RE.pattern}")
    producer = spec.get("producer")
    if producer not in PRODUCERS:
        errors.append(
            f"{origin}: 'producer' must be one of {list(PRODUCERS)} (got {producer!r})"
        )
    tick_rate = spec.get("tick_rate")
    if not _is_int(tick_rate) or not (1 <= tick_rate <= 1000):
        errors.append(f"{origin}: 'tick_rate' must be an integer in [1, 1000]")
    ticks = spec.get("ticks")
    if not _is_int(ticks) or not (1 <= ticks <= 1000000):
        errors.append(f"{origin}: 'ticks' must be an integer in [1, 1000000]")
    screens = spec.get("screens")
    if not isinstance(screens, list) or not screens:
        errors.append(f"{origin}: 'screens' must be a non-empty list")
    else:
        seen = set()
        for screen in screens:
            if screen not in schema.SCREENS:
                errors.append(f"{origin}: unknown screen {screen!r} in 'screens'")
            elif screen in seen:
                errors.append(f"{origin}: duplicate screen {screen!r} in 'screens'")
            seen.add(screen)
    allowed_common = {
        "schema",
        "id",
        "scenario",
        "producer",
        "tick_rate",
        "ticks",
        "screens",
        "description",
        "session",
        "timeout_s",
    }
    # Producer-specific keys and strict unknown-key rejection.
    per_producer = {
        "synthetic-vector": {"provenance", "vector", "summary", "evidence"},
        "dg-runtime": {"script_lines", "extra_args", "width", "height"},
        "command": {"argv"},
    }.get(producer, set())
    if producer in PRODUCERS:
        unknown = sorted(set(spec) - allowed_common - per_producer)
        if unknown:
            errors.append(f"{origin}: unknown replay spec field(s): {unknown}")
        missing = sorted(
            (per_producer - {"provenance", "evidence", "extra_args", "description", "session", "timeout_s"})
            - set(spec)
        )
        if missing:
            errors.append(f"{origin}: missing producer field(s) for {producer}: {missing}")
    if "description" in spec and (
        not isinstance(spec["description"], str) or len(spec["description"]) > 2000
    ):
        errors.append(f"{origin}: 'description' must be a string <= 2000 characters")
    if "session" in spec and (
        not isinstance(spec["session"], str) or not spec["session"] or len(spec["session"]) > 256
    ):
        errors.append(f"{origin}: 'session' must be a non-empty string <= 256 chars")
    if "timeout_s" in spec:
        timeout = spec["timeout_s"]
        if (
            not isinstance(timeout, (int, float))
            or isinstance(timeout, bool)
            or not math.isfinite(float(timeout))
            or not (1 <= float(timeout) <= 3600)
        ):
            errors.append(f"{origin}: 'timeout_s' must be a finite number in [1, 3600]")
    if producer == "synthetic-vector":
        provenance = spec.get("provenance", "synthetic-unit-vector")
        if not isinstance(provenance, str) or not provenance.startswith("synthetic"):
            errors.append(
                f"{origin}: synthetic producer provenance must start with 'synthetic'"
            )
        if "evidence" in spec and not isinstance(spec["evidence"], str):
            errors.append(f"{origin}: 'evidence' must be a string")
        vector = spec.get("vector")
        summary = spec.get("summary")
        if not isinstance(vector, list) or not vector:
            errors.append(f"{origin}: 'vector' must be a non-empty list of records")
        else:
            for pos, record in enumerate(vector):
                if not isinstance(record, dict):
                    errors.append(f"{origin}: vector[{pos}] must be an object")
                elif record.get("type") in ("header", "summary"):
                    errors.append(
                        f"{origin}: vector[{pos}] must not be a header/summary record"
                    )
        if not isinstance(summary, dict) or summary.get("type") != "summary":
            errors.append(f"{origin}: 'summary' must be a summary record object")
        # Full structural check happens once the header is synthesised in
        # execute_replay; the checks above guard spec shape.
    elif producer == "dg-runtime":
        script_lines = spec.get("script_lines")
        if not isinstance(script_lines, list) or not script_lines:
            errors.append(f"{origin}: 'script_lines' must be a non-empty list of strings")
        elif not all(isinstance(line, str) for line in script_lines):
            errors.append(f"{origin}: 'script_lines' entries must be strings")
        extra = spec.get("extra_args", [])
        if not isinstance(extra, list) or not all(isinstance(arg, str) for arg in extra):
            errors.append(f"{origin}: 'extra_args' must be a list of strings")
        else:
            for arg in extra:
                if not _HOST_EXTRA_FLAG_RE.match(arg):
                    errors.append(f"{origin}: unsupported host extra arg {arg!r}")
        for field in ("width", "height"):
            if field in spec:
                value = spec[field]
                if not _is_int(value) or not (1 <= value <= 16384):
                    errors.append(f"{origin}: '{field}' must be an integer in [1, 16384]")
    elif producer == "command":
        argv = spec.get("argv")
        if not isinstance(argv, list) or not argv or not all(
            isinstance(item, str) and item for item in argv
        ):
            errors.append(f"{origin}: 'argv' must be a non-empty list of strings")
    return errors


def load_replay_spec(path: Path) -> Dict[str, Any]:
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RunnerError(f"{path}: cannot read replay spec: {exc}") from exc
    try:
        spec = __import__("json").loads(raw)
    except Exception as exc:  # noqa: BLE001
        raise RunnerError(f"{path}: invalid replay JSON: {exc}") from exc
    errors = validate_replay_spec(spec, str(path))
    if errors:
        raise RunnerError("; ".join(errors))
    return spec


def _header(
    spec: Dict[str, Any],
    *,
    source: str,
    provenance: str,
    screens: Sequence[str],
    capture_tool: str,
    evidence: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    header: Dict[str, Any] = {
        "type": "header",
        "schema": schema.TRACE_SCHEMA,
        "scenario": spec["scenario"],
        "source": source,
        "provenance": provenance,
        "screens": list(screens),
        "tick_rate": spec["tick_rate"],
        "session": spec.get("session", spec["id"]),
        "capture_tool": capture_tool,
    }
    if description is not None:
        header["description"] = description
    if evidence:
        header["evidence"] = evidence
    return header


# ---------------------------------------------------------------------------
# synthetic-vector producer
# ---------------------------------------------------------------------------


def _produce_synthetic(spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    header = _header(
        spec,
        source="synthetic",
        provenance=spec.get("provenance", "synthetic-unit-vector"),
        screens=spec["screens"],
        capture_tool="synthetic-vector-producer",
        evidence=spec.get("evidence"),
        description=spec.get("description"),
    )
    vector = copy.deepcopy(spec["vector"])
    summary = copy.deepcopy(spec["summary"])
    # summary tick defaults to the last body tick when omitted by the spec.
    if "tick" not in summary:
        summary["tick"] = vector[-1].get("tick", 0) if vector else 0
    records = [header] + vector + [summary]
    errors = schema.validate_trace(records)
    if errors:
        raise RunnerError(
            "synthetic vector spec produced invalid trace: " + "; ".join(errors[:5])
        )
    return records


# ---------------------------------------------------------------------------
# dg-runtime producer
# ---------------------------------------------------------------------------


def _parse_kv_tokens(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for token in text.split():
        if "=" in token:
            key, value = token.split("=", 1)
            out[key] = value
    return out


def _parse_scalar(token: str) -> Any:
    if token == "":
        return ""
    if re.match(r"^-?[0-9]+$", token):
        try:
            return int(token)
        except ValueError:
            return token
    if re.match(r"^-?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$", token):
        try:
            value = float(token)
        except ValueError:
            return token
        return value if math.isfinite(value) else token
    return token


_RUNTIME_APP_SCREEN = {
    "title": "title",
    "gameplay": "gameplay",
    "pause": "pause",
    "settings": "settings",
}
_RUNTIME_BOOT_SCREENS = {
    "boot_checks": "boot",
    "splash": "boot",
    "loading": "boot",
    "boot_notice": "boot",
    "boot_logo": "boot",
    "language_select": "boot",
    "error": "error",
}


def runtime_screen(state: str) -> str:
    """Map a ``dg_runtime_trace_v1`` top state name to a canonical screen id."""
    if state in _RUNTIME_APP_SCREEN:
        return _RUNTIME_APP_SCREEN[state]
    if state in _RUNTIME_BOOT_SCREENS:
        return _RUNTIME_BOOT_SCREENS[state]
    if state in schema.SCREENS:
        return state
    return "other"


def runtime_trace_to_records(
    trace_text: str,
    *,
    scenario: str,
    tick_rate: int,
    replay_id: str,
    screens_hint: Optional[Sequence[str]] = None,
    description: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Convert ``dg_runtime_trace_v1`` text to ``dg-parity-trace-v1`` records.

    Only facts present in the runtime trace are transcribed:
    ``state`` records for top-state/stack changes, ``input`` records for held
    physical keys, ``score`` records for score changes, ``event`` records for
    title actions / dispatched events / boot flow trace entries, and one
    ``summary`` record carrying the runtime counters.  No cue names, screen
    meanings or expected values are invented.
    """
    if "\r" in trace_text:
        trace_text = trace_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = trace_text.split("\n")
    if not lines or lines[0] != "dg_runtime_trace_v1":
        raise RunnerError("runtime trace does not start with dg_runtime_trace_v1")
    config: Dict[str, str] = {}
    tick_rows: List[Tuple[int, Dict[str, str]]] = []
    boot_rows: List[Tuple[int, int, str, str, str]] = []
    summary_lines: Dict[str, Dict[str, str]] = {}
    for line in lines[1:]:
        if not line:
            continue
        if line.startswith("config "):
            config = _parse_kv_tokens(line[len("config ") :])
        elif line.startswith("tick="):
            tokens = line.split()
            tick_token = tokens[0][len("tick=") :]
            if not tick_token.isdigit():
                raise RunnerError(f"malformed runtime tick line: {line[:80]!r}")
            row = _parse_kv_tokens(" ".join(tokens))
            tick_rows.append((int(tick_token), row))
        elif line.startswith("boot "):
            parts = line[len("boot ") :].split("|", 4)
            if len(parts) >= 4:
                try:
                    seq = int(parts[0])
                    tick = int(parts[1])
                except ValueError as exc:
                    raise RunnerError(f"malformed runtime boot trace line: {line!r}") from exc
                detail = parts[4] if len(parts) == 5 else ""
                boot_rows.append((tick, seq, parts[2], parts[3], detail))
        elif line.startswith("summary"):
            name = line.split(" ", 1)[0]
            rest = line[len(name) :].strip()
            summary_lines[name] = _parse_kv_tokens(rest)
        elif line.startswith("assets "):
            summary_lines["assets"] = _parse_kv_tokens(line[len("assets ") :])
    if not tick_rows:
        raise RunnerError("runtime trace contains no tick lines")

    # (tick, phase_order, record) so records stay non-decreasing by tick.
    stamped: List[Tuple[int, int, Dict[str, Any]]] = []
    screen_used: List[str] = []

    def add(tick: int, order: int, record: Dict[str, Any]) -> None:
        stamped.append((tick, order, record))

    prev_top: Optional[str] = None
    prev_stack: Optional[str] = None
    prev_score: Optional[int] = None
    prev_events = 0
    prev_transitions = 0
    prev_ticks: List[int] = []
    for tick, row in tick_rows:
        prev_ticks.append(tick)
        top = row.get("state", "-")
        stack = row.get("stack", "-")
        input_value = row.get("input", "-")
        score_token = row.get("score", "0")
        try:
            score = int(score_token)
        except ValueError:
            score = None
        if top != prev_top:
            screen = runtime_screen(top)
            if screen not in screen_used:
                screen_used.append(screen)
            state_rec: Dict[str, Any] = {
                "type": "state",
                "tick": tick,
                "screen": screen,
                "phase": "enter",
            }
            if prev_top is not None:
                prev_screen = runtime_screen(prev_top)
                if prev_screen != screen:
                    state_rec["from"] = prev_screen
            if top and top != "-":
                state_rec["raw"] = top
            add(tick, 0, state_rec)
            prev_top = top
        if stack != prev_stack:
            if stack and stack != "-":
                add(
                    tick,
                    1,
                    {
                        "type": "event",
                        "tick": tick,
                        "name": "runtime.stack",
                        "data": {"stack": stack},
                    },
                )
            prev_stack = stack
        if input_value and input_value != "-":
            for key in [part for part in input_value.split("+") if part]:
                if key == "pad":
                    add(
                        tick,
                        2,
                        {
                            "type": "input",
                            "tick": tick,
                            "device": "gamepad",
                            "button": "pad",
                            "state": "hold",
                        },
                    )
                else:
                    add(
                        tick,
                        2,
                        {
                            "type": "input",
                            "tick": tick,
                            "device": "keyboard",
                            "key": key,
                            "state": "hold",
                        },
                    )
        if score is not None and score != prev_score:
            score_rec: Dict[str, Any] = {
                "type": "score",
                "tick": tick,
                "target": "score",
                "value": score,
            }
            if prev_score is not None:
                score_rec["delta"] = score - prev_score
            add(tick, 3, score_rec)
            prev_score = score
        try:
            pushes = int(row.get("pushes", "0"))
        except ValueError:
            pushes = 0
        if pushes > 0:
            add(
                tick,
                4,
                {
                    "type": "event",
                    "tick": tick,
                    "name": "input.dispatched",
                    "data": {"pushes": pushes},
                },
            )
        action = row.get("action", "-")
        if action and action != "-":
            add(
                tick,
                5,
                {
                    "type": "event",
                    "tick": tick,
                    "name": "title.action",
                    "data": {"action": action},
                },
            )
        try:
            events = int(row.get("events", "0"))
            transitions = int(row.get("transitions", "0"))
        except ValueError:
            events, transitions = prev_events, prev_transitions
        if events != prev_events or transitions != prev_transitions:
            add(
                tick,
                6,
                {
                    "type": "event",
                    "tick": tick,
                    "name": "runtime.dispatch",
                    "data": {
                        "events": events,
                        "transitions": transitions,
                    },
                },
            )
            prev_events, prev_transitions = events, transitions

    for tick, seq, action, state_name, detail in boot_rows:
        event: Dict[str, Any] = {
            "type": "event",
            "tick": tick,
            "name": "boot." + re.sub(r"[^A-Za-z0-9_.:/-]", "_", action),
            "data": {"sequence": seq, "state": state_name},
        }
        if detail:
            event["detail"] = detail
        add(tick, 7, event)

    last_tick = prev_ticks[-1]
    final_state = summary_lines.get("summary", {}).get("final_state", "-")
    final_screen = runtime_screen(final_state)
    if final_screen not in screen_used:
        screen_used.append(final_screen)
    quit_flag = summary_lines.get("summary", {}).get("quit", "0")
    summary_rec: Dict[str, Any] = {
        "type": "summary",
        "tick": last_tick,
        "result": "quit" if quit_flag == "1" else "ok",
        "final_screen": final_screen,
        "counters": {},
    }
    counters: Dict[str, Any] = {}
    for key, value in config.items():
        counters["config_" + key] = _parse_scalar(value)
    for line_name, fields in summary_lines.items():
        if line_name == "summary":
            prefix = ""
        elif line_name.startswith("summary_"):
            prefix = line_name[len("summary_") :] + "_"
        elif line_name == "assets":
            prefix = "assets_"
        else:
            prefix = line_name + "_"
        for key, value in fields.items():
            counters[prefix + key] = _parse_scalar(value)
    summary_rec["counters"] = counters
    # Order records by tick (stable within a tick), summary last.
    ordered = sorted(
        zip(stamped, range(len(stamped))),
        key=lambda item: (item[0][0], item[0][1], item[1]),
    )
    body = [item[0][2] for item in ordered]
    if body and int(body[-1]["tick"]) > last_tick:
        last_tick = int(body[-1]["tick"])
    summary_rec["tick"] = last_tick
    screens = [s for s in schema.SCREENS if s in screen_used]
    if not screens:
        screens = list(screens_hint or ["other"])
    header = _header(
        {
            "scenario": scenario,
            "tick_rate": tick_rate,
            "screens": screens,
            "id": replay_id,
        },
        source="port",
        provenance="dg_runtime host trace (dg_runtime_trace_v1)",
        screens=screens,
        capture_tool="dg_runtime",
        description=description,
    )
    records = [header] + body + [summary_rec]
    errors = schema.validate_trace(records)
    if errors:
        raise RunnerError(
            "runtime trace conversion produced invalid JSONL: " + "; ".join(errors[:5])
        )
    return records


def resolve_host_binary(
    explicit: Optional[str], repo_root: Path
) -> Optional[Path]:
    if explicit:
        candidate = Path(explicit)
        if not candidate.is_absolute():
            candidate = (Path.cwd() / candidate).resolve()
        if candidate.is_file():
            return candidate
        return None
    for rel in _HOST_BINARY_CANDIDATES:
        candidate = Path(repo_root) / rel
        if candidate.is_file():
            return candidate.resolve()
    found = shutil.which("dg_runtime")
    if found:
        return Path(found)
    return None


def _write_runtime_script(path: Path, script_lines: Sequence[str], ticks: int) -> None:
    text = "\n".join(script_lines) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _produce_dg_runtime(
    spec: Dict[str, Any],
    *,
    host_binary: Optional[Path],
    repo_root: Path,
    work_dir: Path,
    timeout_s: float,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    if host_binary is None or not Path(host_binary).is_file():
        raise RunnerError(
            "dg_runtime host binary not found; pass --host-binary or build the host target"
        )
    script_path = work_dir / "input.script"
    trace_path = work_dir / "runtime.trace"
    _write_runtime_script(script_path, spec["script_lines"], spec["ticks"])
    width = int(spec.get("width", 160))
    height = int(spec.get("height", 90))
    dt = 1.0 / float(spec["tick_rate"])
    cmd = [
        str(host_binary),
        "--ticks",
        str(spec["ticks"]),
        "--fixed-dt",
        repr(dt),
        "--script",
        str(script_path),
        "--trace",
        str(trace_path),
        "--no-telemetry",
        "--data-root",
        str(repo_root),
        "--width",
        str(width),
        "--height",
        str(height),
    ]
    cmd.extend(spec.get("extra_args", []))
    env = os.environ.copy()
    env["DG_PARITY"] = "1"
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except OSError as exc:
        raise RunnerError(f"failed to execute dg_runtime: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RunnerError(f"dg_runtime timed out after {timeout_s}s") from exc
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-5:]
        raise RunnerError(
            f"dg_runtime exited {proc.returncode}: " + " | ".join(tail)
        )
    if not trace_path.is_file():
        raise RunnerError("dg_runtime did not write the requested trace file")
    trace_text = trace_path.read_text(encoding="utf-8")
    records = runtime_trace_to_records(
        trace_text,
        scenario=spec["scenario"],
        tick_rate=spec["tick_rate"],
        replay_id=spec["id"],
        screens_hint=spec.get("screens"),
        description=spec.get("description"),
    )
    return records, {
        "producer": "dg-runtime",
        "command": cmd,
        "host_binary": str(host_binary),
    }


def _produce_command(
    spec: Dict[str, Any],
    *,
    replay_path: Path,
    repo_root: Path,
    work_dir: Path,
    timeout_s: float,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    out_path = work_dir / "producer.jsonl"
    argv: List[str] = []
    has_out = False
    for item in spec["argv"]:
        replaced = (
            item.replace("{replay}", str(replay_path))
            .replace("{out}", str(out_path))
            .replace("{repo}", str(repo_root))
        )
        if "{out}" in item:
            has_out = True
        argv.append(replaced)
    env = os.environ.copy()
    env["DG_PARITY"] = "1"
    try:
        proc = subprocess.run(
            argv,
            cwd=str(repo_root),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except OSError as exc:
        raise RunnerError(f"failed to execute producer command: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RunnerError(f"producer command timed out after {timeout_s}s") from exc
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-5:]
        raise RunnerError(
            f"producer command exited {proc.returncode}: " + " | ".join(tail)
        )
    if has_out:
        if not out_path.is_file():
            raise RunnerError("producer command did not write the {out} trace file")
        text = out_path.read_text(encoding="utf-8")
    else:
        text = proc.stdout
    try:
        records = schema.parse_trace_text(text, origin="<producer>")
    except schema.TraceError as exc:
        raise RunnerError(str(exc)) from exc
    return records, {"producer": "command", "command": argv}


def execute_replay(
    replay_path: Path,
    *,
    host_binary: Optional[str] = None,
    repo_root: Optional[Path] = None,
    work_dir: Optional[Path] = None,
    keep_work_dir: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Execute a replay spec and return ``(records, meta)``.

    ``meta`` contains deterministic producer metadata (producer name, replay
    path/spec id) - subprocess timing and host paths are deliberately excluded
    so reports stay reproducible.
    """
    replay_path = Path(replay_path).resolve()
    spec = load_replay_spec(replay_path)
    root = Path(repo_root).resolve() if repo_root else Path(__file__).resolve().parents[2]
    timeout_s = float(spec.get("timeout_s", 120.0))
    producer = spec["producer"]
    temp_ctx: Optional[tempfile.TemporaryDirectory] = None
    if producer == "synthetic-vector":
        records = _produce_synthetic(spec)
        meta = {
            "replay": replay_path.name,
            "id": spec["id"],
            "producer": producer,
        }
        return records, meta
    if work_dir is None:
        temp_ctx = tempfile.TemporaryDirectory(prefix="dg-parity-")
        work = Path(temp_ctx.name)
    else:
        work = Path(work_dir)
        work.mkdir(parents=True, exist_ok=True)
    try:
        if producer == "dg-runtime":
            binary = resolve_host_binary(host_binary, root)
            records, extra = _produce_dg_runtime(
                spec,
                host_binary=binary,
                repo_root=root,
                work_dir=work,
                timeout_s=timeout_s,
            )
        else:
            records, extra = _produce_command(
                spec,
                replay_path=replay_path,
                repo_root=root,
                work_dir=work,
                timeout_s=timeout_s,
            )
        meta = {
            "replay": replay_path.name,
            "id": spec["id"],
            "producer": producer,
        }
        return records, meta
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()
        elif not keep_work_dir:
            pass
