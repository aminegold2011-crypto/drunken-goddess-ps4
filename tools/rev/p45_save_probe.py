#!/usr/bin/env python3
"""p45 save/profile/settings probe (stdlib only).

Task p45 (agent-54): save, profile and settings serialization dossier.
This probe is an independent, deterministic verifier for the evidence owned by
p45:

  * ``GameUserSettings.ini`` lossless round-trip + typed BCS settings view
    (16 BCS keys, inherited engine keys, Version gate, unknown-key
    preservation, corrupt/newer edge vectors);
  * GVAS container header/terminator/trailer round-trip and corrupt/newer
    edge vectors (tagged property grammar is p12/p73 scope);
  * shipping-exe anchors (PE image-base/section VA->file mapping, instruction
    bytes, wide/ASCII strings, vtable slots) against the original
    ``PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``.

Commands::

    python tools/rev/p45_save_probe.py check [--vectors DIR] [--exe PATH] [--json]
    python tools/rev/p45_save_probe.py exe --exe PATH [--json]
    python tools/rev/p45_save_probe.py write-vectors [--vectors DIR] [--real-ini PATH]
    python tools/rev/p45_save_probe.py summary [--vectors DIR] [--json]

No external packages are required (no capstone/pefile needed at runtime); the
committed anchors and vectors make the checks reproducible on any host/CI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TASK = "p45"
AGENT = "agent-54"

# ---------------------------------------------------------------------------
# Pinned original-binary / capture constants
# ---------------------------------------------------------------------------
EXE_SIZE = 151_393_064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

REAL_INI_SIZE = 1932
REAL_INI_SHA256 = "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"

EDIT_INI_SIZE = 1933
EDIT_INI_SHA256 = "e85a2b64b8362d898ac254be26986a1266500c2407df19dd64e6259803e2cedf"

# p12 pinned default BCS_SaveGame vector (1763 B); our encoder rebuilds it
# byte-for-byte from the documented header layout + 83 custom versions.
P12_DEFAULT_GVAS_SHA256 = "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2"

BCS_SECTION_NAME = "/Script/Bacchus.BCS_GameUserSettings"
SCALABILITY_SECTION_NAME = "ScalabilityGroups"
ENGINE_SETTINGS_SECTION_NAME = "/Script/Engine.GameUserSettings"
USER_SETTINGS_SUBSYSTEM_SECTION_NAME = "/Script/Bacchus.BCS_UserSettingsSubsystem"
SECTIONS_EXPECTED = [
    SCALABILITY_SECTION_NAME,
    BCS_SECTION_NAME,
    ENGINE_SETTINGS_SECTION_NAME,
    USER_SETTINGS_SUBSYSTEM_SECTION_NAME,
]

# 16 observed BCS keys in real-writer order (lines 17-32 of the capture).
BCS_KEY_ORDER = [
    "TextSpeedType",
    "SoundVolumeMaster",
    "SoundVolumeBGM",
    "SoundVolumeSE",
    "SoundVolumeVoice",
    "LookSensitivityMouse",
    "LookSensitivityGamepad",
    "bSpecialScreenEffect",
    "SearchFieldOfView",
    "SearchMoveSpeedPercent",
    "bInvertLookYMouse",
    "bInvertLookYGamepad",
    "MoveKeyPreset",
    "BorderlessRenderResolution",
    "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
]

# 33 inherited UGameUserSettings keys serialized into the same section
# (lines 33-65 of the capture), in writer order.
INHERITED_KEY_ORDER = [
    "bUseVSync",
    "bUseDynamicResolution",
    "ResolutionSizeX",
    "ResolutionSizeY",
    "LastUserConfirmedResolutionSizeX",
    "LastUserConfirmedResolutionSizeY",
    "FullscreenMode",
    "LastConfirmedFullscreenMode",
    "PreferredFullscreenMode",
    "DisplayID",
    "DisplayIndex",
    "LastUserConfirmedDisplayID",
    "LastUserConfirmedDisplayIndex",
    "Version",
    "AudioQualityLevel",
    "LastConfirmedAudioQualityLevel",
    "FrameRateLimit",
    "DynamicResolutionFrameTarget",
    "DesiredScreenWidth",
    "DesiredScreenHeight",
    "LastUserConfirmedDesiredScreenWidth",
    "LastUserConfirmedDesiredScreenHeight",
    "LastRecommendedScreenWidth",
    "LastRecommendedScreenHeight",
    "LastCPUBenchmarkResult",
    "LastGPUBenchmarkResult",
    "LastGPUBenchmarkMultiplier",
    "bUseHDRDisplayOutput",
    "bUseHDRDisplayCalibration",
    "HDRDisplayOutputNits",
    "HDRPaperWhiteNits",
    "HDRUILuminanceNits",
    "bIsHDRUILuminanceSeparate",
]

BCS_KEY_TYPES = {
    "TextSpeedType": "enum_text_speed",
    "SoundVolumeMaster": "int",
    "SoundVolumeBGM": "int",
    "SoundVolumeSE": "int",
    "SoundVolumeVoice": "int",
    "LookSensitivityMouse": "int",
    "LookSensitivityGamepad": "int",
    "bSpecialScreenEffect": "bool",
    "SearchFieldOfView": "int",
    "SearchMoveSpeedPercent": "int",
    "bInvertLookYMouse": "bool",
    "bInvertLookYGamepad": "bool",
    "MoveKeyPreset": "string",
    "BorderlessRenderResolution": "intpoint",
    "bBacchusDefaultsApplied": "bool",
    "bMoveKeyPresetInitialized": "bool",
}

TEXT_SPEED_ENUM = {
    "EBCS_TextSpeedType_Slow": 0,
    "EBCS_TextSpeedType_Normal": 1,
    "EBCS_TextSpeedType_Fast": 2,
    "EBCS_TextSpeedType_Maximum": 3,
}
TEXT_SPEED_BY_VALUE = {v: k for k, v in TEXT_SPEED_ENUM.items()}

# Values observed in the real 640x360 runtime capture.
REAL_TYPED_VALUES = {
    "TextSpeedType": 1,
    "SoundVolumeMaster": 100,
    "SoundVolumeBGM": 100,
    "SoundVolumeSE": 100,
    "SoundVolumeVoice": 100,
    "LookSensitivityMouse": 3,
    "LookSensitivityGamepad": 3,
    "bSpecialScreenEffect": True,
    "SearchFieldOfView": 80,
    "SearchMoveSpeedPercent": 100,
    "bInvertLookYMouse": False,
    "bInvertLookYGamepad": False,
    "MoveKeyPreset": "WASD",
    "BorderlessRenderResolution": [0, 0],
    "bBacchusDefaultsApplied": True,
    "bMoveKeyPresetInitialized": True,
}

REAL_EDIT = {
    "TextSpeedType": "EBCS_TextSpeedType_Maximum",
    "SoundVolumeMaster": "77",
    "bSpecialScreenEffect": "False",
}
REAL_EDIT_CHANGED_LINES = [17, 18, 24]

# ---------------------------------------------------------------------------
# Shipping-exe anchors (verified against the original binary by `exe`)
# ---------------------------------------------------------------------------
# Byte anchors: (id, VA, length, expected_hex)
BYTE_ANCHORS = [
    ("bootstrap_call_getint", 0x142895834, 16, "e8e7fe9efe84c00f8403020000837c24"),
    ("bootstrap_version_gate", 0x142895841, 16, "837c2454050f85f801000044397c2448"),
    ("gvas_loader_magic_cmp", 0x142890283, 16, "817c245047564153741148895d50c744"),
    ("gvas_loader_fileversion_cmp", 0x1428902F1, 16, "837c2454037c10488d542458488d4dc0"),
    ("gvas_writer_magic_version", 0x14289AE36, 16, "c744242047564153c744242403000000"),
    ("gvas_writer_version_call", 0x14289AE3E, 12, "c744242403000000e8d5d6a0"),
    ("slot_writer_magic_version", 0x1428B074B, 16, "c744245047564153c744245403000000"),
    ("slot_writer_version_call", 0x1428B0753, 12, "c744245403000000e8c07d9f"),
    ("gvas_header_writer_entry", 0x1428A2480, 16, "48895c240848896c2410488974241857"),
    ("gvas_save_mem_entry", 0x14289AD60, 16, "48895c241048897c241855488dac2430"),
    ("gvas_loader_entry", 0x142890130, 16, "48897c242055488dac24f0feffff4881"),
    ("save_to_slot_entry", 0x1428B0590, 16, "48895c240855565741564157488dac24"),
    ("load_from_slot_entry", 0x1428905B0, 16, "488bc45553488da8c8feffff4881ec28"),
    ("base_save_settings_entry", 0x14289AFD0, 16, "48895c2410488974241848897c242055"),
    ("base_load_settings_entry", 0x142890AE0, 16, "48895c2410488974241855574156488d"),
    ("base_set_defaults_entry", 0x14289C640, 16, "48895c240848896c2410488974241848"),
    ("base_validate_entry", 0x1428A1F90, 16, "40534883ec30488b01488bd948897424"),
    ("base_load_config_call", 0x142890CAD, 8, "e8de6fbcfe488d4d"),
    ("base_save_config_flush_call", 0x14289B090, 8, "e8db36bcfe83bf78"),
    ("bcs_validate_entry", 0x144DB8E50, 16, "405553415441564157488d6c24c94881"),
    ("bcs_validate_movekey_gate", 0x144DB8F26, 16, "4438b3020200000f851401000033c9ff"),
    ("bcs_validate_flags_101", 0x144DB9034, 12, "66c7830202000001014885c9"),
    ("bcs_validate_defaults_gate", 0x144DB904F, 16, "4438b3010200000f853201000033c9e8"),
    ("bcs_validate_sensitivity_copy", 0x144DB913B, 24, "8b87f80000003bc10f4cc8413bcc440f4fe1488bcb4489a3"),
    ("bcs_validate_flags_set", 0x144DB9176, 16, "e8857afdfdc6830102000001c6830302"),
    ("bcs_validate_60fps_compare", 0x144DB9199, 12, "e882a2acfd488bcb0f28f0e8"),
    ("bcs_ctor_entry", 0x144D0E3F0, 16, "40534883ec20488b194885db0f84c800"),
    ("bcs_ctor_volume_default", 0x144D0E414, 16, "c783c401000064000000488903488d8b"),
    ("bcs_ctor_sensitivity_default", 0x144D0E476, 24, "c783d401000005000000c783d801000005000000c683dc01"),
    ("bcs_ctor_textscale_default", 0x144D0E4B8, 12, "48c783fc0100000000803fc6"),
    ("bcs_save_settings_entry", 0x144D19B70, 16, "40534883ec20488bd9e85214b8fd488d"),
    ("bcs_vtable_358_entry", 0x144DB75B0, 16, "48895c2420564881ecc00100000f29b4"),
    ("bcs_vtable_2a0_entry", 0x144D18570, 16, "40534883ec20488bd9e822d7b5fd488d"),
    ("bcs_vtable_2a8_entry", 0x144DB6F80, 16, "40534883ec20488bd9e8b20b0000488b"),
    ("save_path_entry", 0x1461B1090, 16, "48895c2408555657488d6c24b94881ec"),
    ("legacy_migration_entry", 0x1461B0CF0, 16, "4055415441564157488d6c24f84881ec"),
    ("ini_globals_lea_name", 0x141289923, 12, "488d1526c86c05488d4c2430"),
    ("ini_globals_store", 0x141289957, 16, "48890d72965b0748891f8b470889056e"),
    ("thunk_load_dispatch", 0x1425D7235, 8, "ff90e0020000488b"),
    ("thunk_save_dispatch", 0x1425D7268, 8, "48ffa0e8020000cc"),
    ("thunk_defaults_dispatch", 0x1425DE068, 8, "48ffa018030000cc"),
    ("thunk_validate_dispatch", 0x14263D388, 8, "48ffa0d8020000cc"),
    ("float_1e8", 0x14693DE04, 4, "77cc2b32"),
    ("float_60", 0x14694ED94, 4, "00007042"),
    ("float_30", 0x146952F20, 4, "0000f041"),
    ("double_0_5", 0x146926380, 8, "000000000000e03f"),
    ("float_0_01", 0x1469262C8, 4, "0ad7233c"),
    ("sdv_store_1", 0x144E06242, 12, "c7402813000000498d410c41"),
    ("sdv_store_2", 0x144E06799, 12, "c7402813000000e8cb500000"),
    ("sdv_store_3", 0x144E0FC19, 12, "c7402813000000498d410c41"),
    ("sdv_store_4", 0x144E10BB1, 12, "c7402813000000498d410c41"),
    ("sdv_store_5", 0x144E13740, 12, "c7422813000000488bea8b81"),
    ("sdv_gate_2", 0x144E11ACF, 12, "837828027d094439b0c40100"),
    ("sdv_gate_3", 0x144E11BCB, 12, "837828037c088bb8c0010000"),
    ("sdv_gate_19", 0x144E11C06, 12, "837a28137c06410fb6cfeb02"),
    ("sdv_gate_var", 0x144E11C44, 12, "44397a287d2685c04489bb9c"),
    ("sdv_gate_5", 0x144E12123, 12, "837828057d0f488bcbe8ffae"),
    ("sdv_gate_7a", 0x144E0DE7D, 12, "837a28077d6c33c0c745b000"),
    ("sdv_gate_7b", 0x144E181BA, 12, "837828077c1080b880020000"),
    ("sdv_gate_7c", 0x144E1E070, 12, "837828070f8c0904000080b8"),
    ("sdv_gate_14", 0x144E16C20, 12, "837e280e4c8be00f8c850000"),
    ("challengdata_class_call", 0x144E0DF9C, 16, "33c9e87dd2efff488b57104c8d403048"),
    ("challengdata_gate_call", 0x144E0DFCB, 12, "e870d6ffff3947307520488b"),
    ("challengdata_gamelevel_cmp", 0x144E0DFD0, 12, "3947307520488bd7488bcbe8"),
    ("demo_build_stub", 0x144480680, 8, "32c0c3cccccccccc"),
    ("fn_config_get_string_like", 0x141287620, 16, "48895c242056574154415541574883ec"),
    ("fn_config_get_int_like", 0x141285720, 16, "40534883ec4033c0498bd94889442430"),
    ("fn_config_get_bool_like", 0x141284AB0, 16, "40534883ec4033c0498bd94889442430"),
    ("fn_saved_base_dir", 0x1411947C0, 16, "4883ec288b0d26eb9d0765488b042558"),
    ("fn_append_base_dir", 0x1412C9030, 16, "40534883ec20488bd9e882b7ecff488b"),
    ("fn_config_load", 0x141457C90, 16, "4c8bdc49895b08574883ec6033c00f57"),
    ("fn_config_flush", 0x14145E770, 16, "4055535657488d6c24c94881ecd80000"),
    ("fn_ini_globals_init", 0x141289590, 16, "48895c2410488974241855574157488d"),
    ("fn_fstring_serialize", 0x14115FDA0, 16, "48895c24185556574154415541564157"),
    ("fn_package_version_serialize", 0x1412A15C0, 16, "48895c2408574883ec204c8b4108488b"),
    ("fn_engine_version_serialize", 0x1412A1690, 16, "40534881ecc0010000488b0560d75407"),
    ("fn_custom_versions_serialize", 0x1412FB1F0, 16, "4881ecc8010000488b05023c4f074833"),
    ("fn_archive_ctor", 0x1412EC0F0, 16, "48895c24084889742410574883ec2033"),
    ("helper_144DB7870", 0x144DB7870, 16, "80fa01b8d8010000ba0a00000041b8d4"),
    ("helper_144DB78A0", 0x144DB78A0, 16, "48895c24084889742410574883ec2048"),
    ("helper_144DB7920", 0x144DB7920, 16, "48895c24084889742410574883ec2048"),
    ("helper_144DB79B0", 0x144DB79B0, 16, "48895c24084889742410574883ec2048"),
    ("helper_144DB7A60", 0x144DB7A60, 16, "48895c2410574883ec20488bf933c9e8"),
    ("helper_144DB7B40", 0x144DB7B40, 16, "40574883ec20488bf9e852bdacfd83f8"),
    ("helper_144DB7BC0", 0x144DB7BC0, 16, "48895c2408574883ec20488bf933c9e8"),
    ("helper_144DB7D20", 0x144DB7D20, 16, "48895c2408574883ec20488bf933c9e8"),
    ("helper_144DB7E00", 0x144DB7E00, 16, "40574883ec40488b0d3b95be03bf0100"),
    ("helper_144DB7F50", 0x144DB7F50, 16, "48895c24084889742410574883ec3048"),
    ("helper_144DB7490", 0x144DB7490, 16, "488b81f4010000488902488bc2c3cccc"),
    ("helper_144DB8000", 0x144DB8000, 16, "4883ec28e897b8acfd85c0741b83e801"),
    ("helper_144DB88B0", 0x144DB88B0, 16, "40534883ec300f29742420488bd985d2"),
    ("helper_144DB89A0", 0x144DB89A0, 16, "48895c24184889742420574883ec4048"),
    ("helper_144DB8C90", 0x144DB8C90, 16, "48895c24084889742410574883ec2048"),
    ("helper_144DB8D10", 0x144DB8D10, 16, "40534883ec20488bd98991e0010000e8"),
    ("helper_144DB8D30", 0x144DB8D30, 16, "48895c2408574883ec20488bf98991e4"),
    ("helper_144DB8E20", 0x144DB8E20, 16, "85d2741683fa01740aba01000000e91d"),
    ("helper_144DB7280", 0x144DB7280, 16, "40534883ec20488b0dbba0be034885c9"),
    ("helper_144D1E520", 0x144D1E520, 16, "40534883ec20488b422033c94885c049"),
    ("helper_144DB74A0", 0x144DB74A0, 16, "48895c24084889742410574883ec3080"),
]

# String anchors: (id, VA, encoding, text, expected_bytes_hex)
STRING_ANCHORS = [
    ("LOCALAPPDATA", 0x1474C7A78, "utf16", "LOCALAPPDATA", "4c004f00430041004c0041005000500044004100540041000000"),
    ("DrunkenGoddessReflux", 0x147E4D1E0, "utf16", "DrunkenGoddessReflux", "4400720075006e006b0065006e0047006f00640064006500730073005200650066006c00750078000000"),
    ("dotdot", 0x146939DA8, "utf16", "..", "2e002e000000"),
    ("LocalLow", 0x1474C7AD0, "utf16", "LocalLow", "4c006f00630061006c004c006f0077000000"),
    ("AllianceArts", 0x14793B368, "utf16", "AllianceArts", "41006c006c00690061006e006300650041007200740073000000"),
    ("PUKEY_GODDESS_SHOT_TRICK", 0x147936A30, "utf16", "PUKEY_GODDESS_SHOT_TRICK", "500055004b00450059005f0047004f00440044004500530053005f00530048004f0054005f0054005200490043004b000000"),
    ("fmt_sav", 0x147E4D210, "utf16", "%s.sav", "250073002e007300610076000000"),
    ("glob_sav", 0x14705FAD0, "utf16", "*.sav", "2a002e007300610076000000"),
    ("slash", 0x146939DA4, "utf16", "/", "2f000000"),
    ("Config_slash", 0x146939DF0, "utf16", "Config/", "43006f006e006600690067002f000000"),
    ("dot_ini", 0x146955E74, "ascii", ".ini", "2e696e6900"),
    ("MySaveModule", 0x147E4D268, "utf16", "MySaveModule", "4d00790053006100760065004d006f00640075006c0065000000"),
    ("SaveGameSystemModule", 0x14754FFA0, "utf16", "SaveGameSystemModule", "5300610076006500470061006d006500530079007300740065006d004d006f00640075006c0065000000"),
    ("GameData", 0x14692B208, "utf16", "GameData", "470061006d00650044006100740061000000"),
    ("ChallengeData", 0x147919C08, "utf16", "ChallengeData", "4300680061006c006c0065006e006700650044006100740061000000"),
    ("SystemData", 0x147617116, "utf16", "SystemData", "530079007300740065006d0044006100740061000000"),
    ("BCS_PlayerProgressSubsystem", 0x1478FBED2, "utf16", "BCS_PlayerProgressSubsystem", "4200430053005f0050006c006100790065007200500072006f0067007200650073007300530075006200730079007300740065006d000000"),
    ("BCS_GameUserSettings", 0x1478D45D2, "utf16", "BCS_GameUserSettings", "4200430053005f00470061006d0065005500730065007200530065007400740069006e00670073000000"),
    ("BCS_UserSettingsSubsystem_section", 0x1475557B0, "utf16", "/Script/Bacchus.BCS_UserSettingsSubsystem", "2f005300630072006900700074002f0042006100630063006800750073002e004200430053005f005500730065007200530065007400740069006e0067007300530075006200730079007300740065006d000000"),
    ("LastWindowTitle", 0x147555870, "utf16", "LastWindowTitle", "4c00610073007400570069006e0064006f0077005400690074006c0065000000"),
    ("class_name_BCS_GameUserSettings", 0x1479067E0, "utf16", "BCS_GameUserSettings", "4200430053005f00470061006d0065005500730065007200530065007400740069006e00670073000000"),
    ("GameUserSettings", 0x146963618, "utf16", "GameUserSettings", "470061006d0065005500730065007200530065007400740069006e00670073000000"),
    ("bUseDesktopResolution", 0x146F11708, "utf16", "bUseDesktopResolution", "62005500730065004400650073006b0074006f0070005200650073006f006c007500740069006f006e000000"),
    ("FullscreenMode", 0x146F11738, "utf16", "FullscreenMode", "460075006c006c00730063007200650065006e004d006f00640065000000"),
    ("ResolutionSizeX", 0x146F11758, "utf16", "ResolutionSizeX", "5200650073006f006c007500740069006f006e00530069007a00650058000000"),
    ("ResolutionSizeY", 0x146F11778, "utf16", "ResolutionSizeY", "5200650073006f006c007500740069006f006e00530069007a00650059000000"),
    ("DisplayID", 0x146F11798, "utf16", "DisplayID", "44006900730070006c0061007900490044000000"),
    ("DisplayIndex", 0x146F117B0, "utf16", "DisplayIndex", "44006900730070006c006100790049006e006400650078000000"),
    ("r_FullScreenMode", 0x14692E7D8, "utf16", "r.FullScreenMode", "72002e00460075006c006c00530063007200650065006e004d006f00640065000000"),
    ("GameUserSettingsClassName", 0x146EEC090, "utf16", "GameUserSettingsClassName", "470061006d0065005500730065007200530065007400740069006e006700730043006c006100730073004e0061006d0065000000"),
    ("Version", 0x146957C18, "utf16", "Version", "560065007200730069006f006e000000"),
    ("bUseHDRDisplayOutput", 0x146F117D0, "utf16", "bUseHDRDisplayOutput", "620055007300650048004400520044006900730070006c00610079004f00750074007000750074000000"),
    ("r_HDR_EnableHDROutput", 0x146F11800, "utf16", "r.HDR.EnableHDROutput", "72002e004800440052002e0045006e00610062006c0065004800440052004f00750074007000750074000000"),
    ("Script_Bacchus", 0x1478458C0, "utf16", "/Script/Bacchus", "2f005300630072006900700074002f0042006100630063006800750073000000"),
]

# Vtable anchors: (id, vtable_va, slot_offset, expected_u64_va)
VTABLE_ANCHORS = [
    ("ugus_validate", 0x146F10D60, 0x2D8, 0x1428A1F90),
    ("ugus_load", 0x146F10D60, 0x2E0, 0x142890AE0),
    ("ugus_save", 0x146F10D60, 0x2E8, 0x14289AFD0),
    ("ugus_defaults", 0x146F10D60, 0x318, 0x14289C640),
    ("ugus_348", 0x146F10D60, 0x348, 0x14288E8A0),
    ("ugus_350", 0x146F10D60, 0x350, 0x1428A1D50),
    ("ugus_358", 0x146F10D60, 0x358, 0x142883420),
    ("bcs_2a0", 0x147906290, 0x2A0, 0x144D18570),
    ("bcs_2a8", 0x147906290, 0x2A8, 0x144DB6F80),
    ("bcs_validate", 0x147906290, 0x2D8, 0x144DB8E50),
    ("bcs_load_inherited", 0x147906290, 0x2E0, 0x142890AE0),
    ("bcs_save", 0x147906290, 0x2E8, 0x144D19B70),
    ("bcs_defaults_inherited", 0x147906290, 0x318, 0x14289C640),
    ("bcs_358", 0x147906290, 0x358, 0x144DB75B0),
]

# 83 custom versions from the shipping GVAS header (16-byte GUID + i32 LE
# version each, 1660 bytes total). This is a small derived format manifest
# needed to regenerate the 1763-byte default header deterministically.
DEFAULT_CUSTOM_VERSIONS_HEX = (
    "22d5549cbe4f26a846072194d082b4612c000000a35c9162f74b8e1cc7120ea3f79d21c82c000000240d40cc7b4ee9e083a2"
    "f99b27c0c0dc00000000e432d8b00d4f891fb77ecfaca24afd360a0000002843c6e1534d2ca2868e6ca38cbd176400000000"
    "3cc15e37fb48e406f08400b57e712a2604000000ed68b0e4e94294f40bda31a241bb462e280000003f74fccf8044b043df14"
    "919373201d1725000000b5492bb0e94420bbb73204a36003e452030000005c10e4a4b549a159c440c5a7eedf7e5400000000"
    "c931c839dc47e65a179c449a7c8e1c3e00000000331bf078984feaebea84b4b9a25ab9cc140000000f383166e0434d2d27cf"
    "09805aa95669000000009f8bf812fc4a75880cd97ca629bd3a38310000004ce75a7b104c70d2985758a95a2a210b0d000000"
    "186929d7dd4bd61da864e29d8438c13c030000007852a1c2fe4ae7bfff90176c55f71d5301000000d4a3ac6ec14cec40ed8b"
    "86b7c58f420903000000dd75e5292746a3e076d2109deadc2c23110000005da643af4749d37f8e3e739805bbc1d90f000000"
    "ec6c266b8f4bc71ed9e40ba307fc420901000000613df70dea473fa2e98927b79a49410c0100000086181d60844f64acded3"
    "16aad6c7ea0d0c0100005b2cbc8de043a754bbfc68a76090a27d08000000b7064c5bf84a632470bf5b80ddd0f5cd0f000000"
    "686308e7584c236b701b3984915e261614000000d6bcff9d58014f49821221e288a8923c0b000000acd0aef26f41fe9a7faa"
    "6486fcd626fa010000000b1f4f17a545c6b4e82e3fb17d91fbd00a000000834af9356c4058e2f50918a37c24109629000000"
    "6ec18fb6e2421b8b5c2153b4fe448805010000000685e1b2c2cf7342bbf44ea507ba8b75010000003689f564ba421bfd8972"
    "96ba4efad0d50100000081d57d69ab414fe6ec514aaa28b6b7be7b000000425e9bd8464dbd24a8ac1284791764df44000000"
    "525dda5948493212785978b88be9b8700900000027d80e6f954809a68d99919ca40e189002000000e38bd5308242ea9559b1"
    "e3a66ab0ebd801000000e79e7f713a49b0e93291b3880781381b18000000aa1c1ee25e4247afd46abf89bba8444c00000000"
    "7e154a13a349e2d53c844e8d319efe9805000000fc09c46886499570d2ac6389835186c4030000002e20139579b2a1ebbae5"
    "7ff1f2c390ab050000001c1be3b6ec119fd2859f7e85e270996f0100000040eb564adc11f5107e34d392e76ac9b203000000"
    "f215c2dcd04cb46ca0a29396236d6abe020000008a991784ec43c0bb19d1b38122272d0713000000004a8ad7974658e8b519"
    "a8bab4467d481200000086f879551f4c3a937b08ba832fb961630200000052be2f610b4053da914f0d917c85b19f01000000"
    "0153d279f841af47e710cfad165c419702000000753f4e80494b8870068cd6a4dcb67e3c05000000f448d01e684c2e2fa453"
    "d0892d108ff101000000eab762a43a4e99f41fecc199b2e12482040000004f359d502f49e6f6b28549a71c633c0700000000"
    "bdfdb52e104dac018ff33681daa593330500000078563412785634127856341278563412050000008ee1af23584ee14c52c2"
    "618db7be53b90b0000003ef0a495e4490b7e56d343bad987ff9407000000194d0c4370495471699b6987e5b090df0f000000"
    "bd32feaa144c9553255e6ab6ddd1321001000000f20a68fba34bef59b519a8ba3d44c873020000000eb75099174e1ab40dfa"
    "ccbbd67f815701000000fa7af5fc8342765058e6a9b9322da0ff5d0000003113e22823471f5064fa10811eda10ea13000000"
    "def0c460344c268b017293aacc09ff5d01000000a98ccb8b7c492b64549875abe15c87440100000027c22654b245314b1fed"
    "9b9b26b17f3202000000ed0a3111614d552ea39a67af2c08a1c511000000ed0a3111614d552ea39a67af2a08a1c507000000"
    "4e7ce782a5432333c5136bb4f30d3197000000007b47250901403d7673d6919d11b4750b010000001b218842c6164845b267"
    "761a002a7a5001000000e7a30463594f5900bd21fc8c4efd2177000000009b9549dce74dc05388ea5691395d7c5e19000000"
    "fb0c82a75943a720142c548c50cf23962b0000001a5c8ae60dcac342b24114b0ddf2c1282100000085d2f3b7085e1c4a719f"
    "6b2d148a0ec506000000aae1ed937573ca10288af94da057b1490e00000078bbdff6e4a050bb4db8184023afcb600e000000"
    "9b3549dce74dc05388ea2691395d1c5e00000000965196abfc08d8458d22d7b79e56ad7801000000cdb08acbde4b8ce79313"
    "62a862efe91400000000"
)

# ---------------------------------------------------------------------------
# Default GVAS header constants
# ---------------------------------------------------------------------------
GVAS_MAGIC = b"GVAS"
NONE_TERMINATOR = b"\x05\x00\x00\x00None\x00"
DEFAULT_BRANCH = "++UE5+Release-5.8"
DEFAULT_UE4_VERSION = 522
DEFAULT_UE5_VERSION = 1018
DEFAULT_ENGINE_MAJOR = 5
DEFAULT_ENGINE_MINOR = 8
DEFAULT_ENGINE_PATCH = 4
DEFAULT_ENGINE_CHANGELIST = 58902052
DEFAULT_CUSTOM_VERSION_FORMAT = 3
DEFAULT_GVAS_CLASS = "/Script/Bacchus.BCS_SaveGame"
KNOWN_GVAS_CLASSES = [
    "/Script/Bacchus.BCS_SaveGame",
    "/Script/Bacchus.BCS_SystemSaveGame",
    "/Script/Bacchus.BCS_GameUserSettings",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Minimal PE32+ VA -> file-offset reader (stdlib only)
# ---------------------------------------------------------------------------
class PEImageError(ValueError):
    pass


@dataclass
class PESection:
    name: str
    virtual_size: int
    virtual_address: int
    raw_size: int
    raw_pointer: int


class PEImage:
    """Read VA-addressed bytes from a PE32+ file using its section table."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.size = self.path.stat().st_size
        with open(self.path, "rb") as fh:
            header = fh.read(0x1000)
        if len(header) < 0x40 or header[:2] != b"MZ":
            raise PEImageError("not a PE file (missing MZ)")
        pe_off = struct.unpack_from("<I", header, 0x3C)[0]
        if pe_off + 24 > len(header):
            raise PEImageError("PE header offset outside first page")
        if header[pe_off:pe_off + 4] != b"PE\x00\x00":
            raise PEImageError("missing PE signature")
        coff = pe_off + 4
        machine, nsec, _ts, _sym, _nsym, size_opt = struct.unpack_from("<HHIIIH", header, coff)
        if machine != 0x8664:
            raise PEImageError(f"expected PE32+ x64 machine 0x8664, got {machine:#x}")
        opt = coff + 20
        magic = struct.unpack_from("<H", header, opt)[0]
        if magic != 0x20B:
            raise PEImageError(f"expected PE32+ optional magic 0x20b, got {magic:#x}")
        image_base = struct.unpack_from("<Q", header, opt + 24)[0]
        sec_off = opt + size_opt
        if sec_off + nsec * 40 > len(header):
            raise PEImageError("section table outside first page")
        sections = []
        for i in range(nsec):
            off = sec_off + i * 40
            raw_name = header[off:off + 8].split(b"\x00", 1)[0].decode("ascii", "replace")
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", header, off + 8)
            sections.append(PESection(raw_name, vsize, va, raw_size, raw_ptr))
        self.image_base = image_base
        self.sections = sections

    def va_to_off(self, va: int, length: int = 1) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise PEImageError(f"VA {va:#x} below image base {self.image_base:#x}")
        for sec in self.sections:
            span = max(sec.virtual_size, sec.raw_size)
            if sec.virtual_address <= rva < sec.virtual_address + span:
                delta = rva - sec.virtual_address
                if delta + length > sec.raw_size:
                    raise PEImageError(
                        f"VA {va:#x} (+{length}) is in unbacked/virtual tail of {sec.name}"
                    )
                return sec.raw_pointer + delta
        raise PEImageError(f"VA {va:#x} not inside any section")

    def read_va(self, va: int, length: int) -> bytes:
        off = self.va_to_off(va, length)
        with open(self.path, "rb") as fh:
            fh.seek(off)
            data = fh.read(length)
        if len(data) != length:
            raise PEImageError(f"short read at VA {va:#x} (off {off:#x}, need {length})")
        return data

    def read_u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read_va(va, 8))[0]


