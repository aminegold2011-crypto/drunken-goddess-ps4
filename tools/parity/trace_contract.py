#!/usr/bin/env python3
"""Contract definitions and validator for dg-parity-trace-v1 JSONL traces.

Pure standard library, deterministic. The same schema is documented in
docs/parity/trace_schema.md and mirrored by
schemas/parity/dg-parity-trace-v1.schema.json.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_ID = "dg-parity-trace-v1"
TRACE_VERSION = 1

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
HEX16_RE = re.compile(r"^[0-9a-f]{16}$")
UINT_RE = re.compile(r"^(0|[1-9][0-9]*)$")
SCENARIO_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
U64_MAX = (1 << 64) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1

RECORD_TYPES = (
    "header",
    "input",
    "state_transition",
    "screen",
    "score",
    "audio_cue",
    "video_cue",
    "save_event",
    "rng",
    "summary",
)

LOGICAL_ACTIONS = (
    "Up",
    "Down",
    "Left",
    "Right",
    "Confirm",
    "Cancel",
    "Menu",
    "TabLeft",
    "TabRight",
    "CameraStick",
    "MoveStick",
)

ACTION_SETS = ("GameControls", "SearchControls")
INPUT_SOURCES = ("none", "keyboard", "gamepad", "keyboard+gamepad")
PAD_BUTTON_IDS = (
    "cross",
    "circle",
    "square",
    "triangle",
    "dpad_up",
    "dpad_down",
    "dpad_right",
    "dpad_left",
    "l1",
    "r1",
    "options",
    "back",
    "l3",
    "r3",
    "guide",
)
TRANSITION_KINDS = ("push", "pop", "replace", "clear")
VIDEO_ACTIONS = ("play", "complete", "stop")

HEADER_KEYS = {
    "schema", "seq", "tick", "type", "backend", "fixed_dt", "height",
    "input_script_frames", "input_script_sha256", "producer", "scenario",
    "seed", "source", "synthetic", "ticks_requested", "width",
}
INPUT_KEYS = {
    "schema", "seq", "tick", "type", "action_set", "camera_stick", "connected",
    "frame_index", "held", "just_pressed", "just_released", "keys",
    "left_stick", "move_stick", "pad_buttons", "repeated", "right_stick",
    "source", "triggers",
}
TRANSITION_KEYS = {
    "schema", "seq", "tick", "type", "depth_after", "depth_before", "kind",
    "rejected", "replaced", "stack", "state", "top",
}
SCREEN_KEYS = {"schema", "seq", "tick", "type", "screen", "stack", "top"}
SCORE_KEYS = {"schema", "seq", "tick", "type", "delta", "value"}
AUDIO_CUE_KEYS = {"schema", "seq", "tick", "type", "channel", "cue"}
VIDEO_CUE_KEYS = {
    "schema", "seq", "tick", "type", "action", "boot_seq", "detail", "state",
    "uri", "variant",
}
SAVE_EVENT_KEYS = {
    "schema", "seq", "tick", "type", "boot_seq", "detail", "save_writes",
    "scope", "slot", "state",
}
RNG_KEYS = {"schema", "seq", "tick", "type", "draw", "stream", "value"}
SUMMARY_KEYS = {
    "schema", "seq", "tick", "type", "audio", "boot", "counts",
    "entered_gameplay", "final_stack", "final_state", "hashes",
    "last_title_action", "last_ui_event", "opened_pause", "opened_settings",
    "quit", "record_counts", "records_total", "render", "rng_draws", "save",
    "score", "ticks_requested", "ticks_run", "video",
}
SUMMARY_NESTED_KEYS = {
    "audio": {
        "blocks", "frames", "nonzero_blocks", "one_shots", "peak",
        "voices_finished", "voices_started",
    },
    "boot": {
        "active_language", "error_code", "error_detail", "flow_persisted",
        "phase", "save_writes", "title_reached", "trace_entries", "trace_hash",
    },
    "counts": {
        "cancels", "confirms", "gameplay_ticks", "pause_opens",
        "settings_opens", "title_actions",
    },
    "hashes": {"boot_trace_hash", "framebuffer_sha256", "trace_text_sha256"},
    "render": {
        "backend", "draw_calls", "framebuffer_height", "framebuffer_sha256",
        "framebuffer_width", "frames", "height", "scene_frames", "triangles",
        "width",
    },
    "save": {"kind", "last_detail", "loads", "saves"},
    "video": {
        "manifest_checked", "manifest_ok", "manifest_sha256", "videos",
    },
}


class TraceValidationError(ValueError):
    """Raised when a JSONL trace violates the dg-parity-trace-v1 contract."""

    def __init__(self, message: str, line_no: Optional[int] = None):
        self.line_no = line_no
        prefix = f"line {line_no}: " if line_no is not None else ""
        super().__init__(prefix + message)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _expect(condition: bool, line_no: int, message: str) -> None:
    if not condition:
        raise TraceValidationError(message, line_no)


def _expect_keys(obj: Any, expected: Iterable[str], line_no: int, label: str,
                 *, optional: Iterable[str] = ()) -> None:
    required_set = set(expected)
    allowed_set = required_set | set(optional)
    actual = set(obj.keys())
    missing = sorted(required_set - actual)
    extra = sorted(actual - allowed_set)
    _expect(
        not missing and not extra,
        line_no,
        f"{label} fields mismatch: missing={missing} extra={extra}",
    )


def _check_sorted_keys(value: Any, line_no: int, path: str = "$") -> None:
    if isinstance(value, dict):
        keys = list(value.keys())
        _expect(keys == sorted(keys), line_no, f"object keys not sorted at {path}")
        for key, item in value.items():
            _check_sorted_keys(item, line_no, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_sorted_keys(item, line_no, f"{path}[{index}]")


def _expect_str(value: Any, line_no: int, field: str, *, allow_empty: bool = False) -> str:
    _expect(isinstance(value, str), line_no, f"{field} must be a string")
    if not allow_empty:
        _expect(bool(value), line_no, f"{field} must not be empty")
    return value


def _expect_uint(value: Any, line_no: int, field: str, *, minimum: int = 0,
                 maximum: int = U64_MAX) -> int:
    _expect(_is_int(value), line_no, f"{field} must be an integer")
    _expect(minimum <= value <= maximum, line_no,
            f"{field} must be in {minimum}..{maximum} (got {value})")
    return value


def _expect_bool(value: Any, line_no: int, field: str) -> bool:
    _expect(isinstance(value, bool), line_no, f"{field} must be a boolean")
    return value


def _expect_str_list(value: Any, line_no: int, field: str,
                     allowed: Optional[Sequence[str]] = None) -> List[str]:
    _expect(isinstance(value, list), line_no, f"{field} must be an array")
    for index, item in enumerate(value):
        _expect(isinstance(item, str) and bool(item), line_no,
                f"{field}[{index}] must be a non-empty string")
        if allowed is not None:
            _expect(item in allowed, line_no,
                    f"{field}[{index}]={item!r} is not in {sorted(allowed)}")
    return value


def _expect_number_list(value: Any, line_no: int, field: str, length: int,
                        *, minimum: Optional[float] = None,
                        maximum: Optional[float] = None) -> List[float]:
    _expect(isinstance(value, list) and len(value) == length, line_no,
            f"{field} must be an array of {length} numbers")
    for index, item in enumerate(value):
        _expect(_is_number(item), line_no, f"{field}[{index}] must be a number")
        if minimum is not None:
            _expect(item >= minimum, line_no, f"{field}[{index}] must be >= {minimum}")
        if maximum is not None:
            _expect(item <= maximum, line_no, f"{field}[{index}] must be <= {maximum}")
    return value


def _validate_header(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, HEADER_KEYS, line_no, "header")
    _expect(record["seq"] == 0, line_no, "header seq must be 0")
    _expect(record["tick"] == 0, line_no, "header tick must be 0")
    _expect_str(record["producer"], line_no, "producer")
    scenario = _expect_str(record["scenario"], line_no, "scenario")
    _expect(SCENARIO_RE.match(scenario) is not None, line_no,
            "scenario must match [A-Za-z0-9._-]{1,64}")
    _expect_str(record["backend"], line_no, "backend")
    _expect_bool(record["synthetic"], line_no, "synthetic")
    _expect(record["source"] in ("host", "original", "synthetic"), line_no,
            "source must be host, original or synthetic")
    if record["source"] == "host":
        _expect(record["synthetic"] is True, line_no,
                "source=host traces must be synthetic=true until the host runtime is parity-qualified")
    if record["source"] == "original":
        _expect(record["synthetic"] is False, line_no,
                "source=original traces must be synthetic=false")
    if record["source"] == "synthetic":
        _expect(record["synthetic"] is True, line_no,
                "source=synthetic traces must be synthetic=true")
    _expect(_is_number(record["fixed_dt"]), line_no, "fixed_dt must be a number")
    _expect(0.0 < float(record["fixed_dt"]) <= 1.0, line_no,
            "fixed_dt must be in (0, 1]")
    _expect_uint(record["ticks_requested"], line_no, "ticks_requested", minimum=1)
    _expect_uint(record["width"], line_no, "width", minimum=1, maximum=16384)
    _expect_uint(record["height"], line_no, "height", minimum=1, maximum=16384)
    _expect_uint(record["seed"], line_no, "seed")
    _expect_uint(record["input_script_frames"], line_no, "input_script_frames")
    script_hash = _expect_str(record["input_script_sha256"], line_no,
                              "input_script_sha256")
    _expect(script_hash == "-" or HEX64_RE.match(script_hash) is not None, line_no,
            "input_script_sha256 must be '-' or 64 lowercase hex chars")


def _validate_input(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, INPUT_KEYS, line_no, "input")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "input tick must be >= 1")
    _expect(record["action_set"] in ACTION_SETS, line_no,
            f"action_set must be one of {ACTION_SETS}")
    _expect(record["source"] in INPUT_SOURCES, line_no,
            f"input source must be one of {INPUT_SOURCES}")
    _expect_bool(record["connected"], line_no, "connected")
    _expect_uint(record["frame_index"], line_no, "frame_index", minimum=1)
    keys = _expect_str_list(record["keys"], line_no, "keys")
    _expect(len(keys) == len(set(keys)), line_no, "keys must not contain duplicates")
    pad_buttons = _expect_str_list(record["pad_buttons"], line_no, "pad_buttons",
                                   PAD_BUTTON_IDS)
    _expect(len(pad_buttons) == len(set(pad_buttons)), line_no,
            "pad_buttons must not contain duplicates")
    _expect_number_list(record["left_stick"], line_no, "left_stick", 2,
                        minimum=-1.0, maximum=1.0)
    _expect_number_list(record["right_stick"], line_no, "right_stick", 2,
                        minimum=-1.0, maximum=1.0)
    _expect_number_list(record["triggers"], line_no, "triggers", 2,
                        minimum=0.0, maximum=1.0)
    _expect_number_list(record["camera_stick"], line_no, "camera_stick", 3)
    _expect_number_list(record["move_stick"], line_no, "move_stick", 3)
    held = _expect_str_list(record["held"], line_no, "held", LOGICAL_ACTIONS)
    pressed = _expect_str_list(record["just_pressed"], line_no, "just_pressed",
                               LOGICAL_ACTIONS)
    released = _expect_str_list(record["just_released"], line_no, "just_released",
                                LOGICAL_ACTIONS)
    repeated = _expect_str_list(record["repeated"], line_no, "repeated",
                                LOGICAL_ACTIONS)
    for name, items in (("held", held), ("just_pressed", pressed),
                        ("just_released", released), ("repeated", repeated)):
        _expect(len(items) == len(set(items)), line_no,
                f"{name} must not contain duplicates")
    _expect(set(pressed) <= set(held), line_no, "just_pressed must be a subset of held")
    _expect(not (set(released) & set(held)), line_no,
            "just_released must be disjoint from held")
    _expect(set(repeated) <= set(held), line_no, "repeated must be a subset of held")


def _validate_stack(record: Dict[str, Any], line_no: int, field: str = "stack") -> None:
    stack = _expect_str_list(record[field], line_no, field)
    top = record.get("top")
    if top is not None:
        _expect_str(top, line_no, "top")
        expected_top = stack[-1] if stack else "-"
        _expect(top == expected_top, line_no,
                f"top {top!r} does not match stack[-1] ({expected_top!r})")


def _validate_transition(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, TRANSITION_KEYS, line_no, "state_transition")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "state_transition tick must be >= 1")
    _expect(record["kind"] in TRANSITION_KINDS, line_no,
            f"kind must be one of {TRANSITION_KINDS}")
    _expect_bool(record["rejected"], line_no, "rejected")
    before = _expect_uint(record["depth_before"], line_no, "depth_before")
    after = _expect_uint(record["depth_after"], line_no, "depth_after")
    _expect_str(record["state"], line_no, "state")
    _expect_str(record["replaced"], line_no, "replaced")
    _validate_stack(record, line_no)
    stack_len = len(record["stack"])
    _expect(after == stack_len, line_no,
            f"depth_after={after} does not match stack length {stack_len}")
    if not record["rejected"]:
        _expect(record["state"] != "-", line_no,
                "accepted transition must name a subject state")
    if record["rejected"]:
        _expect(before == after, line_no,
                "rejected transition must keep depth_before == depth_after")


def _validate_screen(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, SCREEN_KEYS, line_no, "screen")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "screen tick must be >= 1")
    _expect_str(record["screen"], line_no, "screen")
    _validate_stack(record, line_no)
    _expect(bool(record["stack"]), line_no, "screen stack must not be empty")
    _expect(record["screen"] == record["top"], line_no,
            "screen must equal top")


def _validate_score(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, SCORE_KEYS, line_no, "score")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "score tick must be >= 1")
    _expect(_is_int(record["delta"]), line_no, "score delta must be an integer")
    _expect(record["delta"] != 0, line_no, "score delta must be non-zero")
    _expect(_is_int(record["value"]) and record["value"] >= 0, line_no,
            "score value must be a non-negative integer")


def _validate_audio_cue(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, AUDIO_CUE_KEYS, line_no, "audio_cue")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "audio_cue tick must be >= 1")
    _expect_str(record["cue"], line_no, "cue")
    _expect_str(record["channel"], line_no, "channel")


def _validate_video_cue(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, VIDEO_CUE_KEYS, line_no, "video_cue")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "video_cue tick must be >= 1")
    _expect(record["action"] in VIDEO_ACTIONS, line_no,
            f"video_cue action must be one of {VIDEO_ACTIONS}")
    _expect_uint(record["boot_seq"], line_no, "boot_seq", minimum=1)
    _expect_str(record["detail"], line_no, "detail", allow_empty=True)
    _expect_str(record["state"], line_no, "state")
    uri = _expect_str(record["uri"], line_no, "uri", allow_empty=True)
    _expect_str(record["variant"], line_no, "variant", allow_empty=True)
    if record["action"] == "play":
        _expect(bool(uri), line_no, "video_cue play requires a non-empty uri")


def _validate_save_event(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, SAVE_EVENT_KEYS, line_no, "save_event")
    _expect(_is_int(record["tick"]) and record["tick"] >= 1, line_no,
            "save_event tick must be >= 1")
    _expect_uint(record["boot_seq"], line_no, "boot_seq", minimum=1)
    _expect_str(record["scope"], line_no, "scope")
    _expect_str(record["slot"], line_no, "slot")
    _expect_str(record["state"], line_no, "state")
    _expect_str(record["detail"], line_no, "detail", allow_empty=True)
    _expect_uint(record["save_writes"], line_no, "save_writes", minimum=1)


def _validate_rng(record: Dict[str, Any], line_no: int) -> None:
    _expect_keys(record, RNG_KEYS, line_no, "rng", optional=("bound", "result"))
    _expect(_is_int(record["tick"]) and record["tick"] >= 0, line_no,
            "rng tick must be >= 0")
    _expect_uint(record["draw"], line_no, "draw", minimum=1)
    _expect_str(record["stream"], line_no, "stream")
    value = _expect_str(record["value"], line_no, "value")
    _expect(UINT_RE.match(value) is not None, line_no,
            "rng value must be a decimal uint64 string")
    _expect(int(value) <= U64_MAX, line_no, "rng value exceeds uint64")
    has_bound = "bound" in record
    has_result = "result" in record
    _expect(has_bound == has_result, line_no,
            "rng bound and result must be present together")
    if has_bound:
        bound = _expect_uint(record["bound"], line_no, "bound", minimum=1)
        _expect(_is_int(record["result"]), line_no,
                "rng result must be an integer")
        result = record["result"]
        _expect(0 <= result < bound, line_no,
                f"rng result {result} must be in 0..{bound - 1}")


def _validate_summary(record: Dict[str, Any], line_no: int, *,
                      header: Dict[str, Any], records: Sequence[Dict[str, Any]],
                      summary_index: int) -> None:
    _expect_keys(record, SUMMARY_KEYS, line_no, "summary")
    for group, keys in SUMMARY_NESTED_KEYS.items():
        _expect(isinstance(record[group], dict), line_no, f"{group} must be an object")
        _expect_keys(record[group], keys, line_no, group)

    ticks_run = _expect_uint(record["ticks_run"], line_no, "ticks_run", minimum=1)
    ticks_requested = _expect_uint(record["ticks_requested"], line_no,
                                   "ticks_requested", minimum=1)
    _expect(ticks_requested == header["ticks_requested"], line_no,
            "summary ticks_requested must match header")
    _expect(ticks_run <= ticks_requested, line_no,
            "summary ticks_run must be <= ticks_requested")
    _expect(_is_int(record["tick"]) and record["tick"] == ticks_run, line_no,
            "summary tick must equal ticks_run")
    _expect(_is_int(record["seq"]) and record["seq"] == summary_index, line_no,
            "summary seq must equal its zero-based line index")

    _expect_bool(record["quit"], line_no, "quit")
    _expect_str(record["final_state"], line_no, "final_state")
    _expect_str(record["final_stack"], line_no, "final_stack")
    _expect(_is_int(record["score"]) and record["score"] >= 0, line_no,
            "score must be a non-negative integer")
    _expect_bool(record["entered_gameplay"], line_no, "entered_gameplay")
    _expect_bool(record["opened_pause"], line_no, "opened_pause")
    _expect_bool(record["opened_settings"], line_no, "opened_settings")
    _expect_str(record["last_title_action"], line_no, "last_title_action")
    _expect_str(record["last_ui_event"], line_no, "last_ui_event")

    for name, value in record["counts"].items():
        _expect_uint(value, line_no, f"counts.{name}")
    audio = record["audio"]
    for name in ("blocks", "frames", "nonzero_blocks", "one_shots",
                 "voices_finished", "voices_started"):
        _expect_uint(audio[name], line_no, f"audio.{name}")
    _expect(_is_number(audio["peak"]) and audio["peak"] >= 0.0, line_no,
            "audio.peak must be a non-negative number")
    _expect(audio["nonzero_blocks"] <= audio["blocks"], line_no,
            "audio.nonzero_blocks must be <= audio.blocks")

    boot = record["boot"]
    _expect_str(boot["active_language"], line_no, "boot.active_language",
                allow_empty=True)
    _expect_str(boot["error_code"], line_no, "boot.error_code")
    _expect_str(boot["error_detail"], line_no, "boot.error_detail", allow_empty=True)
    _expect_bool(boot["flow_persisted"], line_no, "boot.flow_persisted")
    _expect_str(boot["phase"], line_no, "boot.phase")
    _expect_uint(boot["save_writes"], line_no, "boot.save_writes")
    _expect_bool(boot["title_reached"], line_no, "boot.title_reached")
    _expect_uint(boot["trace_entries"], line_no, "boot.trace_entries")
    _expect(HEX16_RE.match(_expect_str(boot["trace_hash"], line_no,
                                      "boot.trace_hash")) is not None, line_no,
            "boot.trace_hash must be 16 lowercase hex chars")

    hashes = record["hashes"]
    _expect(HEX16_RE.match(hashes["boot_trace_hash"]) is not None, line_no,
            "hashes.boot_trace_hash must be 16 lowercase hex chars")
    _expect(hashes["boot_trace_hash"] == boot["trace_hash"], line_no,
            "hashes.boot_trace_hash must equal boot.trace_hash")
    _expect(HEX64_RE.match(hashes["trace_text_sha256"]) is not None, line_no,
            "hashes.trace_text_sha256 must be 64 lowercase hex chars")
    fb_hash = _expect_str(hashes["framebuffer_sha256"], line_no,
                          "hashes.framebuffer_sha256")
    _expect(fb_hash == "-" or HEX64_RE.match(fb_hash) is not None, line_no,
            "hashes.framebuffer_sha256 must be '-' or 64 lowercase hex chars")

    render = record["render"]
    _expect_str(render["backend"], line_no, "render.backend")
    _expect_uint(render["width"], line_no, "render.width", minimum=1)
    _expect_uint(render["height"], line_no, "render.height", minimum=1)
    for name in ("frames", "draw_calls", "triangles", "scene_frames",
                 "framebuffer_width", "framebuffer_height"):
        _expect_uint(render[name], line_no, f"render.{name}")
    _expect(render["framebuffer_sha256"] == fb_hash, line_no,
            "render.framebuffer_sha256 must equal hashes.framebuffer_sha256")

    save = record["save"]
    _expect(save["kind"] in ("memory", "disk"), line_no,
            "save.kind must be memory or disk")
    _expect_str(save["last_detail"], line_no, "save.last_detail", allow_empty=True)
    _expect_uint(save["loads"], line_no, "save.loads")
    _expect_uint(save["saves"], line_no, "save.saves")

    video = record["video"]
    _expect_bool(video["manifest_checked"], line_no, "video.manifest_checked")
    _expect_bool(video["manifest_ok"], line_no, "video.manifest_ok")
    _expect_uint(video["videos"], line_no, "video.videos")
    manifest_hash = _expect_str(video["manifest_sha256"], line_no,
                                "video.manifest_sha256", allow_empty=True)
    _expect(manifest_hash == "" or HEX64_RE.match(manifest_hash) is not None,
            line_no, "video.manifest_sha256 must be empty or 64 lowercase hex chars")

    # Record accounting.
    actual_counts: Dict[str, int] = {name: 0 for name in RECORD_TYPES}
    for item in records[:summary_index]:
        actual_counts[item["type"]] += 1
    actual_counts["summary"] += 1
    record_counts = record["record_counts"]
    _expect(isinstance(record_counts, dict), line_no, "record_counts must be an object")
    for key, value in record_counts.items():
        _expect(key in RECORD_TYPES, line_no, f"record_counts unknown type {key!r}")
        _expect_uint(value, line_no, f"record_counts.{key}", minimum=1)
    expected_nonzero = {key: value for key, value in actual_counts.items() if value > 0}
    _expect(record_counts == expected_nonzero, line_no,
            f"record_counts {record_counts} does not match actual {expected_nonzero}")
    total = _expect_uint(record["records_total"], line_no, "records_total", minimum=1)
    _expect(total == len(records), line_no,
            f"records_total={total} does not match line count {len(records)}")
    rng_draws = _expect_uint(record["rng_draws"], line_no, "rng_draws")
    _expect(rng_draws == actual_counts["rng"], line_no,
            f"rng_draws={rng_draws} does not match rng record count {actual_counts['rng']}")


def validate_trace_text(text: str) -> Dict[str, Any]:
    """Validate a dg-parity-trace-v1 JSONL document.

    Returns a small info dict on success; raises TraceValidationError with the
    1-based line number on the first violation.
    """
    if not isinstance(text, str):
        raise TraceValidationError("trace text must be a str")
    if not text:
        raise TraceValidationError("trace is empty")
    if "\r" in text:
        raise TraceValidationError("trace must use LF line endings (found CR)")
    if not text.endswith("\n"):
        raise TraceValidationError("trace must end with a single LF newline")
    if text.endswith("\n\n"):
        raise TraceValidationError("trace must not contain blank lines")

    raw_lines = text[:-1].split("\n")
    records: List[Dict[str, Any]] = []
    for index, raw in enumerate(raw_lines):
        line_no = index + 1
        if not raw.strip():
            raise TraceValidationError("blank line in JSONL trace", line_no)
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TraceValidationError(f"invalid JSON: {exc}", line_no) from exc
        _expect(isinstance(obj, dict), line_no, "record must be a JSON object")
        _check_sorted_keys(obj, line_no)
        _expect(obj.get("schema") == SCHEMA_ID, line_no,
                f"schema must be {SCHEMA_ID!r} (got {obj.get('schema')!r})")
        _expect(_is_int(obj.get("seq")), line_no, "seq must be an integer")
        _expect(obj["seq"] == index, line_no,
                f"seq must be contiguous from 0 (expected {index}, got {obj['seq']})")
        _expect(_is_int(obj.get("tick")), line_no, "tick must be an integer")
        _expect(obj.get("type") in RECORD_TYPES, line_no,
                f"unknown record type {obj.get('type')!r}")
        records.append(obj)

    header = records[0]
    _expect(header["type"] == "header", 1, "first record must be header")
    _validate_header(header, 1)

    summary_indices = [i for i, r in enumerate(records) if r["type"] == "summary"]
    _expect(len(summary_indices) == 1, len(records),
            f"trace must contain exactly one summary record (found {len(summary_indices)})")
    summary_index = summary_indices[0]
    _expect(summary_index == len(records) - 1, summary_index + 1,
            "summary must be the last record")
    _expect(header["type"] == "header" and
            sum(1 for r in records if r["type"] == "header") == 1,
            1, "trace must contain exactly one header record")

    last_tick = 0
    last_input_tick = 0
    summary = records[summary_index]
    ticks_run = summary.get("ticks_run", 0)
    for index in range(1, summary_index):
        line_no = index + 1
        record = records[index]
        rtype = record["type"]
        _expect(rtype not in ("header", "summary"), line_no,
                f"{rtype} record is not allowed in the body")
        tick = record["tick"]
        if rtype == "rng" and tick == 0:
            _expect(last_input_tick == 0, line_no,
                    "tick-0 rng pre-roll draws must precede tick records")
        else:
            _expect(tick >= 1, line_no, f"{rtype} tick must be >= 1")
            _expect(tick >= last_tick, line_no,
                    f"tick {tick} goes backwards (previous {last_tick})")
            _expect(_is_int(ticks_run) and tick <= ticks_run, line_no,
                    f"tick {tick} exceeds summary ticks_run {ticks_run}")
            last_tick = tick
        if rtype == "input":
            _expect(tick > last_input_tick, line_no,
                    "input ticks must be strictly increasing")
            last_input_tick = tick
            _validate_input(record, line_no)
        elif rtype == "state_transition":
            _validate_transition(record, line_no)
        elif rtype == "screen":
            _validate_screen(record, line_no)
        elif rtype == "score":
            _validate_score(record, line_no)
        elif rtype == "audio_cue":
            _validate_audio_cue(record, line_no)
        elif rtype == "video_cue":
            _validate_video_cue(record, line_no)
        elif rtype == "save_event":
            _validate_save_event(record, line_no)
        elif rtype == "rng":
            _validate_rng(record, line_no)

    _validate_summary(summary, len(records), header=header, records=records,
                      summary_index=summary_index)
    return {
        "schema": SCHEMA_ID,
        "source": header["source"],
        "synthetic": header["synthetic"],
        "scenario": header["scenario"],
        "records": len(records),
        "ticks_run": summary["ticks_run"],
        "ticks_requested": summary["ticks_requested"],
        "record_counts": summary["record_counts"],
        "final_state": summary["final_state"],
    }


def validate_trace_file(path: Path) -> Dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise TraceValidationError(f"trace is not valid UTF-8: {exc}") from exc
    return validate_trace_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: trace_contract.py <trace.jsonl>", file=sys.stderr)
        sys.exit(2)
    try:
        info = validate_trace_file(Path(sys.argv[1]))
    except TraceValidationError as exc:
        print(f"invalid: {exc}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(info, sort_keys=True, separators=(",", ":")))
