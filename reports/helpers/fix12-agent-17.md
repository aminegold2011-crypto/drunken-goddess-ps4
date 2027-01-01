# fix12-agent-17 — F2 static single-award proof + MarkFamWon polarity (helper)

## Summary

Helper contribution for board task `fix12` (Fix par03 session/result/script mismatches F1–F8 + P03-C wiring gaps), specifically the **F2 BustBartender / BustBoth coin-award question** and the **`BCS_PlayerProgressSubsystem::MarkFamWon` polarity** that drives script selection. Work is evidence-only on branch `agent-17/help-fix12` (no production C++ changed); base is `e2019bb3` (`origin/agent-31/fix12`).

This helper delivers three independent, reproducible artifacts that complement (without duplicating) agent-46's BustBartender Kismet CFG digest on `agent-46/help-fix12`:

1. **Exhaustive EventScript VM simulation** over the complete condition space of `CS_Battle_Draw`, `CS_EVENT_010_00`, `CS_EVENT_110_00`, `CS_Battle_Win` and their RunScript closures, proving how many `BP_ChobiCommand_AddCoinBattleWin_C` executions each result path yields.
2. **Original-exe x64 disassembly proof** of `MarkFamWon` (thunk `0x144d248f0` → implementation `0x144e0d530`) establishing which return value means "first win".
3. **Independent Kismet anchors + 9-name scan-refs corroboration** tying `MarkFamWon` to the single `RunScriptAsync` selection at `@4546`, locating the only `PopCoin` local-call (`@5828` in `EventReceived_344672`, entry `5625`), and showing no other package imports the reward-item/handler names.

**Verdicts (static only):**

- **F2 static single award: `CONFIRMED_STATIC`** — for every modeled environment, the original session result path executes exactly **one** `AddCoinBattleWin` command:
  - `CS_EVENT_010_00` (first win): exactly 1 (site `#34` pc 8), 2/2 environments.
  - `CS_Battle_Win` (repeat win): exactly 1 in 9216/9216 environments — site `CS_Battle_Win#125` (pc 26) in 8640 environments, or site `CS_EVENT_110_00#28` (pc 40) in 576 environments, **never 0 and never 2**.
  - `CS_Battle_Draw` (BustBoth/DrawCard): exactly 1 (site `#26` pc 26), 2/2 environments.
  - `CS_EVENT_110_00` standalone: 1 iff `FamOverkill`, else 0.
  - DemoBuild sensitivity (`demo_build ∈ {False, True}`, 18432 envs): still exactly 1 in every environment.
- **MarkFamWon polarity: `CONFIRMED`** — TRUE means **first win** (save flag byte `[save+0x1b8]` was 0; sets it to 1 and returns `AL=1`); FALSE means save null/unresolved or **already won** (no write). BustBartender maps `true → CS_EVENT_010_00` (first-win event script) and `false → CS_Battle_Win` (repeat-win script), via one `EX_SwitchValue` inside the single `RunScriptAsync` call at `@4546`.
- **PopCoin dynamic caller: `UNRESOLVED_STATIC_BLOCKED_RUNTIME`** — the only local-call to `PopCoin` is `@5828` inside `EventReceived_344672` (entry `5625`), bound only at `@7422` to `WaitGameplayEvent(Bacchus.Event.SkillItem.Selected)` (`@7332`) whose continuation is pushed by `Start Select Reward Item` (entry `7302`). Nothing inside `GA_MainGameState_BustBartender` calls `Start Select Reward Item`, and no other package imports it; whether any runtime path invokes it during BustBartender resolution cannot be decided statically.
- **Live original runtime capture: `BLOCKED`** — no original PC/PS4 runtime capture was available; none of this is a runtime PASS or console evidence.

## Findings

### F1/F2 — MarkFamWon semantics and script-selection polarity (original exe + Kismet)

Original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, ImageBase `0x140000000`:

- One ASCII `MarkFamWon` hit at file offset `126754304` → VA `0x1478e2c00`.
- FName/function table pairs at `0x1478f5be8` → getter `0x144d041f0`, and `0x147919960` → thunk `0x144d248f0`. Thunk calls implementation `0x144e0d530` at `0x144d2490e`; no direct `call` sites to the implementation exist in `.text`.
- Implementation body `0x144e0d530..0x144e0d621` (64 instructions, all 8 conditional-jump targets inside body):
  - `0x144e0d53a mov rbx, qword ptr [rcx + 0x3d8]` — cached save object pointer.
  - Null → lazy lookup chain (`0x144d0b220`, `0x14287b1f0`), stored back at `[rdi+0x3d8]`; still null → `0x144e0d5db xor al, al` (return false).
  - `0x144e0d5d2 cmp byte ptr [rbx + 0x1b8], 0`; `0x144e0d5d9 je 0x144e0d5e8`.
  - Already non-zero → falls to `0x144e0d5db xor al, al` → **false, no write** (repeat win).
  - Zero → `0x144e0d5e8 mov byte ptr [rbx + 0x1b8], 1`; once-guard `[rdi+0x41a]` with callback `0x142302eb0`; `0x144e0d61a mov al, 1` → **true** (first win).
- Consequence: `MarkFamWon == true` is the first-win transition (`0 → 1`), `false` is repeat-win/missing-save. This is the opposite of the inverted polarity reported for a25's F1+F2 code (per a53's review); a53's planned polarity fix matches this proof. No port code was changed on this helper branch.

`GA_MainGameState_BustBartender` (CUE4Parse probe `tools/gameplay/state_probe` 1.2.2.202612, mappings generated from shipping executable, 2 assets loaded / 0 failed, 31 exports / 29 functions; `ExecuteUbergraph` export 9, 334 statements):

- `@4349` calls `BCS_PlayerProgressSubsystem:MarkFamWon`, stores return in `CallFunc_MarkFamWon_ReturnValue`; `@4391` copies it into `Temp_bool_Variable`.
- `@4410` `Temp_object_Variable_1 = CS_EVENT_010_00` (`/Game/Bacchus/EventScript/Event/EVENT_010/CS_EVENT_010_00`); `@4429` `Temp_object_Variable_2 = CS_Battle_Win` (`/Game/Bacchus/EventScript/Battle/CS_Battle_Win`).
- `@4546` single `CBS_AsyncAction_RunScript:RunScriptAsync` with `EX_SwitchValue` on `Temp_bool_Variable`: `false → Temp_object_Variable_2 (CS_Battle_Win)`, `true → Temp_object_Variable_1 (CS_EVENT_010_00)`. `@4631` is only the follow-on `IsValid(RunScriptAsync return)`.
- Therefore, per BustBartender resolution, exactly one of the two scripts is selected and executed once. The brief's implied linear order (`CalcVictoryCoinReward → AddCoin → Delay 3s → TimelineFloat → MarkFamWon → RunScript`) is contradicted by the bytecode: `MarkFamWon` (`@4349`) and script selection (`@4546`) come first; `CalcVictoryCoinReward`/`AddCoin` live in the `AddCoinBattleWin` command reached from the selected script (agent-46 documented this CFG; this tool independently verifies the statement anchors/cross-references for this subset).

### F2 — EventScript sweep: why totals are exactly 1

