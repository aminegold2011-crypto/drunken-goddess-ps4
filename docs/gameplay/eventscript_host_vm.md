# Host EventScript VM and 126-script execution harness (p70)

Status: implemented and host-verified on branch `agent-53/p70` (agent-53,
2026-12-30). Trace schema: `dgps4.eventscript_trace/1`.

This document describes the host EventScript interpreter in `src/story` +
`src/event_runtime`, the JSONL trace harness and `dg_eventscript_harness`
CLI, the evidence status of every handler/command class, and the remaining
native-semantics blockers owned by p09/p38 (exe recovery) and p54 (catalog).

No original game files, binaries or media are committed. All counts and
hashes below were produced from the committed decoded artifacts under
`analysis/gameplay/` and the host build described under
[Reproduce and verify](#reproduce-and-verify).

## Scope and result

- All **126** decoded EventScript assets (6,547 exports) execute to `Finished`
  with **0 faults** under the host VM with the default deterministic driver
  policy.
- Command classes: **173** = 37 r02 specialized typed classes + 128 r27
  schema-mapped typed classes + 4 r02 silent control classes + 4 r27 generic
  unknown classes (`BP_ChobiCommand_*_C`). Every one is covered by tests and
  by the trace harness.
- Conditions: **41** classes = 3 core `CBS_Condition_*` classes evaluated
  natively in `ScriptVm` + 38 `BCS_ChobiCondition_*` classes delegated to
  `dg::event_runtime::ConditionEvaluator`.
- Unknown/generic command classes are **explicit**: every generic dispatch
  emits a `command` event carrying `category`, `schema_mapped:false` and a
  non-empty `unknown_reason`, increments `unknown_command_count()`, and
  optionally faults with `VmConfig::strict_unknown_commands`
  (`--strict-unknown`).
- Missing targets are **explicit**: unresolved `RunScript` and `Jump` targets
  emit an event with `resolved:false`, record a diagnostic, are counted in
  `missing_targets`, and can fault (`--stop-on-missing-script` for RunScript,
  strict unknown mode for generic commands).
- Existing r02/r14 smoke and integration oracles are preserved unchanged:
  `story::run_library_smoke` events=3,182 / commands=4,699 / diagnostics=324 /
  trace `cce9095e6e99c230`; `RuntimeAdapter::run_library` events=3,137 /
  commands=4,624 / diagnostics=60 / per-script XOR trace
  `815cae505a60dc5e`.

## Corpus artifacts

| Artifact | Size (bytes) | SHA-256 |
|---|---:|---|
| `analysis/gameplay/story_bundle.json` | 3,475,630 | `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` |
| `analysis/gameplay/event_scripts_decoded.json` | 3,447,156 | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| `analysis/gameplay/event_command_handlers.json` | 159,818 | `f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691` |
| `analysis/gameplay/event_command_schema.json` | 689,679 | `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2` |

Decoded corpus invariants (verified in `event_harness.catalog_and_handler_coverage`):

| Item | Count |
|---|---:|
| Scripts (`CBS_ScriptAsset`) | 126 |
| Exports | 6,547 |
| Command exports | 6,054 |
| Command classes | 173 |
| Condition exports / classes | 367 / 41 |
| Distinct command `event_kind`s (typed + `command`) | 158 (157 typed + 1 generic) |
| `RunScript` exports | 153 (102 in execution order, 51 outside) |
| `Jump` exports | 65 (all 65 `TargetPath` indices match a `Label` export) |
| `CBS_Command_Weight` exports | 475 (all omit the `Weight` property) |
| `CBS_Command_Random` exports | 82 (2–27 candidates each) |
| `CBS_Command_Wait` exports | 429 (all carry a positive `Seconds`) |
| Dialogue-family exports | 1,036 (732 omit `Auto`, 304 carry it) |

## Architecture

| Layer | Files | Role |
|---|---|---|
| Script library + VM | `src/story/include/dg/story/{script,vm,command_handlers}.hpp`, `src/story/src/{vm,command_table}.cpp` | Loads `story_bundle.json`, walks `execution_order`, evaluates core conditions, dispatches 41 specialized command classes, 128 schema-typed handlers and generic unknown commands. |
| Runtime integration | `src/event_runtime/include/dg/event_runtime/{runtime_adapter,condition_providers,event_router}.hpp` + `src/event_runtime/src/*.cpp` | `RuntimeState` + `RuntimeStateConditionProvider` (38 Chobi predicates), `ConditionEvaluator` chain, `EventRouter` classification/services, `RuntimeAdapter` deterministic driver. |
| Trace harness | `src/event_runtime/include/dg/event_runtime/trace_harness.hpp`, `src/event_runtime/src/trace_harness.cpp` | Runs selected scripts through `RuntimeAdapter`, records events/diagnostics/summaries as JSONL, computes hashes and aggregate stats. |
| Host CLI | `src/event_runtime/tools/eventscript_harness_cli.cpp` | `dg_eventscript_harness` executable (host only, guarded by `NOT DG_TARGET_PS4`). Default bundle is compiled in as `DG_EVENT_RUNTIME_SOURCE_DIR/analysis/gameplay/story_bundle.json`. |
| Tests | `tests/event_runtime/test_event_host_harness.cpp`, `tests/test_story.cpp` | 6 harness tests + updated story unknown-command assertions. |

### Dispatch and control flow

`ScriptVm::start()` builds a top-level frame from `script.execution_order`
(the decoded `Commands` order of the root `CBS_ScriptAsset`) and emits
`script_started`. `step()` executes commands until the frame stack drains
(`script_finished`, `Finished`) or a handler yields (`Flow::Stop`).

- **Frames**: `If` pushes `ThenCommands` when its condition refs AND to true,
  else `ElseCommands`; `Case` (when its conditions match) and `Weight` push
  `Commands`; `Switch` evaluates each `Case` condition list in order and
  pushes the first matching case's `Commands`; `Random` selects one
  `Weight` candidate and pushes its `Commands`.
- **RunScript** resolves the instanced `Script.Path` in the library. On
  success it pushes any `SubCommands`, then pushes the target script as a new
  top-level frame (depth capped by `VmConfig::max_call_depth = 64`) and emits
  `script_started` for the target. On a missing target it emits the
  `run_script` event with `resolved:false`, records diagnostic
  `RunScript target not found: <path>`, pushes `SubCommands`, and continues
  unless `VmConfig::stop_on_missing_script` faults with the same message.
- **Jump** reads the last `TargetPath` entry's integer `Index` (position in
  `execution_order`); if absent/out of range it falls back to the first
  `CBS_Command_Label` whose `Name` equals `Label`. On success it truncates
  nested frames and sets the top-level frame `pc` to the target index (`backward`
  is set when `bBackward` is true or the target precedes the current `pc`).
  On failure it emits the `jump` event with `resolved:false`, records
  diagnostic `Jump target not found: <label>`, and continues.
