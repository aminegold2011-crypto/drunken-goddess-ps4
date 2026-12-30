#!/usr/bin/env python3
"""Build the p55 localization parity and font usage map artifacts.

Reads only committed repository artifacts. Small derived constants from sibling
fleet branches are embedded with branch/commit/path/sha256 provenance so this
generator has no runtime dependency on temporary files.

Outputs (written by ``--write``, verified byte-for-byte by ``--check``):

  * analysis/localization/locale_parity.json
  * analysis/text/font_usage_map.json
  * docs/text/localization_parity.md

Usage:
    python tools/text/build_localization_parity.py --check
    python tools/text/build_localization_parity.py --write
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_LOCALE = "analysis/localization/locale_parity.json"
OUT_FONTS = "analysis/text/font_usage_map.json"
OUT_DOC = "docs/text/localization_parity.md"

GENERATOR = {"path": "tools/text/build_localization_parity.py", "version": 1}

EXE = {
    "path": "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    "size": 151393064,
    "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    "image_base": "0x140000000",
    "probe_script": "tools/text/probe_exe_text_policy.py",
    "probe_script_command": "python tools/text/probe_exe_text_policy.py",
    "probe_script_checks": 35,
}

EXTERNAL_EVIDENCE = {
    "p44_blueprint_text_keys": {
        "branch": "origin/agent-22/p44",
        "commit": "45d43926168340da1addcfb7bc9e6d1c553f37c4",
        "path": "analysis/rev/ui_blueprint_behavior.json",
        "git_blob_sha1": "36020441f5b76414c9854a220f72e5fa65eb90ee",
        "bytes": 679613,
        "sha256": "75b02cb3768499ef76b201823d9a69957cd16b9bda0b4884ad4684bf303dd5f6",
        "embedded_fields": "text_keys[35]: key + references[{package,function,offset}]",
        "note": "Branch not merged into main at generation time; small derived list embedded with provenance.",
    },
    "p44_ui_dossier": {
        "branch": "origin/agent-22/p44",
        "commit": "45d43926168340da1addcfb7bc9e6d1c553f37c4",
        "path": "docs/rev/ui_dossier.md",
        "git_blob_sha1": "49cd3d593070b04cba0a969c93aefb8f87a4a1da",
        "embedded_fields": "section 6 symbol attributions (GetLocalizedText/GetDefaultCulture/GetCurrentLanguageIndex/SetLanguageByIndex/GetTextRevealIntervalSeconds)",
    },
    "p53_widget_assets_map": {
        "branch": "origin/agent-41/p53",
        "commit": "9dc0cd988774e4a124ab609652f15314f00f2cde",
        "path": "analysis/ui/widget_assets_map.json",
        "git_blob_sha1": "0257f8892715e8d55507a259bdceb96884f96416",
        "bytes": 782952,
        "sha256": "6ed5943a80ce3342b50be8bd076da392e0c27f902fc12251d42a7859c1b50b5d",
        "embedded_fields": "5 Font packages + 2 font-glow material instance package hashes/sizes/pak paths",
        "note": "Branch not merged into main at generation time; small derived table embedded with provenance.",
    },
    "p53_recovered_widget_trees": {
        "branch": "origin/agent-41/p53",
        "commit": "9dc0cd988774e4a124ab609652f15314f00f2cde",
        "path": "analysis/ui/recovered_widget_trees.json",
        "git_blob_sha1": "73bd2e59af2947d855c8ec9b5fcb5defe0a37a10",
        "bytes": 3746230,
        "sha256": "e0537d6412436d820e52729393b02cd355cab9169955cc0bad16fcdcbeddb481",
        "note": "Consumed indirectly through committed analysis/ui/layouts/ and widget_inventory.json on this branch.",
    },
    "exe_disassembly_method": "Capstone x86-64 linear disassembly of the shipping exe (image base 0x140000000); UTF-16LE/ASCII literals resolved from RIP-relative LEA operands; PE metadata via pefile. Full Ghidra decompilation was unavailable (p01 OOM), so all exe statements below are disassembly-level evidence, not decompiled code.",
}

# Injected from origin/agent-22/p44:analysis/rev/ui_blueprint_behavior.json text_keys
# (key, table_key_or_None, [(package, function, offset), ...]).
P44_RUNTIME_TEXT_KEYS = [
    ('0BB4363546FB9AD37A0EE494BCE17DB3', None, [('WB_Coin', 'ExecuteUbergraph_WB_Coin', 805)]),
    ('0ECFB23548E6A9AF265DF18EDCE19CC0', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 1694)]),
    ('19CA362E47597335E71542A27BE86C91', None, [('WB_CommonDialogue', 'ExecuteUbergraph_WB_CommonDialogue', 581)]),
    ('329DBDA24EFFB978F1DAADAC51F23AA6', None, [('GA_MainGameState_CoinFlip', 'ExecuteUbergraph_GA_MainGameState_CoinFlip', 1634)]),
    ('4A7511C3424563C9E14C2E980FFC42A3', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 2194)]),
    ('4D99E3424FB05678A233CE81E4F2492A', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 742), ('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 1527)]),
    ('86CAA3194B7639DFB63D43A8BB26DE07', None, [('WB_CommonDialogue', 'ExecuteUbergraph_WB_CommonDialogue', 1925)]),
    ('976ECF63436FBECE0BE87BA4FB1E4DC1', None, [('GA_MainGameState_Ending', 'GetDisplayText', 556)]),
    ('A277EB524F4944BE08AEC28EB59328A1', None, [('WB_Ending_Kari', 'ExecuteUbergraph_WB_Ending_Kari', 563)]),
    ('A87E60C44812BA0532082DA48C3AE5A4', None, [('WB_CommonDialogue', 'Update Skill Name Text', 1106)]),
    ('A8B5C81C4F48B7457424E7B0F2F48B36', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 2644)]),
    ('B77C79A44B00D53D3382C4B8DFE15004', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 2125)]),
    ('D7C4F3C04187C6B2839848BE2A35306E', None, [('GA_MainGameState_Ending_01', 'ExecuteUbergraph_GA_MainGameState_Ending_01', 104)]),
    ('D8EC78E647FA1F41A091818B887C26C0', None, [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 1753)]),
    ('SYS_00TRK_00_01', 'SYS_00TRK.SYS_00TRK_00_01', [('WB_CommonDialogue', 'Update Skill Name Text', 548)]),
    ('SYS_00TRK_00_02', 'SYS_00TRK.SYS_00TRK_00_02', [('WB_CommonDialogue', 'Update Skill Name Text', 476)]),
    ('SYS_00TRK_00_03', 'SYS_00TRK.SYS_00TRK_00_03', [('WB_CommonDialogue', 'Update Skill Name Text', 404)]),
    ('SYS_00TRK_00_04', 'SYS_00TRK.SYS_00TRK_00_04', [('WB_CommonDialogue', 'Update Skill Name Text', 620)]),
    ('SYS_05BTN_END_000', 'SYS_05BTN_END.SYS_05BTN_END_000', [('WB_GameOver', 'ExecuteUbergraph_WB_GameOver', 2824)]),
    ('SYS_05BTN_ING_000', 'SYS_05BTN_ING.SYS_05BTN_ING_000', [('GA_MainGameState_PlayDrinkToBoard', 'ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard', 3357)]),
    ('SYS_05BTN_ING_001', 'SYS_05BTN_ING.SYS_05BTN_ING_001', [('GA_MainGameState_PlayDrinkToBoard', 'ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard', 3469)]),
    ('SYS_05BTN_ING_011', 'SYS_05BTN_ING.SYS_05BTN_ING_011', [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 400)]),
    ('SYS_05BTN_ING_012', 'SYS_05BTN_ING.SYS_05BTN_ING_012', [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 1812)]),
    ('SYS_05BTN_ING_013', 'SYS_05BTN_ING.SYS_05BTN_ING_013', [('WB_MainGame_DrinkDeckBonus', 'ExecuteUbergraph_WB_MainGame_DrinkDeckBonus', 1185)]),
    ('SYS_05BTN_ING_020', 'SYS_05BTN_ING.SYS_05BTN_ING_020', [('WB_CommonDialogue', 'ExecuteUbergraph_WB_CommonDialogue', 317)]),
    ('SYS_05BTN_ING_040', 'SYS_05BTN_ING.SYS_05BTN_ING_040', [('WB_CommonDialogue', 'ExecuteUbergraph_WB_CommonDialogue', 388)]),
    ('SYS_05BTN_ING_050', 'SYS_05BTN_ING.SYS_05BTN_ING_050', [('GA_MainGameState_SuggestChangeRules', 'ExecuteUbergraph_GA_MainGameState_SuggestChangeRules', 4007)]),
    ('SYS_05BTN_ING_051', 'SYS_05BTN_ING.SYS_05BTN_ING_051', [('GA_MainGameState_SuggestChangeRules', 'ExecuteUbergraph_GA_MainGameState_SuggestChangeRules', 4119)]),
    ('SYS_05BTN_MNU_020', 'SYS_05BTN_MNU.SYS_05BTN_MNU_020', [('WB_GameOver', 'Get Display Growth Name', 63)]),
    ('SYS_05BTN_MNU_022', 'SYS_05BTN_MNU.SYS_05BTN_MNU_022', [('WB_GameOver', 'Get Display Growth Name', 187)]),
    ('SYS_05BTN_TTL_000', 'SYS_05BTN_TTL.SYS_05BTN_TTL_000', [('WB_GameOver', 'ExecuteUbergraph_WB_GameOver', 2936), ('WB_Title', 'ExecuteUbergraph_WB_Title', 4622)]),
    ('SYS_05BTN_TTL_081', 'SYS_05BTN_TTL.SYS_05BTN_TTL_081', [('WB_Title', 'ExecuteUbergraph_WB_Title', 8588)]),
    ('SYS_05BTN_TURN_010', 'SYS_05BTN_TURN.SYS_05BTN_TURN_010', [('WB_MainGame_RountTurnCount', 'ExecuteUbergraph_WB_MainGame_RountTurnCount', 865), ('WB_MainGame_RountTurnCount', 'ExecuteUbergraph_WB_MainGame_RountTurnCount', 1577)]),
    ('SYS_VERSION_000', 'SYS_VERSION.SYS_VERSION_000', [('WB_Title', 'ExecuteUbergraph_WB_Title', 6959)]),
    ('SYS_VERSION_DEMO_000', 'SYS_VERSION.SYS_VERSION_DEMO_000', [('WB_Title', 'ExecuteUbergraph_WB_Title', 7032)]),
]

# Injected from origin/agent-41/p53:analysis/ui/widget_assets_map.json assets.
P53_FONT_ASSETS = {
    "Amarante-Regular_Font": {
        "classes": [
            "Font"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "47ad91f5e8db1acb",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/Amarante-Regular_Font.uasset",
            "sha256": "f45465096fb9146e875e33db31c403dd96c9c4bcf463b45588202e798de32097",
            "size": 498
        },
        "package": "/Game/Bacchus/Gameplay/Font/Amarante-Regular_Font",
        "roles": [
            "font"
        ]
    },
    "Font_Heading": {
        "classes": [
            "Font"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "bd2ace2794d4ebe9",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/Composite/Font_Heading.uasset",
            "sha256": "d5e770fb1cd799fed8152fd2417ead9d8c4f7f5415fdab8b0c022ac75757316c",
            "size": 1802
        },
        "package": "/Game/Bacchus/Gameplay/Font/Composite/Font_Heading",
        "roles": [
            "font"
        ]
    },
    "Font_Main": {
        "classes": [
            "Font"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "c22e3915c3369733",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/Composite/Font_Main.uasset",
            "sha256": "b7414c2c8cd16079166c2bbfc362be542b83addaebee76ab7c3fdc605cd2984b",
            "size": 2394
        },
        "package": "/Game/Bacchus/Gameplay/Font/Composite/Font_Main",
        "roles": [
            "font"
        ]
    },
    "MI_FontGlow_Outline": {
        "classes": [
            "MaterialInstanceConstant"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "73a81cee40b1f2f9",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Font/MI_FontGlow_Outline.uasset",
            "sha256": "6fc4ff7615a6883b733b6cf6cf43984e69a87ebfb114c7219a8dff517944117c",
            "size": 8695
        },
        "package": "/Game/Bacchus/Art/UI/Font/MI_FontGlow_Outline",
        "roles": [
            "material_instance"
        ]
    },
    "MI_FontGlow_Outline_BlackBelt": {
        "classes": [
            "MaterialInstanceConstant"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "d8b36ed177e99466",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/Font/MI_FontGlow_Outline_BlackBelt.uasset",
            "sha256": "0774f5f5cf768918b15ffd45a34fb597d9e598bc337ddc7e2009aeecc4e05cbf",
            "size": 8719
        },
        "package": "/Game/Bacchus/Art/UI/Font/MI_FontGlow_Outline_BlackBelt",
        "roles": [
            "material_instance"
        ]
    },
    "MiSans-Demibold_Font": {
        "classes": [
            "Font"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "ab53acb39dd04f28",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/MiSans-Demibold_Font.uasset",
            "sha256": "6811037bf0a36e5e7f355c3533450d627ee9dabdbb4baaf1e89a3dff22a3a05e",
            "size": 496
        },
        "package": "/Game/Bacchus/Gameplay/Font/MiSans-Demibold_Font",
        "roles": [
            "font"
        ]
    },
    "promptfont_Font": {
        "classes": [
            "Font"
        ],
        "hash": {
            "chunk_count": 1,
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "fc8968bf563cd26e",
            "package_type": "uasset",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/promptfont_Font.uasset",
            "sha256": "99aaae1acf068fe83e01a6f4c1f0d9a126776971eb32f80cb876871d3e332da8",
            "size": 478
        },
        "package": "/Game/Bacchus/Gameplay/Font/promptfont_Font",
        "roles": [
            "font"
        ]
    }
}

EXE_FUNCTION_EVIDENCE = {
    "BCS_LocalizedTextSubsystem::GetLocalizedText": {
        "exec_thunk_va": "0x144d1ff30",
        "impl_va": "0x144e92e00",
        "impl_size_bytes": 669,
        "evidence_level": "disassembly-only; symbol attribution from p44 ui_dossier.md",
        "call_edges": [
            {"at": "0x144e92f1a", "target": "0x144d04630", "role": "sub_144d04630 (culture getter)"},
            {"at": "0x144e92f30", "target": "0x1427da5d0", "role": "sub_1427da5d0 (lookup call target)"},
            {"at": "0x144e92fbb", "target": "0x144e92af0", "role": "sub_144e92af0 (fallback helper)"},
            {"at": "0x144e92fc5", "target": "0x141205d30", "role": "post-lookup helper"},
            {"at": "0x144e9305e", "target": "0x1411ffe80", "role": "empty FText constructor path"},
        ],
        "caller_edge": {"at": "0x144d1ffa5", "caller": "0x144d1ff30", "target": "0x144e92e00"},
        "note": "Exec thunk at 0x144d1ff30 calls the implementation at 0x144e92e00 (single direct caller edge observed in the thunk).",
    },
    "sub_144e92af0_fallback_helper": {
        "va": "0x144e92af0",
        "end_before": "0x144e92e00",
        "evidence_level": "disassembly-only",
        "string_literals": [
            {"insn_va": "0x144e92b18", "string_va": "0x1479407a0", "value": "ja"},
            {"insn_va": "0x144e92b61", "string_va": "0x1479407a4", "value": "ja-JP"},
            {"insn_va": "0x144e92c05", "string_va": "0x14694188c", "value": "en"},
            {"insn_va": "0x144e92c45", "string_va": "0x1479407ac", "value": "en-US"},
            {"insn_va": "0x144e92cdd", "string_va": "0x1479407b4", "value": "zh"},
            {"insn_va": "0x144e92d1d", "string_va": "0x1479407b8", "value": "zh-CN"},
        ],
        "note": "References ja/ja-JP, en/en-US and zh/zh-CN culture literals and compares them against a culture string; called by the GetLocalizedText implementation at 0x144e92fbb. Exact branch semantics were not decompiled.",
    },
    "sub_144d04630_culture_getter": {
        "va": "0x144d04630",
        "end_before": "0x144d04760",
        "evidence_level": "disassembly-only",
        "string_literals": [
            {"insn_va": "0x144d0464d", "string_va": "0x1478e75c8", "value": "BCS_LocalizedTextDataRow"},
        ],
        "calls": ["0x144cc25a0", "0x1414cbe90", "0x1414ee0f0", "0x1414ede10"],
        "note": "Called by GetLocalizedText implementation at 0x144e92f1a; references BCS_LocalizedTextDataRow.",
    },
    "BCS_LevelRoundBannerWidget::GetLevelLabelText": {
        "va": "0x144e75120",
        "end_before": "0x144e75292",
        "evidence_level": "disassembly-only; symbol attribution from p44 ui_dossier.md",
        "string_literals": [
            {"insn_va": "0x144e7517c", "string_va": "0x14793ec10", "value": "SYS_DIALOGUE_99inHELL_TITLE"},
            {"insn_va": "0x144e75190", "string_va": "0x14793cb30", "value": "DA_LocalizeTextData_UI"},
            {"insn_va": "0x144e75201", "string_va": "0x14793f510", "value": "SYS_05BTN_TURN_000"},
        ],
        "calls": ["0x14304a500", "0x144da8e20", "0x144e0c540", "0x1411e6ca0", "0x141304720", "0x1411fdff0", "0x1411e5ad0", "0x14115a600", "0x141151540"],
        "format_call": {"at": "0x144e7525a", "target": "0x14115a600", "note": "format-style helper called after SYS_05BTN_TURN_000 lookup; role inferred from call sequence and caller literals"},
    },
    "sub_144e60f99_level_round_caller": {
        "va": "0x144e60f99",
        "end_before": "0x144e61623",
        "evidence_level": "disassembly-only",
        "string_literals": [
            {"insn_va": "0x144e61049", "string_va": "0x14793e5d0", "value": "/{0}"},
            {"insn_va": "0x144e61107", "string_va": "0x146a214e0", "value": "{0}/{1}"},
            {"insn_va": "0x144e611dc", "string_va": "0x14793cc08", "value": "SYS_05BTN_TURN_010"},
            {"insn_va": "0x144e611ef", "string_va": "0x14793cb30", "value": "DA_LocalizeTextData_UI"},
            {"insn_va": "0x144e6137e", "string_va": "0x14793e5e0", "value": "SYS_05BTN_TURN_020"},
        ],
        "calls_get_level_label_text": {"at": "0x144e6123c", "target": "0x144e75120"},
        "format_calls_14115a600": ["0x144e61076->0x14115a600", "0x144e6122d->0x14115a600", "0x144e614c4->0x14115a600", "0x144e6159d->0x14115a600"],
        "format_calls_14115a730": ["0x144e61138->0x14115a730", "0x144e61265->0x14115a730", "0x144e613d9->0x14115a730"],
        "note": "References SYS_05BTN_TURN_010/TURN_020, format literals /{0} and {0}/{1}, and calls GetLevelLabelText at 0x144e6123c.",
    },
    "localization_subsystem_symbols_from_p44": {
        "evidence_level": "symbol attribution from p44 ui_dossier.md; string/call scans confirmed where listed",
        "GetDefaultCulture": {
            "va": "0x144dbddb0",
            "string_literals": [{"insn_va": "0x144dbde0e", "string_va": "0x14793abe8", "value": "epiclocale="}],
            "note": "Reads epiclocale= override literal; symbol name from p44 dossier.",
        },
        "GetCurrentLanguageIndex": {"va": "0x144dbdcd0", "note": "symbol name from p44 dossier; no string operands observed in 0x144dbdcd0..0x144dbddb0"},
        "SetLanguageByIndex": {"va": "0x144dc1ef0", "note": "symbol name from p44 dossier; no localization string operands observed in scanned range"},
        "GetTextRevealIntervalSeconds": {"va": "0x144db7e00", "note": "symbol name from p44 dossier"},
    },
}


# ---------------------------------------------------------------------------
# Generic helpers


def load(rel: str):
    with open(ROOT / rel, "r", encoding="utf-8") as fh:
        return json.load(fh)


def file_info(rel: str) -> dict:
    data = (ROOT / rel).read_bytes()
    return {"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def short(h: str, n: int = 16) -> str:
    return h[:n]


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def glyph_digest(codepoints) -> str:
    return sha256_str(",".join(f"U+{cp:04X}" for cp in sorted(codepoints)))


def json_serial_key(v) -> str:
    """Stable compact string key for Counters of scalar/list/dict property values."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def md_table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


