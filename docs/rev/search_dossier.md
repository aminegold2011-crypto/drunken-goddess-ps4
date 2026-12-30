# Search and collection function dossier (task p41)

Owner: **agent-28** on `agent-28/p41` (consolidating the agent-41 baseline with helper agents 8, 11, 12, 13, 18, 23, 30, 40, 45, 47, 48, 50, 55, 60). Generated from
`analysis/rev/search_functions.json` (schema `dgps4.rev.search_functions/1`, generated 2026-12-30T11:07:52Z).

All addresses are VAs in the shipping Windows UE 5.8 executable:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size 151393064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`).

## 1. Source of truth and method

- **Dossier scope:** g03 items U01-U21 plus the dead `CS_EVENT_060_00` stool branch and the `T_SRS_G_NoGradient` asset question. Every native claim is backed by shipping-exe bytes, a reflected descriptor, a decoded vtable slot, or a decoded cooked asset; confidence labels: confirmed / partial / blocker.
- **Slot-84 conditions/commands:** registration wrapper -> ctor -> vtable slot 84 (offset `0x2a0`) -> UFUNCTION body VA (46 conditions, 42 commands in `slot84_tables`).
- **Subsystem UFUNCTION wrappers:** 44 wrapper -> impl pairs resolved through direct call/jmp (`wrapper_map`).
- **Consolidation corrections (agent-28):** all `functions[*].calls` are recomputed as exact sorted unique **external direct call/jmp targets** with chained `.pdata` fragments followed and `.pdata`-less leaf/thunk bodies decoded until `int3` padding. The original 1152 recorded calls split as 628 verified external + 2 internal continuations + 522 raw-window halo across 36 functions (`calls_audit`).
- **Verification:** `tools/rev/p41_search_probe.py --check` re-derives exe identity, each function VA/rva/entry hash, exact calls, vtable slots (any `vtable_slot`, default 84), wrapper targets, stub bytes, string counts, feature coverage and calls audit. Result on consolidated JSON: **PASS**, 0 errors, 301 functions, 1598 recorded external calls, 49 expected .pdata-less leaf/thunk warnings.
- **Counts:** functions 301 (roles: 46 slot84 conditions, 42 slot84 commands, 41 ufunction_wrapper functions, 33 soul impls, 29 searchmode impl/slots, 110 helper/native-slot functions), recorded external direct calls 1598 (284 functions with calls, 17 leaf/void helpers without), vtable slot checks 201, wrapper_map 44 entries, strings 31, features 21.
  Feature status tally: `{"confirmed": 11, "partial": 9, "blocker": 1}`.

## 2. Corrections to the agent-41 baseline

| Item | Baseline (agent-41) | Corrected / verified |
|---|---|---|
| DemoBuild stub bytes | `33 C0 C3` / `xor eax,eax` | `32 C0 C3 CC` (`xor al,al; ret; int3`) at `0x144480680` (agent-13/48/50/60). |
| DemoBuild called_by | `cond_DemoBuild`, `cmd_ApproveLevelAdvance`, `cond_AdvanceConditionMetOnWin` direct | Only `cond_DemoBuild` (5-byte jmp `e9 fb f6 6e ff`) branches directly. `cmd_ApproveLevelAdvance` calls `0x144e29b80`; `cond_AdvanceConditionMetOnWin` tail-jumps `0x144e35e40` -> `0x144e2e820`; the DemoBuild check sits inside `0x144e2e820`'s item loop. |
| `searchmode_OnUpdateAlcohol_impl` | treated as body | `0x144e1b430` is a 1-instruction thunk `jmp 0x144e20da0`; body recorded as `searchmode_helper_144e20da0`. |
| `prog_144e12810` | not present | thunk `mov r8b,1; jmp 0x144e12820` (SetCoins body `0x144e12820`). |
| `cond_CanResumeSearch` address typo | `0x144e909e0` in prose | `0x144d909e0` (section 2 table and JSON). |
| U10 costs | unknown (asset-side?) | ctor immediates `{5,400}`, `{10,800}` at `0x144de69d7` / `0x144de6a10` (`gla_cdo_144de6870`); cooked `game_levels.json` has 0 entries. |
| U05 memo | single gating notion | two distinct predicates: live record `cond_RabbitHasMemo` `0x144d92640` vs persistent profile flag `cond_RabbitMemoAcquired` `0x144d92700` -> `0x144e0bdb0(progress, Memo000)`. `CS_Search_Rabbit` `AddCoin 50` is unconditional every execution. |
| U14 `T_SRS_G_NoGradient` | listed missing in `search_mode.json` | present (512x1 opaque white PNG sha `11d671d5...`, package `ac42cb88106d1c54`), bound in `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search` 16 texture slots each. `search_mode.json` entry is a corpus-index false positive. |
| U14 `CS_EVENT_060_00` | missing target | genuinely absent from 126 scripts/data/IoStore/exe; only reference is dead DemoBuild-gated case 0; `CS_EVENT_060_01` (package `eec75e34986ff1cf`) exists and is referenced only by `CS_EVENT_070_00` export 43. |
| U13 Data_PlayerSearch | opaque float blob / camera Z | `BCS_SearchModeCharacterDataAsset` PropertyBag: `MoveSpeed`=280.0f @+0x680 (default 150), `CameraRotationSpeedRate`=1.5f @+0x688 (default 1.0); rate is look-sensitivity multiplier in `IA_Look`, not camera Z. |
| calls | raw-window direct-call scan (1152 recorded) | exact external direct call/jmp sets (1598 across 301 functions); 628+2+522=1152 audit. |

## 3. Search-relevant conditions (slot 84, 46)

| Condition key | Evaluate VA | Class | Vtable | Summary |
|---|---|---|---|---|
| `cond_AdvanceConditionMetOnWin` | `0x144d90820` | `BCS_ChobiCondition_AdvanceConditionMetOnWin` | `0x147894320` | Slot-84 condition: tail-jumps helper 0x144e35e40, which resolves PlayerProgress via 0x144e2dc40(this), computes add = (i32[player+0x270] < i32[player+0x26c]) ? 1 : 0 and tail-jumps 0x144e2e820(this, player, add). It never calls the DemoBuild stub; the DemoBuild() check sits inside 0x144e2e820's required-key item loop. |
| `cond_AfterRetry` | `0x144d90910` | `BCS_ChobiCondition_AfterRetry` | `0x147894628` | Slot-84 condition: PlayerProgress byte at +0x199. |
| `cond_BarDrinkUsed` | `0x144d90970` | `BCS_ChobiCondition_BarDrinkUsed` | `0x147894918` | Slot-84 condition: (sm+0x212 != 0). |
| `cond_CanResumeSearch` | `0x144d909e0` | `BCS_ChobiCondition_CanResumeSearch` | `0x147894c10` | Slot-84 condition: resolves SearchModeSubsystem via GameInstance and returns impl 0x144e181a0 (save != null && save+0x28 level >= 7 && save+0x280 != 0). |
| `cond_ChallengeBGMLevel` | `0x144d90a60` | `BCS_ChobiCondition_ChallengeBGMLevel` | `0x147894f08` | Slot-84 condition: ctor 0x144d90a20 registered; reads/compares challenge BGM level field. Baseline classification retained; used by CS_Search_FamTalk_Normal BGM switch. |
| `cond_ChallengeCanAdvance10` | `0x144d90b70` | `BCS_ChobiCondition_ChallengeCanAdvance10` | `0x147895210` | Slot-84 condition: PlayerProgress 0x144e08170(progress, 10). |
| `cond_ChallengeCanAdvance5` | `0x144d90be0` | `BCS_ChobiCondition_ChallengeCanAdvance5` | `0x147895518` | Slot-84 condition: PlayerProgress 0x144e08170(progress, 5). |
| `cond_ChallengeMode` | `0x144d90c50` | `BCS_ChobiCondition_ChallengeMode` | `0x147895820` | Slot-84 condition: PlayerProgress 0x144e0c540(progress) challenge-mode flag. |
| `cond_CurrentPhase` | `0x144d90cd0` | `BCS_ChobiCondition_CurrentPhase` | `0x147895b18` | Slot-84 condition: compares phase-ish int (progress+0xc0) with arg at param+0x3c using operator byte at param+0x38. |
| `cond_CurrentRound` | `0x144d90d60` | `BCS_ChobiCondition_CurrentRound` | `0x147895e10` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_CurrentTurn` | `0x144d90f00` | `BCS_ChobiCondition_CurrentTurn` | `0x147896100` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_DemoBuild` | `0x144d90f80` | `BCS_ChobiCondition_DemoBuild` | `0x1478963f0` | Slot-84 condition (BCS_ChobiCondition_DemoBuild): 5-byte direct jmp e9 fb f6 6e ff to the shared bool stub 0x144480680 (bytes 32 c0 c3 cc = xor al,al; ret; int3), so DemoBuild() is always false in shipping; only external target is 0x144480680. |
| `cond_EndingAchieved` | `0x144d90fd0` | `BCS_ChobiCondition_EndingAchieved` | `0x1478966e0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_EndingReachedThisRun` | `0x144d910e0` | `BCS_ChobiCondition_EndingReachedThisRun` | `0x1478969d8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_EverAcquiredKey` | `0x144d911f0` | `BCS_ChobiCondition_EverAcquiredKey` | `0x147896ce0` | Slot-84 condition: linear scan of ever-acquired key IDs (+0xd8/+0xe0) via 0x144e2e7a0. |
| `cond_FamAlcoholPercent` | `0x144d91310` | `BCS_ChobiCondition_FamAlcoholPercent` | `0x147896fd8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamAlcoholState` | `0x144d913f0` | `BCS_ChobiCondition_FamAlcoholState` | `0x1478972e0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamDefeatSealedOnCheer` | `0x144d914a0` | `BCS_ChobiCondition_FamDefeatSealedOnCheer` | `0x1478975d8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamInRoom` | `0x144d914e0` | `BCS_ChobiCondition_FamInRoom` | `0x1478978e8` | Slot-84 condition: PlayerProgress 0x144e0c520(progress) fam-in-room flag. |
| `cond_FamOverkill` | `0x144d91550` | `BCS_ChobiCondition_FamOverkill` | `0x147897bd8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamRetreatOnWin` | `0x144d915c0` | `BCS_ChobiCondition_FamRetreatOnWin` | `0x147897ec8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamRoomDocumentsRead` | `0x144d91630` | `BCS_ChobiCondition_FamRoomDocumentsRead` | `0x1478981c8` | Slot-84 condition: (sm+0x211 != 0). |
| `cond_FamRoomMorningTalk` | `0x144d916a0` | `BCS_ChobiCondition_FamRoomMorningTalk` | `0x1478984d0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FamTableLevel` | `0x144d91720` | `BCS_ChobiCondition_FamTableLevel` | `0x1478987d0` | Slot-84 condition: PlayerProgress helper 0x144e0b900 compared against arg. |
| `cond_FamTrickCutIn` | `0x144d91840` | `BCS_ChobiCondition_FamTrickCutIn` | `0x147898ac8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_FirstCheer` | `0x144d918f0` | `BCS_ChobiCondition_FirstCheer` | `0x147898dc8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_GameLevel` | `0x144d91970` | `BCS_ChobiCondition_GameLevel` | `0x1478990b8` | Slot-84 condition: compares progress CurrentGameLevel [state+0x19c] against serialized expected Value +0x3c using Op byte +0x38 (ctor 0x144d91930 defaults Op=0 Equal, Value=1; eval tail 0x144d91a16). |
| `cond_HasEscapeSpecialSoul` | `0x144d91a70` | `BCS_ChobiCondition_HasEscapeSpecialSoul` | `0x1478993a8` | Slot-84 condition 0x144d91a70: scans special-soul entry list; requires an entry with field +0x34 == 1 whose soul ID list is fully acquired (count>0). Empty list or entries with field+0x34 != 1 do not satisfy (agent-23/45 vectors). |
| `cond_HasKey` | `0x144d91cb0` | `BCS_ChobiCondition_HasKey` | `0x1478996b0` | Slot-84 condition: resolves owned key IDs via SoulSubsystem HasKeyItem 0x144e2e7e0; used with KEY_SILVER/KEY_GOLD/KEY_GODDESS_FRAGMENT in CS_Serach_ConfirmFinishSearch and CS_EVENT scripts. |
| `cond_KeyItemSpitOnWin` | `0x144d91dc0` | `BCS_ChobiCondition_KeyItemSpitOnWin` | `0x147899998` | Slot-84 condition: copies arrays from world subsystem obj+0x9e8 (class 0x144d01be0) and calls Soul helper 0x144e35de0; returns bool. |
| `cond_KeyItemsReturnOnWin` | `0x144d921a0` | `BCS_ChobiCondition_KeyItemsReturnOnWin` | `0x147899c98` | Slot-84 condition: gets return-on-win ID list via Soul helper 0x144e2b060; true iff any ID is in current keys (+0xc8/+0xd0) or queued returns (+0xe8/+0xf0). |
| `cond_Language` | `0x144d922a0` | `BCS_ChobiCondition_Language` | `0x147899fa0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_LevelAdvanced` | `0x144d92410` | `BCS_ChobiCondition_LevelAdvanced` | `0x14789a288` | Slot-84 condition: PlayerProgress byte at +0x45a. |
| `cond_LoseSearch` | `0x144d92470` | `BCS_ChobiCondition_LoseSearch` | `0x14789a588` | Slot-84 condition: (sm+0xc8 == 0 && sm+0x70 == 0) i.e. IsLoseSearch state. |
| `cond_NewGame` | `0x144d924e0` | `BCS_ChobiCondition_NewGame` | `0x14789a878` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_OneNightEnding` | `0x144d92540` | `BCS_ChobiCondition_OneNightEnding` | `0x14789ab60` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_PlayerGoesFirst` | `0x144d925e0` | `BCS_ChobiCondition_PlayerGoesFirst` | `0x14789ae58` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_RabbitHasMemo` | `0x144d92640` | `BCS_ChobiCondition_RabbitHasMemo` | `0x14789b158` | Slot-84 condition: resolves rabbit weak ptr 0x141504aa0(ctx+0x80), class check 0x144cfc020, sm=0x144d56dc0(ctx), calls 0x144e1a340(sm,&out,rabbit) which scans [sm+0x200]/count[sm+0x208] stride 0x20 matching weak rec+0x14 and requiring byte[rec+0x1c]==0; returns qword[rec+4] (live memo ID, 0 if none). |
| `cond_RabbitMemoAcquired` | `0x144d92700` | `BCS_ChobiCondition_RabbitMemoAcquired` | `0x14789b458` | Slot-84 condition: sm=0x144d56d30(ctx); calls 0x144e0bdb0(sm, qword[0x148b00408]=Memo000). 0x144e0bdb0 reads save=[progress+0x3d8]; if !save//!key return 0; scans [save+0x180]/[+0x188] and if key is Memo000 (0x148b00408) or alias RabbitMemo (0x148b00400) returns byte[save+0x17d]!=0 or membership, else membership scan. This is the persistent profile flag (distinct from live cond_RabbitHasMemo). |
| `cond_RemainLife` | `0x144d92780` | `BCS_ChobiCondition_RemainLife` | `0x14789b760` | Slot-84 condition: ctor 0x144d92740 defaults; eval tail 0x144d92826 compares remaining lives [state+0x244] against serialized Op/Value. |
| `cond_SearchResumed` | `0x144d92880` | `BCS_ChobiCondition_SearchResumed` | `0x14789ba50` | Slot-84 condition: returns (sm+0x1f0 != 0). |
| `cond_SeenFirstPlayHelp` | `0x144d928f0` | `BCS_ChobiCondition_SeenFirstPlayHelp` | `0x14789bd48` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cond_SoulEnduresRecall` | `0x144d92950` | `BCS_ChobiCondition_SoulEnduresRecall` | `0x14789c050` | Slot-84 condition: builds FName KEY_GODDESS_FRAGMENT from UTF-16 literal 0x147939960 via 0x141304720 and calls soul HasKeyItem 0x144e2e7e0(entry,fname) to test containment in the owned-key TArray +0xc8/+0xd0. KEY_SILVER+KEY_GOLD alone does not satisfy. |
| `cond_TipAcquired` | `0x144d92a70` | `BCS_ChobiCondition_TipAcquired` | `0x14789c350` | Slot-84 condition: searches tip array (+0x180/+0x188) for arg tip ID (+0x38); special IDs 0x148b00400/0x148b00408 OR progress+0x17d flag. |
| `cond_TrickOveruse` | `0x144d92ae0` | `BCS_ChobiCondition_TrickOveruse` | `0x14789c640` | Slot-84 condition: GameMode helper 0x144df0120(mode,&a,&b,&c). |
| `cond_TripDeath` | `0x144d92b70` | `BCS_ChobiCondition_TripDeath` | `0x14789c930` | Slot-84 condition: GameMode flag +0x66b && PlayerProgress 0x144e0c480(progress, stat+0x254) or clamped float stat+0x24c/+0x250 rolled against rand()/32768. |

## 4. Search-relevant commands (slot 84, 42)

| Command key | Execute VA | Class | Vtable | Summary |
|---|---|---|---|---|
| `cmd_AddCoin` | `0x144d724e0` | `BCS_ChobiCommand_AddCoin` | `0x14785e918` | Slot-84 command: PlayerProgress 0x144e12810 adds param+0x98 to progress+0x238 (clamped int32). |
| `cmd_AdvanceChallengeRounds` | `0x144d72570` | `BCS_ChobiCommand_AdvanceChallengeRounds` | `0x14785f288` | Slot-84 command: Execute ctx=0x144d56740(), sm=0x144d56d30(ctx), n=i32[cmd+0x98] (ctor 0x144d72540 writes default 5), eax=0x144e0a690(sm,n) then 0x144e13590(sm,n,eax); always returns false. Also populates its 0x98-count serialized property. |
| `cmd_ApproveLevelAdvance` | `0x144d72660` | `BCS_ChobiCommand_ApproveLevelAdvance` | `0x14785f900` | Slot-84 command: world = vtbl[0x170], subsys = [world+0x228], builds key via 0x144cff6e0 + 0x14141a2a0, TMap lookup at subsys+0x100 via 0x142f072e0, then calls 0x144e29b80(entry) (mov byte [rcx+0x31a],1; ret) and always returns false. It never calls DemoBuild (0x144480680) or 0x144e2e820 (correction to baseline). |
| `cmd_ContinueToGameLevelOnRetry` | `0x144d72e00` | `BCS_ChobiCommand_ContinueToGameLevelOnRetry` | `0x1478625b8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_CountUpFamAlcoholMax` | `0x144d69520` | `BCS_ChobiCommand_CountUpFamAlcoholMax` | `0x1478628f8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_CountUpFamAlcoholMaxToLevel` | `0x144d69520` | `BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel` | `0x147862c40` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_EndBoardDrinkPreview` | `0x144d709d0` | `BCS_ChobiCommand_EndBoardDrinkPreview` | `0x147864370` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_HideSearchFam` | `0x144d6a0d0` | `BCS_ChobiCommand_HideSearchFam` | `0x147870558` | Slot-84 command: same gate as ShowSearchFam, invokes virtual slot 0x348(false). |
| `cmd_MarkPaintingSeen` | `0x144d73060` | `BCS_ChobiCommand_MarkPaintingSeen` | `0x147871520` | Slot-84 command: if 0x144e1aa10(id) and 0x144e0d7d0(progress,id) then notify 0x144e06500. |
| `cmd_MarkRabbitMemoAcquired` | `0x144d73100` | `BCS_ChobiCommand_MarkRabbitMemoAcquired` | `0x147871858` | Slot-84 command: resolves progress from context and calls 0x144e0d9c0(progress), which appends FName Memo000 to AcquiredTipIDs if absent and broadcasts progress+0xb0. |
| `cmd_MarkTipAcquired` | `0x144d73160` | `BCS_ChobiCommand_MarkTipAcquired` | `0x147871b90` | Slot-84 command: PlayerProgress 0x144e0dc30(progress, u64 param+0x98). |
| `cmd_PlaySearchFamAnim` | `0x144d6c540` | `BCS_ChobiCommand_PlaySearchFamAnim` | `0x147874bb8` | Slot-84 command: resolves anim class, sets +0x18=1, copies +0xc1 from +0x15, adjusts float +0xac by optional +0x16, binds timeline events FNames 0x147938790/0x1479387a0 and invokes virtual 0x2a0. |
| `cmd_RemoveKeyItem` | `0x144d73440` | `BCS_ChobiCommand_RemoveKeyItem` | `0x147877878` | Slot-84 command: Soul RemoveKeyItem 0x144e342a0(soul, param_1[0x13]) then notify 0x144e06500. |
| `cmd_ResumeSearchMode` | `0x144d73630` | `BCS_ChobiCommand_ResumeSearchMode` | `0x1478791f8` | Slot-84 command: SearchMode ResumeFromSave impl 0x144e1e040. |
| `cmd_RetryFromPreviousSearchOnRetry` | `0x144d73790` | `BCS_ChobiCommand_RetryFromPreviousSearchOnRetry` | `0x147879868` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_RetryFromSearchOnRetry` | `0x144d73880` | `BCS_ChobiCommand_RetryFromSearchOnRetry` | `0x147879bb0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_SetChallengeBGMLevel` | `0x144d73c10` | `BCS_ChobiCommand_SetChallengeBGMLevel` | `0x14787bb78` | Slot-84 command: PlayerProgress 0x144e12700(progress, param+0x98). |
| `cmd_SetFamInRoom` | `0x144d73c80` | `BCS_ChobiCommand_SetFamInRoom` | `0x14787cb90` | Slot-84 command: reads serialized flag byte [cmd+0x98], resolves progress and calls 0x144e12aa0(progress,flag) then 0x144e06500(progress). Setter writes byte[progress+0x25c] (no-op if unchanged); if progress+0x41a was 0 it sets 1 and broadcasts 0x142302eb0 on progress+0xb0. Getter cond_FamInRoom uses 0x144e0c520. |
| `cmd_SetFamRoomDocumentsRead` | `0x144d73d10` | `BCS_ChobiCommand_SetFamRoomDocumentsRead` | `0x14787ceb8` | Slot-84 command: SearchMode 0x144e1f400(sm, param+0x98). |
| `cmd_SetKeyItemDisplayHidden` | `0x144d742d0` | `BCS_ChobiCommand_SetKeyItemDisplayHidden` | `0x14787d878` | Slot-84 command: SearchMode 0x144e20080 ForceHidden impl path (sets sm+0x15a). |
| `cmd_SetPlayerInFamRoom` | `0x144d74720` | `BCS_ChobiCommand_SetPlayerInFamRoom` | `0x14787dbb8` | Slot-84 command: reads serialized flag byte [cmd+0x98] and calls 0x144e200d0(sm,flag) which is 'mov byte [rcx+0x210],dl; ret'. Ctor 0x144d746f0 writes default 0. |
| `cmd_ShowItemGet` | `0x144d87c10` | `BCS_ChobiCommand_ShowItemGet` | `0x14788af60` | Slot-84 command: UI item-get presentation command; body decompiled but widget choreography out of p41 scope. |
| `cmd_ShowLevelRoundBanner` | `0x144d886f0` | `BCS_ChobiCommand_ShowLevelRoundBanner` | `0x14788b298` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_ShowLevelUp` | `0x144d890b0` | `BCS_ChobiCommand_ShowLevelUp` | `0x14788b5d0` | Slot-84 command: level-up UI flow. |
| `cmd_ShowRabbitMemo` | `0x144d74860` | `BCS_ChobiCommand_ShowRabbitMemo` | `0x14788c8b8` | Slot-84 command: resolves memo data, stores it at cmd+0xf0, calls 0x144e36e10, copies payloads via 0x144e36ab0 -> [cmd+0x98] and 0x144e36850 -> [cmd+0xa8], then invokes 0x144d8b940(cmd). |
| `cmd_ShowSearchFam` | `0x144d6cb20` | `BCS_ChobiCommand_ShowSearchFam` | `0x14788cf28` | Slot-84 command: if 0x144d573c0 && 0x144d56c10 then invokes search game mode virtual slot 0x348(true). |
| `cmd_ShowSoulResult` | `0x144d8a870` | `BCS_ChobiCommand_ShowSoulResult` | `0x14788d250` | Slot-84 command: complex UI result command (0x144d8a870) resolving GameInstance/search subsystem lists and driving HUD result widgets; full UI choreography not fully decoded in p41. |
| `cmd_ShowTipsList` | `0x144d8b330` | `BCS_ChobiCommand_ShowTipsList` | `0x14788dc78` | Slot-84 command: tips-list UI flow. |
| `cmd_ShowTutorial` | `0x144d8b940` | `BCS_ChobiCommand_ShowTutorial` | `0x14788c5c8` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_StartSearchMode` | `0x144d74b00` | `BCS_ChobiCommand_StartSearchMode` | `0x14788efc0` | Slot-84 command: SearchMode Start impl 0x144e200f0(sm, param+0x98, param+0x99). |
| `cmd_UseBarDrink` | `0x144d74ce0` | `BCS_ChobiCommand_UseBarDrink` | `0x147890cd0` | Slot-84 command: if virtual 0x2e8 && sm+0x19==0 && sm+0x212==0: PlayerProgress 0x144e0f760 then SearchMode 0x144e1f3d0(sm,1). |
| `cmd_WaitPickKeyItems` | `0x144d77b90` | `BCS_ChobiCommand_WaitPickKeyItems` | `0x147892fe8` | Slot-84 command: wait-for-key-item-pick UI flow. |
| `cmd_WaitSelectGlass` | `0x144d6e4e0` | `BCS_ChobiCommand_WaitSelectGlass` | `0x1478936a0` | Slot-84 command: wait-for-glass-selection UI flow. |
| `cmd_WaitChoice` | `0x144d8cbb0` | `BCS_ChobiCommand_WaitChoice` | `0x147891970` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_WaitConfirm` | `0x144d8d600` | `BCS_ChobiCommand_WaitConfirm` | `0x147892018` | Slot-84 command: confirm-dialog wait command. |
| `cmd_WaitEvent` | `0x144d75010` | `BCS_ChobiCommand_WaitEvent` | `0x147892340` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_PrepareBoardDrinkPreview` | `0x144d70fb0` | `BCS_ChobiCommand_PrepareBoardDrinkPreview` | `0x147876568` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_ShowBoardDrinkPreview` | `0x144d71670` | `BCS_ChobiCommand_ShowBoardDrinkPreview` | `0x14787fea0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_ShowBoardPlayerAlcoholMaxPreview` | `0x144d717a0` | `BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview` | `0x1478801e0` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_ShowMainGameHud` | `0x144d89e00` | `BCS_ChobiCommand_ShowMainGameHud` | `0x14788b908` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_AddGlass` | `0x144d6cc20` | `BCS_ChobiCommand_AddGlass` | `0x14785ec38` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |
| `cmd_AddPlayerRotation` | `0x144d703e0` | `BCS_ChobiCommand_AddPlayerRotation` | `0x14785ef58` | Enumerated from contract target list; outside the p41 search/collection behavior scope. |

## 5. Subsystem, targeting, CBS and reward/interact anchors

Wrapper -> implementation mapping is in `wrapper_map` (44 pairs). Key implementation anchors not in the slot-84 tables:

### U08 targeting tasks (10)

- `targeting_Trace_Execute_144c77b30` `0x144c77b30` -- TargetingSelectionTask_Trace slot85 Execute (vtable 0x14781fc88, class size 0x178, static 0x144c71d50, ctor 0x144c74d90): gets state rec 0x144c7a0e0(handle), checks active flag&1 and task match 0x144c7a2e0, sets state+4=2; runs complex trace path 0x144c78390 or legacy path 0x144c79480. DT_TargetPreset_Interact uses sphere radius 5, forward 100, source offset (0,0,80), CollisionProfile NoCollision, complex trace.
- `targeting_BasicFilter_Execute_144c776c0` `0x144c776c0` -- TargetingFilterTask_BasicFilter slot85 Execute (vtable 0x147931d68 / 0x147932080): walks candidate results backward and removes entries where filter task slot87 returns true; class-chain ignore list, required class list; returns required_count>0 when no match.
- `targeting_BasicFilter_Prep_144c7ba90` `0x144c7ba90` -- TargetingFilterTask_BasicFilter slot84 Prepare/Shared helper (vtable 0x14781f2f0 slot84; also slot84 of 0x14781fc88/0x147931d68/0x147932080): shared base/virtual entry for targeting tasks.
- `targeting_SortByDistance_GetScore_144c7a990` `0x144c7a990` -- TargetingSortTask_SortByDistance slot87 score: computes squared 3D distance (double) to target, normalizes, applies ascending/descending factor (+1.0 @0x146926398 / -1.0 @0x14693f1e8) into score +0x100; byte+0x28 bit1 selects ascending helpers 0x144c75040/0x144c75cf0 so element 0 is nearest.
- `targeting_SortByDistance_Execute_144c77be0` `0x144c77be0` -- TargetingSortTask_SortByDistance slot85 Execute (vtable 0x14781f2f0, static 0x144c71c70, ctor 0x144c74be0): sorts targeting candidates by slot87 score.
- `targeting_InteractSide_Filter_144dcd460` `0x144dcd460` -- BCS_TargetingFilterTask_InteractSide slot87 filter (vtable 0x147931d68): keeps candidate if side byte differs from subsystem tag (+0x210, obj+0x2e8) else calls 0x144dc94a0(obj,&pos) with rec 0x144c7a260 and loc/pos fallback; resolves obj 0x142843b30(candidate+0xb8) class 0x144d042a0, actor 0x1424009c0, map lookup actor+0x9e8 key 0x144d061c0 entry+0x210 vs obj+0x2e8.
- `targeting_Occluded_Filter_144dcd600` `0x144dcd600` -- BCS_TargetingFilterTask_Occluded slot87 filter (vtable 0x147932080): trace channel 3, word+0x28=0x0103; early out if candidate+0xad&2; traces source/target points from [loc+0x1b8]+0x210 plus offsets +0x30..+0x40 vs candidate +0x28..+0x38 or weak +0xd8 via 0x142cca750 using 0x14262b360 up to 0x20=32 iterations; ShapeComponent hits added to ignore list via 0x142619690; miss/loop-end 0, match/log paths 1.
- `targeting_InteractSide_ctor_144d31740` `0x144d31740` -- BCS_TargetingFilterTask_InteractSide ctor: initializes task defaults (enabled flag byte +0x28).
- `targeting_Occluded_ctor_144d31770` `0x144d31770` -- BCS_TargetingFilterTask_Occluded ctor: writes word +0x28 = 0x0103 (trace channel 3 + flags).
- `targeting_FrontYaw_144dc94a0` `0x144dc94a0` -- Front-yaw geometric predicate (obj,pos): if byte[rcx+0x2e0]==0 return 1; owner location [rcx+0x1b8]+0x210/0x220, delta epsilon ~1e-4, heading from +0x1d8 via 0x142398d10, add yaw offset f32 +0x2e4, normalize 2D 0x141260e10, return dot2D > 0 ('front half-plane' semantic label is a hypothesis).

### U13 search character (9)

- `searchchar_DataAsset_StaticClass_144d07df0` `0x144d07df0` -- StaticClass getter for BCS_SearchModeCharacterDataAsset (size 0x259, vtable 0x14791b008).
- `searchchar_DataAsset_ctor_144dc2450` `0x144dc2450` -- BCS_SearchModeCharacterDataAsset ctor: reflected descriptor 0x1478ef400 MoveSpeed -> +0x680 default 150.0f; descriptor 0x1478ef458 CameraRotationSpeedRate -> +0x688 default 1.0f.
- `searchchar_Character_StaticClass_144d05700` `0x144d05700` -- StaticClass getter for BCS_SearchModeCharacter (size 0x14a, vtable 0x14790b990).
- `searchchar_Character_ctor_144dc1f70` `0x144dc1f70` -- BCS_SearchModeCharacter ctor: vtable 0x14790b990, +0x688=1.0f speed multiplier, +0x69c=1.0f rate, +0x698=0 base snapshot, +0x6a0=0 delegate.
- `searchchar_BeginPlay_144dc2150` `0x144dc2150` -- BCS_SearchModeCharacter BeginPlay (vtable slot 111): initializes base speed and applies Data_PlayerSearch values.
- `searchchar_Recalc_144dc20c0` `0x144dc20c0` -- BCS_SearchModeCharacter speed recalculation: value = f32(f32(base * multiplier) * f32(quantized(percent) * 0.01f)); pinned outputs (280,100)->0x438c0000, (280,60)->0x4327ffff, (150,60)->0x42b3ffff.
- `searchchar_callback_144dc2400` `0x144dc2400` -- BCS_SearchModeCharacter delegate callback: refreshes/recaches character movement speed when settings/progress change.
- `searchchar_EndPlay_144dc23a0` `0x144dc23a0` -- BCS_SearchModeCharacter EndPlay (vtable slot 112): unbinds delegate and restores defaults.
- `searchchar_quantizer_144db7d20` `0x144db7d20` -- Quantize speed percent: defaults min=50,max=130,interval=10; interval<=0 treated as 1; clamps and rounds percent into discrete steps (e.g. 54->50, 55->60, 105->110).

### U17/CBS conditions (6)

- `condition_Bool_Evaluate_14448f650` `0x14448f650` -- BCS_Condition_Bool Evaluate (vtable 0x147565bd0 slot84): movzx eax,byte [rcx+0x38]; ret.
- `condition_Random_Evaluate_14448f6a0` `0x14448f6a0` -- BCS_Condition_Random Evaluate (vtable 0x147565ea8 slot84): calls rand() IAT 0x1468f2e28; chance=clamp(f32[rcx+0x38],0,1); roll=float(rand()&0x7fff)*1/32768 (0x146952cb4); return chance > roll.
- `condition_ResultIndex_Evaluate_14448f730` `0x14448f730` -- BCS_Condition_ResultIndex Evaluate (vtable 0x147566188 slot84): ctx=0x144487040(this); if(!ctx) return 0; actual=0x144487810(ctx) ([ctx+0x180]); op=byte[this+0x38]; expected=dword[this+0x3c]; return 0x14448d300(op,actual,expected).
- `condition_ResultIndex_ctor_144479600` `0x144479600` -- BCS_Condition_ResultIndex dynamic class registration wrapper (42 insns): registers class CBS_Condition_ResultIndex 0x147566438, component CBS_Condition 0x147560a18, funcs 0x144480ba0/0x14447e850/0x14447de20 via 0x1413ec640; does NOT write Op/Value defaults (defaults are serialized in cooked scripts: Op=0 Equal, Value=1).
- `condition_compare_14448d300` `0x14448d300` -- Compare op switch (0..5) for ResultIndex/shared conditions: 0 a==b, 1 a!=b, 2 a<b signed, 3 a<=b, 4 a>b, 5 a>=b, >5 false.
- `condition_GetResultIndex_144487810` `0x144487810` -- Get result index from execution context: mov eax,[rcx+0x180]; ret.

### U17/CBS commands (6)

- `command_GetCtx_144487040` `0x144487040` -- Resolve active CBS execution context token/pointer from command instance (used by ResultIndex/Switch commands).
- `command_If_Execute_14448e340` `0x14448e340` -- CBS_Command_If Execute: ctx=0x141504aa0(this+0x30); ctxToken=[ctx+0x114]; loops subconditions this+0x80/count+0x88 via 0x144486ff0(sub,ctx), breaking on ctx token change or [ctx+0x110] in (3,4) before failing; selects 'ThenCommands' (0x14755c360) or 'ElseCommands' (0x14755c370) len 0xc via 0x141303e40 and runs 0x144486e60(this,section); returns true.
- `command_Case_Execute_14448e150` `0x14448e150` -- CBS_Command_Case Execute: resolves 'Commands' FName 0x14755b250 len 8 via 0x141303e40 and runs 0x144486e60(this,section); returns true.
- `command_Switch_Execute_14448f070` `0x14448f070` -- CBS_Command_Switch Execute: ctx=0x141504aa0(this+0x30); loops cases this+0x80/count+0x88; 0x14448e290(case+0x80,ctx,&matched); if !ok return true; on match resets this+0x90 via 0x1411400d0, stores case ptr count=1, resolves 'SelectedCase' 0x147560508 len 0xc and runs 0x144486e60; returns true; else false.
- `command_Switch_slot85_14448e620` `0x14448e620` -- CBS_Command_Switch slot85 helper: calls 0x1444862c0(this) and clears cases TArray at this+0x90.
- `command_Switch_slot87_14448f030` `0x14448f030` -- CBS_Command_Switch slot87 case matcher: resolves 'Cases' FName 0x147560500 len 5 and returns arg == qword[result].

### U18 reward effects (7)

- `reward_AcquireSoul_Execute_144dcd070` `0x144dcd070` -- Reward effect AcquireSoul slot84 Execute (vtable 0x14790eca0): resolves world via vtbl[0x170] -> [world+0x228] -> 0x144d76130 then tail-calls 0x144e2a6d0(sub2,[this+0x60]) to check soul acquisition; result gates slot85 payload.
- `reward_AcquireSoul_slot85_144dcbe00` `0x144dcbe00` -- Reward effect AcquireSoul slot85 apply: early out if [this+0x38]!=0 or [this+0x91]!=0; resolves weak soul ptr this+0x68 via 0x141505fd0; base apply; calls soul AcquireSoul 0x144e293e0 plus SFX/UI hooks.
- `reward_AcquireSoul_slot88_144d165a0` `0x144d165a0` -- Reward effect AcquireSoul slot88 virtual helper (vtable 0x14790eca0).
- `reward_AddCoin_slot85_144dcc790` `0x144dcc790` -- Reward effect AddCoin slot85 apply (vtable 0x14790d960): base apply 0x144479170; world vtbl+0x170 -> [world+0x228] -> 0x144da8e20; result = clamp(int32([rax+0x238]) + signed[this+0x60]); calls 0x144e12810(rax,value) (SetCoins), tail 0x144d19300(this).
- `reward_AddCoin_slot87_144d18f60` `0x144d18f60` -- Reward effect AddCoin slot87 getter: mov eax,[rcx+0x60]; ret (returns coin amount property).
- `reward_EventScript_slot85_144dcc8b0` `0x144dcc8b0` -- Reward effect EventScript slot85 apply (vtable 0x14790e720): base apply; resolves world/subsys; map lookup at subsys+0x100 keyed 0x144ce5720 via 0x142f072e0; weak this+0x60 class 0x144ce4c20; 0x144db09c0(mapEntry,this,resolved,0); target [rax+0x40]; binds UTF-16 'OnEnd' @0x14793af8c via 0x141304350 -> 0x144c9b3c0.
- `reward_EventScript_slot88_144d173b0` `0x144d173b0` -- Reward effect EventScript slot88 virtual helper (vtable 0x14790e720).

### U18 interact objects (8)

- `interact_Object_slot111_144dc8cb0` `0x144dc8cb0` -- BCS_InteractObject slot111 virtual handler (vtable 0x14790f230): BeginPlay/actor-init path.
- `interact_Object_slot112_144dc8e30` `0x144dc8e30` -- BCS_InteractObject slot112 virtual handler (vtable 0x14790f230): EndPlay/cleanup path.
- `interact_Object_slot159_14240da50` `0x14240da50` -- BCS_InteractObject slot159 virtual handler (vtable 0x14790f230): receives interaction/overlap event; base call used by reward/rabbit overrides.
- `interact_Reward_slot112_144dc8e60` `0x144dc8e60` -- BCS_InteractObjectReward slot112 (vtable 0x14790f990): if byte[this+0x450]!=0 call 0x144dc9af0, clear byte, call vtbl[rax+0x488](this,0); then 0x144dc97a0(this,'EndPlay' UTF-16 @0x14793ae98) and tail 0x1423fa7d0.
- `interact_Reward_slot159_144dc9e30` `0x144dc9e30` -- BCS_InteractObjectReward slot159 (vtable 0x14790f990): calls base 0x14240da50(this,xmm1); if byte[this+0x450]!=0 resolves weak this+0x448 via 0x141505fd0, accumulates xmm1 into f32[this+0x454], t=clamp([+0x454]/[+0x458],0,1), calls 0x144dc87f0(this,t); at upper constant remembers byte[this+0x450], calls 0x144dc9af0(this), only when remembered==2 resolves weak via 0x141504aa0 and calls 0x14270c410(obj,0,1); clears byte and calls vtbl[+0x488](this,0).
- `interact_Rabbit_slot111_144dcaf30` `0x144dcaf30` -- BCS_InteractObject_Rabbit slot111 (vtable 0x1479113f0): calls 0x144dc8cb0(this); rbx=[this+0x430]; resolves 'HandleSmokeFinished' UTF-16 @0x14793aee8 via 0x141304350; 0x144c9b3c0(rbx+0x608,this,fname); tail 0x144d19c10(this,0).
- `interact_Rabbit_slot112_144dcaf80` `0x144dcaf80` -- BCS_InteractObject_Rabbit slot112 (vtable 0x1479113f0): resolves weak [this+0x48c] twice, removes this from referenced object's array +0x70 via 0x1411d12d0, clears [this+0x48c], calls 0x144dcb920(this), 0x1444886f0(prev) if old obj existed, removes this from array [this+0x430]+0x608 stride 16 via 0x1467d653b, tail 0x144dc8e30(this,arg).
- `interact_Rabbit_slot159_144dcbab0` `0x144dcbab0` -- BCS_InteractObject_Rabbit slot159 (vtable 0x1479113f0): rabbit interaction handler; body recorded as dispatched virtual, full semantic decode deferred to p41 follow-up (calls verified).

### U18 rabbit (8)

- `rabbit_ShowMemo_thunk_144d2a1e0` `0x144d2a1e0` -- Thunk to 0x144dcba50 (Rabbit ShowMemo): loads [rcx+0x428], sets edx=1, r8b=1 and calls 0x14270c410.
- `rabbit_HandleSmokeFinished_thunk_144d22930` `0x144d22930` -- Thunk to 0x144dcb330: rabbit HandleSmokeFinished handler entry.
- `rabbit_HideMemo_thunk_144d23130` `0x144d23130` -- Thunk to 0x144dcb350: rabbit HideMemo handler entry.
- `rabbit_PlayVanish_thunk_144d26310` `0x144d26310` -- Thunk to 0x144dcb8e0: rabbit PlayVanish handler entry.
- `rabbit_ShowMemo_body_144dcba50` `0x144dcba50` -- Rabbit ShowMemo body: [rcx+0x428] UI object, edx=1, r8b=1 -> 0x14270c410 (show memo widget).
- `rabbit_HandleSmokeFinished_body_144dcb330` `0x144dcb330` -- Rabbit HandleSmokeFinished body: smoke-finished callback routing to rabbit state/UI update.
- `rabbit_HideMemo_body_144dcb350` `0x144dcb350` -- Rabbit HideMemo body: hides memo widget/state for rabbit interact object.
- `rabbit_PlayVanish_body_144dcb8e0` `0x144dcb8e0` -- Rabbit PlayVanish body: plays vanish animation/effect when rabbit spot is collected.

### persistence (4)

- `persist_SnapshotStateToSave_144e20ec0` `0x144e20ec0` -- SnapshotStateToSave(sm,out): early return if byte[sm+0x1f1]!=0; else fills bInProgress=1, bWin=byte[sm+0x70], Remaining=i32[sm+0x78], Max=i32[sm+0x74], RabbitSpotName=table[byte[sm+0x1f3]] via 0x144d10460, bRabbitFound=byte[sm+0x1fc], rabbit records [sm+0x200]/count[+0x208] stride 0x20 -> {SpotName,MemoID,bFound}, bFamRoomDocumentsRead=byte[sm+0x211], bBarDrinkUsed=byte[sm+0x212], alcohol from [sm+0x218]/[+0x21c] or MainGameSubsystem player/bartender DrinkerStatus+0x340/+0x124, SoulAssignments via 0x144e1a3c0 -> 0x144e2de00 -> 0x144e2cc20.
- `persist_SaveProfile_144e06510` `0x144e06510` -- SaveProfile: calls SnapshotStateToSave at 0x144e06810, deep-copies snapshot into save+0x280 (BCS_SearchSaveState @0x280, size 0x50) via CopyAssign 0x144e04cb0 at 0x144e061c6, sets save version +0x28=19, calls WriteToSaveData 0x144e35e90 at 0x144e067b4.
- `persist_CopyAssign_144e04cb0` `0x144e04cb0` -- BCS_SearchSaveState copy-assign: deep-copies SearchState fields and arrays (0x10-stride soul assignments, 0x14-stride rabbit assignments) into destination.
- `persist_MoveAssign_144e04bc0` `0x144e04bc0` -- BCS_SearchSaveState move-assign: moves fields/arrays and clears source arrays.

### U10 game level asset CDO (1)

- `gla_cdo_144de6870` `0x144de6870` -- BCS_GameLevelDataAsset CDO/instance ctor (vtable 0x1479036f0): appends ChallengeSkipOptions at +0x40 with {5,400} (0x144de69d7) and {10,800} (0x144de6a10); writes bytes 08 07 03 09 at +0x60; defaults +0x28=1,+0x50=10,+0x54=2,+0x58=3,+0x5c=80,+0x90..+0xa8=0,+0x14c=0x46; descriptors 0x1478efd50 etc. Cooked game_levels.json carries 0 skip entries.

### U03 asset filter (1)

- `data_helper_144e06b10` `0x144e06b10` -- bIsEnabled asset filter for BCS_PlayerProgressSubsystem: class registration 0x144cfba40, ctor 0x144d11460 vtable 0x14790b3c0, slot85 0x14790b668 -> 0x144e0c060 -> 0x144e06b10; reads ASCII property 'bIsEnabled' @0x147392bc0 (xrefs 0x144e06c1b/0x144e06fac), StaticClass 0x144cff420, adds enabled assets via 0x144e03ff0.

Other helper anchors: `soul_helper_*`, `prog_helper_*`, `searchmode_helper_*`, `cmd_helper_*` in `functions` (role `helper`, `confirmed_pseudocode`/`confirmed_asm_decode`).

## 6. U01-U21 resolution

### U01 - CanResumeSearch / SearchResumed state semantics (confirmed, high)

```
CanResumeFromSave(sm):  p = get_progress(); save = p ? [p+0x3d8] : 0
  return save && i32[save+0x28] >= 7 && byte[save+0x280] != 0
