# fix12-agent-37 — P03-C decoded growth-widget command wiring (ShowGrowthScreen / ShowGrowthScreenLeftOnly / ShowLevelUp)

## Summary

Helper slice for board task `fix12` on branch `agent-37/help-fix12`.

- Base: `origin/agent-20/fix12` @ `f6a226f79b36752053781daa6dfc04982862a1cf`
  (owner a20 WIP merging a6 retry-save state machine on top of 944774aa).
- Code commit: `b21995d4317bcab1924925d027971941b13851e3` (single
  cherry-pickable commit, 12 files, +1782/-4). It was first committed as
  `be3aa570` on `40da1a69` and then rebased onto `f6a226f7`; the only conflict
  was an include line in `src/gameplay/main_game_session.h`, resolved by
  keeping both `gameplay/growth_widget_state.h` and
  `gameplay/retry_save_state.h`.
- Full-round/p20/invariant evidence, this report, and a path-normalization
  edit to the audit tool are in the follow-up commit on the same branch.

Before this slice, the three decoded growth-widget commands were routed and
counted but had **no runtime state consumer**: both
`apply_script_execution_effects` (gameplay session) and
`RuntimePresentationService::on_presentation_event` (event runtime) ignored
`show_growth_screen`, `show_growth_screen_left_only`, and `show_level_up`.
This delivery adds the recovered fresh-widget command state, exposes it through
`RuntimeEngineStatus`, and pins it with decoded-script, full-round, and
original-exe evidence.

Coordination note: the planned split with agent-22 was that I would take the
independent verification/test-vector half. `origin/agent-22/help-fix12` @
`ad0ac747` and the remote `agent-22/fix12c` branch (which did not exist at
fetch time) contained no growth-widget implementation, so I implemented the
slice here. `b21995d4` is a clean single commit for owner a20 / a22 to
cherry-pick or merge; I did not touch other helpers' reports or main.

## Findings

