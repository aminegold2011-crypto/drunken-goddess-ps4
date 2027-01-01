# fix12 — agent-54 helper: `B_BUST_BRANCH` Kismet CFG + witness paths for `GA_MainGameState_BustPlayer`

## Summary

Independent static close-out of the bytecode half of `B_BUST_BRANCH` (par03
F4 / sessions branch), on helper branch `agent-54/help-fix12` based on owner
WIP `e2019bb3`.

Delivered on the branch:

- `tools/parity/fix12_agent54_bust_player_cfg.py` (67,055 B, sha256
  `f8e9329468a4f538507653081e276cf7bef532dadda66b1f8c0aee56b03e424d`):
  stdlib-only parser/CFG builder + flow-stack interpreter + witness/digest
  generator over the derived Kismet listing from `tools/gameplay/state_probe`.
- `tests/parity/test_fix12_agent54_bust_player_cfg.py` (16,215 B, sha256
  `a46c34cf86d2d91b576084c1eab03d1e1b9e224c8ae815b424a5b86f42a43062`):
  9 unittest tests, fully offline (re-runs the tool over the committed probe
  JSON and requires byte-identical output).
- `reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json`
  (122,642 B, sha256 `efcee2833f12791831f58aa9ca63f28e9424f1fc1a195bdaf2373db67bdb34f7`):
  state_probe (CUE4Parse 1.2.2.202612, engine `GAME_UE5_8`) dump of
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset`.
- `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json`
  (100,606 B, sha256 `13541e091ff4e42e1f68ca0094dcfa889d954a5476984890ada04b52e8e723fb`,
  canonical digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`)
  and `.md` (8,761 B, sha256
  `f30b4f1953633b28a9e54b6b316506d76db285c1eecf5f1779f80f3b39390d91`):
  162 compact CFG statements, 16 wrapper entries, recovered call/branch
  sites, 27 simulated witness paths (all PASS), 20 invariants (all ok).

Result: the static half of `B_BUST_BRANCH` is resolved with reproducible
evidence. The live-capture half (actual executed command list / double
award observation on a real run) remains **BLOCKED** on this RDP (no capture
harness/emulator runtime); it is not claimed.

## Findings

All offsets below are statement offsets in
`ExecuteUbergraph_GA_MainGameState_BustPlayer` (17 functions, 162 statements
spanning byte offsets 0..4121; 19 exports, 86 names, 96 import count).

### Wrapper entries (16 wrappers; each calls ExecuteUbergraph with an IntConst entry)

| function | entry |
|---|---:|
| `Bust` | 3704 |
| `K2_ActivateAbility` | 863 |
| `Result` | 3628 |
| `Start CoinFlip` | 3275 |
| `OnPressed_Event` | 2078 |
| `OnPressed_Event_0` / `OnPressed_Event_1` | 4112 / 4113 |
| `OnFinish_37D1A22146FBFCF2625FB7B1BE50022B` | 4114 |
| `OnAborted_8DE477744C469914F1D5CBAECEB8B11F` | 61 |
| `OnCompleted_8DE477744C469914F1D5CBAECEB8B11F` | 305 |
| `OnFailed_8DE477744C469914F1D5CBAECEB8B11F` | 41 |
| `OnStarted_8DE477744C469914F1D5CBAECEB8B11F` | 329 |
| `OnAborted_6F6C47534C391EF16726079CE92C9E31` | 383 |
| `OnCompleted_6F6C47534C391EF16726079CE92C9E31` | 403 |
| `OnFailed_6F6C47534C391EF16726079CE92C9E31` | 349 |
| `OnStarted_6F6C47534C391EF16726079CE92C9E31` | 427 |

Every `On*` wrapper has 4 statements (leading `EX_LetValueOnPersistentFrame@0`
for the `Instance` parameter); the other 8 wrappers have 3 statements
(`EX_LocalFinalFunction` + `EX_Return@15` + `EX_EndOfScript@17`).

### VM semantics used (empirically consistent with the DoOnce/CFG shape)

- `@0 PushExecutionFlow(4119)`, `@5 ComputedJump(EntryPoint)`, `@4119 EX_Return`,
  `@4121 EX_EndOfScript`.
- `PushExecutionFlow X` pushes continuation X; `PopExecutionFlow` pops and jumps
  (empty stack ends the frame); `PopExecutionFlowIfNot(expr)` pops when expr is
  FALSE and falls through when TRUE (e.g. `@849`, `@3659` use `EX_False()` and
  always pop).
