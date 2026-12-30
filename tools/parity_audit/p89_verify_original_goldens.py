#!/usr/bin/env python3
"""Independent verification of original-capture golden ingestion (p89 helper).

This tool is deliberately self-contained (Python standard library only) and
does NOT import ``tools.parity``.  It re-derives every claim about the three
``source: "original"`` parity goldens from the raw capture evidence committed
under ``analysis/rev/captures/``:

* canonical ``dg-parity-trace-v1`` JSONL validation (LF-only, compact sorted
  keys, duplicate-key/non-finite rejection, header/summary placement, tick
  monotonicity, screen/phase/screenshot/summary contract);
* independent re-derivation of the golden body (inputs, capture events,
  state transitions, screenshots, summary counters) from the raw
  ``dgps4.capture_trace/1`` traces and capture manifests, then exact
  record-by-record comparison with the committed golden files;
* raw evidence verification: file hashes/bytes, trace record counts, pinned
  shipping executable SHA-256 (plus the local cache executable when present),
  curated screenshot bytes (committed PNGs for p02, base64 PNG payloads for
  p49), PNG IHDR dimensions, curated label -> canonical screen coverage;
* the exact ``run_parity.py add-golden`` commands: applied to a temporary copy
  of the corpus (committed manifest is never modified), the resulting manifest
  must be byte-identical to the expected merged SHA-256, idempotent on rerun,
  validate cleanly, and make ``gate --require-original`` pass while the base
  manifest (no originals) fails that same gate with ``original: 0``.

Usage (from a repository checkout containing the p20/p89 tree)::

    python tools/parity_audit/p89_verify_original_goldens.py --repo . --json-out analysis/parity/p89_agent42_original_goldens_verification.json

Exit codes: 0 = all checks passed, 1 = verification failure, 2 = usage error.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOL_NAME = "p89_verify_original_goldens.py"
TOOL_VERSION = "p89-agent42-independent-verify-v1"

TRACE_SCHEMA = "dg-parity-trace-v1"
CAPTURE_SCHEMA = "dgps4.capture_trace/1"
PINNED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
PINNED_EXE_BYTES = 151393064
TICK_RATE = 1000
SCREEN_ORDER = (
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
SUMMARY_RESULTS = ("ok", "error", "quit", "timeout")
BASE_MANIFEST_SHA256 = (
    "5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637"
)
MERGED_MANIFEST_SHA256 = (
    "accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400"
)
EXPECTED_TOTAL_RECORDS = 446
EXPECTED_ORIGINAL_RECORDS = 178 + 32 + 106
EXPECTED_SYNTHETIC_RECORDS = 130
MANIFEST_REL = "tools/parity/goldens/manifest.json"
IMPORTER_REL = "tools/parity/import_original_capture.py"
RUN_PARITY_REL = "tools/parity/run_parity.py"
EVIDENCE_INDEX_REL = "analysis/parity/p20_original_goldens.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.:/-]{0,63}$")
REL_PATH_RE = re.compile(r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")


class VerifyError(ValueError):
    """Raised when canonical parsing itself cannot proceed."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> Tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def _no_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise VerifyError(f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def _reject_constant(token: str) -> Any:
    raise VerifyError(f"non-finite JSON constant {token!r}")


def parse_canonical_jsonl(raw: bytes) -> List[Dict[str, Any]]:
    """Parse strict canonical LF-only compact-sorted-key JSONL."""
    if b"\r" in raw:
        raise VerifyError("CR byte present (trace must be LF-only)")
    if not raw.endswith(b"\n"):
        raise VerifyError("missing trailing newline")
    if len(raw) <= 1:
        raise VerifyError("empty trace")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VerifyError(f"not valid UTF-8: {exc}") from exc
    if "\r" in text:
        raise VerifyError("CR byte present")
    lines = text[:-1].split("\n")
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(lines, 1):
        if line == "":
            raise VerifyError(f"line {lineno}: blank line")
        try:
            obj = json.loads(
                line,
                object_pairs_hook=_no_duplicate_keys,
                parse_constant=_reject_constant,
            )
        except VerifyError:
            raise
        except json.JSONDecodeError as exc:
            raise VerifyError(f"line {lineno}: invalid JSON: {exc}") from exc
        if not isinstance(obj, dict):
            raise VerifyError(f"line {lineno}: record is not an object")
        canonical = json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
        if canonical != line:
            raise VerifyError(f"line {lineno}: not canonical compact sorted JSON")
        records.append(obj)
    return records


def png_dimensions(data: bytes) -> Tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise VerifyError("not a PNG signature")
    if data[12:16] != b"IHDR":
        raise VerifyError("PNG missing IHDR")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class GoldenSpec:
    entry_id: str
    scenario: str
    kind: str
    subdir: str
    golden_rel: str
    golden_sha256: str
    golden_bytes: int
    golden_records: int
    capture_root_rel: str
    manifest_file: str
    trace_file: str
    curated_field: str
    label_field: str
    label_map: Dict[str, str]
    curated_count: int
    raw_records: int
    raw_inputs: int
    raw_screenshots: int
    summary_result: str
    final_screen: str
    screens: Tuple[str, ...]
    provenance: str
    expected_screens_map: Dict[str, str] = field(default_factory=dict)

    @property
    def golden_path_rel(self) -> str:
        return f"tools/parity/goldens/{self.subdir}/{self.entry_id}.jsonl"


P02_LABEL_MAP: Dict[str, str] = {
    "probe_01": "boot",
    "probe_02": "boot",
    "after_lang_confirm": "boot",
    "after_splash_wait": "boot",
    "after_splash_wait2": "boot",
    "video_05": "title",
    "settings_from_title": "settings",
    "settings_language": "settings",
    "after_newgame_click": "menu",
    "story_a1": "cutscene",
    "after_skip_story": "cutscene",
    "walk_03": "cutscene",
    "event_drink_a": "bar_round",
    "bar_idle_1": "bar_round",
    "bar_viewhand": "bar_round",
    "drink_viewstatus": "bar_round",
    "drink_choose_mid": "bar_round",
    "turn2_viewhand": "bar_round",
    "puke_wait1": "bar_round",
    "after_fade": "result",
    "after_level_ok2": "result",
    "ingame_pause4": "pause",
    "ingame_settings2": "settings",
    "to_title_dlg_b": "pause",
    "title_after_save_b": "title",
    "continue_load2": "load",
    "continue_load3": "bar_round",
    "deception_click_b": "menu",
    "explore_w3": "search",
    "search_talk_d1": "search",
    "search_talk_c4": "search",
    "search_bar_choose5": "search",
}

P49_BOOT_TITLE_MAP: Dict[str, str] = {
    "lang_select": "boot",
    "lang_select_hover": "boot",
    "legal_notice": "boot",
    "splash_alliance": "boot",
    "boot_video_card": "boot",
    "title": "title",
    "settings_general": "settings",
    "settings_sound": "settings",
    "settings_language": "settings",
    "difficulty": "menu",
    "opening_quote": "cutscene",
    "opening_cutscene": "cutscene",
}

P49_LATE_FLOW_MAP: Dict[str, str] = {
    "title_continue_available": "title",
    "bar_explore_round2": "bar_round",
    "talk_dialogue_bottom": "search",
    "talk_prompt_bottoms_up": "search",
    "search_choice_menu": "search",
    "challenge_intro_table": "bar_round",
    "bar_round_turn1_challenge_bonus": "bar_round",
    "bar_round_turn2": "bar_round",
    "glass_pick_turn2": "bar_round",
    "bar_round_turn3": "bar_round",
    "drunken_deception_discard_skill_card": "bar_round",
    "rule_change_cutin_water_chaser": "cutscene",
    "bar_round_turn4_rule_active": "bar_round",
    "glass_pick_turn4_water_chaser": "bar_round",
    "round_end_dialogue": "result",
    "level_result_popup": "result",
    "in_game_pause_menu": "pause",
    "settings_general": "settings",
    "settings_sound": "settings",
    "settings_language": "settings",
    "drunken_deception_deck": "menu",
}

