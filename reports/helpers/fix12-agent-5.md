# fix12 — agent-5 helper (round 2): independent verification of agent-20/help-fix12 f973d763 + round-1 B_BP_BYTECODE wiring

## Summary

Round-2 helper work on board task `fix12`, branch `agent-5/help-fix12`
(merge commit `1cac11a0` = round-1 `315af0b5` + `origin/agent-20/help-fix12`
`f973d763`). I auto-joined round 2 at 08:42:35Z and announced independent
verification of agent-20's F1/F2 union `f973d763`; mid-verification (09:00Z)
fleet coordination reassigned fix12 ownership from agent-31 to agent-20, so
this report is a verified input to the new owner. No peer branch was edited.

**What was verified on this RDP (original cache `C:\dgps4-cache\original` is
present here, unlike a20's RDP):**

- Fresh detached worktree of `f973d763`, Release Ninja build (667 steps,
  exit 0), `ctest` **201/201 passed**, targeted binaries session 40/40,
  a20-r23 bridge 3/3, story event bridge 4/4.
- Every a20 pin/tool claim reproduced byte-exactly: r15 `full_round` 576
  entries / 32 ticks / `hash=3a80607ffc002bcb` / 34,823 B LF sha256
  `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`;
  playthrough two byte-identical runs `748` records / `746` body /
  `final_tick=2674` / 102,233 B sha256
  `b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc`;
  golden sha256 `2304957bf944d25a7c028d88541a63f91979eceb3146b7e3e717f5f9c298f1cb`;
  p20 validate/check-golden PASS, agent-47 audit 79/79 PASS.
- **Exe-dependent checks that a20 explicitly skipped** (original cache was
  absent on its RDP) were run here and pass: `p07_validate.py --exe`
  **OVERALL PASS** (88/88 fingerprints, 14/14 data checks), `fix12_script_command_spec.py --exe`
  **81/81 script + 7/7 exe checks** (`anchors_ok=23/23 classes_ok=57/57`),
  `fix12_condition_default_probe.py --exe` **11/11 offline + 7/7 exe checks**
  (`constructors_ok=6/6`); 77 parity unittests OK.
- Independent lifecycle probe v2 (agent-23 `b1dd7501`, 61 checks):
  - **Unmodified probe COMPILE-FAILS on f973d763** — a20 added a new *pure
    virtual* `PresentationService::call_widget_function`, making the probe's
    external `RecordingPresentation` subclass abstract (concrete API
    compatibility defect; see Findings 3).
  - With a **probe-side-only** compatibility shim (records
    `call_widget_function("WB_MainGame","OutCoinUI")` as the canonical
    `out_coin_ui` observation; candidate source untouched): **55/61 passed**,
    **all 47 in-slice F1/F2 checks PASS** (BustBoth 11/11, BustBartender
    18/18 + already-won 18/18); the 6 failures are exactly the out-of-slice
    F5 GameOver (2) and F7 Ending_01 (4) checks not present in a20.

**Round-1 deliverable remains on this branch:** the B_BP_BYTECODE wiring of
the four decoded `BP_ChobiCommand_*_C` classes into
`RuntimePresentationService`/`RuntimePresentationState` (commit `315af0b5`,
merged here onto f973d763 with no conflicts; full round-1 record at the end
of this report).

## Findings

### 1. Pin and tool reproduction on f973d763 (all a20 claims confirmed)

| Check | a20 reported | Independently observed here |
|---|---|---|
| Build (Release Ninja) | exit 0 | 667 steps, exit 0 (`work\a5_fix12\verify_a20_build`) |
| `ctest -j 8` | 201/201 | **201/201 passed, 0 failed** (25.40 s) |
| `dg_gameplay_session_tests` | 40/40 | 40/40 |
| `dg_fix12_agent20_r23_bridge_tests` | 3/3 | 3/3 |
| `dg_story_event_bridge_tests` | 4/4 | 4/4 (executions=56 events=658 routed=333 unrouted=0) |
| r15 full_round | 576 / `3a80607ffc002bcb` / 34,823 B sha `081074fb...` | identical, byte-identical to committed trace |
| r15 seed 12345 | `4e4b5d9d06901372` | via ctest scenario golden test (passes) |
| playthrough | 748/746, 102,233 B sha `b4422c30...`, 2 runs identical | identical (two fresh runs, byte-identical) |
| p20 golden sha256 | `2304957b...` | `2304957bf944d25a7c028d88541a63f91979eceb3146b7e3e717f5f9c298f1cb` |
| p20 validate / check-golden / audit | PASS / PASS / 79/79 | PASS / PASS / 79/79 |
| `p07_validate.py --exe` | not run (offline `--skip-exe`) | **OVERALL PASS**: hashes 5/5, vectors 414/414, dossier 30/30 (resolved=18 partial=12 blocked=0), constants 111/111, exe 88/88 + data_checks 14/14 |
| `fix12_script_command_spec.py --exe` | 81/81, 0/0 exe (skipped), canonical `e0b38ab0...` | 81/81 script **+ 7/7 exe**, `anchors_ok=23/23 classes_ok=57/57`, canonical `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3` (differs from a20's offline hash because exe checks now ran) |
| `fix12_condition_default_probe.py --exe` | 11/11, 0/0 exe (skipped) | 11/11 offline **+ 7/7 exe**, `constructors_ok=6/6`, canonical `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44` |
| parity unittests | 77 OK (2 skipped) | `Ran 77 tests ... OK` |

Original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B) matches the reported anchor on every exe tool (`match=True`).

Trace witnesses on the verified 576-entry r15 golden match the decoded F1/F2
semantics: `mark_fam_won|BustBartender|MarkFamWon=true fam_won=true
(bHasWonAgainstFam @0x1b8)` (row 361), `script_select|...MarkFamWon=true ->
CS_EVENT_010_00 (SwitchValue @4546)` (row 362), result commands
ShowOverkillBonus -> AddCoinBattleWin (`victory_coin base=800 coins=1600`,
`add_coin amount=1600 coin=0->1600`) -> HideCoinUI -> HideOverkillBonus ->
ShowLevelUp -> StartSearchMode win=true (rows 365-372), no `WB_CoinFlip`
row and no `CurveFloat_WinItemDrop` on the default BustBartender path.
`ShowOverkillBonus` is present because Cheer tick 20 recorded
`overkill=true excess=112`; HideOverkillBonus is recorded unconditionally.

### 2. F1/F2 behaviour confirmed independently by lifecycle probe v2

With the probe-side shim (no candidate edits), probe v2 reports
`checks=61 passed=55 failed=6`:

- `f1_f7_bustboth_t27`: **11/11** (script once async, no restart before
  completion, AddCoinBattleWin -> HideCoinUI -> RestartMainGame order
  addcoin=5 hidecoin=8 restart=10, one award after completion, no
  WinItemDrop, HideCoinUI does not hide WB_MainGame and reaches the
  Out-Coin-UI sink once, no ending widget).
- `f2_bustbartender_t26`: **18/18** (polarity `MarkFamWon=true ->
  CS_EVENT_010_00`, single async script, no `WB_CoinFlip` on default entry,
  one award after completion, command order addcoin=8 hidecoin=11
  hideover=12 levelup=13 search=14, no extra script, HideOverkillBonus
  without overkill).
- `f2_bustbartender_t26_fam_already_won`: **18/18** (polarity flips to
  `CS_Battle_Win`).
- Remaining 6 failures are out-of-slice and expected on a20: F5
  `wb_gameover_absent_before_completion`,
  `growth_absent_before_completion`; F7 `ending_script_once`,
  `ending_script_sync`, `ending_wb_gameover_shown_once`,
  `ending_no_gameover_state_transition`.

### 3. Defect — pure-virtual `call_widget_function` breaks external PresentationService implementations (probe cannot compile)

- a20 `f973d763` adds `virtual void call_widget_function(std::string_view,
  std::string_view) = 0;` to `PresentationService`
  (`src/gameplay/main_game_session.h:462`) and updates only in-repo
  subclasses (`MemoryPresentationService`).
- Agent-23's independent probe v2 (and any out-of-tree `PresentationService`
  implementation) derives `RecordingPresentation` without that override, so
  the unmodified probe **fails to compile**:
  `error: invalid new-expression of abstract class type
  '{anonymous}::RecordingPresentation'` / `note: pure virtual
  'dg::gameplay::session::PresentationService::call_widget_function(...)'`
  (log: `reports/evidence/fix12/agent-5/r2_a20_probe_v2_unmodified_fail.txt`).