SearchResumed(sm):      return sm && i32[sm+0x1f0] != 0
Start(sm, bIsWon, mode):
  byte[sm+0x70] = bIsWon; [sm+0xc8] = mode; ...; OnUpdateAlcohol(sm)
```

**Functions:** `cond_CanResumeSearch`, `cond_SearchResumed`, `searchmode_CanResumeFromSave_impl`, `searchmode_ResumeFromSave_impl`, `searchmode_Start_impl`, `searchmode_IsResumedFromSave_slot`, `persist_SnapshotStateToSave_144e20ec0`, `persist_SaveProfile_144e06510`

**Findings**

- cond_CanResumeSearch 0x144d909e0: ctx = 0x144d56780(); sm = 0x144d56dc0(ctx); return sm && 0x144e181a0(sm).
- CanResumeFromSave impl 0x144e181a0: p=0x144e1a2a0(); save=[p+0x3d8]; true iff save && i32[save+0x28] >= 7 && byte[save+0x280] != 0. save+0x28 is BCS_SaveGame SaveDataVersion (SaveProfile 0x144e06510 writes 19); save+0x280 is SearchState.bInProgress (agent-48 layout).
- cond_SearchResumed 0x144d92880 returns sm+0x1f0 != 0 (word +0x1f0; ResumeFromSave writes 0x0101 on success).
- ResumeFromSave impl 0x144e1e040 requires the same save gate, copies SearchState from save+0x280, restores sm+0x74/sm+0x78 from save+0x290/+0x28c, sets word[sm+0x1f0]=0x0101 and byte[sm+0x1f2]=1, calls Start(sm, save+0x281, 0), clears sm+0x1f1; second virtual vt+0x2e8 must be nonzero else rollback; on success copies byte[sm+0x211]<-save+0x2c8, byte[sm+0x212]<-save+0x2c9 and clears progress+0x41c/+0x1b7.
- Start impl 0x144e200f0 takes bIsWon (param2) -> sm+0x70, param3 -> sm+0xc8; handles reset-vs-resume flags and calls OnUpdateAlcohol 0x144e20da0.
- SnapshotStateToSave 0x144e20ec0 early-returns when byte[sm+0x1f1]!=0; otherwise writes bInProgress=1, bWin=byte[sm+0x70], Remaining=i32[sm+0x78], Max=i32[sm+0x74], rabbit spot/found/records, meal flags, alcohol and SoulAssignments into save+0x280 BCS_SearchSaveState (size 0x50).

**Vectors / checks**

```json
{
 "can_resume_gate": [
  {
   "save_ptr": 0,
   "result": false
  },
  {
   "save_ptr": "!=0",
   "save_version": 6,
   "flag_280": 1,
   "result": false
  },
  {
   "save_ptr": "!=0",
   "save_version": 7,
   "flag_280": 0,
   "result": false
  },
  {
   "save_ptr": "!=0",
   "save_version": 7,
   "flag_280": 1,
   "result": true
  }
 ],
 "resumed_flag_offset": "sm+0x1f0",
 "save_resume_flag_offset": "save+0x280",
 "save_version_offset": "save+0x28 (>=7, written 19)",
 "save_layout": "BCS_SaveGame 0x1478e05b0 66 entries/46 fields size 0x2d0; BCS_SearchSaveState 0x1478dd960 14 entries/12 fields size 0x50 at save+0x280",
 "helper_vectors": "agent-30 4 resume/reset vectors; agent-48 4 can_resume + 4 resume + 6 snapshot + 4 save_flow; agent-60 6 persist vectors"
}
```

**Blockers:** none.

**Next probe:** Validate save field offsets against a real GVAS save fixture if one becomes available (agent-48 follow-up).

**Evidence:** 0x144d909e0 cond_CanResumeSearch; 0x144e181a0 CanResumeFromSave; 0x144e1e040 ResumeFromSave; 0x144e200f0 Start; 0x144e20ec0 SnapshotStateToSave; 0x144e06510 SaveProfile; agent-48 p41_agent48_save_layout.json (53 vectors/225 assertions)

### U02 - Soul draw RNG, pass 1/pass 2, weighted pick, quest-flag-gated object filter (confirmed, high)

```
BuildSearchAssignments(this, out, param3):
  seed = { rand(), rand() }                 # 0x144e2a418, IAT rand 0x1468f2e28
  DrawSearchAssignments(this, out, param3, &seed)