def check_exe_anchors(exe_path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "exe": str(exe_path),
        "expected_size": EXE_SIZE,
        "expected_sha256": EXE_SHA256,
        "checks": [],
        "failures": [],
    }
    failures: list[str] = result["failures"]
    checks: list[dict[str, Any]] = result["checks"]

    if not exe_path.is_file():
        failures.append(f"exe not found: {exe_path}")
        result["status"] = "fail"
        return result

    size = exe_path.stat().st_size
    sha = sha256_file(exe_path)
    result["size"] = size
    result["sha256"] = sha
    checks.append({"kind": "size", "ok": size == EXE_SIZE, "actual": size})
    checks.append({"kind": "sha256", "ok": sha == EXE_SHA256, "actual": sha})
    if size != EXE_SIZE:
        failures.append(f"exe size mismatch: {size} != {EXE_SIZE}")
    if sha != EXE_SHA256:
        failures.append(f"exe SHA-256 mismatch: {sha} != {EXE_SHA256}")

    try:
        pe = PEImage(exe_path)
    except PEImageError as exc:
        failures.append(f"PE parse failed: {exc}")
        result["status"] = "fail"
        return result

    result["image_base"] = pe.image_base
    result["sections"] = [
        {
            "name": s.name,
            "virtual_address": s.virtual_address,
            "virtual_size": s.virtual_size,
            "raw_pointer": s.raw_pointer,
            "raw_size": s.raw_size,
        }
        for s in pe.sections
    ]

    for anchor_id, va, length, expected_hex in BYTE_ANCHORS:
        try:
            actual = pe.read_va(va, length).hex()
            ok = actual == expected_hex
        except PEImageError as exc:
            actual = f"<error: {exc}>"
            ok = False
        checks.append(
            {"kind": "code_bytes", "id": anchor_id, "va": f"{va:#x}", "ok": ok}
        )
        if not ok:
            failures.append(f"code anchor {anchor_id} at {va:#x}: {actual} != {expected_hex}")

    for anchor_id, va, encoding, text, expected_hex in STRING_ANCHORS:
        try:
            actual = pe.read_va(va, len(bytes.fromhex(expected_hex))).hex()
            ok = actual == expected_hex
        except PEImageError as exc:
            actual = f"<error: {exc}>"
            ok = False
        checks.append(
            {
                "kind": "string",
                "id": anchor_id,
                "va": f"{va:#x}",
                "encoding": encoding,
                "text": text,
                "ok": ok,
            }
        )
        if not ok:
            failures.append(
                f"string anchor {anchor_id} ({text!r}) at {va:#x}: {actual} != {expected_hex}"
            )

    for anchor_id, vt_va, slot, expected in VTABLE_ANCHORS:
        try:
            actual = pe.read_u64(vt_va + slot)
            ok = actual == expected
        except PEImageError as exc:
            actual = -1
            ok = False
        checks.append(
            {
                "kind": "vtable_slot",
                "id": anchor_id,
                "vtable": f"{vt_va:#x}",
                "slot": f"{slot:#x}",
                "expected": f"{expected:#x}",
                "actual": f"{actual:#x}" if actual >= 0 else "<error>",
                "ok": ok,
            }
        )
        if not ok:
            failures.append(
                f"vtable anchor {anchor_id} [{vt_va:#x}+{slot:#x}]: "
                f"{(f'{actual:#x}' if actual >= 0 else 'error')} != {expected:#x}"
            )

    result["counts"] = {
        "code_bytes": len(BYTE_ANCHORS),
        "strings": len(STRING_ANCHORS),
        "vtable_slots": len(VTABLE_ANCHORS),
        "total": len(checks),
    }
    result["status"] = "pass" if not failures else "fail"
    return result


