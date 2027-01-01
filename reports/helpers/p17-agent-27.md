# p17 helper (agent-27) — BP 4-class handlers + RunScript / Jump / Random / Weight / Case / Wait recovered semantics

## Summary

Helper slice for owner agent-3 on task p17 (branch `agent-27/help-p17`, base
`8018511` "p17 base: merge p09 recovered contract + p70 host VM harness").
Added a standalone, additive module `dg::story::recovered` in NEW files that
implements the p09-recovered core EventScript handlers exactly as documented in
`docs/gameplay/eventscript_vm_recovered.md` /
`analysis/gameplay/eventscript_vm_recovered.json` and the authoritative Python
reference `tools/gameplay/eventscript_vm_reference.py`:

- the 4 decoded BP command classes (`BP_ChobiCommand_AddCoinBattleWin_C`,
  `HideCoinUI_C`, `HideSelectGlassGuide_C`, `ShowSelectGlassGuide_C`);
- `CBS_Command_RunScript` (resolver status, diagnostics, recursion/self-origin,
  nested depth limit, command copy, frame push, return values);
- `CBS_Command_Jump` (Execute always returns 0 + ctx registration, post-exec
  relocation via `TargetPath[0].Index` → `execution_order` → root `Commands`);
- `CBS_Command_Random` (rand15 roll formula, weight default/sanitization,
  weighted pick, `SelectedCandidate` frame, return 1 only when selected);
- `CBS_Command_Weight` / `CBS_Command_Case` shared Execute (push `Commands`,
  return 1, never read Weight or evaluate Conditions);
- `CBS_Command_Wait` (`Seconds` +0x80 only, wait flag, aborting forces 0,
  negative clamp, never reads `MaxWaitSeconds`).

No owner files were touched (`src/story/src/vm.cpp`, `vm.hpp`,
`command_table.cpp`, `command_handlers.hpp` untouched). Only new files plus
minimal additive CMake registration. Owner agent-3 integrates into the VM.

## Findings

All facts below are taken from the committed p09 dossier/reference (exe VAs
referenced in the code and in `docs/gameplay/eventscript_vm_recovered.md`):

- **BP 4 classes**: only four `BP_ChobiCommand_*` classes occur in the 126
  scripts, total 17 exports: `AddCoinBattleWin_C` ×4, `HideCoinUI_C` ×6,
  `HideSelectGlassGuide_C` ×4, `ShowSelectGlassGuide_C` ×3. Entry offsets
  182 / 279 / 301 / 301, ubergraph expression counts 18/17/17/17, p09 CFG step
  counts 15/14/13/13. AddCoinBattleWin has the latent Delay at pc346
  (`Linkage=SkipOffsetConst(26)`, `Uid=1224517412`) resuming at pc26:
  `GetWorldSubsystem(BCS_MainGameSubsystem)` → `CalcVictoryCoinReward` →
  `GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)` → `AddCoin(reward)` →
  pc177 `Jump(15)` → `FinishExecute` → pc25 `PopExecutionFlow`, with pc401
  Return after the synchronous path. HideCoinUI/SelectGlass paths are guarded by
  `Array_IsNotEmpty` (empty paths FinishExecute at pc249 / pc271). AddCoin's
  pc255 `Array_Get(FoundWidgets, 0)` is unguarded.
- **Raw Kismet jumps omitted from the p09 CFG step table**: p09's step lists
  merge terminals, but the raw ubergraph has `Jump(284)` at pc20 after
  HideCoinUI's pc10 FinishExecute, and `Jump(306)` at pc20 (non-empty) and
  pc281 (empty) for SelectGlass. The execution traces in this module include
  those jumps; `BpProgram.steps` still exposes the exact p09 table counts
  (15/14/13/13) so the dossier contract is testable.