DrawSearchAssignments:
  rng(): x = ([seed+4] * 0x0bb38435 + 0x3619636b) mod 2^32; [seed+4] = x
         f = float((x >> 9) | 0x3f800000) - 1.0f; return trunc(f * n)
  pass1: AppearOn bytes (obj+0x148/count+0x150, skip 0, dedupe) for modes accepted by param3
  pass2 (param3!=0): level bytes (+0x60/+0x68) nonzero, not pass1, deduped, forward Fisher-Yates
  per slot: roll = rng(100); A if roll < cap else B; A = grouped by u64 obj+0xf8 (weight=max member),
            B = weighted linear rng(sum max(0, weight))
  emit 12-byte records {byte flag; u64 spot_id}
```

**Functions:** `soul_BuildSearchAssignments_impl`, `soul_build_helper_144e2c080`, `soul_build_helper_144e27e50`, `soul_build_helper_144e291f0`, `soul_build_helper_144e29da0`, `soul_build_helper_144e32f80`, `soul_build_helper_144e30f80`, `soul_build_helper_144e33a40`, `soul_eligibility_144e2f600`, `soul_helper_144e2f820`, `soul_helper_144e319c0`, `soul_helper_144e309d0`, `soul_helper_144e336b0`, `soul_helper_144e2cf00`

**Findings**

- BuildSearchAssignments 0x144e2a3f0 seeds both dwords of local seed pair [rsp+0x90]/[rsp+0x94] with one CRT rand() call (IAT 0x1468f2e28) at 0x144e2a418, then calls DrawSearchAssignments 0x144e2c080(this, out, param3, &seed) at 0x144e2a43e. srand is seeded elsewhere via FixedSeed/QPC chain 0x144468878 (srand IAT 0x1468f2e40).
- Build setup: previous assignment at this+0x190 AddRef 0x141402360, new assignment 0x144e291f0(this,0,0x40,0) stored at this+0x190; global BSS byte 0x1489189c0 guards optional init 0x14141a2a0; reset container this+0x140 via 0x144c6a610/0x1411400d0/0x141151160; pass loop1 0x144e27e50(this+0x140,0,&pair,0) over out records; loop2 refreshes 0x144e29da0 when this+0x3c0==0 or byte[this+0x3c1]!=DemoBuild(); resolves IDs through map this+0x320 via 0x144c67fe0; builds mapping 0x144e30f80(this,this+0x190,&mapped,0); 0x144e33a40(this,prev); frees mapped 0x1411c4430; releases prev 0x1414d0a20.
- LCG in 0x144e2c080 (step at 0x144e2c9a8/6a9/9a8 etc): only dword [seed+4] evolves: new = (old * 0x0bb38435 + 0x3619636b) mod 2^32. Fraction at 0x144e2c9bd: float((new >> 9) | 0x3f800000) - 1.0f (in [0,1)). index = trunc(frac * n).
- Draw inputs: progress/level from [progress+0x19c]/phase [progress+0x274]/level data; pass 1 filters AppearOn objects by mode obj+0x100: param3==0 accepts modes 1,2 (rejects 0,3); param3!=0 accepts modes 0,2 (rejects 1,3). Distinct nonzero bytes at ptr obj+0x148/count obj+0x150 preserve first-occurrence order; 1 value consumes no RNG, >=2 consume one LCG index.
- Pass 2 (param3!=0 only): level byte list ptr+0x60/count +0x68, nonzero, not from pass1, deduped, then forward Fisher-Yates j = i + rng(n - i); limit = min(+0x58, n) clamped >=0; cap = clamp(+0x5c, 0, 100).
- Eligibility 0x144e2f600 gates: obj+0x30 enabled; uniqueness obj+0x3c!=1 rejects acquired count>0; min level obj+0x108; allowed stages obj+0x110/+0x118; min phase obj+0x120; every RequiredSoulIDs obj+0x128/+0x130 acquired count>=1 in this+0x78; flag obj+0x138 via 0x144e0bdb0; final-level flag 0x144e0c540 -> requires obj+0x198==0.
- Weighted object selection per slot: candidate A category 0 (obj+0x140==0), no AppearOn list, weight obj+0xf4>0, mode 0/2, eligible; candidate B category 1 likewise. roll = rng(100); roll < cap takes A if nonempty else B; else B if nonempty else A. Category A pick 0x144e2f820 groups by nonzero group_key u64 obj+0xf8 (0 = own group), group weight = MAX member weight, draws group rng(sum group weights) then member rng(member_count). Category B weighted linear over max(0,weight): rng(sum weights). Output record 12 B {byte flag+0, u64 spot_id+4} into out TArray (ptr+0, count+8).
- Quest/flag-gated object filter: obj+0x124 branch calls 0x144dcdac0/0x14115d520 (not yet vectorized; see blockers).

**Vectors / checks**

```json
{
 "rng_step": "(state * 0x0bb38435 + 0x3619636b) mod 2^32",
 "fraction_formula": "float((state>>9)|0x3f800000) - 1.0f",
 "index_formula": "int(fraction * n)",
 "output_record_bytes": 12,
 "output_array_capacity": 64,
 "helper_vectors": "agent-13 32 draw vectors + 4 pytest; agent-30 128 vectors/444 assertions include 0x144e2c080 draw and 0x144e2f600 gate; agent-18 lease pipeline 259 vectors.",
 "enum_asset_weights": "54 cooked souls carry DrawWeight values 10/5/15/20 (asset-side); consumer is 0x144e2c080 weighted pick."
}
```

**Blockers**

- Eligibility branch obj+0x124 (calls 0x144dcdac0 / 0x14115d520) is not vectorized; flagged P in p06 agent-1 rules (C02).
- Seed value source (rand()/QPC/FixedSeed config lever) is runtime-dependent and not executed end-to-end; static chain to srand xref 0x144468878 is confirmed.

**Next probe:** Vectorize the obj+0x124 challenge-gate branch of 0x144e2f600 (0x144dcdac0/0x14115d520). Optionally emulate FixedSeed path 0x144468878 under Unicorn to pin the srand seed for a known config.

**Evidence:** 0x144e2a3f0; 0x144e2a418 rand call; 0x144e2c080; 0x144e2c9a8 LCG; 0x144e2f600; 0x144e2f820; 0x144e30f80; 0x144e33a40; agent-13 p41 build/draw report; agent-30 p41_agent30_emu_vectors.json

### U03 - Interact-point/soul asset mapping, AppearOn default, fixed-spot wiring (partial, medium)

**Functions:** `soul_build_helper_144e2c080`, `soul_eligibility_144e2f600`, `searchmode_ActivateInteractPoints_impl`, `searchmode_ActivateInteractPointsByWin_impl`, `searchmode_ActivateInteractPointsByLose_impl`, `data_helper_144e06b10`, `soul_GetAssignedSoul_impl`, `soul_MakeInteractPointData_impl`

**Findings**

- 14 interact-point assets with distinct spot IDs: BackRoomDoor, BarPainting, BookPile, DoorToBar, DoorToToilet, FamRoomDocuments, FamRoomDoorInside, FamRoomMemo, FamRoomPainting, KeyItemSpot00, KeyItemSpot01, SpecialPoint00, Stool, ToiletPainting (interact_points.json).
- Explicit AppearOn only BookPile = Win; AppearOn = Lose only Ice01-Ice03. Omitted AppearOn enters ordinary pass-2 (mode value 0/2 accepted, not Lose); draw skips value 0 and dedupes nonzero bytes.
- bGuaranteedWhenAvailable on Gold01, Silver01, Ice01-Ice03; FixedSpotCandidates Gold01/Silver01 -> WallMirror, Ice01-Ice03 -> ToiletMirror; AcquireScript only Gold01 (CS_Search_GetKey_Gold) and Silver01 (CS_Search_GetKey_Silver); Category enum name on 43 assets.
- Activation entry points: ActivateInteractPoints 0x144e15480, ByWin 0x144e16190, ByLose 0x144e15ce0; soul assignment records resolve through 0x144e30f80 -> MakeInteractPointData 0x144e2ee00 (reward TArray at actor+0x378/count+0x380).
- bIsEnabled filter 0x144e06b10 reads reflected ASCII property bIsEnabled (0x147392bc0) on PlayerProgress assets and adds enabled assets via 0x144e03ff0.

**Vectors / checks**

```json
{
 "stage_byte_0x100": {
  "0": "always",
  "1": "toggled by param_3",
  "2": "always",
  "other": "skip"
 },
 "appearon_skip_value": 0,
 "interact_point_assets": 14,
 "soul_assets": 54,
 "agent_48_u03_vectors": "3 vectors (14 spots, BookPile Win, fixed-spot mapping)"
}
```

**Blockers**

- Numeric backing values of EBCS_SoulCategory / EBCS_SoulSearchResult / EBCS_SearchModeInteractPointID are not present in cooked JSON; enum names verified only.
- Fixed-spot exact-name wiring is asset-driven and not reducible to native code beyond the assignment/draw tables.

**Next probe:** Recover enum numeric backing from exe enum metadata or a runtime capture (agent-48 handoff).

**Evidence:** 0x144e2c080; 0x144e2f600; 0x144e15480; 0x144e16190; 0x144e15ce0; 0x144e06b10 bIsEnabled; analysis/gameplay/extracted/data/interact_points.json; analysis/gameplay/extracted/data/souls.json; agent-48 p41_agent48_save_layout.json

### U04 - RequiredSoulIDs, special-drink multiplier, eligibility, acquire (partial, high)

**Functions:** `soul_eligibility_144e2f600`, `soul_CanAcquireSoul_impl`, `soul_GetEffectiveRequiredCoin_impl`, `soul_GetSpecialDrinkRateMultiplier_impl`, `soul_IsSoulAcquired_impl`, `soul_AcquireSoul_impl`, `soul_helper_144e2dc40`, `soul_helper_144e36370`, `soul_helper_144e31de0`, `soul_helper_144e32490`, `prog_helper_144e12810`, `prog_helper_144e12820`, `soul_helper_144e0c900`, `soul_helper_144e136c0`, `soul_helper_144df29e0`

**Findings**

- GetEffectiveRequiredCoin 0x144e2d9e0: mult = f32[0x144e0ab30(progress)+0x40] or 1.0f fallback at 0x146926338 if non-finite/negative; base = max(0, i32[soul+0xf0]); result = clamp(floor(double(base) * double(mult)), 0, INT_MAX) (roundpd, INT_MAX const 0x14695a190). No float ops exist in the soul state pipeline besides this and 0x144e2d9e0.
- Eligibility 0x144e2f600: soul+0x30 enabled; unless soul+0x3c==1, acquired count>0 rejects; min level +0x108; stage list +0x110/+0x118; min phase +0x120; every RequiredSoulIDs entry (+0x128/+0x130) must have acquired count>=1 in this+0x78 via 0x1418274d0; optional rabbit-memo ID +0x138 gated by 0x144e0bdb0 in non-challenge mode; final-level flag 0x144e0c540 requires obj+0x198==0; obj+0x124 challenge-gate branch deferred.
- CanAcquireSoul 0x144e2a6d0: false if soul null or byte[soul+0x30]==0; unless soul+0x3c==1 false if count>0; compares PlayerProgress coins [+0x238] >= effective required coin 0x144e2d9e0(soul).
- AcquireSoul 0x144e293e0: FindSoulByID 0x144e2d440; enable +0x30; category +0x3c!=1 rejects count>0; category 1 skips; progress 0x144e2dc40 non-null; required coin; require coins >= required; deduct via 0x144e12810 when required>0; increment count map; append recent list 0x144e31de0 (cap 5); append spawn list this+0x108 unless gate 0x144e36370(soul+0x1d8) true; broadcast SOUL_GET FName 0x14793d270 via 0x142302eb0; state update 0x144e32490; progress hook 0x144e06500; optional key-item grant 0x144e2e240.
- Spawn gate 0x144e36370: true when |f32-1|<=eps, dwords +4/+8/+0xc==0, +0x10<=0 and +0x30==0; nonzero +4 forces false.
- GetSpecialDrinkRateMultiplier 0x144e2e120: sparse map keyed by drink at +0x2c8 entries (buckets +0x310/+0x300/+0x308, counts +0x2d0/+0x2fc), default 1.0f; base value in 0x144e0ab30(progress)+0x40 is what 0x144e2d9e0 reads.

**Vectors / checks**

```json
{
 "effective_required_coin": "clamp(floor(max(0, soul+0xf0) * mult), 0, INT_MAX)",
 "default_multiplier_f32": 1.0,
 "default_multiplier_hex": "0000803f at 0x146926338",
 "coins_offset": "progress+0x238",
 "base_required_offset": "soul+0xf0",
 "soul_acquire_vectors": "agent-30 emulates AcquireSoul early-outs/deduct/count/recent/spawn (128 vectors/444 assertions); agent-23 14 pytest; agent-18 lease 259 vectors."
}
```

**Blockers**

- Eligibility challenge-mode branch obj+0x124 (calls 0x144dcdac0/0x14115d520) is not vectorized ([P]); tracked as p06 C02.
- Which drinks populate map +0x2c8 and their multiplier values is asset/BP-side (cooked DataAssets); exe supplies lookup+default only.

**Next probe:** Vectorize 0x144e2f600 obj+0x124 branch; harvest drink multiplier assets from cooked data.

**Evidence:** 0x144e2f600; 0x144e2a6d0; 0x144e2d9e0; 0x144e2e120; 0x144e293e0; 0x144e36370; agent-30 p41_agent30_emu.py; agent-23 p06 U10/U15 report

### U05 - Rabbit search actor: live memo vs profile memo flag, repeatable +50 coin reward (confirmed, high)

**Functions:** `cond_RabbitHasMemo`, `cond_RabbitMemoAcquired`, `cmd_MarkRabbitMemoAcquired`, `cmd_ShowRabbitMemo`, `searchmode_IsRabbitFoundInSearch_slot`, `searchmode_GetActiveRabbitSpot_slot`, `search_144e1a340`, `prog_144e0bdb0`, `prog_144e0d9c0`, `searchmode_IsRabbitFoundInSearch_slot`, `persist_SnapshotStateToSave_144e20ec0`

**Findings**

- Two distinct predicates: cond_RabbitHasMemo 0x144d92640 (live record scan: weak rec+0x14 matches rabbit, byte[rec+0x1c]==0, returns qword[rec+4]; 0 if none) vs cond_RabbitMemoAcquired 0x144d92700 (persistent profile flag via 0x144e0bdb0(progress, Memo000)).
- Profile flag fields (agent-48): BCS_SaveGame bHasAcquiredRabbitMemo +0x17d, AcquiredTipIDs TArray +0x180/+0x188; FName Memo000 global 0x148b00408 (literal 0x14792c3b8), alias RabbitMemo 0x148b00400 (literal 0x14792c340). HasTipOrMemoImpl 0x144e0bdb0 returns true if key in list or key==Memo000/RabbitMemo and (legacy bool +0x17d or either alias present).
- MarkTipAcquiredImpl 0x144e0dc30 canonicalizes RabbitMemo->Memo000, rejects if present, appends and calls NotifyTipAcquiredOnce 0x144e0d290 (sets progress+0x41a and broadcasts progress+0xb0). MarkRabbitMemoAcquiredImpl 0x144e0d9c0 appends Memo000 the same way. Command cmd_MarkRabbitMemoAcquired 0x144d73100 routes to 0x144e0d9c0.
- cond_RabbitHasMemo helper 0x144e1a340 scans sm+0x200/count+0x208 stride 0x20; IsRabbitFoundInSearch 0x144d23cf0 returns [sm+0x1fc]; GetActiveRabbitSpot 0x144d1e240 returns [sm+0x1f3].
- EventScript CS_Search_Rabbit (tree sha 6ef0373cbcde55363294ef7d626fedf129f2c8ce87f715fe7d13b67f81d9e2d2): TROPHY_32, PlaySE TrickCardVanish, CallFunction PlayVanish, WAIT 0.7, ShowCoinPanel, WAIT 0.4, AddCoin 50, WAIT 1, HideCoinPanel, IF ChallengeMode negate AND RabbitHasMemo -> ShowBlackBelt SYS_BAR_DISCOVERYUSAGI, WAIT 2, PlaySE Memo_Open, ShowRabbitMemo. AddCoin 50 is unconditional every execution (no already-paid flag in script); only memo popup is gated.
- Command cmd_ShowRabbitMemo 0x144d74860 stores memo data at cmd+0xf0, calls 0x144e36e10, copies payloads via 0x144e36ab0 -> cmd+0x98 and 0x144e36850 -> cmd+0xa8, then 0x144d8b940(cmd).

**Vectors / checks**

```json
{
 "rabbit_has_memo": "scan sm+0x200 stride 0x20; weak rec+0x14 match; byte[rec+0x1c]==0; return qword[rec+4]",
 "rabbit_memo_acquired": "0x144e0bdb0(progress, Memo000) over save+0x180 list or legacy +0x17d",
 "reward_coin": "+50 every CS_Search_Rabbit execution",
 "helper_vectors": "agent-48 10 tips + 1 u05_rabbit + 3 cs_event_060 vectors; agent-30 emulates 0x144e2e240/0x144e1b8d0 etc."
}
```

**Blockers**

- Blueprint-side once-per-rabbit presentation/reward detail remains partial ([P]); the script itself has no once-per-rabbit guard, so the port must not tie AddCoin(50) to the one-time profile memo flag.

**Next probe:** Confirm BP_InteractObject_Rabbit reward execution path in agent-2 K2 dump; no native gate exists.

**Evidence:** 0x144d92640; 0x144d92700; 0x144d73100; 0x144d74860; 0x144e0bdb0; 0x144e0d9c0; 0x144e0bda0 thunk; 0x148b00400; 0x148b00408; 0x144d23cf0; 0x144d1e240; agent-48 save layout + persistence report

### U06 - SetFamInRoom / SetPlayerInFamRoom serialized flag bytes and state offsets (confirmed, high)

**Functions:** `cmd_SetFamInRoom`, `cmd_SetPlayerInFamRoom`, `cond_FamInRoom`, `prog_144e12aa0`, `prog_144e06500`, `search_144e200d0`, `prog_144e0c520`

**Findings**

- Both commands read their flag from serialized property byte [cmd+0x98] (absent property defaults to 0/false), not from a hardcoded literal. Cooked script instances were checked by agent-45: SetFamInRoom appears propertyless 3 times and true 2 times; SetPlayerInFamRoom propertyless 2 times and true 1 time.
- cmd_SetFamInRoom 0x144d73c80 -> 0x144e12aa0(progress, flag): if byte[progress+0x25c]==flag return; write byte; if byte[progress+0x41a]==0 set 1 and broadcast 0x142302eb0(progress+0xb0,&{1}); then 0x144e06500(progress).
- cond_FamInRoom 0x144d914e0 -> getter 0x144e0c520: movzx eax,byte [rcx+0x25c]; ret. Ctor 0x144d73c50 writes default 0.
- cmd_SetPlayerInFamRoom 0x144d74720 -> 0x144e200d0(sm, byte[cmd+0x98]): mov byte [rcx+0x210],dl; ret. Ctor 0x144d746f0 writes default 0; eval entry 0x144d74720.
- Cmd_SetFamRoomDocumentsRead also writes sm+0x211 (snapshotted to save+0x2c8).

**Vectors / checks**

```json
{
 "command_flag_byte": "cmd+0x98 in both commands",
 "fam_in_room_getter": "byte[progress+0x25c] via 0x144e0c520",
 "player_in_fam_room_offset": "byte[sm+0x210] via 0x144e200d0",
 "script_occurrences": {
  "SetFamInRoom": {
   "propertyless": 3,
   "true": 2
  },
  "SetPlayerInFamRoom": {
   "propertyless": 2,
   "true": 1
  }
 }
}
```

**Blockers:** none.

**Evidence:** 0x144d73c80; 0x144d74720; 0x144d914e0; 0x144e12aa0; 0x144e200d0; 0x144e0c520; agent-45 script property tables

### U07 - IMC input modifier magnitudes for search controls (blocker, none)

**Functions:** (none; asset/blocker item)

**Findings**

- No exe-native semantics: input mapping context modifiers live in cooked Input assets/Blueprints (UInputMappingContext / UInputModifierScalar etc.). p41 located no exe function that encodes modifier magnitudes.
- agent-45 decoded search EventScripts and found no IMC values there; search_mode.json lists input_imc_search (b10) as an asset reference only. Agent-50/UI slices did not deliver decoded modifier values either.

**Vectors / checks**

```json
{}
```

**Blockers**

- IMC modifier scalars/semantics are undecoded cooked input asset payload; zero vectors, no invented numbers.

**Next probe:** Decode the cooked Input Mapping Context asset referenced by input_imc_search and extract UInputModifier records (scalar/deadzone/negate/swizzle) from IoStore export data; validate against exe mapping evaluation.

**Evidence:** analysis/gameplay/search_mode.json input_imc_search (b10) reference; exe excludes IMC data

### U08 - Search targeting pipeline: Trace, BasicFilter, InteractSide, Occluded, SortByDistance, front-yaw (partial, medium)

```
DT_TargetPreset_Interact pipeline:
  Trace(sphere r=5, len=100, src_offset=(0,0,80), NoCollision, complex)
    -> ActorClass filter (BP_InteractObjectReward | BP_InteractObject_Rabbit)
    -> InteractSide (side tag + front half-plane via dot2D>0, yaw offset +0x2e4)
    -> Occluded (trace channel 3, <=32 iterations, ignore ShapeComponents)
    -> SortByDistance (squared dist; ascending if +0x28 bit1 else descending)