- `JumpIfNot` jumps to target when FALSE.
- Local Blueprint calls are nested ubergraph frames: `@26 Result` (resume
  `@40`) and `@3906 Bust` (resume `@3920`) are the only two local calls in the
  whole ubergraph.
- Under these semantics exactly 4 statements are dead: `@851`, `@862`,
  `@3661`, `@3672` (fallthroughs after the two `PopExecutionFlowIfNot(EX_False())`
  sites). 158/162 reachable.

### `K2_ActivateAbility` (`@863`)

- `@943 EqualEqual_IntInt(GetLP, 0)`; `@977 JumpIfNot -> 1462`.
- **LP==0** (fallthrough): `@991` empty `CBS_ScriptArgs`; `@1089 RunScriptAsync`
  `CS_EVENT_020_00`; `@1130 IsValid`; `@1159 PopIfNot(IsValid)` (invalid ->
  pop to `@4119` return, no binds); binds `OnStarted/OnCompleted/OnAborted/OnFailed_8DE`
  at `@1169/@1233/@1297/@1361`; AddMulticastDelegate `@1192/@1256/@1320/@1384`;
  `@1425 Activate`; `@1461 Pop -> @4119`.
- **LP!=0** (`@1462`): `@1492 GetLP`; `@1542 EX_SetMap` `RemainLife=GetLP` into
  `@1579 K2Node_MakeStruct_CBS_ScriptArgs.Ints`; `@1615 RunScriptAsync`
  `CS_Battle_Lose`; `@1656 IsValid`; `@1685 PopIfNot`; binds
  `OnStarted/OnCompleted/OnAborted/OnFailed_6F6C` at `@1695/@1759/@1823/@1887`;
  AddMulticastDelegate `@1718/@1782/@1846/@1910`; `@1951 Activate`; `@1987 Pop
  -> @4119`. `@1988` (`K2_EndAbility`) is **not** reached from activation; it
  is only reached from `Bust` LP!=0 via `@3901 Jump 1988`.

### Callback outcomes (simulated exactly, witnesses `callback_*`)

| callback set | OnStarted | OnCompleted | OnAborted | OnFailed |
|---|---|---|---|---|
| `8DE*` (LP==0, `CS_EVENT_020_00`) | no-op (`@329,@348`) | **GameOver** grant `@100` + `K2_EndAbility` `@290` (`@305 -> Jump @324 -> @80`) | **GameOver** grant `@100` + `K2_EndAbility` `@290` (`@61` falls to `@80`) | no-op (`@41,@60`) |
| `6F6C*` (LP!=0, `CS_Battle_Lose`) | no-op (`@427,@446`) | **`K2_EndAbility`** `@368` (`@403 -> Jump @422 -> @368`) | no-op (`@383,@402`) | **`K2_EndAbility`** `@368` (`@349` falls to `@368`) |

### Coin-flip chain (UI/widget/2s delay)

1. **`Start CoinFlip` (`@3275`)**: `@3275 Jump 2003` -> `@2003 Push 2013` ->
   `@2008 Jump 447` -> `@447 Create WB_CoinFlip_C`; `@500` assign instance
   `WB CoinFlip`; `@519 AddToPlayerScreen(0)`; `@566 Pop -> 2013` ->
   `@2013 BindDelegate OnPressed_Event`; `@2036 AddMulticastDelegate
   WB_CoinFlip.OnPressed`; `@2077 Pop -> @4119`. It does **not** create
   `WB_CoinFlipResult_C` and has **no caller** inside the ubergraph (search
   for `Start CoinFlip` in all 162 statements: 0 refs; no bind to it; export
   flags `FUNC_BlueprintCallable, FUNC_BlueprintEvent`). Who triggers it
   (another Blueprint, script, native code or player press) is NOT established
   by this asset (see Limitations).
2. **`OnPressed_Event` (`@2078`)**: `@2078 RemoveFromParent(WB CoinFlip)` ->
   `@2114 Jump 15` -> `@15 WB CoinFlip = None (EX_NoObject)` -> `@26 localcall
   Result` -> resumes `@40 Pop -> @4119`.