Original executable:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`, 458,625 `.pdata` `RUNTIME_FUNCTION` entries). Every address,
size, and byte below is re-checked by
`tools/parity/fix12_agent37_growth_widget_audit.py` (result: 60/60 checks
passed; JSON in `reports/evidence/fix12/agent-37/growth_widget_audit.json`).

1. **Decoded command matrix**
   (`analysis/gameplay/story_bundle.json`, 3,475,630 B, sha256
   `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`):
   - `BCS_ChobiCommand_ShowGrowthScreen`: 8 exports in 8 scripts
     (`CS_EVENT_100_00`, `CS_EVENT_END02_00`, `CS_EVENT_END03_00`,
     `CS_EVENT_END05_00`, `CS_EVENT_END06_00`, `CS_EVENT_END07_01`,
     `CS_EVENT_END08_00`, `CS_EVENT_END09_00`), each with a `RetryText`
     `TextProperty` `StringTableEntry` `table_id=DA_LocalizeTextData_UI`,
     `key=SYS_05BTN_END_020`.
   - `BCS_ChobiCommand_ShowGrowthScreenLeftOnly`: 2 exports in 2 scripts
     (`CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END10_00`), no properties,
     `super_type=BCS_ChobiCommand_ShowGrowthScreen`.
   - `BCS_ChobiCommand_ShowLevelUp`: 3 exports in 3 scripts
     (`CS_Battle_Win`, `CS_EVENT_010_00`, `CS_Search_StartFromLose`), no
     properties.
   - `command_classes.{export_count,script_count}` agree with the export scan.

2. **`BCS_ChobiCommand_ShowGrowthScreen.Execute` `0x144d86f30`**
   (`.pdata` `[0x144d86f30,0x144d87285)`, 853 B, sha256 of first 32 bytes
   `a813bc0100e38831bf02af1fdfceb31c559293b2282da780d9a60a60ab9539ef`):
   - `0x144d870eb` `xor edx,edx`; `0x144d870f4` `mov rcx,rdi`;
     `0x144d870f7` `call 0x144e65f50` (rel32 target verified) —
     `IsLevelUpOnly` (`widget+0x328`) = 0.
   - `0x144d870fc` `lea rdx,[rbx+0x98]`; `0x144d87106` `call 0x144e65f60`
     (`SetRetryText`) — stores the decoded `RetryText` payload override
     (`FText` pointer at `+0x330`, flags dword at `+0x338`).
   - `0x144d87114` `call qword ptr [rax+0x2e8]` — virtual fresh-widget
     configuration hook (overridden by LeftOnly, see below).
   - Each command creates its own fresh `WB_GameOver_C` (class lookup helper
     `0x144d61f60`; widget factory `0x143dc77f0`, `.pdata` size 425 B, first-32
     sha256 `caa64d054ca0609392e6d701d3be3e038e26b50268c253081dca8122dc1c2a90`;
     the label "CreateWidget 0x143dc77f0" follows the repo's recovered analysis
     in `analysis/gameplay/bar_state_machine_recovered.json` lines 406/410/468/
     514/528 since the shipping exe is stripped).

3. **`SetLevelUpOnly` leaf `0x144e65f50`**: bytes
   `88 91 28 03 00 00 c3` (`mov byte ptr [rcx+0x328], dl; ret`), 6 bytes, not
   a `.pdata` function begin. Direct `call` xrefs in the image are exactly
   `0x144d870f7` (ShowGrowthScreen, dl=0) and `0x144d89294` (ShowLevelUp, dl=1).

4. **`SetRetryText` `0x144e65f60`** (`.pdata` `[0x144e65f60,0x144e65fc7)`,
   103 B, first-32 sha256
   `ea656a1c942989b5c20184f8a08c59c4b64fa7bf766b0a2393f0a94051c51fd1`):
   copies `FText` ptr to `[rcx+0x330]` and flags dword to `[rcx+0x338]`; call
   sites verified at `0x144d87106` and `0x144d872d4`.

5. **`ShowGrowthScreenLeftOnly` virtual slot `0x144d872c0`**
   (`.pdata` `[0x144d872c0,0x144d872e6)`, 38 B, first-32 sha256
   `4dd3395bb844a107e21939c904f85e57c583a38c99186e5242e1ac609b9e1c49`):
   `0x144d872c9 call 0x1411ffe80` (`FText::GetEmpty`) -> `rdx=rax` ->
   `0x144d872d4 call 0x144e65f60` (empty override) -> `0x144d872d9`
   `mov byte ptr [rbx+0x340], 1` (hide retry). It does **not** call
   `SetLevelUpOnly`; the inherited base Execute already set
   `IsLevelUpOnly = 0`.

6. **`ShowLevelUp.Execute` `0x144d890b0`** (`.pdata`
   `[0x144d890b0,0x144d892d6)`, 550 B, first-32 sha256
   `1dc02cb7e43867c5e9374e0ddc7b5b419336c825c05632113104e7a2211baa51`, matches
   the existing `fix12_script_command_spec.py` anchor):
   `0x144d89288 mov dl,1`; `0x144d89294 call 0x144e65f50`
   (`IsLevelUpOnly = 1`); `0x144d892a3 lea r9,[rip+0x156]` = `0x144d89400`
   (`OnGrowthFinished`); `0x144d892b2 call 0x144485b40` (delegate bind).
   `OnGrowthFinished` `.pdata` `[0x144d89400,0x144d894a0)`, 160 B, first-32
   sha256 `c5363923dadbf7dbc75b8bffbc058db61794e91b84a40304e884725c38eb85da`.

7. **`ResolveRetryButtonText` `0x144e65ec0`** (`.pdata`
   `[0x144e65ec0,0x144e65f46)`, 134 B, first-32 sha256
   `77f0e98d5c9f4ddc160e5a386e96a678b2c2e57ca3af60acb5f8b6dd530f3c1f`):
   `0x144e65ecf cmp byte [rcx+0x340],0` -> `0x144e65ede call 0x1411ffe80`
   (`FText::GetEmpty`) when hidden; otherwise
   `0x144e65f00 lea rdi,[rcx+0x330]`, `0x144e65f0a call 0x141205d30`
   (`FText::IsEmpty`), `0x144e65f18 cmovne rdi,rsi` (r8 default) — i.e.
   hide (+0x340) > non-empty override (+0x330) > caller default. An `.text`
   `e8` rel32 scan plus the 458,625-entry `.pdata` table confirm a single call
   site at `0x144d27570`.

8. **Port semantics**: `GrowthWidgetState` models the fresh command widget:
   - `apply_show_growth_screen(key)`: `level_up_only=false`, override=`key`
     (defaults to empty if payload missing), `hidden=false`.
   - `apply_show_growth_screen_left_only()`: `level_up_only=false`,
     override empty, `hidden=true`.
   - `apply_show_level_up()`: `level_up_only=true`, override empty,
     `hidden=false`.
   - `resolve_retry_text_key(default_key="SYS_05BTN_TTL_000")` implements
     hidden -> `""`, non-empty override -> override, else default; the default
     key matches `build_choice_dialog`'s right-button key and cross-checks
     against `scoring::recovered::resolve_retry_button_text`.
   - The GameOver state creates its own separate fresh widget, so the command
     widget is kept in `ctx.growth_widget` / `presentation.growth_widget` and
     never writes `ctx.growth_is_level_up_only` or the GameOver choice dialog.

9. **Full-round decoded occurrence**: on the current head the full-round trace
   executes 56 scripts, of which 1 is a growth-widget command:
   `CS_EVENT_010_00` export 26 `kind=show_level_up` (plus 55 other
   executions), yielding `last=ShowLevelUp is_level_up_only=1 override=''
   hidden=0 resolved='SYS_05BTN_TTL_000'`. The other two kinds occur only in
   ending/search-win scripts not reached by the full-round scenario; those are
   covered by the decoded 8/2/3 script test.

## Changes

All in commit `b21995d4` (base `f6a226f7`):

- **`src/gameplay/growth_widget_state.h`** (new, 135 lines): `enum class
  GrowthWidgetCommand { None, ShowGrowthScreen, ShowGrowthScreenLeftOnly,
  ShowLevelUp }`, `kGrowthRetryTextDefaultKey = "SYS_05BTN_TTL_000"`,
  `growth_widget_command_name()`, and `GrowthWidgetState` with `valid`,
  `last_command`, `command_name()`, `is_level_up_only`, `retry_override_key`,
  `retry_hidden`, counters (`show_growth_screen_commands`,
  `show_growth_screen_left_only_commands`, `show_level_up_commands`),
  `apply_show_growth_screen(key)`, `apply_show_growth_screen_left_only()`,
  `apply_show_level_up()`, `total_commands()`, `resolve_retry_text_key()`.
- **`src/gameplay/main_game_session.h` / `.cpp`**: `SessionContext::growth_widget`
  plus a `payload_text_key` lambda (reads `<field>_key` string or
  `<field>.key`, tolerating decoded payload shapes); `apply_script_execution_effects`
  now updates `ctx.growth_widget` on `show_growth_screen`,
  `show_growth_screen_left_only`, `show_level_up`. No `ctx.record` rows, no
  changes to `apply_battle_result_script_commands`, no
  `growth_is_level_up_only` writes, no default `SessionPolicies.retry_text_*`
  hook changes.
- **`src/event_runtime/include/dg/event_runtime/condition_providers.hpp`**:
  includes `gameplay/growth_widget_state.h`; adds
  `gameplay::GrowthWidgetState growth_widget;` to `RuntimePresentationState`.
- **`src/event_runtime/src/event_router.cpp` / `event_router.hpp`**:
  `payload_text_key(payload, key_field, struct_field)` helper and the three
  growth branches in `RuntimePresentationService::on_presentation_event`
  updating `state_.presentation.growth_widget` (same semantics as session).
- **`src/ps4_app/runtime_engine.h` / `.cpp`**: new `RuntimeEngineStatus`
  fields `gameplay_growth_widget_commands`,
  `gameplay_growth_screen_commands`,
  `gameplay_growth_screen_left_only_commands`,
  `gameplay_show_level_up_commands`,
  `gameplay_growth_widget_is_level_up_only`,
  `gameplay_growth_widget_command`,
  `gameplay_growth_widget_retry_override_key`,
  `gameplay_growth_widget_retry_hidden`,
  `gameplay_growth_widget_retry_text_key`, populated from
  `story_state->presentation.growth_widget`.
- **`tests/gameplay/test_fix12_agent37_growth_widget.cpp`** (new, 733 lines):
  four `DG_TEST`s covering the router command matrix on a fresh instance,
  retry-precedence plus cross-check with the recovered resolver and
  `build_choice_dialog` default, applying all decoded 8/2/3 scripts to both
  `RuntimeState` and `SessionContext`, and a full-round run with GameOver
  isolation and the policy seam.
- **`tests/gameplay/CMakeLists.txt`**: target
  `dg_fix12_agent37_growth_widget_tests` (links `dg_gameplay_session`,
  `dg_event_runtime`, `dg_warnings`; defines `DG_STORY_BUNDLE_PATH`) and ctest
  `gameplay.fix12_agent37_growth_widget`.
- **`tests/ps4_app/test_runtime_engine.cpp`**: growth-widget assertion block
  and printf after the board assertions.
- **`tools/parity/fix12_agent37_growth_widget_audit.py`** (new, 713 lines in
  `b21995d4`, plus path-normalization edit in the evidence commit): pure-stdlib
  deterministic audit; parses `story_bundle.json` directly, parses the PE
  headers/sections/`.pdata` itself, checks pinned anchors, raw instruction
  bytes, `e8` call targets, RIP-relative `lea`, `.text` caller scan, ASCII
  string counts, C++ source tokens and optional harness output; emits
  deterministic JSON.
- **Evidence** under `reports/evidence/fix12/agent-37/`:
  `growth_widget_audit.{json,txt}`, `growth_widget_tests.txt`,
  `ctest_f6a226f7_agent37.txt`, `full_round_trace_f6a226f7.txt`,
  `verification_summary.txt`.

## Verification

Environment: Windows RDP `agent-37`, MinGW-w64 g++ 14.2.0
(`C:/mingw64/bin/c++.exe`), CMake 3.31.6, Ninja 1.13.2, Release,
`-DDG_BUILD_TESTS=ON`, 4 cores.

- **Full build** of the rebased branch in
  `C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a37`:
  `cmake --build ... -j 4` -> exit 0 (194 targets).
- **ctest** `ctest --test-dir ... -j 4 --output-on-failure` (log in
  `reports/evidence/fix12/agent-37/ctest_f6a226f7_agent37.txt`):
  `97% tests passed, 6 tests failed out of 205` (exit 8).
  Failed: `139 gameplay.session_controller`,
  `189 dg_ps4_runtime_real_flow_tests`, `190 dg_ps4_runtime_engine_tests`,
  `194 dg_fix12_agent51_overkill_bridge_tests`, `203 dg_playthrough_tests`,
  `204 dg_playthrough_cli`. Every failure is a stale owner-WIP pin of
  `597` entries / `a6ce4727d645f155` or `records=769` (e.g.
  `test_story_script_runner.cpp:639/642`, `test_main_game_session_scenario.cpp:84/85/106/119/217/220`,
  `test_runtime_real_flow.cpp:384`, `test_runtime_engine.cpp:204`,
  `test_fix12_agent51_overkill_bridge.cpp:248/249/333`), while the actual
  `f6a226f7` head produces `598` entries /
  `c187ff5fc44a2794` and `770` playthrough records. The new ctest
  `gameplay.fix12_agent37_growth_widget` passed (`Test #143 ... Passed 0.17 sec`);
  `gameplay.session_controller` summary on post is `55/57 tests passed, 8
  failed checks`.
