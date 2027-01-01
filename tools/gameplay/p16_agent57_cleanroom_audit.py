#!/usr/bin/env python3
"""p16 agent-57 clean-room / placeholder / guess audit for search, scoring,
result UI, session wiring and Fam runtime modules.

This is a deterministic, stdlib-only audit tool. It scans the wave-1..4 runtime
files in scope for clean-room markers (clean-room headers, placeholders,
hypotheses, host-policy RNG/assignment logic, reference-only policies, stale
unresolved tables) and maps every finding to the recovered p06 (search U01-U21),
p07 (scoring H1-H10 / U01-U20) or p08 (Fam runtime rules / rule_0010 / manifest
gaps / open blockers) dossier.

The audit baseline is p16 owner base commit 0b1f537 (origin/agent-60/p16). The
committed inventory JSON is byte-reproducible from this tool at that baseline:

    python tools/gameplay/p16_agent57_cleanroom_audit.py --check
    python tools/gameplay/p16_agent57_cleanroom_audit.py --diff
    python tools/gameplay/p16_agent57_cleanroom_audit.py --json

After other helpers merge recovered runtime code, run --diff to see which
findings disappeared (resolved/removed), moved, or were added. --check is
byte-exact against the committed baseline inventory and fails on drift.

No original game files are read or committed; only committed source files and
the recovered JSON dossiers already in the repository are read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.p16_agent57.cleanroom_audit.v1"
TASK = "p16"
AGENT = "agent-57"
BASELINE_COMMIT = "0b1f53703fc81e9db1e57f6b3ee78656155089d7"
BASELINE_DATE = "2026-12-30T11:02:01Z"
INVENTORY_REL = "analysis/gameplay/p16_agent57_cleanroom_inventory.json"

RECOVERED_SEARCH = "analysis/gameplay/search_rules_recovered.json"
RECOVERED_SCORING = "analysis/gameplay/scoring_recovered.json"
RECOVERED_FAM = "analysis/gameplay/fam_runtime_recovered.json"

# Target runtime files in scope for slice 8 (search/scoring/Fam/result/host
# wiring plus the shared skill data model comment).
TARGETS = [
    ("search", "src/gameplay/search_collection.h"),
    ("search", "src/gameplay/search_collection.cpp"),
    ("search", "src/gameplay/search_collection_data.inc"),
    ("search", "src/gameplay/search_runtime.h"),
    ("search", "src/gameplay/search_runtime.cpp"),
    ("scoring", "src/gameplay/scoring.h"),
    ("scoring", "src/gameplay/scoring.cpp"),
    ("scoring", "src/gameplay/scoring_data.inc"),
    ("result_ui", "src/scoring_ui/scoring_ui.h"),
    ("result_ui", "src/scoring_ui/scoring_ui.cpp"),
    ("session", "src/gameplay/main_game_session.h"),
    ("session", "src/gameplay/main_game_session.cpp"),
    ("fam", "src/gameplay/fam_runtime.h"),
    ("fam", "src/gameplay/fam_runtime.cpp"),
    ("fam", "src/gameplay/fam_runtime_host.h"),
    ("fam", "src/gameplay/fam_runtime_host.cpp"),
    ("fam", "src/gameplay/fam_asset_catalog.h"),
    ("fam", "src/gameplay/fam_asset_catalog.cpp"),
    ("fam", "src/gameplay/fam_manifest.cpp"),
    ("fam", "src/gameplay/fam_render_bridge.h"),
    ("fam", "src/gameplay/fam_render_bridge.cpp"),
    ("data_model", "src/gameplay/data/model.h"),
]

MODULE_ORDER = ["search", "scoring", "result_ui", "session", "fam", "data_model"]

SEARCH_H = "src/gameplay/search_collection.h"
SEARCH_CPP = "src/gameplay/search_collection.cpp"
SEARCH_INC = "src/gameplay/search_collection_data.inc"
SEARCH_RT_H = "src/gameplay/search_runtime.h"
SEARCH_RT_CPP = "src/gameplay/search_runtime.cpp"
SCORING_H = "src/gameplay/scoring.h"
SCORING_CPP = "src/gameplay/scoring.cpp"
SCORING_INC = "src/gameplay/scoring_data.inc"
UI_H = "src/scoring_ui/scoring_ui.h"
UI_CPP = "src/scoring_ui/scoring_ui.cpp"
SESSION_H = "src/gameplay/main_game_session.h"
SESSION_CPP = "src/gameplay/main_game_session.cpp"
FAM_RT_H = "src/gameplay/fam_runtime.h"
FAM_HOST_H = "src/gameplay/fam_runtime_host.h"
FAM_CAT_H = "src/gameplay/fam_asset_catalog.h"
FAM_RENDER_H = "src/gameplay/fam_render_bridge.h"
FAM_MANIFEST = "src/gameplay/fam_manifest.cpp"
FAM_ASSET_CAT_CPP = "src/gameplay/fam_asset_catalog.cpp"
MODEL_H = "src/gameplay/data/model.h"

# Curated catalog tuple:
# (id, module, file, line_hint, anchor, occurrence, category, symbol, summary,
#  recovered_rule, severity, action, resolution, next_probe)
#
# recovered_rule is namespaced: "" (unmapped), "p06:Uxx", "p07:Hx/Uxx",
# "p08:rule_0010", "p08:legacy_placeholders", "p08:runtime_model.<key>",
# "p08:manifest_gap_N", "p08:open_blocker:<id>", "p08:cutin_conditions".
CATALOG = [
    # ------------------------------------------------------------------ search
    ("SRCH-HDR-01", "search", SEARCH_H, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room search-mode and collection",
     0, "clean_room_header", "search_collection.h header",
     "Module header declares a clean-room search-mode/collection implementation (task g03).",
     "", "medium", "remove_clean_room",
     "Reword header as recovered p06 module; cite docs/gameplay/search_rules_recovered.md and analysis/gameplay/search_rules_recovered.json.", ""),
    ("SRCH-HDR-02", "search", SEARCH_H, 27,
     "Low/Blocked- ambiguous mechanics isolated behind hooks or reported only.",
     0, "clean_room_header", "evidence conventions comment",
     "Header presents Low/Blocked reconstruction conventions as the module contract.",
     "", "medium", "update_stale_fact",
     "Replace confidence taxonomy wording with recovered p06 statuses (recovered / recovered_with_caveats / blocker); do not label resolved U01-U21 items Low/Blocked.", ""),
    ("SRCH-HDR-03", "search", SEARCH_H, 52,
     "enum class Confidence : std::uint8_t { Confirmed = 0, High, Medium, Low, Blocked };",
     0, "unresolved_marker", "Confidence enum",
     "Legacy confidence enum used by evidence_table()/UnresolvedMechanic API.",
     "", "low", "verify_against_recovered",
     "Evidence/unresolved API is consumed by tests and callers; keep only if recomputed from p06 dossier and remove stale Low/Blocked entries.", ""),
    ("SRCH-MOVE-01", "search", SEARCH_H, 294,
     "bool data_move_speed_known = false;              // Data_PlayerSearch float not decoded",
     0, "placeholder", "SearchCatalog data_move_speed_known",
     "Catalog marks Data_PlayerSearch MoveSpeed/CameraRotationSpeedRate as not decoded (defaults 105/65).",
     "p06:U13", "high", "replace_with_recovered",
     "p06 U13 recovered: Data_PlayerSearch MoveSpeed=280.0f (0x438c0000), CameraRotationSpeedRate=1.5f (0x3fc00000), BP MaxWalkSpeed base 105, quantizer 50..130 step 10 ties-to-even; set *_known=true and populate recovered values.", "Decode/verify property bag in runtime manifest; agent-11/owner swizzle vectors already in p06 vectors."),
    ("SRCH-COUNT-01", "search", SEARCH_H, 369,
     "int search_available_count = 0; // exposed counter; semantics unresolved (U09)",
     0, "unresolved_marker", "SearchState::search_available_count",
     "Search availability counter is exposed as caller-only with unresolved semantics.",
     "p06:U09", "high", "replace_with_recovered",
     "p06 U09 recovered: OnUpdateAlcohol 0x144e20da0 computes clamp((alcohol/denom)+1, 1, max) with cooked denom=5 max=4; ReduceSearchCount 0x144e1b8d0, ForceEndSearch 0x144e1a020, IsCanSearch 0x144d23670, SkipNextSearchCostReduction 0x144e200e0; implement exact state fields (+0x74/+0x78/+0x159).", "Port U09 native functions and vectors; coordinate with agent-8/agent-60 U09 findings."),
    ("SRCH-RNG-01", "search", SEARCH_H, 484,
     "// RNG boundary: the original game's RNG algorithm is unknown (U02); this host",
     0, "host_policy", "RandomSource / DeterministicRng boundary",
     "RNG boundary comment states original algorithm unknown and uses SplitMix64 host policy.",
     "p06:U02", "high", "replace_with_recovered",
     "p06 U02 recovered: CRT rand LCG new=(old*0x0bb38435+0x3619636b) mod 2^32, frac=float((new>>9)|0x3f800000)-1.0f, index=trunc(frac*n); BuildSearchAssignments 0x144e2a3f0, DrawSearchAssignments 0x144e2c080 pass1/pass2 and mode byte; replace SplitMix64 policy.", "Map recovered RNG to C++ implementation and cross-check p06 U02 vectors."),
    ("SRCH-GLASS-01", "search", SEARCH_H, 951,
     "std::string_view unresolved_glass_label; // Base FText placeholder token from b10",
     0, "placeholder", "BarDrinkResult::unresolved_glass_label",
     "Bar drink result exposes an '@text:Base:<md5>' unresolved FText placeholder token field.",
     "p06:U16", "high", "replace_with_recovered",
     "p06 U16 recovered: the single Base FText is CS_Search_BarDrink export31 SetGlassLabel key c4ca4238a0b923820dcc509a6f75849b = MD5('1') with source_string '1'; literal text is '1'; preserve verbatim, remove unresolved token field.", ""),
    ("SRCH-REMAIN-01", "search", SEARCH_H, 1062,
     "int remain_life_case = 0; // 0: ==0, 1: inferred ==1, 2: >=2",
     0, "hypothesis", "DoorToBarResult::remain_life_case",
     "RemainLife branch marked inferred ==1.",
     "p06:U17", "medium", "replace_with_recovered",
     "p06 U17 recovered: propertyless GameLevel/RemainLife/ChallengeBGMLevel conditions default Op=Equal, Value=1; RemainLife evaluator uses compare helper 0x14448d300; keep explicit 0/1/2+ labels but drop 'inferred' and use recovered condition helper.", "RemainLife ctor 0x144d92740 confirmed; ResultIndex ctor 0x144486f6a0 default is high-confidence inference (agent-47 p41)."),
    ("SRCH-CPP-HDR-01", "search", SEARCH_CPP, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room search-mode and collection",
     0, "clean_room_header", "search_collection.cpp header",
     "Implementation header repeats clean-room module framing.",
     "", "medium", "remove_clean_room", "Reword as recovered p06 implementation header.", ""),
    ("SRCH-EV-RABBIT", "search", SEARCH_CPP, 400,
     "TROPHY_32, +50 coins, memo only when NOT ChallengeMode AND RabbitHasMemo(); per-rabbit gating unresolved (U05).",
     0, "unresolved_marker", "evidence_table kRuleRabbit",
     "Evidence table marks rabbit once-per-rabbit gating unresolved.",
     "p06:U05", "medium", "update_stale_fact",
     "p06 U05 recovered_with_caveats: script AddCoin(50) unconditional, memo needs ChallengeMode negated AND RabbitHasMemo reading assignment list sm+0x200/+0x208 stride 0x20 entry+0x14 key/byte+0x1c==0/qword+4; no once-per-rabbit guard in script/BP; document remaining interact/reward consumption caveat C04 only.", ""),
    ("SRCH-EV-FAMDOOR", "search", SEARCH_CPP, 384,
     "Locked message vs prompt + 3 choice cases; SetFamInRoom has no serialized argument (U06).",
     0, "unresolved_marker", "evidence_table kRuleFamRoomDoor",
     "Evidence table says SetFamInRoom has no serialized argument.",
     "p06:U06", "medium", "update_stale_fact",
     "p06 U06 recovered: both commands read serialized boolean bInRoom at command+0x98; propertyless default false; SetFamInRoom writes progress+0x25c/broadcast on change, SetPlayerInFamRoom writes sm+0x210; replace inferred semantics.", ""),
    ("SRCH-EV-FAMTALK", "search", SEARCH_CPP, 416,
     "Choice to action mapping verified; AdvanceChallengeRounds coin cost 400/800 and rounds count inferred (U10).",
     0, "unresolved_marker", "evidence_table kRuleFamTalkChoice",
     "Evidence table marks challenge advance cost/rounds inferred.",
     "p06:U10", "medium", "update_stale_fact",
     "p06 U10 recovered: BCS_GameLevelDataAsset ctor 0x144de6870 hard-codes pairs (5,400),(10,800); GetSkipCost 0x144e0a690, CanAdvanceChallenge 0x144e08170, AdvanceChallengeRounds 0x144e13590; remove 'inferred'.", ""),
    ("SRCH-EV-SOULPOOL", "search", SEARCH_CPP, 422,
     "Pool = available souls with DrawWeight > 0; weighted sampling formula and RNG host-only (U02).",
     0, "host_policy", "evidence_table kRuleSoulPool",
     "Evidence table says weighted sampling formula and RNG are host-only.",
     "p06:U02", "high", "update_stale_fact",
     "p06 U02 recovered: pass-1 AppearOn distinct-byte selection, pass-2 weighted without replacement using LCG rand; update evidence note and implementation.", ""),
    ("SRCH-EV-KEYLOST", "search", SEARCH_CPP, 430,
     "Silver and Gold removed on entering L3; exact transition timing inferred (U20).",
     0, "unresolved_marker", "evidence_table kRuleKeyLost",
     "Evidence table marks L3 key-loss timing inferred.",
     "p06:U20", "medium", "update_stale_fact",
     "p06 U20 recovered: TryAdvanceGameLevelOnRoundStart strips new-level KeyItemsLostOnLevelStart on entry via RemoveKeyItem 0x144d73440 -> 0x144e342a0 in-place compaction; update evidence.", ""),
    ("SRCH-EV-KEYRET", "search", SEARCH_CPP, 432,
     "Silver and Gold returned when level win count reaches 3; timing inferred (U20).",
     0, "unresolved_marker", "evidence_table kRuleKeyReturned",
     "Evidence table marks key-return timing inferred.",
     "p06:U20", "medium", "update_stale_fact",
     "p06 U20 recovered: ReturnKeyItemOnCurrentWin 0x144e35a30, GatherReturnKeys 0x144e2b060 (group = (ClearedRound<CurrentRound)+win_count), L3 KeyItemsReturnedOnWin LevelWinCount=3; update evidence.", ""),
    ("SRCH-EV-SOULAVAIL", "search", SEARCH_CPP, 420,
     "Data fields verified; omitted AppearOn treated as Win (U03), RequiredSoulIDs ownership semantics hooked (U04).",
     0, "unresolved_marker", "evidence_table kRuleSoulAvail",
     "Evidence table frames omitted AppearOn/RequiredSoulIDs as unresolved.",
     "p06:U03", "medium", "update_stale_fact",
     "p06 U03 recovered: omitted AppearOn is appear_on flag 0 (normal pass-2 pool), explicit Lose Ice01-03; 5 guaranteed souls mapped to fixed spots; U04 remains recovered_with_caveats (challenge branch stub C02).", ""),
    ("SRCH-EV-SOULACQ", "search", SEARCH_CPP, 424,
     "Coin deduction, unlocks, key grants, skill rank-up applied as documented; effect combination semantics partly native (U11).",
     0, "unresolved_marker", "evidence_table kRuleSoulAcquire",
     "Evidence table marks effect combination semantics partly native.",
     "p06:U11", "low", "update_stale_fact",
     "p06 U11 recovered_with_caveats: effect math for SelfDestructTrick(3 uses)/EscapeSpecialSouls(Ice01-03)/CheckSkillItem(V2_0001) remains caveated for battle consumption (C05); keep explicit caveat, cite recovered data.", ""),
    ("SRCH-EV-KEYGRANT", "search", SEARCH_CPP, 428,
     "First grant unlocks DA_Drink_0120 for Goddess Fragment; GrantOnFamDefeatedBy exposed only (U19).",
     0, "unresolved_marker", "evidence_table kRuleKeyGrant",
     "Evidence table says GrantOnFamDefeatedBy is exposed only.",
     "p06:U19", "low", "update_stale_fact",
     "p06 U19 recovered_with_caveats: key hook data confirmed; battle reward handler still needs wiring (C06).", ""),
    ("SRCH-EV-LEVEL", "search", SEARCH_CPP, 434,
     "Advance checks projected from data; script approval and win-count mutation semantics hooked (U15/U20).",
     0, "unresolved_marker", "evidence_table kRuleLevel",
     "Evidence table frames advance-condition semantics as hooked/inferred.",
     "p06:U15", "medium", "update_stale_fact",
     "p06 U15/U20 recovered: level advance gate, script approval writer and key stripping/returning recovered; replace hook wording with recovered rules (verify vector coverage).", ""),
    ("SRCH-EV-STOOL", "search", SEARCH_CPP, 382,
     "FamInRoom block message and 5-branch switch (DemoBuild+Gold missing asset, Silver L1, Gold L2, L3 both keys, default).",
     0, "stale_fact", "evidence_table kRuleStool",
     "Evidence table describes the DemoBuild+Gold branch as missing asset.",
     "p06:U14", "high", "update_stale_fact",
     "p06 U14 recovered_missing_asset_resolved: CS_EVENT_060_00 is absent + DemoBuild is hard-coded false (32 c0 c3 cc) => branch unreachable, do not fabricate; CS_EVENT_060_01 exists; T_SRS_G_NoGradient is present (512x1 white); update branch label.", "B01/B02/C01/C02/C03 blocker/caveat catalog in search_rules_recovered.json."),
    ("SRCH-U14-FALLBACK", "search", SEARCH_CPP, 521,
     "Recover the missing package from a full original build or confirm demo branch is unused; provide flat gradient fallback for PS4 materials.",
     0, "stale_fact", "unresolved U14 follow_up",
     "Unresolved U14 follow-up asks for a missing package and a flat gradient fallback.",
     "p06:U14", "high", "replace_with_recovered",
     "p06 U14/B01/B02: CS_EVENT_060_00 is unreachable (do not fabricate a script); T_SRS_G_NoGradient present (iostore ac42cb88106d1c54, 99B PNG, 512x1); remove flat-gradient fallback requirement.", ""),
    ("SRCH-U10-REF", "search", SEARCH_CPP, 1920,
     "// U10: labels advertise 400/800 coins and AdvanceChallengeRounds has no",
     0, "reference_policy", "FamTalk choice challenge advance reference policy",
     "Challenge advance path builds a reference policy (5/10 rounds, 400/800 coin cost, insufficient coin error) replaceable via RuleHooks::challenge_advance.",
     "p06:U10", "high", "replace_with_recovered",
     "p06 U10 recovered: skip table built in BCS_GameLevelDataAsset ctor (5->400, 10->800); exact gates CanAdvanceChallenge 0x144e08170 and AdvanceChallengeRounds 0x144e13590 (deduct cost, SetLevelWinCount(win+N), record+0x1a0, clear flags); replace reference policy and hook with recovered behavior.", "Verify CanAdvanceChallenge edge gates (demo flag, cfg+0x120, record+0x90/+0xa8) against U10 vectors."),
    ("SRCH-SPLITMIX", "search", SEARCH_CPP, 798,
     "// SplitMix64 - host-test policy only (original RNG unknown, U02).",
     0, "host_policy", "DeterministicRng::next_u64",
     "SplitMix64 host-test RNG implemented as the draw source.",
     "p06:U02", "high", "replace_with_recovered",
     "p06 U02: replace SplitMix64 with recovered CRT rand LCG modulo 2^32 and grouping logic; keep deterministic test RNG only in test fixtures if needed.", ""),
    ("SRCH-U16-TOKEN", "search", SEARCH_CPP, 2021,
     "result.unresolved_glass_label = \"@text:Base:c4ca4238a0b923820dcc509a6f75849b\";",
     0, "placeholder", "perform_bar_drink unresolved label assignment",
     "BarDrink runtime result emits '@text:Base:c4ca4238...' as the glass label.",
     "p06:U16", "high", "replace_with_recovered",
     "p06 U16: glass label literal is '1' (key c4ca4238... = MD5('1')); emit label '1' verbatim and remove unresolved token field.", ""),
    ("SRCH-U06-INFER", "search", SEARCH_CPP, 2344,
     "// U06: SetPlayerInFamRoom with no serialized arg is inferred to clear it.",
     0, "unresolved_marker", "FamRoomExit SetPlayerInFamRoom handling",
     "Exit flow infers SetPlayerInFamRoom clears flag without reading serialized arg.",
     "p06:U06", "medium", "replace_with_recovered",
     "p06 U06: command reads serialized bool bInRoom at +0x98 (propertyless=false); exit writes sm+0x210 from that argument, do not hardcode clear.", ""),
    ("SRCH-U17-REMAIN", "search", SEARCH_CPP, 2440,
     "result.remain_life_case = 1;  // inferred from the default-valued middle case",
     0, "hypothesis", "DoorToBar remaining-life branch",
     "RemainLife branch result assigned from inferred default.",
     "p06:U17", "medium", "replace_with_recovered",
     "p06 U17: propertyless RemainLife ctor defaults Op=Equal Value=1 and evaluator compares 1-based result; use recovered condition evaluation, drop inferred wording.", ""),
    ("SRCH-INC-SPEED", "search", SEARCH_INC, 4058,
     "// ---- BP_Player_Search defaults (b10: Data_PlayerSearch floats not decoded) ----",
     0, "stale_fact", "search_collection_data.inc BP_Player_Search defaults",
     "Generated catalog comment says Data_PlayerSearch floats were not decoded.",
     "p06:U13", "high", "replace_with_recovered",
     "p06 U13 recovered MoveSpeed=280.0f and CameraRotationSpeedRate=1.5f; regenerate catalog data with decoded values (keep component default 105 as separate CDO value).", ""),
    ("SRCH-INC-LIMITS", "search", SEARCH_INC, 4074,
     "catalog.limitations = {",
     0, "stale_fact", "catalog.limitations",
     "Limitations list contains b10-era stale claims: Kismet bytecode not disassembled, Data_PlayerSearch floats not decoded, Base FText unresolved @text:Base tokens, EVENT_060 missing branch unverified.",
     "p06:U12", "high", "update_stale_fact",
     "p06 resolves U12 (native/script flows), U13 (floats), U16 (label literal '1'), U14 (EVENT_060_00 unreachable; NoGradient present); regenerate limitations from recovered dossier and keep only genuine caveats (e.g. propertyless ResultIndex Value=1 caveat C03).", ""),
    # --------------------------------------------------------- search_runtime
    ("SRCH-RT-ASGN", "search", SEARCH_RT_H, 13,
     "native BuildSearchAssignments body is not decompiled (b20/U-evidence), so",
     0, "host_policy", "search_runtime.h assignment host policy",
     "Header declares BuildSearchAssignments host policy because native body is not decompiled.",
     "p06:U02", "high", "replace_with_recovered",
     "p06 U02 recovered BuildSearchAssignments 0x144e2a3f0 / DrawSearchAssignments 0x144e2c080 and CRT rand seeding; replace host generation policy with recovered flow.", ""),
    ("SRCH-RT-POLICY", "search", SEARCH_RT_H, 60,
     "// Deterministic assignment policy and validation (host policy; native body",
     0, "host_policy", "search_runtime.h deterministic assignment policy",
     "Assignment generation uses deterministic host policy seeds.",
     "p06:U02", "high", "replace_with_recovered",
     "Use recovered U02 draw (pass1 AppearOn first-occurrence uniform; pass2 weighted without replacement; mode byte param3 rules) and saved assignment structures (agent-58 BCS_SearchSaveState offsets).", ""),
    ("SRCH-RT-SEED", "search", SEARCH_RT_H, 66,
     "// game RNG algorithm is unknown, so these seeds define replayable host",
     0, "host_policy", "search_runtime.h seed policy",
     "Seeds are declared replayable host policy because game RNG algorithm was unknown.",
     "p06:U02", "high", "update_stale_fact",
     "p06 U02 recovered CRT LCG and process seeding from QPC/FixedSeed string; update header and port seeding.", ""),
    ("SRCH-RT-SPOTS", "search", SEARCH_RT_H, 82,
     "// Plain soul placement spots (host policy): reward actors that are enabled,",
     0, "host_policy", "search_runtime.h plain soul placement",
     "Soul placement spots chosen by host policy.",
     "p06:U03", "medium", "verify_against_recovered",
     "p06 U03 recovers fixed-spot wiring (Gold/Silver -> WallMirror; Ice01-03 -> ToiletMirror; 5 guaranteed available) and ActivateInteractPoints 0x144e15480; replace heuristic spot list with recovered mapping.", ""),
    ("SRCH-RT-FACE", "search", SEARCH_RT_H, 98,
     "// freshly generated rabbits start face_down = true (host policy: face down =",
     0, "host_policy", "search_runtime.h rabbit face_down policy",
     "Rabbit face_down initialization/interpretation is host policy.",
     "p06:U05", "medium", "verify_against_recovered",
     "p06 U05 rabbit runtime reads assignment entry flags/rabbit key and save flag keyed via 0x144e0bdb0; verify face_down semantics against recovered SearchMode fields (+0x1f3 rabbit spot, +0x1fc rabbit found) and agent-58 persistence.", ""),
    ("SRCH-RT-CAP", "search", SEARCH_RT_H, 128,
     "// Host policy cap for recentAcquiredSoulIDs history maintained by",
     0, "host_policy", "search_runtime.h recent acquired cap",
     "Recent-acquired soul history cap is a host policy.",
     "p06:U01", "medium", "verify_against_recovered",
     "p06 U01/agent-58: save recent cap is last 5 in ReadFromSaveData 0x144e31ec0; align cap and resume flow with recovered save semantics.", ""),
    ("SRCH-RT-IDLE", "search", SEARCH_RT_CPP, 596,
     "// idle), not Lose (host policy; see r18 report Unknowns).",
     0, "host_policy", "search_runtime.cpp idle appear policy",
     "Search runtime uses host policy for idle/start appear state.",
     "p06:U03", "medium", "verify_against_recovered",
     "p06 U03 recovers AppearOn handling; use recovered appear-state semantics instead of host policy.", ""),
    ("SRCH-RT-REGEN", "search", SEARCH_RT_CPP, 639,
     "// ---- assignments: keep when valid, regenerate deterministic host policy ----",
     0, "host_policy", "search_runtime.cpp assignment regeneration",
     "Invalid/missing assignments are regenerated using deterministic host policy.",
     "p06:U02", "high", "replace_with_recovered",
     "Replace with recovered BuildSearchAssignments/DrawSearchAssignments/FilterSavedAssignments 0x144e2b930 (agent-58) behavior.", ""),
    ("SRCH-RT-OWNED", "search", SEARCH_RT_CPP, 682,
     "// (host policy: counts > 0 or recent-acquired entry => owned + ever).",
     0, "host_policy", "search_runtime.cpp owned/ever derivation",
     "Owned/ever soul derivation from counts/recent is host policy.",
     "p06:U01", "medium", "verify_against_recovered",
     "Align with recovered save fields (AcquiredSoulCounts/Owned/Ever/Pending/Recent offsets in agent-58) rather than heuristic derivation.", ""),
    ("SRCH-RT-FACE2", "search", SEARCH_RT_CPP, 697,
     "// Host policy: face_down == false means discovered/visited; native bool is",
     0, "host_policy", "search_runtime.cpp face_down interpretation",
     "Native bool semantics for face_down are host-interpreted.",
     "p06:U05", "medium", "verify_against_recovered", "Verify against recovered SearchMode rabbit fields and p06 U05.", ""),
    ("SRCH-RT-FACE3", "search", SEARCH_RT_CPP, 855,
     "assignment.face_down = false;  // host policy: discovered -> not face down",
     0, "host_policy", "search_runtime.cpp face_down mutation",
     "Discovery mutates face_down using host policy.",
     "p06:U05", "medium", "verify_against_recovered", "Replace host mutation with recovered rabbit found/memo state transitions.", ""),
    ("SRCH-RT-WIN", "search", SEARCH_RT_CPP, 1085,
     "// Host policy: g03 increments level_win_count only for known levels; mirror",
     0, "host_policy", "search_runtime.cpp level win count mirror",
     "Level win-count mirroring is host policy.",
     "p06:U20", "medium", "replace_with_recovered",
     "p06 U20 recovered win-count return/group selection and ReturnKeyItemOnCurrentWin; use recovered win-count transitions.", ""),
    # ----------------------------------------------------------------- scoring
    ("SCOR-HDR-01", "scoring", SCORING_H, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room scoring, difficulty and",
     0, "clean_room_header", "scoring.h header",
     "Module header declares clean-room scoring/difficulty/result-screen logic (task g02).",
     "", "medium", "remove_clean_room",
     "Reword header as recovered p07 module (scoring_recovered.{h,cpp} on agent-36 branch c09d52a) and cite recovered dossier.", ""),
    ("SCOR-HDR-02", "scoring", SCORING_H, 18,
     "//   * Confidence::Low/Blocked - hypothesis or untraced native method, always",
     0, "clean_room_header", "scoring.h confidence conventions",
     "Header frames Low/Blocked hypotheses as isolated behind ScoringHooks for every unresolved item.",
     "", "medium", "update_stale_fact",
     "p07 resolved H1-H4,H7,H8,U01-U09,U15,U18; keep hooks only for genuinely partial items (H5,H6,H9,H10,U05,U10-U14,U16,U17,U19,U20) and mark recovered items as implemented.", ""),
    ("SCOR-HOOKS-01", "scoring", SCORING_H, 371,
     "// ScoringHooks: every untraced native method / hypothesis is replaceable here.",
     0, "hook_boundary", "ScoringHooks",
     "ScoringHooks comment treats every native method/hypothesis as replaceable hook.",
     "", "high", "update_stale_fact",
     "Replace blanket hook framing: p07 native functions are recovered (GetCumulativeXPTable 0x144e0a7b0, GetMaxPlayerLevel, AddBattleXP, GetLevelParams, CalcVictoryCoinReward, CalcDrinkDeckBonus, MakeSignedNumberText, retry resolver, etc.); retain hooks only for unresolved/overridable inputs.", ""),
    ("SCOR-HYPO-FLAG", "scoring", SCORING_H, 606,
     "bool cumulative_hypothesis_ = true;",
     0, "hypothesis", "ScoringSession::cumulative_hypothesis_",
     "Runtime defaults cumulative XP table to hypothesis mode.",
     "p07:H1", "high", "replace_with_recovered",
     "p07 H1/U01 resolved: GetCumulativeXPTable 0x144e0a7b0 emits prefix sum [0,30,63,...,1372] Normal / [0,33,...,1934] Hard with MaxPlayerLevelOverride; default to recovered behavior; drop hypothesis flag.", ""),
    ("SCOR-CPP-HDR-01", "scoring", SCORING_CPP, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room scoring, difficulty and",
     0, "clean_room_header", "scoring.cpp header",
     "Implementation header repeats clean-room scoring framing.",
     "", "medium", "remove_clean_room", "Reword as recovered p07 implementation header.", ""),
    ("SCOR-CPP-POLICY", "scoring", SCORING_CPP, 12,
     "//   * Hypotheses (H1..H10) and native methods without bytecode are isolated",
     0, "clean_room_header", "scoring.cpp policy comment",
     "Policy comment presents H1-H10 and all native methods without bytecode as hypotheses behind hooks.",
     "", "medium", "update_stale_fact",
     "Replace policy comment with recovered status per item; implement resolved native functions directly and retain explicit blockers only for partial p07 items.", ""),
    ("SCOR-DISPLAYKEY", "scoring", SCORING_CPP, 158,
     "// this mapping is reference-only and overridable via level_param_display_key.",
     0, "reference_policy", "reference_level_param_display_key",
     "Difficulty preview display key mapping is provisional/reference-only.",
     "p07:U04", "high", "replace_with_recovered",
     "p07 H4/U04 resolved: GetLevelParams/GetLevelUpParamDiff descriptor semantics and DisplayName keys recovered; replace provisional AlcoholMax/LP/HandLimit mapping with recovered display-key data.", ""),
    ("SCOR-EV-DIFFPREV", "scoring", SCORING_CPP, 361,
     "Preview field names and labels are confirmed; population arithmetic is native (U06).",
     0, "unresolved_marker", "evidence_table kRuleDifficultyPreview",
     "Evidence table says difficulty preview population arithmetic is native/unknown.",
     "p07:U06", "high", "update_stale_fact",
     "p07 U06 resolved: difficulty preview arithmetic and invalid raw enum fallback recovered (GetDifficulty 0x144e0aad0, preview builder); update evidence.", ""),
    ("SCOR-EV-HARDMOD", "scoring", SCORING_CPP, 367,
     "Seven declared fields have unknown CDO defaults, not assumed zero (U07).",
     0, "unresolved_marker", "evidence_table kRuleHardModifiersUnserialized",
     "Evidence table says seven HardModifiers CDO defaults unknown.",
     "p07:U07", "high", "update_stale_fact",
     "p07 U07 resolved: seven HardModifiers CDO defaults recovered from BCS_DifficultyModifiers ctor; update evidence and implement defaults.", ""),
    ("SCOR-EV-XP-CUM", "scoring", SCORING_CPP, 379,
     "Prefix-sum of the XP column is a hypothesis; native GetCumulativeXPTable is untraced (U01).",
     0, "hypothesis", "evidence_table kRuleXpCumulative",
     "Evidence table marks cumulative XP prefix sum as hypothesis, native method untraced.",
     "p07:U01", "high", "update_stale_fact",
     "p07 H1/U01 resolved via GetCumulativeXPTable 0x144e0a7b0; remove hypothesis/untraced wording.", ""),
    ("SCOR-EV-XP-MAX", "scoring", SCORING_CPP, 382,
     "1-based CurrentLevel 1..20 and GetMaxPlayerLevel()=20 are hypotheses; MaxPlayerLevelOverride un-serialized (U02).",
     0, "hypothesis", "evidence_table kRuleXpMaxLevel",
     "Evidence table marks level indexing/max as hypotheses.",
     "p07:U02", "high", "update_stale_fact",
     "p07 H2/U02 resolved: GetMaxPlayerLevel/CalcLevelForXP and MaxPlayerLevelOverride rule+0x180>0 recovered; update evidence.", ""),
    ("SCOR-EV-XP-BATTLE", "scoring", SCORING_CPP, 385,
     "AddBattleXP(GetRunAlcoholConsumed()) return semantics and Hard XPMultiplier are native (U03).",
     0, "unresolved_marker", "evidence_table kRuleXpBattle",
     "Evidence table says AddBattleXP result semantics and Hard XPMultiplier are unknown.",
     "p07:U03", "high", "update_stale_fact",
     "p07 H3/U03 resolved: AddBattleXP/GetEffectiveTotalXP/GetRunAlcoholConsumed recovered; update evidence and implementation.", ""),
    ("SCOR-EV-GROWTH-RETRY", "scoring", SCORING_CPP, 424,
     "Native resolver untraced; reference picks override key when supplied (U16).",
     0, "unresolved_marker", "evidence_table kRuleGrowthRetryText",
     "Evidence table says ResolveRetryButtonText is untraced; reference picks override key.",
     "p07:U16", "medium", "update_stale_fact",
     "p07 U16 partial: recovered contract (agent-4/agent-36): hide byte +0x340 -> empty; nonempty override +0x330 -> override; else default SYS_05BTN_TTL_000; mark implementation partial per p07 dossier and remove old reference note.", "Confirm native ResolveRetryButtonText body remains unresolved (p07 U16 partial)."),
    ("SCOR-EV-ISLEVELUP", "scoring", SCORING_CPP, 430,
     "Native IsLevelUpOnly semantics not traced (U16).",
     0, "unresolved_marker", "evidence_table kRuleGrowthIsLevelUpOnly",
     "Evidence table says IsLevelUpOnly semantics not traced.",
     "p07:U16", "medium", "update_stale_fact",
     "Keep explicit p07 U16 partial blocker (IsLevelUpOnly semantics) but align with recovered result UI contract; do not present as fully resolved.", ""),
    ("SCOR-EV-GROWTH-PARAMS", "scoring", SCORING_CPP, 433,
     "GetLevelParams/GetLevelUpParamDiff contents and DisplayName mapping are native (U04).",
     0, "unresolved_marker", "evidence_table kRuleGrowthLevelParams",
     "Evidence table says level param/diff contents and DisplayName mapping are native/unknown.",
     "p07:U04", "high", "update_stale_fact",
     "p07 H4/U04 resolved: row + display key contents recovered; update evidence.", ""),
    ("SCOR-EV-LP", "scoring", SCORING_CPP, 436,
     "Raw LP column 0/1/2/3 interpretation as lives vs delta is unresolved (U05).",
     0, "unresolved_marker", "evidence_table kRuleGrowthLp",
     "Evidence table says LP column interpretation unresolved.",
     "p07:U05", "medium", "keep_explicit_blocker",
     "p07 H5/U05 partial: ApplyLevelRow 0x144e05e50 copies LP to MaxLP/current and carry adds max-LP gain; StartNewGameWithDifficulty base LP unresolved (B_LP_START); keep explicit blocker.", "Decompile StartNewGameWithDifficulty and capture fresh-save LP."),
    ("SCOR-EV-VICTORY", "scoring", SCORING_CPP, 451,
     "Native reward formula and per-level VictoryCoinMultiplier un-serialized (U08/U11).",
     0, "unresolved_marker", "evidence_table kRuleCoinVictoryReward",
     "Evidence table says CalcVictoryCoinReward formula and VictoryCoinMultiplier un-serialized.",
     "p07:U08", "high", "update_stale_fact",
     "p07 H7/U08 resolved: CalcVictoryCoinReward, AddCoin multipliers and per-level VictoryCoinMultiplier recovered; update evidence and replace default 0/unresolved hook.", ""),
    ("SCOR-EV-DECK", "scoring", SCORING_CPP, 469,
     "OutBonusResult is computed by native CalcDrinkDeckBonus; formula unknown (U09).",
     0, "unresolved_marker", "evidence_table kRuleDeckChallenge",
     "Evidence table says CalcDrinkDeckBonus formula unknown.",
     "p07:U09", "high", "update_stale_fact",
     "p07 H8/U09 resolved: CalcDrinkDeckBonus = base (sum alcohol) + 5*special, max multiplier by same-alcohol count 2->trunc(base*1.5), 3->base*2, else base, floor/clamp [0,INT_MAX], f32 fallback 1.0; update evidence.", ""),
    ("SCOR-EV-OVERKILL", "scoring", SCORING_CPP, 478,
     "Text says exceeding Max Intoxication by +10; strictness and BCS_ChobiCondition_FamOverkill internals unresolved (U10).",
     0, "unresolved_marker", "evidence_table kRuleOverkill",
     "Evidence table says overkill predicate strictness unresolved.",
     "p07:U10", "medium", "keep_explicit_blocker",
     "p07 H9/U10 partial: BCS_ChobiCondition_FamOverkill runtime strictness remains partial (B_OVERKILL_RUNTIME); update note with recovered details in p07 dossier.", "Decompile BCS_ChobiCondition_FamOverkill and capture live overkill margin."),
    ("SCOR-EV-OVERKILL-WIDGET", "scoring", SCORING_CPP, 481,
     "No functions/widget tree probed; native slide/fade/text unresolved (U10).",
     0, "unresolved_marker", "evidence_table kRuleOverkillWidget",
     "Evidence table says WB_OverkillBonus widget tree/functions not probed.",
     "p07:U10", "medium", "update_stale_fact",
     "Agent-4/p07 result-UI contract recovered WB_OverkillBonus: SlideIn=0.15f, OffsetX=-120, Fade=0.2, BandPosition [24,200], BandSize [300,40], CDO band [36,290]/[430,34], BandBrush Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi, Font_Heading 20, SYS_05BTN_ING_070, 4 children; update evidence and keep runtime capture blocker only if p07 still partial.", "Cross-check agent-4 audit contract in #p16 thread / agent-4 report."),
    ("SCOR-EV-PLAYRATE", "scoring", SCORING_CPP, 679,
     "p07 U13 WB_MainGame_Board_Score.ExecuteUbergraph L637-L1588 + GetAlcoholUpdateEffectDuration 0x144de95d0\", Confidence::High,",
     0, "unresolved_marker", "evidence_table kRuleBoardPlayRate",
     "Evidence table records U13 recovered double PlayRate formula/guard and GetAlcoholUpdateEffectDuration SSE getter.",
     "p07:U13", "medium", "update_stale_fact",
     "p07 U13 resolved (fix06 agent-17): static UMG L637-L1588 + getter 0x144de95d0 recovered; markers cleared, evidence updated.", ""),
    ("SCOR-EV-NUMBER", "scoring", SCORING_CPP, 475,
     "MakeSignedNumberText and zero/negative change-label formatting are native (U18).",
     0, "unresolved_marker", "evidence_table kRuleNumberFormat",
     "Evidence table marks signed-number formatting native/unresolved.",
     "p07:U18", "medium", "update_stale_fact",
     "p07 U18 resolved: MakeSignedNumberText sign+space+int64(abs) with default FNumberFormattingOptions::Default UseGrouping=1 comma grouping every 3 digits for |N| >= 1000 (+1,234, -2,147,483,648; B_SIGNED_ASNUMBER cleared by agent-45), coin step=max(1,(abs(goal-current)+24)/25), gain label '+{value}'; update evidence row to resolved semantics.", ""),
    ("SCOR-EV-RANK", "scoring", SCORING_CPP, 514,
     "Offset conversion and active rank selection are reference-only (U19).",
     0, "reference_policy", "evidence_table kRuleTrickRankEval",
     "Evidence table says trick rank offset conversion/active-rank selection is reference-only.",
     "p07:U19", "low", "keep_explicit_blocker",
     "p07 U19 partial: keep explicit caveat; update wording to recovered table/offset data and remaining runtime consumer probe.", ""),
    ("SCOR-EV-LEVELINDEX", "scoring", SCORING_CPP, 508,
     "DA_GameLevel_01 LevelIndex absent (inferred 1, U15); VictoryCoinMultiplier and five other fields un-serialized (U11).",
     0, "hypothesis", "evidence_table kRuleProgressionGameLevels",
     "Evidence table says GameLevel_01 LevelIndex inferred and VictoryCoinMultiplier un-serialized.",
     "p07:U15", "medium", "update_stale_fact",
     "p07 U15 resolved for LevelIndex/AdvanceCondition/challenge skip semantics; U11 partial for 30 rule + per-level fields; split wording accordingly.", ""),
    ("SCOR-EV-CHOICE-MONEY", "scoring", SCORING_CPP, 421,
     "Left SYS_05BTN_END_000 Title Screen; right ResolveRetryButtonText(SYS_05BTN_TTL_000); UseMoney=true.",
     0, "stale_fact", "evidence_table kRuleGrowthChoice",
     "Evidence table states WB_Choise UseMoney=true.",
     "p07:H10", "high", "update_stale_fact",
     "Recovered result-UI contract: WB_GameOver creates WB_Choise with UseMoney=false; agent-36 scoring_recovered sets ChoiceDialogModel.use_money=false; update evidence and implementation.", "Sync with agent-4 result UI findings and agent-36 recovered scoring API."),
    ("SCOR-CHOICE-USE-MONEY", "scoring", SCORING_CPP, 1371,
     "out.use_money = true;",
     0, "stale_fact", "build_choice_dialog use_money",
     "build_choice_dialog defaults to UseMoney=true and retry_text_resolved=false unless hook supplied.",
     "p07:U16", "high", "replace_with_recovered",
     "Agent-36 recovered scoring_recovered (U16 integration): ChoiceDialogModel.use_money=false, hide_retry_button field, retry_text_resolved=true by default; wire build_choice_dialog to recovered behavior.", "Owner agent-60 to integrate agent-36 branch c09d52a and update main_game_session/scoring_ui tests."),
    ("SCOR-CHOICE-RETRY", "scoring", SCORING_CPP, 1378,
     "out.retry_text_resolved = false;",
     0, "unresolved_marker", "build_choice_dialog retry resolved flag",
     "build_choice_dialog sets retry_text_resolved=false when override key supplied/absent without hook.",
     "p07:U16", "medium", "verify_against_recovered",
     "Match agent-36 recovered U16 contract (retry_text_resolved=true default, hide-retry byte+0x340 handling); keep native IsLevelUpOnly partial blocker explicit.", ""),
    ("SCOR-H-CHOICE-MONEY", "scoring", SCORING_H, 665,
     "bool use_money = true;",
     0, "stale_fact", "ChoiceDialogModel::use_money",
     "ChoiceDialogModel default use_money=true.",
     "p07:H10", "high", "replace_with_recovered",
     "Set default false to match recovered WB_GameOver -> WB_Choise UseMoney=false contract (agent-36 scoring_recovered.h uses false).", ""),
    ("SCOR-H-RETRY-FLAG", "scoring", SCORING_H, 666,
     "bool retry_text_resolved = false; // U16: ResolveRetryButtonText native",
     0, "unresolved_marker", "ChoiceDialogModel::retry_text_resolved",
     "ChoiceDialogModel default retry_text_resolved=false tied to U16 unresolved resolver.",
     "p07:U16", "medium", "verify_against_recovered",
     "Use recovered U16 contract (retry_text_resolved=true default, hide_retry_button) while documenting remaining native resolver partial status.", ""),
    ("SCOR-INC-LEVELIDX", "scoring", SCORING_INC, 1185,
     "g.level_index_inferred = true;",
     0, "hypothesis", "scoring_data.inc GameLevel_01 level_index_inferred",
     "Generated catalog marks DA_GameLevel_01 LevelIndex inferred.",
     "p07:U15", "medium", "verify_against_recovered",
     "p07 U15 recovered LevelIndex/AdvanceCondition semantics; regenerate or verify flag against recovered dossier and mark explicit if still an inference.", ""),
    # -------------------------------------------------------------- result UI
    ("UI-HDR-R17", "result_ui", UI_H, 22,
     "// reports/tasks/g02.md. Unknowns are listed in reports/tasks/r17.md.",
     0, "stale_fact", "scoring_ui.h header reference",
     "Adapter header documents unknowns in old r17 report instead of recovered p07 status.",
     "", "low", "update_stale_fact",
     "Update header to cite recovered p07 dossier and agent-48/agent-4 result-screen contract; remove stale r17 unknown pointer.", ""),
    ("UI-FALLBACK-EN-H", "result_ui", UI_H, 64,
     "//   4. `fallback_en`.",
     0, "placeholder", "ScoringUiBinder text resolver fallback_en",
     "Text resolver documents fallback_en as a fourth lookup source.",
     "p06:U21", "medium", "verify_against_recovered",
     "p06 U21 recovered_with_caveats: all 200 BAR_TALK keys exist across 17 loc tables (en/ja extracted; other 13 languages source-table only); replace guessed English fallback text with real localized text lookup; do not invent text for missing keys.", ""),
    ("UI-CHOICE-COST", "result_ui", UI_H, 145,
     "// cost field (unknown U-choice-cost).",
     0, "unresolved_marker", "scoring_ui.h bind_choice_dialog cost field",
     "Choice dialog binder notes ChoiceDialogModel has no cost field (unknown U-choice-cost) and defaults use_money_count=10.",
     "p07:U16", "medium", "verify_against_recovered",
     "Recovered result-UI contract: ChoiceDialogModel.use_money=false; WB_Choise UseMoneyCount default 10 still relevant only if coin branch shown; verify binder against agent-4 contract and agent-36 API (hide_retry_button).", ""),
    ("UI-PLUS28-H", "result_ui", UI_H, 177,
     "// bonus. The extracted \"+28\" placeholder for TextBlock_CoinBonus is cleared;",
     0, "placeholder", "scoring_ui.h bind_deck_bonus +28 placeholder",
     "Deck bonus binder clears the extracted '+28' placeholder and keeps coin row Collapsed until U09 hook resolves.",
     "p07:H8", "high", "replace_with_recovered",
     "p07 H8/U09 resolved CalcDrinkDeckBonus; agent-4 contract: show HorizontalBox_59 + TextBlock_CoinBonus=MakeSignedNumberText(bonus) ('+N'); open SE always, challenge SE only same==3; replace placeholder-only handling with recovered computation.", ""),
    ("UI-FALLBACK-EN-CPP", "result_ui", UI_CPP, 201,
     "std::string ScoringUiBinder::resolve_key(std::string_view key, std::string_view fallback_en) const",
     0, "placeholder", "ScoringUiBinder::resolve_key fallback parameter",
     "Text lookup returns caller/English fallback when localization lookups miss.",
     "p06:U21", "medium", "verify_against_recovered",
     "Replace fallback_en text source with recovered localization resolution; keep real text tables and fail visibly on missing keys instead of guessed English text.", ""),
    ("UI-CHOICE-INDEX", "result_ui", UI_CPP, 346,
     "const int index = choice.use_money ? 1 : 0;",
     0, "stale_fact", "bind_choice_dialog switcher index",
     "Choice dialog picks switcher index from choice.use_money (currently default true).",
     "p07:U16", "medium", "verify_against_recovered",
     "With UseMoney=false default, verify switcher index 0 / plain-text path against agent-4 contract and agent-48 tests; ensure retry hide flag applied.", ""),
    ("UI-PLUS28-CPP", "result_ui", UI_CPP, 459,
     "// U09: OutBonusResult is native/unresolved; the extracted \"+28\" default is",
     0, "placeholder", "bind_deck_bonus coin row",
     "Deck bonus binding treats OutBonusResult as unresolved/native placeholder.",
     "p07:H8", "high", "replace_with_recovered",
     "Use recovered CalcDrinkDeckBonus result (H8/U09) and MakeSignedNumberText formatting; bind real bonus value instead of placeholder clearing.", ""),
    # ----------------------------------------------------------------- session
    ("SESS-HDR-01", "session", SESSION_H, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room main-game session controller.",
     0, "clean_room_header", "main_game_session.h header",
     "Session controller header declares clean-room module.",
     "", "medium", "remove_clean_room",
     "Reword header; update references from b05 reconstruction to recovered logic and p16 integration.", ""),
    ("SESS-HDR-02", "session", SESSION_H, 6,
     "// entry flow (G06-G08) and the hypothesized StartGamePhase -> Start link (G09).",
     0, "hypothesis", "main_game_session.h G09 link",
     "Header notes hypothesized StartGamePhase -> Start link (G09).",
     "", "medium", "keep_explicit_blocker",
     "G09 remains hypothesized in b05; keep explicit transition confidence/unknown and ensure recovered p16 logic does not depend on unverified shortcut.", ""),
    ("SESS-HDR-03", "session", SESSION_H, 15,
     "//   * Every unresolved b05 branch (open questions Q1-Q8, mixed-confidence",
     0, "clean_room_header", "main_game_session.h design boundaries",
     "Header states every unresolved b05 branch is isolated behind SessionPolicies.",
     "", "medium", "update_stale_fact",
     "After p16 integration, replace generic policy isolation wording with explicit list of remaining unresolved b05 branches and recovered policy contracts.", ""),
    ("SESS-CONF-01", "session", SESSION_H, 180,
     "TransitionConfidence confidence = TransitionConfidence::Hypothesized;",
     0, "hypothesis", "TransitionSpec::confidence default",
     "TransitionSpec confidence defaults to Hypothesized.",
     "", "low", "verify_against_recovered",
     "Keep confidence model only while b05 transition hypotheses remain; audit entries individually and remove resolved hypothetical rows from active paths.", ""),
    ("SESS-T08-H", "session", SESSION_H, 484,
     "// false selects the hypothesized dynamic fallback SelectGlassPlayer (T08).",
     0, "hypothesis", "SessionPolicies::both_glass_selected T08 fallback",
     "Header documents false -> hypothesized dynamic fallback SelectGlassPlayer (T08).",
     "", "medium", "keep_explicit_blocker",
     "T08 remains unresolved b05 dynamic class branch; keep explicit policy fallback and do not present as confirmed.", ""),
    ("SESS-RNG-H", "session", SESSION_H, 539,
     "// Deterministic host RNG (SplitMix64, not claimed to match the game RNG).",
     0, "host_policy", "SessionContext rng field",
     "Session context uses deterministic SplitMix64 host RNG not claimed to match game RNG.",
     "p06:U02", "medium", "verify_against_recovered",
     "Search/bar RNG consumers should use recovered p06 U02 LCG where the original draws apply; keep deterministic test RNG only for non-gameplay test harnesses.", ""),
    ("SESS-CPP-HDR-01", "session", SESSION_CPP, 1,
     "// Drunken Goddess Reflux PS4 port - clean-room main-game session controller.",
     0, "clean_room_header", "main_game_session.cpp header",
     "Session implementation header declares clean-room controller.",
     "", "medium", "remove_clean_room", "Reword header and update evidence references.", ""),
    ("SESS-T06", "session", SESSION_CPP, 178,
     "\"T06\", \"SelectGlassPlayer\", \"SelectGlassPlayer\", StateIndex::SelectGlassPlayer",
     0, "hypothesis", "transition table T06",
     "T06 SelectGlassPlayer self re-entry row is Hypothesized with predicate not decoded.",
     "", "low", "keep_explicit_blocker", "Keep explicit unknown transition row; gate off by default policy unless recovered evidence confirms.", ""),
    ("SESS-T08", "session", SESSION_CPP, 180,
     "\"T08\", \"SelectGlassBartender\", \"SelectGlassPlayer\", StateIndex::SelectGlassBartender",
     0, "hypothesis", "transition table T08",
     "T08 SelectGlassBartender -> dynamic SelectGlassPlayer row is Hypothesized.",
     "", "medium", "keep_explicit_blocker", "Keep explicit unknown dynamic-class branch behind policy; do not label confirmed.", ""),
    ("SESS-T10", "session", SESSION_CPP, 182,
     "\"T10\", \"SelectedGlassBoth\", \"Cheer\", StateIndex::SelectedGlassBoth",
     0, "hypothesis", "transition table T10",
     "T10 Cheer activation condition hypothesized.",
     "", "medium", "keep_explicit_blocker", "Keep explicit condition unknown behind policy.should_launch_cheer.", ""),
    ("SESS-T19", "session", SESSION_CPP, 191,
     "\"T19\", \"CoinFlip\", \"SelectGlassBartender\", StateIndex::CoinFlip",
     0, "hypothesis", "transition table T19",
     "T19 CoinFlip dynamic coin-result branch hypothesized.",
     "", "medium", "keep_explicit_blocker", "Keep explicit unknown behind policy.coin_flip_bartender_first.", ""),
    ("SESS-T23", "session", SESSION_CPP, 195,
     "\"T23\", \"BustPlayer\", \"GameOver\", StateIndex::BustPlayer",
     0, "hypothesis", "transition table T23",
     "T23 BustPlayer -> GameOver condition assumed LP==0 constant.",
     "", "medium", "verify_against_recovered",
     "Verify LP==0 branch against recovered p07 U05/H5 and p06 U20 data; keep explicit policy decision until confirmed.", ""),
    ("SESS-T24", "session", SESSION_CPP, 196,
     "\"T24\", \"BustPlayer\", \"SearchMode (subsystem sub-loop)\"",
     0, "hypothesis", "transition table T24",
     "T24 BustPlayer -> SearchMode branch condition partially traced.",
     "", "medium", "verify_against_recovered", "Check against recovered search session/resume semantics (p06 U01); keep policy decision explicit.", ""),
    ("SESS-T25", "session", SESSION_CPP, 197,
     "\"T25\", \"BustPlayer\", \"ChoiseSkillItem\", StateIndex::BustPlayer",
     0, "hypothesis", "transition table T25",
     "T25 BustPlayer -> ChoiseSkillItem relationship not fully traced.",
     "", "medium", "verify_against_recovered", "Keep explicit uncertainty; validate against recovered result/skill flow.", ""),
    ("SESS-T27", "session", SESSION_CPP, 199,
     "\"T27\", \"BustBoth\", \"Terminal (CS_Battle_Draw)\"",
     0, "hypothesis", "transition table T27",
     "T27 BustBoth terminal flow marked hypothesized condition.",
     "", "low", "verify_against_recovered", "Validate draw flow against recovered p07 H10/U14 coin handling (partial).", ""),
    ("SESS-T29", "session", SESSION_CPP, 201,
     "\"T29\", \"Ending trigger (unobserved)\", \"Ending_01 / Ending_02\"",
     0, "hypothesis", "transition table T29",
     "T29 ending trigger unobserved; ending states unreferenced.",
     "", "medium", "keep_explicit_blocker", "Keep explicit unknown; do not claim ending trigger wiring confirmed.", ""),
    ("SESS-G09", "session", SESSION_CPP, 210,
     "\"G09\", \"BCS_MainGameSubsystem:StartGamePhase\", \"GA_MainGameState_Start\"",
     0, "hypothesis", "transition table G09",
     "G09 StartGamePhase -> Start link hypothesized.",
     "", "medium", "keep_explicit_blocker", "Keep behind SessionPolicies::start_game_phase; mark unverified.", ""),
    ("SESS-G13", "session", SESSION_CPP, 214,
     "\"G13\", \"Boot.umap\", \"LV_Sandbox_MainGame\"",
     0, "hypothesis", "transition table G13",
     "G13 developer shortcut key transition hypothesized/not wired.",
     "", "low", "keep_explicit_blocker", "Leave unwired; mark debug-only unverified.", ""),
    ("SESS-POL-CHEER", "session", SESSION_CPP, 466,
     "// hypothesized in b05; call confirmed at K[103] @2961).",
     0, "hypothesis", "default_session_policies should_launch_cheer",
     "Default Cheer launch policy is true based on hypothesized b05 condition.",
     "", "medium", "keep_explicit_blocker", "Keep policy hook explicit; verify condition in original runtime before upgrading confidence.", ""),
    ("SESS-POL-T12", "session", SESSION_CPP, 486,
     "// T12/T13: the native predicate choosing the fast path is not decoded (b05",
     0, "unresolved_marker", "default_session_policies suggest_rules_fast_path",
     "T12/T13 fast-path predicate not decoded; default takes main path T13.",
     "", "medium", "keep_explicit_blocker", "Keep policy hook and explicit unknown; do not hard-code predicate.", ""),
    ("SESS-POL-RETRY", "session", SESSION_CPP, 496,
     "// G10 GetRetryOpenLevelOptions native body is unresolved -> empty options.",
     0, "unresolved_marker", "default_session_policies retry_open_level_options",
     "G10 GetRetryOpenLevelOptions native body unresolved -> empty string.",
     "", "medium", "keep_explicit_blocker", "Keep explicit unknown behind policy; probe native body to recover retry map options.", ""),
    ("SESS-POL-U16", "session", SESSION_CPP, 498,
     "// U16 ResolveRetryButtonText override: empty -> scoring reference key.",
     0, "reference_policy", "default_session_policies retry_text_override_key",
     "Retry text override policy defaults to empty (falls back to scoring reference key).",
     "p07:U16", "medium", "verify_against_recovered",
     "Align with agent-36 recovered U16 contract (retry hide flag + resolver defaults) and agent-4 result UI contract.", ""),
    ("SESS-T08-FALLBACK", "session", SESSION_CPP, 1083,
     "\"T08\", \"dynamic_class=SelectGlassPlayer_C (hypothesized)\");",
     0, "hypothesis", "SelectedGlassBoth/Bartender T08 dynamic class trace",
     "Runtime trace records hypothesized dynamic SelectGlassPlayer class fallback for T08.",
     "", "medium", "keep_explicit_blocker", "Keep explicit hypothetical marker in trace until T08 resolved.", ""),
    ("SESS-TURNEND", "session", SESSION_CPP, 1118,
     "\"Turn.End (K[12] @219; source unresolved Q3)\");",
     0, "unresolved_marker", "SelectedGlassBothState wait Turn.End source",
     "Turn.End external source unresolved (Q3).",
     "", "low", "keep_explicit_blocker", "Keep explicit Q3 unknown; probe external Turn.End source solver.", ""),
    ("SESS-GAUGE-ASSUME", "session", SESSION_CPP, 1265,
     "// Host mirror: b05 only proves ResetFamRuleGauge on the T12 fast path",
     0, "host_policy", "SuggestChangeRulesState gauge reset assumption",
     "Gauge reset after main-path suggestion is assumed; host mirror resets gauge.",
     "", "medium", "verify_against_recovered",
     "Verify Fam rule gauge reset against recovered p08 gauge rules (0x144df5cd0 Reset) and script flow; keep assumption explicit until traced.", ""),
    ("SESS-TOTALTP", "session", SESSION_CPP, 1299,
     "ctx.total_tp = 1; // host default (exact native value unresolved)",
     0, "host_policy", "ChoiseSkillItemState TotalTP default",
     "TotalTP fallback 1 is a host default; native value unresolved.",
     "", "low", "keep_explicit_blocker", "Probe SetTotalTP default and initial TotalTP value; keep explicit host default until confirmed.", ""),
    ("SESS-T23-TRACE", "session", SESSION_CPP, 1633,
     "\" (constant 0 hypothesized, T23)\");",
     0, "hypothesis", "BustPlayer GameOver trace constant",
     "BustPlayer trace notes LP==0 constant 0 hypothesized.",
     "", "low", "verify_against_recovered", "Verify LP equality constant/live value with recovered p07 LP rules (U05 partial).", ""),
    ("SESS-ENDING-ASSUME", "session", SESSION_CPP, 1944,
     "// behavior is hypothesized in b05 (Q2).",
     0, "hypothesis", "Ending family behavior assumption",
     "Ending state records hypothesized inherited ending family behavior (Q2).",
     "", "medium", "keep_explicit_blocker", "Keep explicit unknown; verify ending family script/inheritance before marking confirmed.", ""),
    ("SESS-G09-TRACE", "session", SESSION_CPP, 2024,
     ": \"G09 -> Start (hypothesized native body)\");",
     0, "hypothesis", "maybe_start_game_phase G09 trace",
     "StartGamePhase transition trace records hypothesized native body.",
     "", "medium", "keep_explicit_blocker", "Keep explicit hypothetical trace until G09 native body is recovered.", ""),
    ("SESS-SYN-CLASSIFY", "session", SESSION_CPP, 2244,
     "// Host policy for U01 (strong/weak classification is unresolved in b05/g01):",
     0, "host_policy", "run_full_round_scenario classify_drink synthetic policy",
     "Scenario driver uses synthetic test policy classifying weak 10/30 and strong otherwise.",
     "", "medium", "verify_against_recovered",
     "Bar rule U01 is outside slice 8 (owned by bar/p15); synthetic hook must remain test-only and not be presented as game logic; replace when bar recovery confirms classification.", ""),
    ("SESS-SYN-COIN", "session", SESSION_CPP, 2251,
     "// Host policy for U08 (victory coin base unresolved): 100 coins base so the",
     0, "host_policy", "run_full_round_scenario victory_coin_reward synthetic 100",
     "Scenario driver injects synthetic 100-coin victory reward hook.",
     "p07:U08", "high", "replace_with_recovered",
     "p07 H7/U08 resolved CalcVictoryCoinReward/AddCoin multipliers; remove synthetic 100-coin hook and let recovered scoring compute victory reward.", "Coordinate with agent-36 recovered scoring API / agent-60 integration."),
    ("SESS-SYN-T12", "session", SESSION_CPP, 2255,
     "// Host policy for the unresolved T12/T13 predicate: suggest a Fam rule",
     0, "host_policy", "run_full_round_scenario suggest_rules_fast_path synthetic policy",
     "Scenario driver picks T12/T13 via synthetic every-third-cheer host policy.",
     "", "medium", "keep_explicit_blocker", "Keep test-only policy clearly labeled; native T12/T13 predicate remains undecoded (b05).", ""),
    # --------------------------------------------------------------------- fam
    ("FAM-RT-HDR-01", "fam", FAM_RT_H, 2,
     "// sequence runtime (task g04, clean-room).",
     0, "clean_room_header", "fam_runtime.h header",
     "Fam runtime header declares clean-room g04 module.",
     "", "high", "remove_clean_room",
     "Reword to recovered p08 Fam runtime; integrate p08 runtime_model rules (eligibility, weight scaling, weighted picker, selector, combiner, activation, gauge, blessing, femme, lock_random_trick_type, costs, alcohol_max, cutin_conditions, script_flow) from tools/gameplay/fam_runtime_model.py.", ""),
    ("FAM-RT-UNK-01", "fam", FAM_RT_H, 33,
     "// Documented unknowns / assumptions (also listed in manifest \"gaps\"):",
     0, "unresolved_marker", "fam_runtime.h documented unknowns",
     "Header lists b17-era unknowns/assumptions (bytecode not decoded, loop default, cut-in branch selection, trailing predicates).",
     "p08:manifest_gaps", "high", "update_stale_fact",
     "p08 resolved 20 b17 manifest gaps into resolved/partial/blocked statuses and recovered cut-in conditions/script flow; replace header gaps with reconciled p08 statuses and only genuine p08 open blockers (blueprint_bodies, engine_media_flipbook, chooser_execution, deck_source, callers_save, periodic_animation_loop_curves, fullscreen_movie_layer, blueprint_rig_lipsync, blocking_timing, audio_voice).", ""),
    ("FAM-RT-LOOP-01", "fam", FAM_RT_H, 38,
     "loop_source=media_player_setting_unresolved and can be overridden per",
     0, "unresolved_marker", "fam_runtime.h LoopSource::MediaPlayerSettingUnresolved",
     "23/62 media DAs use UseMediaPlayerSetting; manifest default loop=false labeled unresolved.",
     "p08:manifest_gap_11", "medium", "keep_explicit_blocker",
     "p08 manifest gap 11 blocked_engine_loop_default: keep explicit blocker + loop_override; next probe engine helper/vtable loop evaluation.", ""),
    ("FAM-RT-CUTIN-01", "fam", FAM_RT_H, 45,
     "non-None-trick branch. FamTrickCutInRequest::cutin_movie_branch still",
     0, "unresolved_marker", "fam_runtime.h cut-in branch callback",
     "FamFamTrickCutIn branch still selected explicitly by caller until gameplay callers computing trick enum decoded.",
     "p08:cutin_conditions", "high", "replace_with_recovered",
     "p08 recovered cutin_conditions (FamTrickCutIn 0x144d91840 + compare 0x144d61630 default Op=Equal Value=None; fullscreen iff category 0; default combo if FamTableLevel>=4 -> Combo2 else Combo1; trailing level==4 idle) and script_flow; wire recovered branch logic so caller no longer chooses branch.", ""),
    ("FAM-RT-FALLBACK-01", "fam", FAM_RT_H, 321,
     "std::string fallback_animation;",
     0, "fallback_behavior", "FamChooser::fallback_animation",
     "Chooser fallback animation field/data is part of runtime manifest.",
     "p08:open_blocker:chooser_execution", "low", "verify_against_recovered",
     "p08 chooser evaluator self-tests pass 143 b17 vectors but not executed in Unreal/PS4; verify fallback behavior via CT_MovieSource_Fam_V3 runtime trace; keep blocker explicit.", ""),
    ("FAM-RT-FALLBACK-02", "fam", FAM_RT_H, 571,
     "// phase_key/row_index (fallback DA_FamAnim_Idle_A_00) and plays it.",
     0, "fallback_behavior", "FamCharacterRuntime::play_search",
     "play_search falls back to DA_FamAnim_Idle_A_00 on unknown phase/row.",
     "p08:open_blocker:chooser_execution", "low", "verify_against_recovered", "Verify fallback selection with recovered chooser execution; keep explicit open blocker.", ""),
    ("FAM-RT-GAPS", "fam", FAM_RT_H, 347,
     "std::vector<std::string> gaps;",
     0, "manifest_gap", "FamManifest::gaps",
     "Manifest carries b17-era gaps list.",
     "p08:manifest_gaps", "medium", "verify_against_recovered",
     "Reconcile manifest gaps with p08 20-gap resolution table (resolved/partial/blocked); update generator analysis/gameplay/fam_runtime_manifest.json gaps so only genuine open blockers remain.", "tools/gameplay/build_fam_runtime_manifest.py regeneration + p08 model cross-check."),
    ("FAM-RT-MEDIA", "fam", FAM_RT_H, 14,
     "//      30 extracted PaperFlipbooks (24 fps serialized, 15 fps fallback).",
     0, "hypothesis", "fam_runtime.h flipbook timing note",
     "Header notes 30 extracted PaperFlipbooks with 24 fps serialized and 15 fps fallback.",
     "p08:open_blocker:engine_media_flipbook", "low", "keep_explicit_blocker",
     "p08 engine_media_flipbook: PaperZD/PaperFlipbook runtime and PS4 execution not verified; keep explicit blocker and next probe engine helpers 0x144cf5940/0x144d58ca0/0x144d590d0.", ""),
    ("FAM-RT-NO-INVENT", "fam", FAM_RT_H, 495,
     "// invented for them (see gaps).",
     0, "unresolved_marker", "FamPlayRequest carried metadata",
     "Comment says no behavior is invented for command variant metadata (see gaps).",
     "p08:open_blocker:blueprint_rig_lipsync", "low", "keep_explicit_blocker",
     "Command variant/rig/lipsync semantics remain p08 open blocker blueprint_rig_lipsync; keep explicit.", ""),
    ("FAM-HOST-HDR-01", "fam", FAM_HOST_H, 1,
     "// r19 headless Fam runtime host (clean-room).",
     0, "clean_room_header", "fam_runtime_host.h header",
     "Fam runtime host header declares clean-room r19 module.",
     "", "medium", "remove_clean_room", "Reword as recovered p08 host and cite recovered model; keep headless test host boundary.", ""),
    ("FAM-HOST-SYN-01", "fam", FAM_HOST_H, 16,
     "(all payloads in tests are synthetic; see tests/test_fam_integration.cpp).",
     0, "clean_room_header", "fam_runtime_host.h test payload note",
     "Host docs say test payloads are synthetic.",
     "p08:open_blocker:audio_voice", "info", "verify_against_recovered",
     "Synthetic payloads are acceptable in unit-test fixtures only; production PS4 path must use real extracted media/audio (audio_voice remains p08 blocker: raw audio payloads absent).", ""),
    ("FAM-HOST-GAPS-01", "fam", FAM_HOST_H, 28,
     "// Known gaps (documented in reports/tasks/r19.md):",
     0, "unresolved_marker", "fam_runtime_host.h known gaps",
     "Host header lists r19 renderer/catalog/movie gaps (depth/alpha/chroma, x08 GLB, DGFV-only).",
     "p08:open_blocker:fullscreen_movie_layer", "medium", "update_stale_fact",
     "Reconcile r19 gaps with p08 open blockers (fullscreen_movie_layer, blueprint_rig_lipsync, engine_media_flipbook) and cite p08 dossier; add opaque/chroma/pixel-layer requirements.", ""),
    ("FAM-HOST-CHOOSER-01", "fam", FAM_HOST_H, 127,
     "bool chooser_fallback = false;",
     0, "fallback_behavior", "FamHostState::chooser_fallback",
     "Host state records chooser fallback usage.",
     "p08:open_blocker:chooser_execution", "low", "keep_explicit_blocker", "Keep fallback telemetry; verify chooser execution on PS4 against CT_MovieSource_Fam_V3 (p08 blocker chooser_execution).", ""),
    ("FAM-CAT-HDR-01", "fam", FAM_CAT_H, 1,
     "// r19 Fam integration asset catalog (clean-room).",
     0, "clean_room_header", "fam_asset_catalog.h header",
     "Fam asset catalog header declares clean-room r19 module.",
     "", "medium", "remove_clean_room", "Reword as recovered p08 catalog; reference recovered data assets and p08 dossier.", ""),
    ("FAM-CAT-CHOOSER", "fam", FAM_CAT_H, 285,
     "// manifest fallback (DA_FamAnim_Idle_A_00) with fallback_used == true.",
     0, "fallback_behavior", "FamAssetCatalog::choose fallback",
     "Unknown phase/row resolves to manifest fallback DA_FamAnim_Idle_A_00 with fallback_used.",
     "p08:open_blocker:chooser_execution", "low", "keep_explicit_blocker", "Verify against recovered chooser table/runtime; keep explicit fallback telemetry and chooser_execution blocker.", ""),
    ("FAM-RENDER-HDR-01", "fam", FAM_RENDER_H, 1,
     "// r19 Fam render bridge (clean-room): x09 flipbook descriptors -> d04 renderer",
     0, "clean_room_header", "fam_render_bridge.h header",
     "Fam render bridge header declares clean-room r19 module.",
     "", "medium", "remove_clean_room",
     "Reword header; full renderer (depth/alpha/chroma, x08 GLB 3D) remains p22/p08 blocker; do not claim full Fam rendering in this bridge.", ""),
    ("FAM-RENDER-GAPS", "fam", FAM_RENDER_H, 20,
     "// Known renderer gaps (recorded per command, not silently dropped):",
     0, "unresolved_marker", "fam_render_bridge.h renderer gaps",
     "Renderer gaps: no depth buffer/alpha test/chroma key, x08 GLB 3D not implemented.",
     "p08:open_blocker:fullscreen_movie_layer", "medium", "keep_explicit_blocker",
     "Keep explicit renderer gaps; p08 fullscreen_movie_layer blocker + p22 GNM renderer work must close before claiming full Fam rendering.", ""),
    ("FAM-MANIFEST-LOOP", "fam", FAM_MANIFEST, 278,
     "if (raw == \"media_player_setting_unresolved\") {",
     0, "unresolved_marker", "fam_manifest.cpp LoopSource parsing",
     "Manifest parser accepts media_player_setting_unresolved loop source.",
     "p08:manifest_gap_11", "low", "keep_explicit_blocker",
     "Matches p08 manifest gap 11 (blocked_engine_loop_default); keep blocked marker until engine loop default recovered.", ""),
    ("FAM-MANIFEST-GAPS", "fam", FAM_MANIFEST, 1160,
     "manifest.gaps =",
     0, "manifest_gap", "fam_manifest.cpp gaps field reader",
     "Manifest loader reads gaps array from JSON manifest.",
     "p08:manifest_gaps", "info", "verify_against_recovered",
     "Populate manifest gaps from reconciled p08 20-gap table; stop carrying stale b17 gap text.", ""),
    # ------------------------------------------------------------- data model
    ("MODEL-WEIGHTSCALE", "data_model", MODEL_H, 76,
     "// three combos per level).  The scaling formula itself is unresolved.",
     0, "unresolved_marker", "WeightScaling enum comment",
     "Data model comment states FamAlcoholHalfDouble scaling formula unresolved.",
     "p08:runtime_model.weight_scaling", "high", "replace_with_recovered",
     "p08 weight_scaling recovered at 0x144ded240 modes 0/1/2 (half/double scaling logic and constants); update model comment and implement formula in Fam runtime.", "Cross-check tools/gameplay/fam_runtime_model.py weight_scaling vectors."),
    ("MODEL-DISABLED", "data_model", MODEL_H, 59,
     "DisabledPlaceholder,",
     0, "disabled_asset", "SkillKind::DisabledPlaceholder",
     "SkillKind enum has DisabledPlaceholder for disabled legacy skills.",
     "p08:legacy_placeholders", "info", "verify_against_recovered",
     "p08 confirms DA_FamSkillItem_0005/0016 disabled placeholders and DA_FamSkillItem_0010 disabled with no abilities (omitted from rule list/suggest switch); keep enum only if mapped from enabled byte +0x30 data, document evidence.", ""),
    # ------------------------------------------- gap-closing curated entries
    ("SRCH-EV-BARDRINK", "search", SEARCH_CPP, 406,
     "AddGlass(10), SetGlassLabel(10, unresolved Base hash), WaitSelectGlass, restores camera (90,-60,10).\"},",
     0, "stale_fact", "evidence_table kRuleBarDrink",
     "Evidence row for CS_Search_BarDrink calls the Base FText label an unresolved hash and describes restores camera only.",
     "p06:U16", "high", "update_stale_fact",
     "p06 U16 recovered: SetGlassLabel Base FText key c4ca4238a0b923820dcc509a6f75849b = MD5('1'), source string '1' (literal '1'); update the evidence row and remove unresolved-hash wording.", ""),
    ("SRCH-U10-REF-CONT", "search", SEARCH_CPP, 1921,
     "// serialized count; the reference policy advances 5/10 and deducts the",
     0, "reference_policy", "FamTalk challenge comment continuation",
     "Reference policy comment says AdvanceChallengeRounds has no serialized count and advances 5/10 for 400/800 coins.",
     "p06:U10", "high", "update_stale_fact",
     "Replace the reference policy with recovered BCS_GameLevelDataAsset skip table (5->400, 10->800), CanAdvanceChallenge 0x144e08170 and AdvanceChallengeRounds 0x144e13590 gates; update comment.", ""),
    ("SRCH-U10-REF-ZERO", "search", SEARCH_CPP, 1947,
     "// the serialized reference policy leaves both at zero.",
     0, "reference_policy", "FamTalk StartMainGame handoff comment",
     "StartMainGame handoff comment defers cost/rounds to the reference policy (zero for next-round).",
     "p06:U10", "low", "verify_against_recovered",
     "After porting U10 recovered gates, re-check the next-round handoff behavior (requested_rounds=0) against recovered TryAdvanceChallengeRounds and remove reference-policy wording.", ""),
    ("SRCH-RT-ASGN-CONT", "search", SEARCH_RT_H, 14,
     "//     generation is an explicitly documented host policy;",
     0, "host_policy", "search_runtime.h assignment policy continuation",
     "Continuation of the header note that native BuildSearchAssignments is not decompiled and uses a host policy.",
     "p06:U02", "high", "replace_with_recovered",
     "p06 U02 recovered BuildSearchAssignments 0x144e2a3f0 / DrawSearchAssignments 0x144e2c080; replace host generation policy with recovered flow and update header.", ""),
    ("SRCH-RT-POLICY-CONT", "search", SEARCH_RT_H, 61,
     "// BuildSearchAssignments is not decompiled)",
     0, "host_policy", "search_runtime.h deterministic assignment policy continuation",
     "Continuation of the deterministic host assignment policy comment (BuildSearchAssignments not decompiled).",
     "p06:U02", "high", "replace_with_recovered",
     "Replace deterministic host assignment policy with recovered U02 draw and saved-assignment structures.", ""),
    ("SCOR-DISPLAYKEY-CONT", "scoring", SCORING_CPP, 156,
     "// Provisional label associations from the difficulty preview labels",
     0, "reference_policy", "reference_level_param_display_key provenance comment",
     "Comment marks difficulty preview parameter label associations as provisional.",
     "p07:U04", "high", "replace_with_recovered",
     "p07 H4/U04 resolved: replace provisional label mapping with recovered GetLevelParams/GetLevelUpParamDiff descriptor and DisplayName key data.", ""),
    ("SCOR-EV-DIFFPREV-SRC", "scoring", SCORING_CPP, 360,
     "\"confirmed.difficulty.difficulty_ui + unresolved BCS_DifficultySelectDialog\", Confidence::Medium,",
     0, "unresolved_marker", "evidence_table kRuleDifficultyPreview source",
     "Difficulty preview evidence source lists unresolved BCS_DifficultySelectDialog at Confidence::Medium.",
     "p07:U06", "high", "update_stale_fact",
     "p07 U06 resolved: difficulty preview arithmetic and invalid raw enum fallback recovered (GetDifficulty 0x144e0aad0 + preview builder); replace Medium/unresolved evidence source.", ""),
    ("SCOR-EV-RETRY-SRC", "scoring", SCORING_CPP, 616,
     "p07 U16 BCS_GrowthScreenWidget.ResolveRetryButtonText\", Confidence::Confirmed,",
     0, "unresolved_marker", "evidence_table kRuleGrowthRetryText source",
     "Retry-text evidence source records recovered ResolveRetryButtonText contract at Confidence::Confirmed.",
     "p07:U16", "medium", "update_stale_fact",
     "p07 U16 partial (fix06 agent-17): ResolveRetryButtonText 0x144e65ec0, IsLevelUpOnly +0x328, GetRetryOpenLevelOptions 0x144e65a70, ShowGrowthScreen/LeftOnly slot93 override 0x144d872c0 recovered; remaining blocker B_RETRY_OPTION_BYTES only.", ""),
    ("SCOR-EV-VICTORY-SRC", "scoring", SCORING_CPP, 450,
     "\"unresolved.native_methods_without_bytecode BCS_MainGameSubsystem.CalcVictoryCoinReward + H7\", Confidence::Blocked,",
     0, "unresolved_marker", "evidence_table kRuleCoinVictoryReward source",
     "Victory coin evidence source lists CalcVictoryCoinReward as native method without bytecode at Confidence::Blocked.",
     "p07:U08", "high", "update_stale_fact",
     "p07 H7/U08 resolved: CalcVictoryCoinReward, AddCoin multipliers and per-level VictoryCoinMultiplier recovered; replace Blocked evidence row with recovered functions/vectors.", ""),
    ("SCOR-EV-COINFLOW", "scoring", SCORING_CPP, 457,
     "\"CS_Search_Rabbit AddCoin(50); CS_Battle_Win/_Draw have AddCoinBattleWin_C graph unresolved (U14).\"},",
     0, "unresolved_marker", "evidence_table kRuleCoinBattleFlow source",
     "Battle coin flow evidence row says AddCoinBattleWin_C graph is unresolved (U14).",
     "p07:U14", "medium", "update_stale_fact",
     "p07 U14 partial: AddCoin/SetCoin helpers recovered; AddCoinBattleWin_C/HideCoinUI_C Blueprint graphs remain partial (B_BP_BYTECODE, B_BUST_BRANCH, B_RUNTIME_CAPTURE); update evidence row to partial recovered status and keep explicit blocker.", ""),
    ("SCOR-EV-KEYGRANT-SRC", "scoring", SCORING_CPP, 496,
     "\"Field references DA_SkillItemV2_0009; field-name reading, runtime grant not traced.\"},",
     0, "unresolved_marker", "evidence_table kRuleProgressionKeyGrant",
     "Goddess Fragment GrantOnFamDefeatedBy row says runtime grant is not traced.",
     "", "low", "keep_explicit_blocker",
     "Keep explicit unknown: GrantOnFamDefeatedBy runtime grant is outside resolved p07 items; cross-check p08 Fam defeat rule activation and p06 U19 key hook data before claiming runtime wiring.", ""),
    ("SCOR-EV-RANK-SRC", "scoring", SCORING_CPP, 513,
     "\"unresolved native/trick consumers + skill_items.json rank modes\", Confidence::Low,",
     0, "unresolved_marker", "evidence_table kRuleTrickRankEval source",
     "Trick rank evidence source cites unresolved native/trick consumers at Confidence::Low.",
     "p07:U19", "low", "keep_explicit_blocker",
     "p07 U19 partial: keep explicit caveat; update evidence wording to recovered table/offset data and remaining runtime consumer probe.", ""),
    ("SCOR-HYPO-FIELD", "scoring", SCORING_H, 54,
     "std::string_view hypothesis;",
     0, "hypothesis", "HypothesisRef::hypothesis",
     "HypothesisRef struct carries generated clean-room hypothesis text (H1-H10).",
     "", "medium", "update_stale_fact",
     "HypothesisRef/hypotheses() apparatus becomes obsolete once recovered scoring replaces generated H1-H10 (agent-36 scoring_recovered); remove or retain only unresolved partial items (H5, H6, H9, H10).", ""),
    ("SCOR-H-LEVELIDX", "scoring", SCORING_H, 194,
     "int level_index = 0; // 1-based; DA_GameLevel_01 inferred from order (U15)",
     0, "hypothesis", "GameLevelData::level_index",
     "GameLevelData comment says DA_GameLevel_01 LevelIndex is inferred from order (U15).",
     "p07:U15", "medium", "update_stale_fact",
     "p07 U15 resolved: GameLevel LevelIndex/AdvanceCondition/challenge skip semantics recovered (EvaluateAdvanceCondition 0x144e2e820 etc.); update field comment to recovered evidence and note U11 partial only for un-serialized fields.", ""),
    ("SCOR-H-HARDMOD", "scoring", SCORING_H, 406,
     "// means unresolved.",
     0, "unresolved_marker", "ScoringHooks::hard_modifier_value doc comment",
     "Hook comment says nullopt from hard_modifier_value means unresolved.",
     "p07:U07", "high", "update_stale_fact",
     "p07 U07 resolved: seven HardModifiers CDO defaults recovered from BCS_DifficultyModifiers ctor; remove unresolved default wording and document recovered defaults.", ""),
    ("SCOR-H-VICTORY", "scoring", SCORING_H, 409,
     "// U08 / H7: CalcVictoryCoinReward. nullopt means unresolved.",
     0, "unresolved_marker", "ScoringHooks::victory_coin_reward doc comment",
     "Hook documents victory_coin_reward nullopt as unresolved (U08/H7).",
     "p07:U08", "high", "update_stale_fact",
     "p07 H7/U08 resolved: CalcVictoryCoinReward native formula recovered; replace unresolved-nullopt default with recovered computation and keep hook only as explicit override if still needed.", ""),
    ("SCOR-H-BATTLEGRANT", "scoring", SCORING_H, 503,
     "bool grant_resolved = false; // U03: AddBattleXP native semantics not traced",
     0, "unresolved_marker", "BattleXpGrant::grant_resolved",
     "Battle XP grant result defaults to unresolved because AddBattleXP semantics were untraced.",
     "p07:U03", "high", "update_stale_fact",
     "p07 H3/U03 resolved: AddBattleXP/GetEffectiveTotalXP/GetRunAlcoholConsumed recovered; default grant_resolved to recovered behavior and drop untraced wording.", ""),
    ("SCOR-H-LPRESOLVED", "scoring", SCORING_H, 520,
     "bool resolved = false; // U05: LP column vs base lives not traced",
     0, "unresolved_marker", "LpResolution::resolved",
     "LP resolution result defaults unresolved because LP column vs base lives is untraced.",
     "p07:U05", "medium", "keep_explicit_blocker",
     "p07 H5/U05 partial: ApplyLevelRow copies LP to MaxLP/current and carry adds max-LP gain; StartNewGameWithDifficulty base LP remains B_LP_START. Keep explicit flag; probe base LP start.", "Decompile StartNewGameWithDifficulty and capture fresh-save LP."),
    ("SCOR-H-ADDCOINBP", "scoring", SCORING_H, 804,
     "bool runs_add_coin_battle_win = false; // unresolved BP_ChobiCommand_AddCoinBattleWin_C",
     0, "unresolved_marker", "Draw/Lose coin flags",
     "Win/draw coin flow flags mark BP_ChobiCommand_AddCoinBattleWin_C as unresolved.",
     "p07:U14", "medium", "keep_explicit_blocker",
     "p07 U14 partial: AddCoin/SetCoin helpers recovered; AddCoinBattleWin_C/HideCoinUI_C Blueprint graphs remain explicit partial blocker (B_BP_BYTECODE, B_BUST_BRANCH, B_RUNTIME_CAPTURE).", ""),
    ("UI-PLUS28-CPP2", "result_ui", UI_CPP, 460,
     "// only a placeholder and must not be rendered until the hook resolves it.",
     0, "placeholder", "bind_deck_bonus coin row comment",
     "Deck bonus binder treats extracted '+28' as placeholder not rendered until the hook resolves.",
     "p07:H8", "high", "replace_with_recovered",
     "p07 H8/U09 resolved: render recovered CalcDrinkDeckBonus result via MakeSignedNumberText ('+N') on HorizontalBox_59 + TextBlock_CoinBonus; open SE always, challenge SE only same==3; remove placeholder-only comment/path.", "Sync with agent-48 scoring_ui rewrite and agent-4 contract."),
    ("SESS-CONF-ENUM", "session", SESSION_H, 146,
     "Hypothesized = 2,",
     0, "hypothesis", "TransitionConfidence::Hypothesized",
     "Session transition confidence enum carries a Hypothesized value for b05 guesses.",
     "", "medium", "keep_explicit_blocker",
     "Confidence enum tracks b05 hypotheses; after p16 integration keep it only for genuinely unresolved transitions (T06, T08, T10, T19, T23-T25, T27, T29, G09, G13) and remove resolved hypothetical rows.", ""),
    ("SESS-CONF-01-CONT", "session", SESSION_H, 185,
     "// the SessionPolicies member for hypothesized branches, or the owner module",
     0, "clean_room_header", "header design note continuation",
     "Header design note routes hypothesized branches to SessionPolicies or the owner module.",
     "", "low", "update_stale_fact",
     "Reword once recovered transitions replace hypothesized rows; list only remaining policy-gated unknowns explicitly.", ""),
    ("SESS-ENDING-02", "session", SESSION_CPP, 77,
     "inherits ending family behavior (hypothesized, Q2)\"},",
     0, "hypothesis", "StateSpec Ending_02",
     "Ending_02 state spec says it inherits ending family behavior (hypothesized, Q2).",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit Q2 unknown until ending inheritance is verified in recovered runtime; do not present as confirmed.", ""),
    ("SESS-T23-COMMENT", "session", SESSION_CPP, 474,
     "// T23/T24/T25: LP==0 -> GameOver (constant 0 hypothesized); otherwise the",
     0, "hypothesis", "default_session_policies bust_player_decision comment",
     "Default BustPlayer policy says LP==0 -> GameOver with constant 0 hypothesized.",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit unknown behind policy.bust_player_decision; verify LP==0 comparison against recovered p07 U05/H5 and p06 U20 data.", ""),
    ("SESS-T13-HYP", "session", SESSION_CPP, 1243,
     "// PayFamRuleChangeCost / IsFamRuleGaugeFull predicate is hypothesized",
     0, "hypothesis", "SuggestChangeRulesState accept predicate",
     "T13 accept/reject predicate (PayFamRuleChangeCost / IsFamRuleGaugeFull) is hypothesized in b05.",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit policy hook and probe recovered p08 Fam rule cost/gauge functions (e.g. 0x144df1650 gauge, cost helpers in fam_runtime_recovered.json) to replace the hypothesis.", ""),
    ("SESS-GAUGE-CONT", "session", SESSION_CPP, 1266,
     "// (K[9] @234); gauge reset after a main-path suggestion is assumed.",
     0, "host_policy", "SuggestChangeRulesState gauge reset comment",
     "Gauge reset after main-path Fam rule suggestion is assumed.",
     "", "medium", "verify_against_recovered",
     "Verify Fam rule gauge reset against recovered p08 gauge rules (fam_runtime_recovered runtime_model.gauge) and script flow; keep assumption explicit until traced.", ""),
    ("SESS-T19-TRACE", "session", SESSION_CPP, 1469,
     "\"dynamic_class=SelectGlassBartender_C (hypothesized)\");",
     0, "hypothesis", "CoinFlip T19 trace",
     "CoinFlip trace marks SelectGlassBartender dynamic class hypothesized.",
     "", "medium", "keep_explicit_blocker",
     "Keep hypothetical trace marker until T19 coin-flip branch is verified; p07 coin flow (H10/U14) is partial.", ""),
    ("SESS-ENDING-TRACE", "session", SESSION_CPP, 1946,
     "\"hypothesized inherited ending family behavior (Q2)\");",
     0, "hypothesis", "EndingState trace",
     "Ending state records hypothesized inherited ending family behavior (Q2).",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit hypothetical trace until ending family behavior is verified in recovered runtime.", ""),
    ("SESS-SYN-CLASSIFY-CONT", "session", SESSION_CPP, 2245,
     "// identical synthetic test policy to tests/test_bar_rules.cpp (10/30 weak,",
     0, "host_policy", "scenario driver synthetic classify_drink continuation",
     "Scenario driver comment documents a synthetic test-only weak/strong drink classification policy shared with test_bar_rules.cpp.",
     "", "medium", "verify_against_recovered",
     "Ensure the synthetic classifier remains confined to unit-test/scenario harness and is never presented as game logic; replace when bar U01 classification is recovered (bar_rules owner / p15).", ""),
    ("SESS-POL-HDR", "session", SESSION_H, 464,
     "// Policies for hypothesized branches / unresolved hooks",
     0, "clean_room_header", "SessionPolicies section comment",
     "Section banner frames SessionPolicies as hooks for hypothesized branches and unresolved hooks.",
     "", "medium", "update_stale_fact",
     "After p16 integration, reword banner and per-policy comments to distinguish recovered overrides from genuinely unresolved b05 branches.", ""),
    ("SESS-POL-CHEER-H", "session", SESSION_H, 478,
     "// hypothesized; default launches Cheer once per SelectedGlassBoth entry.",
     0, "hypothesis", "SessionPolicies::should_launch_cheer comment",
     "Header comment says T10 Cheer activation condition is hypothesized.",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit policy hook and unknown wording; verify Cheer activation condition in original runtime before upgrading confidence.", ""),
    ("SESS-POL-T12-H", "session", SESSION_H, 493,
     "// predicate is not decoded in b05 (T12 condition); default always takes",
     0, "unresolved_marker", "SessionPolicies::suggest_rules_fast_path comment",
     "Header notes T12 fast-path predicate is not decoded in b05; default takes T13 main path.",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit policy hook; probe native T12/T13 predicate in SuggestChangeRules before hard-coding.", ""),
    ("SESS-POL-T13-H", "session", SESSION_H, 497,
     "// IsFamRuleGaugeFull predicate is unresolved). Default accepts.",
     0, "unresolved_marker", "SessionPolicies::accept_fam_rule_suggestion comment",
     "Header notes T13 accept predicate (Pay cost / IsFamRuleGaugeFull) is unresolved; default accepts.",
     "", "medium", "keep_explicit_blocker",
     "Keep explicit policy hook; probe recovered p08 gauge/cost functions and T13 script condition before hard-coding.", ""),
    ("SESS-POL-G10-H", "session", SESSION_H, 499,
     "// G10: GetRetryOpenLevelOptions() string (native body unresolved). Default \"\".",
     0, "unresolved_marker", "SessionPolicies::retry_open_level_options comment",
     "Header says G10 GetRetryOpenLevelOptions native body is unresolved and defaults to empty string.",
     "p07:U16", "medium", "update_stale_fact",
     "p07 U16 partial (fix06 agent-17): GetRetryOpenLevelOptions 0x144e65a70 recovered with only B_RETRY_OPTION_BYTES remaining (ShowGrowthScreenLeftOnly slot93 0x144d872c0 decoded); update header/policy comment.", "Verify option byte layout (B_RETRY_OPTION_BYTES) in p07 dossier."),
    ("FAM-RT-UNK-02", "fam", FAM_RT_H, 34,
     "//   * Blueprint bytecode is not decoded. Animation playback semantics",
     0, "unresolved_marker", "fam_runtime.h unknown entry: bytecode/playback semantics",
     "Header says Blueprint bytecode is not decoded and animation playback semantics are a reconstruction.",
     "p08:manifest_gaps", "medium", "update_stale_fact",
     "p08 reconciled b17 manifest gaps and recovered runtime_model script_flow/chooser/cutin conditions; blueprint_bodies remains a p08 open blocker, rewrite header gaps to the reconciled p08 statuses and cite the dossier.", ""),
    ("MODEL-DISABLED-2", "data_model", MODEL_H, 109,
     "// 3 disabled legacy placeholders)",
     0, "disabled_asset", "SkillItemDataAsset section comment",
     "Data model comment counts 21 skill item records: 10 active, 8 buff/debuff, 3 disabled legacy placeholders.",
     "p08:legacy_placeholders", "info", "verify_against_recovered",
     "Disabled-placeholder handling is confirmed for legacy assets; cross-check the 21-record count and disabled V1 IDs against recovered data/model dump and keep the enabled-byte gate explicit.", ""),
    ("MODEL-DISABLED-3", "data_model", MODEL_H, 386,
     "// Returns only enabled (V2) skills; disabled legacy placeholders 0006-0008",
     0, "disabled_asset", "find_enabled_skill_by_id comment",
     "Comment says disabled legacy placeholders 0006-0008 reuse IDs 6-8 and must not shadow DA_SkillItemV2_0006..0008.",
     "", "info", "verify_against_recovered",
     "Guard about legacy V1 skill placeholders (IDs 6-8) vs enabled V2 skills is distinct from FamSkillItem placeholders; verify IDs against recovered data model/extraction and keep the guard explicit.", ""),
    # ------------------------------------------- fallback/reconstruction sweep
    ("SRCH-HDR-RECON", "search", SEARCH_H, 14,
     "//   * reconstructed event-script flows (search entry, stool, fam talk, bar",
     0, "clean_room_header", "search_collection.h header flow list",
     "Header lists reconstructed event-script flows (search entry, stool, fam talk, bar talk).",
     "p06:U12", "medium", "update_stale_fact",
     "p06 U12 recovered_with_caveats: search Blueprint K2 flow recovered from native/script evidence; reword header from 'reconstructed' to recovered dossier status and cite the U07 recovered semantics with its runtime TArray-population caveat (no longer a blocker).", ""),
    ("SRCH-EV-DISPATCH", "search", SEARCH_CPP, 380,
     "Dispatches spot script to reconstructed flow; no-DA reward actors fall to BlueprintOnly.\"},",
     0, "stale_fact", "evidence_table kRuleInteractDispatch",
     "Evidence row says spot scripts dispatch to a reconstructed flow and no-DA reward actors fall to BlueprintOnly.",
     "p06:U12", "medium", "update_stale_fact",
     "Update evidence row to recovered search Blueprint/native interact dispatch (p06 U12/U18); keep only genuine caveats (e.g. reward vtable slots C05).", ""),
    ("SRCH-EV-BARTALK", "search", SEARCH_CPP, 408,
     "Cases keyed on ChallengeMode/FamTableLevel/TipAcquired/GameLevel/EverAcquiredKey; case 12 empty fallback.\"},",
     0, "stale_fact", "evidence_table kRuleBarTalk",
     "Evidence row describes the 12-case bar talk switch and calls case 12 an empty fallback.",
     "p06:U21", "medium", "update_stale_fact",
     "p06 U21 recovered_with_caveats: BarDrinkTalk 12-case switch and dialogue lines/localization coverage recovered; update evidence wording to recovered case mapping and cite remaining localization-language caveats.", ""),
    ("SRCH-BARTALK-12", "search", SEARCH_CPP, 2069,
     "BarTalkCase{12, \"unconditional fallback (empty)\", \"\", 0, false},",
     0, "fallback_behavior", "BarTalkCase switch case 12",
     "Bar drink talk switch models case 12 as an unconditional empty fallback.",
     "p06:U21", "medium", "update_stale_fact",
     "Replace case 12 placeholder label with the recovered case predicate/dialogue keys from p06 U21 vectors/dossier; keep empty text only if recovered evidence says so.", ""),
    ("SESS-HDR-RECON-1", "session", SESSION_H, 3,
     "// Implements the b05-reconstructed main-game state machine (analysis/gameplay/",
     0, "clean_room_header", "main_game_session.h b05 reconstruction header",
     "Header says the module implements the b05-reconstructed main-game state machine.",
     "", "medium", "update_stale_fact",
     "Reword header to recovered main-game session controller; cite recovered p06/p07/p08 evidence and list remaining b05 transitions explicitly (T06/T08/T10/T19/T23-25/T27/T29/G09/G13/Turn.End).", ""),
    ("SESS-HDR-RECON-2", "session", SESSION_H, 48,
     "// Gameplay tags broadcast by the reconstructed abilities (b05 evidence).",
     0, "clean_room_header", "main_game_session.h gameplay tag comment",
     "Comment calls ability gameplay-tag broadcasts reconstructed.",
     "", "low", "verify_against_recovered",
     "Verify gameplay-tag broadcast names against recovered ability/state assets and update comment wording once confirmed.", ""),
    ("FAM-RT-RECON-01", "fam", FAM_RT_H, 24,
     "//   5. Trick cut-in flow reconstruction from CS_Battle_FamRule_CutIn:",
     0, "clean_room_header", "fam_runtime.h cut-in flow header",
     "Header describes trick cut-in flow as a reconstruction from CS_Battle_FamRule_CutIn.",
     "p08:cutin_conditions", "medium", "update_stale_fact",
     "p08 recovered cutin_conditions (FamTrickCutIn 0x144d91840, default Op=Equal Value=None, combiner categories, script flow); reword header and implement recovered branch selection.", ""),
    ("FAM-RT-RECON-02", "fam", FAM_RT_H, 35,
     "//     (replay/interrupt/loop priority) are a deterministic reconstruction.",
     0, "hypothesis", "fam_runtime.h playback reconstruction note",
     "Header says animation replay/interrupt/loop priority is a deterministic reconstruction because bytecode is not decoded.",
     "p08:manifest_gaps", "medium", "update_stale_fact",
     "p08 reconciled b17 gaps and recovered runtime_model; playbook/flipbook priority remains blocked under blueprint_bodies/engine_media_flipbook. Reword as explicit p08 blockers rather than a reconstruction.", ""),
    ("FAM-RT-RECON-03", "fam", FAM_RT_H, 671,
     "// Sequence player (timelines, trick cut-in reconstruction)",
     0, "clean_room_header", "fam_runtime.h sequence player comment",
     "Sequence player comment still calls trick cut-in flow a reconstruction.",
     "p08:cutin_conditions", "medium", "update_stale_fact",
     "Update comment and sequence-player cut-in branch to recovered p08 cutin_conditions/script_flow; caller no longer chooses movie branch.", ""),
    ("FAM-RENDER-RECON", "fam", FAM_RENDER_H, 13,
     "// Coordinate mapping (reconstruction documented in reports/tasks/r19.md):",
     0, "clean_room_header", "fam_render_bridge.h coordinate mapping comment",
     "Render bridge documents coordinate mapping as an r19 reconstruction.",
     "p08:open_blocker:fullscreen_movie_layer", "low", "verify_against_recovered",
     "Verify render bridge coordinate mapping against recovered widget/layout geometry and mark fullscreen_movie_layer as an explicit p08 blocker; do not present reconstruction as confirmed.", ""),
    ("FAM-CAT-CHOOSER-FALLBACK", "fam", FAM_ASSET_CAT_CPP, 977,
     "return fail(\"chooser: fallback animation '\" +",
     0, "fallback_behavior", "FamAssetCatalog chooser fallback validation",
     "Catalog validation requires the chooser fallback animation DA_FamAnim_Idle_A_00 to exist.",
     "p08:open_blocker:chooser_execution", "low", "keep_explicit_blocker",
     "Verified manifest integrity check; keep fallback telemetry explicit while chooser execution remains a p08 open blocker.", ""),
    ("FAM-MANIFEST-CHOOSER", "fam", FAM_MANIFEST, 810,
     "add_issue(manifest, \"chooser fallback \" + manifest.chooser.fallback_animation +",
     0, "fallback_behavior", "fam_manifest.cpp chooser fallback issue",
     "Manifest validation reports when chooser fallback animation is missing from animations.",
     "p08:open_blocker:chooser_execution", "low", "keep_explicit_blocker",
     "Keep manifest issue check explicit; chooser execution remains a p08 open blocker (CT_MovieSource_Fam_V3 runtime trace).", ""),
    ("SESS-GAUGE-ASSUME-TRACE", "session", SESSION_CPP, 1271,
     "after_pay_or_reject (host assumption; K[9] only proven on T12)\");",
     0, "host_policy", "SuggestChangeRulesState gauge reset trace",
     "Trace records a host assumption that gauge reset happens after pay-or-reject (K[9] only proven on T12).",
     "", "medium", "verify_against_recovered",
     "Verify gauge reset timing after pay/reject against recovered p08 gauge rules (fam_runtime_recovered runtime_model.gauge) and CS_Battle_FamRule_Suggest script; keep assumption explicit until traced.", ""),
]

# Dynamic table regexes: one finding per recovered item, anchored on the source
# table entry. Module/table provenance is included in the finding.
UNRESOLVED_TABLE_RE = re.compile(r'^\s*\{"(U\d\d)", "([^"]*)"', re.MULTILINE)
HYPOTHESIS_RE = re.compile(r'h\.id = "(H\d+)";\s*\n\s*h\.topic = "([^"]*)";', re.MULTILINE)

GENERIC_PATTERNS = [
    ("clean_room", r"\bclean[- ]?room\b"),
    ("placeholder", r"\bplaceholder(?:s|d)?\b"),
    ("hypothesis", r"\bhypothesi[sz](?:is|ed|es|e)?\b"),
    ("guess", r"\bguess(?:es|ed|ing)?\b"),
    ("unresolved", r"\bunresolved\b"),
    ("not_recovered", r"\bnot (?:decoded|decompiled|disassembled|traced|probed|recovered)\b"),
    ("unknown_semantics", r"\b(?:formula|semantics?|algorithm|mapping|value)\b[^.;\n]{0,40}\bunknown\b|\bunknown\b[^.;\n]{0,30}\b(?:formula|semantics?|algorithm|body)\b"),
    ("host_policy", r"\bhost[- ](?:test )?policy\b|\bhost[- ]only\b"),
    ("reference_only", r"\breference[- ]only\b|\breference policy\b|\breference uses\b"),
    ("synthetic", r"\bsynthetic\b"),
    ("todo", r"\bTODO\b|\bFIXME\b"),
    ("provisional", r"\bprovisional\b|\binferred\b|\bassumed\b"),
    ("unconfirmed", r"\bunconfirmed\b|\bspeculative\b|\bapproximate\b"),
    ("fallback", r"\bfallback\b"),
    ("assumption", r"\bassum(?:e|es|ed|ing|ption|ptions)\b"),
    ("heuristic", r"\bheuristics?\b"),
    ("stub", r"\bstubs?(?:bed)?\b"),
    ("hardcoded", r"\bhard[- ]?cod(?:e|ed|ing)\b"),
    ("not_implemented", r"\bnot (?:implemented|verified|traced|covered|probed)\b|\bunverified\b|\bunimplemented\b"),
    ("reconstruction", r"\breconstruct(?:ed|ion)?\b"),
]
GENERIC_ALLOWLIST = [
    ("enum_unknown", r"\bcase (?:[A-Za-z_]+::)?Unknown\b|enum class .*Unknown\s*=|Unknown = 0|UnknownSpot|UnknownSoul|UnknownLevel"),
    ("error_string", r'"(?:unknown|unsupported)[^"]*"|return reject\("[^"]*"\)'),
    ("json_default_helper", r"^\s*(?:const std::string&|bool|double|std::uint32_t|std::uint64_t) fallback\b|^\s*return fallback;|\b(?:opt_bool|opt_number|opt_string|opt_u32|opt_u64)\(const JsonValue& object, const char\* key\b|\bconst char\* key, bool fallback\b|\bconst char\* key, double fallback\b"),
    ("test_only_note", r"tests? (?:use|are|fixtures?)"),
    ("section_header_comment", r"//\s+(?:Evidence|Confidence,\s+evidence)"),
    ("telemetry_unresolved_identifier", r"\bstd::string unresolved\(|\bif \(unresolved\.empty\(\)\)|\"ok=false unresolved=\"|\" unresolved=\"\s*\+"),
    ("confidence_stringifier", r"TransitionConfidence::Hypothesized:|\breturn \"hypothesized\";"),
    ("fallback_telemetry", r"fallback=\" <<"),
    ("no_invented_fallback", r"never invents a fallback"),
    # Host-only test RNG retained for legacy callers; native search RNG is the
    # recovered CRT LCG (p06 U02) and these comments state the replacement.
    ("splitmix64_host_test_stream", r"SplitMix64.*host-only|host-only.*SplitMix64|SplitMix64.*host[- ]test|host[- ]only.*SplitMix64"),
    # Explicit p06/p08/result-UI caveat notes added by recovered slices:
    # signed idiv truncation, recent-list save fallback, B02 placement host
    # policy until native enum mapping is wired, and host-policy session bridge.
    ("search_runtime_signed_idiv_note", r"truncation toward zero matches the signed idiv input assumption"),
    ("search_runtime_recent_fallback_note", r"recent-list fallback"),
    ("search_runtime_b02_host_policy_note", r"placement mapping remains host policy"),
    ("scoring_ui_cdo_placeholder_comment", r'"\+28"\s+placeholder'),
    ("scoring_ui_u13_duration_comment", r"U13 fallback|B_BOARD_DURATION|recovered U13 fallback|recovered 1\.0 fallback|recovered L1588 fallback 1\.0|L1588 fallback 1\.0\.|L1588 fallback 1\.0, else|fallback\. end_time/duration are narrowed to float32"),
    ("session_host_policy_bridge", r"continue/blocked flags are host policy|weighted pick\. This bridge is isolated here and documented as a host policy"),
    # p87 recovered session code comments (transparently classified by the p95 merge):
    ("p87_reroll_baseline_host_policy_note", r"Host policy: like a Blueprint HUD query with count=0, seed the native"),
    ("p87_accept_suggestion_unresolved_note", r"unresolved beyond the recovered Kismet call sites\)\. Default accepts\."),
    ("p87_reroll_cost_cdo_placeholder_note", r"replaces the CDO RerollCost placeholder; CDO RerollCost=10 matches L1R1"),
    # U07 recovery caveat note added by agent-52: runtime population of the
    # LookSettings sensitivity TArrays is genuinely unrecovered and explicitly
    # not assumed; the recovered CDO fallback is 1.0f.
    ("search_u07_tarray_caveat_note", r"not recovered and is not assumed here"),
    # fix06 search ledger/recovery notes merged by agent-28 (agent-49 U01-U21
    # reclassification): comments and evidence strings that describe the
    # cleanroom audit regex, residual C10 blocker, or native "unresolved weak
    # object" predicate rather than clean-room behavior.
    ("search_cleanroom_ledger_comment", r"cleanroom audit regex for \{\"Uxx\", \.\.\.\} does not treat this|ledger as a second unresolved table\."),
    ("search_u19_c10_residual_note", r"C10: ignore flag bits \+0x170 & 4 projection and full collision-channel fallback"),
    ("search_u16_resolved_placeholder_note", r"ResolvedMechanic\{\"U16\", \"Base FText placeholders resolved\""),
    ("search_u19_unresolved_weak_object_note", r"skips null object, qword\[obj\+0x80\]==0 and unresolved weak object|lazily refreshes TSet this\+0x370 via 0x144e29da0"),
    ("search_u05_unresolved_weak_object_comment", r"and unresolved weak object; match dword\[obj\+0x34\] to item_id"),
    ("search_soul_unresolved_object_comment", r"a missing catalog soul models an unresolved object"),
    ("search_u19_weak_object_header_comment", r"null object, qword\[obj\+0x80\]==0 or unresolved weak object at obj\+0x78"),
    # fix06 host-only session scenario comments merged by agent-28 (synthetic
    # session note + deterministic full-round headless fixture notes).
    ("session_fix06_synthetic_note", r"running a synthetic session\."),
    ("session_fix06_host_only_scenario_note", r"Deterministic full-round headless scenario \((?:host-only test/parity fixture|trace tool \+ tests, host only)"),
]

MIGRATION_GAPS = [
    {
        "id": "GAP-FAM-RPMODEL",
        "module": "fam",
        "status": "open",
        "summary": "Recovered p08 Fam rule runtime is not implemented in C++ src/gameplay/fam_*; rules exist only in tools/gameplay/fam_runtime_model.py and analysis/gameplay/fam_runtime_recovered.json.",
        "recovered_rule": "p08:runtime_model.script_flow",
        "required_rules": [
            "runtime_model.eligibility", "runtime_model.weight_scaling",
            "runtime_model.weighted_picker", "runtime_model.selector",
            "runtime_model.cutin_category_combiner", "runtime_model.activation",
            "runtime_model.gauge", "runtime_model.blessing", "runtime_model.femme",
            "runtime_model.lock_random_trick_type", "runtime_model.costs",
            "runtime_model.alcohol_max", "runtime_model.cutin_conditions",
            "runtime_model.script_flow",
        ],
        "action": "Port recovered native rules (0x144dcda50 eligibility, 0x144ded240 weight scaling, 0x144df3e30 weighted picker, 0x144df6c00 selector, 0x144dce340 combiner, 0x144deb9c0 activation, 0x144df1650 gauge, blessing/femme/cost functions) into src/gameplay/fam_*; keep b17 manifest/playback layer only as media/flipbook transport.",
        "handoff": "agent-15 (Fam runtime owner) + agent-60 integration",
    },
    {
        "id": "GAP-SEARCH-RULES",
        "module": "search",
        "status": "open",
        "summary": "Baseline search_collection.cpp/search_runtime.cpp remain the wave-4 clean-room implementation: SplitMix64 host RNG, reference challenge-advance policy (5/10, 400/800), @text:Base glass label token, data_move_speed_known=false, unresolved U01-U21 table.",
        "recovered_rule": "p06:U02",
        "required_rules": ["p06:U01..U21 (U07 recovered_with_caveats: runtime LookSettings TArray population unknown; CDO 1.0f fallback)"],
        "action": "Port p06 recovered logic into search_collection/search_runtime: U02 CRT LCG/pass1/pass2, U09 alcohol->search count, U10 skip table/gates, U13 MoveSpeed 280/camera rate 1.5, U14 unreachable EVENT_060_00/no NoGradient fallback, U16 literal glass label '1', U17 default Op=Equal Value=1, U20 key return/strip, U01 resume/save fields (agent-58), U05 rabbit/memo, U07 IMC_Search modifier chains + ModifyRawValue math (keep runtime sensitivity-TArray population caveat explicit; CDO 1.0f fallback).",
        "handoff": "agent-1 (search runtime owner) + agent-60 integration",
    },
    {
        "id": "GAP-SCORING-RULES",
        "module": "scoring",
        "status": "open",
        "summary": "Baseline scoring.cpp still carries clean-room defaults (use_money=true, cumulative_hypothesis_=true, reference_level_param_display_key, H1-H10/U01-U20 hypotheses). Recovered scoring_recovered.{h,cpp} exists on agent-36 helper branch c09d52a (408/408 vector matches) but is not merged into baseline.",
        "recovered_rule": "p07:H1",
        "required_rules": ["p07:H1-H4,H7,H8 resolved", "p07:U01-U09,U13,U15,U18 resolved", "p07 partial items H5,H6,H9,H10,U05,U10,U11,U12,U14,U16,U17,U19,U20"],
        "action": "Owner agent-60 to merge agent-36 branch c09d52a recovered scoring API; replace clean-room scoring functions and defaults with scoring_recovered; update main_game_session/scoring_ui expectations (use_money=false, retry_text_resolved=true).",
        "handoff": "agent-36 + agent-60 integration",
    },
    {
        "id": "GAP-RESULT-UI",
        "module": "result_ui",
        "status": "open",
        "summary": "scoring_ui still clears '+28' placeholder and leaves coin bonus row Collapsed, uses fallback_en text resolution, and treats choice UseMoney/cost as unresolved. Recovered result UI contract from p07 + agent-4 covers Overkill widget, CalcDrinkDeckBonus (+N formatting), Board CountUpPlayRate, choice UseMoney=false/retry resolver, WB_Coin step/labels, WB_GameOver/WB_Coin widget sets.",
        "recovered_rule": "p07:H8",
        "required_rules": ["p07:H8/U09 deck bonus", "p07:H9/U10 overkill widget", "p07:U16 use_money/retry", "p07:U13 board playrate", "p07:U18 signed number format"],
        "action": "Agent-48 to update src/scoring_ui/* to real composition per agent-4 contract; remove fallback_en as text source and +28 placeholder handling; bind recovered Overkill/Deck/Coin/Board/Choice widgets.",
        "handoff": "agent-48 + agent-4 + agent-36",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def canonical_json(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, ensure_ascii=True) + "\n"


def load_recovered(root: Path) -> dict:
    search = read_json(root / RECOVERED_SEARCH)
    scoring = read_json(root / RECOVERED_SCORING)
    fam = read_json(root / RECOVERED_FAM)
    gaps_by_index = {g["index"]: g for g in fam["manifest_gaps"]}
    blockers = {b["id"]: b for b in fam["open_blockers"]}
    return {
        "search": search,
        "scoring": scoring,
        "fam": fam,
        "search_rules": search["rules"],
        "scoring_items": scoring["items"],
        "fam_gaps": gaps_by_index,
        "fam_blockers": blockers,
    }


def resolve_recovered(rule: str, recovered: dict) -> tuple[str, str, str]:
    """Return (rule, status, title) for a namespaced recovered rule key."""
    if not rule:
        return ("", "unmapped", "")
    prefix, _, key = rule.partition(":")
    if prefix == "p06":
        rec = recovered["search_rules"].get(key)
        if rec is None:
            raise ValueError(f"unknown p06 recovered rule {key!r}")
        return (rule, rec.get("status", ""), rec.get("title", ""))
    if prefix == "p07":
        rec = recovered["scoring_items"].get(key)
        if rec is None:
            raise ValueError(f"unknown p07 recovered item {key!r}")
        return (rule, rec.get("status", ""), rec.get("title", ""))
    if prefix == "p08":
        fam = recovered["fam"]
        if key == "rule_0010":
            return (rule, fam["rule_0010"].get("status", ""), fam["rule_0010"].get("asset", "DA_FamSkillItem_0010"))
        if key == "legacy_placeholders":
            return (rule, "resolved_disabled_placeholder", "legacy disabled Fam skill placeholders")
        if key == "manifest_gaps":
            return (rule, "20 gaps surveyed (7 resolved, 5 partial, 8 blocked)", "b17 manifest gaps resolved/blocked by p08")
        if key == "cutin_conditions":
            if key not in fam["runtime_model"]:
                raise ValueError("missing p08 cutin_conditions")
            return (rule, "resolved", "p08 cutin conditions and script flow")
        if key.startswith("runtime_model."):
            section = key.split(".", 1)[1]
            if section not in fam["runtime_model"]:
                raise ValueError(f"unknown p08 runtime_model section {section!r}")
            return (rule, "resolved", f"p08 runtime rule {section}")
        if key.startswith("manifest_gap_"):
            idx = int(key.rsplit("_", 1)[1])
            gap = recovered["fam_gaps"].get(idx)
            if gap is None:
                raise ValueError(f"unknown p08 manifest gap {idx}")
            return (rule, gap.get("status", ""), f"p08 manifest gap {idx}: {gap.get('manifest_text', '')[:90]}")
        if key.startswith("open_blocker:"):
            blocker_id = key.split(":", 1)[1]
            blocker = recovered["fam_blockers"].get(blocker_id)
            if blocker is None:
                raise ValueError(f"unknown p08 open blocker {blocker_id!r}")
            return (rule, "blocker", blocker.get("detail", "")[:120])
        raise ValueError(f"unknown p08 key {key!r}")
    raise ValueError(f"unknown recovered rule namespace {prefix!r}")


def make_finding(cid, module, file, line_hint, anchor, occurrence, category, symbol,
                 summary, rule, severity, action, resolution, next_probe, recovered,
                 origin="curated", source_line=None, line_text=None, line_found=False):
    rule_out, status, title = resolve_recovered(rule, recovered)
    return {
        "id": cid,
        "origin": origin,
        "module": module,
        "file": file,
        "line_hint": line_hint,
        "line": source_line if line_found else None,
        "line_moved": bool(line_found and source_line != line_hint),
        "anchor_found": bool(line_found),
        "anchor": anchor,
        "occurrence": occurrence,
        "line_text": line_text,
        "category": category,
        "symbol": symbol,
        "summary": summary,
        "recovered_rule": rule_out,
        "recovered_status": status,
        "recovered_title": title,
        "severity": severity,
        "action": action,
        "resolution": resolution,
        "next_probe": next_probe,
    }


def find_anchor(lines: list[str], anchor: str, occurrence: int) -> tuple[int | None, str | None]:
    matches = []
    for idx, raw in enumerate(lines, 1):
        if anchor in raw:
            matches.append((idx, raw.strip()))
    if occurrence < 0 or occurrence >= len(matches):
        return (None, None)
    return matches[occurrence]


def validate_catalog(recovered: dict) -> list[str]:
    errors = []
    seen = set()
    target_files = {f for _, f in TARGETS}
    for entry in CATALOG:
        (cid, module, file, line_hint, anchor, occurrence, category, symbol, summary,
         rule, severity, action, resolution, next_probe) = entry
        if cid in seen:
            errors.append(f"duplicate catalog id {cid}")
        seen.add(cid)
        if file not in target_files:
            errors.append(f"{cid}: file {file} not in TARGETS")
        if category not in CATEGORIES:
            errors.append(f"{cid}: unknown category {category}")
        if severity not in SEVERITIES:
            errors.append(f"{cid}: unknown severity {severity}")
        if action not in ACTIONS:
            errors.append(f"{cid}: unknown action {action}")
        try:
            resolve_recovered(rule, recovered)
        except ValueError as exc:
            errors.append(f"{cid}: {exc}")
    return errors


CATEGORIES = {
    "clean_room_header", "placeholder", "hypothesis", "unresolved_marker",
    "host_policy", "reference_policy", "hook_boundary", "stale_fact",
    "fallback_behavior", "manifest_gap", "disabled_asset", "unresolved_table",
}
SEVERITIES = {"critical", "high", "medium", "low", "info"}
ACTIONS = {
    "replace_with_recovered", "remove_clean_room", "update_stale_fact",
    "keep_explicit_blocker", "verify_against_recovered",
}


def scan(root: Path) -> dict:
    recovered = load_recovered(root)
    catalog_errors = validate_catalog(recovered)
    if catalog_errors:
        raise ValueError("catalog validation failed: " + "; ".join(catalog_errors))

    target_meta = []
    file_lines: dict[str, list[str]] = {}
    file_digests: dict[str, str] = {}
    for module, rel in TARGETS:
        p = root / rel
        data = p.read_bytes()
        digest = sha256_bytes(data)
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()
        file_lines[rel] = lines
        file_digests[rel] = digest
        target_meta.append({
            "module": module,
            "path": rel,
            "sha256": digest,
            "bytes": len(data),
            "lines": len(lines),
        })
    module_by_file = {rel: module for module, rel in TARGETS}

    findings = []
    catalog_lines_by_file: dict[str, set[int]] = {rel: set() for _, rel in TARGETS}
    for entry in CATALOG:
        (cid, module, file, line_hint, anchor, occurrence, category, symbol, summary,
         rule, severity, action, resolution, next_probe) = entry
        lines = file_lines[file]
        line_no, line_text = find_anchor(lines, anchor, occurrence)
        found = line_no is not None
        if found:
            catalog_lines_by_file[file].add(line_no)
        findings.append(make_finding(
            cid, module, file, line_hint, anchor, occurrence, category, symbol,
            summary, rule, severity, action, resolution, next_probe, recovered,
            origin="curated", source_line=line_no, line_text=line_text, line_found=found,
        ))

    # Dynamic: unresolved_mechanics tables in search_collection.cpp and scoring.cpp.
    for rel, prefix, origin in [
        (SEARCH_CPP, "SRCH", "unresolved_table"),
        (SCORING_CPP, "SCOR", "unresolved_table"),
    ]:
        text = "\n".join(file_lines[rel])
        line_starts = []
        offset = 0
        for ln in file_lines[rel]:
            line_starts.append(offset)
            offset += len(ln) + 1
        for m in UNRESOLVED_TABLE_RE.finditer(text):
            uid, title = m.group(1), m.group(2)
            # Only the unresolved_mechanics() table (U ids are unique per file).
            pos = m.start()
            # binary search line number
            lo, hi = 0, len(line_starts) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if line_starts[mid] <= pos:
                    lo = mid
                else:
                    hi = mid - 1
            line_no = lo + 1
            line_text = file_lines[rel][lo].strip()
            anchor = f'{{"{uid}", "{title}"'
            cid = f"{prefix}-UNRES-{uid}"
            rule = f"p06:{uid}" if rel == SEARCH_CPP else f"p07:{uid}"
            rule_out, status, rec_title = resolve_recovered(rule, recovered)
            if status.startswith("blocker"):
                severity = "medium"
                action = "keep_explicit_blocker"
                resolution = (
                    f"p06 {uid} remains an explicit blocker ({rec_title}); keep only verified blocker facts and next probe, remove any fallback/stub."
                )
            elif status in ("recovered", "resolved"):
                severity = "high"
                action = "replace_with_recovered"
                resolution = (
                    f"{rule.split(':', 1)[0]} {uid} is {status}: remove entry from clean-room unresolved table and implement recovered behavior ({rec_title})."
                )
            else:
                severity = "medium"
                action = "update_stale_fact"
                resolution = (
                    f"{rule.split(':', 1)[0]} {uid} is {status}: update unresolved text to recovered semantics and keep only the documented caveat ({rec_title})."
                )
            finding = make_finding(
                cid, module_by_file[rel], rel, line_no, anchor, 0, "unresolved_table",
                f"unresolved_mechanics {uid}", f"{uid}: {title}", rule, severity, action,
                resolution, "See recovered dossier blocker catalog and next_probe.", recovered,
                origin=origin, source_line=line_no, line_text=line_text, line_found=True,
            )
            findings.append(finding)
            # The unresolved_mechanics entries are multi-line initializers; claim
            # the whole entry so continuation lines are attributed to the entry
            # finding instead of showing up as generic-sweep leftovers.
            end = lo
            while end < len(file_lines[rel]) - 1:
                if file_lines[rel][end].rstrip().endswith("}},"):
                    break
                end += 1
            for claimed_idx in range(lo, end + 1):
                catalog_lines_by_file[rel].add(claimed_idx + 1)

    # Dynamic: generated scoring hypotheses H1-H10.
    rel = SCORING_INC
    text = "\n".join(file_lines[rel])
    line_starts = []
    offset = 0
    for ln in file_lines[rel]:
        line_starts.append(offset)
        offset += len(ln) + 1
    for m in HYPOTHESIS_RE.finditer(text):
        hid, topic = m.group(1), m.group(2)
        topic_pos = m.start() + m.group(0).find("h.topic")
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= topic_pos:
                lo = mid
            else:
                hi = mid - 1
        line_no = lo + 1
        line_text = file_lines[rel][lo].strip()
        anchor = f'h.id = "{hid}";'
        rule = f"p07:{hid}"
        _rule, status, rec_title = resolve_recovered(rule, recovered)
        if status == "resolved":
            severity, action = "high", "replace_with_recovered"
            resolution = f"p07 {hid} is resolved ({rec_title}): remove clean-room hypothesis and implement recovered behavior."
        else:
            severity, action = "medium", "keep_explicit_blocker"
            resolution = f"p07 {hid} is {status} ({rec_title}): replace hypothesis narrative with recovered partial facts and keep only the explicit blocker."
        finding = make_finding(
            f"SCOR-HYPO-{hid}", "scoring", rel, line_no, anchor, 0, "hypothesis",
            f"generated hypothesis {hid}", f"{hid}: {topic}", rule, severity, action,
            resolution, "See p07 scoring_recovered.json item details/vectors.", recovered,
            origin="hypothesis_table", source_line=line_no, line_text=line_text, line_found=True,
        )
        findings.append(finding)
        # Claim the whole HypothesisRef initializer block for this H item.
        end = lo
        while end < len(file_lines[rel]) - 1:
            if "out.push_back(h);" in file_lines[rel][end]:
                break
            end += 1
        for claimed_idx in range(lo, end + 1):
            catalog_lines_by_file[rel].add(claimed_idx + 1)

    # Deterministic order: module order, file, source line (or hint), id.
    mod_rank = {m: i for i, m in enumerate(MODULE_ORDER)}
    findings.sort(key=lambda f: (
        mod_rank.get(f["module"], 99), f["file"],
        f["line"] if f["line"] is not None else f["line_hint"], f["id"],
    ))

    # Generic sweep for markers not claimed by the catalog/tables.
    compiled_patterns = [(name, re.compile(pat, re.IGNORECASE)) for name, pat in GENERIC_PATTERNS]
    compiled_allow = [(name, re.compile(pat)) for name, pat in GENERIC_ALLOWLIST]
    claimed = 0
    allowlisted = 0
    allowlisted_by_rule: dict[str, int] = {}
    total_hits = 0
    unclassified_map: dict[tuple[str, int], dict] = {}
    for module, rel in TARGETS:
        for idx, raw in enumerate(file_lines[rel], 1):
            matched = []
            for name, rx in compiled_patterns:
                if rx.search(raw):
                    matched.append(name)
            if not matched:
                continue
            total_hits += 1
            if idx in catalog_lines_by_file[rel]:
                claimed += 1
                continue
            allow_name = None
            for aname, arx in compiled_allow:
                if arx.search(raw):
                    allow_name = aname
                    break
            if allow_name:
                allowlisted += 1
                allowlisted_by_rule[allow_name] = allowlisted_by_rule.get(allow_name, 0) + 1
                continue
            key = (rel, idx)
            if key not in unclassified_map:
                unclassified_map[key] = {
                    "file": rel,
                    "module": module,
                    "line": idx,
                    "patterns": matched,
                    "text": raw.strip()[:240],
                }
            else:
                for name in matched:
                    if name not in unclassified_map[key]["patterns"]:
                        unclassified_map[key]["patterns"].append(name)
    unclassified = sorted(unclassified_map.values(), key=lambda x: (mod_rank.get(x["module"], 99), x["file"], x["line"]))

    # Summary aggregation.
    def count_by(field):
        out = {}
        for f in findings:
            key = f[field] or "(empty)"
            out[key] = out.get(key, 0) + 1
        return dict(sorted(out.items()))

    summary = {
        "findings": len(findings),
        "curated": sum(1 for f in findings if f["origin"] == "curated"),
        "unresolved_table_entries": sum(1 for f in findings if f["origin"] == "unresolved_table"),
        "hypothesis_entries": sum(1 for f in findings if f["origin"] == "hypothesis_table"),
        "anchor_missing": sum(1 for f in findings if not f["anchor_found"]),
        "mapped_to_recovered": sum(1 for f in findings if f["recovered_rule"]),
        "by_module": count_by("module"),
        "by_category": count_by("category"),
        "by_severity": count_by("severity"),
        "by_action": count_by("action"),
        "by_recovered_status": count_by("recovered_status"),
        "by_recovered_rule_family": dict(sorted({
            "p06_search": sum(1 for f in findings if f["recovered_rule"].startswith("p06:")),
            "p07_scoring": sum(1 for f in findings if f["recovered_rule"].startswith("p07:")),
            "p08_fam": sum(1 for f in findings if f["recovered_rule"].startswith("p08:")),
            "unmapped_session_or_ui": sum(1 for f in findings if not f["recovered_rule"]),
        }.items())),
    }

    sources = []
    for rel, kind in [
        (RECOVERED_SEARCH, "search_rules_recovered"),
        (RECOVERED_SCORING, "scoring_recovered"),
        (RECOVERED_FAM, "fam_runtime_recovered"),
    ]:
        sources.append({
            "path": rel,
            "kind": kind,
            "sha256": sha256_bytes((root / rel).read_bytes()),
            "bytes": (root / rel).stat().st_size,
        })

    return {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "description": "Inventory of clean-room/placeholder/guess markers in search, scoring, result UI, session and Fam runtime modules, mapped to recovered p06/p07/p08 dossiers.",
        "baseline": {
            "commit": BASELINE_COMMIT,
            "date_utc": BASELINE_DATE,
            "branch": "agent-57/help-p16 (owner base origin/agent-60/p16)",
            "inventory_path": INVENTORY_REL,
        },
        "scope": {
            "modules": MODULE_ORDER,
            "target_files": len(TARGETS),
            "excluded": "bar_rules.*, UI runtime/extracted layouts, EventScript VM and PS4 app are outside slice 8; other helpers own those files.",
        },
        "recovered_sources": sources,
        "targets": target_meta,
        "summary": summary,
        "findings": findings,
        "generic_sweep": {
            "patterns": [{"name": n, "regex": p} for n, p in GENERIC_PATTERNS],
            "allowlist": [{"name": n, "regex": p} for n, p in GENERIC_ALLOWLIST],
            "total_marker_lines": total_hits,
            "claimed_by_catalog_or_tables": claimed,
            "allowlisted": allowlisted,
            "allowlisted_by_rule": dict(sorted(allowlisted_by_rule.items())),
            "unclassified_count": len(unclassified),
            "unclassified": unclassified,
        },
        "migration_gaps": MIGRATION_GAPS,
    }


def print_text(inv: dict) -> None:
    s = inv["summary"]
    print(f"p16 agent-57 clean-room audit - baseline {inv['baseline']['commit'][:7]} - target files {inv['scope']['target_files']}")
    print(f"findings: {s['findings']} (curated {s['curated']}, unresolved tables {s['unresolved_table_entries']}, hypotheses {s['hypothesis_entries']}); mapped {s['mapped_to_recovered']}; missing anchors {s['anchor_missing']}")
    print("by module: " + ", ".join(f"{k}={v}" for k, v in s["by_module"].items()))
    print("by severity: " + ", ".join(f"{k}={v}" for k, v in s["by_severity"].items()))
    print("by action: " + ", ".join(f"{k}={v}" for k, v in s["by_action"].items()))
    print("by recovered status: " + ", ".join(f"{k}={v}" for k, v in s["by_recovered_status"].items()))
    g = inv["generic_sweep"]
    print(f"generic sweep: marker lines {g['total_marker_lines']}, claimed {g['claimed_by_catalog_or_tables']}, allowlisted {g['allowlisted']}, unclassified {g['unclassified_count']}")
    for item in g["unclassified"][:20]:
        print(f"  UNCLASSIFIED {item['file']}:{item['line']} [{','.join(item['patterns'])}] {item['text'][:140]}")
    if g["unclassified_count"] > 20:
        print(f"  ... {g['unclassified_count'] - 20} more")
    for gap in inv["migration_gaps"]:
        print(f"migration gap {gap['id']} [{gap['module']}/{gap['status']}]: {gap['summary'][:160]}")


def diff_inventory(current: dict, baseline: dict) -> int:
    diffs = 0
    base_files = {t["path"]: t for t in baseline["targets"]}
    cur_files = {t["path"]: t for t in current["targets"]}
    for rel in sorted(set(base_files) | set(cur_files)):
        b = base_files.get(rel)
        c = cur_files.get(rel)
        if b is None:
            print(f"NEW FILE {rel}")
            diffs += 1
        elif c is None:
            print(f"MISSING FILE {rel}")
            diffs += 1
        elif b["sha256"] != c["sha256"]:
            print(f"CHANGED FILE {rel} ({b['sha256'][:12]} -> {c['sha256'][:12]})")
            diffs += 1
    base_findings = {f["id"]: f for f in baseline["findings"]}
    cur_findings = {f["id"]: f for f in current["findings"]}
    resolved = []
    moved = []
    added = []
    for fid, bf in base_findings.items():
        cf = cur_findings.get(fid)
        if cf is None:
            continue
        if bf["anchor_found"] and not cf["anchor_found"]:
            resolved.append(fid)
        elif cf["anchor_found"] and cf["line"] != bf["line"]:
            moved.append((fid, bf["file"], bf["line"], cf["line"]))
    for fid, cf in cur_findings.items():
        if fid not in base_findings and cf["anchor_found"]:
            added.append(fid)
    base_unc = {(u["file"], u["text"]) for u in baseline["generic_sweep"]["unclassified"]}
    new_unc = [u for u in current["generic_sweep"]["unclassified"] if (u["file"], u["text"]) not in base_unc]
    print(f"findings baseline={len(base_findings)} current={len(cur_findings)}; anchors removed/resolved={len(resolved)}; moved={len(moved)}; new={len(added)}")
    if resolved:
        print("REMOVED/RESOLVED ANCHORS: " + ", ".join(resolved))
    for fid, rel, old, new in moved:
        print(f"MOVED {fid}: {rel}:{old} -> {new}")
    if added:
        print("NEW FINDINGS: " + ", ".join(added))
    print(f"new unclassified generic markers: {len(new_unc)}")
    for u in new_unc[:20]:
        print(f"  UNCLASSIFIED {u['file']}:{u['line']} [{','.join(u['patterns'])}] {u['text'][:140]}")
    return diffs + len(resolved) + len(moved) + len(added) + len(new_unc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p16 agent-57 clean-room marker audit")
    parser.add_argument("--root", default=None, help="repository root (default: repo root derived from tool path)")
    parser.add_argument("--json", action="store_true", help="print the full inventory JSON to stdout")
    parser.add_argument("--check", action="store_true", help="compare current scan byte-exactly with committed inventory JSON")
    parser.add_argument("--diff", action="store_true", help="print drift summary vs committed inventory JSON (exit 0)")
    parser.add_argument("--write-inventory", action="store_true", help="write the canonical inventory JSON to the committed path")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    inventory_path = root / INVENTORY_REL
    current = scan(root)

    if args.write_inventory:
        inventory_path.parent.mkdir(parents=True, exist_ok=True)
        inventory_path.write_text(canonical_json(current), encoding="utf-8", newline="\n")
        print(f"wrote {INVENTORY_REL} (findings={current['summary']['findings']}, sha256={sha256_bytes(inventory_path.read_bytes())})")
        return 0

    if args.json:
        sys.stdout.write(canonical_json(current))
        return 0

    if args.check:
        if not inventory_path.exists():
            print(f"FAIL: committed inventory missing: {INVENTORY_REL}")
            return 1
        expected = canonical_json(current)
        actual = inventory_path.read_text(encoding="utf-8")
        if expected == actual:
            print(f"OK: {INVENTORY_REL} matches current scan (findings={current['summary']['findings']}, unclassified={current['generic_sweep']['unclassified_count']})")
            return 0
        # Explain the drift.
        try:
            baseline = json.loads(actual)
        except json.JSONDecodeError:
            print("FAIL: committed inventory is not valid JSON")
            return 1
        print("FAIL: committed inventory differs from current scan")
        diff_inventory(current, baseline)
        return 1

    if args.diff:
        if not inventory_path.exists():
            print(f"FAIL: committed inventory missing: {INVENTORY_REL}")
            return 1
        baseline = read_json(inventory_path)
        n = diff_inventory(current, baseline)
        print(f"drift items: {n}")
        return 0

    print_text(current)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