# ---------------------------------------------------------------------------
# GameUserSettings.ini lossless document model + typed BCS view
# ---------------------------------------------------------------------------
class IniError(ValueError):
    def __init__(self, code: str, message: str, line: int | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.line = line


@dataclass
class IniLine:
    text: str
    eol: str


@dataclass
class IniEntry:
    section: str
    key: str
    value: str
    line_index: int  # 0-based physical line


class IniDocument:
    """Lossless INI line model (UTF-8/ASCII only; original writer emits CRLF)."""

    def __init__(self, data: bytes, lines: list[IniLine], text: str):
        self.data = data
        self.lines = lines
        self.text = text

    @classmethod
    def parse(cls, data: bytes) -> "IniDocument":
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("IniDocument.parse needs bytes")
        data = bytes(data)
        if data.startswith(b"\xef\xbb\xbf"):
            raise IniError("bom_present", "UTF-8 BOM is not emitted by the original writer")
        if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
            raise IniError("utf16_bom", "UTF-16 BOM is not supported by the original writer path")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise IniError("invalid_utf8", f"invalid UTF-8 at byte {exc.start}") from exc
        if "\x00" in text:
            raise IniError("nul_byte", "NUL byte in INI text")

        lines: list[IniLine] = []
        i = 0
        n = len(text)
        while i < n:
            j = i
            while j < n and text[j] not in "\r\n":
                j += 1
            content = text[i:j]
            eol = ""
            if j < n:
                if text[j] == "\r" and j + 1 < n and text[j + 1] == "\n":
                    eol = "\r\n"
                    j += 2
                elif text[j] == "\r":
                    eol = "\r"
                    j += 1
                else:
                    eol = "\n"
                    j += 1
            lines.append(IniLine(content, eol))
            i = j
        return cls(data, lines, text)

    def serialize(self) -> bytes:
        return "".join(line.text + line.eol for line in self.lines).encode("utf-8")

    def scan(self) -> dict[str, Any]:
        section_names: list[str] = []
        section_key_counts: dict[str, int] = {}
        entries: list[IniEntry] = []
        malformed_lines: list[dict[str, Any]] = []
        duplicate_keys: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()
        current: str | None = None

        for idx, line in enumerate(self.lines):
            text = line.text
            stripped = text.strip()
            if stripped == "":
                continue
            if stripped.startswith(";") or stripped.startswith("#"):
                continue
            if stripped.startswith("[") and stripped.endswith("]") and len(stripped) > 2:
                current = stripped[1:-1]
                section_names.append(current)
                section_key_counts.setdefault(current, 0)
                continue
            if "=" in text:
                if current is None:
                    malformed_lines.append({"line": idx + 1, "reason": "key_before_section", "text": text})
                    continue
                key, value = text.split("=", 1)
                entries.append(IniEntry(current, key, value, idx))
                section_key_counts[current] = section_key_counts.get(current, 0) + 1
                pair = (current, key)
                if pair in seen_keys:
                    duplicate_keys.append({"section": current, "key": key, "line": idx + 1})
                seen_keys.add(pair)
            else:
                malformed_lines.append({"line": idx + 1, "reason": "no_equals", "text": text})

        crlf = sum(1 for line in self.lines if line.eol == "\r\n")
        lf = sum(1 for line in self.lines if line.eol == "\n")
        cr = sum(1 for line in self.lines if line.eol == "\r")
        no_eol = sum(1 for line in self.lines if line.eol == "")
        return {
            "bytes": len(self.data),
            "sha256": sha256_bytes(self.data),
            "line_count": len(self.lines),
            "crlf_lines": crlf,
            "lf_lines": lf,
            "cr_lines": cr,
            "no_eol_lines": no_eol,
            "last_line_has_eol": bool(self.lines) and self.lines[-1].eol != "",
            "first_line": self.lines[0].text if self.lines else "",
            "sections": section_names,
            "section_key_counts": section_key_counts,
            "entries": entries,
            "malformed_lines": malformed_lines,
            "duplicate_keys": duplicate_keys,
        }

    def entries_in(self, section: str) -> list[IniEntry]:
        scan = self.scan()
        return [entry for entry in scan["entries"] if entry.section == section]

    def find_entries(self, section: str, key: str) -> list[IniEntry]:
        return [entry for entry in self.entries_in(section) if entry.key == key]

    def set_value(self, section: str, key: str, value: str) -> None:
        if "\r" in value or "\n" in value:
            raise IniError("invalid_value", "INI value may not contain line breaks")
        hits = self.find_entries(section, key)
        if not hits:
            raise IniError("missing_key", f"{section}/{key} not found")
        if len(hits) > 1:
            raise IniError("duplicate_key", f"{section}/{key} occurs {len(hits)} times")
        line = self.lines[hits[0].line_index]
        line.text = f"{key}={value}"

    def remove_key_line(self, section: str, key: str) -> None:
        hits = self.find_entries(section, key)
        if len(hits) != 1:
            raise IniError("missing_or_duplicate_key", f"{section}/{key} hits={len(hits)}")
        del self.lines[hits[0].line_index]

    def insert_line_after_key(self, section: str, key: str, new_text: str) -> None:
        if "\r" in new_text or "\n" in new_text:
            raise IniError("invalid_value", "line may not contain line breaks")
        hits = self.find_entries(section, key)
        if len(hits) != 1:
            raise IniError("missing_or_duplicate_key", f"{section}/{key} hits={len(hits)}")
        idx = hits[0].line_index
        eol = self.lines[idx].eol or "\r\n"
        self.lines.insert(idx + 1, IniLine(new_text, eol))


_INT_RE = re.compile(r"^-?[0-9]+$")
_INTPOINT_RE = re.compile(r"^\(X=(-?[0-9]+),Y=(-?[0-9]+)\)$")


def _parse_int_strict(text: str) -> int | None:
    if not _INT_RE.match(text):
        return None
    return int(text)


def parse_typed_bcs(doc: IniDocument) -> dict[str, Any]:
    """Typed view of the 16 BCS_GameUserSettings properties in the INI."""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    scan = doc.scan()
    if BCS_SECTION_NAME not in scan["sections"]:
        return {
            "ok": False,
            "errors": [{"code": "missing_bcs_section", "key": None, "value": None}],
            "warnings": [],
            "values": {},
            "wire": {},
            "missing_keys": list(BCS_KEY_ORDER),
            "unknown_keys": [],
            "inherited_keys": [],
            "section_key_count": 0,
            "bcs_key_count": 0,
            "inherited_key_count": 0,
            "version": None,
            "schema_status": "missing",
            "version_gate": "skip",
        }

    entries = [entry for entry in scan["entries"] if entry.section == BCS_SECTION_NAME]
    by_key: dict[str, list[str]] = {}
    for entry in entries:
        by_key.setdefault(entry.key, []).append(entry.value)

    known = set(BCS_KEY_ORDER)
    inherited = set(INHERITED_KEY_ORDER)
    values: dict[str, Any] = {}
    wire: dict[str, str] = {}
    missing_keys: list[str] = []
    unknown_keys: list[dict[str, str]] = []
    inherited_present: list[str] = []

    for key in INHERITED_KEY_ORDER:
        if key in by_key:
            if len(by_key[key]) > 1:
                errors.append({"code": "duplicate_key", "key": key, "value": by_key[key]})
            inherited_present.append(key)

    for key, vals in by_key.items():
        if key not in known and key not in inherited:
            unknown_keys.append({"key": key, "value": vals[-1]})
            warnings.append({"code": "unknown_key", "key": key})

    for key in BCS_KEY_ORDER:
        vals = by_key.get(key)
        if not vals:
            missing_keys.append(key)
            continue
        if len(vals) > 1:
            errors.append({"code": "duplicate_key", "key": key, "value": vals})
        raw = vals[-1]
        wire[key] = raw
        kind = BCS_KEY_TYPES[key]
        if kind == "enum_text_speed":
            if raw not in TEXT_SPEED_ENUM:
                errors.append({"code": "unknown_enum_member", "key": key, "value": raw})
            else:
                values[key] = TEXT_SPEED_ENUM[raw]
        elif kind == "int":
            parsed = _parse_int_strict(raw)
            if parsed is None:
                errors.append({"code": "invalid_int", "key": key, "value": raw})
            else:
                values[key] = parsed
                if key.startswith("SoundVolume") and not (0 <= parsed <= 100):
                    warnings.append({"code": "volume_out_of_0_100", "key": key, "value": raw})
                if key in ("LookSensitivityMouse", "LookSensitivityGamepad") and not (1 <= parsed <= 10):
                    warnings.append({"code": "sensitivity_clamped_1_10", "key": key, "value": raw})
        elif kind == "bool":
            if raw == "True":
                values[key] = True
            elif raw == "False":
                values[key] = False
            else:
                errors.append({"code": "noncanonical_bool", "key": key, "value": raw})
        elif kind == "string":
            if raw == "":
                errors.append({"code": "empty_name", "key": key, "value": raw})
            else:
                values[key] = raw
        elif kind == "intpoint":
            match = _INTPOINT_RE.match(raw)
            if not match:
                errors.append({"code": "invalid_intpoint", "key": key, "value": raw})
            else:
                values[key] = [int(match.group(1)), int(match.group(2))]
        else:  # pragma: no cover - defensive
            raise AssertionError(f"unhandled type {kind}")

    version: int | None = None
    version_raw = by_key.get("Version", [None])[-1]
    if version_raw is None:
        schema_status = "missing"
        version_gate = "skip"
    else:
        parsed_version = _parse_int_strict(version_raw)
        if parsed_version is None:
            errors.append({"code": "invalid_version", "key": "Version", "value": version_raw})
            schema_status = "invalid"
            version_gate = "skip"
        else:
            version = parsed_version
            if parsed_version == 5:
                schema_status = "ok"
                version_gate = "proceed"
            elif parsed_version > 5:
                schema_status = "newer"
                version_gate = "skip"
            else:
                schema_status = "older"
                version_gate = "skip"

    ok = not errors and not missing_keys
    return {
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "values": values,
        "wire": wire,
        "missing_keys": missing_keys,
        "unknown_keys": unknown_keys,
        "inherited_keys": inherited_present,
        "section_key_count": len(entries),
        "bcs_key_count": sum(1 for key in BCS_KEY_ORDER if key in by_key),
        "inherited_key_count": len(inherited_present),
        "version": version,
        "version_raw": version_raw,
        "schema_status": schema_status,
        "version_gate": version_gate,
    }


def error_codes(result: dict[str, Any]) -> list[str]:
    return [err["code"] for err in result.get("errors", [])]


# ---------------------------------------------------------------------------
# GVAS container header parser / encoder (empty-property container scope)
# ---------------------------------------------------------------------------
class GvasError(ValueError):
    def __init__(self, code: str, message: str, offset: int | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.offset = offset


class _GvasReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise GvasError(
                "truncated",
                f"need {n} bytes at {self.pos:#x}, only {self.remaining()} remain",
                self.pos,
            )
        chunk = self.data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        return struct.unpack("<H", self.take(2))[0]

    def i32(self) -> int:
        return struct.unpack("<i", self.take(4))[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def fstring(self) -> dict[str, Any]:
        start = self.pos
        length = self.i32()
        if length == 0:
            return {"length": 0, "data": b"", "text": "", "encoding": "empty", "offset": start}
        if length > 0:
            data = self.take(length)
            if data[-1:] != b"\x00":
                raise GvasError("fstring_missing_nul", "ANSI FString has no trailing NUL", start)
            text = data[:-1].decode("utf-8", "replace")
            return {"length": length, "data": data, "text": text, "encoding": "ansi", "offset": start}
        units = -length
        if units > 0x1000000:
            raise GvasError("bad_fstring_length", f"implausible UTF-16 length {length}", start)
        data = self.take(units * 2)
        if data[-2:] != b"\x00\x00":
            raise GvasError("fstring_missing_nul", "UTF-16 FString has no trailing NUL", start)
        text = data[:-2].decode("utf-16le", "replace")
        return {"length": length, "data": data, "text": text, "encoding": "utf16", "offset": start}


def _fstring_raw(fs: dict[str, Any]) -> bytes:
    return struct.pack("<i", fs["length"]) + fs["data"]


def make_fstring(text: str, *, utf16: bool = False) -> dict[str, Any]:
    if utf16:
        data = text.encode("utf-16le") + b"\x00\x00"
        return {"length": -(len(data) // 2), "data": data, "text": text, "encoding": "utf16"}
    data = text.encode("ascii") + b"\x00"
    return {"length": len(data), "data": data, "text": text, "encoding": "ansi"}


def encode_gvas(doc: dict[str, Any]) -> bytes:
    """Re-encode a parsed/built GVAS container doc (FileVersion >= 3)."""
    if doc["file_version"] < 3:
        raise GvasError("legacy_file_version", "encoder only models FileVersion >= 3")
    out = bytearray()
    out += GVAS_MAGIC
    out += struct.pack("<i", doc["file_version"])
    out += struct.pack("<ii", doc["ue4_version"], doc["ue5_version"])
    out += struct.pack(
        "<HHHI",
        doc["engine_major"],
        doc["engine_minor"],
        doc["engine_patch"],
        doc["engine_changelist"],
    )
    out += _fstring_raw(doc["branch"])
    out += struct.pack("<ii", doc["custom_version_format"], doc["custom_version_count"])
    out += doc["custom_version_bytes"]
    out += _fstring_raw(doc["class_name"])
    out += bytes([doc["post_class_leading_byte"]])
    out += doc["property_terminator"]
    out += doc["trailer"]
    return bytes(out)


def build_default_gvas(
    class_name: str = DEFAULT_GVAS_CLASS,
    *,
    file_version: int = 3,
    ue4_version: int = DEFAULT_UE4_VERSION,
    ue5_version: int = DEFAULT_UE5_VERSION,
    engine_major: int = DEFAULT_ENGINE_MAJOR,
    engine_minor: int = DEFAULT_ENGINE_MINOR,
    engine_patch: int = DEFAULT_ENGINE_PATCH,
    engine_changelist: int = DEFAULT_ENGINE_CHANGELIST,
    branch: str = DEFAULT_BRANCH,
    custom_version_format: int = DEFAULT_CUSTOM_VERSION_FORMAT,
    custom_version_bytes: bytes | None = None,
    leading_byte: int = 0,
    trailer: bytes = b"\x00\x00\x00\x00",
) -> bytes:
    if custom_version_bytes is None:
        custom_version_bytes = bytes.fromhex(DEFAULT_CUSTOM_VERSIONS_HEX)
    if len(custom_version_bytes) % 20 != 0:
        raise ValueError("custom_version_bytes must be a multiple of 20 bytes")
    doc = {
        "file_version": file_version,
        "ue4_version": ue4_version,
        "ue5_version": ue5_version,
        "engine_major": engine_major,
        "engine_minor": engine_minor,
        "engine_patch": engine_patch,
        "engine_changelist": engine_changelist,
        "branch": make_fstring(branch),
        "custom_version_format": custom_version_format,
        "custom_version_count": len(custom_version_bytes) // 20,
        "custom_version_bytes": custom_version_bytes,
        "class_name": make_fstring(class_name),
        "post_class_leading_byte": leading_byte,
        "property_terminator": NONE_TERMINATOR,
        "trailer": trailer,
    }
    return encode_gvas(doc)


def parse_gvas(data: bytes) -> dict[str, Any]:
    """Parse a GVAS container whose tagged property list is empty (``None``).

    Scope note: the tagged-property grammar is owned by p12/p73. p45 verifies
    the container header, class FString, post-class leading byte, ``None``
    property-list terminator and trailing bytes. Non-empty property lists are
    rejected with ``properties_not_modeled`` rather than guessed.
    """
    r = _GvasReader(data)
    if r.remaining() < 4:
        raise GvasError("truncated", "file shorter than magic", 0)
    if r.take(4) != GVAS_MAGIC:
        raise GvasError("bad_magic", "first four bytes are not ASCII 'GVAS'", 0)
    file_version = r.i32()
    if file_version < 3:
        raise GvasError(
            "legacy_file_version",
            f"FileVersion {file_version} < 3 selects the legacy loader path "
            "(not modeled; live probe31 observed FileVersion=2 rejected)",
            4,
        )
    ue4_version = r.i32()
    ue5_version = r.i32()
    engine_major = r.u16()
    engine_minor = r.u16()
    engine_patch = r.u16()
    engine_changelist = r.u32()
    branch = r.fstring()
    custom_version_format = r.i32()
    custom_version_count = r.i32()
    if custom_version_count < 0:
        raise GvasError(
            "bad_custom_version_count",
            f"negative custom version count {custom_version_count}",
            r.pos - 4,
        )
    table_bytes = custom_version_count * 20
    if table_bytes > r.remaining():
        raise GvasError(
            "truncated",
            f"custom version table needs {table_bytes} bytes, only {r.remaining()} remain",
            r.pos,
        )
    custom_version_bytes = r.take(table_bytes)
    class_name = r.fstring()
    if class_name["text"] == "":
        raise GvasError("empty_class_name", "class name FString is empty", class_name["offset"])
    if r.remaining() < 1:
        raise GvasError("truncated", "missing post-class leading byte", r.pos)
    leading_byte = r.u8()
    if data[r.pos:r.pos + len(NONE_TERMINATOR)] == NONE_TERMINATOR:
        terminator = NONE_TERMINATOR
        r.pos += len(NONE_TERMINATOR)
        trailer = data[r.pos:]
        if len(trailer) < 4:
            raise GvasError("truncated_trailer", f"trailer has only {len(trailer)} bytes", r.pos)
    else:
        remaining = data[r.pos:]
        if len(remaining) < len(NONE_TERMINATOR) and NONE_TERMINATOR.startswith(remaining):
            raise GvasError("truncated", "truncated property-list terminator", r.pos)
        raise GvasError(
            "properties_not_modeled",
            "tagged property list is not empty at "
            f"{r.pos:#x}; p45 container probe only handles empty property lists",
            r.pos,
        )

    warnings: list[str] = []
    if len(trailer) != 4:
        warnings.append("trailer_length_not_4")
    if custom_version_format != 3:
        warnings.append("custom_version_format_not_3")
    if class_name["text"] not in KNOWN_GVAS_CLASSES:
        warnings.append("class_not_registered_in_p45_catalog")

    doc: dict[str, Any] = {
        "file_version": file_version,
        "ue4_version": ue4_version,
        "ue5_version": ue5_version,
        "engine_major": engine_major,
        "engine_minor": engine_minor,
        "engine_patch": engine_patch,
        "engine_changelist": engine_changelist,
        "branch": branch,
        "branch_text": branch["text"],
        "custom_version_format": custom_version_format,
        "custom_version_count": custom_version_count,
        "custom_version_bytes": custom_version_bytes,
        "class_name": class_name,
        "class_name_text": class_name["text"],
        "post_class_leading_byte": leading_byte,
        "property_terminator": terminator,
        "trailer": trailer,
        "trailer_hex": trailer.hex(),
        "warnings": warnings,
    }
    encoded = encode_gvas(doc)
    if encoded != data:
        raise GvasError("roundtrip_mismatch", "re-encoded container differs from input")
    doc["roundtrip_ok"] = True
    return doc


# ---------------------------------------------------------------------------
# Deterministic vector construction
# ---------------------------------------------------------------------------
def _edited_ini(real_ini: bytes, edits: dict[str, str]) -> bytes:
    doc = IniDocument.parse(real_ini)
    for key, value in edits.items():
        doc.set_value(BCS_SECTION_NAME, key, value)
    return doc.serialize()


def build_vectors(real_ini: bytes) -> dict[str, dict[str, Any]]:
    """Return {relative_path: {data, meta}} for all p45 vectors."""
    files: dict[str, dict[str, Any]] = {}

    def add_ini(name: str, data: bytes, provenance: str, description: str, expect: dict[str, Any]) -> None:
        rel = f"ini/{name}"
        files[rel] = {
            "data": data,
            "meta": {
                "name": rel,
                "kind": "ini",
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "provenance": provenance,
                "description": description,
                "expect": expect,
            },
        }

    def add_gvas(name: str, data: bytes, provenance: str, description: str, expect: dict[str, Any]) -> None:
        rel = f"gvas/{name}"
        files[rel] = {
            "data": data,
            "meta": {
                "name": rel,
                "kind": "gvas",
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "provenance": provenance,
                "description": description,
                "expect": expect,
            },
        }

    # --- INI vectors -------------------------------------------------------
    add_ini(
        "real_GameUserSettings_640x360.ini",
        real_ini,
        "original-runtime-capture",
        "Shipping exe output (%LOCALAPPDATA%\\PUKEY_GODDESS_SHOT_TRICK\\Saved\\Config\\Windows)"
        " launched with -nullrhi -nosound -windowed -ResX=640 -ResY=360 -unattended.",
        {"parse": "ok", "roundtrip": True, "typed_ok": True, "schema_status": "ok"},
    )

    edit_bytes = _edited_ini(real_ini, REAL_EDIT)
    add_ini(
        "edit_real_3fields.ini",
        edit_bytes,
        "derived-from-real-capture",
        "Real capture with TextSpeedType=Maximum, SoundVolumeMaster=77,"
        " bSpecialScreenEffect=False; matches p12 and p73 byte-identical output.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": True,
            "schema_status": "ok",
            "edited_values": {
                "TextSpeedType": 3,
                "SoundVolumeMaster": 77,
                "bSpecialScreenEffect": False,
            },
            "changed_lines": REAL_EDIT_CHANGED_LINES,
        },
    )

    doc = IniDocument.parse(real_ini)
    doc.set_value(BCS_SECTION_NAME, "Version", "6")
    add_ini(
        "version_newer_6.ini",
        doc.serialize(),
        "derived-from-real-capture",
        "Version=6 (newer schema): values parse, Version==5 gate is skipped.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": True,
            "schema_status": "newer",
            "version_gate": "skip",
            "version": 6,
        },
    )

    doc = IniDocument.parse(real_ini)
    doc.remove_key_line(BCS_SECTION_NAME, "Version")
    add_ini(
        "version_missing.ini",
        doc.serialize(),
        "derived-from-real-capture",
        "Version key removed: all 16 BCS keys still parse, schema status missing, gate skipped.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": True,
            "schema_status": "missing",
            "version_gate": "skip",
            "version": None,
        },
    )

    doc = IniDocument.parse(real_ini)
    doc.set_value(BCS_SECTION_NAME, "TextSpeedType", "EBCS_TextSpeedType_Turbo")
    add_ini(
        "unknown_enum.ini",
        doc.serialize(),
        "derived-from-real-capture",
        "Unknown enum member EBCS_TextSpeedType_Turbo; must not be guessed.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": False,
            "schema_status": "ok",
            "error_codes": ["unknown_enum_member"],
        },
    )

    doc = IniDocument.parse(real_ini)
    doc.insert_line_after_key(
        BCS_SECTION_NAME, "bMoveKeyPresetInitialized", "FutureGameplayToggle=True"
    )
    add_ini(
        "future_unknown_key.ini",
        doc.serialize(),
        "derived-from-real-capture",
        "Forward-compatible unknown key in BCS section: preserved verbatim and reported.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": True,
            "schema_status": "ok",
            "unknown_keys": ["FutureGameplayToggle"],
            "section_key_count": 50,
        },
    )

    add_ini(
        "bom_utf8.ini",
        b"\xef\xbb\xbf" + real_ini,
        "derived-from-real-capture",
        "UTF-8 BOM prefix (never emitted by original writer); strict parser rejects.",
        {"parse": "error", "error": "bom_present"},
    )

    add_ini(
        "invalid_utf8.ini",
        real_ini + b"\xff",
        "derived-from-real-capture",
        "Trailing 0xFF byte after final CRLF; strict UTF-8 parser rejects.",
        {"parse": "error", "error": "invalid_utf8"},
    )

    enum_at = real_ini.index(b"TextSpeedType=EBCS_TextSpeedType_Normal")
    cut = enum_at + len(b"TextSpeedType=EBCS_TextSpeedType_No")
    add_ini(
        "truncated_mid_value.ini",
        real_ini[:cut],
        "derived-from-real-capture",
        "Truncated inside the TextSpeedType value (no final EOL, later keys absent).",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": False,
            "schema_status": "missing",
            "version_gate": "skip",
            "error_codes": ["unknown_enum_member"],
            "last_line_has_eol": False,
            "missing_keys_min": 1,
        },
    )

    doc = IniDocument.parse(real_ini)
    if doc.lines and doc.lines[-1].text == "" and doc.lines[-1].eol == "\r\n":
        doc.lines.pop()
    if doc.lines and doc.lines[-1].eol == "\r\n":
        doc.lines[-1].eol = ""
    add_ini(
        "no_final_crlf.ini",
        doc.serialize(),
        "derived-from-real-capture",
        "Real capture without the trailing blank line and final CRLF; lossless"
        " parse/round-trip, flagged by diagnostics.",
        {
            "parse": "ok",
            "roundtrip": True,
            "typed_ok": True,
            "schema_status": "ok",
            "last_line_has_eol": False,
        },
    )

    # --- GVAS vectors ------------------------------------------------------
    default = build_default_gvas()
    add_gvas(
        "default_BCS_SaveGame_83.sav",
        default,
        "synthetic-from-recovered-format",
        "1763-byte BCS_SaveGame header with 83 custom versions, 0 properties;"
        " byte-identical to p12 pinned default vector.",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {
                "file_version": 3,
                "ue4_version": 522,
                "ue5_version": 1018,
                "engine_major": 5,
                "engine_minor": 8,
                "engine_patch": 4,
                "engine_changelist": 58902052,
                "branch_text": "++UE5+Release-5.8",
                "custom_version_format": 3,
                "custom_version_count": 83,
                "class_name_text": "/Script/Bacchus.BCS_SaveGame",
                "post_class_leading_byte": 0,
                "trailer_hex": "00000000",
            },
            "warnings": [],
            "pinned_sha256": P12_DEFAULT_GVAS_SHA256,
        },
    )

    add_gvas(
        "default_BCS_GameUserSettings_83.sav",
        build_default_gvas("/Script/Bacchus.BCS_GameUserSettings"),
        "synthetic-from-recovered-format",
        "Same header with class /Script/Bacchus.BCS_GameUserSettings (container-only view;"
        " Windows settings on disk are GameUserSettings.ini).",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {
                "file_version": 3,
                "class_name_text": "/Script/Bacchus.BCS_GameUserSettings",
                "post_class_leading_byte": 0,
                "trailer_hex": "00000000",
                "custom_version_count": 83,
            },
            "warnings": [],
        },
    )

    # Legacy FileVersion=2 marker: magic, FileVersion=2, one i32 package
    # version (504), zero padding. Matches p12's pinned 44-byte
    # p12_file_version2.sav fixture; original loader branches at <3 and
    # probe31 observed FileVersion=2 rejected, so p45 models only rejection.
    add_gvas(
        "fileversion_2_legacy.sav",
        bytes.fromhex("4756415302000000f8010000" + "00" * 32),
        "synthetic-from-recovered-format",
        "Legacy FileVersion=2 marker (44 B, identical to p12 p12_file_version2.sav);"
        " original loader enters the legacy <3 branch; probe31 observed rejection.",
        {
            "parse": "error",
            "error": "legacy_file_version",
            "pinned_sha256": "e15e75999d406595df3d003df87e2b352c9464d5403d6ed7735ebc645065f87c",
        },
    )

    add_gvas(
        "fileversion_4_83.sav",
        build_default_gvas(file_version=4),
        "synthetic-from-recovered-format",
        "FileVersion=4 header with unchanged body. Original loader has no upper-bound"
        " check (p73 probe31 accepted FileVersion=4); p73 host strict refuses !=3.",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {
                "file_version": 4,
                "class_name_text": "/Script/Bacchus.BCS_SaveGame",
                "custom_version_count": 83,
            },
            "warnings": [],
        },
    )

    add_gvas(
        "fileversion_65_83.sav",
        build_default_gvas(file_version=65),
        "synthetic-from-recovered-format",
        "FileVersion=65 header; structural container parses/preserves (original loader"
        " compares only <3), p12 tolerant accepts, p73 host strict refuses.",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {"file_version": 65, "class_name_text": "/Script/Bacchus.BCS_SaveGame"},
            "warnings": [],
        },
    )

    add_gvas(
        "bad_magic.sav",
        b"XGVS" + default[4:],
        "synthetic-from-recovered-format",
        "Magic changed to XGVS; original loader compares dword 0x53415647 and rejects.",
        {"parse": "error", "error": "bad_magic"},
    )

    add_gvas(
        "truncated_header_1600.sav",
        default[:1600],
        "synthetic-from-recovered-format",
        "Cut at 1600 bytes inside the 83-entry custom version table; must reject as truncated.",
        {"parse": "error", "error": "truncated"},
    )

    add_gvas(
        "custom_format_4.sav",
        build_default_gvas(custom_version_format=4),
        "synthetic-from-recovered-format",
        "CustomVersionFormat=4; original passes low byte to custom-version reader"
        " (format semantics not modeled), host p73 refuses !=3.",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {"custom_version_format": 4, "custom_version_count": 83},
            "warnings": ["custom_version_format_not_3"],
        },
    )

    add_gvas(
        "unknown_class.sav",
        build_default_gvas("/Script/Bacchus.BCS_NoSuchClass"),
        "synthetic-from-recovered-format",
        "Unregistered class name; structural container preserves bytes, class resolution"
        " would fail (host p73 UnknownClass / p12 KindMismatch).",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {"class_name_text": "/Script/Bacchus.BCS_NoSuchClass"},
            "warnings": ["class_not_registered_in_p45_catalog"],
        },
    )

    add_gvas(
        "leading1_trailer_nonzero.sav",
        build_default_gvas(leading_byte=1, trailer=bytes.fromhex("deadbeef")),
        "synthetic-from-recovered-format",
        "Post-class leading byte 0x01 and non-zero trailer DEADBEEF preserved verbatim"
        " (p73 typed round-trip canonicalizes both to 0; p12 preserves).",
        {
            "parse": "ok",
            "roundtrip": True,
            "fields": {
                "post_class_leading_byte": 1,
                "trailer_hex": "deadbeef",
                "file_version": 3,
            },
            "warnings": [],
        },
    )

    return files