- **Baseline invariance** (detached worktree
  `C:\Users\RDP\AppData\Local\Temp\opencode\dg-a37-baseline` @ `f6a226f7`,
  build `dg-build-a37-base`; baseline built its session/trace/engine/playthrough
  targets with exit 0):
  - `dg_gameplay_session_trace.exe full_round` (raw capture via `cmd /c`):
    base = post = 602 lines, 37,580 B, sha256
    `2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`,
    `ticks=153`, `hash=c187ff5fc44a2794`, byte-identical (`True`). Evidence
    copy: `reports/evidence/fix12/agent-37/full_round_trace_f6a226f7.txt`.
  - `dg_playthrough.exe --repo-root <tree> --out <dir>`: base = post = `ok=1
    records=770 body_records=768 final_tick=2795 final_screen=load`, trace
    106,429 B, sha256
    `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`,
    byte-identical (`True`).
  - `dg_gameplay_session_tests.exe`: base `55/57 tests passed, 8 failed
    checks` (exit 1), post identical.
  - `dg_ps4_runtime_engine_tests.exe`: base = post = 1 failure
    (`tests/ps4_app/test_runtime_engine.cpp:204` stale hash pin); the new
    growth-widget assertion passes and prints `runtime engine growth widget:
    commands=1 growth_screen=0 left_only=0 show_level_up=1 last=ShowLevelUp
    level_up_only=1 override='' hidden=0 resolved='SYS_05BTN_TTL_000'`.
  - `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
    <post trace.jsonl>`: 77/79, failing only `session.entries: expected 597,
    got 598` and `session.trace_hash: expected 'a6ce4727d645f155', got
    'c187ff5fc44a2794'` (same stale pins; post trace is byte-identical to
    baseline).
  - Earlier on the pre-rebase base `40da1a69` the analogous mismatches were
    597 entries / `d4693f732f73531a` vs stale 576 / `3a80607ffc002bcb`,
    with identical base-vs-post invariance; `f6a226f7`'s merged a6 state
    machine adds one trailing `reset_progress_for_new_game lp=0` record and a
    `transition ... options=From=NewGame?` line.
