#!/usr/bin/env python3
"""fix10 (agent-35) standalone legacy PS4 DGRS -> original BCS save migrator.

Legacy wave 1-4 PS4 port builds persisted through the clean-room DGRS
container (``<root>/save/profile.sav``, ``challenge.sav``, ``system.sav``,
``<root>/config/settings.sav``).  The original game (and the wave-5 PS4 port
target) persists through the recovered BCS formats:

  * ``GameData.sav``       GVAS ``/Script/Bacchus.BCS_SaveGame`` (profile)
  * ``ChallengeData.sav``  GVAS ``/Script/Bacchus.BCS_SaveGame`` (challenge
                           fields; slot string at subsystem +0x408, class
                           layout p12-open-7, see ``--challenge-mode``)
  * ``SystemData.sav``     GVAS ``/Script/Bacchus.BCS_SystemSaveGame``
  * ``GameUserSettings.ini`` UE INI, ``[/Script/Bacchus.BCS_GameUserSettings]``

This tool is intentionally standalone and additive: it never modifies the
legacy source tree and emits a deterministic machine-readable migration
report describing every mapped field, every lossy conversion (losses) and
every legacy-only field that has no BCS destination.

Recovered-writer policy (live original captures, agent-33/agent-39 par06):
a fresh original ``GameData.sav`` carries ``SaveDataVersion=19`` and
``SystemData.sav`` carries ``SaveDataVersion=1``.  Those are the defaults
here (``--game-data-version`` / ``--system-data-version`` override them;
``--game-data-version 3`` keeps compatibility with the pre-fix host codec
that caps at 3).  The original loader accepts any non-negative version and
has no FileVersion upper bound (agent-46/agent-19 disassembly).

Usage:
    python tools/save/dgrs_to_bcs_migrate.py --root <legacy root> \
        --out <bcs root> [--report migration_report.json] \
        [--challenge-mode separate|merged] [--overwrite]

Exit codes: 0 migrated, 2 invalid/missing legacy input or bad output path
(not a directory), 3 output conflict, 4 internal error.
"""

from __future__ import annotations

import argparse
import copy
import datetime as _dt
import hashlib
import json
import math
import os
import re
import struct
import sys
import tempfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_CODEC_DIR = _HERE.parent / "gameplay"
if str(_CODEC_DIR) not in sys.path:
    sys.path.insert(0, str(_CODEC_DIR))
import bcs_save_codec as codec  # noqa: E402

TOOL_SCHEMA = "fix10-agent35-dgrs-to-bcs-migration/1"
TOOL_PATH = "tools/save/dgrs_to_bcs_migrate.py"

# Recovered original writer versions (agent-39 par06 / agent-33 live captures).
DEFAULT_GAME_DATA_VERSION = 19
DEFAULT_SYSTEM_DATA_VERSION = 1

# Legacy DGRS envelope (src/save/include/dg/save/dgrs.hpp).
DGRS_MAGIC = b"DGRS"
DGRS_HEADER = struct.Struct("<4sHHII32s")
DGRS_HEADER_SIZE = 48
DGRS_ENVELOPE_VERSION = 1
DGRS_ENCODING_JSON = 1
DGRS_MAX_PAYLOAD = 64 * 1024 * 1024

# Legacy codec current schema versions (gameplay.hpp / game_user_settings.hpp).
PROFILE_SCHEMA_VERSIONS = (1, 2)
CHALLENGE_SCHEMA_VERSIONS = (1,)
SYSTEM_SCHEMA_VERSIONS = (1,)
SETTINGS_SCHEMA_VERSIONS = (1, 2)

# Legacy validation caps (gameplay.hpp).
MAX_ID_ENTRIES = 1024
MAX_ID_LEN = 64
MAX_ASSIGNMENTS = 256
MAX_TIMESTAMP_LEN = 64
MAX_TEXT_LEN = 128
MAX_WINDOW_TITLE_LEN = 256
MAX_COUNTER = 1_000_000_000
MAX_KEY_MAPPING_ENTRIES = 256
MAX_KEY_FIELD_LEN = 64
K_MAX_INT32 = 2_147_483_647
K_MIN_INT32 = -2_147_483_648

# 15 SupportedLanguages CultureName values (game_user_settings.cpp:59-64).
SUPPORTED_CULTURES = (
    "en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de",
    "es-ES", "es-419", "it", "pt-BR", "pl", "tr", "th",
)
_CULTURE_BY_LOWER = {name.lower(): name for name in SUPPORTED_CULTURES}

# Legacy EBCS_ScreenResolutionType names -> BCS_BorderlessRenderResolution
# pixel IntPoint.  HYPOTHESIS: the legacy v2 port only stored the preset name;
# the pixel dimensions are the standard 16:9 sizes for each preset.  Reported
# as mapped_hypothesis so the loss of precision is explicit.
RESOLUTION_NAME_TO_PIXELS = {
    "480p": (854, 480),
    "576p": (1024, 576),
    "720p": (1280, 720),
    "900p": (1600, 900),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4K": (3840, 2160),
}

# Legacy v2 moveKeyPreset int -> BCS MoveKeyPreset Name.  Only the default
# 0 -> "WASD" is evidenced (legacy default 0, original INI default "WASD");
# any other legacy value has no recovered mapping and falls back to "WASD"
# with a recorded loss.
LEGACY_MOVE_KEY_PRESET_DEFAULT = 0
BCS_MOVE_KEY_PRESET_DEFAULT = "WASD"

BCS_SETTINGS_SECTION = "/Script/Bacchus.BCS_GameUserSettings"
BCS_SUBSYSTEM_SECTION = "/Script/Bacchus.BCS_UserSettingsSubsystem"

# Keys observed in the live original Windows GameUserSettings.ini (agent-39
# help-par06 capture, CRLF 2232 B sha256 270902ab...) that are not part of the
# recovered BCS schema and that this migrator deliberately does not emit, so
# the engine/UE defaults apply.  Recorded in one informational warning per
# report so the omission is explicit instead of silent.
ORIGINAL_LIVE_INI_ENGINE_DEFAULT_KEYS = (
    ("ScalabilityGroups", (
        "sg.ResolutionQuality", "sg.ViewDistanceQuality",
        "sg.AntiAliasingQuality", "sg.ShadowQuality",
        "sg.GlobalIlluminationQuality", "sg.ReflectionQuality",
        "sg.PostProcessQuality", "sg.TextureQuality",
        "sg.EffectsQuality", "sg.FoliageQuality",
        "sg.ShadingQuality", "sg.LandscapeQuality",
    )),
    (BCS_SETTINGS_SECTION, (
        "DisplayID", "DisplayIndex", "LastUserConfirmedDisplayID",
        "LastUserConfirmedDisplayIndex", "Version",
        "LastConfirmedAudioQualityLevel", "DynamicResolutionFrameTarget",
        "DesiredScreenWidth", "DesiredScreenHeight",
        "LastUserConfirmedDesiredScreenWidth",
        "LastUserConfirmedDesiredScreenHeight",
        "LastRecommendedScreenWidth", "LastRecommendedScreenHeight",
        "LastCPUBenchmarkSteps", "LastGPUBenchmarkSteps",
        "LastGPUBenchmarkMultiplier", "bUseHDRDisplayOutput",
        "bUseHDRDisplayCalibration", "HDRDisplayOutputNits",
        "HDRPaperWhiteNits", "HDRUILuminanceNits",
        "bIsHDRUILuminanceSeparate",
    )),
    ("/Script/Engine.GameUserSettings", ("bUseDesiredScreenHeight",)),
)

# Legacy profile key groups (src/save/src/gameplay.cpp profile_to_json).
PROFILE_ID_LIST_KEYS = (
    "unlockedDrinkIDs",
    "currentSkillItemIDs",
    "achievedEndingIDs",
    "endingIDsReachedThisRun",
    "acquiredTipIDs",
    "readTipIDs",
    "seenPaintingIDs",
    "ownedKeyItemIDs",
    "everAcquiredKeyItemIDs",
    "pendingNextRoundSoulIDs",
    "recentAcquiredSoulIDs",
)
PROFILE_COUNT_MAP_KEYS = (
    "acquiredSoulCounts",
    "eachRoundWinCounts",
    "skillItemRanks",
    "seenSkillRanks",
)
PROFILE_BOOL_KEYS = (
    "bHasSeenFamRuleSuggest",
    "bHasSeenDrinkDeckHelp",
    "bHasSeenFirstPlayHelp",
    "bHasSeenLevelHelp",
    "bHasSeenFamTrickHelp",
    "bHasAcquiredRabbitMemo",
    "bHasPressedChallengeButton",
    "bHasWonAgainstFam",
    "bBarDrinkBonusPending",
    "bFamRoomMorningTalkPending",
    "bFamInRoom",
)
PROFILE_INT_KEYS = (
    "oneNightCount",
    "coins",
    "playerLevel",
    "totalXP",
    "gameLevel",
    "levelWinCount",
)
SEARCH_BOOL_KEYS = (
    "bInProgress",
    "bWin",
    "bRabbitFound",
    "bFamRoomDocumentsRead",
    "bBarDrinkUsed",
)


# ---------------------------------------------------------------------------
# Errors and reporting
# ---------------------------------------------------------------------------

class MigrationError(Exception):
    def __init__(self, code: str, detail: str, source: str | None = None):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.source = source

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"code": self.code, "detail": self.detail}
        if self.source:
            out["source"] = self.source
        return out


class LegacyValidationError(Exception):
    def __init__(self, path: str, message: str):
        super().__init__(f"{path}: {message}")
        self.path = path
        self.message = message


class Report:
    def __init__(self, options: dict[str, Any]):
        self.options = options
        self.status = "ok"
        self.error: dict[str, Any] | None = None
        self.inputs: dict[str, Any] = {}
        self.outputs: dict[str, Any] = {}
        self.rows: list[dict[str, Any]] = []
        self.losses: list[dict[str, Any]] = []
        self.warnings: list[dict[str, Any]] = []
        self.unmigrated: list[dict[str, Any]] = []
        self.legacy_base: str | None = None

    def row(self, scope: str, source: str, target: str, status: str,
            detail: str = "", raw: Any = None) -> None:
        entry: dict[str, Any] = {
            "scope": scope,
            "source": source,
            "target": target,
            "status": status,
            "detail": detail,
        }
        if raw is not None:
            entry["raw"] = raw
        self.rows.append(entry)

    def loss(self, code: str, scope: str, source: str, detail: str,
             raw: Any = None) -> None:
        entry: dict[str, Any] = {
            "code": code,
            "scope": scope,
            "source": source,
            "detail": detail,
        }
        if raw is not None:
            entry["raw"] = raw
        self.losses.append(entry)

    def warn(self, code: str, scope: str, source: str, detail: str) -> None:
        self.warnings.append({
            "code": code,
            "scope": scope,
            "source": source,
            "detail": detail,
        })

    def as_dict(self) -> dict[str, Any]:
        status_counts: dict[str, int] = {}
        for row in self.rows:
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        return {
            "schema": TOOL_SCHEMA,
            "tool": TOOL_PATH,
            "status": self.status,
            "error": self.error,
            "options": self.options,
            "legacy_base": self.legacy_base,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "unmigrated_legacy_files": self.unmigrated,
            "mappings": self.rows,
            "losses": self.losses,
            "warnings": self.warnings,
            "counts": {
                "mappings": len(self.rows),
                "mapping_status": dict(sorted(status_counts.items())),
                "losses": len(self.losses),
                "warnings": len(self.warnings),
                "unmigrated_legacy_files": len(self.unmigrated),
            },
        }


# ---------------------------------------------------------------------------
# DGRS envelope decode (strict)
# ---------------------------------------------------------------------------

@dataclass
class DgrsEnvelope:
    envelope_version: int
    encoding: int
    payload_length: int
    payload_crc32: int
    payload_sha256: str
    payload: dict[str, Any]


def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant {token}")


def _pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key {key!r}")
        out[key] = value
    return out


def decode_dgrs_legacy(data: bytes, source: str) -> DgrsEnvelope:
    if len(data) < DGRS_HEADER_SIZE:
        raise MigrationError(
            "DGRS_HEADER_TRUNCATED",
            f"truncated DGRS header ({len(data)} bytes, need {DGRS_HEADER_SIZE})",
            source,
        )
    magic, env_version, encoding, payload_len, stored_crc, stored_sha = (
        DGRS_HEADER.unpack_from(data, 0)
    )
    if magic != DGRS_MAGIC:
        raise MigrationError("DGRS_MAGIC", 'bad DGRS magic (expected "DGRS")', source)
    if env_version == 0:
        raise MigrationError("DGRS_ENVELOPE_VERSION", "DGRS envelope version must be >= 1", source)
    if env_version > DGRS_ENVELOPE_VERSION:
        raise MigrationError(
            "DGRS_ENVELOPE_VERSION",
            f"DGRS envelope version {env_version} is newer than supported {DGRS_ENVELOPE_VERSION}",
            source,
        )
    if encoding != DGRS_ENCODING_JSON:
        raise MigrationError(
            "DGRS_ENCODING",
            f"unsupported DGRS payload encoding {encoding} (expected 1 = JSON UTF-8)",
            source,
        )
    if payload_len > DGRS_MAX_PAYLOAD:
        raise MigrationError(
            "DGRS_PAYLOAD_TOO_LARGE",
            f"DGRS payload length {payload_len} exceeds {DGRS_MAX_PAYLOAD}",
            source,
        )
    available = len(data) - DGRS_HEADER_SIZE
    if payload_len != available:
        raise MigrationError(
            "DGRS_LENGTH_MISMATCH",
            f"DGRS payload length mismatch: header says {payload_len} bytes, file has {available}",
            source,
        )
    body = data[DGRS_HEADER_SIZE:]
    computed_crc = zlib.crc32(body) & 0xFFFFFFFF
    if computed_crc != stored_crc:
        raise MigrationError(
            "DGRS_CRC32_MISMATCH",
            f"DGRS CRC32 mismatch (computed 0x{computed_crc:08x}, stored 0x{stored_crc:08x})",
            source,
        )
    computed_sha = hashlib.sha256(body).digest()
    if computed_sha != stored_sha:
        raise MigrationError(
            "DGRS_SHA256_MISMATCH",
            f"DGRS SHA-256 mismatch (computed {computed_sha.hex()}, stored {stored_sha.hex()})",
            source,
        )
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MigrationError("DGRS_JSON", f"DGRS payload is not valid UTF-8: {exc}", source) from exc
    try:
        payload = json.loads(
            text,
            object_pairs_hook=_pairs_no_duplicates,
            parse_constant=_reject_constant,
        )
    except (ValueError, json.JSONDecodeError) as exc:
        raise MigrationError("DGRS_JSON", f"DGRS payload JSON parse failed: {exc}", source) from exc
    if not isinstance(payload, dict):
        raise MigrationError("DGRS_PAYLOAD_NOT_OBJECT", "DGRS JSON payload must be an object", source)
    return DgrsEnvelope(
        envelope_version=env_version,
        encoding=encoding,
        payload_length=payload_len,
        payload_crc32=stored_crc,
        payload_sha256=stored_sha.hex(),
        payload=payload,
    )


