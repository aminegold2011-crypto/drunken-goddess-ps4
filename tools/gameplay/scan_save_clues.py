#!/usr/bin/env python3
"""Deterministic clean-room scanner for save/settings/persistence clues.

Reads only the original PC game cache (default C:\\dgps4-cache\\original) and
writes a JSON evidence report. Optionally verifies analysis/gameplay/save_schema.json
against the live artifacts (SHA-256 baseline, string offsets, config lines, counts).

No game binaries or media are copied into the repository. EOS credential values
are never emitted; only key names are reported.

Usage:
  python tools/gameplay/scan_save_clues.py --out scan_report.json
  python tools/gameplay/scan_save_clues.py --repak path\\to\\repak.exe ^
      --verify-schema analysis/gameplay/save_schema.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_ORIGINAL = r"C:\dgps4-cache\original"
GAME_DIR = "PUKEY_GODDESS_SHOT_TRICK"
EXE_REL = GAME_DIR + r"\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
UTOC_REL = GAME_DIR + r"\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
PAK_REL = GAME_DIR + r"\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
STEAM_REL = r"Engine\Binaries\ThirdParty\Steamworks\Steamv164\Win64\steam_settings"
VDF_REL = GAME_DIR + r"\Config\SteamInput\game_actions_4150720.vdf"

# Tokens expected in the Shipping executable. The scanner locates exact printable
# runs (ASCII and UTF-16LE) once and records up to MAX_OFFSETS offsets per encoding.
EVIDENCE_TOKENS = [
    # Save / settings / subsystem classes
    "UBCS_SaveGame", "BCS_SaveGame", "UBCS_SystemSaveGame", "BCS_SystemSaveGame",
    "UBCS_GameUserSettings", "BCS_GameUserSettings", "UBCS_UserSettingsSubsystem",
    "BCS_UserSettingsSubsystem", "/Script/Bacchus.BCS_UserSettingsSubsystem",
    "UBCS_AchievementSubsystem", "BCS_AchievementSubsystem",
    "UBCS_BootFlowSubsystem", "BCS_BootFlowSubsystem",
    "UBCS_AutoSaveToastSubsystem", "BCS_AutoSaveToastSubsystem",
    "UBCS_MainGameSubsystem", "BCS_MainGameSubsystem",
    "UBCS_PlayerProgressSubsystem", "BCS_PlayerProgressSubsystem",
    "UBCS_SearchModeSubsystem", "BCS_SearchModeSubsystem",
    "BCS_SearchSaveState", "BCS_SearchSavedRabbitAssignment",
    "BCS_SearchSavedSoulAssignment", "BCS_AchievementRecord",
    "BCS_AchievementStatRecord", "BCS_AchievementDefinition",
    "BCS_AchievementStatDefinition", "BCS_KeyMapping", "BCS_KeySwap",
    "BCS_MoveKeyPreset", "BCS_SettingLanguage", "BCS_TextSpeedParam",
    "BCS_SoundVolumes", "UBCS_DeveloperSettings_UserSettings",
    "BCS_DeveloperSettings_UserSettings",
    # Save APIs / literals
    "SaveDataVersion", "LastSavedTime", "SaveData", "AsyncSaveData",
    "RequestCreateInitialSaveData", "WriteToSaveData", "ReadFromSaveData",
    "DeleteSaveData", "DoesSaveDataExist", "DoesChallengeSaveExist",
    "CanResumeFromSave", "IsResumedFromSave", "GetLastSavedTime",
    "NormalSaveData", "ChallengeSaveData", "ResumeFromSave",
    "SaveSnapshotKeepAlive", "OnSaveCompleted", "OnAutoSaveCompleted",
    "RestoreSkillItemsFromSaveData", "SaveSkillItemsToSaveData",
    "RestoreCurrentSkillItemsFromSaveData", "SaveCurrentSkillItemsToSaveData",
    "ResetProgressForNewGame", "PrepareChallengeContinueFromTitle",
    "PrepareNormalContinueFromTitle", "PrepareChallengeNewGameFromTitle",
    "StartChallengeFromTitle", "ClearRoundIndex", "SearchState",
    # Save data candidates
    "UnlockedDrinkIDs", "CurrentSkillItemIDs", "AchievedEndingIDs",
    "EndingIDsReachedThisRun", "AcquiredTipIDs", "ReadTipIDs",
    "SeenPaintingIDs", "OwnedKeyItemIDs", "EverAcquiredKeyItemIDs",
    "PendingNextRoundSoulIDs", "RecentAcquiredSoulIDs", "AcquiredSoulCounts",
    "AcquiredSoulCounts_Key", "EachRoundWinCounts", "EachRoundWinCounts_Key",
    "bHasSeenFamRuleSuggest", "bHasSeenDrinkDeckHelp", "bHasSeenFirstPlayHelp",
    "bHasSeenLevelHelp", "bHasSeenFamTrickHelp", "bHasAcquiredRabbitMemo",
    "bHasPressedChallengeButton", "OneNightCount", "OneNightEndingCount",
    "Coins", "PlayerLevel", "TotalXP", "CurrentCoins", "CurrentPlayerLevel",
    "CurrentTotalXP", "CurrentLevelWinCount", "CurrentGameLevel", "LevelWinCount",
    "KeyItems", "KeyItemCache", "KeyItemCache_Key", "LevelRoundIndex",
    "InternalLevel", "FamTableLevel", "ChallengeMaxStartedInternalLevel",
    "ChallengeBattleRound", "bChallengeBattleUsesLevel4", "ChallengeBGMGameLevel",
    "RunAlcoholConsumed", "WasTrickAfterCheerScriptPlayedThisTurn",
    "WasTrickUsedThisRound", "bHasWonAgainstFam", "bBarDrinkBonusPending",
    "bFamRoomMorningTalkPending", "FirstUsedTrickSkillItemID",
    "CurrentRunAlcoholConsumed", "ClearedRound", "CurrentEachRoundWinCounts",
    "CurrentEachRoundWinCounts_Key", "SearchAssignments", "SearchAssignments_Key",
    "SkillItemRanks", "SkillItemRanks_Key", "SeenSkillRanks", "SeenSkillRanks_Key",
    "SkillItemCache", "SkillItemCache_Key", "DrinkCache", "DrinkCache_Key",
    "SoulCache", "SoulCache_Key", "KeyItemsReturnedThisWin",
    "KeyItemsSpitThisWin", "UnlockedSkillItems", "CurrentSkillItems",
    "RetiredSkillItems", "CurrentSoulCapacity", "CurrentSoulVariety",
    "bWonCoinFlip", "CurrentTurn", "bFamInRoom", "bLevelAdvancedOnThisStart",
    # Search save state fields / structs
    "bInProgress", "bWin", "PlayerAlcohol", "FamAlcohol",
    "RemainingSearchCount", "MaxSearchCount", "LockDrink",
    "bResetGlassLocation", "SoulAssignments", "RabbitSpotName", "bRabbitFound",
    "RabbitAssignments", "bFamRoomDocumentsRead", "bBarDrinkUsed", "SpotName",
    "MemoID", "bFaceDown", "SpotID", "SoulID", "InteractPointID",
    # User settings fields / accessors
    "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE",
    "SoundVolumeVoice", "LookSensitivityMouse", "LookSensitivityGamepad",
    "bSpecialScreenEffect", "SearchFieldOfView", "SearchMoveSpeedPercent",
    "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
    "BorderlessRenderResolution", "DialogueTextSpeedScale",
    "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized", "KeyMappings", "KeySwaps",
    "AutoSelectLayoutKeys", "CharsPerStep", "bInstant", "CultureName",
    "SteamLanguage", "FromKey", "KeyA", "KeyB",
    "SetFrameRateIndex", "GetFrameRateIndex", "SetWindowModeIndex",
    "GetWindowModeIndex", "SetQualityIndex", "GetQualityIndex",
    "GetWindowModeOptions", "GetCurrentWindowMode", "GetScreenResolutionOptions",
    "GetCurrentScreenResolution", "GetFramerateOptions", "GetCurrentFramerate",
    "GetTextSpeedOptions", "GetCurrentTextSpeed", "GetTextSpeedParam",
    "GetLookSensitivity", "GetLookSensitivityScale", "IsLookYInverted",
    "IsSpecialScreenEffectEnabled", "GetSearchFieldOfView",
    "GetSearchMoveSpeedPercent", "SetLookSensitivity", "SetLookSensitivityAll",
    "SetLookYInverted", "SetLookYInvertedAll", "SetSearchFieldOfView",
    "SetSearchMoveSpeedPercent", "SetSpecialScreenEffectEnabled",
    "SetBorderlessRenderResolution", "GetBorderlessRenderResolution",
    "ApplySavedSoundVolumes", "GetSavedSoundVolumes", "ApplySoundVolumes",
    "DeleteSavedLanguage", "GetCurrentLanguageIndex",
    "NeedsFirstLanguageSelect", "SaveCurrentLanguageIfNotSaved",
    "SetLanguageByIndex", "HasPendingChanges", "OnSettingValuesChanged",
    "RunQualityBenchmark", "bChooseBorderlessResolution",
    "HandleKeyboardInputTypeChanged", "SetMoveKeyPreset",
    "SetMoveKeyPresetByIndex", "GetMoveKeyPreset", "GetMoveKeyPresetIndex",
    "ResetKeyMappings", "OnApplySettings", "OnChangedFramerate",
    "OnChangedScreenResolution", "OnChangedTextSpeed", "OnChangedWindowMode",
    "GetDefaultCulture", "HandleLanguageDecided",
    "ShowFirstLanguageSelectIfNeeded",
    "BCS_FirstLanguageSelectFinished__DelegateSignature",
    # Engine UGameUserSettings base fields observed in engine region
    "ResolutionSizeX", "ResolutionSizeY", "LastUserConfirmedResolutionSizeX",
    "LastUserConfirmedResolutionSizeY", "PreferredFullscreenMode",
    "FullscreenMode", "FrameRateLimit", "bUseVSync", "AudioQualityLevel",
    "bUseDynamicResolution", "LastCPUBenchmarkResult", "LastGPUBenchmarkResult",
    # Developer settings defaults
    "DefaultQualityIndex", "bAutoQualityByBenchmark", "BenchmarkGPUThresholds",
    "BenchmarkGPUThresholdFor60FPS", "BenchmarkDiscreteGPUMultiplier",
    "BenchmarkReferenceResolution", "BenchmarkResolutionExponent",
    "BenchmarkMaxResolutionBoost", "BenchmarkMinRenderHeight",
    "bBenchmarkLowersRenderResolutionFirst", "TopQualityResolutionPercent",
    "TopQualityEffectsLevel", "bUseSteamDeckFirstRunDefaults",
    "SteamDeckQualityIndex", "SteamDeckFrameRateIndex",
    "SteamDeckMaxRenderResolution", "DefaultResolution",
    "DefaultWindowModeIndex", "DefaultFrameRateIndex", "TextSpeeds",
    "DefaultTextSpeedIndex", "LookSensitivityScalesMouse",
    "LookSensitivityScalesGamepad", "DefaultLookSensitivityStep",
    "bDefaultSpecialScreenEffect", "MinSearchFieldOfView",
    "MaxSearchFieldOfView", "SearchFieldOfViewInterval",
    "DefaultSearchFieldOfView", "BaseSearchFieldOfView",
    "MinSearchMoveSpeedPercent", "MaxSearchMoveSpeedPercent",
    "SearchMoveSpeedPercentInterval", "DefaultSearchMoveSpeedPercent",
    "MoveKeyPresets", "DefaultVolume", "MasterSoundClass", "BGMSoundClass",
    "SESoundClass", "VoiceSoundClass", "UserSettingsSoundMix",
    "SupportedLanguages", "SettingMenuWidgetClass", "GameMenuWidgetClass",
    "TitleMap", "MainGameMap", "OpenSettingMenuAction",
    "OpenSettingMenuMappingContext", "OpenSettingMenuMappingPriority",
    "DebugMappingContext", "DebugMappingPriority",
    # Enums and settings literals
    "EBCS_SettingItem", "EBCS_SettingTab", "EBCS_TextSpeedType",
    "EBCS_ScreenResolutionType", "EBCS_LookInputDevice",
    "EBCS_SettingItem::Quality", "EBCS_SettingItem::WindowMode",
    "EBCS_SettingItem::Resolution", "EBCS_SettingItem::FrameRate",
    "EBCS_SettingItem::TextSpeed", "EBCS_SettingItem::VolumeMaster",
    "EBCS_SettingItem::VolumeBGM", "EBCS_SettingItem::VolumeSE",
    "EBCS_SettingItem::VolumeVoice", "EBCS_SettingItem::Language",
    "EBCS_SettingItem::LookSensitivity", "EBCS_SettingItem::LookInvert",
    "EBCS_SettingItem::KeyboardLayout", "EBCS_SettingItem::SpecialScreenEffect",
    "EBCS_SettingItem::SearchFieldOfView", "EBCS_SettingItem::SearchMoveSpeed",
    "EBCS_SettingTab::Basic", "EBCS_SettingTab::Sound",
    "EBCS_SettingTab::Language", "EBCS_TextSpeedType_Slow",
    "EBCS_TextSpeedType_Normal", "EBCS_TextSpeedType_Fast",
    "EBCS_TextSpeedType_Maximum", "EBCS_ScreenResolutionType_480p",
    "EBCS_ScreenResolutionType_576p", "EBCS_ScreenResolutionType_720p",
    "EBCS_ScreenResolutionType_900p", "EBCS_ScreenResolutionType_1080p",
    "EBCS_ScreenResolutionType_1440p", "EBCS_ScreenResolutionType_4K",
    "EBCS_LookInputDevice::Mouse", "EBCS_LookInputDevice::Gamepad",
    "QWERTY", "COLEMAK", "DVORAK", "ZQSD", "AZERTY",
    "SYS_05BTN_SET_071", "SYS_05BTN_SET_072", "SYS_05BTN_SET_073",
    "SYS_05BTN_SET_074",
    # System save / boot / language / benchmark / engine save path clues
    "SystemData", "LastWindowTitle", "NoLanguageSelect", "HasPlayedBootFlow",
    "ShouldPlayBootFlow", "SkipBootFlow", "AchievementPending_EOS.sav",
    "BacchusBenchmarkInProgress.txt",
    "previous benchmark did not finish", "benchmark result is invalid",
    "SaveGames/", "*.sav", "%sSaveGames/%s.sav", "GetSaveSlotName",
    "SaveSlotName", "InputSettingsSaveSlotName", "SavedEnhancedInputMappings",
    "EnhancedInput.SaveKeyProfilesToSlot", "GameUserSettings",
    "/Script/Engine.GameUserSettings", "MySaveModule", "SaveGameSystemModule",
    # Achievements persistence
    "BCS_AchievementDefinition", "BCS_AchievementStatDefinition",
    "StatIds", "StatThreshold", "PlatformApiName", "DrinkID", "EndingID",
    "SourceAchievementIds", "UnlockedAtUtc", "bPending", "PendingDelta",
    "EBCS_AchievementStatKind", "EBCS_AchievementStatKind::Sum",
    "EBCS_AchievementStatKind::UnlockedCount", "EBCS_AchievementStatKind::Max",
    "GetStatDefinitions", "GetStatValue", "SetStatMax", "Unlock",
    "IsUnlocked", "GetRecord", "OutRecord", "OnAchievementUnlocked",
    "IsAchievementDisabled", "IsBackendReady", "AchievementStatOnActivate",
]

# Keep scanner/report output small even when a token is very common.
MAX_OFFSETS = 6
OFFSET_LIMIT = 8

EVIDENCE_TOKENS = list(dict.fromkeys(EVIDENCE_TOKENS))
TOKEN_SET = set(EVIDENCE_TOKENS)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def count_bytes_streaming(path: Path, needle: bytes) -> int:
    total = 0
    overlap = b""
    keep = max(0, len(needle) - 1)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            data = overlap + chunk
            total += data.count(needle)
            overlap = data[-keep:] if keep else b""
    return total


def artifact(path: Path) -> dict:
    return {
        "path": str(path),
        "exists": path.is_file(),
        "size": path.stat().st_size if path.is_file() else None,
        "sha256": sha256_file(path) if path.is_file() else None,
    }


def scan_exe_tokens(exe_path: Path) -> dict:
    data = exe_path.read_bytes()
    offsets = {tok: {"ascii": [], "wide": []} for tok in EVIDENCE_TOKENS}

    # Exact printable runs; matches the token extraction used during analysis.
    for m in re.finditer(rb"[ -~]{3,}", data):
        start = m.start()
        run = m.group()
        try:
            text = run.decode("ascii")
        except UnicodeDecodeError:
            continue
        if text in TOKEN_SET and len(offsets[text]["ascii"]) < OFFSET_LIMIT:
            offsets[text]["ascii"].append(start)
    for m in re.finditer(rb"(?:[ -~]\x00){3,}", data):
        start = m.start()
        run = m.group()
        try:
            text = run.decode("utf-16le")
        except UnicodeDecodeError:
            continue
        if text in TOKEN_SET and len(offsets[text]["wide"]) < OFFSET_LIMIT:
            offsets[text]["wide"].append(start)

    found = {
        tok: {
            "ascii": [f"0x{o:x}" for o in vals["ascii"]],
            "wide": [f"0x{o:x}" for o in vals["wide"]],
        }
        for tok, vals in offsets.items()
        if vals["ascii"] or vals["wide"]
    }
    missing = sorted(tok for tok in EVIDENCE_TOKENS if tok not in found)
    return {
        "uc_ascii_count": data.count(b"UC_"),
        "uc_wide_count": data.count("UC_".encode("utf-16le")),
        "tokens": found,
        "missing_tokens": missing,
        "_raw_offsets": offsets,
    }


def parse_ini_entries(text: str) -> list[dict]:
    entries = []
    section = None
    for line_no, raw in enumerate(text.splitlines(), 1):
        if line_no == 1:
            raw = raw.lstrip("\ufeff")
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
            if section.startswith("/Script/"):
                section = section[len("/Script/"):]
            continue
        if not stripped or stripped.startswith((";", "#")) or "=" not in stripped:
            continue
        key_part, value = stripped.split("=", 1)
        entries.append({
            "line": line_no,
            "section": section,
            "raw_key": key_part.strip(),
            "key": key_part.strip().lstrip("+-"),
            "value": value.strip(),
        })
    return entries


def find_first(entries: list[dict], section: str, key: str) -> dict | None:
    for e in entries:
        if e["section"] == section and e["key"] == key:
            return e
    return None


def parse_achievements(entries: list[dict]) -> list[dict]:
    out = []
    for e in entries:
        if e["section"] != "Bacchus.BCS_DeveloperSettings_Achievement" or e["raw_key"] != "+Achievements":
            continue
        value = e["value"]
        ident = re.search(r'Id="([^"]*)"', value)
        api = re.search(r'PlatformApiName="([^"]*)"', value)
        stat = re.search(r'\bStatId="([^"]*)"', value)
        stats = re.search(r'\bStatIds=\(([^)]*)\)', value)
        threshold = re.search(r'\bStatThreshold=([0-9.]+)', value)
        rec = {
            "id": ident.group(1) if ident else None,
            "platform_api_name": api.group(1) if api else None,
            "stat_id": stat.group(1) if stat else None,
            "stat_ids": re.findall(r'"([^"]+)"', stats.group(1)) if stats else [],
            "stat_threshold": threshold.group(1) if threshold else None,
            "config_line": e["line"],
        }
        out.append(rec)
    return out


def parse_stats(entries: list[dict]) -> list[dict]:
    out = []
    for e in entries:
        if e["section"] != "Bacchus.BCS_DeveloperSettings_Achievement" or e["raw_key"] != "+Stats":
            continue
        value = e["value"]
        ident = re.search(r'Id="([^"]*)"', value)
        kind = re.search(r'\bKind=([A-Za-z]+)', value)
        drink = re.search(r'\bDrinkID=([0-9]+)', value)
        ending = re.search(r'\bEndingID=([0-9]+)', value)
        out.append({
            "id": ident.group(1) if ident else None,
            "kind": kind.group(1) if kind else None,
            "drink_id": int(drink.group(1)) if drink else None,
            "ending_id": int(ending.group(1)) if ending else None,
            "config_line": e["line"],
        })
    return out


def parse_languages(entries: list[dict]) -> list[dict]:
    out = []
    for e in entries:
        if e["section"] != "Bacchus.BCS_DeveloperSettings_UserSettings" or e["raw_key"] != "+SupportedLanguages":
            continue
        value = e["value"]
        culture = re.search(r'CultureName="([^"]*)"', value)
        steam = re.search(r'SteamLanguage="([^"]*)"', value)
        loc = re.search(r'DisplayName=LOCTABLE\("([^"]+)",\s*"([^"]+)"\)', value)
        out.append({
            "culture_name": culture.group(1) if culture else None,
            "steam_language": steam.group(1) if steam else None,
            "display_table": loc.group(1) if loc else None,
            "display_key": loc.group(2) if loc else None,
            "config_line": e["line"],
        })
    return out


def parse_game_config(text: str) -> dict:
    entries = parse_ini_entries(text)
    us_section = "Bacchus.BCS_DeveloperSettings_UserSettings"
    ach_section = "Bacchus.BCS_DeveloperSettings_Achievement"
    eos_section = "Bacchus.BCS_DeveloperSettings_EOS"

    general = {}
    for key in ("ProjectID", "ProjectName", "CopyrightNotice", "CompanyName",
                "ProjectDisplayedTitle", "ProjectVersion"):
        e = find_first(entries, "EngineSettings.GeneralProjectSettings", key)
        if e:
            general[key] = {"value": e["value"], "config_line": e["line"]}

    us_keys = [
        "MasterSoundClass", "BGMSoundClass", "SESoundClass", "VoiceSoundClass",
        "UserSettingsSoundMix", "SettingMenuWidgetClass", "GameMenuWidgetClass",
        "TitleMap", "MainGameMap", "OpenSettingMenuAction",
        "OpenSettingMenuMappingContext", "OpenSettingMenuMappingPriority",
        "DebugMappingContext", "DebugMappingPriority", "DefaultVolume",
    ]
    user_settings = {}
    for key in us_keys:
        e = find_first(entries, us_section, key)
        if e:
            user_settings[key] = {"value": e["value"], "config_line": e["line"]}

    languages = parse_languages(entries)
    achievements = parse_achievements(entries)
    stats = parse_stats(entries)

    eos_entries = [e for e in entries if e["section"] == eos_section]
    eos = {
        "section_present": bool(eos_entries),
        "section_start_line": eos_entries[0]["line"] if eos_entries else None,
        "credential_key_names_present": sorted(
            e["key"] for e in eos_entries
            if any(tag in e["key"].lower() for tag in ("productid", "clientid", "clientsecret"))
        ),
        "values_redacted": True,
        "deployment_entries": sum(1 for e in eos_entries if e["raw_key"] == "+Deployments"),
    }

    # Backend class declarations only; no credential values.
    backend_classes = [
        e["value"] for e in entries
        if e["section"] == ach_section and e["key"] == "BackendClasses"
    ]
    epic_backend_classes = [
        e["value"] for e in entries
        if e["section"] == ach_section and e["key"] == "EpicBackendClasses"
    ]

    demo = {}
    for key in ("DemoLabel", "DemoSteamAppId"):
        e = find_first(entries, "Bacchus.BCS_DeveloperSettings_Demo", key)
        if e:
            demo[key] = {"value": e["value"], "config_line": e["line"]}

    return {
        "entries": entries,
        "general_project_settings": general,
        "user_settings_section": {
            "section": us_section,
            "keys": user_settings,
            "supported_languages_count": len(languages),
            "supported_languages": languages,
        },
        "achievement_section": {
            "section": ach_section,
            "backend_classes": backend_classes,
            "epic_backend_classes": epic_backend_classes,
            "achievements_count": len(achievements),
            "stats_count": len(stats),
            "achievements": achievements,
            "stats": stats,
        },
        "eos_section": eos,
        "demo_section": demo,
    }


def parse_engine_config(text: str) -> dict:
    entries = parse_ini_entries(text)
    picks = [
        ("EngineSettings.GameMapsSettings", "GameDefaultMap"),
        ("EngineSettings.GameMapsSettings", "EditorStartupMap"),
        ("Engine.Engine", "GameUserSettingsClassName"),
        ("Engine.Engine", "WorldSettingsClassName"),
        ("PlatformFeatures", "SaveGameSystemModule"),
        ("OnlineSubsystem", "DefaultPlatformService"),
        ("OnlineSubsystemSteam", "bEnabled"),
        ("OnlineSubsystemSteam", "SteamDevAppId"),
        ("OnlineSubsystemSteam", "SteamAppId"),
        ("EOSSDK", "ProductName"),
    ]
    facts = {}
    for section, key in picks:
        e = find_first(entries, section, key)
        if e:
            facts[f"{section}.{key}"] = {"value": e["value"], "config_line": e["line"]}
    redirects = []
    for e in entries:
        if e["section"] == "CoreRedirects" and e["key"] == "PropertyRedirects":
            if "BCS_SaveGame" in e["value"] or "BCS_PlayerProgressSubsystem" in e["value"]:
                redirects.append({"line": e["line"], "value": e["value"]})
    return {"facts": facts, "save_progress_redirects": redirects}


def repak_run(repak: str, args: list[str], binary: bool = False):
    proc = subprocess.run([repak, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(
            "repak failed (%s): %s" % (" ".join(args), proc.stderr.decode("utf-8", "replace")[:500])
        )
    return proc.stdout if binary else proc.stdout.decode("utf-8", "replace")


def scan_original(original: Path, repak: str | None) -> dict:
    exe_path = original / EXE_REL
    utoc_path = original / UTOC_REL
    pak_path = original / PAK_REL
    steam_dir = original / STEAM_REL
    vdf_path = original / VDF_REL

    for p in (exe_path, utoc_path, pak_path):
        if not p.is_file():
            raise FileNotFoundError(f"missing original artifact: {p}")

    report = {
        "scan_version": "1.0",
        "original_root": str(original),
        "artifacts": {
            "exe": artifact(exe_path),
            "utoc": artifact(utoc_path),
            "pak": artifact(pak_path),
            "steam_achievements_json": artifact(steam_dir / "achievements.json"),
            "steam_stats_json": artifact(steam_dir / "stats.json"),
            "steam_supported_languages_txt": artifact(steam_dir / "supported_languages.txt"),
            "steam_configs_user_ini": artifact(steam_dir / "configs.user.ini"),
            "steam_configs_app_ini": artifact(steam_dir / "configs.app.ini"),
            "steam_appid_txt": artifact(steam_dir / "steam_appid.txt"),
            "steam_input_vdf": artifact(vdf_path),
        },
    }

    # 1. Executable strings / UC_ scan
    exe_scan = scan_exe_tokens(exe_path)
    report["exe_scan"] = exe_scan

    # 2. IoStore TOC readable asset references
    utoc_data = utoc_path.read_bytes()
    asset_refs = sorted({m.decode("ascii") for m in re.findall(
        rb"[A-Za-z0-9_./-]+\.(?:uasset|umap|ubulk|uexp)", utoc_data)})
    asset_stems = sorted({x.rsplit("/", 1)[-1].rsplit(".", 1)[0] for x in asset_refs})
    clue_prefixes = [
        "WB_AutoSaveToast", "WB_Setting", "SMix_UserSettings", "SYS_SETTINGS_",
        "SYS_CONTINUE_", "SYS_STARTUP_", "CS_Title_Continue", "CS_Title_Settings",
        "CS_Title_NewGame", "CS_Title_Exit", "IMC_SettingMenu",
        "IA_OpenSettingMenu", "DA_LocalizeTextData_System", "BP_GameMode_Boot",
        "BP_PlayerController_Boot", "WB_Boot", "WB_Title", "WB_GameMenu",
        "WB_Ending", "WB_CoinFlipResult",
    ]
    report["utoc_scan"] = {
        "uc_ascii_count": utoc_data.count(b"UC_"),
        "uc_wide_count": utoc_data.count("UC_".encode("utf-16le")),
        "asset_file_refs_count": len(asset_refs),
        "uasset_refs_count": sum(1 for x in asset_refs if x.endswith(".uasset")),
        "asset_stems_count": len(asset_stems),
        "clue_assets": [x for x in asset_refs if any(x.startswith(p) for p in clue_prefixes)],
        "uc_asset_refs": [x for x in asset_refs if "UC_" in x],
    }

    # 3. Pak listing, config extraction and safe summaries
    pak_report = {
        "repak_available": bool(repak),
        "entry_count": None,
        "ini_entry_count": None,
        "sav_entries": [],
        "uc_path_entries": [],
        "game_config_entries": [],
        "engine_game_user_settings_entries": [],
        "raw_pak_uc_ascii_hits": count_bytes_streaming(pak_path, b"UC_"),
    }
    configs = {}
    config_texts = {}
    if repak:
        listing = repak_run(repak, ["list", str(pak_path)])
        entries = [ln for ln in listing.splitlines() if ln.strip()]
        pak_report["entry_count"] = len(entries)
        pak_report["ini_entry_count"] = sum(1 for x in entries if x.endswith(".ini"))
        pak_report["sav_entries"] = [x for x in entries if x.endswith(".sav")]
        pak_report["uc_path_entries"] = [x for x in entries if "UC_" in x]
        game_cfg = [x for x in entries if x.startswith(GAME_DIR + "/Config/") and x.endswith(".ini")]
        pak_report["game_config_entries"] = sorted(game_cfg)
        pak_report["engine_game_user_settings_entries"] = [
            x for x in entries if x.endswith("GameUserSettings.ini")
        ]
        for entry in sorted(game_cfg) + ["Engine/Config/BaseGameUserSettings.ini"]:
            raw = repak_run(repak, ["get", str(pak_path), entry], binary=True)
            config_texts[entry] = raw.decode("utf-8-sig")
            sha = hashlib.sha256(raw).hexdigest()
            info = {
                "sha256": sha,
                "bytes": len(raw),
                "lines": len(config_texts[entry].splitlines()),
            }
            if entry.endswith("DefaultGame.ini"):
                parsed = parse_game_config(config_texts[entry])
                entries_parsed = parsed.pop("entries")
                info["parsed"] = parsed
                config_texts["__entries_DefaultGame.ini"] = entries_parsed
            elif entry.endswith("DefaultEngine.ini"):
                parsed = parse_engine_config(config_texts[entry])
                info["parsed"] = parsed
            elif entry.endswith("DefaultUINavSettings.ini"):
                e = find_first(parse_ini_entries(config_texts[entry]),
                               "UINavigation.UINavSettings", "EnhancedInputContext")
                info["parsed"] = {"EnhancedInputContext": e["value"] if e else None}
            # Engine defaults have no credential fields; store short summary only.
            configs[entry] = info
    report["pak_scan"] = pak_report
    report["configs"] = configs

    # 4. Steam settings metadata
    steam = {}
    if (steam_dir / "achievements.json").is_file():
        ach = json.loads((steam_dir / "achievements.json").read_text(encoding="utf-8"))
        steam["achievements"] = {
            "count": len(ach),
            "names": [x["name"] for x in ach],
            "display_names": {x["name"]: x["displayName"] for x in ach},
            "all_hidden_false": all(x.get("hidden") is False for x in ach),
        }
    if (steam_dir / "stats.json").is_file():
        stats = json.loads((steam_dir / "stats.json").read_text(encoding="utf-8"))
        steam["stats"] = {
            "count": len(stats),
            "names": [x["name"] for x in stats],
            "types": sorted({x.get("type") for x in stats}),
            "defaults_zero": all(x.get("default") == 0 and x.get("global") == 0 for x in stats),
        }
    if (steam_dir / "supported_languages.txt").is_file():
        langs = [x.strip() for x in (steam_dir / "supported_languages.txt").read_text(
            encoding="utf-8-sig").splitlines() if x.strip()]
        steam["supported_languages_txt"] = {"count": len(langs), "values": langs}
    if (steam_dir / "steam_appid.txt").is_file():
        steam["appid"] = (steam_dir / "steam_appid.txt").read_text(encoding="utf-8-sig").strip()
    if (steam_dir / "configs.user.ini").is_file():
        user = {}
        for ln in (steam_dir / "configs.user.ini").read_text(encoding="utf-8-sig").splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                if k.strip() == "language":
                    user["language"] = v.strip()
        steam["configs_user"] = user
    if (steam_dir / "configs.app.ini").is_file():
        dlcs = []
        unlock_all = None
        for ln in (steam_dir / "configs.app.ini").read_text(encoding="utf-8-sig").splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                if k.strip() == "unlock_all":
                    unlock_all = v.strip()
                elif k.strip().isdigit():
                    dlcs.append({"id": k.strip(), "name": v.strip()})
        steam["configs_app"] = {"unlock_all": unlock_all, "dlcs": dlcs}
    if vdf_path.is_file():
        vdf = vdf_path.read_text(encoding="utf-8", errors="replace")
        action_sets = sorted(set(re.findall(r'^\t\t"([A-Za-z0-9_]+)"\s*$', vdf, re.M)))
        steam["steam_input"] = {
            "sha256": sha256_file(vdf_path),
            "action_sets": action_sets,
            "has_ps4_controller_template": "controller_ps4" in vdf,
        }
    report["steam"] = steam

    # Cross-file consistency checks (only when repak/config extraction succeeded).
    cross = {}
    game_cfg = configs.get(GAME_DIR + "/Config/DefaultGame.ini", {}).get("parsed")
    if game_cfg and "achievements" in steam:
        cfg = game_cfg["achievement_section"]
        cross["achievement_ids_match_config"] = (
            sorted(x["id"] for x in cfg["achievements"]) == sorted(steam["achievements"]["names"])
        )
        cross["stats_ids_match_config"] = (
            sorted(x["id"] for x in cfg["stats"]) == sorted(steam["stats"]["names"])
        )
        cfg_langs = []
        for lang in game_cfg["user_settings_section"]["supported_languages"]:
            steam_lang = lang.get("steam_language") or ""
            cfg_langs.extend(x for x in steam_lang.split(",") if x)
        steam_langs = steam.get("supported_languages_txt", {}).get("values", [])
        cross["config_steam_language_tokens"] = sorted(set(cfg_langs))
        cross["steam_file_languages_all_in_config"] = set(steam_langs).issubset(set(cfg_langs))
        cross["config_extra_steam_language_tokens"] = sorted(set(cfg_langs) - set(steam_langs))
        cross["supported_languages_exact_match"] = sorted(cfg_langs) == sorted(steam_langs)
    cross["no_sav_entries_in_pak"] = len(pak_report["sav_entries"]) == 0
    cross["no_uc_paths_in_pak_listing"] = len(pak_report["uc_path_entries"]) == 0
    cross["no_uc_assets_in_utoc_refs"] = len(report["utoc_scan"]["uc_asset_refs"]) == 0
    report["cross_checks"] = cross

    return report, config_texts


def strip_private(report: dict) -> dict:
    # Internal raw offsets are large lists/tuples; convert to hex string lists already done.
    report.get("exe_scan", {}).pop("_raw_offsets", None)
    return report


def lookup_path(obj, path: list[str]):
    cur = obj
    for key in path:
        if isinstance(cur, dict):
            cur = cur[key]
        elif isinstance(cur, list):
            cur = cur[int(key)]
        else:
            raise KeyError(f"cannot descend through {type(cur)} at {key}")
    return cur


def verify_schema(schema_path: Path, report: dict, original: Path, config_texts: dict) -> list[str]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    exe_bytes = (original / EXE_REL).read_bytes()

    # 1. Artifact SHA-256 baseline
    baseline = schema.get("evidence_baseline", {})
    for key, expected in baseline.get("artifact_sha256", {}).items():
        actual = report.get("artifacts", {}).get(key, {}).get("sha256")
        if actual != expected:
            errors.append(f"artifact hash mismatch {key}: expected {expected} actual {actual}")
    for key, expected in baseline.get("config_sha256", {}).items():
        actual = report.get("configs", {}).get(key, {}).get("sha256")
        if actual != expected:
            errors.append(f"config hash mismatch {key}: expected {expected} actual {actual}")
    for key, expected in baseline.get("config_bytes", {}).items():
        actual = report.get("configs", {}).get(key, {}).get("bytes")
        if actual != expected:
            errors.append(f"config bytes mismatch {key}: expected {expected} actual {actual}")

    # 2. Evidence entries anywhere in schema JSON
    evidence_counts = {"exe": 0, "config": 0, "utoc_asset": 0}

    def walk(node):
        if isinstance(node, dict):
            etype = node.get("type")
            if etype in ("exe_ascii", "exe_wide"):
                token = node.get("text")
                off_s = node.get("offset", "")
                try:
                    off = int(off_s, 16)
                except (TypeError, ValueError):
                    errors.append(f"bad exe offset {off_s!r} for {token!r}")
                    off = -1
                if off >= 0 and token is not None:
                    raw = token.encode("ascii") if etype == "exe_ascii" else token.encode("utf-16le")
                    if exe_bytes[off:off + len(raw)] != raw:
                        errors.append(
                            f"exe evidence mismatch at {off_s}: expected {token!r} ({etype})"
                        )
                evidence_counts["exe"] += 1
            elif etype == "config":
                fname = node.get("file")
                line_no = node.get("line")
                contains = node.get("contains")
                text = config_texts.get(fname)
                if text is None:
                    errors.append(f"config evidence references unknown file {fname!r}")
                else:
                    lines = text.splitlines()
                    if not isinstance(line_no, int) or not (1 <= line_no <= len(lines)):
                        errors.append(f"config line out of range {fname}:{line_no}")
                    elif contains is not None and contains not in lines[line_no - 1]:
                        errors.append(f"config line mismatch {fname}:{line_no}: {contains!r}")
                evidence_counts["config"] += 1
            elif etype == "utoc_asset":
                needle = node.get("contains")
                assets = [a for a in report.get("utoc_scan", {}).get("clue_assets", [])
                          if needle in a] if needle else []
                presence = report.get("utoc_scan", {}).get("type_presence", {}).get(needle, 0)
                if needle and not assets and not presence:
                    errors.append(f"utoc asset evidence not found: {needle!r}")
                evidence_counts["utoc_asset"] += 1
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)

    # 3. Invariants (dotted/path lookups)
    for item in schema.get("scan_invariants", []):
        path = item.get("path")
        expected = item.get("value")
        try:
            actual = lookup_path(report, path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"invariant path missing {path}: {exc}")
            continue
        if actual != expected:
            errors.append(f"invariant mismatch {path}: expected {expected!r} actual {actual!r}")

    # 4. Field token existence cross-check: every field/name entry's field_name must
    # appear in report exe tokens unless it is marked config_only.
    def check_fields(node):
        if isinstance(node, dict):
            if node.get("_kind") == "field" and not node.get("config_only"):
                name = node.get("name")
                if name and name not in report["exe_scan"]["tokens"]:
                    errors.append(f"field token not observed in exe: {name!r}")
            for value in node.values():
                check_fields(value)
        elif isinstance(node, list):
            for value in node:
                check_fields(value)

    check_fields(schema)
    print(
        "verified evidence entries: exe=%d config=%d utoc_asset=%d; invariants=%d; errors=%d"
        % (evidence_counts["exe"], evidence_counts["config"], evidence_counts["utoc_asset"],
           len(schema.get("scan_invariants", [])), len(errors))
    )
    return errors


def add_utoc_type_presence(report: dict, utoc_stems: list[str]) -> None:
    # Presence counts for selected clue tokens are stored so schema evidence can
    # assert an asset type exists without embedding a full 5k asset list.
    needles = [
        "WB_AutoSaveToast", "WB_Setting", "SMix_UserSettings",
        "SYS_SETTINGS_000", "SYS_SETTINGS_010", "SYS_SETTINGS_020",
        "SYS_SETTINGS_030", "SYS_CONTINUE_000", "SYS_CONTINUE_010",
        "SYS_CONTINUE_020", "SYS_STARTUP_000", "SYS_STARTUP_010",
        "CS_Title_Continue", "CS_Title_Settings", "CS_Title_NewGame",
        "CS_Title_Exit", "IMC_SettingMenu", "IA_OpenSettingMenu",
        "DA_LocalizeTextData_System", "BP_GameMode_Boot",
        "BP_PlayerController_Boot", "WB_Boot", "WB_Title", "WB_GameMenu",
        "WB_Ending", "WB_CoinFlipResult",
    ]
    report["utoc_scan"]["type_presence"] = {
        n: sum(1 for s in utoc_stems if s == n or s.startswith(n + "_") or s.startswith(n))
        for n in needles
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original", default=DEFAULT_ORIGINAL)
    ap.add_argument("--repak", default=None, help="path to repak CLI (optional; needed for configs)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    ap.add_argument("--verify-schema", default=None, help="verify schema JSON against live scan")
    args = ap.parse_args()

    original = Path(args.original)
    repak = args.repak or shutil.which("repak")
    report, config_texts = scan_original(original, repak)

    # Add utoc type presence using raw TOC scan (need stems from report's refs not stored).
    utoc_data = (original / UTOC_REL).read_bytes()
    refs = sorted({m.decode("ascii") for m in re.findall(
        rb"[A-Za-z0-9_./-]+\.(?:uasset|umap|ubulk|uexp)", utoc_data)})
    stems = sorted({x.rsplit("/", 1)[-1].rsplit(".", 1)[0] for x in refs})
    add_utoc_type_presence(report, stems)
    # Include the filtered asset refs for checker lookup and summary counts.
    report["utoc_scan"]["clue_assets"] = sorted(set(report["utoc_scan"]["clue_assets"]))

    report = strip_private(report)

    if args.verify_schema:
        errors = verify_schema(Path(args.verify_schema), report, original, config_texts)
        if errors:
            for err in errors:
                print("SCHEMA ERROR: " + err)
        else:
            print("SCHEMA VERIFICATION: OK")
        if args.out:
            Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=True), encoding="ascii")
        return 1 if errors else 0

    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=True), encoding="ascii")
        print(f"wrote {args.out} ({Path(args.out).stat().st_size} bytes)")
    else:
        print(json.dumps({
            "artifacts": report["artifacts"],
            "exe_uc": [report["exe_scan"]["uc_ascii_count"], report["exe_scan"]["uc_wide_count"]],
            "exe_tokens_found": len(report["exe_scan"]["tokens"]),
            "exe_missing_tokens": report["exe_scan"]["missing_tokens"],
            "utoc": {k: v for k, v in report["utoc_scan"].items() if k != "clue_assets"},
            "pak": report["pak_scan"],
            "configs": {k: {kk: vv for kk, vv in v.items() if kk != "parsed"}
                        for k, v in report["configs"].items()},
            "steam_counts": {
                "achievements": report["steam"].get("achievements", {}).get("count"),
                "stats": report["steam"].get("stats", {}).get("count"),
                "languages": report["steam"].get("supported_languages_txt", {}).get("count"),
            },
        }, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
