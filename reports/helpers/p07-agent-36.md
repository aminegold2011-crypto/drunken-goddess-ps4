# p07 helper (agent-36) — U15: AdvanceCondition evaluator, GameLevel level-index/advance/challenge chain, Chobi condition/command natives, cooked GameLevel audit

## Summary

Completed the U15 helper slice on branch `agent-36/help-p07` (base `6ed57abf`).
All claims below come from the shipping executable
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (image base `0x140000000`) via
Ghidra 12.2 headless decompilation plus capstone 5.0.7 disassembly, and from the
five cooked `BCS_GameLevelDataAsset` / three `BCS_KeyItemDataAsset` extracts
already committed under `analysis/gameplay/extracted/data/`.

Delivered:

- `tools/rev/p07_agent36_advance_probe.py` — stdlib-only deterministic model
  and validator of the recovered AdvanceCondition / level advance / challenge
  skip / key-item return chain over the real cooked assets.
- `analysis/rev/p07_agent36_advance.json` — 35-rule native evidence table,
  asset audit, and 15 vectors / 124 checks (15/15 vectors, 124/124 checks pass;
  13 real-data vectors + 2 explicitly labelled synthetic-fixture vectors).
- This report.

No owner files (`docs/gameplay/scoring_recovered.md`,
`analysis/gameplay/scoring_recovered.json`, `analysis/gameplay/scoring_vectors.json`)
or any peer files were touched.

## Findings

### 1. Cooked GameLevel asset audit (confirmed from `game_levels.json`, sha256 `d832d43a…bb705`)

| Asset | LevelIndex | Rounds | AdvanceCondition (bEnabled / bRequireScriptApproval / RequiredLevelWinCount / RequiredKeyItems) | KeyItemsLostOnLevelStart | KeyItemsReturnedOnWin | ChallengeSkipOptions |
|---|---|---|---|---|---|---|
| DA_GameLevel_01 | none serialized (array position 1; inferred, see hypotheses) | 3 (FamAlcoholMax 6/12/18) | true / absent(false) / absent(0) / `KEY_SILVER` | [] | [] | absent |
| DA_GameLevel_02 | 2 | 3 (36/42/48), RerollCostBase 20 | true / absent(false) / absent(0) / `KEY_GOLD` | [] | [] | absent |
| DA_GameLevel_03 | 3 | 3 (66/72/78), RerollCostBase 30 | true / **true** / 3 / `KEY_GODDESS_FRAGMENT` | `KEY_SILVER`, `KEY_GOLD` | `{LevelWinCount:3, [KEY_SILVER, KEY_GOLD]}` | absent |
| DA_GameLevel_04 | 4 | 3 (FamAlcoholMax 108..168) | true / absent(false) / 3 / [] | [] | [] | absent |
| DA_GameLevel_05 | 5 | 99; InternalLevel 1..12, FamTableLevel 1..3, FamAlcoholMax 6..258, RerollCostBaseOverride 0 then 60 from round 11; round 1 = (1,1,6,0), round 27 = (4,2,62,60), round 99 = (12,3,258,60) | true / absent(false) / **99** / [] | [] | [] | absent |

Key item ID mapping from `key_items.json` (sha256 `21b44582…cbc39e`):
`DA_KeyItem_Silver`->`KEY_SILVER`, `DA_KeyItem_Gold`->`KEY_GOLD`,
`DA_KeyItem_GoddessFragment`->`KEY_GODDESS_FRAGMENT`
(`UnlockDrinksOnFirstGrant=[DA_Drink_0120]`).
`ChallengeSkipOptions` is absent in all five cooked assets, so the _real-data_
behaviour of `CanAdvanceChallengeRounds` is always false; the non-empty case is
only covered by a synthetic fixture cloned from L5.

### 2. `BCS_GameLevelDataAsset` layout (confirmed by decompile/asm, object size 0x160)