3. **`Result` (`@3628`)**, guarded by DoOnce (`Temp_bool_*_1`):
   - first call: `@3633 JumpIfNot(init=false) -> 3648` -> `@3648 init=true` ->
     `@3659 PopIfNot(EX_False())` pops to `@3673` -> `@3673 JumpIfNot(closed=false)
     -> 3688` -> `@3688 closed=true` -> `@3699 Jump 3280`;
     second call: `@3647 Pop -> 3673`, `@3687 Pop -> @4119` (no-op).
   - body (`@3280`): `@3280 Push 3325`; `@3285 KismetMathLibrary.RandomBool()`
     -> `CallFunc_RandomBool_ReturnValue`; `@3305 CoinFlip Result =
     CallFunc_RandomBool_ReturnValue`; `@3324 Pop -> 3325`; `@3325 Create
     WB_CoinFlipResult_C`; `@3378 SetBoolPropertyByName(widget, "IsFront",
     CoinFlip Result)`; `@3419 AddToPlayerScreen(0)`; `@3466
     AbilityTask_WaitDelay::WaitDelay(2.0)` (no SkipOffset); `@3492 IsValid`;
     `@3521 PopIfNot(IsValid)` (invalid -> pop to `@4119` return, no bind);
     `@3531 BindDelegate OnFinish_37D1A22146FBFCF2625FB7B1BE50022B`; `@3554
     AddMulticastDelegate WaitDelay.OnFinish`; `@3595 ReadyForActivation`;
     `@3627 Pop -> @4119`.
4. **`OnFinish_37D1...` (`@4114`)**: `@4114 Jump 4071` -> `@4071
   RemoveFromParent(WB_CoinFlipResult_C)` -> `@4107 Jump 3921` -> `@3921
   JumpIfNot(CoinFlip Result)`:
   - **FALSE** -> `@3906 localcall Bust` (nested frame); resume `@3920 Pop ->
     @4119`.
   - **TRUE** -> `@3935` get `BCS_MainGameSubsystem` -> `@3965
     GlassPlacementHandler.Shuffle(false)` -> `@4020 counter=0`, `@4043
     index=0`, `@4066 Jump 2610` -> loop header `@2610` `Array_Length(GlassesOnBoard)`
     `@2640`, `@2743 Less_IntInt(counter,len)`, `@2781 JumpIfNot -> 2827`;
     loop body `@2795 index=counter`, `@2822 Jump 2119`: `@2119 Push 2541`,
     `@2154 Array_Get`, `@2257 IsValid` + `@2286 PopIfNot(IsValid)->pop 2541`,
     `@2326 Array_Get`, `@2429 DynamicCast BP_Glass`, `@2465` cast success,
     `@2494 PopIfNot(bSuccess)->pop 2541`, `@2504 local virtual Restart` on
     cast glass (BP_Glass), `@2540 Pop -> 2541`; `@2541 Add_IntInt counter+1`
     (int const 1), `@2583 counter=result`, fall to `@2610`; exit `@2827`:
     `@2857 SendGameplayEventToAll(Bacchus.Event.Turn.End)` -> `@3050` get
     ASC -> `@3070 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C)`
     -> `@3260 K2_EndAbility` -> `@3274 Pop -> @4119`.

### `Bust` (`@3704`)

- `@3734 GetLP` (third GetLP in the asset, re-read at OnFinish time);
  `@3784 EqualEqual_IntInt(LP,0)`; `@3818 JumpIfNot -> 3837`.
- **LP==0** (fallthrough): `@3832 Jump 567` -> DoOnce (`Temp_bool_*`): first
  call `@567 Push 587` -> `@572 JumpIfNot(init=false) -> 838` -> `@838
  init=true` -> `@849 PopIfNot(EX_False()) -> pops 587` -> `@587
  JumpIfNot(closed=false) -> 602` -> `@602 closed=true` -> `@613` get ASC ->
  `@633 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_GameOver_C)`
  -> `@823 K2_EndAbility` -> `@837 Pop -> @4119`. Second call: `@586 Pop ->
  587`, `@601 Pop -> @4119` (no-op, no second GameOver grant).
- **LP!=0** (`@3837`): `@3837` get `BCS_SearchModeSubsystem` -> `@3867
  Start(false,false)` -> `@3901 Jump 1988` -> `@1988 K2_EndAbility` -> `@2002
  Pop -> @4119`.
- `Bust` never mutates LP (no `SetLP`/setter call; GetLP appears only at
  `@893`, `@1492`, `@3734`).

### Other sites