- **New test binary** `dg_fix12_agent37_growth_widget_tests.exe` (log:
  `growth_widget_tests.txt`): `Summary: 4/4 tests passed, 0 failed checks`
  (exit 0), printing:
  - `growth widget router matrix: show_growth_screen=3 left_only=2
    show_level_up=2 last=ShowGrowthScreenLeftOnly is_level_up_only=0
    override='' hidden=1 resolved=''`
  - `retry resolver precedence: hidden>override>default verified`
  - `decoded growth scripts: growth_screen=8 left_only=2 show_level_up=3 all
    applied to RuntimeState + SessionContext`
  - `growth event: script=CS_EVENT_010_00 export=26 kind=show_level_up`
  - `full-round growth widget: executions=56 growth_screen=0 left_only=0
    show_level_up=1 -> last=ShowLevelUp is_level_up_only=1 override=''
    hidden=0 resolved='SYS_05BTN_TTL_000'`
- **Independent audit tool**:
  `python tools\parity\fix12_agent37_growth_widget_audit.py --harness
  C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a37\bin\dg_fix12_agent37_growth_widget_tests.exe`
  -> exit 0, `summary: 60/60 checks passed, 0 failed` (bundle 6, exe 47,
  cpp 7) -> `reports/evidence/fix12/agent-37/growth_widget_audit.json`
  (29,850 B) and `growth_widget_audit.txt`. Verified the recorded C++ file
  sha256s match the working tree at `b21995d4`.