- **Waits**: `CBS_Command_Wait`, `WaitScriptTime`, `WaitMovieTime` enter
  `WaitingTimer` for `Seconds` (if `<= 0`, fall back to `MaxWaitSeconds` if
  positive, else continue immediately). Dialogue-family commands block in
  `WaitingAdvance` unless `Auto` is true (absent `Auto` = false). `WaitNext`
  and `WaitConfirm` block in `WaitingAdvance`. `WaitChoice` /
  `WaitChoiceWithHelp` block in `WaitingChoice` with `Choices` count (0 choices
  = diagnostic + continue). `WaitEvent` blocks in `WaitingExternal` with the
  instanced `Tag` path. `WaitPickKeyItems`, `WaitSelectGlass`,
  `WaitCameraFade`, `WaitFullscreenMovie` block in `WaitingExternal`.
  Schema-typed commands and generic commands honor `Wait` + the first positive
  numeric duration among `Duration`, `FadeSeconds`, `MaxWaitSeconds`, `Seconds`
  when present.
- **Core conditions** (`evaluate_condition`): `CBS_Condition_ArgBool` looks up
  `ConditionContext::bools[Key]` (missing key = diagnostic + false);
  `CBS_Condition_ArgInt` compares `ints[Key]` against `Value` (default 0) with
  `Op` (default `Equal`); `CBS_Condition_ResultIndex` compares the one-based
  choice `result_index` against `Value` (default 1, inferred). `bNegate`
  inverts the final value after evaluation. All other condition classes call
  the injected `ConditionEvaluator` callback (38 Chobi classes in the real
  run); unmapped classes fall back to context lookups and diagnose when unset.
- **Unknown/generic commands**: `handle_generic` emits kind `command` with
  base payload (`class_name`, `properties`) plus `category` (`"unknown"` for
  both catalogued generic and unlisted classes), `schema_mapped:false`, and
  `unknown_reason` (catalog reason for the 4 BP classes, or
  `"command class not in decoded handler catalog"`). It increments
  `unknown_command_count()`. With `strict_unknown_commands` it faults
  `unknown command class: <class>`; otherwise it continues (applying Wait if
  requested).
- **Fault guards**: `max_commands_per_step` (100,000 commands per `step()`
  call, reset each step so waits split long loops), `max_call_depth` (64),
  missing export references diagnose and continue, invalid condition refs
  diagnose and evaluate false.

### Runtime integration (r14 stack)

The harness builds a `ScriptRuntime` containing `RuntimeState` (g03 default
search catalog), `ConditionEvaluator`, `EventRouter` with recording
dialogue/presentation services, and concrete runtime audio/gameplay/save
services bound to `RuntimeState`. `RuntimeAdapter` installs the evaluator
callback on `ScriptVm::conditions()` and the router as event sink.

- **Isolated mode (default, `HarnessOptions::isolated = true`)**: a fresh
  `RuntimeState`/`ConditionEvaluator`/`EventRouter` per script, so each
  script's trace is independent of suite order and reproducible alone. A
  fresh `ScriptVm` is created per script in both modes.
- **Shared-state mode (`--shared-state`, `isolated = false`)**: one runtime
  state shared across scripts in library order, matching
  `RuntimeAdapter::run_library` and r14's full-run integration counts.
  Because gameplay services mutate state (coins, level, one-night counters,
  etc.), condition results differ for scripts later in the order; this is the
  only source of the isolated-vs-shared count delta (e.g. conditions handled
  228 isolated vs 229 shared, events 3,217 vs 3,137).

Both modes are deterministic run-to-run and byte-identical.

## Trace harness and JSONL schema

`run_trace_scripts(library, paths_or_aliases, options, out, bundle_sha256)`
and `run_trace_suite(...)` write compact sorted-key JSON (`save::dump_json`)
with one object per line and LF line endings. `dg_eventscript_harness` writes
the same stream to `--out` or stdout; the one-line human summary goes to
stderr.

Record types, in emission order per script:

1. `{"type":"event","script","sequence","kind","command_class","command_name","export_index","category","payload"}`
   - One record per VM `OutputEvent`. `category` is the route category from
     `classify_event_kind`/`route_category_name` (21 categories + `lifecycle`
     + `unknown`). `command_class`/`command_name`/`export_index` are empty/`-1`
     for lifecycle events (`script_started`, `script_finished`,
     `choice_selected`, `external_event`, `external_resume`).
2. `{"type":"diagnostic","script","index","message"}`
   - One record per VM diagnostic, in order.
3. `{"type":"script_summary","script","category","status","finished","faulted","steps","advances","choices","timer_steps","externals","commands_executed","events","diagnostics","unknown_commands","conditions_handled","conditions_unhandled","event_kinds","route_categories","unknown_classes","missing_targets","first_error","trace_hash"}`
   - `unknown_classes` counts only `command` events whose payload has
     `schema_mapped:false`. `missing_targets` lists unresolved targets as
     `run_script:<path>` or `jump:<label>`. `trace_hash` is the FNV-1a 64
     hash (offset `1469598103934665603`, prime `1099511628211`) over this
     script's newline-terminated `event` + `diagnostic` lines, printed as 16
     hex digits.
4. `{"type":"suite_summary","schema":"dgps4.eventscript_trace/1","ok","scripts","finished","faulted","events","diagnostics","commands_executed","unknown_commands","event_kinds","route_categories","unknown_classes","missing_targets","conditions_handled","conditions_unhandled","bundle_sha256","isolated","vm_seed","max_commands_per_step","max_call_depth","stop_on_missing_script","strict_unknown_commands","step_seconds","max_steps","auto_advance","default_choice","max_choices_per_script","auto_resume_external","records_sha256","suite_trace_hash","error"}`
   - `records_sha256` is SHA-256 over every `event`, `diagnostic` and
     `script_summary` line (each with trailing `\n`) before the
     `suite_summary` line.
   - `suite_trace_hash` is the FNV-1a 64 hash continued across all
     `event` + `diagnostic` lines.
   - `ok` is `scripts > 0 && finished == scripts && faulted == 0`.

### Harness defaults

| Option | Default |
|---|---|
| `isolated` | `true` (fresh runtime state per script) |
| `vm.random_seed` | `12345` |
| `vm.max_commands_per_step` | `100000` |
| `vm.max_call_depth` | `64` |
| `vm.stop_on_missing_script` | `false` (diagnostic + continue) |
| `vm.strict_unknown_commands` | `false` (explicit event + continue) |
| `policy.step_seconds` | `0.1` |
| `policy.max_steps` | `200000` |
| `policy.auto_advance` | `true` |
| `policy.default_choice` | `1` |
| `policy.max_choices_per_script` | `64` |
| `policy.auto_resume_external` | `true` |
| `bool_args` / `int_args` / `string_args` | empty |

Argument context maps are only seeded from explicit harness options/CLI
flags; the harness never invents missing gameplay arguments, so diagnostics
for unset `ArgBool`/`ArgInt` keys remain visible in traces.

## CLI: `dg_eventscript_harness`

Built only on host (`if(NOT DG_TARGET_PS4)`).

```
usage: dg_eventscript_harness [options]
  --bundle PATH            runtime bundle JSON (default <repo>/analysis/gameplay/story_bundle.json)
  --out PATH               JSONL trace output path (default stdout; '-' = stdout)
  --script ID_OR_PATH      run only this script (repeatable; accepts asset path,
                           normalized path, basename or lowercase script id)
  --seed N                 VM random seed (default 12345)
  --step-seconds X         timer step per WaitingTimer tick (default 0.1)
  --default-choice N       choice index picked by the auto driver (default 1)
  --max-steps N            driver step cap per script (default 200000)
  --shared-state           share one RuntimeState/evaluator/router across scripts (r14 mode)
  --strict-unknown         fault on generic/unknown command classes
  --stop-on-missing-script fault when RunScript target is not in the library
  --arg-bool KEY=BOOL      seed a ConditionContext bool arg
  --arg-int KEY=N          seed a ConditionContext int arg
  --arg-str KEY=VALUE      seed a ConditionContext string arg
  --help                   show this help
```

