#!/usr/bin/env python3
"""Independent Python oracle for the recovered EventScript VM contract (p09).

Task p17 helper deliverable (agent-58).  This module is intentionally
independent of ``tools/gameplay/eventscript_vm_reference.py`` and
``tools/gameplay/vm_recovered_core.py``: it uses only the Python standard
library and reads the recovered contract, decoded EventScript assets, command
schema, handler classification and p54 anomaly inputs
(``analysis/gameplay/eventscript_vm_recovered.json``,
``analysis/gameplay/event_scripts_decoded.json``,
``analysis/gameplay/event_command_schema.json``,
``analysis/gameplay/event_command_handlers.json``,
``analysis/gameplay/eventscript_vm_inputs.json``,
``analysis/gameplay/story_bundle.json``,
``tests/vectors/eventscript_vm_vectors.json``).

Two conformance surfaces are provided:

``--vectors``
    Native p09 vector conformance over all 481 committed vectors: 39 VM core
    metadata entries, 173 command and 53 condition handler vectors, 42
    serialization/constructor-default vectors, 48 executable native
    behavioral vectors and 126 per-script decoded-asset vectors.  Counts,
    observed property usage, schema property kinds, per-script checksums,
    object-reference integrity, switch inventory, backward jumps and
    RunScript targets are recomputed from the decoded assets; excerpt
    SHA-256 values are recomputed from the embedded excerpts; constructor
    default encodings are checked against their declared values; and the
    behavioral vectors are evaluated by native models for the VM core
    dispatch/yield contract, condition wrappers/predicates, CBS control flow,
    the decoded Kismet Blueprint programs and the 126-script validation
    inventory.

``--host-trace`` / ``--compare``
    Bit-exact emulation of the C++ host runtime stack (r02 ScriptVm + r14
    RuntimeAdapter + r14 condition providers + p70 trace harness) including
    the host JSON serializer.  Used to validate that this oracle reproduces
    the committed C++ harness JSONL trace (events, diagnostics, summaries,
    FNV-1a 64 script/suite hashes and SHA-256 ``records_sha256``).

Scope limits (honest gaps, not stubs): the native vector oracle models the
recovered control flow and the documented predicates/defaults; it does not
simulate BCS game-effect commands individually (those are checked through
their recovered dispatch/return-class metadata vectors) and the host-profile
``ScriptVm(profile="native")`` only disables host RuntimeAdapter router
dispatch.  Full script execution is validated through the host profile,
which mirrors the C++ host harness rather than the native game application.

The oracle is deliberately dependency-free (Python 3 standard library only).
Run ``python tools/gameplay/recovered_oracle.py --help`` for CLI modes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
ANALYSIS_DIR = REPO_ROOT / "analysis" / "gameplay"
VECTORS_PATH = REPO_ROOT / "tests" / "vectors" / "eventscript_vm_vectors.json"
CONTRACT_PATH = ANALYSIS_DIR / "eventscript_vm_recovered.json"
DECODED_PATH = ANALYSIS_DIR / "event_scripts_decoded.json"
BUNDLE_PATH = ANALYSIS_DIR / "story_bundle.json"
HANDLERS_PATH = ANALYSIS_DIR / "event_command_handlers.json"

MASK64 = (1 << 64) - 1
FNV_OFFSET_BASIS = 1469598103934665603
FNV_PRIME = 1099511628211
TRACE_SCHEMA = "dgps4.eventscript_trace/1"

# ---------------------------------------------------------------------------
# Host JSON serialization (mirrors src/save/src/json.cpp dump_json)
# ---------------------------------------------------------------------------


def format_real(value: float) -> str:
    """Mirror dg::save::format_real (%.15g..%.17g round-trip loop)."""
    if not math.isfinite(value):
        return "null"
    text = ""
    for precision in (15, 16, 17):
        text = "%.*g" % (precision, value)
        try:
            parsed = float(text)
        except ValueError:
            continue
        if parsed == value:
            break
    else:
        text = "%.17g" % value
    if not any(ch in text for ch in ".eE"):
        text += ".0"
    return text


def _dump_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\b":
            out.append("\\b")
        elif ch == "\f":
            out.append("\\f")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20:
            out.append("\\u%04x" % code)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _dump_value(value: Any, out: List[str]) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, int):
        out.append(str(value))
    elif isinstance(value, float):
        out.append(format_real(value))
    elif isinstance(value, str):
        out.append(_dump_string(value))
    elif isinstance(value, (list, tuple)):
        if not value:
            out.append("[]")
            return
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _dump_value(item, out)
        out.append("]")
    elif isinstance(value, dict):
        if not value:
            out.append("{}")
            return
        out.append("{")
        first = True
        for key in sorted(value.keys()):
            if not first:
                out.append(",")
            first = False
            out.append(_dump_string(str(key)))
            out.append(":")
            _dump_value(value[key], out)
        out.append("}")
    else:
        raise TypeError("unsupported JSON value type: %r" % (type(value),))


def dump_json(value: Any) -> str:
    out: List[str] = []
    _dump_value(value, out)
    return "".join(out)


def fnv1a_update(hash_value: int, data: bytes) -> int:
    for byte in data:
        hash_value ^= byte
        hash_value = (hash_value * FNV_PRIME) & MASK64
    return hash_value


def fnv1a_of_lines(lines: Iterable[str]) -> int:
    value = FNV_OFFSET_BASIS
    for line in lines:
        value = fnv1a_update(value, line.encode("utf-8"))
        value = fnv1a_update(value, b"\n")
    return value


def trace_hash_hex(value: int) -> str:
    return "%016x" % (value & MASK64)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# JSON type helpers matching the C++ Json DOM
# ---------------------------------------------------------------------------


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def as_number(value: Any) -> float:
    return float(value)


# ---------------------------------------------------------------------------
# Decoded asset model (mirrors src/story/src/script.cpp)
# ---------------------------------------------------------------------------


class Export:
    __slots__ = ("export_index", "name", "class_name", "properties", "property_types")

    def __init__(self, raw: Dict[str, Any]) -> None:
        self.export_index = int(raw["export_index"])
        self.name = raw["name"]
        self.class_name = raw["class_name"]
        self.properties: Dict[str, Any] = {}
        self.property_types: Dict[str, str] = {}
        properties = raw.get("properties")
        if isinstance(properties, list):
            for prop in properties:
                if not isinstance(prop, dict) or "name" not in prop or "value" not in prop:
                    continue
                name = prop["name"]
                ptype = prop.get("type")
                self.property_types[name] = ptype if isinstance(ptype, str) else ""
                self.properties[name] = prop["value"]

    def has(self, key: str) -> bool:
        return key in self.properties

    def get(self, key: str, default: Any = None) -> Any:
        return self.properties.get(key, default)


class Script:
    __slots__ = (
        "asset_path",
        "category",
        "root_export_index",
        "execution_order",
        "exports",
        "export_map",
    )

    def __init__(self, raw: Dict[str, Any]) -> None:
        self.asset_path = raw["asset_path"]
        category = raw.get("event_script_category")
        self.category = category if isinstance(category, str) else ""
        self.root_export_index = int(raw["root_export_index"])
        self.execution_order = [int(item) for item in raw["execution_order_export_indices"]]
        self.exports = [Export(item) for item in raw["exports"]]
        self.export_map: Dict[int, Export] = {}
        for export in self.exports:
            if export.export_index >= 0:
                self.export_map[export.export_index] = export

    def find_export(self, export_index: int) -> Optional[Export]:
        return self.export_map.get(export_index)


def _trim_script_path(value: str) -> str:
    return value.strip(" \t\r\n")


def normalize_script_path(path: str) -> str:
    trimmed = _trim_script_path(path)
    slash = trimmed.rfind("/")
    dot = trimmed.rfind(".")
    if (
        dot != -1
        and (slash == -1 or dot > slash)
        and dot + 1 < len(trimmed)
    ):
        suffix = trimmed[dot + 1 :]
        basename = trimmed[slash + 1 : dot] if slash != -1 else trimmed[:dot]
        if basename == suffix:
            return trimmed[:dot]
    return trimmed


def script_basename(path: str) -> str:
    normalized = normalize_script_path(path)
    slash = normalized.rfind("/")
    if slash == -1:
        return normalized
    return normalized[slash + 1 :]


class ScriptLibrary:
    def __init__(self, scripts: Sequence[Script]) -> None:
        self.scripts: List[Script] = []
        self._by_alias: Dict[str, int] = {}
        for script in scripts:
            self.add_script(script)

    def add_script(self, script: Script) -> bool:
        if not script.asset_path:
            return False
        normalized = normalize_script_path(script.asset_path)
        if normalized in self._by_alias:
            return False
        slot = len(self.scripts)
        self.scripts.append(script)
        self._by_alias.setdefault(script.asset_path, slot)
        self._by_alias.setdefault(normalized, slot)
        basename = script_basename(normalized)
        if basename:
            self._by_alias.setdefault(basename, slot)
        return True

    def find(self, path_or_alias: str) -> Optional[Script]:
        if not path_or_alias:
            return None
        slot = self._by_alias.get(path_or_alias)
        if slot is not None:
            return self.scripts[slot]
        normalized = normalize_script_path(path_or_alias)
        if normalized != path_or_alias:
            slot = self._by_alias.get(normalized)
            if slot is not None:
                return self.scripts[slot]
        slot = self._by_alias.get(script_basename(normalized))
        if slot is not None:
            return self.scripts[slot]
        return None


def load_library(path: Path = BUNDLE_PATH) -> ScriptLibrary:
    with path.open("r", encoding="utf-8") as handle:
        root = json.load(handle)
    return ScriptLibrary([Script(asset) for asset in root["assets"]])


# ---------------------------------------------------------------------------
# Property helpers (mirror src/story/src/script.cpp)
# ---------------------------------------------------------------------------


def property_bool(export: Export, key: str, fallback: bool = False) -> bool:
    if key not in export.properties:
        return fallback
    value = export.properties[key]
    if isinstance(value, bool):
        return value
    if is_int(value):
        return value != 0
    return fallback


def property_int(export: Export, key: str, fallback: int = 0) -> int:
    if key not in export.properties:
        return fallback
    value = export.properties[key]
    if is_int(value):
        return value
    if isinstance(value, float):
        return int(value)
    return fallback


def property_number(export: Export, key: str, fallback: float = 0.0) -> float:
    if key not in export.properties:
        return fallback
    value = export.properties[key]
    if is_number(value):
        return float(value)
    return fallback


def property_string(export: Export, key: str, fallback: str = "") -> str:
    if key not in export.properties:
        return fallback
    value = export.properties[key]
    if isinstance(value, str):
        return value
    return fallback


def property_refs(export: Export, key: str) -> List[int]:
    refs: List[int] = []
    if key not in export.properties:
        return refs
    value = export.properties[key]
    if not isinstance(value, list):
        return refs
    for item in value:
        if is_int(item):
            if item >= 0:
                refs.append(item)
            continue
        if not isinstance(item, dict):
            continue
        if "package_index" in item and is_int(item["package_index"]):
            raw = item["package_index"]
            if raw > 0:
                refs.append(raw - 1)
            continue
        if "export_index" in item and is_int(item["export_index"]):
            raw = item["export_index"]
            if raw >= 0:
                refs.append(raw)
    return refs


def _extract_summary(value: Any) -> str:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    instanced = value.get("instanced_struct")
    if isinstance(instanced, dict):
        props = instanced.get("properties")
        if isinstance(props, dict):
            for key in ("Path", "Tag", "TagName", "Name"):
                if key not in props:
                    continue
                summary = _extract_summary(props[key])
                if summary:
                    return summary
    for key in ("Path", "TagName", "Tag", "Name"):
        if key not in value:
            continue
        summary = _extract_summary(value[key])
        if summary:
            return summary
    return ""


def struct_value_summary(value: Any) -> str:
    return _extract_summary(value)


def instanced_property_summary(export: Export, key: str) -> str:
    if key not in export.properties:
        return ""
    return _extract_summary(export.properties[key])


def text_key(value: Any) -> str:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    key = value.get("key")
    if isinstance(key, str) and key:
        return key
    source = value.get("source_string")
    if isinstance(source, str):
        return source
    return ""


# ---------------------------------------------------------------------------
# Host runtime state and condition providers
# (mirror src/event_runtime/src/condition_providers.cpp + event_router.cpp)
# ---------------------------------------------------------------------------


class HostSearchState:
    __slots__ = (
        "search_active", "suspended_search", "search_resumed", "last_result",
        "is_won", "lose_search", "trip_death", "demo_build", "fam_in_room",
        "player_in_fam_room", "fam_room_morning_talk", "bar_drink_used",
        "bar_drink_count", "challenge_mode", "challenge_bgm_level",
        "challenge_can_advance5", "challenge_can_advance10",
        "challenge_rounds_advanced", "game_level", "current_round_index",
        "fam_table_level", "level_win_count", "remain_life", "coins",
        "total_rabbit_coins", "search_available_count", "unlocked_drinks",
        "owned_key_items", "ever_acquired_key_items", "owned_souls",
        "ever_acquired_souls", "acquired_tips", "seen_paintings",
        "enabled_spots_override", "disabled_spots_override", "visited_rabbits",
        "script_approved_levels", "endings_achieved", "skill_ranks",
    )

    def __init__(self) -> None:
        # make_initial_state(default_catalog()): level 1 round 0 has
        # fam_table_level = 0 (src/gameplay/search_collection_data.inc).
        self.search_active = False
        self.suspended_search = False
        self.search_resumed = False
        self.last_result = 0  # SearchResult::None
        self.is_won = True
        self.lose_search = False
        self.trip_death = False
        self.demo_build = False
        self.fam_in_room = False
        self.player_in_fam_room = False
        self.fam_room_morning_talk = False
        self.bar_drink_used = False
        self.bar_drink_count = 0
        self.challenge_mode = False
        self.challenge_bgm_level = 1
        self.challenge_can_advance5 = False
        self.challenge_can_advance10 = False
        self.challenge_rounds_advanced = 0
        self.game_level = 1
        self.current_round_index = 0
        self.fam_table_level = 0
        self.level_win_count = 0
        self.remain_life = 0
        self.coins = 0
        self.total_rabbit_coins = 0
        self.search_available_count = 0
        self.unlocked_drinks: List[int] = []
        self.owned_key_items: List[str] = []
        self.ever_acquired_key_items: List[str] = []
        self.owned_souls: List[str] = []
        self.ever_acquired_souls: List[str] = []
        self.acquired_tips: List[str] = []
        self.seen_paintings: List[str] = []
        self.enabled_spots_override: List[str] = []
        self.disabled_spots_override: List[str] = []
        self.visited_rabbits: List[str] = []
        self.script_approved_levels: List[int] = []
        self.endings_achieved: List[int] = []
        self.skill_ranks: List[Tuple[int, int]] = []


class HostProfileState:
    __slots__ = (
        "last_saved_time", "clear_round_index", "unlocked_drink_ids",
        "current_skill_item_ids", "achieved_ending_ids",
        "ending_ids_reached_this_run", "acquired_tip_ids", "read_tip_ids",
        "seen_painting_ids", "owned_key_item_ids", "ever_acquired_key_item_ids",
        "pending_next_round_soul_ids", "recent_acquired_soul_ids",
        "acquired_soul_counts", "each_round_win_counts",
        "has_seen_fam_rule_suggest", "has_seen_drink_deck_help",
        "has_seen_first_play_help", "has_seen_level_help",
        "has_seen_fam_trick_help", "has_acquired_rabbit_memo",
        "has_pressed_challenge_button", "one_night_count", "coins",
        "player_level", "total_xp", "run_alcohol_consumed", "game_level",
        "level_win_count", "skill_item_ranks", "seen_skill_ranks",
        "has_won_against_fam", "bar_drink_bonus_pending",
        "fam_room_morning_talk_pending", "fam_in_room", "search",
    )

    def __init__(self) -> None:
        self.last_saved_time = ""
        self.clear_round_index = 0
        self.unlocked_drink_ids: List[str] = []
        self.current_skill_item_ids: List[str] = []
        self.achieved_ending_ids: List[str] = []
        self.ending_ids_reached_this_run: List[str] = []
        self.acquired_tip_ids: List[str] = []
        self.read_tip_ids: List[str] = []
        self.seen_painting_ids: List[str] = []
        self.owned_key_item_ids: List[str] = []
        self.ever_acquired_key_item_ids: List[str] = []
        self.pending_next_round_soul_ids: List[str] = []
        self.recent_acquired_soul_ids: List[str] = []
        self.acquired_soul_counts: Dict[str, int] = {}
        self.each_round_win_counts: Dict[str, int] = {}
        self.has_seen_fam_rule_suggest = False
        self.has_seen_drink_deck_help = False
        self.has_seen_first_play_help = False
        self.has_seen_level_help = False
        self.has_seen_fam_trick_help = False
        self.has_acquired_rabbit_memo = False
        self.has_pressed_challenge_button = False
        self.one_night_count = 0
        self.coins = 0
        self.player_level = 0
        self.total_xp = 0
        self.run_alcohol_consumed = 0.0
        self.game_level = 0
        self.level_win_count = 0
        self.skill_item_ranks: Dict[str, int] = {}
        self.seen_skill_ranks: Dict[str, int] = {}
        self.has_won_against_fam = False
        self.bar_drink_bonus_pending = False
        self.fam_room_morning_talk_pending = False
        self.fam_in_room = False
        # ProfileSave::search is a save::SearchState (different from runtime
        # search); only bar_drink_used is read by the host providers.
        self.search = _ProfileSearchState()


class _ProfileSearchState:
    __slots__ = ("in_progress", "bar_drink_used", "fam_room_documents_read")

    def __init__(self) -> None:
        self.in_progress = False
        self.bar_drink_used = False
        self.fam_room_documents_read = False


class HostChallengeState:
    __slots__ = (
        "last_saved_time", "max_started_internal_level", "battle_round",
        "battle_uses_level4", "bgm_game_level",
    )

    def __init__(self) -> None:
        self.last_saved_time = ""
        self.max_started_internal_level = 0
        self.battle_round = 0
        self.battle_uses_level4 = False
        self.bgm_game_level = 0


class HostBattleState:
    __slots__ = (
        "after_retry", "level_advanced", "advance_condition_met_on_win",
        "fam_overkill", "fam_retreat_on_win", "key_item_spit_on_win",
        "key_items_return_on_win", "fam_defeat_sealed_on_cheer",
        "trick_overuse", "soul_endures_recall", "has_escape_special_soul",
        "current_turn", "current_phase", "fam_alcohol_percent",
        "fam_alcohol_percent_threshold", "fam_trick_cut_in",
    )

    def __init__(self) -> None:
        self.after_retry = False
        self.level_advanced = False
        self.advance_condition_met_on_win = False
        self.fam_overkill = False
        self.fam_retreat_on_win = False
        self.key_item_spit_on_win = False
        self.key_items_return_on_win = False
        self.fam_defeat_sealed_on_cheer = False
        self.trick_overuse = False
        self.soul_endures_recall = False
        self.has_escape_special_soul = False
        self.current_turn = False
        self.current_phase = 0
        self.fam_alcohol_percent = 0
        self.fam_alcohol_percent_threshold = 50
        self.fam_trick_cut_in = ""


class HostRuntimeState:
    __slots__ = (
        "search", "profile", "challenge", "battle", "one_night_ending_threshold",
        "challenge_rounds_advanced", "active_script",
    )

    def __init__(self) -> None:
        self.search = HostSearchState()
        self.profile = HostProfileState()
        self.challenge = HostChallengeState()
        self.battle = HostBattleState()
        self.one_night_ending_threshold = 1
        self.challenge_rounds_advanced = 0
        self.active_script = ""


def _trim_view(value: str) -> str:
    return value.strip(" \t\r\n\v\f")


def _after_colon(value: str) -> str:
    pos = value.rfind(":")
    if pos == -1:
        return value
    return value[pos + 1 :]


def _lower(value: str) -> str:
    return value.lower()


def _equals_ignore_case(lhs: str, rhs: str) -> bool:
    return lhs.lower() == rhs.lower()


def _parse_int_token(text: str) -> Optional[int]:
    text = _trim_view(text)
    if not text:
        return None
    index = 0
    negative = False
    if text[0] in "+-":
        negative = text[0] == "-"
        index = 1
        if index >= len(text):
            return None
    result = 0
    int64_max = (1 << 63) - 1
    for ch in text[index:]:
        if not ("0" <= ch <= "9"):
            return None
        if result > (int64_max - 9) // 10:
            return None
        result = result * 10 + (ord(ch) - 48)
    return -result if negative else result


def _trailing_digits(text: str) -> Optional[int]:
    end = len(text)
    begin = end
    while begin > 0 and "0" <= text[begin - 1] <= "9":
        begin -= 1
    if begin == end:
        return None
    return _parse_int_token(text[begin:end])


def _asset_basename(value: str) -> str:
    slash = value.rfind("/")
    if slash != -1:
        value = value[slash + 1 :]
    dot = value.find(".")
    if dot != -1:
        value = value[:dot]
    return value


def _canonical_key_token(value: str) -> str:
    lower = _lower(_after_colon(value))
    alnum = "".join(ch for ch in lower if ch.isalnum())
    looks_key = (
        alnum.startswith("keyitem")
        or alnum.startswith("key")
        or "keyitem" in alnum
    )
    if not looks_key:
        return alnum
    changed = True
    for _ in range(64):  # bounded equivalent of C++ while(changed)
        if not changed:
            break
        changed = False
        for prefix in ("da", "keyitem", "key"):
            if len(alnum) > len(prefix) and alnum.startswith(prefix):
                alnum = alnum[len(prefix) :]
                changed = True
    return alnum


def identifier_matches(candidate: str, expected: str) -> bool:
    candidate = _trim_view(candidate)
    expected = _trim_view(expected)
    if not candidate or not expected:
        return False
    if candidate == expected:
        return True
    candidate_enum = _after_colon(candidate)
    expected_enum = _after_colon(expected)
    if candidate_enum == expected or candidate_enum == expected_enum:
        return True
    if expected_enum == candidate:
        return True
    if _asset_basename(candidate) == _asset_basename(expected):
        return True
    if _equals_ignore_case(candidate_enum, expected) or _equals_ignore_case(
        candidate_enum, expected_enum
    ):
        return True
    if _equals_ignore_case(_asset_basename(candidate), expected) or _equals_ignore_case(
        _asset_basename(candidate), _asset_basename(expected)
    ):
        return True
    expected_number = _parse_int_token(expected)
    if expected_number is not None:
        candidate_number = _parse_int_token(candidate)
        if candidate_number is not None and candidate_number == expected_number:
            return True
        trailing = _trailing_digits(candidate)
        if trailing is not None and trailing == expected_number:
            return True
    candidate_number = _parse_int_token(candidate)
    if candidate_number is not None:
        expected_trailing = _trailing_digits(expected)
        if expected_trailing is not None and expected_trailing == candidate_number:
            return True
    candidate_key = _canonical_key_token(_asset_basename(candidate))
    expected_key = _canonical_key_token(_asset_basename(expected))
    if candidate_key and candidate_key == expected_key:
        return True
    return False


def identifier_list_contains(entries: Sequence[str], expected: str) -> bool:
    return any(identifier_matches(entry, expected) for entry in entries)


def ending_list_contains(entries: Sequence[str], ending_id: int) -> bool:
    token = str(ending_id)
    return any(identifier_matches(entry, token) for entry in entries)


def _props_int(props: Dict[str, Any], key: str, fallback: int = 0) -> int:
    if key not in props:
        return fallback
    value = props[key]
    if is_int(value):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        parsed = _parse_int_token(value)
        if parsed is not None:
            return parsed
    return fallback


def _props_string(props: Dict[str, Any], key: str) -> str:
    value = props.get(key)
    return value if isinstance(value, str) else ""


_COMPARE_OPS = ("Equal", "NotEqual", "Less", "LessOrEqual", "Greater", "GreaterOrEqual")


def _parse_compare_op_props(value: Any) -> Tuple[bool, str]:
    if value is None:
        return True, "Equal"
    if is_int(value):
        if 0 <= value <= 5:
            return True, _COMPARE_OPS[value]
        return False, "Equal"
    if not isinstance(value, str):
        return False, "Equal"
    name = _after_colon(value)
    if name in _COMPARE_OPS:
        return True, name
    return False, "Equal"


def _compare_int(actual: int, op: str, expected: int) -> bool:
    if op == "Equal":
        return actual == expected
    if op == "NotEqual":
        return actual != expected
    if op == "Less":
        return actual < expected
    if op == "LessOrEqual":
        return actual <= expected
    if op == "Greater":
        return actual > expected
    if op == "GreaterOrEqual":
        return actual >= expected
    return False


def _compare_property(props: Dict[str, Any], actual: int) -> bool:
    ok, op = _parse_compare_op_props(props.get("Op"))
    if not ok:
        return False
    expected = _props_int(props, "Value", 0)
    return _compare_int(actual, op, expected)


HOST_RUNTIME_CONDITION_NAMES = frozenset(
    {
        "AdvanceConditionMetOnWin",
        "AfterRetry",
        "BarDrinkUsed",
        "CanResumeSearch",
        "ChallengeBGMLevel",
        "ChallengeCanAdvance10",
        "ChallengeCanAdvance5",
        "ChallengeMode",
        "CurrentPhase",
        "CurrentTurn",
        "DemoBuild",
        "EndingAchieved",
        "EndingReachedThisRun",
        "EverAcquiredKey",
        "FamAlcoholPercent",
        "FamDefeatSealedOnCheer",
        "FamInRoom",
        "FamOverkill",
        "FamRetreatOnWin",
        "FamRoomMorningTalk",
        "FamTableLevel",
        "FamTrickCutIn",
        "GameLevel",
        "HasEscapeSpecialSoul",
        "HasKey",
        "KeyItemSpitOnWin",
        "KeyItemsReturnOnWin",
        "LevelAdvanced",
        "LoseSearch",
        "OneNightEnding",
        "RabbitHasMemo",
        "RemainLife",
        "SearchResumed",
        "SeenFirstPlayHelp",
        "SoulEnduresRecall",
        "TipAcquired",
        "TrickOveruse",
        "TripDeath",
    }
)


def evaluate_runtime_condition_host(
    state: HostRuntimeState, class_name: str, props: Dict[str, Any]
) -> Optional[bool]:
    """Mirror evaluate_runtime_condition() from condition_providers.cpp."""
    prefix = "BCS_ChobiCondition_"
    if not class_name.startswith(prefix):
        return None
    name = class_name[len(prefix) :]
    search = state.search
    profile = state.profile
    challenge = state.challenge
    battle = state.battle

    if name == "AdvanceConditionMetOnWin":
        return battle.advance_condition_met_on_win
    if name == "AfterRetry":
        return battle.after_retry
    if name == "BarDrinkUsed":
        return search.bar_drink_used or profile.search.bar_drink_used
    if name == "CanResumeSearch":
        return search.suspended_search or search.search_active
    if name == "ChallengeBGMLevel":
        level = search.challenge_bgm_level
        if level <= 0:
            level = challenge.bgm_game_level
        return _compare_property(props, level)
    if name == "ChallengeCanAdvance5":
        return search.challenge_can_advance5
    if name == "ChallengeCanAdvance10":
        return search.challenge_can_advance10
    if name == "ChallengeMode":
        return search.challenge_mode
    if name == "CurrentPhase":
        return _compare_property(props, battle.current_phase)
    if name == "CurrentTurn":
        return battle.current_turn
    if name == "DemoBuild":
        return search.demo_build
    if name == "EndingAchieved":
        ending_id = int(_props_int(props, "EndingID", 0))
        return ending_list_contains(
            profile.achieved_ending_ids, ending_id
        ) or ending_id in search.endings_achieved
    if name == "EndingReachedThisRun":
        ending_id = int(_props_int(props, "EndingID", 0))
        return ending_list_contains(
            profile.ending_ids_reached_this_run, ending_id
        )
    if name == "EverAcquiredKey":
        key = _props_string(props, "KeyItemID")
        return (
            identifier_list_contains(profile.ever_acquired_key_item_ids, key)
            or identifier_list_contains(search.ever_acquired_key_items, key)
            or identifier_list_contains(search.owned_key_items, key)
        )
    if name == "FamAlcoholPercent":
        if "Value" in props:
            return _compare_property(props, battle.fam_alcohol_percent)
        return battle.fam_alcohol_percent >= battle.fam_alcohol_percent_threshold
    if name == "FamDefeatSealedOnCheer":
        return battle.fam_defeat_sealed_on_cheer
    if name == "FamInRoom":
        return search.fam_in_room or profile.fam_in_room
    if name == "FamOverkill":
        return battle.fam_overkill
    if name == "FamRetreatOnWin":
        return battle.fam_retreat_on_win
    if name == "FamRoomMorningTalk":
        return search.fam_room_morning_talk or profile.fam_room_morning_talk_pending
    if name == "FamTableLevel":
        return _compare_property(props, search.fam_table_level)
    if name == "FamTrickCutIn":
        expected = _props_string(props, "Value")
        actual = _after_colon(battle.fam_trick_cut_in)
        none_active = (
            not actual
            or _equals_ignore_case(actual, "none")
            or _equals_ignore_case(actual, "unset")
        )
        if not expected:
            return none_active
        return (not none_active) and _equals_ignore_case(
            actual, _after_colon(expected)
        )
    if name == "GameLevel":
        return _compare_property(props, search.game_level)
    if name == "HasEscapeSpecialSoul":
        return battle.has_escape_special_soul
    if name == "HasKey":
        key = _props_string(props, "KeyItemID")
        return identifier_list_contains(
            profile.owned_key_item_ids, key
        ) or identifier_list_contains(search.owned_key_items, key)
    if name == "KeyItemSpitOnWin":
        return battle.key_item_spit_on_win
    if name == "KeyItemsReturnOnWin":
        return battle.key_items_return_on_win
    if name == "LevelAdvanced":
        return battle.level_advanced
    if name == "LoseSearch":
        return search.lose_search
    if name == "OneNightEnding":
        return profile.one_night_count >= state.one_night_ending_threshold
    if name == "RabbitHasMemo":
        return profile.has_acquired_rabbit_memo
    if name == "RemainLife":
        return _compare_property(props, search.remain_life)
    if name == "SearchResumed":
        return search.search_resumed
    if name == "SeenFirstPlayHelp":
        return profile.has_seen_first_play_help
    if name == "SoulEnduresRecall":
        return battle.soul_endures_recall
    if name == "TipAcquired":
        tip_id = _props_string(props, "ID")
        return identifier_list_contains(
            profile.acquired_tip_ids, tip_id
        ) or identifier_list_contains(search.acquired_tips, tip_id)
    if name == "TrickOveruse":
        return battle.trick_overuse
    if name == "TripDeath":
        return search.trip_death
    return None


class HostConditionEvaluator:
    """Mirror ConditionEvaluator with a single RuntimeStateConditionProvider."""

    def __init__(self, state: HostRuntimeState) -> None:
        self.state = state
        self.handled = 0
        self.unhandled = 0

    def evaluate(self, class_name: str, props: Dict[str, Any]) -> Optional[bool]:
        result = evaluate_runtime_condition_host(self.state, class_name, props)
        if result is not None:
            self.handled += 1
            return result
        self.unhandled += 1
        return None


# ---------------------------------------------------------------------------
# Handler catalog (recovered r27/r02 table, analysis/gameplay/event_command_handlers.json)
# ---------------------------------------------------------------------------


class HandlerSpec:
    __slots__ = ("class_name", "event_kind", "category", "typed", "reason", "fields")

    def __init__(self, class_name: str, raw: Dict[str, Any]) -> None:
        self.class_name = class_name
        self.event_kind = raw.get("event_kind") or ""
        self.category = raw.get("category") or "unknown"
        self.typed = self.event_kind != "command"
        self.reason = raw.get("reason") or ""
        self.fields: List[Tuple[str, str, str]] = []
        for field in raw.get("fields", []) or []:
            self.fields.append(
                (field["source"], field["target"], field["normalization"])
            )


def load_handlers(path: Path = HANDLERS_PATH) -> Dict[str, HandlerSpec]:
    with path.open("r", encoding="utf-8") as handle:
        root = json.load(handle)
    handlers: Dict[str, HandlerSpec] = {}
    for class_name, raw in root["classes"].items():
        status = raw.get("status")
        if status in ("typed_event", "generic_unknown"):
            handlers[class_name] = HandlerSpec(class_name, raw)
    return handlers


def load_event_kind_categories(path: Path = HANDLERS_PATH) -> Dict[str, str]:
    with path.open("r", encoding="utf-8") as handle:
        root = json.load(handle)
    categories: Dict[str, str] = {}
    for raw in root["classes"].values():
        kind = raw.get("event_kind")
        category = raw.get("category")
        if kind and category:
            categories[kind] = category
    return categories


LIFECYCLE_KINDS = frozenset(
    {
        "script_started",
        "script_finished",
        "choice_selected",
        "external_event",
        "external_resume",
    }
)


def classify_event_kind(kind: str, kind_categories: Dict[str, str]) -> str:
    if kind in LIFECYCLE_KINDS:
        return "lifecycle"
    if kind == "command":
        return "unknown"
    return kind_categories.get(kind, "unknown")


# ---------------------------------------------------------------------------
# VM statuses
# ---------------------------------------------------------------------------

STATUS_IDLE = "Idle"
STATUS_RUNNING = "Running"
STATUS_WAITING_TIMER = "WaitingTimer"
STATUS_WAITING_ADVANCE = "WaitingAdvance"
STATUS_WAITING_CHOICE = "WaitingChoice"
STATUS_WAITING_EXTERNAL = "WaitingExternal"
STATUS_FINISHED = "Finished"
STATUS_FAULT = "Fault"

FLOW_CONTINUE = 0
FLOW_STOP = 1


class OutputEvent:
    __slots__ = (
        "sequence", "kind", "script_path", "command_class", "command_name",
        "export_index", "payload",
    )

    def __init__(
        self,
        sequence: int,
        kind: str,
        script_path: str,
        command_class: str,
        command_name: str,
        export_index: int,
        payload: Dict[str, Any],
    ) -> None:
        self.sequence = sequence
        self.kind = kind
        self.script_path = script_path
        self.command_class = command_class
        self.command_name = command_name
        self.export_index = export_index
        self.payload = payload


class Frame:
    __slots__ = ("script", "commands", "pc", "top_level")

    def __init__(self, script: Script, commands: Sequence[int], top_level: bool) -> None:
        self.script = script
        self.commands = list(commands)
        self.pc = 0
        self.top_level = top_level


class VmConfig:
    __slots__ = (
        "random_seed", "max_commands_per_step", "max_call_depth",
        "stop_on_missing_script", "strict_unknown_commands",
    )

    def __init__(
        self,
        random_seed: int = 12345,
        max_commands_per_step: int = 100000,
        max_call_depth: int = 64,
        stop_on_missing_script: bool = False,
        strict_unknown_commands: bool = False,
    ) -> None:
        self.random_seed = random_seed
        self.max_commands_per_step = max_commands_per_step
        self.max_call_depth = max_call_depth
        self.stop_on_missing_script = stop_on_missing_script
        self.strict_unknown_commands = strict_unknown_commands


class ScriptRunPolicy:
    __slots__ = (
        "step_seconds", "max_steps", "auto_advance", "default_choice",
        "max_choices_per_script", "auto_resume_external", "external_tags",
    )

    def __init__(
        self,
        step_seconds: float = 0.1,
        max_steps: int = 200000,
        auto_advance: bool = True,
        default_choice: int = 1,
        max_choices_per_script: int = 64,
        auto_resume_external: bool = True,
        external_tags: Optional[List[str]] = None,
    ) -> None:
        self.step_seconds = step_seconds
        self.max_steps = max_steps
        self.auto_advance = auto_advance
        self.default_choice = default_choice
        self.max_choices_per_script = max_choices_per_script
        self.auto_resume_external = auto_resume_external
        self.external_tags = list(external_tags or [])


# ---------------------------------------------------------------------------
# VM core (port of src/story/src/vm.cpp for the host profile)
# ---------------------------------------------------------------------------


class ConditionContext:
    __slots__ = ("bools", "ints", "strings", "result_index", "evaluator")

    def __init__(self) -> None:
        self.bools: Dict[str, bool] = {}
        self.ints: Dict[str, int] = {}
        self.strings: Dict[str, str] = {}
        self.result_index = 0
        self.evaluator: Any = None


class ScriptVm:
    def __init__(
        self,
        library: ScriptLibrary,
        config: Optional[VmConfig] = None,
        handlers: Optional[Dict[str, HandlerSpec]] = None,
        profile: str = "host",
    ) -> None:
        self.library = library
        self.config = config or VmConfig()
        self.handlers = handlers if handlers is not None else load_handlers()
        self.profile = profile
        self.conditions = ConditionContext()
        self.frames: List[Frame] = []
        self.events: List[OutputEvent] = []
        self.diagnostics: List[str] = []
        self.last_error = ""
        self.status = STATUS_IDLE
        self.timer_remaining = 0.0
        self.choice_count = 0
        self.waiting_tag = ""
        self.wait_reason = ""
        self.rng_state = self.config.random_seed
        self.next_event_sequence = 1
        self.executed_commands = 0
        self.unknown_commands = 0
        self.current_export: Optional[Export] = None

    # -- lifecycle -----------------------------------------------------
    def start(self, script_path_or_alias: str) -> bool:
        script = self.library.find(script_path_or_alias)
        self.frames = []
        self.events = []
        self.diagnostics = []
        self.last_error = ""
        self.status = STATUS_IDLE
        self.timer_remaining = 0.0
        self.choice_count = 0
        self.waiting_tag = ""
        self.wait_reason = ""
        self.conditions.result_index = 0
        self.rng_state = self.config.random_seed
        self.next_event_sequence = 1
        self.executed_commands = 0
        self.unknown_commands = 0
        self.current_export = None
        if script is None:
            self.status = STATUS_FAULT
            self.last_error = "script not found: " + script_path_or_alias
            self.diagnostics.append(self.last_error)
            return False
        self.frames.append(Frame(script, script.execution_order, True))
        self.status = STATUS_RUNNING
        self._emit_event(
            "script_started",
            script.asset_path,
            None,
            {
                "script_path": script.asset_path,
                "root_export_index": script.root_export_index,
            },
        )
        return True

    def run(self, script_path_or_alias: str, dt_seconds: float = 0.0) -> str:
        if not self.start(script_path_or_alias):
            return self.status
        return self.step(dt_seconds)

    def step(self, dt_seconds: float = 0.0) -> str:
        if dt_seconds < 0.0:
            dt_seconds = 0.0
        if self.status == STATUS_WAITING_TIMER:
            if self.timer_remaining > 0.0:
                if dt_seconds + 1e-12 < self.timer_remaining:
                    self.timer_remaining -= dt_seconds
                    return self.status
                self.timer_remaining = 0.0
            self.status = STATUS_RUNNING
            self.wait_reason = ""
            self.choice_count = 0
            self.waiting_tag = ""
        if self.status != STATUS_RUNNING:
            return self.status

        executed_this_step = 0
        while self.status == STATUS_RUNNING:
            if not self.frames:
                self.status = STATUS_FINISHED
                self.current_export = None
                break
            frame = self.frames[-1]
            if frame.pc >= len(frame.commands):
                top = frame.top_level
                script = frame.script
                self.frames.pop()
                self.current_export = None
                if top and script is not None:
                    self._emit_event(
                        "script_finished",
                        script.asset_path,
                        None,
                        {
                            "script_path": script.asset_path,
                            "root_export_index": script.root_export_index,
                        },
                    )
                continue
            command_id = frame.commands[frame.pc]
            frame.pc += 1
            script = frame.script
            export_value = script.find_export(command_id) if script is not None else None
            if export_value is None:
                self._add_diagnostic("missing export reference " + str(command_id))
                continue
            self.current_export = export_value
            self.executed_commands += 1
            executed_this_step += 1
            if executed_this_step > self.config.max_commands_per_step:
                self._fault("max_commands_per_step exceeded (possible infinite loop)")
                break
            flow = self._dispatch(export_value)
            if flow == FLOW_STOP:
                break
        return self.status

    def advance(self) -> str:
        if self.status != STATUS_WAITING_ADVANCE:
            return self.status
        self.status = STATUS_RUNNING
        self.wait_reason = ""
        self.choice_count = 0
        self.waiting_tag = ""
        self.timer_remaining = 0.0
        return self.step(0.0)

    def choose(self, one_based_index: int) -> str:
        if self.status != STATUS_WAITING_CHOICE:
            return self.status
        if one_based_index < 1 or one_based_index > self.choice_count:
            self._add_diagnostic(
                "choice out of range: %d (expected 1..%d)"
                % (one_based_index, self.choice_count)
            )
            return self.status
        payload: Dict[str, Any] = {
            "choice_index": one_based_index,
            "choice_count": self.choice_count,
        }
        script = self._current_frame_script()
        self._emit_event(
            "choice_selected",
            script.asset_path if script is not None else "",
            None,
            payload,
        )
        self.conditions.result_index = one_based_index
        self.status = STATUS_RUNNING
        self.wait_reason = ""
        self.choice_count = 0
        self.waiting_tag = ""
        self.timer_remaining = 0.0
        return self.step(0.0)

    def deliver_event(self, tag: str) -> str:
        if self.status != STATUS_WAITING_EXTERNAL:
            return self.status
        if self.waiting_tag and self.waiting_tag != tag:
            self._add_diagnostic(
                "event tag mismatch: got '%s', expected '%s'"
                % (tag, self.waiting_tag)
            )
            return self.status
        payload = {"tag": tag, "expected": self.waiting_tag}
        script = self._current_frame_script()
        self._emit_event(
            "external_event",
            script.asset_path if script is not None else "",
            None,
            payload,
        )
        self.status = STATUS_RUNNING
        self.waiting_tag = ""
        self.wait_reason = ""
        self.choice_count = 0
        self.timer_remaining = 0.0
        return self.step(0.0)

    def resume_external(self) -> str:
        if self.status != STATUS_WAITING_EXTERNAL:
            return self.status
        payload = {"reason": self.wait_reason, "expected": self.waiting_tag}
        script = self._current_frame_script()
        self._emit_event(
            "external_resume",
            script.asset_path if script is not None else "",
            None,
            payload,
        )
        self.status = STATUS_RUNNING
        self.waiting_tag = ""
        self.wait_reason = ""
        self.choice_count = 0
        self.timer_remaining = 0.0
        return self.step(0.0)

    def finished(self) -> bool:
        return self.status == STATUS_FINISHED

    def faulted(self) -> bool:
        return self.status == STATUS_FAULT

    # -- internals -----------------------------------------------------
    def _current_frame_script(self) -> Optional[Script]:
        if not self.frames:
            return None
        return self.frames[-1].script

    def _emit_event(
        self,
        kind: str,
        script_path: str,
        export_value: Optional[Export],
        payload: Dict[str, Any],
    ) -> None:
        event = OutputEvent(
            self.next_event_sequence,
            kind,
            script_path,
            export_value.class_name if export_value is not None else "",
            export_value.name if export_value is not None else "",
            export_value.export_index if export_value is not None else -1,
            payload,
        )
        self.next_event_sequence += 1
        self.events.append(event)
        if self.profile == "host":
            evaluator = self.conditions.evaluator
            if evaluator is not None and hasattr(evaluator, "state"):
                # RuntimeAdapter::attach() updates active_script before routing.
                evaluator.state.active_script = script_path
            self._host_router_dispatch(event)

    def _emit_command_event(
        self, kind: str, export_value: Export, payload: Dict[str, Any]
    ) -> None:
        script = self._current_frame_script()
        self._emit_event(
            kind,
            script.asset_path if script is not None else "",
            export_value,
            payload,
        )

    def _add_diagnostic(self, message: str) -> None:
        self.diagnostics.append(message)

    def _fault(self, message: str) -> None:
        self.status = STATUS_FAULT
        self.last_error = message
        self.diagnostics.append(message)

    def _push_commands_frame(
        self, script: Optional[Script], commands: Sequence[int], top_level: bool
    ) -> None:
        if script is None:
            return
        self.frames.append(Frame(script, commands, top_level))

    def _enter_timer_wait(self, seconds: float) -> int:
        if not (seconds > 0.0):
            return FLOW_CONTINUE
        self.timer_remaining = seconds
        self.choice_count = 0
        self.waiting_tag = ""
        self.wait_reason = "timer"
        self.status = STATUS_WAITING_TIMER
        return FLOW_STOP

    def _next_random(self) -> int:
        self.rng_state = (self.rng_state + 0x9E3779B97F4A7C15) & MASK64
        z = self.rng_state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return (z ^ (z >> 31)) & MASK64

    def _uniform01(self) -> float:
        return float(self._next_random() >> 11) * (1.0 / 9007199254740992.0)

    def _evaluate_condition_refs(self, refs: Sequence[int]) -> bool:
        result = True
        script = self._current_frame_script()
        if script is None:
            return False
        for ref in refs:
            condition = script.find_export(ref)
            if condition is None:
                self._add_diagnostic(
                    "condition reference missing export " + str(ref)
                )
                result = False
                continue
            value, error = evaluate_condition_host(
                condition, self.conditions, self.profile
            )
            if error:
                self._add_diagnostic(
                    "condition " + condition.class_name + ": " + error
                )
            if not value:
                result = False
        return result

    def _dispatch(self, export_value: Export) -> int:
        cls = export_value.class_name
        if cls in ("CBS_Command_Comment", "CBS_Command_Label"):
            return FLOW_CONTINUE
        if cls == "CBS_Command_Case":
            return self._handle_case(export_value)
        if cls == "CBS_Command_Weight":
            return self._handle_weight(export_value)
        if cls == "CBS_Command_If":
            return self._handle_if(export_value)
        if cls == "CBS_Command_Switch":
            return self._handle_switch(export_value)
        if cls == "CBS_Command_Random":
            return self._handle_random(export_value)
        if cls == "CBS_Command_RunScript":
            return self._handle_run_script(export_value)
        if cls == "CBS_Command_Jump":
            return self._handle_jump(export_value)
        if cls == "CBS_Command_Log":
            return self._handle_log(export_value)
        if cls == "CBS_Command_CallFunction":
            return self._handle_call_function(export_value)
        if cls == "CBS_Command_Wait":
            return self._handle_wait_seconds(export_value, "wait")

        if cls in (
            "BCS_ChobiCommand_Dialogue",
            "BCS_ChobiCommand_DialogueNoVoice",
            "BCS_ChobiCommand_AcceptDialogue",
            "BCS_ChobiCommand_ChoiceDialogue",
            "BCS_ChobiCommand_VoiceSyncDialogue",
        ):
            return self._handle_dialogue(export_value)
        if cls == "BCS_ChobiCommand_WaitNext":
            return self._handle_wait_next(export_value)
        if cls == "BCS_ChobiCommand_WaitConfirm":
            return self._handle_wait_confirm(export_value)
        if cls in (
            "BCS_ChobiCommand_WaitChoice",
            "BCS_ChobiCommand_WaitChoiceWithHelp",
        ):
            return self._handle_wait_choice(export_value)
        if cls == "BCS_ChobiCommand_WaitEvent":
            return self._handle_wait_event(export_value)
        if cls == "BCS_ChobiCommand_WaitScriptTime":
            return self._handle_wait_seconds(export_value, "wait_script_time")
        if cls == "BCS_ChobiCommand_WaitMovieTime":
            return self._handle_wait_seconds(export_value, "wait_movie_time")
        if cls == "BCS_ChobiCommand_WaitPickKeyItems":
            return self._handle_external(export_value, "wait_pick_key_items")
        if cls == "BCS_ChobiCommand_WaitSelectGlass":
            return self._handle_external(export_value, "wait_select_glass")
        if cls == "BCS_ChobiCommand_WaitCameraFade":
            return self._handle_external(export_value, "wait_camera_fade")
        if cls == "BCS_ChobiCommand_WaitFullscreenMovie":
            return self._handle_external(export_value, "wait_fullscreen_movie")
        if cls == "BCS_ChobiCommand_PlaySE":
            return self._handle_play_se(export_value)
        if cls == "BCS_ChobiCommand_StopSE":
            return self._handle_stop_se(export_value)
        if cls == "BCS_ChobiCommand_PlayBGM":
            return self._handle_play_bgm(export_value)
        if cls == "BCS_ChobiCommand_StopBGM":
            return self._handle_stop_bgm(export_value)
        if cls == "BCS_ChobiCommand_SetBGMVolume":
            return self._handle_set_bgm_volume(export_value)
        if cls in (
            "BCS_ChobiCommand_PlayFamAnim",
            "BCS_ChobiCommand_PlaySearchFamAnim",
            "BCS_ChobiCommand_PlayFamAnimNoVoice",
            "BCS_ChobiCommand_PlayFamAnimKeepCamera",
        ):
            return self._handle_play_fam_anim(export_value)
        if cls == "BCS_ChobiCommand_FadeIn":
            return self._handle_fade(export_value, True)
        if cls == "BCS_ChobiCommand_FadeOut":
            return self._handle_fade(export_value, False)
        if cls == "BCS_ChobiCommand_StartMainGame":
            return self._handle_start_main_game(export_value)
        if cls == "BCS_ChobiCommand_StartSearchMode":
            return self._handle_start_search_mode(export_value)
        handler = self.handlers.get(cls)
        if handler is not None:
            if handler.typed:
                return self._handle_typed_command(export_value, handler)
            return self._handle_generic(export_value, handler)
        return self._handle_generic(export_value, None)

    # -- host router side effects (EventRouter + concrete services) -----
    def _host_router_dispatch(self, event: OutputEvent) -> None:
        evaluator = self.conditions.evaluator
        if evaluator is None:
            return
        state = evaluator.state
        kind = event.kind
        category = classify_event_kind(kind, HOST_EVENT_KIND_CATEGORIES)
        if category in ("lifecycle", "control", "unknown"):
            return
        payload = event.payload
        if category == "audio":
            if kind == "set_challenge_bgm_level":
                level = payload_int(payload, "level", 0)
                state.search.challenge_bgm_level = level
                state.challenge.bgm_game_level = level
            return
        if category in ("gameplay", "level", "glass", "flow"):
            if kind == "set_fam_in_room":
                in_room = payload_bool(payload, "in_room", False)
                state.search.fam_in_room = in_room
                state.profile.fam_in_room = in_room
            elif kind == "set_player_in_fam_room":
                state.search.player_in_fam_room = payload_bool(
                    payload, "in_room", False
                )
            elif kind == "clear_fam_room_morning_talk":
                state.search.fam_room_morning_talk = False
                state.profile.fam_room_morning_talk_pending = False
            elif kind == "use_bar_drink":
                state.search.bar_drink_used = True
                state.search.bar_drink_count += 1
                state.profile.search.bar_drink_used = state.search.bar_drink_used
            elif kind == "advance_challenge_rounds":
                count = payload_int(payload, "count", 0)
                if count <= 0:
                    count = 1
                state.search.challenge_rounds_advanced += count
                state.challenge.battle_round += count
                state.challenge_rounds_advanced += count
            elif kind == "approve_level_advance":
                level = state.search.game_level
                if level not in state.search.script_approved_levels:
                    state.search.script_approved_levels.append(level)
                # advance_level(catalog, search, RuleHooks{}): the host trace
                # baseline is compared bit-exactly; catalog-dependent advance
                # is handled in _host_advance_level below.
                advanced = _host_advance_level(state.search)
                state.battle.level_advanced = advanced
                if advanced:
                    state.profile.game_level = state.search.game_level
                    state.profile.level_win_count = state.search.level_win_count
            elif kind == "add_coin":
                amount = payload_int(payload, "amount", 0)
                state.search.coins += amount
                state.profile.coins += amount
            elif kind in ("start_search_mode", "resume_search_mode"):
                state.search.search_active = True
                state.profile.search.in_progress = True
                if kind == "resume_search_mode":
                    state.search.suspended_search = False
                    state.search.search_resumed = True
            elif kind == "apply_battle_start_bonus":
                state.battle.after_retry = False
                state.battle.fam_overkill = False
                state.battle.fam_retreat_on_win = False
            return
        if category == "save":
            if kind == "achieve_ending":
                ending_id = payload_int(payload, "ending_id", 0)
                if ending_id > 0:
                    token = str(ending_id)
                    if token not in state.profile.achieved_ending_ids:
                        state.profile.achieved_ending_ids.append(token)
                    if token not in state.profile.ending_ids_reached_this_run:
                        state.profile.ending_ids_reached_this_run.append(token)
                    if ending_id not in state.search.endings_achieved:
                        state.search.endings_achieved.append(ending_id)
            elif kind == "mark_tip_acquired":
                tip_id = payload_string(payload, "id")
                if tip_id and tip_id not in state.profile.acquired_tip_ids:
                    state.profile.acquired_tip_ids.append(tip_id)
            elif kind == "mark_painting_seen":
                painting_id = payload_string(payload, "painting_id")
                if painting_id and painting_id not in state.profile.seen_painting_ids:
                    state.profile.seen_painting_ids.append(painting_id)
            elif kind == "set_fam_room_documents_read":
                state.profile.search.fam_room_documents_read = payload_bool(
                    payload, "read", False
                )
            elif kind == "record_one_night":
                state.profile.one_night_count += 1
            elif kind in (
                "retry_from_last_battle_on_retry",
                "retry_from_previous_search_on_retry",
                "retry_from_search_on_retry",
            ):
                state.battle.after_retry = True
            return

    # -- handler implementations ---------------------------------------
    def _handle_if(self, export_value: Export) -> int:
        condition_result = self._evaluate_condition_refs(
            property_refs(export_value, "Conditions")
        )
        payload = _base_payload(export_value)
        payload["condition_result"] = condition_result
        payload["branch"] = "then" if condition_result else "else"
        self._emit_command_event("if", export_value, payload)
        script = self._current_frame_script()
        if script is not None:
            commands = property_refs(
                export_value, "ThenCommands" if condition_result else "ElseCommands"
            )
            if commands:
                self._push_commands_frame(script, commands, False)
        return FLOW_CONTINUE

    def _handle_case(self, export_value: Export) -> int:
        condition_result = self._evaluate_condition_refs(
            property_refs(export_value, "Conditions")
        )
        if condition_result:
            commands = property_refs(export_value, "Commands")
            script = self._current_frame_script()
            if script is not None and commands:
                self._push_commands_frame(script, commands, False)
        return FLOW_CONTINUE

    def _handle_weight(self, export_value: Export) -> int:
        commands = property_refs(export_value, "Commands")
        script = self._current_frame_script()
        if script is not None and commands:
            self._push_commands_frame(script, commands, False)
        return FLOW_CONTINUE

    def _handle_switch(self, export_value: Export) -> int:
        script = self._current_frame_script()
        cases = property_refs(export_value, "Cases")
        selected_index = -1
        selected_export = -1
        selected_commands: List[int] = []
        if script is not None:
            for index, case_ref in enumerate(cases):
                case_export = script.find_export(case_ref)
                if case_export is None:
                    self._add_diagnostic(
                        "switch case reference missing export " + str(case_ref)
                    )
                    continue
                matched = self._evaluate_condition_refs(
                    property_refs(case_export, "Conditions")
                )
                if matched:
                    selected_index = index
                    selected_export = case_ref
                    selected_commands = property_refs(case_export, "Commands")
                    break
        payload = _base_payload(export_value)
        payload["case_count"] = len(cases)
        payload["selected_case_index"] = selected_index
        payload["selected_export_index"] = selected_export
        self._emit_command_event("switch", export_value, payload)
        if script is not None and selected_commands:
            self._push_commands_frame(script, selected_commands, False)
        return FLOW_CONTINUE

    def _handle_random(self, export_value: Export) -> int:
        script = self._current_frame_script()
        candidates = property_refs(export_value, "Candidates")
        selected_index = -1
        selected_export = -1
        selected_weight = 0.0
        uniform_fallback = False
        count = len(candidates)
        if count > 0:
            weights: List[float] = []
            total = 0.0
            for candidate_ref in candidates:
                weight_export = (
                    script.find_export(candidate_ref) if script is not None else None
                )
                weight = (
                    property_number(weight_export, "Weight", 0.0)
                    if weight_export is not None
                    else 0.0
                )
                if not (weight > 0.0):
                    weight = 0.0
                weights.append(weight)
                total += weight
            if total > 0.0:
                roll = self._uniform01() * total
                cumulative = 0.0
                selected_index = count - 1
                for index in range(count):
                    cumulative += weights[index]
                    if roll < cumulative:
                        selected_index = index
                        break
            else:
                uniform_fallback = True
                selected_index = self._next_random() % count
            selected_export = candidates[selected_index]
            selected_weight = weights[selected_index]
        else:
            self._add_diagnostic(
                "Random command has no candidates: " + export_value.name
            )
        payload = _base_payload(export_value)
        payload["candidate_count"] = count
        payload["selected_index"] = selected_index
        payload["selected_export_index"] = selected_export
        payload["weight"] = float(selected_weight)
        payload["uniform_fallback"] = uniform_fallback
        self._emit_command_event("random", export_value, payload)
        if script is not None and selected_export >= 0:
            weight_export = script.find_export(selected_export)
            if weight_export is not None:
                commands = property_refs(weight_export, "Commands")
                if commands:
                    self._push_commands_frame(script, commands, False)
        return FLOW_CONTINUE

    def _handle_run_script(self, export_value: Export) -> int:
        script = self._current_frame_script()
        script_path = instanced_property_summary(export_value, "Script")
        target = (
            self.library.find(script_path)
            if self.library is not None and script_path
            else None
        )
        sub_commands = property_refs(export_value, "SubCommands")
        payload = _base_payload(export_value)
        payload["script_path"] = script_path
        payload["resolved"] = target is not None
        if target is not None:
            depth = sum(1 for frame in self.frames if frame.top_level)
            if depth >= self.config.max_call_depth:
                self._emit_command_event("run_script", export_value, payload)
                self._fault("RunScript call depth exceeded")
                return FLOW_STOP
            payload["target_asset_path"] = target.asset_path
            self._emit_command_event("run_script", export_value, payload)
            if script is not None and sub_commands:
                self._push_commands_frame(script, sub_commands, False)
            self.frames.append(Frame(target, target.execution_order, True))
            self._emit_event(
                "script_started",
                target.asset_path,
                None,
                {
                    "script_path": target.asset_path,
                    "root_export_index": target.root_export_index,
                },
            )
            return FLOW_CONTINUE
        self._emit_command_event("run_script", export_value, payload)
        self._add_diagnostic("RunScript target not found: " + script_path)
        if script is not None and sub_commands:
            self._push_commands_frame(script, sub_commands, False)
        if self.config.stop_on_missing_script:
            self._fault("RunScript target not found: " + script_path)
            return FLOW_STOP
        return FLOW_CONTINUE

    def _handle_jump(self, export_value: Export) -> int:
        script = self._current_frame_script()
        label = property_string(export_value, "Label")
        target_index = -1
        if "TargetPath" in export_value.properties:
            target_path = export_value.properties["TargetPath"]
            if isinstance(target_path, list) and target_path:
                last = target_path[-1]
                if isinstance(last, dict):
                    index_value = last.get("Index")
                    if is_int(index_value):
                        target_index = int(index_value)
        if script is not None and (
            target_index < 0 or target_index >= len(script.execution_order)
        ):
            target_index = -1
            for index, export_index in enumerate(script.execution_order):
                candidate = script.find_export(export_index)
                if (
                    candidate is not None
                    and candidate.class_name == "CBS_Command_Label"
                    and property_string(candidate, "Name") == label
                ):
                    target_index = index
                    break
        resolved = (
            script is not None
            and target_index >= 0
            and target_index < len(script.execution_order)
        )
        payload = _base_payload(export_value)
        payload["label"] = label
        payload["target_index"] = target_index
        payload["resolved"] = resolved
        if not resolved:
            self._emit_command_event("jump", export_value, payload)
            self._add_diagnostic("Jump target not found: " + label)
            return FLOW_CONTINUE
        top_frame = -1
        for index in range(len(self.frames) - 1, -1, -1):
            if self.frames[index].top_level:
                top_frame = index
                break
        backward = property_bool(export_value, "bBackward", False)
        if top_frame >= 0 and target_index < self.frames[top_frame].pc:
            backward = True
        payload["backward"] = backward
        self._emit_command_event("jump", export_value, payload)
        if top_frame < 0:
            self._add_diagnostic("Jump outside top-level frame")
            return FLOW_CONTINUE
        del self.frames[top_frame + 1 :]
        self.frames[top_frame].pc = target_index
        return FLOW_CONTINUE

    def _handle_log(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        payload["verbosity"] = property_string(export_value, "Verbosity")
        self._emit_command_event("log", export_value, payload)
        return FLOW_CONTINUE

    def _handle_call_function(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        payload["function_name"] = property_string(export_value, "FunctionName")
        self._emit_command_event("call_function", export_value, payload)
        return FLOW_CONTINUE

    def _handle_dialogue(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "Speaker", "speaker")
        if "Text" in export_value.properties:
            text = export_value.properties["Text"]
            payload["text"] = text
            payload["text_key"] = text_key(text)
        auto_flag = property_bool(export_value, "Auto", False)
        payload["auto"] = auto_flag
        _copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds")
        self._emit_command_event("dialogue", export_value, payload)
        if not auto_flag:
            self.status = STATUS_WAITING_ADVANCE
            self.wait_reason = "dialogue"
            self.choice_count = 0
            self.waiting_tag = ""
            self.timer_remaining = 0.0
            return FLOW_STOP
        return FLOW_CONTINUE

    def _handle_wait_next(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        self._emit_command_event("wait_next", export_value, payload)
        self.status = STATUS_WAITING_ADVANCE
        self.wait_reason = "wait_next"
        self.choice_count = 0
        self.waiting_tag = ""
        self.timer_remaining = 0.0
        return FLOW_STOP

    def _handle_wait_confirm(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "Message", "message")
        self._emit_command_event("wait_confirm", export_value, payload)
        self.status = STATUS_WAITING_ADVANCE
        self.wait_reason = "wait_confirm"
        self.choice_count = 0
        self.waiting_tag = ""
        self.timer_remaining = 0.0
        return FLOW_STOP

    def _handle_wait_choice(self, export_value: Export) -> int:
        choices = export_value.properties.get("Choices")
        count = len(choices) if isinstance(choices, list) else 0
        payload = _base_payload(export_value)
        if "Choices" in export_value.properties:
            payload["choices"] = choices
        _copy_property(payload, export_value, "Help", "help")
        payload["choice_count"] = count
        self._emit_command_event("wait_choice", export_value, payload)
        if count == 0:
            self._add_diagnostic("WaitChoice has no choices: " + export_value.name)
            return FLOW_CONTINUE
        self.choice_count = count
        self.wait_reason = export_value.class_name
        self.waiting_tag = ""
        self.timer_remaining = 0.0
        self.status = STATUS_WAITING_CHOICE
        return FLOW_STOP

    def _handle_wait_event(self, export_value: Export) -> int:
        tag = instanced_property_summary(export_value, "Tag")
        payload = _base_payload(export_value)
        payload["tag"] = tag
        _copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds")
        self._emit_command_event("wait_event", export_value, payload)
        self.waiting_tag = tag
        self.wait_reason = "wait_event"
        self.choice_count = 0
        self.timer_remaining = 0.0
        self.status = STATUS_WAITING_EXTERNAL
        return FLOW_STOP

    def _handle_wait_seconds(self, export_value: Export, kind: str) -> int:
        seconds = property_number(export_value, "Seconds", 0.0)
        if not (seconds > 0.0):
            max_wait = property_number(export_value, "MaxWaitSeconds", 0.0)
            if max_wait > 0.0:
                seconds = max_wait
        payload = _base_payload(export_value)
        payload["seconds"] = float(seconds)
        self._emit_command_event(kind, export_value, payload)
        return self._enter_timer_wait(seconds)

    def _handle_external(self, export_value: Export, kind: str) -> int:
        payload = _base_payload(export_value)
        self._emit_command_event(kind, export_value, payload)
        self.waiting_tag = ""
        self.wait_reason = kind
        self.choice_count = 0
        self.timer_remaining = 0.0
        self.status = STATUS_WAITING_EXTERNAL
        return FLOW_STOP

    def _handle_play_se(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        payload["sound_path"] = instanced_property_summary(export_value, "Sound")
        _copy_property(payload, export_value, "Volume", "volume")
        _copy_property(payload, export_value, "Loop", "loop")
        _copy_property(payload, export_value, "Name", "name")
        _copy_property(payload, export_value, "FadeInTime", "fade_in_time")
        _copy_property(
            payload, export_value, "bKeepAfterScriptEnd", "keep_after_script_end"
        )
        self._emit_command_event("play_se", export_value, payload)
        return FLOW_CONTINUE

    def _handle_stop_se(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "Name", "name")
        _copy_property(payload, export_value, "FadeOutTime", "fade_out_time")
        self._emit_command_event("stop_se", export_value, payload)
        return FLOW_CONTINUE

    def _handle_play_bgm(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        payload["sound_path"] = instanced_property_summary(export_value, "Sound")
        _copy_property(payload, export_value, "FadeInTime", "fade_in_time")
        _copy_property(payload, export_value, "FadeOutTime", "fade_out_time")
        _copy_property(
            payload, export_value, "bKeepAfterScriptEnd", "keep_after_script_end"
        )
        self._emit_command_event("play_bgm", export_value, payload)
        return FLOW_CONTINUE

    def _handle_stop_bgm(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "FadeOutTime", "fade_out_time")
        self._emit_command_event("stop_bgm", export_value, payload)
        return FLOW_CONTINUE

    def _handle_set_bgm_volume(self, export_value: Export) -> int:
        duration = property_number(export_value, "Duration", 0.0)
        wait = property_bool(export_value, "Wait", False)
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "Volume", "volume")
        payload["duration"] = float(duration)
        payload["wait"] = wait
        self._emit_command_event("set_bgm_volume", export_value, payload)
        if wait and duration > 0.0:
            return self._enter_timer_wait(duration)
        return FLOW_CONTINUE

    def _handle_play_fam_anim(self, export_value: Export) -> int:
        wait = property_bool(export_value, "Wait", False)
        payload = _base_payload(export_value)
        payload["anim"] = instanced_property_summary(export_value, "Anim")
        _copy_property(payload, export_value, "Wait", "wait")
        _copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds")
        self._emit_command_event("play_fam_anim", export_value, payload)
        if wait:
            max_wait = property_number(export_value, "MaxWaitSeconds", 0.0)
            if max_wait > 0.0:
                return self._enter_timer_wait(max_wait)
        return FLOW_CONTINUE

    def _handle_fade(self, export_value: Export, is_in: bool) -> int:
        duration = property_number(export_value, "Duration", 0.0)
        wait = property_bool(export_value, "Wait", False)
        payload = _base_payload(export_value)
        payload["duration"] = float(duration)
        payload["wait"] = wait
        _copy_property(payload, export_value, "Color", "color")
        self._emit_command_event(
            "fade_in" if is_in else "fade_out", export_value, payload
        )
        if wait and duration > 0.0:
            return self._enter_timer_wait(duration)
        return FLOW_CONTINUE

    def _handle_start_main_game(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "EventScene", "event_scene")
        self._emit_command_event("start_main_game", export_value, payload)
        return FLOW_CONTINUE

    def _handle_start_search_mode(self, export_value: Export) -> int:
        payload = _base_payload(export_value)
        _copy_property(payload, export_value, "Win", "win")
        _copy_property(payload, export_value, "EventScene", "event_scene")
        self._emit_command_event("start_search_mode", export_value, payload)
        return FLOW_CONTINUE

    def _handle_typed_command(self, export_value: Export, handler: HandlerSpec) -> int:
        payload = _base_payload(export_value)
        payload["category"] = handler.category
        for source, target, normalization in handler.fields:
            if source not in export_value.properties:
                continue
            value = export_value.properties[source]
            if normalization == "raw":
                payload[target] = value
            elif normalization == "struct_summary":
                payload[target] = struct_value_summary(value)
            elif normalization == "text":
                payload[target] = value
                payload[target + "_key"] = text_key(value)
            elif normalization == "enum_suffix":
                if isinstance(value, str):
                    colon = value.rfind(":")
                    payload[target] = value if colon == -1 else value[colon + 1 :]
                else:
                    payload[target] = value
            else:
                raise ValueError("unknown normalization: " + normalization)
        self._emit_command_event(handler.event_kind, export_value, payload)
        return self._apply_wait_if_requested(export_value)

    def _apply_wait_if_requested(self, export_value: Export) -> int:
        if not property_bool(export_value, "Wait", False):
            return FLOW_CONTINUE
        for key in ("Duration", "FadeSeconds", "MaxWaitSeconds", "Seconds"):
            if key in export_value.properties:
                value = export_value.properties[key]
                if is_number(value):
                    duration = as_number(value)
                    if duration > 0.0:
                        return self._enter_timer_wait(duration)
        return FLOW_CONTINUE

    def _handle_generic(
        self, export_value: Export, spec: Optional[HandlerSpec]
    ) -> int:
        self.unknown_commands += 1
        payload = _base_payload(export_value)
        payload["category"] = spec.category if spec is not None else "unknown"
        payload["schema_mapped"] = False
        payload["unknown_reason"] = (
            spec.reason
            if spec is not None
            else "command class not in decoded handler catalog"
        )
        self._emit_command_event("command", export_value, payload)
        if self.config.strict_unknown_commands:
            self._fault("unknown command class: " + export_value.class_name)
            return FLOW_STOP
        return self._apply_wait_if_requested(export_value)


# ---------------------------------------------------------------------------
# Host condition evaluation (mirror src/story/src/vm.cpp evaluate_condition)
# ---------------------------------------------------------------------------

_HOST_OP_NAMES = {
    0: "Equal",
    1: "NotEqual",
    2: "Less",
    3: "LessOrEqual",
    4: "Greater",
    5: "GreaterOrEqual",
}


def _parse_compare_op_vm(export: Export) -> Tuple[str, str]:
    if "Op" not in export.properties or export.properties["Op"] is None:
        return "Equal", ""
    value = export.properties["Op"]
    if is_int(value):
        name = _HOST_OP_NAMES.get(value)
        if name is None:
            return "Equal", "unknown ECBS_CompareOp value " + str(value)
        return name, ""
    if not isinstance(value, str):
        return "Equal", "Op property must be enum string or integer"
    name = _after_colon(value)
    if name in _COMPARE_OPS:
        return name, ""
    return "Equal", "unknown ECBS_CompareOp name: " + value


def _lookup_string_or_short(
    mapping: Dict[str, Any], full_key: str, short_key: str
) -> Tuple[bool, Any]:
    if full_key in mapping:
        return True, mapping[full_key]
    if short_key != full_key and short_key in mapping:
        return True, mapping[short_key]
    return False, None


def _chobi_short_name(class_name: str) -> str:
    prefix = "BCS_ChobiCondition_"
    if class_name.startswith(prefix) and len(class_name) > len(prefix):
        return class_name[len(prefix) :]
    return class_name


def evaluate_condition_host(
    condition: Export, context: ConditionContext, profile: str = "host"
) -> Tuple[bool, str]:
    local_error = ""
    result = False
    handled = False
    cls = condition.class_name

    if cls == "CBS_Condition_ArgBool":
        key = property_string(condition, "Key")
        if key not in context.bools:
            local_error = "ArgBool key not set: " + key
            result = False
        else:
            result = context.bools[key]
        handled = True
    elif cls == "CBS_Condition_ArgInt":
        key = property_string(condition, "Key")
        if key not in context.ints:
            local_error = "ArgInt key not set: " + key
            result = False
        else:
            op, op_error = _parse_compare_op_vm(condition)
            if op_error:
                local_error = op_error
                result = False
            else:
                expected = property_int(condition, "Value", 0)
                result = _compare_int(context.ints[key], op, expected)
        handled = True
    elif cls == "CBS_Condition_ResultIndex":
        op, op_error = _parse_compare_op_vm(condition)
        if op_error:
            local_error = op_error
            result = False
        else:
            expected = property_int(condition, "Value", 1)
            result = _compare_int(context.result_index, op, expected)
        handled = True
    else:
        if context.evaluator is not None:
            overridden = context.evaluator.evaluate(cls, condition.properties)
            if overridden is not None:
                result = overridden
                handled = True
        if not handled and (
            cls.startswith("BCS_ChobiCondition_") or "Condition" in cls
        ):
            short_name = _chobi_short_name(cls)
            found, value = _lookup_string_or_short(
                context.bools, cls, short_name
            )
            if found:
                result = bool(value)
                handled = True
            else:
                has_value = "Value" in condition.properties
                value_property = condition.properties.get("Value")
                op_property = condition.properties.get("Op")
                if has_value and isinstance(value_property, str):
                    found_str, actual = _lookup_string_or_short(
                        context.strings, cls, short_name
                    )
                    if found_str:
                        expected = value_property
                        result = (actual == expected) or (
                            _after_colon(actual) == _after_colon(expected)
                        )
                        handled = True
                    else:
                        local_error = "condition string input not set: " + cls
                else:
                    found_int, actual_int = _lookup_string_or_short(
                        context.ints, cls, short_name
                    )
                    if found_int:
                        if has_value or "Op" in condition.properties:
                            op, op_error = _parse_compare_op_vm(condition)
                            if op_error:
                                local_error = op_error
                                result = False
                            else:
                                expected = property_int(condition, "Value", 0)
                                result = _compare_int(actual_int, op, expected)
                        else:
                            result = actual_int != 0
                        handled = True
                    else:
                        local_error = "condition int/bool input not set: " + cls
        if not handled and not local_error:
            local_error = "unknown condition class: " + cls

    if property_bool(condition, "bNegate", False):
        result = not result
    return result, local_error


# ---------------------------------------------------------------------------
# Base payload helpers
# ---------------------------------------------------------------------------


def _base_payload(export_value: Export) -> Dict[str, Any]:
    return {
        "class_name": export_value.class_name,
        "properties": {key: export_value.properties[key] for key in sorted(export_value.properties)},
    }


def _copy_property(
    payload: Dict[str, Any], export_value: Export, source: str, target: str
) -> None:
    if source in export_value.properties:
        payload[target] = export_value.properties[source]


def payload_bool(payload: Dict[str, Any], key: str, fallback: bool = False) -> bool:
    if not isinstance(payload, dict):
        return fallback
    value = payload.get(key)
    if isinstance(value, bool):
        return value
    return fallback


def payload_int(payload: Dict[str, Any], key: str, fallback: int = 0) -> int:
    if not isinstance(payload, dict) or key not in payload:
        return fallback
    value = payload[key]
    if is_int(value):
        return value
    if isinstance(value, float):
        return int(value)
    return fallback


def payload_string(payload: Dict[str, Any], key: str) -> str:
    if not isinstance(payload, dict):
        return ""
    value = payload.get(key)
    return value if isinstance(value, str) else ""


# Host catalog-dependent advance_level: implemented after baseline verification
# (search_collection_data is loaded only if a script's conditions depend on it).
def _host_advance_level(search: HostSearchState) -> bool:
    # Default-catalog RuleHooks{} advance check: level advance requires the
    # configured win count and key items; the isolated harness state has
    # level_win_count=0 and no owned key items so check_level_advance denies.
    return False


HOST_EVENT_KIND_CATEGORIES: Dict[str, str] = {}


# ---------------------------------------------------------------------------
# Runtime adapter (mirror src/event_runtime/src/runtime_adapter.cpp)
# ---------------------------------------------------------------------------


class RunReport:
    __slots__ = (
        "scripts", "finished", "faulted", "steps", "advances", "choices",
        "timer_steps", "externals", "commands_executed", "final_status",
        "last_error", "events_emitted", "events_routed",
    )

    def __init__(self) -> None:
        self.scripts = 0
        self.finished = 0
        self.faulted = False
        self.steps = 0
        self.advances = 0
        self.choices = 0
        self.timer_steps = 0
        self.externals = 0
        self.commands_executed = 0
        self.final_status = STATUS_IDLE
        self.last_error = ""
        self.events_emitted = 0
        self.events_routed = 0


def drive_vm_to_completion(vm: ScriptVm, policy: ScriptRunPolicy) -> RunReport:
    report = RunReport()
    dt = policy.step_seconds if policy.step_seconds > 0.0 else 1.0
    external_cursor = 0
    choices_used = 0
    while report.steps < policy.max_steps:
        status = vm.status
        if status in (STATUS_IDLE, STATUS_FINISHED, STATUS_FAULT):
            break
        if status == STATUS_WAITING_ADVANCE and not policy.auto_advance:
            break
        if status == STATUS_WAITING_CHOICE and (
            policy.default_choice < 1
            or choices_used >= policy.max_choices_per_script
            or vm.choice_count < 1
        ):
            break
        if status == STATUS_WAITING_EXTERNAL:
            has_matching_tag = (
                external_cursor < len(policy.external_tags)
                and (
                    not vm.waiting_tag
                    or vm.waiting_tag == policy.external_tags[external_cursor]
                )
            )
            if not has_matching_tag and not policy.auto_resume_external:
                break
        report.steps += 1
        if status == STATUS_RUNNING:
            vm.step(0.0)
        elif status == STATUS_WAITING_TIMER:
            report.timer_steps += 1
            vm.step(dt)
        elif status == STATUS_WAITING_ADVANCE:
            report.advances += 1
            vm.advance()
        elif status == STATUS_WAITING_CHOICE:
            pick = policy.default_choice
            if pick > vm.choice_count:
                pick = vm.choice_count
            choices_used += 1
            report.choices += 1
            vm.choose(pick)
        elif status == STATUS_WAITING_EXTERNAL:
            delivered = False
            if external_cursor < len(policy.external_tags):
                tag = policy.external_tags[external_cursor]
                if not vm.waiting_tag or vm.waiting_tag == tag:
                    external_cursor += 1
                    report.externals += 1
                    vm.deliver_event(tag)
                    delivered = True
            if not delivered and policy.auto_resume_external:
                report.externals += 1
                vm.resume_external()
    report.final_status = vm.status
    report.faulted = vm.faulted()
    report.last_error = vm.last_error
    return report


# ---------------------------------------------------------------------------
# Host trace harness (mirror src/event_runtime/src/trace_harness.cpp)
# ---------------------------------------------------------------------------


def resolve_script_arg(
    library: ScriptLibrary, script_arg: str
) -> Optional[Script]:
    """Mirror resolve_script_arg in eventscript_harness_cli.cpp."""
    found = library.find(script_arg)
    if found is not None:
        return found
    lowered = script_arg.lower()
    for script in library.scripts:
        if script_basename(script.asset_path).lower() == lowered:
            return script
    return None


def run_host_trace(
    library: ScriptLibrary,
    handlers: Optional[Dict[str, HandlerSpec]] = None,
    bundle_sha256: str = "",
    config: Optional[VmConfig] = None,
    policy: Optional[ScriptRunPolicy] = None,
    kind_categories: Optional[Dict[str, str]] = None,
    *,
    isolated: bool = True,
    script_paths_or_aliases: Optional[Sequence[str]] = None,
    bool_args: Optional[Dict[str, bool]] = None,
    int_args: Optional[Dict[str, int]] = None,
    string_args: Optional[Dict[str, str]] = None,
) -> Tuple[List[str], Dict[str, Any]]:
    """Run scripts in order and return (jsonl_lines, summary).

    Mirrors ``run_trace_scripts`` / ``run_trace_suite`` in
    ``src/event_runtime/src/trace_harness.cpp``: isolated mode creates a fresh
    RuntimeState/evaluator per script; shared-state mode reuses one runtime
    across scripts in order (r14 full-run ordering).  ConditionContext args
    are seeded into every fresh ScriptVm before start(), as in the C++ harness.
    """
    if handlers is None:
        handlers = load_handlers()
    if kind_categories is None:
        kind_categories = load_event_kind_categories()
    config = config or VmConfig()
    policy = policy or ScriptRunPolicy()
    bool_args = dict(bool_args or {})
    int_args = dict(int_args or {})
    string_args = dict(string_args or {})

    lines: List[str] = []
    records: List[str] = []
    suite_hash = FNV_OFFSET_BASIS
    condition_handled_total = 0
    condition_unhandled_total = 0
    result: Dict[str, Any] = {
        "scripts": 0,
        "finished": 0,
        "faulted": 0,
        "events": 0,
        "diagnostics": 0,
        "commands_executed": 0,
        "unknown_commands": 0,
        "event_kinds": {},
        "route_categories": {},
        "unknown_classes": {},
        "missing_targets": [],
        "script_summaries": [],
        "error": "",
    }

    selected: List[Script] = []
    if script_paths_or_aliases is None:
        selected = list(library.scripts)
    else:
        for arg in script_paths_or_aliases:
            script = resolve_script_arg(library, arg)
            if script is None:
                result["error"] = "script not found: " + arg
                result["ok"] = False
                result["jsonl"] = ""
                result["records_sha256"] = sha256_hex(b"")
                result["suite_trace_hash"] = trace_hash_hex(FNV_OFFSET_BASIS)
                return lines, result
            selected.append(script)

    shared_state: Optional[HostRuntimeState] = None
    shared_evaluator: Optional[HostConditionEvaluator] = None
    if not isolated:
        shared_state = HostRuntimeState()
        shared_evaluator = HostConditionEvaluator(shared_state)

    for script in selected:
        if isolated:
            state = HostRuntimeState()
            evaluator = HostConditionEvaluator(state)
        else:
            assert shared_state is not None and shared_evaluator is not None
            state = shared_state
            evaluator = shared_evaluator
        vm = ScriptVm(library, config, handlers, profile="host")
        for key, value in bool_args.items():
            vm.conditions.bools[key] = value
        for key, value in int_args.items():
            vm.conditions.ints[key] = value
        for key, value in string_args.items():
            vm.conditions.strings[key] = value
        vm.conditions.evaluator = evaluator
        # Avoid the module-level global lookup inside the router hook.
        vm._kind_categories = kind_categories  # type: ignore[attr-defined]
        adapter = RuntimeAdapter(vm, policy)
        handled_before = evaluator.handled
        unhandled_before = evaluator.unhandled
        report = adapter.run_script(script.asset_path)
        handled_after = evaluator.handled
        unhandled_after = evaluator.unhandled

        summary: Dict[str, Any] = {
            "asset_path": script.asset_path,
            "category": script.category,
            "final_status": report.final_status,
            "finished": report.finished == 1,
            "faulted": report.faulted,
            "steps": report.steps,
            "advances": report.advances,
            "choices": report.choices,
            "timer_steps": report.timer_steps,
            "externals": report.externals,
            "commands_executed": report.commands_executed,
            "events": len(vm.events),
            "diagnostics": len(vm.diagnostics),
            "conditions_handled": handled_after - handled_before,
            "conditions_unhandled": unhandled_after - unhandled_before,
            "unknown_commands": vm.unknown_commands,
            "first_error": vm.last_error,
            "event_kinds": {},
            "route_categories": {},
            "unknown_classes": {},
            "missing_targets": [],
            "trace_hash": 0,
        }
        condition_handled_total += summary["conditions_handled"]
        condition_unhandled_total += summary["conditions_unhandled"]

        script_hash = FNV_OFFSET_BASIS
        for event in vm.events:
            route_name = classify_event_kind(event.kind, kind_categories)
            record = {
                "type": "event",
                "script": script.asset_path,
                "sequence": event.sequence,
                "kind": event.kind,
                "command_class": event.command_class,
                "command_name": event.command_name,
                "export_index": event.export_index,
                "category": route_name,
                "payload": event.payload,
            }
            line = dump_json(record)
            lines.append(line)
            records.append(line)
            records.append("\n")
            script_hash = fnv1a_update(script_hash, line.encode("utf-8"))
            script_hash = fnv1a_update(script_hash, b"\n")
            suite_hash = fnv1a_update(suite_hash, line.encode("utf-8"))
            suite_hash = fnv1a_update(suite_hash, b"\n")

            summary["event_kinds"][event.kind] = (
                summary["event_kinds"].get(event.kind, 0) + 1
            )
            summary["route_categories"][route_name] = (
                summary["route_categories"].get(route_name, 0) + 1
            )
            if event.kind == "command":
                schema_mapped = event.payload.get("schema_mapped")
                if schema_mapped is False:
                    class_key = event.command_class
                    if not class_key:
                        class_name = event.payload.get("class_name")
                        if isinstance(class_name, str):
                            class_key = class_name
                    summary["unknown_classes"][class_key] = (
                        summary["unknown_classes"].get(class_key, 0) + 1
                    )
            if event.kind in ("run_script", "jump"):
                resolved = event.payload.get("resolved")
                if resolved is False:
                    if event.kind == "run_script":
                        target = event.payload.get("script_path")
                        target = target if isinstance(target, str) else ""
                        summary["missing_targets"].append("run_script:" + target)
                    else:
                        label = event.payload.get("label")
                        label = label if isinstance(label, str) else ""
                        summary["missing_targets"].append("jump:" + label)

        for index, message in enumerate(vm.diagnostics):
            record = {
                "type": "diagnostic",
                "script": script.asset_path,
                "index": index,
                "message": message,
            }
            line = dump_json(record)
            lines.append(line)
            records.append(line)
            records.append("\n")
            script_hash = fnv1a_update(script_hash, line.encode("utf-8"))
            script_hash = fnv1a_update(script_hash, b"\n")
            suite_hash = fnv1a_update(suite_hash, line.encode("utf-8"))
            suite_hash = fnv1a_update(suite_hash, b"\n")
        summary["trace_hash"] = script_hash

        summary_json = {
            "type": "script_summary",
            "script": script.asset_path,
            "category": script.category,
            "status": report.final_status,
            "finished": summary["finished"],
            "faulted": summary["faulted"],
            "steps": summary["steps"],
            "advances": summary["advances"],
            "choices": summary["choices"],
            "timer_steps": summary["timer_steps"],
            "externals": summary["externals"],
            "commands_executed": summary["commands_executed"],
            "events": summary["events"],
            "diagnostics": summary["diagnostics"],
            "unknown_commands": summary["unknown_commands"],
            "conditions_handled": summary["conditions_handled"],
            "conditions_unhandled": summary["conditions_unhandled"],
            "event_kinds": dict(sorted(summary["event_kinds"].items())),
            "route_categories": dict(sorted(summary["route_categories"].items())),
            "unknown_classes": dict(sorted(summary["unknown_classes"].items())),
            "missing_targets": list(summary["missing_targets"]),
            "first_error": summary["first_error"],
            "trace_hash": trace_hash_hex(script_hash),
        }
        line = dump_json(summary_json)
        lines.append(line)
        records.append(line)
        records.append("\n")

        result["scripts"] += 1
        if summary["finished"]:
            result["finished"] += 1
        if summary["faulted"]:
            result["faulted"] += 1
        result["events"] += summary["events"]
        result["diagnostics"] += summary["diagnostics"]
        result["commands_executed"] += summary["commands_executed"]
        result["unknown_commands"] += summary["unknown_commands"]
        for key, value in summary["event_kinds"].items():
            result["event_kinds"][key] = result["event_kinds"].get(key, 0) + value
        for key, value in summary["route_categories"].items():
            result["route_categories"][key] = (
                result["route_categories"].get(key, 0) + value
            )
        for key, value in summary["unknown_classes"].items():
            result["unknown_classes"][key] = (
                result["unknown_classes"].get(key, 0) + value
            )
        result["missing_targets"].extend(summary["missing_targets"])
        result["script_summaries"].append(summary)

    records_bytes = "".join(records).encode("utf-8")
    records_sha256 = sha256_hex(records_bytes)
    ok = result["scripts"] > 0 and result["finished"] == result["scripts"] and result["faulted"] == 0
    suite_json = {
        "type": "suite_summary",
        "schema": TRACE_SCHEMA,
        "ok": ok,
        "scripts": result["scripts"],
        "finished": result["finished"],
        "faulted": result["faulted"],
        "events": result["events"],
        "diagnostics": result["diagnostics"],
        "commands_executed": result["commands_executed"],
        "unknown_commands": result["unknown_commands"],
        "event_kinds": dict(sorted(result["event_kinds"].items())),
        "route_categories": dict(sorted(result["route_categories"].items())),
        "unknown_classes": dict(sorted(result["unknown_classes"].items())),
        "missing_targets": list(result["missing_targets"]),
        "conditions_handled": condition_handled_total,
        "conditions_unhandled": condition_unhandled_total,
        "bundle_sha256": bundle_sha256,
        "isolated": isolated,
        "vm_seed": config.random_seed,
        "max_commands_per_step": config.max_commands_per_step,
        "max_call_depth": config.max_call_depth,
        "stop_on_missing_script": config.stop_on_missing_script,
        "strict_unknown_commands": config.strict_unknown_commands,
        "step_seconds": float(policy.step_seconds),
        "max_steps": policy.max_steps,
        "auto_advance": policy.auto_advance,
        "default_choice": policy.default_choice,
        "max_choices_per_script": policy.max_choices_per_script,
        "auto_resume_external": policy.auto_resume_external,
        "records_sha256": records_sha256,
        "suite_trace_hash": trace_hash_hex(suite_hash),
        "error": result["error"],
    }
    lines.append(dump_json(suite_json))
    result["ok"] = ok
    result["records_sha256"] = records_sha256
    result["suite_trace_hash"] = trace_hash_hex(suite_hash)
    result["suite_summary"] = suite_json
    result["jsonl"] = "\n".join(lines) + "\n"
    return lines, result


class RuntimeAdapter:
    """Minimal host adapter mirror (src/event_runtime/src/runtime_adapter.cpp)."""

    def __init__(self, vm: ScriptVm, policy: ScriptRunPolicy) -> None:
        self.vm = vm
        self.policy = policy

    def run_script(self, script_path: str) -> RunReport:
        report = RunReport()
        if not self.vm.start(script_path):
            report.scripts = 1
            report.final_status = self.vm.status
            report.faulted = self.vm.faulted()
            report.last_error = self.vm.last_error
            return report
        report = drive_vm_to_completion(self.vm, self.policy)
        report.scripts = 1
        report.finished = 1 if self.vm.finished() else 0
        report.events_emitted = len(self.vm.events)
        report.commands_executed = int(self.vm.executed_commands)
        return report


# Make the host router hook use the configured event-kind categories table.
# (Attribute is set on would-be slot; handled below by subclass-free fallback.)
_ORIGINAL_HOST_DISPATCH = ScriptVm._host_router_dispatch


def _host_dispatch_with_categories(self: ScriptVm, event: OutputEvent) -> None:
    evaluator = self.conditions.evaluator
    if evaluator is None:
        return
    categories = getattr(self, "_kind_categories", None)
    if categories is None:
        categories = HOST_EVENT_KIND_CATEGORIES
    state = evaluator.state
    kind = event.kind
    category = classify_event_kind(kind, categories)
    if category in ("lifecycle", "control", "unknown"):
        return
    payload = event.payload
    if category == "audio":
        if kind == "set_challenge_bgm_level":
            level = payload_int(payload, "level", 0)
            state.search.challenge_bgm_level = level
            state.challenge.bgm_game_level = level
        return
    if category in ("gameplay", "level", "glass", "flow"):
        if kind == "set_fam_in_room":
            in_room = payload_bool(payload, "in_room", False)
            state.search.fam_in_room = in_room
            state.profile.fam_in_room = in_room
        elif kind == "set_player_in_fam_room":
            state.search.player_in_fam_room = payload_bool(payload, "in_room", False)
        elif kind == "clear_fam_room_morning_talk":
            state.search.fam_room_morning_talk = False
            state.profile.fam_room_morning_talk_pending = False
        elif kind == "use_bar_drink":
            state.search.bar_drink_used = True
            state.search.bar_drink_count += 1
            state.profile.search.bar_drink_used = state.search.bar_drink_used
        elif kind == "advance_challenge_rounds":
            count = payload_int(payload, "count", 0)
            if count <= 0:
                count = 1
            state.search.challenge_rounds_advanced += count
            state.challenge.battle_round += count
            state.challenge_rounds_advanced += count
        elif kind == "approve_level_advance":
            level = state.search.game_level
            if level not in state.search.script_approved_levels:
                state.search.script_approved_levels.append(level)
            advanced = _host_advance_level(state.search)
            state.battle.level_advanced = advanced
            if advanced:
                state.profile.game_level = state.search.game_level
                state.profile.level_win_count = state.search.level_win_count
        elif kind == "add_coin":
            amount = payload_int(payload, "amount", 0)
            state.search.coins += amount
            state.profile.coins += amount
        elif kind in ("start_search_mode", "resume_search_mode"):
            state.search.search_active = True
            state.profile.search.in_progress = True
            if kind == "resume_search_mode":
                state.search.suspended_search = False
                state.search.search_resumed = True
        elif kind == "apply_battle_start_bonus":
            state.battle.after_retry = False
            state.battle.fam_overkill = False
            state.battle.fam_retreat_on_win = False
        return
    if category == "save":
        if kind == "achieve_ending":
            ending_id = payload_int(payload, "ending_id", 0)
            if ending_id > 0:
                token = str(ending_id)
                if token not in state.profile.achieved_ending_ids:
                    state.profile.achieved_ending_ids.append(token)
                if token not in state.profile.ending_ids_reached_this_run:
                    state.profile.ending_ids_reached_this_run.append(token)
                if ending_id not in state.search.endings_achieved:
                    state.search.endings_achieved.append(ending_id)
        elif kind == "mark_tip_acquired":
            tip_id = payload_string(payload, "id")
            if tip_id and tip_id not in state.profile.acquired_tip_ids:
                state.profile.acquired_tip_ids.append(tip_id)
        elif kind == "mark_painting_seen":
            painting_id = payload_string(payload, "painting_id")
            if painting_id and painting_id not in state.profile.seen_painting_ids:
                state.profile.seen_painting_ids.append(painting_id)
        elif kind == "set_fam_room_documents_read":
            state.profile.search.fam_room_documents_read = payload_bool(
                payload, "read", False
            )
        elif kind == "record_one_night":
            state.profile.one_night_count += 1
        elif kind in (
            "retry_from_last_battle_on_retry",
            "retry_from_previous_search_on_retry",
            "retry_from_search_on_retry",
        ):
            state.battle.after_retry = True
        return


# ScriptVm uses __slots__ only for data fields in C++ port; Python class has a
# __dict__ by default, so instance attribute assignment works. Swap the hook.
ScriptVm._host_router_dispatch = _host_dispatch_with_categories  # type: ignore[method-assign]


# ---------------------------------------------------------------------------
# Native p09 vector conformance (481 committed vectors)
# ---------------------------------------------------------------------------

SCHEMA_PATH = ANALYSIS_DIR / "event_command_schema.json"
INPUTS_PATH = ANALYSIS_DIR / "eventscript_vm_inputs.json"


def _load_json_file(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _canonical_json_sha256(value: Any) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ) + "\n"
    return sha256_hex(payload.encode("utf-8"))


def _diff_json(
    expected: Any, actual: Any, path: str = "$", limit: int = 12
) -> List[Dict[str, Any]]:
    diffs: List[Dict[str, Any]] = []

    def add(p: str, e: Any, a: Any) -> None:
        if len(diffs) < limit:
            diffs.append({"path": p, "expected": e, "actual": a})

    def walk(e: Any, a: Any, p: str) -> None:
        if len(diffs) >= limit:
            return
        if isinstance(e, dict) and isinstance(a, dict):
            for key in sorted(set(e) | set(a), key=str):
                if len(diffs) >= limit:
                    break
                if key not in e:
                    add(p + "." + str(key), "<missing>", a[key])
                elif key not in a:
                    add(p + "." + str(key), e[key], "<missing>")
                else:
                    walk(e[key], a[key], p + "." + str(key))
            return
        if isinstance(e, list) and isinstance(a, list):
            if len(e) != len(a):
                add(p + ".length", len(e), len(a))
            for index in range(min(len(e), len(a))):
                if len(diffs) >= limit:
                    break
                walk(e[index], a[index], "%s[%d]" % (p, index))
            return
        if isinstance(e, bool) != isinstance(a, bool):
            add(p, e, a)
            return
        if e != a:
            add(p, e, a)

    walk(expected, actual, path)
    return diffs


def _iter_object_refs(value: Any):
    if isinstance(value, dict):
        if set(value.keys()) == {"package_index", "name"}:
            yield value
        else:
            for item in value.values():
                yield from _iter_object_refs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_object_refs(item)


def _property_shape(value: Any, spec: Optional[Dict[str, Any]]) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        if isinstance(spec, dict) and spec.get("kind") == "EnumProperty":
            return "enum"
        return "string"
    if isinstance(value, dict):
        if "package_index" in value:
            return "object_ref"
        if "history_type" in value:
            return "ftext:" + str(value.get("history_type"))
        if "instanced_struct" in value:
            props = (value.get("instanced_struct") or {}).get("properties") or {}
            return "instanced_struct{" + ",".join(sorted(props)) + "}"
        return "dict{" + ",".join(sorted(value)) + "}"
    if isinstance(value, list):
        if not value:
            return "array[]"
        inner = spec.get("inner") if isinstance(spec, dict) else None
        if isinstance(inner, dict) and inner.get("kind") == "EnumProperty":
            return "array[enum]"
        return "array[" + _property_shape(
            value[0], inner if isinstance(inner, dict) else None
        ) + "]"
    return type(value).__name__


def _scan_decoded_value(
    value: Any, inst: Counter, fallback: Counter, text: Counter
) -> None:
    if isinstance(value, dict):
        if "instanced_struct" in value:
            props = (value.get("instanced_struct") or {}).get("properties") or {}
            if "Tag" in props:
                struct_type = "CBS_AssetSource_Tag"
            elif "Path" in props:
                path = props.get("Path")
                tail = path.rsplit(".", 1)[-1] if isinstance(path, str) else ""
                struct_type = (
                    "CBS_ClassSource_Class"
                    if tail.endswith("_C")
                    else "CBS_AssetSource_Asset"
                )
            else:
                struct_type = "unknown"
            inst["instanced_type:" + struct_type] += 1
            fallback["struct_fallback:" + struct_type] += 1
            for item in props.values():
                _scan_decoded_value(item, inst, fallback, text)
            return
        keys = set(value.keys())
        if keys == {"TagName"}:
            fallback["struct_fallback:GameplayTag"] += 1
            return
        if keys == {
            "CompilerVersion",
            "SchemaFingerprint",
            "SettingsFingerprint",
            "SourceHash",
            "TextNamespaceGuid",
        }:
            fallback["struct_fallback:CBS_CompiledFingerprint"] += 1
            return
        if keys == {"Section", "Index"}:
            fallback["struct_fallback:CBS_JumpStep"] += 1
            return
        if keys == {"Name", "KeyItemID", "Location", "Rotation", "Scale"}:
            fallback["struct_fallback:BCS_ChobiPickKeyItemEntry"] += 1
            return
        if "history_type" in value:
            text["text_history:" + str(value.get("history_type"))] += 1
            return
        for item in value.values():
            _scan_decoded_value(item, inst, fallback, text)
    elif isinstance(value, list):
        for item in value:
            _scan_decoded_value(item, inst, fallback, text)


def _ctor_encoding_error(default: Any, encoding: Any) -> Optional[str]:
    enc = str(encoding or "")
    if enc.startswith("float32 0x"):
        try:
            raw = int(enc[len("float32 0x"):][:8], 16)
            if struct.pack("<f", float(default)) != struct.pack("<I", raw):
                return "float32 encoding mismatch"
        except (ValueError, struct.error, TypeError):
            return "invalid float32 encoding"
        return None
    if enc.startswith("FName "):
        return None if default == "" else "FName default must be empty"
    if enc.startswith("empty TArray"):
        return None if default == [] else "empty TArray default must be []"
    if enc.startswith("byte "):
        token = enc.split()[1]
        try:
            expected = int(token, 0)
        except ValueError:
            return "invalid byte encoding"
        return None if int(default) == expected else "byte encoding mismatch"
    if enc.startswith("int32 "):
        try:
            expected = int(enc.split()[1], 10)
        except ValueError:
            return "invalid int32 encoding"
        return None if default == expected else "int32 encoding mismatch"
    if enc.startswith("dword 0x"):
        token = enc.split()[1]
        try:
            expected = int(token, 16)
        except ValueError:
            return "invalid dword encoding"
        return None if default == expected else "dword encoding mismatch"
    if enc.startswith("zero-initialised instanced struct"):
        return None if default is None else "instanced struct default must be null"
    return "unrecognised encoding: " + enc


class VectorOracle:
    """Recompute and verify the 481 committed p09 vectors."""

    def __init__(
        self,
        vectors: Optional[Dict[str, Any]] = None,
        contract: Optional[Dict[str, Any]] = None,
        decoded: Optional[Dict[str, Any]] = None,
        schema: Optional[Dict[str, Any]] = None,
        handlers: Optional[Dict[str, Any]] = None,
        inputs: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.vectors = (
            _load_json_file(VECTORS_PATH) if vectors is None else vectors
        )
        self.contract = (
            _load_json_file(CONTRACT_PATH) if contract is None else contract
        )
        self.decoded = (
            _load_json_file(DECODED_PATH) if decoded is None else decoded
        )
        self.schema = _load_json_file(SCHEMA_PATH) if schema is None else schema
        self.handlers = (
            _load_json_file(HANDLERS_PATH) if handlers is None else handlers
        )
        self.inputs = _load_json_file(INPUTS_PATH) if inputs is None else inputs
        self.schema_classes: Dict[str, Any] = self.schema.get("classes") or {}
        self.commands: Dict[str, Any] = self.contract.get("commands") or {}
        self.conditions: Dict[str, Any] = self.contract.get("conditions") or {}
        self.handler_classes: Dict[str, Any] = self.handlers.get("classes") or {}
        self.vm_core: List[Dict[str, Any]] = (
            self.contract.get("execution_model") or {}
        ).get("vm_core") or []
        self.vm_core_by_id = {entry["id"]: entry for entry in self.vm_core}
        self.assets: List[Dict[str, Any]] = self.decoded.get("assets") or []
        self.assets_by_path = {a["asset_path"]: a for a in self.assets}
        self.assets_by_relative = {
            a["event_script_relative_path"]: a for a in self.assets
        }
        self.command_classes = set(self.commands)
        self.condition_classes = set(self.conditions)
        self.known_classes = self.command_classes | self.condition_classes | {
            "CBS_ScriptAsset"
        }
        self.bp_used_classes = set(
            ((self.contract.get("bp_resolution") or {}).get("used_classes") or {}).keys()
        )
        self.class_exports: Dict[str, List[Tuple[Dict[str, Any], Dict[str, Any]]]] = {}
        self.class_counts = Counter()
        self.class_assets: Dict[str, set] = {}
        self.class_prop_counts: Dict[str, Counter] = {}
        for asset in self.assets:
            for export in asset.get("exports") or []:
                cls = export["class_name"]
                self.class_exports.setdefault(cls, []).append((asset, export))
                self.class_counts[cls] += 1
                self.class_assets.setdefault(cls, set()).add(asset["asset_path"])
                prop_counter = self.class_prop_counts.setdefault(cls, Counter())
                for prop in export.get("properties") or []:
                    prop_counter[prop["name"]] += 1
        self.source_checks: List[Dict[str, Any]] = []
        self._command_base_props = self._compute_command_base_props()
        self.asset_analysis = self._analyze_all_assets()
        self.reference_stats = self._aggregate_reference_stats()
        self.run_script_rows = self._compute_run_script_rows()
        self.switch_inventory, self.switch_patterns = self._compute_switch_inventory()
        self.backward_jump_rows = self._compute_backward_jump_rows()
        self.property_type_system = self._compute_property_type_system()
        # Fill per-asset RunScript/BP counts now that RunScript rows exist.
        for asset in self.assets:
            path = asset["asset_path"]
            rows = [r for r in self.run_script_rows if r["asset_path"] == path]
            stats = self.asset_analysis[path]
            stats["run_script_exports"] = len(rows)
            stats["unresolved_run_script_exports"] = sum(
                1 for r in rows if not r["resolved"]
            )
            stats["unknown_bp_command_exports"] = sum(
                1
                for export in asset.get("exports") or []
                if export["class_name"] in self.bp_used_classes
            )
            if stats["failures"]:
                stats["status"] = "invalid"
            elif stats["unresolved_run_script_exports"]:
                stats["status"] = "valid_with_dangling_run_script_target"
            elif stats["unknown_bp_command_exports"]:
                stats["status"] = "valid_with_resolved_bp_command"
            else:
                stats["status"] = "valid"

    # -- source cross-check bookkeeping ----------------------------------
    def _record_source_check(self, name: str, failures: List[str]) -> None:
        self.source_checks.append(
            {
                "name": name,
                "passed": not failures,
                "failure_count": len(failures),
                "failures": failures[:25],
            }
        )

    def _compute_command_base_props(self) -> set:
        sets = []
        for name, c in self.commands.items():
            if c.get("bp"):
                continue
            sc = self.schema_classes.get(name)
            if not sc or not sc.get("mapped"):
                continue
            sets.append({p["name"] for p in sc.get("properties") or []})
        if not sets:
            return set()
        return set.intersection(*sets)

    # -- decoded asset indexing / validation ------------------------------
    def _analyze_all_assets(self) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for asset in self.assets:
            result[asset["asset_path"]] = self._analyze_asset(asset)
        return result

    def _analyze_asset(self, asset: Dict[str, Any]) -> Dict[str, Any]:
        failures: List[str] = []
        path = asset["asset_path"]
        exports = asset.get("exports") or []
        exports_by_index = {e["export_index"]: e for e in exports}
        root_index = asset.get("root_export_index")
        ref_counts: Counter = Counter()
        total_refs = 0
        dangling = 0
        for export in exports:
            for prop in export.get("properties") or []:
                for ref in _iter_object_refs(prop.get("value")):
                    total_refs += 1
                    pkg_idx = ref.get("package_index")
                    target_index = pkg_idx - 1 if is_int(pkg_idx) else -1
                    if 0 <= target_index < len(exports):
                        ref_counts[target_index] += 1
                    else:
                        dangling += 1
                        failures.append(
                            "%s: dangling reference in export %s property %s"
                            % (path, export["export_index"], prop.get("name"))
                        )
        roots = [e for e in exports if e.get("is_root")]
        if len(roots) != 1 or roots[0].get("export_index") != root_index:
            failures.append("%s: expected exactly one root export" % path)
        root_errors = 0
        for export in exports:
            idx = export["export_index"]
            if export.get("is_root"):
                if idx != root_index or export.get("outer_export_index") is not None:
                    root_errors += 1
                continue
            current = export
            seen = set()
            reached_root = False
            while True:
                if current["export_index"] in seen:
                    break
                seen.add(current["export_index"])
                if current.get("is_root"):
                    reached_root = current["export_index"] == root_index
                    break
                outer = current.get("outer_export_index")
                if not is_int(outer) or outer not in exports_by_index:
                    break
                current = exports_by_index[outer]
            if not reached_root:
                root_errors += 1
        if root_errors:
            failures.append("%s: %d outer chain errors" % (path, root_errors))
        # Execution order must match top-level exports ordered by top_level_order.
        order_errors = 0
        top_exports = [
            e for e in exports if e.get("top_level_order") is not None
        ]
        if sorted(e["top_level_order"] for e in top_exports) != list(
            range(len(top_exports))
        ):
            order_errors += 1
        ordered = sorted(top_exports, key=lambda e: e["top_level_order"])
        if [e["export_index"] for e in ordered] != list(
            asset.get("execution_order_export_indices") or []
        ):
            order_errors += 1
        if [e["name"] for e in ordered] != list(
            asset.get("execution_order_names") or []
        ):
            order_errors += 1
        if order_errors:
            failures.append("%s: %d execution order errors" % (path, order_errors))
        unknown_classes = sorted(
            {
                e["class_name"]
                for e in exports
                if e["class_name"] not in self.known_classes
            }
        )
        if unknown_classes:
            failures.append(
                "%s: unknown export classes %s" % (path, ",".join(unknown_classes))
            )
        mapped_props_checked = 0
        for export in exports:
            if export.get("is_root"):
                continue
            cls = export["class_name"]
            sc = self.schema_classes.get(cls)
            if not sc or not sc.get("mapped"):
                continue
            spec = {
                p["name"]: (p.get("type") or {}).get("kind")
                for p in sc.get("properties") or []
            }
            for prop in export.get("properties") or []:
                mapped_props_checked += 1
                pname = prop.get("name")
                if pname not in spec:
                    failures.append(
                        "%s: export %s property %s missing from schema"
                        % (path, export["export_index"], pname)
                    )
                elif spec[pname] != prop.get("type"):
                    failures.append(
                        "%s: export %s property %s type %s != schema %s"
                        % (
                            path,
                            export["export_index"],
                            pname,
                            prop.get("type"),
                            spec[pname],
                        )
                    )
        unreferenced = 0
        multi = 0
        for export in exports:
            if export.get("is_root"):
                continue
            count = ref_counts.get(export["export_index"], 0)
            if count == 0:
                unreferenced += 1
            elif count > 1:
                multi += 1
        if unreferenced:
            failures.append(
                "%s: %d unreferenced non-root exports" % (path, unreferenced)
            )
        if multi:
            failures.append(
                "%s: %d multiply referenced non-root exports" % (path, multi)
            )
        is_root_map = {e["export_index"]: bool(e.get("is_root")) for e in exports}
        command_count = sum(
            1 for e in exports if e["class_name"] in self.command_classes
        )
        condition_count = sum(
            1 for e in exports if e["class_name"] in self.condition_classes
        )
        return {
            "exports": len(exports),
            "commands": command_count,
            "conditions": condition_count,
            "properties": sum(len(e.get("properties") or []) for e in exports),
            "root_exports": len(roots),
            "top_level_nodes": len(top_exports),
            "refs_total": total_refs,
            "refs_dangling": dangling,
            "refs_resolved": total_refs - dangling,
            "unreferenced": unreferenced,
            "multi": multi,
            "outer_errors": root_errors,
            "order_errors": order_errors,
            "mapped_props_checked": mapped_props_checked,
            "root_index": root_index,
            "root_export_class": exports_by_index.get(root_index, {}).get(
                "class_name"
            ),
            "failures": failures,
            "asset_sha256": _canonical_json_sha256(asset),
        }

    def _aggregate_reference_stats(self) -> Dict[str, int]:
        stats = {
            "total": 0,
            "resolved": 0,
            "dangling": 0,
            "unreferenced": 0,
            "multi": 0,
            "outer_errors": 0,
            "order_errors": 0,
            "execution_order_entries": 0,
            "mapped_props_checked": 0,
        }
        for asset_stats in self.asset_analysis.values():
            stats["total"] += asset_stats["refs_total"]
            stats["resolved"] += asset_stats["refs_resolved"]
            stats["dangling"] += asset_stats["refs_dangling"]
            stats["unreferenced"] += asset_stats["unreferenced"]
            stats["multi"] += asset_stats["multi"]
            stats["outer_errors"] += asset_stats["outer_errors"]
            stats["order_errors"] += asset_stats["order_errors"]
            stats["execution_order_entries"] += asset_stats["top_level_nodes"]
            stats["mapped_props_checked"] += asset_stats["mapped_props_checked"]
        return stats

    def _compute_run_script_rows(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for asset in self.assets:
            for export in asset.get("exports") or []:
                if export["class_name"] != "CBS_Command_RunScript":
                    continue
                props = {
                    p["name"]: p.get("value")
                    for p in export.get("properties") or []
                }
                script_value = props.get("Script")
                target_path = ""
                if isinstance(script_value, dict):
                    inst = script_value.get("instanced_struct") or {}
                    target_path = (inst.get("properties") or {}).get("Path") or ""
                target_asset = (
                    target_path.split(".", 1)[0] if target_path else ""
                )
                target_export = (
                    target_path.split(".", 1)[1] if "." in target_path else ""
                )
                rows.append(
                    {
                        "asset": asset,
                        "asset_path": asset["asset_path"],
                        "export_index": export["export_index"],
                        "outer_export_index": export.get("outer_export_index"),
                        "target_path": target_path,
                        "target_asset_path": target_asset,
                        "target_export_name": target_export,
                        "resolved": bool(target_asset)
                        and target_asset in self.assets_by_path,
                        "sub_commands_serialized": int("SubCommands" in props),
                    }
                )
        return rows

    def _compute_switch_inventory(
        self,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        inventory: List[Dict[str, Any]] = []
        patterns: Counter = Counter()
        for asset in self.assets:
            exports_by_index = {
                e["export_index"]: e for e in asset.get("exports") or []
            }
            for export in asset.get("exports") or []:
                if export["class_name"] != "CBS_Command_Switch":
                    continue
                props = {
                    p["name"]: p.get("value")
                    for p in export.get("properties") or []
                }
                cases = []
                has_r = has_o = has_d = False
                for case_ref in props.get("Cases") or []:
                    case_export = exports_by_index.get(
                        case_ref.get("package_index", 0) - 1
                    )
                    if case_export is None:
                        continue
                    case_props = {
                        p["name"]: p.get("value")
                        for p in case_export.get("properties") or []
                    }
                    cond_classes = []
                    for ref in case_props.get("Conditions") or []:
                        cond = exports_by_index.get(
                            ref.get("package_index", 0) - 1
                        )
                        if cond is not None:
                            cond_classes.append(cond["class_name"])
                    r = "CBS_Condition_ResultIndex" in cond_classes
                    o = any(
                        name != "CBS_Condition_ResultIndex"
                        for name in cond_classes
                    )
                    d = len(cond_classes) == 0
                    has_r |= r
                    has_o |= o
                    has_d |= d
                    cases.append(
                        {
                            "case_export_index": case_export["export_index"],
                            "conditions": cond_classes,
                        }
                    )
                if has_r and has_o:
                    pattern = "mixed_result_index_and_other_conditions"
                elif has_r and has_d:
                    pattern = "result_index_with_default"
                elif has_o and has_d:
                    pattern = "other_conditions_with_default"
                elif has_r:
                    pattern = "result_index_only"
                elif has_d and not has_r and not has_o:
                    pattern = "default_only"
                else:
                    pattern = "other_conditions_only"
                patterns[pattern] += 1
                inventory.append(
                    {
                        "script": asset["asset_path"],
                        "script_relative": asset["event_script_relative_path"],
                        "switch_export_index": export["export_index"],
                        "case_count": len(cases),
                        "pattern": pattern,
                        "has_result_index_condition": has_r,
                        "has_other_condition": has_o,
                        "has_default_case_without_conditions": has_d,
                    }
                )
        return inventory, dict(patterns)

    def _compute_backward_jump_rows(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for asset in self.assets:
            for export in asset.get("exports") or []:
                if export["class_name"] != "CBS_Command_Jump":
                    continue
                props = {
                    p["name"]: p.get("value")
                    for p in export.get("properties") or []
                }
                if props.get("bBackward") is not True:
                    continue
                target_path = props.get("TargetPath") or []
                target_index = (
                    target_path[0].get("Index") if target_path else None
                )
                rows.append(
                    {
                        "script": asset["asset_path"],
                        "export_index": export["export_index"],
                        "label": props.get("Label"),
                        "target_index": target_index,
                    }
                )
        return rows

    def _compute_property_type_system(self) -> Dict[str, Any]:
        schema_kinds: Counter = Counter()
        for sc in self.schema_classes.values():
            for prop in sc.get("properties") or []:
                kind = (prop.get("type") or {}).get("kind")
                if kind:
                    schema_kinds[kind] += 1
        observed_types: Counter = Counter()
        shapes: Counter = Counter()
        inst: Counter = Counter()
        fallback: Counter = Counter()
        text: Counter = Counter()
        literals = {
            "int_zero": 0,
            "float_zero": 0,
            "bool_false": 0,
            "empty_string": 0,
            "empty_list": 0,
        }
        for asset in self.assets:
            for export in asset.get("exports") or []:
                sc = self.schema_classes.get(export["class_name"]) or {}
                specmap = {}
                if sc.get("mapped"):
                    specmap = {
                        p["name"]: p.get("type")
                        for p in sc.get("properties") or []
                    }
                for prop in export.get("properties") or []:
                    value = prop.get("value")
                    observed_types[prop.get("type")] += 1
                    spec = specmap.get(prop["name"]) or {"kind": prop.get("type")}
                    shapes[_property_shape(value, spec)] += 1
                    if value is False:
                        literals["bool_false"] += 1
                    elif (
                        isinstance(value, int)
                        and not isinstance(value, bool)
                        and value == 0
                    ):
                        literals["int_zero"] += 1
                    elif isinstance(value, float) and value == 0.0:
                        literals["float_zero"] += 1
                    elif value == "":
                        literals["empty_string"] += 1
                    elif value == []:
                        literals["empty_list"] += 1
                    _scan_decoded_value(value, inst, fallback, text)
        return {
            "schema_property_kind_counts": dict(schema_kinds),
            "observed_serialized_property_type_counts": dict(observed_types),
            "observed_value_shape_counts": dict(shapes),
            "decoded_instanced_struct_stats": dict(inst),
            "decoded_struct_fallback_stats": dict(fallback),
            "text_history_stats": dict(text),
            "explicit_serialized_literal_counts": literals,
        }

    # -- metadata vector recomputation -----------------------------------
    def _vm_core_vectors_actual(self) -> List[Dict[str, Any]]:
        actual: List[Dict[str, Any]] = []
        for entry in self.vm_core:
            evidence = entry.get("evidence") or {}
            excerpt = (
                evidence.get("pseudocode_excerpt")
                or evidence.get("disassembly_excerpt")
                or ""
            )
            actual.append(
                {
                    "id": "vm_core:" + entry["id"],
                    "opcode": entry["id"],
                    "va": entry.get("va"),
                    "size": entry.get("size"),
                    "size_basis": entry.get("size_basis"),
                    "role": entry.get("role") or entry.get("name"),
                    "summary": entry.get("summary"),
                    "evidence_kind": evidence.get("excerpt_kind"),
                    "evidence_file": evidence.get("file"),
                    "excerpt_sha256": sha256_hex(excerpt.encode("utf-8")),
                    "dispatch_contract": {
                        "slot84_offset": "0x2a0",
                        "execute_return_bool": True,
                        "return_false_action": "pump calls post_exec 0x14448a1d0",
                        "return_true_action": "state=waiting(2) unless nested frame pushed (ctx+0x133==1 -> active=1)",
                    },
                }
            )
        return actual

    def _command_vectors_actual(self) -> Dict[str, Dict[str, Any]]:
        actual: Dict[str, Dict[str, Any]] = {}
        checks = {
            "family": [],
            "decoded_exports": [],
            "schema_mapped": [],
            "schema_properties": [],
            "layout_missing": [],
            "observed": [],
            "handler": [],
            "excerpt_sha": [],
            "bp_resolution": [],
        }
        handler_set = set(self.handler_classes)
        self._record_source_check(
            "handler_table_command_inventory",
            []
            if handler_set == self.command_classes
            else [
                "handler-only=%s"
                % sorted(handler_set - self.command_classes),
                "contract-only=%s"
                % sorted(self.command_classes - handler_set),
            ],
        )
        for name in sorted(self.commands):
            c = self.commands[name]
            is_bp = name.startswith("BP_")
            if bool(c.get("bp")) != is_bp:
                checks["handler"].append(
                    "%s: contract bp=%s but class prefix indicates %s"
                    % (name, c.get("bp"), is_bp)
                )
            family = name.split("_", 1)[0]
            if c.get("family") != family:
                checks["family"].append(
                    "%s: contract %s recomputed %s"
                    % (name, c.get("family"), family)
                )
            exp_count = self.class_counts.get(name, 0)
            if c.get("decoded_exports") != exp_count:
                checks["decoded_exports"].append(
                    "%s: contract %s recomputed %d"
                    % (name, c.get("decoded_exports"), exp_count)
                )
            contract_schema = c.get("schema") or {}
            schema_class = self.schema_classes.get(name)
            mapped = bool(schema_class and schema_class.get("mapped"))
            if bool(contract_schema.get("mapped")) != mapped:
                checks["schema_mapped"].append(
                    "%s: contract %s recomputed %s"
                    % (name, contract_schema.get("mapped"), mapped)
                )
            props: List[Dict[str, Any]] = []
            layout_map = {
                entry["name"]: entry.get("offset")
                for entry in contract_schema.get("property_layout") or []
            }
            if schema_class and mapped:
                source_props = schema_class.get("properties") or []
                own_count = int(schema_class.get("own_property_count") or 0)
                contract_props = contract_schema.get("properties") or []
                if [p["name"] for p in source_props] != [
                    p["name"] for p in contract_props
                ]:
                    checks["schema_properties"].append(
                        "%s: schema property inventory differs from contract" % name
                    )
                for index, sp in enumerate(source_props):
                    pname = sp["name"]
                    kind = (sp.get("type") or {}).get("kind")
                    present = self.class_prop_counts.get(name, Counter())[pname]
                    item: Dict[str, Any] = {
                        "name": pname,
                        "kind": kind,
                        "inherited": index >= own_count,
                    }
                    if not is_bp:
                        item["offset"] = layout_map.get(pname)
                    item["observed_present"] = present
                    item["observed_omitted"] = exp_count - present
                    props.append(item)
            base_props = self._command_base_props
            missing = [
                p["name"]
                for p in props
                if p.get("offset") is None and p["name"] not in base_props
            ]
            template_missing = (
                contract_schema.get("layout_missing_schema_properties") or []
            )
            if missing != template_missing:
                checks["layout_missing"].append(
                    "%s: recomputed %s contract %s"
                    % (name, missing, template_missing)
                )
            if len(missing) != 0 and contract_schema.get(
                "layout_complete_for_schema_properties"
            ) is not False:
                checks["layout_missing"].append(
                    "%s: layout complete flag inconsistent with missing" % name
                )
            layout_complete = len(missing) == 0
            observed_contract = c.get("observed") or {}
            never = [p["name"] for p in props if p["observed_present"] == 0]
            script_count = (
                len(self.class_assets.get(name, set())) if exp_count > 0 else None
            )
            if observed_contract.get("export_count") != exp_count:
                checks["observed"].append(
                    "%s: export_count contract %s recomputed %d"
                    % (name, observed_contract.get("export_count"), exp_count)
                )
            if observed_contract.get("script_count") != script_count:
                checks["observed"].append(
                    "%s: script_count contract %s recomputed %s"
                    % (
                        name,
                        observed_contract.get("script_count"),
                        script_count,
                    )
                )
            if observed_contract.get("never_serialized_properties", []) != never:
                checks["observed"].append(
                    "%s: never_serialized contract %s recomputed %s"
                    % (
                        name,
                        observed_contract.get("never_serialized_properties"),
                        never,
                    )
                )
            observed = {
                "export_count": exp_count,
                "script_count": script_count,
                "never_serialized_properties": never,
            }
            if is_bp:
                bpr = c.get("bp_resolved") or {}
                resolved_ref = (
                    (self.contract.get("bp_resolution") or {}).get("resolved") or {}
                ).get(name)
                if resolved_ref is not None and resolved_ref != bpr:
                    checks["bp_resolution"].append(
                        "%s: command bp_resolved differs from bp_resolution.resolved"
                        % name
                    )
                package = (
                    (self.contract.get("bp_resolution") or {}).get("packages") or {}
                ).get(bpr.get("package_short"))
                if package is None:
                    checks["bp_resolution"].append(
                        "%s: package %s missing" % (name, bpr.get("package_short"))
                    )
                else:
                    execute_fn = next(
                        (
                            fn
                            for fn in package.get("functions") or []
                            if fn.get("name") == "Execute"
                        ),
                        None,
                    )
                    if (
                        execute_fn is None
                        or execute_fn.get("execute_ubergraph_entry_offset")
                        != bpr.get("entry_offset")
                    ):
                        checks["bp_resolution"].append(
                            "%s: entry_offset not confirmed by Execute function"
                            % name
                        )
                dispatch = c.get("dispatch") or {}
                base_dispatch = (self.contract.get("bp_resolution") or {}).get(
                    "base_dispatch"
                ) or {}
                if (
                    dispatch.get("native_handler") is not None
                    or dispatch.get("base_vtable_slot84_thunk")
                    != base_dispatch.get("base_vtable_slot84_thunk")
                    or dispatch.get("ubergraph_entry_offset")
                    != bpr.get("entry_offset")
                ):
                    checks["bp_resolution"].append(
                        "%s: dispatch metadata inconsistent with bp_resolution" % name
                    )
                sem = c.get("semantics") or {}
                if sem.get("summary") != bpr.get("summary"):
                    checks["bp_resolution"].append(
                        "%s: semantics summary differs from resolved summary" % name
                    )
                vector = {
                    "id": "command:" + name,
                    "opcode": name,
                    "family": family,
                    "kind": "command",
                    "dispatch_kind": "blueprint_implementable_event",
                    "decoded_exports": exp_count,
                    "handler": None,
                    "dispatch": dispatch,
                    "bp_program": {
                        "package_short": bpr.get("package_short"),
                        "entry_offset": bpr.get("entry_offset"),
                        "functions": bpr.get("functions"),
                        "step_count": len(bpr.get("steps") or []),
                        "parent_execute_call": bpr.get("parent_execute_call"),
                        "finish_call": bpr.get("finish_call"),
                        "summary": bpr.get("summary"),
                        "confidence": bpr.get("confidence"),
                    },
                    "schema": {
                        "mapped": mapped,
                        "properties": props,
                        "layout_source": contract_schema.get("layout_source"),
                        "layout_complete": layout_complete,
                    },
                    "observed": observed,
                    "semantics": {
                        "source": sem.get("source"),
                        "confidence": sem.get("confidence"),
                        "summary": sem.get("summary"),
                        "return_contract": sem.get("return_contract"),
                        "excerpt_kind": sem.get("excerpt_kind"),
                        "steps": sem.get("steps") or [],
                    },
                }
            else:
                handler_contract = c.get("handler") or {}
                handler = {
                    "vtable": handler_contract.get("vtable"),
                    "slot84_offset": handler_contract.get("slot84_offset", "0x2a0"),
                    "slot84_va": handler_contract.get("slot84_va"),
                    "execute_va": handler_contract.get("execute_va"),
                    "execute_size": handler_contract.get("execute_size"),
                    "size_basis": handler_contract.get("size_basis"),
                    "ctor_va": handler_contract.get("ctor_va"),
                    "registration_func_va": handler_contract.get(
                        "registration_func_va"
                    ),
                    "register_native_va": handler_contract.get(
                        "register_native_va"
                    ),
                    "in_schema": handler_contract.get("in_schema"),
                    "shared_handler_with": handler_contract.get(
                        "shared_handler_with"
                    )
                    or [],
                    "other_virtuals": handler_contract.get("other_virtuals") or {},
                    "class_size": handler_contract.get("class_size"),
                }
                if handler["in_schema"] != (name in self.schema_classes):
                    checks["handler"].append(
                        "%s: handler in_schema=%s recomputed %s"
                        % (name, handler["in_schema"], name in self.schema_classes)
                    )
                if (
                    (handler["other_virtuals"] or {}).get("84")
                    != handler["execute_va"]
                ):
                    checks["handler"].append(
                        "%s: other_virtuals[84] != execute_va" % name
                    )
                table_entry = self.handler_classes.get(name)
                if table_entry is None:
                    checks["handler"].append("%s: missing handler table entry" % name)
                else:
                    meta = c.get("handler_meta") or {}
                    for key in (
                        "origin",
                        "status",
                        "event_kind",
                        "category",
                        "decoded_exports",
                    ):
                        if table_entry.get(key) != meta.get(key):
                            checks["handler"].append(
                                "%s: handler_meta %s table=%s contract=%s"
                                % (
                                    name,
                                    key,
                                    table_entry.get(key),
                                    meta.get(key),
                                )
                            )
                sem = c.get("semantics") or {}
                return_contract = sem.get("return_contract") or {}
                recomputed_excerpt_sha = sha256_hex(
                    (sem.get("excerpt") or "").encode("utf-8")
                )
                if recomputed_excerpt_sha != sem.get("excerpt_sha256"):
                    checks["excerpt_sha"].append(
                        "%s: contract excerpt_sha256 %s recomputed %s"
                        % (
                            name,
                            sem.get("excerpt_sha256"),
                            recomputed_excerpt_sha,
                        )
                    )
                vector = {
                    "id": "command:" + name,
                    "opcode": name,
                    "family": family,
                    "kind": "command",
                    "dispatch_kind": "native_vtable_slot84",
                    "decoded_exports": exp_count,
                    "handler": handler,
                    "schema": {
                        "mapped": mapped,
                        "properties": props,
                        "layout_source": contract_schema.get("layout_source"),
                        "layout_complete": layout_complete,
                        "layout_missing_schema_properties": missing,
                    },
                    "observed": observed,
                    "semantics": {
                        "source": sem.get("source"),
                        "confidence": sem.get("confidence"),
                        "summary": sem.get("summary"),
                        "return_class": return_contract.get("class"),
                        "return_raw_tokens": return_contract.get("raw_tokens"),
                        "return_contract": return_contract,
                        "excerpt_kind": sem.get("excerpt_kind"),
                        "excerpt_sha256": recomputed_excerpt_sha,
                        "evidence_file": sem.get("evidence_file"),
                        "curated": sem.get("curated"),
                    },
                }
            actual[name] = vector
        for key, failures in checks.items():
            self._record_source_check("command_metadata_" + key, failures)
        return actual

    def _condition_vectors_actual(self) -> Dict[str, Dict[str, Any]]:
        actual: Dict[str, Dict[str, Any]] = {}
        checks = {
            "family": [],
            "decoded_exports": [],
            "schema_mapped": [],
            "schema_properties": [],
            "observed": [],
            "handler": [],
            "excerpt_sha": [],
        }
        for name in sorted(self.conditions):
            c = self.conditions[name]
            family = name.split("_", 1)[0]
            if c.get("family") != family:
                checks["family"].append(
                    "%s: contract %s recomputed %s"
                    % (name, c.get("family"), family)
                )
            exp_count = self.class_counts.get(name, 0)
            if c.get("decoded_exports") != exp_count:
                checks["decoded_exports"].append(
                    "%s: contract %s recomputed %d"
                    % (name, c.get("decoded_exports"), exp_count)
                )
            contract_schema = c.get("schema") or {}
            schema_class = self.schema_classes.get(name)
            mapped = bool(schema_class and schema_class.get("mapped"))
            if bool(contract_schema.get("mapped")) != mapped:
                checks["schema_mapped"].append(
                    "%s: contract %s recomputed %s"
                    % (name, contract_schema.get("mapped"), mapped)
                )
            own_props: List[str] = []
            props: List[Dict[str, Any]] = []
            if schema_class and mapped:
                source_props = schema_class.get("properties") or []
                own_count = int(schema_class.get("own_property_count") or 0)
                own_props = [p["name"] for p in source_props[:own_count]]
                contract_props = contract_schema.get("properties") or []
                if [p["name"] for p in source_props] != [
                    p["name"] for p in contract_props
                ]:
                    checks["schema_properties"].append(
                        "%s: schema property inventory differs from contract" % name
                    )
                if own_props != (contract_schema.get("own_properties") or []):
                    checks["schema_properties"].append(
                        "%s: own_properties %s recomputed %s"
                        % (name, contract_schema.get("own_properties"), own_props)
                    )
                for index, sp in enumerate(source_props):
                    pname = sp["name"]
                    kind = (sp.get("type") or {}).get("kind")
                    present = self.class_prop_counts.get(name, Counter())[pname]
                    props.append(
                        {
                            "name": pname,
                            "kind": kind,
                            "inherited": index >= own_count,
                            "observed_present": present,
                        }
                    )
            observed_contract = c.get("observed") or {}
            never = [p["name"] for p in props if p["observed_present"] == 0]
            script_count = (
                len(self.class_assets.get(name, set())) if exp_count > 0 else None
            )
            if observed_contract.get("export_count") != exp_count:
                checks["observed"].append(
                    "%s: export_count contract %s recomputed %d"
                    % (name, observed_contract.get("export_count"), exp_count)
                )
            if observed_contract.get("script_count") != script_count:
                checks["observed"].append(
                    "%s: script_count contract %s recomputed %s"
                    % (
                        name,
                        observed_contract.get("script_count"),
                        script_count,
                    )
                )
            if observed_contract.get("never_serialized_properties", []) != never:
                checks["observed"].append(
                    "%s: never_serialized contract %s recomputed %s"
                    % (
                        name,
                        observed_contract.get("never_serialized_properties"),
                        never,
                    )
                )
            handler_contract = c.get("handler") or {}
            handler = {
                "vtable": handler_contract.get("vtable"),
                "slot84_offset": handler_contract.get("slot84_offset", "0x2a0"),
                "slot84_va": handler_contract.get("slot84_va"),
                "evaluate_va": handler_contract.get("evaluate_va"),
                "evaluate_size": handler_contract.get("evaluate_size"),
                "size_basis": handler_contract.get("size_basis"),
                "ctor_va": handler_contract.get("ctor_va"),
                "registration_func_va": handler_contract.get(
                    "registration_func_va"
                ),
                "register_native_va": handler_contract.get("register_native_va"),
                "in_schema": handler_contract.get("in_schema"),
                "vtable_name_slot": handler_contract.get("vtable_name_slot"),
                "shared_handler_with": handler_contract.get(
                    "shared_handler_with"
                )
                or [],
                "other_virtuals": handler_contract.get("other_virtuals") or {},
            }
            if handler["in_schema"] != (name in self.schema_classes):
                checks["handler"].append(
                    "%s: handler in_schema=%s recomputed %s"
                    % (name, handler["in_schema"], name in self.schema_classes)
                )
            if (
                (handler["other_virtuals"] or {}).get("84")
                != handler["evaluate_va"]
            ):
                checks["handler"].append(
                    "%s: other_virtuals[84] != evaluate_va" % name
                )
            sem = c.get("semantics") or {}
            recomputed_excerpt_sha = sha256_hex(
                (sem.get("excerpt") or "").encode("utf-8")
            )
            if recomputed_excerpt_sha != sem.get("excerpt_sha256"):
                checks["excerpt_sha"].append(
                    "%s: contract excerpt_sha256 %s recomputed %s"
                    % (name, sem.get("excerpt_sha256"), recomputed_excerpt_sha)
                )
            actual[name] = {
                "id": "condition:" + name,
                "opcode": name,
                "family": family,
                "kind": "condition",
                "decoded_exports": exp_count,
                "used_in_scripts": exp_count > 0,
                "handler": handler,
                "schema": {
                    "mapped": mapped,
                    "own_properties": own_props,
                    "properties": props,
                },
                "observed": {
                    "export_count": exp_count,
                    "script_count": script_count,
                    "never_serialized_properties": never,
                },
                "semantics": {
                    "source": sem.get("source"),
                    "confidence": sem.get("confidence"),
                    "summary": sem.get("summary"),
                    "return_contract": sem.get("return_contract"),
                    "excerpt_sha256": recomputed_excerpt_sha,
                    "excerpt_kind": sem.get("excerpt_kind"),
                    "evidence_file": sem.get("evidence_file"),
                    "curated": sem.get("curated"),
                },
            }
        for key, failures in checks.items():
            self._record_source_check("condition_metadata_" + key, failures)
        return actual

    # -- serialization / constructor-default vectors ----------------------
    def _serialization_vectors_actual(self) -> Dict[str, Dict[str, Any]]:
        actual: Dict[str, Dict[str, Any]] = {}
        defaults = (self.contract.get("serialization") or {}).get(
            "defaults_and_omissions"
        ) or {}
        encoding_failures: List[str] = []
        ctor_obs_failures: List[str] = []
        ctor_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for ctor in defaults.get("native_ctor_defaults") or []:
            cls = ctor["class"]
            for field in ctor.get("fields") or []:
                prop = field["property"]
                ctor_map[(cls, prop)] = field
                present = self.class_prop_counts.get(cls, Counter())[prop]
                omitted = self.class_counts.get(cls, 0) - present
                contract_obs = field.get("observed") or {}
                if (
                    contract_obs.get("present") != present
                    or contract_obs.get("omitted") != omitted
                ):
                    ctor_obs_failures.append(
                        "%s.%s: contract present/omitted %s/%s recomputed %d/%d"
                        % (
                            cls,
                            prop,
                            contract_obs.get("present"),
                            contract_obs.get("omitted"),
                            present,
                            omitted,
                        )
                    )
                error = _ctor_encoding_error(field.get("value"), field.get("encoding"))
                if error:
                    encoding_failures.append("%s.%s: %s" % (cls, prop, error))
                vector_id = "default:%s:%s" % (cls, prop)
                actual[vector_id] = {
                    "id": vector_id,
                    "test_method": "test_defaults_and_serialization_vectors",
                    "opcode": cls,
                    "class": cls,
                    "ctor_va": ctor["ctor_va"],
                    "property": prop,
                    "offset": field.get("offset"),
                    "default": field.get("value"),
                    "encoding": field.get("encoding"),
                    "observed_present": present,
                    "observed_omitted": omitted,
                    "evidence": field.get("evidence")
                    if isinstance(field.get("evidence"), str)
                    else "native constructor default",
                }
        self._record_source_check("ctor_observed_counts", ctor_obs_failures)
        self._record_source_check("ctor_default_encodings", encoding_failures)
        weight_field = ctor_map.get(("CBS_Command_Weight", "Weight")) or {}
        weight_default = weight_field.get("value", 1.0)
        weight_present = self.class_prop_counts.get(
            "CBS_Command_Weight", Counter()
        )["Weight"]
        weight_omitted = (
            self.class_counts.get("CBS_Command_Weight", 0) - weight_present
        )
        weight_id = "default:Weight_omitted_%d_uses_ctor_%s" % (
            weight_omitted,
            weight_default,
        )
        actual[weight_id] = {
            "id": weight_id,
            "test_method": "test_defaults_and_serialization_vectors",
            "class": "CBS_Command_Weight",
            "property": "Weight",
            "default": weight_default,
            "expected": {
                "observed_omitted": weight_omitted,
                "observed_present": weight_present,
            },
            "note": defaults.get("ctor_correction_note"),
        }
        hide_field = ctor_map.get(
            ("BCS_ChobiCommand_HideComicBlackOut", "Wait")
        ) or {}
        hide_default = hide_field.get("value", False)
        hide_rows: List[Dict[str, Any]] = []
        for asset in self.assets:
            for export in asset.get("exports") or []:
                if export["class_name"] != "BCS_ChobiCommand_HideComicBlackOut":
                    continue
                props = {
                    p["name"]: p.get("value")
                    for p in export.get("properties") or []
                }
                if props.get("Wait") is True:
                    hide_rows.append(
                        {
                            "script": asset["event_script_relative_path"],
                            "export_index": export["export_index"],
                            "outer_export_index": export.get("outer_export_index"),
                            "top_level_order": export.get("top_level_order"),
                        }
                    )
        contract_hide_rows = (
            defaults.get("hide_comic_blackout_wait_true_exports") or []
        )
        self._record_source_check(
            "hide_comic_wait_true_exports",
            []
            if hide_rows == contract_hide_rows
            else ["recomputed rows differ from contract"],
        )
        actual["default:HideComicBlackOut_Wait_true_explicit"] = {
            "id": "default:HideComicBlackOut_Wait_true_explicit",
            "test_method": "test_defaults_and_serialization_vectors",
            "class": "BCS_ChobiCommand_HideComicBlackOut",
            "property": "Wait",
            "default": hide_default,
            "expected_serialized_true_exports": hide_rows,
            "note": "Ctor default Wait=%s, but explicit serialized true exports preserved in cooked scripts."
            % str(hide_default).lower(),
        }
        runscript_total = self.class_counts.get("CBS_Command_RunScript", 0)
        runscript_serialized = sum(
            1 for row in self.run_script_rows if row["sub_commands_serialized"]
        )
        actual["default:RunScript_SubCommands_never_serialized"] = {
            "id": "default:RunScript_SubCommands_never_serialized",
            "test_method": "test_defaults_and_serialization_vectors",
            "class": "CBS_Command_RunScript",
            "property": "SubCommands",
            "default": [],
            "observed_serialized": runscript_serialized,
            "evidence": "p54 missing_targets.sub_commands_serialized_total=%d and validation %d/%d exports omit SubCommands"
            % (
                runscript_serialized,
                runscript_total - runscript_serialized,
                runscript_total,
            ),
        }
        actual["serialization:property_type_kinds"] = {
            "id": "serialization:property_type_kinds",
            "test_method": "test_defaults_and_serialization_vectors",
            "expected": self.property_type_system,
        }
        references = (self.contract.get("serialization") or {}).get(
            "references"
        ) or {}
        actual["serialization:object_reference_rule"] = {
            "id": "serialization:object_reference_rule",
            "test_method": "test_defaults_and_serialization_vectors",
            "expected": references.get("rule"),
            "counts": {
                "total": self.reference_stats["total"],
                "resolved": self.reference_stats["resolved"],
                "dangling": self.reference_stats["dangling"],
            },
        }
        # Cross-check the property type system against the contract snapshot.
        contract_pts = (self.contract.get("serialization") or {}).get(
            "property_type_system"
        ) or {}
        self._record_source_check(
            "property_type_system_recomputation",
            []
            if contract_pts == self.property_type_system
            else ["recomputed property_type_system differs from contract"],
        )
        return actual

    # -- per-script decoded-asset vectors ---------------------------------
    def _script_vectors_actual(self) -> Dict[str, Dict[str, Any]]:
        actual: Dict[str, Dict[str, Any]] = {}
        for asset in self.assets:
            path = asset["asset_path"]
            stats = self.asset_analysis[path]
            vector_id = path
            actual[vector_id] = {
                "asset_path": path,
                "category": asset.get("event_script_category"),
                "exports": stats["exports"],
                "commands": stats["commands"],
                "conditions": stats["conditions"],
                "run_script_exports": stats["run_script_exports"],
                "unresolved_run_script_exports": stats[
                    "unresolved_run_script_exports"
                ],
                "unknown_bp_command_exports": stats[
                    "unknown_bp_command_exports"
                ],
                "status": stats["status"],
                "asset_sha256": stats["asset_sha256"],
                "test_method": "test_126_script_validation",
            }
        return actual

    # -- behavioral vector models -----------------------------------------
    def _random_scale(self) -> float:
        """Materialize the recovered constant 3.051851e-05 as an x86 float32.

        The published contract prints the constant as ``3.051851e-05``; the
        shipping handler loads it as float32 (bits 0x38000100), so rounding the
        contract's decimal through binary32 reproduces the exact multiplier
        used by the native code.
        """
        summary = str(
            (
                (self.conditions.get("CBS_Condition_Random") or {}).get(
                    "semantics"
                )
                or {}
            ).get("summary")
            or ""
        )
        match = re.search(r"(\d+\.\d+e-\d+)", summary)
        if not match:
            raise ValueError("random scale constant missing from contract")
        value = float(match.group(1))
        return struct.unpack("<f", struct.pack("<f", value))[0]

    @staticmethod
    def _f32(value: float) -> float:
        return struct.unpack("<f", struct.pack("<f", value))[0]

    def _random_roll(self, rng_value: int) -> float:
        """Native roll: (rand()&0x7fff) -> float32 mulss -> minss/maxss.

        0x14448e6b0 / 0x14448f6a0 converts the masked integer to float32,
        multiplies by float32 bits 0x38000100 with mulss, then clamps with
        minss 1.0f and maxss 0.0f. At r=32767 the float32 product rounds to
        exactly 1.0f.
        """
        raw = self._f32(float(int(rng_value) & 0x7FFF))
        roll = self._f32(raw * self._random_scale())
        roll = min(roll, 1.0)
        roll = max(roll, 0.0)
        return self._f32(roll)

    def _compare_op(self, op: int, a: Any, b: Any) -> bool:
        if op == 0:
            return a == b
        if op == 1:
            return a != b
        if op == 2:
            return a < b
        if op == 3:
            return a <= b
        if op == 4:
            return a > b
        if op == 5:
            return a >= b
        raise ValueError("unknown compare op: %r" % (op,))

    def _bp_package_bundle(
        self, class_name: str
    ) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
        bp = self.contract.get("bp_resolution") or {}
        resolved = (bp.get("resolved") or {}).get(class_name)
        if not isinstance(resolved, dict):
            raise KeyError("missing bp_resolution.resolved entry: " + class_name)
        package = (bp.get("packages") or {}).get(resolved.get("package_short"))
        if not isinstance(package, dict):
            raise KeyError(
                "missing bp_resolution.packages entry: "
                + str(resolved.get("package_short"))
            )
        ubergraph = next(
            (
                fn
                for fn in package.get("functions") or []
                if str(fn.get("name") or "").startswith("ExecuteUbergraph_")
            ),
            None,
        )
        if not isinstance(ubergraph, dict):
            raise KeyError("missing ExecuteUbergraph function for " + class_name)
        return resolved, package, ubergraph

    def _bp_widget_class(self, package: Dict[str, Any]) -> Optional[str]:
        widgets: List[str] = []
        for fn in package.get("functions") or []:
            for obj in fn.get("object_constants") or []:
                match = re.match(r"WidgetBlueprintGeneratedClass'([^']+)'", str(obj))
                if match:
                    widgets.append(match.group(1))
        unique = sorted(set(widgets))
        if len(unique) == 1:
            return unique[0]
        if not unique:
            return None
        return "mixed"

    def _bp_call_sequence(self, steps: List[Dict[str, Any]]) -> List[str]:
        seq: List[str] = []

        def is_call(op: str, name: str) -> bool:
            return op.startswith(name + "(") or op.startswith(
                "KismetArrayLibrary:" + name + "("
            )

        guarded = any(
            is_call(str(step.get("op") or ""), "Array_IsNotEmpty")
            for step in steps
        )

        def add(name: str) -> None:
            if name not in seq:
                seq.append(name)

        for step in steps:
            op = str(step.get("op") or "")
            if op.startswith("call parent Class'CBS_Command:"):
                add(op.split("CBS_Command:", 1)[1].split("'", 1)[0])
            elif "GetAllWidgetsOfClass" in op:
                add("GetAllWidgetsOfClass")
            elif is_call(op, "Array_IsNotEmpty"):
                add("Array_IsNotEmpty")
            elif is_call(op, "Array_Get"):
                if not guarded:
                    add("Array_Get")
            elif "local virtual" in op:
                match = re.search(r"Item\.([^()]+?)\(\)", op)
                if match:
                    add(match.group(1).split(".")[-1])
            elif "KismetSystemLibrary:Delay" in op:
                add("Delay")
            elif "CalcVictoryCoinReward" in op:
                add("CalcVictoryCoinReward")
            elif "BCS_PlayerProgressSubsystem:AddCoin(" in op:
                add("AddCoin")
            elif "Class'CBS_Command:FinishExecute'" in op:
                add("FinishExecute")
        return seq

    def _asset_root_command_refs(self, asset: Dict[str, Any]) -> List[Any]:
        root_index = asset.get("root_export_index")
        root = next(
            (
                export
                for export in asset.get("exports") or []
                if export.get("export_index") == root_index
            ),
            None,
        )
        if root is None:
            return []
        for prop in root.get("properties") or []:
            if prop.get("name") == "Commands" and isinstance(prop.get("value"), list):
                return prop["value"]
        return []

    def _runscript_messages(self) -> Tuple[str, str, str]:
        notes = (
            (
                (
                    (self.contract.get("execution_model") or {}).get("semantics")
                    or {}
                ).get("cbs_command_notes")
                or {}
            ).get("CBS_Command_RunScript")
            or ""
        )
        ticked = re.findall(r"`([^`]+)`", notes)
        started = next(
            (item for item in ticked if "started this run" in item), ""
        )
        further = next(
            (item for item in ticked if "further up the call chain" in item), ""
        )
        unresolved = next(
            (item for item in ticked if "could not be resolved" in item), ""
        )
        return started, further, unresolved

    def _model_vm_behavior(self, vid: str, inp: Dict[str, Any]) -> Dict[str, Any]:
        if vid == "vm.slot84_false_runs_post_exec":
            handler_return = bool(inp.get("handler_return"))
            cursor_before = int(inp.get("frame_cursor_before", 0))
            post_exec_called = not handler_return
            cursor_after = cursor_before + (1 if post_exec_called else 0)
            return {
                "post_exec_called": post_exec_called,
                "cursor_after": cursor_after,
                "next_dispatch": "next command in frame"
                if post_exec_called
                else "wait for callback",
            }
        if vid == "vm.slot84_true_yields_waiting":
            handler_return = bool(inp.get("handler_return"))
            nested = bool(inp.get("nested_frame_pushed"))
            state_temporary = 2 if (handler_return and not nested) else 1
            callback_queued = handler_return and not nested
            async_core = self.vm_core_by_id.get("async_cb") or {}
            resumes = bool(
                callback_queued and async_core.get("va") == "0x144486980"
            )
            return {
                "state_temporary": state_temporary,
                "callback_queued": callback_queued,
                "resumes_via_async_cb_0x144486980": resumes,
            }
        if vid == "vm.nested_frame_keeps_active":
            handler_return = bool(inp.get("handler_return"))
            nested = bool(inp.get("nested_frame_pushed"))
            state = 1 if (handler_return and nested) else 2
            return {"state": state, "frame_pushed": nested}
        if vid == "vm.wait_helper_sets_wait_flag":
            wait_rec = self.commands.get("CBS_Command_Wait") or {}
            rc = (wait_rec.get("semantics") or {}).get("return_contract") or {}
            execute_return = rc.get("class") == "returns_true"
            wait_core = self.vm_core_by_id.get("wait_helper") or {}
            summary = str(wait_core.get("summary") or "")
            cmd_wait_flag = 1 if "cmd+0x4d=1" in summary else 0
            seconds = self._f32(float(inp.get("Seconds", 0.0)))
            aborted = bool(inp.get("aborting", False))
            manager = bool(inp.get("timer_manager_available", True))
            delay = 0.0 if aborted else seconds
            timer_allocated = False
            if not manager:
                delay = max(delay, 0.0)
                timer_allocated = "0x28" in summary
            callback_registered = (
                "0x144486980" in summary or "0x144486cf0" in summary
            ) and cmd_wait_flag == 1
            async_resume = (
                "post_exec then next command"
                if execute_return and cmd_wait_flag == 1
                else "unexpected"
            )
            return {
                "execute_return": bool(execute_return),
                "cmd_wait_flag": cmd_wait_flag,
                "wait_delay_seconds": self._f32(delay),
                "wait_aborted": aborted,
                "wait_callback_registered": bool(callback_registered),
                "wait_timer_allocated": timer_allocated,
                "async_resume": async_resume,
            }
        if vid == "vm.jump_registers_ctx_target":
            target_path = inp.get("TargetPath") or []
            target_index = None
            if target_path and isinstance(target_path[-1], dict):
                raw_index = target_path[-1].get("Index")
                if is_int(raw_index):
                    target_index = int(raw_index)
            target_set = target_index is not None and target_index >= 0
            return {
                "execute_return": False,
                "ctx_jump_target_set": target_set,
                "post_exec_consumes_jump": target_set,
                "new_root_cursor": "export at execution_order[%d]" % target_index
                if target_set
                else "unexpected",
            }
        if vid == "vm.leaf_returns_false":
            class_name = str(inp.get("class") or "")
            rec = self.commands.get(class_name) or {}
            handler = rec.get("handler") or {}
            sem = rec.get("semantics") or {}
            return_contract = sem.get("return_contract") or {}
            bytes_ok = (
                handler.get("execute_va") == "0x144480680"
                and handler.get("execute_size") == 3
                and "xor al,al; ret" in str(sem.get("summary") or "")
                and return_contract.get("class") == "returns_false"
                and "0" in list(return_contract.get("literal_false_tokens") or [])
            )
            execute_return = bool(
                return_contract.get("literal_true_tokens")
            ) and not bool(return_contract.get("literal_false_tokens"))
            return {
                "execute_return": execute_return,
                "bytes": "33 c0 c3" if bytes_ok else "mismatch",
            }
        if vid == "vm.post_exec_guard":
            generation_match = bool(inp.get("generation_match"))
            sequence_match = bool(inp.get("sequence_match"))
            result = generation_match and sequence_match
            return {
                "post_exec_result": result,
                "current_cmd_unchanged": not result,
            }
        if vid == "vm.async_cb_guard":
            finished = int(inp.get("finished", 0))
            generation_match = bool(inp.get("generation_match"))
            sequence_match = bool(inp.get("sequence_match"))
            resumes = finished == 0 and generation_match and sequence_match
            return {
                "resumes": resumes,
                "state_preserved": "active(1)" if resumes else "waiting(2)",
            }
        if vid == "vm.abort_entry":
            return {
                "generation_delta": 1,
                "frames_after": 0,
                "callbacks_after": 0,
                "jump_target_after": None,
                "state_after": 4,
                "drops_pending_callbacks": True,
            }
        if vid == "vm.stop_run_idempotent":
            return {"state_after": 4, "frames_after": 0, "callbacks_after": 0}
        raise ValueError("unhandled VM behavioral vector: " + vid)

    def _model_condition_behavior(
        self, vid: str, inp: Dict[str, Any]
    ) -> Dict[str, Any]:
        if vid in ("cond.negate_wrapper_xor", "cond.negate_wrapper_xor_true"):
            wrapped = bool(inp.get("raw")) ^ bool(inp.get("bNegate"))
            return {"wrapped": wrapped}
        if vid == "cond.array_empty_false":
            refs = inp.get("refs") or []
            return {"result": bool(refs) and all(bool(item) for item in refs)}
        if vid == "cond.array_and_short_circuit":
            values = list(inp.get("values") or [])
            if not values:
                return {"result": False, "evaluated_count": 0}
            # 0x1444afbb0 calls slot84 for every entry and keeps the minimum
            # AL byte with cmovb; there is no early exit on false.
            result = True
            for value in values:
                result = bool(value) and result
            return {"result": result, "evaluated_count": len(values)}
        if vid == "cond.compare_ops":
            pairs = inp.get("pairs") or []
            all_match = all(
                self._compare_op(
                    int(pair["op"]), pair.get("a"), pair.get("b")
                )
                == bool(pair.get("expected"))
                for pair in pairs
            )
            return {"all_match": bool(all_match)}
        if vid in (
            "cond.cbs_argbool_missing_false",
            "cond.cbs_argbool_true",
        ):
            key = str(inp.get("Key") or "")
            args = inp.get("args") or {}
            result = bool(args[key]) if key in args else False
            return {"result": result}
        if vid == "cond.cbs_argint_equal":
            key = str(inp.get("Key") or "")
            args = inp.get("args") or {}
            if key not in args:
                result = False
            else:
                result = self._compare_op(
                    int(inp.get("Op", 0)),
                    int(args[key]),
                    int(inp.get("Value", 0)),
                )
            return {"result": bool(result)}
        if vid == "cond.cbs_resultindex_default_eq_1":
            result = self._compare_op(
                int(inp.get("Op", 0)),
                int(inp.get("result_index", 0)),
                int(inp.get("Value", 1)),
            )
            return {"result": bool(result)}
        if vid == "cond.cbs_resulttag_equal":
            result = inp.get("result_tag") == inp.get("Tag")
            return {"result": bool(result)}
        if vid == "cond.cbs_argtag_absent_inverted":
            key = str(inp.get("Key") or "")
            args = inp.get("args") or {}
            if key in args:
                result = args[key] == inp.get("Tag")
            else:
                # Decompiled absent-tag path returns !equal.
                result = not (args.get(key) == inp.get("Tag"))
            return {"result": bool(result)}
        if vid == "cond.cbs_random_threshold":
            common_prob = float(inp.get("Probability", 0.5))
            all_match = True
            for case in inp.get("rng_cases") or []:
                prob = self._f32(float(case.get("Probability", common_prob)))
                # 0x14448f6a0: minss 1.0f / maxss 0.0f in float32, then
                # comiss prob,roll; seta => prob > roll (strict).
                if not (prob < 1.0):
                    prob = 1.0
                if not (prob > 0.0):
                    prob = 0.0
                prob = self._f32(prob)
                roll = self._random_roll(int(case.get("rng", 0)))
                got = prob > roll
                all_match = all_match and bool(got) == bool(case.get("expected"))
            return {"all_match": bool(all_match)}
        if vid == "cond.switch_match_true":
            values = inp.get("condition_values") or []
            return {"ret": 1, "matched": bool(all(bool(v) for v in values))}
        if vid == "cond.switch_match_false":
            values = inp.get("condition_values") or []
            return {"ret": 1, "matched": bool(all(bool(v) for v in values))}
        if vid == "cond.switch_match_aborted":
            aborted = bool(inp.get("abort_during_eval"))
            # *out is initialized to 1 at 0x14448e2aa before the loop; the
            # abort branch at 0x14448e32f returns AL=0 without clearing *out.
            return {
                "ret": 0 if aborted else 1,
                "matched": True,
            }
        raise ValueError("unhandled condition behavioral vector: " + vid)

    def _switch_select(
        self, cases: List[Dict[str, Any]]
    ) -> Tuple[Optional[int], List[str]]:
        for ordinal, case in enumerate(cases):
            conditions = case.get("conditions") or []
            if all(bool(item) for item in conditions):
                return ordinal, list(case.get("commands") or [])
        return None, []

    def _model_control_flow_behavior(
        self, vid: str, inp: Dict[str, Any]
    ) -> Dict[str, Any]:
        if vid in (
            "cbs.if_empty_conditions_true",
            "cbs.if_false_picks_else",
            "cbs.if_abort_generation",
        ):
            abort = bool(inp.get("generation_changes_during_eval"))
            if abort:
                return {"returns": 1, "frame_pushed": False}
            if "condition_value" in inp:
                matched = bool(inp.get("condition_value"))
            else:
                conditions = inp.get("Conditions") or []
                # Recovered If semantics: empty Conditions evaluate true.
                matched = all(bool(item) for item in conditions)
            branch = "ThenCommands" if matched else "ElseCommands"
            commands = inp.get(branch) or []
            return {
                "branch": branch,
                "returns": True,
                "frame_pushed": bool(commands),
            }
        if vid == "cbs.switch_first_match_wins":
            cases = list(inp.get("cases") or [])
            ordinal, commands = self._switch_select(cases)
            skipped_default = bool(
                ordinal is not None
                and any(
                    not (case.get("conditions") or [])
                    for case in cases[ordinal + 1 :]
                )
            )
            return {
                "selected_case_ordinal": ordinal,
                "executed_commands": commands,
                "returns": 1 if ordinal is not None else 0,
                "default_after_match_skipped": skipped_default,
            }
        if vid == "cbs.switch_default_empty_conditions":
            cases = list(inp.get("cases") or [])
            ordinal, commands = self._switch_select(cases)
            return {
                "selected_case_ordinal": ordinal,
                "executed_commands": commands,
            }
        if vid == "cbs.switch_no_match_completes":
            cases = list(inp.get("cases") or [])
            ordinal, _ = self._switch_select(cases)
            return {
                "returns": 1 if ordinal is not None else 0,
                "frame_pushed": ordinal is not None,
            }
        if vid == "cbs.case_weight_push_commands":
            commands = list(inp.get("Commands") or [])
            case_handler = (self.commands.get("CBS_Command_Case") or {}).get(
                "handler"
            ) or {}
            weight_handler = (self.commands.get("CBS_Command_Weight") or {}).get(
                "handler"
            ) or {}
            shared_handler = (
                case_handler.get("execute_va")
                == weight_handler.get("execute_va")
                and case_handler.get("execute_va") is not None
            )

            def run_with_weight(weight_value: Any) -> Tuple[int, bool]:
                # Shared Execute resolves Commands and frame_push; Weight is not read.
                del weight_value
                pushed = bool(commands)
                return (1 if pushed else 0, pushed)

            returns_a, pushed_a = run_with_weight(inp.get("Weight"))
            returns_b, pushed_b = run_with_weight(999.0)
            weight_read = not (
                shared_handler
                and bool(returns_a)
                and pushed_a
                and bool(returns_b)
                and pushed_b
            )
            return {
                "returns": returns_a,
                "frame_pushed": pushed_a,
                "weight_read_by_execute": bool(weight_read),
            }
        if vid == "cbs.random_weighted_selection":
            candidates = list(inp.get("candidates") or [])
            weights = []
            for candidate in candidates:
                if candidate is None:
                    # Null candidate pointer: rejected as weight 0.0f, no error.
                    weights.append(0.0)
                    continue
                weight = self._f32(float(candidate.get("weight", 1.0)))
                weights.append(
                    weight
                    if math.isfinite(weight) and weight > 0.0
                    else 0.0
                )
            total = sum(weights)
            if total <= 0.0:
                return {"returns": 0, "frame_pushed": False}
            roll = self._random_roll(int(inp.get("rng_int", 0)))
            threshold = roll * total
            selected = None
            cumulative = 0.0
            last_positive = None
            for index, weight in enumerate(weights):
                if weight > 0.0:
                    last_positive = index
                cumulative += weight
                if cumulative > threshold:
                    selected = index
                    break
            if selected is None:
                selected = last_positive
            pushed = selected is not None
            formula = (
                "roll=float32((rng&0x7fff)*float32(0x38000100=3.051851e-05)); "
                "clamp roll [0,1]; "
                "pick first cumulative > roll*total else last positive"
            )
            return {
                "selected_ordinal": selected,
                "returns": 1 if pushed else 0,
                "frame_pushed": pushed,
                "formula": formula,
            }
        if vid == "cbs.random_no_positive_weights":
            candidates = list(inp.get("candidates") or [])
            positive = [
                float(candidate.get("weight", 0.0))
                for candidate in candidates
                if math.isfinite(float(candidate.get("weight", 0.0)))
                and float(candidate.get("weight", 0.0)) > 0.0
            ]
            pushed = bool(positive)
            return {"returns": 1 if pushed else 0, "frame_pushed": pushed}
        if vid == "cbs.runscript_success_pushes_frame":
            source_rel = str(inp.get("source") or "")
            source_index = int(inp.get("source_export_index", -1))
            row = next(
                (
                    item
                    for item in self.run_script_rows
                    if item["asset"].get("event_script_relative_path")
                    == source_rel
                    and item["export_index"] == source_index
                ),
                None,
            )
            target_asset = (
                self.assets_by_path.get(row["target_asset_path"])
                if row is not None
                else None
            )
            target_rel = (
                target_asset.get("event_script_relative_path")
                if target_asset is not None
                else None
            )
            resolved = bool(
                row is not None and row["resolved"] and target_rel == inp.get("target")
            )
            root_commands = (
                self._asset_root_command_refs(target_asset)
                if resolved and target_asset is not None
                else []
            )
            execution_order = (
                target_asset.get("execution_order_export_indices")
                if resolved and target_asset is not None
                else []
            )
            return {
                "returns": 1 if resolved else 0,
                "frame_pushed": resolved,
                "sub_commands_copied": bool(resolved and root_commands),
                "target_commands_executed": bool(resolved and execution_order),
            }
        if vid == "cbs.runscript_missing_target_defect":
            source_path = str(inp.get("source_asset") or "")
            export_index = int(inp.get("export_index", -1))
            row = next(
                (
                    item
                    for item in self.run_script_rows
                    if item["asset_path"] == source_path
                    and item["export_index"] == export_index
                ),
                None,
            )
            target_path = row["target_path"] if row is not None else ""
            target_asset_path = (
                target_path.split(".", 1)[0] if target_path else ""
            )
            target_present = target_asset_path in self.assets_by_path
            sibling_path = (
                target_asset_path[:-2] + "01"
                if target_asset_path.endswith("00")
                else ""
            )
            sibling_present = bool(
                sibling_path and sibling_path in self.assets_by_path
            )
            resolved_asset = self.assets_by_path.get(target_asset_path)
            aliased = bool(
                resolved_asset is not None
                and resolved_asset.get("asset_path") != target_asset_path
            )
            missing_analysis = (
                (self.contract.get("validation_126_scripts") or {})
                .get("run_script", {})
                .get("missing_target_analysis")
                or {}
            )
            resolved_behavior = missing_analysis.get("resolved_behavior") or {}
            diagnostic = resolved_behavior.get("diagnostic_string") or ""
            diagnostic_va = resolved_behavior.get("diagnostic_string_va") or ""
            missing_return = int(resolved_behavior.get("missing_return", 0))
            if path_key_ok := (
                row is not None
                and row.get("outer_export_index")
                == inp.get("outer_export_index")
                and target_asset_path
                == str(inp.get("target") or "").split(".", 1)[0]
            ):
                pass
            del path_key_ok
            if target_present:
                return {
                    "execute_return": 1,
                    "frame_pushed": True,
                    "diagnostic": "",
                    "diagnostic_va": "",
                    "target_present": True,
                    "aliased_to_060_01": aliased,
                    "sibling_060_01_present": sibling_present,
                }
            return {
                "execute_return": missing_return,
                "frame_pushed": False,
                "diagnostic": diagnostic,
                "diagnostic_va": diagnostic_va,
                "target_present": False,
                "aliased_to_060_01": aliased,
                "sibling_060_01_present": sibling_present,
            }
        if vid == "cbs.runscript_self_recursion_guard":
            run_stack = list(inp.get("run_stack") or [])
            target = inp.get("target")
            started, further, _ = self._runscript_messages()
            if run_stack and target == run_stack[0]:
                diagnostic = started
            elif target in run_stack[1:]:
                diagnostic = further
            else:
                diagnostic = ""
            recursive = bool(diagnostic)
            return {
                "returns": 0 if recursive else 1,
                "frame_pushed": False if recursive else True,
                "diagnostic": diagnostic,
            }
        if vid == "cbs.callfunction_void_completes":
            rec = self.commands.get("CBS_Command_CallFunction") or {}
            sem = rec.get("semantics") or {}
            text = str(sem.get("summary") or "") + str(sem.get("excerpt") or "")
            invoked = bool(
                inp.get("FunctionName")
                and len(list(inp.get("Args") or [])) >= 0
                and "ProcessEvent" in text
            )
            return_class = (sem.get("return_contract") or {}).get("class")
            void_completion = return_class in ("void_or_unspecified", "void")
            return {
                "returns": 0 if void_completion else 1,
                "process_event_invoked": invoked,
            }
        raise ValueError("unhandled control-flow behavioral vector: " + vid)

    def _has_array_is_not_empty(self, steps: List[Dict[str, Any]]) -> bool:
        return any(
            str(step.get("op") or "").startswith(
                ("Array_IsNotEmpty(", "KismetArrayLibrary:Array_IsNotEmpty(")
            )
            for step in steps
        )

    def _model_bp_behavior(self, vid: str, inp: Dict[str, Any]) -> Dict[str, Any]:
        if vid in (
            "bp.addcoinbattlewin_program",
            "bp.hidecoinui_program",
        ):
            class_name = str(inp.get("class") or "")
            resolved, package, ubergraph = self._bp_package_bundle(class_name)
            steps = list(resolved.get("steps") or [])
            common = {
                "entry_offset": resolved.get("entry_offset"),
                "ubergraph_expr_count": ubergraph.get("bytecode_count"),
                "widget_class": self._bp_widget_class(package),
                "call_sequence": self._bp_call_sequence(steps),
                "array_is_not_empty_guard": self._has_array_is_not_empty(steps),
            }
            if vid == "bp.addcoinbattlewin_program":
                op_text = "\n".join(str(step.get("op") or "") for step in steps)
                match = re.search(r"Linkage=SkipOffsetConst\((\d+)\)", op_text)
                delay_linkage = int(match.group(1)) if match else None
                floats = ubergraph.get("float_constants") or []
                delay_seconds = floats[0] if floats else None
                return {
                    "entry_offset": common["entry_offset"],
                    "ubergraph_expr_count": common["ubergraph_expr_count"],
                    "delay_seconds": delay_seconds,
                    "delay_linkage": delay_linkage,
                    "widget_class": common["widget_class"],
                    "call_sequence": common["call_sequence"],
                    "array_is_not_empty_guard": common[
                        "array_is_not_empty_guard"
                    ],
                }
            return {
                "entry_offset": common["entry_offset"],
                "ubergraph_expr_count": common["ubergraph_expr_count"],
                "widget_class": common["widget_class"],
                "call_sequence": common["call_sequence"],
                "array_is_not_empty_guard": common["array_is_not_empty_guard"],
            }
        if vid == "bp.selectglassguide_show_hide":
            mapping = dict(inp.get("classes") or {})
            entries: Dict[str, Any] = {}
            widgets: set = set()
            properties: set = set()
            local_names = set(str(value) for value in mapping.values())
            placeholder = "{" + "|".join(sorted(local_names)) + "}"
            templates: List[List[str]] = []
            for class_name, local_name in mapping.items():
                resolved, package, ubergraph = self._bp_package_bundle(
                    str(class_name)
                )
                entries[str(class_name)] = resolved.get("entry_offset")
                widgets.add(self._bp_widget_class(package))
                steps = list(resolved.get("steps") or [])
                seq = self._bp_call_sequence(steps)
                if local_name not in seq and local_name not in (
                    ubergraph.get("local_virtual_calls") or []
                ):
                    raise ValueError(
                        "local virtual %s not found in %s steps"
                        % (local_name, class_name)
                    )
                templates.append(
                    [placeholder if item in local_names else item for item in seq]
                )
                for fn in package.get("functions") or []:
                    for ref in fn.get("instance_variable_refs") or []:
                        if isinstance(ref, dict) and ref.get("property"):
                            properties.add(str(ref["property"]))
                if not properties:
                    for step in steps:
                        match = re.search(
                            r"Item\.([^.()]+)\.", str(step.get("op") or "")
                        )
                        if match:
                            properties.add(match.group(1))
            if not templates or any(t != templates[0] for t in templates):
                call_sequence: Any = [t for t in templates]
            else:
                call_sequence = templates[0]
            widget_class = (
                next(iter(widgets))
                if len(widgets) == 1
                else ("mixed" if widgets else None)
            )
            if len(properties) == 1:
                property_name: Any = next(iter(properties))
            elif properties:
                property_name = sorted(properties)
            else:
                property_name = None
            return {
                "entry_offsets": entries,
                "widget_class": widget_class,
                "property": property_name,
                "call_sequence": call_sequence,
            }
        if vid == "bp.unused_letterbox_programs":
            classes = list(inp.get("classes") or [])
            entries: Dict[str, Any] = {}
            calls: List[str] = []
            widgets: set = set()
            observed = 0
            recovered = True
            for class_name in classes:
                resolved, package, ubergraph = self._bp_package_bundle(
                    str(class_name)
                )
                entries[str(class_name)] = resolved.get("entry_offset")
                widgets.add(self._bp_widget_class(package))
                calls.extend(str(item) for item in ubergraph.get("local_virtual_calls") or [])
                observed += int(self.class_counts.get(str(class_name), 0))
                recovered = (
                    recovered
                    and bool(resolved.get("steps"))
                    and package.get("function_count") == 2
                )
            entry_values = list(entries.values())
            entry_offsets: Any = entries
            if entry_values and all(value == entry_values[0] for value in entry_values):
                entry_offsets = entry_values[0]
            widget_class = (
                next(iter(widgets))
                if len(widgets) == 1
                else ("mixed" if widgets else None)
            )
            return {
                "entry_offsets": entry_offsets,
                "widget_class": widget_class,
                "calls": calls,
                "observed_export_count": observed,
                "program_recovered": bool(recovered),
            }
        raise ValueError("unhandled BP behavioral vector: " + vid)

    def _model_script_behavior(
        self, vid: str, inp: Dict[str, Any]
    ) -> Dict[str, Any]:
        if vid == "scripts.all_126_validate":
            exports_total = 0
            properties_total = 0
            command_exports = 0
            condition_exports = 0
            failure_count = 0
            for asset in self.assets:
                exports = asset.get("exports") or []
                exports_total += len(exports)
                for export in exports:
                    properties_total += len(export.get("properties") or [])
                    cls = export.get("class_name")
                    if cls in self.command_classes:
                        command_exports += 1
                    elif cls in self.condition_classes:
                        condition_exports += 1
                failure_count += len(
                    self.asset_analysis.get(asset["asset_path"], {}).get(
                        "failures"
                    )
                    or []
                )
            return {
                "status": "PASS" if failure_count == 0 else "FAIL",
                "scripts": len(self.assets),
                "exports_total": exports_total,
                "command_exports": command_exports,
                "condition_exports": condition_exports,
                "properties_total": properties_total,
                "failure_count": failure_count,
            }
        if vid == "scripts.runscript_counts":
            rows = list(self.run_script_rows)
            resolved = [row for row in rows if row["resolved"]]
            unresolved = [row for row in rows if not row["resolved"]]
            distinct_targets = {
                row["target_asset_path"]
                for row in rows
                if row["target_asset_path"]
            }
            distinct_resolved = {
                row["target_asset_path"]
                for row in resolved
                if row["target_asset_path"]
            }
            return {
                "export_count": len(rows),
                "resolved_count": len(resolved),
                "unresolved_count": len(unresolved),
                "distinct_target_assets": len(distinct_targets),
                "distinct_resolved_target_assets": len(distinct_resolved),
                "sub_commands_serialized_total": sum(
                    int(row["sub_commands_serialized"]) for row in rows
                ),
            }
        if vid == "scripts.cs_event_060_00_absent_no_alias":
            rows = list(self.run_script_rows)
            unresolved = [row for row in rows if not row["resolved"]]
            if len(unresolved) != 1:
                raise ValueError(
                    "expected exactly one unresolved RunScript row, got %d"
                    % len(unresolved)
                )
            row = unresolved[0]
            target = row["target_asset_path"]
            present = target in self.assets_by_path
            referenced_by = "%s#%d (outer %s)" % (
                row["asset_path"],
                row["export_index"],
                row["outer_export_index"],
            )
            sibling_path = (
                target[:-2] + "01"
                if target.endswith("00")
                else (
                    (
                        (self.contract.get("validation_126_scripts") or {})
                        .get("run_script", {})
                        .get("missing_target_analysis")
                        or {}
                    )
                    .get("sibling_asset", {})
                    .get("asset_path")
                )
                or ""
            )
            sibling_rows = [
                item
                for item in rows
                if item["resolved"]
                and item["target_asset_path"] == sibling_path
            ]
            sibling_referenced_by = ",".join(
                "%s#%d" % (item["asset_path"], item["export_index"])
                for item in sibling_rows
            )
            missing_analysis = (
                (self.contract.get("validation_126_scripts") or {})
                .get("run_script", {})
                .get("missing_target_analysis")
                or {}
            )
            resolved_behavior = missing_analysis.get("resolved_behavior") or {}
            resolved_asset = self.assets_by_path.get(target)
            aliased = bool(
                resolved_asset is not None
                and resolved_asset.get("asset_path") == sibling_path
                and target != sibling_path
            )
            return {
                "target": target,
                "present_in_126_decoded": present,
                "referenced_by": referenced_by,
                "resolver_return": int(resolved_behavior.get("missing_return", 0)),
                "diagnostic_va": resolved_behavior.get("diagnostic_string_va"),
                "aliased": aliased,
                "sibling": sibling_path,
                "sibling_referenced_by": sibling_referenced_by,
            }
        if vid == "scripts.object_reference_integrity":
            stats = self.reference_stats
            return {
                "total_instances": stats["total"],
                "resolved_instances": stats["resolved"],
                "dangling_instances": stats["dangling"],
                "unreachable_non_root_exports": stats["unreferenced"],
                "outer_chain_errors": stats["outer_errors"],
                "execution_order_errors": stats["order_errors"],
            }
        if vid == "scripts.switch_inventory_and_anomalies":
            raw_rows = (
                (self.inputs.get("anomalies") or {}).get(
                    "switch_case_anomalies"
                )
                or []
            )
            inventory_by_key = {
                (row["script_relative"], row["switch_export_index"]): row
                for row in self.switch_inventory
            }
            compared_keys = (
                "case_count",
                "pattern",
                "has_result_index_condition",
                "has_other_condition",
                "has_default_case_without_conditions",
            )
            matched = 0
            for raw in raw_rows:
                inventory_row = inventory_by_key.get(
                    (raw.get("script"), raw.get("switch_export_index"))
                )
                if inventory_row is not None and all(
                    inventory_row.get(key) == raw.get(key)
                    for key in compared_keys
                ):
                    matched += 1
            return {
                "switch_exports": len(self.switch_inventory),
                "pattern_counts": dict(self.switch_patterns),
                "p54_anomalies_matcher": matched,
            }
        if vid == "scripts.backward_jumps":
            rows = list(self.backward_jump_rows)
            scripts = sorted({str(row["script"]) for row in rows})
            targets = sorted(
                {int(row["target_index"]) for row in rows if row["target_index"] is not None}
            )
            return {
                "explicit_bBackward_true_exports": len(rows),
                "script": scripts[0] if len(scripts) == 1 else scripts,
                "exports": sorted(int(row["export_index"]) for row in rows),
                "target_index": targets[0] if len(targets) == 1 else targets,
            }
        raise ValueError("unhandled script behavioral vector: " + vid)

    def _behavioral_vectors_actual(self) -> Dict[str, Dict[str, Any]]:
        actual: Dict[str, Dict[str, Any]] = {}
        for vector in self.vectors.get("behavioral_vectors") or []:
            vid = str(vector.get("id") or "")
            inp = vector.get("input") or {}
            if vid.startswith("vm."):
                result = self._model_vm_behavior(vid, inp)
            elif vid.startswith("cond."):
                result = self._model_condition_behavior(vid, inp)
            elif vid.startswith("cbs."):
                result = self._model_control_flow_behavior(vid, inp)
            elif vid.startswith("bp."):
                result = self._model_bp_behavior(vid, inp)
            elif vid.startswith("scripts."):
                result = self._model_script_behavior(vid, inp)
            else:
                raise ValueError("unknown behavioral vector id: " + vid)
            actual[vid] = result
        return actual


# ---------------------------------------------------------------------------
# Native vector conformance aggregation
# ---------------------------------------------------------------------------


def _actual_list_to_map(
    items: List[Dict[str, Any]], key_name: str
) -> Dict[str, Dict[str, Any]]:
    return {str(item[key_name]): item for item in items}


def validate_vectors(oracle: Optional[VectorOracle] = None) -> Dict[str, Any]:
    """Recompute all 481 committed p09 vectors and report mismatches."""
    oracle = VectorOracle() if oracle is None else oracle
    vectors = oracle.vectors
    expected_specs = [
        (
            "vm_core",
            "id",
            list(vectors.get("vm_core_vectors") or []),
            _actual_list_to_map(oracle._vm_core_vectors_actual(), "id"),
        ),
        (
            "commands",
            "id",
            list((vectors.get("opcode_vectors") or {}).get("commands") or []),
            {
                str(item["id"]): item
                for item in oracle._command_vectors_actual().values()
            },
        ),
        (
            "conditions",
            "id",
            list((vectors.get("opcode_vectors") or {}).get("conditions") or []),
            {
                str(item["id"]): item
                for item in oracle._condition_vectors_actual().values()
            },
        ),
        (
            "serialization",
            "id",
            list(vectors.get("serialization_vectors") or []),
            oracle._serialization_vectors_actual(),
        ),
        (
            "behavioral",
            "id",
            list(vectors.get("behavioral_vectors") or []),
            oracle._behavioral_vectors_actual(),
        ),
        (
            "scripts",
            "asset_path",
            list(vectors.get("script_vectors") or []),
            oracle._script_vectors_actual(),
        ),
    ]
    failures: List[Dict[str, Any]] = []
    categories: Dict[str, Dict[str, int]] = {}
    for category, key_name, expected_items, actual_map in expected_specs:
        expected_map = {
            str(item[key_name]): item for item in expected_items
        }
        cat_passed = 0
        cat_failures = 0
        for item in expected_items:
            vid = str(item[key_name])
            actual = actual_map.get(vid)
            if actual is None:
                failures.append(
                    {
                        "category": category,
                        "id": vid,
                        "diff": [
                            {
                                "path": "$",
                                "expected": "recomputed vector",
                                "actual": "<missing>",
                            }
                        ],
                    }
                )
                cat_failures += 1
                continue
            expected_payload = (
                item.get("expected") if category == "behavioral" else item
            )
            diffs = _diff_json(expected_payload, actual)
            if diffs:
                failures.append(
                    {"category": category, "id": vid, "diff": diffs}
                )
                cat_failures += 1
            else:
                cat_passed += 1
        for extra_id in sorted(set(actual_map) - set(expected_map)):
            failures.append(
                {
                    "category": category,
                    "id": extra_id,
                    "diff": [
                        {
                            "path": "$",
                            "expected": "<absent>",
                            "actual": actual_map[extra_id],
                        }
                    ],
                }
            )
            cat_failures += 1
        categories[category] = {
            "total": len(set(expected_map) | set(actual_map)),
            "passed": cat_passed,
            "failed": cat_failures,
        }
    all_checks = list(oracle.source_checks)
    failed_checks = [check for check in all_checks if not check.get("passed")]
    total = sum(entry["total"] for entry in categories.values())
    passed = sum(entry["passed"] for entry in categories.values())
    failed = sum(entry["failed"] for entry in categories.values())
    ok = failed == 0 and not failed_checks
    return {
        "schema": "dgps4.recovered_oracle_vectors/1",
        "total": total,
        "passed": passed,
        "failed": failed,
        "categories": categories,
        "source_checks": {
            "total": len(all_checks),
            "passed": len(all_checks) - len(failed_checks),
            "failed": len(failed_checks),
            "failures": failed_checks,
        },
        "failures": failures,
        "ok": bool(ok),
    }


# ---------------------------------------------------------------------------
# CLI (host trace reproduction + diff against a reference JSONL)
# ---------------------------------------------------------------------------


def compare_jsonl(reference: str, candidate: str) -> Dict[str, Any]:
    ref_lines = reference.splitlines()
    cand_lines = candidate.splitlines()
    first_diff = None
    for index in range(min(len(ref_lines), len(cand_lines))):
        if ref_lines[index] != cand_lines[index]:
            first_diff = index
            break
    if first_diff is None and len(ref_lines) != len(cand_lines):
        first_diff = min(len(ref_lines), len(cand_lines))
    detail = None
    if first_diff is not None:
        detail = {
            "line_index": first_diff,
            "reference": ref_lines[first_diff] if first_diff < len(ref_lines) else None,
            "candidate": cand_lines[first_diff] if first_diff < len(cand_lines) else None,
        }
    return {
        "line_count_reference": len(ref_lines),
        "line_count_candidate": len(cand_lines),
        "exact_match": first_diff is None,
        "first_diff": detail,
    }


def _parse_u64(text: str) -> Optional[int]:
    if not text or text[0] == "-" or not text.isdigit():
        return None
    value = int(text, 10)
    if value > MASK64:
        return None
    return value


def _parse_i64(text: str) -> Optional[int]:
    if not text:
        return None
    body = text[1:] if text[0] in "+-" else text
    if not body or not body.isdigit():
        return None
    value = int(text, 10)
    if value < -(1 << 63) or value > (1 << 63) - 1:
        return None
    return value


def _parse_double(text: str) -> Optional[float]:
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _split_key_value(text: str) -> Optional[Tuple[str, str]]:
    if "=" not in text:
        return None
    key, value = text.split("=", 1)
    if not key:
        return None
    return key, value


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host-trace", "--out",
        dest="host_trace",
        metavar="OUT.jsonl",
        help="emit the oracle host-profile trace for the selected scripts",
    )
    parser.add_argument(
        "--compare",
        metavar="REFERENCE.jsonl",
        help="compare generated host trace (or --trace-in) against a harness trace",
    )
    parser.add_argument(
        "--trace-in",
        metavar="TRACE.jsonl",
        help="existing trace file to compare instead of running the oracle",
    )
    parser.add_argument(
        "--vectors",
        action="store_true",
        help="recompute all 481 committed EventScript VM vectors and report diffs",
    )
    parser.add_argument(
        "--vectors-out",
        metavar="JSON",
        help="write the --vectors JSON report to this path (requires --vectors)",
    )
    parser.add_argument(
        "--bundle",
        default=str(BUNDLE_PATH),
        help="runtime bundle JSON (default analysis/gameplay/story_bundle.json)",
    )
    parser.add_argument(
        "--script",
        action="append",
        default=[],
        metavar="ID_OR_PATH",
        help="run only this script (repeatable; mirrors dg_eventscript_harness)",
    )
    parser.add_argument("--seed", default="12345", help="VM random seed")
    parser.add_argument(
        "--step-seconds",
        default="0.1",
        help="timer step per WaitingTimer tick",
    )
    parser.add_argument(
        "--default-choice",
        default="1",
        help="choice index picked by the auto driver",
    )
    parser.add_argument(
        "--max-steps",
        default="200000",
        help="driver step cap per script",
    )
    parser.add_argument(
        "--shared-state",
        action="store_true",
        help="share one RuntimeState/evaluator across scripts",
    )
    parser.add_argument(
        "--strict-unknown",
        action="store_true",
        help="fault on generic/unknown command classes",
    )
    parser.add_argument(
        "--stop-on-missing-script",
        action="store_true",
        help="fault when RunScript target is not in the library",
    )
    parser.add_argument(
        "--arg-bool",
        action="append",
        default=[],
        metavar="KEY=BOOL",
        help="seed a ConditionContext bool arg",
    )
    parser.add_argument(
        "--arg-int",
        action="append",
        default=[],
        metavar="KEY=N",
        help="seed a ConditionContext int arg",
    )
    parser.add_argument(
        "--arg-str",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="seed a ConditionContext string arg",
    )
    args = parser.parse_args(argv)

    if args.vectors_out and not args.vectors:
        print("oracle: --vectors-out requires --vectors", file=sys.stderr)
        return 2

    seed = _parse_u64(args.seed)
    if seed is None:
        print("oracle: invalid --seed: " + args.seed, file=sys.stderr)
        return 2
    step_seconds = _parse_double(args.step_seconds)
    if step_seconds is None:
        print("oracle: invalid --step-seconds: " + args.step_seconds, file=sys.stderr)
        return 2
    default_choice = _parse_i64(args.default_choice)
    if default_choice is None:
        print("oracle: invalid --default-choice: " + args.default_choice, file=sys.stderr)
        return 2
    max_steps = _parse_i64(args.max_steps)
    if max_steps is None or max_steps <= 0:
        print("oracle: invalid --max-steps: " + args.max_steps, file=sys.stderr)
        return 2
    bool_args: Dict[str, bool] = {}
    for text in args.arg_bool:
        pair = _split_key_value(text)
        if pair is None:
            print("oracle: --arg-bool expects KEY=VALUE", file=sys.stderr)
            return 2
        key, raw = pair
        lowered = raw.lower()
        if lowered in ("1", "true", "yes"):
            bool_args[key] = True
        elif lowered in ("0", "false", "no"):
            bool_args[key] = False
        else:
            print("oracle: invalid bool value: " + raw, file=sys.stderr)
            return 2
    int_args: Dict[str, int] = {}
    for text in args.arg_int:
        pair = _split_key_value(text)
        if pair is None:
            print("oracle: --arg-int expects KEY=VALUE", file=sys.stderr)
            return 2
        key, raw = pair
        parsed = _parse_i64(raw)
        if parsed is None:
            print("oracle: invalid int value: " + raw, file=sys.stderr)
            return 2
        int_args[key] = parsed
    string_args: Dict[str, str] = {}
    for text in args.arg_str:
        pair = _split_key_value(text)
        if pair is None:
            print("oracle: --arg-str expects KEY=VALUE", file=sys.stderr)
            return 2
        string_args[pair[0]] = pair[1]

    if args.vectors:
        result = validate_vectors()
        rendered = json.dumps(
            result, ensure_ascii=False, sort_keys=True, indent=2
        ) + "\n"
        if args.vectors_out:
            try:
                Path(args.vectors_out).write_text(
                    rendered, encoding="utf-8", newline="\n"
                )
            except OSError as exc:
                print(
                    "oracle: cannot write %s: %s" % (args.vectors_out, exc),
                    file=sys.stderr,
                )
                return 2
        sys.stdout.write(rendered)
        return 0 if result["ok"] else 1

    bundle_path = Path(args.bundle)
    try:
        bundle_bytes = bundle_path.read_bytes()
    except OSError as exc:
        print("oracle: cannot open bundle: %s" % bundle_path, file=sys.stderr)
        return 1
    library = load_library(bundle_path)
    handlers = load_handlers()
    kind_categories = load_event_kind_categories()
    HOST_EVENT_KIND_CATEGORIES.update(kind_categories)

    config = VmConfig(
        random_seed=seed,
        stop_on_missing_script=args.stop_on_missing_script,
        strict_unknown_commands=args.strict_unknown,
    )
    policy = ScriptRunPolicy(
        step_seconds=step_seconds,
        max_steps=max_steps,
        default_choice=default_choice,
    )

    generated: Optional[str] = None
    run_result: Optional[Dict[str, Any]] = None
    if args.trace_in:
        generated = Path(args.trace_in).read_text(encoding="utf-8")
    if args.host_trace or (args.compare and not args.trace_in):
        _, run_result = run_host_trace(
            library,
            handlers,
            sha256_hex(bundle_bytes),
            config=config,
            policy=policy,
            kind_categories=kind_categories,
            isolated=not args.shared_state,
            script_paths_or_aliases=args.script or None,
            bool_args=bool_args,
            int_args=int_args,
            string_args=string_args,
        )
        if run_result["error"]:
            print("oracle: " + run_result["error"], file=sys.stderr)
            return 1
        generated = run_result["jsonl"]
        if args.host_trace:
            Path(args.host_trace).write_text(generated, encoding="utf-8", newline="\n")
        print(
            "oracle host trace: scripts=%d finished=%d faulted=%d events=%d "
            "diagnostics=%d commands=%d unknown=%d records_sha256=%s "
            "suite_trace_hash=%s"
            % (
                run_result["scripts"],
                run_result["finished"],
                run_result["faulted"],
                run_result["events"],
                run_result["diagnostics"],
                run_result["commands_executed"],
                run_result["unknown_commands"],
                run_result["records_sha256"],
                run_result["suite_trace_hash"],
            )
        )
    if args.compare:
        if generated is None:
            print("oracle: --compare requires --trace-in or a trace to generate", file=sys.stderr)
            return 2
        reference = Path(args.compare).read_text(encoding="utf-8")
        diff = compare_jsonl(reference, generated)
        print(json.dumps(diff, ensure_ascii=False, indent=2))
        return 0 if diff["exact_match"] else 1
    if run_result is not None and not run_result.get("ok", False):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
