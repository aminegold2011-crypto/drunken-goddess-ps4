#!/usr/bin/env python3
"""Deterministic fixture generator/checker for the recovered BCS save layer.

Targets src/save/tests/fixtures (task p73).  Every fixture is built from the
recovered UE 5.8 GVAS grammar and the BCS_* class schemas; no original game
files, probe captures or binary blobs are read by this script.

Fixtures
--------
11 GVAS ``.sav`` files:
  bcs_savegame_default.sav            zero-property BCS_SaveGame (class default)
  bcs_savegame_scalars.sav            ints/bool/int-array/enum/DateTime tags
  bcs_savegame_search_state.sav       BCS_SearchSaveState nested struct
  bcs_savegame_soul_array.sav         SoulAssignments array-of-struct element
  bcs_savegame_map_int_int.sav        MapProperty<IntProperty,IntProperty>
  bcs_savegame_map_name_int.sav       MapProperty<NameProperty,IntProperty>
  bcs_savegame_unknown_field.sav      forward BoolProperty FutureFlag
  bcs_savegame_future_data_version.sav  SaveDataVersion=4 (host accepts/preserves; strict-only refusal)
  bcs_savegame_file_version4.sav      FileVersion=4 (tolerant loader accepts; strict parse_gvas refuses)
  bcs_system_default.sav              zero-property BCS_SystemSaveGame
  bcs_system_culture.sav              SaveDataVersion + CultureName="en-US"
3 INI files:
  game_user_settings.ini              CRLF, 4 sections, observed key layout
  game_user_settings_minimal.ini      LF, BCS section with 3 keys
  game_user_settings_corrupt.ini      LF, malformed line for strict parser

Provenance (verified by SHA-256 against probe_out/*.sav from the original
shipping build; see docs/gameplay/save_format_host.md):
  * 8 .sav fixtures are byte-identical to original-build captures:
    default (35 matching captures incl. bcs_savegame_default.sav),
    scalars (reloaded_scalars.sav), map_int_int (p31_b_map_reload.sav),
    map_name_int (p31_a_name_int_map.sav), search_state
    (bcs_savegame_struct.sav), soul_array (m_v_arrstruct_a3.sav),
    system_culture (p31_i_system_class.sav), system_default
    (BCS_SystemSaveGame_default2.sav).
  * 3 .sav fixtures are synthetic host-policy variants built from the same
    recovered grammar: file_version4 (header FileVersion 4; accepted by the
    tolerant typed loaders, refused by strict parse_gvas), future_data_version
    (SaveDataVersion=4; accepted and preserved verbatim by default loaders),
    unknown_field (forward FutureFlag BoolProperty).
  * 3 .ini fixtures are synthetic documents mirroring the observed
    GameUserSettings.ini section/key layout with test values; they are not
    original captures.

The header constants (FileVersion 3, UE4 version 522, UE5 version 1018,
engine 5.8.4 CL 58902052, branch "++UE5+Release-5.8", CustomVersionFormat 3
and the 83 custom version GUID/version pairs) are the bytes captured from
SaveGameToMemory (writer VA 0x14289ad60) in the shipping executable.

Usage:
  python tools/save/gen_bcs_fixtures.py --check
  python tools/save/gen_bcs_fixtures.py --write
  python tools/save/gen_bcs_fixtures.py --check --dir <fixtures dir>
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Recovered GVAS header constants (see docs/gameplay/save_format_host.md)
# ---------------------------------------------------------------------------

FILE_VERSION = 3
UE4_VERSION = 522
UE5_VERSION = 1018
ENGINE_MAJOR = 5
ENGINE_MINOR = 8
ENGINE_PATCH = 4
ENGINE_CHANGELIST = 58902052
ENGINE_BRANCH = "++UE5+Release-5.8"
CUSTOM_VERSION_FORMAT = 3

# 83 custom version entries captured from the shipping build's header writer
# (header serializer VA 0x1428a2480 -> SaveGameToMemory output at 0x38..0x6b4).
CUSTOM_VERSIONS = [
    ("22d5549cbe4f26a846072194d082b461", 44),
    ("a35c9162f74b8e1cc7120ea3f79d21c8", 44),
    ("240d40cc7b4ee9e083a2f99b27c0c0dc", 0),
    ("e432d8b00d4f891fb77ecfaca24afd36", 10),
    ("2843c6e1534d2ca2868e6ca38cbd1764", 0),
    ("3cc15e37fb48e406f08400b57e712a26", 4),
    ("ed68b0e4e94294f40bda31a241bb462e", 40),
    ("3f74fccf8044b043df14919373201d17", 37),
    ("b5492bb0e94420bbb73204a36003e452", 3),
    ("5c10e4a4b549a159c440c5a7eedf7e54", 0),
    ("c931c839dc47e65a179c449a7c8e1c3e", 0),
    ("331bf078984feaebea84b4b9a25ab9cc", 20),
    ("0f383166e0434d2d27cf09805aa95669", 0),
    ("9f8bf812fc4a75880cd97ca629bd3a38", 49),
    ("4ce75a7b104c70d2985758a95a2a210b", 13),
    ("186929d7dd4bd61da864e29d8438c13c", 3),
    ("7852a1c2fe4ae7bfff90176c55f71d53", 1),
    ("d4a3ac6ec14cec40ed8b86b7c58f4209", 3),
    ("dd75e5292746a3e076d2109deadc2c23", 17),
    ("5da643af4749d37f8e3e739805bbc1d9", 15),
    ("ec6c266b8f4bc71ed9e40ba307fc4209", 1),
    ("613df70dea473fa2e98927b79a49410c", 1),
    ("86181d60844f64acded316aad6c7ea0d", 268),
    ("5b2cbc8de043a754bbfc68a76090a27d", 8),
    ("b7064c5bf84a632470bf5b80ddd0f5cd", 15),
    ("686308e7584c236b701b3984915e2616", 20),
    ("d6bcff9d58014f49821221e288a8923c", 11),
    ("acd0aef26f41fe9a7faa6486fcd626fa", 1),
    ("0b1f4f17a545c6b4e82e3fb17d91fbd0", 10),
    ("834af9356c4058e2f50918a37c241096", 41),
    ("6ec18fb6e2421b8b5c2153b4fe448805", 1),
    ("0685e1b2c2cf7342bbf44ea507ba8b75", 1),
    ("3689f564ba421bfd897296ba4efad0d5", 1),
    ("81d57d69ab414fe6ec514aaa28b6b7be", 123),
    ("425e9bd8464dbd24a8ac1284791764df", 68),
    ("525dda5948493212785978b88be9b870", 9),
    ("27d80e6f954809a68d99919ca40e1890", 2),
    ("e38bd5308242ea9559b1e3a66ab0ebd8", 1),
    ("e79e7f713a49b0e93291b3880781381b", 24),
    ("aa1c1ee25e4247afd46abf89bba8444c", 0),
    ("7e154a13a349e2d53c844e8d319efe98", 5),
    ("fc09c46886499570d2ac6389835186c4", 3),
    ("2e20139579b2a1ebbae57ff1f2c390ab", 5),
    ("1c1be3b6ec119fd2859f7e85e270996f", 1),
    ("40eb564adc11f5107e34d392e76ac9b2", 3),
    ("f215c2dcd04cb46ca0a29396236d6abe", 2),
    ("8a991784ec43c0bb19d1b38122272d07", 19),
    ("004a8ad7974658e8b519a8bab4467d48", 18),
    ("86f879551f4c3a937b08ba832fb96163", 2),
    ("52be2f610b4053da914f0d917c85b19f", 1),
    ("0153d279f841af47e710cfad165c4197", 2),
    ("753f4e80494b8870068cd6a4dcb67e3c", 5),
    ("f448d01e684c2e2fa453d0892d108ff1", 1),
    ("eab762a43a4e99f41fecc199b2e12482", 4),
    ("4f359d502f49e6f6b28549a71c633c07", 0),
    ("bdfdb52e104dac018ff33681daa59333", 5),
    ("78563412785634127856341278563412", 5),
    ("8ee1af23584ee14c52c2618db7be53b9", 11),
    ("3ef0a495e4490b7e56d343bad987ff94", 7),
    ("194d0c4370495471699b6987e5b090df", 15),
    ("bd32feaa144c9553255e6ab6ddd13210", 1),
    ("f20a68fba34bef59b519a8ba3d44c873", 2),
    ("0eb75099174e1ab40dfaccbbd67f8157", 1),
    ("fa7af5fc8342765058e6a9b9322da0ff", 93),
    ("3113e22823471f5064fa10811eda10ea", 19),
    ("def0c460344c268b017293aacc09ff5d", 1),
    ("a98ccb8b7c492b64549875abe15c8744", 1),
    ("27c22654b245314b1fed9b9b26b17f32", 2),
    ("ed0a3111614d552ea39a67af2c08a1c5", 17),
    ("ed0a3111614d552ea39a67af2a08a1c5", 7),
    ("4e7ce782a5432333c5136bb4f30d3197", 0),
    ("7b47250901403d7673d6919d11b4750b", 1),
    ("1b218842c6164845b267761a002a7a50", 1),
    ("e7a30463594f5900bd21fc8c4efd2177", 0),
    ("9b9549dce74dc05388ea5691395d7c5e", 25),
    ("fb0c82a75943a720142c548c50cf2396", 43),
    ("1a5c8ae60dcac342b24114b0ddf2c128", 33),
    ("85d2f3b7085e1c4a719f6b2d148a0ec5", 6),
    ("aae1ed937573ca10288af94da057b149", 14),
    ("78bbdff6e4a050bb4db8184023afcb60", 14),
    ("9b3549dce74dc05388ea2691395d1c5e", 0),
    ("965196abfc08d8458d22d7b79e56ad78", 1),
    ("cdb08acbde4b8ce7931362a862efe914", 0),
]

SAVEGAME_CLASS = "/Script/Bacchus.BCS_SaveGame"
SYSTEM_CLASS = "/Script/Bacchus.BCS_SystemSaveGame"
BCS_PACKAGE = "/Script/Bacchus"
COREUOBJECT_PACKAGE = "/Script/CoreUObject"

# Pinned digests of the committed fixtures (SHA-256, size).
EXPECTED = {
    "bcs_savegame_default.sav": (
        "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2",
        1763,
    ),
    "bcs_savegame_file_version4.sav": (
        "37655aea99ace9fc2e7f33651e1d9986cfd025cccabbd46581992a436e2128de",
        1763,
    ),
    "bcs_savegame_future_data_version.sav": (
        "908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343",
        1812,
    ),
    "bcs_savegame_map_int_int.sav": (
        "a2236f0945be8f70a9bc045b351d531922bb8d4bbc4a43a00c8b6af860e634e4",
        1924,
    ),
    "bcs_savegame_map_name_int.sav": (
        "128b69d5679e1c5a4e0af62eda892b24c6f80688f14acb1ee0cc54f412d4650e",
        1876,
    ),
    "bcs_savegame_scalars.sav": (
        "1b01c3b02731f161bbe8987b8f4871c69084c80b17c807d8910212870a8bf2be",
        2327,
    ),
    "bcs_savegame_search_state.sav": (
        "f86d2d3be313ff9e3faa4258ca9bcd5892d34301640d8460e176ba08bba5d2ce",
        2208,
    ),
    "bcs_savegame_soul_array.sav": (
        "6fda7192c88bef905328602a61baabc5d77a6cc6a33f9855bbbde4534204f92e",
        2107,
    ),
    "bcs_savegame_unknown_field.sav": (
        "18063dfa9c5b2ffd0186a548e32919bc62aa7f29e086c0e446926fc7d4218b0c",
        1804,
    ),
    "bcs_system_culture.sav": (
        "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
        1869,
    ),
    "bcs_system_default.sav": (
        "4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a",
        1769,
    ),
    "game_user_settings.ini": (
        "f0170b0810659efe1bb413205aac73003c869b82082a9c5c92931a77103215ce",
        1386,
    ),
    "game_user_settings_corrupt.ini": (
        "9c9de21b4dd66985a76e4c565ec0fdaea0537e6e481178872f7131c5971fc589",
        74,
    ),
    "game_user_settings_minimal.ini": (
        "50c6bc8858d50e3455236231c97ebb25b7da5a9710467f5cebd9685d49ec5b85",
        124,
    ),
}

# ---------------------------------------------------------------------------
# UE FString / GVAS property encoder
# ---------------------------------------------------------------------------


def fstring(text: str) -> bytes:
    """UE FString wire encoding (ANSI length+NUL, or UTF-16LE negative len)."""
    if text == "":
        return struct.pack("<i", 0)
    try:
        raw = text.encode("ascii")
    except UnicodeEncodeError:
        units = text.encode("utf-16-le") + b"\x00\x00"
        return struct.pack("<i", -(len(units) // 2)) + units
    return struct.pack("<i", len(raw) + 1) + raw + b"\x00"


def encode_tree(tree) -> bytes:
    name, children = tree
    out = bytearray(fstring(name))
    out += struct.pack("<I", len(children))
    for child in children:
        out += encode_tree(child)
    return bytes(out)


def leaf(name: str):
    return (name, [])


def encode_property(name: str, tree, payload: bytes, tag: int) -> bytes:
    return (
        fstring(name)
        + encode_tree(tree)
        + struct.pack("<i", len(payload))
        + bytes([tag])
        + payload
    )


def encode_properties(props) -> bytes:
    return b"".join(encode_property(*p) for p in props)


def p_int(name: str, value: int):
    return (
        name,
        leaf("IntProperty"),
        struct.pack("<i", value),
        0x00,
    )


def p_bool(name: str, value: bool):
    return (
        name,
        leaf("BoolProperty"),
        b"",
        0x10 if value else 0x00,
    )


def p_str(name: str, value: str):
    return (name, leaf("StrProperty"), fstring(value), 0x00)


def p_name(name: str, value: str):
    return (name, leaf("NameProperty"), fstring(value), 0x00)


def p_enum(name: str, enum_name: str, value: str):
    tree = (
        "EnumProperty",
        [(enum_name, [(BCS_PACKAGE, [])]), leaf("ByteProperty")],
    )
    return (name, tree, fstring(value), 0x00)


def p_datetime(name: str, ticks: int):
    tree = ("StructProperty", [("DateTime", [(COREUOBJECT_PACKAGE, [])])])
    return (name, tree, struct.pack("<Q", ticks), 0x08)


def p_struct(name: str, struct_name: str, fields):
    tree = ("StructProperty", [(struct_name, [(BCS_PACKAGE, [])])])
    payload = encode_properties(fields) + fstring("None")
    return (name, tree, payload, 0x00)


def p_int_array(name: str, items):
    payload = struct.pack("<i", len(items))
    for item in items:
        payload += struct.pack("<i", item)
    return (name, ("ArrayProperty", [leaf("IntProperty")]), payload, 0x00)


def p_struct_array(name: str, struct_name: str, elements):
    # Each element is a tagged property list terminated by "None"; the array
    # payload is the count followed by the element blobs (matching
    # ArrayProperty -> encode_value_bytes(StructProperty)).
    payload = struct.pack("<i", len(elements))
    inner = ("StructProperty", [(struct_name, [(BCS_PACKAGE, [])])])
    for fields in elements:
        payload += encode_properties(fields) + fstring("None")
    return (name, ("ArrayProperty", [inner]), payload, 0x00)


def p_int_int_map(name: str, entries):
    payload = struct.pack("<ii", 0, len(entries))  # removed=0, count
    for key, value in entries:
        payload += struct.pack("<ii", key, value)
    tree = ("MapProperty", [leaf("IntProperty"), leaf("IntProperty")])
    return (name, tree, payload, 0x00)


def p_name_int_map(name: str, entries):
    payload = struct.pack("<ii", 0, len(entries))  # removed=0, count
    for key, value in entries:
        payload += fstring(key) + struct.pack("<i", value)
    tree = ("MapProperty", [leaf("NameProperty"), leaf("IntProperty")])
    return (name, tree, payload, 0x00)


def encode_gvas(class_name: str, props, *, file_version: int = FILE_VERSION) -> bytes:
    out = bytearray(b"GVAS")
    out += struct.pack(
        "<iii", file_version, UE4_VERSION, UE5_VERSION
    )
    out += struct.pack(
        "<HHHI", ENGINE_MAJOR, ENGINE_MINOR, ENGINE_PATCH, ENGINE_CHANGELIST
    )
    out += fstring(ENGINE_BRANCH)
    out += struct.pack("<ii", CUSTOM_VERSION_FORMAT, len(CUSTOM_VERSIONS))
    for guid_hex, version in CUSTOM_VERSIONS:
        out += bytes.fromhex(guid_hex)
        out += struct.pack("<i", version)
    out += fstring(class_name)
    out += b"\x00"  # observed leading byte after SaveGameClassName
    out += encode_properties(props)
    out += fstring("None")
    out += b"\x00\x00\x00\x00"
    return bytes(out)


# ---------------------------------------------------------------------------
# Fixture definitions
# ---------------------------------------------------------------------------


def search_state_fields() -> list:
    return [
        p_bool("bInProgress", True),
        p_int("PlayerAlcohol", 15),
        p_int("FamAlcohol", 20),
        p_int("MaxSearchCount", 5),
    ]


def build_sav_fixtures() -> dict:
    out = {}

    # Zero-property class default (byte-identical to original captures).
    out["bcs_savegame_default.sav"] = encode_gvas(SAVEGAME_CLASS, [])

    # Synthetic: FileVersion=4 header variant (host strictness refusal test).
    out["bcs_savegame_file_version4.sav"] = encode_gvas(
        SAVEGAME_CLASS, [], file_version=4
    )

    # Synthetic: SaveDataVersion=4 (host UnsupportedVersion refusal test).
    out["bcs_savegame_future_data_version.sav"] = encode_gvas(
        SAVEGAME_CLASS, [p_int("SaveDataVersion", 4)]
    )

    # Scalar/property-kind coverage (byte-identical to reloaded_scalars.sav).
    out["bcs_savegame_scalars.sav"] = encode_gvas(
        SAVEGAME_CLASS,
        [
            p_int("SaveDataVersion", 3),
            p_int("ClearRoundIndex", 7),
            p_int("GameLevel", 4),
            p_int("LevelWinCount", 9),
            p_bool("bChallengeBattleUsesLevel4", True),
            p_int_array("UnlockedDrinkIDs", [1, 2, 3]),
            p_enum("Difficulty", "EBCS_Difficulty", "EBCS_Difficulty::Hard"),
            p_datetime("LastSavedTime", 0x0123456789ABCDEF),
        ],
    )

    # Nested tagged struct (byte-identical to bcs_savegame_struct.sav).
    out["bcs_savegame_search_state.sav"] = encode_gvas(
        SAVEGAME_CLASS,
        [
            p_int("ClearRoundIndex", 7),
            p_bool("bChallengeBattleUsesLevel4", True),
            p_bool("bHasAcquiredRabbitMemo", True),
            p_struct("SearchState", "BCS_SearchSaveState", search_state_fields()),
        ],
    )

    # Array of structs with every element field emitted (soul_array capture).
    soul_element = [p_name("SpotName", "None"), p_name("SoulID", "None")]
    out["bcs_savegame_soul_array.sav"] = encode_gvas(
        SAVEGAME_CLASS,
        [
            p_struct(
                "SearchState",
                "BCS_SearchSaveState",
                [
                    p_struct_array(
                        "SoulAssignments",
                        "BCS_SearchSavedSoulAssignment",
                        [soul_element],
                    )
                ],
            )
        ],
    )

    # MapProperty Int->Int (byte-identical to p31_b_map_reload.sav).
    out["bcs_savegame_map_int_int.sav"] = encode_gvas(
        SAVEGAME_CLASS,
        [
            p_int("ClearRoundIndex", 42),
            p_int_int_map("EachRoundWinCounts", [(1, 10), (2, 20)]),
        ],
    )

    # MapProperty Name->Int (byte-identical to p31_a_name_int_map.sav).
    out["bcs_savegame_map_name_int.sav"] = encode_gvas(
        SAVEGAME_CLASS,
        [p_name_int_map("AcquiredSoulCounts", [("SoulABC", 3)])],
    )

    # Synthetic: forward unknown BoolProperty inside a supported version.
    out["bcs_savegame_unknown_field.sav"] = encode_gvas(
        SAVEGAME_CLASS, [p_bool("FutureFlag", True)]
    )

    # System save defaults and culture string (both original captures).
    out["bcs_system_default.sav"] = encode_gvas(SYSTEM_CLASS, [])
    out["bcs_system_culture.sav"] = encode_gvas(
        SYSTEM_CLASS,
        [
            p_int("SaveDataVersion", 3),
            p_str("CultureName", "en-US"),
        ],
    )

    return out


def build_ini_fixtures() -> dict:
    main_lines = [
        ";METADATA=(Diff=true, UseCommands=true)",
        "; Synthetic fixture: same section/key layout as the original game's",
        "; GameUserSettings.ini, with non-default values for host round-trip tests.",
        "[ScalabilityGroups]",
        "sg.ResolutionQuality=75",
        "sg.ViewDistanceQuality=2",
        "sg.AntiAliasingQuality=2",
        "sg.ShadowQuality=2",
        "sg.GlobalIlluminationQuality=2",
        "sg.ReflectionQuality=2",
        "sg.PostProcessQuality=2",
        "sg.TextureQuality=2",
        "sg.EffectsQuality=3",
        "sg.FoliageQuality=2",
        "sg.ShadingQuality=2",
        "sg.LandscapeQuality=2",
        "",
        "[/Script/Bacchus.BCS_GameUserSettings]",
        "TextSpeedType=EBCS_TextSpeedType_Fast",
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
        "bUseDynamicResolution=False",
        "ResolutionSizeX=1280",
        "ResolutionSizeY=720",
        "LastUserConfirmedResolutionSizeX=1280",
        "LastUserConfirmedResolutionSizeY=720",
        "FullscreenMode=1",
        "Version=5",
        "FrameRateLimit=60.000000",
        "bUseHDRDisplayOutput=False",
        "HDRDisplayOutputNits=1000",
        "",
        "[/Script/Engine.GameUserSettings]",
        "bUseDesiredScreenHeight=False",
        "",
        "[/Script/Bacchus.BCS_UserSettingsSubsystem]",
        "LastWindowTitle=Drunken Goddess Reflux",
    ]
    minimal_lines = [
        "[/Script/Bacchus.BCS_GameUserSettings]",
        "TextSpeedType=EBCS_TextSpeedType_Slow",
        "SoundVolumeMaster=55",
        "bSpecialScreenEffect=True",
    ]
    corrupt_lines = [
        "[ScalabilityGroups]",
        "sg.ResolutionQuality=100",
        "this line has no equals sign",
    ]
    return {
        "game_user_settings.ini": ("\r\n".join(main_lines) + "\r\n").encode("utf-8"),
        "game_user_settings_minimal.ini": ("\n".join(minimal_lines) + "\n").encode(
            "utf-8"
        ),
        "game_user_settings_corrupt.ini": ("\n".join(corrupt_lines) + "\n").encode(
            "utf-8"
        ),
    }


def build_all() -> dict:
    fixtures = build_sav_fixtures()
    fixtures.update(build_ini_fixtures())
    return fixtures


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dir",
        default=str(repo_root / "src" / "save" / "tests" / "fixtures"),
        help="fixture output/check directory",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="verify existing fixtures match generated bytes (default)",
    )
    mode.add_argument(
        "--write", action="store_true", help="write/overwrite generated fixtures"
    )
    args = parser.parse_args()

    target = Path(args.dir).resolve()
    fixtures = build_all()
    failures = []

    for name in sorted(fixtures):
        data = fixtures[name]
        digest = sha256_hex(data)
        expected = EXPECTED.get(name)
        if expected is None:
            failures.append(f"{name}: missing pinned EXPECTED entry")
            continue
        exp_hash, exp_size = expected
        if len(data) != exp_size or digest != exp_hash:
            failures.append(
                f"{name}: generated bytes drift from pinned digest "
                f"(size {len(data)} vs {exp_size}, sha256 {digest[:16]} vs {exp_hash[:16]})"
            )
            continue
        if args.write:
            target.mkdir(parents=True, exist_ok=True)
            (target / name).write_bytes(data)
            print(f"WROTE {name} {len(data)} {digest}")
        else:
            path = target / name
            if not path.is_file():
                failures.append(f"{name}: missing in {target}")
                print(f"MISS  {name} {len(data)} {digest}")
                continue
            existing = path.read_bytes()
            status = "OK" if existing == data else "DIFF"
            print(
                f"{status:4}  {name} {len(data)} {digest} "
                f"(on disk {len(existing)} {sha256_hex(existing)[:16]})"
            )
            if existing != data:
                failures.append(f"{name}: bytes differ from generated fixture")

    if not args.write:
        known = set(fixtures)
        for path in sorted(target.iterdir()) if target.is_dir() else []:
            if path.is_file() and path.suffix in (".sav", ".ini") and path.name not in known:
                failures.append(f"{path.name}: unexpected fixture not in generator")

    print(
        f"\n{len(fixtures)} fixtures "
        f"({'written' if args.write else 'checked'}), {len(failures)} failure(s)"
    )
    for failure in failures:
        print(f"ERROR: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
