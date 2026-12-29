#!/usr/bin/env python3
"""Deterministic localization/text/font inventory for Drunken Goddess Reflux.

Reads the original UE5 shipping build from C:\\dgps4-cache\\original (never the
iOS port), extracts the 17 /Game/Bacchus/Text DataAssets, scans literal key /
font references in every /Game/Bacchus/ package, inventories Engine/plugin
locres/locmeta resources and config settings, invokes the CUE4Parse font probe
in tools/text/font_probe, and writes a compact derived JSON map:

    analysis/text/localization_map.json

The JSON contains identifiers, counts, hashes, paths and at most three short
English text samples per table. It never stores full localized text dumps,
font binaries, .usmap mappings or Oodle binaries.

Reproduce (PowerShell, from repo root):

    python tools\\text\\localization_inventory.py ^
        --original-root C:\\dgps4-cache\\original ^
        --oodle-dll C:\\dgps4-cache\\third_party\\oodle\\bin\\oodle-data-shared.dll ^
        --out analysis\\text\\localization_map.json

The script imports the repository's existing read-only IoStore/PAK helpers in
tools/ue5/event_scripts_inventory.py and tools/ue5/decompress_probe.py. Those
files are not modified.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


SCHEMA = "dgps4.localization_map/1"
SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
UE5_TOOLS_DIR = REPO_ROOT / "tools" / "ue5"
if str(UE5_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(UE5_TOOLS_DIR))
import event_scripts_inventory as esi  # noqa: E402
import decompress_probe as dp  # noqa: E402

DEFAULT_ORIGINAL_ROOT = Path(r"C:\dgps4-cache\original")
DEFAULT_GAME_DIR_NAME = "PUKEY_GODDESS_SHOT_TRICK"
DEFAULT_OODLE_DLL = Path(r"C:\dgps4-cache\third_party\oodle\bin\oodle-data-shared.dll")
DEFAULT_OUT = REPO_ROOT / "analysis" / "text" / "localization_map.json"
DEFAULT_FONT_PROBE_PROJECT = REPO_ROOT / "tools" / "text" / "font_probe"

LOCRES_MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
LOCMETA_MAGIC = bytes.fromhex("4fee4ca1684855836c4c46bd70da507c")
LOCRES_VERSION_NAMES = {
    0: "Legacy",
    1: "Compact",
    2: "Optimized_CRC32",
    3: "Optimized_CityHash64_UTF16",
}
LOCMETA_VERSION_NAMES = {
    0: "Initial",
    1: "AddedCompiledCultures",
    2: "AddedIsUGC",
}
TOKEN_RE = re.compile(rb"[A-Za-z0-9_-]{4,}")

TABLE_DESCRIPTIONS = {
    "BarTalk": "Bar drink-talk dialogue lines grouped by phase/character (voice assets share the key names).",
    "Bar_Femme": "Femme bar-talk lines for battle results and bar interactions (START / NEXTBATTLE groups).",
    "Bar_Souls": "Soul entries in the bar/soul list: three numbered strings per soul (name, description/lore, quote).",
    "Battle": "Battle barks and labels for bottle selection, tricks, cheers, drink timing, win/draw outcomes.",
    "DEMO": "Demo end-card strings (headline, explanation, yes/no choice labels, serif line).",
    "Drink": "Drink names (12 menu drinks, SYS_02BOT_*).",
    "EndingCall": "Ending names and ending voice lines plus ending heading labels.",
    "Event": "Event story dialogue/choice lines grouped per event id (EVE_<event-id>_*).",
    "FamRule": "Family rule names and descriptions (SYS_01RUL_*).",
    "Help": "Help/tutorial topics: 7 topics with TITLE and TEXT (HELP_000..060).",
    "Item": "Key item names/descriptions (SYS_00KEY_*) and memo titles/body text (SYS_MEMO_*).",
    "Past": "Past/painting recollection lines grouped PAST_000 / PAST_010 / PAST_020.",
    "SoulsSkill": "Soul skill names (_NAME) and effect text (_TEXT) for the same soul ids used by Bar_Souls.",
    "System": "System/title strings: startup, new game, continue, settings, exit, pose, copyright, window title, version, epilogue.",
    "Trick": "Trick/skill names, descriptions, level labels and previews (SYS_00TRK_*).",
    "Trophy": "35 trophy/achievement names and descriptions (TROPHY_01..35 NAME/TEXT); IDs align with DefaultGame.ini Achievements.",
    "UI": "UI labels and prompts: buttons/menus, settings, language names, bar interaction prompts, dialogue titles, difficulty, autosave and battle prompt.",
}

# Human hints for namespaces whose top referencers are absent or not obvious.
CURATED_NAMESPACE_HINTS = {
    ("UI", "SYS_05BTN_LNG"): "Language selection labels (15 native language names); table-only statically, bound via SupportedLanguages config.",
    ("UI", "SYS_05BTN_SET"): "Settings screen labels.",
    ("UI", "SYS_05BTN_TTL"): "Title screen / boot labels.",
    ("UI", "SYS_05BTN_MNU"): "In-game menu labels.",
    ("UI", "SYS_05BTN_ING"): "Main-game HUD prompts and labels.",
    ("UI", "SYS_05BTN_CHO"): "Choice prompts/dialogue choices.",
    ("UI", "SYS_05BTN_END"): "Ending flow labels.",
    ("UI", "SYS_05BTN_TURN"): "Turn/round HUD labels.",
    ("UI", "SYS_05BTN_BOARD"): "Board HUD labels.",
    ("UI", "SYS_05BTN_DRK"): "Drink/soul HUD labels.",
    ("UI", "SYS_05BTN_INT"): "Interaction HUD labels.",
    ("UI", "SYS_05BTN_MOV"): "Movement prompt label.",
    ("UI", "SYS_05BTN_EVT"): "Event prompt label.",
    ("UI", "SYS_BAR"): "Bar interaction prompts and search labels.",
    ("UI", "SYS_DIALOGUE"): "Feature dialogue titles/choices (Femme art, 99 in Hell).",
    ("UI", "SYS_SELECT"): "Difficulty selection screen.",
    ("UI", "SYS_CONTINUE"): "Event continue/skip prompt.",
    ("UI", "SYS_ATTENTION"): "Boot attention/warning prompt.",
    ("UI", "SYS_AUTOSAVE"): "Autosave toast.",
    ("UI", "SYS_BATTLE"): "Battle glass-selection guide.",
    ("Trophy", "TROPHY"): "Steam/achievement names and descriptions; DefaultGame.ini Achievements reference TROPHY_01..35.",
    ("Help", "HELP"): "Help/tutorial topics; table-only statically.",
    ("DEMO", "DEMO_LAST"): "Demo end card shown after the demo story; table-only statically (DemoTextKeys includes all rows).",
    ("System", "SYS_WINDOW_TITLE"): "OS window title strings.",
    ("System", "SYS_COPYRIGHT"): "Title-screen copyright line.",
    ("System", "SYS_VERSION"): "Title-screen version label.",
    ("System", "SYS_STARTUP"): "Startup sequence messages.",
    ("System", "EPILOGUE"): "Epilogue text used by ending/challenge event scripts.",
    ("Bar_Souls", "SOULS_UNIQUE"): "Unique soul entries (3 strings per soul) shown in bar/soul screens; referenced by DA_Soul assets.",
    ("Bar_Souls", "SOULS_COMMON"): "Common soul entries (3 strings per soul) shown in bar/soul screens; referenced by DA_Soul assets.",
    ("Bar_Souls", "SOULS_SPECIAL"): "Special soul entries (3 strings per soul) shown in bar/soul screens; referenced by DA_Soul assets.",
    ("SoulsSkill", "SOULS_UNIQUE"): "Unique soul skill name/effect text; referenced by DA_Soul assets.",
    ("SoulsSkill", "SOULS_COMMON"): "Common soul skill name/effect text; referenced by DA_Soul assets.",
    ("SoulsSkill", "SOULS_SPECIAL"): "Special soul skill name/effect text; referenced by DA_Soul assets.",
    ("Item", "SYS_00KEY"): "Key item names and descriptions.",
    ("Item", "SYS_MEMO"): "Memo/document titles and body text.",
    ("Trick", "SYS_00TRK"): "Trick/skill names, descriptions, levels and previews; referenced by skill item DataAssets.",
    ("FamRule", "SYS_01RUL"): "Family rule names and descriptions; referenced by FamSkillItem DataAssets.",
    ("Drink", "SYS_02BOT"): "Drink names referenced by DA_Drink DataAssets.",
    ("Past", "PAST_000"): "Painting recollection lines (FamRoom) used by CS_Search_Painting_FamRoom.",
    ("Past", "PAST_010"): "Painting recollection lines (Toilet) used by CS_Search_Painting_Toilet.",
    ("Past", "PAST_020"): "Painting recollection lines (Bar) used by CS_Search_Painting_Bar and CS_EVENT_END07_00.",
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sorted_counts(counter: Dict[str, int]) -> Dict[str, int]:
    return {k: counter[k] for k in sorted(counter)}


# ---------------------------------------------------------------------------
# LocRes / LocMeta parsing (CUE4Parse-compatible, read-only; values not kept
# beyond validation / empty-string counting).
# ---------------------------------------------------------------------------

def _read_fstring(buf: bytes, pos: int) -> Tuple[str, int]:
    if pos < 0 or pos + 4 > len(buf):
        raise ValueError("FString length out of bounds at 0x%x" % pos)
    n = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    if n == 0:
        return "", pos
    if n > 0:
        end = pos + n
        if end > len(buf):
            raise ValueError("FString data out of bounds at 0x%x" % pos)
        raw = buf[pos:end]
        pos = end
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        return raw.decode("utf-8", "replace"), pos
    units = -n
    nbytes = units * 2
    end = pos + nbytes
    if end > len(buf):
        raise ValueError("FString UTF-16 data out of bounds at 0x%x" % pos)
    raw = buf[pos:end]
    pos = end
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    return raw.decode("utf-16-le", "replace"), pos


def parse_locres(data: bytes) -> Dict[str, Any]:
    """Parse one .locres and return summary counts plus structural checks.

    Layout follows CUE4Parse FTextLocalizationResource:
      magic; uint8 version; >=v1 int64 string_lut_offset;
      string LUT at that offset: int32 count + FString (+ int32 refcount >=v2);
      back at offset 25: >=v2 uint32 entries_count, uint32 namespace_count;
      per namespace: >=v2 uint32 hash + FString name + uint32 key_count;
      per key: >=v2 uint32 hash + FString key + uint32 source_hash + value
      (>=v1: int32 string index; v0: inline FString).
    """
    issues: List[str] = []
    if len(data) < 17:
        raise ValueError("locres too short (%d bytes)" % len(data))
    if data[:16] == LOCRES_MAGIC:
        version = data[16]
        pos = 17
    else:
        version = 0
        pos = 0
    if version not in LOCRES_VERSION_NAMES:
        raise ValueError("unsupported locres version %d" % version)

    strings: List[str] = []
    string_lut_count: Optional[int] = None
    str_offset: Optional[int] = None
    string_lut_end: Optional[int] = None
    if version >= 1:
        str_offset = struct.unpack_from("<q", data, pos)[0]
        pos += 8
        if str_offset != -1:
            if str_offset < 0 or str_offset > len(data) - 4:
                raise ValueError("bad string LUT offset %d" % str_offset)
            p = str_offset
            count = struct.unpack_from("<i", data, p)[0]
            p += 4
            if count < 0 or count > 5_000_000:
                raise ValueError("bad string LUT count %d" % count)
            for _ in range(count):
                s, p = _read_fstring(data, p)
                if version >= 2:
                    if p + 4 > len(data):
                        raise ValueError("truncated string LUT refcount")
                    p += 4
                strings.append(s)
            string_lut_count = count
            string_lut_end = p

    entries_count_field: Optional[int] = None
    if version >= 2:
        entries_count_field = struct.unpack_from("<I", data, pos)[0]
        pos += 4
    ns_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4

    namespace_count = 0
    entry_count = 0
    empty_values = 0
    for _ in range(ns_count):
        if version >= 2:
            pos += 4  # namespace hash
        ns_name, pos = _read_fstring(data, pos)
        if pos + 4 > len(data):
            raise ValueError("truncated key count for namespace %r" % ns_name)
        key_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        namespace_count += 1
        for _ in range(key_count):
            if version >= 2:
                pos += 4  # key hash
            key_name, pos = _read_fstring(data, pos)
            if pos + 4 > len(data):
                raise ValueError("truncated source hash for %r:%r" % (ns_name, key_name))
            pos += 4  # source string hash
            if version >= 1:
                if pos + 4 > len(data):
                    raise ValueError("truncated string index for %r:%r" % (ns_name, key_name))
                idx = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                if not (0 <= idx < len(strings)):
                    issues.append("invalid string index %d for %r:%r" % (idx, ns_name, key_name))
                    value = ""
                else:
                    value = strings[idx]
            else:
                value, pos = _read_fstring(data, pos)
            entry_count += 1
            if value == "":
                empty_values += 1

    if version >= 2 and entries_count_field != entry_count:
        issues.append("entries_count_field %r != parsed %d" % (entries_count_field, entry_count))
    if version >= 1 and str_offset != -1:
        if pos != str_offset:
            issues.append("namespace section ends at %d, expected string LUT offset %d" % (pos, str_offset))
        if string_lut_end != len(data):
            issues.append("string LUT ends at %r, file size %d" % (string_lut_end, len(data)))
    elif pos != len(data):
        issues.append("parsed %d bytes, file size %d" % (pos, len(data)))

    return {
        "version": version,
        "version_name": LOCRES_VERSION_NAMES[version],
        "str_offset": str_offset,
        "string_lut_count": string_lut_count if string_lut_count is not None else 0,
        "string_lut_end": string_lut_end,
        "entries_count_field": entries_count_field,
        "namespace_count": namespace_count,
        "entry_count": entry_count,
        "empty_value_count": empty_values,
        "namespace_end_offset": pos,
        "file_size": len(data),
        "issues": issues,
        "valid": len(issues) == 0,
    }


def parse_locmeta(data: bytes) -> Dict[str, Any]:
    issues: List[str] = []
    if len(data) < 17:
        raise ValueError("locmeta too short (%d bytes)" % len(data))
    if data[:16] == LOCMETA_MAGIC:
        version = data[16]
        pos = 17
    else:
        version = 0
        pos = 0
    if version not in LOCMETA_VERSION_NAMES:
        raise ValueError("unsupported locmeta version %d" % version)
    native_culture, pos = _read_fstring(data, pos)
    native_locres, pos = _read_fstring(data, pos)
    compiled: Optional[List[str]] = None
    if version >= 1:
        count = struct.unpack_from("<i", data, pos)[0]
        pos += 4
        if count < 0 or count > 100_000:
            raise ValueError("bad compiled culture count %d" % count)
        compiled = []
        for _ in range(count):
            s, pos = _read_fstring(data, pos)
            compiled.append(s)
    is_ugc: Optional[bool] = None
    if version >= 2:
        is_ugc = bool(data[pos])
        pos += 1
    trailing = data[pos:]
    if len(trailing) > 0 and any(trailing):
        issues.append("non-zero trailing bytes after locmeta: %s" % trailing.hex())
    return {
        "version": version,
        "version_name": LOCMETA_VERSION_NAMES[version],
        "native_culture": native_culture,
        "native_locres": native_locres,
        "compiled_cultures": compiled if compiled is not None else [],
        "compiled_cultures_present": compiled is not None,
        "is_ugc": is_ugc,
        "parsed_bytes": pos,
        "trailing_zero_padding_bytes": len(trailing),
        "trailing_bytes_hex": trailing.hex(),
        "file_size": len(data),
        "issues": issues,
        "valid": len(issues) == 0,
    }


# ---------------------------------------------------------------------------
# Localization tables / namespaces / language catalog
# ---------------------------------------------------------------------------

def table_name_from_asset(asset_path: str) -> str:
    base = asset_path.rsplit("/", 1)[-1]
    prefix = "DA_LocalizeTextData_"
    if base.startswith(prefix):
        return base[len(prefix):]
    return base


def namespace_for_key(table: str, key: str) -> str:
    toks = key.split("_")
    if table == "BarTalk":
        return "BAR_TALK"
    if table == "Bar_Femme":
        if key.startswith("BAR_F_START"):
            return "BAR_F_START"
        if key.startswith("BAR_F_NEXTBATTLE"):
            return "BAR_F_NEXTBATTLE"
        return "_".join(toks[:3])
    if table in ("Bar_Souls", "SoulsSkill"):
        return "_".join(toks[:2])
    if table == "Battle":
        return "_".join(toks[:2])
    if table == "DEMO":
        return "DEMO_LAST"
    if table == "Drink":
        return "SYS_02BOT"
    if table == "EndingCall":
        return "END_HEADING" if key.startswith("END_HEADING") else "_".join(toks[:2])
    if table == "Event":
        return "_".join(toks[:2])
    if table == "FamRule":
        return "SYS_01RUL"
    if table == "Help":
        return "HELP"
    if table == "Item":
        return "_".join(toks[:2])
    if table == "Past":
        return "_".join(toks[:2])
    if table == "Trick":
        return "SYS_00TRK"
    if table == "Trophy":
        return "TROPHY"
    if table == "System":
        if key.startswith("SYS_WINDOW_TITLE"):
            return "SYS_WINDOW_TITLE"
        if key.startswith("EPILOGUE"):
            return "EPILOGUE"
        return "_".join(toks[:2])
    if table == "UI":
        if key.startswith("SYS_05BTN_"):
            return "_".join(toks[:3])
        return "_".join(toks[:2])
    raise ValueError("no namespace rule for table %r key %r" % (table, key))


def categorize_asset(asset_path: str) -> str:
    if asset_path.startswith("/Game/Bacchus/EventScript/"):
        return "EventScript"
    if asset_path.startswith("/Game/Bacchus/Audio/Voice/"):
        return "Audio/Voice"
    if asset_path.startswith("/Game/Bacchus/Audio/"):
        return "Audio/SE"
    if asset_path.startswith("/Game/Bacchus/Art/UI/"):
        return "Art/UI"
    if asset_path.startswith("/Game/Bacchus/Maps/"):
        return "Maps"
    if asset_path.startswith("/Game/Bacchus/Gameplay/MainGame/"):
        return "Gameplay/MainGame"
    if asset_path.startswith("/Game/Bacchus/Gameplay/Search/"):
        return "Gameplay/Search"
    if asset_path.startswith("/Game/Bacchus/Gameplay/"):
        return "Gameplay/Other"
    return "Other"


def screen_descriptor(asset_path: str) -> str:
    base = asset_path.rsplit("/", 1)[-1]
    if "/Art/UI/" in asset_path:
        return "UI widget %s" % base
    if "/EventScript/Title/" in asset_path:
        return "Title-screen script %s" % base
    if "/EventScript/Battle/" in asset_path:
        return "Battle script %s" % base
    if "/EventScript/Search/" in asset_path:
        return "Search/interaction script %s" % base
    if "/EventScript/Trick/" in asset_path:
        return "Trick script %s" % base
    if "/EventScript/Event/" in asset_path:
        return "Event script %s" % base
    if "/EventScript/Menu/" in asset_path:
        return "Menu script %s" % base
    if "/EventScript/FamAnim/" in asset_path:
        return "Family animation script %s" % base
    if "/Maps/" in asset_path:
        return "Map actor/level %s" % base
    if "/Gameplay/MainGame/Soul/" in asset_path:
        return "Soul DataAsset %s" % base
    if "/Gameplay/MainGame/" in asset_path:
        return "MainGame DataAsset %s" % base
    if "/Gameplay/Search/" in asset_path:
        return "Search gameplay asset %s" % base
    return base


def choose_samples(table: str, entries: Sequence[Tuple[str, List[str]]], langs: Sequence[str]) -> List[Dict[str, str]]:
    """Pick at most 3 short single-line English samples, one per namespace first."""
    if "en" not in langs:
        return []
    ei = langs.index("en")
    by_ns: Dict[str, List[Tuple[str, str]]] = {}
    for key, vals in entries:
        if ei >= len(vals):
            continue
        v = vals[ei]
        if not v or "\n" in v or "\r" in v or "\t" in v:
            continue
        if len(v) < 3 or len(v) > 48:
            continue
        v2 = v.strip()
        if len(v2) < 3 or len(v2) > 48:
            continue
        ns = namespace_for_key(table, key)
        by_ns.setdefault(ns, []).append((key, v2))
    for ns in by_ns:
        by_ns[ns].sort()
    chosen: List[Tuple[str, str]] = []
    ns_order = sorted(by_ns)
    idx = 0
    while len(chosen) < 3:
        added = False
        for ns in ns_order:
            rows = by_ns[ns]
            if idx < len(rows):
                chosen.append(rows[idx])
                added = True
                if len(chosen) >= 3:
                    break
        if not added:
            break
        idx += 1
    chosen.sort()
    return [{"key": k, "en": v} for k, v in chosen]


def canonical_lang(code: str) -> str:
    return code.strip().lower()


def extract_tables(container: Any) -> List[Dict[str, Any]]:
    entries = []
    for ep, ud in container.entries:
        norm = esi.normalize_container_entry(ep)
        if not norm:
            continue
        asset_path, container_path, ext = norm
        if not asset_path.startswith("/Game/Bacchus/Text/"):
            continue
        if ext != ".uasset":
            continue
        entries.append((asset_path, container_path, ud))
    entries.sort()
    tables: List[Dict[str, Any]] = []
    for asset_path, container_path, ud in entries:
        table = table_name_from_asset(asset_path)
        data = container.read_entry(ud)
        pkg = esi.parse_package(data)
        exports = pkg["exports"]
        roots = [e for e in exports if e.get("outer") == esi.NULL_INDEX]
        if not roots:
            roots = exports[:1]
        payload = None
        root_export = None
        for e in roots:
            so = e["so"]
            ss = e["ss"]
            cand = data[pkg["header_size"] + so:pkg["header_size"] + so + ss]
            if cand[:2] == b"\x01\x05":
                payload = cand
                root_export = e
                break
        if payload is None:
            raise ValueError("%s: no localization payload export found" % asset_path)
        loc = esi.parse_localization_payload(payload)
        langs = loc["languages"]
        raw_entries = loc["entries"]
        # Basic structural validation.
        if len(set(k for k, _ in raw_entries)) != len(raw_entries):
            raise ValueError("%s: duplicate keys inside table" % table)
        for key, vals in raw_entries:
            if len(vals) != len(langs):
                raise ValueError("%s:%s has %d values for %d languages" % (table, key, len(vals), len(langs)))
        entries_sorted = sorted(raw_entries, key=lambda kv: kv[0])
        keys = [k for k, _ in entries_sorted]
        ns_counts: collections.Counter = collections.Counter()
        for k in keys:
            ns_counts[namespace_for_key(table, k)] += 1
        samples = choose_samples(table, entries_sorted, langs)
        total_chars = sum(len(v) for _, vals in entries_sorted for v in vals)
        non_empty = sum(1 for _, vals in entries_sorted for v in vals if v != "")
        empty_count = sum(1 for _, vals in entries_sorted for v in vals if v == "")
        trailing_bytes = bytes.fromhex(loc["trailing_bytes_hex"])
        trailing_zero = len(trailing_bytes) if trailing_bytes and not any(trailing_bytes) else 0
        tables.append({
            "table": table,
            "asset_path": asset_path,
            "source_file": container_path,
            "asset_size": len(data),
            "asset_sha256": sha256_hex(data),
            "root_export": {
                "index": root_export["i"],
                "name": root_export["name"],
                "serial_offset": root_export["so"],
                "serial_size": root_export["ss"],
            },
            "header_tag": loc["header_tag"],
            "entry_tag_counts": sorted_counts(loc["entry_tag_counts"]),
            "payload_size": loc["payload_size"],
            "parsed_bytes": loc["parsed_bytes"],
            "trailing_bytes_hex": loc["trailing_bytes_hex"],
            "trailing_zero_padding_bytes": trailing_zero,
            "languages": langs,
            "language_count": len(langs),
            "key_count": len(keys),
            "value_count": sum(len(v) for _, v in entries_sorted),
            "non_empty_value_count": non_empty,
            "empty_value_count": empty_count,
            "total_value_chars": total_chars,
            "namespace_count": len(ns_counts),
            "namespaces": sorted(ns_counts),
            "namespace_key_counts": sorted_counts(ns_counts),
            "keys": keys,
            "samples": samples,
            "description": TABLE_DESCRIPTIONS.get(table, ""),
            "_raw_entries": entries_sorted,
        })
    tables.sort(key=lambda t: t["table"])
    return tables


# ---------------------------------------------------------------------------
# PAK access: configs, locres/locmeta, font file headers
# ---------------------------------------------------------------------------

def pak_extract_required(pak: Any, path: str) -> Tuple[bytes, Dict[str, Any]]:
    entry = pak.find_entry_by_path(path)
    res = pak.extract_entry(entry, verify_hash=True)
    if res.get("hash_ok") is not True:
        raise RuntimeError("PAK stored SHA-1 mismatch for %s" % path)
    return res["data"], {
        "path": entry.normalized_path,
        "method": entry.method,
        "compressed_size": entry.compressed_size,
        "uncompressed_size": entry.uncompressed_size,
        "stored_sha1": res["stored_sha1"],
        "header_hash": res["header_hash"],
        "hash_ok": True,
        "sha256": res["sha256"],
    }


def parse_localization_resources(pak: Any) -> Dict[str, Any]:
    entries = sorted(
        [e for e in pak.entries if e.normalized_path.endswith((".locres", ".locmeta"))],
        key=lambda e: e.normalized_path,
    )
    locres_records: List[Dict[str, Any]] = []
    locmeta_records: List[Dict[str, Any]] = []
    for entry in entries:
        res = pak.extract_entry(entry, verify_hash=True)
        if res.get("hash_ok") is not True:
            raise RuntimeError("loc file stored SHA-1 mismatch: %s" % entry.normalized_path)
        data = res["data"]
        path = entry.normalized_path
        kind = "locres" if path.endswith(".locres") else "locmeta"
        if kind == "locres":
            m = re.search(r"/Localization/([^/]+)/([^/]+)/([^/]+)\.locres$", path)
            if not m:
                raise ValueError("unexpected locres path layout: %s" % path)
            resource, culture, fname = m.group(1), m.group(2), m.group(3)
            if fname != resource:
                raise ValueError("locres filename %r != resource %r in %s" % (fname, resource, path))
        else:
            m = re.search(r"/Localization/([^/]+)/([^/]+)\.locmeta$", path)
            if not m:
                raise ValueError("unexpected locmeta path layout: %s" % path)
            resource, fname = m.group(1), m.group(2)
            culture = None
            if fname != resource:
                raise ValueError("locmeta filename %r != resource %r in %s" % (fname, resource, path))
        container = "Engine" if path.startswith("Engine/Content/Localization/") else "Plugin"
        plugin = None
        if container == "Plugin":
            pm = re.search(r"^Engine/Plugins/(.+?)/Content/Localization/", path)
            plugin = pm.group(1) if pm else None
        base = {
            "path": path,
            "resource": resource,
            "container": container,
            "plugin": plugin,
            "file_size": len(data),
            "sha256": sha256_hex(data),
            "compressed_size": entry.compressed_size,
            "compression_method": entry.method,
            "stored_sha1": res["stored_sha1"],
            "stored_sha1_ok": True,
        }
        if kind == "locres":
            parsed = parse_locres(data)
            rec = dict(base)
            rec["culture"] = culture
            rec.update(parsed)
            locres_records.append(rec)
        else:
            parsed = parse_locmeta(data)
            rec = dict(base)
            rec.update(parsed)
            locmeta_records.append(rec)

    by_resource: Dict[str, Dict[str, Any]] = {}
    for meta in locmeta_records:
        key = meta["resource"]
        by_resource.setdefault(key, {"container": meta["container"], "plugin": meta["plugin"], "locmeta": meta, "locres": {}})
        by_resource[key]["locmeta"] = meta
    for lr in locres_records:
        key = lr["resource"]
        slot = by_resource.setdefault(key, {"container": lr["container"], "plugin": lr["plugin"], "locmeta": None, "locres": {}})
        slot["locres"][lr["culture"]] = lr

    resource_summaries: List[Dict[str, Any]] = []
    for resource in sorted(by_resource):
        slot = by_resource[resource]
        locres_by_culture = slot["locres"]
        metas = slot["locmeta"]
        summary = {
            "resource": resource,
            "container": slot["container"],
            "plugin": slot["plugin"],
            "locres_count": len(locres_by_culture),
            "locres_cultures": sorted(locres_by_culture),
            "entry_counts_by_culture": {c: locres_by_culture[c]["entry_count"] for c in sorted(locres_by_culture)},
            "namespace_counts_by_culture": {c: locres_by_culture[c]["namespace_count"] for c in sorted(locres_by_culture)},
            "string_lut_counts_by_culture": {c: locres_by_culture[c]["string_lut_count"] for c in sorted(locres_by_culture)},
            "versions": sorted(set(locres_by_culture[c]["version"] for c in locres_by_culture)),
            "version_names": sorted(set(locres_by_culture[c]["version_name"] for c in locres_by_culture)),
            "all_valid": all(locres_by_culture[c]["valid"] for c in locres_by_culture),
            "locmeta": None,
        }
        if metas:
            summary["locmeta"] = {
                "path": metas["path"],
                "version": metas["version"],
                "version_name": metas["version_name"],
                "native_culture": metas["native_culture"],
                "native_locres": metas["native_locres"],
                "compiled_cultures": metas["compiled_cultures"],
                "compiled_cultures_present": metas["compiled_cultures_present"],
                "is_ugc": metas["is_ugc"],
                "file_size": metas["file_size"],
                "parsed_bytes": metas["parsed_bytes"],
                "trailing_zero_padding_bytes": metas["trailing_zero_padding_bytes"],
                "valid": metas["valid"],
                "sha256": metas["sha256"],
            }
        resource_summaries.append(summary)

    resources_by_name = {r["resource"]: r for r in resource_summaries}
    engine_summary = resources_by_name.get("Engine")
    plugin_summaries = [r for r in resource_summaries if r["resource"] != "Engine"]

    # Coverage notes / comparisons.
    notes: List[str] = []
    if engine_summary and engine_summary["locmeta"]:
        compiled = set(engine_summary["locmeta"]["compiled_cultures"])
        present = set(engine_summary["locres_cultures"])
        missing_files = sorted(compiled - present)
        extra_files = sorted(present - compiled)
        if missing_files:
            notes.append("Engine.locmeta compiled cultures without Engine .locres file: %s" % ", ".join(missing_files))
        if extra_files:
            notes.append("Engine .locres files not listed in Engine.locmeta compiled cultures: %s" % ", ".join(extra_files))
    for ps in plugin_summaries:
        if ps["locmeta"] is None:
            notes.append("%s has .locres files but no .locmeta in the PAK." % ps["resource"])
        elif not ps["locmeta"]["compiled_cultures_present"]:
            notes.append("%s.locmeta v%d has no compiled culture list; %d culture .locres files are present."
                         % (ps["resource"], ps["locmeta"]["version"], ps["locres_count"]))
    return {
        "magic": {"locres": LOCRES_MAGIC.hex(), "locmeta": LOCMETA_MAGIC.hex()},
        "version_names": {
            "locres": {str(k): v for k, v in sorted(LOCRES_VERSION_NAMES.items())},
            "locmeta": {str(k): v for k, v in sorted(LOCMETA_VERSION_NAMES.items())},
        },
        "counts": {
            "locres_files": len(locres_records),
            "locmeta_files": len(locmeta_records),
            "engine_locres_files": sum(1 for r in locres_records if r["container"] == "Engine"),
            "plugin_locres_files": sum(1 for r in locres_records if r["container"] == "Plugin"),
        },
        "resources": resource_summaries,
        "locres_files": locres_records,
        "locmeta_files": locmeta_records,
        "coverage_notes": notes,
    }


def extract_font_pak_files(pak: Any) -> List[Dict[str, Any]]:
    exts = (".ufont", ".ttf", ".otf", ".tps")
    entries = sorted(
        [e for e in pak.entries if e.normalized_path.lower().endswith(exts)],
        key=lambda e: e.normalized_path,
    )
    out: List[Dict[str, Any]] = []
    with open(pak.pak_path, "rb") as fh:
        for entry in entries:
            hdr = pak._read_entry_header_fh(fh, entry)
            issues = pak._header_issues(entry, hdr)
            path = entry.normalized_path
            if path.startswith("Engine/"):
                group = "Engine"
            elif path.startswith("PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/"):
                group = "UINavigation"
            elif path.startswith("PUKEY_GODDESS_SHOT_TRICK/"):
                group = "Bacchus"
            else:
                group = "Other"
            out.append({
                "path": path,
                "group": group,
                "extension": Path(path).suffix.lower(),
                "compression_method": entry.method,
                "compressed_size": entry.compressed_size,
                "uncompressed_size": entry.uncompressed_size,
                "stored_sha1": hdr["hash_hex"],
                "header_consistent": len(issues) == 0,
                "header_issues": issues,
            })
    return out


def _ini_entries(lines: Sequence[str]) -> Iterable[Tuple[int, str, str]]:
    section = ""
    for idx, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s
        elif s and not s.startswith((";", "#")):
            yield idx, section, s


def parse_configs(pak: Any, original_root: Path, game_dir: Path) -> Dict[str, Any]:
    config_paths = [
        "PUKEY_GODDESS_SHOT_TRICK/Config/DefaultGame.ini",
        "PUKEY_GODDESS_SHOT_TRICK/Config/DefaultEngine.ini",
        "PUKEY_GODDESS_SHOT_TRICK/Config/DefaultUINavSettings.ini",
        "Engine/Config/BaseEngine.ini",
        "Engine/Config/BaseGame.ini",
    ]
    files_meta: List[Dict[str, Any]] = []
    texts: Dict[str, str] = {}
    for p in config_paths:
        data, meta = pak_extract_required(pak, p)
        # Store metadata + line count; do not embed whole config text in JSON.
        meta = dict(meta)
        meta["origin"] = "pak"
        meta["line_count"] = len(data.decode("utf-8", errors="replace").splitlines())
        files_meta.append(meta)
        texts[p] = data.decode("utf-8", errors="replace")

    dg_path = config_paths[0]
    dg_lines = texts[dg_path].splitlines()
    dg_entries = list(_ini_entries(dg_lines))

    def find_single(entries: Sequence[Tuple[int, str, str]], pattern: str) -> Optional[Tuple[int, str, str, re.Match]]:
        rx = re.compile(pattern)
        for ln, sec, s in entries:
            m = rx.match(s)
            if m:
                return ln, sec, s, m
        return None

    supported_languages_cfg: List[Dict[str, Any]] = []
    supported_languages_section = None
    rx_supported = re.compile(
        r'^\+SupportedLanguages=\(CultureName="([^"]+)",DisplayName=LOCTABLE\("([^"]+)",\s*"([^"]+)"\),SteamLanguage="([^"]+)"\)$'
    )
    for ln, sec, s in dg_entries:
        m = rx_supported.match(s)
        if m:
            if supported_languages_section is None:
                supported_languages_section = sec
            raw_steam = m.group(4)
            supported_languages_cfg.append({
                "index": len(supported_languages_cfg),
                "line": ln,
                "culture": m.group(1),
                "display_table": m.group(2),
                "display_key": m.group(3),
                "steam_language_raw": raw_steam,
                "steam_languages": [x.strip() for x in raw_steam.split(",") if x.strip()],
            })

    cultures_events: List[Dict[str, Any]] = []
    for ln, sec, s in dg_entries:
        m = re.match(r'^([+-])CulturesToStage=(.+)$', s)
        if m:
            cultures_events.append({"line": ln, "section": sec, "op": m.group(1), "value": m.group(2).strip()})
    culture_added = [e["value"] for e in cultures_events if e["op"] == "+"]
    culture_cleared = [e["value"] for e in cultures_events if e["op"] == "-"]

    def find_setting(key: str, entries: Sequence[Tuple[int, str, str]] = dg_entries) -> Optional[Dict[str, Any]]:
        for ln, sec, s in entries:
            if "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() == key:
                return {"value": v.strip(), "line": ln, "section": sec}
        return None

    def entry_list(prefix: str, entries: Sequence[Tuple[int, str, str]] = dg_entries) -> List[Dict[str, Any]]:
        out = []
        for ln, sec, s in entries:
            if "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() == prefix:
                out.append({"value": v.strip(), "line": ln, "section": sec})
        return out

    # Demo settings / text keys.
    demo_section = "[/Script/Bacchus.BCS_DeveloperSettings_Demo]"
    demo_entries = [(ln, sec, s) for ln, sec, s in dg_entries if sec == demo_section]
    demo_counts: collections.Counter = collections.Counter()
    for ln, sec, s in demo_entries:
        name = s.split("=", 1)[0].strip().lstrip("+-")
        demo_counts[name] += 1
    demo_text_keys: List[Dict[str, Any]] = []
    demo_unreachable: List[Dict[str, Any]] = []
    for ln, sec, s in demo_entries:
        m = re.match(r'^\+Demo(TextKeys|UnreachableTextKeys)=\(Table="([^"]+)",Pattern="([^"]+)"\)$', s)
        if m:
            row = {"line": ln, "table": m.group(2), "pattern": m.group(3)}
            (demo_text_keys if m.group(1) == "TextKeys" else demo_unreachable).append(row)
    demo_excluded_dirs = [e["value"] for e in entry_list("+ProductExcludedDirectories", demo_entries)]
    demo_excluded_assets = [e["value"] for e in entry_list("+ProductExcludedAssets", demo_entries)]
    demo_label = find_setting("DemoLabel", demo_entries)
    demo_appid = find_setting("DemoSteamAppId", demo_entries)

    # Font warmup entries.
    fw_section = "[/Script/Bacchus.BCS_DeveloperSettings_FontWarmup]"
    font_warmup: List[Dict[str, Any]] = []
    rx_fw = re.compile(r'^\+Entries=\(Font="([^"]+)",Typeface="([^"]+)",SampleText="([^"]*)"\)$')
    for ln, sec, s in dg_entries:
        if sec != fw_section:
            continue
        m = rx_fw.match(s)
        if m:
            font_ref = m.group(1)
            font_asset, _, font_obj = font_ref.partition(".")
            font_warmup.append({
                "line": ln,
                "font_ref": font_ref,
                "font_asset": font_asset,
                "font_object": font_obj or None,
                "typeface": m.group(2),
                "sample_text": m.group(3),
            })

    # Achievements (align with Trophy table IDs).
    achievements: List[Dict[str, Any]] = []
    rx_ach = re.compile(r'^\+Achievements=\(Id="([^"]+)"')
    for ln, sec, s in dg_entries:
        m = rx_ach.match(s)
        if m:
            achievements.append({"line": ln, "id": m.group(1)})

    always_cook = [e["value"] for e in entry_list("+DirectoriesToAlwaysCook")]
    never_cook = [e["value"] for e in entry_list("+DirectoriesToNeverCook")]
    always_cook_entries = entry_list("+DirectoriesToAlwaysCook")
    never_cook_entries = entry_list("+DirectoriesToNeverCook")

    # DefaultEngine font/UI settings.
    de_path = config_paths[1]
    de_lines = texts[de_path].splitlines()
    de_entries = list(_ini_entries(de_lines))
    selected_de_keys = [
        "FontDPIPreset", "FontDPI", "bEnableDistanceFieldFontRasterization",
        "Slate.MaxFontAtlasPagesBeforeFlush", "Slate.MaxFontNonAtlasTexturesBeforeFlush",
        "SdfFontAtlasSize", "DefaultFontName",
    ]
    de_settings: Dict[str, Any] = {}
    for key in selected_de_keys:
        hit = find_setting(key, de_entries)
        if hit:
            de_settings[key] = hit

    # BaseEngine settings (engine defaults).
    be_path = config_paths[3]
    be_lines = texts[be_path].splitlines()
    be_entries = list(_ini_entries(be_lines))
    be_settings: Dict[str, Any] = {}
    for key in selected_de_keys + ["bAllowMatureLanguage"]:
        hit = find_setting(key, be_entries)
        if hit:
            be_settings[key] = hit
    be_loc_paths = entry_list("+LocalizationPaths", be_entries)
    be_startup_fonts = [
        {"value": v.strip(), "line": ln, "section": sec}
        for ln, sec, s in be_entries
        if sec == "[Engine.StartupPackages]" and "=" in s and "/EngineFonts/" in s
        for _k, v in [s.split("=", 1)]
    ]

    # BaseGame defaults.
    bg_path = config_paths[4]
    bg_lines = texts[bg_path].splitlines()
    bg_entries = list(_ini_entries(bg_lines))
    bg_settings: Dict[str, Any] = {}
    for key in ["+LocalizationPaths", "InternationalizationPreset", "+CulturesToStage", "DefaultCulture"]:
        hit = find_setting(key, bg_entries)
        if hit:
            bg_settings[key] = hit

    # Loose Steam settings file.
    steam_rel = "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/supported_languages.txt"
    steam_path = original_root / steam_rel
    if steam_path.is_file():
        steam_bytes = steam_path.read_bytes()
        steam_codes = [ln.strip() for ln in steam_bytes.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        steam_meta = {
            "path": steam_rel,
            "origin": "loose_file",
            "size": len(steam_bytes),
            "sha256": sha256_hex(steam_bytes),
            "codes": steam_codes,
            "count": len(steam_codes),
            "listed": True,
        }
    else:
        steam_meta = {
            "path": steam_rel,
            "origin": "loose_file",
            "listed": False,
            "codes": [],
            "count": 0,
            "error": "file not found under --original-root",
        }

    return {
        "files": files_meta,
        "DefaultGame": {
            "path": dg_path,
            "internationalization_preset": find_setting("InternationalizationPreset"),
            "cultures_to_stage": {
                "events": cultures_events,
                "cleared": culture_cleared,
                "added": culture_added,
                "effective": culture_added,
                "count": len(culture_added),
            },
            "localization_target_catch_all_chunk_id": find_setting("LocalizationTargetCatchAllChunkId"),
            "cook_all": find_setting("bCookAll"),
            "cook_maps_only": find_setting("bCookMapsOnly"),
            "b_require_explicit_text_keys": find_setting("bRequireExplicitTextKeys"),
            "directories_to_always_cook": {
                "count": len(always_cook_entries),
                "entries": always_cook_entries,
                "text_entries": [e for e in always_cook_entries if "/Text" in e["value"]],
            },
            "directories_to_never_cook": {
                "count": len(never_cook_entries),
                "entries": never_cook_entries,
                "text_entries": [e for e in never_cook_entries if "/Text" in e["value"]],
            },
            "supported_languages_section": supported_languages_section,
            "supported_languages": supported_languages_cfg,
            "demo": {
                "section": demo_section,
                "label": demo_label,
                "steam_app_id": demo_appid,
                "entry_counts": sorted_counts(demo_counts),
                "excluded_directories": demo_excluded_dirs,
                "excluded_assets": demo_excluded_assets,
                "text_keys": demo_text_keys,
                "text_keys_count": len(demo_text_keys),
                "unreachable_text_keys": demo_unreachable,
                "unreachable_text_keys_count": len(demo_unreachable),
                "text_keys_by_table": sorted_counts(collections.Counter(x["table"] for x in demo_text_keys)),
                "unreachable_text_keys_by_table": sorted_counts(collections.Counter(x["table"] for x in demo_unreachable)),
            },
            "font_warmup": font_warmup,
            "achievements": {
                "count": len(achievements),
                "ids": [x["id"] for x in achievements],
                "entries": achievements,
            },
        },
        "DefaultEngine": {
            "path": de_path,
            "settings": de_settings,
        },
        "BaseEngine": {
            "path": be_path,
            "settings": be_settings,
            "localization_paths": be_loc_paths,
            "startup_font_packages": be_startup_fonts,
        },
        "BaseGame": {
            "path": bg_path,
            "settings": bg_settings,
        },
        "DefaultUINavSettings": {
            "path": config_paths[2],
            "included_in_sources": True,
        },
        "steam_settings": steam_meta,
        "consistency": {
            "cultures_to_stage_equals_supported_languages_order": (
                culture_added == [x["culture"] for x in supported_languages_cfg]
            ),
            "steam_primary_codes_match_txt_set": (
                sorted(x["steam_languages"][0] for x in supported_languages_cfg if x["steam_languages"])
                == sorted(steam_meta["codes"])
            ),
            "steam_entries_with_extra_codes_not_in_txt": [
                {"culture": x["culture"], "steam_languages": x["steam_languages"],
                 "extra": [c for c in x["steam_languages"] if c not in steam_meta["codes"]]}
                for x in supported_languages_cfg
                if any(c not in steam_meta["codes"] for c in x["steam_languages"])
            ],
        },
    }


# ---------------------------------------------------------------------------
# Font probe invocation + font asset summary
# ---------------------------------------------------------------------------

def invoke_font_probe(project_dir: Path, paks_dir: Path, exe_path: Path, out_json: Path) -> Tuple[Path, str]:
    if not exe_path.is_file():
        raise FileNotFoundError("shipping executable not found for usmap generation: %s" % exe_path)
    cmd = [
        "dotnet", "run", "--project", str(project_dir), "-c", "Release", "--",
        "--paks", str(paks_dir), "--exe", str(exe_path), "--out", str(out_json),
    ]
    proc = subprocess.run(
        cmd, cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=600,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "font probe failed with exit code %d\ncmd: %s\nstdout: %s\nstderr: %s"
            % (proc.returncode, " ".join(cmd), proc.stdout, proc.stderr)
        )
    if not out_json.is_file():
        raise RuntimeError("font probe did not write %s; stdout=%s stderr=%s" % (out_json, proc.stdout, proc.stderr))
    info = (proc.stdout or "").strip()
    return out_json, info


def load_font_probe(args: argparse.Namespace, paks_dir: Path, exe_path: Path) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    meta: Dict[str, Any] = {"project": "tools/text/font_probe"}
    if args.font_probe_json:
        probe_path = Path(args.font_probe_json)
        raw = probe_path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        meta["source"] = "provided_json"
        meta["json_sha256"] = sha256_hex(raw)
    else:
        tmpdir = Path(tempfile.mkdtemp(prefix="dgps4_b13_font_"))
        try:
            out_json = tmpdir / "font_probe.json"
            probe_path, stdout_info = invoke_font_probe(
                Path(args.font_probe_project), paks_dir, exe_path, out_json
            )
            raw = out_json.read_bytes()
            data = json.loads(raw.decode("utf-8"))
            meta["source"] = "executed_font_probe"
            meta["exit_code"] = 0
            meta["json_sha256"] = sha256_hex(raw)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    if data.get("failed", 0) != 0:
        raise RuntimeError("font probe reported %r failed assets" % data.get("failed"))
    tool_files = []
    for name in ("Program.cs", "FontProbe.csproj"):
        p = Path(args.font_probe_project) / name
        if p.is_file():
            b = p.read_bytes()
            tool_files.append({"path": "tools/text/font_probe/" + name, "size": len(b), "sha256": sha256_hex(b)})
    meta["tool_files"] = tool_files
    for key in ("schema", "tool", "cue4parse_version", "engine", "mappings", "targets", "failed"):
        if key in data:
            meta[key] = data[key]
    return data, meta


def _typeface_entries(tf: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    if not isinstance(tf, dict):
        return out
    for item in ((tf.get("Fonts") or {}).get("items") or []):
        font = item.get("Font") or {}
        ref = font.get("local_font_face_asset") or {}
        row: Dict[str, Any] = {
            "typeface_font_name": item.get("Name"),
            "font_face": ref.get("name"),
            "font_face_package": ref.get("package"),
            "sub_face_index": font.get("sub_face_index"),
        }
        if font.get("font_filename"):
            row["font_filename"] = font.get("font_filename")
            row["hinting"] = font.get("hinting")
            row["loading_policy"] = font.get("loading_policy")
        out.append(row)
    return out


def _fallback_entries(cf: Dict[str, Any]) -> List[Dict[str, Any]]:
    fb = cf.get("FallbackTypeface")
    if not isinstance(fb, dict):
        return []
    tf = fb.get("Typeface") if isinstance(fb.get("Typeface"), dict) else fb
    return _typeface_entries(tf)


def _range_bound(bound: Any) -> Dict[str, Any]:
    if isinstance(bound, dict):
        return {"value": bound.get("Value"), "type": bound.get("Type")}
    return {"value": bound, "type": None}


def build_fonts_section(probe: Dict[str, Any], probe_meta: Dict[str, Any],
                        pak_font_files: List[Dict[str, Any]],
                        font_refs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    assets = probe.get("assets") or []
    assets_by_package = {a.get("package"): a for a in assets}
    composites: List[Dict[str, Any]] = []
    wrappers: List[Dict[str, Any]] = []
    faces: List[Dict[str, Any]] = []
    materials: List[Dict[str, Any]] = []

    pak_font_by_path = {f["path"]: f for f in pak_font_files}

    def logical_source_file(file_rel: str) -> str:
        # CUE4Parse reports "/Game/Bacchus/..." as "Bacchus/..." (Content stripped)
        # but plugin packages already include "Plugins/UINavigation/Content/...".
        if file_rel.startswith("Plugins/") or file_rel.startswith("Engine/"):
            return "PUKEY_GODDESS_SHOT_TRICK/" + file_rel
        return "PUKEY_GODDESS_SHOT_TRICK/Content/" + file_rel

    def expected_ufont_path(source_file: str) -> str:
        if not source_file.endswith(".uasset"):
            raise ValueError("unexpected font source file: %s" % source_file)
        return source_file[:-len(".uasset")] + ".ufont"

    for a in sorted(assets, key=lambda x: x.get("package") or ""):
        pkg = a.get("package")
        cls = a.get("cooked_class")
        exports = a.get("exports") or []
        if not exports:
            raise ValueError("font asset without exports: %s" % pkg)
        exp = exports[0]
        props = exp.get("properties") or {}
        file_rel = a.get("file") or ""
        source_file = logical_source_file(file_rel)
        base = {
            "asset_path": pkg,
            "source_file": source_file,
            "name": a.get("primary_export") or exp.get("name"),
            "class": cls,
        }
        if cls == "Font" and "/Composite/" in pkg:
            cf = props.get("CompositeFont") or {}
            default = _typeface_entries(cf.get("DefaultTypeface"))
            fallback = _fallback_entries(cf)
            subtypes = []
            all_bound_types = set()
            for order, st in enumerate(((cf.get("SubTypefaces") or {}).get("items") or [])):
                tf_entries = _typeface_entries(st.get("Typeface"))
                ranges = []
                for r in ((st.get("CharacterRanges") or {}).get("items") or []):
                    lo = _range_bound(r.get("LowerBound"))
                    hi = _range_bound(r.get("UpperBound"))
                    if lo["type"]:
                        all_bound_types.add(lo["type"])
                    if hi["type"]:
                        all_bound_types.add(hi["type"])
                    ranges.append({"lower": lo["value"], "upper": hi["value"]})
                raw_cultures = st.get("Cultures", "")
                cultures = [c.strip() for c in str(raw_cultures).split(";") if c.strip()]
                subtypes.append({
                    "order": order,
                    "cultures_raw": raw_cultures,
                    "cultures": cultures,
                    "typeface_entries": tf_entries,
                    "font_face": tf_entries[0]["font_face"] if tf_entries else None,
                    "font_face_package": tf_entries[0]["font_face_package"] if tf_entries else None,
                    "range_count": len(ranges),
                    "character_ranges": ranges,
                    "scaling_factor": st.get("ScalingFactor"),
                })
            composites.append({
                **base,
                "cache_type": props.get("FontCacheType"),
                "default_typeface": default,
                "fallback_typeface": fallback,
                "subtypeface_count": len(subtypes),
                "subtypefaces": subtypes,
                "range_bound_types": sorted(all_bound_types),
                "usage_refs": None,  # filled below
            })
        elif cls == "Font":
            cf = props.get("CompositeFont") or {}
            default = _typeface_entries(cf.get("DefaultTypeface"))
            fallback = _fallback_entries(cf)
            groups = ["Bacchus"] if pkg.startswith("/Game/Bacchus/") else (["UINavigation"] if pkg.startswith("/UINavigation/") else ["Other"])
            wrappers.append({
                **base,
                "group": groups[0],
                "cache_type": props.get("FontCacheType"),
                "default_typeface": default,
                "fallback_typeface": fallback,
                "subtypeface_count": len(((cf.get("SubTypefaces") or {}).get("items") or [])),
                "primary_font_face": default[0]["font_face"] if default else None,
                "primary_font_face_package": default[0]["font_face_package"] if default else None,
            })
        elif cls == "FontFace":
            source_filename = props.get("SourceFilename") or ""
            norm = source_filename.replace("\\", "/")
            basename = norm.rsplit("/", 1)[-1] if norm else ""
            ext = Path(basename).suffix.lower() if basename else ""
            ufont_path = expected_ufont_path(source_file)
            ufont_meta = pak_font_by_path.get(ufont_path)
            group = "UINavigation" if pkg.startswith("/UINavigation/") else ("Bacchus" if pkg.startswith("/Game/Bacchus/") else "Other")
            faces.append({
                **base,
                "group": group,
                "source_filename_basename": basename,
                "source_filename_extension": ext,
                "distance_field_rendering": bool(props.get("bEnableDistanceFieldRendering", False)),
                "distance_field_property_present": "bEnableDistanceFieldRendering" in props,
                "layout_method": props.get("LayoutMethod"),
                "platform_rasterization_overrides_present": "PlatformRasterizationModeOverrides" in props,
                "pak_font_file": ufont_path if ufont_meta else None,
                "pak_font_file_uncompressed_size": ufont_meta["uncompressed_size"] if ufont_meta else None,
                "pak_font_file_compressed_size": ufont_meta["compressed_size"] if ufont_meta else None,
                "pak_font_file_stored_sha1": ufont_meta["stored_sha1"] if ufont_meta else None,
            })
        elif cls in ("Material", "MaterialInstanceConstant"):
            rec: Dict[str, Any] = {**base}
            if cls == "Material":
                rec.update({
                    "material_domain": props.get("MaterialDomain"),
                    "blend_mode": props.get("BlendMode"),
                    "can_masked_be_assumed_opaque": props.get("bCanMaskedBeAssumedOpaque"),
                    "included_in_base_game": props.get("bIncludedInBaseGame"),
                })
            else:
                parent = props.get("Parent") or {}
                scalars = {}
                for item in ((props.get("ScalarParameterValues") or {}).get("items") or []):
                    nm = ((item.get("ParameterInfo") or {}).get("Name"))
                    if nm is not None:
                        scalars[nm] = item.get("ParameterValue")
                vectors = {}
                for item in ((props.get("VectorParameterValues") or {}).get("items") or []):
                    nm = ((item.get("ParameterInfo") or {}).get("Name"))
                    if nm is not None:
                        vectors[nm] = item.get("ParameterValue")
                overrides = props.get("BasePropertyOverrides") or {}
                rec.update({
                    "parent": parent.get("path") if isinstance(parent, dict) else None,
                    "parent_name": parent.get("name") if isinstance(parent, dict) else None,
                    "scalar_parameters": {k: scalars[k] for k in sorted(scalars)},
                    "vector_parameters": {k: vectors[k] for k in sorted(vectors)},
                    "base_property_overrides": {k: overrides[k] for k in sorted(overrides)} if isinstance(overrides, dict) else overrides,
                    "included_in_base_game": props.get("bIncludedInBaseGame"),
                })
            materials.append(rec)
        else:
            raise ValueError("unexpected font probe asset class %r for %s" % (cls, pkg))

    # Attach usage refs to each font/face asset.
    all_font_assets: List[Dict[str, Any]] = []
    for kind, rows in (("composite", composites), ("wrapper", wrappers), ("font_face", faces), ("material", materials)):
        for row in rows:
            pkg = row["asset_path"]
            token = pkg.rsplit("/", 1)[-1]
            ref = font_refs.get(pkg)
            usage = {
                "asset_path": pkg,
                "token": token,
                "kind": kind,
                "group": row.get("group", "Bacchus"),
                "non_self_ref_count": ref["non_self_ref_count"] if ref else 0,
                "referenced_by": ref["referenced_by"] if ref else [],
            }
            row["usage_refs"] = {
                "token": token,
                "non_self_ref_count": usage["non_self_ref_count"],
                "referenced_by": usage["referenced_by"],
            }
            all_font_assets.append(usage)

    face_packages = {f["asset_path"] for f in faces}
    wrapper_face_issues = []
    for w in wrappers:
        pf = w.get("primary_font_face_package")
        if not pf or pf not in face_packages:
            wrapper_face_issues.append({"wrapper": w["asset_path"], "primary_font_face_package": pf})
    composite_face_issues = []
    for c in composites:
        refs = []
        for e in c["default_typeface"]:
            refs.append(e.get("font_face_package"))
        for e in c["fallback_typeface"]:
            refs.append(e.get("font_face_package"))
        for st in c["subtypefaces"]:
            for e in st["typeface_entries"]:
                refs.append(e.get("font_face_package"))
        for r in refs:
            if not r or r not in face_packages:
                composite_face_issues.append({"composite": c["asset_path"], "font_face_package": r})

    face_pak_issues = [f["asset_path"] for f in faces if not f.get("pak_font_file")]

    return {
        "probe": probe_meta,
        "counts": {
            "packages": len(assets),
            "composite_fonts": len(composites),
            "font_wrappers": len(wrappers),
            "font_faces": len(faces),
            "materials": len(materials),
            "total_font_assets": len(composites) + len(wrappers) + len(faces),
        },
        "composite_fonts": composites,
        "font_wrappers": wrappers,
        "font_faces": faces,
        "materials": materials,
        "usage_refs": all_font_assets,
        "validation": {
            "all_wrappers_resolve_font_face": len(wrapper_face_issues) == 0,
            "wrapper_face_issues": wrapper_face_issues,
            "all_composite_refs_resolve_font_face": len(composite_face_issues) == 0,
            "composite_face_issues": composite_face_issues,
            "all_faces_have_pak_font_file": len(face_pak_issues) == 0,
            "faces_missing_pak_font_file": face_pak_issues,
        },
        "pak_font_files": {
            "count": len(pak_font_files),
            "by_group": sorted_counts(collections.Counter(f["group"] for f in pak_font_files)),
            "by_extension": sorted_counts(collections.Counter(f["extension"] for f in pak_font_files)),
            "files": pak_font_files,
        },
    }


def build_language_catalog(tables: List[Dict[str, Any]], config: Dict[str, Any],
                           locres: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    issues: List[str] = []
    ui_table = next((t for t in tables if t["table"] == "UI"), None)
    if ui_table is None:
        raise ValueError("UI localization table missing")
    ui_entries = {k: vals for k, vals in ui_table["_raw_entries"]}
    ui_langs = ui_table["languages"]
    ui_en_idx = ui_langs.index("en") if "en" in ui_langs else 0
    system_table = next((t for t in tables if t["table"] == "System"), None)
    if system_table is None:
        raise ValueError("System localization table missing")

    # uniform column order across DataAssets (compare canonical lowercase codes;
    # DA_LocalizeTextData_System differs only in casing for zh-Hans/zh-Hant/pt-BR)
    orders = {tuple(canonical_lang(c) for c in t["languages"]) for t in tables}
    if len(orders) != 1:
        issues.append("DataAsset language column order differs between tables: %d distinct orders" % len(orders))
    default_order = ui_langs

    # Index locres files by resource -> culture.
    locres_by_resource: Dict[str, Dict[str, Any]] = {}
    for lr in locres["locres_files"]:
        locres_by_resource.setdefault(lr["resource"], {})[lr["culture"]] = lr
    engine_locres = locres_by_resource.get("Engine", {})
    plugin_resources = sorted(r for r in locres_by_resource if r != "Engine")

    cfg_langs = config["DefaultGame"]["supported_languages"]
    if not cfg_langs:
        raise ValueError("no SupportedLanguages entries parsed from DefaultGame.ini")

    # Build per-table language code sets to detect mixed casing.
    raw_code_by_table: Dict[str, Dict[str, str]] = {}
    canonical_key_to_table_codes: Dict[str, set] = collections.defaultdict(set)
    for t in tables:
        m = {}
        for c in t["languages"]:
            ck = canonical_lang(c)
            m[ck] = c
            canonical_key_to_table_codes[ck].add(c)
        raw_code_by_table[t["table"]] = m

    catalog: List[Dict[str, Any]] = []
    table_lang_char_counts: Dict[str, collections.Counter] = {t["table"]: collections.Counter() for t in tables}
    # Accumulate char counts per canonical language across all tables.
    lang_char_counts: collections.Counter = collections.Counter()
    lang_value_counts: collections.Counter = collections.Counter()
    lang_empty_counts: collections.Counter = collections.Counter()
    for t in tables:
        idx_by_canon = {canonical_lang(c): i for i, c in enumerate(t["languages"])}
        for key, vals in t["_raw_entries"]:
            for ck, idx in idx_by_canon.items():
                v = vals[idx]
                lang_value_counts[ck] += 1
                lang_char_counts[ck] += len(v)
                if v == "":
                    lang_empty_counts[ck] += 1

    cfg_by_table_code: Dict[str, Dict[str, Any]] = {}
    for entry in cfg_langs:
        # CultureName -> DataAsset language code. es-ES is stored as 'es' in tables.
        if entry["culture"] == "es-ES":
            table_code = "es"
        else:
            table_code = canonical_lang(entry["culture"])
        if table_code in cfg_by_table_code:
            issues.append("duplicate SupportedLanguages mapping to %s" % table_code)
        cfg_by_table_code[table_code] = entry

    # preserve SupportedLanguages order as menu order
    for order, entry in enumerate(cfg_langs):
        table_code = "es" if entry["culture"] == "es-ES" else canonical_lang(entry["culture"])
        ui_key = entry["display_key"]
        ui_vals = ui_entries.get(ui_key)
        ui_label = None
        label_consistent = None
        if ui_vals is None:
            issues.append("SupportedLanguages %s display key %s not found in UI table" % (entry["culture"], ui_key))
        else:
            ui_label = ui_vals[ui_en_idx]
            label_consistent = len(set(ui_vals)) == 1
            if not label_consistent:
                issues.append("UI language label %s differs across languages" % ui_key)
            if entry["display_table"] != "DA_LocalizeTextData_UI":
                issues.append("unexpected display table %s for %s" % (entry["display_table"], entry["culture"]))
        table_codes = sorted(canonical_key_to_table_codes.get(table_code, set()))
        default_code = raw_code_by_table[ui_table["table"]].get(table_code)
        system_code = raw_code_by_table[system_table["table"]].get(table_code)
        if table_code not in raw_code_by_table[ui_table["table"]]:
            issues.append("language %s missing from UI table" % table_code)
            default_code = None
        if table_code not in raw_code_by_table[system_table["table"]]:
            issues.append("language %s missing from System table" % table_code)
            system_code = None
        # DataAsset column index in table language order.
        col_index = next((i for i, c in enumerate(default_order) if canonical_lang(c) == table_code), None)
        # Engine/plugin locres culture lookup. Engine has 'es' (not es-ES) for Spanish (Spain).
        if table_code == "es":
            loc_culture = "es"
        elif table_code == "zh-hans":
            loc_culture = "zh-Hans"
        elif table_code == "zh-hant":
            loc_culture = "zh-Hant"
        elif table_code == "pt-br":
            loc_culture = "pt-BR"
        else:
            loc_culture = table_code
        engine_rec = engine_locres.get(loc_culture)
        plugin_hits = sorted(res for res in plugin_resources if loc_culture in locres_by_resource[res])
        engine_meta = next((r["locmeta"] for r in locres["resources"] if r["resource"] == "Engine"), None)
        compiled_cultures = engine_meta["compiled_cultures"] if engine_meta else []
        table_presence = [t["table"] for t in tables if table_code in raw_code_by_table[t["table"]]]
        primary_steam = entry["steam_languages"][0] if entry["steam_languages"] else None
        catalog.append({
            "order": order,
            "id": table_code,
            "ui_label": ui_label,
            "ui_label_key": ui_key,
            "ui_label_consistent_across_languages": label_consistent,
            "supported_language_culture": entry["culture"],
            "table_code_default": default_code,
            "table_code_system": system_code,
            "table_code_variants": table_codes,
            "table_language_column_index": col_index,
            "table_coverage_count": len(table_presence),
            "tables": table_presence,
            "value_count": lang_value_counts.get(table_code, 0),
            "empty_value_count": lang_empty_counts.get(table_code, 0),
            "total_value_chars": lang_char_counts.get(table_code, 0),
            "steam_languages": entry["steam_languages"],
            "steam_language_primary": primary_steam,
            "steam_language_raw": entry["steam_language_raw"],
            "steam_settings_listed": primary_steam in config["steam_settings"]["codes"],
            "locres_culture": loc_culture,
            "engine_locres_present": engine_rec is not None,
            "engine_locres_path": engine_rec["path"] if engine_rec else None,
            "engine_locres_compiled_listed": loc_culture in compiled_cultures,
            "plugin_locres_resources": plugin_hits,
            "plugin_locres_present": len(plugin_hits) > 0,
            "locres_file_count": (1 if engine_rec else 0) + len(plugin_hits),
            "stage_culture_in_cultures_to_stage": entry["culture"] in config["DefaultGame"]["cultures_to_stage"]["added"],
        })

    # Locres-only cultures not represented by game languages.
    engine_cultures = sorted(engine_locres)
    engine_meta = next((r["locmeta"] for r in locres["resources"] if r["resource"] == "Engine"), None)
    compiled = engine_meta["compiled_cultures"] if engine_meta else []
    locres_notes = [
        "Engine.locres present cultures: %s" % ", ".join(engine_cultures),
        "Engine.locmeta compiled cultures: %s" % ", ".join(compiled),
        "Engine compiled cultures without .locres file: %s" % ", ".join(sorted(set(compiled) - set(engine_cultures))),
        "Engine .locres cultures not in compiled list: %s" % ", ".join(sorted(set(engine_cultures) - set(compiled))),
        "Plugin resources with locres: %s" % ", ".join(plugin_resources),
    ]
    # Decorate table records with reference fields later; strip internal raw entries before serialization.
    for t in tables:
        t.pop("_raw_entries", None)
    return catalog, issues, locres_notes


# ---------------------------------------------------------------------------
# Reference scan (literal tokens in every /Game/Bacchus/ package)
# ---------------------------------------------------------------------------

def scan_references(container: Any, tables: List[Dict[str, Any]],
                    font_token_map: Dict[str, str]) -> Dict[str, Any]:
    key_to_table: Dict[str, str] = {}
    key_to_table_pkg: Dict[str, str] = {}
    for t in tables:
        for k in t["keys"]:
            if k in key_to_table:
                raise ValueError("duplicate global key %s in %s and %s" % (k, key_to_table[k], t["table"]))
            key_to_table[k] = t["table"]
            key_to_table_pkg[k] = t["asset_path"]

    key_bytes: Dict[bytes, str] = {}
    for k in sorted(key_to_table):
        b = k.encode("ascii")
        key_bytes[b] = k
    font_bytes: Dict[bytes, str] = {}
    for token in sorted(font_token_map):
        font_bytes[token.encode("ascii")] = token

    packages = []
    for ep, ud in container.entries:
        norm = esi.normalize_container_entry(ep)
        if not norm:
            continue
        asset_path, container_path, ext = norm
        if ext not in (".uasset", ".umap"):
            continue
        packages.append((asset_path, container_path, ext, ud))
    packages.sort(key=lambda x: x[0])

    key_refs: Dict[str, set] = {k: set() for k in key_to_table}
    font_refs: Dict[str, set] = {t: set() for t in font_token_map}
    bytes_scanned = 0
    chunk_types: collections.Counter = collections.Counter()
    packages_with_any_key = 0
    packages_with_any_font = 0
    for asset_path, container_path, ext, ud in packages:
        data = container.read_entry(ud)
        bytes_scanned += len(data)
        chunk_types[container.chunk_ids[ud][2]] += 1
        found_keys = set()
        found_fonts = set()
        for m in TOKEN_RE.finditer(data):
            b = m.group(0)
            k = key_bytes.get(b)
            if k is not None:
                found_keys.add(k)
            ft = font_bytes.get(b)
            if ft is not None:
                found_fonts.add(ft)
        if found_keys:
            packages_with_any_key += 1
            for k in found_keys:
                key_refs[k].add(asset_path)
        if found_fonts:
            packages_with_any_font += 1
            for t in found_fonts:
                font_refs[t].add(asset_path)

    all_ref_pairs = 0
    self_ref_pairs = 0
    non_self_ref_pairs = 0
    keys_with_any = 0
    keys_with_self = 0
    keys_missing_self = []
    keys_with_audio_only = 0
    keys_with_audio_only_same_named = 0
    keys_with_audio_any = 0
    keys_with_non_audio = 0
    non_self_packages = set()
    category_pairs: collections.Counter = collections.Counter()
    key_refs_clean: Dict[str, List[str]] = {}
    for k in sorted(key_to_table):
        refs = sorted(key_refs.get(k, set()))
        own = key_to_table_pkg[k]
        if own in refs:
            keys_with_self += 1
        else:
            keys_missing_self.append(k)
        clean = [r for r in refs if r != own]
        key_refs_clean[k] = clean
        all_ref_pairs += len(refs)
        self_ref_pairs += 1 if own in refs else 0
        non_self_ref_pairs += len(clean)
        if refs:
            keys_with_any += 1
        has_audio = False
        has_non_audio = False
        for r in clean:
            non_self_packages.add(r)
            cat = categorize_asset(r)
            category_pairs[cat] += 1
            if cat in ("Audio/Voice", "Audio/SE"):
                has_audio = True
            else:
                has_non_audio = True
        if has_audio:
            keys_with_audio_any += 1
        if has_non_audio:
            keys_with_non_audio += 1
        if has_audio and not has_non_audio:
            keys_with_audio_only += 1
            if all(r.rsplit("/", 1)[-1] == k for r in clean):
                keys_with_audio_only_same_named += 1

    font_usage_clean: Dict[str, Dict[str, Any]] = {}
    for token, asset_path in sorted(font_token_map.items()):
        refs = sorted(r for r in font_refs.get(token, set()) if r != asset_path)
        font_usage_clean[asset_path] = {
            "token": token,
            "non_self_ref_count": len(refs),
            "referenced_by": refs,
        }

    return {
        "packages_scanned": len(packages),
        "bytes_scanned": bytes_scanned,
        "package_chunk_types": {str(k): chunk_types[k] for k in sorted(chunk_types)},
        "packages_with_any_key_token": packages_with_any_key,
        "packages_with_non_self_key_ref": len(non_self_packages),
        "packages_with_any_font_token": packages_with_any_font,
        "keys_total": len(key_to_table),
        "keys_with_any_ref_including_self": keys_with_any,
        "keys_with_self_table_ref": keys_with_self,
        "keys_missing_self_table_ref": keys_missing_self,
        "keys_with_non_self_ref": sum(1 for k in key_refs_clean if key_refs_clean[k]),
        "keys_with_non_audio_ref": keys_with_non_audio,
        "keys_with_audio_token_ref": keys_with_audio_any,
        "keys_only_audio_token_ref": keys_with_audio_only,
        "keys_only_audio_same_named_ref": keys_with_audio_only_same_named,
        "keys_table_only": sum(1 for k in key_refs_clean if not key_refs_clean[k]),
        "all_ref_pairs_including_self": all_ref_pairs,
        "self_ref_pairs": self_ref_pairs,
        "non_self_ref_pairs": non_self_ref_pairs,
        "non_self_audio_ref_pairs": category_pairs.get("Audio/Voice", 0) + category_pairs.get("Audio/SE", 0),
        "non_self_non_audio_ref_pairs": non_self_ref_pairs - category_pairs.get("Audio/Voice", 0) - category_pairs.get("Audio/SE", 0),
        "non_self_pairs_by_category": sorted_counts(category_pairs),
        "_key_refs_clean": key_refs_clean,
        "_font_refs_clean": font_usage_clean,
    }


def build_namespaces(tables: List[Dict[str, Any]], key_refs_clean: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    key_table = {}
    key_ns = {}
    for t in tables:
        for k in t["keys"]:
            key_table[k] = t["table"]
            key_ns[k] = namespace_for_key(t["table"], k)
    namespace_rows: Dict[Tuple[str, str], List[str]] = collections.defaultdict(list)
    for k in key_table:
        namespace_rows[(key_table[k], key_ns[k])].append(k)

    output: List[Dict[str, Any]] = []
    for (table, ns) in sorted(namespace_rows):
        keys = sorted(namespace_rows[(table, ns)])
        ref_asset_key_counts: collections.Counter = collections.Counter()
        ref_asset_categories: Dict[str, str] = {}
        keys_ref = 0
        table_only = 0
        keys_non_audio = 0
        audio_only = 0
        total_pairs = 0
        cat_pairs: collections.Counter = collections.Counter()
        for k in keys:
            refs = key_refs_clean.get(k, [])
            has_audio = False
            has_non_audio = False
            if refs:
                keys_ref += 1
            else:
                table_only += 1
            total_pairs += len(refs)
            for r in refs:
                ref_asset_key_counts[r] += 1
                cat = categorize_asset(r)
                ref_asset_categories[r] = cat
                cat_pairs[cat] += 1
                if cat in ("Audio/Voice", "Audio/SE"):
                    has_audio = True
                else:
                    has_non_audio = True
            if has_non_audio:
                keys_non_audio += 1
            elif has_audio:
                audio_only += 1
        # rank referencers by number of distinct keys referenced, then path
        ranked = sorted(ref_asset_key_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        top_referencers = [
            {"asset_path": r, "key_count": c, "category": ref_asset_categories[r]}
            for r, c in ranked[:10]
        ]
        non_audio_ranked = [
            (r, c) for r, c in ranked
            if ref_asset_categories[r] not in ("Audio/Voice", "Audio/SE")
        ]
        top_non_audio_referencers = [
            {"asset_path": r, "key_count": c, "category": ref_asset_categories[r]}
            for r, c in non_audio_ranked[:10]
        ]
        # non-audio assets for screen inference
        inferred = []
        for r, c in non_audio_ranked:
            inferred.append({"asset_path": r, "key_count": c, "kind": ref_asset_categories[r], "screen": screen_descriptor(r)})
            if len(inferred) >= 5:
                break
        hint = CURATED_NAMESPACE_HINTS.get((table, ns))
        if hint is None:
            if inferred:
                screens = "; ".join(x["screen"] for x in inferred[:3])
                hint = "Mapped by static references: %s." % screens
            elif total_pairs > 0:
                hint = "Only Audio/Voice+Audio/SE voice-like references found; no non-audio static referencer."
            else:
                hint = "No static referencer found (table-only/dynamic lookup); see table description."
        # key pattern string
        prefix = ns
        if all(k == prefix or k.startswith(prefix + "_") for k in keys):
            pattern = prefix + "*"
        else:
            pattern = ns + "*"
        output.append({
            "id": "%s/%s" % (table, ns),
            "table": table,
            "namespace": ns,
            "key_pattern": pattern,
            "key_count": len(keys),
            "referenced_key_count": keys_ref,
            "non_audio_referenced_key_count": keys_non_audio,
            "audio_only_referenced_key_count": audio_only,
            "table_only_key_count": table_only,
            "ref_pair_count": total_pairs,
            "non_audio_ref_pair_count": sum(c for cat, c in cat_pairs.items() if cat not in ("Audio/Voice", "Audio/SE")),
            "audio_ref_pair_count": cat_pairs.get("Audio/Voice", 0) + cat_pairs.get("Audio/SE", 0),
            "distinct_referencers": len(ranked),
            "top_referencers": top_referencers,
            "top_non_audio_referencers": top_non_audio_referencers,
            "inferred_screens": inferred,
            "pair_categories": sorted_counts(cat_pairs),
            "screen_hint": hint,
        })
    return output


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build analysis/text/localization_map.json from the original UE5 shipping build.")
    p.add_argument("--original-root", default=str(DEFAULT_ORIGINAL_ROOT),
                   help="Original cache root containing PUKEY_GODDESS_SHOT_TRICK/ and Engine/ (default: %(default)s)")
    p.add_argument("--game-dir-name", default=DEFAULT_GAME_DIR_NAME,
                   help="Project directory name under --original-root (default: %(default)s)")
    p.add_argument("--paks", default=None, help="Content/Paks directory (default: <game-dir>/Content/Paks)")
    p.add_argument("--exe", default=None, help="Shipping executable for usmap generation (default: <game-dir>/Binaries/Win64/<project>-Win64-Shipping.exe)")
    p.add_argument("--oodle-dll", default=None,
                   help="Oodle runtime DLL path (default: DG_OODLE_DLL/OO2CORE_DLL env or C:\\dgps4-cache\\third_party\\oodle\\bin\\oodle-data-shared.dll)")
    p.add_argument("--font-probe-json", default=None,
                   help="Reuse an existing font probe JSON instead of running dotnet tools/text/font_probe")
    p.add_argument("--font-probe-project", default=str(DEFAULT_FONT_PROBE_PROJECT),
                   help="FontProbe project directory (default: %(default)s)")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="Output JSON path (default: %(default)s)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    original_root = Path(args.original_root)
    game_dir = original_root / args.game_dir_name
    paks_dir = Path(args.paks) if args.paks else game_dir / "Content" / "Paks"
    exe_path = Path(args.exe) if args.exe else game_dir / "Binaries" / "Win64" / (args.game_dir_name + "-Win64-Shipping.exe")
    out_path = Path(args.out)
    oodle_arg = args.oodle_dll or os.environ.get("DG_OODLE_DLL") or os.environ.get("OO2CORE_DLL") or str(DEFAULT_OODLE_DLL)
    oodle_path = Path(oodle_arg)

    utoc_path = paks_dir / (args.game_dir_name + "-Windows.utoc")
    ucas_path = paks_dir / (args.game_dir_name + "-Windows.ucas")
    pak_path = paks_dir / (args.game_dir_name + "-Windows.pak")

    for label, path in (("utoc", utoc_path), ("ucas", ucas_path), ("pak", pak_path)):
        if not path.is_file():
            raise FileNotFoundError("%s not found: %s" % (label, path))
    if not oodle_path.is_file():
        raise FileNotFoundError(
            "Oodle runtime DLL not found: %s\nPass --oodle-dll or set DG_OODLE_DLL. "
            "This tool does not redistribute Oodle binaries." % oodle_path
        )

    print("[b13] opening IoStore container ...", flush=True)
    oodle = esi.OodleDecompressor(str(oodle_path))
    container = esi.IoStoreContainer(str(utoc_path), str(ucas_path), oodle)
    try:
        tables = extract_tables(container)
    finally:
        container.close()

    print("[b13] tables parsed: %d, keys=%d" % (len(tables), sum(t["key_count"] for t in tables)), flush=True)

    print("[b13] opening PAK (%s) ..." % pak_path.name, flush=True)
    pak = dp.PakContainer(str(pak_path), str(oodle_path))
    config = parse_configs(pak, original_root, game_dir)
    locres = parse_localization_resources(pak)
    pak_font_files = extract_font_pak_files(pak)
    print("[b13] configs/locres/font-file index parsed (locres=%d locmeta=%d fonts=%d)" % (
        len(locres["locres_files"]), len(locres["locmeta_files"]), len(pak_font_files)), flush=True)

    print("[b13] running font probe ...", flush=True)
    probe, probe_meta = load_font_probe(args, paks_dir, exe_path)
    probe_assets = probe.get("assets") or []
    font_token_map: Dict[str, str] = {}
    font_kind_by_token: Dict[str, str] = {}
    for a in probe_assets:
        pkg = a.get("package")
        if not pkg:
            continue
        tok = pkg.rsplit("/", 1)[-1]
        if tok in font_token_map and font_token_map[tok] != pkg:
            raise ValueError("font token collision: %s -> %s / %s" % (tok, font_token_map[tok], pkg))
        font_token_map[tok] = pkg
        font_kind_by_token[tok] = a.get("cooked_class") or ""
    print("[b13] font probe assets=%d tokens=%d" % (len(probe_assets), len(font_token_map)), flush=True)

    print("[b13] scanning /Game/Bacchus/ packages for key/font tokens ...", flush=True)
    container = esi.IoStoreContainer(str(utoc_path), str(ucas_path), oodle)
    try:
        scan = scan_references(container, tables, font_token_map)
    finally:
        container.close()
    key_refs_clean = scan.pop("_key_refs_clean")
    font_refs_clean = scan.pop("_font_refs_clean")
    print("[b13] scan packages=%d bytes=%d keys_with_refs=%d table_only=%d pairs(non_self)=%d" % (
        scan["packages_scanned"], scan["bytes_scanned"], scan["keys_with_non_self_ref"],
        scan["keys_table_only"], scan["non_self_ref_pairs"]), flush=True)

    fonts = build_fonts_section(probe, probe_meta, pak_font_files, font_refs_clean)
    languages, language_issues, locres_notes = build_language_catalog(tables, config, locres)
    namespaces = build_namespaces(tables, key_refs_clean)

    # Table reference summaries.
    key_ns_map: Dict[str, str] = {}
    for t in tables:
        key_ns_map.update({k: namespace_for_key(t["table"], k) for k in t["keys"]})
    keys_ref_by_table: Dict[str, int] = collections.Counter()
    keys_table_only_by_table: Dict[str, int] = collections.Counter()
    for t in tables:
        ref_ct = sum(1 for k in t["keys"] if key_refs_clean.get(k))
        non_audio_ct = sum(
            1 for k in t["keys"]
            if any(categorize_asset(r) not in ("Audio/Voice", "Audio/SE") for r in key_refs_clean.get(k, []))
        )
        t["referenced_key_count"] = ref_ct
        t["non_audio_referenced_key_count"] = non_audio_ct
        t["audio_only_referenced_key_count"] = ref_ct - non_audio_ct
        t["table_only_key_count"] = t["key_count"] - ref_ct
        keys_ref_by_table[t["table"]] = ref_ct
        keys_table_only_by_table[t["table"]] = t["table_only_key_count"]

    # Key index (identifiers only + referencer paths, no localized values).
    key_index: Dict[str, Any] = {}
    for t in tables:
        for k in t["keys"]:
            refs = key_refs_clean.get(k, [])
            key_index[k] = {
                "table": t["table"],
                "namespace": key_ns_map[k],
                "ref_count": len(refs),
                "ref_categories": sorted(set(categorize_asset(r) for r in refs)),
                "refs": refs,
            }

    # Achievements vs Trophy IDs cross-check.
    trophy_table = next((t for t in tables if t["table"] == "Trophy"), None)
    ach_ids = config["DefaultGame"]["achievements"]["ids"]
    achievement_crosscheck = {
        "trophy_key_ids": sorted(set(k.split("_")[1] for k in (trophy_table["keys"] if trophy_table else []) if k.startswith("TROPHY_"))),
        "achievement_ids": ach_ids,
        "equal": sorted(set(k.split("_")[1] for k in (trophy_table["keys"] if trophy_table else []) if k.startswith("TROPHY_")))
                 == sorted(x.split("_")[1] for x in ach_ids),
    }

    # Table-only breakdown.
    table_only_breakdown = {t["table"]: t["table_only_key_count"] for t in sorted(tables, key=lambda x: x["table"]) if t["table_only_key_count"]}
    anomalies = [
        {
            "id": "system_language_code_casing",
            "detail": "DA_LocalizeTextData_System stores mixed-case language codes zh-Hans/zh-Hant/pt-BR while the other 16 tables use zh-hans/zh-hant/pt-br.",
            "evidence": {
                "system_languages": next(t["languages"] for t in tables if t["table"] == "System"),
                "default_languages": next(t["languages"] for t in tables if t["table"] == "UI"),
            },
        },
        {
            "id": "language_column_order_differs_from_ui_config_order",
            "detail": "All 17 DataAssets store columns in order ja,en,zh-hans,zh-hant,ko,fr,de,pl,ru,pt-br,es,es-419,it,tr,th, while DefaultGame SupportedLanguages / SYS_05BTN_LNG_* use menu order en,ja,zh-Hans,zh-Hant,ko,ru,fr,de,es-ES,es-419,it,pt-BR,pl,tr,th. Map values by language code, not by index.",
            "evidence": {
                "table_languages": next(t["languages"] for t in tables if t["table"] == "UI"),
                "supported_languages_order": [x["culture"] for x in config["DefaultGame"]["supported_languages"]],
            },
        },
        {
            "id": "ev240_referenced_by_event_230_script",
            "detail": "Event keys EVE_240_* are referenced by CS_EVENT_230_00 (and its event group EVE_230), while no EVE_240 script name is present in the EventScript tree naming; treat numeric event id as data-driven rather than trusting the key number.",
            "evidence": {
                "top_referencers": next((n["top_referencers"] for n in namespaces if n["table"] == "Event" and n["namespace"] == "EVE_240"), []),
            },
        },
        {
            "id": "event_key_typo_choise",
            "detail": "Event table contains keys EVE_000_CHOISE_* (spelled CHOISE) while other events use CHOICE; keep exact key identifiers when importing.",
            "evidence": {"keys": [k for t in tables if t["table"] == "Event" for k in t["keys"] if "CHOISE" in k]},
        },
        {
            "id": "table_only_keys",
            "detail": "%d of %d keys have no non-self static reference in /Game/Bacchus/ .uasset/.umap packages; they may be table-only or accessed through dynamic key construction." % (
                scan["keys_table_only"], scan["keys_total"]),
            "evidence": {"table_only_by_table": table_only_breakdown},
        },
        {
            "id": "souls_namespaces_shared_across_two_tables",
            "detail": "Bar_Souls and SoulsSkill share SOULS_UNIQUE/SOULS_COMMON/SOULS_SPECIAL namespaces and soul ids but use different suffixes (_000/_010/_020 vs _NAME/_TEXT); namespace ids are table-qualified.",
            "evidence": {"namespace_ids": [n["id"] for n in namespaces if n["table"] in ("Bar_Souls", "SoulsSkill")]},
        },
        {
            "id": "spanish_culture_alias",
            "detail": "DefaultGame SupportedLanguages uses CultureName es-ES, the DataAsset tables use code es, and Engine.locres uses folder es. No Engine locres files exist for th or zh-Hant; Engine.locmeta includes ar with no file; plugin locres omit tr/th/zh-Hant.",
            "evidence": {
                "engine_locres_cultures": next((r["locres_cultures"] for r in locres["resources"] if r["resource"] == "Engine"), []),
                "engine_compiled_cultures": next((r["locmeta"]["compiled_cultures"] for r in locres["resources"] if r["resource"] == "Engine"), []),
            },
        },
        {
            "id": "steam_language_pt_extra_code",
            "detail": "DefaultGame SupportedLanguages maps pt-BR to SteamLanguage 'brazilian,portuguese' while steam_settings/supported_languages.txt lists 'brazilian' (15 codes total).",
            "evidence": config["consistency"]["steam_entries_with_extra_codes_not_in_txt"],
        },
        {
            "id": "engine_and_plugin_meta_mismatch",
            "detail": "Engine.locmeta v2 has compiled culture list and is_ugc=False with 3 trailing zero pad bytes; plugin v0 .locmeta files omit compiled cultures. Plugin .locres files are version 1 (Compact), Engine .locres are version 3 (Optimized_CityHash64_UTF16).",
            "evidence": {"locres_versions": sorted(set(r["version"] for r in locres["locres_files"])),
                         "locmeta_versions": sorted(set(r["version"] for r in locres["locmeta_files"]))},
        },
    ]

    validation_issues: List[str] = []
    validation_issues.extend(language_issues)
    for t in tables:
        if t["trailing_bytes_hex"] != "" and t["trailing_zero_padding_bytes"] != len(bytes.fromhex(t["trailing_bytes_hex"])):
            validation_issues.append("%s localization payload has non-zero trailing bytes: %s" % (t["table"], t["trailing_bytes_hex"]))
        if t["empty_value_count"] != 0:
            validation_issues.append("%s has %d empty localized values" % (t["table"], t["empty_value_count"]))
    if scan["keys_missing_self_table_ref"]:
        validation_issues.append("keys missing own-table self ref: %d" % len(scan["keys_missing_self_table_ref"]))
    for lr in locres["locres_files"]:
        if not lr["valid"]:
            validation_issues.extend(["%s: %s" % (lr["path"], i) for i in lr["issues"]])
    for lm in locres["locmeta_files"]:
        if not lm["valid"]:
            validation_issues.extend(["%s: %s" % (lm["path"], i) for i in lm["issues"]])
    if not fonts["validation"]["all_wrappers_resolve_font_face"]:
        validation_issues.append("some font wrappers do not resolve to FontFace packages")
    if not fonts["validation"]["all_composite_refs_resolve_font_face"]:
        validation_issues.append("some composite font refs do not resolve to FontFace packages")
    if not fonts["validation"]["all_faces_have_pak_font_file"]:
        validation_issues.append("some FontFace assets lack matching .ufont PAK entry")
    if len(tables) != 17:
        validation_issues.append("expected 17 localization tables, found %d" % len(tables))
    total_keys = sum(t["key_count"] for t in tables)
    if total_keys != len(key_index):
        validation_issues.append("global key count %d != key_index %d" % (total_keys, len(key_index)))
    if sum(scan["non_self_pairs_by_category"].values()) != scan["non_self_ref_pairs"]:
        validation_issues.append("category pair sum != non_self_ref_pairs")
    if config["DefaultGame"]["cultures_to_stage"]["count"] != len(languages):
        validation_issues.append("CulturesToStage count %d != languages %d" % (config["DefaultGame"]["cultures_to_stage"]["count"], len(languages)))

    # Source file hashes (originals never committed).
    source_files: List[Dict[str, Any]] = []

    def add_source(sid: str, path: Path, rel: str, used_by: str) -> None:
        if not path.is_file():
            source_files.append({"id": sid, "relative_path": rel, "present": False, "used_by": used_by})
            return
        source_files.append({
            "id": sid, "relative_path": rel, "present": True,
            "bytes": path.stat().st_size, "sha256": sha256_file(path), "used_by": used_by,
        })

    add_source("main_utoc", utoc_path, "%s/Content/Paks/%s-Windows.utoc" % (args.game_dir_name, args.game_dir_name), "IoStore container TOC")
    add_source("main_ucas", ucas_path, "%s/Content/Paks/%s-Windows.ucas" % (args.game_dir_name, args.game_dir_name), "IoStore container data")
    add_source("main_pak", pak_path, "%s/Content/Paks/%s-Windows.pak" % (args.game_dir_name, args.game_dir_name), "PAK configs, locres/locmeta, font file headers")
    add_source("shipping_exe", exe_path, "%s/Binaries/Win64/%s-Win64-Shipping.exe" % (args.game_dir_name, args.game_dir_name), "FontProbe .usmap generation")
    add_source("supported_languages_txt", original_root / "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/supported_languages.txt",
               "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/supported_languages.txt", "Steam language list")
    # Config file hashes (extracted from PAK).
    for fm in config["files"]:
        source_files.append({
            "id": "config:" + Path(fm["path"]).name,
            "relative_path": fm["path"],
            "present": True,
            "bytes": fm["uncompressed_size"],
            "sha256": fm["sha256"],
            "stored_sha1": fm["stored_sha1"],
            "used_by": "PAK-extracted config evidence",
        })
    # Extra files present in paks dir (mounted by CUE4Parse provider context; not parsed directly here).
    for name in ("global.utoc", "global.ucas"):
        p = paks_dir / name
        if p.is_file():
            add_source("paksdir_" + name.replace(".", "_"), p, "%s/Content/Paks/%s" % (args.game_dir_name, name), "present in paks dir (FontProbe mounts directory)")

    # Generator hash (self).
    script_bytes = SCRIPT_PATH.read_bytes()

    summary = {
        "tables": len(tables),
        "table_languages": len(languages),
        "keys_total": total_keys,
        "entries_all_languages": sum(t["value_count"] for t in tables),
        "values_non_empty": sum(t["non_empty_value_count"] for t in tables),
        "values_empty": sum(t["empty_value_count"] for t in tables),
        "total_value_chars_all_languages": sum(t["total_value_chars"] for t in tables),
        "languages": len(languages),
        "languages_in_every_table": all(l["table_coverage_count"] == len(tables) for l in languages),
        "namespaces": len(namespaces),
        "tables_with_keys": len([t for t in tables if t["key_count"] > 0]),
        "keys_with_non_self_ref": scan["keys_with_non_self_ref"],
        "keys_with_non_audio_ref": scan["keys_with_non_audio_ref"],
        "keys_with_audio_token_ref": scan["keys_with_audio_token_ref"],
        "keys_only_audio_token_ref": scan["keys_only_audio_token_ref"],
        "keys_table_only": scan["keys_table_only"],
        "non_self_ref_pairs": scan["non_self_ref_pairs"],
        "non_self_audio_ref_pairs": scan["non_self_audio_ref_pairs"],
        "non_self_non_audio_ref_pairs": scan["non_self_non_audio_ref_pairs"],
        "all_ref_pairs_including_self": scan["all_ref_pairs_including_self"],
        "self_ref_pairs": scan["self_ref_pairs"],
        "scanned_packages": scan["packages_scanned"],
        "scanned_bytes": scan["bytes_scanned"],
        "font_probe_packages": fonts["counts"]["packages"],
        "font_faces": fonts["counts"]["font_faces"],
        "font_wrappers": fonts["counts"]["font_wrappers"],
        "composite_fonts": fonts["counts"]["composite_fonts"],
        "font_materials": fonts["counts"]["materials"],
        "pak_font_files": fonts["pak_font_files"]["count"],
        "locres_files": locres["counts"]["locres_files"],
        "locmeta_files": locres["counts"]["locmeta_files"],
        "locres_engine_files": locres["counts"]["engine_locres_files"],
        "locres_plugin_files": locres["counts"]["plugin_locres_files"],
        "ui_language_label_keys": len([k for t in tables if t["table"] == "UI" for k in t["keys"] if k.startswith("SYS_05BTN_LNG")]),
        "config_supported_languages": len(config["DefaultGame"]["supported_languages"]),
        "demo_text_key_patterns": config["DefaultGame"]["demo"]["text_keys_count"],
        "demo_unreachable_text_key_patterns": config["DefaultGame"]["demo"]["unreachable_text_keys_count"],
        "font_warmup_entries": len(config["DefaultGame"]["font_warmup"]),
        "achievements": config["DefaultGame"]["achievements"]["count"],
        "validation_ok": len(validation_issues) == 0,
        "validation_issue_count": len(validation_issues),
    }

    limitations = [
        "Static literal-token scan covers /Game/Bacchus/ .uasset/.umap packages in the main IoStore container (%d packages, %d bytes); it does not scan /UINavigation, /Engine, _Fab, config or PAK binaries. Keys embedded non-literally (dynamic concatenation/table lookup) will look table-only." % (
            scan["packages_scanned"], scan["bytes_scanned"]),
        "The %d table-only keys have no non-self static referencer in scanned packages; this is not proof that they are unused." % scan["keys_table_only"],
        "Literal token matching cannot distinguish code/config references from same-named Audio/Voice assets: %d keys are matched only by Audio/Voice or Audio/SE packages (%d of them only by a same-named audio package), and %d non-self pairs are audio-token pairs; %d keys (%d non-self pairs) have at least one non-audio static referencer." % (
            scan["keys_only_audio_token_ref"], scan["keys_only_audio_same_named_ref"], scan["non_self_audio_ref_pairs"],
            scan["keys_with_non_audio_ref"], scan["non_self_non_audio_ref_pairs"]),
        "Font usage counts are literal token matches within /Game/Bacchus/ packages only; /UINavigation plugin packages (owner of the 6 Jupiteroid fonts) were not scanned, so Jupiteroid refs of 0 refer only to the scanned scope.",
        "Only identifiers, counts, hashes, references and <=3 short English samples per table are stored here; full localized values remain in the original DataAssets and are not dumped.",
        "Font probe relies on CUE4Parse 1.2.2.202612 + .NET 10 and generates a .usmap from the shipping executable at runtime; NuGet restore may be required on a fresh machine and no .usmap is committed.",
        "FontFace .ufont binary glyph contents were not parsed; only package properties, SourceFilename basenames, PAK sizes/header hashes and composite mapping metadata were inspected. Source TTF/OTF files are referenced by build-machine paths and are not loose in the original cache.",
        "Engine .locres/.locmeta resources are UE/plugin boilerplate and plugin strings, not game narrative; Engine compiled cultures omit th and zh-Hant, include ar without a .locres file, and use 'es' for Spanish (Spain) while DefaultGame uses CultureName es-ES. Plugin .locres omit tr, th, zh-Hant.",
        "Oodle runtime is not redistributed; a user-supplied Oodle DLL with OodleLZ_Decompress is required (--oodle-dll / DG_OODLE_DLL / OO2CORE_DLL).",
        "FontProbe JSON reused via --font-probe-json is accepted as-is; default runs execute the probe from tools/text/font_probe.",
        "Samples are chosen deterministically as short single-line English values; non-English values are not sampled in JSON to avoid bulk text, though counts/char totals cover all 15 languages.",
    ]

    reproduction = {
        "tool": "tools/text/localization_inventory.py",
        "generator": {"path": "tools/text/localization_inventory.py", "bytes": len(script_bytes), "sha256": sha256_hex(script_bytes)},
        "font_probe_tool": "tools/text/font_probe (CUE4Parse 1.2.2.202612, net10.0)",
        "required_inputs": {
            "original_root": "extracted original cache root passed via --original-root (default is the cache path defined by DEFAULT_ORIGINAL_ROOT in the script; never committed)",
            "expected_project_layout": "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/{utoc,ucas,pak}, PUKEY_GODDESS_SHOT_TRICK/Config/*.ini (inside PAK), Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, Engine/Config/Base*.ini (inside PAK), Engine/.../steam_settings/supported_languages.txt",
            "oodle_runtime": "user-supplied DLL exporting OodleLZ_Decompress; not committed. Pass --oodle-dll <path> or set DG_OODLE_DLL / OO2CORE_DLL.",
            "dotnet": ".NET 10 SDK + CUE4Parse 1.2.2.202612 restore for FontProbe. No .usmap or CUE4Parse binaries are committed.",
        },
        "command": "python tools\\text\\localization_inventory.py --original-root <original-root> --oodle-dll <oodle-dll> --out analysis\\text\\localization_map.json",
        "steps": [
            "1. Hash inputs and parse the main IoStore TOC/UCAS; extract the 17 /Game/Bacchus/Text/DA_LocalizeTextData_*.uasset packages and parse their 0x0501 localization payload (15 language columns, 0x0500 entry rows).",
            "2. Validate every table: exact language count, unique keys globally, value count per row == language count, payload fully parsed, zero trailing bytes; collect counts and <=3 short English samples per table.",
            "3. Open the v12 PAK, verify stored SHA-1 for extracted configs and localization resources, parse DefaultGame/DefaultEngine/BaseEngine/BaseGame config evidence, plus loose steam_settings/supported_languages.txt.",
            "4. Parse all Engine .locres (v3) and plugin .locres (v1) + .locmeta (v2/v0) resources; record counts, versions, cultures and structural checks (offset/size consistency), without storing text values.",
            "5. Run tools/text/font_probe via dotnet (or reuse --font-probe-json): CUE4Parse decodes 53 font packages (2 composite UFont, 24 simple UFont wrappers, 24 FontFace, 3 font materials) using a temp .usmap generated from the shipping exe.",
            "6. Scan every /Game/Bacchus/ .uasset/.umap package's raw bytes with regex [A-Za-z0-9_-]{4,}; exact whole-token matches against the 1,447 keys and font asset names produce key->referencer lists (self table refs excluded for mappings) and font usage refs.",
            "7. Aggregate table/namespace/language/font/locres/config evidence, sort deterministically, emit UTF-8 LF JSON with no timestamps or absolute host paths.",
        ],
        "clean_import_plan": [
            "Keep the original DataAssets and Oodle DLL outside git. Use parse_localization_payload semantics (same 0x0501/0x0500 layout) to export values to a local, non-committed cache keyed by exact key id; normalize only language codes for matching (System table uses zh-Hans/zh-Hant/pt-BR vs zh-hans/zh-hant/pt-br) and never rely on column index alone because DataAsset column order differs from SupportedLanguages order.",
            "Expected complete local matrix: 1,447 keys x 15 languages = 21,705 non-empty strings, zero duplicates. Build runtime key catalog from this JSON's key_index/table keys, assert every lookup resolves and keep unknown-key errors explicit.",
            "Language menu order comes from DefaultGame SupportedLanguages and UI keys SYS_05BTN_LNG_000..140 (en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th); map es-ES -> table code es and engine locres folder es. th and zh-Hant have no Engine.locres resources and must rely on DataAssets; plugin locres cover only OnlineSubsystem* engine strings.",
            "Resolve 221 table-only keys dynamically or via future gameplay code hooks; do not drop them. Preserve source key spellings (EVE_000_CHOISE, EVE_240 referenced from CS_EVENT_230_00) as opaque identifiers.",
            "Font routing: use composite fonts Font_Main (default Oswald-Medium; subtype cultures ja/zh-Hans/en/zh-Hant with script-range fallbacks) and Font_Heading (default NotoSerif-Black; subtype cultures ja/zh-Hans/en/zh-Hant plus Hangul/Thai ranges); simple wrappers map 1:1 to FontFace assets (18 game + 6 UINavigation Jupiteroid). PAK font files (50: 32 .ufont, 15 .ttf, 3 .tps) are original font artwork/binaries: never commit; provide licensed substitutes or stage from the user's original install for PS4 builds.",
            "For the PS4 port runtime, import the locally extracted matrix into a compact binary/JSON keyed by stable key ids with language index and fallback table; keep full text out of the repo per the no-originals rule unless licensing allows, and never use the iOS port.",
            "Re-run tools/text/localization_inventory.py after any source/font change, compare output SHA-256 to this file, and validate: 17 tables, 15 languages, 1,447 unique keys, 21,705 values, 0 validation issues.",
        ],
        "determinism": "Output has no timestamps or absolute source paths; collections are sorted; font probe runs in a temp directory. Repeated runs with unchanged inputs/script/tooling produce byte-identical JSON (checked by hashing two runs).",
    }

    output = {
        "schema": SCHEMA,
        "task": "b13",
        "summary": summary,
        "languages": languages,
        "tables": tables,
        "namespaces": namespaces,
        "key_index": key_index,
        "fonts": fonts,
        "localization_resources": locres,
        "config": config,
        "reference_scan": {
            "method": "Exact whole-token match of keys and font asset names against ASCII tokens matching [A-Za-z0-9_-]{4,} in raw bytes of every /Game/Bacchus/ .uasset/.umap package in the main IoStore container; self table/package references are tracked then excluded from mappings.",
            "scope": "/Game/Bacchus/ .uasset/.umap packages (chunk type 1) from main IoStore container; not /UINavigation, /Engine, _Fab or PAK binaries",
            **scan,
        },
        "findings": {
            "languages": "15 shipped languages in all 17 DataAssets (1,447 keys each, 21,705 strings total, zero empty values): en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES (table es), es-419, it, pt-BR, pl, tr, th. UI labels SYS_05BTN_LNG_000..140 confirm native display names and order.",
            "tables": "17 DataAssets under /Game/Bacchus/Text; key counts per table: %s." % ", ".join("%s=%d" % (t["table"], t["key_count"]) for t in tables),
            "references": "%d/%d keys have at least one non-self static referencer; %d have at least one non-audio referencer and %d are matched only by audio packages (%d only by a same-named Audio/Voice package). %d keys are table-only (breakdown: %s); non-self pairs=%d (%d audio-token, %d non-audio; by category: %s)." % (
                scan["keys_with_non_self_ref"], scan["keys_total"], scan["keys_with_non_audio_ref"],
                scan["keys_only_audio_token_ref"], scan["keys_only_audio_same_named_ref"], scan["keys_table_only"],
                ", ".join("%s=%d" % (k, v) for k, v in sorted(table_only_breakdown.items())),
                scan["non_self_ref_pairs"], scan["non_self_audio_ref_pairs"], scan["non_self_non_audio_ref_pairs"],
                ", ".join("%s=%d" % (k, v) for k, v in scan["non_self_pairs_by_category"].items())),
            "locres": "Engine.locres v3 covers 13 cultures (66,406 entries each); 3 plugin resources have 12 v1 locres each; 4 locmeta files. These are engine/plugin strings; game narrative lives in the 17 DataAssets.",
            "fonts": "Font_Main and Font_Heading composite fonts map cultures to 24 FontFace assets (18 game + 6 Jupiteroid) through 24 simple Font wrappers; 3 font glow materials; 5 font warmup entries in DefaultGame.ini; 50 PAK font files (32 .ufont, 15 .ttf, 3 .tps).",
            "config": "DefaultGame.ini: InternationalizationPreset=All, 15 CulturesToStage entries matching 15 SupportedLanguages LOCTABLE mappings, LocalizationTargetCatchAllChunkId=0, Text always cooked and Text/OLD never cooked, 115 DemoTextKeys + 21 DemoUnreachableTextKeys, 35 Achievements TROPHY_01..35.",
            "samples": "Samples are limited to <=3 short English strings per table in table records; full text values are intentionally not included in this JSON.",
        },
        "anomalies": anomalies,
        "limitations": limitations,
        "reproduction": reproduction,
        "crosschecks": {
            "achievements_vs_trophy_table": achievement_crosscheck,
            "demo_text_patterns": config["DefaultGame"]["demo"]["text_keys"],
            "demo_unreachable_text_patterns": config["DefaultGame"]["demo"]["unreachable_text_keys"],
            "ui_language_labels": [
                {"key": l["ui_label_key"], "label": l["ui_label"], "culture": l["supported_language_culture"], "id": l["id"]}
                for l in languages
            ],
        },
        "validation": {
            "ok": len(validation_issues) == 0,
            "issues": validation_issues,
            "checks": {
                "tables": len(tables),
                "keys_total": total_keys,
                "value_count_total": summary["entries_all_languages"],
                "languages": len(languages),
                "tables_language_order_uniform": len({tuple(canonical_lang(c) for c in t["languages"]) for t in tables}) == 1,
                "payload_trailing_zero_padding_bytes": sorted(set(t["trailing_zero_padding_bytes"] for t in tables)),
                "payload_trailing_non_zero_bytes": sum(len(bytes.fromhex(t["trailing_bytes_hex"])) - t["trailing_zero_padding_bytes"] for t in tables),
                "all_languages_in_all_tables": all(l["table_coverage_count"] == len(tables) for l in languages),
                "key_duplicates": 0,
                "locres_all_valid": all(r["valid"] for r in locres["locres_files"]),
                "locmeta_all_valid": all(r["valid"] for r in locres["locmeta_files"]),
                "font_probe_failed": probe.get("failed", 0),
                "scan_packages": scan["packages_scanned"],
                "scan_bytes": scan["bytes_scanned"],
                "scan_non_self_pairs": scan["non_self_ref_pairs"],
                "scan_category_sum_equals_non_self_pairs": sum(scan["non_self_pairs_by_category"].values()) == scan["non_self_ref_pairs"],
                "all_keys_found_in_own_table_bytes": len(scan["keys_missing_self_table_ref"]) == 0,
            },
        },
        "locres_coverage_notes": locres_notes,
        "sources": source_files,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(output, ensure_ascii=False, indent=1) + "\n"
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    out_sha = sha256_hex(text.encode("utf-8"))
    print("[b13] wrote %s (%d bytes, sha256=%s) validation_ok=%s issues=%d" % (
        out_path, len(text.encode("utf-8")), out_sha, output["validation"]["ok"], len(validation_issues)), flush=True)
    if validation_issues:
        for issue in validation_issues:
            print("  VALIDATION ISSUE: " + issue, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
