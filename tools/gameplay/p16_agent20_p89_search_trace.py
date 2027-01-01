#!/usr/bin/env python3
"""p16 agent-20: original search-mode trace evidence extracted from p89 captures.

The p89 parity branch (``origin/agent-34/p89``) carries transcribed goldens of
real original-build WARP captures (curated screenshots + raw SendInput trace):

* ``p02.full_flow``  - boot -> title -> bar rounds -> Drunken Deception deck ->
  search explore -> Fam talk -> One Drink, One Chat -> bar-drink result;
* ``p49.late_flow``  - seeded-save Continue -> bar exploration -> Fam talk
  ("Bottoms up.") -> choice menu -> Challenge Femme -> bar_round challenge
  intro -> challenge turn 1.

Those goldens are not on the owner branch ``agent-60/p16``, so this tool pins
their source sha256/byte/record counts and extracts the search-mode windows
(state/screenshot/input/event records), the surrounding transition context, the
visible localization line pins, and a small set of explicitly UI-level
observations into ``analysis/gameplay/p16_agent20_p89_search_trace.json``.

Each extracted search window is also sliced into a standalone
``dg-parity-trace-v1`` trace (header + normalized records + summary) and
validated with ``tools/parity/schema.py``; the slice sha256 is pinned in the
fixture.

Limitations (recorded in the fixture):

* p89 goldens are curated screenshot + SendInput transcriptions; they contain
  no search-rule event log, RNG draw, soul assignment or memory state.  Rule
  behavior is backed by the recovered p06/p16 exe evidence and runtime tests;
  p89 contributes original UI transition and visible-text evidence.
* No original game files or screenshots are committed here.

Usage::

    python tools/gameplay/p16_agent20_p89_search_trace.py --check
    python tools/gameplay/p16_agent20_p89_search_trace.py --check \
        --goldens <p89>/tools/parity/goldens/originals
    python tools/gameplay/p16_agent20_p89_search_trace.py --emit \
        --goldens <p89>/tools/parity/goldens/originals
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "dgps4.p16-agent20-p89-search-trace.v1"
TASK = "p16"
AGENT = 20
ROLE = "helper"

ORIGINAL_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
ORIGINAL_EXE_BYTES = 151393064

FIXTURE_RELPATH = "analysis/gameplay/p16_agent20_p89_search_trace.json"

# Source goldens on origin/agent-34/p89 (paths are p89 repo-relative).
SOURCE_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "p02.full_flow",
        "relpath": "tools/parity/goldens/originals/p02/p02.full_flow.jsonl",
        "file_name": "p02/p02.full_flow.jsonl",
        "sha256": "703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5",
        "bytes": 27434,
        "records": 178,
    },
    {
        "id": "p49.late_flow",
        "relpath": "tools/parity/goldens/originals/p49/p49.late_flow.jsonl",
        "file_name": "p49/p49.late_flow.jsonl",
        "sha256": "48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745",
        "bytes": 17896,
        "records": 106,
    },
)

# Cooked localization tables already committed on the owner branch; the p89
# capture notes record the visible English text of these lines.
LOCALIZATION_PINS: Tuple[Dict[str, Any], ...] = (
    {
        "path": "analysis/gameplay/extracted/text/DA_LocalizeTextData_Bar_Femme.json",
        "table": "DA_LocalizeTextData_Bar_Femme",
        "bytes": 47418,
        "sha256": "469c200fcedd5f0d371a8bc90cc3698d6c43f995e9e34443f6226939d529e1eb",
    },
    {
        "path": "analysis/gameplay/extracted/text/DA_LocalizeTextData_Battle.json",
        "table": "DA_LocalizeTextData_Battle",
        "bytes": 146073,
        "sha256": "43f10e2a6df60a15bb83cb7bfc1cc94a32895b34b4c21937cff5fa08727d8e65",
    },
    {
        "path": "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
        "table": "DA_LocalizeTextData_UI",
        "bytes": 98405,
        "sha256": "8597dcdc42094e83526af9441d7fca476b102d121fb623166719be3cdb636be6",
    },
)

LOCALIZATION_OBSERVATIONS: Dict[str, Dict[str, Any]] = {
    "p49_talk_line": {
        "table": "DA_LocalizeTextData_Bar_Femme",
        "key": "BAR_F_NEXTBATTLE_PHASE000_030",
        "en": "Bottoms up.",
        "observed": [
            "search_talk_menu manifest note: talk dialogue with NPC 'Bottom' (typewriter partial before the choice menu)",
            "search_talk_options manifest note: talk prompt 'Bottoms up.' with continue arrow",
        ],
        "observed_prefix": "Bottom",
    },
    "p49_choice_menu": {
        "table": "DA_LocalizeTextData_UI",
        "keys": [
            "SYS_05BTN_CHO_000",
            "SYS_05BTN_CHO_010",
            "SYS_05BTN_CHO_020",
        ],
        "en": ["Challenge Femme", "Continue Exploring", "One Drink, One Chat"],
        "observed": [
            "search_talk_c1 manifest note: choice menu Challenge Femme / Continue Exploring / One Drink, One Chat",
        ],
    },
    "p02_talk_line": {
        "table": "DA_LocalizeTextData_Bar_Femme",
        "key": "BAR_F_NEXTBATTLE_PHASE000_080",
        "en": (
            "Hurry, let's do it. Hearts racing, heads floating,\n"
            "I'll let you finish happy."
        ),
        "observed": [
            "search_talk_d1 manifest note: 'Hurry, let's do it. Hearts racing, he...'",
        ],
        "observed_prefix": "Hurry, let's do it. Hearts racing, he",
    },
    "p02_bar_drink_result": {
        "table": "DA_LocalizeTextData_Battle",
        "key": "BATTLE_D-HIGH_PHASE000_030",
        "en": "That's the stuff!",
        "observed": [
            "search_bar_choose5 manifest note: result line 'That's the stuff!'",
        ],
        "observed": "That's the stuff!",
    },
}

# Explicitly UI-level observations from the original captures.  These are not
# rule-level state: they describe what the original build showed after recorded
# inputs, and how that matches the recovered flow/rules verified elsewhere.
OBSERVATIONS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "p02_search_entry_from_deck",
        "capture": "p02.full_flow",
        "level": "ui-transition",
        "tick": 3350537,
        "statement": (
            "From the Drunken Deception collection screen (raw 'deception_click_b', "
            "canonical screen 'menu'), a left click at client (810,450) [screen "
            "(818,481)] plus W holds and an ESC press precede the state transition "
            "menu -> search raw 'explore_w3' at tick 3350537; the explore_w3 "
            "screenshot shows the bar exploration view with the '[E] Talk' prompt."
        ),
        "recovered_rule_links": [
            "search enter/explore flow (r15 flow wrappers start_search_from_* / continue_search)",
        ],
        "confidence": (
            "confirmed original WARP capture transcription (curated screenshot + "
            "raw SendInput); UI transition only, no rule-level state"
        ),
    },
    {
        "id": "p02_fam_talk_one_drink_one_chat",
        "capture": "p02.full_flow",
        "level": "ui-transition",
        "tick": 3416545,
        "statement": (
            "In search explore, E press at tick 3379012 is followed by screenshot "
            "search_talk_d1 showing Fam talk dialogue 'Hurry, let's do it. Hearts "
            "racing, he...' (prefix of BAR_F_NEXTBATTLE_PHASE000_080); four left "
            "clicks at client (480,300) lead to search_talk_c4 showing the One "
            "Drink, One Chat bar-drink screen (Fam holds a glass, second glass "
            "marked ?, Choose button, FEMME 0/6 vs YOU 0/15); subsequent clicks "
            "including Choose at client (479,476) lead to search_bar_choose5 "
            "showing the result line 'That's the stuff!' "
            "(BATTLE_D-HIGH_PHASE000_030) and scoreboard with crossed-out drink icon."
        ),
        "recovered_rule_links": [
            "FamTalkChoice::OneDrinkOneChat -> FlowAction::RunBarDrink -> perform_bar_drink (single use)",
            "BarTalk case selection for GameLevel 1 normal mode (U21 case 3 / internal index 4)",
        ],
        "confidence": (
            "confirmed original WARP capture transcription; UI transition + "
            "visible localized text, rule link verified by C++ runtime test"
        ),
    },
    {
        "id": "p49_talk_dialogue_and_choice_menu",
        "capture": "p49.late_flow",
        "level": "ui-transition",
        "tick": 433476,
        "statement": (
            "From bar_round exploration (raw 'bar_explore_round2', 'Level 1 Round "
            "2'), E press at tick 421543 precedes state bar_round -> search raw "
            "'talk_dialogue_bottom' at tick 433476; screenshots show talk line "
            "'Bottom' -> 'Bottoms up.' (BAR_F_NEXTBATTLE_PHASE000_030), then "
            "search_talk_c1 shows the choice menu with exactly three options in "
            "order Challenge Femme / Continue Exploring / One Drink, One Chat "
            "(help icon on One Drink, One Chat), matching the recovered "
            "normal-mode build_fam_talk_choices order and label tokens "
            "SYS_05BTN_CHO_000 / _010 / _020."
        ),
        "recovered_rule_links": [
            "build_fam_talk_choices normal mode: ChallengeFemme, ContinueExploring, OneDrinkOneChat",
            "localized labels SYS_05BTN_CHO_000/_010/_020 and help kind BarDrink",
        ],
        "confidence": (
            "confirmed original WARP capture transcription; UI transition + "
            "visible localized labels, order/labels cross-checked by C++ test"
        ),
    },
    {
        "id": "p49_challenge_femme_to_bar_round",
        "capture": "p49.late_flow",
        "level": "ui-transition",
        "tick": 575528,
        "statement": (
            "Left click at client (480,222) [screen (488,253)] at tick 568592 "
            "follows the choice menu; state search -> bar_round raw "
            "'challenge_intro_table' occurs at tick 575528; search_challenge "
            "shows the bar table after selecting Challenge Femme (FEMALE 0 / YOU "
            "0, 12/15 counters, hint card); next click at client (480,470) leads "
            "to challenge_start showing Turn 1 drink round with Challenge Bonus "
            "Base 11 x1.5 (+16), score 150, Change 0, Lock In, Level 1 Round 2."
        ),
        "recovered_rule_links": [
            "FamTalkChoice::ChallengeFemme -> FlowAction::StartMainGame",
            "runtime clears search_active and emits StartMainGameRequested; entering challenge_mode bar_round is session-owned",
        ],
        "confidence": (
            "confirmed original WARP capture transcription; UI transition + "
            "visible scoreboard/challenge bonus text, rule link verified by C++ runtime test"
        ),
    },
)

LIMITATIONS: Tuple[str, ...] = (
    "p89 goldens are curated WARP screenshot + SendInput trace transcriptions (reference-only, gate=false); they carry no search-rule event log, RNG draws, soul assignments or memory values.",
    "Rule-level behavior is backed by the recovered p06/p16 exe evidence and the search runtime tests; p89 contributes original UI transition and visible localized-text evidence.",
    "The full p89 goldens and screenshots live on origin/agent-34/p89 and are not copied here; this fixture stores pinned hashes and normalized search windows only.",
    "No PS4 hardware or port-runtime parity is claimed by this fixture.",
)


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_text(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def normalize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    rec_type = record.get("type")
    tick = record["tick"]
    if rec_type == "state":
        out: Dict[str, Any] = {
            "type": "state",
            "tick": tick,
            "screen": record["screen"],
            "phase": record["phase"],
        }
        if "from" in record:
            out["from"] = record["from"]
        if "raw" in record:
            out["raw"] = record["raw"]
        return out
    if rec_type == "input":
        out = {
            "type": "input",
            "tick": tick,
            "device": record["device"],
            "state": record["state"],
        }
        for field in ("key", "button", "action"):
            if field in record:
                out[field] = record[field]
        if "value" in record:
            out["value"] = record["value"]
        return out
    if rec_type == "event":
        out = {"type": "event", "tick": tick, "name": record["name"]}
        if "data" in record:
            out["data"] = record["data"]
        return out
    if rec_type == "screenshot":
        out = {
            "type": "screenshot",
            "tick": tick,
            "id": record["id"],
            "sha256": record["sha256"],
            "width": record["width"],
            "height": record["height"],
        }
        if "screen" in record:
            out["screen"] = record["screen"]
        return out
    raise ValueError(f"unsupported record type in search window: {rec_type!r}")


def summarize_records(records: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for record in records:
        counts[record["type"]] = counts.get(record["type"], 0) + 1
    return {
        "record_count": len(records),
        "state_count": counts.get("state", 0),
        "screenshot_count": counts.get("screenshot", 0),
        "input_count": counts.get("input", 0),
        "event_count": counts.get("event", 0),
        "first_tick": records[0]["tick"] if records else 0,
        "last_tick": records[-1]["tick"] if records else 0,
    }


def build_derived_trace(
    capture_id: str,
    window: Dict[str, Any],
    source_meta: Dict[str, Any],
) -> List[Dict[str, Any]]:
    records = [dict(r) for r in window["records"]]
    screens = set()
    for record in records:
        if record["type"] == "state":
            screens.add(record["screen"])
            if "from" in record:
                screens.add(record["from"])
        elif record["type"] == "screenshot" and "screen" in record:
            screens.add(record["screen"])
    final_screen = ""
    for record in reversed(records):
        if record["type"] == "state":
            final_screen = record["screen"]
            break
    if not final_screen:
        for record in reversed(records):
            if record["type"] == "screenshot" and "screen" in record:
                final_screen = record["screen"]
                break
    if not final_screen:
        raise ValueError(f"{capture_id}: cannot determine final screen for slice")
    screens.add(final_screen)
    scenario = capture_id.replace(".", "_") + "_search_window"
    header = {
        "type": "header",
        "schema": "dg-parity-trace-v1",
        "scenario": scenario,
        "source": "original",
        "provenance": "derived-search-window-from-p89-original-golden",
        "screens": sorted(screens),
        "tick_rate": source_meta["tick_rate"],
        "original_exe_sha256": ORIGINAL_EXE_SHA256,
        "capture_session": source_meta["capture_session"],
        "description": (
            "Search-mode window sliced from the p89 original golden "
            f"{source_meta['relpath']} (UI-level capture transcription)."
        ),
        "evidence": (
            f"source={source_meta['relpath']} sha256={source_meta['sha256']} "
            f"window={window['entry_index']}..{window['end_index']}"
        ),
    }
    counters = summarize_records(records)
    summary = {
        "type": "summary",
        "tick": records[-1]["tick"],
        "result": "quit",
        "final_screen": final_screen,
        "counters": counters,
    }
    return [header] + records + [summary]


def extract_windows(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    state_indices = [i for i, r in enumerate(records) if r.get("type") == "state"]
    summary_index = next(
        (i for i, r in enumerate(records) if r.get("type") == "summary"),
        len(records),
    )
    windows: List[Dict[str, Any]] = []
    covered_until = -1
    search_indices = [
        i for i in state_indices if records[i].get("screen") == "search"
    ]
    for entry_idx in search_indices:
        if entry_idx <= covered_until:
            continue
        prev_state_idx = max(
            (i for i in state_indices if i < entry_idx), default=None
        )
        exit_idx = next(
            (
                i
                for i in state_indices
                if i > entry_idx and records[i].get("screen") != "search"
            ),
            None,
        )
        if exit_idx is not None:
            end_idx = exit_idx
            exit_tick = records[exit_idx]["tick"]
            j = exit_idx + 1
            while (
                j < len(records)
                and records[j].get("type") == "screenshot"
                and records[j].get("tick") == exit_tick
            ):
                end_idx = j
                j += 1
        else:
            end_idx = summary_index - 1
        covered_until = end_idx
        pre_start = 1 if prev_state_idx is None else prev_state_idx + 1
        pre_records = [
            normalize_record(records[i]) for i in range(pre_start, entry_idx)
        ]
        window_records = [
            normalize_record(records[i]) for i in range(entry_idx, end_idx + 1)
        ]
        follow_records: List[Dict[str, Any]] = []
        if exit_idx is not None:
            j = end_idx + 1
            while j < len(records) and records[j].get("type") not in (
                "state",
                "summary",
            ):
                normalized = normalize_record(records[j])
                follow_records.append(normalized)
                if normalized["type"] == "screenshot":
                    break
                j += 1
        window: Dict[str, Any] = {
            "entry_index": entry_idx,
            "prev_state_index": prev_state_idx,
            "exit_state_index": exit_idx,
            "end_index": end_idx,
            "prev_state": (
                normalize_record(records[prev_state_idx])
                if prev_state_idx is not None
                else None
            ),
            "entry_state": window_records[0],
            "exit_state": (
                normalize_record(records[exit_idx])
                if exit_idx is not None
                else None
            ),
            "pre_entry_records": pre_records,
            "records": window_records,
            "exit_followthrough_records": follow_records,
            "summary": summarize_records(window_records),
        }
        windows.append(window)
    return windows


def load_localization(root: Path) -> Dict[str, Dict[str, Any]]:
    pins: Dict[str, Dict[str, Any]] = {}
    tables: Dict[str, Dict[str, str]] = {}
    for pin in LOCALIZATION_PINS:
        path = root / pin["path"]
        if not path.is_file():
            raise FileNotFoundError(f"missing localization pin file: {pin['path']}")
        raw = path.read_bytes()
        actual_sha = sha256_bytes(raw)
        if len(raw) != pin["bytes"] or actual_sha != pin["sha256"]:
            raise ValueError(
                f"localization pin mismatch for {pin['path']}: "
                f"bytes={len(raw)} sha256={actual_sha}"
            )
        document = json.loads(raw.decode("utf-8"))
        entries = {e["key"]: e.get("texts", {}) for e in document.get("entries", [])}
        tables[pin["table"]] = entries
        pins[pin["path"]] = {
            "table": pin["table"],
            "bytes": pin["bytes"],
            "sha256": pin["sha256"],
        }
    observations: Dict[str, Dict[str, Any]] = {}
    for name, spec in LOCALIZATION_OBSERVATIONS.items():
        entries = tables[spec["table"]]
        if "key" in spec:
            texts = entries.get(spec["key"])
            if texts is None:
                raise ValueError(f"localization key missing: {spec['key']}")
            actual = texts.get("en")
            if actual != spec["en"]:
                raise ValueError(
                    f"{name}: en text mismatch for {spec['key']}: {actual!r}"
                )
            if "observed_prefix" in spec and not actual.startswith(
                spec["observed_prefix"]
            ):
                raise ValueError(
                    f"{name}: observed prefix {spec['observed_prefix']!r} is not a prefix of {actual!r}"
                )
            if "observed" in spec and isinstance(spec["observed"], str) and spec[
                "observed"
            ] not in actual:
                raise ValueError(
                    f"{name}: observed text {spec['observed']!r} not found in {actual!r}"
                )
            observations[name] = {
                "table": spec["table"],
                "key": spec["key"],
                "en": actual,
                "observed": list(spec["observed"]),
            }
            if "observed_prefix" in spec:
                observations[name]["observed_prefix"] = spec["observed_prefix"]
        else:
            actual_list = []
            for key in spec["keys"]:
                texts = entries.get(key)
                if texts is None:
                    raise ValueError(f"localization key missing: {key}")
                actual_list.append(texts.get("en"))
            if actual_list != spec["en"]:
                raise ValueError(
                    f"{name}: en text mismatch for {spec['keys']}: {actual_list!r}"
                )
            observations[name] = {
                "table": spec["table"],
                "keys": list(spec["keys"]),
                "en": actual_list,
                "observed": list(spec["observed"]),
            }
    return {"pins": pins, "observations": observations}


def load_source_golden(goldens_dir: Path, spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    path = goldens_dir / spec["file_name"]
    if not path.is_file():
        raise FileNotFoundError(f"missing p89 golden: {path}")
    raw = path.read_bytes()
    actual_sha = sha256_bytes(raw)
    if len(raw) != spec["bytes"] or actual_sha != spec["sha256"]:
        raise ValueError(
            f"p89 golden pin mismatch for {spec['id']}: "
            f"bytes={len(raw)} sha256={actual_sha}"
        )
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line]
    if len(records) != spec["records"]:
        raise ValueError(
            f"p89 golden record count mismatch for {spec['id']}: {len(records)}"
        )
    if records[0].get("type") != "header" or records[-1].get("type") != "summary":
        raise ValueError(f"{spec['id']}: missing header/summary")
    if records[0].get("original_exe_sha256") != ORIGINAL_EXE_SHA256:
        raise ValueError(f"{spec['id']}: original_exe_sha256 mismatch")
    return records


def build_fixture(root: Path, goldens_dir: Path) -> Dict[str, Any]:
    parity_schema = load_parity_schema(root)
    localization = load_localization(root)
    captures: Dict[str, Any] = {}
    for spec in SOURCE_SPECS:
        records = load_source_golden(goldens_dir, spec)
        header = records[0]
        type_counts: Dict[str, int] = {}
        for record in records:
            type_counts[record.get("type", "unknown")] = (
                type_counts.get(record.get("type", "unknown"), 0) + 1
            )
        source_meta = {
            "path": spec["relpath"],
            "relpath": spec["relpath"],
            "sha256": spec["sha256"],
            "bytes": spec["bytes"],
            "records": spec["records"],
            "record_type_counts": type_counts,
            "capture_session": header.get("capture_session", ""),
            "capture_tool": header.get("capture_tool", ""),
            "scenario": header.get("scenario", ""),
            "provenance": header.get("provenance", ""),
            "screens": list(header.get("screens", [])),
            "tick_rate": header.get("tick_rate"),
            "original_exe_sha256": header.get("original_exe_sha256"),
        }
        windows = extract_windows(records)
        if not windows:
            raise ValueError(f"{spec['id']}: no search window found")
        for window in windows:
            derived = build_derived_trace(spec["id"], window, source_meta)
            errors = parity_schema.validate_trace(derived)
            if errors:
                raise ValueError(
                    f"{spec['id']}: derived search slice failed parity schema: {errors[0]}"
                )
            window["derived_trace"] = {
                "scenario": derived[0]["scenario"],
                "screens": derived[0]["screens"],
                "record_count": len(derived),
                "sha256": parity_schema.trace_sha256(derived),
            }
        captures[spec["id"]] = {
            "source": source_meta,
            "windows": windows,
        }
    return {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "role": ROLE,
        "provenance": (
            "Derived from p89 original-build WARP capture goldens on "
            "origin/agent-34/p89 (curated screenshots + SendInput transcription); "
            "extracted by tools/gameplay/p16_agent20_p89_search_trace.py"
        ),
        "original_exe": {
            "sha256": ORIGINAL_EXE_SHA256,
            "bytes": ORIGINAL_EXE_BYTES,
        },
        "limitations": list(LIMITATIONS),
        "localization": localization,
        "captures": captures,
        "observations": [dict(obs) for obs in OBSERVATIONS],
    }


def load_parity_schema(root: Path):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from tools.parity import schema as parity_schema  # type: ignore

    return parity_schema


def validate_fixture_internal(root: Path, fixture: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    parity_schema = load_parity_schema(root)
    if fixture.get("schema") != SCHEMA:
        errors.append(f"schema mismatch: {fixture.get('schema')!r}")
    if fixture.get("original_exe", {}).get("sha256") != ORIGINAL_EXE_SHA256:
        errors.append("original_exe.sha256 mismatch")
    expected_captures = [spec["id"] for spec in SOURCE_SPECS]
    if sorted(fixture.get("captures", {}).keys()) != sorted(expected_captures):
        errors.append("capture ids mismatch")
    for spec in SOURCE_SPECS:
        capture = fixture.get("captures", {}).get(spec["id"])
        if not isinstance(capture, dict):
            errors.append(f"{spec['id']}: missing capture")
            continue
        source = capture.get("source", {})
        if source.get("sha256") != spec["sha256"]:
            errors.append(f"{spec['id']}: source sha256 mismatch")
        if source.get("bytes") != spec["bytes"]:
            errors.append(f"{spec['id']}: source bytes mismatch")
        if source.get("records") != spec["records"]:
            errors.append(f"{spec['id']}: source records mismatch")
        counts = source.get("record_type_counts", {})
        if sum(counts.values()) != spec["records"]:
            errors.append(f"{spec['id']}: record_type_counts do not sum to records")
        windows = capture.get("windows", [])
        if not windows:
            errors.append(f"{spec['id']}: no windows")
        for index, window in enumerate(windows):
            prefix = f"{spec['id']}.windows[{index}]"
            records = window.get("records", [])
            if not records:
                errors.append(f"{prefix}: empty records")
                continue
            if records[0].get("type") != "state" or records[0].get("screen") != "search":
                errors.append(f"{prefix}: first record is not a search state")
            if window.get("entry_state") != records[0]:
                errors.append(f"{prefix}: entry_state does not equal records[0]")
            exit_state = window.get("exit_state")
            if exit_state is not None and exit_state not in records:
                errors.append(f"{prefix}: exit_state not present in records")
            ticks = [r.get("tick") for r in records]
            if any(not isinstance(t, int) for t in ticks):
                errors.append(f"{prefix}: non-integer tick")
            elif ticks != sorted(ticks):
                errors.append(f"{prefix}: non-monotonic ticks")
            summary = window.get("summary", {})
            actual_summary = summarize_records(records)
            if summary != actual_summary:
                errors.append(f"{prefix}: summary does not match records")
            for record in records:
                if record.get("type") == "screenshot":
                    sha = record.get("sha256", "")
                    if not isinstance(sha, str) or len(sha) != 64:
                        errors.append(f"{prefix}: invalid screenshot sha256")
            source_meta = dict(source)
            source_meta["relpath"] = source.get("path", "")
            derived = build_derived_trace(spec["id"], window, source_meta)
            schema_errors = parity_schema.validate_trace(derived)
            if schema_errors:
                errors.append(f"{prefix}: derived trace invalid: {schema_errors[0]}")
            derived_sha = parity_schema.trace_sha256(derived)
            pinned = window.get("derived_trace", {})
            if pinned.get("sha256") != derived_sha:
                errors.append(f"{prefix}: derived trace sha256 mismatch")
            if pinned.get("record_count") != len(derived):
                errors.append(f"{prefix}: derived trace record_count mismatch")
            if pinned.get("screens") != derived[0]["screens"]:
                errors.append(f"{prefix}: derived trace screens mismatch")
            if pinned.get("scenario") != derived[0]["scenario"]:
                errors.append(f"{prefix}: derived trace scenario mismatch")
    if fixture.get("observations") != [dict(obs) for obs in OBSERVATIONS]:
        errors.append("observations mismatch")
    if fixture.get("limitations") != list(LIMITATIONS):
        errors.append("limitations mismatch")
    expected_localization = load_localization(root)
    if fixture.get("localization") != expected_localization:
        errors.append("localization section mismatch")
    return errors


def summarize_fixture(fixture: Dict[str, Any]) -> Dict[str, Any]:
    captures = fixture.get("captures", {})
    windows = sum(len(c.get("windows", [])) for c in captures.values())
    localization = fixture.get("localization", {})
    return {
        "schema": fixture.get("schema"),
        "captures": len(captures),
        "windows": windows,
        "source_goldens": len(captures),
        "derived_traces": windows,
        "localization_pins": len(localization.get("pins", {})),
        "localization_observations": len(localization.get("observations", {})),
        "observations": len(fixture.get("observations", [])),
        "fixture_sha256": sha256_bytes(canonical_json_text(fixture).encode("utf-8")),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract/verify p89 original search trace evidence for p16."
    )
    parser.add_argument("--root", default=None, help="repository root")
    parser.add_argument(
        "--goldens",
        default=None,
        help=(
            "p89 originals directory (containing p02/p02.full_flow.jsonl and "
            "p49/p49.late_flow.jsonl)"
        ),
    )
    parser.add_argument(
        "--emit",
        action="store_true",
        help="write the committed fixture (requires --goldens)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed fixture (default action)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON summary")
    parser.add_argument("--quiet", action="store_true", help="suppress PASS detail")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else repo_root()
    fixture_path = root / FIXTURE_RELPATH
    goldens_dir: Optional[Path] = None
    if args.goldens:
        goldens_dir = Path(args.goldens).resolve()
    else:
        default_dir = root / "tools" / "parity" / "goldens" / "originals"
        if default_dir.is_dir():
            goldens_dir = default_dir

    if args.emit:
        if goldens_dir is None:
            print("FAIL: --emit requires --goldens <p89 originals dir>", file=sys.stderr)
            return 1
        try:
            fixture = build_fixture(root, goldens_dir)
        except Exception as exc:  # noqa: BLE001 - deterministic CLI failure
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
        text = canonical_json_text(fixture)
        fixture_path.parent.mkdir(parents=True, exist_ok=True)
        fixture_path.write_bytes(text.encode("utf-8"))
        info = summarize_fixture(fixture)
        info["fixture_path"] = FIXTURE_RELPATH
        if args.json:
            print(json.dumps(info, indent=2, sort_keys=True))
        elif not args.quiet:
            print(
                "EMIT OK: "
                f"{FIXTURE_RELPATH} sha256={sha256_bytes(text.encode('utf-8'))} "
                f"captures={info['captures']} windows={info['windows']}"
            )
        return 0

    errors: List[str] = []
    fixture: Optional[Dict[str, Any]] = None
    if not fixture_path.is_file():
        errors.append(f"missing fixture: {FIXTURE_RELPATH}")
    else:
        raw = fixture_path.read_bytes()
        try:
            fixture = json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"fixture JSON parse failed: {exc}")
        if fixture is not None:
            if raw.decode("utf-8") != canonical_json_text(fixture):
                errors.append("fixture is not canonical JSON text")
            errors.extend(validate_fixture_internal(root, fixture))

    regenerated = False
    if goldens_dir is not None and fixture is not None:
        try:
            rebuilt = build_fixture(root, goldens_dir)
            regenerated = True
            if canonical_json_text(rebuilt) != fixture_path.read_text(encoding="utf-8"):
                errors.append("fixture differs from regenerated p89 source extraction")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"source extraction failed: {exc}")

    if errors:
        if args.json:
            print(json.dumps({"ok": False, "errors": errors}, indent=2, sort_keys=True))
        else:
            for error in errors:
                print(f"FAIL: {error}", file=sys.stderr)
        return 1

    info = summarize_fixture(fixture)
    info["source_regenerated"] = regenerated
    info["ok"] = True
    if args.json:
        print(json.dumps(info, indent=2, sort_keys=True))
    elif not args.quiet:
        print(
            "PASS: "
            f"schema={info['schema']} captures={info['captures']} "
            f"windows={info['windows']} source_goldens={info['source_goldens']} "
            f"derived_traces={info['derived_traces']} "
            f"localization_pins={info['localization_pins']} "
            f"localization_observations={info['localization_observations']} "
            f"observations={info['observations']} "
            f"source_regenerated={'yes' if regenerated else 'no'} "
            f"fixture_sha256={info['fixture_sha256']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