Exit codes: `0` suite `ok`, `1` bundle/load/runtime failure or any faulted
script, `2` usage error (unknown option, missing value, invalid number/bool,
negative seed).

Example (isolated 126-script trace):

```
dg_eventscript_harness --out eventscript_trace.jsonl
eventscript_harness: OK scripts=126 finished=126 faulted=0 events=3217 diagnostics=60 commands=4735 unknown=18 records_sha256=72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37 suite_trace_hash=9638c7a5c062f99a
```

## Verified results

Environment: Windows, CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0, C++20,
`DG_WARNINGS_AS_ERRORS=ON`, `DG_BUILD_TESTS=ON`, build directory
`C:\Users\RDP\AppData\Local\Temp\opencode\p70_build`.

### Suite results

| Mode | ok | scripts | finished | faulted | events | diagnostics | commands | unknown | conditions handled/unhandled | records_sha256 | suite_trace_hash |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| Isolated (default) | true | 126 | 126 | 0 | 3,217 | 60 | 4,735 | 18 | 228 / 0 | `72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37` | `9638c7a5c062f99a` |
| Shared state (`--shared-state`) | true | 126 | 126 | 0 | 3,137 | 60 | 4,624 | 18 | 229 / 0 | `e2051d27ae2d42f4adc6f223aab2185c08dd26c6ccfa8e9f015422c31655276e` | `3b719ad0f943002a` |
| Strict unknown (`--strict-unknown`) | false | 126 | 116 | 10 | 2,518 | 70 | 3,740 | 10 | — | `32a9b1af447979f522aad641845e0d6834a94f5ce01fa1df8ebea685ec8b7a74` | `dc7e03e28703f147` |

- Shared-state counts match r14's full-run integration counts exactly
  (events 3,137, commands 4,624, diagnostics 60, conditions handled 229).
- Isolated trace file: 1,579,529 bytes, SHA-256
  `a28fa687a189e786c6f334ede3ce68870b2f168afed6016e6730b71321e02b19`.
- Shared-state trace file: 1,538,809 bytes, SHA-256
  `32499848ace4a9b0d561db5d9f990cb500f21108d39171f176d4c8387ecc877f`.
- Strict-unknown: all 10 scripts containing any of the 4 `BP_ChobiCommand_*_C`
  classes fault at their first occurrence (`unknown command class: BP_...`);
  the faulting `command` event is still emitted before the fault, so
  `unknown_commands=10`, `diagnostics=70` (60 ordinary + 10 faults).
- Double runs of both modes are byte-identical (`out_a == out_b`,
  `records_sha256` and `suite_trace_hash` equal) in
  `event_harness.real_suite_jsonl_determinism`.

### Isolated trace totals (3217 events / 4735 commands / 18 unknown)

- Unknown classes (4 classes, 17 static exports, 18 runtime occurrences):
  `BP_ChobiCommand_AddCoinBattleWin_C=3`,
  `BP_ChobiCommand_HideCoinUI_C=6`,
  `BP_ChobiCommand_HideSelectGlassGuide_C=5`,
  `BP_ChobiCommand_ShowSelectGlassGuide_C=4`.
- Route categories: actor=12, animation=146, audio=233, board=34, camera=151,
  comic=187, control=658, dialogue=432, effect=12, fade=339, flow=19,
  gameplay=98, glass=19, input=6, level=27, lifecycle=579, movie=34, save=39,
  system=2, ui=96, unknown=18, wait=76 (sum 3,217).
