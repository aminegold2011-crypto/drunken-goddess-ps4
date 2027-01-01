#!/usr/bin/env python3
"""Tests for tools/save/dgrs_to_bcs_migrate.py (fix10 helper, agent-35).

Covers the standalone legacy PS4 DGRS -> original BCS GVAS/INI save migrator:
valid migration (v19 default + v3 compat), mapping/loss/warning report shape,
challenge separate/merged modes, nested PS4 legacy layout, Settings v1/v2 and
Profile schema v1/v2 compatibility, corrupt/newer DGRS refusal, legacy payload
validation errors, output conflict/overwrite behavior, unmigrated legacy file
reporting, CLI exit codes/report writing, and deterministic output.

Run from repo root::

    python -m unittest discover -s tests/gameplay -p "test_dgrs_to_bcs_migrate.py" -v
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATOR_PATH = REPO_ROOT / "tools" / "save" / "dgrs_to_bcs_migrate.py"
CODEC_DIR = REPO_ROOT / "tools" / "gameplay"
if str(CODEC_DIR) not in sys.path:
    sys.path.insert(0, str(CODEC_DIR))

import bcs_save_codec as codec  # noqa: E402

_spec = importlib.util.spec_from_file_location("dgrs_to_bcs_migrate_under_test",
                                               MIGRATOR_PATH)
mig = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mig
_spec.loader.exec_module(mig)

DGRS_HEADER = struct.Struct("<4sHHII32s")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_dgrs(payload: dict) -> bytes:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")
    return raw_dgrs(body)


def raw_dgrs(body: bytes, *, magic: bytes = b"DGRS", env_version: int = 1,
             encoding: int = 1, length: int | None = None,
             crc: int | None = None, sha: bytes | None = None) -> bytes:
    payload_len = len(body) if length is None else length
    stored_crc = (zlib.crc32(body) & 0xFFFFFFFF) if crc is None else crc
    stored_sha = hashlib.sha256(body).digest() if sha is None else sha
    return DGRS_HEADER.pack(magic, env_version, encoding, payload_len,
                            stored_crc, stored_sha) + body


PROFILE = {
    "schemaVersion": 2,
    "lastSavedTime": "2027-01-01T03:17:34.664Z",
    "clearRoundIndex": 3,
    "unlockedDrinkIDs": ["1", "2", 3, "x", 4],
    "currentSkillItemIDs": [10, "20"],
    "achievedEndingIDs": ["100", "200"],
    "endingIDsReachedThisRun": ["1", "2"],
    "acquiredTipIDs": ["TipA", "TipB"],
    "readTipIDs": ["TipB", "TipC"],
    "seenPaintingIDs": ["P1", "P2"],
    "ownedKeyItemIDs": ["Key1", "Key2"],
    "everAcquiredKeyItemIDs": ["Key1", "Key2", "Key3"],
    "pendingNextRoundSoulIDs": ["Soul1", "Soul2"],
    "recentAcquiredSoulIDs": ["Soul2", "Soul3"],
    "acquiredSoulCounts": {"Soul1": 2, "Soul2": 5},
    "eachRoundWinCounts": {"1": 1, "2": 2, "10": 3, "bad": 1},
    "bHasSeenFamRuleSuggest": True,
    "bHasSeenDrinkDeckHelp": True,
    "bHasSeenFirstPlayHelp": False,
    "bHasSeenLevelHelp": True,
    "bHasSeenFamTrickHelp": False,
    "bHasAcquiredRabbitMemo": True,
    "bHasPressedChallengeButton": True,
    "oneNightCount": 5,
    "coins": 1234,
    "playerLevel": 7,
    "totalXP": 8910,
    "runAlcoholConsumed": 12.75,
    "gameLevel": 4,
    "levelWinCount": 9,
    "skillItemRanks": {"10": 1, "20": 3},
    "seenSkillRanks": {"10": 1, "20": 2},
    "bHasWonAgainstFam": True,
    "bBarDrinkBonusPending": True,
    "bFamRoomMorningTalkPending": False,
    "bFamInRoom": True,
    "search": {
        "bInProgress": True,
        "bWin": False,
        "playerAlcohol": 45.9,
        "famAlcohol": 12.0,
        "remainingSearchCount": 2,
        "maxSearchCount": 5,
        "lockDrink": "Mojito",
        "bResetGlassLocation": True,
        "soulAssignments": [
            {"spotID": "Bar1", "soulID": "Soul1"},
            {"spotID": "Bar2", "soulID": "Soul2"},
            {"spotID": "Bar3"},
        ],
        "rabbitSpotName": "SpotA",
        "bRabbitFound": True,
        "rabbitAssignments": [
            {"spotName": "SpotA", "memoID": "Memo1", "bFaceDown": True},
            {"spotName": "SpotB", "memoID": "Memo2", "bFaceDown": False},
        ],
        "bFamRoomDocumentsRead": True,
        "bBarDrinkUsed": True,
    },
}

CHALLENGE = {
    "schemaVersion": 1,
    "lastSavedTime": "2027-01-01T03:17:34.664Z",
    "maxStartedInternalLevel": 5,
    "battleRound": 2,
    "battleUsesLevel4": True,
    "bgmGameLevel": 3,
}

SYSTEM = {
    "schemaVersion": 1,
    "language": "en",
    "noLanguageSelect": False,
    "bootFlowPlayed": True,
    "lastWindowTitle": "Drunken Goddess Reflux",
}

SETTINGS_V2 = {
    "schemaVersion": 2,
    "textSpeedType": "Fast",
    "soundVolumeMaster": 80,
    "soundVolumeBGM": 70,
    "soundVolumeSE": 60,
    "soundVolumeVoice": 90,
    "lookSensitivityMouse": 2.5,
    "lookSensitivityGamepad": 1.75,
    "bSpecialScreenEffect": True,
    "searchFieldOfView": 95.5,
    "searchMoveSpeedPercent": 110.0,
    "bInvertLookYMouse": True,
    "bInvertLookYGamepad": False,
    "moveKeyPreset": 0,
    "borderlessRenderResolution": "1080p",
    "dialogueTextSpeedScale": 1.25,
    "bDialogueIgnoreUserTextSpeed": False,
    "bBacchusDefaultsApplied": True,
    "bMoveKeyPresetInitialized": True,
    "keyMappings": [{"fromKey": "W", "keyA": "Up", "keyB": "Z"}],
    "keySwaps": [{"keyA": "A", "keyB": "B"}],
    "autoSelectLayoutKeys": True,
    "frameRateIndex": 2,
    "windowModeIndex": 1,
    "qualityIndex": 3,
    "resolutionSizeX": 1920,
    "resolutionSizeY": 1080,
    "lastUserConfirmedResolutionSizeX": 1920,
    "lastUserConfirmedResolutionSizeY": 1080,
    "preferredFullscreenMode": 0,
    "frameRateLimit": 60.0,
    "bUseVSync": True,
    "audioQualityLevel": 2,
    "bUseDynamicResolution": False,
    "lastCPUBenchmarkResult": 123.456789,
    "lastGPUBenchmarkResult": -4.5,
    "language": "en",
}

SETTINGS_V1 = {
    "schemaVersion": 1,
    "audio": {
        "master_volume": 0.8,
        "bgm_volume": 0.65,
        "se_volume": 0.8,
        "voice_volume": 0.9,
        "muted": False,
    },
    "display": {
        "width": 1280,
        "height": 720,
        "fullscreen": False,
        "vsync": False,
        "brightness": 1.0,
        "ui_scale": 1.0,
    },
    "input": {
        "mouse_sensitivity": 2.5,
        "gamepad_sensitivity": 1.75,
        "invert_y": True,
        "vibration": True,
        "layout": "default",
        "remaps": {"W": "Z"},
    },
    "language": {
        "language": "JA",
        "subtitles": True,
        "text_speed": 1.5,
    },
}


def write_legacy(root: Path, files: dict[str, dict | bytes], *,
                 nested: bool = False) -> None:
    for key, value in files.items():
        data = value if isinstance(value, bytes) else encode_dgrs(value)
        if key == "settings":
            rel = "save/config/settings.sav" if nested else "config/settings.sav"
        else:
            rel = f"save/save/{key}.sav" if nested else f"save/{key}.sav"
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def full_tree() -> dict[str, dict]:
    return {
        "profile": copy.deepcopy(PROFILE),
        "challenge": copy.deepcopy(CHALLENGE),
        "system": copy.deepcopy(SYSTEM),
        "settings": copy.deepcopy(SETTINGS_V2),
    }


def typed_file(path: Path) -> codec.TypedFile:
    return mig.parse_bcs_typed_any_version(path.read_bytes())


class DgrsToBcsMigrateTests(unittest.TestCase):
    maxDiff = None

    # -- success paths ------------------------------------------------------

    def test_full_migration_defaults_v19(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            report = mig.migrate(root, out)
            d = report.as_dict()

            self.assertEqual(d["status"], "ok")
            self.assertIsNone(d["error"])
            self.assertEqual(d["schema"], "fix10-agent35-dgrs-to-bcs-migration/1")
            self.assertEqual(d["tool"], "tools/save/dgrs_to_bcs_migrate.py")
            self.assertEqual(d["options"], {
                "game_data_version": 19,
                "system_data_version": 1,
                "challenge_mode": "separate",
            })
            self.assertEqual(d["legacy_base"], ".")
            self.assertEqual(
                set(d["outputs"]),
                {"GameData.sav", "ChallengeData.sav", "SystemData.sav",
                 "GameUserSettings.ini"},
            )
            for name, meta in d["outputs"].items():
                data = (out / name).read_bytes()
                self.assertEqual(meta["size"], len(data), name)
                self.assertEqual(meta["sha256"], sha256(data), name)
            self.assertEqual(d["outputs"]["GameData.sav"]["class"], codec.CLASS_SAVEGAME)
            self.assertEqual(d["outputs"]["GameData.sav"]["save_data_version"], 19)
            self.assertEqual(d["outputs"]["ChallengeData.sav"]["class"], codec.CLASS_SAVEGAME)
            self.assertEqual(d["outputs"]["ChallengeData.sav"]["save_data_version"], 19)
            self.assertEqual(d["outputs"]["SystemData.sav"]["class"],
                             codec.CLASS_SYSTEM_SAVEGAME)
            self.assertEqual(d["outputs"]["SystemData.sav"]["save_data_version"], 1)
            self.assertEqual(d["outputs"]["GameUserSettings.ini"]["class"], "INI")
            self.assertIsNone(d["outputs"]["GameUserSettings.ini"]["save_data_version"])

            # Deterministic report counts for this fixture.
            self.assertEqual(d["counts"]["mappings"], 100)
            self.assertEqual(len(d["mappings"]), 100)
            self.assertEqual(d["counts"]["losses"], 17)
            self.assertEqual(len(d["losses"]), 17)
            self.assertEqual(d["counts"]["warnings"], 4)
            self.assertEqual(len(d["warnings"]), 4)
            self.assertEqual(d["counts"]["unmigrated_legacy_files"], 0)
            self.assertEqual(sum(d["counts"]["mapping_status"].values()), 100)
            for row in d["mappings"]:
                for field in ("scope", "source", "target", "status", "detail"):
                    self.assertIn(field, row)
            for name, meta in d["inputs"].items():
                self.assertTrue(meta["present"], name)
                self.assertEqual(meta["dgrs"]["envelope_version"], 1)
                self.assertEqual(meta["dgrs"]["encoding"], 1)
                self.assertEqual(meta["schema_version"],
                                 1 if name in ("challenge", "system") else 2)

            # Inputs cover all payload fields and all legacy bytes feed outputs.
            self.assertEqual(d["inputs"]["profile"]["schema_version"], 2)
            self.assertEqual(d["inputs"]["settings"]["schema_version"], 2)

            # --- GameData typed values (v19, original loader policy) ----------
            gd_bytes = (out / "GameData.sav").read_bytes()
            gd = typed_file(out / "GameData.sav")
            self.assertEqual(gd.class_name, codec.CLASS_SAVEGAME)
            self.assertEqual(gd.values["SaveDataVersion"], 19)
            self.assertEqual(mig.serialize_typed_file(gd), gd_bytes)
            self.assertFalse(gd.unknown_properties)
            g = gd.values
            self.assertEqual(g["ClearRoundIndex"], 3)
            self.assertEqual(g["UnlockedDrinkIDs"], [1, 2, 3, 4])
            self.assertEqual(g["CurrentSkillItemIDs"], [10, 20])
            self.assertEqual(g["AchievedEndingIDs"], [100, 200])
            self.assertEqual(g["EndingIDsReachedThisRun"], [1, 2])
            self.assertEqual(g["AcquiredTipIDs"], ["TipA", "TipB"])
            self.assertEqual(g["AcquiredSoulCounts"], {"Soul1": 2, "Soul2": 5})
            self.assertEqual(g["EachRoundWinCounts"], {1: 1, 2: 2, 10: 3})
            self.assertEqual(g["SkillItemRanks"], {10: 1, 20: 3})
            self.assertEqual(g["SeenSkillRanks"], {10: 1, 20: 2})
            self.assertEqual(g["OneNightCount"], 5)
            self.assertEqual(g["Coins"], 1234)
            self.assertEqual(g["PlayerLevel"], 7)
            self.assertEqual(g["GameLevel"], 4)
            self.assertEqual(g["TotalXP"], 8910)
            self.assertEqual(g["LevelWinCount"], 9)
            self.assertEqual(g["RunAlcoholConsumed"], 12)
            self.assertEqual(g["LastSavedTime"], 639343702546640000)
            self.assertTrue(g["bHasWonAgainstFam"])
            self.assertTrue(g["bBarDrinkBonusPending"])
            self.assertFalse(g["bFamRoomMorningTalkPending"])
            self.assertTrue(g["bFamInRoom"])
            search = g["SearchState"]
            self.assertIsInstance(search, codec.StructValue)
            sv = search.values
            self.assertTrue(sv["bInProgress"])
            self.assertFalse(sv["bWin"])
            self.assertEqual(sv["PlayerAlcohol"], 45)
            self.assertEqual(sv["FamAlcohol"], 12)
            self.assertEqual(sv["RemainingSearchCount"], 2)
            self.assertEqual(sv["MaxSearchCount"], 5)
            self.assertEqual(sv["RabbitSpotName"], "SpotA")
            self.assertTrue(sv["bRabbitFound"])
            self.assertEqual(len(sv["SoulAssignments"]), 2)
            self.assertEqual(sv["SoulAssignments"][0].values,
                             {"SpotName": "Bar1", "SoulID": "Soul1"})
            self.assertEqual(sv["SoulAssignments"][1].values,
                             {"SpotName": "Bar2", "SoulID": "Soul2"})
            self.assertEqual(len(sv["RabbitAssignments"]), 2)
            self.assertEqual(sv["RabbitAssignments"][0].values,
                             {"SpotName": "SpotA", "MemoID": "Memo1", "bFound": False})
            self.assertEqual(sv["RabbitAssignments"][1].values,
                             {"SpotName": "SpotB", "MemoID": "Memo2", "bFound": True})
            self.assertTrue(sv["bFamRoomDocumentsRead"])
            self.assertTrue(sv["bBarDrinkUsed"])
            # Separate challenge mode: GameData challenge fields stay default.
            self.assertEqual(g["ChallengeMaxStartedInternalLevel"], 1)
            self.assertEqual(g["ChallengeBattleRound"], 0)
            self.assertFalse(g["bChallengeBattleUsesLevel4"])
            self.assertEqual(g["ChallengeBGMGameLevel"], 0)
            # Owner-branch policy (agent-2, 0489f3df) removed the old host
            # codec cap 3: live SaveDataVersion 19 loads and re-saves byte-exact.
            g_tf = codec.load_typed(gd_bytes)
            self.assertEqual(g_tf.values["SaveDataVersion"], 19)
            self.assertEqual(codec.save_typed(g_tf), gd_bytes)

            # --- ChallengeData ------------------------------------------------
            cd_bytes = (out / "ChallengeData.sav").read_bytes()
            cd = typed_file(out / "ChallengeData.sav")
            self.assertEqual(cd.class_name, codec.CLASS_SAVEGAME)
            self.assertEqual(cd.values["SaveDataVersion"], 19)
            self.assertEqual(mig.serialize_typed_file(cd), cd_bytes)
            self.assertFalse(cd.unknown_properties)
            self.assertEqual(cd.values["ChallengeMaxStartedInternalLevel"], 5)
            self.assertEqual(cd.values["ChallengeBattleRound"], 2)
            self.assertTrue(cd.values["bChallengeBattleUsesLevel4"])
            self.assertEqual(cd.values["ChallengeBGMGameLevel"], 3)
            self.assertEqual(cd.values["LastSavedTime"], 0)
            cd_tf = codec.load_typed(cd_bytes)
            self.assertEqual(cd_tf.values["SaveDataVersion"], 19)
            self.assertEqual(codec.save_typed(cd_tf), cd_bytes)

            # --- SystemData ---------------------------------------------------
            sd = typed_file(out / "SystemData.sav")
            self.assertEqual(sd.class_name, codec.CLASS_SYSTEM_SAVEGAME)
            self.assertEqual(sd.values["SaveDataVersion"], 1)
            self.assertEqual(sd.values["CultureName"], "en")
            self.assertFalse(sd.unknown_properties)
            sd_data = (out / "SystemData.sav").read_bytes()
            self.assertEqual(codec.save_typed(codec.load_typed(sd_data)), sd_data)

            # --- GameUserSettings.ini -----------------------------------------
            ini_bytes = (out / "GameUserSettings.ini").read_bytes()
            self.assertFalse(ini_bytes.startswith(b"\xef\xbb\xbf"))
            self.assertTrue(ini_bytes.endswith(b"\r\n"))
            self.assertNotIn(b"\n", ini_bytes.replace(b"\r\n", b""))
            doc = codec.IniDocument.parse(ini_bytes)
            self.assertEqual(doc.section_names(),
                             [codec.INI_SETTINGS_SECTION_NAME,
                              mig.BCS_SUBSYSTEM_SECTION])
            self.assertEqual(
                doc.keys(codec.INI_SETTINGS_SECTION_NAME),
                list(codec.INI_OBSERVED_KEYS) + [
                    "bUseVSync", "bUseDynamicResolution", "ResolutionSizeX",
                    "ResolutionSizeY", "LastUserConfirmedResolutionSizeX",
                    "LastUserConfirmedResolutionSizeY", "FullscreenMode",
                    "LastConfirmedFullscreenMode", "PreferredFullscreenMode",
                    "AudioQualityLevel", "FrameRateLimit",
                    "LastCPUBenchmarkResult", "LastGPUBenchmarkResult",
                ],
            )
            parsed, unknown_keys = codec.settings_from_ini(doc)
            self.assertEqual(parsed["TextSpeedType"], "Fast")
            self.assertEqual(parsed["SoundVolumeMaster"], 80)
            self.assertEqual(parsed["SoundVolumeBGM"], 70)
            self.assertEqual(parsed["SoundVolumeSE"], 60)
            self.assertEqual(parsed["SoundVolumeVoice"], 90)
            self.assertEqual(parsed["LookSensitivityMouse"], 2)
            self.assertEqual(parsed["LookSensitivityGamepad"], 1)
            self.assertTrue(parsed["bSpecialScreenEffect"])
            self.assertEqual(parsed["SearchFieldOfView"], 95)
            self.assertEqual(parsed["SearchMoveSpeedPercent"], 110)
            self.assertTrue(parsed["bInvertLookYMouse"])
            self.assertFalse(parsed["bInvertLookYGamepad"])
            self.assertEqual(parsed["MoveKeyPreset"], "WASD")
            self.assertEqual(parsed["BorderlessRenderResolution"], (1920, 1080))
            self.assertTrue(parsed["bBacchusDefaultsApplied"])
            self.assertTrue(parsed["bMoveKeyPresetInitialized"])
            for gvas_only in codec.INI_GVAS_ONLY_KEYS:
                self.assertIsNone(doc.get(codec.INI_SETTINGS_SECTION_NAME, gvas_only))
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "bUseVSync"), "True")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "bUseDynamicResolution"),
                             "False")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "ResolutionSizeX"), "1920")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "ResolutionSizeY"), "1080")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastUserConfirmedResolutionSizeX"),
                "1920")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastUserConfirmedResolutionSizeY"),
                "1080")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "FullscreenMode"), "0")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastConfirmedFullscreenMode"), "0")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "PreferredFullscreenMode"), "0")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "AudioQualityLevel"), "2")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "FrameRateLimit"), "60.000000")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastCPUBenchmarkResult"),
                "123.456789")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastGPUBenchmarkResult"),
                "-4.500000")
            self.assertEqual(doc.get(mig.BCS_SUBSYSTEM_SECTION, "LastWindowTitle"),
                             "Drunken Goddess Reflux")
            self.assertEqual(
                set(unknown_keys),
                {
                    "bUseVSync", "bUseDynamicResolution", "ResolutionSizeX",
                    "ResolutionSizeY", "LastUserConfirmedResolutionSizeX",
                    "LastUserConfirmedResolutionSizeY", "FullscreenMode",
                    "LastConfirmedFullscreenMode", "PreferredFullscreenMode",
                    "AudioQualityLevel", "FrameRateLimit",
                    "LastCPUBenchmarkResult", "LastGPUBenchmarkResult",
                },
            )

            # --- Losses / warnings --------------------------------------------
            loss_pairs = {(row["code"], row["source"]) for row in d["losses"]}
            self.assertIn(("token_not_int32", "profile.unlockedDrinkIDs[3]"), loss_pairs)
            self.assertIn(("map_key_not_int32", "profile.eachRoundWinCounts.bad"), loss_pairs)
            self.assertIn(("double_fraction_truncated", "profile.search.playerAlcohol"),
                          loss_pairs)
            self.assertIn(("double_fraction_truncated", "profile.runAlcoholConsumed"),
                          loss_pairs)
            self.assertIn(("double_fraction_truncated", "settings.lookSensitivityMouse"),
                          loss_pairs)
            self.assertIn(("double_fraction_truncated", "settings.lookSensitivityGamepad"),
                          loss_pairs)
            self.assertIn(("double_fraction_truncated", "settings.searchFieldOfView"),
                          loss_pairs)
            self.assertIn(("legacy_only_field", "profile.search.lockDrink"), loss_pairs)
            self.assertIn(("legacy_only_field", "system.bootFlowPlayed"), loss_pairs)
            self.assertIn(("ini_key_not_observed", "settings.dialogueTextSpeedScale"),
                          loss_pairs)
            # Key mapping/swap tables must keep JSON object shape, not tuples:
            # they are dropped as legacy_only_field, with no spurious sanitizer
            # warning.
            sanitizer_warnings = [w for w in d["warnings"]
                                  if w["code"] == "legacy_sanitizer_adjusted"]
            self.assertEqual(len(sanitizer_warnings), 3)
            for w in sanitizer_warnings:
                self.assertNotIn("keyMappings", w["detail"])
                self.assertNotIn("keySwaps", w["detail"])
            ini_warnings = [w for w in d["warnings"]
                            if w["code"] == "original_ini_keys_left_to_defaults"]
            self.assertEqual(len(ini_warnings), 1)
            self.assertEqual(ini_warnings[0]["scope"], "settings")
            self.assertEqual(ini_warnings[0]["source"], "GameUserSettings.ini")
            self.assertIn("35 keys", ini_warnings[0]["detail"])
            self.assertIn("[ScalabilityGroups].sg.ResolutionQuality",
                          ini_warnings[0]["detail"])
            self.assertIn("[/Script/Engine.GameUserSettings].bUseDesiredScreenHeight",
                          ini_warnings[0]["detail"])
            self.assertIn("[/Script/Bacchus.BCS_GameUserSettings].HDRDisplayOutputNits",
                          ini_warnings[0]["detail"])

            # All GVAS outputs parse under the tolerant header policy and carry
            # no unknown properties for their schema.
            for name in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
                doc_g = codec.parse_gvas((out / name).read_bytes(),
                                         codec.ORIGINAL_TOLERANT_POLICY)
                self.assertEqual(doc_g.header.file_version, 3)
                schema = codec.SCHEMAS_BY_CLASS[doc_g.header.class_name.text]
                for prop in doc_g.properties:
                    self.assertIn(prop.name.text, schema.field_map, f"{name}:{prop.name.text}")

    def test_compat_v3_typed_load_and_byte_exact(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            report = mig.migrate(root, out, game_data_version=3)
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            self.assertEqual(d["options"]["game_data_version"], 3)
            for name in ("GameData.sav", "ChallengeData.sav"):
                data = (out / name).read_bytes()
                tf = codec.load_typed(data)
                self.assertEqual(tf.values["SaveDataVersion"], 3)
                self.assertEqual(codec.save_typed(tf), data)
            gd = codec.load_typed((out / "GameData.sav").read_bytes())
            self.assertEqual(gd.values["UnlockedDrinkIDs"], [1, 2, 3, 4])
            self.assertEqual(gd.values["SearchState"].values["PlayerAlcohol"], 45)
            self.assertEqual(gd.values["RunAlcoholConsumed"], 12)
            cd = codec.load_typed((out / "ChallengeData.sav").read_bytes())
            self.assertEqual(cd.values["ChallengeMaxStartedInternalLevel"], 5)
            self.assertEqual(cd.values["ChallengeBattleRound"], 2)
            sd_data = (out / "SystemData.sav").read_bytes()
            sd = codec.load_typed(sd_data)
            self.assertEqual(sd.values["SaveDataVersion"], 1)
            self.assertEqual(codec.save_typed(sd), sd_data)
            # Same INI bytes as the v19 migration (v3 only changes GVAS
            # SaveDataVersion; SystemData stays v1).
            ini_v3 = (out / "GameUserSettings.ini").read_bytes()
            self.assertEqual(sha256(ini_v3), d["outputs"]["GameUserSettings.ini"]["sha256"])
            self.assertEqual(sd_data, (out / "SystemData.sav").read_bytes())

    def test_challenge_merged_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            report = mig.migrate(root, out, challenge_mode="merged")
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            self.assertEqual(d["options"]["challenge_mode"], "merged")
            self.assertNotIn("ChallengeData.sav", d["outputs"])
            self.assertFalse((out / "ChallengeData.sav").exists())
            self.assertEqual(set(d["outputs"]),
                             {"GameData.sav", "SystemData.sav", "GameUserSettings.ini"})
            gd = typed_file(out / "GameData.sav")
            self.assertEqual(gd.values["ChallengeMaxStartedInternalLevel"], 5)
            self.assertEqual(gd.values["ChallengeBattleRound"], 2)
            self.assertTrue(gd.values["bChallengeBattleUsesLevel4"])
            self.assertEqual(gd.values["ChallengeBGMGameLevel"], 3)
            self.assertEqual(gd.values["LastSavedTime"], 639343702546640000)
            rows = {(r["scope"], r["source"], r["target"]): r for r in d["mappings"]}
            self.assertEqual(
                rows[("challenge", "challenge.maxStartedInternalLevel",
                      "BCS_SaveGame.ChallengeMaxStartedInternalLevel")]["status"],
                "mapped")
            self.assertEqual(
                rows[("challenge", "challenge.lastSavedTime",
                      "BCS_SaveGame.LastSavedTime")]["status"],
                "collapsed")

    def test_nested_ps4_legacy_layout(self):
        with tempfile.TemporaryDirectory() as td:
            flat_root = Path(td) / "flat"
            nested_root = Path(td) / "nested"
            out_flat = Path(td) / "out_flat"
            out_nested = Path(td) / "out_nested"
            write_legacy(flat_root, full_tree(), nested=False)
            write_legacy(nested_root, full_tree(), nested=True)
            flat_report = mig.migrate(flat_root, out_flat)
            nested_report = mig.migrate(nested_root, out_nested)
            nd = nested_report.as_dict()
            self.assertEqual(nd["status"], "ok")
            self.assertEqual(nd["legacy_base"], "save")
            self.assertEqual(nd["inputs"]["profile"]["relpath"], "save/profile.sav")
            self.assertEqual(nd["inputs"]["settings"]["relpath"], "config/settings.sav")
            for name in ("GameData.sav", "ChallengeData.sav", "SystemData.sav",
                         "GameUserSettings.ini"):
                self.assertEqual((out_flat / name).read_bytes(),
                                 (out_nested / name).read_bytes(), name)
                self.assertEqual(flat_report.as_dict()["outputs"][name],
                                 nd["outputs"][name], name)

    def test_settings_v1_migrates_with_language_fallback_and_mismatch_warning(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            system = {
                "schemaVersion": 1,
                "language": "",
                "noLanguageSelect": False,  # inconsistent; sanitizer derives true
                "bootFlowPlayed": False,
                "lastWindowTitle": "",
            }
            write_legacy(root, {
                "profile": {"schemaVersion": 1, "playerLevel": 7, "coins": 9},
                "challenge": copy.deepcopy(CHALLENGE),
                "system": system,
                "settings": copy.deepcopy(SETTINGS_V1),
            })
            report = mig.migrate(root, out)
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            statuses = {(r["scope"], r["source"], r["target"]): r["status"]
                        for r in d["mappings"]}
            self.assertEqual(
                statuses[("settings", "settings.schemaVersion=1",
                          "settings v2 (GameUserSettings payload)")],
                "migrated_in_tool")
            sysrows = [r for r in d["mappings"] if r["scope"] == "system"]
            self.assertTrue(sysrows)
            # system.language empty falls back to mirrored settings.language (ja)
            fallback_rows = [r for r in sysrows
                             if r["target"] == "BCS_SystemSaveGame.CultureName"]
            self.assertEqual(fallback_rows[0]["status"], "mapped_fallback")
            self.assertEqual(typed_file(out / "SystemData.sav").values["CultureName"], "ja")
            warn_codes = [w["code"] for w in d["warnings"]]
            self.assertIn("legacy_sanitizer_adjusted", warn_codes)
            no_lang_warnings = [w for w in d["warnings"]
                                if w["code"] == "legacy_sanitizer_adjusted"
                                and w["source"] == "save/system.sav:system.noLanguageSelect"]
            self.assertEqual(len(no_lang_warnings), 1)
            self.assertIn("False -> True", no_lang_warnings[0]["detail"])
            # Empty lastWindowTitle -> no subsystem section emitted.
            doc = codec.IniDocument.parse((out / "GameUserSettings.ini").read_bytes())
            self.assertEqual(doc.section_names(), [codec.INI_SETTINGS_SECTION_NAME])
            parsed, _ = codec.settings_from_ini(doc)
            self.assertEqual(parsed["TextSpeedType"], "Fast")
            self.assertEqual(parsed["SoundVolumeMaster"], 80)
            self.assertEqual(parsed["SoundVolumeBGM"], 65)
            self.assertEqual(parsed["SoundVolumeSE"], 80)
            self.assertEqual(parsed["SoundVolumeVoice"], 90)
            self.assertEqual(parsed["LookSensitivityMouse"], 2)
            self.assertEqual(parsed["LookSensitivityGamepad"], 1)
            self.assertEqual(parsed["SearchFieldOfView"], 90)
            self.assertEqual(parsed["SearchMoveSpeedPercent"], 100)
            self.assertTrue(parsed["bInvertLookYMouse"])
            self.assertTrue(parsed["bInvertLookYGamepad"])
            self.assertEqual(parsed["MoveKeyPreset"], "WASD")
            # v1 has no borderless resolution key; conversion uses "1080p".
            self.assertEqual(parsed["BorderlessRenderResolution"], (1920, 1080))
            self.assertFalse(parsed["bBacchusDefaultsApplied"])
            self.assertFalse(parsed["bMoveKeyPresetInitialized"])
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "ResolutionSizeX"),
                             "1280")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "ResolutionSizeY"),
                             "720")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "bUseVSync"), "False")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "FullscreenMode"), "2")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "LastConfirmedFullscreenMode"), "2")
            self.assertEqual(
                doc.get(codec.INI_SETTINGS_SECTION_NAME, "PreferredFullscreenMode"), "2")
            self.assertEqual(doc.get(codec.INI_SETTINGS_SECTION_NAME, "FrameRateLimit"),
                             "0.000000")
            # v1 conversion truncates the double sensitivities to Int INI keys.
            loss_pairs = {(row["code"], row["source"]) for row in d["losses"]}
            self.assertIn(("double_fraction_truncated", "settings.lookSensitivityMouse"),
                          loss_pairs)
            self.assertIn(("double_fraction_truncated", "settings.lookSensitivityGamepad"),
                          loss_pairs)

    def test_settings_v1_language_fallback_without_system_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, {
                "profile": {"schemaVersion": 1},
                "settings": copy.deepcopy(SETTINGS_V1),
            })
            report = mig.migrate(root, out)
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            self.assertEqual(typed_file(out / "SystemData.sav").values["CultureName"], "ja")
            self.assertFalse(d["inputs"]["system"]["present"])
            self.assertFalse(d["inputs"]["challenge"]["present"])
            self.assertNotIn("ChallengeData.sav", d["outputs"])

    def test_profile_only_minimal_outputs_and_levels_floor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, {
                "profile": {"schemaVersion": 1, "playerLevel": 0, "gameLevel": 0},
            })
            report = mig.migrate(root, out)
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            self.assertEqual(set(d["outputs"]), {"GameData.sav", "SystemData.sav"})
            self.assertFalse((out / "ChallengeData.sav").exists())
            self.assertFalse((out / "GameUserSettings.ini").exists())
            for name in ("challenge", "system", "settings"):
                self.assertFalse(d["inputs"][name]["present"], name)
            self.assertEqual(typed_file(out / "SystemData.sav").values["CultureName"], "")
            gd = typed_file(out / "GameData.sav")
            self.assertEqual(gd.values["PlayerLevel"], 1)
            self.assertEqual(gd.values["GameLevel"], 1)
            rows = {(r["source"], r["target"]): r["status"] for r in d["mappings"]}
            self.assertEqual(rows[("profile.playerLevel", "BCS_SaveGame.PlayerLevel")],
                             "default_floor")
            self.assertEqual(rows[("profile.gameLevel", "BCS_SaveGame.GameLevel")],
                             "default_floor")
            self.assertEqual(rows[("(config/settings.sav absent)", "GameUserSettings.ini")],
                             "missing_source")
            # No INI => no original-INI-keys-defaulted warning.
            self.assertNotIn("original_ini_keys_left_to_defaults",
                             [w["code"] for w in d["warnings"]])
            # Profile schema v1 and v2 with identical fields give identical bytes.
            out2 = Path(td) / "bcs2"
            p2 = {"schemaVersion": 2, "playerLevel": 0, "gameLevel": 0}
            write_legacy(root, {"profile": p2})
            mig.migrate(root, out2)
            self.assertEqual((out / "GameData.sav").read_bytes(),
                             (out2 / "GameData.sav").read_bytes())

    def test_unmigrated_legacy_files_reported_and_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            extras = {
                "config/achievements.sav": b"legacy-achievements-bytes",
                "config/benchmark_in_progress.txt": b"1",
                "save/slots/slot01.sav": b"legacy-slot-bytes",
                "settings.json": b"{}",
            }
            for rel, data in extras.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            before = {rel: sha256((root / rel).read_bytes()) for rel in extras}
            report = mig.migrate(root, out)
            d = report.as_dict()
            self.assertEqual(d["status"], "ok")
            self.assertEqual(d["counts"]["unmigrated_legacy_files"], 4)
            got = {e["relpath"]: e for e in d["unmigrated_legacy_files"]}
            self.assertEqual(set(got), set(extras))
            for rel, data in extras.items():
                self.assertEqual(got[rel]["size"], len(data))
                self.assertEqual(got[rel]["sha256"], sha256(data))
                self.assertTrue(got[rel]["reason"])
                self.assertEqual(sha256((root / rel).read_bytes()), before[rel])
            self.assertEqual(set(d["outputs"]),
                             {"GameData.sav", "ChallengeData.sav", "SystemData.sav",
                              "GameUserSettings.ini"})

    # -- corrupt / invalid inputs ------------------------------------------

    def test_corrupt_dgrs_rejected_with_specific_codes(self):
        good = encode_dgrs(copy.deepcopy(PROFILE))
        body_bad_utf8 = b"\xff\xfe"
        cases = {
            "DGRS_HEADER_TRUNCATED": good[:20],
            "DGRS_MAGIC": b"XXXX" + good[4:],
            "DGRS_ENVELOPE_VERSION": raw_dgrs(b"{}", env_version=2),
            "DGRS_ENCODING": raw_dgrs(b"{}", encoding=2),
            "DGRS_LENGTH_MISMATCH": raw_dgrs(b"{}", length=99),
            "DGRS_CRC32_MISMATCH": raw_dgrs(b"{}", crc=0),
            "DGRS_SHA256_MISMATCH": raw_dgrs(b"{}", sha=b"\x00" * 32),
            "DGRS_JSON": raw_dgrs(body_bad_utf8),
            "DGRS_PAYLOAD_NOT_OBJECT": raw_dgrs(b"[1,2,3]"),
            "DGRS_SCHEMA_VERSION_MISSING": raw_dgrs(b"{}"),
            "DGRS_SCHEMA_VERSION_INVALID": raw_dgrs(b'{"schemaVersion":0}'),
            "DGRS_SCHEMA_VERSION_NEWER": raw_dgrs(b'{"schemaVersion":99}'),
        }
        # Extra envelope-version 0 case and JSON-specific cases.
        cases["DGRS_ENVELOPE_VERSION_0"] = raw_dgrs(b"{}", env_version=0)
        cases["DGRS_JSON_INVALID"] = raw_dgrs(b"{not json")
        cases["DGRS_JSON_DUPLICATE_KEYS"] = raw_dgrs(
            b'{"schemaVersion":2,"schemaVersion":2}')
        cases["DGRS_JSON_NAN"] = raw_dgrs(b'{"a":NaN}')
        cases["DGRS_SCHEMA_VERSION_BOOL"] = raw_dgrs(b'{"schemaVersion":true}')

        expected_codes = {
            "DGRS_ENVELOPE_VERSION_0": "DGRS_ENVELOPE_VERSION",
            "DGRS_JSON_INVALID": "DGRS_JSON",
            "DGRS_JSON_DUPLICATE_KEYS": "DGRS_JSON",
            "DGRS_JSON_NAN": "DGRS_JSON",
            "DGRS_SCHEMA_VERSION_BOOL": "DGRS_SCHEMA_VERSION_MISSING",
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                expected_code = expected_codes.get(name, name)
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td) / "legacy"
                    out = Path(td) / "bcs"
                    write_legacy(root, {"profile": data})
                    with self.assertRaises(mig.MigrationError) as cm:
                        mig.migrate(root, out)
                    self.assertEqual(cm.exception.code, expected_code)
                    self.assertEqual(cm.exception.source, "save/profile.sav")
                    self.assertFalse(out.exists() and any(out.iterdir()))

    def test_corrupt_challenge_aborts_before_any_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            tree = full_tree()
            tree["challenge"] = raw_dgrs(b"garbage")
            write_legacy(root, tree)
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out)
            self.assertEqual(cm.exception.code, "DGRS_JSON")
            self.assertEqual(cm.exception.source, "save/challenge.sav")
            self.assertFalse(out.exists())

    def test_legacy_validation_errors(self):
        cases = [
            ("profile negative clearRoundIndex",
             {"profile": {"schemaVersion": 2, "clearRoundIndex": -1}},
             "save/profile.sav:profile.clearRoundIndex"),
            ("profile search not object",
             {"profile": {"schemaVersion": 2, "search": []}},
             "save/profile.sav:profile.search"),
            ("profile bad soulAssignments",
             {"profile": {"schemaVersion": 2,
                          "search": {"soulAssignments": {}}}},
             "save/profile.sav:profile.search.soulAssignments"),
            ("challenge battleRound negative",
             {"profile": {"schemaVersion": 2},
              "challenge": {"schemaVersion": 1, "battleRound": -5}},
             "save/challenge.sav:challenge.battleRound"),
            ("challenge bool type",
             {"profile": {"schemaVersion": 2},
              "challenge": {"schemaVersion": 1, "battleUsesLevel4": "yes"}},
             "save/challenge.sav:challenge.battleUsesLevel4"),
            ("system language unsupported",
             {"profile": {"schemaVersion": 2},
              "system": {"schemaVersion": 1, "language": "xx"}},
             "save/system.sav:system.language"),
            ("system language wrong type",
             {"profile": {"schemaVersion": 2},
              "system": {"schemaVersion": 1, "language": 5}},
             "save/system.sav:system.language"),
            ("settings v2 int field string",
             {"profile": {"schemaVersion": 2},
              "settings": {"schemaVersion": 2, "soundVolumeMaster": "loud"}},
             "config/settings.sav:soundVolumeMaster"),
            ("settings v2 keyMappings type",
             {"profile": {"schemaVersion": 2},
              "settings": {"schemaVersion": 2, "keyMappings": "nope"}},
             "config/settings.sav:keyMappings"),
            ("settings v1 audio type",
             {"profile": {"schemaVersion": 2},
              "settings": {"schemaVersion": 1, "audio": []}},
             "config/settings.sav:audio"),
        ]
        for label, files, expected_source in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td) / "legacy"
                    out = Path(td) / "bcs"
                    write_legacy(root, files)
                    with self.assertRaises(mig.MigrationError) as cm:
                        mig.migrate(root, out)
                    self.assertEqual(cm.exception.code, "LEGACY_VALIDATION")
                    self.assertEqual(cm.exception.source, expected_source)
                    self.assertFalse(out.exists() and any(out.iterdir()))

    def test_missing_inputs_and_bad_arguments(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            out = base / "out"
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(base / "does-not-exist", out)
            self.assertEqual(cm.exception.code, "NO_LEGACY_INPUTS")
            empty = base / "empty"
            empty.mkdir()
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(empty, out)
            self.assertEqual(cm.exception.code, "NO_LEGACY_INPUTS")
            afile = base / "afile"
            afile.write_bytes(b"x")
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(afile, out)
            self.assertEqual(cm.exception.code, "NO_LEGACY_INPUTS")
            only_settings = base / "only_settings"
            write_legacy(only_settings, {"settings": copy.deepcopy(SETTINGS_V2)})
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(only_settings, out)
            self.assertEqual(cm.exception.code, "MISSING_PROFILE")
            self.assertEqual(cm.exception.source, "save/profile.sav")

            root = base / "good"
            write_legacy(root, {"profile": {"schemaVersion": 2}})
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out, game_data_version=-1)
            self.assertEqual(cm.exception.code, "BAD_ARGUMENT")
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out, system_data_version=mig.K_MAX_INT32 + 1)
            self.assertEqual(cm.exception.code, "BAD_ARGUMENT")
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out, challenge_mode="both")
            self.assertEqual(cm.exception.code, "BAD_ARGUMENT")
            out_file = base / "out_file"
            out_file.write_bytes(b"not a directory")
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out_file)
            self.assertEqual(cm.exception.code, "BAD_OUTPUT")
            self.assertTrue(out_file.is_file())

            # Schema version newer than supported for challenge.
            bad_challenge = base / "bad_challenge"
            write_legacy(bad_challenge, {
                "profile": {"schemaVersion": 2},
                "challenge": {"schemaVersion": 2},
            })
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(bad_challenge, out)
            self.assertEqual(cm.exception.code, "DGRS_SCHEMA_VERSION_NEWER")
            self.assertEqual(cm.exception.source, "save/challenge.sav")

    # -- output conflicts / overwrite --------------------------------------

    def test_output_exists_guard_and_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            report = mig.migrate(root, out)
            first = report.as_dict()
            original = {name: (out / name).read_bytes() for name in first["outputs"]}
            legacy_before = {k: sha256((root / p).read_bytes()) for k, p in (
                ("profile", "save/profile.sav"),
                ("challenge", "save/challenge.sav"),
                ("system", "save/system.sav"),
                ("settings", "config/settings.sav"),
            )}
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out)
            self.assertEqual(cm.exception.code, "OUTPUT_EXISTS")
            self.assertIn("GameData.sav", cm.exception.detail)
            for name, data in original.items():
                self.assertEqual((out / name).read_bytes(), data, name)

            report2 = mig.migrate(root, out, game_data_version=3, overwrite=True)
            d2 = report2.as_dict()
            self.assertEqual(d2["status"], "ok")
            self.assertNotEqual((out / "GameData.sav").read_bytes(),
                                original["GameData.sav"])
            self.assertEqual(typed_file(out / "GameData.sav").values["SaveDataVersion"], 3)
            for k, p in (("profile", "save/profile.sav"),
                         ("challenge", "save/challenge.sav"),
                         ("system", "save/system.sav"),
                         ("settings", "config/settings.sav")):
                self.assertEqual(sha256((root / p).read_bytes()), legacy_before[k])

    def test_partial_existing_output_blocks_all_writes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            write_legacy(root, full_tree())
            out.mkdir(parents=True)
            sentinel = b"pre-existing-sentinel"
            (out / "SystemData.sav").write_bytes(sentinel)
            with self.assertRaises(mig.MigrationError) as cm:
                mig.migrate(root, out)
            self.assertEqual(cm.exception.code, "OUTPUT_EXISTS")
            self.assertEqual(cm.exception.detail.count("SystemData.sav"), 1)
            self.assertEqual((out / "SystemData.sav").read_bytes(), sentinel)
            self.assertFalse((out / "GameData.sav").exists())
            self.assertFalse((out / "ChallengeData.sav").exists())
            self.assertFalse((out / "GameUserSettings.ini").exists())
            # No temp files left behind.
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["SystemData.sav"])

    # -- CLI / report determinism ------------------------------------------

    def test_cli_report_exit_codes_and_quiet(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out = Path(td) / "bcs"
            report_path = Path(td) / "reports" / "migration.json"
            write_legacy(root, full_tree())
            argv = ["--root", str(root), "--out", str(out),
                    "--report", str(report_path)]
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = mig.main(argv)
            self.assertEqual(code, 0, stderr.getvalue())
            self.assertEqual(stderr.getvalue(), "")
            self.assertIn("migrated", stdout.getvalue())
            self.assertIn("GameData.sav", stdout.getvalue())
            self.assertIn("mappings=100 losses=17 warnings=4", stdout.getvalue())
            self.assertTrue(report_path.is_file())
            report_text = report_path.read_text(encoding="utf-8")
            self.assertTrue(report_text.endswith("\n"))
            d = json.loads(report_text)
            self.assertEqual(d["status"], "ok")
            self.assertEqual(d["counts"]["mappings"], 100)
            self.assertNotIn("NaN", report_text)
            self.assertNotIn("Infinity", report_text)

            # Re-run without --overwrite: exit 3, report records error, files
            # unchanged.
            before = (out / "GameData.sav").read_bytes()
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = mig.main(argv)
            self.assertEqual(code, 3)
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("MIGRATION FAILED OUTPUT_EXISTS", stderr.getvalue())
            self.assertEqual((out / "GameData.sav").read_bytes(), before)
            d_err = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(d_err["status"], "error")
            self.assertEqual(d_err["error"]["code"], "OUTPUT_EXISTS")
            self.assertIn("GameData.sav", d_err["error"]["detail"])
            self.assertEqual(d_err["outputs"], {})

            # --overwrite --quiet with v3 succeeds silently.
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = mig.main(argv + ["--overwrite", "--quiet",
                                        "--game-data-version", "3"])
            self.assertEqual(code, 0, stderr.getvalue())
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(stderr.getvalue(), "")
            d_v3 = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(d_v3["status"], "ok")
            self.assertEqual(d_v3["options"]["game_data_version"], 3)

            # Missing legacy root -> exit 2 and error report.
            argv_bad = ["--root", str(Path(td) / "missing"), "--out", str(out),
                        "--report", str(report_path), "--quiet"]
            with contextlib.redirect_stderr(io.StringIO()):
                code = mig.main(argv_bad)
            self.assertEqual(code, 2)
            d_bad = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(d_bad["status"], "error")
            self.assertEqual(d_bad["error"]["code"], "NO_LEGACY_INPUTS")

    def test_deterministic_reports_and_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "legacy"
            out_a = Path(td) / "a"
            out_b = Path(td) / "b"
            write_legacy(root, full_tree())
            da = mig.migrate(root, out_a).as_dict()
            db = mig.migrate(root, out_b).as_dict()
            self.assertEqual(da, db)
            da2 = mig.migrate(root, out_a, overwrite=True).as_dict()
            self.assertEqual(da, da2)
            for name in da["outputs"]:
                self.assertEqual((out_a / name).read_bytes(),
                                 (out_b / name).read_bytes(), name)
            # Report JSON serialization is stable and finite.
            text = json.dumps(da, sort_keys=True, ensure_ascii=False)
            self.assertEqual(text, json.dumps(db, sort_keys=True, ensure_ascii=False))
            json.loads(text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