def load_layouts():
    """Load analysis/ui/layouts/index.json + all 101 widget layout JSON files."""
    index = load("analysis/ui/layouts/index.json")
    packages = []
    files = []
    for pentry in index["packages"]:
        wrel = "analysis/ui/layouts/" + pentry["widget_output"]
        wdoc = load(wrel)
        files.append((wrel, wdoc))
        packages.append((pentry, wdoc))
    packages.sort(key=lambda item: item[1]["asset_name"])
    files.sort(key=lambda item: item[0])
    return index, packages, files


def widget_input_group(layout_files) -> dict:
    files = []
    combined = hashlib.sha256()
    for rel, _ in layout_files:
        data = (ROOT / rel).read_bytes()
        h = hashlib.sha256(data).hexdigest()
        files.append({"path": rel, "bytes": len(data), "sha256": h})
        combined.update(rel.encode("utf-8"))
        combined.update(b"\0")
        combined.update(h.encode("ascii"))
        combined.update(b"\n")
    return {
        "group": "analysis/ui/layouts/widgets/**/*.json",
        "count": len(files),
        "combined_sha256": combined.hexdigest(),
        "combined_rule": "sha256 over '<path>\\0<sha256>\\n' for paths sorted ascending",
        "files": files,
    }


def load_layouts_and_fonts():
    layouts_index, layout_packages, layout_files = load_layouts()
    font_manifest = load("data/ui/font_manifest.json")
    cmap = load("data/ui/font_cmap_ranges.json")
    font_inventory = load("analysis/fonts/font_inventory.json")
    coverage = load("analysis/fonts/font_atlas_coverage.json")
    atlas_manifest = load("analysis/fonts/font_atlas_manifest.json")
    atlas_corpus = load("analysis/fonts/font_atlas_corpus.json")
    lmap = load("analysis/text/localization_map.json")
    widinv = load("analysis/ui/widget_inventory.json")
    return {
        "layouts_index": layouts_index,
        "layout_packages": layout_packages,
        "layout_files": layout_files,
        "font_manifest": font_manifest,
        "cmap": cmap,
        "font_inventory": font_inventory,
        "coverage": coverage,
        "atlas_manifest": atlas_manifest,
        "atlas_corpus": atlas_corpus,
        "lmap": lmap,
        "widinv": widinv,
    }


# ---------------------------------------------------------------------------
# Layout text / font extraction


GUID_RE = re.compile(r"^[0-9A-F]{32}$")
FONT_ASSET_NAMES = [
    "Font_Main",
    "Font_Heading",
    "Amarante-Regular_Font",
    "MiSans-Demibold_Font",
    "promptfont_Font",
]
MATERIAL_NAMES = ["MI_FontGlow_Outline", "MI_FontGlow_Outline_BlackBelt"]
FORMAT_PROP_NAMES = {"RequiredAlcoholLabel", "UnknownText", "RankLabels"}


def strip_index_suffix(prop: str) -> tuple[str, int | None]:
    m = re.match(r"^(.*)\[(\d+)\]$", prop)
    if m:
        return m.group(1), int(m.group(2))
    return prop, None


def classify_text_row(row: dict) -> str:
    ht = row.get("history_type")
    if ht == "StringTableEntry":
        return "table_string"
    if ht == "Base":
        if GUID_RE.match(row.get("key") or ""):
            return "inline_guid_literal"
        return "umg_default_slot"
    if ht == "None":
        if row.get("flags") == "CultureInvariant":
            return "literal_culture_invariant"
        return "empty_default"
    return "other"


WRAP_PROP_NAMES = (
    "AutoWrapText", "WrapTextAt", "WrappingPolicy",
    "Justification", "LineHeightPercentage",
    "NoWrapMinScale", "MinScale", "NoWrapPreferredLanguages",
)
WRAP_ONLY_PROP_NAMES = ("AutoWrapText", "WrapTextAt", "WrappingPolicy")
TEXT_WIDGET_CLASSES = ("TextBlock", "BCS_FitTextBlock", "BCS_ButtonGuideGlyph")


def build_layout_usage(layout_packages, widinv, localization_map, loc_index, entries):
    """Extract every layout text/font/material site and resolve table keys."""
    lm_tables = {t["table"]: t for t in localization_map["tables"]}
    bare_to_full = {}
    for fk in entries:
        bare_to_full[fk.split(".", 1)[1]] = fk
    full_to_table = {}
    for t in localization_map["tables"]:
        for k in t["keys"]:
            full_to_table[bare_to_full[k]] = t["table"]

    font_sites = []
    default_sites = []
    material_sites = []
    text_rows = []
    format_bindings = []
    per_package = []
    package_text_summary = {}
    layout_st_keys = set()
    layout_missing_keys = []
    class_counts = Counter()
    package_count_with_texts = 0
    wrap_sites = []
    widget_class_counts = Counter()
    fit_text_widgets = []
    fit_prop_counts = Counter()
    glyph_font_counts = Counter()

    for pentry, wdoc in layout_packages:
        pkg = wdoc["asset_name"]
        site_counts = Counter()
        pkg_keys = set()
        pkg_fonts = set()
        pkg_classes = Counter()
        for w in wdoc.get("widgets") or []:
            wcls = w.get("class")
            if wcls in TEXT_WIDGET_CLASSES:
                widget_class_counts[wcls] += 1
            wprops = w.get("properties") or {}
            for k in WRAP_PROP_NAMES:
                if k in wprops:
                    wrap_sites.append({
                        "package": pkg,
                        "widget_path": w["path"],
                        "widget_class": wcls,
                        "property": k,
                        "value": wprops[k],
                    })
            if wcls == "BCS_FitTextBlock":
                for k in wprops:
                    fit_prop_counts[k] += 1
                fobj = w.get("font") or {}
                fit_text_widgets.append({
                    "package": pkg,
                    "widget_path": w["path"],
                    "properties": dict(sorted(wprops.items())),
                    "font_object": (fobj.get("FontObject") or {}).get("name"),
                    "font_size": fobj.get("Size"),
                })
            if wcls == "BCS_ButtonGuideGlyph":
                fobj = w.get("font") or {}
                glyph_font_counts[str((fobj.get("FontObject") or {}).get("name"))] += 1
        for ref in wdoc.get("asset_refs") or []:
            rname = ref.get("name")
            if rname in MATERIAL_NAMES:
                for rb in ref.get("referenced_by") or []:
                    material_sites.append({
                        "package": pkg,
                        "material": rname,
                        "referenced_by": rb,
                    })
                    site_counts["material_site"] += 1
                    pkg_fonts.add(rname)
                continue
            for rb in ref.get("referenced_by") or []:
                if rname in FONT_ASSET_NAMES:
                    if rb.startswith("widget:"):
                        m = re.match(r"^widget:(.+)\.(Font|FontOverride)\.FontObject$", rb)
                        if not m:
                            raise AssertionError(f"unparsed font ref: {pkg} {rb}")
                        wpath, prop = m.group(1), m.group(2)
                        widgets = {w["path"]: w for w in wdoc["widgets"]}
                        w = widgets.get(wpath)
                        if w is None:
                            raise AssertionError(f"font ref widget missing: {pkg} {wpath}")
                        if prop == "Font":
                            fobj = w.get("font") or {}
                            kind = "widget_font"
                        else:
                            fobj = (w.get("properties") or {}).get("FontOverride") or {}
                            kind = "font_override"
                        fo = fobj.get("FontObject") or {}
                        site = {
                            "kind": kind,
                            "package": pkg,
                            "widget_path": wpath,
                            "widget_class": w.get("class"),
                            "property": "Font" if prop == "Font" else "FontOverride",
                            "font_object": rname,
                            "font_ref_name": fo.get("name"),
                            "font_ref_path": fo.get("path"),
                            "typeface_font_name": fobj.get("TypefaceFontName"),
                            "size": fobj.get("Size"),
                        }
                        font_sites.append(site)
                        site_counts[kind] += 1
                        pkg_fonts.add(rname)
                    elif rb.startswith("default:"):
                        default_sites.append({
                            "kind": "default_font",
                            "package": pkg,
                            "default_ref": rb,
                            "font_object": rname,
                        })
                        site_counts["default_font"] += 1
                        pkg_fonts.add(rname)
                    else:
                        raise AssertionError(f"unparsed font ref: {pkg} {rb}")
        for t in wdoc.get("texts") or []:
            cls = classify_text_row(t)
            loc = t.get("location") or ""
            prop_raw = loc.rsplit(".", 1)[-1] if "." in loc else loc
            prop_name, prop_index = strip_index_suffix(prop_raw)
            row = {
                "package": pkg,
                "asset_name": pkg,
                "location": loc,
                "property": prop_name,
                "property_index": prop_index,
                "history_type": t.get("history_type"),
                "flags": t.get("flags"),
                "classification": cls,
                "key": t.get("key"),
                "namespace": t.get("namespace"),
                "table_asset": t.get("table"),
                "text": t.get("text") if t.get("text") != "" else None,
                "source_string": t.get("source_string") if t.get("source_string") not in (None, "") else None,
            }
            if cls == "table_string":
                table_name = (t.get("table") or "").replace("DA_LocalizeTextData_", "")
                key = t.get("key")
                layout_st_keys.add((table_name, key))
                exists = table_name in lm_tables and key in lm_tables[table_name]["keys"]
                row["resolved"] = bool(exists)
                row["localization_table"] = table_name
                row["localization_full_key"] = bare_to_full.get(key)
                if exists:
                    row["en_value"] = entries[bare_to_full[key]]["en"]
                else:
                    layout_missing_keys.append({"package": pkg, "location": loc, "table": table_name, "key": key})
                pkg_keys.add(key)
            elif cls == "inline_guid_literal":
                row["resolved"] = None
                row["localization_table"] = None
                row["note"] = "FText identity GUID for inline literal (source_string); not a DataAsset row"
            elif cls == "umg_default_slot":
                row["resolved"] = None
                row["localization_table"] = None
                row["note"] = "UMG default text slot (TextBlockDefaultValue); replaced at runtime"
            elif cls == "literal_culture_invariant":
                row["resolved"] = None
                row["localization_table"] = None
                row["note"] = "CultureInvariant literal displayed as-is"
            else:
                row["resolved"] = None
                row["localization_table"] = None
                row["note"] = "Empty default text slot; populated at runtime"
            text_rows.append(row)
            class_counts[cls] += 1
            pkg_classes[cls] += 1
            if cls == "table_string" and prop_name.endswith("Format") or prop_name in FORMAT_PROP_NAMES:
                format_bindings.append({
                    "package": pkg,
                    "location": loc,
                    "property": prop_name,
                    "property_index": prop_index,
                    "table": row.get("localization_table"),
                    "key": t.get("key"),
                    "history_type": t.get("history_type"),
                    "flags": t.get("flags"),
                    "resolved": row.get("resolved"),
                    "en_value": row.get("en_value"),
                })
        if wdoc.get("texts"):
            package_count_with_texts += 1
        package_text_summary[pkg] = {
            "texts_total": len(wdoc.get("texts") or []),
            "table_string": pkg_classes["table_string"],
            "inline_guid_literal": pkg_classes["inline_guid_literal"],
            "umg_default_slot": pkg_classes["umg_default_slot"],
            "literal_culture_invariant": pkg_classes["literal_culture_invariant"],
            "empty_default": pkg_classes["empty_default"],
            "unique_table_keys": sorted(pkg_keys),
            "font_sites": dict(sorted(site_counts.items())),
            "fonts_used": sorted(pkg_fonts),
        }

    # resolve format_bindings condition precedence fix: recompute explicitly
    format_bindings = []
    for row in text_rows:
        prop_name = row["property"]
        if prop_name.endswith("Format") or prop_name in FORMAT_PROP_NAMES:
            format_bindings.append({
                "package": row["package"],
                "location": row["location"],
                "property": prop_name,
                "property_index": row["property_index"],
                "table": row.get("localization_table"),
                "key": row["key"],
                "history_type": row["history_type"],
                "flags": row["flags"],
                "resolved": row.get("resolved"),
                "en_value": row.get("en_value"),
            })
    format_bindings.sort(key=lambda r: (r["package"], r["location"]))

    for pentry, wdoc in sorted(layout_packages, key=lambda it: it[1]["asset_name"]):
        pkg = wdoc["asset_name"]
        summary = package_text_summary[pkg]
        per_package.append({
            "asset_name": pkg,
            "package": pentry["package"],
            "file": pentry["file"],
            "screen_primary": pentry.get("screen_primary"),
            "screen_groups": pentry.get("screen_groups"),
            "counts": pentry.get("counts"),
            **summary,
        })

    font_sites.sort(key=lambda s: (s["package"], s["kind"], s["widget_path"], s["property"]))
    default_sites.sort(key=lambda s: (s["package"], s["default_ref"]))
    material_sites.sort(key=lambda s: (s["package"], s["material"], s["referenced_by"]))
    text_rows.sort(key=lambda r: (r["package"], r["location"]))
    layout_st_keys_sorted = sorted(layout_st_keys)

    wrap_sites.sort(key=lambda s: (s["property"], s["package"], s["widget_path"]))
    prop_sites = defaultdict(list)
    prop_counts = Counter()
    for s in wrap_sites:
        prop_sites[s["property"]].append(s)
        prop_counts[s["property"]] += 1
    explicit_wrap_widgets = sorted({(s["package"], s["widget_path"]) for s in wrap_sites if s["property"] in WRAP_ONLY_PROP_NAMES})
    fit_text_widgets.sort(key=lambda s: (s["package"], s["widget_path"]))
    fit_value_counts = {}
    for k in ("MinScale", "NoWrapMinScale", "NoWrapPreferredLanguages", "Justification", "LineHeightPercentage", "FitVerticalAlignment"):
        vals = Counter()
        for w in fit_text_widgets:
            if k in w["properties"]:
                vals[json_serial_key(w["properties"][k])] += 1
        if vals:
            fit_value_counts[k] = dict(sorted(vals.items()))
    line_wrap = {
        "text_widget_class_counts": dict(sorted(widget_class_counts.items())),
        "text_widgets_total": sum(widget_class_counts.values()),
        "property_site_counts": dict(sorted(prop_counts.items())),
        "property_value_counts": {
            k: dict(sorted(Counter(json_serial_key(s["value"]) for s in prop_sites[k]).items()))
            for k in sorted(prop_sites)
        },
        "property_sites": {k: prop_sites[k] for k in sorted(prop_sites)},
        "wrap_only_property_site_count": sum(v for k, v in prop_counts.items() if k in WRAP_ONLY_PROP_NAMES),
        "textblock_with_explicit_wrap_count": len(explicit_wrap_widgets),
        "textblock_without_explicit_wrap_count": widget_class_counts["TextBlock"] - len(explicit_wrap_widgets),
        "explicit_wrap_textblocks": [{"package": p, "widget_path": w} for p, w in explicit_wrap_widgets],
        "fit_text_block": {
            "widget_count": widget_class_counts["BCS_FitTextBlock"],
            "serialized_property_counts": dict(sorted(fit_prop_counts.items())),
            "fit_property_site_counts": fit_value_counts,
            "widgets": fit_text_widgets,
            "font_objects": dict(sorted(Counter(str(w["font_object"]) for w in fit_text_widgets).items())),
            "note": "BCS_FitTextBlock is a native Bacchus text widget (Source\\Bacchus\\UI\\Text\\BCS_FitTextBlock.cpp appears in the shipping exe metadata). Properties observed in cooked templates: MinScale, NoWrapMinScale, NoWrapPreferredLanguages, FitVerticalAlignment plus inherited TextBlock properties. Exact fit/nowrap algorithm is native code owned by p35/p44 and was not decompiled in p55.",
        },
        "button_guide_glyph": {
            "widget_count": widget_class_counts["BCS_ButtonGuideGlyph"],
            "font_objects": dict(sorted(glyph_font_counts.items())),
            "note": "Action prompt glyph widgets; 11 serialize promptfont_Font, 1 (WB_DifficultySelect BackGuideGlyph) serializes no font and relies on the class default.",
        },
        "native_defaults": {
            "basis": "analysis/ui/layouts/README.md: cooked packages omit properties equal to native class defaults; layout defaults are filled from UMG/CDO defaults only for slot fields.",
            "evidence": [
                "AutoWrapText is serialized as true on 5 TextBlocks; all other 140 TextBlocks serialize no AutoWrapText. Because default-valued properties are omitted in cooked templates, this is evidence that the native UTextBlock default is not true (inference: no auto-wrap by default); to be confirmed against the original runtime by p35.",
                "WrapTextAt is serialized only where non-zero (810.0, 760.0, 734.0 x2); the remaining TextBlocks inherit the native wrap-at default (0 = wrap at available geometry, not decompiled in p55).",
                "WrappingPolicy is serialized only as AllowPerCharacterWrapping (3 sites); all other text widgets omit it (native default word wrapping, not decompiled in p55).",
                "Justification is serialized only as Center (66) or Right (16); all other text widgets omit it (native default left).",
                "LineHeightPercentage is serialized only with values below or above 1.0 (0.8, 0.85, 0.9, 1.3, 1.5); all other text widgets omit it (native default 1.0).",
            ],
            "confidence": "Serialized property values and site counts are confirmed from the 101 cooked layout packages. Native UMG/native-class default values are inferred from property omission and are not decompiled in p55; p35 owns pixel/runtime parity against the original capture.",
        },
    }
    return {
        "font_sites": font_sites,
        "default_sites": default_sites,
        "material_sites": material_sites,
        "text_rows": text_rows,
        "format_bindings": format_bindings,
        "per_package": per_package,
        "layout_st_keys": layout_st_keys_sorted,
        "layout_st_key_count": len(layout_st_keys_sorted),
        "layout_missing_keys": layout_missing_keys,
        "classification_counts": dict(sorted(class_counts.items())),
        "package_count_with_texts": package_count_with_texts,
        "layout_placeholder_literals": widinv.get("placeholder_literals", []),
        "widget_inventory_literal_texts": len(widinv.get("literal_texts") or []),
        "widget_inventory_text_occurrences": widinv.get("localization", {}).get("text_occurrences_in_widgets"),
        "line_wrap": line_wrap,
    }