```

**Functions:** `targeting_Trace_Execute_144c77b30`, `targeting_BasicFilter_Execute_144c776c0`, `targeting_BasicFilter_Prep_144c7ba90`, `targeting_SortByDistance_GetScore_144c7a990`, `targeting_SortByDistance_Execute_144c77be0`, `targeting_InteractSide_Filter_144dcd460`, `targeting_Occluded_Filter_144dcd600`, `targeting_InteractSide_ctor_144d31740`, `targeting_Occluded_ctor_144d31770`, `targeting_FrontYaw_144dc94a0`

**Findings**

- DT_TargetPreset_Interact executes five tasks in order: Trace -> ActorClass(BasicFilter) -> InteractSide -> Occluded -> SortByDistance.
- Trace task (class TargetingSelectionTask_Trace, vtable 0x14781fc88 slot85 0x144c77b30, static 0x144c71d50, ctor 0x144c74d90, size 0x178): ctor defaults mode +0x28=0 Line, channel +0x29=0, profile +0x2c=0, +0x38=10.0f, +0x60=10.0f, box +0x88/+0xb0/+0xd8=10.0f, rot +0x100 zero, length +0x118=10.0f, source offset +0x140 zero, explicit dir +0x158 zero, flags +0x170=(old&0xf2)|2. Preset instances a sphere radius 5 swept 100 forward from source offset (0,0,80), CollisionProfileName NoCollision forcing channel branch, bComplexTrace=true, bIgnoreSourceActor=true. Execute resolves state rec 0x144c7a0e0(handle), checks active flag&1 and task match 0x144c7a2e0, sets state+4=2, runs complex path 0x144c78390 or legacy 0x144c79480; results dedupe weak at +0xb8 stride 0x108; ActorClass task keeps required class chain BP_InteractObjectReward / BP_InteractObject_Rabbit, ignored list empty.
- BasicFilter slot85 0x144c776c0 walks candidate results backward and removes entries where filter slot87 returns true; ignored list wins over deny list; empty deny accepts all; returns required_count>0 when no match. BasicFilter Prepare/shared slot84 0x144c7ba90 is used at vtable slot84 of 0x14781f2f0/0x14781fc88/0x147931d68/0x147932080.
- InteractSide slot87 0x144dcd460: resolves obj 0x142843b30(candidate+0xb8) class 0x144d042a0, actor 0x1424009c0, map lookup actor+0x9e8 via 0x144d061c0 entry+0x210 vs obj+0x2e8; keeps candidate if side byte differs from subsystem tag (+0x210) else requires !0x144dc94a0(obj,&pos) using rec 0x144c7a260 and loc/pos fallback.
- FrontYaw 0x144dc94a0: if byte[rcx+0x2e0]==0 return 1; owner loc [rcx+0x1b8]+0x210/0x220; delta epsilon ~1e-4; heading from +0x1d8 via 0x142398d10; add yaw offset f32 +0x2e4; normalize 2D 0x141260e10; return dot2D > 0. 'Front half-plane' is the semantic label inferred from geometry; field names inferred.
- Occluded slot87 0x144dcd600: word+0x28=0x0103 via ctor 0x144d31770 (trace channel 3 + flags); early out if candidate+0xad&2; source/target points from [loc+0x1b8]+0x210 plus offsets +0x30..+0x40 vs candidate +0x28..+0x38 or weak +0xd8 via 0x142cca750; trace 0x14262b360 up to 32 iterations adding ShapeComponent hits to ignore list via 0x142619690; miss/loop-end 0, match/log paths 1.
- SortByDistance slot87 score 0x144c7a990: squared 3D distance normalized, double factor +1.0 @0x146926398 or -1.0 @0x14693f1e8 applied into score +0x100; byte+0x28 bit1 selects ascending helpers 0x144c75040/0x144c75cf0 so element 0 is nearest; slot85 Execute 0x144c77be0 sorts (static 0x144c71c70, ctor 0x144c74be0).
- Blueprint K2 consumer GA_SearchMode_Player_SearchInteractObject (agent-2): PerformTargetingRequest -> OnTargetReady -> GetTargetingResultsActors -> Array_Get(0) -> cast BCS_InteractObject -> CurrentInteractableObject -> StartFocus; empty result clears focus/retargets; cast failure keeps previous.

**Vectors / checks**

```json
{
 "pipeline_order": [
  "Trace",
  "ActorClass",
  "InteractSide",
  "Occluded",
  "SortByDistance"
 ],
 "trace_preset": {
  "shape": "sphere",
  "radius": 5.0,
  "length": 100.0,
  "source_offset": [
   0,
   0,
   80
  ],
  "profile": "NoCollision",
  "complex": true,
  "ignore_source": true
 },
 "front_yaw_formula": "2D dot(normalize(owner_heading + yaw_offset), normalize(owner_loc - target_loc)) > 0",
 "occlusion_trace_channel": 3,
 "occlusion_max_iterations": 32,
 "sort_default": "ascending (nearest first)",
 "helper_vectors": "agent-12 25 pytest + self-test ALL PASS + 36 exe checks; agent-50 bytefacts vtables; agent-60 vectors"
}
```

**Blockers**

- Semantic labels for Trace/InteractSide/Occluded/FrontYaw fields are inferred from geometry and vtable/descriptor context; exact UPROPERTY display names for some offsets are not decoded.
- No live gameplay trace capture was executed; all vectors are static/emulated.

**Next probe:** Map remaining targeting UPROPERTY names from reflected descriptors to replace inferred labels; capture one runtime targeting call if a playable fixture is available.

**Evidence:** 0x14781fc88[85]=0x144c77b30; 0x14781f2f0[85]=0x144c77be0; 0x14781f2f0[87]=0x144c7a990; 0x147931d68[87]=0x144dcd460; 0x147932080[87]=0x144dcd600; 0x144dc94a0 front-yaw; agent-12 p41 targeting report (25 pytest)

### U09 - Search availability counter: OnUpdateAlcohol, ReduceSearchCount, ForceEndSearch (confirmed, high)

```
OnUpdateAlcohol(sm):            # body 0x144e20da0, thunk 0x144e1b430
  if (sm+0x1f2 != 0 || sm+0x213 != 0 || !component) return
  G = 0x144e03a70()
  n = idiv(alcohol_widget[G+0x124], denom[G+0x208]) + 1   # signed trunc toward zero
  n = clamp(n, 1, max(1, max_count[G+0x204]))
  sm+0x74 = max; sm+0x78 = n; broadcast +0x90/+0x80 on change