- **Existing exe audits on this branch**:
  - `python tools\gameplay\p07_validate.py --exe`: `[data] hashes 5/5 PASS`,
    `[vectors] 476/476 PASS units=30`, `[dossier] 30/30 ...
    referenced_vectors=476 PASS`, `[constants] 111/111 PASS`,
    `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14
    PASS`, `OVERALL PASS` (exit 0).
  - `python tools\parity\fix12_script_command_spec.py --quiet --json-out
    <temp>` -> `PASS: 81 script checks, 7 exe checks` (exit 0; JSON 386,660 B,
    sha256 `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`).
  - Via ctest: `gameplay.fix12_agent12_board_state` passed (6/6 tests) and
    `gameplay.story_event_bridge` passed (5/5 tests).

### What failed / limitations

- The six ctest failures and the engine line 204 / session 8 failed checks are
  pre-existing stale pins on `f6a226f7` (baseline produces byte-identical
  traces and the same failures); I deliberately did **not** rewrite pins on a
  helper branch — owner a20 refreshes them once on the final head.
- No PS4 hardware or live original-game runtime capture was available in this
  environment; console/parity rows remain PENDING/BLOCKED and are not claimed.
- Residual (not modeled): the popup widget lifecycle/visuals — `OnGrowthFinished`
  `0x144d89400` opening `WB_LevelUpOk` — are host-presentation work; this slice
  models the recovered command state (`level_up_only`, retry override, hide
  byte, counters) and retry-text resolution. The `CreateWidget 0x143dc77f0`
  label is inherited from repo recovered analysis, not from symbols in the
  stripped exe (its bytes are pinned by anchor sha256).

## Handoff / Next steps

- **Owner a20**: cherry-pick `b21995d4` (or merge `agent-37/help-fix12`) onto
  the final integration head. The only likely conflict is the include block in
  `src/gameplay/main_game_session.h`; keep both `growth_widget_state.h` and
  `retry_save_state.h`. If `fix12c`/a22 wants to carry this slice, `b21995d4`
  is a single clean commit on top of `f6a226f7`.
- **Pin refresh (owner)**: the six failing tests listed above (plus peer a45
  reported in #fix12 that `tools/parity/fix12_pin_consistency_audit.py
  --refresh` does not rewrite five advisory reference-flow pin literals in
  `tests/parity/test_p20_agent21_reference_flow.py` and
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`; verify on
  the final head before the release gate). Current observed head values:
  full-round 598 entries / 153 ticks / `c187ff5fc44a2794`, raw trace 37,580 B
  sha256 `2791dec3...`; p20 playthrough 770 records / 768 body / 106,429 B
  sha256 `bedc572f...`.
- **Next verification hook**: re-run
  `python tools\parity\fix12_agent37_growth_widget_audit.py --harness
  <final build>\bin\dg_fix12_agent37_growth_widget_tests.exe` on the final head
  (it is deterministic and fast, <5 s); if the final head regenerates pins,
  also re-run `fix12_script_command_spec.py` and `p07_validate.py --exe`.