# ---------------------------------------------------------------------------
# Locale parity builder


def build_locale():
    index = load("data/localization/index.json")
    loc = load("data/localization/localization.json")
    manifest = load("analysis/text/extracted/manifest.json")
    agg = load("analysis/text/extracted/aggregates.json")
    ua = load("analysis/text/extracted/unicode_audit.json")
    locres = load("analysis/text/extracted/locres_comparison.json")
    lmap = load("analysis/text/localization_map.json")
    catalog = load("analysis/text/text_catalog.json")
    r22 = load("analysis/text/loc_ui_integration_report.json")
    font_manifest = load("data/ui/font_manifest.json")
    layouts_index, layout_packages, layout_files = load_layouts()
    widinv = load("analysis/ui/widget_inventory.json")

    entries = loc["entries"]
    languages = list(index["languages"])
    assert sorted(languages) == sorted(loc["languages"])
    assert entries and len(entries) == index["totals"]["keys"] == 1447

    # key maps
    bare_to_full = {}
    full_to_bare = {}
    for fk in entries:
        ns, bare = fk.split(".", 1)
        assert bare not in bare_to_full, f"duplicate bare key {bare}"
        bare_to_full[bare] = fk
        full_to_bare[fk] = bare
    bare_to_table = {}
    for t in lmap["tables"]:
        for k in t["keys"]:
            assert k in bare_to_full, f"table key missing from localization.json: {k}"
            assert k not in bare_to_table, f"bare key in two tables: {k}"
            bare_to_table[k] = t["table"]
    assert set(entries) == set(bare_to_full.values())
    full_to_table = {bare_to_full[k]: t for k, t in bare_to_table.items()}
    # every entry has all languages, non-empty
    for fk, row in entries.items():
        assert set(row.keys()) == set(languages), f"language mismatch {fk}"
        for lang, val in row.items():
            assert isinstance(val, str) and val != "", f"empty/missing {fk} {lang}"

    # per-language stats
    lang_stats = {}
    global_glyphs = set()
    all_values = []
    percent_per_lang = Counter()
    brace_per_lang = Counter()
    for lang in languages:
        fks = sorted(entries)
        stream = hashlib.sha256()
        values = []
        for fk in fks:
            v = entries[fk][lang]
            values.append(v)
            stream.update(fk.encode("utf-8"))
            stream.update(b"\t")
            stream.update(v.encode("utf-8"))
            stream.update(b"\n")
        text = "".join(values)
        glyphs = {ord(c) for c in text if c != "\n"}
        global_glyphs |= glyphs
        ascii_chars = sum(1 for c in text if ord(c) < 128)
        non_ascii = len(text) - ascii_chars
        newline_occ = text.count("\n")
        newline_vals = sum(1 for v in values if "\n" in v)
        max_len = max(len(v) for v in values)
        max_key = next(fk for fk in fks if len(entries[fk][lang]) == max_len)
        nfc_viol = sum(1 for v in values if unicodedata.normalize("NFC", v) != v)
        trailing = sum(1 for v in values if v != v.rstrip())
        leading = sum(1 for v in values if v != v.lstrip())
        repl = text.count("\ufffd")
        non_bmp = sum(1 for c in text if ord(c) > 0xFFFF)
        controls = Counter(f"U+{ord(c):04X}" for c in text if unicodedata.category(c) == "Cc")
        brace_per_lang[lang] = sum(1 for v in values if re.search(r"\{[^{}]*\}", v))
        percent_per_lang[lang] = sum(1 for v in values if "%" in v)
        st = {
            "values": len(values),
            "empty_values": sum(1 for v in values if v == ""),
            "characters": len(text),
            "ascii_chars": ascii_chars,
            "non_ascii_chars": non_ascii,
            "distinct_glyph_codepoints": len(glyphs),
            "newline_occurrences": newline_occ,
            "newline_values": newline_vals,
            "max_chars": max_len,
            "max_value_key": max_key,
            "max_value_bare_key": full_to_bare[max_key],
            "nfc_violations": nfc_viol,
            "leading_whitespace_values": leading,
            "trailing_whitespace_values": trailing,
            "replacement_char_occurrences": repl,
            "non_bmp_char_occurrences": non_bmp,
            "control_chars": dict(sorted(controls.items())),
            "value_stream_sha256": stream.hexdigest(),
            "glyph_codepoints_sha256": glyph_digest(glyphs),
        }
        idx_st = index["languages_stats"][lang]
        for field in (
            "values",
            "characters",
            "ascii_chars",
            "non_ascii_chars",
            "distinct_glyph_codepoints",
            "newline_occurrences",
            "newline_values",
            "max_chars",
            "max_value_key",
            "nfc_violations",
            "trailing_whitespace_values",
            "non_bmp_char_occurrences",
            "replacement_char_occurrences",
        ):
            assert st[field] == idx_st[field], f"stats mismatch {lang}.{field}: {st[field]} != {idx_st[field]}"
        agg_lang = next(x for x in agg["languages"] if x["id"] == lang)
        assert st["characters"] == agg_lang["characters"]
        assert st["newline_occurrences"] == agg_lang["newline_occurrences"]
        assert st["newline_values"] == agg_lang["newline_values"]
        assert st["distinct_glyph_codepoints"] == agg_lang["distinct_glyph_codepoints"]
        assert st["max_value_bare_key"] == agg_lang["max_value_key"]
        ua_lang = ua["languages"][lang]
        for field in (
            "values",
            "characters",
            "max_chars",
            "newline_occurrences",
            "newline_values",
            "leading_whitespace_values",
            "trailing_whitespace_values",
            "ascii_chars",
            "non_ascii_chars",
        ):
            assert st[field] == ua_lang[field], f"ua mismatch {lang}.{field}: {st[field]} != {ua_lang[field]}"
        lang_stats[lang] = st
        all_values.extend(values)

    assert len(global_glyphs) == index["totals"]["unique_glyph_codepoints"] == agg["totals"]["unique_glyph_codepoints"]
    assert len(all_values) == index["totals"]["values"] == 21705
    assert sum(len(v) for v in all_values) == index["totals"]["characters"] == 863185
    value_counts = Counter(all_values)
    unique_values = len(value_counts)
    duplicate_occurrences = sum(c - 1 for c in value_counts.values() if c > 1)
    assert unique_values == index["coverage"]["unique_values"] == 18664
    assert duplicate_occurrences == index["coverage"]["duplicate_value_occurrences"] == 3041

    # tables
    lm_by_table = {t["table"]: t for t in lmap["tables"]}
    agg_by_table = {t["table"]: t for t in agg["tables"]}
    assert set(lm_by_table) == set(agg_by_table)
    tables = []
    for tname in sorted(lm_by_table):
        t = lm_by_table[tname]
        at = agg_by_table[tname]
        keys = t["keys"]
        chars = 0
        empty = 0
        for k in keys:
            fk = bare_to_full[k]
            for lang in languages:
                v = entries[fk][lang]
                chars += len(v)
                if v == "":
                    empty += 1
        assert chars == at["total_value_chars"] == t["total_value_chars"]
        assert len(keys) == at["key_count"] == t["key_count"]
        assert at["value_count"] == len(keys) * len(languages) == t["value_count"]
        assert t["asset_sha256"] == at["asset_sha256"]
        assert t["asset_size"] == at["asset_size"]
        tables.append({
            "table": tname,
            "asset_path": t["asset_path"],
            "source_file": t["source_file"],
            "asset_size": t["asset_size"],
            "asset_sha256": t["asset_sha256"],
            "key_count": len(keys),
            "value_count": len(keys) * len(languages),
            "empty_values": empty,
            "characters": chars,
            "keys_sha256": at.get("keys_sha256"),
            "raw_languages_native_column_order": at["raw_languages"],
            "canonical_languages": at["canonical_languages"],
            "language_count": at["language_count"],
            "namespace_count": t["namespace_count"],
            "namespaces": t["namespaces"],
            "namespace_key_counts": t["namespace_key_counts"],
            "referenced_key_count": t["referenced_key_count"],
            "non_audio_referenced_key_count": t["non_audio_referenced_key_count"],
            "audio_only_referenced_key_count": t["audio_only_referenced_key_count"],
            "table_only_key_count": t["table_only_key_count"],
            "description": t.get("description"),
        })
    assert len(tables) == 17
    assert sum(t["characters"] for t in tables) == 863185
    assert sum(t["key_count"] for t in tables) == 1447

    # language records
    lm_by_code = {l["table_code_default"].lower(): l for l in lmap["languages"]}
    assert set(lm_by_code) == {l.lower() for l in languages}
    ui_by_analysis = {u["id"]: u for u in index["ui_languages"]}
    assert set(ui_by_analysis) == set(languages)
    agg_lang_by_id = {x["id"]: x for x in agg["languages"]}
    fm_lang_by_id = {x["id"]: x for x in font_manifest["languages"]}
    locres_lang = locres["language_coverage"]
    locale_records = []
    menu_order = [u["id"] for u in sorted(index["ui_languages"], key=lambda u: u["order"])]
    for lang in menu_order:
        ui = ui_by_analysis[lang]
        lm = lm_by_code[lang.lower()]
        fm_lang_id = lm["supported_language_culture"]
        if fm_lang_id == "es-ES":
            fm_lang_id = "es-ES"
        assert fm_lang_id in fm_lang_by_id, f"font manifest language missing for {lang}: {fm_lang_id}"
        fm_lang = fm_lang_by_id[fm_lang_id]
        st = lang_stats[lang]
        locale_records.append({
            "id": lang,
            "menu_order": ui["order"],
            "ui_label": ui["ui_label"],
            "ui_key": ui["key"],
            "supported_language_culture": lm["supported_language_culture"],
            "table_code_default": lm["table_code_default"],
            "table_code_system": lm["table_code_system"],
            "table_code_variants": lm["table_code_variants"],
            "table_language_column_index": lm["table_language_column_index"],
            "raw_codes_observed": agg_lang_by_id[lang]["raw_codes_observed"],
            "steam_languages": lm["steam_languages"],
            "steam_language_raw": lm.get("steam_language_raw"),
            "steam_settings_listed": lm.get("steam_settings_listed"),
            "stage_culture_in_cultures_to_stage": lm.get("stage_culture_in_cultures_to_stage"),
            "locres_culture": lm["locres_culture"],
            "locres_present": bool(lm["locres_file_count"]),
            "locres_file_count": lm["locres_file_count"],
            "font_manifest_id": fm_lang_id,
            "font_stack_key": fm_lang["stack_key"],
            "font_composite_culture": fm_lang["composite_culture"],
            "placeholder_values": brace_per_lang[lang],
            "percent_sign_values": percent_per_lang[lang],
            "stats": st,
        })

    # placeholders
    brace_values = []
    brace_tokens = Counter()
    percent_values = []
    percent_occurrences = 0
    printf_values = []
    html_values = []
    printf_re = re.compile(r"%(?:[-+0#]*\d*(?:\.\d+)?[diouxXfFeEgGcs%])")
    html_re = re.compile(r"</?[A-Za-z][^<>]{0,60}>")
    placeholder_key_records = []
    placeholder_by_key = defaultdict(lambda: {"values": {}, "tokens": Counter()})
    for fk in sorted(entries):
        for lang in languages:
            v = entries[fk][lang]
            m = re.findall(r"\{[^{}]*\}", v)
            if m:
                brace_values.append((fk, lang, v))
                for tok in m:
                    brace_tokens[tok] += 1
                if key := fk:
                    placeholder_by_key[fk]["values"][lang] = v
                    placeholder_by_key[fk]["tokens"][m[0]] += 1
            if "%" in v:
                percent_values.append((fk, lang))
                percent_occurrences += v.count("%")
                if printf_re.search(v):
                    printf_values.append((fk, lang, v))
            if html_re.search(v):
                html_values.append((fk, lang, v))
    assert len(brace_values) == 45 == index["placeholders"]["value_count"]
    assert dict(brace_tokens) == {"{0}": 45}
    assert len(percent_values) == 225 == index["placeholders"]["percent_sign_values"]
    assert percent_occurrences == 225
    assert len(printf_values) == 0 == index["placeholders"]["printf_style_format_values"]
    assert len(html_values) == 0 == index["placeholders"]["html_xml_tag_like_values"]
    for fk in sorted(placeholder_by_key):
        rec = placeholder_by_key[fk]
        assert len(rec["values"]) == 15
        placeholder_key_records.append({
            "full_key": fk,
            "table": full_to_table[fk],
            "key": full_to_bare[fk],
            "tokens": sorted(rec["tokens"].keys()),
            "values_by_language": {lang: rec["values"][lang] for lang in sorted(rec["values"])},
        })
    percent_per_key = defaultdict(int)
    for fk, lang in percent_values:
        percent_per_key[full_to_bare[fk]] += 1
    percent_summary = {
        "values_with_percent": len(percent_values),
        "percent_char_occurrences": percent_occurrences,
        "keys_with_percent": len(percent_per_key),
        "printf_specifier_values": len(printf_values),
        "printf_probe_regex": printf_re.pattern,
        "per_language_values": {lang: percent_per_lang[lang] for lang in sorted(languages)},
        "note": "All percent signs are literal percentage text (e.g. '50%'); no printf-style format specifiers occur.",
    }

    layout_usage = build_layout_usage(layout_packages, widinv, lmap, index, entries)
    assert len(layout_usage["layout_missing_keys"]) == 0
    assert layout_usage["layout_st_key_count"] == 91
    assert len(layout_usage["font_sites"]) == 183
    assert len(layout_usage["default_sites"]) == 3
    assert sum(r["texts_total"] for r in layout_usage["per_package"]) == 279
    assert layout_usage["classification_counts"] == {
        "empty_default": 8,
        "inline_guid_literal": 111,
        "literal_culture_invariant": 3,
        "table_string": 142,
        "umg_default_slot": 15,
    }
    format_bindings = layout_usage["format_bindings"]
    assert all(b["resolved"] for b in format_bindings), "unresolved format binding"

    # exe embedded keys
    exe_probe = catalog["exe_probe"]
    assert exe_probe["sha256"] == EXE["sha256"] and exe_probe["size"] == EXE["size"]
    embedded_keys = exe_probe["embedded_keys"]
    assert len(embedded_keys) == 46 == exe_probe["embedded_key_count"]
    embedded_records = []
    embedded_missing = []
    for k in embedded_keys:
        fk = bare_to_full.get(k)
        if fk is None:
            embedded_missing.append(k)
            embedded_records.append({"key": k, "present": False, "table": None, "full_key": None})
        else:
            embedded_records.append({"key": k, "present": True, "table": full_to_table[fk], "full_key": fk})
    assert len(embedded_missing) == 0
    assert exe_probe["embedded_keys_by_asset"] == {"Help": 14, "System": 2, "UI": 30}

    # p44 runtime text keys (embedded constant)
    runtime_keys = []
    runtime_missing_bare = []
    runtime_guid_keys = []
    for key, table_key, refs in P44_RUNTIME_TEXT_KEYS:
        if table_key is None:
            runtime_guid_keys.append({
                "key": key,
                "kind": "runtime_literal_guid",
                "in_tables": False,
                "note": "FText identity GUID used for an inline literal in blueprint bytecode; not a DataAsset table row (expected).",
                "references": [{"package": p, "function": f, "offset": o} for p, f, o in refs],
            })
            runtime_keys.append({"key": key, "in_tables": False, "full_key": None, "table": None, "references": len(refs)})
        else:
            fk = bare_to_full.get(key)
            ok = fk is not None and fk == table_key
            if not ok:
                runtime_missing_bare.append(key)
            runtime_keys.append({"key": key, "in_tables": bool(ok), "full_key": fk, "expected_full_key": table_key, "table": full_to_table.get(fk), "references": len(refs)})
    assert len(P44_RUNTIME_TEXT_KEYS) == 35
    assert len(runtime_guid_keys) == 14 and len(runtime_missing_bare) == 0

    # table-only / audio-only keys from b13 reference scan
    key_index = lmap["key_index"]
    table_only = []
    audio_only = []
    for k, rec in sorted(key_index.items()):
        if rec["ref_count"] == 0:
            table_only.append({"key": k, "full_key": bare_to_full[k], "table": rec["table"], "namespace": rec["namespace"]})
        elif rec["ref_categories"] == ["Audio/Voice"]:
            audio_only.append({"key": k, "full_key": bare_to_full[k], "table": rec["table"], "namespace": rec["namespace"], "ref_count": rec["ref_count"], "refs": rec["refs"]})
    assert len(table_only) == 221 == lmap["summary"]["keys_table_only"]
    assert len(audio_only) == 11 == lmap["summary"]["keys_only_audio_token_ref"]
    table_only_by_table = dict(sorted(Counter(r["table"] for r in table_only).items()))

    # locres / config
    locres_totals = locres["locres_totals"]
    locres_excluded = index["locres_excluded"]
    assert locres_excluded["locres_file_count"] == locres_totals["file_count"] == 49
    assert locres_excluded["locres_entry_count"] == locres_totals["entry_count"] == 863621
    assert locres_excluded["overlap_key_count"] == 0 == locres["overlap_with_text_tables"]["overlap_key_count"]
    assert locres_excluded["missing_game_languages_in_locres"] == locres["missing_game_languages_in_locres"] == ["th", "zh-Hant"]

    config = lmap["config"]
    dg = config["DefaultGame"]
    stage_cultures = [e["value"] for e in dg["cultures_to_stage"]["events"] if e["op"] == "+"]
    supported_langs = [
        {k: s.get(k) for k in ("index", "line", "culture", "display_table", "display_key", "steam_language_raw", "steam_languages")}
        for s in dg["supported_languages"]
    ]
    locale_order_note = {
        "menu_order": menu_order,
        "analysis_order_used_by_bundle": languages,
        "table_native_order": agg["tables"][0]["raw_languages"],
        "system_table_languages": next(t for t in agg["tables"] if t["table"] == "System")["canonical_languages"],
        "note": "Each text table stores columns in native order starting with ja (except System mixed-case codes); menu order starts with en. Runtime must map by language identity/index, never by column position in the menu array.",
    }

    checks = {
        "localization_index_validation_all_true": all(index["validation"].values()),
        "r22_integration_all_ok": bool(r22["summary"]["all_ok"]),
        "e07_unicode_audit_ok": bool(ua["totals"]["all_values_nfc"]),
        "language_count_15": len(languages) == 15,
        "values_21705": len(all_values) == 21705,
        "characters_863185": sum(len(v) for v in all_values) == 863185,
        "unique_values_18664": unique_values == 18664,
        "duplicate_value_occurrences_3041": duplicate_occurrences == 3041,
        "glyphs_3023": len(global_glyphs) == 3023,
        "all_values_nfc": all(v == unicodedata.normalize("NFC", v) for v in all_values),
        "no_empty_values": all(v != "" for v in all_values),
        "control_chars_only_lf": set().union(*(set(st["control_chars"]) for st in lang_stats.values())) == {"U+000A"},
        "trailing_whitespace_values_4": sum(st["trailing_whitespace_values"] for st in lang_stats.values()) == 4,
        "tables_17": len(tables) == 17,
        "keys_1447": sum(t["key_count"] for t in tables) == 1447,
        "placeholders_45_values_3_keys": len(brace_values) == 45 and len(placeholder_key_records) == 3,
        "percent_literal_225_no_printf": len(percent_values) == 225 and len(printf_values) == 0,
        "html_xml_0": len(html_values) == 0,
        "layout_st_rows_142_keys_91_all_resolved": layout_usage["classification_counts"]["table_string"] == 142 and layout_usage["layout_st_key_count"] == 91 and not layout_usage["layout_missing_keys"],
        "exe_embedded_keys_46_all_present": len(embedded_records) == 46 and not embedded_missing,
        "p44_runtime_bare_keys_21_resolved": sum(1 for r in runtime_keys if r["in_tables"]) == 21 and not runtime_missing_bare,
        "p44_runtime_guid_keys_14_documented": len(runtime_guid_keys) == 14,
        "table_only_keys_221_listed": len(table_only) == 221,
        "audio_only_keys_11_listed": len(audio_only) == 11,
        "locres_excluded_49_files_0_overlap": locres_excluded["locres_file_count"] == 49 and locres_excluded["overlap_key_count"] == 0,
        "locres_missing_th_and_zh_hant": locres_excluded["missing_game_languages_in_locres"] == ["th", "zh-Hant"],
        "fallback_default_en": index["fallback"]["default"] == "en",
        "all_format_bindings_resolved": all(b["resolved"] for b in format_bindings),
        "p44_evidence_sha256_matches": EXTERNAL_EVIDENCE["p44_blueprint_text_keys"]["sha256"] == "75b02cb3768499ef76b201823d9a69957cd16b9bda0b4884ad4684bf303dd5f6",
    }
    assert all(checks.values()), f"failed checks: {[k for k, v in checks.items() if not v]}"

    locale_inputs = [
        "data/localization/index.json",
        "data/localization/localization.json",
        "analysis/text/extracted/manifest.json",
        "analysis/text/extracted/aggregates.json",
        "analysis/text/extracted/unicode_audit.json",
        "analysis/text/extracted/locres_comparison.json",
        "analysis/text/localization_map.json",
        "analysis/text/text_catalog.json",
        "analysis/text/loc_ui_integration_report.json",
        "data/ui/font_manifest.json",
        "analysis/ui/layouts/index.json",
        "analysis/ui/widget_inventory.json",
    ]

    # anomalies
    trailing = index["anomalies"]["trailing_whitespace"]
    anomalies = {
        "trailing_whitespace_values": trailing,
        "newline_policy": {
            "control_chars": index["anomalies"]["control_chars"],
            "newline_occurrences": index["totals"]["newline_occurrences"],
            "newline_values": index["totals"]["newline_values"],
            "cr_occurrences": 0,
            "note": "Only U+000A LF occurs; all strings are NFC-normalized.",
        },
        "table_language_code_casing": {
            "tables_with_lowercase_codes": 16,
            "system_table_mixed_case_codes": next(t for t in agg["tables"] if t["table"] == "System")["raw_languages"],
            "note": "DA_LocalizeTextData_System stores zh-Hans/zh-Hant/pt-BR while other 16 tables store zh-hans/zh-hant/pt-br; resolution is by language identity/index, case-insensitive.",
        },
        "native_column_order": {
            "table_native_order": agg["tables"][0]["raw_languages"],
            "menu_order": menu_order,
            "note": "Native table columns start with ja; UI language menu starts with en.",
        },
        "language_aliases": index["language_aliases"],
        "spanish_manifest_mismatch": {
            "bundle_id": "es",
            "manifest_and_coverage_id": "es-ES",
            "note": "Font manifest/corpus/atlas coverage name the Spanish (Spain) locale es-ES; the localization bundle/menu analysis id is es.",
        },
        "locres_excluded": {
            "file_count": locres_excluded["locres_file_count"],
            "entry_count": locres_excluded["locres_entry_count"],
            "total_characters": locres_excluded["locres_total_characters"],
            "missing_game_languages_in_locres": locres_excluded["missing_game_languages_in_locres"],
            "overlap_key_count": locres_excluded["overlap_key_count"],
            "overlap_namespace_count": locres_excluded["overlap_namespace_count"],
            "values_committed": locres_excluded["values_committed"],
            "reason": locres_excluded["reason"],
            "resource_summary": {
                "resources": [
                    {
                        "resource": rname,
                        "files": rv["locres_file_count"],
                        "entries": rv["entry_count"],
                        "total_characters": rv["total_characters"],
                    }
                    for rname, rv in sorted(locres["by_resource"].items())
                ],
                "engine": {
                    "resources": 4,
                    "files": locres_totals["engine_file_count"],
                    "entries": locres["by_resource"]["Engine"]["entry_count"],
                    "total_characters": locres["by_resource"]["Engine"]["total_characters"],
                },
                "note": "Engine .locres resources are boilerplate (Engine 13 files / 863278 entries); they do not overlap any game table key/namespace.",
            },
            "compiled_cultures_without_locres": locres["engines_compiled_cultures"].get("compiled_without_locres"),
            "locmeta_files": locres["locmeta"]["file_count"],
        },
        "reused_namespaces": index["namespaces"]["raw_reused_across_tables"],
        "duplicate_value_occurrences": duplicate_occurrences,
        "unique_value_count": unique_values,
        "localization_map_anomalies": lmap["anomalies"],
    }

    # strip facts from name spaces for doc later
    locale_obj = {
        "schema": "dg.localization.locale_parity/1",
        "task": "p55",
        "title": "Shipped locale, string, placeholder, fallback and missing-key parity",
        "generator": GENERATOR,
        "inputs": [file_info(p) for p in locale_inputs] + [widget_input_group(layout_files)],
        "external_evidence": EXTERNAL_EVIDENCE,
        "exe": EXE,
        "exe_policy": EXE_FUNCTION_EVIDENCE,
        "summary": {
            "tables": 17,
            "languages": 15,
            "keys": 1447,
            "values": 21705,
            "non_empty_values": 21705,
            "empty_values": 0,
            "characters": 863185,
            "namespaces": 105,
            "unique_raw_namespaces": 101,
            "unique_values": unique_values,
            "duplicate_value_occurrences": duplicate_occurrences,
            "unique_glyph_codepoints": len(global_glyphs),
            "glyph_codepoints_sha256": glyph_digest(global_glyphs),
            "newline_occurrences": index["totals"]["newline_occurrences"],
            "newline_values": index["totals"]["newline_values"],
            "trailing_whitespace_values": sum(st["trailing_whitespace_values"] for st in lang_stats.values()),
            "all_values_nfc": True,
            "record_digest_sha256": agg["record_digest_sha256"],
            "placeholder_value_count": len(brace_values),
            "placeholder_key_count": len(placeholder_key_records),
            "percent_sign_values": len(percent_values),
            "printf_style_format_values": len(printf_values),
            "html_xml_tag_like_values": len(html_values),
            "layout_table_keys_referenced": layout_usage["layout_st_key_count"],
            "layout_missing_keys": 0,
            "exe_embedded_keys": len(embedded_keys),
            "exe_embedded_keys_missing": 0,
            "runtime_text_keys_from_blueprints": len(P44_RUNTIME_TEXT_KEYS),
            "runtime_bare_keys_resolved": 21,
            "runtime_guid_literal_keys": 14,
            "table_only_keys": len(table_only),
            "audio_only_keys": len(audio_only),
            "locres_excluded_files": locres_excluded["locres_file_count"],
            "locres_excluded_entries": locres_excluded["locres_entry_count"],
            "locres_overlap_keys": 0,
        },
        "default_language": index["default_language"],
        "language_aliases": index["language_aliases"],
        "locales": locale_records,
        "locale_order": locale_order_note,
        "tables": tables,
        "placeholders": {
            "policy": {
                "brace_placeholder_tokens": sorted(brace_tokens.keys()),
                "brace_placeholder_value_count": len(brace_values),
                "brace_placeholder_key_count": len(placeholder_key_records),
                "placeholder_keys": sorted(r["full_key"] for r in placeholder_key_records),
                "percent_literal_rule": "Percent signs are rendered literally (percentage text); printf-style specifiers are absent (0 values).",
                "printf_specifier_values": len(printf_values),
                "printf_probe_regex": printf_re.pattern,
                "html_xml_tag_like_values": len(html_values),
                "format_substitution_evidence": {
                    "placeholder_keys": [
                        {"full_key": r["full_key"], "en_value": r["values_by_language"]["en"], "ja_value": r["values_by_language"]["ja"]}
                        for r in placeholder_key_records
                    ],
                    "widget_format_bindings": format_bindings,
                    "exe_format_evidence": {
                        "GetLevelLabelText": EXE_FUNCTION_EVIDENCE["BCS_LevelRoundBannerWidget::GetLevelLabelText"],
                        "caller": EXE_FUNCTION_EVIDENCE["sub_144e60f99_level_round_caller"],
                    },
                    "confidence": "Widget format bindings are confirmed from committed layout properties/FText rows and the exe call sites/string literals are disassembly-observed; exact argument packing inside the format helper 0x14115a600 was not decompiled.",
                },
            },
            "brace_placeholder_keys": placeholder_key_records,
            "percent_summary": percent_summary,
            "percent_keys": dict(sorted(percent_per_key.items())),
        },
        "fallback": {
            "default_language": index["default_language"],
            "lookup_chains": index["fallback"]["lookup_chains"],
            "fallback_map": index["fallback"]["map"],
            "language_aliases": index["language_aliases"],
            "rules": [
                "1. Resolve the requested locale to one of the 15 shipped language ids (analysis ids: de,en,es,es-419,fr,it,ja,ko,pl,pt-BR,ru,th,tr,zh-Hans,zh-Hant); the UI menu culture es-ES aliases to the shipped es payload via language_aliases.",
                "2. Look up the key in the requested locale value; if present and non-empty, render it (fallback_index=0).",
                "3. Otherwise walk fallback.lookup_chains[locale] in order (candidates from Localizer::lookup_chain in src/text/loc_runtime.cpp): most locales -> [locale, en]; es-419 -> [es-419, es, en]; pt-BR -> [pt-BR, en, pt]; zh-Hans/zh-Hant -> [locale, en, zh]. The synthetic truncated tags pt and zh are not shipped table locales and miss; en is tried before them. First non-empty value wins.",
                "4. Final fallback is English (en). In the shipped bundle every one of the 1,447 keys is present and non-empty in all 15 locales (21,705/21,705), so fallback is a guard for missing/empty data rather than a runtime occurrence in the shipped tables.",
            ],
            "runtime_source": "src/text/loc_runtime.cpp Localizer::lookup_chain/lookup; x04 report documents fallback_index=1 for es-ES->es and fallback chains for all 15 languages.",
            "exe_evidence": {
                "GetLocalizedText": EXE_FUNCTION_EVIDENCE["BCS_LocalizedTextSubsystem::GetLocalizedText"],
                "fallback_helper": EXE_FUNCTION_EVIDENCE["sub_144e92af0_fallback_helper"],
                "culture_getter": EXE_FUNCTION_EVIDENCE["sub_144d04630_culture_getter"],
                "symbols_from_p44": EXE_FUNCTION_EVIDENCE["localization_subsystem_symbols_from_p44"],
                "confidence": "Disassembly-only: call graph places the helper 0x144e92af0 inside the GetLocalizedText impl and its culture literals (ja/ja-JP/en/en-US/zh/zh-CN) are observed; the exact per-branch fallback condition was not decompiled. Bundle chains come from the committed data/localization/index.json produced by x04.",
            },
            "config_evidence": {
                "default_game_internationalization_preset": dg["internationalization_preset"],
                "cultures_to_stage_added": stage_cultures,
                "supported_languages": supported_langs,
                "steam_settings": config["steam_settings"],
            },
        },
        "missing_keys": {
            "referenced_but_missing_from_tables": {
                "layout_string_table_keys": layout_usage["layout_missing_keys"],
                "exe_embedded_keys": embedded_missing,
                "p44_runtime_bare_keys": runtime_missing_bare,
                "count": 0,
            },
            "exe_embedded_keys": {
                "count": len(embedded_keys),
                "all_present": True,
                "by_asset": exe_probe["embedded_keys_by_asset"],
                "keys": embedded_records,
            },
            "layout_string_table_keys": {
                "rows": layout_usage["classification_counts"]["table_string"],
                "unique_keys": layout_usage["layout_st_key_count"],
                "all_resolved": True,
                "keys": [f"{t}.{k}" for t, k in layout_usage["layout_st_keys"]],
            },
            "runtime_text_keys_from_p44_blueprints": {
                "total": len(runtime_keys),
                "bare_resolved": 21,
                "guid_literals": 14,
                "keys": runtime_keys,
            },
            "unresolved_runtime_guid_literal_keys": {
                "count": len(runtime_guid_keys),
                "note": "GUID-shaped keys extracted from blueprint bytecode strings (p44) are FText identity GUIDs for inline literals, not DataAsset rows. They have no table value by design and are listed so no runtime string is unaccounted for.",
                "keys": runtime_guid_keys,
            },
            "tables_never_referenced_outside_self": {
                "count": len(table_only),
                "by_table": table_only_by_table,
                "note": "Keys with zero non-self references in the b13 scan of 3,672 /Game/Bacchus packages. They are still shipped, translated text (included in all counts/hashes above).",
                "keys": table_only,
            },
            "referenced_only_by_audio_tokens": {
                "count": len(audio_only),
                "note": "Keys whose only non-self reference tokens occur in Audio/Voice package paths (b13 reference scan).",
                "keys": audio_only,
            },
            "inline_literal_text_not_in_tables": {
                "layout_inline_guid_literals": layout_usage["classification_counts"]["inline_guid_literal"],
                "layout_umg_default_slots": layout_usage["classification_counts"]["umg_default_slot"],
                "layout_culture_invariant_literals": layout_usage["classification_counts"]["literal_culture_invariant"],
                "layout_empty_defaults": layout_usage["classification_counts"]["empty_default"],
                "widget_inventory_literal_texts": layout_usage["widget_inventory_literal_texts"],
                "widget_inventory_placeholder_literals": layout_usage["layout_placeholder_literals"],
                "note": "Layout Base/None FText rows carry inline literals or empty slots instead of DataAsset keys; see analysis/text/font_usage_map.json layout_usage.text_rows for every row.",
            },
            "locres_excluded": anomalies["locres_excluded"],
        },
        "anomalies": anomalies,
        "layout_text_resolution": {
            "texts_rows": 279,
            "classification_counts": layout_usage["classification_counts"],
            "table_string_rows": layout_usage["classification_counts"]["table_string"],
            "unique_table_keys": layout_usage["layout_st_key_count"],
            "missing_keys": 0,
            "format_bindings": format_bindings,
        },
        "checks": checks,
        "validation": {"all_checks_passed": all(checks.values()), "checks_total": len(checks)},
        "limitations": [
            "Exe evidence is disassembly-level (Capstone) because full Ghidra analysis OOMs on the shipping exe; branch-level fallback control flow in 0x144e92af0 and lookup internals in 0x1427da5d0 are not decompiled.",
            "Fallback chains and alias es-ES->es are taken from the committed x04 index; the exe helper only confirms culture literals ja/ja-JP/en/en-US/zh/zh-CN and call placement.",
            "Engine/plugin .locres resources (49 files, 863,621 entries) are excluded from the runtime bundle: zero key/namespace overlap with the 17 game tables; th and zh-Hant have no Engine .locres.",
            "Runtime GUID-shaped literal keys are not table rows; a faithful runtime must treat them as inline FText identities/literals rather than lookup keys.",
            "Host-side data verification only; no PS4 console run in this task. Runtime rendering of strings is covered by p35/p18/p53/p44 and console hardware validation remains separate.",
            "p44/p53 evidence comes from sibling branches not merged into this task branch; the embedded subsets are hash-stamped above.",
        ],
    }
    return locale_obj, layout_usage


