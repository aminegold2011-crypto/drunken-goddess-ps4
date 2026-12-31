#!/usr/bin/env python3
"""Deterministic generator for p12 save-format test vectors.

Task p12 (agent-52).  Builds every vector under ``tests/gameplay/save_vectors/``
using the independent Python codec in ``tools/gameplay/bcs_save_codec.py`` and
writes ``manifest.json`` with byte sizes, SHA-256 hashes, provenance and
descriptions.

Usage (from repo root)::

    python tools/gameplay/gen_save_vectors.py --write
    python tools/gameplay/gen_save_vectors.py --check

The 11 recovered-spec ``.sav`` vectors are pinned to the SHA-256 hashes of the
original-build captures / p73 reference fixtures; ``--check`` fails if the p12
codec output differs from those pinned hashes.  The 4 settings ``.ini`` vectors
and the 5 additional p12 ``.sav`` vectors are synthetic (constructed from the
recovered grammar / labelled hypotheses); their hashes are pinned in the
generated ``manifest.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bcs_save_codec as C  # noqa: E402

REPO_ROOT = HERE.parent.parent
DEFAULT_DIR = REPO_ROOT / "tests" / "gameplay" / "save_vectors"

# Pinned hashes for the 11 recovered-spec .sav vectors.  These are the hashes
# independently re-derived by p12 from the committed raw bytes of
# origin/agent-51/p73 src/save/tests/fixtures and match the original-build
# captures listed in the p73 evidence log (8/11 byte-identical to captures,
# 3 synthetic variants).
PINNED_SPEC_HASHES: dict[str, tuple[str, int]] = {
    "bcs_savegame_default.sav": (
        "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2", 1763),
    "bcs_savegame_scalars.sav": (
        "1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be", 2327),
    "bcs_savegame_search_state.sav": (
        "f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce", 2208),
    "bcs_savegame_soul_array.sav": (
        "6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e", 2107),
    "bcs_savegame_map_int_int.sav": (
        "a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4", 1924),
    "bcs_savegame_map_name_int.sav": (
        "128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e", 1876),
    "bcs_savegame_unknown_field.sav": (
        "18063dfa9c5b2ffd0186a548e32919bc62aa7f29e086c0e446926fc7d4218b0c", 1804),
    "bcs_savegame_future_data_version.sav": (
        "908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343", 1812),
    "bcs_savegame_file_version4.sav": (
        "37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de", 1763),
    "bcs_system_default.sav": (
        "4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a", 1769),
    "bcs_system_culture.sav": (
        "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071", 1869),
}

# Provenance labels for the recovered-spec vectors (from the p73 capture log).
SPEC_PROVENANCE: dict[str, tuple[str, str]] = {
    "bcs_savegame_default.sav": (
        "capture-identical",
        "BCS_SaveGame default (0 properties); matches original-build captures "
        "(probe_out default/bcs_savegame_default*.sav, 35 files)",
    ),
    "bcs_savegame_scalars.sav": (
        "capture-identical",
        "Int/Bool/Array<Int>/Enum<Difficulty>/DateTime coverage; matches "
        "original captures bcs_savegame_scalars.sav, reloaded_scalars.sav",
    ),
    "bcs_savegame_search_state.sav": (
        "capture-identical",
        "Nested BCS_SearchSaveState (bInProgress/PlayerAlcohol/FamAlcohol/"
        "MaxSearchCount, default bWin omitted); matches bcs_savegame_struct.sav, "
        "bcs_savegame_name0.sav",
    ),
    "bcs_savegame_soul_array.sav": (
        "capture-identical",
        "Array<BCS_SearchSavedSoulAssignment> element emitting all default "
        "fields; matches m_v_arrstruct_a3.sav",
    ),
    "bcs_savegame_map_int_int.sav": (
        "capture-identical",
        "Map<Int,Int> EachRoundWinCounts [(1,10),(2,20)]; matches "
        "map3_a_map_2pairs.sav, p31_b_map_reload.sav",
    ),
    "bcs_savegame_map_name_int.sav": (
        "capture-identical",
        "Map<Name,Int> AcquiredSoulCounts [(SoulABC,3)]; matches "
        "p31_a_name_int_map.sav",
    ),
    "bcs_savegame_unknown_field.sav": (
        "synthetic",
        "Forward unknown BoolProperty FutureFlag=true in BCS_SaveGame; "
        "preserved verbatim by typed loader (matches 0 captures)",
    ),
    "bcs_savegame_future_data_version.sav": (
        "synthetic",
        "BCS_SaveGame SaveDataVersion=4; generic parse OK, typed load refuses "
        "UNSUPPORTED_VERSION (matches 0 captures)",
    ),
    "bcs_savegame_file_version4.sav": (
        "synthetic",
        "BCS_SaveGame default body with header FileVersion=4; strict policy "
        "refuses, tolerant policy parses (matches 0 captures)",
    ),
    "bcs_system_default.sav": (
        "capture-identical",
        "BCS_SystemSaveGame default (0 properties); matches "
        "BCS_SystemSaveGame_default2.sav",
    ),
    "bcs_system_culture.sav": (
        "capture-identical",
        "BCS_SystemSaveGame SaveDataVersion=3 CultureName=en-US; matches "
        "p31_i_system_class.sav, systemsave_culture.sav",
    ),
}


def _set_values(class_name: str, **kwargs):
    tf = C.new_typed_file(class_name)
    for key, value in kwargs.items():
        if key not in tf.values:
            raise KeyError(key)
        tf.values[key] = value
    return tf


def _search_state(**kwargs) -> C.StructValue:
    state = C.default_struct_value("BCS_SearchSaveState")
    for key, value in kwargs.items():
        if key == "unknown":
            state.unknown = list(value)
        elif key in state.values:
            state.values[key] = value
        else:
            raise KeyError(key)
    return state


def _soul(spot: str, soul_id: str) -> C.StructValue:
    return C.StructValue({"SpotName": spot, "SoulID": soul_id}, [])


def _rabbit(spot: str, memo: str, found: bool) -> C.StructValue:
    return C.StructValue({"SpotName": spot, "MemoID": memo, "bFound": found}, [])


def _raw_property(name: str, type_tree: C.TypeNode, payload: bytes, tag: int = 0) -> C.GvasProperty:
    return C.GvasProperty(
        name=C.FString.from_text(name),
        type_tree=type_tree,
        size=len(payload),
        tag=tag,
        payload=payload,
    )


def _leaf_tree(name: str) -> C.TypeNode:
    return C.TypeNode(C.FString.from_text(name), [])


def build_vectors() -> dict[str, tuple[bytes, str, str]]:
    """Return name -> (bytes, provenance, description)."""
    out: dict[str, tuple[bytes, str, str]] = {}

    def add(name: str, data: bytes, provenance: str, description: str) -> None:
        out[name] = (data, provenance, description)

    # ---- recovered-spec .sav vectors (pinned to capture hashes) ----------
    add("bcs_savegame_default.sav",
        C.save_typed(C.new_typed_file(C.CLASS_SAVEGAME)), *SPEC_PROVENANCE["bcs_savegame_default.sav"])

    tf = C.new_typed_file(C.CLASS_SAVEGAME)
    tf.header.file_version = 4
    add("bcs_savegame_file_version4.sav", C.save_typed(tf), *SPEC_PROVENANCE["bcs_savegame_file_version4.sav"])

    # SaveDataVersion=4 is refused by the typed writer, so build it generically.
    future_default_header = C.default_header(C.CLASS_SAVEGAME)
    future_doc = C.GvasDocument(
        header=future_default_header,
        class_leading_byte=0,
        properties=[C.GvasProperty.make("SaveDataVersion", C.DESC_INT, 0x00, struct.pack("<i", 4))],
        trailer=b"\x00\x00\x00\x00",
    )
    add("bcs_savegame_future_data_version.sav",
        C.serialize_gvas(future_doc), *SPEC_PROVENANCE["bcs_savegame_future_data_version.sav"])

    scalars = _set_values(
        C.CLASS_SAVEGAME,
        SaveDataVersion=3,
        ClearRoundIndex=7,
        GameLevel=4,
        LevelWinCount=9,
        bChallengeBattleUsesLevel4=True,
        UnlockedDrinkIDs=[1, 2, 3],
        Difficulty="Hard",
        LastSavedTime=0x0123456789ABCDEF,
    )
    add("bcs_savegame_scalars.sav", C.save_typed(scalars), *SPEC_PROVENANCE["bcs_savegame_scalars.sav"])

    search = _set_values(
        C.CLASS_SAVEGAME,
        ClearRoundIndex=7,
        bChallengeBattleUsesLevel4=True,
        bHasAcquiredRabbitMemo=True,
        SearchState=_search_state(bInProgress=True, PlayerAlcohol=15, FamAlcohol=20, MaxSearchCount=5),
    )
    add("bcs_savegame_search_state.sav", C.save_typed(search), *SPEC_PROVENANCE["bcs_savegame_search_state.sav"])

    soul_array = _set_values(
        C.CLASS_SAVEGAME,
        SearchState=_search_state(SoulAssignments=[_soul("None", "None")]),
    )
    add("bcs_savegame_soul_array.sav", C.save_typed(soul_array), *SPEC_PROVENANCE["bcs_savegame_soul_array.sav"])

    map_int_int = _set_values(
        C.CLASS_SAVEGAME,
        ClearRoundIndex=42,
        EachRoundWinCounts={1: 10, 2: 20},
    )
    add("bcs_savegame_map_int_int.sav", C.save_typed(map_int_int), *SPEC_PROVENANCE["bcs_savegame_map_int_int.sav"])

    map_name_int = _set_values(C.CLASS_SAVEGAME, AcquiredSoulCounts={"SoulABC": 3})
    add("bcs_savegame_map_name_int.sav", C.save_typed(map_name_int), *SPEC_PROVENANCE["bcs_savegame_map_name_int.sav"])

    unknown_field = _set_values(C.CLASS_SAVEGAME)
    unknown_field.unknown_properties = [C.GvasProperty.make("FutureFlag", C.DESC_BOOL, 0x10, b"")]
    add("bcs_savegame_unknown_field.sav", C.save_typed(unknown_field), *SPEC_PROVENANCE["bcs_savegame_unknown_field.sav"])

    add("bcs_system_default.sav",
        C.save_typed(C.new_typed_file(C.CLASS_SYSTEM_SAVEGAME)), *SPEC_PROVENANCE["bcs_system_default.sav"])

    system_culture = _set_values(C.CLASS_SYSTEM_SAVEGAME, SaveDataVersion=3, CultureName="en-US")
    add("bcs_system_culture.sav", C.save_typed(system_culture), *SPEC_PROVENANCE["bcs_system_culture.sav"])

    # ---- p12 synthetic .sav vectors --------------------------------------
    populated_search = _set_values(
        C.CLASS_SAVEGAME,
        SaveDataVersion=3,
        Coins=1250,
        SearchState=_search_state(
            bInProgress=True,
            bWin=False,  # non-default: default is true, so Bool tag 0x00 is emitted
            PlayerAlcohol=7,
            FamAlcohol=3,
            RemainingSearchCount=2,
            MaxSearchCount=3,
            SoulAssignments=[_soul("Spot0", "SoulA"), _soul("None", "None")],
            RabbitSpotName="Spot1",
            bRabbitFound=True,
            RabbitAssignments=[
                _rabbit("Spot0", "MemoA", True),
                _rabbit("None", "None", False),
            ],
            bFamRoomDocumentsRead=True,
            bBarDrinkUsed=True,
        ),
    )
    add("p12_savegame_search_populated.sav", C.save_typed(populated_search), "synthetic",
        "Populated BCS_SearchSaveState incl. non-default bWin=false, two soul and two "
        "rabbit struct-array elements (all fields emitted), RabbitSpotName=Spot1")

    utf16_system = _set_values(C.CLASS_SYSTEM_SAVEGAME, SaveDataVersion=3, CultureName="日本語")
    add("p12_system_utf16.sav", C.save_typed(utf16_system), "synthetic",
        "BCS_SystemSaveGame CultureName non-ASCII (UTF-16LE FString, negative length)")

    settings_gvas = _set_values(
        C.CLASS_GAME_USER_SETTINGS,
        TextSpeedType="Maximum",
        SoundVolumeMaster=80,
        bSpecialScreenEffect=False,
        SearchFieldOfView=95,
        bInvertLookYMouse=True,
        MoveKeyPreset="IJKL",
        BorderlessRenderResolution=(1280, 720),
        DialogueTextSpeedScale=1.25,
        bDialogueIgnoreUserTextSpeed=True,
        bMoveKeyPresetInitialized=False,
    )
    add("p12_settings_gvas_nondefault.sav", C.save_typed(settings_gvas), "synthetic",
        "BCS_GameUserSettings GVAS view with non-default enum/ints/bools/Name/IntPoint "
        "(tag 0x08)/Float (1.25) and BoolTag false for default-true bSpecialScreenEffect")

    forward = _set_values(C.CLASS_SAVEGAME, SaveDataVersion=3, Coins=123)
    forward.values["SearchState"] = _search_state(
        bInProgress=True,
        unknown=[C.GvasProperty.make("FutureNested", C.DESC_INT, 0x00, struct.pack("<i", 77))],
    )
    forward.unknown_properties = [
        _raw_property("FutureByte", _leaf_tree("Int8Property"), b"\x7f"),
        _raw_property(
            "FutureStruct",
            C.TypeNode(
                C.FString.from_text("StructProperty"),
                [
                    C.TypeNode(
                        C.FString.from_text("Guid"),
                        [C.TypeNode(C.FString.from_text(C.COREUOBJECT_PACKAGE), [])],
                    )
                ],
            ),
            bytes(range(16)),
        ),
    ]
    add("p12_savegame_forward_props.sav", C.save_typed(forward), "synthetic",
        "Forward unknown properties at top level (Int8Property FutureByte, StructProperty "
        "FutureStruct/Guid) and nested in SearchState (FutureNested); all preserved verbatim")

    # FileVersion=2 legacy marker: loader takes the <3 branch; host refuses.
    legacy_v2 = b"GVAS" + struct.pack("<i", 2) + struct.pack("<i", 504) + b"\x00" * 32
    add("p12_file_version2.sav", legacy_v2, "synthetic",
        "Legacy FileVersion=2 stream marker (not used by the shipping writer); refused "
        "UNSUPPORTED_VERSION under both policies")

    # ---- settings .ini vectors -------------------------------------------
    full_lines = [
        "; Synthetic p12 vector: GameUserSettings.ini layout with observed BCS keys.",
        "# comment with '#' is accepted by the lossless parser",
        "[ScalabilityGroups]",
        "sg.ResolutionQuality=100",
        "sg.ViewDistanceQuality=3",
        "",
        "[/Script/Bacchus.BCS_GameUserSettings]",
        "TextSpeedType=EBCS_TextSpeedType_Maximum",
        "SoundVolumeMaster=80",
        "SoundVolumeBGM=70",
        "SoundVolumeSE=60",
        "SoundVolumeVoice=90",
        "LookSensitivityMouse=4",
        "LookSensitivityGamepad=5",
        "bSpecialScreenEffect=False",
        "SearchFieldOfView=95",
        "SearchMoveSpeedPercent=120",
        "bInvertLookYMouse=True",
        "bInvertLookYGamepad=True",
        "MoveKeyPreset=IJKL",
        "BorderlessRenderResolution=(X=1280,Y=720)",
        "bBacchusDefaultsApplied=True",
        "bMoveKeyPresetInitialized=True",
        "bUseVSync=True",
        "ResolutionSizeX=1280",
        "FullscreenMode=1",
        "",
        "[/Script/Engine.GameUserSettings]",
        "bUseDesiredScreenHeight=False",
        "",
        "[/Script/Bacchus.BCS_UserSettingsSubsystem]",
        "LastWindowTitle=Drunken Goddess Reflux",
    ]
    add("p12_settings_full.ini",
        ("\r\n".join(full_lines) + "\r\n").encode("utf-8"), "synthetic",
        "CRLF INI: 4 sections, 16 observed BCS keys (non-default values) + 3 inherited "
        "engine keys inside the BCS section + ScalabilityGroups/Engine/Subsystem sections")

    gvas_keys_lines = [
        "[/Script/Bacchus.BCS_GameUserSettings]",
        "TextSpeedType=EBCS_TextSpeedType_Fast",
        "DialogueTextSpeedScale=0.750000",
        "bDialogueIgnoreUserTextSpeed=True",
    ]
    add("p12_settings_gvas_keys.ini",
        ("\n".join(gvas_keys_lines) + "\n").encode("utf-8"), "synthetic",
        "LF INI: BCS section carrying the two GVAS-only keys (DialogueTextSpeedScale, "
        "bDialogueIgnoreUserTextSpeed) plus TextSpeedType")

    minimal_lines = [
        "[/Script/Bacchus.BCS_GameUserSettings]",
        "TextSpeedType=EBCS_TextSpeedType_Slow",
        "SoundVolumeMaster=55",
        "bSpecialScreenEffect=True",
    ]
    add("p12_settings_minimal.ini",
        ("\n".join(minimal_lines) + "\n").encode("utf-8"), "synthetic",
        "LF INI: BCS section with 3 keys; remaining keys default")

    malformed_lines = [
        "[ScalabilityGroups]",
        "sg.ResolutionQuality=100",
        "this line has no equals sign",
    ]
    add("p12_settings_malformed.ini",
        ("\n".join(malformed_lines) + "\n").encode("utf-8"), "synthetic",
        "LF INI: malformed line at 1-based line 3; strict parser rejects PARSE_ERROR")

    return out


def build_manifest(vectors: dict[str, tuple[bytes, str, str]]) -> dict:
    files = []
    for name in sorted(vectors):
        data, provenance, description = vectors[name]
        files.append(
            {
                "name": name,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "provenance": provenance,
                "description": description,
            }
        )
    return {
        "task": "p12",
        "agent": 52,
        "generator": "tools/gameplay/gen_save_vectors.py",
        "codec": "tools/gameplay/bcs_save_codec.py",
        "note": (
            "All 16 .sav vectors are regenerated byte-for-byte from the recovered grammar by the "
            "p12 Python codec. 8 of the 11 recovered-spec .sav vectors are byte-identical to "
            "original-build probe captures (pinned SHA-256); the 3 spec variants, the 5 p12 .sav "
            "vectors and the 4 p12 .ini vectors are synthetic. No original game binary or media "
            "is included."
        ),
        "files": files,
    }


def manifest_bytes(manifest: dict) -> bytes:
    return (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write vectors + manifest.json")
    mode.add_argument("--check", action="store_true", help="verify committed vectors against generator")
    parser.add_argument("--dir", default=str(DEFAULT_DIR))
    args = parser.parse_args(argv)
    out_dir = Path(args.dir)

    vectors = build_vectors()
    failures: list[str] = []

    for name, (sha, size) in PINNED_SPEC_HASHES.items():
        data = vectors[name][0]
        actual = hashlib.sha256(data).hexdigest()
        if actual != sha or len(data) != size:
            failures.append(
                f"{name}: generated {len(data)} B sha256 {actual} != pinned {size} B {sha}"
            )

    manifest = build_manifest(vectors)
    mbytes = manifest_bytes(manifest)

    if args.write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, (data, _, _) in vectors.items():
            (out_dir / name).write_bytes(data)
        (out_dir / "manifest.json").write_bytes(mbytes)
        total = sum(len(v[0]) for v in vectors.values())
        print(f"wrote {len(vectors)} vectors + manifest.json to {out_dir} ({total} bytes)")
        for name in sorted(vectors):
            data = vectors[name][0]
            print(f"  {name}: {len(data)} B {hashlib.sha256(data).hexdigest()}")
        if failures:
            for f in failures:
                print(f"PINNED_HASH_FAIL {f}")
            return 1
        return 0

    # --check
    if not out_dir.is_dir():
        print(f"missing vector directory {out_dir}")
        return 1
    present = {p.name for p in out_dir.iterdir() if p.is_file()}
    expected_names = set(vectors) | {"manifest.json"}
    for extra in sorted(present - expected_names):
        failures.append(f"unexpected file in vector dir: {extra}")
    for name in sorted(expected_names - present):
        failures.append(f"missing file: {name}")
    for name, (data, _, _) in vectors.items():
        path = out_dir / name
        if path.is_file():
            actual = path.read_bytes()
            if actual != data:
                failures.append(
                    f"{name}: on-disk {len(actual)} B sha256 "
                    f"{hashlib.sha256(actual).hexdigest()} != generated {len(data)} B "
                    f"{hashlib.sha256(data).hexdigest()}"
                )
    mpath = out_dir / "manifest.json"
    if mpath.is_file() and mpath.read_bytes() != mbytes:
        failures.append("manifest.json differs from regenerated manifest")
    if failures:
        for f in failures:
            print(f"FAIL {f}")
        print(f"{len(vectors)} vectors checked, {len(failures)} failure(s)")
        return 1
    print(f"{len(vectors)} vectors + manifest.json checked, 0 failure(s), "
          f"pinned spec hashes {len(PINNED_SPEC_HASHES)}/{len(PINNED_SPEC_HASHES)} match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
