#!/usr/bin/env python3
"""BCS <-> legacy DGRS field-mapping audit for fix10 (helper agent-46).

Independent, deterministic review artifact for the PS4 BCS persistence fix.
It does not modify any codec: it enumerates every property of the recovered
original schemas (analysis/gameplay/save_format_recovered.json), declares the
reviewed mapping to the legacy clean-room structs in src/save/include, and
mechanically checks that:

  * every recovered BCS property has exactly one mapping row (none silently
    dropped, none invented);
  * every referenced legacy field actually exists in the declared C++ struct
    and records its header line number;
  * every field of the legacy structs is either mapped or explicitly listed as
    legacy-only (no silent loss on the PS4 switch);
  * the recovered schema counts match the documented counts (46/12/2/3/2/18).

The classification + note strings are the review findings.  `--emit` writes the
committed evidence JSON under reports/evidence/fix10/agent46/ and `--check`
verifies the on-disk JSON matches a fresh run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.fix10.agent46.field_mapping_audit.v1"
GENERATOR = "tools/rev/fix10_agent46_field_mapping_audit.py"
DEFAULT_OUT = Path("reports/evidence/fix10/agent46/field_mapping_audit.json")
SCHEMA_JSON = Path("analysis/gameplay/save_format_recovered.json")

# Legacy struct -> header file.
LEGACY_STRUCTS = {
    "ProfileSave": "src/save/include/dg/save/gameplay.hpp",
    "SearchState": "src/save/include/dg/save/gameplay.hpp",
    "SoulAssignment": "src/save/include/dg/save/gameplay.hpp",
    "RabbitAssignment": "src/save/include/dg/save/gameplay.hpp",
    "ChallengeSave": "src/save/include/dg/save/gameplay.hpp",
    "SystemSave": "src/save/include/dg/save/gameplay.hpp",
    "GameUserSettings": "src/save/include/dg/save/game_user_settings.hpp",
}

EXPECTED_COUNTS = {
    "BCS_SaveGame": 46,
    "BCS_SearchSaveState": 12,
    "BCS_SearchSavedSoulAssignment": 2,
    "BCS_SearchSavedRabbitAssignment": 3,
    "BCS_SystemSaveGame": 2,
    "BCS_GameUserSettings": 18,
}

# (schema, bcs_property, legacy_struct_or_None, legacy_field_or_None,
#  classification, severity, note)
MAPPING = [
    # ------------------------------------------------------------------ profile
    ("BCS_SaveGame", "SaveDataVersion", None, None, "policy_not_in_legacy", "info",
     "Legacy DGRS carries schemaVersion in its own envelope (kProfileSchemaVersion=2, gameplay.hpp:28). "
     "Original captures carry SaveDataVersion=3 (bcs_save.hpp:48-50); writer must set 3 for new saves, not map legacy schemaVersion."),
    ("BCS_SaveGame", "ClearRoundIndex", "ProfileSave", "clear_round_index", "mapped", "info",
     "direct int; runtime clamps to level round count on import (search_runtime.cpp:513-520)."),
    ("BCS_SaveGame", "GameLevel", "ProfileSave", "game_level", "mapped_default_mismatch", "warn",
     "legacy default 0 (gameplay.hpp:127) vs BCS default 1 (doc 5.1 #2); SearchRuntime::import_profile seeds <=0 to 1 "
     "(search_runtime.cpp:490-494), so a naive fresh-profile conversion writes GameLevel=0 (non-default property) where the original default object omits it."),
    ("BCS_SaveGame", "LevelWinCount", "ProfileSave", "level_win_count", "mapped", "info",
     "direct int."),
    ("BCS_SaveGame", "ChallengeMaxStartedInternalLevel", "ChallengeSave", "max_started_internal_level",
     "mapped_cross_file", "warn",
     "lives in the separate legacy challenge.sav, not the profile; BCS_SaveGame carries it (slot split GameData/ChallengeData is p12-open-7). "
     "legacy default 0 vs BCS default 1 (doc 5.1 #4)."),
    ("BCS_SaveGame", "ChallengeBattleRound", "ChallengeSave", "battle_round", "mapped_cross_file", "warn",
     "separate legacy challenge.sav -> BCS_SaveGame field."),
    ("BCS_SaveGame", "bChallengeBattleUsesLevel4", "ChallengeSave", "battle_uses_level4",
     "mapped_cross_file", "warn",
     "separate legacy challenge.sav -> BCS_SaveGame field."),
    ("BCS_SaveGame", "ChallengeBGMGameLevel", "ChallengeSave", "bgm_game_level", "mapped_cross_file", "warn",
     "separate legacy challenge.sav -> BCS_SaveGame field."),
    ("BCS_SaveGame", "EachRoundWinCounts", "ProfileSave", "each_round_win_counts",
     "mapped_token_int_map", "warn",
     "legacy map<string,int> with decimal-int keys -> Map<Int,Int>; drop/report non-numeric keys; BcsMap preserves insertion order."),
    ("BCS_SaveGame", "UnlockedDrinkIDs", "ProfileSave", "unlocked_drink_ids",
     "mapped_token_int_array", "warn",
     "legacy decimal-string tokens -> Array<Int>; runtime already drops non-numeric tokens on import (search_runtime.cpp:528-534)."),
    ("BCS_SaveGame", "CurrentSkillItemIDs", "ProfileSave", "current_skill_item_ids",
     "mapped_token_int_array", "warn",
     "pass-through in SearchRuntime (search_runtime.cpp:903); sanitize_id_list accepts non-numeric strings -> conversion must drop/report them."),
    ("BCS_SaveGame", "SkillItemRanks", "ProfileSave", "skill_item_ranks",
     "mapped_token_int_map", "warn",
     "legacy map<string,int> decimal keys -> Map<Int,Int>; runtime already drops non-numeric keys (search_runtime.cpp:546-551)."),
    ("BCS_SaveGame", "SeenSkillRanks", "ProfileSave", "seen_skill_ranks",
     "mapped_token_int_map", "warn",
     "pass-through in SearchRuntime (search_runtime.cpp:907); decimal-string keys -> Map<Int,Int>."),
    ("BCS_SaveGame", "AchievedEndingIDs", "ProfileSave", "achieved_ending_ids",
     "mapped_token_int_array", "warn",
     "legacy decimal-string tokens -> Array<Int>."),
    ("BCS_SaveGame", "EndingIDsReachedThisRun", "ProfileSave", "ending_ids_reached_this_run",
     "mapped_token_int_array", "warn",
     "pass-through in SearchRuntime (search_runtime.cpp:903); decimal-string tokens -> Array<Int>."),
    ("BCS_SaveGame", "bHasSeenFamRuleSuggest", "ProfileSave", "has_seen_fam_rule_suggest", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bHasSeenDrinkDeckHelp", "ProfileSave", "has_seen_drink_deck_help", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bHasSeenFirstPlayHelp", "ProfileSave", "has_seen_first_play_help", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bHasSeenLevelHelp", "ProfileSave", "has_seen_level_help", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bHasSeenFamTrickHelp", "ProfileSave", "has_seen_fam_trick_help", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bHasAcquiredRabbitMemo", "ProfileSave", "has_acquired_rabbit_memo", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "AcquiredTipIDs", "ProfileSave", "acquired_tip_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "ReadTipIDs", "ProfileSave", "read_tip_ids", "mapped_name_array", "info",
     "pass-through in SearchRuntime (search_runtime.cpp:904); vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "SeenPaintingIDs", "ProfileSave", "seen_painting_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "bHasPressedChallengeButton", "ProfileSave", "has_pressed_challenge_button", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bFamInRoom", "ProfileSave", "fam_in_room", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "bFamRoomMorningTalkPending", "ProfileSave", "fam_room_morning_talk_pending", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "OneNightCount", "ProfileSave", "one_night_count", "mapped", "info",
     "direct int."),
    ("BCS_SaveGame", "bHasWonAgainstFam", "ProfileSave", "has_won_against_fam", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "AlcoholMax", None, None, "missing_in_legacy", "high",
     "no ProfileSave field; the port's runtime derives bar alcohol limits dynamically, so the original persisted AlcoholMax has no legacy source."),
    ("BCS_SaveGame", "PersistentAlcoholMaxBonus", None, None, "missing_in_legacy", "high",
     "no ProfileSave field; original persisted permanent alcohol-max bonus has no legacy source."),
    ("BCS_SaveGame", "Coins", "ProfileSave", "coins", "mapped", "info",
     "direct int."),
    ("BCS_SaveGame", "LP", None, None, "missing_in_legacy", "high",
     "no ProfileSave field; LP exists only as runtime progress (main_game_session.cpp:2412 set_lp) and a hypothesized LP==0 bust predicate (bar_rules.cpp:3470-3472), neither persisted in legacy ProfileSave."),
    ("BCS_SaveGame", "InitialActiveTrickCount", None, None, "missing_in_legacy", "high",
     "no ProfileSave field; original persisted initial active trick count has no legacy source."),
    ("BCS_SaveGame", "PlayerLevel", "ProfileSave", "player_level", "mapped_default_mismatch", "warn",
     "legacy default 0 (gameplay.hpp:117) vs BCS default 1 (doc 5.1 #34); a fresh legacy profile writes PlayerLevel=0 (non-default) where the original default object omits it."),
    ("BCS_SaveGame", "TotalXP", "ProfileSave", "total_xp", "mapped", "info",
     "direct int."),
    ("BCS_SaveGame", "Difficulty", None, None, "missing_in_legacy", "high",
     "BCS enum EBCS_Difficulty (Normal/Hard, doc 5.1 #36) has no ProfileSave field; legacy code only parses a difficulty summary table (bar_runtime_parse3.cpp:439-463), no persisted difficulty value exists."),
    ("BCS_SaveGame", "RunAlcoholConsumed", "ProfileSave", "run_alcohol_consumed", "mapped_lossy", "warn",
     "legacy double (gameplay.hpp:119) vs BCS Int (doc 5.1 #37); truncate/round policy needed."),
    ("BCS_SaveGame", "bBarDrinkBonusPending", "ProfileSave", "bar_drink_bonus_pending", "mapped", "info",
     "direct bool."),
    ("BCS_SaveGame", "LastSavedTime", "ProfileSave", "last_saved_time", "mapped_convert", "warn",
     "legacy sanitized string <=64 chars (sanitize_timestamp, gameplay.cpp:657) vs BCS DateTime u64 ticks tag 0x08 (doc 5.1 #39); conversion/reject policy needed; legacy default '' vs BCS 0."),
    ("BCS_SaveGame", "AcquiredSoulCounts", "ProfileSave", "acquired_soul_counts", "mapped_name_int_map", "info",
     "map<string,int> <-> Map<Name,Int>; soul ids are Name strings."),
    ("BCS_SaveGame", "OwnedKeyItemIDs", "ProfileSave", "owned_key_item_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "EverAcquiredKeyItemIDs", "ProfileSave", "ever_acquired_key_item_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "PendingNextRoundSoulIDs", "ProfileSave", "pending_next_round_soul_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>."),
    ("BCS_SaveGame", "RecentAcquiredSoulIDs", "ProfileSave", "recent_acquired_soul_ids", "mapped_name_array", "info",
     "vector<string> <-> Array<Name>; runtime enforces native cap 5 (search_runtime.cpp:725-734)."),
    ("BCS_SaveGame", "SearchState", "ProfileSave", "search", "mapped_struct", "warn",
     "nested struct; legacy SearchState holds 2 extra fields and bWin default differs; BcsSaveGameFile does not expose whether SearchState was present (bcs_save.cpp:1035-1048)."),

    # -------------------------------------------------------------- search state
    ("BCS_SearchSaveState", "bInProgress", "SearchState", "in_progress", "mapped", "info",
     "direct bool."),
    ("BCS_SearchSaveState", "bWin", "SearchState", "win", "mapped_default_mismatch", "high",
     "BCS default TRUE (probe34, doc 5.2) vs legacy default false (gameplay.hpp:68). SearchRuntime derives last_result from "
     "in_progress/win: !in_progress && !win -> None, else Win/Lose (search_runtime.cpp:626-636). Loading a default GameData.sav yields "
     "search_state.win=true -> fresh profile reads as Win. The typed file does not record whether SearchState was present "
     "(bcs_save.cpp:1035-1048), and the writer omits bWin=true (bcs_save.cpp:681), so an explicit presence/fresh policy is required."),
    ("BCS_SearchSaveState", "PlayerAlcohol", "SearchState", "player_alcohol", "mapped_lossy", "warn",
     "legacy double (gameplay.hpp:69) vs BCS Int; runtime clamps double and casts to int for rules (search_runtime.cpp:355,640)."),
    ("BCS_SearchSaveState", "FamAlcohol", "SearchState", "fam_alcohol", "mapped_lossy", "warn",
     "legacy double (gameplay.hpp:70) vs BCS Int."),
    ("BCS_SearchSaveState", "RemainingSearchCount", "SearchState", "remaining_search_count", "mapped", "info",
     "signed int32; runtime keeps negative values (search_runtime.cpp:651-657)."),
    ("BCS_SearchSaveState", "MaxSearchCount", "SearchState", "max_search_count", "mapped", "info",
     "direct int."),
    ("BCS_SearchSaveState", "SoulAssignments", "SearchState", "soul_assignments", "mapped_struct_array", "warn",
     "vector<SoulAssignment> <-> Array<BCS_SearchSavedSoulAssignment>; see element rows."),
    ("BCS_SearchSaveState", "RabbitSpotName", "SearchState", "rabbit_spot_name", "mapped_sentinel", "warn",
     "BCS Name default 'None' vs legacy default '' (gameplay.hpp:76); map '' <-> 'None'; runtime validates against catalog rabbit spots (search_runtime.cpp:664-672)."),
    ("BCS_SearchSaveState", "bRabbitFound", "SearchState", "rabbit_found", "mapped", "info",
     "direct bool."),
    ("BCS_SearchSaveState", "RabbitAssignments", "SearchState", "rabbit_assignments", "mapped_struct_array", "warn",
     "vector<RabbitAssignment> <-> Array<BCS_SearchSavedRabbitAssignment>; bFound is inverted vs face_down (see element row)."),
    ("BCS_SearchSaveState", "bFamRoomDocumentsRead", "SearchState", "fam_room_documents_read", "mapped", "info",
     "direct bool."),
    ("BCS_SearchSaveState", "bBarDrinkUsed", "SearchState", "bar_drink_used", "mapped", "info",
     "direct bool."),

    # ---------------------------------------------------------- soul assignment
    ("BCS_SearchSavedSoulAssignment", "SpotName", "SoulAssignment", "spot_id", "mapped_sentinel_type", "warn",
     "legacy field is spot_id and holds the catalog spot short name (search_runtime.cpp:149,205); BCS Name SpotName default 'None' vs legacy default '' (gameplay.hpp:52)."),
    ("BCS_SearchSavedSoulAssignment", "SoulID", "SoulAssignment", "soul_id", "mapped_sentinel", "warn",
     "BCS Name default 'None' vs legacy default '' (gameplay.hpp:53)."),

    # -------------------------------------------------------- rabbit assignment
    ("BCS_SearchSavedRabbitAssignment", "SpotName", "RabbitAssignment", "spot_name", "mapped_sentinel", "warn",
     "BCS Name default 'None' vs legacy default '' (gameplay.hpp:60)."),
    ("BCS_SearchSavedRabbitAssignment", "MemoID", "RabbitAssignment", "memo_id", "mapped_sentinel", "warn",
     "BCS Name default 'None' vs legacy default '' (gameplay.hpp:61)."),
    ("BCS_SearchSavedRabbitAssignment", "bFound", "RabbitAssignment", "face_down", "mapped_inverted", "high",
     "INVERSE: native bFound==true (discovered) == legacy face_down==false (search_runtime.cpp:776,954-955). Fresh legacy rabbit "
     "assignments set face_down=true (search_runtime.cpp:188) i.e. bFound=false; legacy default face_down=false means discovered "
     "whereas BCS default bFound=false means not found."),

    # ----------------------------------------------------------------- system
    ("BCS_SystemSaveGame", "SaveDataVersion", None, None, "policy_not_in_legacy", "info",
     "bcs_system_culture.sav capture carries SaveDataVersion=3 (doc 9); writer must set 3 for new saves."),
    ("BCS_SystemSaveGame", "CultureName", "SystemSave", "language", "mapped_restricted", "warn",
     "BCS Str accepts any culture/UTF-16 (p12_system_utf16.sav, Japanese); legacy sanitize_system_save canonicalizes and clears "
     "unsupported cultures to '' (gameplay.cpp:964; 15-name table game_user_settings.hpp:49-55) -> data loss on round-trip for non-table cultures. "
     "no_language_select is derived from empty language."),

    # --------------------------------------------------------- game user settings
    ("BCS_GameUserSettings", "TextSpeedType", "GameUserSettings", "text_speed_type", "mapped_enum_spelling", "warn",
     "legacy stores bare member name Slow/Normal/Fast/Maximum (game_user_settings.hpp:31-34) with numeric values not decoded; "
     "GVAS uses EBCS_TextSpeedType::<Member>, INI uses EBCS_TextSpeedType_<Member> (bcs_save.hpp:77, doc 6.2). Convert via member names."),
    ("BCS_GameUserSettings", "SoundVolumeMaster", "GameUserSettings", "sound_volume_master", "mapped", "info",
     "direct int 0..100."),
    ("BCS_GameUserSettings", "SoundVolumeBGM", "GameUserSettings", "sound_volume_bgm", "mapped", "info",
     "direct int."),
    ("BCS_GameUserSettings", "SoundVolumeSE", "GameUserSettings", "sound_volume_se", "mapped", "info",
     "direct int."),
    ("BCS_GameUserSettings", "SoundVolumeVoice", "GameUserSettings", "sound_volume_voice", "mapped", "info",
     "direct int."),
    ("BCS_GameUserSettings", "LookSensitivityMouse", "GameUserSettings", "look_sensitivity_mouse",
     "mapped_lossy_default_mismatch", "warn",
     "legacy double 1.0 range [0.1,5.0] (game_user_settings.hpp:82) vs BCS Int default 3 (doc 5.5); non-integer legacy values "
     "cannot round-trip and legacy default 1 differs from original default 3."),
    ("BCS_GameUserSettings", "LookSensitivityGamepad", "GameUserSettings", "look_sensitivity_gamepad",
     "mapped_lossy_default_mismatch", "warn",
     "legacy double 1.0 range [0.1,5.0] (game_user_settings.hpp:83) vs BCS Int default 3."),
    ("BCS_GameUserSettings", "bSpecialScreenEffect", "GameUserSettings", "special_screen_effect", "mapped", "info",
     "direct bool, both default true."),
    ("BCS_GameUserSettings", "SearchFieldOfView", "GameUserSettings", "search_field_of_view",
     "mapped_lossy_default_mismatch", "warn",
     "legacy double 90.0 guessed range [60,120] (game_user_settings.hpp:85) vs BCS Int default 80 (doc 5.5)."),
    ("BCS_GameUserSettings", "SearchMoveSpeedPercent", "GameUserSettings", "search_move_speed_percent",
     "mapped_lossy", "warn",
     "legacy double 100.0 range [10,200] (game_user_settings.hpp:86) vs BCS Int default 100."),
    ("BCS_GameUserSettings", "bInvertLookYMouse", "GameUserSettings", "invert_look_y_mouse", "mapped", "info",
     "direct bool."),
    ("BCS_GameUserSettings", "bInvertLookYGamepad", "GameUserSettings", "invert_look_y_gamepad", "mapped", "info",
     "direct bool."),
    ("BCS_GameUserSettings", "MoveKeyPreset", "GameUserSettings", "move_key_preset", "mapped_type_mismatch", "warn",
     "legacy int index 0 (game_user_settings.hpp:89) vs BCS Name default 'WASD' (doc 5.5); no recovered int->keyboard-layout mapping. PS4 controller-only."),
    ("BCS_GameUserSettings", "BorderlessRenderResolution", "GameUserSettings", "borderless_render_resolution",
     "mapped_type_mismatch", "warn",
     "legacy string enum 480p..4K default '1080p' (game_user_settings.hpp:38-44,90) vs BCS IntPoint default (0,0) (doc 5.5); "
     "no pixel-pair mapping recovered for the named resolutions; original default (0,0) differs from legacy '1080p'."),
    ("BCS_GameUserSettings", "DialogueTextSpeedScale", "GameUserSettings", "dialogue_text_speed_scale", "mapped_float", "info",
     "double <-> Float 1.0f; GVAS-only property, absent from observed original INI (doc 5.5/6.2)."),
    ("BCS_GameUserSettings", "bDialogueIgnoreUserTextSpeed", "GameUserSettings", "dialogue_ignore_user_text_speed", "mapped", "info",
     "direct bool; GVAS-only property, absent from observed original INI."),
    ("BCS_GameUserSettings", "bBacchusDefaultsApplied", "GameUserSettings", "bacchus_defaults_applied",
     "mapped_default_mismatch", "warn",
     "legacy default false (game_user_settings.hpp:93) vs BCS/original default TRUE (doc 5.5); a fresh legacy settings object writes False explicitly instead of the original default."),
    ("BCS_GameUserSettings", "bMoveKeyPresetInitialized", "GameUserSettings", "move_key_preset_initialized",
     "mapped_default_mismatch", "warn",
     "legacy default false (game_user_settings.hpp:94) vs BCS/original default TRUE (doc 5.5)."),
]

# (legacy_struct, legacy_field, classification, severity, note)
LEGACY_ONLY = [
    ("SearchState", "lock_drink", "missing_in_original_format", "high",
     "no BCS_SearchSaveState property; runtime persists and uses it (search_runtime.cpp:339-343,660,878)."),
    ("SearchState", "reset_glass_location", "missing_in_original_format", "high",
     "no BCS_SearchSaveState property; runtime persists and uses it (search_runtime.cpp:346-347,661,879)."),
    ("ChallengeSave", "last_saved_time", "duplicate_timestamp", "warn",
     "BCS_SaveGame has one LastSavedTime (doc 5.1 #39); legacy ChallengeSave has its own last_saved_time (gameplay.hpp:150). "
     "Merging challenge fields into GameData.sav must choose one timestamp."),
    ("SystemSave", "no_language_select", "derived", "info",
     "derived from empty language by sanitize_system_save (gameplay.cpp:964) and language.cpp:151-153; map to/from CultureName == ''."),
    ("SystemSave", "boot_flow_played", "missing_in_original_format", "high",
     "boot_adapter.cpp:99,142 reads/writes it; BCS_SystemSaveGame has only SaveDataVersion and CultureName (doc 5.4) -> boot flow state cannot round-trip."),
    ("SystemSave", "last_window_title", "moved_to_ini", "info",
     "no BCS_SystemSaveGame field; original INI carries [/Script/Bacchus.BCS_UserSettingsSubsystem] LastWindowTitle "
     "(fixture src/save/tests/fixtures/game_user_settings.ini:50-51)."),
    ("GameUserSettings", "key_mappings", "no_original_field", "warn",
     "keyboard remaps are not among the 18 BCS_GameUserSettings properties or observed INI keys; PS4 controller-only (game_user_settings.hpp:95)."),
    ("GameUserSettings", "key_swaps", "no_original_field", "warn",
     "keyboard swaps are not among the 18 BCS_GameUserSettings properties or observed INI keys (game_user_settings.hpp:96)."),
    ("GameUserSettings", "auto_select_layout_keys", "no_original_field", "warn",
     "no BCS/INI counterpart (game_user_settings.hpp:97)."),
    ("GameUserSettings", "frame_rate_index", "no_original_field", "warn",
     "int index with guessed bounds [0,64] (game_user_settings.hpp:100) vs inherited INI key FrameRateLimit float (INI fixture:43); index->float mapping unknown."),
    ("GameUserSettings", "window_mode_index", "no_original_field", "warn",
     "int index (game_user_settings.hpp:101) vs inherited INI key FullscreenMode (INI fixture:41); mapping unproven."),
    ("GameUserSettings", "quality_index", "no_original_field", "warn",
     "int index (game_user_settings.hpp:102) vs ScalabilityGroups section (INI fixture:4-16); mapping unproven."),
    ("GameUserSettings", "resolution_size_x", "moved_to_inherited_ini_key", "warn",
     "inherited INI key ResolutionSizeX (INI fixture:37), reported as unknown_keys and left untouched by apply_bcs_game_user_settings_to_ini (bcs_settings_ini.hpp:84-98)."),
    ("GameUserSettings", "resolution_size_y", "moved_to_inherited_ini_key", "warn",
     "inherited INI key ResolutionSizeY (INI fixture:38); untouched by BCS apply helper."),
    ("GameUserSettings", "last_user_confirmed_resolution_size_x", "moved_to_inherited_ini_key", "warn",
     "inherited INI key LastUserConfirmedResolutionSizeX (INI fixture:39); untouched by BCS apply helper."),
    ("GameUserSettings", "last_user_confirmed_resolution_size_y", "moved_to_inherited_ini_key", "warn",
     "inherited INI key LastUserConfirmedResolutionSizeY (INI fixture:40); untouched by BCS apply helper."),
    ("GameUserSettings", "preferred_fullscreen_mode", "moved_to_inherited_ini_key", "warn",
     "guessed UE enum 0 fullscreen / 1 borderless / 2 windowed (game_user_settings.hpp:110) vs inherited FullscreenMode (INI fixture:41); value encoding not proven identical."),
    ("GameUserSettings", "frame_rate_limit", "moved_to_inherited_ini_key", "warn",
     "inherited INI key FrameRateLimit (INI fixture:43); untouched by BCS apply helper."),
    ("GameUserSettings", "use_vsync", "moved_to_inherited_ini_key", "warn",
     "inherited INI key bUseVSync (INI fixture:35); untouched by BCS apply helper."),
    ("GameUserSettings", "audio_quality_level", "no_original_field", "warn",
     "no observed original INI key (game_user_settings.hpp:113)."),
    ("GameUserSettings", "use_dynamic_resolution", "moved_to_inherited_ini_key", "warn",
     "inherited INI key bUseDynamicResolution (INI fixture:36); untouched by BCS apply helper."),
    ("GameUserSettings", "last_cpu_benchmark_result", "no_original_field", "info",
     "guessed default (game_user_settings.hpp:115); no observed original INI key in the captured fixture."),
    ("GameUserSettings", "last_gpu_benchmark_result", "no_original_field", "info",
     "guessed default (game_user_settings.hpp:116); no observed original INI key in the captured fixture."),
    ("GameUserSettings", "language", "moved_to_system_save", "warn",
     "legacy mirror (game_user_settings.hpp:119); original stores the culture only in BCS_SystemSaveGame.CultureName (doc 5.4), not in GameUserSettings.ini."),
]

AUDITED_FILES = [
    SCHEMA_JSON.as_posix(),
    "src/save/include/dg/save/bcs_save.hpp",
    "src/save/include/dg/save/bcs_paths.hpp",
    "src/save/include/dg/save/bcs_settings_ini.hpp",
    "src/save/include/dg/save/gvas.hpp",
    "src/save/src/bcs_save.cpp",
    "src/save/src/bcs_settings_ini.cpp",
    "src/save/src/bcs_paths.cpp",
    "src/save/src/gvas.cpp",
    "src/save/include/dg/save/gameplay.hpp",
    "src/save/include/dg/save/game_user_settings.hpp",
    "src/gameplay/search_runtime.cpp",
    "src/event_runtime/src/condition_providers.cpp",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/ps4_runtime_ports.cpp",
    "src/persistence/src/paths.cpp",
    "src/persistence/src/boot_adapter.cpp",
    "tools/gameplay/bcs_save_codec.py",
]


def parse_struct_fields(repo_root: Path, struct_name: str, rel_path: str):
    text = (repo_root / rel_path).read_text(encoding="utf-8")
    m = re.search(r"\bstruct\s+" + re.escape(struct_name) + r"\b[^{;]*\{", text)
    if not m:
        raise SystemExit(f"struct {struct_name} not found in {rel_path}")
    open_pos = m.end() - 1
    depth = 0
    i = open_pos
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if i >= len(text):
        raise SystemExit(f"unterminated struct {struct_name} in {rel_path}")
    body = text[open_pos + 1 : i]
    body_start_line = text.count("\n", 0, open_pos + 1) + 1
    fields = {}
    field_re = re.compile(
        r"^\s*([A-Za-z_][\w:]*(?:\s*<[^;]*>)?(?:\s*::\s*[A-Za-z_]\w*(?:\s*<[^;]*>)?)*)"
        r"\s+([a-z_][a-z0-9_]*)\s*(?:=[^;]*)?;\s*$"
    )
    for offset, raw in enumerate(body.splitlines()):
        line = raw.split("//", 1)[0]
        if not line.strip() or "(" in line:
            continue
        fm = field_re.match(line)
        if fm:
            fields[fm.group(2)] = rel_path + ":" + str(body_start_line + offset)
    return fields


def bcs_property_to_cpp_fields(prop: str):
    """Mechanical snake_case mapping recovered BCS property -> C++ struct fields.

    The only non-1:1 property is IntPoint BorderlessRenderResolution, stored as
    the _x/_y pair in BcsGameUserSettings.
    """
    if prop == "BorderlessRenderResolution":
        return ["borderless_render_resolution_x", "borderless_render_resolution_y"]
    name = prop.replace("IDs", "Ids")
    if re.match(r"^b[A-Z]", name):
        name = name[1:]
    s = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return [s.lower()]


def build_evidence(repo_root: Path):
    schema_doc = json.loads((repo_root / SCHEMA_JSON).read_text(encoding="utf-8"))
    schemas = schema_doc["schemas"]

    legacy_fields = {}
    for struct_name, rel_path in LEGACY_STRUCTS.items():
        legacy_fields[struct_name] = parse_struct_fields(repo_root, struct_name, rel_path)

    errors = []
    checks = []

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{cid}: {detail}")

    # 1. Recovered schema counts.
    for name, expected in EXPECTED_COUNTS.items():
        props = [p["name"] for p in schemas[name]["properties"]]
        check(
            f"schema.{name}.count",
            len(props) == expected and schemas[name]["property_count"] == expected,
            f"json properties={len(props)} property_count={schemas[name]['property_count']} expected={expected}",
        )

    # 2. Exactly one mapping row per recovered BCS property.
    bcs_props = {
        name: [p["name"] for p in schemas[name]["properties"]]
        for name in EXPECTED_COUNTS
    }
    seen = {}
    for row in MAPPING:
        key = (row[0], row[1])
        if key in seen:
            errors.append(f"duplicate mapping row {key}")
        seen[key] = row
    for schema_name, props in bcs_props.items():
        for prop in props:
            if (schema_name, prop) not in seen:
                errors.append(f"unmapped BCS property {schema_name}.{prop}")
    unknown_rows = [
        (s, p) for (s, p) in seen if s not in bcs_props or p not in bcs_props[s]
    ]
    check(
        "mapping.bcs_coverage",
        not errors and not unknown_rows,
        f"mapping rows={len(MAPPING)}; recovered BCS properties={sum(len(v) for v in bcs_props.values())}; "
        f"missing={[e for e in errors if e.startswith('unmapped')]}; unknown={unknown_rows}",
    )
    errors.clear()

    # 3. Legacy field existence + complete coverage by mapping or LEGACY_ONLY.
    mapped_legacy = set()
    rows_out = []
    missing_legacy_refs = []
    for (schema_name, prop, lstruct, lfield, cls, sev, note) in MAPPING:
        entry = {
            "bcs_schema": schema_name,
            "bcs_property": prop,
            "legacy_struct": lstruct,
            "legacy_field": lfield,
            "legacy_location": None,
            "classification": cls,
            "severity": sev,
            "note": note,
        }
        if lstruct is not None:
            loc = legacy_fields.get(lstruct, {}).get(lfield)
            if loc is None:
                missing_legacy_refs.append(f"{lstruct}.{lfield}")
            else:
                entry["legacy_location"] = loc
                if (lstruct, lfield) in mapped_legacy:
                    missing_legacy_refs.append(f"DUPLICATE {lstruct}.{lfield}")
                mapped_legacy.add((lstruct, lfield))
        rows_out.append(entry)
    check(
        "mapping.legacy_references_exist",
        not missing_legacy_refs,
        f"all mapped legacy fields exist in headers; problems={missing_legacy_refs}",
    )

    legacy_only_out = []
    legacy_only_seen = set()
    for (lstruct, lfield, cls, sev, note) in LEGACY_ONLY:
        loc = legacy_fields.get(lstruct, {}).get(lfield)
        if loc is None:
            missing_legacy_refs.append(f"LEGACY_ONLY {lstruct}.{lfield}")
        key = (lstruct, lfield)
        if key in legacy_only_seen:
            missing_legacy_refs.append(f"LEGACY_ONLY duplicate {lstruct}.{lfield}")
        legacy_only_seen.add(key)
        legacy_only_out.append(
            {
                "legacy_struct": lstruct,
                "legacy_field": lfield,
                "legacy_location": loc,
                "classification": cls,
                "severity": sev,
                "note": note,
            }
        )
    check(
        "legacy_only.references_exist",
        not missing_legacy_refs,
        f"all legacy-only rows exist in headers; problems={missing_legacy_refs}",
    )

    # Legacy structs that map into BCS_SaveGame/SearchState etc. must be fully
    # accounted for.  (GameUserSettings also maps to the INI view.)
    covered_structs = {
        "ProfileSave": "BCS_SaveGame",
        "SearchState": "BCS_SearchSaveState",
        "SoulAssignment": "BCS_SearchSavedSoulAssignment",
        "RabbitAssignment": "BCS_SearchSavedRabbitAssignment",
        "ChallengeSave": "BCS_SaveGame",
        "SystemSave": "BCS_SystemSaveGame",
        "GameUserSettings": "BCS_GameUserSettings",
    }
    uncovered = []
    for lstruct in covered_structs:
        for field in legacy_fields[lstruct]:
            if (lstruct, field) not in mapped_legacy and (lstruct, field) not in legacy_only_seen:
                uncovered.append(f"{lstruct}.{field}")
    check(
        "legacy.coverage",
        not uncovered,
        f"every field of {sorted(covered_structs)} is mapped or explicitly legacy-only; uncovered={uncovered}",
    )

    # 4. C++ typed BCS structs expose the same property counts as the schema,
    #    and every recovered property mechanically snake_cases to a C++ field.
    cpp_struct_map = (
        ("BcsSaveGame", "BCS_SaveGame"),
        ("BcsSearchSaveState", "BCS_SearchSaveState"),
        ("BcsSearchSavedSoulAssignment", "BCS_SearchSavedSoulAssignment"),
        ("BcsSearchSavedRabbitAssignment", "BCS_SearchSavedRabbitAssignment"),
        ("BcsSystemSaveGame", "BCS_SystemSaveGame"),
        ("BcsGameUserSettings", "BCS_GameUserSettings"),
    )
    cpp_struct_fields = {}
    for cpp_struct, schema_name in cpp_struct_map:
        fields = parse_struct_fields(
            repo_root, cpp_struct, "src/save/include/dg/save/bcs_save.hpp"
        )
        cpp_struct_fields[cpp_struct] = fields
        passthrough = ["unknown_properties"] if "unknown_properties" in fields else []
        counted = {k: v for k, v in fields.items() if k not in passthrough}
        expected_fields = []
        missing_cpp = []
        for prop in bcs_props[schema_name]:
            for cpp_name in bcs_property_to_cpp_fields(prop):
                expected_fields.append(cpp_name)
                if cpp_name not in counted:
                    missing_cpp.append(f"{prop}->{cpp_name}")
        extra_cpp = sorted(set(counted) - set(expected_fields))
        check(
            f"cpp_struct.{cpp_struct}.field_count",
            len(counted) == len(expected_fields)
            and counted and
            not missing_cpp
            and not extra_cpp,
            f"mapped_cpp_fields={len(counted)} expected_from_schema={len(expected_fields)} "
            f"passthrough={passthrough} missing={missing_cpp} unexpected={extra_cpp}",
        )

    # 5. Note known no-BCS legacy files without parsing them.
    extra_legacy_files = [
        {
            "legacy_store": "AchievementsSave",
            "legacy_path": "config/achievements.sav",
            "classification": "no_original_schema",
            "severity": "warn",
            "note": "Records + stats maps have no recovered BCS schema/class in analysis/gameplay/save_format_recovered.json "
            "(6 schemas only); original achievements persistence is not recovered.",
        },
        {
            "legacy_store": "legacy PS4 path layout",
            "legacy_path": "/data/DrunkenGoddessReflux/save/{save,config}/*.sav",
            "classification": "path_mismatch",
            "severity": "high",
            "note": "PersistencePaths root resolves PS4 to /data/<app>/save (src/platform/paths.h:102; paths.hpp:90) so legacy files live under "
            "/data/DrunkenGoddessReflux/save/save/*.sav and /save/config/*.sav; BCS uses /data/DrunkenGoddessReflux/{GameData,ChallengeData,SystemData}.sav "
            "+ GameUserSettings.ini (bcs_paths.hpp:32-37, bcs_paths.cpp:87-100).",
        },
    ]

    severities = {}
    classes = {}
    for row in rows_out + legacy_only_out:
        severities[row["severity"]] = severities.get(row["severity"], 0) + 1
        classes[row["classification"]] = classes.get(row["classification"], 0) + 1

    files = {}
    for rel in AUDITED_FILES:
        p = repo_root / rel
        if not p.exists():
            files[rel] = {"exists": False}
            continue
        data = p.read_bytes()
        files[rel] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    evidence = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "repo_base_hint": "candidate a520f1f1 (p95 candidate) + agent-46 helper artifacts",
        "recovered_schema": {
            "path": SCHEMA_JSON.as_posix(),
            "counts": {k: len(v) for k, v in bcs_props.items()},
        },
        "mapping": rows_out,
        "legacy_only": legacy_only_out,
        "extra_legacy_files": extra_legacy_files,
        "summary": {
            "bcs_properties_total": sum(len(v) for v in bcs_props.values()),
            "mapping_rows": len(rows_out),
            "legacy_only_rows": len(legacy_only_out),
            "by_severity": severities,
            "by_classification": classes,
            "bcs_property_classification_counts": {
                k: sum(
                    1
                    for r in rows_out
                    if r["classification"] == k
                )
                for k in sorted({r["classification"] for r in rows_out})
            },
        },
        "cpp_struct_fields": cpp_struct_fields,
        "audited_files": files,
        "checks": checks,
        "problems": errors,
        "check_summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
        },
    }
    return evidence


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    repo_root = args.repo_root.resolve()
    out = args.out or (repo_root / DEFAULT_OUT)
    ev = build_evidence(repo_root)
    print(
        f"fix10 agent46 field-mapping audit: {ev['check_summary']['passed']}/{ev['check_summary']['total']} checks passed; "
        f"{ev['summary']['mapping_rows']} BCS rows, {ev['summary']['legacy_only_rows']} legacy-only rows"
    )
    for c in ev["checks"]:
        if not c["ok"]:
            print(f"  FAIL {c['id']}: {c['detail']}")
    text = json.dumps(ev, indent=2, sort_keys=False) + "\n"
    if args.emit:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out} ({len(text.encode('utf-8'))} bytes)")
    if args.check:
        if not out.exists():
            raise SystemExit(f"evidence file missing: {out}")
        if out.read_text(encoding="utf-8") != text:
            raise SystemExit("evidence JSON differs from fresh run (stale evidence)")
        print(f"evidence check OK: {out}")
    return 0 if ev["check_summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
