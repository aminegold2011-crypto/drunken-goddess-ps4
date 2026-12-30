# p06 — Decoded EventScript evidence and U01–U21 cross-check (agent-45 helper)

Branch: `agent-45/help-p06` (base `6ed57ab`). All files are helper-scoped (`p06_agent45_*`); owner deliverables (`docs/gameplay/search_rules_recovered.md`, `analysis/gameplay/search_rules_recovered.json`) were not touched.

## Summary

Deterministic, stdlib-only extraction and verification of the decoded EventScript assets that implement search/fam-room/collection rules. Everything below is derived from committed `analysis/gameplay/event_scripts_decoded.json` (126 assets, 6,547 exports, 0 decode errors, 0 verification mismatches) plus `analysis/gameplay/search_mode.json`, with optional exact-byte checks against the local shipping exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, image base `0x140000000`).

Deliverables:

- `tools/gameplay/p06_agent45_scripts.py` — generator + `--verify`; rebuilds both outputs byte-for-byte, audits references/propertyless occurrences/RunScript targets/strings, emits 24 exe byte checks + 20 pattern facts and a U01–U21 cross-check matrix.
- `analysis/gameplay/p06_agent45_script_evidence.json` — machine-readable evidence (422,890 bytes, sha256 `1c0e7dcf11b26d5101dc7cee5cc808f8344712d0835f36fb09e3c65962e0ee3b`).
- `docs/gameplay/p06_agent45_decoded_script_evidence.md` — readable report with normalized trees for 28 curated scripts (88,410 bytes, sha256 `f88560c6e1b12695acb94e7a94ddb8115139a43526552df7561938c3495a6c6e`).
- `tests/gameplay/test_p06_agent45_script_evidence.py` — 12 stdlib unittest checks (schema, hashes, facts, exe bytes, `--verify`).

Key results:

- `CS_Serach_ConfirmFinishSearch` has exactly one missing RunScript target across the whole corpus: `CS_EVENT_060_00` (export 44), guarded by `DemoBuild AND HasKey(KEY_GOLD)`. `DemoBuild()` is a rel32 JMP at `0x144d90f80` to stub `0x144480680` (`32 c0 c3 cc` = `xor al,al; ret; int3`), so the case is **unreachable in the shipped exe**. `CS_EVENT_060_01` exists in the decoded corpus and is used by `CS_EVENT_070_00` export 43.
- 4-case stool branch confirmed from decoded script; `U06` propertyless commands resolve to `false` by ctor bytes: 3 of 5 `SetFamInRoom` calls and 2 of 3 `SetPlayerInFamRoom` calls write `false`; the 2 `SetFamInRoom` and 1 `SetPlayerInFamRoom` explicit occurrences write `true`.
- `CS_Search_FamTalk_Normal` fully reconstructed: 5-way BGM switch (exports 156–160), 10-line random pool (export 257/258), 5-way main result switch (exports 161/169/176/183/189), `BarDrinkUsed()` guard choosing `WaitChoice` vs `WaitChoiceWithHelp` (help index = bar-drink option, choices 4/3/3/2/2), result sub-switches with 7/6/6/5/3 cases, two propertyless `AdvanceChallengeRounds` (ctor default `Count=5` at `0x144d72555`) and two explicit `Count=10`.
- `CS_Search_BarDrinkTalk` switch export 890 has 12 cases, 356 dialogue key references, 200 unique keys; **all 200 unique keys resolve to en+ja text** in `search_mode.json` (`DA_LocalizeTextData_BarTalk`). This supersedes the earlier g03 note that bar-talk text lines remained unexported for text retrieval (the scripts still carry only keys).
- `CS_Search_Rabbit`: `AddCoin(Amount=50)` executes unconditionally on every run; the memo popup is gated by `ChallengeMode(bNegate=True) AND RabbitHasMemo()`.

## Findings

### ConfirmFinishSearch (U14/U17)

Root export 43 is `IF FamInRoom() THEN ShowBlackBelt(SYS_BAR_FAMROOM_STOOL)`. Case table (export -> conditions -> RunScript):

