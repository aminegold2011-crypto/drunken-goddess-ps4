"""Deterministic tests for the p07 helper (agent-24) live-capture artifacts.

Covers:

* the UE 5.8 GVAS reader (``tools/rev/p07_agent24_gvas_inspect.py``) on a
  synthetic save built by a minimal writer in this file, so the parser is
  tested even when the raw ``.sav`` files are not present on the machine;
* the committed text-only evidence (``analysis/rev/p07_agent24_saves_parsed.json``
  and ``analysis/rev/p07_agent24_live_evidence.json``) through
  ``tools/rev/p07_agent24_live_validate.py``;
* optional local re-verification against the shipping executable and the raw
  capture artifacts when they exist on the machine.

No game binary or original game file is required by the deterministic tests.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_REV = REPO_ROOT / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p07_agent24_gvas_inspect as gvas  # noqa: E402
import p07_agent24_live_validate as validate  # noqa: E402

EVIDENCE_PATH = REPO_ROOT / "analysis" / "rev" / "p07_agent24_live_evidence.json"
PARSED_PATH = REPO_ROOT / "analysis" / "rev" / "p07_agent24_saves_parsed.json"
REPORT_PATH = REPO_ROOT / "reports" / "helpers" / "p07-agent-24.md"


# --------------------------------------------------------------------------- #
# Synthetic GVAS writer (test-only) mirroring the layout read by the parser.
# --------------------------------------------------------------------------- #
def fstring(text: str) -> bytes:
    raw = text.encode("ascii") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def tree(type_name: str, children=()) -> bytes:
    out = fstring(type_name) + struct.pack("<i", len(children))
    for child in children:
        out += child
    return out


def prop(name: str, type_tree: bytes, payload: bytes, flags: int = 0) -> bytes:
    return fstring(name) + type_tree + struct.pack("<i", len(payload)) + bytes([flags]) + payload


INT_TREE = tree("IntProperty")
BOOL_TREE = tree("BoolProperty")
STR_TREE = tree("StrProperty")


def int_prop(name: str, value: int) -> bytes:
    return prop(name, INT_TREE, struct.pack("<i", value))


def bool_prop(name: str, value: bool) -> bytes:
    return prop(name, BOOL_TREE, b"", 0x10 if value else 0x00)


def str_prop(name: str, value: str) -> bytes:
    return prop(name, STR_TREE, fstring(value))


def int_array_prop(name: str, values) -> bytes:
    payload = struct.pack("<i", len(values)) + b"".join(struct.pack("<i", v) for v in values)
    return prop(name, tree("ArrayProperty", [INT_TREE]), payload)


def name_array_prop(name: str, values) -> bytes:
    payload = struct.pack("<i", len(values)) + b"".join(fstring(v) for v in values)
    return prop(name, tree("ArrayProperty", [tree("NameProperty")]), payload)


def int_map_prop(name: str, pairs) -> bytes:
    payload = struct.pack("<II", 0, len(pairs)) + b"".join(struct.pack("<ii", k, v) for k, v in pairs)
    return prop(name, tree("MapProperty", [INT_TREE, INT_TREE]), payload)


def struct_tree(name: str, package: str | None = None) -> bytes:
    children = [tree(name)]
    if package is not None:
        children.append(tree(package))
    return tree("StructProperty", children)


def datetime_prop(name: str, ticks: int) -> bytes:
    return prop(name, struct_tree("DateTime"), struct.pack("<q", ticks), flags=0x08)


def struct_prop(name: str, struct_name: str, package: str, body_props: list[bytes]) -> bytes:
    payload = b"".join(body_props) + fstring("None")
    return prop(name, struct_tree(struct_name, package), payload)


def struct_array_prop(name: str, struct_name: str, package: str, elements: list[list[bytes]]) -> bytes:
    payload = struct.pack("<i", len(elements))
    for element in elements:
        payload += b"".join(element) + fstring("None")
    inner = tree("StructProperty", [tree(struct_name), tree(package)])
    return prop(name, tree("ArrayProperty", [inner]), payload)


def build_synthetic_gvas() -> bytes:
    props = b"".join(
        [
            int_prop("SaveDataVersion", 19),
            bool_prop("bHasWonAgainstFam", True),
            bool_prop("bNotYetSeen", False),
            str_prop("CultureName", "en"),
            int_array_prop("UnlockedDrinkIDs", [10, 20]),
            name_array_prop("Tags", ["Alpha", "Beta"]),
            int_map_prop("SeenSkillRanks", [(1, 0), (2, 0), (3, 5)]),
            datetime_prop("LastSavedTime", 639342132115460000),
            struct_prop(
                "SearchState",
                "BCS_SearchSaveState",
                "/Script/Bacchus",
                [
                    bool_prop("bInProgress", True),
                    int_prop("PlayerAlcohol", 6),
                    struct_array_prop(
                        "SoulAssignments",
                        "BCS_SoulAssignment",
                        "/Script/Bacchus",
                        [
                            [str_prop("SpotName", "PaintingLeft"), str_prop("SoulID", "SOULS_COMMON_DRUNKARD01")],
                            [str_prop("SpotName", "Gramophone"), str_prop("SoulID", "SOULS_UNIQUE_WRATH01")],
                        ],
                    ),
                ],
            ),
        ]
    )
    header = b"GVAS" + struct.pack("<I", 3) + b"\x00" * 12
    class_fstring = fstring("/Script/Bacchus.BCS_SaveGame")
    return header + class_fstring + b"\x00" + props + fstring("None") + struct.pack("<I", 0)


# --------------------------------------------------------------------------- #
# Parser unit tests
# --------------------------------------------------------------------------- #
def test_synthetic_gvas_round_trip():
    data = build_synthetic_gvas()
    parsed = gvas.parse_gvas(data)
    assert parsed["gvas_file_version"] == 3
    assert parsed["save_class"] == "/Script/Bacchus.BCS_SaveGame"
    assert parsed["post_class_byte"] == 0
    assert parsed["footer_hex"] == "00000000"
    assert parsed["bytes"] == len(data)
    assert parsed["sha256"] == gvas.hashlib.sha256(data).hexdigest()
    assert parsed["property_order"] == [
        "SaveDataVersion",
        "bHasWonAgainstFam",
        "bNotYetSeen",
        "CultureName",
        "UnlockedDrinkIDs",
        "Tags",
        "SeenSkillRanks",
        "LastSavedTime",
        "SearchState",
    ]
    p = parsed["properties"]
    assert p["SaveDataVersion"] == 19
    assert p["bHasWonAgainstFam"] is True
    assert p["bNotYetSeen"] is False
    assert p["CultureName"] == "en"
    assert p["UnlockedDrinkIDs"] == [10, 20]
    assert p["Tags"] == ["Alpha", "Beta"]
    assert p["SeenSkillRanks"] == {"1": 0, "2": 0, "3": 5}
    assert p["LastSavedTime"] == {"ticks": 639342132115460000, "utc": "2026-12-30T07:40:11.546000Z"}
    ss = p["SearchState"]
    assert ss["bInProgress"] is True
    assert ss["PlayerAlcohol"] == 6
    assert ss["SoulAssignments"] == [
        {"SpotName": "PaintingLeft", "SoulID": "SOULS_COMMON_DRUNKARD01"},
        {"SpotName": "Gramophone", "SoulID": "SOULS_UNIQUE_WRATH01"},
    ]


def test_parser_rejects_bad_magic():
    with pytest.raises(gvas.GvasError):
        gvas.parse_gvas(b"NOPE" + b"\x00" * 32)


def test_parser_rejects_missing_script_class():
    data = b"GVAS" + struct.pack("<I", 3) + b"\x00" * 16 + b"no class here"
    with pytest.raises(gvas.GvasError):
        gvas.parse_gvas(data)


def test_parser_rejects_trailing_bytes():
    data = build_synthetic_gvas() + b"\x01"
    with pytest.raises(gvas.GvasError):
        gvas.parse_gvas(data)


def test_parser_rejects_truncated_payload():
    data = build_synthetic_gvas()
    with pytest.raises(gvas.GvasError):
        gvas.parse_gvas(data[:-12])


def test_parser_rejects_bad_footer():
    data = build_synthetic_gvas()
    assert data[-4:] == b"\x00\x00\x00\x00"
    bad = data[:-4] + b"\x00\x00\x00\x01"
    with pytest.raises(gvas.GvasError):
        gvas.parse_gvas(bad)


# --------------------------------------------------------------------------- #
# Committed artifact invariants
# --------------------------------------------------------------------------- #
def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _portable_summary():
    ev = _load(EVIDENCE_PATH)
    parsed = _load(PARSED_PATH)
    return validate.run_validation(
        ev, parsed, exe_path=None, sav_dir=None, shots_dir=None, repo_root=REPO_ROOT
    )


def test_portable_validation_passes():
    summary = _portable_summary()
    assert summary["ok"] is True, summary["failed_checks"]
    assert summary["failed"] == 0
    assert summary["total"] >= 280
    # exe byte verification, raw sav verification and raw shot verification skip
    assert summary["skipped"] == 3, summary["skips"]
    assert summary["groups"]["saves"]["failed"] == 0
    assert summary["groups"]["bonus"]["failed"] == 0
    assert summary["groups"]["coins"]["failed"] == 0
    assert summary["groups"]["level"]["failed"] == 0
    assert summary["groups"]["timeline"]["failed"] == 0


def test_committed_evidence_files_are_text_only_and_small():
    for path in (EVIDENCE_PATH, PARSED_PATH):
        assert path.is_file()
        assert path.suffix == ".json"
        assert path.stat().st_size < 512 * 1024
        # pure ASCII text (ensure_ascii=True writing)
        path.read_text(encoding="ascii")


def test_saves_evidence_has_no_invented_fields():
    parsed = _load(PARSED_PATH)
    assert sorted(parsed["files"]) == [
        "GameData_0740.sav",
        "GameData_after_level.sav",
        "GameData_current.sav",
        "SystemData_0738.sav",
    ]
    for name, entry in parsed["files"].items():
        keys = list(validate.walk_keys(entry["properties"]))
        for forbidden in validate.FORBIDDEN_SAVE_KEYS:
            assert forbidden not in keys, (name, forbidden)
    current = parsed["files"]["GameData_current.sav"]["properties"]
    assert current["Coins"] == 304
    assert current["TotalXP"] == 26
    assert current["ClearRoundIndex"] == 1
    assert current["EachRoundWinCounts"] == {"1": 1}
    assert current["SearchState"]["PlayerAlcohol"] == 6
    initial = parsed["files"]["GameData_0740.sav"]["properties"]
    assert initial["Coins"] == 100
    assert initial["AlcoholMax"] == 15


def test_challenge_bonus_live_vectors():
    ev = _load(EVIDENCE_PATH)
    panels = {p["shot"]: p for p in ev["observations"]["challenge_bonus_panels"]}
    expected = {
        25: ([5, 1, 1], 7, 10),
        31: ([5, 1, 1], 7, 10),
        61: ([9, 9, 5], 23, 34),
        76: ([5, 5, 1], 11, 16),
        84: ([5, 5, 1], 11, 16),
    }
    assert set(panels) == set(expected)
    for shot, (hand, base, bonus) in expected.items():
        p = panels[shot]
        assert p["hand"] == hand
        assert p["base_score"] == base
        assert p["displayed_bonus"] == bonus
        assert p["type_bonus"] == 1.5 and p["house_special"] == 0
        assert p["displayed_bonus"] == int(p["base_score"] * 1.5)
        assert p["displayed_bonus"] != int(p["base_score"] * 1.5 + 0.5)
        comp = validate.recompute_deck_bonus(hand, 0)
        assert comp["formula_bonus"] == bonus
        assert comp["round_half_up_bonus"] == bonus + 1

    matched = ev["observations"]["matched_coin_deltas"]
    assert [(m["panel_shot"], m["panel_id"], m["delta"]) for m in matched] == [
        (25, "P1", 10),
        (76, "P4", 16),
    ]


def test_coin_timeline_deltas():
    ev = _load(EVIDENCE_PATH)
    tl = ev["observations"]["coin_timeline"]
    values = [e["coins"] for e in tl]
    assert values == [100, 100, 110, 120, 120, 130, 228, 228, 244, 244, 264, 304, 304, 304, 304, 304]
    unresolved = [(e["shot"], e["next_shot"], e["delta_to_next"]) for e in tl if e.get("delta_class") == "unresolved"]
    assert unresolved == [(61, 75, 98), (82, 84, 20), (84, 94, 40)]
    assert sum(e["delta_to_next"] for e in tl[:-1]) == 204


def test_level_and_xp_alignment():
    ev = _load(EVIDENCE_PATH)
    parsed = _load(PARSED_PATH)
    xp = parsed["files"]["GameData_after_level.sav"]["properties"]["TotalXP"]
    assert xp == 26
    assert validate.level_for_xp(xp) == 1
    assert validate.level_bar_text(xp) == "26/30"
    ls = ev["observations"]["level_screen"]
    assert ls["mid_animation"]["bar_text"] == "15/30"
    assert ls["settled"]["bar_text"] == "26/30"
    assert ls["settled"]["level_text"] == "LEVEL 1 /20"
    assert ev["observations"]["pause_menu"]["bar_text"] == "26/30"
    assert ev["observations"]["pause_menu"]["coins"] == 304
    assert ev["observations"]["difficulty_screen"]["xp_progress"]["text"] == "0 /30"
    # Normal first boundary 30 (Hard would be 33): 26 is below both, but 29->30
    # crosses only on the Normal table.
    assert validate.level_for_xp(29) == 1
    assert validate.level_for_xp(30) == 2
    assert validate.HARD_XP_FIRST_BOUNDARIES[1] == 33


def test_owner_discrepancies_recorded():
    ev = _load(EVIDENCE_PATH)
    discs = {d["field"]: d for d in ev["owner_cross_check"]["discrepancies"]}
    assert set(discs) == {"InitialCoins / starting Coins", "InitialAlcoholMax / Max Intoxication"}
    assert "300" in discs["InitialCoins / starting Coins"]["owner_claim"]
    assert "100" in discs["InitialCoins / starting Coins"]["live_observation"]
    assert "14" in discs["InitialAlcoholMax / Max Intoxication"]["owner_claim"]
    assert "15" in discs["InitialAlcoholMax / Max Intoxication"]["live_observation"]


def test_exe_anchor_records():
    ev = _load(EVIDENCE_PATH)
    anchors = ev["exe_anchors"]["anchors"]
    assert len(anchors) == 12
    by_name = {a["name"]: a for a in anchors}
    assert by_name["CalcDrinkDeckBonus"]["va"] == "0x144decde0"
    assert by_name["MakeSignedNumberText"]["va"] == "0x144e57270"
    assert by_name["MainGameRule_ctor"]["va"] == "0x144de7ff0"
    for a in anchors:
        assert a["section"] == ".text"
        assert len(a["entry24_hex"]) == 48


# --------------------------------------------------------------------------- #
# Report gate
# --------------------------------------------------------------------------- #
def test_report_has_required_sections_and_no_unchecked_boxes():
    assert REPORT_PATH.is_file()
    text = REPORT_PATH.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) >= 400
    for heading in ("## Summary", "## Findings", "## Changes", "## Verification", "## Handoff / Next steps"):
        assert heading in text, heading
    assert "- [ ]" not in text


# --------------------------------------------------------------------------- #
# Optional local verification (skipped when artifacts are absent)
# --------------------------------------------------------------------------- #
def test_full_local_validation_if_artifacts_present():
    exe = validate.DEFAULT_EXE if validate.DEFAULT_EXE.is_file() else None
    sav_dir = validate.DEFAULT_SAV_DIR if validate.DEFAULT_SAV_DIR.is_dir() else None
    shots_dir = validate.DEFAULT_SHOTS_DIR if validate.DEFAULT_SHOTS_DIR.is_dir() else None
    if exe is None and sav_dir is None and shots_dir is None:
        pytest.skip("shipping exe and raw capture artifacts not present on this machine")
    ev = _load(EVIDENCE_PATH)
    parsed = _load(PARSED_PATH)
    summary = validate.run_validation(
        ev, parsed, exe_path=exe, sav_dir=sav_dir, shots_dir=shots_dir, repo_root=REPO_ROOT
    )
    assert summary["ok"] is True, summary["failed_checks"]
    assert summary["failed"] == 0
    if exe is not None:
        assert summary["groups"]["anchors"]["passed"] == 22
    if sav_dir is not None and shots_dir is not None and exe is not None:
        assert summary["skipped"] == 0
        # raw sav parse equality + 4 raw sav hashes + challenge_bonus_live.png
        # + 133 PNGs + trace/env/run_config = 10 raw checks
        assert summary["groups"]["raw"]["passed"] == 10