- **Follow-up (optional, separate slice)**: route `ShowLevelUp`'s
  `OnGrowthFinished` (`0x144d89400`) -> `WB_LevelUpOk` popup state into host
  presentation if a future decode covers the dialog's OK property/animation;
  do not merge it into this helper commit.

## Round 3 — owner final merge, growth regression fix, and player Busted (+0x120) IsFamOverkill fix

### Summary

Round 3 helper assignment for `fix12` (owner agent-20, final head
`af2ddd78`). The owner final tree was merged into `agent-37/help-fix12` at
merge commit `daa4adbb` (parents: round-2 head `dd54ee00`, owner final
`af2ddd78`). Relative to `af2ddd78` the branch deletes nothing
(`git diff --diff-filter=D --name-status af2ddd78` is empty); the net
contribution is the round-2 P03-C growth-widget slice, the growth regression
fix found after that merge, and the new player-Busted overkill fix.

Commits added in round 3 (on top of `daa4adbb`):

- `fbc5ff6d` growth-widget merge fix (1 file, +9/-3): decoded growth-widget
  commands apply immediately again instead of waiting behind the owner's timed
  `PendingScriptEffect` queue.
- `27eb5600` player_busted (`byte_0x120`) fix: 12 files, +208/-19 (7 source
  files, 5 test files). Verified in a scratch detached worktree that this
  single commit cherry-picks cleanly onto `af2ddd78` (exit 0; only
  `main_game_session.cpp` and `runtime_engine.cpp` auto-merged), so the owner
  can take the overkill fix without taking the growth slice.
- final commit: this report section plus
  `reports/evidence/fix12/agent-37/round3/` (25 files).

### Findings

1. **Owner final `af2ddd78` does not contain the round-2 growth-widget
   slice.** Merging it keeps the slice with zero deletions vs `af2ddd78`.
   Conflicts were resolved in `src/gameplay/main_game_session.{h,cpp}`: kept
   owner `set_bgm_volume`, timed `PendingScriptEffect` (`due_seconds`,
   `queue_effect`, `apply_script_effects_due`) and save-service ending dedup,
   plus the round-2 growth-widget state/`RetryText` override. Round 2's
   `b21995d4` was never merged into owner final.
2. **Merge-induced regression (fixed in `fbc5ff6d`).** On the raw merge tree
   `daa4adbb`, ctest was 205/206: only
   `gameplay.fix12_agent37_growth_widget` failed (2/4 tests, 84 failed checks,
   e.g. `last_command=None expected=ShowGrowthScreen`), while the other 205
   tests and `dg_gameplay_session_tests` 69/69 passed. Cause: the merge
   resolution routed the three growth branches through the owner's
   `queue_effect`, deferring them behind wait barriers; the decoded
   `CS_EVENT_*` scripts expect the widget state at execution time (as in round
   2 `b21995d4` and in `RuntimePresentationService`). Fix: those three
   branches call `apply_script_effect(*this, effect)` directly; ending, fade
   and BGM effects keep the wait-ordered queue. Growth tests return to 4/4.
3. **Original bug confirmed by own disassembly and a57 audits:** the recovered
   `IsFamOverkill` `0x144df26b0` reads the Fam status overflow
   (`GetExcessAlcohol` `0x144daa4d0` = `max(0, [rcx+0x124]-[rcx+0x12c])`),
   margin `rule[+0xec]` clamped min 1 / default 10, and the player status byte
   `+0x120`: `cmpb $0x0,0x120(%rdx)` at `0x144df273c` and
   `test %dl,%dl; jne 0x144df2779` at `0x144df2763`-`0x144df276a`; a nonzero
   byte forces false. The `IsBusted` getter `0x144cf8d30` reads the same byte
   `+0x120`. `CalcVictoryCoinReward` `0x144ded2b0` calls `IsFamOverkill` at
   `0x144ded350` and adds `max(rule[+0xf0],0; default 5) * excess`.
   `tools/parity/fix12_agent57_overkill_exe_audit.py --exe <original exe>`
   -> PASS 8/8 checks including
   `is_fam_overkill_player_status_byte_0x120_must_be_zero` (json sha256
   `b2f9ac0c...c60b3` in round-2 notes; round-3 copy in
   `round3/a57_overkill_exe_audit.json`). Before this fix
   `src/gameplay/scoring.cpp` hardcoded `byte_0x120 = 0` in both
   `evaluate_victory_coin_reward` and `evaluate_overkill`, while the recovered
   model `rec::is_fam_overkill`/`rec::calc_victory_coin_reward` in
   `scoring_recovered.cpp` already honored the byte.