ReduceSearchCount(sm):
  if (sm+0x159) { sm+0x159 = 0; return }
  --i32[sm+0x78]; broadcast sm+0x80; 0x144e06500(progress)
ForceEndSearch(sm):
  if (i32[sm+0x78] <= 0) return; i32[sm+0x78] = 0; broadcast +0x80, +0xa0; 0x144e06500(progress)
```

**Functions:** `searchmode_OnUpdateAlcohol_impl`, `searchmode_helper_144e20da0`, `searchmode_helper_144e03a70`, `searchmode_ReduceSearchCount_impl`, `searchmode_IsCanSearch_slot`, `searchmode_SkipNextSearchCostReduction_impl`, `searchmode_IsSkippingNextSearchCostReduction_slot`, `searchmode_ForceEndSearch_impl`, `searchmode_Start_impl`, `prog_144e06500`

**Findings**

- searchmode_OnUpdateAlcohol_impl 0x144e1b430 is a 1-instruction thunk jmp 0x144e20da0 (body searchmode_helper_144e20da0).
- OnUpdateAlcohol body: gated sm+0x1f2==0 && sm+0x213==0 and component valid; G=0x144e03a70(); count = clamp((alcohol_widget[G+0x124] idiv denom[G+0x208]) + 1, 1, max(1, max[G+0x204])); signed idiv truncates toward zero (e.g. -7 -> 1); writes sm+0x74 (max) and sm+0x78 (current); broadcasts old/new on sm+0x90 then sm+0x80 on change.
- DA_MainGameRule values (a60/agent-1): MaxSearchAvailableCount=4, SearchAvailableCountDenominator=5.
- ReduceSearchCount 0x144e1b8d0: if byte[sm+0x159]!=0 clear flag and return (skip once, set by SkipNextSearchCostReduction 0x144e200e0); else --i32[sm+0x78] with NO lower clamp (0 -> -1), broadcast sm+0x80 {old,new}, tail 0x144e06500(progress).
- ForceEndSearch 0x144e1a020: if count<=0 return; store 0; broadcast sm+0x80 and sm+0xa0 {old,0}; tail 0x144e06500(progress).
- IsCanSearch slot 0x144d23670 tests count > 0. IsSkippingNextSearchCostReduction slot 0x144d240f0 reads byte sm+0x159.
- Save-load clamped count behavior: ReadFromSaveData 0x144e31ec0 resets/clamps save search counters; ResumeFromSave restores sm+0x74/sm+0x78 from save+0x290/+0x28c.

**Vectors / checks**

```json
{
 "on_update_alcohol_formula": "clamp(idiv(alcohol_0x124, denom_0x208) + 1, 1, max(1, max_0x204))",
 "max_search_count": 4,
 "denominator": 5,
 "reduce_no_lower_clamp": "0 -> -1",
 "force_end_broadcasts": [
  "sm+0x80",
  "sm+0xa0"
 ],
 "helper_vectors": "agent-30 128 vectors/444 assertions across 18 functions incl. OnUpdateAlcohol/ReduceSearchCount/ForceEndSearch; agent-60 u09=15 vectors; agent-48 4 reduce + 3 force_end."
}
```

**Blockers:** none.

**Evidence:** 0x144e1b430 thunk -> 0x144e20da0; 0x144e1b8d0; 0x144e1a020; 0x144d23670; 0x144e200e0; agent-30 p41_agent30_emu.py; agent-60 p41_agent60_vectors.json u09=15; agent-48 persistence report U01/U09

### U10 - Challenge skip rounds: ctor 400/800 costs, gate, advance mutation, command (confirmed, high)

```
GameLevelDataAsset ctor:
  ChallengeSkipOptions(+0x40) = [{Count:5, Cost:400}, {Count:10, Cost:800}]
CanAdvanceChallenge(progress, key):           # 0x144e08170
  !DemoBuild && data && [data+0x120] > 1 && [progress+0x19c] == [data+0x120]
  && cost = GetSkipCost(progress, key) >= 0 && rec+0x90 != 0
  && win + key >= key && coins[progress+0x238] >= cost
  && i32[rec+0xa8] > 0 && win + key <= rec+0xa8
AdvanceChallengeRounds(progress, n, cost):    # 0x144e13590
  coins -= cost; broadcast +0x40; SetCurrentLevelWinCount(+0x274, win+n)
  byte[+0x1a0] = (round % 10 == 0); [+0x1dc] = 0; [+0x1e0] = 0; TouchProgress(+0x41a)
Command Execute 0x144d72570: sm=..., n=[cmd+0x98]; Advance(sm,n,GetSkipCost(sm,n)); return false
```

**Functions:** `cmd_AdvanceChallengeRounds`, `cmd_helper_144d724b0`, `cmd_helper_144d72540`, `cond_ChallengeCanAdvance5`, `cond_ChallengeCanAdvance10`, `cond_ChallengeMode`, `cond_CurrentRound`, `prog_144e0a690`, `prog_144e13590`, `prog_144e08170`, `prog_144e0c540`, `gla_cdo_144de6870`, `prog_helper_144e12a30`, `prog_helper_144e0d290`

**Findings**

- ChallengeSkipOptions is a native TArray<BCS_ChallengeSkipOption> at +0x40 of UBCS_GameLevelDataAsset. Instance/CDO ctor 0x144de6870 (vtable 0x1479036f0, class thunk 0x144d0e230, getter 0x144d0c0f0) appends two 8-byte records via 0x14113f360: at 0x144de69d7 {5, 400} and at 0x144de6a10 {10, 800} (instruction immediates; cooked game_levels.json has 0 entries). Descriptor ChallengeSkipOptions at 0x1478efd50 offset 0x40.
- Ctor defaults: +0x28=1, +0x50=10, +0x54=2, +0x58=3, +0x5c=80, +0x90..+0xa8=0, +0x14c=0x46; bytes 08 07 03 09 at +0x60.
- GetSkipCost 0x144e0a690: scans {Count,Cost} pairs at level rec +0x40/count +0x48 stride 8; returns Cost for matching Count else -1.
- CanAdvanceChallenge 0x144e08170 (227 bytes): !DemoBuild && data && [data+0x120]>1 && CurrentGameLevel[progress+0x19c]==[data+0x120] && level rec && cost>=0 && rec+0x90!=0 && win_count+key>=key && coins[progress+0x238]>=cost && i32[rec+0xa8]>0 && win_count+key <= rec+0xa8. For key=5: coins>=400 and win<=93; key=10: coins>=800 and win<=88. Wrappers cond_ChallengeCanAdvance5 0x144d90be0 and cond_ChallengeCanAdvance10 0x144d90b70 call 0x144e08170(progress, 5|10).
- IsChallengeMode 0x144e0c540: !DemoBuild && data && [data+0x120]>1 && [progress+0x19c]==[data+0x120].
- AdvanceChallengeRounds 0x144e13590: deduct cost from coins, broadcast progress+0x40, set win count = win_count+key via 0x144e12a30 (writes +0x274, sets byte +0x1a0=(CurrentRound%10==0), broadcasts +0xb0), clears dword +0x1dc=0 and +0x1e0=0, calls 0x144e0d290 (sets/broadcasts progress+0x41a); returns 1/0.
- Command cmd_AdvanceChallengeRounds 0x144d72570: ctx=0x144d56740() (not 0x144d56780), sm=0x144d56d30(ctx), n=i32[cmd+0x98] (ctor 0x144d72540 writes default 5 and vtable 0x14785f288), eax=0x144e0a690(sm,n), 0x144e13590(sm,n,eax), ALWAYS returns false.
- cmd_AddCoin ctor 0x144d724b0 writes default dword 0 at cmd+0x98.

**Vectors / checks**

```json
{
 "skip_table": [
  {
   "count": 5,
   "cost": 400
  },
  {
   "count": 10,
   "cost": 800
  }
 ],
 "max_level": 5,
 "enable_flag": "level+0x90 != 0",
 "threshold_field": "level+0xa8 (win_count+key <= threshold)",
 "advance_side_effects": [
  "coins -= cost",
  "broadcast progress+0x40",
  "set +0x274",
  "+0x1a0=(round%10==0)",
  "clear +0x1dc/+0x1e0",
  "touch +0x41a"
 ],
 "helper_vectors": "agent-23 14 pytest + GLA ctor checks; agent-60 u10=28 vectors; agent-30 emulates 0x144e08170/0x144e13590/0x144e0a690; agent-48 save version 19."
}
```

**Blockers:** none.

**Evidence:** 0x144de6870 ctor skip pairs 0x144de69d7/0x144de6a10; 0x144e0a690; 0x144e08170; 0x144e13590; 0x144d72570; 0x144d72540; 0x144e0c540; agent-23 p06 U10/U15 report; agent-60 p41_agent60_findings.json u10

### U11 - Recall/escape special souls: SoulEnduresRecall, HasEscapeSpecialSoul, rule-side aggregation (partial, medium)

**Functions:** `cond_HasEscapeSpecialSoul`, `cond_SoulEnduresRecall`, `soul_GetSpecialDrinkRateMultiplier_impl`, `soul_HasKeyItem_impl`, `soul_GetAssignedSoul_impl`

**Findings**

- cond_SoulEnduresRecall 0x144d92950 builds FName KEY_GODDESS_FRAGMENT from UTF-16 literal 0x147939960 via 0x141304720 and calls soul HasKeyItem 0x144e2e7e0(entry,fname) (containment in owned-key TArray +0xc8/+0xd0; field label hypothesis). True iff KEY_GODDESS_FRAGMENT owned; KEY_SILVER+KEY_GOLD alone is false.
- cond_HasEscapeSpecialSoul 0x144d91a70: scans entry list; requires an entry with field +0x34 == 1 whose soul_ids are all acquired (count>0, via map +0x78). Empty list or field+0x34 != 1 entries do not satisfy.
- SelfDestructTrick and EscapeSpecialSouls occur once each as ASCII tokens in the exe (rule/data names in DA_MainGameRule); no native search-rule consumer beyond condition scans was located in p41 scope. CheckSkillItem is referenced by DA_MainGameRule (DA_SkillItemV2_0001).
- compute EffectiveRequiredCoin uses 0x144e0ab30(progress)+0x40 multiplier, the native hook most plausibly tied to special-drink/special-soul rate modifiers; special drink lookup table default 1.0f.

**Vectors / checks**

```json
{
 "soul_endures_recall": "owned key contains KEY_GODDESS_FRAGMENT (0x144e2e7e0 with FName built at 0x147939960)",
 "has_escape_special_soul": "exists entry with field +0x34 == 1 and all soul_ids acquired count > 0",
 "key_items_rule": "SoulEnduresRecall is true only for KEY_GODDESS_FRAGMENT, not for Silver+Gold",
 "helper_vectors": "agent-30 emulates HasEscapeSpecialSoul / SoulEnduresRecall / HasKeyItem; agent-45 script occurrence tables"
}
```

**Blockers**

- Aggregation semantics of SelfDestructTrick/EscapeSpecialSouls (additive vs multiplicative, stacking, CheckSkillItem) live in Blueprint/rule assets, not decoded to a native formula; no invented aggregation.
- Rule 0010 (DA_FamSkillItem_0010) is disabled/contentless; SYS_01RUL_10_00/01 absent from exe and cooked data; legacy DA_SkillItem_0006/7/8 are disabled placeholders (p59).

**Next probe:** Inspect DA_MainGameRule asset rows for SelfDestructTrick/EscapeSpecialSouls/CheckSkillItem and decode the consuming Blueprint (agent-2/44 follow-up).

**Evidence:** 0x144d91a70; 0x144d92950; 0x147939960 KEY_GODDESS_FRAGMENT literal; ASCII SelfDestructTrick count=1; ASCII EscapeSpecialSouls count=1; agent-30 vectors; agent-45 script evidence; p59 rule 0010 finding

### U12 - Blueprint reward interaction flow and CBS Kismet script runtime (partial, medium)

**Functions:** `condition_Bool_Evaluate_14448f650`, `condition_Random_Evaluate_14448f6a0`, `condition_ResultIndex_Evaluate_14448f730`, `condition_ResultIndex_ctor_144479600`, `condition_compare_14448d300`, `condition_GetResultIndex_144487810`, `command_GetCtx_144487040`, `command_If_Execute_14448e340`, `command_Case_Execute_14448e150`, `command_Switch_Execute_14448f070`, `command_Switch_slot85_14448e620`, `command_Switch_slot87_14448f030`

**Findings**

- Native CBS script runtime functions are now mapped: CBS_ScriptLibrary::RunScript UFunction 0x144482ca0 (218 insns, 898-byte pdata), CBS_ScriptInstance::Start 0x144484090, thunk 0x144481020 (jmp 0x144479830). 128 native lookup entries across 9 classes were verified name-for-name by agent-50 (CBS_Condition 3, CBS_Command 10, CBS_ExecutionContext 18, CBS_ScriptInstance 10, BCS_InteractObject 6, BCS_InteractObjectReward 8, BCS_InteractObject_Rabbit 4, BCS_SoulSubsystem 43, BCS_SearchModeSubsystem 26).
- CBS condition bodies: Bool 0x14448f650 returns byte[rcx+0x38]; Random 0x14448f6a0 calls rand() IAT 0x1468f2e28 and returns clamp(chance,0,1) > float(rand()&0x7fff)/32768; ResultIndex 0x14448f730 compares context [ctx+0x180] result index via op byte +0x38 and expected dword +0x3c through 0x14448d300 (ops 0..5 = ==, !=, <, <=, >, >=, else false).
- CBS command bodies: If 0x14448e340 evaluates subconditions +0x80/+0x88 via 0x144486ff0, guards context token [ctx+0x114] and status [ctx+0x110] in (3,4), then runs ThenCommands/ElseCommands (FNames 0x14755c360/0x14755c370) through 0x144486e60; Case 0x14448e150 resolves Commands 0x14755b250 and runs 0x144486e60; Switch 0x14448f070 evaluates cases via 0x14448e290 and stores selected case at +0x90, resolving SelectedCase 0x147560508; slot85 0x14448e620 clears cases; slot87 0x14448f030 resolves Cases 0x147560500 and compares arg == qword[result].
- Agent-2 Blueprint evidence: BP_InteractObjectReward On Confierm Reward -> OnEndedDelegate_Event grants only when RewardEffects nonempty, at least one valid effect, delegate fired, and bIsSpendSearchCost true; broadcasts Acquired, calls ReduceSearchCount, clears CanInteract after grant. Empty effect list leaves CanInteract true; invalid-only effects do not reject; spend=false yields rejected_broadcast + cleanup + CanInteract true.
- Agent-2 also found BP_InteractObjectReward does not grant from Interacted/OnConfirmReward directly; it binds each InteractPointData.RewardEffects[i].OnEndedDelegate to OnEndedDelegate_Event and calls Activate(); Bacchus.Event.InteractReward.Granted fires only from OnEndedDelegate_Event (@3440) gated by bIsSpendSearchCost.

**Vectors / checks**

```json
{
 "bool_eval": "byte[rcx+0x38]",
 "random_eval": "clamp(chance,0,1) > (rand() & 0x7fff) / 32768.0f",
 "result_index_ops": {
  "0": "a==b",
  "1": "a!=b",
  "2": "a<b",
  "3": "a<=b",
  "4": "a>b",
  "5": "a>=b",
  ">5": false
 },
 "bp_reward_flow": "RewardEffects nonempty + valid + delegate + bIsSpendSearchCost -> grant + ReduceSearchCount",
 "iostore_evidence": "422,890 B script evidence (agent-45), 126 decoded scripts, 6547 exports"
}
```

**Blockers**

- Generic Blueprint Kismet VM bytecode (non-CBS script graphs) is interpreted only through agent-2 decoded graph dumps; p41 did not reimplement a full Kismet VM.
- BP-side animation/UI calls (ShowCoinPanel, ShowDialogueForSearch, ShowChoiseWidget) are dispatched by name from EventScripts; their bodies remain BP assets, not native.

**Next probe:** Use agent-2 K2 dump + native RunScript 0x144482ca0 for a host-side script interpreter; decode remaining BP graph bodies called by EventScripts.

**Evidence:** 0x144482ca0; 0x144484090; 0x14448f650; 0x14448f6a0; 0x14448f730; 0x14448d300; 0x14448e340; 0x14448e150; 0x14448f070; 0x14755c360; 0x14755c370; 0x147560508; agent-2 p06 blueprint report; agent-45 p06_agent45_script_evidence.json

### U13 - Data_PlayerSearch PropertyBag (MoveSpeed, CameraRotationSpeedRate) and speed quantization (confirmed, high)

```
Data_PlayerSearch = BCS_SearchModeCharacterDataAsset:
  PropertyBag[0] MoveSpeed             Float 280.0f  native +0x680 (ctor default 150.0f)
  PropertyBag[1] CameraRotationSpeedRate Float 1.5f  native +0x688 (ctor default 1.0f)
  serialized payload @0x1e4: 00 05 00 00 8c 43 00 00 c0 3f