Native class registration `FUN_144d0c0f0`; class record file offset `0x78f1d48`
(0x144d0c0f0, vtable 0x1478f2bb8); property-name order in rdata confirms
`Rounds, ChallengeSkipOptions, RerollCostBase, VictoryCoinMultiplier,
SoulDropCount, UniqueSoulDrawRate, SoulSpotCandidates, KeyItemsLostOnLevelStart,
KeyItemsReturnedOnWin, AdvanceCondition, BattleBGMByAlcohol`.

- `+0x28` `LevelIndex` (int)
- `+0x30/+0x38/+0x3c` `Rounds` TArray, stride 0x10 = `{InternalLevel +0, FamTableLevel +4, FamAlcoholMax +8, RerollCostBaseOverride +0xc}`
- `+0x40/+0x48/+0x4c` `ChallengeSkipOptions` TArray<pair<int,int>>, stride 8
- `+0x50` `RerollCostBase` int
- `+0x70/+0x78/+0x7c` `KeyItemsLostOnLevelStart` TArray<FSoftObjectPtr>, stride 0x28
- `+0x80/+0x88/+0x8c` `KeyItemsReturnedOnWin` TArray<BCS_KeyItemReturnOnWin>, stride 0x18 = `{LevelWinCount int +0, TArray<FSoftObjectPtr> KeyItems +8 (count +16)}`
- `+0x90` AdvanceCondition.bEnabled, `+0x91` bRequireScriptApproval, `+0x98/+0xa0/+0xa4` RequiredKeyItems TArray<FSoftObjectPtr>, `+0xa8` RequiredLevelWinCount
- `+0xb0` BattleBGMByAlcohol
- `GetRoundData` `0x144de6b00`: count==0 -> static default row `0x14793b880` = `(InternalLevel=0, FamTableLevel=0, FamAlcoholMax=10, RerollCostBaseOverride=0)`; otherwise clamp (idx-1) into `[0,count-1]` and return `Rounds + (idx-1)*0x10`.

### 3. AdvanceCondition evaluator and level advancement (confirmed)

`EvaluateAdvanceCondition(SearchMode*, Progress*, extraWins)` @ `0x144e2e820`
(also inlined into Chobi condition `0x144d90820` without `extraWins`):

1. `level = min(CurrentGameLevel(+0x19c), GetMaxGameLevel)`; `asset = GetGameLevelData(progress, level)` (bounds 1..count on soft-ptr array at holder `+0x118`, stride 0x28, count `+0x120`, class-check `BCS_GameLevelDataAsset 0x144d0c0f0`).
2. Requires `asset+0x90 bEnabled != 0`.
3. If `asset+0x91 bRequireScriptApproval == 0`: require `asset+0xa8 RequiredLevelWinCount <= progress+0x274 CurrentLevelWinCount + extraWins`.
   Else (`bRequireScriptApproval != 0`): require `SearchMode+0x31a != 0` (script approval latch) — `RequiredLevelWinCount` is **not** checked in this branch (L3 has both serialized, but only the latch matters until challenge logic uses `+0xa8`).
4. Every soft ref in RequiredKeyItems (`+0x98`, count `+0xa0`) resolves to `BCS_KeyItemDataAsset` (`0x144d053b0`) and its KeyItemID (`+0x2c`) must be present in SearchMode owned list (`+0xc8` data / `+0xd0` count).

`IsFinalLevelCleared` `0x144e2e9b0`: `maxLevel > 0 && CurrentGameLevel >= maxLevel && evaluator(extraWins=0)`.

`TryAdvanceGameLevelOnRoundStart` `0x144e35b20`:
- guard `progress+0x319 bDisableAutoLevelAdvance == 0`;
- if `CurrentGameLevel < max && evaluator(extraWins=0)` -> `SetCurrentGameLevel(CurrentGameLevel+1)`;
- **asm-confirmed** (`edx=[progress+0x19c]` after the call): if the level changed, `GetGameLevelData(progress, NEW level)` supplies `KeyItemsLostOnLevelStart`; each key ID is removed from the SearchMode owned list (all occurrences via `RemoveKeyItem 0x144e342a0`), then `SearchMode+0x31a` is cleared to 0 at `0x144e35cfe`; returns 1 iff advanced.