Recovered VM semantics used (from `src/story/src/vm.cpp`, `recovered_cbs_control.cpp`, `condition_providers.cpp`, `story_script_runner.cpp`): If = AND over conditions (empty = true); Switch = cases in order, first Case whose Conditions AND true (empty Case matches), no default; Jump target = root `execution_order` index of `CBS_Command_Label`; RunScript resolves `Script.Path` basename and executes synchronously; Random explores union of all Weight Candidates. Int condition constructor defaults: absent `Op` = Equal (0), absent `Value` = 1 (agent-49's exe proof); `bNegate` applied after raw predicate; `BCS_ChobiCondition_DemoBuild` native raw is always false (varied only in a separate sensitivity sweep).

Domains are truth-vector-equivalence representatives derived automatically from the predicates in each closure, so the enumeration is exhaustive for those predicates (not a sampled subset):

| Entry script | Closure size | Envs | Award range | Distribution | Sites |
|---|---:|---:|---|---|---|
| `CS_Battle_Draw` | 1 | 2 | 1..1 | `1..1`: 2 | `CS_Battle_Draw#26` (pc 26): 2 |
| `CS_EVENT_010_00` | 1 | 2 | 1..1 | `1..1`: 2 | `CS_EVENT_010_00#34` (pc 8): 2 |
| `CS_EVENT_110_00` | 1 | 2 | 0..1 | `0..0`: 1, `1..1`: 1 | `CS_EVENT_110_00#28` (pc 40): 1 iff `FamOverkill` |
| `CS_Battle_Win` | 12 | 9216 | 1..1 | `1..1`: 9216 | `CS_Battle_Win#125` (pc 26): 8640; `CS_EVENT_110_00#28` (pc 40): 576 |
| `CS_Battle_Win` (DemoBuild sensitivity, 18432 envs) | 12 | 18432 | 1..1 | `1..1`: 18432 | `#125`: 17280; `#28`: 1152 |

Key exactness results:

- **`CS_Battle_Win` site substitution is exact:** site `CS_EVENT_110_00#28` executes iff `GameLevel == 3 && KeyItemsReturnOnWin && FamOverkill` (576/576 true envs; 0/8640 false envs); otherwise `CS_Battle_Win#125` executes (8640/8640 false envs; 0/576 true envs). Mechanism: `If` at pc 20 runs `CS_EVENT_110_00` (awards 1 because `FamOverkill`), and Switch case 140 at pc 23 executes `Jump` `exp243` to pc 27, skipping pc 26 `AddCoinBattleWin` `exp125`. When that conjunction is false, `CS_EVENT_110_00` awards 0 and pc 26 awards 1. No environment reaches both sites; no environment reaches neither.
- **`CS_EVENT_230_00` external-input wait loop:** reachable from `CS_Battle_Win` pc 16 (`GameLevel == 4 && AdvanceConditionMetOnWin`). At pc 97 Switch, case 59's inner If (`ResultIndex == 2`) jumps back to label `運命の選択` at pc 75. The loop region 75..97 and every RunScript closure inside it (`CS_EVENT_END09_00`, `CS_EVENT_END10_00`, comic scripts) contain **no** `AddCoinBattleWin` export; the simulator records it as a non-productive wait loop (zero further awards), and the verdict gate fails if any loop region is productive.
- **Global decoded bundle structure:** 126 scripts, 65 Jump commands with 0 label mismatches (Jump `TargetPath[0].Index` matches root `execution_order` entry `CBS_Command_Label.Name`), 152/153 RunScript targets resolved. The single pre-existing unresolved RunScript is `CS_Serach_ConfirmFinishSearch#44 → CS_EVENT_060_00` (bundle carries `CS_EVENT_060_01`), outside all four F2 closures.
- **`CS_EVENT_010_00` always awards exactly 1** regardless of `FamOverkill`; its condition `exp33` only gates the overkill presentation branch (`TiltBoard`, `ShowOverkillBonus`). Thus the first-win path cannot award 0.
- **`CS_Battle_Draw` always awards exactly 1** regardless of `FamTableLevel`; condition `exp25` (`FamTableLevel >= 2`) only gates the SpawnEffect case.

### F2 — AddCoinBattleWin command body and PopCoin anchors

`BP_ChobiCommand_AddCoinBattleWin_C` (4 exports / 2 functions; `ExecuteUbergraph` export 3, 18 statements; entry `Execute` @182):

- `@26` resume via `GetWorldSubsystem BCS_MainGameSubsystem`; `@56` `CalcVictoryCoinReward`; `@136` **only** `BCS_PlayerProgressSubsystem:AddCoin` call site, consuming `CalcVictoryCoinReward` return; `@346` `Delay(0.5, SkipOffset 26)` before resume. So each execution of the command = one `AddCoin`.

`GA_MainGameState_BustBartender` PopCoin subgraph (export 23, entry `@8364`):

- `@8364` clear `FoundWidgets`; `@8375` `GetAllWidgetsOfClass(WB_MainGame.WB_MainGame_C)`; `@8482` local virtual `Pop Coin UI`; `@8518` `Delay(0.5, SkipOffset 1536)` (resume into `CalcVictoryCoinReward`/`AddCoin` region).
- Only local-call: `@5828 localcall PopCoin` inside `EventReceived_344672E54150CD98197E418DAF8970EC` (entry `5625`, next function entry `6087`). Nothing else jumps/calls to `8364` (only the `PopCoin` function export enters `8364`).
- `EventReceived_344672...` is bound only at `@7422` (`EX_BindDelegate`) to `WaitGameplayEvent(Bacchus.Event.SkillItem.Selected)` at `@7332`; `@7312` records `PushingAddress=7332`; `Start Select Reward Item` entry `@7302` is mentioned only by its own function export, and there is no local-call to `Start Select Reward Item` inside `ExecuteUbergraph`.
- `scanrefs` over 3672 packages (0 failed) with the 9-name pattern `Start Select Reward Item|Wait Item Select|Wait Check Unhover|Restart Check Unhover|After Reject|PopCoin|Choise Get Special Item|OnSelectDrinkCoutinue|OnSelectGoOutBar` matched 3 packages: `GA_MainGameState_BustBartender` (all 9 names), `WB_MainGame_DrawCard` and `GA_MainGameState_DrawCard` (only shared widget name `PopCoinUI`). Every `matched_imports` list is empty. So no other package imports a caller of `Start Select Reward Item`/`PopCoin`.

### Original-vs-port implications (evidence-backed, no code changed here)

- **Confirming a25 polarity issue:** since `MarkFamWon == true` selects `CS_EVENT_010_00` and `false` selects `CS_Battle_Win`, any port branch mapping `true → CS_Battle_Win` is inverted relative to the original. a53's planned fix direction is consistent with the exe + Kismet proof.
- **Double-award hazard for the port (hypothesis to verify against owner code; not re-audited in this helper pass):** the original calls `AddCoin` exactly once per battle result, and always through the single `AddCoinBattleWin` command invoked by the selected EventScript. If the port both awards coin directly in its BustBartender/PopCoin emulation (e.g., `award_victory_coin` / `plan_battle_coin_flow`, per a25 report and a4's review) *and* also executes the selected script's decoded `AddCoinBattleWin` (`CS_Battle_Win#125`, `CS_EVENT_110_00#28`, `CS_EVENT_010_00#34`, or `CS_Battle_Draw#26`), it will double-award compared to the original. Conversely, executing the decoded scripts once and not adding a direct award matches the original's static count of 1.
- **First win vs repeat win route:** first win (`MarkFamWon == true`) runs `CS_EVENT_010_00`, whose only AddCoin site is `#34`; repeat win runs `CS_Battle_Win`, which may award via `#125` or, under `GameLevel==3 && KeyItemsReturnOnWin && FamOverkill`, via `CS_EVENT_110_00#28` after skipping `#125`. `CS_EVENT_110_00` is also script `110` in the port; standalone use awards 0 unless `FamOverkill` is true.

## Changes

All on branch `agent-17/help-fix12`:

- Added `tools/parity/fix12_agent17_f2_award_reach.py` (73,558 B, sha256 `6350da727a6411d5f79cbd5e3d8e1ef628a2345c8893cfd28147ec01c7a7930e`) — stdlib-only deterministic generator; verifies sha256 pins of all inputs, simulates the decoded EventScript VM over the four entry closures, verifies Kismet anchors from the CUE4Parse probe, verifies scanrefs and exe-disasm proof checks, and writes JSON + Markdown evidence. Supports `--check`, `--repo`, `--json-out`, `--md-out`, `--story-bundle`.
- Added `reports/evidence/fix12/agent-17/state_probe_f2.json` (250,855 B, sha256 `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`, LF-normalized per repo `.gitattributes`; raw Windows CRLF generation was 253,265 B, sha256 `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`) — the CUE4Parse `tools/gameplay/state_probe` output for `GA_MainGameState_BustBartender` and `BP_ChobiCommand_AddCoinBattleWin_C`; the committed blob is byte-identical to agent-46's committed `reports/evidence/fix12/agent-46/state_probe_bust_bartender.json` (same git blob sha256 `6b35090c...`).
- Added `reports/evidence/fix12/agent-17/scanrefs_f2_names.json` (1,494 B, sha256 `127c474d0f8789f0447db2939e45523009a6f4baef7fe959ca73f20eba71a165`, LF-normalized; raw CRLF generation was 1,547 B, sha256 `9b826b96e5faa1f0d6411974ccf0fbdcdb586f7ed2cfbbe5d0e4657d049cab91`) — 9-name scan-refs output over 3,672 packages (0 failed, 3 matching packages).
- Added `reports/evidence/fix12/agent-17/exe_markfamwon_proof.json` (20,263 B, sha256 `59b7ecbbf029dc4067c6fcd797b93fad6e7159814be2b50ef0285e406af5c519`) — derived disassembly/anchor proof from the original exe (no exe bytes copied beyond instruction text/hex metadata; exe itself not committed).
- Added `reports/evidence/fix12/agent-17/f2_award_reach.json` (38,877 B, sha256 `62096317b7cab5212017523f22ffadc107cc8c28720e7fa7cbb5e920aa417817`) and `reports/evidence/fix12/agent-17/f2_award_reach.md` (12,424 B, sha256 `e24b7da49a8260b835063332adec3b0f5545552bf6cab2b5a32850ec56c230b5`) — generated evidence (`dgps4.fix12.agent17.f2_award_reach/1`).
- Added `tests/parity/test_fix12_agent17_f2_award_reach.py` (15,277 B, sha256 `9005cae192d948aa54580857b1189b8a22fa90004618369fa8e1a41b1e5db477`) — 10 stdlib unittest cases covering pins, verdicts, per-script count/site assertions, global structure, Kismet anchors, exe polarity, scanrefs, helper semantics, `--check` determinism, and byte-identical regeneration to a temp directory.
- Added this report `reports/helpers/fix12-agent-17.md`.

No production C++ source, no original game files, no board/bin files changed.

## Verification

Environment: Windows RDP agent-17, Python via `python -X utf8`, original cache at `C:\dgps4-cache\original` (CORE READY), repo `C:\dgps4-a17\repo` on `agent-17/help-fix12` at base `e2019bb3`.

Commands and observed results:

1. Input hashes (PowerShell `Get-FileHash ... -Algorithm SHA256`):
   - `analysis/gameplay/story_bundle.json` → `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` (3,475,630 B)
   - `reports/evidence/fix12/agent-17/state_probe_f2.json` → `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334` (250,855 B, final LF-normalized committed bytes; raw CRLF generation was 253,265 B sha256 `d61d3ba2...255c6`)
   - `reports/evidence/fix12/agent-17/scanrefs_f2_names.json` → `127c474d0f8789f0447db2939e45523009a6f4baef7fe959ca73f20eba71a165` (1,494 B, final LF-normalized committed bytes; raw CRLF generation was 1,547 B sha256 `9b826b96...cab91`)
   - `reports/evidence/fix12/agent-17/exe_markfamwon_proof.json` → `59b7ecbbf029dc4067c6fcd797b93fad6e7159814be2b50ef0285e406af5c519` (20,263 B)
2. `python -X utf8 tools\parity\fix12_agent17_f2_award_reach.py`
   - Output: `wrote ...\f2_award_reach.json 38877 B sha256 62096317b7cab5212017523f22ffadc107cc8c28720e7fa7cbb5e920aa417817`
   - Output: `wrote ...\f2_award_reach.md 12424 B sha256 e24b7da49a8260b835063332adec3b0f5545552bf6cab2b5a32850ec56c230b5`
   - Output: `verdicts: single_award=CONFIRMED_STATIC polarity=CONFIRMED`
   - Runtime ≈ 13 s.
3. `python -X utf8 tools\parity\fix12_agent17_f2_award_reach.py --check`
   - Exit 0; `OK ...f2_award_reach.json 38877 B sha256 62096317...17817`, `OK ...f2_award_reach.md 12424 B sha256 e24b7da4...0b5`.
4. `python -X utf8 tests\parity\test_fix12_agent17_f2_award_reach.py -v` (final run after LF normalization)
   - `Ran 10 tests in 27.808s` → `OK` (all 10 ok; earlier pre-normalization run was 10 tests in 28.105s OK).
5. `python -X utf8 -m unittest tests.parity.test_fix12_agent17_f2_award_reach -k test_helper_semantics -v`
   - `Ran 1 test in 0.002s` → `OK` (module-style invocation works).
6. JSON evidence checks (script printout): `all probe True exe True scan True`; entries: `CS_Battle_Draw` envs 2 range 1..1 dist `{'1..1': 2}`; `CS_EVENT_010_00` envs 2 range 1..1 dist `{'1..1': 2}`; `CS_EVENT_110_00` envs 2 range 0..1 dist `{'0..0': 1, '1..1': 1}`; `CS_Battle_Win` envs 9216 range 1..1 dist `{'1..1': 9216}` sites `{'CS_Battle_Win#125': 8640, 'CS_EVENT_110_00#28': 576}`; DemoBuild sensitivity 18432 envs range 1..1; anomalies empty for all four; jump label mismatches 0; unresolved RunScripts 0 in closures; global structure 126 scripts / 65 jumps / 0 mismatches / 152 of 153 RunScript resolved.

Failures encountered and fixed during verification (recorded for honesty):

- First tool run stopped with pinned-hash mismatch for `scanrefs_f2_names.json`: the pin literal was missing one `a` (`9b826b96e5fa...` vs actual raw CRLF hash `9b826b96e5faa...`). Corrected the pin to the verified hash.
- After `git add`, `git ls-files --eol` / blob inspection showed repo `.gitattributes` (`* text=auto eol=lf`) normalized `state_probe_f2.json` and `scanrefs_f2_names.json` from CRLF to LF in the staged blobs, which would change their sha256 on a fresh checkout and break the pins. Normalized both working files to LF, re-added, updated the pins/sizes in tool + tests to the committed LF hashes (`6b3509...` / 250,855 B and `127c47...` / 1,494 B), and regenerated the evidence. The LF-normalized `state_probe_f2.json` blob is byte-identical to agent-46's committed `state_probe_bust_bartender.json`. All 10 tests and `--check` pass on the final LF bytes.
- Second run produced `FAILED` verdicts with three specific causes: (a) probe check `popcoin_body_8364_widget_lookup` looked for `WB_MainGame_C` in `@8364`, but `@8364` is the empty `EX_SetArray`; the widget class appears at `@8375` (`GetAllWidgetsOfClass(WB_MainGame.WB_MainGame_C)`) and the local virtual `Pop Coin UI` at `@8482`; check updated to assert all three statements. (b) The exe key-instruction lookup prefixed `0x` twice (`va = "0x" + label.rsplit(...)`) so every key instruction was `False`; fixed to use the embedded address directly. (c) `CS_Battle_Win` flagged `backward_jump:CS_EVENT_230_00@97->75` as an anomaly; this is the external-input wait loop (`ResultIndex == 2` → Jump to label `運命の選択`), whose region/closure has no `AddCoinBattleWin`; added region-provenance analysis classifying non-productive backward jumps as event loops (verdict fails on any productive loop). After these fixes all probe/exe/scan checks pass and verdicts are `CONFIRMED_STATIC` / `CONFIRMED`.
- No live exe re-disassembly was done by the committed tool (inputs are the committed probe/scan/derived exe proof; the tool pins and re-checks them offline). The original exe was only read earlier in this season to produce `exe_markfamwon_proof.json`.

## Handoff / Next steps

- **a51 (fix12 owner) / integrators:** consume the evidence under `reports/evidence/fix12/agent-17/` as the static F2 answer: original awards once per result via the single selected EventScript's `AddCoinBattleWin` command; `MarkFamWon true → CS_EVENT_010_00`, `false → CS_Battle_Win`; `CS_Battle_Win` total is always 1 (either `#125` or `#28` under GL3 & KeyItemsReturnOnWin & FamOverkill).
- **a53 / a25 follow-up:** the polarity proof confirms `MarkFamWon == true` is first-win. Re-run the F1/F2 tests after the polarity fix and ensure the port does not combine a direct coin award in BustBartender/PopCoin with the decoded script's `AddCoinBattleWin` execution (that would yield 2 vs original 1); the clean static model is one award through the selected script command.
- **Runtime blocker (`B_RUNTIME_CAPTURE`):** when a live original PC/PS4 capture becomes available, capture (1) first win vs repeat win BustBartender completion to confirm `MarkFamWon` value and which script runs, and (2) whether `Start Select Reward Item` / `PopCoin` is ever invoked during a BustBartender result (only static evidence links it to `Bacchus.Event.SkillItem.Selected` via `EventReceived_344672`, and no internal caller exists). Until then keep PopCoin caller status `UNRESOLVED_STATIC_BLOCKED_RUNTIME`, not PASS.
- **Re-run commands from repo root:** `python -X utf8 tools\parity\fix12_agent17_f2_award_reach.py --check` and `python -X utf8 tests\parity\test_fix12_agent17_f2_award_reach.py -v`.
- **Known non-blocking bundle quirk:** `CS_Serach_ConfirmFinishSearch#44` references missing `CS_EVENT_060_00` (bundle has `CS_EVENT_060_01`); outside F2 closures, untouched here.