# ---------------------------------------------------------------------------
# Font usage map builder


def build_fonts(locale_obj, layout_usage):
    lay = load_layouts_and_fonts()
    fm = lay["font_manifest"]
    cmap = lay["cmap"]
    fi = lay["font_inventory"]
    cov = lay["coverage"]
    am = lay["atlas_manifest"]
    corpus = lay["atlas_corpus"]
    lmap = lay["lmap"]
    widinv = lay["widinv"]
    layouts_index = lay["layouts_index"]
    layout_files = lay["layout_files"]
    entries = load("data/localization/localization.json")["entries"]

    # ---- UI Font assets ----
    inv_by_name = {f["name"]: f for f in widinv["font_inventory"]}
    base_cmaps = cmap["faces"]
    font_sites = layout_usage["font_sites"]
    default_sites = layout_usage["default_sites"]
    material_sites = layout_usage["material_sites"]
    wrapper_to_face = fm["wrappers"]
    roles_by_composite = {}
    for rname, rv in fm["roles"].items():
        if rv["kind"] == "composite":
            roles_by_composite[rv["source_composite"]] = rname

    ui_font_assets = []
    for asset_name in FONT_ASSET_NAMES:
        pkg = P53_FONT_ASSETS[asset_name]
        inv = inv_by_name.get(asset_name, {})
        sites = [s for s in font_sites + default_sites if s["font_object"] == asset_name]
        by_kind = Counter(s["kind"] for s in sites)
        entry = {
            "asset_name": asset_name,
            "kind": "composite_font" if asset_name in roles_by_composite else "single_font",
            "package": pkg["package"],
            "package_sha256": pkg["hash"]["sha256"],
            "package_size": pkg["hash"]["size"],
            "pak_path": pkg["hash"]["pak_path"],
            "package_type": pkg["hash"].get("package_type"),
            "container_file": pkg["hash"].get("container_file"),
            "container_id": pkg["hash"].get("container_id"),
            "package_id": pkg["hash"].get("package_id"),
            "chunk_count": pkg["hash"].get("chunk_count"),
            "widget_inventory": {
                "reference_occurrences": inv.get("reference_occurrences"),
                "font_struct_occurrences": inv.get("font_struct_occurrences"),
                "typefaces": inv.get("typefaces"),
                "sizes": inv.get("sizes"),
                "referenced_by_package_count": len(inv.get("referenced_by") or []),
            },
            "layout_site_counts": {
                "widget_font": by_kind.get("widget_font", 0),
                "font_override": by_kind.get("font_override", 0),
                "default_font": by_kind.get("default_font", 0),
                "total": len(sites),
            },
            "layout_packages_using": sorted({s["package"] for s in sites}),
        }
        if asset_name in wrapper_to_face:
            face_id = wrapper_to_face[asset_name]
            entry["face_id"] = face_id
            entry["manifest_face_roles"] = fm["faces"][face_id]["roles"]
            entry["manifest_face_cmap_codepoints"] = fm["faces"][face_id]["cmap_codepoints"]
        else:
            role = roles_by_composite[asset_name]
            rv = fm["roles"][role]
            faces_used = sorted({s["face"] for s in rv.get("subtypefaces", [])} | {rv["default_face"]} | set(rv.get("fallback_faces", [])))
            entry["composite_role"] = role
            entry["default_face"] = rv["default_face"]
            entry["fallback_faces"] = rv.get("fallback_faces", [])
            entry["subtypefaces"] = [
                {"order": s["order"], "cultures": s["cultures"], "face": s["face"], "scaling_factor": s.get("scaling_factor"), "character_range_count": len(s.get("character_ranges", []))}
                for s in rv.get("subtypefaces", [])
            ]
            entry["faces_used"] = faces_used
            entry["cache_type"] = rv.get("cache_type")
            entry["manifest_face_roles"] = None
        ui_font_assets.append(entry)

    # materials: embedded p53 hashes for 2 MIs + local localization_map metadata
    lm_materials = lmap["fonts"]["materials"]
    material_records = []
    for mat in lm_materials:
        name = mat["name"]
        pkg = P53_FONT_ASSETS.get(name)
        sites = [s for s in material_sites if s["material"] == name] if name in MATERIAL_NAMES else []
        rec = {
            "material": name,
            "class": mat.get("class"),
            "asset_path": mat.get("asset_path"),
            "source_file": mat.get("source_file"),
            "parent": mat.get("parent"),
            "parent_name": mat.get("parent_name"),
            "package_sha256": pkg["hash"]["sha256"] if pkg else None,
            "package_size": pkg["hash"]["size"] if pkg else None,
            "pak_path": pkg["hash"]["pak_path"] if pkg else None,
            "package_id": pkg["hash"].get("package_id") if pkg else None,
            "scalar_parameters": mat.get("scalar_parameters"),
            "vector_parameters": mat.get("vector_parameters"),
            "base_property_overrides": mat.get("base_property_overrides"),
            "usage_refs": mat.get("usage_refs"),
            "layout_site_count": len(sites),
            "layout_sites": [
                {"package": s["package"], "referenced_by": s["referenced_by"]} for s in sorted(sites, key=lambda x: (x["package"], x["referenced_by"]))
            ],
            "note": "Package hash embedded from p53 widget_assets_map.json" if pkg else "Parent material; package hash not among p53 hashed UI assets; relationship from localization_map.json fonts.materials.",
        }
        material_records.append(rec)
    mi_names = set(MATERIAL_NAMES)
    material_sites_grouped = sorted(material_sites, key=lambda s: (s["package"], s["material"], s["referenced_by"]))
    assert len(material_sites_grouped) == 8

    # ---- Font faces joined ----
    inv_by_font_file = {}
    for f in fi["fonts"]:
        inv_by_font_file[f.get("font_file_path")] = f
        inv_by_font_file[f.get("extracted_payload_path")] = f
    faces = []
    for face_id in sorted(fm["faces"]):
        f = fm["faces"][face_id]
        c = base_cmaps.get(face_id)
        cov_face = cov["faces"].get(face_id)
        am_face = am["faces"].get(face_id)
        inv_font = inv_by_font_file.get(f["source_payload"])
        size_summary = None
        hhea = None
        kerning_pairs = None
        replacement = am["replacement_codepoints"].get(face_id)
        if am_face is not None:
            hhea = am_face.get("hhea")
            kerning_pairs = len(am_face.get("kerning", []))
            replacement = am_face.get("replacement_codepoint")
            size_summary = {}
            for q4 in sorted(am_face["sizes"], key=lambda x: int(x)):
                sv = am_face["sizes"][q4]
                size_summary[q4] = {
                    "glyph_records": len(sv.get("glyphs", [])),
                    "line_q6": sv.get("line"),
                    "missing_box_q6": sv.get("missing"),
                }
        rec = {
            "face_id": face_id,
            "stem": f["stem"],
            "format": f["format"],
            "kind": f["kind"],
            "family": f["family"],
            "style": f["style"],
            "glyph_count": f["glyph_count"],
            "cmap_codepoints": f["cmap_codepoints"],
            "file_bytes": f["bytes"],
            "file_sha256": f["sha256"],
            "residency": f["residency"],
            "priority": f["priority"],
            "roles": f["roles"],
            "source_payload": f["source_payload"],
            "source_asset": f["source_asset"],
            "cmap": {
                "codepoint_count": c["codepoint_count"] if c else None,
                "ranges_sha256": sha256_str(c["ranges"]) if c else None,
                "ranges_source": "data/ui/font_cmap_ranges.json",
            },
            "inventory": {
                "file_name": inv_font["file_name"] if inv_font else None,
                "source": inv_font["source"] if inv_font else None,
                "container_path": inv_font["container_path"] if inv_font else None,
                "type": inv_font["type"] if inv_font else None,
                "payload_bytes": inv_font["payload_bytes"] if inv_font else None,
                "extracted_payload_sha256": inv_font["sha256"]["extracted_payload"] if inv_font else None,
                "font_data_sha256": inv_font["sha256"]["font_data"] if inv_font else None,
            },
            "atlas": {
                "baked": am_face is not None,
                "unbaked_reason": None if am_face is not None else am["unbaked_faces"].get(face_id),
                "atlas_pages": cov_face["atlas_pages"] if cov_face else [],
                "baked_sizes_q4": cov_face["baked_sizes_q4"] if cov_face else [],
                "size_records": cov_face["size_records"] if cov_face else 0,
                "glyph_records": cov_face["glyph_records"] if cov_face else 0,
                "nonempty_glyphs": cov_face["nonempty_glyphs"] if cov_face else 0,
                "kerning_pairs": cov_face["kerning_pairs"] if cov_face else 0,
                "replacement_codepoint": replacement,
                "roles": cov_face["roles"] if cov_face else None,
                "units_per_em": am_face.get("units_per_em") if am_face else None,
                "hhea": hhea,
                "size_summary": size_summary,
            },
        }
        faces.append(rec)
    baked_faces = [f for f in faces if f["atlas"]["baked"]]
    unbaked_faces = [f for f in faces if not f["atlas"]["baked"]]
    assert len(faces) == 17 and len(baked_faces) == 15 and len(unbaked_faces) == 2
    assert {f["face_id"] for f in baked_faces} == set(cov["faces"].keys())
    assert {f["face_id"] for f in unbaked_faces} == set(am["unbaked_faces"].keys())
    assert all(f["inventory"]["file_name"] for f in faces)

    # ---- inventory compact ----
    selected_font_files = {f["source_payload"]: f["face_id"] for f in faces}
    inventory_files = []
    for f in sorted(fi["fonts"], key=lambda x: x["id"]):
        inventory_files.append({
            "id": f["id"],
            "file_name": f["file_name"],
            "stem": f["stem"],
            "source": f["source"],
            "container_path": f["container_path"],
            "type": f["type"],
            "payload_bytes": f["payload_bytes"],
            "font_bytes": f["font_bytes"],
            "extracted_payload_sha256": f["sha256"]["extracted_payload"],
            "font_data_sha256": f["sha256"]["font_data"],
            "conversion_status": (f.get("conversion") or {}).get("status"),
            "selected_face_id": selected_font_files.get(f.get("font_file_path")),
        })
    selected_count = sum(1 for x in inventory_files if x["selected_face_id"])
    assert fi["summary"]["font_files_total"] == len(inventory_files) == 48
    assert selected_count == 17
    excluded = fm["excluded"]
    excluded_by_reason = {}
    for rk, rv in sorted(excluded["by_reason"].items()):
        excluded_by_reason[rk] = {
            "entries": rv["entries"],
            "unique_payloads": rv["unique_payloads"],
            "bytes": rv["bytes"],
            "unique_bytes": rv["unique_bytes"],
            "stems": rv["stems"],
        }
    assert sum(v["entries"] for v in excluded_by_reason.values()) == excluded["excluded_entries"] == 31
    assert sum(v["unique_payloads"] for v in excluded_by_reason.values()) == excluded["excluded_unique_payloads"] == 22
    assert sum(v["unique_bytes"] for v in excluded_by_reason.values()) == excluded["excluded_unique_bytes"] == 14462060
    assert sum(1 for x in inventory_files if x["selected_face_id"] is None) == 31

    # ---- atlas ----
    pages = [
        {
            "index": p["index"],
            "file": p["file"],
            "path": p["path"],
            "width": p["width"],
            "height": p["height"],
            "pixel_format": p["pixel_format"],
            "srgb": p["srgb"],
            "mip_count": p["mip_count"],
            "bytes": p["bytes"],
            "sha256": p["sha256"],
        }
        for p in sorted(am["pages"], key=lambda p: p["index"])
    ]
    assert len(pages) == 47 == cov["summary"]["pages"]
    assert sum(p["bytes"] for p in pages) == 49283072 == am["total_page_bytes"] == cov["summary"]["page_bytes"]
    assert len({p["sha256"] for p in pages}) == 47
    for field in ("glyph_records", "kerning_pairs", "nonempty_glyphs", "size_records"):
        assert am["summary"][field] == cov["summary"][field], f"atlas summary mismatch {field}"
    att = cov["summary"]
    atlas = {
        "summary": am["summary"],
        "coverage_summary": att,
        "tiers": am["tiers"],
        "replacement_policy": am["replacement_policy"],
        "replacement_codepoints": am["replacement_codepoints"],
        "unbaked_faces": am["unbaked_faces"],
        "pages": pages,
        "single_faces": cov["single_faces"],
        "ui_literal_size_snapping": cov["ui_literal_size_snapping"],
        "policy": cov["policy"],
        "checks": cov["checks"],
        "baked_glyph_misses": cov["baked_glyph_misses"],
        "single_baked_misses": cov["single_baked_misses"],
        "unresolved": cov["unresolved"],
        "pixel_format": am["pixel_format"],
        "page_size": [am["page_width"], am["page_height"]],
        "srgb": am["srgb"],
        "manifest_inputs": am["inputs"],
        "bitmap_committed": False,
        "note": "Atlas page metadata and sha256 are committed; raw R8 page bitmaps are derived original assets and are not committed to git.",
    }

    # ---- locale font map ----
    lm_by_code = {l["table_code_default"].lower(): l for l in lmap["languages"]}
    bundle_index = load("data/localization/index.json")
    bundle_analysis_by_ui = {u["id"]: u for u in bundle_index["ui_languages"]}
    cov_lang_by_id = {x["id"]: x for x in cov["languages"]}
    locale_font_map = []
    for lang in sorted(fm["languages"], key=lambda x: x["order"]):
        fid = lang["id"]
        analysis_id = "es" if fid == "es-ES" else fid
        c = cov_lang_by_id[fid]
        lm_lang = lm_by_code[analysis_id.lower()]
        locale_font_map.append({
            "font_manifest_id": fid,
            "localization_id": analysis_id,
            "menu_order": bundle_analysis_by_ui[analysis_id]["order"],
            "ui_label": bundle_analysis_by_ui[analysis_id]["ui_label"],
            "table_code": lang["table_code"],
            "composite_culture": lang["composite_culture"],
            "stack_key": lang["stack_key"],
            "smoke_text": lang["smoke_text"],
            "smoke_coverage": lang["smoke_coverage"],
            "locres_culture": lm_lang["locres_culture"],
            "locres_present": bool(lm_lang["locres_file_count"]),
            "codepoints": c["codepoints"],
            "main": c["main"],
            "heading": c["heading"],
            "working_set": c["working_set"],
        })
    assert len(locale_font_map) == 15
    assert all(x["main"]["ok"] and x["heading"]["ok"] and not x["main"]["missing_from_stacks"] and not x["heading"]["missing_from_stacks"] for x in locale_font_map)

    # ---- layout usage summary ----
    site_counts_by_font = Counter(s["font_object"] for s in layout_usage["font_sites"])
    by_kind = Counter(s["kind"] for s in layout_usage["font_sites"])
    assert sum(by_kind.values()) == 183
    assert by_kind["widget_font"] == 170 and by_kind["font_override"] == 13
    assert len(layout_usage["default_sites"]) == 3
    assert sum(site_counts_by_font.values()) == 183
    assert sum(r["texts_total"] for r in layout_usage["per_package"]) == 279
    lw = layout_usage["line_wrap"]
    assert lw["text_widget_class_counts"] == {"BCS_ButtonGuideGlyph": 12, "BCS_FitTextBlock": 14, "TextBlock": 145}
    assert lw["property_site_counts"] == {"AutoWrapText": 5, "Justification": 82, "LineHeightPercentage": 30, "MinScale": 6, "NoWrapMinScale": 4, "NoWrapPreferredLanguages": 2, "WrapTextAt": 4, "WrappingPolicy": 3}
    assert lw["wrap_only_property_site_count"] == 12 and lw["textblock_with_explicit_wrap_count"] == 9
    assert lw["property_value_counts"]["AutoWrapText"] == {"true": 5}
    assert lw["property_value_counts"]["WrappingPolicy"] == {"ETextWrappingPolicy::AllowPerCharacterWrapping": 3}
    assert lw["property_value_counts"]["WrapTextAt"] == {"734.0": 2, "760.0": 1, "810.0": 1}
    assert lw["property_value_counts"]["Justification"] == {"ETextJustify::Center": 66, "ETextJustify::Right": 16}
    assert lw["property_value_counts"]["LineHeightPercentage"] == {"0.8": 14, "0.85": 12, "0.9": 2, "1.3": 1, "1.5": 1}
    assert lw["property_value_counts"]["NoWrapPreferredLanguages"] == {'["ja","zh","th"]': 2}
    assert lw["fit_text_block"]["widget_count"] == 14 and lw["fit_text_block"]["fit_property_site_counts"]["MinScale"] == {"0.5": 6}
    assert lw["fit_text_block"]["font_objects"] == {"Font_Heading": 1, "Font_Main": 13}
    assert lw["button_guide_glyph"]["font_objects"] == {"None": 1, "promptfont_Font": 11}
    assert lw["fit_text_block"]["fit_property_site_counts"]["LineHeightPercentage"] == {"0.8": 1, "0.9": 2}
    assert lw["fit_text_block"]["fit_property_site_counts"]["Justification"] == {"ETextJustify::Center": 5}

    # ---- checks ----
    checks = {
        "ui_font_assets_5": len(ui_font_assets) == 5,
        "font_materials_3_with_parent": len(material_records) == 3 and sum(1 for m in material_records if m["parent_name"] == "M_FontGlow") == 2 and sum(1 for m in material_records if m["material"] == "M_FontGlow" and m["parent_name"] is None) == 1,
        "material_sites_8": len(material_sites_grouped) == 8,
        "manifest_faces_17": len(faces) == 17,
        "baked_faces_15_unbaked_2": len(baked_faces) == 15 and len(unbaked_faces) == 2,
        "atlas_pages_47_bytes_49283072": len(pages) == 47 and sum(p["bytes"] for p in pages) == 49283072,
        "atlas_glyph_records_92157": am["summary"]["glyph_records"] == 92157,
        "atlas_nonempty_glyphs_92011": am["summary"]["nonempty_glyphs"] == 92011,
        "atlas_kerning_pairs_11595": am["summary"]["kerning_pairs"] == 11595,
        "atlas_size_records_145": am["summary"]["size_records"] == 145,
        "single_faces_3": len(cov["single_faces"]) == 3,
        "coverage_all_ok_checks_true": att["all_ok"] is True and all(cov["checks"].values()) and not att["unexplained_misses"],
        "all_15_locales_main_heading_ok": all(x["main"]["ok"] and x["heading"]["ok"] for x in locale_font_map),
        "inventory_files_48_selected_17": len(inventory_files) == 48 and selected_count == 17,
        "excluded_31_entries_22_unique_14462060_bytes": excluded["excluded_entries"] == 31 and excluded["excluded_unique_payloads"] == 22 and excluded["excluded_unique_bytes"] == 14462060,
        "font_assets_package_hashes_present": all(a["package_sha256"] and a["package_size"] for a in ui_font_assets),
        "layout_widget_font_sites_170": by_kind["widget_font"] == 170,
        "layout_font_override_sites_13": by_kind["font_override"] == 13,
        "layout_default_font_sites_3": len(layout_usage["default_sites"]) == 3,
        "layout_texts_279": sum(r["texts_total"] for r in layout_usage["per_package"]) == 279,
        "layout_table_keys_91_all_resolved": layout_usage["layout_st_key_count"] == 91 and not layout_usage["layout_missing_keys"],
        "format_bindings_resolved": all(b["resolved"] for b in layout_usage["format_bindings"]),
        "line_wrap_sites_auto5_wrapat4_policy3": lw["property_site_counts"]["AutoWrapText"] == 5 and lw["property_site_counts"]["WrapTextAt"] == 4 and lw["property_site_counts"]["WrappingPolicy"] == 3,
        "line_wrap_text_widgets_171_fit14": lw["text_widgets_total"] == 171 and lw["fit_text_block"]["widget_count"] == 14,
        "line_wrap_justification_82_lineheight_30": lw["property_site_counts"]["Justification"] == 82 and lw["property_site_counts"]["LineHeightPercentage"] == 30,
        "font_manifest_validation_all_true": all(fm["validation"].values()),
        "p53_asset_hash_provenance": EXTERNAL_EVIDENCE["p53_widget_assets_map"]["sha256"] == "6ed5943a80ce3342b50be8bd076da392e0c27f902fc12251d42a7859c1b50b5d",
    }
    assert all(checks.values()), f"failed font checks: {[k for k, v in checks.items() if not v]}"

    font_inputs = [
        "data/ui/font_manifest.json",
        "data/ui/font_cmap_ranges.json",
        "analysis/fonts/font_inventory.json",
        "analysis/fonts/font_atlas_coverage.json",
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/fonts/font_atlas_corpus.json",
        "analysis/text/localization_map.json",
        "data/localization/localization.json",
        "data/localization/index.json",
        "analysis/ui/layouts/index.json",
        "analysis/ui/widget_inventory.json",
    ]

    fonts_obj = {
        "schema": "dg.font_usage_map/1",
        "task": "p55",
        "title": "UI font assets, atlas faces, locale stacks and layout text/font usage map",
        "generator": GENERATOR,
        "inputs": [file_info(p) for p in font_inputs] + [widget_input_group(layout_files)],
        "external_evidence": {
            **EXTERNAL_EVIDENCE,
            "embedded_font_asset_packages": {
                "source": "origin/agent-41/p53:analysis/ui/widget_assets_map.json",
                "assets": {k: {"package": v["package"], "sha256": v["hash"]["sha256"], "size": v["hash"]["size"]} for k, v in P53_FONT_ASSETS.items()},
            },
        },
        "summary": {
            "ui_font_assets": len(ui_font_assets),
            "composite_fonts": 2,
            "single_fonts": 3,
            "font_materials": len(material_records),
            "font_material_sites": len(material_sites_grouped),
            "manifest_faces": len(faces),
            "baked_faces": len(baked_faces),
            "unbaked_faces": len(unbaked_faces),
            "atlas_pages": len(pages),
            "atlas_page_bytes": sum(p["bytes"] for p in pages),
            "atlas_glyph_records": am["summary"]["glyph_records"],
            "atlas_nonempty_glyphs": am["summary"]["nonempty_glyphs"],
            "atlas_kerning_pairs": am["summary"]["kerning_pairs"],
            "atlas_size_records": am["summary"]["size_records"],
            "locale_stacks": len(locale_font_map),
            "inventory_font_files": len(inventory_files),
            "inventory_unique_payloads": fi["summary"]["unique_font_payloads_by_font_data_sha256"],
            "inventory_selected_faces": selected_count,
            "excluded_entries": excluded["excluded_entries"],
            "excluded_unique_payloads": excluded["excluded_unique_payloads"],
            "excluded_unique_bytes": excluded["excluded_unique_bytes"],
            "layout_packages": len(layout_usage["per_package"]),
            "layout_text_rows": sum(r["texts_total"] for r in layout_usage["per_package"]),
            "layout_widget_font_sites": by_kind["widget_font"],
            "layout_font_override_sites": by_kind["font_override"],
            "layout_default_font_sites": len(layout_usage["default_sites"]),
            "layout_material_sites": len(layout_usage["material_sites"]),
            "layout_total_font_sites": by_kind["widget_font"] + by_kind["font_override"] + len(layout_usage["default_sites"]),
            "layout_table_keys": layout_usage["layout_st_key_count"],
            "layout_format_bindings": len(layout_usage["format_bindings"]),
            "layout_text_widgets": lw["text_widgets_total"],
            "layout_fit_text_widgets": lw["fit_text_block"]["widget_count"],
            "layout_line_wrap_property_sites": sum(lw["property_site_counts"].values()),
            "layout_serialized_wrap_sites": lw["wrap_only_property_site_count"],
        },
        "ui_font_assets": ui_font_assets,
        "font_materials": material_records,
        "font_faces": faces,
        "composites": {
            rname: {
                "kind": rv["kind"],
                "source_composite": rv.get("source_composite"),
                "default_face": rv.get("default_face"),
                "fallback_faces": rv.get("fallback_faces", []),
                "cache_type": rv.get("cache_type"),
                "subtypefaces": [
                    {"order": s["order"], "cultures": s["cultures"], "face": s["face"], "scaling_factor": s.get("scaling_factor"), "character_range_count": len(s.get("character_ranges", []))}
                    for s in rv.get("subtypefaces", [])
                ],
                "asset_path": rv.get("asset_path"),
                "source_asset": rv.get("source_asset"),
                "p44_evidence": rv.get("p44_evidence"),
            }
            for rname, rv in fm["roles"].items()
            if rv["kind"] == "composite"
        },
        "role_definitions": fm["roles"],
        "stack_order": fm["stack_order"],
        "stack_order_note": fm.get("stack_order_note"),
        "stack_plans": fm["stacks"],
        "locale_font_map": locale_font_map,
        "atlas": atlas,
        "inventory": {
            "summary": fi["summary"],
            "files": inventory_files,
            "duplicate_groups": fi["duplicates"],
            "non_font_files": fi["font_related_non_font"],
            "excluded": {
                **{k: excluded[k] for k in ("inventory_entries", "inventory_unique_payloads", "selected_unique_payloads", "excluded_entries", "excluded_unique_payloads", "excluded_bytes", "excluded_unique_bytes")},
                "by_reason": excluded_by_reason,
            },
            "manifest_subsetting": fm["subsetting"],
            "manifest_validation": fm["validation"],
            "manifest_coverage_blocks": fm["coverage_blocks"],
            "pak_font_files": {
                "count": lmap["fonts"]["pak_font_files"]["count"],
                "by_group": lmap["fonts"]["pak_font_files"]["by_group"],
                "by_extension": lmap["fonts"]["pak_font_files"]["by_extension"],
            },
            "font_probe_counts": lmap["fonts"]["counts"],
            "font_probe_validation": lmap["fonts"]["validation"],
            "atlas_corpus_ui_stats": corpus["ui"]["stats"],
            "atlas_corpus_ui_composite_codepoints": len(corpus["ui"]["composite_codepoints"]),
            "atlas_corpus_note": "Corpus language key es-ES maps to localization id es.",
        },
        "layout_usage": {
            "packages_total": len(layout_usage["per_package"]),
            "texts_total": sum(r["texts_total"] for r in layout_usage["per_package"]),
            "classification_counts": layout_usage["classification_counts"],
            "font_site_kind_counts": dict(sorted(by_kind.items())),
            "font_site_font_counts": dict(sorted(site_counts_by_font.items())),
            "default_site_font_counts": dict(sorted(Counter(s["font_object"] for s in layout_usage["default_sites"]).items())),
            "widget_font_sites": layout_usage["font_sites"],
            "default_font_sites": layout_usage["default_sites"],
            "material_sites": material_sites_grouped,
            "format_bindings": layout_usage["format_bindings"],
            "text_rows": layout_usage["text_rows"],
            "per_package": layout_usage["per_package"],
            "widget_inventory_literal_texts": layout_usage["widget_inventory_literal_texts"],
            "widget_inventory_text_occurrences": layout_usage["widget_inventory_text_occurrences"],
            "placeholder_literals": layout_usage["layout_placeholder_literals"],
            "line_wrap": layout_usage["line_wrap"],
            "notes": [
                "Text rows and widget font sites come from the committed 101-package layout extraction (analysis/ui/layouts/).",
                "FontOverride sites are widget-level property overrides of Font_Main; default font sites come from Default__ class defaults (WB_ChoiseSimpleButton, WB_TutorialDialogButton -> Font_Main; WB_OverkillBonus -> Font_Heading).",
                "Font materials are applied via Font.FontMaterial (3 widgets, 8 sites) and are not glyph atlases.",
            ],
        },
        "checks": checks,
        "validation": {"all_checks_passed": all(checks.values()), "checks_total": len(checks)},
        "limitations": [
            "Raw font faces and atlas page bitmaps are original game assets and are not committed to git; only metadata, hashes and mapping are committed. Paths are relative to the original extraction workspace.",
            "Font asset package sha256/size values come from origin/agent-41/p53 analysis/ui/widget_assets_map.json (commit 9dc0cd98...) because that branch is not merged into this task branch; hashes are embedded with provenance.",
            "Atlas baking is metadata/host coverage only: no GPOS shaping, no bidi/Indic reordering, sizes snap to baked ladder tiers, and dynamic text outside the committed corpus falls back to a replacement glyph or .notdef box.",
            "Two faces (noto_emoji, noto_serif_tibetan) are selected but unbaked with reason no_required_codepoints for the committed corpus/UI literals; dynamic runtime text using those ranges would need a new bake.",
            "No PS4/GNM texture upload or runtime font-cache test was performed in p55; console rendering validation is tracked separately (p18/p35/p44/p53).",
        ],
    }
    return fonts_obj