4. **Runtime behavior.** `ctx.last_player_busted` / `last_fam_busted` are now
   derived from `is_bust_outcome(app.outcome)` (`Busted || OverkillBusted`,
   matching `bar_rules` `out.busted` / byte `+0x120`; `Safe` and
   `LastCallReset` excluded) before `evaluate_overkill`, and forwarded to
   `evaluate_overkill`, `evaluate_session_victory_coin`, the story bridge
   `apply_fam_overkill`, and `runtime_engine.cpp`'s
   `on_overkill_evaluated` -> `apply_battle_overkill`. The values themselves
   were already computed in the same Cheer state, just after overkill and
   before `busted_select`; only the timing moved earlier. Before the fix a
   simultaneous both-bust (player 17/14, Fam 17/6, excess 11 >= margin 10)
   yielded `overkill=true`, `overkill_excess=11`, victory-coin base
   `2*34 + 5*11 = 123`; after the fix `overkill=false`, `overkill_excess=0`,
   base `2*34 = 68` with no `ShowOverkillBonus`. A safe player with Fam bust
   (1/14, Fam 109/6, excess 103) still yields `overkill=true` and base
   `2*110 + 5*103 = 735`. `CS_Battle_Draw` always runs `AddCoinBattleWin`
   (requires_overkill=false), so the both-bust branch pays 68; Win / Event 110
   bonus commands stay gated on `BCS_ChobiCondition_FamOverkill`. No trace
   line formats or texts were changed, so existing pins are unchanged.

### Changes

- `src/gameplay/main_game_session.cpp`: growth branches apply directly
  (`fbc5ff6d`); bust flags derived before overkill and passed to
  `evaluate_overkill` (line 2279), `evaluate_session_victory_coin` (line
  2608), and the story bridge (line 3993) (`27eb5600`).
- `src/gameplay/scoring.h`, `src/gameplay/scoring.cpp`:
  `VictoryCoinInput::player_busted`, `OverkillEvaluation::player_busted`, 4th
  `evaluate_overkill` parameter; the status object's `byte_0x120` is now taken
  from the flag in both `evaluate_victory_coin_reward` and `evaluate_overkill`
  (hooks see the corrected reference predicate).
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` +
  `src/event_runtime/src/condition_providers.cpp`: `apply_fam_overkill(...,
  bool player_busted = false)`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` +
  `src/event_runtime/src/event_router.cpp`: `apply_battle_overkill(...,
  bool player_busted = false)`.
- `src/ps4_app/runtime_engine.cpp`: `on_overkill_evaluated` passes
  `ctx.last_player_busted`.
- Tests:
  - `tests/gameplay/test_main_game_session_results.cpp`:
    `fix12_agent37_player_busted_suppresses_fam_overkill` (both-bust
    regression with trace/victory-coin/add-coin/state assertions plus a
    safe-player Fam-bust control).
  - `tests/gameplay/test_p16_agent47_scoring_facade.cpp`: `make_status(bool)`,
    busted `VictoryCoinInput` parity against `rec::calc_victory_coin_reward`,
    and `evaluate_overkill(24, 14, hooks, true)` predicate/hook checks.
  - `tests/event_runtime/test_event_conditions.cpp`,
    `tests/event_runtime/test_event_router.cpp`: `player_busted=true`
    suppresses `battle.fam_overkill` and the router stream.
- Evidence in `reports/evidence/fix12/agent-37/round3/`: disassembly excerpts
  (`is_fam_overkill_144df26b0.txt`,
  `calc_victory_coin_reward_144ded2b0.txt`,
  `get_excess_alcohol_144daa4d0.txt`, `is_busted_getter_144cf8d30.txt`),
  `a57_overkill_exe_audit.json`, `source_sha256.txt`, and logs `ctest.txt`,
  `session_tests.txt`, `growth_widget_tests.txt`,
  `growth_widget_audit.{txt,json}`, `scoring_facade_tests.txt`,
  `event_runtime_tests.txt`, `overkill_bridge_tests.txt`, `pin_audit.txt`,
  `p07_validate_exe.txt`, `par03_boundary.txt`, `par03_independent.txt`,
  `a57_overkill_branch_audit.txt`, `p20_scoring_flow_audit.{txt,json}`,
  `ref_flow.txt`, `ref_flow_evidence.json`, `unittest_parity.txt`,
  `build_incremental.txt`.

### Verification