- CDO `Default__GA_MainGameState_BustPlayer_C`: `StateName=FText[Base]:嘔吐 PL :`,
  `AchievementStatOnActivate=FAM_LOSE`, `ActivationOwnedTags=Bacchus.MainGame.Camera.Mode.Near`,
  `UberGraphFrame` struct property present (DoOnce locals live in the
  per-instance ubergraph frame; fresh ability instance => flags false).
- `OnPressed_Event_0` (`@4112`) and `OnPressed_Event_1` (`@4113`) are single
  `EX_PopExecutionFlow` stubs (no-op returning via `@4119`).
- No `SkipOffset`/`SkipOffsetConst` string anywhere in the asset; all async
  continuations are delegate callbacks (10 `BindDelegate`, 10
  `AddMulticastDelegate`).
- `GA_MainGameState_GameOver_C` grants at `@100` (8DE callbacks) and `@633`
  (Bust LP==0); `GA_MainGameState_ChoiseSkillItem_C` grant at `@3070` (T25);
  `K2_EndAbility` at `@290`, `@368`, `@823`, `@1988`, `@3260`.

### Cross-check of agent-4 `p07` sketch (`work/p07_report.md` section 3)

- **Wrong attribution**: p07 attributes `RandomBool() @3285`, `CoinFlip Result
  @3305`, `@3325 Create WB_CoinFlipResult_C`, `@3378 SetBoolPropertyByName
  IsFront`, `@3419 AddToPlayerScreen`, `@3466 WaitDelay(2.0)`, `@3531
  BindDelegate OnFinish`, `@3595 ReadyForActivation` to **`Start CoinFlip`
  (`@3275`)**. In bytecode `Start CoinFlip` jumps to `@2003 -> @447 Create
  WB_CoinFlip_C -> @519 -> @2036 bind OnPressed -> @2077 pop`; the
  RandomBool/result-widget/WaitDelay block lives in **`Result` (entry `@3628`,
  body `@3280..@3627`)** and is entered only through `OnPressed_Event` (`@26
  localcall Result`). The `PushExecutionFlow(3325)` is at `@3280` (inside
  `Result`), not at `@3275`.
- **Conflated `OnFinish` with true-branch fallthrough**: p07 lists `@4071
  RemoveFromParent` / `@4107 Jump @3921` after `@4066` as if part of the
  true-win block. They are the body of `OnFinish_37D1...` (entry `@4114`), and
  `@3921 JumpIfNot(CoinFlip Result)` is the shared decision reached from
  `@4107`; true falls to `@3935` (T25 path), false jumps to `@3906 Bust`.
- **Missed**: local-call nested frames (`Result`, `Bust`), DoOnce gates
  (`@567..@862`, `@3628..@3699`) and their 4 dead statements, the two
  distinct callback sets (`8DE*` vs `6F6C*`) and their outcomes, `@1988` being
  reachable only from `Bust` LP!=0, and the absence of any internal caller of
  `Start CoinFlip`.
- Verified correct in p07: entry offsets, LP==0/LP!=0 gate offsets, `@3906
  Bust` / `@3921 JumpIfNot(CoinFlip Result)`, `@3965 Shuffle(false)`, loop
  header `@2610`, `@2857 Turn.End`, `@3070 ChoiseSkillItem`, and the statement
  that the runtime trigger/correlation remained unresolved.

### Cross-check of owner/a16 implementation (`src/gameplay/main_game_session.cpp` 1879-1971)

These are divergences between the C++ session state `BustPlayerState::on_enter`
(current owner WIP `e2019bb3`) and the bytecode proven above; they are reported
for owner/a16 to fix on `agent-31/fix12` / helper branches (I did not edit
owner code from a helper branch):

1. **Synchronous coin flip vs. UI press -> Result -> 2 s WaitDelay -> OnFinish.**
   Bytecode splits the flow into separate entries: `Start CoinFlip` creates and
   shows `WB_CoinFlip_C` and binds `OnPressed`; a press triggers
   `OnPressed_Event` -> `Result` (RandomBool + `WB_CoinFlipResult_C` IsFront +
   `WaitDelay(2.0)`); `OnFinish` runs 2 s later and only then branches to
   `Bust()` / T25. Owner executes the RandomBool and both branches
   synchronously inside `on_enter` (lines 1931-1970); `show_widget("WB_CoinFlip")`/
   `hide_widget("WB_CoinFlip")`/`show_widget("WB_CoinFlipResult")` happen in
   the same tick and `WaitDelay(2.0)` is recorded only as a trace string (line
   1946-1948). The 2 s deferral + OnFinish entry is not modelled.