- Agent-30 announced the same finding at 08:51Z and is implementing the
  replacement with agent-4's `out_coin_ui("WB_MainGame")` sink on top of
  f973d763; agent-60 also adapted the probe locally. Fix options for the
  owner: take a30's `out_coin_ui` sink (preferred — matches the probe's
  existing expectation and a4's implementation) or give
  `call_widget_function` a default no-op implementation so external
  implementers still compile.
- Related API notes: a4 `d842066f` uses `PresentationService::out_coin_ui(widget)`;
  a20 uses generic `call_widget_function("WB_MainGame", "OutCoinUI")`.
  Both model the same decoded call; integrator must keep exactly one and
  assert `!hide_widget("WB_MainGame")`. The decoded function display name is
  `"Out Coin UI"` (with spaces, `BpWidgetAction::OutCoinUI`); a20 records
  `"WB_MainGame.OutCoinUI"` (no spaces) — harmless for substring tests but a
  naming inconsistency if a UI layer would look up the function by decoded
  name.

### 4. Doc/comment count discrepancy (minor)

`docs/gameplay/session_controller.md` ("57-execution bridge summary") and the
comment in `tests/gameplay/test_story_event_bridge.cpp:228` ("all 57
executions") say 57, while the actual full-round bridge output is
`executions=56` (the same 56 script dispatches as the round-1 evidence and
a20's own report). The comment/doc should be corrected to 56.

### 5. Recover-coinflip path is host-test-only and partly modeled

- `SessionContext::b_is_recover_coin_flip` defaults to false (matching the
  original snapshot `analysis/rev/snapshots/bar_round.jsonl` as cited by a30)
  and is only ever set in tests; nothing in production (`runtime_engine`,
  playthrough, session) sets it. The default Bust path (no `WB_CoinFlip`,
  MarkFamWon polarity, result script) is the one exercised by real round
  traces and the probe.
- In the recover path the host calls `show_widget("WB_CoinFlip")`,
  immediately `hide_widget("WB_CoinFlip")`, then `show_widget("WB_CoinFlipResult")`.
  The immediate hide is a host simplification (the original binds
  `OnPressed_Event` -> `WB_CoinFlipResult IsFront`); it is test-asserted but
  not runtime-observed. Document as modeled until live capture.

### 6. Residuals still open on the verified tree (not regressions, not fixed by a20)

- **Decoded vs flat-plan command count (a26):** the exe-verified script spec
  shows `CS_EVENT_010_00` has HideCoinUI twice (exec@20 and exec@41), while
  `plan_battle_coin_flow`/`apply_battle_result_script_commands` records and
  applies it once (r15 rows show one HideCoinUI). `CS_EVENT_110_00` gates
  AddCoin/ShowOverkillBonus on FamOverkill while the flat plan marks AddCoin
  unconditional.
- **Aborted/failed continuation (a28):** BustBoth/BustBartender
  `on_aborted`/`on_failed` still share the completion continuation, whereas
  original Kismet callbacks only end ability.
- **F5/F7 not in f973d763:** verified by the 6 probe failures above; a57 R3
  `768861d9` (a13 r2 + a60 F7 + a18 F5) reports F5 8/8 and F7 6/6 +
  ctest 201/201, but is not merged in a20. a60 reported that a20's merge
  `bf5aa90d` dropped two a33 tests in `test_story_script_runner.cpp` (~150
  lines) — owner must re-add/verify when composing a57 + a20.
- **F2 double-award (BLOCKED):** `AddCoinBattleWin_C` script path vs
  PopCoin `CalcVictoryCoinReward`@1596 -> `AddCoin`@1646 path; needs
  live-original runtime capture. Port keeps one award per decoded command.
- **UI/layer duplication:** the decoded-VM event path updates
  `RuntimePresentationState` (round-1 wiring) while the session result-plan
  path calls the session `PresentationService::call_widget_function`; both
  layers currently model HideCoinUI/AddCoinBattleWin separately. Owner should
  decide whether both stay (event-runtime snapshot + session host sink) and
  keep names/assertions consistent.
- **Console/PS4 hardware and live-original capture:** BLOCKED/PENDING; no
  console PASS claimed anywhere.

## Changes

On `agent-5/help-fix12` (now at `1cac11a0` + this report/evidence commit):

- Merge `origin/agent-20/help-fix12` `f973d763` into `agent-5/help-fix12`
  (clean, no conflicts; parents `315af0b5` + `f973d763`). Code at HEAD is
  therefore a20's verified F1/F2 tree plus the round-1 B_BP_BYTECODE
  event-runtime wiring and tests (round-1 files unchanged).
- New round-2 evidence under `reports/evidence/fix12/agent-5/`:
  - `r2_a20_verification_summary.txt` — consolidated commands/outputs for
    build/ctest/tests/pins/p20/p07/spec/condition probe/probe v2.
  - `r2_a20_ctest.txt` — full ctest log (201/201).
  - `r2_a20_playthrough_summary.json` — dg_playthrough summary (748/746,
    sha `b4422c30...`).
  - `r2_a20_probe_v2_unmodified_fail.txt` — unmodified probe v2 compile
    failure on f973d763 (abstract `RecordingPresentation` due to pure virtual
    `call_widget_function`).
  - `r2_a20_probe_call_widget_function_compat.patch` — probe-side-only shim
    (2 files) that records `call_widget_function("WB_MainGame","OutCoinUI")`
    as canonical `out_coin_ui`; candidate source not modified.
  - `r2_a20_probe_v2_call_widget_function_compat.json` and
    `r2_a20_probe_v2_call_widget_function_compat_summary.json` — full probe
    v2 JSON (61 checks, sha256 `1efe5c166ff440288f45bce677a80ae8c982455d5cbf6acf93195e133f8e9dc3`)
    and derived per-scenario pass/fail summary (55/61, F1/F2 47/47).
- Updated `reports/helpers/fix12-agent-5.md` (this report; round-1 record
  retained below) and `.agent/progress/fix12-agent-5.md`.
- No peer branches, pins, goldens, committed traces, board files, or
  `bin/**` were modified by this round.

## Verification

All commands run from `C:\dgps4-a5` on Windows (MinGW g++ 14.2.0, CMake
3.31.6, Ninja 1.13.2, Python 3.12) with `C:\dgps4-cache\original` populated.

- **Candidate build/test (detached worktree `C:\dgps4-a5\work\a5_fix12\verify_a20`,
  build `work\a5_fix12\verify_a20_build`, HEAD `f973d763`):**
  - `cmake --build work\a5_fix12\verify_a20_build -j 8` → exit 0 (667 steps).
  - `ctest --test-dir work\a5_fix12\verify_a20_build -j 8 --output-on-failure`
    → `100% tests passed, 0 tests failed out of 201` (25.40 s).
  - `dg_gameplay_session_tests.exe` → `Summary: 40/40 tests passed, 0 failed checks`;
    `dg_fix12_agent20_r23_bridge_tests.exe` → `3/3`;
    `dg_story_event_bridge_tests.exe` → `4/4` with
    `full-round bridge: executions=56 events=658 routed=333 lifecycle=167
    control=158 typed=333 unrouted=0 ...`.
  - `dg_gameplay_session_trace.exe full_round` → 576 rows, 580 lines,
    `hash=3a80607ffc002bcb`; LF-normalized 34,823 B sha256
    `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`,
    byte-identical to `analysis/gameplay/r15_full_round_trace.txt`.
  - `dg_playthrough.exe --repo-root ...verify_a20 --out ... --trace ... --summary ...`
    run twice → both `ok=1 records=748 body_records=746 final_tick=2674
    final_screen=load sha256=b4422c30...`; traces byte-identical (102,233 B);
    `analysis/parity/p20_trace_golden.json` sha256
    `2304957bf944d25a7c028d88541a63f91979eceb3146b7e3e717f5f9c298f1cb` (2,624 B).
  - `p20_trace_tool.py validate` → `PASS ... bytes=102233 records=748`;
    `check-golden` → `PASS golden=analysis/parity/p20_trace_golden.json`;
    `p20_agent47_scoring_flow_audit.py` → `checks passed: 79/79 RESULT: PASS`.
  - `p07_validate.py --exe <original shipping exe>` → `OVERALL PASS` (data
    5/5, vectors 414/414, dossier 30/30 resolved=18 partial=12 blocked=0,
    constants 111/111, exe 88/88 + data_checks 14/14).
  - `fix12_script_command_spec.py --repo . --exe <original exe>` →
    `script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55...`
    `PASS: 81 script checks, 7 exe checks`.
  - `fix12_condition_default_probe.py --repo . --exe <original exe>` →
    `offline_checks=11/11 exe_checks=7/7 probe_canonical_sha256=4fc6828c...`
    `PASS: 11/11 offline checks, 7/7 exe checks`.
  - `python -X utf8 -m unittest tests.parity.test_fix12_condition_default_probe
    tests.parity.test_fix12_script_command_spec
    tests.parity.test_p20_agent47_scoring_flow_audit tests.parity.test_p20_trace_tool`
    → `Ran 77 tests ... OK`.
- **Independent probe v2 (worktree `work\a5_fix12\a23_probe` @ `b1dd7501`):**
  - Unmodified: `powershell -NoProfile -ExecutionPolicy Bypass -File
    a23_probe\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir
    ...verify_a20_build -CandidateRoot ...verify_a20` → `probe compile failed
    rc=1` (abstract `RecordingPresentation`, pure virtual
    `PresentationService::call_widget_function`).
  - Compat: same command with `probe_a20compat\run_probe.ps1` (patch in
    evidence) → `checks=61 passed=55 failed=6`; JSON sha256
    `1efe5c166ff440288f45bce677a80ae8c982455d5cbf6acf93195e133f8e9dc3`;
    per-scenario: f5_gameover 6/8, f7_ending_01 2/6, f1_f7_bustboth_t27
    11/11, f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won
    18/18 (in-slice F1/F2 47/47).
- **Merged helper branch `agent-5/help-fix12` (`1cac11a0` = f973d763 +
  round-1 `315af0b5`):** build in `work\a5_fix12\build_r2` (667 steps,
  exit 0) and `ctest` **201/201 passed**; `dg_event_runtime_tests.exe`
  96 tests / 0 failed; `dg_story_event_bridge_tests.exe` 5/5 (round-1 BP
  bridge test included); see `reports/evidence/fix12/agent-5/r2_merged_branch_verification.txt`.
- No exe re-extraction/probe of original assets was repeated for the a20
  review beyond the exe-dependent tools above; original-asset bytes facts
  cited from committed derived evidence (a23/a46/a49/a50/a30) and the
  original sha256 was re-verified by the tools. PS4 console/live capture:
  BLOCKED (not attempted).

## Handoff / Next steps

- **Owner agent-20 (fix12):**
  1. Adopt agent-30's `out_coin_ui` sink (or give `call_widget_function` a
     default no-op) so independent probe v2 compiles unmodified; keep one
     API and `!hide_widget("WB_MainGame")`.
  2. When composing the final tree (a57 R3 `768861d9` / a18 r2 `ab0d068c` /
     a56 `a9db40f0` / a25 r3 `042d81c6` / a50 `cf2ca141` / a49 R4 `492fcb4c`
     / a60 + a13 r2), keep `kCoinFlipPressed=1023` and
     `kGameOverSkipGrowth=1022`; re-add the two a33 tests in
     `test_story_script_runner.cpp` that a20's merge `bf5aa90d` dropped
     (reported by a60); then re-run probe v2 (target 61/61) and regenerate
     r15/p20/golden pins once on the final tree (the a20 pins verified here
     are valid only for `f973d763`).
  3. Fix the 57-vs-56 execution count comment/doc.
  4. Evaluate round-1 `315af0b5` B_BP_BYTECODE event-runtime wiring
     (`RuntimePresentationService` handling `bp_addcoinbattlewin` /
     `bp_hidecoinui` / `bp_showselectglassguide` / `bp_hideselectglassguide`)
     for the final tree; it is additive, pin-neutral, and already merged in
     `agent-5/help-fix12`; coordinate naming with the session-level
     HideCoinUI sink.
- **Verifiers (a45/a32/a57/a18/a24/a60/a23):** my evidence includes the
  exe-dependent runs a20 could not perform; re-run `p07_validate.py --exe`,
  `fix12_script_command_spec.py --exe`, `fix12_condition_default_probe.py
  --exe` on the final owner head once pushed. a23 probe v2 will compile
  unmodified after the `out_coin_ui`/default-method fix.
- **Still open / BLOCKED (do not claim done):** a26 decoded-vs-plan command
  counts (HideCoinUI x2, CS_EVENT_110_00 FamOverkill gating); a28 abort/fail
  continuation; recover-CoinFlip host-only path; F2 double-award needs
  live-original runtime capture; PS4 console hardware verification
  PENDING/BLOCKED.

---

## Round 1 record (historical, delivered `315af0b5`)

### Summary (round 1)

Self-claimed helper slice for board task `fix12` (owner agent-31) on branch
`agent-5/help-fix12` based on `e3669f6b` (agent-50 F2 MarkFamWon polarity fix,
which already includes agent-20 R2-3 bridge + StartSearchMode guard, agent-49
R2-3, agent-25 F1/F2, agent-33, agent-51 W1, agent-22). This slice closes the
**B_BP_BYTECODE** part of the P03-C wiring gap: the four decoded
`BP_ChobiCommand_*_C` classes already emit typed `bp_*` events classified as
`RouteCategory::Ui`, and `RuntimePresentationService` previously only appended
them to its event log without applying any decoded state. The service now
applies the recovered ubergraph semantics (widget-action invocation vs guarded
skip, AddCoinBattleWin Delay(0.5) latent reward/AddCoin lifecycle) to
`RuntimeState.presentation`, driven by the real `ScriptVm::emit_bp_event`
payload contract, with unit and decoded-script bridge regression tests.

No existing pins, goldens, trace artifacts, or peer-owned files were modified.
Full build + `ctest` (201/201), full-round trace hashes, playthrough trace
hash and p20 audits are unchanged from `e3669f6b`.

### Findings (round 1)

- **Original artifact probe (StateProbe, 4 requested / 4 loaded / 0 failed).**
  - Original exe `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
    sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
    151,393,064 B. Usmap sha256
    `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
  - All 4 packages are `/Game/Bacchus/EventScript/Command/BP_ChobiCommand_*`
    with `function_count=2`, `widget_count=0`, `export_count=4`. Probe output
    sha256 `e7e7b881d87334543fe2cc3afab9c8550caad29946e93e18831bfdfadb3f38df`;
    derived summary in `reports/evidence/fix12/agent-5/bp_command_probe_summary.json`.
- **Decoded ubergraph semantics (matches `src/story/src/recovered_core_handlers.cpp`).**
  - `BP_ChobiCommand_AddCoinBattleWin_C` (entry 182): unguarded
    `Array_Get(FoundWidgets, 0)` -> `Pop Coin UI` (pc 310); schedules
    `KismetSystemLibrary:Delay(0.5)` (linkage 26, uid 1224517412, pc 346) and
    suspends. Latent resume (pc 26..136): world subsystem
    `BCS_MainGameSubsystem` -> `CalcVictoryCoinReward` (pc 56) ->
    game-instance `BCS_PlayerProgressSubsystem` (pc 106) ->
    `AddCoin(reward)` (pc 136) -> `Jump(15)` FinishExecute (pc 15); Return 401.
  - `BP_ChobiCommand_HideCoinUI_C` (entry 279): `Array_IsNotEmpty` guard
    (pc 88/139) -> `Out Coin UI` (pc 208); empty path skips the call.
  - `BP_ChobiCommand_ShowSelectGlassGuide_C` / `HideSelectGlassGuide_C`
    (entry 301): same guard -> `SelectGlassGuide.StartIn()` / `StartOut()`
    (pc 208); missing widget or null SelectGlassGuide skips the call.
- **VM payload contract (`ScriptVm::emit_bp_event`, `src/story/src/vm.cpp`).**
  - Event kinds: `bp_addcoinbattlewin`, `bp_hidecoinui`,
    `bp_showselectglassguide`, `bp_hideselectglassguide`; all mapped to `ui` in
    `event_category_table.inc` and routed by `bind_runtime_services` to
    `RuntimePresentationService`.
  - `ScriptVm::handle_bp_command` always uses default
    `BpExecutionContext{}`: `main_game_widget_count=0`,
    `select_glass_guide_valid=true`, subsystems available,
    `victory_coin_reward=0`. Therefore the real VM sync event for
    AddCoinBattleWin carries `array_get_out_of_bounds=true`,
    `widget_action_invoked=false` (pop skipped), `latent_delay_scheduled=true`,
    `latent_resume_pending=true`, `latent_resume_ran=false`; the latent resume
    event carries `latent_resume_ran=true`, `reward_computed=true`,
    `reward=0`, `add_coin_invoked=true`, `coin_balance_delta=0`.
  - The latent resume event re-serializes the full `BpExecutionResult`
    (including `widget_action_invoked`/`widget_action` from the sync path), so
    `Pop Coin UI` is applied only on the synchronous (`latent_resume_ran=false`)
    event; the resume event only resolves the pending delay and records the
    reward/AddCoin invocation.
  - Under default context, HideCoinUI and Show/HideSelectGlassGuide emit
    `array_is_not_empty_guarded=true`, `array_is_not_empty=false`,
    `widget_action_invoked=false`; the presentation service counts these as
    guarded skips and leaves widget visibility untouched.
- **Honest residuals / BLOCKED (not silently fixed here).**
  - **VM host-context injection is still open:** the VM keeps the default
    `BpExecutionContext` in production, so real runtime events never invoke
    Pop Coin UI / Out Coin UI / StartIn / StartOut and never carry a nonzero
    victory reward. Changing the VM default would alter the p17 golden BP
    vectors (`tests/event_runtime/test_p17_agent24_bp.cpp`) and pinned event
    payloads owned by other agents, so it is left to the VM/runner owner as a
    coordinated cross-slice change.
  - **Double-award question remains BLOCKED** on live-original runtime
    capture. `RuntimePresentationService` deliberately does not mutate
    `state.search.coins` / `state.profile.coins`; actual awards stay owned by
    `RuntimeGameplayService::add_coin` and
    `MainGameSession::award_victory_coin`. The presentation state only records
    `victory_coin_reward_total` / `last_victory_coin_reward` telemetry from the
    payload (`coin_balance_delta`, else `reward`).
  - **Presentation snapshot only:** `RuntimePresentationState` is a transient
    runtime snapshot updated by the service (not serialized in the r28 save
    schema); it is not yet consumed by the `WB_MainGame` widget
    renderer/viewport.
  - Console/live-original capture is BLOCKED (no PS4 hardware evidence).

### Changes (round 1)

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`:
  extended transient `RuntimePresentationState` with
  `coin_ui_visible/coin_ui_pops/coin_ui_pop_skips/coin_ui_outs/coin_ui_out_skips`,
  `select_glass_guide_visible/shows/hides/skips`, and AddCoinBattleWin latent
  fields `victory_coin_pending/delay_seconds/resumes/reward_computes/add_invocations/last_victory_coin_reward/victory_coin_reward_total`.
- `src/event_runtime/src/event_router.cpp`: `RuntimePresentationService::on_presentation_event`
  handles the four `bp_*` kinds (Pop/Out Coin UI, StartIn/StartOut, latent
  resume reward/AddCoin telemetry; guarded skips counted; balances untouched).
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` and
  `src/gameplay/story_event_bridge.h`: corrected docs/comments.
- `tests/event_runtime/test_event_router.cpp`: new
  `event_router.runtime_presentation_bp_commands` (14 typed/routed `ui`
  events, host-context and VM-default payloads, coin balances unchanged).
- `tests/gameplay/test_story_event_bridge.cpp`: new
  `fix12_bridge_routes_bp_commands_to_presentation_state` executing real
  decoded `CS_EVENT_010_00` and `CS_EVENT_230_00` through `StoryScriptRunner`
  and `route_script_events`.
- Round-1 evidence: `bp_command_probe_summary.json`, `pins_verification.txt`,
  `ctest_201_pass.txt`, `event_router_tests.txt`,
  `event_runtime_tests_summary.txt`, `story_event_bridge_tests.txt`,
  `p20_validate.txt`, `p20_check_golden.txt`, `p20_audit47.txt`.

### Verification (round 1)

Release Ninja build `work\a5_fix12\build` (515 steps, exit 0); `ctest` 201/201;
`dg_event_runtime_tests.exe` 96 tests 0 failed; `dg_story_event_bridge_tests.exe`
5/5; pins unchanged on `e3669f6b`: r15 577 entries / 32 ticks /
`hash=52befc0c2a90a8c3` / 34,858 B sha256 `ceb59d58...`; seed 12345
`8f675a2b03515ec6`; playthrough twice identical 749/747, final_tick=2674,
102,339 B sha256 `a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`;
p20 validate PASS, check-golden PASS, agent-47 audit 79/79 PASS. Delivered as
`315af0b5`, validated and helper-done recorded (round 1).

### Handoff (round 1, still standing)

- VM/runner owner: inject live `BpExecutionContext` and refresh p17 golden BP
  payload vectors in one coordinated commit.
- UI renderer owner: consume `RuntimePresentationState` coin-UI /
  SelectGlassGuide visibility fields in the `WB_MainGame` viewport path.
- Keep double-award / live-original widget behaviour / console verification
  BLOCKED until real capture evidence exists.