Character Recalc: MaxWalkSpeed = f32(f32(1.0f * MoveSpeed) * f32(percent * 0.01f))
Quantizer: clamp percent [50,130], step 10, interval<=0 -> 1
Look input: AddControllerYawInput(rate * X), pitch = -Y * rate  (IA_Look, BP_Player_Search)
```

**Functions:** `searchchar_DataAsset_StaticClass_144d07df0`, `searchchar_DataAsset_ctor_144dc2450`, `searchchar_Character_StaticClass_144d05700`, `searchchar_Character_ctor_144dc1f70`, `searchchar_BeginPlay_144dc2150`, `searchchar_Recalc_144dc20c0`, `searchchar_callback_144dc2400`, `searchchar_EndPlay_144dc23a0`, `searchchar_quantizer_144db7d20`

**Findings**

- Data_PlayerSearch is a BCS_SearchModeCharacterDataAsset (class size 0x259, vtable 0x14791b008, StaticClass 0x144d07df0) with a 2-entry InstancedPropertyBag and 10-byte serialized payload at 0x1e4: 00 05 00 00 8c 43 00 00 c0 3f. Package 502 B sha256 ff275bf960173879b232c58ffa893a9a8c462cb43449885429619b7e0b4861eb, manifest BLAKE3-160 b14cd4d362d0a3e1ede10b3fbcc27c5e8a3c1f1ec3de48ed6b34d63097d25357.
- Entry 1: MoveSpeed Float = 280.0f (0x438c0000) at reflected native offset +0x680 (descriptor 0x1478ef400); ctor 0x144dc2450 default 150.0f. Entry 2: CameraRotationSpeedRate Float = 1.5f (0x3fc00000) at +0x688 (descriptor 0x1478ef458); ctor default 1.0f.
- CameraRotationSpeedRate is NOT a camera Z position. BP_Player_Search IA_Look in agent-2 K2 applies AddControllerYawInput(rate*X) and pitch -Y*rate: it is an input look-sensitivity multiplier. Camera Z=65 comes from GameplayCamera_GEN_VARIABLE; max walk 105 is the CharMoveComp CDO default before BeginPlay.
- BCS_SearchModeCharacter class size 0x14a, vtable 0x14790b990, StaticClass 0x144d05700, ctor 0x144dc1f70 sets +0x688=1.0f multiplier, +0x69c=1.0f rate, +0x698=0 base snapshot, +0x6a0=0 delegate. BeginPlay 0x144dc2150 (slot111) initializes speed; EndPlay 0x144dc23a0 (slot112) unbinds/restores; callback 0x144dc2400; Recalc 0x144dc20c0 computes f32(f32(1.0f*MoveSpeed)*f32(percent*0.01f)).
- Quantizer 0x144db7d20: defaults min=50, max=130, interval=10; interval<=0 treated as 1; clamps and steps percent.

**Vectors / checks**

```json
{
 "property_bag": [
  {
   "name": "MoveSpeed",
   "type": "Float",
   "asset": 280.0,
   "hex": "438c0000",
   "native_offset": "DataAsset+0x680",
   "ctor_default": 150.0
  },
  {
   "name": "CameraRotationSpeedRate",
   "type": "Float",
   "asset": 1.5,
   "hex": "3fc00000",
   "native_offset": "DataAsset+0x688",
   "ctor_default": 1.0
  }
 ],
 "quantizer": {
  "inputs": [
   -100,
   50,
   54,
   55,
   60,
   105,
   125,
   130,
   999
  ],
  "outputs": [
   50,
   50,
   50,
   60,
   60,
   110,
   130,
   130,
   130
  ]
 },
 "f32_bits": [
  {
   "move_speed": 280,
   "percent": 100,
   "result": 280.0,
   "bits": "438c0000"
  },
  {
   "move_speed": 280,
   "percent": 60,
   "result": 167.99998474121094,
   "bits": "4327ffff"
  },
  {
   "move_speed": 150,
   "percent": 60,
   "result": 90.0,
   "bits": "42b3ffff"
  }
 ],
 "raw_payload_hex": "000500008c430000c03f",
 "helper_vectors": "agent-55 23 vectors + 8 pytest; agent-2 K2 graph evidence; agent-50 descriptors"
}
```

**Blockers:** none.

**Evidence:** 0x144dc2450 ctor descriptors 0x1478ef400/0x1478ef458; 0x144dc1f70; 0x144dc2150; 0x144dc20c0; 0x144dc23a0; 0x144db7d20; Data_PlayerSearch package 502 B sha256 ff275bf9...; agent-55 p41 U13 report

### U14 - Confirm-finish stool branch, dead CS_EVENT_060_00, T_SRS_G_NoGradient asset proof (confirmed, high)

**Functions:** `cond_DemoBuild`, `cond_HasKey`, `cond_AdvanceConditionMetOnWin`, `cmd_ApproveLevelAdvance`, `cond_FamInRoom`, `cmd_SetFamInRoom`, `soul_144e2e820`

**Findings**

- CS_Serach_ConfirmFinishSearch (package e4317e05c96583c7, 50 objects, root/export 18-ish structure, normalized tree sha 1bbaa0dba98a308a3aa5a48ebc0813b436e2c2d72cf64e7cc52fcd698e671c04): root IF FamInRoom -> then ShowBlackBelt SYS_BAR_FAMROOM_STOOL; else 18 commands: PlaySE SitDown, FadeOut 0.2, PreloadClass GA_MainGameState_Start_C, SetDepthOfField 0.8 0.15, PlaySearchFamAnim DA_FamAnim_Idle_A_02, ShowSearchFam, SetPlayerLocation (0,0,95), SetPlayerRotation (0,-90,0), SetCameraOffset (90,-60,10), then SWITCH export49.
- Switch cases: case0 export20 IF DemoBuild() AND HasKey(KEY_GOLD) -> RUN_SCRIPT /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00; case1 export21 HasKey(KEY_SILVER) AND GameLevel() (default Op=0 Equal, Value=1) -> CS_EVENT_040_00; case2 export22 HasKey(KEY_GOLD) AND GameLevel Value=2 -> CS_EVENT_070_00; case3 export23 GameLevel Value=3 AND HasKey(KEY_SILVER) AND HasKey(KEY_GOLD) -> CS_EVENT_120_00; case4 export24 default -> CS_Search_FamTalk_Normal.
- CS_EVENT_060_00 is absent from all 126 decoded scripts, data_assets, IoStore, and exe ASCII/UTF-16 tokens (0 occurrences). Its only reference is the case-0 branch above, which is dead because DemoBuild() is a constant false stub: cond_DemoBuild 0x144d90f80 is a 5-byte jmp e9 fb f6 6e ff to 0x144480680, bytes 32 c0 c3 cc (xor al,al; ret; int3).
- CS_EVENT_060_01 exists in cooked assets (package eec75e34986ff1cf) and is legitimately referenced only by CS_EVENT_070_00 export 43; it is not a substitute target in the stool switch.
- CS_Search_GetKey_Gold contains the live DemoBuild media branch: T_PRERENDER_CRIME (demo) else T_PRERENDER_PUNISHMENT; DemoBuild false selects the non-demo path.
- T_SRS_G_NoGradient is PRESENT (not missing): package ac42cb88106d1c54, uasset 1490 B + ubulk 3584 B, 512x1 texture 10 mips PF_B8G8R8A8 sRGB, decoded PNG 99 B sha256 11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e, IHDR 512x1 RGBA all-white 512 pixels (255,255,255,255), bundle entry 1371 raw 4092 B sha256 aa42d1223310c839aafe27a1ef5709396349d0f6abbe4a4b3c5d991ee293dbb0. MI_PP_SRSOutline and MI_PP_SRSOutline_Search each bind it in 16 texture parameters; MI_SRS_BASE_Translucent ReferencedDefaultTextures[2] and M_SRS_BASE 'Opacity Mask Texture' also reference it (3 parent refs). 0 exe occurrences; 1D white neutral lookup high-confidence hypothesis (shader arithmetic not decompiled). search_mode.json stale missing_packages entry is wrong.
- Stub stats: 0x144480680 is also default slot84 of base CBS_Condition vtable 0x147565030 and slot87 of CBS_Command/chobi vtables; direct branch sites to stub = 99 across exe (E8/E9 scan), qword refs 573. cmd_ApproveLevelAdvance 0x144d72660 does not call DemoBuild; it calls 0x144e29b80 and always returns false. cond_AdvanceConditionMetOnWin 0x144d90820 tail-jumps 0x144e35e40 -> 0x144e2e820; it does not call DemoBuild directly.

**Vectors / checks**

```json
{
 "demo_build_stub": {
  "va": "0x144480680",
  "bytes": "32c0c3cc",
  "disasm": "xor al,al; ret; int3",
  "returns": false
 },
 "demo_build_wrapper": {
  "va": "0x144d90f80",
  "bytes": "e9fbf66eff",
  "target": "0x144480680"
 },
 "cs_event_060_00_occurrences": {
  "exe_ascii": 0,
  "exe_utf16": 0,
  "decoded_scripts": 0,
  "data_assets": 0,
  "refs": [
   "CS_Serach_ConfirmFinishSearch case0 DemoBuild AND HasKey(KEY_GOLD)"
  ]
 },
 "cs_event_060_01": {
  "decoded": true,
  "package": "eec75e34986ff1cf",
  "referenced_by": "CS_EVENT_070_00 export 43"
 },
 "t_srs_g_no_gradient": {
  "present": true,
  "package": "ac42cb88106d1c54",
  "png_sha256": "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e",
  "dimensions": "512x1",
  "format": "PF_B8G8R8A8 sRGB",
  "pixels": "opaque white",
  "material_slots": "MI_PP_SRSOutline 16 + MI_PP_SRSOutline_Search 16"
 },
 "helper_vectors": "agent-13 U14 proof + nogradient; agent-47 oracle U14 missing target; agent-48 3 cs_event_060 vectors; agent-60 static checks; p59 asset verification"
}
```

**Blockers**

- CS_EVENT_060_00 content cannot be recovered from shipped assets (absent); it is unreachable in shipping so no behavior is needed for faithful port. Do not fabricate script content.

**Next probe:** None required for shipping parity; optionally check non-decoded patch containers only if a future build enables DemoBuild.

**Evidence:** 0x144d90f80 -> 0x144480680 32 c0 c3 cc; CS_Serach_ConfirmFinishSearch switch exports 20-24; CS_EVENT_060_01 package eec75e34986ff1cf; T_SRS_G_NoGradient PNG 11d671d5...; agent-13 p06 U14 report; p59 agent-40 report; agent-47 oracle U14; agent-48 save/CS report

### U15 - Level-advance gate, Level-3 script approval binding, key stripping on level up (confirmed, high)

```
AdvanceGate(0x144e2e820)(soul, player, add):
  if (!player) return 0
  lvl = min(GetMaxLevel(player), [player+0x19c]); rec = GetLevel(player, lvl)
  if (!rec || rec+0x90 == 0) return 0
  if (rec+0x91 != 0) { if (soul+0x31a == 0) return 0 }       # L3 script approval
  else if ([player+0x274] + add < rec+0xa8) return 0        # win-count threshold
  for each item e in rec+0x98/count+0xa0 (stride 0x28):
    if (!e+8) continue; if (DemoBuild()) continue           # stub false
    o = resolve(e+8); if (o && class(o)==0x144d053b0 && id=[o+0x2c])
      if (!contains(soul+0xc8, count+0xd0, id)) return 0
  return 1
TryAdvanceGameLevelOnRoundStart:
  if (soul+0x319) { soul+0x31a = 0; return 0 }
  ... gate; SetGameLevel(progress, cur+1); strip lost keys rec+0x70 from soul+0xc8; broadcast +0x58;
  soul+0x31a = 0; return 1
ApproveLevelAdvance cmd: lookup TMap(subsys+0x100) -> SetApprovalByte(entry) [+0x31a=1]; return false
```

**Functions:** `cmd_ApproveLevelAdvance`, `cond_AdvanceConditionMetOnWin`, `soul_TryAdvanceGameLevelOnRoundStart_impl`, `soul_144e2e820`, `soul_helper_144e29b80`, `soul_helper_144e35e40`, `soul_helper_144e2dc40`, `soul_144e34710`, `cond_GameLevel`, `cond_LevelAdvanced`, `prog_144e0aec0`, `prog_144e0b640`, `prog_144e12940`, `cond_ChallengeMode`

**Findings**

- Gate 0x144e2e820(this, player, add): if(!player) return 0; lvl=min(0x144e0b640(player), [player+0x19c]); rec=0x144e0aec0(player,lvl); if(!rec) return 0; if(byte[rec+0x90]==0) return 0; if(byte[rec+0x91]!=0) { if(byte[this+0x31a]==0) return 0; } else if([player+0x274]+add < [rec+0xa8]) return 0; then required-key loop over [rec+0x98]/count[rec+0xa0] stride 0x28: skip [e+8]==0; if(DemoBuild()) continue (stub false); resolve object via 0x1414ae5b0/0x1414d5a90(e+8); skip null; require class 0x144d053b0; id=[obj+0x2c]; if(!id) return 0; if(!contains(this+0xc8,count+0xd0,id)) return 0; return 1.
- cond_AdvanceConditionMetOnWin 0x144d90820 tail-jumps 0x144e35e40: player=0x144e2dc40(this); add=1 if i32[player+0x270] < i32[player+0x26c] else 0; tail-jumps gate.
- cmd_ApproveLevelAdvance 0x144d72660: world=vtbl[0x170], subsys=[world+0x228], key via 0x144cff6e0+0x14141a2a0, TMap lookup subsys+0x100 via 0x142f072e0, then 0x144e29b80(entry) (mov byte [rcx+0x31a],1; ret), always returns false.
- TryAdvanceGameLevelOnRoundStart 0x144e35b20: if byte[this+0x319]!=0 { byte[this+0x31a]=0; return 0; } progress; cur>=max -> 0; gate false -> clear approval/return 0; set level cur+1 via 0x144e12940; if [progress+0x19c]==cur return 0; rec=0x144e0aec0(progress); scan rec+0x70/count+0x78 stride 0x28: out=0; 0x144e34710(this,&out,e); if out && owned count>0 remove all ptrs==out from this+0xc8 in place (memmove 0x1467d653b), update count, broadcast 0x142302eb0(this+0x58,..) if removed>0; clear byte +0x31a; return 1. Failure paths clear +0x31a and return 0.
- Level 3 binding: cooked game_levels.json L3 has bRequireScriptApproval=true, 3 wins, KEY_GODDESS_FRAGMENT requirement, Silver+Gold lost keys; CS_EVENT_220_00 export 0 contains the single propertyless ApproveLevelAdvance command. L1 requires KEY_SILVER, L2 KEY_GOLD, L4 3 wins, L5 99 wins; all retain ctor ChallengeSkipOptions.
- cond_LevelAdvanced etc. resolve state via GetGameLevel. Agent-23/60 vectors confirm L1->L2 removes KEY_SILVER, KEY_GOLD, keeps OTHER; gate failure returns gate without mutation; max level returns; approval cleared on success and failure.

**Vectors / checks**

```json
{
 "gate_pseudocode": "byte[rec+0x90]!=0 and (byte[rec+0x91]!=0 ? byte[soul+0x31a]!=0 : win+add >= [rec+0xa8]) and all required key ids in soul+0xc8",
 "approval_byte": "soul+0x31a written by 0x144e29b80; cleared by 0x144e35b20",
 "level_table": {
  "L1": "KEY_SILVER required",
  "L2": "KEY_GOLD required",
  "L3": "bRequireScriptApproval=true, 3 wins, KEY_GODDESS_FRAGMENT, Silver+Gold lost",
  "L4": "3 wins",
  "L5": "99 wins (final level)"
 },
 "approve_script": "CS_EVENT_220_00 export 0 propertyless ApproveLevelAdvance",
 "helper_vectors": "agent-30 gate vectors + agent-60 u15=34 vectors/518 assertions; agent-23 14 pytest; agent-47 oracle; agent-45 script evidence"
}
```

**Blockers:** none.

**Evidence:** 0x144e2e820; 0x144e35b20; 0x144e29b80; 0x144d72660; 0x144d90820; game_levels.json L3 bRequireScriptApproval=true; CS_EVENT_220_00 export 0; agent-23 U15 report; agent-60 u15 vectors

### U16 - Base FText and propertyless condition defaults (partial, medium)

**Functions:** `condition_Bool_Evaluate_14448f650`, `condition_Random_Evaluate_14448f6a0`, `condition_ResultIndex_ctor_144479600`, `cond_GameLevel`, `cond_RemainLife`

**Findings**

- Across 126 decoded scripts (6547 exports) there is exactly one raw Base-history FText: CS_Search_BarDrink export 31, BCS_ChobiCommand_SetGlassLabel, text key c4ca4238..., source string '1'. It cannot be replaced from localization tables.
- 1107 string-table references decoding to 773 unique keys; 0 inline localized strings among other exports (agent-45).
- Propertyless condition instances resolve to constructor defaults: GameLevel 0x144d91930 writes Op byte +0x38=0 (Equal) and Value dword +0x3c=1; RemainLife 0x144d92740; ChallengeBGMLevel ctor 0x144d90a20. GameLevel eval tail 0x144d91a16 reads [state+0x19c]; RemainLife eval tail 0x144d92826 reads [state+0x244].
- CBS result-index conditions (BCS_Condition_ResultIndex / Cbs_Condition_ResultIndex) are native 0x14448f730 comparing ctx result index [ctx+0x180] against Op/Value; scripts leave many propertyless relying on Op=0/Value=1 defaults, verified by ordering of ordered switches followed by Value=2..N.

**Vectors / checks**

```json
{
 "scripts_decoded": 126,
 "exports_decoded": 6547,
 "raw_base_ftext": {
  "count": 1,
  "script": "CS_Search_BarDrink",
  "export": 31,
  "command": "SetGlassLabel",
  "text_key": "c4ca4238...",
  "source": "1"
 },
 "string_table_refs": 1107,
 "unique_string_keys": 773,
 "inline_localized_strings": 0,
 "constructor_defaults": {
  "GameLevel": {
   "Op": 0,
   "Value": 1
  },
  "RemainLife": {
   "Op": 0,
   "Value": 1
  }
 },
 "helper_vectors": "agent-45 U16 table; agent-47 oracle U16; agent-50 native lookups"
}
```

**Blockers**

- The single Base FText (SetGlassLabel key c4ca4238...) has no localization-table source; it requires asset/runtime FText resolution (or using the source string as shipped fallback).

**Next probe:** Resolve FText key c4ca4238... from the original text history/localization archive if one exists outside localization tables; otherwise keep documented raw source '1' as shipped content.

**Evidence:** CS_Search_BarDrink export 31; agent-45 script evidence U16; agent-47 oracle U16; 0x144d91930 GameLevel ctor defaults; 0x144d92740 RemainLife ctor

### U17 - ResultIndex switches and propertyless command/condition defaults in scripts (confirmed, high)

```
Evaluate(ResultIndex) 0x14448f730:
  ctx = GetCtx(this); if (!ctx) return false
  actual = i32[ctx+0x180]; op = byte[this+0x38]; expected = dword[this+0x3c]
  op 0:== 1:!= 2:< 3:<= 4:> 5:>= (signed); else false