GOLDEN_SPECS: Tuple[GoldenSpec, ...] = (
    GoldenSpec(
        entry_id="p02.full_flow",
        scenario="p02_full_flow",
        kind="p02",
        subdir="originals/p02",
        golden_rel="tools/parity/goldens/originals/p02/p02.full_flow.jsonl",
        golden_sha256=(
            "703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5"
        ),
        golden_bytes=27434,
        golden_records=178,
        capture_root_rel="analysis/rev/captures",
        manifest_file="golden_manifest.json",
        trace_file="trace.jsonl",
        curated_field="curated_screenshots",
        label_field="tag",
        label_map=P02_LABEL_MAP,
        curated_count=32,
        raw_records=1292,
        raw_inputs=122,
        raw_screenshots=162,
        summary_result="quit",
        final_screen="search",
        screens=(
            "boot",
            "title",
            "menu",
            "bar_round",
            "search",
            "result",
            "load",
            "settings",
            "pause",
            "cutscene",
        ),
        provenance="original-p02-capture-transcription-p20-agent1",
    ),
    GoldenSpec(
        entry_id="p49.boot_title",
        scenario="p49_boot_title",
        kind="p49",
        subdir="originals/p49",
        golden_rel="tools/parity/goldens/originals/p49/p49.boot_title.jsonl",
        golden_sha256=(
            "9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23"
        ),
        golden_bytes=6920,
        golden_records=32,
        capture_root_rel="analysis/rev/captures/p49/boot_title",
        manifest_file="manifest.json",
        trace_file="trace.jsonl",
        curated_field="shots",
        label_field="state",
        label_map=P49_BOOT_TITLE_MAP,
        curated_count=13,
        raw_records=216,
        raw_inputs=11,
        raw_screenshots=13,
        summary_result="ok",
        final_screen="cutscene",
        screens=("boot", "title", "menu", "settings", "cutscene"),
        provenance="original-p49-boot-title-capture-transcription-p20-agent1",
    ),
    GoldenSpec(
        entry_id="p49.late_flow",
        scenario="p49_late_flow",
        kind="p49",
        subdir="originals/p49",
        golden_rel="tools/parity/goldens/originals/p49/p49.late_flow.jsonl",
        golden_sha256=(
            "48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745"
        ),
        golden_bytes=17896,
        golden_records=106,
        capture_root_rel="analysis/rev/captures/p49/late_flow",
        manifest_file="manifest.json",
        trace_file="trace.jsonl",
        curated_field="shots",
        label_field="state",
        label_map=P49_LATE_FLOW_MAP,
        curated_count=21,
        raw_records=771,
        raw_inputs=70,
        raw_screenshots=94,
        summary_result="quit",
        final_screen="menu",
        screens=(
            "title",
            "menu",
            "bar_round",
            "search",
            "result",
            "settings",
            "pause",
            "cutscene",
        ),
        provenance="original-p49-late-flow-capture-transcription-p20-agent1",
    ),
)


class Section:
    def __init__(self, name: str) -> None:
        self.name = name
        self.checks: List[Tuple[str, bool, str]] = []

    def check(self, name: str, ok: Any, detail: Any = "") -> bool:
        ok_bool = bool(ok)
        self.checks.append((name, ok_bool, "" if ok_bool else str(detail)))
        return ok_bool

    def summary(self) -> Dict[str, Any]:
        passed = [name for name, ok, _ in self.checks if ok]
        failed = [
            f"{name}: {detail}" if detail else name
            for name, ok, detail in self.checks
            if not ok
        ]
        return {
            "name": self.name,
            "checks": len(self.checks),
            "passed": len(passed),
            "failed": len(failed),
            "failed_details": failed,
            "passed_checks": passed,
        }


class Report:
    def __init__(self) -> None:
        self.sections: List[Section] = []
        self.facts: Dict[str, Any] = {}

    def section(self, name: str) -> Section:
        sec = Section(name)
        self.sections.append(sec)
        return sec

    def failed_details(self) -> List[str]:
        out: List[str] = []
        for sec in self.sections:
            for detail in sec.summary()["failed_details"]:
                out.append(f"[{sec.name}] {detail}")
        return out

    def to_json(self) -> Dict[str, Any]:
        summaries = [sec.summary() for sec in self.sections]
        total = sum(s["checks"] for s in summaries)
        passed = sum(s["passed"] for s in summaries)
        failed = sum(s["failed"] for s in summaries)
        return {
            "schema": "dgps4.p89_original_goldens_verification/1",
            "tool": TOOL_NAME,
            "tool_version": TOOL_VERSION,
            "pass": failed == 0,
            "summary": {
                "sections": len(summaries),
                "checks": total,
                "passed": passed,
                "failed": failed,
            },
            "sections": summaries,
            "facts": self.facts,
        }


def _validate_header(
    sec: Section, header: Dict[str, Any], spec: GoldenSpec
) -> bool:
    ok = True
    ok &= sec.check("header.type", header.get("type") == "header", header.get("type"))
    ok &= sec.check(
        "header.schema", header.get("schema") == TRACE_SCHEMA, header.get("schema")
    )
    ok &= sec.check(
        "header.scenario", header.get("scenario") == spec.scenario, header.get("scenario")
    )
    ok &= sec.check("header.source", header.get("source") == "original", header.get("source"))
    ok &= sec.check(
        "header.provenance", header.get("provenance") == spec.provenance, header.get("provenance")
    )
    ok &= sec.check(
        "header.original_exe_sha256",
        header.get("original_exe_sha256") == PINNED_EXE_SHA256,
        header.get("original_exe_sha256"),
    )
    ok &= sec.check(
        "header.tick_rate", header.get("tick_rate") == TICK_RATE, header.get("tick_rate")
    )
    screens = header.get("screens")
    ok &= sec.check(
        "header.screens.list",
        isinstance(screens, list) and all(isinstance(s, str) for s in screens),
        repr(screens)[:160],
    )
    if isinstance(screens, list):
        ok &= sec.check(
            "header.screens.unique",
            len(screens) == len(set(screens)),
            "duplicate screen id",
        )
        ok &= sec.check(
            "header.screens.known",
            all(s in SCREEN_ORDER for s in screens),
            repr(screens),
        )
        canonical = [s for s in SCREEN_ORDER if s in set(screens)]
        ok &= sec.check("header.screens.canonical_order", screens == canonical, repr(screens))
        ok &= sec.check(
            "header.screens.expected", tuple(screens) == spec.screens, repr(screens)
        )
    for key, limit in (
        ("session", 256),
        ("capture_tool", 256),
        ("capture_session", 256),
        ("description", 2000),
        ("evidence", 4000),
        ("provenance", 512),
    ):
        value = header.get(key)
        ok &= sec.check(
            f"header.{key}",
            isinstance(value, str) and 0 < len(value) <= limit,
            repr(value)[:120],
        )
    return ok