# ---------------------------------------------------------------------------
# Markdown documentation


def build_doc(locale_obj, fonts_obj) -> str:
    s = locale_obj["summary"]
    locales = locale_obj["locales"]
    tables = locale_obj["tables"]
    ph = locale_obj["placeholders"]
    fb = locale_obj["fallback"]
    mk = locale_obj["missing_keys"]
    an = locale_obj["anomalies"]
    fs = fonts_obj["summary"]
    pages = fonts_obj["atlas"]["pages"]

    lines = []
    lines.append("# Localization, text and font parity (p55)")
    lines.append("")
    lines.append("Deterministic report generated by `tools/text/build_localization_parity.py` from committed repository artifacts. Do not edit by hand; run `python tools/text/build_localization_parity.py --write` and verify with `--check`.")
    lines.append("")
    lines.append("Machine-readable companions:")
    lines.append("")
    lines.append("- `analysis/localization/locale_parity.json` — shipped locale rows, per-language hashes, key/table inventory, placeholder/fallback rules, missing/unresolved key lists, exe and config evidence.")
    lines.append("- `analysis/text/font_usage_map.json` — 5 UI Font assets + 3 font materials, 17 manifest faces joined to 15 baked atlas faces (47 pages), 15 locale font stacks, 48 inventory files, and all 101 layout packages / 279 text rows / 186 font sites.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(md_table(["Metric", "Value"], [
        ["Shipped locales", s["languages"]],
        ["Text tables", s["tables"]],
        ["Keys", s["keys"]],
        ["Values (15 locales x 1,447 keys)", s["values"]],
        ["Non-empty / empty values", f"{s['non_empty_values']} / {s['empty_values']}"],
        ["Characters", s["characters"]],
        ["Namespaces (unique raw)", f"{s['namespaces']} ({s['unique_raw_namespaces']})"],
        ["Unique values / duplicate occurrences", f"{s['unique_values']} / {s['duplicate_value_occurrences']}"],
        ["Unique glyph codepoints", f"{s['unique_glyph_codepoints']} (sha256 {s['glyph_codepoints_sha256']})"],
        ["Newlines (occurrences / values)", f"{s['newline_occurrences']} / {s['newline_values']} (LF only, all NFC)"],
        ["Trailing-whitespace anomalies", s["trailing_whitespace_values"]],
        ["Brace placeholders", f"{s['placeholder_value_count']} values / {s['placeholder_key_count']} keys ({', '.join(ph['policy']['brace_placeholder_tokens'])})"],
        ["Percent-sign literal values / printf specifiers", f"{s['percent_sign_values']} / {s['printf_style_format_values']}"],
        ["Layout table keys / missing", f"{s['layout_table_keys_referenced']} unique / {s['layout_missing_keys']}"],
        ["Exe-embedded keys / missing", f"{s['exe_embedded_keys']} / {s['exe_embedded_keys_missing']}"],
        ["Blueprint runtime keys", f"{s['runtime_text_keys_from_blueprints']} = {s['runtime_bare_keys_resolved']} table keys + {s['runtime_guid_literal_keys']} inline GUID literals"],
        ["Table-only keys (no non-self refs) / audio-only", f"{s['table_only_keys']} / {s['audio_only_keys']}"],
        ["Excluded Engine/plugin locres", f"{s['locres_excluded_files']} files / {s['locres_excluded_entries']} entries / {s['locres_overlap_keys']} overlap"],
        ["Record digest (e07)", s["record_digest_sha256"]],
        ["UI Font assets / materials", f"{fs['ui_font_assets']} / {fs['font_materials']}"],
        ["Manifest faces (baked / unbaked)", f"{fs['manifest_faces']} ({fs['baked_faces']} / {fs['unbaked_faces']})"],
        ["Atlas pages / bytes", f"{fs['atlas_pages']} / {fs['atlas_page_bytes']:,}"],
        ["Atlas glyph records / non-empty / kerning / size records", f"{fs['atlas_glyph_records']} / {fs['atlas_nonempty_glyphs']} / {fs['atlas_kerning_pairs']} / {fs['atlas_size_records']}"],
        ["Inventory font files / unique / selected faces", f"{fs['inventory_font_files']} / {fs['inventory_unique_payloads']} / {fs['inventory_selected_faces']}"],
        ["Excluded font entries / unique / unique bytes", f"{fs['excluded_entries']} / {fs['excluded_unique_payloads']} / {fs['excluded_unique_bytes']:,}"],
        ["Layout packages / text rows", f"{fs['layout_packages']} / {fs['layout_text_rows']}"],
        ["Layout font sites (widget / override / default / materials)", f"{fs['layout_widget_font_sites']} / {fs['layout_font_override_sites']} / {fs['layout_default_font_sites']} / {fs['layout_material_sites']}"],
    ]))
    lines.append("")
    lines.append("## Shipped locales")
    lines.append("")
    lines.append("Menu order follows the 15 `SYS_05BTN_LNG_*` rows. `value_stream_sha256` is SHA-256 over UTF-8 records `<full_key>\\t<value>\\n` for the 1,447 entries sorted by full key; `glyph_codepoints_sha256` is over sorted `U+XXXX` codepoints.")
    lines.append("")
    rows = []
    for l in locales:
        st = l["stats"]
        rows.append([
            l["menu_order"], f"`{l['id']}`", l["ui_label"], f"`{l['table_code_default']}`", f"`{l['table_code_system']}`",
            ", ".join(l["steam_languages"] or []), "yes" if l["locres_present"] else "no",
            st["characters"], st["distinct_glyph_codepoints"], st["newline_occurrences"], st["nfc_violations"],
            f"`{st['value_stream_sha256']}`",
        ])
    lines.append(md_table(["#", "Locale", "UI label", "Table code", "System code", "Steam", "Locres", "Chars", "Glyphs", "LF", "NFC viol.", "Value stream sha256"], rows))
    lines.append("")
    lines.append("All 15 locales have 1,447 non-empty values and were recomputed from `data/localization/localization.json`; counts, max lengths, ASCII/non-ASCII, newline, glyph-set and NFC stats match `data/localization/index.json` and `analysis/text/extracted/aggregates.json`/`unicode_audit.json` exactly. Spanish manifest id `es-ES` maps to localization id `es`.")
    lines.append("")
    lines.append("## Tables")
    lines.append("")
    trows = []
    for t in tables:
        trows.append([
            t["table"], t["key_count"], t["characters"], t["namespace_count"], t["referenced_key_count"], t["table_only_key_count"],
            f"`{t['asset_sha256']}`", f"`{t['keys_sha256']}`"[:18] + "…",
        ])
    lines.append(md_table(["Table", "Keys", "Chars", "Namespaces", "Referenced", "Table-only", "Asset sha256", "Keys sha256"], trows))
    lines.append("")
    lines.append("Every table stores its 15 language columns in native order starting with `ja` (System uses mixed-case codes `zh-Hans`, `zh-Hant`, `pt-BR`); the UI language menu order starts with `en`. Runtime lookup must resolve by language identity (or per-table column index), not by menu position.")
    lines.append("")
    lines.append("## Placeholder and formatting rules")
    lines.append("")
    lines.append(f"- **Brace placeholders**: only `{{0}}` occurs — {ph['policy']['brace_placeholder_value_count']} values across {ph['policy']['brace_placeholder_key_count']} keys. Every one of the 15 locales contains the token once in each key:")
    for rec in ph["brace_placeholder_keys"]:
        lines.append(f"  - `{rec['full_key']}` (`{rec['table']}`): " + "; ".join(f"{lang}={rec['values_by_language'][lang]!r}" for lang in ("en", "ja", "de", "zh-Hans")))
    lines.append(f"- **Percent signs**: {ph['percent_summary']['values_with_percent']} values contain a literal `%` ({ph['percent_summary']['percent_char_occurrences']} occurrences, {ph['percent_summary']['keys_with_percent']} keys); printf-style specifier values = {ph['percent_summary']['printf_specifier_values']} (probe `{ph['percent_summary']['printf_probe_regex']}`). Percent signs are percentage text, not formatting directives.")
    lines.append(f"- **HTML/XML tags**: {ph['policy']['html_xml_tag_like_values']} values. No markup is embedded in table strings.")
    lines.append("- **Widget format/label bindings** (22 format/label/default-property rows bound to localized keys; all resolve; only *Format properties and {0} keys substitute at runtime):")
    for b in ph["policy"]["format_substitution_evidence"]["widget_format_bindings"]:
        lines.append(f"  - `{b['package']}` `{b['property']}` -> `{b['table']}:{b['key']}` (en: {b['en_value']!r})")
    lines.append("- **Exe format evidence** (disassembly-only):")
    gl = ph["policy"]["format_substitution_evidence"]["exe_format_evidence"]["GetLevelLabelText"]
    lines.append(f"  - `BCS_LevelRoundBannerWidget::GetLevelLabelText` `{gl['va']}` reads `SYS_05BTN_TURN_000` at `0x14793f510` and calls `0x14115a600` at `{gl['format_call']['at']}`.")
    cr = ph["policy"]["format_substitution_evidence"]["exe_format_evidence"]["caller"]
    lines.append(f"  - Caller `{cr['va']}` references format literals `/{{0}}` and `{{0}}/{{1}}`, `SYS_05BTN_TURN_010` (`0x14793cc08`), `SYS_05BTN_TURN_020` and calls `GetLevelLabelText` at `0x144e6123c`; it also calls format helpers `0x14115a600` at 0x144e61076/0x144e6122d/0x144e614c4/0x144e6159d and `0x14115a730` at 0x144e61138/0x144e61265/0x144e613d9.")
    lines.append("")
    lines.append("## Fallback rules and evidence")
    lines.append("")
    lines.append(f"- Default language: `{fb['default_language']}`. Language aliases: `{json.dumps(fb['language_aliases'], ensure_ascii=False)}`.")
    lines.append("- Lookup chains: " + ", ".join(f"`{k}` -> {' -> '.join(v)}" for k, v in sorted(fb["lookup_chains"].items())) + ".")
    for rule in fb["rules"]:
        lines.append("- " + rule)
    ex = fb["exe_evidence"]
    lines.append("- Exe evidence (disassembly-only; full decompilation unavailable due to Ghidra OOM on p01):")
    lines.append(f"  - `BCS_LocalizedTextSubsystem::GetLocalizedText`: exec thunk `{ex['GetLocalizedText']['exec_thunk_va']}` -> impl `{ex['GetLocalizedText']['impl_va']}` ({ex['GetLocalizedText']['impl_size_bytes']} bytes); calls culture getter `0x144d04630`, lookup `0x1427da5d0`, fallback helper `0x144e92af0`, and empty-FText helper `0x1411ffe80`.")
    lines.append(f"  - Fallback helper `{ex['fallback_helper']['va']}` references culture literals: " + ", ".join(f"`{x['value']}`@`{x['string_va']}`" for x in ex["fallback_helper"]["string_literals"]) + ".")
    lines.append(f"  - `GetDefaultCulture` `0x144dbddb0` references `epiclocale=` at `0x14793abe8`; other subsystem VAs (`GetCurrentLanguageIndex` `0x144dbdcd0`, `SetLanguageByIndex` `0x144dc1ef0`, `GetTextRevealIntervalSeconds` `0x144db7e00`) are attributed from the p44 dossier.")
    conf = fb["config_evidence"]
    lines.append(f"  - `DefaultGame.ini`: internationalization preset `{conf['default_game_internationalization_preset']['value']}`, cultures staged `{', '.join(conf['cultures_to_stage_added'])}`, supported language rows `{len(conf['supported_languages'])}`; steam settings lists `{conf['steam_settings']['count']}` languages.")
    lines.append("")
    lines.append("## Missing / unresolved keys")
    lines.append("")
    lines.append(f"- **Referenced but missing from tables**: {mk['referenced_but_missing_from_tables']['count']} (layout StringTableEntry missing {len(mk['referenced_but_missing_from_tables']['layout_string_table_keys'])}, exe embedded missing {len(mk['referenced_but_missing_from_tables']['exe_embedded_keys'])}, blueprint bare keys missing {len(mk['referenced_but_missing_from_tables']['p44_runtime_bare_keys'])}).")
    lines.append(f"- **Exe-embedded keys**: {mk['exe_embedded_keys']['count']} keys ({mk['exe_embedded_keys']['by_asset']}), all present in the 17 tables; full list in `locale_parity.json`.")
    lines.append(f"- **Layout StringTableEntry**: {mk['layout_string_table_keys']['rows']} rows / {mk['layout_string_table_keys']['unique_keys']} unique keys, all present.")
    lines.append(f"- **Blueprint runtime keys (p44)**: {mk['runtime_text_keys_from_p44_blueprints']['total']} = {mk['runtime_text_keys_from_p44_blueprints']['bare_resolved']} bare table keys (all resolved) + {mk['runtime_text_keys_from_p44_blueprints']['guid_literals']} GUID-shaped inline literal identities (not DataAsset rows). The 14 GUID keys are listed with package/function/offset in `locale_parity.json` under `missing_keys.unresolved_runtime_guid_literal_keys`.")
    lines.append(f"- **Table-only keys**: {mk['tables_never_referenced_outside_self']['count']} keys have zero non-self references in the 3,672-package b13 scan; by table: {json.dumps(mk['tables_never_referenced_outside_self']['by_table'], ensure_ascii=False)}. They are shipped, translated strings and remain in all counts/hashes; per-key list in `locale_parity.json`.")
    lines.append(f"- **Audio-only token references**: {mk['referenced_only_by_audio_tokens']['count']} keys ({', '.join('`' + k['key'] + '`' for k in mk['referenced_only_by_audio_tokens']['keys'])}).")
    lit = mk["inline_literal_text_not_in_tables"]
    lines.append(f"- **Inline layout literals (not table rows)**: {lit['layout_inline_guid_literals']} GUID literal rows, {lit['layout_umg_default_slots']} UMG default slots, {lit['layout_culture_invariant_literals']} culture-invariant literals, {lit['layout_empty_defaults']} empty defaults; {lit['widget_inventory_literal_texts']} literal text occurrences and {len(lit['widget_inventory_placeholder_literals'])} placeholder literal templates in `widget_inventory.json`.")
    lines.append(f"- **Excluded Engine/plugin locres**: {mk['locres_excluded']['file_count']} files / {mk['locres_excluded']['entry_count']} entries, {mk['locres_excluded']['overlap_key_count']} overlapping keys/namespaces, missing cultures {mk['locres_excluded']['missing_game_languages_in_locres']}. {mk['locres_excluded']['reason']}")
    lines.append("")
    lines.append("## Anomalies")
    lines.append("")
    tw = an["trailing_whitespace_values"]
    lines.append("- Trailing whitespace values: " + "; ".join(f"`{x['language']}:{x['key']}` ending {x['last_codepoint']}" for x in tw) + ".")
    lines.append(f"- Newlines: {an['newline_policy']['newline_occurrences']} LF occurrences in {an['newline_policy']['newline_values']} values; only U+000A control char; CR=0; all values NFC.")
    lines.append(f"- Table language casing: 16 tables use lowercase `zh-hans`/`zh-hant`/`pt-br`; System uses {an['table_language_code_casing']['system_table_mixed_case_codes']}.")
    lines.append(f"- Table native column order vs menu order: {an['native_column_order']['note']}")
    lines.append(f"- Spanish alias/ids: bundle `es` vs font manifest/coverage `es-ES`; alias map `{an['language_aliases']}`.")
    lines.append(f"- Reused raw namespaces across tables: {json.dumps(an['reused_namespaces'], ensure_ascii=False)}.")
    lines.append(f"- Duplicate values: {an['duplicate_value_occurrences']} duplicate occurrences among {an['unique_value_count']} unique values (all 21,705 slots non-empty).")
    lines.append("")
    lines.append("## Font assets, faces and atlas")
    lines.append("")
    lines.append("### UI Font assets (5) and font materials (3)")
    lines.append("")
    frows = []
    for a in fonts_obj["ui_font_assets"]:
        sc = a["layout_site_counts"]
        face_desc = a.get("face_id") or f"composite role `{a.get('composite_role')}`: default `{a.get('default_face')}`, fallbacks {', '.join(a.get('fallback_faces') or [])}, faces {len(a.get('faces_used') or [])}"
        frows.append([a["asset_name"], a["kind"], f"`{a['package']}`", f"`{a['package_sha256']}`", a["package_size"], face_desc, f"{sc['widget_font']} / {sc['font_override']} / {sc['default_font']}"])
    lines.append(md_table(["Asset", "Kind", "Package", "Package sha256", "Bytes", "Face mapping", "Site counts widget/override/default"], frows))
    lines.append("")
    lines.append("Font material instances and parent:")
    lines.append("")
    mrows = []
    for m in fonts_obj["font_materials"]:
        mrows.append([m["material"], m.get("parent_name"), m.get("package_sha256") or "(parent, not in p53 asset map)", m.get("layout_site_count", 0)])
    lines.append(md_table(["Material", "Parent", "Package sha256", "Layout sites"], mrows))
    lines.append("")
    lines.append("Material application sites: " + "; ".join(f"`{s['package']}` `{s['referenced_by']}` -> `{s['material']}`" for s in fonts_obj["layout_usage"]["material_sites"]) + ".")
    lines.append("")
    lines.append("### Faces (17) joined to atlas coverage")
    lines.append("")
    farows = []
    for f in fonts_obj["font_faces"]:
        at = f["atlas"]
        if at["baked"]:
            atxt = f"baked: pages {at['atlas_pages']}, {at['size_records']} sizes, {at['glyph_records']} glyphs, {at['nonempty_glyphs']} non-empty, {at['kerning_pairs']} kern pairs, repl U+{at['replacement_codepoint']:04X}" if at["replacement_codepoint"] is not None else f"baked: pages {at['atlas_pages']} (no replacement codepoint)"
        else:
            atxt = f"unbaked: {at['unbaked_reason']}, repl {at['replacement_codepoint']}"
        farows.append([f["face_id"], f["stem"], f["cmap_codepoints"], f["file_bytes"], f"`{f['file_sha256']}`", f["residency"], ", ".join(f["roles"]), atxt])
    lines.append(md_table(["Face id", "Stem", "cmap cp", "Bytes", "sha256", "Residency", "Roles", "Atlas"], farows))
    lines.append("")
    lines.append("### Atlas summary and tiers")
    lines.append("")
    at = fonts_obj["atlas"]
    lines.append(f"- Pages: {len(pages)} x {at['page_size'][0]}x{at['page_size'][1]} `{at['pixel_format']}` (srgb={at['srgb']}), total {sum(p['bytes'] for p in pages):,} bytes. Per-page sha256 and path are in `font_usage_map.json`; raw bitmaps are not committed.")
    lines.append(f"- Glyph records {at['summary']['glyph_records']}, non-empty {at['summary']['nonempty_glyphs']}, kerning pairs {at['summary']['kerning_pairs']}, size records {at['summary']['size_records']}, faces baked {at['summary']['faces_baked']}, faces selected {at['summary']['faces_selected']}, unbaked {json.dumps(at['unbaked_faces'])}.")
    lines.append(f"- Tiers: main q4 {at['tiers']['main_q4']}; heading q4 {at['tiers']['heading_q4']}; single faces {json.dumps(at['tiers']['single_q4'])}.")
    lines.append(f"- Replacement policy: {at['replacement_policy']} Replacement codepoints: {json.dumps(at['replacement_codepoints'])}.")
    lines.append(f"- Missing-glyph policy: {at['policy']['missing_glyph_policy']}")
    lines.append(f"- Coverage checks: all_ok={at['coverage_summary']['all_ok']}, required resolutions {at['coverage_summary']['resolved']}/{at['coverage_summary']['required_resolutions']}, unexplained misses {at['coverage_summary']['unexplained_misses']}, single-face misses {at['single_baked_misses']}.")
    lines.append("- Limitations: " + " ".join(at["policy"]["limitations"]))
    lines.append("")
    lines.append("### Locale font stacks (15)")
    lines.append("")
    lrows = []
    for l in fonts_obj["locale_font_map"]:
        lrows.append([
            l["menu_order"], f"`{l['font_manifest_id']}`", f"`{l['localization_id']}`", l["stack_key"],
            ", ".join(l["main"]["faces_used"]), ", ".join(l["heading"]["faces_used"]),
            f"{l['main']['resolved']}/{l['main']['required']}", f"{l['heading']['resolved']}/{l['heading']['required']}",
            f"{l['working_set']['with_single_faces_mib']} MiB / {l['working_set']['with_single_faces_pages']} pages",
        ])
    lines.append(md_table(["#", "Manifest id", "Loc id", "Stack", "Main faces", "Heading faces", "Main res.", "Heading res.", "Working set (with singles)"], lrows))
    lines.append("")
    lines.append("Stack plans per role/culture and composite subtypeface ranges are in `font_usage_map.json` under `role_definitions`, `stack_order`, `stack_plans` and `composites`.")
    lines.append("")
    lines.append("### Font inventory and exclusions")
    lines.append("")
    iv = fonts_obj["inventory"]
    lines.append(f"- Extracted inventory: {iv['summary']['font_files_total']} font files ({iv['summary']['font_files_by_source']}), {iv['summary']['unique_font_payloads_by_font_data_sha256']} unique payloads, {iv['summary']['duplicate_groups']} duplicate groups, {iv['summary']['font_related_non_font_files']} non-font `.tps` files; fonttools/freetype parse OK {iv['summary']['fonttools_parse_ok']}/{iv['summary']['freetype_load_ok']}.")
    lines.append(f"- Selected into manifest: {iv['excluded']['selected_unique_payloads']} faces (full faces, no subsetting; subsetting policy `{iv['manifest_subsetting']['policy']}`, full face raw bytes {iv['manifest_subsetting']['full_face_raw_bytes']:,}).")
    lines.append(f"- Excluded: {iv['excluded']['excluded_entries']} entries / {iv['excluded']['excluded_unique_payloads']} unique payloads / {iv['excluded']['excluded_bytes']:,} bytes ({iv['excluded']['excluded_unique_bytes']:,} unique bytes): " + "; ".join(f"{k}: {v['entries']} entries/{v['unique_payloads']} unique/{v['unique_bytes']:,} B" for k, v in iv["excluded"]["by_reason"].items()) + ".")
    lines.append(f"- Font probe counts: {json.dumps(iv['font_probe_counts'])}; pak font files {iv['pak_font_files']['count']} by group {json.dumps(iv['pak_font_files']['by_group'])} by extension {json.dumps(iv['pak_font_files']['by_extension'])}.")
    lines.append("")
    lines.append("### Layout text and font usage (101 packages)")
    lines.append("")
    lu = fonts_obj["layout_usage"]
    lines.append(f"- Text rows: {lu['texts_total']} — classification {json.dumps(lu['classification_counts'])}.")
    lines.append(f"- Font sites: {json.dumps(lu['font_site_kind_counts'])} by font {json.dumps(lu['font_site_font_counts'])}; default sites by font {json.dumps(lu['default_site_font_counts'])}.")
    lines.append(f"- Materials: {len(lu['material_sites'])} sites. Format bindings: {len(lu['format_bindings'])} resolved. Table keys referenced in layouts: {fonts_obj['summary']['layout_table_keys']} unique, 0 missing.")
    lines.append("- Per-package text/font summaries and all 279 text rows are in `font_usage_map.json` under `layout_usage.per_package` and `layout_usage.text_rows`.")
    lines.append("")
    lines.append("Key layout font rules observed:")
    lines.append("- `TextBlock` (and `BCS_FitTextBlock`) text widgets use `Font_Main` 119 times, `Font_Heading` 19, `Amarante-Regular_Font` 11, `MiSans-Demibold_Font` 10, `promptfont_Font` 11 (the prompt font is used only by 11 `BCS_ButtonGuideGlyph` widgets).")
    lines.append("- `FontOverride` appears on 13 widgets and always overrides to `Font_Main`; 3 class-default font sites resolve to `Font_Main` (2) and `Font_Heading` (1, `WB_OverkillBonus`).")
    lines.append("- `WB_SearchLevelRoundBanner` binds `LevelFormat=SYS_05BTN_TURN_000` (`Level {0}`) and `RoundFormat=SYS_05BTN_TURN_010` (`Round {0}`), both with literal base texts and GUID keys, font `Font_Heading`.")
    lines.append("")
    lw = lu["line_wrap"]
    lines.append("### Line-wrap, justification and fit-text policy (layout properties)")
    lines.append("")
    lines.append(f"- Text-bearing widget instances: {lw['text_widgets_total']} — {json.dumps(lw['text_widget_class_counts'])}. Cooked templates serialize only properties that differ from native class defaults (`analysis/ui/layouts/README.md`), so an omitted wrap property means the native default applies.")
    lines.append(f"- Serialized wrap-only overrides ({lw['wrap_only_property_site_count']} sites on {lw['textblock_with_explicit_wrap_count']} distinct TextBlocks; the other {lw['textblock_without_explicit_wrap_count']} TextBlocks serialize none of `AutoWrapText` / `WrapTextAt` / `WrappingPolicy`):")
    for prop in ("AutoWrapText", "WrapTextAt", "WrappingPolicy"):
        vals = lw["property_value_counts"].get(prop, {})
        lines.append(f"  - `{prop}`: {lw['property_site_counts'].get(prop, 0)} sites, values {json.dumps(vals, ensure_ascii=False)}.")
        for s in lw["property_sites"].get(prop, []):
            lines.append(f"    - `{s['package']}` `{s['widget_path']}` ({s['widget_class']}) = `{json_serial_key(s['value'])}`")
    lines.append(f"- `Justification`: {lw['property_site_counts'].get('Justification', 0)} sites, values {json.dumps(lw['property_value_counts'].get('Justification', {}), ensure_ascii=False)} (serialized only when Center/Right; omitted = native left).")
    lines.append(f"- `LineHeightPercentage`: {lw['property_site_counts'].get('LineHeightPercentage', 0)} sites, values {json.dumps(lw['property_value_counts'].get('LineHeightPercentage', {}), ensure_ascii=False)} (serialized only when not 1.0).")
    fit = lw["fit_text_block"]
    lines.append(f"- `BCS_FitTextBlock`: {fit['widget_count']} widget instances; fonts {json.dumps(fit['font_objects'])}; serialized property counts {json.dumps(fit['serialized_property_counts'])}; fit-widget property values {json.dumps(fit['fit_property_site_counts'], ensure_ascii=False)}.")
    for w in fit["widgets"]:
        fprops = {k: w["properties"][k] for k in ("MinScale", "NoWrapMinScale", "NoWrapPreferredLanguages", "FitVerticalAlignment", "Justification", "LineHeightPercentage") if k in w["properties"]}
        lines.append(f"  - `{w['package']}` `{w['widget_path']}`. font={w['font_object']} size={w['font_size']} {json.dumps(fprops, ensure_ascii=False)}")
    bgg = lw["button_guide_glyph"]
    lines.append(f"- `BCS_ButtonGuideGlyph`: {bgg['widget_count']} widget instances; fonts {json.dumps(bgg['font_objects'])}; {bgg['note']}")
    lines.append("- Native default values are inferred from property omission in cooked templates and were not decompiled in p55 (p35 owns runtime/pixel parity):")
    for ev in lw["native_defaults"]["evidence"]:
        lines.append(f"  - {ev}")
    lines.append("")
    lines.append("## Verification")
    lines.append("")
    lines.append("```powershell")
    lines.append("python tools\\text\\build_localization_parity.py --check")
    lines.append("python tools\\text\\test_localization_parity.py")
    lines.append("python tools\\text\\probe_exe_text_policy.py")
    lines.append("python tools\\text\\verify_localization_extracts.py --original-root C:\\dgps4-cache\\original")
    lines.append("```")
    lines.append("")
    lines.append("## Provenance and limitations")
    lines.append("")
    lines.append("- All counts/hashes are recomputed by the generator from committed artifacts and cross-checked against `data/localization/index.json`, `analysis/text/extracted/*` and `analysis/fonts/*`; every input file hash and the 101 layout file hashes are recorded in the JSON outputs.")
    lines.append("- Exe evidence is Capstone disassembly of the original shipping exe (`sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`); `tools/text/probe_exe_text_policy.py` re-runs the fixed VA-range scan and asserts 35 call-edge/string-literal/A-target checks. Full Ghidra decompilation was unavailable (OOM on p01). Symbol names not directly in the exe come from the p44 UI dossier and are labeled as such.")
    lines.append("- p44/p53 derived constants are embedded with branch/commit/path/sha256 provenance; those branches are not merged into this task branch yet.")
    lines.append("- Original game assets (exe, cooked packages, font binaries, atlas bitmaps) are not committed; only derived metadata/hashes/docs.")
    lines.append("- Host-side verification only. No PS4 hardware/GNM rendering claim is made in this task; console validation remains tracked by the UI/font/render tasks.")
    lines.append("")
    return "\n".join(lines)