def require_schema_version(payload: dict[str, Any], allowed: tuple[int, ...],
                           source: str) -> int:
    version = payload.get("schemaVersion")
    if isinstance(version, bool) or not isinstance(version, int):
        raise MigrationError(
            "DGRS_SCHEMA_VERSION_MISSING",
            "missing or non-integer payload field 'schemaVersion'",
            source,
        )
    if version < 1:
        raise MigrationError(
            "DGRS_SCHEMA_VERSION_INVALID",
            f"payload schemaVersion {version} out of range",
            source,
        )
    if version > max(allowed):
        raise MigrationError(
            "DGRS_SCHEMA_VERSION_NEWER",
            f"payload schemaVersion {version} is newer than supported {max(allowed)}",
            source,
        )
    if version not in allowed:
        raise MigrationError(
            "DGRS_SCHEMA_VERSION_UNSUPPORTED",
            f"payload schemaVersion {version} is not one of {list(allowed)}",
            source,
        )
    return version


# ---------------------------------------------------------------------------
# Legacy validation / sanitization mirrors (src/save/src/gameplay.cpp,
# game_user_settings.cpp, settings.cpp).  The migrator validates the payload
# exactly like the legacy C++ codec load path, then sanitizes/canonicalizes it
# exactly like legacy to_json/profile_to_json before mapping to BCS, so a
# migrated file reflects what the legacy runtime itself would have loaded.
# ---------------------------------------------------------------------------

def _fail(path: str, message: str) -> None:
    raise LegacyValidationError(path, message)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(float(v)))


def valid_printable(value: str, min_len: int, max_len: int) -> bool:
    if not isinstance(value, str):
        return False
    raw = value.encode("utf-8")
    if len(raw) < min_len or len(raw) > max_len:
        return False
    for ch in value:
        o = ord(ch)
        if o < 0x20 or o == 0x7F:
            return False
    return True


def valid_id_token(value: str) -> bool:
    return valid_printable(value, 1, MAX_ID_LEN)


def _vp_bool(o: dict[str, Any], key: str, parent: str) -> None:
    if key in o and not isinstance(o[key], bool):
        _fail(f"{parent}.{key}", "must be a boolean")


def _vp_string(o: dict[str, Any], key: str, parent: str,
                min_len: int = 0, max_len: int | None = None) -> None:
    if key not in o:
        return
    v = o[key]
    if not isinstance(v, str):
        _fail(f"{parent}.{key}", "must be a string")
    if max_len is not None and not valid_printable(v, min_len, max_len):
        _fail(f"{parent}.{key}",
              f"must be {min_len}..{max_len} printable characters")


def _vp_int(o: dict[str, Any], key: str, parent: str, lo: int, hi: int) -> None:
    if key not in o:
        return
    v = o[key]
    if not _is_int(v):
        _fail(f"{parent}.{key}", "must be an integer")
    if v < lo or v > hi:
        _fail(f"{parent}.{key}", f"out of range [{lo}, {hi}]")


def _vp_number(o: dict[str, Any], key: str, parent: str, lo: float, hi: float) -> None:
    if key not in o:
        return
    v = o[key]
    if not _is_number(v):
        _fail(f"{parent}.{key}", "must be a number")
    f = float(v)
    if not math.isfinite(f) or f < lo or f > hi:
        _fail(f"{parent}.{key}", "out of range")


def _is_id_token_value(v: Any) -> bool:
    if isinstance(v, str):
        return valid_id_token(v)
    if _is_int(v):
        return -MAX_COUNTER <= v <= MAX_COUNTER
    return False


def _token_string(v: Any) -> str:
    if isinstance(v, str):
        return v
    if _is_int(v):
        return str(v)
    return ""


def _vp_id_list(o: dict[str, Any], key: str, parent: str) -> None:
    if key not in o:
        return
    v = o[key]
    path = f"{parent}.{key}"
    if not isinstance(v, list):
        _fail(path, "must be an array")
    if len(v) > MAX_ID_ENTRIES:
        _fail(path, f"exceeds maximum entries ({MAX_ID_ENTRIES})")
    for i, item in enumerate(v):
        if not _is_id_token_value(item):
            _fail(f"{path}[{i}]", "must be a string or integer ID token")


def _vp_count_map(o: dict[str, Any], key: str, parent: str) -> None:
    if key not in o:
        return
    v = o[key]
    path = f"{parent}.{key}"
    if not isinstance(v, dict):
        _fail(path, "must be an object")
    if len(v) > MAX_ID_ENTRIES:
        _fail(path, f"exceeds maximum entries ({MAX_ID_ENTRIES})")
    for k, val in v.items():
        if not valid_id_token(k):
            _fail(path, f"key must be a printable ID token (1..{MAX_ID_LEN})")
        if not _is_int(val):
            _fail(f"{path}.{k}", "must be an integer")
        if val < 0 or val > MAX_COUNTER:
            _fail(f"{path}.{k}", f"out of range [0, {MAX_COUNTER}]")


def validate_profile_payload(p: Any) -> None:
    if not isinstance(p, dict):
        _fail("profile", "payload must be a JSON object")
    path = "profile"
    _vp_string(p, "lastSavedTime", path, 0, MAX_TIMESTAMP_LEN)
    _vp_int(p, "clearRoundIndex", path, 0, MAX_COUNTER)
    for key in PROFILE_ID_LIST_KEYS:
        _vp_id_list(p, key, path)
    for key in PROFILE_COUNT_MAP_KEYS:
        _vp_count_map(p, key, path)
    if "search" in p:
        _validate_search_payload(p["search"])
    for key in PROFILE_BOOL_KEYS:
        _vp_bool(p, key, path)
    for key in PROFILE_INT_KEYS:
        _vp_int(p, key, path, 0, MAX_COUNTER)
    _vp_number(p, "runAlcoholConsumed", path, 0.0, MAX_COUNTER)


def _validate_search_payload(search: Any) -> None:
    path = "profile.search"
    if not isinstance(search, dict):
        _fail(path, "must be an object")
    _vp_bool(search, "bInProgress", path)
    _vp_bool(search, "bWin", path)
    _vp_number(search, "playerAlcohol", path, 0.0, MAX_COUNTER)
    _vp_number(search, "famAlcohol", path, 0.0, MAX_COUNTER)
    _vp_int(search, "remainingSearchCount", path, 0, MAX_COUNTER)
    _vp_int(search, "maxSearchCount", path, 0, MAX_COUNTER)
    _vp_string(search, "lockDrink", path, 0, MAX_TEXT_LEN)
    _vp_bool(search, "bResetGlassLocation", path)
    _vp_string(search, "rabbitSpotName", path, 0, MAX_ID_LEN)
    _vp_bool(search, "bRabbitFound", path)
    _vp_bool(search, "bFamRoomDocumentsRead", path)
    _vp_bool(search, "bBarDrinkUsed", path)
    if "soulAssignments" in search:
        arr = search["soulAssignments"]
        if not isinstance(arr, list):
            _fail(f"{path}.soulAssignments", "must be an array")
        if len(arr) > MAX_ASSIGNMENTS:
            _fail(f"{path}.soulAssignments",
                  f"exceeds maximum entries ({MAX_ASSIGNMENTS})")
        for i, item in enumerate(arr):
            ipath = f"{path}.soulAssignments[{i}]"
            if not isinstance(item, dict):
                _fail(ipath, "must be an object")
            for key in ("spotID", "soulID"):
                if key in item and not _is_id_token_value(item[key]):
                    _fail(f"{ipath}.{key}", "must be a string or integer ID token")
    if "rabbitAssignments" in search:
        arr = search["rabbitAssignments"]
        if not isinstance(arr, list):
            _fail(f"{path}.rabbitAssignments", "must be an array")
        if len(arr) > MAX_ASSIGNMENTS:
            _fail(f"{path}.rabbitAssignments",
                  f"exceeds maximum entries ({MAX_ASSIGNMENTS})")
        for i, item in enumerate(arr):
            ipath = f"{path}.rabbitAssignments[{i}]"
            if not isinstance(item, dict):
                _fail(ipath, "must be an object")
            for key in ("spotName", "memoID"):
                if key in item and not _is_id_token_value(item[key]):
                    _fail(f"{ipath}.{key}", "must be a string or integer ID token")
            if "bFaceDown" in item and not isinstance(item["bFaceDown"], bool):
                _fail(f"{ipath}.bFaceDown", "must be a boolean")


def validate_challenge_payload(p: Any) -> None:
    if not isinstance(p, dict):
        _fail("challenge", "payload must be a JSON object")
    path = "challenge"
    _vp_string(p, "lastSavedTime", path, 0, MAX_TIMESTAMP_LEN)
    _vp_int(p, "maxStartedInternalLevel", path, 0, MAX_COUNTER)
    _vp_int(p, "battleRound", path, 0, MAX_COUNTER)
    _vp_bool(p, "battleUsesLevel4", path)
    _vp_int(p, "bgmGameLevel", path, 0, MAX_COUNTER)


def validate_system_payload(p: Any) -> None:
    if not isinstance(p, dict):
        _fail("system", "payload must be a JSON object")
    path = "system"
    _vp_string(p, "language", path, 0, MAX_ID_LEN)
    _vp_bool(p, "noLanguageSelect", path)
    _vp_bool(p, "bootFlowPlayed", path)
    _vp_string(p, "lastWindowTitle", path, 0, MAX_WINDOW_TITLE_LEN)
    lang = p.get("language")
    if isinstance(lang, str) and lang != "" and lang not in SUPPORTED_CULTURES:
        _fail("system.language",
              "must be empty or one of the 15 supported culture names")


def _clamp_int(value: int, lo: int, hi: int) -> int:
    return lo if value < lo else (hi if value > hi else value)