def _validate_body_record(
    sec: Section, rec: Dict[str, Any], screens: Sequence[str]
) -> None:
    rtype = rec.get("type")
    tick = rec.get("tick")
    sec.check(
        f"record.tick.{rtype}.{tick}",
        is_int(tick) and tick >= 0,
        f"invalid tick {tick!r}",
    )
    if rtype == "input":
        sec.check(
            "input.keys",
            set(rec) == {"type", "tick", "device", "state", "key"},
            sorted(rec),
        )
        sec.check("input.device", rec.get("device") == "keyboard", rec.get("device"))
        sec.check(
            "input.state",
            rec.get("state") in ("press", "hold"),
            rec.get("state"),
        )
        key = rec.get("key")
        sec.check(
            "input.key",
            isinstance(key, str) and bool(NAME_RE.match(key)),
            repr(key),
        )
    elif rtype == "event":
        sec.check(
            "event.keys",
            set(rec) == {"type", "tick", "name", "data"},
            sorted(rec),
        )
        name = rec.get("name")
        data = rec.get("data")
        sec.check(
            "event.name",
            name in ("capture.mouse", "capture.key_hold"),
            name,
        )
        sec.check("event.data.dict", isinstance(data, dict), type(data).__name__)
        if isinstance(data, dict) and name == "capture.mouse":
            allowed = {"button", "x", "y", "screen_x", "screen_y", "wait_ms"}
            sec.check("mouse.keys", set(data) <= allowed, sorted(data))
            sec.check("mouse.button.str", isinstance(data.get("button"), str), data.get("button"))
            for field_name in ("x", "y"):
                sec.check(
                    f"mouse.{field_name}.int",
                    is_int(data.get(field_name)),
                    data.get(field_name),
                )
            for field_name in ("screen_x", "screen_y", "wait_ms"):
                if field_name in data:
                    sec.check(
                        f"mouse.{field_name}.int",
                        is_int(data[field_name]),
                        data[field_name],
                    )
        if isinstance(data, dict) and name == "capture.key_hold":
            allowed = {"key", "hold_ms", "vk", "scan"}
            sec.check("key_hold.keys", set(data) <= allowed, sorted(data))
            key = data.get("key")
            sec.check(
                "key_hold.key",
                isinstance(key, str) and bool(NAME_RE.match(key)),
                repr(key),
            )
            for field_name in ("hold_ms", "vk", "scan"):
                if field_name in data:
                    sec.check(
                        f"key_hold.{field_name}.int",
                        is_int(data[field_name]),
                        data[field_name],
                    )
    elif rtype == "state":
        sec.check(
            "state.keys",
            set(rec) <= {"type", "tick", "screen", "phase", "raw", "from"},
            sorted(rec),
        )
        sec.check("state.screen", rec.get("screen") in screens, rec.get("screen"))
        sec.check("state.phase", rec.get("phase") in ("enter", "replace"), rec.get("phase"))
        raw = rec.get("raw")
        sec.check("state.raw", isinstance(raw, str) and bool(raw), repr(raw))
        if rec.get("phase") == "enter":
            sec.check("state.enter_no_from", "from" not in rec, sorted(rec))
        else:
            sec.check("state.replace_from", rec.get("from") in screens, rec.get("from"))
            sec.check(
                "state.replace_from_differs",
                rec.get("from") != rec.get("screen"),
                f"{rec.get('from')} -> {rec.get('screen')}",
            )
    elif rtype == "screenshot":
        expected_keys = {"type", "tick", "id", "sha256", "width", "height", "path", "screen"}
        sec.check("screenshot.keys", set(rec) == expected_keys, sorted(rec))
        shot_id = rec.get("id")
        sec.check(
            "screenshot.id",
            isinstance(shot_id, str) and bool(NAME_RE.match(shot_id)),
            repr(shot_id),
        )
        sha = rec.get("sha256")
        sec.check(
            "screenshot.sha256",
            isinstance(sha, str) and bool(SHA256_RE.match(sha)),
            repr(sha),
        )
        sec.check(
            "screenshot.dims",
            is_int(rec.get("width"))
            and is_int(rec.get("height"))
            and 1 <= rec.get("width") <= 16384
            and 1 <= rec.get("height") <= 16384,
            f"{rec.get('width')}x{rec.get('height')}",
        )
        path = rec.get("path")
        sec.check(
            "screenshot.path",
            isinstance(path, str)
            and bool(REL_PATH_RE.match(path))
            and ".." not in path.split("/"),
            repr(path),
        )
        sec.check("screenshot.screen", rec.get("screen") in screens, rec.get("screen"))
    else:
        sec.check("body.record_type", False, str(rtype))