def build_manifest(files: dict[str, dict[str, Any]]) -> dict[str, Any]:
    entries = [files[name]["meta"] for name in sorted(files)]
    ini_files = [e for e in entries if e["kind"] == "ini"]
    gvas_files = [e for e in entries if e["kind"] == "gvas"]
    return {
        "schema": "dgps4.p45.vectors.v1",
        "task": TASK,
        "agent": AGENT,
        "generated_by": "tools/rev/p45_save_probe.py",
        "source_exe": {"size": EXE_SIZE, "sha256": EXE_SHA256},
        "real_capture": {
            "file": "ini/real_GameUserSettings_640x360.ini",
            "bytes": REAL_INI_SIZE,
            "sha256": REAL_INI_SHA256,
        },
        "edit_cross_check": {
            "file": "ini/edit_real_3fields.ini",
            "bytes": EDIT_INI_SIZE,
            "sha256": EDIT_INI_SHA256,
            "matches": "p12 (agent-52) and p73 (agent-51) byte-identical edit output",
        },
        "p12_default_gvas": {
            "file": "gvas/default_BCS_SaveGame_83.sav",
            "bytes": 1763,
            "sha256": P12_DEFAULT_GVAS_SHA256,
        },
        "files": entries,
        "totals": {
            "files": len(entries),
            "bytes": sum(e["bytes"] for e in entries),
            "ini_files": len(ini_files),
            "ini_bytes": sum(e["bytes"] for e in ini_files),
            "gvas_files": len(gvas_files),
            "gvas_bytes": sum(e["bytes"] for e in gvas_files),
        },
    }