`SetCurrentGameLevel` `0x144e12940(progress, n)`: clamp n to `[1,max]`; if changed store `+0x19c`, reset `CurrentLevelWinCount +0x274 = 0`, broadcast `+0x120 {old,new}`, mark dirty `+0x41a/+0xb0`.

`GetMaxGameLevel` `0x144e0b640`; `GetGameLevelData` `0x144e0aec0`; `GetCurrentGameLevelData` `0x144e0a880`.

Real-data consequence: L1 advance needs `KEY_SILVER`; L2 needs `KEY_GOLD`;
entering L3 removes both `KEY_SILVER` and `KEY_GOLD` (all copies); L3 itself
needs the approval latch (`ApproveLevelAdvance` command) plus
`KEY_GODDESS_FRAGMENT`; L4 needs 3 wins; L5 needs 99 wins and is final
(`IsFinalLevelCleared` true only at 99 wins).

### 4. Key-item grant/return chain (confirmed)

- `GetReturnableKeyItemsOnCurrentWin` `0x144e2b060`: `target = winCount(+0x274) + (ClearedRoundIndex(+0x270) < CurrentRoundIndex(+0x26c) ? 1 : 0)`; scans current level `KeyItemsReturnedOnWin (+0x80/+0x88)`, matches `LevelWinCount == target`, resolves `KeyItems` soft refs, dedups IDs. On L3, `target=3` at round start with 3 wins; `target=4` mid-round (`cleared < current`).
- `ReturnKeyItemOnCurrentWin` `0x144e35a30`: keyID==0 -> 0; not in returnable list -> 0; already owned -> 1 (no append); else calls `GrantKeyItem 0x144e2e240` **ignoring its return value**, appends keyID to pending `+0xe8`, returns 1.
- `GrantKeyItem` `0x144e2e240`: returns 0 if on final level of a multi-level run (`0x144e0c540`: `!client && holder && count>1 && CurrentGameLevel==count`) or if `FindKeyItemByID 0x144e2cfd0` finds no asset (TMap `+0x370` rebuilt via `0x144e29da0`); else adds ID to owned if absent and always to ever-acquired `+0xd8`, resolves `UnlockDrinksOnFirstGrant (+0x68 json / +0x70 count)` on first-ever acquisition (`0x144e136c0`), broadcasts `+0x58`, returns 1.
- Quirk: `ReturnKeyItemOnCurrentWin` can return 1 and append to pending `+0xe8` while `GrantKeyItem` refused the grant (e.g. final level or unknown key ID).
- `RemoveKeyItem 0x144e342a0` removes all occurrences and broadcasts `+0x58` if any removed; `HasKeyItem 0x144e2e7e0`, `HasEverAcquiredKeyItem 0x144e2e7a0`.

### 5. Challenge rounds (confirmed)

- `ChallengeSkipLookup` `0x144e0a690(progress,n)`: scans current level `+0x40` pairs; returns `pair[1]` for `pair[0]==n`, else -1.
- `CanAdvanceChallengeRounds` `0x144e08170(progress,n)`: `!IsClient` (`0x144480680` is `xor al,al; ret`, always false in this build), holder `+0x2d0 != 0`, level count `> 1`, `CurrentGameLevel == max`; cost = lookup(n); requires `cost >= 0`, `bEnabled(+0x90)`, `win=winCount+1 > 0`, `n > 0`, `cost <= progress+0x238` (skip resource), `RequiredLevelWinCount(+0xa8) > 0`, `win + n <= RequiredLevelWinCount`.
- `TryAdvanceChallengeRounds` `0x144e13590(progress,a,b)`: same guards plus `lookup(a) == b`; subtracts `b` from `+0x238` (broadcast `+0x40 {old,new}`), calls `SetCurrentLevelWinCount(progress, (winCount+1) + a - 1)` = `winCount + a` (decompile-verified; setter `0x144e12a30` clamps >=0 and sets `+0x1a0 = (CurrentRoundIndex % 10 == 0)`), clears `+0x1dc` int and `+0x1e0` byte, marks dirty, returns 1. On the real L5 (no skip options) both functions always reject.
- All five cooked levels leave `ChallengeSkipOptions` empty and only L5 has `RequiredLevelWinCount>0` at max level, so challenge skips cannot trigger on shipped data without a code/CDO override.