def _clamp_finite(value: float, lo: float, hi: float, fallback: float) -> float:
    if not math.isfinite(value):
        return fallback
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def _sanitize_id_list(items: list[Any]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        value = _token_string(raw)
        if not valid_id_token(value):
            continue
        if value in seen:
            continue
        seen.add(value)
        if len(out) >= MAX_ID_ENTRIES:
            break
        out.append(value)
    return out


def _sanitize_count_map(m: dict[str, Any]) -> dict[str, int]:
    out: dict[str, int] = {}
    for key in sorted(m):
        if not valid_id_token(key):
            continue
        out[key] = _clamp_int(int(m[key]), 0, MAX_COUNTER)
        if len(out) >= MAX_ID_ENTRIES:
            break
    return out


def canonical_profile(p: dict[str, Any]) -> dict[str, Any]:
    """Reproduce legacy profile_from_json + sanitize_profile_save output."""
    out: dict[str, Any] = {}
    ts = p.get("lastSavedTime", "")
    out["lastSavedTime"] = ts if valid_printable(ts, 0, MAX_TIMESTAMP_LEN) else ""
    out["clearRoundIndex"] = _clamp_int(int(p.get("clearRoundIndex", 0)), 0, MAX_COUNTER)
    for key in PROFILE_ID_LIST_KEYS:
        out[key] = _sanitize_id_list(p.get(key, []))
    for key in PROFILE_COUNT_MAP_KEYS:
        out[key] = _sanitize_count_map(p.get(key, {}))
    out["search"] = canonical_search(p.get("search", {}))
    for key in PROFILE_BOOL_KEYS:
        out[key] = bool(p.get(key, False))
    for key in PROFILE_INT_KEYS:
        out[key] = _clamp_int(int(p.get(key, 0)), 0, MAX_COUNTER)
    out["runAlcoholConsumed"] = _clamp_finite(
        float(p.get("runAlcoholConsumed", 0.0)), 0.0, float(MAX_COUNTER), 0.0)
    return out


def canonical_search(s: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    out["bInProgress"] = bool(s.get("bInProgress", False))
    out["bWin"] = bool(s.get("bWin", False))
    out["playerAlcohol"] = _clamp_finite(
        float(s.get("playerAlcohol", 0.0)), 0.0, float(MAX_COUNTER), 0.0)
    out["famAlcohol"] = _clamp_finite(
        float(s.get("famAlcohol", 0.0)), 0.0, float(MAX_COUNTER), 0.0)
    out["remainingSearchCount"] = _clamp_int(
        int(s.get("remainingSearchCount", 0)), 0, MAX_COUNTER)
    out["maxSearchCount"] = _clamp_int(int(s.get("maxSearchCount", 0)), 0, MAX_COUNTER)
    lock = s.get("lockDrink", "")
    out["lockDrink"] = lock if valid_printable(lock, 0, MAX_TEXT_LEN) else ""
    out["bResetGlassLocation"] = bool(s.get("bResetGlassLocation", False))
    souls: list[dict[str, str]] = []
    for item in s.get("soulAssignments", []):
        spot = _token_string(item.get("spotID", ""))
        soul = _token_string(item.get("soulID", ""))
        if not valid_id_token(spot):
            spot = ""
        if not valid_id_token(soul):
            soul = ""
        if not spot or not soul:
            continue
        if len(souls) >= MAX_ASSIGNMENTS:
            break
        souls.append({"spotID": spot, "soulID": soul})
    out["soulAssignments"] = souls
    rspot = s.get("rabbitSpotName", "")
    out["rabbitSpotName"] = rspot if valid_printable(rspot, 0, MAX_ID_LEN) else ""
    out["bRabbitFound"] = bool(s.get("bRabbitFound", False))
    rabbits: list[dict[str, Any]] = []
    for item in s.get("rabbitAssignments", []):
        spot = _token_string(item.get("spotName", ""))
        memo = _token_string(item.get("memoID", ""))
        if not valid_id_token(spot):
            spot = ""
        if not valid_id_token(memo):
            memo = ""
        if not spot or not memo:
            continue
        if len(rabbits) >= MAX_ASSIGNMENTS:
            break
        rabbits.append({
            "spotName": spot,
            "memoID": memo,
            "bFaceDown": bool(item.get("bFaceDown", False)),
        })
    out["rabbitAssignments"] = rabbits
    out["bFamRoomDocumentsRead"] = bool(s.get("bFamRoomDocumentsRead", False))
    out["bBarDrinkUsed"] = bool(s.get("bBarDrinkUsed", False))
    return out


def canonical_challenge(p: dict[str, Any]) -> dict[str, Any]:
    ts = p.get("lastSavedTime", "")
    return {
        "lastSavedTime": ts if valid_printable(ts, 0, MAX_TIMESTAMP_LEN) else "",
        "maxStartedInternalLevel": _clamp_int(
            int(p.get("maxStartedInternalLevel", 0)), 0, MAX_COUNTER),
        "battleRound": _clamp_int(int(p.get("battleRound", 0)), 0, MAX_COUNTER),
        "battleUsesLevel4": bool(p.get("battleUsesLevel4", False)),
        "bgmGameLevel": _clamp_int(int(p.get("bgmGameLevel", 0)), 0, MAX_COUNTER),
    }


def canonical_culture_name(value: str) -> str:
    return _CULTURE_BY_LOWER.get(value.lower(), "")


def canonical_system(p: dict[str, Any]) -> dict[str, Any]:
    lang = p.get("language", "")
    canonical = canonical_culture_name(lang)
    if canonical == "":
        language = ""
        no_select = True
    else:
        language = canonical
        no_select = False
    title = p.get("lastWindowTitle", "")
    return {
        "language": language,
        "noLanguageSelect": no_select,
        "bootFlowPlayed": bool(p.get("bootFlowPlayed", False)),
        "lastWindowTitle": title if valid_printable(title, 0, MAX_WINDOW_TITLE_LEN) else "",
    }


# --- Settings v2 (legacy GameUserSettings payload) -------------------------

SETTINGS_V2_INT_KEYS = (
    "soundVolumeMaster", "soundVolumeBGM", "soundVolumeSE", "soundVolumeVoice",
    "moveKeyPreset", "frameRateIndex", "windowModeIndex", "qualityIndex",
    "resolutionSizeX", "resolutionSizeY",
    "lastUserConfirmedResolutionSizeX", "lastUserConfirmedResolutionSizeY",
    "preferredFullscreenMode", "audioQualityLevel",
)
SETTINGS_V2_NUMBER_KEYS = (
    "lookSensitivityMouse", "lookSensitivityGamepad", "searchFieldOfView",
    "searchMoveSpeedPercent", "dialogueTextSpeedScale", "frameRateLimit",
    "lastCPUBenchmarkResult", "lastGPUBenchmarkResult",
)
SETTINGS_V2_STRING_KEYS = (
    "textSpeedType", "borderlessRenderResolution", "language",
)
SETTINGS_V2_BOOL_KEYS = (
    "bSpecialScreenEffect", "bInvertLookYMouse", "bInvertLookYGamepad",
    "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized", "autoSelectLayoutKeys", "bUseVSync",
    "bUseDynamicResolution",
)


def _check_key_array(o: dict[str, Any], key: str, has_from_key: bool) -> None:
    if key not in o:
        return
    arr = o[key]
    if not isinstance(arr, list):
        _fail(key, "must be an array")
    if len(arr) > MAX_KEY_MAPPING_ENTRIES:
        _fail(key, f"exceeds maximum entries ({MAX_KEY_MAPPING_ENTRIES})")
    for i, item in enumerate(arr):
        prefix = f"{key}[{i}]."
        if not isinstance(item, dict):
            _fail(f"{key}[{i}]", "must be an object")
        check_keys = ["keyA", "keyB"]
        if has_from_key:
            check_keys.insert(0, "fromKey")
        for field_name in check_keys:
            if field_name in item and not isinstance(item[field_name], str):
                _fail(prefix + field_name, "must be a string")


def validate_settings_v2_payload(p: Any) -> None:
    if not isinstance(p, dict):
        _fail("settings", "payload must be a JSON object")
    for key in SETTINGS_V2_STRING_KEYS:
        if key in p and not isinstance(p[key], str):
            _fail(key, "must be a string")
    for key in SETTINGS_V2_INT_KEYS:
        if key in p and not _is_int(p[key]):
            _fail(key, "must be an integer")
    for key in SETTINGS_V2_NUMBER_KEYS:
        if key in p and not _is_number(p[key]):
            _fail(key, "must be a number")
    for key in SETTINGS_V2_BOOL_KEYS:
        if key in p and not isinstance(p[key], bool):
            _fail(key, "must be a boolean")
    _check_key_array(p, "keyMappings", True)
    _check_key_array(p, "keySwaps", False)


def _read_int_field(p: dict[str, Any], key: str, default: int) -> int:
    if key not in p:
        return default
    return _clamp_int(int(p[key]), -1_000_000_000, 1_000_000_000)


def _read_number_field(p: dict[str, Any], key: str, default: float) -> float:
    return float(p.get(key, default))


def canonical_settings_v2(p: dict[str, Any]) -> dict[str, Any]:
    """Reproduce game_user_settings_from_json + sanitize_game_user_settings."""
    out: dict[str, Any] = {}
    ts = p.get("textSpeedType", "Normal")
    out["textSpeedType"] = ts if ts in ("Slow", "Normal", "Fast", "Maximum") else "Normal"
    for key in ("soundVolumeMaster", "soundVolumeBGM", "soundVolumeSE",
                "soundVolumeVoice"):
        out[key] = _clamp_int(_read_int_field(p, key, 100), 0, 100)
    for key in ("lookSensitivityMouse", "lookSensitivityGamepad"):
        out[key] = _clamp_finite(
            _read_number_field(p, key, 1.0), 0.1, 5.0, 1.0)
    out["bSpecialScreenEffect"] = bool(p.get("bSpecialScreenEffect", True))
    out["searchFieldOfView"] = _clamp_finite(
        _read_number_field(p, "searchFieldOfView", 90.0), 60.0, 120.0, 90.0)
    out["searchMoveSpeedPercent"] = _clamp_finite(
        _read_number_field(p, "searchMoveSpeedPercent", 100.0), 10.0, 200.0, 100.0)
    out["bInvertLookYMouse"] = bool(p.get("bInvertLookYMouse", False))
    out["bInvertLookYGamepad"] = bool(p.get("bInvertLookYGamepad", False))
    out["moveKeyPreset"] = _clamp_int(_read_int_field(p, "moveKeyPreset", 0), 0, 1024)
    res = p.get("borderlessRenderResolution", "1080p")
    out["borderlessRenderResolution"] = (
        res if res in RESOLUTION_NAME_TO_PIXELS else "1080p")
    out["dialogueTextSpeedScale"] = _clamp_finite(
        _read_number_field(p, "dialogueTextSpeedScale", 1.0), 0.5, 2.0, 1.0)
    out["bDialogueIgnoreUserTextSpeed"] = bool(p.get("bDialogueIgnoreUserTextSpeed", False))
    out["bBacchusDefaultsApplied"] = bool(p.get("bBacchusDefaultsApplied", False))
    out["bMoveKeyPresetInitialized"] = bool(p.get("bMoveKeyPresetInitialized", False))

    # Keep the JSON object shape produced by game_user_settings_to_json
    # (C++ sanitize_keys keeps the same representation), so the sanitizer diff
    # only reports real sanitizer changes, not Python-internal tuples.
    mappings: list[dict[str, str]] = []
    for item in p.get("keyMappings", []):
        fk = item.get("fromKey", "") if valid_printable(item.get("fromKey", ""), 0, MAX_KEY_FIELD_LEN) else ""
        ka = item.get("keyA", "") if valid_printable(item.get("keyA", ""), 0, MAX_KEY_FIELD_LEN) else ""
        kb = item.get("keyB", "") if valid_printable(item.get("keyB", ""), 0, MAX_KEY_FIELD_LEN) else ""
        if not fk and not ka and not kb:
            continue
        if len(mappings) < MAX_KEY_MAPPING_ENTRIES:
            mappings.append({"fromKey": fk, "keyA": ka, "keyB": kb})
    swaps: list[dict[str, str]] = []
    for item in p.get("keySwaps", []):
        ka = item.get("keyA", "") if valid_printable(item.get("keyA", ""), 0, MAX_KEY_FIELD_LEN) else ""
        kb = item.get("keyB", "") if valid_printable(item.get("keyB", ""), 0, MAX_KEY_FIELD_LEN) else ""
        if not ka and not kb:
            continue
        if len(swaps) < MAX_KEY_MAPPING_ENTRIES:
            swaps.append({"keyA": ka, "keyB": kb})
    out["keyMappings"] = mappings
    out["keySwaps"] = swaps
    out["autoSelectLayoutKeys"] = bool(p.get("autoSelectLayoutKeys", False))

    out["frameRateIndex"] = _clamp_int(_read_int_field(p, "frameRateIndex", 0), 0, 64)
    out["windowModeIndex"] = _clamp_int(_read_int_field(p, "windowModeIndex", 0), 0, 64)
    out["qualityIndex"] = _clamp_int(_read_int_field(p, "qualityIndex", 0), 0, 3)
    out["resolutionSizeX"] = _clamp_int(
        _read_int_field(p, "resolutionSizeX", 1920), 640, 7680)
    out["resolutionSizeY"] = _clamp_int(
        _read_int_field(p, "resolutionSizeY", 1080), 360, 4320)
    out["lastUserConfirmedResolutionSizeX"] = _clamp_int(
        _read_int_field(p, "lastUserConfirmedResolutionSizeX", 1920), 640, 7680)
    out["lastUserConfirmedResolutionSizeY"] = _clamp_int(
        _read_int_field(p, "lastUserConfirmedResolutionSizeY", 1080), 360, 4320)
    out["preferredFullscreenMode"] = _clamp_int(
        _read_int_field(p, "preferredFullscreenMode", 0), 0, 2)
    out["frameRateLimit"] = _clamp_finite(
        _read_number_field(p, "frameRateLimit", 0.0), 0.0, 1000.0, 0.0)
    out["bUseVSync"] = bool(p.get("bUseVSync", True))
    out["audioQualityLevel"] = _clamp_int(
        _read_int_field(p, "audioQualityLevel", 0), 0, 10)
    out["bUseDynamicResolution"] = bool(p.get("bUseDynamicResolution", False))
    out["lastCPUBenchmarkResult"] = _clamp_finite(
        _read_number_field(p, "lastCPUBenchmarkResult", 0.0), -1.0e9, 1.0e9, 0.0)
    out["lastGPUBenchmarkResult"] = _clamp_finite(
        _read_number_field(p, "lastGPUBenchmarkResult", 0.0), -1.0e9, 1.0e9, 0.0)
    lang = p.get("language", "en")
    canonical = canonical_culture_name(lang)
    out["language"] = canonical if canonical else "en"
    return out


# --- Settings v1 (legacy d09 nested Settings payload) ----------------------

def normalize_language_tag(value: str) -> str:
    value = value.lower()
    if len(value) < 2 or len(value) > 16:
        return "en"
    if not ("a" <= value[0] <= "z"):
        return "en"
    if value.endswith("-"):
        return "en"
    prev = ""
    for ch in value:
        if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-"):
            return "en"
        if ch == "-" and prev == "-":
            return "en"
        prev = ch
    return value


def validate_settings_v1_payload(p: Any) -> None:
    if not isinstance(p, dict):
        _fail("settings", "payload must be a JSON object")
    for cat in ("audio", "display", "input", "language"):
        if cat in p and not isinstance(p[cat], dict):
            _fail(cat, "must be an object")
    audio = p.get("audio", {})
    for key in ("master_volume", "bgm_volume", "se_volume", "voice_volume"):
        if key in audio and not _is_number(audio[key]):
            _fail(f"audio.{key}", "must be a number")
    _vp_bool(audio, "muted", "audio")
    display = p.get("display", {})
    for key in ("width", "height"):
        if key in display and not _is_int(display[key]):
            _fail(f"display.{key}", "must be an integer")
    _vp_bool(display, "fullscreen", "display")
    _vp_bool(display, "vsync", "display")
    for key in ("brightness", "ui_scale"):
        if key in display and not _is_number(display[key]):
            _fail(f"display.{key}", "must be a number")
    inp = p.get("input", {})
    for key in ("mouse_sensitivity", "gamepad_sensitivity"):
        if key in inp and not _is_number(inp[key]):
            _fail(f"input.{key}", "must be a number")
    _vp_bool(inp, "invert_y", "input")
    _vp_bool(inp, "vibration", "input")
    if "layout" in inp and not isinstance(inp["layout"], str):
        _fail("input.layout", "must be a string")
    if "remaps" in inp:
        if not isinstance(inp["remaps"], dict):
            _fail("input.remaps", "must be an object")
        for k, v in inp["remaps"].items():
            if not isinstance(v, str):
                _fail(f"input.remaps.{k}", "must be a string")
    lang = p.get("language", {})
    _vp_string(lang, "language", "language", 0, None)
    _vp_bool(lang, "subtitles", "language")
    if "text_speed" in lang and not _is_number(lang["text_speed"]):
        _fail("language.text_speed", "must be a number")


def canonical_settings_v1(p: dict[str, Any]) -> dict[str, Any]:
    audio = p.get("audio", {})
    display = p.get("display", {})
    inp = p.get("input", {})
    lang = p.get("language", {})
    s = {
        "audio": {
            "master_volume": _clamp_finite(
                float(audio.get("master_volume", 1.0)), 0.0, 1.0, 1.0),
            "bgm_volume": _clamp_finite(
                float(audio.get("bgm_volume", 0.8)), 0.0, 1.0, 0.8),
            "se_volume": _clamp_finite(
                float(audio.get("se_volume", 0.8)), 0.0, 1.0, 0.8),
            "voice_volume": _clamp_finite(
                float(audio.get("voice_volume", 0.9)), 0.0, 1.0, 0.9),
            "muted": bool(audio.get("muted", False)),
        },
        "display": {
            "width": _clamp_int(int(display.get("width", 1920)), 640, 7680),
            "height": _clamp_int(int(display.get("height", 1080)), 360, 4320),
            "fullscreen": bool(display.get("fullscreen", True)),
            "vsync": bool(display.get("vsync", True)),
            "brightness": _clamp_finite(
                float(display.get("brightness", 1.0)), 0.5, 2.0, 1.0),
            "ui_scale": _clamp_finite(
                float(display.get("ui_scale", 1.0)), 0.5, 2.0, 1.0),
        },
        "input": {
            "mouse_sensitivity": _clamp_finite(
                float(inp.get("mouse_sensitivity", 1.0)), 0.1, 5.0, 1.0),
            "gamepad_sensitivity": _clamp_finite(
                float(inp.get("gamepad_sensitivity", 1.0)), 0.1, 5.0, 1.0),
            "invert_y": bool(inp.get("invert_y", False)),
            "vibration": bool(inp.get("vibration", True)),
            "layout": inp.get("layout", "default") if valid_printable(
                inp.get("layout", "default"), 1, 64) else "default",
            "remaps": {},
        },
        "language": {
            "language": normalize_language_tag(str(lang.get("language", "en"))),
            "subtitles": bool(lang.get("subtitles", True)),
            "text_speed": _clamp_finite(
                float(lang.get("text_speed", 1.0)), 0.5, 2.0, 1.0),
        },
    }
    remaps = inp.get("remaps", {})
    for k in sorted(remaps):
        v = remaps[k]
        if valid_printable(k, 1, 128) and valid_printable(v, 1, 128):
            s["input"]["remaps"][k] = v
    # C++ sanitize_settings erases std::map::begin() while size > 256, i.e. it
    # keeps the lexicographically LAST 256 valid entries.
    if len(s["input"]["remaps"]) > 256:
        kept = sorted(s["input"]["remaps"].items())[-256:]
        s["input"]["remaps"] = dict(kept)
    return s


def _volume_percent(value: float) -> int:
    if not math.isfinite(value):
        return 100
    v = value
    if v < 0.0:
        v = 0.0
    if v > 1.0:
        v = 1.0
    # C++ std::lround: halfway cases away from zero.
    return int(math.floor(v * 100.0 + 0.5)) if v >= 0 else -int(math.floor(-v * 100.0 + 0.5))


def _text_speed_type_from_legacy_scale(scale: float) -> str:
    if not math.isfinite(scale):
        return "Normal"
    if scale < 0.75:
        return "Slow"
    if scale <= 1.25:
        return "Normal"
    if scale <= 1.75:
        return "Fast"
    return "Maximum"


def legacy_v1_to_legacy_v2(s: dict[str, Any]) -> dict[str, Any]:
    """Replicate C++ game_user_settings_from_legacy_v1 exactly.

    Note the C++ conversion assigns legacy ``double`` sensitivities straight
    into ``int`` fields, i.e. truncation toward zero; mirrored here.
    """
    culture = canonical_culture_name(s["language"]["language"])
    fullscreen = s["display"]["fullscreen"]
    return {
        "textSpeedType": _text_speed_type_from_legacy_scale(s["language"]["text_speed"]),
        "soundVolumeMaster": _volume_percent(s["audio"]["master_volume"]),
        "soundVolumeBGM": _volume_percent(s["audio"]["bgm_volume"]),
        "soundVolumeSE": _volume_percent(s["audio"]["se_volume"]),
        "soundVolumeVoice": _volume_percent(s["audio"]["voice_volume"]),
        "lookSensitivityMouse": float(s["input"]["mouse_sensitivity"]),
        "lookSensitivityGamepad": float(s["input"]["gamepad_sensitivity"]),
        "bSpecialScreenEffect": True,
        "searchFieldOfView": 90.0,
        "searchMoveSpeedPercent": 100.0,
        "bInvertLookYMouse": bool(s["input"]["invert_y"]),
        "bInvertLookYGamepad": bool(s["input"]["invert_y"]),
        "moveKeyPreset": 0,
        "borderlessRenderResolution": "1080p",
        "dialogueTextSpeedScale": float(s["language"]["text_speed"]),
        "bDialogueIgnoreUserTextSpeed": False,
        "bBacchusDefaultsApplied": False,
        "bMoveKeyPresetInitialized": False,
        "keyMappings": [],
        "keySwaps": [],
        "autoSelectLayoutKeys": False,
        "frameRateIndex": 0,
        "windowModeIndex": 0,
        "qualityIndex": 0,
        "resolutionSizeX": int(s["display"]["width"]),
        "resolutionSizeY": int(s["display"]["height"]),
        "lastUserConfirmedResolutionSizeX": int(s["display"]["width"]),
        "lastUserConfirmedResolutionSizeY": int(s["display"]["height"]),
        "preferredFullscreenMode": 0 if fullscreen else 2,
        "frameRateLimit": 0.0,
        "bUseVSync": bool(s["display"]["vsync"]),
        "audioQualityLevel": 0,
        "bUseDynamicResolution": False,
        "lastCPUBenchmarkResult": 0.0,
        "lastGPUBenchmarkResult": 0.0,
        "language": culture if culture else "en",
    }


def _diff_payload(before: Any, after: Any, prefix: str) -> list[tuple[str, Any, Any]]:
    """Report existing payload values the legacy sanitizer changed."""
    diffs: list[tuple[str, Any, Any]] = []
    if isinstance(before, dict) and isinstance(after, dict):
        for key, old in before.items():
            if key == "schemaVersion":
                continue
            if key not in after:
                continue
            new = after[key]
            if isinstance(old, dict) and isinstance(new, dict):
                diffs.extend(_diff_payload(old, new, f"{prefix}.{key}"))
            elif isinstance(old, list) and isinstance(new, list) and old and new and \
                    all(isinstance(x, dict) for x in old) and all(isinstance(x, dict) for x in new):
                # Assignment arrays are compared as a whole (drops/reorders).
                if old != new:
                    diffs.append((f"{prefix}.{key}", old, new))
            elif old != new:
                diffs.append((f"{prefix}.{key}", old, new))
    return diffs


def _record_sanitizer_diffs(rep: Report, scope: str, source_label: str,
                            payload: dict[str, Any], canonical: dict[str, Any]) -> None:
    for path, old, new in _diff_payload(payload, canonical, scope):
        rep.warn(
            "legacy_sanitizer_adjusted",
            scope,
            f"{source_label}:{path}",
            f"legacy load normalization/sanitizer changed value {old!r} -> {new!r}",
        )


# ---------------------------------------------------------------------------
# Conversion helpers
# ---------------------------------------------------------------------------

def _trunc_to_int32(value: float, scope: str, source: str, rep: Report) -> int:
    if not math.isfinite(value):
        rep.loss("double_non_finite", scope, source, "non-finite double replaced by 0", None)
        return 0
    trunc = math.trunc(value)
    if trunc != value:
        rep.loss(
            "double_fraction_truncated",
            scope,
            source,
            f"legacy double {value!r} truncated toward zero to int {trunc} (BCS Int field)",
        )
    if trunc > K_MAX_INT32 or trunc < K_MIN_INT32:
        clamped = _clamp_int(trunc, K_MIN_INT32, K_MAX_INT32)
        rep.loss("int32_clamped", scope, source,
                 f"value {trunc} clamped to int32 {clamped}")
        trunc = clamped
    return trunc


def _decimal_token_to_int(token: str) -> int | None:
    if not re.fullmatch(r"[+-]?\d+", token):
        return None
    try:
        value = int(token, 10)
    except ValueError:
        return None
    if value < K_MIN_INT32 or value > K_MAX_INT32:
        return None
    return value


def _map_int_list(tokens: list[Any], scope: str, source: str,
                  rep: Report) -> list[int]:
    out: list[int] = []
    for index, raw in enumerate(tokens):
        token = _token_string(raw)
        value = _decimal_token_to_int(token)
        if value is None:
            rep.loss(
                "token_not_int32",
                scope,
                f"{source}[{index}]",
                f"ID token {token!r} is not a decimal int32; dropped (BCS Array<Int>)",
                raw=token,
            )
            continue
        out.append(value)
    return out


def _map_name_list(tokens: list[Any], scope: str, source: str,
                   rep: Report) -> list[str]:
    out: list[str] = []
    for index, raw in enumerate(tokens):
        token = _token_string(raw)
        if token == "":
            rep.loss("empty_name", scope, f"{source}[{index}]",
                     "empty legacy ID has no BCS Name equivalent; dropped")
            continue
        if token == "None":
            rep.warn("name_sentinel_collision", scope, f"{source}[{index}]",
                     'legacy ID "None" collides with the BCS Name sentinel; kept verbatim')
        out.append(token)
    return out


def _map_int_map(raw_map: dict[str, int], scope: str, source: str,
                 rep: Report) -> dict[int, int]:
    out: dict[int, int] = {}
    # Legacy std::map ordering is lexicographic by key; keep that deterministic
    # order so a collision is resolved the same way on every run.
    for key in sorted(raw_map):
        value = _clamp_int(int(raw_map[key]), 0, MAX_COUNTER)
        if value > K_MAX_INT32:
            value = K_MAX_INT32
        int_key = _decimal_token_to_int(key)
        if int_key is None:
            rep.loss(
                "map_key_not_int32",
                scope,
                f"{source}.{key}",
                f"map key {key!r} is not a decimal int32; entry dropped (BCS Map<Int,Int>)",
                raw=key,
            )
            continue
        if int_key in out:
            rep.loss(
                "map_key_collision",
                scope,
                f"{source}.{key}",
                f"map key {key!r} collides with int key {int_key} after conversion; "
                f"kept {out[int_key]}, dropped {value}",
                raw=key,
            )
            continue
        out[int_key] = value
    # Canonical deterministic Map<Int,Int> serialization order: ascending int key.
    return {k: out[k] for k in sorted(out)}


def _sentinel_name(value: str, scope: str, source: str, rep: Report) -> str:
    if value == "":
        rep.row(scope, source, f"{scope}:Name", "mapped_sentinel",
                'empty legacy string mapped to BCS Name sentinel "None"')
        return "None"
    if value == "None":
        rep.warn("name_sentinel_collision", scope, source,
                 'legacy string "None" is the BCS sentinel; preserved verbatim')
    return value


_FDATETIME_EPOCH = _dt.datetime(1, 1, 1, tzinfo=_dt.timezone.utc)


def _parse_timestamp_ticks(raw: str) -> tuple[int, str] | None:
    s = raw.strip()
    if s == "":
        return 0, "empty"
    if re.fullmatch(r"\d{1,20}", s):
        value = int(s, 10)
        if value <= (1 << 64) - 1:
            return value, "decimal_ticks"
        return None
    iso = s
    if iso.endswith("Z") or iso.endswith("z"):
        iso = iso[:-1] + "+00:00"
    dt: _dt.datetime | None = None
    try:
        dt = _dt.datetime.fromisoformat(iso)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = _dt.datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dt.timezone.utc)
    dt = dt.astimezone(_dt.timezone.utc)
    delta = dt - _FDATETIME_EPOCH
    ticks = ((delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds) * 10
    if ticks < 0 or ticks > (1 << 64) - 1:
        return None
    return ticks, "iso8601"


def _convert_last_saved_time(raw: str, scope: str, source: str,
                             rep: Report) -> int:
    parsed = _parse_timestamp_ticks(raw)
    if parsed is None:
        rep.loss(
            "timestamp_unparsed",
            scope,
            source,
            f"legacy timestamp {raw!r} is not decimal FDateTime ticks or ISO-8601; "
            "LastSavedTime set to 0 (BCS default)",
            raw=raw,
        )
        return 0
    ticks, how = parsed
    if raw != "":
        rep.row(scope, source, "LastSavedTime", "mapped",
                f"converted via {how} to FDateTime ticks {ticks}")
    return ticks


# ---------------------------------------------------------------------------
# Mapping: legacy profile -> BCS_SaveGame (GameData.sav)
# ---------------------------------------------------------------------------

GAME_DATA_BCS_DEFAULTS = (
    ("AlcoholMax", "no legacy source; BCS default 0 retained"),
    ("PersistentAlcoholMaxBonus", "no legacy source; BCS default 0 retained"),
    ("LP", "no legacy source; BCS default 0 retained"),
    ("InitialActiveTrickCount", "no legacy source; BCS default 0 retained"),
    ("Difficulty", 'no legacy source; BCS default "Normal" retained'),
)


def _search_struct_from_legacy(search: dict[str, Any], scope: str, rep: Report) -> codec.StructValue:
    state = codec.default_struct_value("BCS_SearchSaveState")
    values = state.values
    values["bInProgress"] = search["bInProgress"]
    rep.row(scope, "profile.search.bInProgress", "SearchState.bInProgress", "mapped", "direct bool")
    # BCS default is TRUE (CDO probe) while legacy default is false.  The
    # legacy payload always serializes the resolved value; map it verbatim so
    # a legacy false is emitted explicitly against the BCS default true.
    values["bWin"] = search["bWin"]
    rep.row(scope, "profile.search.bWin", "SearchState.bWin", "mapped",
            "direct bool; BCS class default is true so legacy false is emitted explicitly")
    for legacy_key, bcs_key in (("playerAlcohol", "PlayerAlcohol"),
                                ("famAlcohol", "FamAlcohol")):
        raw_val = float(search[legacy_key])
        converted = _trunc_to_int32(raw_val, scope, f"profile.search.{legacy_key}", rep)
        values[bcs_key] = converted
        rep.row(scope, f"profile.search.{legacy_key}", f"SearchState.{bcs_key}",
                "mapped_lossy", f"double {raw_val!r} -> Int {converted} (truncate toward zero)")
    for legacy_key, bcs_key in (("remainingSearchCount", "RemainingSearchCount"),
                                ("maxSearchCount", "MaxSearchCount")):
        val = _clamp_int(int(search[legacy_key]), K_MIN_INT32, K_MAX_INT32)
        values[bcs_key] = val
        rep.row(scope, f"profile.search.{legacy_key}", f"SearchState.{bcs_key}",
                "mapped", "direct int")
    if search["lockDrink"]:
        rep.loss("legacy_only_field", scope, "profile.search.lockDrink",
                 f"legacy-only string {search['lockDrink']!r} has no BCS property; dropped",
                 raw=search["lockDrink"])
    rep.row(scope, "profile.search.lockDrink", "(none)", "dropped_legacy_only",
            "no BCS_SearchSaveState property in recovered 83-property schema")
    if search["bResetGlassLocation"]:
        rep.loss("legacy_only_field", scope, "profile.search.bResetGlassLocation",
                 "legacy-only bool true has no BCS property; dropped", raw=True)
    rep.row(scope, "profile.search.bResetGlassLocation", "(none)", "dropped_legacy_only",
            "no BCS_SearchSaveState property in recovered 83-property schema")

    soul_values: list[codec.StructValue] = []
    for i, item in enumerate(search["soulAssignments"]):
        spot = _sentinel_name(item["spotID"], scope, f"profile.search.soulAssignments[{i}].spotID", rep)
        soul = _sentinel_name(item["soulID"], scope, f"profile.search.soulAssignments[{i}].soulID", rep)
        soul_values.append(codec.StructValue({"SpotName": spot, "SoulID": soul}, []))
    values["SoulAssignments"] = soul_values
    if search["soulAssignments"]:
        rep.row(scope, "profile.search.soulAssignments", "SearchState.SoulAssignments",
                "mapped_struct_array",
                f"{len(soul_values)} entries; spotID->SpotName, soulID->SoulID (Name)")

    values["RabbitSpotName"] = _sentinel_name(
        search["rabbitSpotName"], scope, "profile.search.rabbitSpotName", rep)
    values["bRabbitFound"] = search["bRabbitFound"]
    rep.row(scope, "profile.search.bRabbitFound", "SearchState.bRabbitFound",
            "mapped", "direct bool")

    rabbit_values: list[codec.StructValue] = []
    for i, item in enumerate(search["rabbitAssignments"]):
        spot = _sentinel_name(item["spotName"], scope, f"profile.search.rabbitAssignments[{i}].spotName", rep)
        memo = _sentinel_name(item["memoID"], scope, f"profile.search.rabbitAssignments[{i}].memoID", rep)
        found = not bool(item["bFaceDown"])
        rabbit_values.append(codec.StructValue(
            {"SpotName": spot, "MemoID": memo, "bFound": found}, []))
    values["RabbitAssignments"] = rabbit_values
    if search["rabbitAssignments"]:
        rep.row(scope, "profile.search.rabbitAssignments", "SearchState.RabbitAssignments",
                "mapped_struct_array",
                f"{len(rabbit_values)} entries; bFound = !bFaceDown, names -> Name/\"None\"")
    for legacy_key, bcs_key in (("bFamRoomDocumentsRead", "bFamRoomDocumentsRead"),
                                ("bBarDrinkUsed", "bBarDrinkUsed")):
        values[bcs_key] = search[legacy_key]
        rep.row(scope, f"profile.search.{legacy_key}", f"SearchState.{bcs_key}",
                "mapped", "direct bool")
    return state


def build_game_data_values(profile: dict[str, Any], rep: Report, *,
                           challenge: dict[str, Any] | None = None,
                           challenge_mode: str = "separate") -> dict[str, Any]:
    scope = "profile"
    tf = codec.new_typed_file(codec.CLASS_SAVEGAME)
    values = tf.values

    # --- scalar / list / map profile fields ---------------------------------
    values["ClearRoundIndex"] = _clamp_int(int(profile["clearRoundIndex"]), K_MIN_INT32, K_MAX_INT32)
    rep.row(scope, "profile.clearRoundIndex", "BCS_SaveGame.ClearRoundIndex", "mapped", "direct int")

    values["UnlockedDrinkIDs"] = _map_int_list(
        profile["unlockedDrinkIDs"], scope, "profile.unlockedDrinkIDs", rep)
    rep.row(scope, "profile.unlockedDrinkIDs", "BCS_SaveGame.UnlockedDrinkIDs",
            "mapped", f"{len(profile['unlockedDrinkIDs'])} tokens -> Array<Int>")
    values["CurrentSkillItemIDs"] = _map_int_list(
        profile["currentSkillItemIDs"], scope, "profile.currentSkillItemIDs", rep)
    rep.row(scope, "profile.currentSkillItemIDs", "BCS_SaveGame.CurrentSkillItemIDs",
            "mapped", f"{len(profile['currentSkillItemIDs'])} tokens -> Array<Int>")
    values["AchievedEndingIDs"] = _map_int_list(
        profile["achievedEndingIDs"], scope, "profile.achievedEndingIDs", rep)
    rep.row(scope, "profile.achievedEndingIDs", "BCS_SaveGame.AchievedEndingIDs",
            "mapped", f"{len(profile['achievedEndingIDs'])} tokens -> Array<Int>")
    values["EndingIDsReachedThisRun"] = _map_int_list(
        profile["endingIDsReachedThisRun"], scope, "profile.endingIDsReachedThisRun", rep)
    rep.row(scope, "profile.endingIDsReachedThisRun", "BCS_SaveGame.EndingIDsReachedThisRun",
            "mapped", f"{len(profile['endingIDsReachedThisRun'])} tokens -> Array<Int>")

    name_list_fields = (
        ("acquiredTipIDs", "AcquiredTipIDs"),
        ("readTipIDs", "ReadTipIDs"),
        ("seenPaintingIDs", "SeenPaintingIDs"),
        ("ownedKeyItemIDs", "OwnedKeyItemIDs"),
        ("everAcquiredKeyItemIDs", "EverAcquiredKeyItemIDs"),
        ("pendingNextRoundSoulIDs", "PendingNextRoundSoulIDs"),
        ("recentAcquiredSoulIDs", "RecentAcquiredSoulIDs"),
    )
    for legacy_key, bcs_key in name_list_fields:
        names = _map_name_list(profile[legacy_key], scope, f"profile.{legacy_key}", rep)
        values[bcs_key] = names
        rep.row(scope, f"profile.{legacy_key}", f"BCS_SaveGame.{bcs_key}",
                "mapped", f"{len(names)} ID tokens -> Array<Name>")

    values["AcquiredSoulCounts"] = dict(sorted(profile["acquiredSoulCounts"].items()))
    rep.row(scope, "profile.acquiredSoulCounts", "BCS_SaveGame.AcquiredSoulCounts",
            "mapped", f"{len(values['AcquiredSoulCounts'])} entries -> Map<Name,Int>")

    values["EachRoundWinCounts"] = _map_int_map(
        profile["eachRoundWinCounts"], scope, "profile.eachRoundWinCounts", rep)
    rep.row(scope, "profile.eachRoundWinCounts", "BCS_SaveGame.EachRoundWinCounts",
            "mapped", f"{len(values['EachRoundWinCounts'])} entries -> Map<Int,Int>")
    values["SkillItemRanks"] = _map_int_map(
        profile["skillItemRanks"], scope, "profile.skillItemRanks", rep)
    rep.row(scope, "profile.skillItemRanks", "BCS_SaveGame.SkillItemRanks",
            "mapped", f"{len(values['SkillItemRanks'])} entries -> Map<Int,Int>")
    values["SeenSkillRanks"] = _map_int_map(
        profile["seenSkillRanks"], scope, "profile.seenSkillRanks", rep)
    rep.row(scope, "profile.seenSkillRanks", "BCS_SaveGame.SeenSkillRanks",
            "mapped", f"{len(values['SeenSkillRanks'])} entries -> Map<Int,Int>")

    values["SearchState"] = _search_struct_from_legacy(profile["search"], scope, rep)

    direct_bools = (
        ("bHasSeenFamRuleSuggest", "bHasSeenFamRuleSuggest"),
        ("bHasSeenDrinkDeckHelp", "bHasSeenDrinkDeckHelp"),
        ("bHasSeenFirstPlayHelp", "bHasSeenFirstPlayHelp"),
        ("bHasSeenLevelHelp", "bHasSeenLevelHelp"),
        ("bHasSeenFamTrickHelp", "bHasSeenFamTrickHelp"),
        ("bHasAcquiredRabbitMemo", "bHasAcquiredRabbitMemo"),
        ("bHasPressedChallengeButton", "bHasPressedChallengeButton"),
        ("bHasWonAgainstFam", "bHasWonAgainstFam"),
        ("bBarDrinkBonusPending", "bBarDrinkBonusPending"),
        ("bFamRoomMorningTalkPending", "bFamRoomMorningTalkPending"),
        ("bFamInRoom", "bFamInRoom"),
    )
    for legacy_key, bcs_key in direct_bools:
        values[bcs_key] = bool(profile[legacy_key])
        rep.row(scope, f"profile.{legacy_key}", f"BCS_SaveGame.{bcs_key}", "mapped", "direct bool")

    values["OneNightCount"] = _clamp_int(int(profile["oneNightCount"]), K_MIN_INT32, K_MAX_INT32)
    values["Coins"] = _clamp_int(int(profile["coins"]), K_MIN_INT32, K_MAX_INT32)
    values["TotalXP"] = _clamp_int(int(profile["totalXP"]), K_MIN_INT32, K_MAX_INT32)
    values["LevelWinCount"] = _clamp_int(int(profile["levelWinCount"]), K_MIN_INT32, K_MAX_INT32)
    for k in ("OneNightCount", "Coins", "TotalXP", "LevelWinCount"):
        rep.row(scope, f"profile.{k[0].lower() + k[1:]}", f"BCS_SaveGame.{k}", "mapped", "direct int")

    # GameLevel / PlayerLevel: legacy default 0 vs BCS default 1.
    for legacy_key, bcs_key in (("playerLevel", "PlayerLevel"), ("gameLevel", "GameLevel")):
        raw_value = int(profile[legacy_key])
        if raw_value <= 0:
            values[bcs_key] = 1
            rep.row(scope, f"profile.{legacy_key}", f"BCS_SaveGame.{bcs_key}",
                    "default_floor",
                    f"legacy value {raw_value} -> BCS default 1 (BCS minimum is 1; legacy default 0)")
        else:
            values[bcs_key] = _clamp_int(raw_value, K_MIN_INT32, K_MAX_INT32)
            rep.row(scope, f"profile.{legacy_key}", f"BCS_SaveGame.{bcs_key}", "mapped", "direct int")

    run_alcohol = float(profile["runAlcoholConsumed"])
    converted = _trunc_to_int32(run_alcohol, scope, "profile.runAlcoholConsumed", rep)
    values["RunAlcoholConsumed"] = converted
    rep.row(scope, "profile.runAlcoholConsumed", "BCS_SaveGame.RunAlcoholConsumed",
            "mapped_lossy", f"double {run_alcohol!r} -> Int {converted} (truncate toward zero)")

    last_saved_ticks = _convert_last_saved_time(
        profile["lastSavedTime"], scope, "profile.lastSavedTime", rep)

    # Challenge fields: merged into GameData only in merged mode; otherwise
    # they are defaults here and live in ChallengeData.sav.
    if challenge is not None and challenge_mode == "merged":
        last_saved_ticks = _apply_challenge_fields(
            values, challenge, scope="challenge", rep=rep,
            last_saved_ticks=last_saved_ticks, merged=True)
    elif challenge is not None:
        rep.row("challenge", "challenge.sav", "ChallengeData.sav",
                "mapped_cross_file",
                "challenge fields live in a separate BCS_SaveGame slot file "
                "(ChallengeData.sav; subsystem slot +0x408, class p12-open-7)")
    for bcs_field, detail in GAME_DATA_BCS_DEFAULTS:
        rep.row(scope, "(no legacy source)", f"BCS_SaveGame.{bcs_field}", "bcs_default", detail)
    if challenge is None:
        for bcs_field in ("ChallengeMaxStartedInternalLevel", "ChallengeBattleRound",
                          "bChallengeBattleUsesLevel4", "ChallengeBGMGameLevel"):
            rep.row(scope, "(no legacy source)", f"BCS_SaveGame.{bcs_field}",
                    "bcs_default", "challenge.sav absent; BCS class default retained")
    values["LastSavedTime"] = last_saved_ticks
    return values


def _apply_challenge_fields(values: dict[str, Any], challenge: dict[str, Any], *,
                            scope: str, rep: Report, last_saved_ticks: int,
                            merged: bool) -> int:
    """Map the 4 challenge fields (+ timestamp collapse) into a BCS_SaveGame value set."""
    max_started = int(challenge["maxStartedInternalLevel"])
    if max_started <= 0:
        values["ChallengeMaxStartedInternalLevel"] = 1
        rep.row(scope, "challenge.maxStartedInternalLevel",
                "BCS_SaveGame.ChallengeMaxStartedInternalLevel", "default_floor",
                f"legacy value {max_started} -> BCS default 1")
    else:
        values["ChallengeMaxStartedInternalLevel"] = _clamp_int(max_started, K_MIN_INT32, K_MAX_INT32)
        rep.row(scope, "challenge.maxStartedInternalLevel",
                "BCS_SaveGame.ChallengeMaxStartedInternalLevel", "mapped", "direct int")
    values["ChallengeBattleRound"] = _clamp_int(int(challenge["battleRound"]), K_MIN_INT32, K_MAX_INT32)
    values["bChallengeBattleUsesLevel4"] = bool(challenge["battleUsesLevel4"])
    values["ChallengeBGMGameLevel"] = _clamp_int(int(challenge["bgmGameLevel"]), K_MIN_INT32, K_MAX_INT32)
    rep.row(scope, "challenge.battleRound", "BCS_SaveGame.ChallengeBattleRound", "mapped", "direct int")
    rep.row(scope, "challenge.battleUsesLevel4", "BCS_SaveGame.bChallengeBattleUsesLevel4",
            "mapped", "direct bool")
    rep.row(scope, "challenge.bgmGameLevel", "BCS_SaveGame.ChallengeBGMGameLevel", "mapped", "direct int")

    # lastSavedTime duplicates the profile timestamp and collapses into the
    # single BCS LastSavedTime field.
    challenge_ticks = _parse_timestamp_ticks(challenge["lastSavedTime"])
    if challenge["lastSavedTime"] == "":
        rep.row(scope, "challenge.lastSavedTime", "BCS_SaveGame.LastSavedTime",
                "collapsed", "empty duplicate; single BCS LastSavedTime comes from profile.sav")
    elif challenge_ticks is None:
        rep.row(scope, "challenge.lastSavedTime", "BCS_SaveGame.LastSavedTime",
                "collapsed", "duplicate timestamp unparseable; ignored")
    else:
        duplicate_ticks = challenge_ticks[0]
        if merged:
            if last_saved_ticks == 0 and duplicate_ticks != 0:
                last_saved_ticks = duplicate_ticks
                rep.row(scope, "challenge.lastSavedTime", "BCS_SaveGame.LastSavedTime",
                        "collapsed", "profile timestamp empty; challenge timestamp used")
            else:
                rep.row(scope, "challenge.lastSavedTime", "BCS_SaveGame.LastSavedTime",
                        "collapsed",
                        f"duplicate timestamp {duplicate_ticks}; profile LastSavedTime "
                        f"{last_saved_ticks} is authoritative")
        else:
            rep.row(scope, "challenge.lastSavedTime", "ChallengeData.LastSavedTime",
                    "collapsed",
                    f"duplicate timestamp {duplicate_ticks} collapsed into GameData.LastSavedTime; "
                    "ChallengeData.LastSavedTime kept at BCS default 0")
    return last_saved_ticks


def build_challenge_data_values(challenge: dict[str, Any], rep: Report) -> dict[str, Any]:
    tf = codec.new_typed_file(codec.CLASS_SAVEGAME)
    values = tf.values
    _apply_challenge_fields(values, challenge, scope="challenge", rep=rep,
                            last_saved_ticks=0, merged=False)
    return values


def build_system_data(rep: Report, system: dict[str, Any] | None,
                      settings: dict[str, Any] | None) -> tuple[str, str | None]:
    """Return (culture_name, window_title_for_ini_or_None)."""
    window_title: str | None = None
    culture = ""
    if system is not None:
        if system["language"]:
            culture = system["language"]
            rep.row("system", "system.language", "BCS_SystemSaveGame.CultureName",
                    "mapped", f"direct canonical culture tag {culture!r}")
        elif settings is not None and settings["language"]:
            culture = settings["language"]
            rep.row("system", "system.language", "BCS_SystemSaveGame.CultureName",
                    "mapped_fallback",
                    "legacy system.language empty; using mirrored settings.language "
                    f"{culture!r}")
        else:
            rep.row("system", "system.language", "BCS_SystemSaveGame.CultureName",
                    "mapped", "empty (no language selected); BCS default \"\" retained")
        rep.row("system", "system.noLanguageSelect", "(derived)",
                "derived",
                "derived state: language empty <=> noLanguageSelect true "
                f"({system['noLanguageSelect']})")
        if system["bootFlowPlayed"]:
            rep.loss("legacy_only_field", "system", "system.bootFlowPlayed",
                     "legacy-only bool true has no BCS_SystemSaveGame property; dropped",
                     raw=True)
        rep.row("system", "system.bootFlowPlayed", "(none)", "dropped_legacy_only",
                "no BCS_SystemSaveGame property in recovered 83-property schema")
        if system["lastWindowTitle"]:
            window_title = system["lastWindowTitle"]
            rep.row("system", "system.lastWindowTitle",
                    "GameUserSettings.ini[/Script/Bacchus.BCS_UserSettingsSubsystem].LastWindowTitle",
                    "mapped_to_ini",
                    f"mapped to INI subsystem key {window_title!r}")
        else:
            rep.row("system", "system.lastWindowTitle",
                    "GameUserSettings.ini[/Script/Bacchus.BCS_UserSettingsSubsystem].LastWindowTitle",
                    "missing_source", "empty legacy title; subsystem key not emitted")
    else:
        if settings is not None and settings["language"]:
            culture = settings["language"]
            rep.row("system", "(system.sav absent)", "BCS_SystemSaveGame.CultureName",
                    "mapped_fallback",
                    f"system.sav absent; settings.language mirror {culture!r} used")
        else:
            rep.row("system", "(system.sav absent)", "BCS_SystemSaveGame.CultureName",
                    "missing_source", "system.sav and settings.sav absent; BCS default \"\" retained")
    return culture, window_title if window_title else None


# ---------------------------------------------------------------------------
# Mapping: legacy settings -> BCS INI
# ---------------------------------------------------------------------------

def _lround_away(value: float) -> int:
    return int(math.floor(value + 0.5)) if value >= 0 else -int(math.floor(-value + 0.5))


def build_bcs_settings_and_ini(settings: dict[str, Any], rep: Report,
                               window_title: str | None) -> tuple[dict[str, Any], dict[str, str], bytes]:
    """Map canonical legacy v2 settings to BCS settings values + INI bytes.

    Returns (bcs_values, engine_ini_values, ini_bytes).
    """
    scope = "settings"
    bcs = {name: codec.clone_default(default)
           for name, _, default in codec.SCHEMA_SETTINGS.fields}

    bcs["TextSpeedType"] = settings["textSpeedType"]
    rep.row(scope, "settings.textSpeedType", "BCS_GameUserSettings.TextSpeedType",
            "mapped", f"enum member {settings['textSpeedType']!r} (GVAS enum / INI EBCS_TextSpeedType_*)")

    for legacy_key, bcs_key in (
        ("soundVolumeMaster", "SoundVolumeMaster"),
        ("soundVolumeBGM", "SoundVolumeBGM"),
        ("soundVolumeSE", "SoundVolumeSE"),
        ("soundVolumeVoice", "SoundVolumeVoice"),
    ):
        bcs[bcs_key] = _clamp_int(int(settings[legacy_key]), 0, 100)
        rep.row(scope, f"settings.{legacy_key}", f"BCS_GameUserSettings.{bcs_key}",
                "mapped", "direct int 0..100")

    for legacy_key, bcs_key in (
        ("lookSensitivityMouse", "LookSensitivityMouse"),
        ("lookSensitivityGamepad", "LookSensitivityGamepad"),
        ("searchFieldOfView", "SearchFieldOfView"),
        ("searchMoveSpeedPercent", "SearchMoveSpeedPercent"),
    ):
        raw_val = float(settings[legacy_key])
        converted = _trunc_to_int32(raw_val, scope, f"settings.{legacy_key}", rep)
        bcs[bcs_key] = converted
        rep.row(scope, f"settings.{legacy_key}", f"BCS_GameUserSettings.{bcs_key}",
                "mapped_lossy",
                f"legacy double {raw_val!r} -> BCS Int {converted} (truncate toward zero; "
                "BCS class default is "
                f"{codec.SCHEMA_SETTINGS.field_map[bcs_key][2]!r})")

    bcs["bSpecialScreenEffect"] = bool(settings["bSpecialScreenEffect"])
    bcs["bInvertLookYMouse"] = bool(settings["bInvertLookYMouse"])
    bcs["bInvertLookYGamepad"] = bool(settings["bInvertLookYGamepad"])
    bcs["bBacchusDefaultsApplied"] = bool(settings["bBacchusDefaultsApplied"])
    bcs["bMoveKeyPresetInitialized"] = bool(settings["bMoveKeyPresetInitialized"])
    for legacy_key, bcs_key in (
        ("bSpecialScreenEffect", "bSpecialScreenEffect"),
        ("bInvertLookYMouse", "bInvertLookYMouse"),
        ("bInvertLookYGamepad", "bInvertLookYGamepad"),
        ("bBacchusDefaultsApplied", "bBacchusDefaultsApplied"),
        ("bMoveKeyPresetInitialized", "bMoveKeyPresetInitialized"),
    ):
        rep.row(scope, f"settings.{legacy_key}", f"BCS_GameUserSettings.{bcs_key}",
                "mapped", "direct bool")

    preset = int(settings["moveKeyPreset"])
    if preset == LEGACY_MOVE_KEY_PRESET_DEFAULT:
        bcs["MoveKeyPreset"] = BCS_MOVE_KEY_PRESET_DEFAULT
        rep.row(scope, "settings.moveKeyPreset", "BCS_GameUserSettings.MoveKeyPreset",
                "mapped_hypothesis",
                f"legacy int {preset} -> BCS Name {BCS_MOVE_KEY_PRESET_DEFAULT!r} "
                "(observed legacy default and original INI default)")
    else:
        bcs["MoveKeyPreset"] = BCS_MOVE_KEY_PRESET_DEFAULT
        rep.loss("unmapped_legacy_value", scope, "settings.moveKeyPreset",
                 f"legacy int {preset} has no recovered BCS Name mapping; "
                 f"using original default {BCS_MOVE_KEY_PRESET_DEFAULT!r}",
                 raw=preset)
        rep.row(scope, "settings.moveKeyPreset", "BCS_GameUserSettings.MoveKeyPreset",
                "mapped_lossy_fallback", f"legacy int {preset} unmapped; default WASD used")

    res_name = settings["borderlessRenderResolution"]
    pixels = RESOLUTION_NAME_TO_PIXELS[res_name]
    bcs["BorderlessRenderResolution"] = pixels
    rep.row(scope, "settings.borderlessRenderResolution",
            "BCS_GameUserSettings.BorderlessRenderResolution",
            "mapped_hypothesis",
            f"legacy preset name {res_name!r} -> IntPoint {pixels} (standard 16:9 pixel size; "
            "legacy stored only the preset enum name)")

    # GVAS-only BCS properties: there is no observed key in the original INI
    # (agent-33 live capture has only the 16 canonical BCS keys + engine keys).
    scale = float(settings["dialogueTextSpeedScale"])
    bcs["DialogueTextSpeedScale"] = scale
    rep.row(scope, "settings.dialogueTextSpeedScale", "(GVAS-only property)",
            "dropped_ini_unobserved",
            "BCS_GameUserSettings.DialogueTextSpeedScale is absent from the original "
            "GameUserSettings.ini; value not written to INI")
    rep.loss("ini_key_not_observed", scope, "settings.dialogueTextSpeedScale",
             f"double {scale!r} has no observed original INI key; text speed carried "
             f"via TextSpeedType={bcs['TextSpeedType']!r}", raw=scale)
    bcs["bDialogueIgnoreUserTextSpeed"] = bool(settings["bDialogueIgnoreUserTextSpeed"])
    if settings["bDialogueIgnoreUserTextSpeed"]:
        rep.loss("ini_key_not_observed", scope, "settings.bDialogueIgnoreUserTextSpeed",
                 "bool true has no observed original INI key; dropped", raw=True)
    rep.row(scope, "settings.bDialogueIgnoreUserTextSpeed", "(GVAS-only property)",
            "dropped_ini_unobserved",
            "bDialogueIgnoreUserTextSpeed is absent from the original INI")

    # --- inherited UE engine keys within the BCS section (observed layout) ---
    engine: dict[str, str] = {}

    def _bool_str(v: bool) -> str:
        return "True" if v else "False"

    engine["bUseVSync"] = _bool_str(bool(settings["bUseVSync"]))
    engine["bUseDynamicResolution"] = _bool_str(bool(settings["bUseDynamicResolution"]))
    engine["ResolutionSizeX"] = str(int(settings["resolutionSizeX"]))
    engine["ResolutionSizeY"] = str(int(settings["resolutionSizeY"]))
    engine["LastUserConfirmedResolutionSizeX"] = str(int(settings["lastUserConfirmedResolutionSizeX"]))
    engine["LastUserConfirmedResolutionSizeY"] = str(int(settings["lastUserConfirmedResolutionSizeY"]))
    mode = str(int(settings["preferredFullscreenMode"]))
    engine["FullscreenMode"] = mode
    engine["LastConfirmedFullscreenMode"] = mode
    engine["PreferredFullscreenMode"] = mode
    engine["AudioQualityLevel"] = str(int(settings["audioQualityLevel"]))
    engine["FrameRateLimit"] = f"{float(settings['frameRateLimit']):.6f}"
    engine["LastCPUBenchmarkResult"] = f"{float(settings['lastCPUBenchmarkResult']):.6f}"
    engine["LastGPUBenchmarkResult"] = f"{float(settings['lastGPUBenchmarkResult']):.6f}"

    engine_rows = (
        ("bUseVSync", "bUseVSync", "direct bool"),
        ("bUseDynamicResolution", "bUseDynamicResolution", "direct bool"),
        ("resolutionSizeX", "ResolutionSizeX", "direct int"),
        ("resolutionSizeY", "ResolutionSizeY", "direct int"),
        ("lastUserConfirmedResolutionSizeX", "LastUserConfirmedResolutionSizeX", "direct int"),
        ("lastUserConfirmedResolutionSizeY", "LastUserConfirmedResolutionSizeY", "direct int"),
        ("preferredFullscreenMode", "PreferredFullscreenMode/LastConfirmedFullscreenMode/FullscreenMode",
         "direct int written to all three observed fullscreen keys (HYPOTHESIS: legacy "
         "0=fullscreen / 2=windowed maps onto the UE preferred-fullscreen-mode enum; "
         "FullscreenMode and LastConfirmedFullscreenMode are mirrored to the same value)"),
        ("audioQualityLevel", "AudioQualityLevel", "direct int"),
        ("frameRateLimit", "FrameRateLimit", "double formatted %.6f"),
        ("lastCPUBenchmarkResult", "LastCPUBenchmarkResult", "double formatted %.6f"),
        ("lastGPUBenchmarkResult", "LastGPUBenchmarkResult", "double formatted %.6f"),
    )
    for legacy_key, ini_key, detail in engine_rows:
        rep.row(scope, f"settings.{legacy_key}",
                f"GameUserSettings.ini[/Script/Bacchus.BCS_GameUserSettings].{ini_key}",
                "mapped_engine_ini", detail)

    # --- legacy-only fields with no BCS / INI destination -------------------
    legacy_only_drops = (
        ("keyMappings", settings["keyMappings"], "keyboard remap table; no BCS property/INI key"),
        ("keySwaps", settings["keySwaps"], "keyboard swap table; no BCS property/INI key"),
        ("autoSelectLayoutKeys", settings["autoSelectLayoutKeys"], "legacy-only bool"),
        ("frameRateIndex", settings["frameRateIndex"], "legacy-only index (no observed INI key)"),
        ("windowModeIndex", settings["windowModeIndex"], "legacy-only index (no observed INI key)"),
        ("qualityIndex", settings["qualityIndex"], "legacy-only index (no observed INI key)"),
        ("language", settings["language"],
         "mirror of legacy SystemSave language; mapped to SystemData.CultureName"),
    )
    for legacy_key, value, detail in legacy_only_drops:
        if legacy_key == "language":
            rep.row(scope, "settings.language", "SystemData.CultureName", "mirror_reported", detail)
            continue
        is_empty = value in (0, False, [], "")
        if not is_empty:
            rep.loss("legacy_only_field", scope, f"settings.{legacy_key}",
                     f"{detail}; value {value!r} dropped", raw=value)
        rep.row(scope, f"settings.{legacy_key}", "(none)",
                "dropped_legacy_only" if not is_empty else "legacy_only_empty", detail)

    # --- serialize INI ------------------------------------------------------
    # Keep the documented minimal migration document (16 BCS keys + mapped
    # engine keys) and the explicit original_ini_keys_left_to_defaults warning;
    # fresh runtime writers materialize the captured 2,232 B template instead.
    doc = codec.IniDocument.parse(b"")
    codec.apply_settings_to_ini(doc, bcs, create_if_missing=True, fresh_template=False)
    for key, value in engine.items():
        if not doc.add_key(codec.INI_SETTINGS_SECTION_NAME, key, value):
            raise MigrationError("INTERNAL_INI", f"failed to add INI key {key}")
    if window_title:
        doc.ensure_section(BCS_SUBSYSTEM_SECTION)
        if not doc.add_key(BCS_SUBSYSTEM_SECTION.lstrip("[]"), "LastWindowTitle", window_title):
            raise MigrationError("INTERNAL_INI", "failed to add LastWindowTitle")
        rep.row("system", "system.lastWindowTitle",
                "GameUserSettings.ini[/Script/Bacchus.BCS_UserSettingsSubsystem].LastWindowTitle",
                "mapped", f"written {window_title!r}")
    defaulted_ini_keys: list[str] = []
    for section, keys in ORIGINAL_LIVE_INI_ENGINE_DEFAULT_KEYS:
        for key in keys:
            if doc.get(section, key) is None:
                defaulted_ini_keys.append(f"[{section}].{key}")
    if defaulted_ini_keys:
        rep.warn(
            "original_ini_keys_left_to_defaults", scope, "GameUserSettings.ini",
            f"{len(defaulted_ini_keys)} keys observed in the live original INI are not "
            "emitted by this migrator (not part of the recovered BCS schema); engine/UE "
            "defaults apply for them: " + ", ".join(defaulted_ini_keys),
        )
    ini_bytes = doc.serialize()
    return bcs, engine, ini_bytes


# ---------------------------------------------------------------------------
# BCS GVAS serialization (version-policy aware; uses codec primitives)
# ---------------------------------------------------------------------------

def serialize_typed_file(tf: codec.TypedFile) -> bytes:
    """Same canonical property emission as codec.save_typed, without the host
    SaveDataVersion<=3 cap so faithful original v19 GameData saves can be
    produced (the original writer emits 19; original loader has no upper cap).
    All other field validation is identical (codec.encode_value).
    """
    if tf.class_name not in codec.SCHEMAS_BY_CLASS:
        raise MigrationError("INTERNAL_SCHEMA", f"unrecognized save class {tf.class_name!r}")
    schema = codec.SCHEMAS_BY_CLASS[tf.class_name]
    if tf.schema_name != schema.name or tf.header.class_name.text != tf.class_name:
        raise MigrationError("INTERNAL_SCHEMA", "TypedFile schema/class mismatch")
    for name, desc, _ in schema.fields:
        value = tf.values[name]
        if name == "SaveDataVersion":
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 0 or value > K_MAX_INT32:
                raise MigrationError("INTERNAL_SAVE_VERSION",
                                     f"invalid SaveDataVersion {value!r}")
            continue
        codec.encode_value(desc, value, f"{schema.name}.{name}")
    props: list[codec.GvasProperty] = []
    for name, desc, default in schema.fields:
        value = tf.values[name]
        if codec._should_emit(desc, value, default):
            tag, payload = codec.encode_value(desc, value, f"{schema.name}.{name}")
            props.append(codec.GvasProperty.make(name, desc, tag, payload))
    for prop in tf.unknown_properties:
        if not isinstance(prop, codec.GvasProperty):
            raise MigrationError("INTERNAL_SCHEMA", "unknown_properties must be GvasProperty")
    props.extend(tf.unknown_properties)
    doc = codec.GvasDocument(
        header=tf.header,
        class_leading_byte=tf.class_leading_byte,
        properties=props,
        trailer=tf.trailer,
    )
    return codec.serialize_gvas(doc)


def parse_bcs_typed_any_version(data: bytes) -> codec.TypedFile:
    """Typed BCS parse with original-loader version policy (non-negative)."""
    doc = codec.parse_gvas(data, codec.ORIGINAL_TOLERANT_POLICY)
    class_name = doc.header.class_name.text
    schema = codec.SCHEMAS_BY_CLASS.get(class_name)
    if schema is None:
        raise MigrationError("INTERNAL_VERIFY", f"unrecognized BCS class {class_name!r}")
    values: dict[str, Any] = {}
    unknown: list[codec.GvasProperty] = []
    for prop in doc.properties:
        name = prop.name.text
        if name in schema.field_map:
            _, desc, _ = schema.field_map[name]
            values[name] = codec.decode_value(desc, prop, f"{schema.name}.{name}")
        else:
            unknown.append(prop)
    for name, desc, default in schema.fields:
        if name not in values:
            values[name] = codec.clone_default(default)
    if schema.name in ("BCS_SaveGame", "BCS_SystemSaveGame"):
        v = values["SaveDataVersion"]
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise MigrationError("INTERNAL_VERIFY", f"{schema.name}.SaveDataVersion invalid")
    for name, desc, _ in schema.fields:
        codec.encode_value(desc, values[name], f"{schema.name}.{name}")
    return codec.TypedFile(
        schema_name=schema.name,
        class_name=class_name,
        header=doc.header,
        class_leading_byte=doc.class_leading_byte,
        trailer=doc.trailer,
        values=values,
        unknown_properties=unknown,
    )


def build_typed_file(class_name: str, values: dict[str, Any],
                     save_data_version: int) -> codec.TypedFile:
    tf = codec.new_typed_file(class_name)
    tf.values = values
    if "SaveDataVersion" in tf.values:
        tf.values["SaveDataVersion"] = save_data_version
    return tf


# ---------------------------------------------------------------------------
# Self verification of generated outputs
# ---------------------------------------------------------------------------

def verify_bcs_output(filename: str, data: bytes, expected_class: str,
                      expected_version: int, expected_values: dict[str, Any]) -> None:
    try:
        tf = parse_bcs_typed_any_version(data)
    except MigrationError:
        raise
    except Exception as exc:  # codec.CodecError or others
        raise MigrationError("INTERNAL_VERIFY",
                             f"{filename}: parse failed: {exc}", filename) from exc
    if tf.class_name != expected_class:
        raise MigrationError("INTERNAL_VERIFY",
                             f"{filename}: class {tf.class_name!r} != {expected_class!r}", filename)
    if tf.values.get("SaveDataVersion") != expected_version:
        raise MigrationError("INTERNAL_VERIFY",
                             f"{filename}: SaveDataVersion {tf.values.get('SaveDataVersion')} "
                             f"!= {expected_version}", filename)
    for key, value in expected_values.items():
        if tf.values.get(key) != value:
            raise MigrationError("INTERNAL_VERIFY",
                                 f"{filename}: decoded field {key} mismatch", filename)
    reserialized = serialize_typed_file(tf)
    if reserialized != data:
        raise MigrationError("INTERNAL_VERIFY",
                             f"{filename}: parse->serialize is not byte-identical", filename)


def verify_ini_output(data: bytes, expected_bcs: dict[str, Any],
                      expected_engine: dict[str, str],
                      window_title: str | None) -> None:
    if data.startswith(b"\xef\xbb\xbf"):
        raise MigrationError("INTERNAL_VERIFY", "INI has UTF-8 BOM")
    try:
        doc = codec.IniDocument.parse(data)
    except Exception as exc:
        raise MigrationError("INTERNAL_VERIFY", f"INI parse failed: {exc}") from exc
    try:
        parsed, unknown_keys = codec.settings_from_ini(doc)
    except Exception as exc:
        raise MigrationError("INTERNAL_VERIFY", f"INI typed parse failed: {exc}") from exc
    for key in codec.INI_OBSERVED_KEYS:
        if parsed[key] != expected_bcs[key]:
            raise MigrationError("INTERNAL_VERIFY",
                                 f"INI key {key}: parsed {parsed[key]!r} != expected "
                                 f"{expected_bcs[key]!r}")
    for key in codec.INI_GVAS_ONLY_KEYS:
        if doc.get(codec.INI_SETTINGS_SECTION_NAME, key) is not None:
            raise MigrationError("INTERNAL_VERIFY",
                                 f"INI must not emit GVAS-only key {key}")
    for key, value in expected_engine.items():
        if doc.get(codec.INI_SETTINGS_SECTION_NAME, key) != value:
            raise MigrationError("INTERNAL_VERIFY", f"INI engine key {key} mismatch")
        if key not in unknown_keys:
            raise MigrationError("INTERNAL_VERIFY",
                                 f"INI engine key {key} not reported as inherited/unknown")
    if window_title is not None:
        if doc.get(BCS_SUBSYSTEM_SECTION, "LastWindowTitle") != window_title:
            raise MigrationError("INTERNAL_VERIFY", "INI LastWindowTitle mismatch")
    # Original INI is CRLF; every line in our generated file must use CRLF.
    text = data.decode("utf-8")
    if "\n" in text.replace("\r\n", ""):
        raise MigrationError("INTERNAL_VERIFY", "INI contains a non-CRLF line ending")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

LEGACY_LAYOUTS = (
    # (relative legacy base under root, description)
    ("", "root"),
    ("save", "root/save (PS4 platform layout: <root>/save/save/*.sav + <root>/save/config/*.sav)"),
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_legacy_base(root: Path) -> tuple[Path, str]:
    for rel, _desc in LEGACY_LAYOUTS:
        base = root / rel if rel else root
        candidates = (
            base / "save" / "profile.sav",
            base / "save" / "challenge.sav",
            base / "save" / "system.sav",
            base / "config" / "settings.sav",
        )
        if any(p.is_file() for p in candidates):
            return base, rel
    raise MigrationError(
        "NO_LEGACY_INPUTS",
        "no legacy DGRS files found under "
        f"{root}/save/{{profile,challenge,system}}.sav or {root}/config/settings.sav "
        f"(nor nested {root}/save/save/*.sav + {root}/save/config/settings.sav)",
    )


def _load_legacy_file(base: Path, relpath: str, label: str, scope: str,
                      allowed_versions: tuple[int, ...], rep: Report,
                      *, required: bool = False) -> tuple[dict[str, Any] | None, int | None]:
    path = base / relpath
    if not path.is_file():
        if required:
            raise MigrationError("MISSING_PROFILE", f"required legacy file {relpath} is missing",
                                 relpath)
        rep.inputs[label] = {"relpath": relpath, "present": False}
        return None, None
    data = path.read_bytes()
    info: dict[str, Any] = {
        "relpath": relpath,
        "present": True,
        "size": len(data),
        "sha256": _sha256_bytes(data),
    }
    try:
        env = decode_dgrs_legacy(data, relpath)
        version = require_schema_version(env.payload, allowed_versions, relpath)
    except MigrationError as exc:
        info["error"] = exc.as_dict()
        rep.inputs[label] = info
        raise
    info["dgrs"] = {
        "envelope_version": env.envelope_version,
        "encoding": env.encoding,
        "payload_length": env.payload_length,
        "payload_crc32": f"0x{env.payload_crc32:08x}",
        "payload_sha256": env.payload_sha256,
    }
    info["schema_version"] = version
    rep.inputs[label] = info
    return copy.deepcopy(env.payload), version


def _scan_unmigrated(base: Path, rep: Report) -> None:
    candidates = [
        ("config/achievements.sav", "legacy achievements DGRS has no recovered BCS class"),
        ("config/benchmark_in_progress.txt", "legacy reserved r04 marker"),
        ("settings.json", "legacy d09 FNV settings envelope (not a DGRS input)"),
    ]
    slots_dir = base / "save" / "slots"
    if slots_dir.is_dir():
        for entry in sorted(slots_dir.glob("*.sav")):
            candidates.append((f"save/slots/{entry.name}",
                               "legacy DGRS save slot; slot migration not in recovered BCS schema"))
    for rel, reason in candidates:
        p = base / rel
        if p.is_file():
            data = p.read_bytes()
            rep.unmigrated.append({
                "relpath": rel,
                "size": len(data),
                "sha256": _sha256_bytes(data),
                "reason": reason,
            })


def migrate(root: Path, out: Path, *, challenge_mode: str = "separate",
            game_data_version: int = DEFAULT_GAME_DATA_VERSION,
            system_data_version: int = DEFAULT_SYSTEM_DATA_VERSION,
            overwrite: bool = False, report: Report | None = None) -> Report:
    if game_data_version < 0 or game_data_version > K_MAX_INT32:
        raise MigrationError("BAD_ARGUMENT", "game-data-version must be 0..2147483647")
    if system_data_version < 0 or system_data_version > K_MAX_INT32:
        raise MigrationError("BAD_ARGUMENT", "system-data-version must be 0..2147483647")
    if challenge_mode not in ("separate", "merged"):
        raise MigrationError("BAD_ARGUMENT", "challenge-mode must be separate or merged")
    options = {
        "game_data_version": game_data_version,
        "system_data_version": system_data_version,
        "challenge_mode": challenge_mode,
    }
    rep = report if report is not None else Report(options)
    rep.options = options

    if not root.exists() or not root.is_dir():
        raise MigrationError("NO_LEGACY_INPUTS", f"legacy root {root} is not a directory")
    if out.exists() and not out.is_dir():
        raise MigrationError("BAD_OUTPUT",
                             f"output path {out} exists and is not a directory")
    base, base_rel = resolve_legacy_base(root)
    rep.legacy_base = base_rel if base_rel else "."
    _ensure_inside_root(root, base)

    _scan_unmigrated(base, rep)

    # --- decode + validate all present legacy files before any output ------
    profile_payload, profile_version = _load_legacy_file(
        base, "save/profile.sav", "profile", "profile",
        PROFILE_SCHEMA_VERSIONS, rep, required=True)
    challenge_payload, challenge_version = _load_legacy_file(
        base, "save/challenge.sav", "challenge", "challenge",
        CHALLENGE_SCHEMA_VERSIONS, rep)
    system_payload, system_version = _load_legacy_file(
        base, "save/system.sav", "system", "system", SYSTEM_SCHEMA_VERSIONS, rep)
    settings_payload, settings_version = _load_legacy_file(
        base, "config/settings.sav", "settings", "settings", SETTINGS_SCHEMA_VERSIONS, rep)

    try:
        validate_profile_payload(profile_payload)
        profile = canonical_profile(profile_payload)
    except LegacyValidationError as exc:
        raise MigrationError("LEGACY_VALIDATION", exc.message,
                             f"save/profile.sav:{exc.path}") from exc
    _record_sanitizer_diffs(rep, "profile", "save/profile.sav", profile_payload, profile)

    challenge: dict[str, Any] | None = None
    if challenge_payload is not None:
        try:
            validate_challenge_payload(challenge_payload)
            challenge = canonical_challenge(challenge_payload)
        except LegacyValidationError as exc:
            raise MigrationError("LEGACY_VALIDATION", exc.message,
                                 f"save/challenge.sav:{exc.path}") from exc
        _record_sanitizer_diffs(rep, "challenge", "save/challenge.sav",
                                challenge_payload, challenge)

    system: dict[str, Any] | None = None
    if system_payload is not None:
        try:
            validate_system_payload(system_payload)
            system = canonical_system(system_payload)
        except LegacyValidationError as exc:
            raise MigrationError("LEGACY_VALIDATION", exc.message,
                                 f"save/system.sav:{exc.path}") from exc
        _record_sanitizer_diffs(rep, "system", "save/system.sav", system_payload, system)

    settings_legacy_v2: dict[str, Any] | None = None
    if settings_payload is not None:
        if settings_version == 1:
            try:
                validate_settings_v1_payload(settings_payload)
                v1 = canonical_settings_v1(settings_payload)
            except LegacyValidationError as exc:
                raise MigrationError("LEGACY_VALIDATION", exc.message,
                                     f"config/settings.sav:{exc.path}") from exc
            _record_sanitizer_diffs(rep, "settings_v1", "config/settings.sav",
                                    settings_payload, v1)
            settings_legacy_v2 = legacy_v1_to_legacy_v2(v1)
            rep.row("settings", "settings.schemaVersion=1",
                    "settings v2 (GameUserSettings payload)", "migrated_in_tool",
                    "legacy d09 Settings v1 converted with the recovered C++ "
                    "game_user_settings_from_legacy_v1 rules")
        else:
            try:
                validate_settings_v2_payload(settings_payload)
            except LegacyValidationError as exc:
                raise MigrationError("LEGACY_VALIDATION", exc.message,
                                     f"config/settings.sav:{exc.path}") from exc
            settings_legacy_v2 = canonical_settings_v2(settings_payload)
            _record_sanitizer_diffs(rep, "settings", "config/settings.sav",
                                    settings_payload, settings_legacy_v2)
        assert settings_legacy_v2 is not None

    # --- build BCS outputs in memory ---------------------------------------
    outputs: dict[str, tuple[bytes, str, int, dict[str, Any]]] = {}

    game_values = build_game_data_values(
        profile, rep, challenge=challenge, challenge_mode=challenge_mode)
    game_values["SaveDataVersion"] = game_data_version
    game_tf = build_typed_file(codec.CLASS_SAVEGAME, copy.deepcopy(game_values),
                               game_data_version)
    game_bytes = serialize_typed_file(game_tf)
    verify_bcs_output("GameData.sav", game_bytes, codec.CLASS_SAVEGAME,
                      game_data_version, game_values)
    outputs["GameData.sav"] = (game_bytes, codec.CLASS_SAVEGAME,
                               game_data_version, game_values)

    if challenge is not None and challenge_mode == "separate":
        challenge_values = build_challenge_data_values(challenge, rep)
        challenge_values["SaveDataVersion"] = game_data_version
        challenge_tf = build_typed_file(codec.CLASS_SAVEGAME,
                                        copy.deepcopy(challenge_values),
                                        game_data_version)
        challenge_bytes = serialize_typed_file(challenge_tf)
        verify_bcs_output("ChallengeData.sav", challenge_bytes, codec.CLASS_SAVEGAME,
                          game_data_version, challenge_values)
        outputs["ChallengeData.sav"] = (challenge_bytes, codec.CLASS_SAVEGAME,
                                        game_data_version, challenge_values)

    culture, window_title = build_system_data(rep, system, settings_legacy_v2)
    system_values = {"SaveDataVersion": system_data_version, "CultureName": culture}
    system_tf = build_typed_file(codec.CLASS_SYSTEM_SAVEGAME, copy.deepcopy(system_values),
                                 system_data_version)
    system_bytes = serialize_typed_file(system_tf)
    verify_bcs_output("SystemData.sav", system_bytes, codec.CLASS_SYSTEM_SAVEGAME,
                      system_data_version, system_values)
    outputs["SystemData.sav"] = (system_bytes, codec.CLASS_SYSTEM_SAVEGAME,
                                 system_data_version, system_values)

    if settings_legacy_v2 is not None:
        bcs_settings, engine_ini, ini_bytes = build_bcs_settings_and_ini(
            settings_legacy_v2, rep, window_title)
        verify_ini_output(ini_bytes, bcs_settings, engine_ini, window_title)
        outputs["GameUserSettings.ini"] = (ini_bytes, "INI", 0, {})
    else:
        rep.row("settings", "(config/settings.sav absent)", "GameUserSettings.ini",
                "missing_source", "legacy settings.sav absent; INI not emitted")
        if window_title is not None:
            rep.loss("window_title_not_written", "system", "system.lastWindowTitle",
                     "settings.sav absent so GameUserSettings.ini is not emitted; "
                     f"LastWindowTitle {window_title!r} dropped", raw=window_title)

    # --- output conflict check before writing anything ----------------------
    existing = [name for name in outputs if (out / name).exists()]
    if existing and not overwrite:
        raise MigrationError(
            "OUTPUT_EXISTS",
            "output file(s) already exist (use --overwrite to replace): " + ", ".join(existing),
        )
    out.mkdir(parents=True, exist_ok=True)

    # Write atomically: temp files first, then rename into place.
    tmp_paths: list[tuple[Path, Path]] = []
    try:
        for name, (data, _cls, _ver, _vals) in outputs.items():
            fd, tmp_name = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=str(out))
            tmp_path = Path(tmp_name)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            tmp_paths.append((tmp_path, out / name))
        for tmp_path, final_path in tmp_paths:
            os.replace(tmp_path, final_path)
    finally:
        for tmp_path, _final in tmp_paths:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    for name, (data, cls, ver, _vals) in outputs.items():
        rep.outputs[name] = {
            "size": len(data),
            "sha256": _sha256_bytes(data),
            "class": cls,
            "save_data_version": ver if cls != "INI" else None,
        }
    return rep


def _ensure_inside_root(root: Path, base: Path) -> None:
    try:
        root_resolved = root.resolve()
        base.resolve().relative_to(root_resolved)
    except ValueError as exc:
        raise MigrationError("BAD_LEGACY_LAYOUT", "legacy base escapes --root") from exc


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _write_report(path: Path | None, report: Report) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report.as_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Migrate legacy PS4 DGRS saves (wave 1-4 port) to original "
                    "BCS GVAS/INI saves (GameData.sav, ChallengeData.sav, "
                    "SystemData.sav, GameUserSettings.ini).")
    p.add_argument("--root", required=True, type=Path,
                   help="legacy save root (the directory containing save/ and config/; "
                        "also auto-detects the nested <root>/save/save + <root>/save/config layout)")
    p.add_argument("--out", type=Path, default=None,
                   help="output BCS root directory (default: --root)")
    p.add_argument("--report", type=Path, default=None,
                   help="write deterministic JSON migration report to this path")
    p.add_argument("--game-data-version", type=int, default=DEFAULT_GAME_DATA_VERSION,
                   help=f"SaveDataVersion for GameData/ChallengeData.sav "
                        f"(default {DEFAULT_GAME_DATA_VERSION}, matching the live original writer; "
                        "use 3 only for the pre-fix host codec cap)")
    p.add_argument("--system-data-version", type=int, default=DEFAULT_SYSTEM_DATA_VERSION,
                   help=f"SaveDataVersion for SystemData.sav (default {DEFAULT_SYSTEM_DATA_VERSION})")
    p.add_argument("--challenge-mode", choices=("separate", "merged"), default="separate",
                   help="separate: write ChallengeData.sav with the 4 challenge fields "
                        "(default, matches PS4 BCS slot layout); merged: fold them into GameData.sav")
    p.add_argument("--overwrite", action="store_true",
                   help="replace existing output BCS files (never touches legacy source files)")
    p.add_argument("--quiet", action="store_true", help="suppress stdout summary")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    out = args.out if args.out is not None else args.root
    options = {
        "game_data_version": args.game_data_version,
        "system_data_version": args.system_data_version,
        "challenge_mode": args.challenge_mode,
    }
    report = Report(options)
    exit_code = 0
    try:
        migrate(args.root, out, challenge_mode=args.challenge_mode,
                game_data_version=args.game_data_version,
                system_data_version=args.system_data_version,
                overwrite=args.overwrite, report=report)
    except MigrationError as exc:
        report.status = "error"
        report.error = exc.as_dict()
        exit_code = 3 if exc.code == "OUTPUT_EXISTS" else 2
    except Exception as exc:  # pragma: no cover - defensive
        report.status = "error"
        report.error = {"code": "INTERNAL_ERROR", "detail": f"{type(exc).__name__}: {exc}"}
        exit_code = 4
    try:
        _write_report(args.report, report)
    except OSError as exc:
        if not args.quiet:
            print(f"failed to write report: {exc}", file=sys.stderr)
        return 4 if exit_code == 0 else exit_code
    if not args.quiet:
        if report.status == "ok":
            print(f"migrated {args.root} -> {out}")
            for name, meta in report.outputs.items():
                print(f"  {name}: {meta['size']} bytes sha256={meta['sha256']}")
            print(f"  mappings={len(report.rows)} losses={len(report.losses)} "
                  f"warnings={len(report.warnings)}")
        else:
            err = report.error or {}
            print(f"MIGRATION FAILED {err.get('code')}: {err.get('detail')}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