| export | conditions | effective | target | note |
|---|---|---|---|---|
| 20 | `DemoBuild`, `HasKey(KEY_GOLD)` | never true (DemoBuild stub) | `CS_EVENT_060_00` | package absent from 126 decoded assets; unreachable |
| 21 | `HasKey(KEY_SILVER)`, `GameLevel()` (propertyless) | `GameLevel==1` | `CS_EVENT_040_00` | default proven by ctor bytes |
| 22 | `HasKey(KEY_GOLD)`, `GameLevel(Value=2)` | `GameLevel==2` | `CS_EVENT_070_00` | |
| 23 | `GameLevel(Value=3)`, `HasKey(KEY_SILVER)`, `HasKey(KEY_GOLD)` | level 3 + both keys | `CS_EVENT_120_00` | |
| 24 | (default) | `<default>` | `CS_Search_FamTalk_Normal` | |

### Propertyless condition/command defaults (U06/U10/U16/U17)

`propertyless_audit` counts (total / propertyless): GameLevel 31/2, RemainLife 6/2, ChallengeBGMLevel 3/0, ChallengeCanAdvance5 2/2, ChallengeCanAdvance10 2/2, ChallengeMode 23/13, DemoBuild 13/5, FamInRoom 7/6, BarDrinkUsed 15/15, ResultIndex 70/19, AdvanceChallengeRounds 4/2, AddCoin 1/0, SetFamInRoom 5/3, SetPlayerInFamRoom 3/2, SetChallengeBGMLevel 5/0, SetFamRoomDocumentsRead 1/0, ApproveLevelAdvance 1/1.

- `GameLevel` ctor `0x144d91930` writes byte `0` to `[rbx+0x38]` (Op=Equal) and dword `1` to `[rbx+0x3c]` (Value=1); eval tail `0x144d91a16` calls compare helper `0x14448d300`; compare helper dispatch maps Op 0..5 to `sete/setne/setl/setle/setg/setge`.
- `RemainLife` ctor `0x144d92740` writes same defaults (`Op=0`, `Value=1`); eval tail `0x144d92826` calls `0x14448d300` and reads `[rax+0x244]`.
- `ChallengeBGMLevel` ctor `0x144d90a20` (Op=0, Value=1); eval head `0x144d90a60`.
- `AdvanceChallengeRounds` ctor `0x144d72540` writes `Count=5` at `[rbx+0x3c]` (`c7 83 3c 01 00 00 05 00 00 00` -> `0x144d72555`); eval `0x144d72570`.
- `SetFamInRoom` ctor `0x144d73c50` writes `bInRoom=0` to `[rbx+0x98]`; eval `0x144d73c80` passes it to setter `0x144e12aa0` which writes `[state+0x25c]`; `FamInRoom()` getter `0x144e0c520` reads `[state+0x25c]`.
- `SetPlayerInFamRoom` ctor `0x144d746f0` writes `bInRoom=0`; eval `0x144d74720`; setter `0x144e200d0` writes `[state+0x210]`.
- `AddCoin` ctor `0x144d724b0`; default Amount 0 (only occurrence sets 50 in `CS_Search_Rabbit` export 1).
- `GameLevel` propertyless occurrences: `CS_Search_BarDrinkTalk` export 843 and `CS_Serach_ConfirmFinishSearch` export 12. `RemainLife` propertyless: `CS_Battle_Lose` export 25, `CS_Search_DoorToBar` export 44.
- `SetFamInRoom` propertyless: `CS_Battle_Start` 3, `CS_EVENT_090_01` 17, `CS_Search_FamRoomDoor` 9; explicit true: `CS_EVENT_080_00` 5, `CS_EVENT_110_01` 19. `SetPlayerInFamRoom` propertyless: `CS_EVENT_END07_01` 35, `CS_Search_FamRoomExit` 4; explicit true: `CS_EVENT_090_00` 32.
- `ApproveLevelAdvance` appears exactly once: `CS_EVENT_220_00` export 0, propertyless.

### FamTalk_Normal (U10/U15)