Constructor defaults observed in scripts: Op=0 (Equal), Value=1
```

**Functions:** `condition_ResultIndex_Evaluate_14448f730`, `condition_ResultIndex_ctor_144479600`, `condition_compare_14448d300`, `condition_GetResultIndex_144487810`, `command_GetCtx_144487040`, `command_If_Execute_14448e340`, `command_Case_Execute_14448e150`, `command_Switch_Execute_14448f070`, `command_Switch_slot85_14448e620`, `command_Switch_slot87_14448f030`, `condition_Bool_Evaluate_14448f650`, `condition_Random_Evaluate_14448f6a0`, `cond_GameLevel`, `cond_RemainLife`, `cond_ChallengeBGMLevel`, `cmd_SetFamInRoom`, `cmd_SetPlayerInFamRoom`, `cmd_AddCoin`, `cmd_ShowTutorial`

**Findings**

- Occurrence tally (agent-45): BCS_Condition_ResultIndex 70 occurrences across 19 scripts, many propertyless; ordered switches followed by Value=2..N and 1-based WaitChoice indexing confirm Op=0 Equal / Value=1 defaults.
- Propertyless conditions: GameLevel 2 (CS_Serach_ConfirmFinishSearch 12, CS_Search_BarDrinkTalk 843), RemainLife 2 (CS_Battle_Lose 25, CS_Search_DoorToBar 44); propertyless SetFamInRoom 3 / true 2; SetPlayerInFamRoom propertyless 2 / true 1; AddCoin ctor default 0; Switch export 890 BarTalk has 12 cases.
- Native ResultIndex eval 0x14448f730 -> 0x144487040(ctx) -> 0x144487810 reads [ctx+0x180] -> compare 0x14448d300 with op byte +0x38/expected dword +0x3c; ops 0..5 exact, >5 false.
- CBS command implementations: If 0x14448e340, Case 0x14448e150, Switch 0x14448f070 with slot85 0x14448e620 and slot87 0x14448f030. Switch selected case stored in this+0x90 and selected section resolved via SelectedCase FName 0x147560508.
- Package-1.0 tutorial command cmd_ShowTutorial and other propertyless commands rely on constructor/serialized defaults; scripts do not write every field.

**Vectors / checks**

```json
{
 "result_index_occurrences": 70,
 "result_index_scripts": 19,
 "propertyless_counts": {
  "GameLevel": {
   "total": 2,
   "CS_Serach_ConfirmFinishSearch": 12,
   "CS_Search_BarDrinkTalk": 843
  },
  "RemainLife": {
   "total": 2,
   "CS_Battle_Lose": 25,
   "CS_Search_DoorToBar": 44
  },
  "SetFamInRoom": {
   "propertyless": 3,
   "true": 2
  },
  "SetPlayerInFamRoom": {
   "propertyless": 2,
   "true": 1
  },
  "ResultIndex": {
   "total": 70,
   "propertyless": 19
  }
 },
 "defaults": {
  "ResultIndex": {
   "Op": 0,
   "Value": 1
  },
  "GameLevel": {
   "Op": 0,
   "Value": 1
  },
  "RemainLife": {
   "Op": 0,
   "Value": 1
  },
  "AddCoin": 0,
  "SetFamInRoom": false,
  "SetPlayerInFamRoom": false
 },
 "helper_vectors": "agent-45 U17 tables; agent-47 oracle U17; agent-50/60 static decode"
}
```

**Blockers:** none.

**Evidence:** 0x14448f730; 0x14448d300; 0x144487810; 0x144487040; 0x14448e340; 0x14448e150; 0x14448f070; 0x14448e620; 0x14448f030; 0x144d91930; 0x144d92740; 0x144d90a20; agent-45 U17 tables

### U18 - Reward actors, shared rabbit behavior, reward effect slots (partial, medium)

```
RewardEffect AcquireSoul[slot85] 0x144dcbe00:
  if ([this+0x38] || [this+0x91]) return
  soul = weak_resolve(this+0x68); base_apply(); AcquireSoul(0x144e293e0) + SFX/UI hooks
RewardEffect AddCoin[slot85] 0x144dcc790:
  base_apply(); progress = ...; value = clamp32(i32[progress+0x238] + i32[this+0x60])
  SetCoins_0x144e12810(progress, value); tail 0x144d19300(this)
RewardEffect EventScript[slot85] 0x144dcc8b0:
  map lookup subsys+0x100 (key 0x144ce5720) -> 0x144db09c0(...); bind "OnEnd" -> 0x144c9b3c0
InteractReward[slot159] 0x144dc9e30:
  acc += dt; t = clamp(acc / dur, 0, 1); update(0x144dc87f0); at end if remembered==2 -> 0x14270c410(obj,0,1)
```

**Functions:** `reward_AcquireSoul_Execute_144dcd070`, `reward_AcquireSoul_slot85_144dcbe00`, `reward_AcquireSoul_slot88_144d165a0`, `reward_AddCoin_slot85_144dcc790`, `reward_AddCoin_slot87_144d18f60`, `reward_EventScript_slot85_144dcc8b0`, `reward_EventScript_slot88_144d173b0`, `interact_Object_slot111_144dc8cb0`, `interact_Object_slot112_144dc8e30`, `interact_Object_slot159_14240da50`, `interact_Reward_slot112_144dc8e60`, `interact_Reward_slot159_144dc9e30`, `interact_Rabbit_slot111_144dcaf30`, `interact_Rabbit_slot112_144dcaf80`, `interact_Rabbit_slot159_144dcbab0`, `rabbit_ShowMemo_thunk_144d2a1e0`, `rabbit_HandleSmokeFinished_thunk_144d22930`, `rabbit_HideMemo_thunk_144d23130`, `rabbit_PlayVanish_thunk_144d26310`, `rabbit_ShowMemo_body_144dcba50`, `rabbit_HandleSmokeFinished_body_144dcb330`, `rabbit_HideMemo_body_144dcb350`, `rabbit_PlayVanish_body_144dcb8e0`, `cond_KeyItemSpitOnWin`, `cond_KeyItemsReturnOnWin`, `cond_HasEscapeSpecialSoul`, `searchmode_HandleInteractPointRewardRejected_impl`

**Findings**

- Native interact-class vtables verified: BCS_InteractObject 0x14790f230 (slots 111/112/159 = 0x144dc8cb0/0x144dc8e30/0x14240da50), BCS_InteractObjectReward 0x14790f990 (112=0x144dc8e60, 159=0x144dc9e30), BCS_InteractObject_Rabbit 0x1479113f0 (111=0x144dcaf30, 112=0x144dcaf80, 159=0x144dcbab0).
- Reward effects vtable 0x14790eca0 (AcquireSoul: slot84 Execute 0x144dcd070, slot85 0x144dcbe00, slot88 0x144d165a0; slot85 early-outs if [this+0x38]!=0 or [this+0x91]!=0, weak soul +0x68 via 0x141505fd0, calls AcquireSoul 0x144e293e0 + SFX/UI). 0x14790d960 AddCoin: slot84 base 0x140ead210, slot85 0x144dcc790 (clamp int32([progress+0x238]+signed[this+0x60]) -> SetCoins 0x144e12810(rax,val), tail 0x144d19300), slot87 0x144d18f60 returns dword[rcx+0x60], slot88 0x144d17280. 0x14790e720 EventScript: slot85 0x144dcc8b0 binds 'OnEnd' via map lookup subsys+0x100 key 0x144ce5720, 0x144db09c0, target [rax+0x40], 0x141304350 -> 0x144c9b3c0; slot88 0x144d173b0. Base reward vtable 0x14790d6a0 slots84..88 = 0x140ead210,0x144479170,0x144db92d0,0x14447e850,0x144d17280.
- Reward interact object slot112 0x144dc8e60 cleans up active timer (0x144dc9af0), calls vtbl+0x488(this,0), fires 'EndPlay' via 0x144dc97a0 and tail 0x1423fa7d0. Slot159 0x144dc9e30 accumulates [this+0x454], t=clamp(acc/dur,0,1), 0x144dc87f0(this,t), at completion only when remembered mode==2 resolves weak +0x448 and calls 0x14270c410(obj,0,1), then clears +0x450 and vtbl+0x488(this,0).
- Rabbit slot111 0x144dcaf30 calls 0x144dc8cb0, binds 'HandleSmokeFinished' UTF-16 0x14793aee8 through 0x144c9b3c0([this+0x430]+0x608,this), tail 0x144d19c10(this,0). Slot112 0x144dcaf80 cleans weak +0x48c references from owner array +0x70, calls 0x144dcb920, 0x1444886f0(prev), removes self from [this+0x430]+0x608 stride 16, tails 0x144dc8e30. Slot159 0x144dcbab0 is the rabbit interaction handler (calls verified; full body semantic decode deferred).
- Rabbit thunks: 0x144d2a1e0 -> 0x144dcba50 (ShowMemo: [rcx+0x428], edx=1, r8b=1 -> 0x14270c410), 0x144d22930 -> 0x144dcb330 (HandleSmokeFinished), 0x144d23130 -> 0x144dcb350 (HideMemo), 0x144d26310 -> 0x144dcb8e0 (PlayVanish).
- Blueprint side (agent-2): BP_InteractObjectReward binds each InteractPointData.RewardEffects[i].OnEndedDelegate to OnEndedDelegate_Event and calls Activate(); grants only from OnEndedDelegate_Event (@3440) when bIsSpendSearchCost and nonempty valid effects; empty RewardEffects in some fixtures; Interacted/OnConfirmReward do not grant directly.

**Vectors / checks**

```json
{
 "vtables": {
  "InteractObject": "0x14790f230",
  "InteractObjectReward": "0x14790f990",
  "InteractObject_Rabbit": "0x1479113f0"
 },
 "reward_effect_vtables": {
  "AcquireSoul": "0x14790eca0",
  "AddCoin": "0x14790d960",
  "EventScript": "0x14790e720"
 },
 "rabbit_bindings": [
  "HandleSmokeFinished",
  "EndPlay",
  "ShowMemo",
  "HideMemo",
  "PlayVanish"
 ],
 "agent_2_flow": "RewardEffects[i].Activate -> OnEndedDelegate_Event -> grant + ReduceSearchCount",
 "helper_vectors": "agent-50 vtables 23/23 slots in .text; agent-60 static; agent-12/47 pytest"
}
```

**Blockers**

- No-DataAsset reward actor/rabbit Blueprint flow remains partial ([P]) and depends on agent-2 K2 dumps; reward effect slot159 rabbit body semantic decode deferred.
- Exact inter-slot orchestration (which actor creates/activates RewardEffects and when OnEndedDelegate fires) is Blueprint-side; native slots are now mapped.

**Next probe:** Decode interact_Rabbit_slot159 0x144dcbab0 body and BP_InteractObjectReward/Rabbit K2 graphs; validate slot159 completion predicate against a runtime capture.

**Evidence:** 0x14790f230; 0x14790f990; 0x1479113f0; 0x14790eca0; 0x14790d960; 0x14790e720; 0x144dc8cb0; 0x144dc8e30; 0x14240da50; 0x144dc9e30; 0x144dcaf30; 0x144dcba50; 0x144dcb330; 0x144dcb350; 0x144dcb8e0; agent-2 p06 blueprint report; agent-50 bytefacts vtables

### U19 - GrantOnFamDefeatedBy skill-item key-item hook and key-item data chain (partial, high)

**Functions:** `soul_NotifyFamDefeatedBySkillItem_impl`, `soul_GrantKeyItem_impl`, `soul_build_helper_144e29da0`, `soul_eligibility_144e2f600`, `soul_helper_144df29e0`, `soul_helper_144e0c900`, `soul_helper_144e136c0`, `soul_FindKeyItemByID_impl`, `cond_KeyItemSpitOnWin`, `prog_144e0c540`, `cond_SoulEnduresRecall`

**Findings**

- NotifyFamDefeatedBySkillItem 0x144e2f190: early false if !item or dword[item+0x34]==0; refresh 0x144e29da0(this) when this+0x3c0==0 or byte[this+0x3c1]!=DemoBuild(); enumerate TSet this+0x370; skip null object or [obj+0x80]==0; d=0x144df29e0(obj+0x78) resolves BCS_SkillItemDataAsset (class check 0x144cff420 -> 0x144d10240/0x144d11e70, size 0x138, vtable 0x1479010a8); when dword[d+0x34]==dword[item+0x34] collect entry key and OR result of 0x144e2e240(this,key); returns true iff any GrantKeyItem succeeded.
- GrantKeyItem 0x144e2e240: p=0x144e2dc40(this); if(p && 0x144e0c540(p)) return false (challenge mode blocks); def=0x144e2cfd0(this,item); if(!def) return false; q=0x142f057b0(this); if(q && (r=0x144de9ec0(q))) and 0x14130a6e0(item, KEY_SILVER|KEY_GOLD|KEY_GODDESS_FRAGMENT) then 0x144dd9de0(r,item,1); dedupe append item to TArray this+0xc8/+0xd8 (grow 0x14113f360 ecx=0x408); if(gs=0x144e2dc40(this)) loop [def+0x68]/count[def+0x70] stride 0x28 and grant each resolved 0x144e0c900(e) through 0x144e136c0(gs,o); broadcast 0x142302eb0(this+0x58,&stack); return true.
- Key item data chain (cooked): KEY_GODDESS_FRAGMENT -> DA_SkillItemV2_0009 (Pukey Kiss, item_id 9, payload sha 56d5e141..., script CS_Battle_Trick_PukeyKiss_AfterCheer, effects ClearCards/GiveDeltaAlcohol; not DA_FamSkillItem_0009 Brain Fog); UnlockDrinksOnFirstGrant=[DA_Drink_0120]; DisplaySpotID=EBCS_SearchModeInteractPointID::SpecialPoint00. Field-name binding +0x34=item_id, +0x2c=KeyItemID is high-confidence inference.
- Condition cond_KeyItemSpitOnWin / KeyItemsReturnOnWin use returned/converted key IDs; TryAdvanceGameLevelOnRoundStart strips lost keys listed at level+0x70 (see U15/U20).
- GrantKeyItem is blocked in challenge mode (0x144e0c540 true), consistent with challenge-round flow skipping key rewards.

**Vectors / checks**

```json
{
 "guard_chain": [
  "item!=null",
  "item+0x34!=0",
  "refresh if stale",
  "TSet this+0x370 scan",
  "obj+0x80!=0",
  "d[+0x34]==item[+0x34]",
  "GrantKeyItem returns true"
 ],
 "grant_key_item": {
  "challenge_block": "0x144e0c540(progress) -> false",
  "special_keys": [
   "KEY_SILVER",
   "KEY_GOLD",
   "KEY_GODDESS_FRAGMENT"
  ],
  "owned_array": "this+0xc8/count+0xd0",
  "event_array": "this+0xd8",
  "broadcast": "0x142302eb0(this+0x58)"
 },
 "key_item_chain": {
  "KEY_GODDESS_FRAGMENT": "DA_SkillItemV2_0009",
  "item_id": 9,
  "script": "CS_Battle_Trick_PukeyKiss_AfterCheer",
  "display_spot": "SpecialPoint00"
 },
 "helper_vectors": "agent-30 emulates GrantKeyItem; agent-60 static; agent-45 data chain; agent-18 lease"
}
```

**Blockers**

- Reflected field names for skill-item data offsets (+0x2c KeyItemID, +0x34 item_id) are high-confidence inferences from cooked data/scripts, not decoded property descriptors.

**Next probe:** Decode BCS_SkillItemDataAsset reflected descriptor names/offsets to confirm +0x2c/+0x34/+0x68/+0x70 labels.

**Evidence:** 0x144e2f190; 0x144e2e240; 0x144df29e0; 0x144e29da0; 0x1479010a8; DA_SkillItemV2_0009; agent-30 GrantKeyItem vectors; agent-45 data chain tables

### U20 - Level-start key loss and win-count key return timing (confirmed, high)

**Functions:** `soul_TryAdvanceGameLevelOnRoundStart_impl`, `soul_ReturnKeyItemOnCurrentWin_impl`, `cond_KeyItemsReturnOnWin`, `cmd_RemoveKeyItem`, `soul_RemoveKeyItem_impl`, `soul_144e2b060`, `soul_144e34710`, `cmd_RemoveKeyItem`, `soul_helper_144e35e40`, `soul_144e2e820`

**Findings**

- GatherReturnKeys 0x144e2b060: target = win + (ClearedRound < CurrentRound ? 1 : 0); iterates groups at level+0x80; dedups via grow 0x14113f360.
- ReturnKeyItemOnCurrentWin 0x144e35a30: builds temp TArray 0x144e2b060(this,&tmp), releases with 0x1411c4430(tmp); returns 0 if ID not in temp; returns 1 if already in current keys (this+0xe8); else grants via 0x144e2e240(this,item), records in this+0xe8 via 0x1412bc710, returns 1.
- TryAdvanceGameLevelOnRoundStart 0x144e35b20 increments level via 0x144e12940, then iterates new level's lost-key list at rec+0x70/count+0x78 stride 0x28; resolves each via 0x144e34710(this,&out,e); removes all pointers equal to out from owned keys this+0xc8 in place with memmove 0x1467d653b, updates count, and broadcasts 0x142302eb0(this+0x58,...) if removed>0; clears approval byte +0x31a; returns 1.
- RemoveKeyItem impl 0x144e342a0 removes matching ID from this+0xc8/+0xd0 via memmove and broadcasts; returns 1 if removed. cmd_RemoveKeyItem 0x144d73440 routes through it.
- Agent-60 U20 vectors (12) confirm model: L1->L2 removes KEY_SILVER, KEY_GOLD, leaves OTHER; round-start add handles ClearedRound<CurrentRound; loss list comes from cooked level +0x70 (L3 Silver+Gold lost; keys granted by GrantKeyItem are blocked in challenge mode per U19).

**Vectors / checks**

```json
{
 "gather_target": "win + (ClearedRound < CurrentRound ? 1 : 0)",
 "return_gate": "id in gather list; no-op if already in current-win set this+0xe8; else GrantKeyItem + record +0xe8",
 "strip_on_advance": "remove from this+0xc8 all pointers matching new level lost-key list rec+0x70 stride 0x28; broadcast soul+0x58 if removed",
 "helper_vectors": "agent-60 u20=12 vectors; agent-30 TryAdvance vectors; agent-47 oracle; agent-45 level data"
}
```

**Blockers:** none.

**Evidence:** 0x144e35b20; 0x144e35a30; 0x144e2b060; 0x144e2e240; 0x144e34710; 0x144e342a0; 0x144d73440; 0x144d921a0; agent-60 u20 vectors; game_levels.json lost keys

### U21 - Bar-talk dialogue lines, switch cases, localization breadth, weight scalar (partial, medium)

**Functions:** `cond_ChallengeMode`, `cond_FamTableLevel`, `cond_TipAcquired`, `cond_GameLevel`, `condition_ResultIndex_Evaluate_14448f730`, `command_Switch_Execute_14448f070`, `command_If_Execute_14448e340`, `condition_compare_14448d300`

**Findings**

- CS_Search_BarDrinkTalk: root export 1248, 1249 exports, switch export 890, 12 cases at exports [858,859,862,863,864,865,866,867,868,869,860,861].
- Case conditions: case0/1 = ChallengeMode() AND FamTableLevel({Op=GreaterOrEqual, Value=4}) times TipAcquired({ID=LustSoul}) true/negate; case2 = ChallengeMode(); case3 = GameLevel==1 (Value omitted -> default 1); case4 = GameLevel==2; cases5-8 = GameLevel==3 with Memo010/Silver 4 combos; case9/10 = GameLevel==4 +/- LustSoul; case11 default no-condition PlaySearchFamAnim + Wait + FadeIn.
- 178 weight candidates / 356 dialogue refs / 200 unique localization keys. DA_LocalizeTextData_BarTalk.json has 200 keys x 15 languages, 0 empty.
- Sample keys present: BAR_F_NEXTBATTLE_PHASE000_110 etc.; 10 weights mapped to 10 dialogue keys in one group (BAR_F_NEXTBATTLE_PHASE000_000.._090).
- Switch semantics come from native CBS Switch 0x14448f070 + ResultIndex/GameLevel/ChallengeMode/Tip conditions; dialogue text selection body is BP/asset-side.

**Vectors / checks**

```json
{
 "root_export": 1248,
 "exports": 1249,
 "switch_export": 890,
 "cases": 12,
 "case_exports": [
  858,
  859,
  862,
  863,
  864,
  865,
  866,
  867,
  868,
  869,
  860,
  861
 ],
 "dialogue_refs": 356,
 "unique_localization_keys": 200,
 "languages": 15,
 "empty_localized_entries": 0,
 "weight_candidates": 178,
 "helper_vectors": "agent-47 oracle U21 cases=12 refs=356 unique_keys=200 localized=200 langs=15; agent-45 BarTalk tables; agent-60 static checks"
}
```

**Blockers**

- Weight scalar object embedded in the bar-talk data is not decoded (only Commands list around 178 candidate records); selection RNG distribution was not executed.

**Next probe:** Decode the bar-talk weight/dialogue selection object (178 candidates) and execute the native selection over the 200-key localization table to pin distribution.

**Evidence:** CS_Search_BarDrinkTalk switch export 890; DA_LocalizeTextData_BarTalk.json 200x15; agent-47 oracle U21; agent-45 U21 tables; 0x14448f070 Switch native

## 7. CS_EVENT_060_00 / stool branch and script graph

- `CS_Serach_ConfirmFinishSearch` (package `e4317e05c96583c7`, 50 objects, normalized tree sha `1bbaa0dba98a308a3aa5a48ebc0813b436e2c2d72cf64e7cc52fcd698e671c04`): root `IF FamInRoom` -> `ShowBlackBelt SYS_BAR_FAMROOM_STOOL`; else `PlaySE SitDown`, `FadeOut 0.2`, `PreloadClass GA_MainGameState_Start_C`, `SetDepthOfField 0.8 0.15`, `PlaySearchFamAnim DA_FamAnim_Idle_A_02`, `ShowSearchFam`, `SetPlayerLocation (0,0,95)`, `SetPlayerRotation (0,-90,0)`, `SetCameraOffset (90,-60,10)`, then switch export 49:
  - case 0 (export 20): `DemoBuild() AND HasKey(KEY_GOLD)` -> `RUN_SCRIPT /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` (dead: DemoBuild stub always false; target package absent).
  - case 1 (export 21): `HasKey(KEY_SILVER) AND GameLevel()` (default Op=0 Equal, Value=1) -> `CS_EVENT_040_00`.
  - case 2 (export 22): `HasKey(KEY_GOLD) AND GameLevel Value=2` -> `CS_EVENT_070_00`.
  - case 3 (export 23): `GameLevel Value=3 AND HasKey(KEY_SILVER) AND HasKey(KEY_GOLD)` -> `CS_EVENT_120_00`.
  - case 4 (export 24, default): `CS_Search_FamTalk_Normal`.
- `CS_EVENT_060_00` occurrences: 0 in exe ASCII/UTF-16, 0 in 126 decoded scripts, 0 in data_assets/IoStore. It cannot be recovered from shipped assets and is unreachable; do not fabricate its content. `CS_EVENT_060_01` exists (`eec75e34986ff1cf`) and is referenced only by `CS_EVENT_070_00` export 43; it is not a substitute in the stool switch.
- `CS_Search_GetKey_Gold` media branch: `DemoBuild` (false) selects `T_PRERENDER_PUNISHMENT` over demo `T_PRERENDER_CRIME`.
- `CS_Search_Rabbit` tree sha `6ef0373cbcde55363294ef7d626fedf129f2c8ce87f715fe7d13b67f81d9e2d2`: `TROPHY_32`, `PlaySE TrickCardVanish`, `CallFunction PlayVanish`, WAIT 0.7, ShowCoinPanel, WAIT 0.4, `AddCoin 50`, WAIT 1, HideCoinPanel, `IF ChallengeMode negate AND RabbitHasMemo` -> ShowBlackBelt `SYS_BAR_DISCOVERYUSAGI`, WAIT 2, `PlaySE Memo_Open`, `ShowRabbitMemo`. `AddCoin 50` is unconditional per execution; only the memo popup is gated.
- `CS_Search_Continue` root 19/export 20 tree sha `616b620720d74b5841d69c5fe170c25092c40cc6af908a5177f6511cef7a3a9f`; `CS_Search_InteractSoul` root 8/export 9 tree sha `51ad83cb8ab883f1fc1ed741398f45e531d98c0238445f297bfe0de06555bbda`.
- 126 decoded scripts (SHA-256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`, 6547 exports): `CS_Search_FamTalk_Normal` main switch export 264 branches 0..4 (case 161 ChallengeMode+CanAdvance5+CanAdvance10, 169 ChallengeMode+CanAdvance5, 176 ChallengeMode+CanAdvance10, 183 ChallengeMode, 189 default); BGM export 257/263. `CS_Search_BarDrinkTalk` root export 1248, 1249 exports, switch export 890 with 12 cases (exports 858,859,862-869,860,861); 200-Key localization table in 15 languages, 356 dialogue refs, 0 empty.