2. **False branch loses the LP re-check and the Bust DoOnce.** Bytecode
   `OnFinish` false calls `Bust()`, which re-reads `GetLP()` at `@3734`: if LP
   reached 0 in the meantime, `@633` grants GameOver (guarded by DoOnce
   `@567..@837`) instead of `Start(false,false)`. Owner's false branch
   (lines 1951-1962) always records T24 and calls `search_mode->start(false,
   false)`/`request_pop()`, without re-reading LP and without the GameOver
   path. Also, `OnFinish` true path in owner has no explicit `K2_EndAbility`
   record (bytecode `@3260`) and no `GlassPlacementHandler::Shuffle(false)` /
   per-glass `Restart` loop calls (only trace text at lines 1966-1967).
3. **Comments/attribution in `on_enter` are inaccurate** (lines 1885-1898):
   "OnStarted presents WB_CoinFlip_C" (bytecode `OnStarted_6F6C` `@427` is a
   no-op; `Start CoinFlip` has no internal caller), "LP!=0 ... then K2_EndAbility
   @1988" (`@1988` belongs to `Bust` LP!=0 via `@3901`; LP!=0 activation ends
   with `@1951 Activate` -> `@1987 Pop`, and script completion uses `@368`),
   and `OnPressed_Event ... creates WB_CoinFlipResult_C` (it only removes
   `WB_CoinFlip`, clears it to None and local-calls `Result`).
4. **LP==0 path matches** `8DE` OnCompleted + OnAborted -> GameOver (T23) and
   the async wait (`run_script("CS_EVENT_020_00", true, on_script_finished, ...,
   on_script_finished)` lines 1904-1922), and the `RemainLife=lp` script args
   (lines 1925-1927) match `@1542/@1579/@1615`. Residual detail: bytecode
   `OnFailed_8DE`/`OnStarted_8DE` are no-ops; make sure the runner does not
   route a failed script to `on_script_finished`/T23, or document why failure
   is impossible for this script.
5. **RandomBool equivalence unproven**: owner uses
   `(ctx.rng.next_u64() & 1u) != 0u` (line 1934). It is not established here
   that this matches UE `KismetMathLibrary::RandomBool()` bit selection / RNG
   seeding; the F4 test pins whatever the owner RNG produces, so this is a
   parity risk rather than a proven mismatch (needs original runtime probe).
6. **DoOnce/gating**: bytecode `Result` (`@3628`) and `Bust` (`@633`) are
   DoOnce-guarded per ability instance; owner's `fired` flag only guards the
   LP==0 script callback (line 1907), and `bust_coin_flip_fix_result` is a
   test override. Acceptable if each activation instantiates a fresh state
   object, but should be stated in the report/tests.

### Limitations / blockers

- **Static evidence only.** Probe `imports` list is empty (CUE4Parse
  ImportMap materialization gap; `import_count=96`, `imports_materialized=0`).
  NameMap scans cannot prove absence of cross-package callers because imported
  names are absent from NameMap (e.g. `Cheer` kismet references
  `GA_MainGameState_BustPlayer_C` while its NameMap lacks "BustPlayer").
  Therefore the caller of `Start CoinFlip` remains **unresolved** (no local
  caller inside this package; likely external/native/script/UI).
- **`B_RUNTIME_CAPTURE` (live original-vs-port execution) is BLOCKED** on this
  RDP: there is no capture harness / runnable original runtime here, so
  actual executed command list per RandomBool outcome and double-award checks
  are not observed. The witness traces are CFG simulations over decoded
  bytecode with explicit branch decisions, not runtime traces.
- `RandomBool` RNG-bit equivalence with the owner RNG is not proven.

## Changes

Only additive files on `agent-54/help-fix12` (no owner/other-agent files
modified):

- `tools/parity/fix12_agent54_bust_player_cfg.py` — new.
- `tests/parity/test_fix12_agent54_bust_player_cfg.py` — new.
- `reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json` — new
  (derived JSON listing from state_probe; no raw game bytes).
- `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json` — new.
- `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.md` — new.
- `reports/helpers/fix12-agent-54.md` — this report.

## Verification

All commands run from `C:\dgps4-a54\repo` on `agent-54/help-fix12`:

1. Probe generation (done earlier in this task):
   `dotnet run --project tools\gameplay\state_probe\StateProbe.csproj -c
   Release --no-build -- --out <temp>\a54_bustplayer_stateprobe.json --assets
   C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content` — loaded=1,
   failed=0; probe sha256 `efcee283...34f7`, 122,642 B.
2. Tool run:
   `python tools\parity\fix12_agent54_bust_player_cfg.py --probe
   reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json --out
   reports\evidence\fix12\agent-54\fix12_agent54_bust_player_cfg.json --md
   reports\evidence\fix12\agent-54\fix12_agent54_bust_player_cfg.md`
   output: `witnesses=27/27 invariants=20/20 dead=[851, 862, 3661, 3672]
   digest=791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`,
   `ALL PASS witnesses=27 invariants=20 digest=791a876c...117c`, exit 0.
3. Unit tests:
   `python tests\parity\test_fix12_agent54_bust_player_cfg.py -v` — `Ran 9
   tests in 0.096s`, `OK`. Includes byte-identical tool re-run against the
   committed evidence JSON/MD, canonical digest recomputation, probe pins,
   CFG edge assertions (`@3921`, `@3906 call->3704`, `@849/@3659` pop-only,
   `@15/@26/@40`), and all branch witness assertions (8DE/6F6C outcomes,
   LP gates, Start CoinFlip/OnPressed/Result/WaitDelay, OnFinish false->Bust
   LP==0 DoOnce GameOver / LP!=0 SearchMode / second-call no-op, true->T25,
   glass loop guards, 2 PopFlow stubs).
4. Evidence hashes (sha256):
   - probe `efcee2833f12791831f58aa9ca63f28e9424f1fc1a195bdaf2373db67bdb34f7`
   - cfg JSON `13541e091ff4e42e1f68ca0094dcfa889d954a5476984890ada04b52e8e723fb`
   - cfg MD `f30b4f1953633b28a9e54b6b316506d76db285c1eecf5f1779f80f3b39390d91`

## Handoff / Next steps

- Owner (a31) / a16: apply the C++ divergence fixes listed above on
  `agent-31/fix12` (or delegate a helper branch): defer OnFinish by 2 s via
  the existing story/session tick queue, route `OnFinish` through `Bust()`
  with LP re-read and the DoOnce GameOver guard, add `K2_EndAbility @3260` +
  `Shuffle(false)` + glass `Restart` loop on the true branch, and correct the
  `on_enter` comments/attribution. Re-run the F4/T23/T24/T25 tests afterward.
- Runtime owner (`B_RUNTIME_CAPTURE`): on a machine with a runnable original
  runtime/capture harness, log (a) which external event calls `Start CoinFlip`
  (search callers of the `FUNC_BlueprintCallable` event in other Blueprints and
  native code), (b) the exact RNG draw mapped to `CoinFlip Result`, and (c)
  the executed command sequence across the 2 s WaitDelay for both outcomes;
  then compare with the port trace.
- Do not mark `B_BUST_BRANCH` fully closed until the runtime half is captured;
  the static CFG/witness half and the owner divergence list are complete and
  reproducible from the committed evidence (offline).

## Final-tree independent verification (2027-01-01, owner head `af2ddd78`)

The owner's final `fix12` integration head `af2ddd78` (which contains this
CFG tool/test/evidence via `e3ca61d8`; a57 `c378932c` pinned the state-probe
JSON as a byte-exact CRLF fixture) was independently verified on a fresh
checkout and fresh Release build: build rc=0, ctest 205/205, session 69/69,
pins 40/0 PASS, r15 598/153 `84d8b725fc947348` + seed12345
`e8295db5d337a882`, p20 770 records `a079ce1b...`, par03 boundary 171/171 +
7/7, par03 independent exe audit 216/216, parity unittest 407 OK
(skipped=4), and my BustPlayer CFG tests 9/9 OK. Two critical original-vs-port
mismatches are still open on `af2ddd78` (`IsFamOverkill` player-busted
`status+0x120` gate ignored -> over-award on BustBoth; unconditional
`reset_progress_for_new_game()` on WB_GameOver Retry before the retry state
transition), plus the `gameplay_endings_recorded` lifetime-counter issue and
two stale helper tools/evidence items. Full findings, evidence and the fix
branch list are in `reports/helpers/fix12-final-agent-54.md` and
`reports/evidence/fix12/agent-54/final/`.