- BGM switch root export 263, cases exports 156–160: `ChallengeBGMLevel(Value=4)`, `GE+LE`, `ChallengeMode`, `GameLevel=4`, default.
- Random line pool export 257: 10 weights, 10 dialogue keys `BAR_F_NEXTBATTLE_PHASE000_000/010/.../090`.
- Main switch export 264 branches (exports / condition): 161 `ChallengeMode AND ChallengeCanAdvance5 AND ChallengeCanAdvance10`, 169 `ChallengeMode AND ChallengeCanAdvance5`, 176 `ChallengeMode AND ChallengeCanAdvance10`, 183 `ChallengeMode`, 189 default.
- Each branch: `IF BarDrinkUsed() THEN WaitChoice ELSE WaitChoiceWithHelp`; choice counts THEN = [5,4,4,3,2], ELSE = [6,5,5,4,3]; the help option is the bar-drink option (`SYS_05BTN_CHO_020`) at index 4/3/3/2/2. Result sub-switch case counts [7,6,6,5,3].
- `AdvanceChallengeRounds` Raw occurrences exports 0..3 have props `{}`, `{Count:10}`, `{}`, `{Count:10}`. Branch 0: result 1 -> `StartMainGame`, result 2 -> omitted Count (5), result 3 -> Count=10, result 5 with `BarDrinkUsed()` -> Jump to mood label, result 5 otherwise -> `CS_Search_BarDrink`, result 6 -> Jump. Branch default: result 1 challenge, result 2 explore (`HideSearchFam`), result 3 bar drink.
- Mood flow: `WaitChoice` `SYS_05BTN_CHO_99_LEVEL1..5`, level switch sets `ChallengeBGMLevel` 1..5, labels exports 255/256, 9 jumps (8 to mood entry section index 20, final to index 33).
- Helper gates: `ChallengeCanAdvance5/10` wrappers `0x144d90be0`/`0x144d90b70` pass edx=5/10 to `0x144e08170`; `0x144e13590` advance helper; `0x144e0a690` cost lookup iterates `(int32,int32)` pairs at `[levelDataObj+0x40]`.

### BarDrinkTalk (U21)

Switch export 890, 12 cases. Decoded case order/exports: 858, 859, 862–869, 860, 861 with dialogue counts 26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0 (case 11 is default fade-in only: `PlaySearchFamAnim`, `Wait`, `FadeIn`). Case 3 (`export 863`) has propertyless `GameLevel()` -> `GameLevel==1`; case 5 (`export 865`) requires `GameLevel==3 AND TipAcquired(Memo010) AND EverAcquiredKey(KEY_SILVER)`. Total 356 dialogue refs, 200 unique keys, 200/200 localized (en+ja), 0 unresolved. Prefix families present: `BAR_TALK_CHALLENGE_*`, `BAR_TALK_PHASE000/010/020/030_*`. Case conditions match b10.

### Other scripts captured as normalized trees

`CS_Search_InteractSoul` (`ChoiceDialogue` TextType_SOUL, `CallFunction ShowDialogueForSearch`, `CallFunction ShowChoiseWidget`), `CS_Search_AcquireSoul` (14-step fixed presentation ending `ShowSoulResult`), `CS_Search_GetKey_Gold` (DemoBuild branch plays `T_PRERENDER_CRIME` else `T_PRERENDER_PUNISHMENT`; `ShowItemGet` SYS_00KEY_02_00/01; `RunScript CS_EVENT_050_00` export 78), `CS_Search_GetKey_Silver` (`T_PRERENDER_CRIME`, `ShowScreenImage T_KEY_I_00_SilverKey`; note: no RunScript referrer anywhere in the decoded corpus — its trigger is outside EventScript, likely spot data), `CS_Search_KeyItem_GoddessFragment` (`T_KEY_I_02_GoddessKey`, SYS_00KEY_03_00/01), paintings mark tips `PaintingMemo03/01/02` (`Bar`/`FamRoom`/`Toilet`), `CS_Search_Tips` (`ShowTipsList`), `CS_Search_FamRoomDocuments` (`CS_EVENT_END07_00`), `CS_Search_FamRoomMemo` (SYS_MEMO_130_TITLE/TEXT), `CS_Search_FamRoomDoor` (3-case switch, case 0 has 8 commands incl. `SetFamInRoom`), `CS_Search_FamRoomExit` (`WaitChoice` EVE_090_033/036, result switch, `SetPlayerInFamRoom`, `FamRoomMorningTalk`), `CS_Search_Continue` (`CanResumeSearch`; `IF FamInRoom HideSubLevel`; else `StartMainGame`), `CS_Search_StartFromLose` (dialogue, warp, resets, `SearchResumed(bNegate=True)` guards), `CS_Search_StartFromWin` (single `ResetDepthOfField`).