- **RunScript**: corpus has 153 `CBS_Command_RunScript` exports, 49 distinct
  target asset paths, 152 resolved and exactly 1 unresolved:
  `Search/CS_Serach_ConfirmFinishSearch` export 44 references
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00`,
  which has no asset; sibling `CS_EVENT_060_01` exists and is never aliased.
  Check order: resolve (`the script asset could not be resolved` @ `0x14756c310`)
  → compiled (`the target script is not compiled: %s` @ `0x14756c360`) →
  chain[0] recursion (`the target script is the one that started this run` @
  `0x14756c430`) → chain[1..] recursion (`the target script is already running
  further up the call chain` @ `0x14756c3b0`) → depth limit (`the nested script
  depth limit of %d was reached` @ `0x14756c4a0`). Rejections return 0, push no
  frame and let the parent continue. Success copies target root `Commands`,
  stores `Fingerprint.CompilerVersion` (4 in decoded corpus)/timestamp
  (0, absent from decoded JSON)/ctx, binds ctx (cmd+0xc0), `frame_push`
  `SubCommands` (`0x147560120`), returns 1.
- **Jump**: 65 exports; all 65 resolve (`TargetPath[0].Index` into
  `execution_order`, relocated to root `Commands` cursor); all have
  `Section="None"`; 9/65 Jump exports are themselves root commands (most are
  nested). Exactly 2 backward jumps exist, both in
  `EVENT_230/CS_EVENT_230_00` exports 126/127 → execution index 75. Execute
  (`0x14448e4d0`) always returns 0 and registers the context at ctx+0xb8; the
  post-exec `jump_handler` (`0x144488c50`) relocates to
  `execution_order[TargetPath[0].Index]` when that command is in the root
  `Commands` array.
- **Random**: 82 exports; candidate counts 2..27; every candidate in the corpus
  is a `CBS_Command_Weight` with no explicit `Weight` property, so the ctor
  default 1.0f applies uniformly. Roll =
  `clamp((rand() & 0x7fff) * 3.0518509447574615e-05, 0, 1)` (scale is exactly
  32769 / 2^30; max roll ≈ 0.9999999990686774). Weights: missing/null candidate
  → 0, non-positive/NaN/inf → 0 (candidate_weight), total ≤ 0 → returns 0
  (`xor bl,bl` `0x14448e9a3`) and pushes no frame; otherwise first positive
  where `roll*total < cumulative` (strict, verified exact at the boundary
  roll(16384)·2 == 1+1/32768 with float32 weights), else last positive; on
  success resets and appends `SelectedCandidate` (+0x90/+0x98/+0x9c), frame_push
  FName `SelectedCandidate` (`0x14755f980`), returns 1 (`mov bl,1`
  `0x14448e99a`).
- **Case / Weight shared Execute** (`0x14448e150`, 56 bytes): both classes share
  one Execute that only does `frame_push` on FName `Commands` (`0x14755b250`
  via `0x144486e60`) and returns 1. It never reads `Weight` and never evaluates
  `Conditions`. Corpus: 262 Case (23 without `Commands` → empty frame, 43 without
  `Conditions`), 475 Weight with 0 explicit `Weight` properties.
- **Wait** Execute (`0x14448f1f0`): reads float `Seconds` at +0x80 (ctor
  `0x14448f1b0` default 0.0f), tail-calls `wait_helper` `0x144486710`, sets
  wait flag at cmd+0x4d, ctx+0x135 aborting forces delay 0, negative clamps to
  0, returns 1. Never falls back to `MaxWaitSeconds` (a Dialogue property).
  Corpus: 429 Wait exports, all carry `Seconds`, none negative, max
  `5.400000095367432` (`5.4f`) in `Search/CS_Search_GetKey_Gold` export 82.
- **Root invariant**: for all 126 scripts root `Commands` equals
  `execution_order_export_indices` (126/126).

Residual unknowns / limits (unchanged from p09, documented not invented):
1. The native *configured* numeric RunScript nested depth limit was not
   recovered. `kRunScriptNestedDepthLimit` defaults to 64 (host
   `VmConfig::max_call_depth` default) and every entry point takes an explicit
   limit; `bundle.cpp` uses 32. Callers must pass the chosen value.
2. The `%s` field in the NotCompiled diagnostic (`0x14756c360`) was not
   recovered; this model inserts the decoded raw target path (e.g.
   `/Game/.../Target.Target`). Matches the reference's raw target field usage.
3. Jump's helper models the relocation logic; the `jump_register` gates
   (`ctx+0xc8==cmd`, generation cmd+0x40, ctx state not 3/4, sequence
   ctx+0x118 at `0x14448aa80`) are assumed validated by the integrating VM.
   `ctx_present=false` models an unresolvable weak context.
4. AddCoin's missing/nil `WB_MainGame_C` → `Array_Get(0)` is out of bounds;
   native null-Item handling of the following virtual call is modelled as
   "widget action skipped" while the Delay latent path still schedules and
   resumes. The module records this explicitly via
   `array_get_unguarded`/`array_get_out_of_bounds`/`WidgetActionSkipped`.
5. BP step lists (`BpProgram.steps`) are the p09 dossier CFG table; the executed
   traces include the raw jumps at pc20/pc281 (see Findings).

## Changes

New files (all under `repo/`):
- `src/story/include/dg/story/recovered_core_handlers.hpp` (517 lines) —
  `dg::story::recovered` public API: BP program table/execution context/result,
  RunScript state/resolver/decision, `find_script_exact`, `script_root_commands`,
  `make_library_run_script_target`, Jump parse/execute/resolve, Random
  roll/weights/selection, Case/Weight `CommandsFrameRequest`, Wait execution.
- `src/story/src/recovered_core_handlers.cpp` (922 lines) — implementation from
  p09 semantics/reference above.
- `tests/event_runtime/test_recovered_core_handlers.cpp` (1592 lines) — 12
  `TEST_CASE`s: `bp_program_table`, `bp_execution_add_coin_battle_win`,
  `bp_execution_hide_coin_ui`, `bp_execution_select_glass_guide`,
  `run_script_success_and_copy`, `run_script_missing_and_not_compiled`,
  `run_script_recursion_and_depth_limit`, `jump_execute_and_relocation`,
  `random_weighted_selection`, `case_weight_shared_execute`, `wait_semantics`,
  `corpus_126_scripts` (loads `analysis/gameplay/event_scripts_decoded.json`,
  all 126 scripts regression).
- `reports/helpers/p17-agent-27.md` — this report.

Additive CMake registration (minimal, owner can keep or adjust):
- `src/story/CMakeLists.txt`: added `src/recovered_core_handlers.cpp` to
  `dg_story` sources (1 line).
- `tests/event_runtime/CMakeLists.txt`: added
  `test_recovered_core_handlers.cpp` to `dg_event_runtime_tests` and
  `add_test(NAME event_runtime.recovered_core COMMAND dg_event_runtime_tests
  "--filter=event_recovered_core")`.

File SHA-256 (pre-commit working tree):
- `e9094ed34f2452be8f6d7fe9754b6d46fd30991fc9c64566b707bfca86a6eff9` header
- `f083d35af72a4ab77f677408a6903fe1310193e7471fe45b62b02f24493eb0d4` impl
- `3228f7a7a2c7c60b2f730ea6329845bc5bec26fd46527214c45b0cc8807c3408` tests

Toolchain: Windows CMake 3.31.6, Ninja 1.13.2, MinGW-w64 g++ 14.2.0
(`C:/mingw64/bin/c++.exe`), C++20 root build, `dg_story` C++17.

## Verification

Configured and built:
```
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=ON
cmake --build build --target dg_event_runtime_tests -j 8
cmake --build build --target dg_eventscript_harness -j 8
cmake --build build --target dg_story_tests -j 8
```
All compiled clean with warnings-as-errors (link of `dg_event_runtime_tests`
succeeded, no warnings/errors in the new files).

Targeted test run:
```
.\build\bin\dg_event_runtime_tests.exe --filter=event_recovered_core
[==========] 12 test(s) run, 0 failed
```

Event runtime ctest suite (all 8 tests, includes harness CLI and `.all`):
```
ctest --test-dir build -R "event_runtime" --output-on-failure
1/8 event_runtime.conditions ..........   Passed    0.02 sec
2/8 event_runtime.router ..............   Passed    0.01 sec
3/8 event_runtime.vm ..................   Passed    0.41 sec
4/8 event_runtime.harness .............   Passed    0.37 sec
5/8 event_runtime.recovered_core ......   Passed    0.08 sec
6/8 event_runtime.harness_cli_smoke ...   Passed    0.11 sec
7/8 event_runtime.harness_cli_full ....   Passed    0.15 sec
8/8 dg_event_runtime_tests.all ........   Passed    0.90 sec
100% tests passed, 0 tests failed out of 8
Total Test time (real) =   2.10 sec
```

Story test suite: `dg_story_tests` built and `ctest --test-dir build -R "^story"`
passed all 22 story tests (verified exit 0; includes
`story.typed_commands_replay_decoded_exports_per_class` and
`story.decoded_library_smoke_executes_all_scripts`).

Full-tree build note (unrelated pre-existing failure): `cmake --build build -j 8`
stops at `dg_fam_integration` with `-Werror=dangling-reference` errors in
`src/gameplay/fam_asset_catalog.cpp:334` and `:524`. That file is outside this
helper's scope and untouched; the targeted libraries/binaries above all build
and pass.

No unchecked checklist items; every test above was actually executed and
observed.

## Handoff / Next steps

Owner agent-3 can integrate by:
1. Wiring `dg::story::recovered` into `src/story/src/vm.cpp`:
   - core dispatch for `CBS_Command_RunScript`, `Jump`, `Random`, `Case`,
     `Weight`, `Wait` using the decisions here (owner's handler contract in
     `command_handlers.hpp` untouched by this helper);
   - the 4 BP classes via `find_bp_program` / `execute_bp_program`, feeding the
     result into the host execution frame / subsystem callbacks.
2. Passing the VM's actual `max_call_depth` into `RunScriptState` (native
   configured value still unrecovered — pick host config explicitly, do not
   assume 64 is from the exe).
3. Checking `frame_property`/`context_bound` (`SubCommands` / cmd+0xc0) and
   `SelectedCandidate` frame-key wiring if the owner's frame push API expects
   the FName.
4. Keeping or folding the two CMake registrations; testfilter
   `event_recovered_core` is safe to run in CI.

Remaining probes for owner/next helper: the native configured RunScript depth
limit constant, the NotCompiled `%s` field, and the exact Kismet null-Item
behavior for unguarded `Array_Get` in AddCoinBattleWin. No code blockers found
for the implemented slice.