def verify_golden(
    repo: Path, spec: GoldenSpec, exe_info: Optional[Dict[str, Any]]
) -> Tuple[Section, Dict[str, Any], List[Dict[str, Any]]]:
    """Verify one golden; returns (section, facts, parsed golden records)."""
    sec = Section(f"golden:{spec.entry_id}")
    facts: Dict[str, Any] = {"entry_id": spec.entry_id, "golden_rel": spec.golden_rel}
    golden_path = repo / spec.golden_rel
    if not golden_path.is_file():
        sec.check("golden.exists", False, f"missing {spec.golden_rel}")
        return sec, facts, []
    raw = golden_path.read_bytes()
    golden_sha = sha256_bytes(raw)
    facts.update(
        {
            "golden_sha256": golden_sha,
            "golden_bytes": len(raw),
            "golden_sha256_expected_match": golden_sha == spec.golden_sha256,
            "golden_path_equals_subdir": spec.golden_rel == spec.golden_path_rel,
        }
    )
    sec.check("golden.sha256", golden_sha == spec.golden_sha256, golden_sha)
    sec.check("golden.bytes", len(raw) == spec.golden_bytes, f"{len(raw)} != {spec.golden_bytes}")
    sec.check("golden.path_matches_subdir", spec.golden_rel == spec.golden_path_rel, spec.golden_rel)
    try:
        records = parse_canonical_jsonl(raw)
    except VerifyError as exc:
        sec.check("golden.canonical_jsonl", False, str(exc))
        return sec, facts, []
    sec.check("golden.canonical_jsonl", True)
    sec.check("golden.records", len(records) == spec.golden_records, f"{len(records)} != {spec.golden_records}")

    header = records[0]
    summary = records[-1]
    body = records[1:-1]
    _validate_header(sec, header, spec)
    sec.check(
        "header.evidence.capture_pin",
        isinstance(header.get("evidence"), str)
        and f"exe_sha256={PINNED_EXE_SHA256}" in header["evidence"]
        and f"raw_records={spec.raw_records};" in header["evidence"]
        and f"curated_shots={spec.curated_count};" in header["evidence"],
        str(header.get("evidence"))[:200],
    )
    sec.check("header.description.mentions_reference_only", "Reference-only (gate=false)" in str(header.get("description")), str(header.get("description"))[:160])

    # Body record shapes + ordering.
    screens = tuple(header.get("screens") or ())
    record_types: Dict[str, int] = {}
    prev_tick = -1
    tick_monotonic = True
    for rec in body:
        rtype = rec.get("type")
        record_types[rtype] = record_types.get(rtype, 0) + 1
        _validate_body_record(sec, rec, screens)
        tick = rec.get("tick")
        if not is_int(tick) or tick < prev_tick:
            tick_monotonic = False
        else:
            prev_tick = tick
        sec.check("body.no_header_or_summary", rtype not in ("header", "summary"), str(rtype))
    sec.check("body.ticks_monotonic", tick_monotonic)
    sec.check(
        "summary.last_only",
        summary.get("type") == "summary"
        and sum(1 for r in records if r.get("type") == "summary") == 1
        and sum(1 for r in records if r.get("type") == "header") == 1,
        summary.get("type"),
    )
    sec.check("summary.keys", set(summary) == {"type", "tick", "result", "final_screen", "counters"}, sorted(summary))
    sec.check("summary.tick", is_int(summary.get("tick")) and summary.get("tick") == (body[-1].get("tick") if body else -1), summary.get("tick"))
    sec.check("summary.result", summary.get("result") == spec.summary_result, summary.get("result"))
    facts.update(
        {
            "records": len(records),
            "record_types": record_types,
            "screens": list(screens),
            "summary_tick": summary.get("tick"),
            "summary_result": summary.get("result"),
            "summary_final_screen": summary.get("final_screen"),
        }
    )

    # Golden-internal state/screenshot/counter consistency.
    shots_g = [r for r in body if r.get("type") == "screenshot"]
    states_g = [r for r in body if r.get("type") == "state"]
    inputs_g = [r for r in body if r.get("type") == "input"]
    events_g = [r for r in body if r.get("type") == "event"]
    sec.check("golden.screenshot_count", len(shots_g) == spec.curated_count, len(shots_g))
    sec.check("golden.screenshot_ids_unique", len({s.get("id") for s in shots_g}) == len(shots_g))
    prev_state_screen: Optional[str] = None
    state_ok = True
    observed_states: List[str] = []
    for idx, st in enumerate(states_g):
        phase = st.get("phase")
        if idx == 0:
            state_ok &= phase == "enter" and "from" not in st
        else:
            state_ok &= phase == "replace" and st.get("from") == prev_state_screen
        state_ok &= st.get("screen") != prev_state_screen
        prev_state_screen = st.get("screen")
        if st.get("screen") not in observed_states:
            observed_states.append(st.get("screen"))
    sec.check("golden.state_phases_contiguous", state_ok)
    observed_screens = [s for s in SCREEN_ORDER if s in set(observed_states)]
    sec.check("golden.state_screens_equal_header", observed_screens == list(screens), f"{observed_screens} vs {list(screens)}")
    sec.check(
        "golden.summary_final_screen",
        bool(shots_g)
        and summary.get("final_screen") == shots_g[-1].get("screen")
        and summary.get("final_screen") == spec.final_screen,
        summary.get("final_screen"),
    )
    counters = summary.get("counters")
    expected_counter_keys = {
        "raw_records",
        "raw_inputs",
        "raw_screenshots",
        "curated_shots",
        "input_records",
        "event_records",
        "state_records",
        "screenshot_records",
        "screens_observed",
        "capture_ms",
    }
    sec.check("summary.counters.keys", isinstance(counters, dict) and set(counters) == expected_counter_keys, sorted(counters) if isinstance(counters, dict) else type(counters).__name__)
    if isinstance(counters, dict):
        derived_counters = {
            "raw_records": spec.raw_records,
            "raw_inputs": spec.raw_inputs,
            "raw_screenshots": spec.raw_screenshots,
            "curated_shots": len(shots_g),
            "input_records": len(inputs_g),
            "event_records": len(events_g),
            "state_records": len(states_g),
            "screenshot_records": len(shots_g),
            "screens_observed": len(observed_states),
            "capture_ms": summary.get("tick"),
        }
        sec.check("summary.counters.internal", counters == derived_counters, f"{counters} != {derived_counters}")
        facts["counters"] = counters

    # ---- Raw capture evidence cross-checks -------------------------------
    cap_dir_rel = spec.capture_root_rel
    manifest_rel = f"{cap_dir_rel}/{spec.manifest_file}"
    trace_rel = f"{cap_dir_rel}/{spec.trace_file}"
    manifest_path = repo / manifest_rel
    trace_path = repo / trace_rel
    facts["source_manifest"] = manifest_rel
    facts["source_trace"] = trace_rel
    if not sec.check("raw.manifest.exists", manifest_path.is_file(), manifest_rel):
        return sec, facts, records
    if not sec.check("raw.trace.exists", trace_path.is_file(), trace_rel):
        return sec, facts, records
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = sha256_bytes(manifest_bytes)
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    trace_bytes = trace_path.read_bytes()
    lf_sha = sha256_bytes(trace_bytes)
    lf_len = len(trace_bytes)
    facts.update(
        {
            "source_manifest_sha256": manifest_sha,
            "source_trace_lf_sha256": lf_sha,
            "source_trace_lf_bytes": lf_len,
        }
    )

    evidence_text = str(header.get("evidence", ""))
    sec.check(
        "raw.header_evidence.manifest_pin",
        f"manifest={manifest_rel} sha256={manifest_sha}" in evidence_text,
        evidence_text[:200],
    )
    sec.check(
        "raw.header_evidence.trace_pin",
        f"trace={trace_rel} lf_sha256={lf_sha} lf_bytes={lf_len}" in evidence_text,
        evidence_text[:200],
    )

    # Manifest exe pin and trace pins.
    trace_pin = manifest.get("trace") or {}
    if spec.kind == "p02":
        exe_sha_manifest = (manifest.get("session") or {}).get("exe_sha256")
        sec.check(
            "raw.manifest.exe_sha256",
            exe_sha_manifest == PINNED_EXE_SHA256,
            exe_sha_manifest,
        )
        # p02 golden_manifest pins the raw CRLF trace; committed copy is LF.
        if b"\r\n" in trace_bytes:
            crlf_bytes = trace_bytes
            crlf_normalized = False
        else:
            crlf_bytes = trace_bytes.replace(b"\n", b"\r\n")
            crlf_normalized = True
        crlf_sha = sha256_bytes(crlf_bytes)
        sec.check("raw.trace.crlf_normalized", crlf_normalized)
        sec.check("raw.trace.manifest_sha256", crlf_sha == trace_pin.get("sha256"), f"{crlf_sha} vs {trace_pin.get('sha256')}")
        sec.check("raw.trace.manifest_bytes", len(crlf_bytes) == trace_pin.get("bytes"), f"{len(crlf_bytes)} vs {trace_pin.get('bytes')}")
        sec.check(
            "raw.header_evidence.raw_crlf_pin",
            f"raw_crlf_sha256={crlf_sha} raw_crlf_bytes={len(crlf_bytes)}" in evidence_text,
            evidence_text[:300],
        )
        facts["source_trace_crlf_sha256"] = crlf_sha
        facts["source_trace_crlf_bytes"] = len(crlf_bytes)
    else:
        sec.check(
            "raw.manifest.exe_sha256",
            manifest.get("exe_sha256") == PINNED_EXE_SHA256,
            manifest.get("exe_sha256"),
        )
        sec.check("raw.trace.manifest_sha256", lf_sha == trace_pin.get("sha256"), f"{lf_sha} vs {trace_pin.get('sha256')}")
        sec.check("raw.trace.manifest_bytes", lf_len == trace_pin.get("bytes"), f"{lf_len} vs {trace_pin.get('bytes')}")
        env_pin = manifest.get("env") or {}
        env_path = repo / cap_dir_rel / str(env_pin.get("file", "env.json"))
        if sec.check("raw.env.exists", env_path.is_file(), str(env_path)):
            env_bytes = env_path.read_bytes()
            env = json.loads(env_bytes.decode("utf-8"))
            sec.check("raw.env.sha256", sha256_bytes(env_bytes) == env_pin.get("sha256"), env_pin.get("sha256"))
            sec.check("raw.env.exe_sha256", env.get("exe_sha256") == PINNED_EXE_SHA256, env.get("exe_sha256"))
            sec.check("raw.env.exe_bytes", env.get("exe_bytes") == PINNED_EXE_BYTES, env.get("exe_bytes"))
        status = (manifest.get("run_result") or {}).get("status")
        status_map = {"ok": "ok", "interactive-ctl-exit": "quit"}
        sec.check("raw.run_result_status_known", status in status_map, status)
        sec.check(
            "raw.run_result_maps_to_summary_result",
            status_map.get(status) == spec.summary_result,
            f"{status} -> {status_map.get(status)} vs {spec.summary_result}",
        )
        sec.check("raw.shot_count", manifest.get("shot_count") == spec.curated_count, manifest.get("shot_count"))

    # Parse raw capture trace.
    trace_lines = trace_bytes.decode("utf-8").splitlines()
    raw_records: List[Dict[str, Any]] = []
    trace_parse_ok = True
    for lineno, line in enumerate(trace_lines, 1):
        if not line.strip():
            trace_parse_ok = False
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            trace_parse_ok = False
            continue
        if not isinstance(obj, dict) or obj.get("schema") != CAPTURE_SCHEMA:
            trace_parse_ok = False
        raw_records.append(obj)
    sec.check("raw.trace.parse", trace_parse_ok and bool(raw_records))
    by_seq: Dict[int, Dict[str, Any]] = {}
    type_counts: Dict[str, int] = {}
    seq_ok = True
    tick_ok = True
    prev_t = -1
    for rec in raw_records:
        seq = rec.get("seq")
        if not is_int(seq) or seq in by_seq:
            seq_ok = False
        else:
            by_seq[seq] = rec
        t_ms = rec.get("t_ms")
        if not is_int(t_ms) or t_ms < prev_t:
            tick_ok = False
        else:
            prev_t = t_ms
        rtype = rec.get("type")
        type_counts[rtype] = type_counts.get(rtype, 0) + 1
    sec.check("raw.trace.unique_int_seq", seq_ok)
    sec.check("raw.trace.t_ms_monotonic", tick_ok)
    sec.check("raw.trace.record_count", len(raw_records) == spec.raw_records, len(raw_records))
    if spec.kind == "p02":
        sec.check("raw.trace.manifest_record_count", len(raw_records) == trace_pin.get("record_count"), len(raw_records))
        sec.check("raw.trace.manifest_type_counts", type_counts == trace_pin.get("record_type_counts"), f"{type_counts} vs {trace_pin.get('record_type_counts')}")
        sec.check("raw.manifest.raw_shot_count", manifest.get("raw_shot_count") == spec.raw_screenshots, manifest.get("raw_shot_count"))
        sec.check("raw.manifest.curated_shot_count", manifest.get("curated_shot_count") == spec.curated_count, manifest.get("curated_shot_count"))
    else:
        sec.check("raw.trace.manifest_records", len(raw_records) == trace_pin.get("records"), len(raw_records))
        sec.check("raw.trace.screenshots_in_trace", type_counts.get("screenshot") == trace_pin.get("screenshots_in_trace") == spec.raw_screenshots, f"{type_counts.get('screenshot')} vs {trace_pin.get('screenshots_in_trace')}")
    raw_screenshot_count = type_counts.get("screenshot")
    sec.check("raw.trace.screenshot_count", raw_screenshot_count == spec.raw_screenshots, raw_screenshot_count)
    raw_inputs = [r for r in raw_records if r.get("type") == "input"]
    sec.check("raw.trace.input_count", len(raw_inputs) == spec.raw_inputs, len(raw_inputs))
    session_records = [r for r in raw_records if r.get("type") == "session_start"]
    sec.check("raw.trace.session_start_present", bool(session_records), len(session_records))
    sec.check(
        "raw.trace.session_start_exe_sha256",
        all(r.get("exe_sha256") == PINNED_EXE_SHA256 for r in session_records if "exe_sha256" in r)
        and any(r.get("exe_sha256") == PINNED_EXE_SHA256 for r in session_records),
        str([r.get("exe_sha256") for r in session_records])[:120],
    )
    facts["raw_record_types"] = type_counts
    facts["raw_session_start_count"] = len(session_records)

    # Independently derive expected input/event records from raw inputs.
    expected_pieces: List[Tuple[int, int, int, int, Dict[str, Any]]] = []
    expected_input_count = 0
    expected_event_count = 0
    raw_inputs_ok = True
    for rec in raw_inputs:
        tick = rec.get("t_ms")
        seq = rec.get("seq")
        action = rec.get("action")
        if not is_int(tick) or not is_int(seq):
            raw_inputs_ok = False
            continue
        if action in ("key", "hold"):
            key = rec.get("key")
            if not isinstance(key, str) or not NAME_RE.match(key):
                raw_inputs_ok = False
                continue
            state = "press" if action == "key" else "hold"
            expected_pieces.append(
                (tick, seq, 0, 0, {"type": "input", "tick": tick, "device": "keyboard", "state": state, "key": key})
            )
            expected_input_count += 1
            if action == "hold":
                data: Dict[str, Any] = {"key": key}
                for fld in ("hold_ms", "vk", "scan"):
                    val = rec.get(fld)
                    if is_int(val):
                        data[fld] = val
                expected_pieces.append(
                    (tick, seq, 1, 0, {"type": "event", "tick": tick, "name": "capture.key_hold", "data": data})
                )
                expected_event_count += 1
        elif action == "mouse":
            data = {"button": str(rec.get("button", "none"))}
            ok_mouse = True
            for fld in ("x", "y", "screen_x", "screen_y", "wait_ms"):
                val = rec.get(fld)
                if is_int(val):
                    data[fld] = val
                elif val is not None:
                    ok_mouse = False
            if not ok_mouse or "x" not in data or "y" not in data:
                raw_inputs_ok = False
                continue
            expected_pieces.append(
                (tick, seq, 0, 0, {"type": "event", "tick": tick, "name": "capture.mouse", "data": data})
            )
            expected_event_count += 1
        else:
            raw_inputs_ok = False
    sec.check("raw.inputs.derived_ok", raw_inputs_ok)
    golden_ie_sorted = sorted(
        [
            (r.get("tick"), r.get("type"), json.dumps(r, sort_keys=True, separators=(",", ":")))
            for r in body
            if r.get("type") in ("input", "event")
        ]
    )
    expected_ie_sorted = sorted(
        [
            (piece[0], piece[4]["type"], json.dumps(piece[4], sort_keys=True, separators=(",", ":")))
            for piece in expected_pieces
        ]
    )
    sec.check(
        "golden.input_event_records_match_raw",
        golden_ie_sorted == expected_ie_sorted,
        f"golden={len(golden_ie_sorted)} expected={len(expected_ie_sorted)}",
    )
    sec.check("golden.input_count_matches_raw", len(inputs_g) == expected_input_count, f"{len(inputs_g)} vs {expected_input_count}")
    sec.check("golden.event_count_matches_raw", len(events_g) == expected_event_count, f"{len(events_g)} vs {expected_event_count}")

    # Curated shots / raw screenshots / committed evidence bytes.
    curated = manifest.get(spec.curated_field)
    sec.check("raw.manifest.curated_list", isinstance(curated, list) and len(curated) == spec.curated_count, len(curated) if isinstance(curated, list) else type(curated).__name__)
    expected_shots: List[Dict[str, Any]] = []
    labels_seen: List[str] = []
    shot_evidence_ok = True
    if isinstance(curated, list):
        for idx, shot in enumerate(curated):
            tag = shot.get("tag")
            label = shot.get(spec.label_field)
            labels_seen.append(label)
            if not isinstance(tag, str) or not NAME_RE.match(tag):
                shot_evidence_ok = False
                continue
            if label not in spec.label_map:
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.label_mapped", False, repr(label))
                continue
            screen = spec.label_map[label]
            trace_seq = shot.get("trace_seq")
            raw_shot = by_seq.get(trace_seq) if is_int(trace_seq) else None
            if raw_shot is None or raw_shot.get("type") != "screenshot":
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.trace_seq", False, repr(trace_seq))
                continue
            tick = raw_shot.get("t_ms")
            if "t_ms" in shot and shot.get("t_ms") != tick:
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.t_ms", False, f"{shot.get('t_ms')} != {tick}")
            if raw_shot.get("tag") != tag:
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.raw_tag", False, repr(raw_shot.get("tag")))
            png_sha = raw_shot.get("png_sha256")
            manifest_sha_field = "sha256" if spec.kind == "p02" else "png_sha256"
            if shot.get(manifest_sha_field) != png_sha or not isinstance(png_sha, str) or not SHA256_RE.match(png_sha):
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.sha", False, f"{shot.get(manifest_sha_field)} vs {png_sha}")
            width = shot.get("width")
            height = shot.get("height")
            if width != raw_shot.get("width") or height != raw_shot.get("height"):
                shot_evidence_ok = False
                sec.check(f"raw.shot.{tag}.dims", False, f"{width}x{height} vs {raw_shot.get('width')}x{raw_shot.get('height')}")
            if spec.kind == "p02":
                evidence_rel = shot.get("file")
                if not isinstance(evidence_rel, str):
                    shot_evidence_ok = False
                    continue
                evidence_path = repo / cap_dir_rel / evidence_rel
                repo_rel = f"{cap_dir_rel}/{evidence_rel}"
                if not evidence_path.is_file():
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.file_exists", False, repo_rel)
                    continue
                png_bytes = evidence_path.read_bytes()
                if sha256_bytes(png_bytes) != png_sha:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_sha256", False, png_sha)
                if "bytes" in shot and len(png_bytes) != shot.get("bytes"):
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_bytes", False, f"{len(png_bytes)} vs {shot.get('bytes')}")
                try:
                    dims = png_dimensions(png_bytes)
                except VerifyError as exc:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_header", False, str(exc))
                else:
                    if dims != (width, height):
                        shot_evidence_ok = False
                        sec.check(f"raw.shot.{tag}.png_ihdr", False, f"{dims} vs {(width, height)}")
                if len(png_bytes) <= 0 or len(png_bytes) > 1048576:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_size_cap", False, len(png_bytes))
            else:
                b64_rel = shot.get("b64_file")
                if not isinstance(b64_rel, str):
                    shot_evidence_ok = False
                    continue
                b64_path = repo / cap_dir_rel / b64_rel
                repo_rel = f"{cap_dir_rel}/{b64_rel}"
                if not b64_path.is_file():
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.b64_exists", False, repo_rel)
                    continue
                b64_bytes = b64_path.read_bytes()
                if sha256_bytes(b64_bytes) != shot.get("b64_sha256"):
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.b64_sha256", False, str(shot.get("b64_sha256")))
                try:
                    png_bytes = base64.b64decode(b"".join(b64_bytes.split()), validate=True)
                except Exception as exc:  # noqa: BLE001
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.b64_decode", False, str(exc))
                    continue
                if sha256_bytes(png_bytes) != png_sha:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.decoded_png_sha256", False, png_sha)
                if len(png_bytes) != shot.get("png_bytes"):
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_bytes", False, f"{len(png_bytes)} vs {shot.get('png_bytes')}")
                if len(png_bytes) != raw_shot.get("png_bytes"):
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.raw_png_bytes", False, f"{len(png_bytes)} vs {raw_shot.get('png_bytes')}")
                sha_sidecar = shot.get("sha256_file")
                if isinstance(sha_sidecar, str):
                    sidecar_path = repo / cap_dir_rel / sha_sidecar
                    # sha256sum-style sidecar: "<hex>  <file name>\n"
                    sidecar_tokens = (
                        sidecar_path.read_text(encoding="utf-8").split()
                        if sidecar_path.is_file()
                        else []
                    )
                    sidecar_name = sidecar_tokens[1] if len(sidecar_tokens) > 1 else None
                    if (
                        len(sidecar_tokens) != 2
                        or sidecar_tokens[0] != png_sha
                        or sidecar_name != Path(b64_rel).name.replace(".b64", "")
                    ):
                        shot_evidence_ok = False
                        sec.check(
                            f"raw.shot.{tag}.sha256_sidecar",
                            False,
                            f"{sha_sidecar}: {sidecar_tokens[:2]!r}",
                        )
                try:
                    dims = png_dimensions(png_bytes)
                except VerifyError as exc:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_header", False, str(exc))
                else:
                    if dims != (width, height):
                        shot_evidence_ok = False
                        sec.check(f"raw.shot.{tag}.png_ihdr", False, f"{dims} vs {(width, height)}")
                if len(png_bytes) <= 0 or len(png_bytes) > 1048576:
                    shot_evidence_ok = False
                    sec.check(f"raw.shot.{tag}.png_size_cap", False, len(png_bytes))
            expected_shots.append(
                {
                    "tag": tag,
                    "label": label,
                    "screen": screen,
                    "seq": trace_seq,
                    "tick": tick,
                    "png_sha256": png_sha,
                    "width": width,
                    "height": height,
                    "path": repo_rel,
                }
            )
    sec.check("raw.curated_evidence_all_verified", shot_evidence_ok)
    sec.check("raw.curated_tags_unique", len({s["tag"] for s in expected_shots}) == len(expected_shots) == spec.curated_count, len(expected_shots))
    sec.check("raw.label_map_exact", set(labels_seen) == set(spec.label_map), f"seen={sorted(set(labels_seen))} map={sorted(spec.label_map)}")
    expected_shots.sort(key=lambda item: (item["tick"], item["seq"]))

    # Derive full expected body ordering and compare record-by-record.
    derived: List[Tuple[int, int, int, int, Dict[str, Any]]] = list(expected_pieces)
    prev_screen: Optional[str] = None
    expected_states = 0
    for shot in expected_shots:
        if shot["screen"] != prev_screen:
            st: Dict[str, Any] = {
                "type": "state",
                "tick": shot["tick"],
                "screen": shot["screen"],
                "phase": "enter" if prev_screen is None else "replace",
                "raw": shot["label"],
            }
            if prev_screen is not None:
                st["from"] = prev_screen
            derived.append((shot["tick"], shot["seq"], 0, 1, st))
            prev_screen = shot["screen"]
            expected_states += 1
        derived.append(
            (
                shot["tick"],
                shot["seq"],
                1,
                1,
                {
                    "type": "screenshot",
                    "tick": shot["tick"],
                    "id": shot["tag"],
                    "sha256": shot["png_sha256"],
                    "width": shot["width"],
                    "height": shot["height"],
                    "path": shot["path"],
                    "screen": shot["screen"],
                },
            )
        )
    derived.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    derived_body = [item[4] for item in derived]
    sec.check(
        "golden.body_exact_match_derived",
        body == derived_body,
        f"golden={len(body)} derived={len(derived_body)}",
    )
    if body != derived_body:
        for i, (g, d) in enumerate(zip(body, derived_body)):
            if g != d:
                sec.check("golden.first_body_diff", False, f"idx {i}: golden={json.dumps(g, sort_keys=True)[:200]} derived={json.dumps(d, sort_keys=True)[:200]}")
                break
    max_tick = max((item[4]["tick"] for item in derived), default=0)
    derived_summary_counters = {
        "raw_records": len(raw_records),
        "raw_inputs": len(raw_inputs),
        "raw_screenshots": raw_screenshot_count,
        "curated_shots": len(expected_shots),
        "input_records": expected_input_count,
        "event_records": expected_event_count,
        "state_records": expected_states,
        "screenshot_records": len(expected_shots),
        "screens_observed": len({s["screen"] for s in expected_shots}),
        "capture_ms": max_tick,
    }
    if isinstance(counters, dict):
        sec.check(
            "summary.counters.recomputed_from_raw",
            counters == derived_summary_counters,
            f"{counters} != {derived_summary_counters}",
        )
    sec.check("summary.tick_matches_max_derived", summary.get("tick") == max_tick, f"{summary.get('tick')} vs {max_tick}")

    if exe_info and exe_info.get("present"):
        sec.check("exe.pin_matches_manifest_and_golden", exe_info.get("sha256") == PINNED_EXE_SHA256 and exe_info.get("bytes") == PINNED_EXE_BYTES, exe_info.get("sha256"))
    facts["curated_verified"] = len(expected_shots)
    facts["label_to_screen"] = dict(spec.label_map)
    return sec, facts, records