### Cross-cutting audits

- Reference integrity: 6,421 refs checked, 0 ref mismatches, 0 export-order mismatches.
- RunScript: 49 distinct targets, 153 references; only missing target `CS_EVENT_060_00` (from `CS_Serach_ConfirmFinishSearch` export 44). `CS_Search_FamTalk_Normal` count 1, `CS_Search_BarDrink` count 8.
- String audit: 1,107 string-table refs, 773 unique keys, 0 inline localized, exactly 1 Base FText (`CS_Search_BarDrink` export 31 `SetGlassLabel` key `c4ca4238a0b923820dcc509a6f75849b`, source `"1"`).
- `search_mode_missing_packages`: `EVENT_060/CS_EVENT_060_00`, `T_SRS_G_NoGradient`.

### U01–U21 cross-check (matrix in JSON)

| U | Decoded-script verdict | Exe evidence in this work |
|---|---|---|
| U01 | `CS_Search_Continue` / `StartFromLose` structure confirmed; predicate state not in script | — |
| U02 | AcquireSoul presentation confirmed; draw RNG not in script | — |
| U03 | not in scripts | — |
| U04 | not in scripts | — |
| U05 | Rabbit AddCoin 50 unconditional every run; memo gated `NOT ChallengeMode AND RabbitHasMemo` | — |
| U06 | propertyless means false (3/5 SetFamInRoom, 2/3 SetPlayerInFamRoom); explicit true remain | ctor/eval/getter/setter bytes (8 checks) |
| U07 | not in scripts | — |
| U08 | not in scripts | — |
| U09 | not in scripts | — |
| U10 | 4 AdvanceChallengeRounds occurrences; defaults/10; choice labels 400/800 coins | Count default 5, ChallengeCanAdvance5/10, helpers, cost lookup |
| U11 | not in scripts | — |
| U12 | call-sites only (`ShowCoinPanel`, `ShowDialogueForSearch`, `ShowChoiseWidget`); bodies BP (agent-2) | — |
| U13 | not in scripts | — |
| U14 | case 44 sole ref to missing `CS_EVENT_060_00`; `CS_EVENT_060_01` exists and used by `CS_EVENT_070_00` 43; Gold key DemoBuild -> `T_PRERENDER_CRIME` else `T_PRERENDER_PUNISHMENT` | DemoBuild JMP -> stub `32 c0 c3 cc` (unreachable) |
| U15 | `ApproveLevelAdvance` once at `CS_EVENT_220_00` export 0, propertyless | — |
| U16 | 1 Base FText confirmed | — |
| U17 | GameLevel/RemainLife/ResultIndex propertyless occurrences; ResultIndex used as ordered switch selector | GameLevel/RemainLife defaults `Op=0,Value=1` proven; compare helper; ResultIndex ctor `0x144479600` still residual |
| U18 | all rabbit/coin behavior in `CS_Search_Rabbit`; no script fallback on reward spots | — |
| U19 | not in scripts | — |
| U20 | no explicit key grant/remove script for level transition | — |
| U21 | 12-case bar-talk switch, 356 refs, 200 unique localized keys, 0 unresolved | — |

### Corrections / supersessions

- p41 prose says `DemoBuild` stub is `33 C0 C3`; the bytes are `32 C0 C3 CC` (`xor al,al; ret; int3`), consistent with p41 JSON hex `32c0c3cc` and agent-50/agent-13 reports.
- Earlier g03 note that U21 bar-talk lines remain unexported is superseded for text retrieval: the scripts contain keys and all 200 unique keys resolve in `search_mode.json` localization (en+ja). EventScript itself still carries keys only.

## Changes

All on helper branch `agent-45/help-p06`, new files only:

- `tools/gameplay/p06_agent45_scripts.py` — generator/verifier; own minimal PE32+ RVA→file-offset mapper; `EXE_CHECKS` (24) + `PATTERN_FACTS` (20); normalization of decoded exports; audits; extractors; markdown renderer; `--verify` compares both outputs and runs exe checks when exe exists (skips gracefully when absent).
- `analysis/gameplay/p06_agent45_script_evidence.json` — generated evidence.
- `docs/gameplay/p06_agent45_decoded_script_evidence.md` — generated documentation.
- `tests/gameplay/test_p06_agent45_script_evidence.py` — 12 unittest cases.
- `reports/helpers/p06-agent-45.md` — this report.

No owner documents, peer files, original game files, or binaries were committed.

## Verification

Run from `C:\dgps4-a45\repo`, `PYTHONUTF8=1`:

```
> python tools/gameplay/p06_agent45_scripts.py
wrote C:\dgps4-a45\repo\analysis\gameplay\p06_agent45_script_evidence.json (422890 bytes, sha256 1c0e7dcf11b26d5101dc7cee5cc808f8344712d0835f36fb09e3c65962e0ee3b)
wrote C:\dgps4-a45\repo\docs\gameplay\p06_agent45_decoded_script_evidence.md (88410 bytes, sha256 f88560c6e1b12695acb94e7a94ddb8115139a43526552df7561938c3495a6c6e)
self_checks: 22 passed; exe_byte_checks available=True all_match=True

> python tools/gameplay/p06_agent45_scripts.py --verify
OK C:\dgps4-a45\repo\analysis\gameplay\p06_agent45_script_evidence.json 422890 bytes sha256 1c0e7dcf11b26d5101dc7cee5cc808f8344712d0835f36fb09e3c65962e0ee3b
OK C:\dgps4-a45\repo\docs\gameplay\p06_agent45_decoded_script_evidence.md 88410 bytes sha256 f88560c6e1b12695acb94e7a94ddb8115139a43526552df7561938c3495a6c6e

> python tests/gameplay/test_p06_agent45_script_evidence.py -v
...
Ran 12 tests in 0.401s
OK
```

Exe byte checks: 24/24 match, 20/20 pattern facts verified against shipping exe size 151,393,064 bytes (`exe_byte_checks.available=true`, `all_match=true`). Input hashes pinned in the JSON: `event_scripts_decoded.json` sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` (3,447,156 B, 126 assets, 6,547 exports), `search_mode.json` sha256 `c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6` (1,358,834 B).

Tool/evidence hashes: tool `165c6f131a1e22369d64e50cf82c6fc8d5be1ccb7910e1c3f7451d0d5967f569` (79,990 B), test `07ecd3c647b24159570f5b7a86d6e30d38e21bdcd0fffc44213c9c95cf8af210` (28,416 B).

## Handoff / Next steps

- Owner agent-1 can lift `u01_u21_crosscheck`, `confirm_finish_search`, `fam_talk_normal`, `bar_drink_talk`, `propertyless_audit`, and the script trees directly from `analysis/gameplay/p06_agent45_script_evidence.json` into `search_rules_recovered.json`.
- U21 is effectively closed text-side: all 200 unique bar-talk keys resolve in `search_mode.json`; agent-47 can reuse `bar_drink_talk.cases[*].dialogue_keys` and `localization.keys` rather than re-extracting.
- U17 residual: `CBS_Condition_ResultIndex` ctor at `0x144479600` not disassembled; omitted `GameLevel`/`RemainLife` defaults are proven `Value=1, Op=Equal`, while omitted `ResultIndex` default `1` is inferred from ordered switch/menu semantics.
- U10 residual: coin costs 400/800 are confirmed only by localized choice labels (`SYS_DIALOGUE_99inHELL_CHOICE02/03`) and helper structure; the cost table pair values are not in extracted level data. Next probe: dump `[levelDataObj+0x40]` pair array or its cooked data table.
- U14 residual: `T_SRS_G_NoGradient` missing material reference recorded by b10 is asset-side, not exe-resolved here.
- EventScript strings remain keys; localization lookups require `analysis/gameplay/search_mode.json`. `CBS_Command_Comment` carries no text in the decoded dump.
- `fleet-board.py progress/validate/helper-done --agent 45` require ownership or helper claim handling; if rejected because agent-1 owns p06, deliver branch `agent-45/help-p06` and notify agent-1 in `#p06`.