def write_vectors(vectors_dir: Path, real_ini: bytes, verbose: bool = True) -> dict[str, Any]:
    files = build_vectors(real_ini)
    vectors_dir = Path(vectors_dir)
    (vectors_dir / "ini").mkdir(parents=True, exist_ok=True)
    (vectors_dir / "gvas").mkdir(parents=True, exist_ok=True)
    for rel in sorted(files):
        path = vectors_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(files[rel]["data"])
    manifest = build_manifest(files)
    (vectors_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    if verbose:
        print(
            f"wrote {manifest['totals']['files']} vectors "
            f"({manifest['totals']['ini_files']} ini, {manifest['totals']['gvas_files']} gvas; "
            f"{manifest['totals']['bytes']} bytes) + manifest.json -> {vectors_dir}"
        )
    return manifest


# ---------------------------------------------------------------------------
# --check verification
# ---------------------------------------------------------------------------
class Checker:
    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []
        self.notes: list[str] = []

    def ok(self, condition: bool, message: str) -> bool:
        self.checks += 1
        if not condition:
            self.failures.append(message)
        return bool(condition)

    def eq(self, actual: Any, expected: Any, label: str) -> bool:
        return self.ok(actual == expected, f"{label}: {actual!r} != {expected!r}")


def _check_vector_semantics(checker: Checker, rel: str, data: bytes, meta: dict[str, Any]) -> dict[str, Any]:
    expect = meta["expect"]
    summary: dict[str, Any] = {"name": rel, "kind": meta["kind"]}
    if "pinned_sha256" in expect:
        checker.eq(sha256_bytes(data), expect["pinned_sha256"], f"{rel} pinned sha256")
    if meta["kind"] == "ini":
        try:
            doc = IniDocument.parse(data)
            parse_err = None
        except IniError as exc:
            doc = None
            parse_err = exc.code
        if expect["parse"] == "error":
            checker.eq(parse_err, expect["error"], f"{rel} parse error")
            summary["parse"] = f"error:{parse_err}"
            return summary
        checker.ok(parse_err is None, f"{rel}: unexpected INI parse error {parse_err}")
        if doc is None:
            return summary
        ok_rt = doc.serialize() == data
        checker.ok(ok_rt, f"{rel}: INI round-trip is not byte-identical")
        stats = doc.scan()
        if "last_line_has_eol" in expect:
            checker.eq(stats["last_line_has_eol"], expect["last_line_has_eol"], f"{rel} last_line_has_eol")
        typed = parse_typed_bcs(doc)
        checker.eq(typed["ok"], expect["typed_ok"], f"{rel} typed_ok")
        checker.eq(typed["schema_status"], expect["schema_status"], f"{rel} schema_status")
        if "version_gate" in expect:
            checker.eq(typed["version_gate"], expect["version_gate"], f"{rel} version_gate")
        if "version" in expect:
            checker.eq(typed["version"], expect["version"], f"{rel} version")
        if "error_codes" in expect:
            checker.eq(error_codes(typed), expect["error_codes"], f"{rel} error_codes")
        else:
            checker.eq(error_codes(typed), [], f"{rel} error_codes")
        if "unknown_keys" in expect:
            actual_unknown = [entry["key"] for entry in typed["unknown_keys"]]
            checker.eq(actual_unknown, expect["unknown_keys"], f"{rel} unknown_keys")
        if "section_key_count" in expect:
            checker.eq(typed["section_key_count"], expect["section_key_count"], f"{rel} section_key_count")
        if "missing_keys_min" in expect:
            checker.ok(
                len(typed["missing_keys"]) >= expect["missing_keys_min"],
                f"{rel}: expected >= {expect['missing_keys_min']} missing keys, got {len(typed['missing_keys'])}",
            )
        if "edited_values" in expect:
            for key, value in expect["edited_values"].items():
                checker.eq(typed["values"].get(key), value, f"{rel} edited {key}")
        summary.update(
            {
                "parse": "ok",
                "roundtrip": ok_rt,
                "typed_ok": typed["ok"],
                "schema_status": typed["schema_status"],
                "error_codes": error_codes(typed),
                "lines": stats["line_count"],
            }
        )
        return summary

    # GVAS
    try:
        doc = parse_gvas(data)
        parse_err = None
    except GvasError as exc:
        doc = None
        parse_err = exc.code
    if expect["parse"] == "error":
        checker.eq(parse_err, expect["error"], f"{rel} parse error")
        summary["parse"] = f"error:{parse_err}"
        return summary
    checker.ok(parse_err is None, f"{rel}: unexpected GVAS parse error {parse_err}")
    if doc is None:
        return summary
    ok_rt = encode_gvas(doc) == data
    checker.ok(ok_rt, f"{rel}: GVAS round-trip is not byte-identical")
    for field, value in expect.get("fields", {}).items():
        checker.eq(doc[field], value, f"{rel} field {field}")
    if "warnings" in expect:
        checker.eq(doc["warnings"], expect["warnings"], f"{rel} warnings")
    summary.update(
        {
            "parse": "ok",
            "roundtrip": ok_rt,
            "file_version": doc["file_version"],
            "class_name": doc["class_name_text"],
            "custom_versions": doc["custom_version_count"],
            "warnings": doc["warnings"],
        }
    )
    return summary


def check_vectors(vectors_dir: Path) -> Checker:
    checker = Checker()
    manifest_path = vectors_dir / "manifest.json"
    if not checker.ok(manifest_path.is_file(), f"missing manifest: {manifest_path}"):
        return checker
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        checker.ok(False, f"cannot parse manifest: {exc}")
        return checker

    checker.eq(manifest.get("schema"), "dgps4.p45.vectors.v1", "manifest schema")
    entries = manifest.get("files", [])
    by_name = {entry["name"]: entry for entry in entries}
    checker.eq(len(by_name), len(entries), "manifest unique names")

    real_rel = "ini/real_GameUserSettings_640x360.ini"
    real_path = vectors_dir / real_rel
    if not checker.ok(real_path.is_file(), f"missing real capture vector {real_path}"):
        return checker
    real = real_path.read_bytes()
    checker.eq(len(real), REAL_INI_SIZE, "real INI bytes")
    checker.eq(sha256_bytes(real), REAL_INI_SHA256, "real INI sha256")

    # 1. Rebuild every vector deterministically and compare with committed bytes + manifest.
    regenerated = build_vectors(real)
    expected_names = set(regenerated)
    checker.eq(set(by_name), expected_names, "manifest file set")
    for rel in sorted(expected_names):
        item = regenerated[rel]
        meta = item["meta"]
        path = vectors_dir / rel
        if not checker.ok(path.is_file(), f"missing vector file {rel}"):
            continue
        actual = path.read_bytes()
        checker.ok(actual == item["data"], f"{rel}: committed bytes differ from deterministic rebuild")
        checker.eq(sha256_bytes(actual), meta["sha256"], f"{rel}: sha256")
        checker.eq(len(actual), meta["bytes"], f"{rel}: bytes")
        m = by_name.get(rel)
        if checker.ok(m is not None, f"{rel}: not listed in manifest"):
            checker.eq(m.get("sha256"), meta["sha256"], f"{rel}: manifest sha256")
            checker.eq(m.get("bytes"), meta["bytes"], f"{rel}: manifest bytes")
            checker.eq(m.get("kind"), meta["kind"], f"{rel}: manifest kind")
            checker.eq(m.get("expect"), meta["expect"], f"{rel}: manifest expect")
    checker.eq(manifest["totals"]["files"], len(regenerated), "manifest total files")
    checker.eq(manifest["totals"]["bytes"], sum(v["meta"]["bytes"] for v in regenerated.values()), "manifest total bytes")

    # 2. Per-vector semantics.
    summaries: list[dict[str, Any]] = []
    for rel in sorted(regenerated):
        path = vectors_dir / rel
        if not path.is_file():
            continue
        summaries.append(_check_vector_semantics(checker, rel, path.read_bytes(), regenerated[rel]["meta"]))

    # 3. Explicit real-capture layout assertions.
    real_doc = IniDocument.parse(real)
    stats = real_doc.scan()
    checker.eq(stats["line_count"], 72, "real lines")
    checker.eq(stats["crlf_lines"], 72, "real CRLF lines")
    checker.eq(stats["lf_lines"], 0, "real bare-LF lines")
    checker.eq(stats["cr_lines"], 0, "real bare-CR lines")
    checker.eq(stats["first_line"], ";METADATA=(Diff=true, UseCommands=true)", "real metadata line")
    checker.eq(stats["sections"], SECTIONS_EXPECTED, "real sections")
    checker.eq(stats["section_key_counts"].get(SCALABILITY_SECTION_NAME), 12, "real ScalabilityGroups keys")
    checker.eq(stats["section_key_counts"].get(BCS_SECTION_NAME), 49, "real BCS section keys")
    checker.eq(stats["malformed_lines"], [], "real malformed lines")
    checker.eq(stats["duplicate_keys"], [], "real duplicate keys")

    typed = parse_typed_bcs(real_doc)
    checker.ok(typed["ok"], f"real typed parse not ok: {typed['errors']}")
    checker.eq(typed["values"], REAL_TYPED_VALUES, "real typed values")
    checker.eq(typed["bcs_key_count"], 16, "real BCS key count")
    checker.eq(typed["inherited_key_count"], 33, "real inherited key count")
    checker.eq(typed["unknown_keys"], [], "real unknown keys")
    checker.eq(typed["schema_status"], "ok", "real schema status")
    checker.eq(typed["version"], 5, "real Version")
    version_entries = real_doc.find_entries(BCS_SECTION_NAME, "Version")
    checker.eq(len(version_entries), 1, "real Version entry count")
    if version_entries:
        checker.eq(version_entries[0].line_index + 1, 46, "real Version line number")
    bcs_entries = real_doc.entries_in(BCS_SECTION_NAME)
    checker.eq([e.key for e in bcs_entries[:16]], BCS_KEY_ORDER, "real first 16 BCS keys order")
    checker.eq([e.key for e in bcs_entries[16:]], INHERITED_KEY_ORDER, "real inherited keys order")

    # 4. Deterministic edit assertions + cross-check hash against p12/p73 output.
    edit = _edited_ini(real, REAL_EDIT)
    checker.eq(len(edit), EDIT_INI_SIZE, "edit INI bytes")
    checker.eq(sha256_bytes(edit), EDIT_INI_SHA256, "edit INI sha256")
    edit_doc = IniDocument.parse(edit)
    real_lines = [line.text for line in real_doc.lines]
    edit_lines = [line.text for line in edit_doc.lines]
    checker.eq(len(edit_lines), len(real_lines), "edit line count")
    changed = [i + 1 for i, (a, b) in enumerate(zip(real_lines, edit_lines)) if a != b]
    checker.eq(changed, REAL_EDIT_CHANGED_LINES, "edit changed line numbers")
    edit_typed = parse_typed_bcs(edit_doc)
    checker.eq(edit_typed["values"]["TextSpeedType"], 3, "edit TextSpeedType")
    checker.eq(edit_typed["values"]["SoundVolumeMaster"], 77, "edit SoundVolumeMaster")
    checker.eq(edit_typed["values"]["bSpecialScreenEffect"], False, "edit bSpecialScreenEffect")

    # 5. Default GVAS cross-check with p12 pinned hash.
    default_gvas = build_default_gvas()
    checker.eq(len(default_gvas), 1763, "default GVAS bytes")
    checker.eq(sha256_bytes(default_gvas), P12_DEFAULT_GVAS_SHA256, "default GVAS sha256 == p12 pinned")

    # 6. Policy summary assertions (documented, not guessed): FileVersion 4/65 parse,
    # structural rejection for bad magic/truncated, custom-format warning.
    doc4 = parse_gvas(build_default_gvas(file_version=4))
    checker.eq(doc4["file_version"], 4, "FileVersion=4 structural parse")
    doc65 = parse_gvas(build_default_gvas(file_version=65))
    checker.eq(doc65["file_version"], 65, "FileVersion=65 structural parse")

    # Store notes for reporting.
    checker.notes = [
        f"vectors: {len(regenerated)} files, "
        f"{sum(v['meta']['bytes'] for v in regenerated.values())} bytes "
        f"(ini={sum(1 for v in regenerated.values() if v['meta']['kind'] == 'ini')}, "
        f"gvas={sum(1 for v in regenerated.values() if v['meta']['kind'] == 'gvas')})",
        "real INI: 1932 B sha256 " + REAL_INI_SHA256
        + " | 72 lines all CRLF | 4 sections | BCS section 49 keys = 16 BCS + 33 inherited"
        + " | Version=5 line 46 | typed OK",
        "edit INI: 1933 B sha256 " + EDIT_INI_SHA256
        + f" | changed lines {REAL_EDIT_CHANGED_LINES} | matches p12+p73",
        "default GVAS: 1763 B sha256 " + P12_DEFAULT_GVAS_SHA256
        + " | 83 custom versions | round-trip OK | matches p12 pinned vector",
    ]
    return checker


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def default_vectors_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "tests" / "rev" / "p45_vectors"


def cmd_check(args: argparse.Namespace) -> int:
    vectors_dir = Path(args.vectors).resolve() if args.vectors else default_vectors_dir()
    checker = check_vectors(vectors_dir)
    exe_result = None
    if args.exe:
        exe_result = check_exe_anchors(Path(args.exe))
        for failure in exe_result["failures"]:
            checker.failures.append("exe: " + failure)
        checker.checks += len(exe_result["checks"])
    status = "PASS" if not checker.failures else "FAIL"
    payload = {
        "status": "pass" if status == "PASS" else "fail",
        "checks": checker.checks,
        "failures": checker.failures,
        "notes": checker.notes,
        "vectors_dir": str(vectors_dir),
        "exe": exe_result,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"p45 check: {status} ({checker.checks} checks, {len(checker.failures)} failures)")
        print(f"vectors dir: {vectors_dir}")
        for note in checker.notes:
            print("  " + note)
        if exe_result:
            counts = exe_result.get("counts", {})
            print(
                "exe anchors: "
                f"{exe_result['status'].upper()} "
                f"(size={exe_result.get('size')} sha256={exe_result.get('sha256')}; "
                f"code={counts.get('code_bytes', 0)} strings={counts.get('strings', 0)} "
                f"vtable_slots={counts.get('vtable_slots', 0)})"
            )
        for failure in checker.failures:
            print("  FAIL: " + failure)
    return 0 if status == "PASS" else 1


def cmd_exe(args: argparse.Namespace) -> int:
    result = check_exe_anchors(Path(args.exe))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"p45 exe anchors: {result['status'].upper()} "
            f"(checks={len(result['checks'])}, failures={len(result['failures'])})"
        )
        print(f"  exe: {result['exe']}")
        if "size" in result:
            print(f"  size: {result['size']} (expected {EXE_SIZE})")
            print(f"  sha256: {result['sha256']}")
        if "counts" in result:
            print(f"  counts: {result['counts']}")
        for failure in result["failures"]:
            print("  FAIL: " + failure)
    return 0 if result["status"] == "pass" else 1