### 6. Chobi conditions and commands (confirmed)

| Native exec | VA | Behaviour |
|---|---|---|
| `BCS_ChobiCondition_AdvanceConditionMetOnWin` | `0x144d90820` | inline evaluator at `CurrentGameLevel`, no `extraWins`; `+0x91` latch vs `RequiredLevelWinCount <= winCount`; RequiredKeyItems owned |
| `BCS_ChobiCondition_GameLevel` | `0x144d91970` -> `0x14448d300` | `Op=cond+0x38`, `Value=cond+0x3c`, `Current=progress+0x19c`; jump table: 0 `==`, 1 `!=`, 2 `<`, 3 `<=`, 4 `>`, 5 `>=` (`cmp edx(current), r8d(value)`), default false |
| `BCS_ChobiCondition_LevelAdvanced` | `0x144d92410` | returns MainGame `+0x45a` byte (`bLevelAdvancedOnThisStart`) via active-context subsystem `+0x1e0` |
| `BCS_ChobiCondition_ChallengeCanAdvance10` | `0x144d90b70` | `CanAdvanceChallengeRounds(progress, 10)` |
| `BCS_ChobiCondition_ChallengeCanAdvance5` | `0x144d90be0` | `CanAdvanceChallengeRounds(progress, 5)` |
| `BCS_ChobiCommand_ApproveLevelAdvance` | `0x144d72660` | `SetScriptApproval 0x144e29b80`: `SearchMode+0x31a = 1` |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | `0x144d72570` | `a = cmd+0x98` (`Count`, ctor `0x144d72540` default 5), `b = lookup(progress,a)`, `TryAdvanceChallengeRounds(progress,a,b)` |
| `BCS_ChobiCommand_ContinueToGameLevelOnRetry` | `0x144d72e00` | client -> false; `SetRetryContinueGameLevel 0x144e0f7e0(progress, cmd+0x98)` (ctor default 0): if `1 <= n <= max(1,count)` stores `progress+0x1b0=n`, clears `+0x1b4/+0x1b6/+0x1b8` bytes and `+0x1c8` qword, returns true |

Vtables: Cond `0x147894320` (Advance), `0x1478990b8` (GameLevel),
`0x14789a288` (LevelAdvanced), `0x147895210` (Challenge10), `0x147895518`
(Challenge5); Cmd `0x14785f288` (AdvanceChallengeRounds), `0x14785f900`
(ApproveLevelAdvance), `0x1478625b8` (ContinueToGameLevelOnRetry).
Script usage: `search_mode.json` `Search_FamTalk_Normal` uses
`ChallengeCanAdvance5/10` + `AdvanceChallengeRounds`; `CS_EVENT_220_00` uses
`ApproveLevelAdvance`.

### 7. FamTable / BGM game-level getters and round bookkeeping (confirmed)

- `GetFamTableGameLevel` `0x144e0add0`: guard `!client && holder && count>1 && CurrentGameLevel==max`; if pending challenge `+0x1dc==winCount+1 && +0x1e0!=0` -> 4; else `row=GetRoundData(asset, winCount+1)`; return `row.FamTableLevel` if >0 else `CurrentGameLevel`.
- `GetUpcomingFamTableGameLevel` `0x144e0b900`: same guards; when `+0x1dc != winCount+1`, `row=GetRoundData(asset, winCount+1)`; if `row.InternalLevel > 1 && progress+0x1d8 < row.InternalLevel` -> 4, else 0.
- `GetChallengeBGMGameLevel` `0x144e0a460`: only final level of multi-level run, `+0x1e4` in `1..count` -> `+0x1e4` else 0.
- `AdvanceClearedRoundIndex` `0x144e05c10`: clears `+0x199`, resets pending `+0x1dc/+0x1e0` and marks dirty if it was set; if `ClearedRoundIndex(+0x270) < CurrentRoundIndex(+0x26c)`, increments TMap value at `+0x280[key=cleared]`, increments `CurrentLevelWinCount +0x274`, increments `+0x270`, broadcasts `+0x110 {old,new}`, marks dirty.
- `ResetClearedRoundIndex` `0x144e0fe80`: clears map (`+0x3d8+0x280`), sets `+0x41c=1`, `winCount=0`, resets cleared index, marks dirty.
- `ResetRunState` `0x144e344b0`, `ReadFromSaveData` `0x144e31ec0`, `WriteToSaveData` `0x144e35e90` also recovered; `+0x31a` is not saved and is cleared on load/reset.