## 8. Asset-side proofs (p59 / agent-40, agent-45, agent-48, agent-55)

**T_SRS_G_NoGradient** -- present: package `ac42cb88106d1c54`, uasset 1490 B + ubulk 3584 B, texture 512x1, 10 mips, PF_B8G8R8A8 sRGB; decoded PNG 99 B SHA-256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e` (IHDR 512x1 RGBA, all 512 pixels 255,255,255,255); bundle entry 1371 raw 4092 B SHA-256 `aa42d1223310c839aafe27a1ef5709396349d0f6abbe4a4b3c5d991ee293dbb0`. `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search` bind it in 16 texture parameters each; `MI_SRS_BASE_Translucent.ReferencedDefaultTextures[2]` and `M_SRS_BASE` (Opacity Mask Texture) also reference it (3 parent refs). 0 exe occurrences. Role (1D white neutral lookup) is a high-confidence hypothesis; shader arithmetic was not decompiled.

**Data_PlayerSearch** -- package 502 B SHA-256 `ff275bf960173879b232c58ffa893a9a8c462cb43449885429619b7e0b4861eb`, manifest BLAKE3-160 `b14cd4d362d0a3e1ede10b3fbcc27c5e8a3c1f1ec3de48ed6b34d63097d25357`; PropertyBag 2 floats: `MoveSpeed` 280.0f @ native +0x680, `CameraRotationSpeedRate` 1.5f @ native +0x688; raw payload at 0x1e4 `00 05 00 00 8c 43 00 00 c0 3f`.

**Key item / level data** (cooked): `KEY_GODDESS_FRAGMENT` -> `DA_SkillItemV2_0009` (Pukey Kiss, item_id 9, payload sha `56d5e141...`, script `CS_Battle_Trick_PukeyKiss_AfterCheer`, effects ClearCards/GiveDeltaAlcohol; not `DA_FamSkillItem_0009` Brain Fog); `UnlockDrinksOnFirstGrant=[DA_Drink_0120]`; `DisplaySpotID=EBCS_SearchModeInteractPointID::SpecialPoint00`. `DA_MainGameRule`: MaxSearchAvailableCount=4, SearchAvailableCountDenominator=5, CheckSkillItem=`DA_SkillItemV2_0001`. `game_levels.json`: L1 KEY_SILVER, L2 KEY_GOLD, L3 bRequireScriptApproval=true/3 wins/KEY_GODDESS_FRAGMENT/Silver+Gold lost, L4 3 wins, L5 99 wins. Rule 0010 `DA_FamSkillItem_0010` disabled/contentless; legacy `DA_SkillItem_0006/7/8` disabled KARI placeholders.

**Interact/soul assets** (agent-48): 14 interact points (`BackRoomDoor, BarPainting, BookPile, DoorToBar, DoorToToilet, FamRoomDocuments, FamRoomDoorInside, FamRoomMemo, FamRoomPainting, KeyItemSpot00, KeyItemSpot01, SpecialPoint00, Stool, ToiletPainting`); explicit AppearOn: BookPile=Win, Ice01-03=Lose; bGuaranteedWhenAvailable: Gold01, Silver01, Ice01-03; FixedSpotCandidates: Gold01/Silver01->WallMirror, Ice01-03->ToiletMirror; AcquireScript: Gold01 `CS_Search_GetKey_Gold`, Silver01 `CS_Search_GetKey_Silver`; 54 souls carry DrawWeight values 10/5/15/20.

**Save layout** (agent-48 / agent-60): `BCS_SaveGame` descriptor `0x1478e05b0` (66 entries = 46 fields + 20 metadata, size 0x2d0, SearchState @0x280); `BCS_SearchSaveState` `0x1478dd960` (14 entries = 12 fields + 2 metadata, size 0x50): bInProgress 0x00, bWin 0x01, PlayerAlcohol 0x04, FamAlcohol 0x08, RemainingSearchCount 0x0c, MaxSearchCount 0x10, SoulAssignments 0x18 (stride 0x10), RabbitSpotName 0x28, bRabbitFound 0x30, RabbitAssignments 0x38 (stride 0x14), bFamRoomDocumentsRead 0x48, bBarDrinkUsed 0x49. Key save fields: SaveDataVersion 0x28, bHasAcquiredRabbitMemo 0x17d, AcquiredTipIDs 0x180, AcquiredSoulCounts 0x1f0, OwnedKeyItemIDs 0x240, EverAcquiredKeyItemIDs 0x250, PendingNextRoundSoulIDs 0x260, RecentAcquiredSoulIDs 0x270.

## 9. Verification and helper evidence

Owner verification on this workspace:

```
python tools/rev/p41_search_probe.py --check
checks: exe=3, functions=301, slot84_vtables=201, calls=1598, calls_exact=301, rip_refs=0, wrappers=44, stubs=1, strings=31, features=21, calls_audit=8
errors: 0  ->  RESULT: PASS
```

Helper slices consolidated (full details in `reports/helpers/p41-agent-*.md` and `p06-agent-*.md` on their branches; key artifacts):

- agent-8: context-getter/slot84 Unicorn emulation, 235/235 checks, 129 vectors.
- agent-11: SearchMode/Soul outer glue (SoulAvailableGate 0x144e2a800, EraseAssignedSoul 0x144e343c0, HandleSoulAcquired 0x144e1a700, RefreshSoulInteractPoints 0x144e1cf00, HasKeyItem 0x144e2e7e0, LookupSoulData 0x144e2d440, rebuild 0x144e29da0), 66 vectors / 17 pytest.
- agent-12: U08 targeting pipeline + front-yaw/occlusion, self-test ALL PASS, 36 exe checks, 25 pytest.
- agent-13: U02 draw RNG and U14 DemoBuild / CS_EVENT_060_00 / T_SRS_G_NoGradient proof.
- agent-18: Soul lease key pipeline (0x144e30f80, 0x144e319c0, 0x144e309d0, 0x144e336b0, 0x144e33a40), 259 vectors.
- agent-23: U10/U15 exact pseudocode, GLA ctor costs 400/800, 262 checks / 14 pytest.
- agent-30: 128 vectors / 444 assertions across 18 Soul/SearchMode bodies (0x144e2e820, 0x144e35b20, 0x144e2d9e0, 0x144e293e0, 0x144e2e240, 0x144e20da0, ...).
- agent-45: 126-script decoded evidence, 422,890 B JSON, 6547 exports, U14/U16/U17/U21 tables, 12 pytest.
- agent-47: independent chained-PE probe and oracle, 34 pytest, reproduced 219/44/88/12/21 and 628+2+522=1152.
- agent-48: persistence/lease/save layout (66/14/2/3 descriptors), U05/U03, 53 vectors / 225 assertions, 13 groups, 72,225 B JSON.
- agent-50: independent raw-PE bytefacts (68 functions, 46/189 full condition/command family vtables, 128 native lookup entries), confirms `32 c0 c3 cc`.
- agent-55: U13 PropertyBag decode, descriptors, 23 vectors / 8 pytest.
- agent-60: 95 vectors / 518 assertions (u09=15, u10=28, u15=34, u20=12, persist=6), 18/18 static byte checks.

## 10. Remaining blockers and next probes

- **U07 IMC modifiers (only blocker):** decode cooked `input_imc_search` Input Mapping Context, extract UInputModifier scalar/deadzone/negate/swizzle records, validate against exe mapping evaluation. No numbers invented.
- **U16 Base FText:** exactly one raw Base FText across 126 scripts (`CS_Search_BarDrink` export 31 `SetGlassLabel`, key `c4ca4238...`, source `'1'`); resolve from text-history/localization archive or retain shipped source as documented.
- **U02/U04 eligibility branch `obj+0x124`:** calls `0x144dcdac0` / `0x14115d520`, not yet vectorized (p06 C02).
- **U08 field names / U19 field labels:** targeting semantics and skill-item offsets `+0x2c`/`+0x34` are high-confidence inferred labels; decode reflected UPROPERTY descriptors to replace inference.
- **U11 aggregation:** SelfDestructTrick / EscapeSpecialSouls / CheckSkillItem combination math lives in Blueprint/rule assets; no native aggregation formula found.
- **U12 Kismet VM:** native CBS runtime functions are mapped, but generic Blueprint Kismet bytecode execution remains agent-2 graph dumps only.
- **U18 rabbit slot159:** `0x144dcbab0` body semantic decode deferred; reward actor/rabbit no-DataAsset BP flow partial. `CS_Search_Rabbit` coin +50 repeatable; do not tie to memo flag.
- **U21 bar-talk weight scalar:** 178 candidate records, weight object scalar not decoded; selection RNG distribution not executed. Dialogue localization complete (200 keys x 15 langs, 0 empty).
- **U03 enums:** numeric values of EBCS_SoulCategory / EBCS_SoulSearchResult / EBCS_SearchModeInteractPointID absent from cooked JSON.
- **Hardware:** all vectors are static/pure-Python/Unicorn emulation of original instruction bytes; no PS4 hardware or full in-game runtime claim is made. Console items remain PENDING console evidence.

## 11. Handoff / peer coordination

- **p06 owner agent-1** (`agent-1/p06` @ 160112a): `docs/gameplay/search_rules_recovered.md`, `analysis/gameplay/search_rules_recovered.json`, `tools/gameplay/p06_search_rules_oracle.py` (267 vectors), `tools/rev/p06_search_rules_probe.py` (128/128). Reconciled with this dossier: U10 skip costs from ctor immediates, U15 L3 gate/strip, U02 RNG, U14 dead event, U20 key timing, U05 repeatable coin.
- **p59 owner agent-40** (`agent-40/p59` @ a00be0f, `done/p59` @ 40b9f8d): T_SRS_G_NoGradient present and bound; `search_mode.json` missing entry correction recorded here and in features U14.
- **Helpers:** a8, a11, a12, a13, a18, a23, a30, a45, a47, a48, a50, a55, a60 slices are merged into this JSON/dossier; unpushed helper metadata claims (40/54) covered via p59/a18/a50 evidence.
- **Deliverables:** `analysis/rev/search_functions.json`, `docs/rev/search_dossier.md`, `tools/rev/p41_search_probe.py`, `reports/tasks/p41.md` on `agent-28/p41`.