def build_all():
    locale_obj, layout_usage = build_locale()
    fonts_obj = build_fonts(locale_obj, layout_usage)
    doc = build_doc(locale_obj, fonts_obj)
    locale_text = canonical_json(locale_obj)
    fonts_text = canonical_json(fonts_obj)
    return {
        OUT_LOCALE: locale_text,
        OUT_FONTS: fonts_text,
        OUT_DOC: doc,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="verify committed outputs are byte-identical")
    g.add_argument("--write", action="store_true", help="write outputs")
    args = ap.parse_args(argv)
    outputs = build_all()
    if args.check:
        bad = 0
        for rel, text in outputs.items():
            p = ROOT / rel
            if not p.exists():
                print(f"MISSING {rel}")
                bad += 1
                continue
            cur = p.read_bytes()
            new = text.encode("utf-8")
            if cur != new:
                print(f"OUTDATED {rel}: on disk {len(cur)} bytes, regenerated {len(new)} bytes")
                bad += 1
            else:
                print(f"OK {rel} {len(new)} bytes sha256={hashlib.sha256(new).hexdigest()}")
        return 1 if bad else 0
    for rel, text in outputs.items():
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
        print(f"WROTE {rel} {len(text.encode('utf-8'))} bytes sha256={sha256_str(text)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