All checks ran on the final tree (equivalent to commit `27eb5600` plus this
report/evidence) in worktree `...\Temp\opencode\a37-fix12-r3`, build dir
`...\Temp\opencode\a37-r3-build` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja, 4
jobs, Release). Original exe: sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B.

| check | result |
| --- | --- |
| `cmake --build <build> -j 4` | exit 0 final incremental build (log `build_incremental.txt`; all affected test binaries relinked 11:45) |
| `ctest --test-dir <build> -j 4 --output-on-failure` | `100% tests passed, 0 tests failed out of 206` (21.92 s); raw merge baseline was 205/206 |
| `dg_gameplay_session_tests.exe` | `70/70 tests passed, 0 failed checks` (baseline merge tree 69/69; +1 new regression test) |
| `dg_fix12_agent37_growth_widget_tests.exe` | `4/4 tests passed, 0 failed checks` (baseline merge tree 2/4, 84 failed checks) |
| `dg_p16_agent47_scoring_facade_tests.exe` | `8/8 tests passed, 0 failed checks` |
| `dg_event_runtime_tests.exe` | `98 test(s) run, 0 failed` |
| `dg_fix12_agent51_overkill_bridge_tests.exe` | `PASS` |
| `fix12_agent37_growth_widget_audit.py --harness <growth tests>` | `summary: 60/60 checks passed, 0 failed`; recorded source hashes match `round3/source_sha256.txt` |
| `fix12_pin_consistency_audit.py --repo-root . --build-dir <build>` | `verdict=PASS`, pins `40 checked, 0 stale/missing`; r15 `598 entries/153 ticks/hash=84d8b725fc947348` (seed 12345 `e8295db5d337a882`), p20 `770 records/768 body/106,429 B sha256=a079ce1b...8f77 final_tick=2795 deterministic=True`; r15/p20 artifacts OK without refresh |
| `python tools\gameplay\p07_validate.py --exe <original exe>` | `OVERALL PASS` (hashes 5/5, vectors 476/476, dossier 30/30, constants 111/111, exe 88/88 + data 14/14) |
| `par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness <build>\bin\dg_p16_agent5_scoring_conformance.exe` | `boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` |
| `par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data` | `checks=216 passed=216 failed=0 verdict=PASS` |
| `fix12_agent57_overkill_branch_audit.py` | `checks=17 passed=17 failed=0 verdict=PASS` |
| `fix12_agent57_overkill_exe_audit.py --exe <original exe>` | `checks_passed=8 checks_total=8 verdict=PASS` |
| `p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl` | `checks passed: 79/79`, `RESULT: PASS` |
| `p20_agent21_reference_flow\run_reference_flow.py --runs 2` | `records=818 bytes=146463 sha256=e11f4bbe...0219 runs=2 deterministic=true checks=63 passed`, exit 0 |
| `python -m unittest discover -s tests\parity -p "test_*.py"` | `Ran 407 tests ... OK (skipped=4)` |
| `git diff --check` | exit 0 |

### What failed / limitations

- The raw merged tree `daa4adbb` failed `gameplay.fix12_agent37_growth_widget`
  (2/4 tests, 84 checks) until `fbc5ff6d`; this is recorded above and fixed.
- No PS4 hardware or live original-game runtime capture was available in this
  environment; console behavior and the visual overkill widget remain
  console-PENDING. All claims here are host/exe/disassembly based.
- Owner `reports/tasks/fix12.md` and `reports/evidence/fix12/agent-20/` were
  left untouched. The owner's documented session test count 69/69 becomes
  70/70 once this slice is merged (one added regression test).
- The growth-widget popup visual lifecycle gap from round 2 remains as stated
  above; this round did not regress it.

### Handoff / Next steps

- **Owner a20**: `af2ddd78` is an ancestor of the pushed branch. Either merge
  / fast-forward `agent-37/help-fix12` (zero deletions vs `af2ddd78`) or
  cherry-pick `27eb5600` for the player_busted fix alone (verified clean on
  `af2ddd78`, 12 files +208/-19, independent of the growth slice). If taking
  the growth slice too, include `daa4adbb` + `fbc5ff6d` (or just merge the
  branch).
- Any other caller constructing a scoring status for a busted player must set
  `VictoryCoinInput::player_busted` / pass `player_busted=true`; defaults stay
  `false`, preserving previous behavior for non-busted players.
- After integration re-run `ctest` and
  `fix12_agent37_growth_widget_audit.py`; the pin audit should still pass
  without `--refresh` because no trace text/format changed.
- No PS4 console build/run was performed in this round.