- Runtime-encountered missing targets: none. The one statically missing
  RunScript target in the corpus
  (`CS_Serach_ConfirmFinishSearch` export 44 ->
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`) sits in a
  conditional branch not entered under the default deterministic state; the
  missing-target policies are covered by synthetic tests.

### Tests

- `ctest --test-dir <build> -R event_runtime --output-on-failure`: 7/7 passed
  (`event_runtime.conditions`, `event_runtime.router`, `event_runtime.vm`,
  `event_runtime.harness`, `event_runtime.harness_cli_smoke`,
  `event_runtime.harness_cli_full`, `dg_event_runtime_tests.all`).
- `dg_event_runtime_tests`: 23 tests, 0 failed (17 pre-existing + 6 new).
- `dg_story_tests`: 19 tests, 0 failed.
- `python tools\ci\host_test_inventory.py --build-dir <build> --cxx-standard 20`:
  `host-test-inventory: OK 22 modules, 131 required, 144 registered, C++20`.

New `test_event_host_harness.cpp` cases:

| Test | Covers |
|---|---|
| `event_harness.catalog_and_handler_coverage` | 126 scripts / 6,547 exports / 173 command classes / 41 condition classes; handler table 128 typed + 4 generic; 173-entry `event_command_handlers.json` consistency (origin/status/kind/category/reason). |
| `event_harness.synthetic_all_classes_and_unknown_contract` | Synthetic script containing all 173 command classes: 173 commands executed, 4 generic `command` events with explicit payload, 0 events for 4 silent controls, every other class emits its exact catalog `event_kind`; strict mode faults on the first BP class (unknown=1, faulted=1, typed classes before it ran). |
| `event_harness.unlisted_command_class_is_explicit_unknown` | Class absent from catalog emits `command` + `unknown_reason="command class not in decoded handler catalog"`, `schema_mapped:false`, continues to following `Log` in default mode, faults with `commands_executed=1` in strict mode. |
| `event_harness.missing_targets_and_jump_resolution` | Missing RunScript target (default diagnostic+continue with `resolved:false`, `missing_targets` entry, following Log runs; `stop_on_missing_script` faults with 1 command executed); missing Jump label (`jump:NoSuchLabel` diagnostic+continue); Jump `TargetPath` Index=2 resolves to Label and skips middle command. |
| `event_harness.condition_args_and_wait_driving` | `ArgBool` seeded true/false branches + missing-key diagnostic/else branch; Dialogue auto/blocking, `Wait`, `WaitNext`, `WaitChoice` with `default_choice=2` setting `ResultIndex`, `WaitEvent` external resume; counters advances=2, timer_steps=3, choices=1, externals=1. |
| `event_harness.real_suite_jsonl_determinism` | Real 126-script suite in isolated and shared-state modes: byte-identical repeat runs, pinned counts/hashes, JSONL parse of every line, per-script trace hashes and sums, `records_sha256` recomputation, suite summary fields, bounded single-script reproduction, static missing target scan, shared-state r14 oracle match. |

`tests/test_story.cpp`
`story.typed_command_waits_unknown_generic_and_real_wait_export` was updated
for the p70 unknown-command contract: an unlisted class now emits `category ==
"unknown"`, `schema_mapped == false`, a non-empty `unknown_reason` and
`unknown_command_count() == 1` (previously it only checked kind `command`).

## Command-class coverage (173 classes)

Summary by evidence class:

| Evidence class | Classes | Exports | Host handling |
|---|---:|---:|---|
| r02 specialized typed (hand-written handler in `vm.cpp`) | 37 | 3,002 | Payload built from decoded properties; waits/dialogue implemented; subsystem side effects emitted as events. |
| r27 schema-mapped typed (`command_table.cpp`) | 128 | 724 | Payload `class_name`+`properties`+`category`+normalized mapped fields (`raw`, struct summary, text+key, enum suffix); optional Wait timer. |
| r02 silent control | 4 | 2,311 | No event; `Comment`/`Label` no-op, `Case`/`Weight` handled by dispatch as container/selection nodes. |
| r27 generic unknown (`BP_ChobiCommand_*_C`) | 4 | 17 | Explicit `command` event with `schema_mapped:false` + reason; counted unknown; strict mode faults. |
| **Total** | **173** | **6,054** | |

The table below is generated from `analysis/gameplay/event_command_handlers.json`
and the host dispatch table (`args` show the decoded export count).

| Command class | Origin | Path | Event kind | Category | Exports | Host handler | Evidence status |
|---|---|---|---|---|---:|---|---|
| `BCS_ChobiCommand_AcceptDialogue` | r02 | typed_event | `dialogue` | dialogue | 3 | `dispatch: handle_dialogue` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_AchieveEnding` | r27 | typed_event | `achieve_ending` | save | 11 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_Achievement` | r27 | typed_event | `achievement` | save | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_AddCoin` | r27 | typed_event | `add_coin` | gameplay | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_AddGlass` | r27 | typed_event | `add_glass` | glass | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | r27 | typed_event | `advance_challenge_rounds` | gameplay | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ApplyBattleStartBonus` | r27 | typed_event | `apply_battle_start_bonus` | gameplay | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ApproveLevelAdvance` | r27 | typed_event | `approve_level_advance` | gameplay | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ArrangeGlassesSymmetric` | r27 | typed_event | `arrange_glasses_symmetric` | glass | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_BoardEndFaceToCamera` | r27 | typed_event | `board_end_face_to_camera` | board | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_BoardFaceToCamera` | r27 | typed_event | `board_face_to_camera` | board | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_BreakAllGlasses` | r27 | typed_event | `break_all_glasses` | glass | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_CameraShake` | r27 | typed_event | `camera_shake` | camera | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ChangeComicImage` | r27 | typed_event | `change_comic_image` | comic | 58 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ChoiceDialogue` | r02 | typed_event | `dialogue` | dialogue | 1 | `dispatch: handle_dialogue` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_ClearFamRoomMorningTalk` | r27 | typed_event | `clear_fam_room_morning_talk` | gameplay | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ClearVoiceEffect` | r27 | typed_event | `clear_voice_effect` | audio | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ComicBlackOut` | r27 | typed_event | `comic_black_out` | fade | 31 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_CountUpFamAlcoholMax` | r27 | typed_event | `count_up_fam_alcohol_max` | board | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_DestroyActor` | r27 | typed_event | `destroy_actor` | actor | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_Dialogue` | r02 | typed_event | `dialogue` | dialogue | 978 | `dispatch: handle_dialogue` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_DialogueNoVoice` | r02 | typed_event | `dialogue` | dialogue | 42 | `dispatch: handle_dialogue` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_DisablePlayerControl` | r27 | typed_event | `disable_player_control` | input | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_EnableDrunkEffect` | r27 | typed_event | `enable_drunk_effect` | gameplay | 9 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_EnablePlayerControl` | r27 | typed_event | `enable_player_control` | input | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_EndBoardDrinkPreview` | r27 | typed_event | `end_board_drink_preview` | board | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_EndComic` | r27 | typed_event | `end_comic` | comic | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_EndMainGame` | r27 | typed_event | `end_main_game` | flow | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_FadeIn` | r02 | typed_event | `fade_in` | fade | 247 | `dispatch: handle_fade` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_FadeOut` | r02 | typed_event | `fade_out` | fade | 74 | `dispatch: handle_fade` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_HideBoard` | r27 | typed_event | `hide_board` | board | 7 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideComicBlackOut` | r27 | typed_event | `hide_comic_black_out` | fade | 11 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideDeathCall` | r27 | typed_event | `hide_death_call` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideEnding` | r27 | typed_event | `hide_ending` | ui | 11 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideFrame` | r27 | typed_event | `hide_frame` | ui | 10 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideFullscreenMovie` | r27 | typed_event | `hide_fullscreen_movie` | movie | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideGlowImages` | r27 | typed_event | `hide_glow_images` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideInputGuide` | r27 | typed_event | `hide_input_guide` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideNoise` | r27 | typed_event | `hide_noise` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideOverkillBonus` | r27 | typed_event | `hide_overkill_bonus` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HidePlayerAnim` | r27 | typed_event | `hide_player_anim` | animation | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideScreenImage` | r27 | typed_event | `hide_screen_image` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideSearchFam` | r27 | typed_event | `hide_search_fam` | gameplay | 17 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideSubLevel` | r27 | typed_event | `hide_sub_level` | level | 12 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_HideWhiteOut` | r27 | typed_event | `hide_white_out` | fade | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_LockInput` | r27 | typed_event | `lock_input` | input | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_MarkPaintingSeen` | r27 | typed_event | `mark_painting_seen` | save | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_MarkTipAcquired` | r27 | typed_event | `mark_tip_acquired` | save | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_MoveComicImage` | r27 | typed_event | `move_comic_image` | comic | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PauseMovie` | r27 | typed_event | `pause_movie` | movie | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayBGM` | r02 | typed_event | `play_bgm` | audio | 38 | `dispatch: handle_play_bgm` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlayFamAnim` | r02 | typed_event | `play_fam_anim` | animation | 95 | `dispatch: handle_play_fam_anim` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlayFamAnimKeepCamera` | r02 | typed_event | `play_fam_anim` | animation | 2 | `dispatch: handle_play_fam_anim` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlayFamAnimNoVoice` | r02 | typed_event | `play_fam_anim` | animation | 6 | `dispatch: handle_play_fam_anim` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlayFamTrickCutIn` | r27 | typed_event | `play_fam_trick_cut_in` | animation | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayFullscreenFlipbook` | r27 | typed_event | `play_fullscreen_flipbook` | animation | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayFullscreenMovie` | r27 | typed_event | `play_fullscreen_movie` | movie | 9 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayMovie` | r27 | typed_event | `play_movie` | movie | 13 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayPlayerAnim` | r27 | typed_event | `play_player_anim` | animation | 11 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlaySE` | r02 | typed_event | `play_se` | audio | 116 | `dispatch: handle_play_se` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlaySearchFamAnim` | r02 | typed_event | `play_fam_anim` | animation | 309 | `dispatch: handle_play_fam_anim` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_PlaySequence` | r27 | typed_event | `play_sequence` | animation | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlaySkillMovie` | r27 | typed_event | `play_skill_movie` | movie | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PlayStaffRoll` | r27 | typed_event | `play_staff_roll` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PreloadClass` | r27 | typed_event | `preload_class` | system | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PreloadFamAnim` | r27 | typed_event | `preload_fam_anim` | animation | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PreloadFamTrickCutIn` | r27 | typed_event | `preload_fam_trick_cut_in` | animation | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PreloadMovie` | r27 | typed_event | `preload_movie` | movie | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_PrepareBoardDrinkPreview` | r27 | typed_event | `prepare_board_drink_preview` | board | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RadialBlur` | r27 | typed_event | `radial_blur` | camera | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RecordOneNight` | r27 | typed_event | `record_one_night` | save | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ReleaseWinCamera` | r27 | typed_event | `release_win_camera` | camera | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RemoveAllGlasses` | r27 | typed_event | `remove_all_glasses` | glass | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ResetCameraOffset` | r27 | typed_event | `reset_camera_offset` | camera | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ResetDepthOfField` | r27 | typed_event | `reset_depth_of_field` | camera | 34 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ResetScreenDark` | r27 | typed_event | `reset_screen_dark` | fade | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ResetVignette` | r27 | typed_event | `reset_vignette` | camera | 10 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RestartMainGame` | r27 | typed_event | `restart_main_game` | flow | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ResumeSearchMode` | r27 | typed_event | `resume_search_mode` | flow | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RetryFromLastBattleOnRetry` | r27 | typed_event | `retry_from_last_battle_on_retry` | save | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RetryFromPreviousSearchOnRetry` | r27 | typed_event | `retry_from_previous_search_on_retry` | save | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_RetryFromSearchOnRetry` | r27 | typed_event | `retry_from_search_on_retry` | save | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetActorTexture` | r27 | typed_event | `set_actor_texture` | actor | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetBGMVolume` | r02 | typed_event | `set_bgm_volume` | audio | 59 | `dispatch: handle_set_bgm_volume` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_SetCameraFOV` | r27 | typed_event | `set_camera_fov` | camera | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetCameraOffset` | r27 | typed_event | `set_camera_offset` | camera | 65 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetChallengeBGMLevel` | r27 | typed_event | `set_challenge_bgm_level` | audio | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetComicDialoguePosition` | r27 | typed_event | `set_comic_dialogue_position` | comic | 24 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetDepthOfField` | r27 | typed_event | `set_depth_of_field` | camera | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetDrunkEffectLevel` | r27 | typed_event | `set_drunk_effect_level` | gameplay | 9 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetFamInRoom` | r27 | typed_event | `set_fam_in_room` | gameplay | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetFamRoomDocumentsRead` | r27 | typed_event | `set_fam_room_documents_read` | save | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetGlassLabel` | r27 | typed_event | `set_glass_label` | glass | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetGoddessFragmentDisplayHidden` | r27 | typed_event | `set_goddess_fragment_display_hidden` | gameplay | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetKeyItemDisplayHidden` | r27 | typed_event | `set_key_item_display_hidden` | gameplay | 9 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetPlayerInFamRoom` | r27 | typed_event | `set_player_in_fam_room` | gameplay | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetPlayerLocation` | r27 | typed_event | `set_player_location` | gameplay | 10 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetPlayerRotation` | r27 | typed_event | `set_player_rotation` | gameplay | 10 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetPresentationLevel` | r27 | typed_event | `set_presentation_level` | gameplay | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetScreenDark` | r27 | typed_event | `set_screen_dark` | fade | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetVignette` | r27 | typed_event | `set_vignette` | camera | 9 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SetVoiceEffect` | r27 | typed_event | `set_voice_effect` | audio | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowBlackBelt` | r27 | typed_event | `show_black_belt` | ui | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowBoard` | r27 | typed_event | `show_board` | board | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowBoardDrinkPreview` | r27 | typed_event | `show_board_drink_preview` | board | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview` | r27 | typed_event | `show_board_player_alcohol_max_preview` | board | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowComicChromaKey` | r27 | typed_event | `show_comic_chroma_key` | comic | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowComicFlipbook` | r27 | typed_event | `show_comic_flipbook` | comic | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowComicImageOverlay` | r27 | typed_event | `show_comic_image_overlay` | comic | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowDeathCall` | r27 | typed_event | `show_death_call` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowEnding` | r27 | typed_event | `show_ending` | ui | 11 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowGlowImage` | r27 | typed_event | `show_glow_image` | ui | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowGrowthScreen` | r27 | typed_event | `show_growth_screen` | ui | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` | r27 | typed_event | `show_growth_screen_left_only` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowInputGuide` | r27 | typed_event | `show_input_guide` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowItemGet` | r27 | typed_event | `show_item_get` | ui | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowLevelRoundBanner` | r27 | typed_event | `show_level_round_banner` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowLevelUp` | r27 | typed_event | `show_level_up` | ui | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowMainGameHud` | r27 | typed_event | `show_main_game_hud` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowNoise` | r27 | typed_event | `show_noise` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowOverkillBonus` | r27 | typed_event | `show_overkill_bonus` | ui | 3 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowRabbitMemo` | r27 | typed_event | `show_rabbit_memo` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowScreenImage` | r27 | typed_event | `show_screen_image` | ui | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowSearchFam` | r27 | typed_event | `show_search_fam` | gameplay | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowSoulResult` | r27 | typed_event | `show_soul_result` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowSubLevel` | r27 | typed_event | `show_sub_level` | level | 10 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowTipsList` | r27 | typed_event | `show_tips_list` | ui | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_ShowTutorial` | r27 | typed_event | `show_tutorial` | ui | 6 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SpawnActor` | r27 | typed_event | `spawn_actor` | actor | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_SpawnEffect` | r27 | typed_event | `spawn_effect` | effect | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StartComic` | r27 | typed_event | `start_comic` | comic | 16 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StartComicNoSkip` | r27 | typed_event | `start_comic_no_skip` | comic | 2 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StartMainGame` | r02 | typed_event | `start_main_game` | flow | 18 | `dispatch: handle_start_main_game` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_StartSearchMode` | r02 | typed_event | `start_search_mode` | flow | 6 | `dispatch: handle_start_search_mode` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_StopBGM` | r02 | typed_event | `stop_bgm` | audio | 24 | `dispatch: handle_stop_bgm` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_StopEffect` | r27 | typed_event | `stop_effect` | effect | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StopEffectImmediate` | r27 | typed_event | `stop_effect_immediate` | effect | 4 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StopFullscreenFlipbook` | r27 | typed_event | `stop_fullscreen_flipbook` | animation | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StopMovie` | r27 | typed_event | `stop_movie` | movie | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_StopSE` | r02 | typed_event | `stop_se` | audio | 4 | `dispatch: handle_stop_se` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_TiltBoard` | r27 | typed_event | `tilt_board` | board | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_UseBarDrink` | r27 | typed_event | `use_bar_drink` | glass | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_VanishActor` | r27 | typed_event | `vanish_actor` | actor | 1 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_VoiceSyncDialogue` | r02 | typed_event | `dialogue` | dialogue | 12 | `dispatch: handle_dialogue` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitCameraFade` | r02 | typed_event | `wait_camera_fade` | wait | 3 | `dispatch: handle_external` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitChoice` | r02 | typed_event | `wait_choice` | wait | 22 | `dispatch: handle_wait_choice` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitChoiceWithHelp` | r02 | typed_event | `wait_choice` | wait | 11 | `dispatch: handle_wait_choice` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitConfirm` | r02 | typed_event | `wait_confirm` | wait | 1 | `dispatch: handle_wait_confirm` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitEvent` | r02 | typed_event | `wait_event` | wait | 1 | `dispatch: handle_wait_event` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitFullscreenMovie` | r02 | typed_event | `wait_fullscreen_movie` | wait | 4 | `dispatch: handle_external` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitMovieTime` | r02 | typed_event | `wait_movie_time` | wait | 2 | `dispatch: handle_wait_seconds` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitNext` | r02 | typed_event | `wait_next` | wait | 34 | `dispatch: handle_wait_next` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitPickKeyItems` | r02 | typed_event | `wait_pick_key_items` | wait | 2 | `dispatch: handle_external` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitScriptTime` | r02 | typed_event | `wait_script_time` | wait | 12 | `dispatch: handle_wait_seconds` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WaitSelectGlass` | r02 | typed_event | `wait_select_glass` | wait | 4 | `dispatch: handle_external` | inferred host semantics; exe anchor pending/p09-p38 |
| `BCS_ChobiCommand_WarpPlayer` | r27 | typed_event | `warp_player` | gameplay | 5 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BCS_ChobiCommand_WhiteOut` | r27 | typed_event | `white_out` | fade | 8 | `handle_typed_command` (schema) | corpus confirmed schema; runtime side effects inferred |
| `BP_ChobiCommand_AddCoinBattleWin_C` | r27 | generic_unknown | `command` | unknown | 4 | `handle_generic` (spec) | blocker: explicit unknown (`schema_mapped:false`) |
| `BP_ChobiCommand_HideCoinUI_C` | r27 | generic_unknown | `command` | unknown | 6 | `handle_generic` (spec) | blocker: explicit unknown (`schema_mapped:false`) |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | r27 | generic_unknown | `command` | unknown | 4 | `handle_generic` (spec) | blocker: explicit unknown (`schema_mapped:false`) |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | r27 | generic_unknown | `command` | unknown | 3 | `handle_generic` (spec) | blocker: explicit unknown (`schema_mapped:false`) |
| `CBS_Command_CallFunction` | r02 | typed_event | `call_function` | control | 13 | `dispatch: handle_call_function` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Case` | r02 | silent_control | `—` | control | 262 | `dispatch: handle_case` | corpus confirmed (no event); native inferred |
| `CBS_Command_Comment` | r02 | silent_control | `—` | control | 1547 | `dispatch: silent no-op` | corpus confirmed (no event); native inferred |
| `CBS_Command_If` | r02 | typed_event | `if` | control | 71 | `dispatch: handle_if` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Jump` | r02 | typed_event | `jump` | control | 65 | `dispatch: handle_jump` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Label` | r02 | silent_control | `—` | control | 27 | `dispatch: silent no-op` | corpus confirmed (no event); native inferred |
| `CBS_Command_Log` | r02 | typed_event | `log` | control | 2 | `dispatch: handle_log` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Random` | r02 | typed_event | `random` | control | 82 | `dispatch: handle_random` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_RunScript` | r02 | typed_event | `run_script` | control | 153 | `dispatch: handle_run_script` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Switch` | r02 | typed_event | `switch` | control | 57 | `dispatch: handle_switch` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Wait` | r02 | typed_event | `wait` | control | 429 | `dispatch: handle_wait_seconds` | inferred host semantics; exe anchor pending/p09-p38 |
| `CBS_Command_Weight` | r02 | silent_control | `—` | control | 475 | `dispatch: handle_weight` | corpus confirmed (no event); native inferred |

## Per-handler semantics and evidence status

Evidence labels used below:

- **confirmed (corpus/data)** — verified directly against decoded corpus
  files or host tests.
- **confirmed (exe, peer-verified)** — address/behavior reported by p09/p38
  (agent-4/agent-7) in fleet chat and, where noted, re-checked by agent-53
  with capstone (shipping exe base `0x140000000`).
- **inferred** — host behavior chosen from available evidence but not yet
  proven identical to native semantics.
- **blocker** — no decoded behavior; kept explicit rather than invented.

Native anchors reported by p09/p38 (shared in #p09/#p38 on 2026-12-30):
`CBS_Command_*` Execute and `CBS_Condition_*` Evaluate are slot 84
(`vtable+0x2a0`); the VM loop near `0x14448b950` calls `[rax+0x2a0]` after
setup; `0x1444afbb0` evaluates a `TArray<UCBS_Condition*>` AND-combined.
Reported handler VAs: Wait `0x14448f1f0`, If `0x14448e340`, Jump
`0x14448e4d0`, Switch `0x14448f070`, Random `0x14448e6b0`, Weight/Case
`0x14448e150`, RunScript `0x14448eb60`, CallFunction `0x14448da90`, Dialogue
`0x144486700`; conditions ArgBool `0x14448f2a0`, ArgInt `0x14448f3d0`, ArgTag
`0x14448f510`, Bool `0x14448f650`, Random `0x14448f6a0`, ResultIndex
`0x14448f730`, ResultTag `0x14448f7d0`.

### Core control and state commands (r02)

| Class | Host semantics | Evidence status |
|---|---|---|
| `CBS_Command_Comment`, `CBS_Command_Label` | No event, continue. Labels are Jump targets by `Name`. | Corpus confirmed (65/65 Jump labels resolve); native no-op inferred. |
| `CBS_Command_If` | AND-evaluate `Conditions` refs, emit `if` with `condition_result`/`branch`, push `ThenCommands` or `ElseCommands` frame. | Exe Execute `0x14448e340`; condition-array evaluator `0x1444afbb0` peer-reported; AND/branch host semantics inferred. |
| `CBS_Command_Switch` | Evaluate `Cases[i]` conditions in order, first match pushes its `Commands`; emit `switch` with `case_count`/`selected_case_index`/`selected_export_index`. | Exe Execute `0x14448f070` peer-reported; host selection inferred. |
| `CBS_Command_Case` | Container: if `Conditions` match, push `Commands`; no event. | Exe `0x14448e150` shared with Weight; no-event handling inferred from 2,311 silent controls. |
| `CBS_Command_Weight` | Container/candidate: push `Commands` when invoked directly; as Random candidate, contributes `Weight` (absent -> 0.0 -> uniform fallback). | Exe `0x14448e150`; constructor at `0x14448f210` sets float `+0x80` = `1.0f` (agent-53 capstone, likely default weight; class association pending p09 confirmation); all 475 decoded Weight exports omit `Weight`. |
| `CBS_Command_Random` | Gather `Candidates` (`Weight` refs); if total weight > 0 roll SplitMix64 uniform01 and pick weighted; if all weights 0 use deterministic `next_random() % count` with `uniform_fallback:true`; emit `random` (`candidate_count`, `selected_index`, `selected_export_index`, `weight`, `uniform_fallback`); push selected candidate's `Commands`. 0 candidates -> diagnostic. | Exe Execute `0x14448e6b0` peer-reported; seeded RNG/default-weight selection **inferred** (native RNG algorithm unrecovered, p09/p38). |
| `CBS_Command_RunScript` | Resolve instanced `Script.Path`; success pushes `SubCommands` + target top-level frame (depth limit 64) and emits `script_started`; failure emits `run_script` with `resolved:false` + `script_path`, diagnostic `RunScript target not found: <path>`, pushes `SubCommands`, continues unless `stop_on_missing_script` faults. | Execute `0x14448eb60`; agent-53 capstone trace: resolves via `0x144484390`, on null builds literal `"the script asset could not be resolved"` (`0x14756c310`) and returns false; other failure literals `"the target script is not compiled: %s"` (`0x14756c366`), `"the target script is already running further up the call chain"` (`0x14756c3b0`), `"the target script is the one that started this run"` (`0x14756c430`), `"the nested script depth limit of %d was reached"` (`0x14756c4a0`). Host missing-target continue vs false-return handling **inferred / pending p38** (how the VM loop consumes Execute=false for RunScript). |
| `CBS_Command_Jump` | Resolve last `TargetPath[].Index` into `execution_order`, fall back to `Label` name scan; success truncates nested frames + sets top frame pc, emits `jump` (`label`,`target_index`,`resolved`,`backward`); failure emits `resolved:false` + diagnostic `Jump target not found: <label>` and continues. | Execute `0x14448e4d0` calls `0x14448aa80` on `+0x30` target object (capstone: `add rcx,0x30; call 0x141504aa0; ... call 0x14448aa80`); 65/65 decoded `TargetPath` indices match a `Label` export at that `execution_order` position (confirmed corpus); failure policy **inferred**. |
| `CBS_Command_Log` | Emit `log` with `verbosity` from `Verbosity`. | Payload from decoded properties (inferred native logging destination). |
| `CBS_Command_CallFunction` | Emit `call_function` with `function_name` from `FunctionName`. | Execute `0x14448da90` peer-reported (reflection target invocation not decoded); host emits event only (**partial / blocker** for actual UFUNCTION dispatch). |
| `CBS_Command_Wait` | Emit `wait` with `seconds`; enter `WaitingTimer` for `Seconds`; if `Seconds <= 0` fallback `MaxWaitSeconds` then continue immediately. | Execute `0x14448f1f0` agent-53 capstone: `movss xmm1,[rcx+0x80]; call 0x144486710; mov al,1; ret`; constructor `0x14448f210` initializes `[rbx+0x80]=1.0f` (`Seconds` default candidate). All 429 decoded Wait exports have positive `Seconds`; tick timing semantics inferred/pending p09. |

### Dialogue, wait and presentation commands (r02)

| Class(es) | Host semantics | Evidence status |
|---|---|---|
| `BCS_ChobiCommand_Dialogue`, `DialogueNoVoice`, `AcceptDialogue`, `ChoiceDialogue`, `VoiceSyncDialogue` | Emit `dialogue` with `speaker`, raw `text` + `text_key`, `auto`, `max_wait_seconds`; block `WaitingAdvance` unless `Auto == true`. | Dialogue Execute `0x144486700` peer-reported; `Auto` absent default false **inferred** (732/1,036 exports omit `Auto`). |
| `BCS_ChobiCommand_WaitNext`, `WaitConfirm` | Emit `wait_next` / `wait_confirm` (+`message`); block `WaitingAdvance`. | Payload/category from decoded catalog (inferred UI wait). |
| `BCS_ChobiCommand_WaitChoice`, `WaitChoiceWithHelp` | Emit `wait_choice` (`choices`, `help`, `choice_count`); `WaitingChoice`; set one-based `ResultIndex` on `choose()` emitting `choice_selected`; 0 choices diagnostic+continue. | Catalog + `CBS_Condition_ResultIndex` Value default 1 inferred; native choice UI behavior owned by UI runtime. |
| `BCS_ChobiCommand_WaitEvent` | Emit `wait_event` (`tag` instanced path, `max_wait_seconds`); `WaitingExternal` with expected tag; `deliver_event(tag)` validates tag (mismatch diagnostic) and emits `external_event`. | Catalog (inferred native event dispatch). |
| `BCS_ChobiCommand_WaitScriptTime`, `WaitMovieTime` | Like Wait using `Seconds`/`MaxWaitSeconds`; emits `wait_script_time` / `wait_movie_time`. | Catalog (timer semantics inferred). |
| `BCS_ChobiCommand_WaitPickKeyItems`, `WaitSelectGlass`, `WaitCameraFade`, `WaitFullscreenMovie` | Emit wait event then `WaitingExternal` (no tag); `resume_external()` emits `external_resume`. | Catalog; native external triggers not decoded (handled by host runtime modules). |
| `BCS_ChobiCommand_PlaySE`, `StopSE`, `PlayBGM`, `StopBGM`, `SetBGMVolume` | Emit `play_se`/`stop_se`/`play_bgm`/`stop_bgm`/`set_bgm_volume` with decoded properties (`sound_path` from instanced `Sound`, volume, loop, fades, name, keep flag); `SetBGMVolume` waits if `Wait && Duration > 0`. | Catalog schema; audio backend behavior lives in `RuntimeAudioService`/r14; native handler VAs pending p09. |
| `BCS_ChobiCommand_PlayFamAnim`, `PlaySearchFamAnim`, `PlayFamAnimNoVoice`, `PlayFamAnimKeepCamera` | Emit `play_fam_anim` (`anim`, `wait`, `max_wait_seconds`); waits `MaxWaitSeconds` if `Wait && MaxWaitSeconds > 0`. | Catalog schema; animation runtime owned by g04/other tasks. |
| `BCS_ChobiCommand_FadeIn`, `FadeOut` | Emit `fade_in`/`fade_out` (`duration`, `wait`, `color`); waits `Duration` if `Wait && Duration > 0`. | Catalog schema; presentation backend r14. |
| `BCS_ChobiCommand_StartMainGame`, `StartSearchMode` | Emit `start_main_game` (`event_scene`) / `start_search_mode` (`win`, `event_scene`). | Catalog schema; flow transitions handled by gameplay/runtime modules. |

### r27 schema-mapped typed commands (128 classes)

Each class emits its catalog `event_kind` with base payload plus fields mapped
from `event_command_schema.json` (`raw`, `struct_summary`, `text` + `_key`,
enum suffix after `:`); `Wait` + positive duration triggers a timer.
Evidence status: **confirmed (corpus)** for class name, event_kind, category
and mapped field names/types (generated `command_table.cpp` verified against
`event_command_handlers.json`); **inferred/event-only** for native runtime
side effects (subsystem mutation happens in `EventRouter`/runtime modules;
per-class native Execute VAs are not yet mapped for `BCS_ChobiCommand_*`).
All 128 are exercised by `story.all_decoded_classes_dispatch_coverage`,
`story.typed_commands_replay_decoded_exports_per_class` and
`event_harness.synthetic_all_classes_and_unknown_contract`.

### Silent control classes (r02)

`CBS_Command_Comment` and `CBS_Command_Label` no-op with no event;
`CBS_Command_Case` / `CBS_Command_Weight` are container nodes consumed via
`Switch`/`Random` (or push `Commands` when dispatched directly). Status:
**confirmed (corpus)** 4 classes / 2,311 exports produce no event; native
event-less handling **inferred**.

### Generic unknown classes (r27, 4 classes / 17 exports)

| Class | Static exports | Runtime occurrences (isolated) | Reason in catalog |
|---|---:|---:|---|
| `BP_ChobiCommand_AddCoinBattleWin_C` | 4 | 3 | schema mapped=false and all 4 decoded exports have zero properties; coin-battle-win behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_HideCoinUI_C` | 6 | 6 | schema mapped=false and all 6 decoded exports have zero properties; hidden coin UI behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | 4 | 5 | schema mapped=false and all 4 decoded exports have zero properties; hidden glass guide behavior cannot be grounded from payload evidence |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | 3 | 4 | schema mapped=false and all 3 decoded exports have zero properties; shown glass guide behavior cannot be grounded from payload evidence |

Status: **blocker** for native gameplay effect. Host contract: explicit
`command` event (`category:"unknown"`, `schema_mapped:false`,
`unknown_reason`), counted in `unknown_commands`/`unknown_classes`, route
category `unknown`, unrouted by `EventRouter`; `--strict-unknown` makes them
fault. No behavior is invented.

### Condition classes (41)

- Core `CBS_Condition_ArgBool` / `ArgInt` / `ResultIndex` (130 exports, 3
  classes): evaluated in `ScriptVm::evaluate_condition` as documented above.
  Exe Evaluate VAs: ArgBool `0x14448f2a0`, ArgInt `0x14448f3d0`, ResultIndex
  `0x14448f730` (peer-reported; exact key lookup/op/default semantics pending
  p09 decompilation). Missing `ArgBool`/`ArgInt` keys are diagnostic + false;
  `ArgInt` default `Value=0` and `ResultIndex` default `Value=1` are inferred.
- Chobi `BCS_ChobiCondition_*` (237 exports, 38 classes): delegated to
  `ConditionEvaluator` -> `RuntimeStateConditionProvider` in
  `src/event_runtime/src/condition_providers.cpp`. Status: **inferred**
  predicate map over recovered `SearchState`/`ProfileSave`/`ChallengeSave`
  fields (r14); 237/237 exports produce a boolean with 0 unhandled in the
  standalone condition test; 229 evaluations handled in shared-state run.
  `bNegate` applied by VM after evaluation. ArgTag/Bool/Random/ResultTag
  Evaluate VAs `0x14448f510`/`0x14448f650`/`0x14448f6a0`/`0x14448f7d0`
  peer-reported (unused by the 126-script corpus).

## Gaps and next probes

The host VM executes the whole decoded corpus deterministically and marks
unknowns explicitly, but the following native semantics are **not yet proven**
and must be replaced when p09/p38/p54 publish evidence:

1. **RunScript failure behavior** (p38): exe Execute `0x14448eb60` returns
   `false` on unresolved/not-compiled/already-running/self/depth-limit targets
   and formats literals at `0x14756c310`–`0x14756c4a0`; decode the
   `CBS_ScriptInstance` loop near `0x14448b950` to determine whether `false`
   aborts the frame, faults the script, logs a diagnostic, or continues like
   the host default. The host already supports both `stop_on_missing_script`
   modes and exposes the diagnostic/`resolved` flag.
2. **Jump failure and `TargetPath` semantics** (p09): host resolves the last
   `TargetPath` index then Label; confirm `0x14448aa80` behavior for
   out-of-range/empty `TargetPath` and missing labels (currently diagnostic +
   continue, inferred).
3. **Random/Weight RNG and default weight** (p09/p38): native default weight
   appears to be `1.0f` (`0x14448f210` +0x80); native random draw (likely
   `FRandomStream`/`UKismetMathLibrary`) and selection order are unrecovered.
   All 475 serialized Weight nodes omit `Weight`; host uniform fallback keeps
   the r02/r14 trace oracle pinned (`seed=12345`, SplitMix64) and labels
   `uniform_fallback:true`.
4. **Wait timing/defaults** (p09): Wait Execute `0x14448f1f0` reads float
   `+0x80` and calls `0x144486710`; default `1.0f` in constructor; confirm
   behavior for `Seconds<=0`, `MaxWaitSeconds` interaction, and tick units.
   All 429 corpus Waits have positive `Seconds`.
5. **Dialogue/wait defaults** (p09): confirm native default of `Auto`
   (absent = false in host) and exact wait semantics for Dialogue/WaitNext/
   WaitConfirm/WaitChoice/WaitEvent.
6. **Core condition behavior** (p09): ArgBool/ArgInt/ResultIndex Evaluate VAs
   (`0x14448f2a0`/`0x14448f3d0`/`0x14448f730`) to confirm key lookup, missing
   key result, compare operators, default `Value` (host: 0 for ArgInt, 1 for
   ResultIndex) and `bNegate`.
7. **CallFunction dispatch** (`0x14448da90`): host emits event only; actual
   UFUNCTION resolution/invocation via reflection is unrecovered.
8. **Chobi command handlers (`BCS_ChobiCommand_*`, 29 r02 classes + 128 r27
   classes)**: per-class native Execute VAs and engine side effects are not
   yet mapped; host emits catalog-typed events and r14 services/recording
   mocks consume them.
9. **4 `BP_ChobiCommand_*_C` classes**: zero serialized properties, no schema
   mapping; p09/p54 are checking BPGC generated classes/exe. Until evidenced
   they remain explicit unknown commands (strict mode faults).
10. **Driver policy**: auto-advance, default choice 1, 0.1 s timer steps and
    auto-resume-external are deterministic host harness policy, not recovered
    player/timer behavior.

## Reproduce and verify

From `C:\dgps4-a53\repo`:

```powershell
# Configure/build host tests + harness (MinGW/Ninja example)
cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\p70_build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DDG_WARNINGS_AS_ERRORS=ON -DDG_BUILD_TESTS=ON
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p70_build `
  --target dg_event_runtime_tests dg_story_tests dg_eventscript_harness -j 8

# Tests
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\p70_build -R event_runtime --output-on-failure
C:\Users\RDP\AppData\Local\Temp\opencode\p70_build\bin\dg_event_runtime_tests.exe
C:\Users\RDP\AppData\Local\Temp\opencode\p70_build\bin\dg_story_tests.exe
python tools\ci\host_test_inventory.py --build-dir C:\Users\RDP\AppData\Local\Temp\opencode\p70_build --cxx-standard 20

# Harness traces
$b = 'C:\Users\RDP\AppData\Local\Temp\opencode\p70_build\bin\dg_eventscript_harness.exe'
& $b --out C:\Users\RDP\AppData\Local\Temp\opencode\p70_trace_iso.jsonl
& $b --shared-state --out C:\Users\RDP\AppData\Local\Temp\opencode\p70_trace_shared.jsonl
& $b --script CS_Battle_Win
& $b --strict-unknown --out C:\Users\RDP\AppData\Local\Temp\opencode\p70_strict.jsonl   # exits 1
```

Expected stderr summary lines:

```
eventscript_harness: OK scripts=126 finished=126 faulted=0 events=3217 diagnostics=60 commands=4735 unknown=18 records_sha256=72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37 suite_trace_hash=9638c7a5c062f99a
eventscript_harness: OK scripts=126 finished=126 faulted=0 events=3137 diagnostics=60 commands=4624 unknown=18 records_sha256=e2051d27ae2d42f4adc6f223aab2185c08dd26c6ccfa8e9f015422c31655276e suite_trace_hash=3b719ad0f943002a
eventscript_harness: FAIL scripts=126 finished=116 faulted=10 events=2518 diagnostics=70 commands=3740 unknown=10 records_sha256=32a9b1af447979f522aad641845e0d6834a94f5ce01fa1df8ebea685ec8b7a74 suite_trace_hash=dc7e03e28703f147
```