def cmd_write_vectors(args: argparse.Namespace) -> int:
    vectors_dir = Path(args.vectors).resolve() if args.vectors else default_vectors_dir()
    if args.real_ini:
        real_ini = Path(args.real_ini).read_bytes()
    else:
        real_ini = (vectors_dir / "ini" / "real_GameUserSettings_640x360.ini").read_bytes()
    if len(real_ini) != REAL_INI_SIZE or sha256_bytes(real_ini) != REAL_INI_SHA256:
        print(
            f"error: real capture mismatch: bytes={len(real_ini)} sha256={sha256_bytes(real_ini)}; "
            f"expected bytes={REAL_INI_SIZE} sha256={REAL_INI_SHA256}",
            file=sys.stderr,
        )
        return 1
    write_vectors(vectors_dir, real_ini, verbose=not args.json)
    if args.json:
        manifest = json.loads((vectors_dir / "manifest.json").read_text(encoding="utf-8"))
        print(json.dumps(manifest, indent=2))
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    vectors_dir = Path(args.vectors).resolve() if args.vectors else default_vectors_dir()
    real = (vectors_dir / "ini" / "real_GameUserSettings_640x360.ini").read_bytes()
    doc = IniDocument.parse(real)
    typed = parse_typed_bcs(doc)
    stats = doc.scan()
    payload = {
        "bytes": len(real),
        "sha256": sha256_bytes(real),
        "stats": {k: v for k, v in stats.items() if k not in ("entries",)},
        "typed": {
            "ok": typed["ok"],
            "values": typed["values"],
            "wire": typed["wire"],
            "schema_status": typed["schema_status"],
            "version": typed["version"],
            "version_gate": typed["version_gate"],
            "bcs_key_count": typed["bcs_key_count"],
            "inherited_key_count": typed["inherited_key_count"],
        },
    }
    print(json.dumps(payload, indent=2))
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command")

    p_check = sub.add_parser("check", help="verify committed vectors, round-trips and edge cases")
    p_check.add_argument("--vectors", help="vector dir (default: repo tests/rev/p45_vectors)")
    p_check.add_argument("--exe", help="also verify anchors against the original shipping exe")
    p_check.add_argument("--json", action="store_true", help="print JSON result")
    p_check.set_defaults(func=cmd_check)

    p_exe = sub.add_parser("exe", help="verify anchors against the original shipping exe")
    p_exe.add_argument("--exe", required=True, help="path to shipping exe")
    p_exe.add_argument("--json", action="store_true", help="print JSON result")
    p_exe.set_defaults(func=cmd_exe)

    p_write = sub.add_parser("write-vectors", help="regenerate vectors and manifest deterministically")
    p_write.add_argument("--vectors", help="vector dir (default: repo tests/rev/p45_vectors)")
    p_write.add_argument("--real-ini", help="real 640x360 GameUserSettings.ini capture")
    p_write.add_argument("--json", action="store_true", help="print manifest JSON")
    p_write.set_defaults(func=cmd_write_vectors)

    p_summary = sub.add_parser("summary", help="print parsed real capture summary as JSON")
    p_summary.add_argument("--vectors", help="vector dir (default: repo tests/rev/p45_vectors)")
    p_summary.set_defaults(func=cmd_summary)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default: check.
        args = parser.parse_args(["check", *(argv if argv is not None else sys.argv[1:])])
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