### 8. Confirmed vs hypotheses vs unresolved

Confirmed (exe asm/decompile + cooked data): all rules/offsets in sections 2–7,
including the new-level `KeyItemsLostOnLevelStart` read, `TryAdvanceChallengeRounds`
win-count arithmetic, `GameLevel` comparison jump table, final-level grant block
`0x144e0c540`, and the `ReturnKeyItemOnCurrentWin` return-value quirk.

Hypotheses / inferred only:
- `DA_GameLevel_01.LevelIndex` is absent from the cooked properties; treating
  array position 1 as level 1 fits the progression (L2..L5 serialize 2..5) and
  `GetGameLevelData` is strictly array-indexed, but the L1 CDO value itself was
  not read from the asset file.
- `GameLevelDataAsset +0x54..+0x6f` name mapping (`VictoryCoinMultiplier`,
  `SoulDropCount`, `UniqueSoulDrawRate`, `SoulSpotCandidates`, `+0x50
  RerollCostBase`) comes from rdata property order; only `+0x50` is touched by
  this slice, and none of these are required by the recovered advance logic.
- `BCS_ChobiCommand_ContinueToGameLevelOnRetry` property at `+0x98` has no
  schema name in `event_command_schema.json`; recovered as a default-0 retry
  level index from ctor `0x144d72dd0` and setter `0x144e0f7e0`.

Unresolved (next probes, not blockers to this slice):
- Caller-side trigger points for `TryAdvanceGameLevelOnRoundStart`
  (xrefs `0x144d2aa8e` / `0x144df8428`) and `ReturnKeyItemOnCurrentWin`
  (`0x144d276d8` / `0x144d79760`) were located but not traced to their game
  event; live capture (agent-24) or a later caller trace can pin the exact
  round-end/win timing.
- `FUN_144e05b40` / `FUN_144e0eb50` (drink-unlock notification path from
  `0x144e136c0`) were not decompiled; they do not affect the key-item state
  machine encoded here.
- `ChallengeSkipOptions` and final-level `KeyItemsReturnedOnWin` are
  unserialized in all 5 cooked assets; their non-empty branches are covered
  only by synthetic fixtures derived from L5 and must be trusted to the native
  rules above, not to observed data.

## Changes

All new files are helper-scoped; branch `agent-36/help-p07` (not pushed before
`deliver`):

- `tools/rev/p07_agent36_advance_probe.py` — 48,894 bytes, sha256 `2b850d4c435cb5210a8cf06a8ad8a93783690f375cb80b2a965a9bd784b03c7e`.
- `analysis/rev/p07_agent36_advance.json` — 33,185 bytes, sha256 `eff9c1aa4824349a5cf283d14f1e2ff5bfc0aa1a2873cf0adb3fdb835d1c34c3`.
- `reports/helpers/p07-agent-36.md` — this report.

No edits to `docs/gameplay/*`, `analysis/gameplay/*`, `tools/gameplay/*`, or
other agents' helper files.

## Verification

Environment: Windows pwsh on `C:\dgps4-a36`; Python with stdlib only for the
probe; Ghidra 12.2 headless under
`C:\Users\RDP\AppData\Local\Temp\opencode\tools\ghidra_12.2_PUBLIC`; capstone
5.0.7 / pefile 2024.8.26 for byte checks against
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(never copied into the repo).

Commands and actual outputs:

```text
> cd C:\dgps4-a36\repo
> python tools\rev\p07_agent36_advance_probe.py
vectors=15 failed=0 checks=124/124 out=C:\dgps4-a36\repo\analysis\rev\p07_agent36_advance.json

> python tools\rev\p07_agent36_advance_probe.py --check
vectors=15 failed=0 checks=124/124 out=C:\dgps4-a36\repo\analysis\rev\p07_agent36_advance.json
```

Vector inventory (13 real-data, 2 synthetic):

| Vector | Fixture | Checks |
|---|---|---|
| V01_cooked_asset_audit | real_data | 16 |
| V02_advance_condition_evaluator | real_data | 14 |
| V03_is_final_level_cleared_and_chobi_advance | real_data | 6 |
| V04_level_advance_chain_real_assets | real_data | 1 (11-step trace string) |
| V05_disable_auto_level_advance | real_data | 2 |
| V06_key_item_return_on_win_real_L3 | real_data | 11 |
| V07_grant_remove_key_item_real | real_data | 9 |
| V08_final_level_return_grant_quirk_synthetic | synthetic (L5 clone + return entry) | 6 |
| V09_challenge_skip_absent_in_cooked_data | real_data | 6 |
| V10_challenge_skip_options_synthetic | synthetic (L5 clone + skip pairs 5->3, 10->7) | 18 |
| V11_chobi_game_level_condition_ops | real_data | 3 |
| V12_retry_continue_game_level | real_data | 8 |
| V13_famtable_and_challenge_bgm_levels | real_data | 9 |
| V14_round_data_and_cleared_round_index | real_data | 8 |
| V15_set_current_game_level_clamp | real_data | 7 |

Input hashes recorded in the JSON:
`analysis/gameplay/extracted/data/game_levels.json` 31,339 bytes sha256
`d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`;
`analysis/gameplay/extracted/data/key_items.json` 1,640 bytes sha256
`21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e`.

Byte-level spot checks made during recovery (capstone on the shipping exe):
`0x144480680` = `32 c0 c3` (`xor al,al; ret`, IsClient false);
`0x144d91970` tail-calls `0x14448d300` with `cl=Op, edx=Current, r8d=Value`, jump
table at `0x14448d34c` (base `0x140000000`) yields `sete/setne/setl/setle/setg/setge`
on `cmp edx,r8d`; `0x144e35cfe` `mov byte ptr [rsi+0x31a],0` after successful
level advance; `0x144de6b00` default row pointer `0x14793b880` holds
`(0,0,10,0)`; `0x144d72540` ctor writes default 5 at `+0x98`.

Repo hygiene check before delivery: `git status --short` shows only untracked
`analysis/rev/`, `tools/rev/`, and `reports/helpers/` additions; no binary or
media files.

## Handoff / Next steps

- Owner agent-25 can cite this report and
  `analysis/rev/p07_agent36_advance.json` for U15 in the p07 deliverables;
  `tools/rev/p07_agent36_advance_probe.py --check` is a deterministic CI guard
  (stdlib only, exit 0 on match).
- Integrators incorporating scoring/GameLevel progression: the authoritative
  rules are `EvaluateAdvanceCondition 0x144e2e820`, `TryAdvanceGameLevelOnRoundStart
  0x144e35b20`, `SetCurrentGameLevel 0x144e12940`, the L3 approval latch
  (`ApproveLevelAdvance` -> `0x144e29b80`, cleared by every level advance),
  L3 `KeyItemsLostOnLevelStart` read from the **new** level asset, and the
  `ReturnKeyItemOnCurrentWin` quirk (returns true and queues pending even when
  `GrantKeyItem` refuses on the final level).
- Next probes if deeper coverage is wanted: trace xrefs `0x144d2aa8e` /
  `0x144df8428` (round-start advance call site) and `0x144d276d8` /
  `0x144d79760` (key-item return call site) to name the exact game event;
  decompile `0x144e05b40` / `0x144e0eb50` for drink-unlock side effects; read
  the L1 asset CDO for `LevelIndex` default; confirm `+0x54..+0x6f` property
  offsets if another slice needs `VictoryCoinMultiplier`/soul drop fields.