def verify_exe_cache(rep: Report, repo: Path, exe_arg: Optional[str]) -> Dict[str, Any]:
    sec = rep.section("exe:shipping-cache")
    rel = "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    candidates: List[Path] = []
    if exe_arg:
        candidates.append(Path(exe_arg))
    cache_root = Path(r"C:\dgps4-cache\original")
    candidates.append(cache_root / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    candidates.append(Path(r"C:\dgps4-cache") / rel)
    env_cache = os.environ.get("DG_ORIGINAL_CACHE")
    if env_cache:
        root = Path(env_cache)
        candidates.extend([root / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe", root / "original" / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe", root / rel])
    found: Optional[Path] = None
    for cand in candidates:
        if cand.is_file():
            found = cand
            break
    if found is None:
        facts = {"present": False, "checked_candidates": [str(c) for c in candidates[:3]]}
        if exe_arg:
            sec.check("exe.explicit_exists", False, str(exe_arg))
        else:
            sec.check("exe.cache_absent_recorded", True)
        rep.facts["exe"] = facts
        return facts
    digest, size = sha256_file(found)
    facts = {"present": True, "sha256": digest, "bytes": size, "name": found.name}
    sec.check("exe.sha256", digest == PINNED_EXE_SHA256, digest)
    sec.check("exe.bytes", size == PINNED_EXE_BYTES, size)
    if exe_arg:
        sec.check("exe.explicit_path_used", found == Path(exe_arg), str(found))
    rep.facts["exe"] = facts
    return facts


def verify_manifest_ingestion(
    rep: Report,
    repo: Path,
    host_binary: Optional[str],
) -> Dict[str, Any]:
    sec = rep.section("manifest:add-golden-and-gate")
    facts: Dict[str, Any] = {}
    manifest_path = repo / MANIFEST_REL
    if not sec.check("manifest.exists", manifest_path.is_file(), MANIFEST_REL):
        return facts
    base_bytes = manifest_path.read_bytes()
    base_sha = sha256_bytes(base_bytes)
    base_manifest = json.loads(base_bytes.decode("utf-8"))
    base_entries = base_manifest.get("entries") or []
    facts["base_manifest_sha256"] = base_sha
    facts["base_entries"] = len(base_entries)
    sec.check("base.sha256", base_sha == BASE_MANIFEST_SHA256, base_sha)
    sec.check("base.entries_count", len(base_entries) == 6, len(base_entries))
    sec.check(
        "base.synthetic_only",
        len(base_entries) == 6
        and all(e.get("source") == "synthetic" and e.get("gate") is True for e in base_entries),
        str([(e.get("id"), e.get("source"), e.get("gate")) for e in base_entries])[:200],
    )
    sec.check(
        "base.originals_not_yet_indexed",
        not any(str(e.get("id", "")).startswith(("p02.", "p49.")) for e in base_entries),
    )

    # Base manifest must fail gate --require-original (original: 0).
    r = subprocess.run(
        [sys.executable, RUN_PARITY_REL, "gate", "--manifest", MANIFEST_REL, "--require-original", "--json"],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )
    facts["base_gate_require_original"] = {"rc": r.returncode}
    try:
        base_gate = json.loads(r.stdout)
        facts["base_gate_require_original"].update(
            {
                "pass": base_gate.get("pass"),
                "entries_total": base_gate.get("entries_total"),
                "loaded_by_source": base_gate.get("loaded_by_source"),
            }
        )
    except json.JSONDecodeError:
        base_gate = {}
        facts["base_gate_require_original"]["stderr"] = r.stderr[:200]
    sec.check("base.gate_require_original_fails", r.returncode == 1 and base_gate.get("pass") is False, f"rc={r.returncode}")
    sec.check("base.gate_require_original_zero_originals", (base_gate.get("loaded_by_source") or {}).get("original") == 0, base_gate.get("loaded_by_source"))

    # Importer CLI emits the exact commands, matching the evidence index.
    r = subprocess.run(
        [sys.executable, IMPORTER_REL, "add-golden-commands", "--json"],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )
    sec.check("importer.commands_rc", r.returncode == 0, f"rc={r.returncode} {r.stderr[:200]}")
    if r.returncode != 0:
        return facts
    cmds_doc = json.loads(r.stdout)
    commands = cmds_doc.get("commands") or []
    sec.check("importer.commands_count", len(commands) == 3, len(commands))
    sec.check("importer.manifest_not_modified_flag", cmds_doc.get("manifest_modified") is False, cmds_doc.get("manifest_modified"))
    sec.check("importer.manifest_display", cmds_doc.get("manifest") == MANIFEST_REL, cmds_doc.get("manifest"))
    facts["add_golden_commands"] = [
        {"entry_id": c.get("entry_id"), "golden": c.get("golden"), "sha256": c.get("sha256"), "bytes": c.get("bytes"), "records": c.get("records"), "command": c.get("command")}
        for c in commands
    ]
    specs_by_id = {s.entry_id: s for s in GOLDEN_SPECS}
    sec.check(
        "importer.commands_ids",
        [c.get("entry_id") for c in commands] == [s.entry_id for s in GOLDEN_SPECS],
        str([c.get("entry_id") for c in commands]),
    )
    for c in commands:
        spec = specs_by_id.get(c.get("entry_id"))
        argv = c.get("argv") or []
        if spec is None:
            sec.check(f"importer.cmd.{c.get('entry_id')}.known", False, "unknown entry id")
            continue
        def _val(flag: str) -> Optional[str]:
            try:
                return argv[argv.index(flag) + 1]
            except (ValueError, IndexError):
                return None
        ok_flags = (
            argv[:3] == ["python", RUN_PARITY_REL, "add-golden"]
            and _val("--manifest") == MANIFEST_REL
            and _val("--trace") == spec.golden_rel
            and _val("--id") == spec.entry_id
            and _val("--expect-source") == "original"
            and "--no-gate" in argv
            and "--replace" in argv
            and "--gate-reason" in argv
            and _val("--gate-reason")
            and _val("--profile") == "exact"
            and _val("--subdir") == spec.subdir
            and _val("--added-by") == "agent-1/help-p20"
            and c.get("sha256") == spec.golden_sha256
            and c.get("bytes") == spec.golden_bytes
            and c.get("records") == spec.golden_records
        )
        sec.check(f"importer.cmd.{spec.entry_id}.complete", ok_flags, str(argv[:12]))
        captures = {}
        for i, tok in enumerate(argv):
            if tok == "--capture" and i + 1 < len(argv):
                k, _, v = argv[i + 1].partition("=")
                captures[k] = v
        ok_caps = (
            captures.get("capture") in ("p02", "p49_boot_title", "p49_late_flow")
            and captures.get("curated_shots") == str(spec.curated_count)
            and captures.get("exe_sha256") == PINNED_EXE_SHA256
            and captures.get("raw_inputs") == str(spec.raw_inputs)
            and captures.get("raw_records") == str(spec.raw_records)
            and captures.get("tick_rate") == str(TICK_RATE)
            and captures.get("source_manifest") == f"{spec.capture_root_rel}/{spec.manifest_file}"
            and captures.get("source_trace") == f"{spec.capture_root_rel}/{spec.trace_file}"
        )
        sec.check(f"importer.cmd.{spec.entry_id}.capture_pins", ok_caps, str(captures))
    sec.check("importer.commands_distinct", len({c.get("command") for c in commands}) == 3)

    # Evidence index matches importer commands.
    index_path = repo / EVIDENCE_INDEX_REL
    if sec.check("evidence_index.exists", index_path.is_file(), EVIDENCE_INDEX_REL):
        index_doc = json.loads(index_path.read_text(encoding="utf-8"))
        idx_cmds = (index_doc.get("add_golden") or {}).get("commands") or []
        sec.check(
            "evidence_index.commands_match_importer",
            [c.get("command") for c in idx_cmds] == [c.get("command") for c in commands],
            "command strings differ",
        )
        sec.check("evidence_index.manifest_modified_false", (index_doc.get("add_golden") or {}).get("manifest_modified") is False, "expected false")
        sec.check("evidence_index.base_commit", (index_doc.get("base_commit") or "").startswith("486a7c4"), index_doc.get("base_commit"))
        idx_goldens = {c.get("entry_id"): c for c in (index_doc.get("captures") or [])}
        sec.check(
            "evidence_index.golden_hashes",
            all(
                (idx_goldens.get(s.entry_id) or {}).get("golden", {}).get("sha256") == s.golden_sha256
                for s in GOLDEN_SPECS
            ),
        )

    # Trial apply on a temporary corpus copy (committed manifest untouched).
    with tempfile.TemporaryDirectory(prefix="p89_manifest_trial_") as tmp:
        tmp_path = Path(tmp)
        corpus = tmp_path / "goldens"
        shutil.copytree(repo / "tools/parity/goldens", corpus)
        tmp_manifest = corpus / "manifest.json"
        sec.check("trial.copied_manifest_is_base", sha256_bytes(tmp_manifest.read_bytes()) == BASE_MANIFEST_SHA256)
        apply_results = []
        for c in commands:
            argv = list(c.get("argv") or [])
            if "--manifest" in argv:
                argv[argv.index("--manifest") + 1] = str(tmp_manifest)
            r = subprocess.run([sys.executable] + argv[1:], cwd=str(repo), capture_output=True, text=True)
            apply_results.append(
                {
                    "entry_id": c.get("entry_id"),
                    "rc": r.returncode,
                    "stdout": r.stdout.strip()[:300],
                    "stderr": r.stderr.strip()[:300],
                }
            )
            spec = specs_by_id.get(c.get("entry_id"))
            ok_line = (
                r.returncode == 0
                and f"ADDED id={c.get('entry_id')} source=original" in r.stdout
                and spec is not None
                and spec.golden_sha256 in r.stdout
            )
            sec.check(f"trial.apply.{c.get('entry_id')}", ok_line, f"rc={r.returncode} {r.stdout[:120]} {r.stderr[:120]}")
        facts["trial_apply"] = apply_results
        merged_bytes = tmp_manifest.read_bytes()
        merged_sha = sha256_bytes(merged_bytes)
        facts["merged_manifest_sha256"] = merged_sha
        sec.check("trial.merged_manifest_sha256", merged_sha == MERGED_MANIFEST_SHA256, merged_sha)

        # Independent inspection of the merged manifest contents.
        merged = json.loads(merged_bytes.decode("utf-8"))
        entries = merged.get("entries") or []
        by_id = {e.get("id"): e for e in entries}
        sec.check("trial.entries_total", len(entries) == 9, len(entries))
        count_by_source = {"original": 0, "synthetic": 0}
        records_total = 0
        originals_ok = True
        for e in entries:
            src = e.get("source")
            if src in count_by_source:
                count_by_source[src] += 1
            records_total += e.get("records", 0)
            if src == "original":
                spec = next((s for s in GOLDEN_SPECS if s.entry_id == e.get("id")), None)
                if spec is None or e.get("gate") is not False or not e.get("gate_reason") or e.get("sha256") != spec.golden_sha256 or e.get("bytes") != spec.golden_bytes or e.get("records") != spec.golden_records or e.get("path") != f"{spec.subdir}/{spec.entry_id}.jsonl" or e.get("scenario") != spec.scenario or e.get("scenario") != spec.scenario:
                    originals_ok = False
                if e.get("tolerance_profile") != "exact":
                    originals_ok = False
            elif src == "synthetic":
                if e.get("gate") is not True:
                    originals_ok = False
        sec.check("trial.sources", count_by_source == {"original": 3, "synthetic": 6}, str(count_by_source))
        sec.check("trial.originals_and_synthetic_flags", originals_ok)
        sec.check("trial.records_total", records_total == EXPECTED_TOTAL_RECORDS, records_total)
        sec.check("trial.original_records_sum", sum(by_id[s.entry_id]["records"] for s in GOLDEN_SPECS if s.entry_id in by_id) == EXPECTED_ORIGINAL_RECORDS)
        sec.check(
            "trial.originals_loaded_only",
            all(by_id.get(s.entry_id, {}).get("gate") is False for s in GOLDEN_SPECS),
        )

        # Idempotent rerun.
        for c in commands:
            argv = list(c.get("argv") or [])
            if "--manifest" in argv:
                argv[argv.index("--manifest") + 1] = str(tmp_manifest)
            r = subprocess.run([sys.executable] + argv[1:], cwd=str(repo), capture_output=True, text=True)
            sec.check(f"trial.rerun.{c.get('entry_id')}", r.returncode == 0, f"rc={r.returncode} {r.stderr[:120]}")
        rerun_sha = sha256_bytes(tmp_manifest.read_bytes())
        facts["merged_manifest_sha256_after_rerun"] = rerun_sha
        sec.check("trial.idempotent_sha256", rerun_sha == MERGED_MANIFEST_SHA256, rerun_sha)

        # validate-manifest on merged corpus.
        r = subprocess.run(
            [sys.executable, RUN_PARITY_REL, "validate-manifest", "--manifest", str(tmp_manifest), "--json"],
            cwd=str(repo),
            capture_output=True,
            text=True,
        )
        try:
            val = json.loads(r.stdout)
        except json.JSONDecodeError:
            val = {}
        facts["validate_manifest"] = {
            "rc": r.returncode,
            "pass": val.get("pass"),
            "entries": len(val.get("entries") or []) if isinstance(val.get("entries"), list) else val.get("entries"),
            "gate_entries": val.get("gate_entries"),
            "sources": val.get("sources"),
            "records_total": val.get("records_total"),
            "coverage_gaps": val.get("coverage_gaps"),
            "sha256": val.get("sha256"),
        }
        sec.check("trial.validate_manifest_rc", r.returncode == 0 and val.get("pass") is True, f"rc={r.returncode} {r.stderr[:160]}")
        sec.check("trial.validate_manifest_counts", val.get("gate_entries") == 6 and val.get("sources") == {"original": 3, "synthetic": 6} and val.get("records_total") == EXPECTED_TOTAL_RECORDS and val.get("coverage_gaps") == [], str(val.get("sources")))
        sec.check("trial.validate_manifest_sha", val.get("sha256") == MERGED_MANIFEST_SHA256, val.get("sha256"))

        # gate --require-original on merged corpus.
        gate_cmd = [sys.executable, RUN_PARITY_REL, "gate", "--manifest", str(tmp_manifest), "--require-original", "--json"]
        if host_binary:
            gate_cmd.extend(["--host-smoke", "--host-binary", host_binary])
        r = subprocess.run(gate_cmd, cwd=str(repo), capture_output=True, text=True)
        try:
            gate = json.loads(r.stdout)
        except json.JSONDecodeError:
            gate = {}
        facts["merged_gate_require_original"] = {
            "rc": r.returncode,
            "pass": gate.get("pass"),
            "entries_total": gate.get("entries_total"),
            "gate_entries_passed": gate.get("gate_entries_passed"),
            "gate_entries_failed": gate.get("gate_entries_failed"),
            "loaded_only": gate.get("loaded_only"),
            "loaded_by_source": gate.get("loaded_by_source"),
            "require_original": gate.get("require_original"),
            "coverage_ok": gate.get("coverage_ok"),
            "coverage_gaps": gate.get("coverage_gaps"),
            "host_smoke_ok": gate.get("host_smoke_ok"),
            "host_smoke_requested": bool(host_binary),
        }
        sec.check("trial.gate_rc_pass", r.returncode == 0 and gate.get("pass") is True, f"rc={r.returncode} {r.stderr[:160]}")
        sec.check("trial.gate_counts", gate.get("entries_total") == 9 and gate.get("gate_entries_passed") == 6 and gate.get("gate_entries_failed") == 0 and gate.get("loaded_only") == 3, str(gate.get("loaded_by_source")))
        sec.check("trial.gate_original_loaded", gate.get("loaded_by_source") == {"original": 3, "synthetic": 6} and gate.get("require_original") is True, str(gate.get("loaded_by_source")))
        sec.check("trial.gate_coverage", gate.get("coverage_ok") is True and gate.get("coverage_gaps") == [], str(gate.get("coverage_gaps")))
        if host_binary:
            sec.check("trial.gate_host_smoke", gate.get("host_smoke_ok") is True, str(gate.get("host_smoke")))

        # Original entries in the gate report must be loaded-only (not gate-passed).
        gate_entries = gate.get("entries") or []
        loaded_original = [
            e for e in gate_entries
            if e.get("id") in {s.entry_id for s in GOLDEN_SPECS}
        ]
        sec.check(
            "trial.gate_originals_loaded_only",
            len(loaded_original) == 3
            and all(e.get("status") == "loaded" for e in loaded_original),
            str([(e.get("id"), e.get("status")) for e in loaded_original]),
        )

    base_after = sha256_bytes(manifest_path.read_bytes())
    sec.check("repo.manifest_untouched", base_after == BASE_MANIFEST_SHA256 and base_after == base_sha, base_after)
    rep.facts["manifest_ingestion"] = facts
    return facts


def self_test() -> int:
    """Small negative-control self test for the canonical parser."""
    good = b'{"a":1,"b":[1,2]}\n'
    assert parse_canonical_jsonl(good) == [{"a": 1, "b": [1, 2]}]
    cases = {
        "crlf": b'{"a":1}\r\n',
        "no_trailing_newline": b'{"a":1}',
        "blank_line": b'{"a":1}\n\n',
        "noncanonical_space": b'{"a": 1}\n',
        "unsorted_keys": b'{"b":1,"a":2}\n',
        "duplicate_key": b'{"a":1,"a":2}\n',
        "nan": b'{"a":NaN}\n',
        "cr_only": b'{"a":1}\r',
    }
    for name, payload in cases.items():
        try:
            parse_canonical_jsonl(payload)
        except VerifyError:
            continue
        raise AssertionError(f"self-test: {name} was accepted")
    try:
        png_dimensions(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    except VerifyError:
        pass
    else:
        raise AssertionError("self-test: invalid PNG accepted")
    print("SELFTEST PASS (9 negative controls + canonical parser)")
    return 0


def verify_repo(
    repo: Path,
    exe_arg: Optional[str] = None,
    host_binary: Optional[str] = None,
    skip_manifest: bool = False,
) -> Report:
    rep = Report()
    exe_info = verify_exe_cache(rep, repo, exe_arg)
    golden_facts: List[Dict[str, Any]] = []
    for spec in GOLDEN_SPECS:
        sec, facts, _records = verify_golden(repo, spec, exe_info)
        # Re-register section in report order (verify_golden made its own).
        rep.sections.append(sec)
        golden_facts.append(facts)
    rep.facts["goldens"] = golden_facts
    if not skip_manifest:
        verify_manifest_ingestion(rep, repo, host_binary)
    return rep


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".", help="repository root to verify")
    parser.add_argument("--exe", default=None, help="explicit path to the shipping executable")
    parser.add_argument("--host-binary", default=None, help="dg_runtime binary for gate --host-smoke")
    parser.add_argument("--skip-manifest", action="store_true", help="skip temporary manifest apply/gate experiment")
    parser.add_argument("--json", action="store_true", help="emit JSON report to stdout")
    parser.add_argument("--json-out", default=None, help="write JSON report to file")
    parser.add_argument("--self-test", action="store_true", help="run negative-control self test only")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    repo = Path(args.repo).resolve()
    if not (repo / "tools").is_dir():
        print(f"ERROR: {repo} does not look like the repository root", file=sys.stderr)
        return 2
    rep = verify_repo(repo, exe_arg=args.exe, host_binary=args.host_binary, skip_manifest=args.skip_manifest)
    doc = rep.to_json()
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True))
    else:
        for sec in rep.sections:
            s = sec.summary()
            status = "PASS" if s["failed"] == 0 else "FAIL"
            print(f"{status} {sec.name}: {s['passed']}/{s['checks']} checks")
            for detail in s["failed_details"]:
                print(f"  FAIL {detail}")
        summary = doc["summary"]
        print(f"RESULT {'PASS' if doc['pass'] else 'FAIL'} sections={summary['sections']} checks={summary['checks']} passed={summary['passed']} failed={summary['failed']}")
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
