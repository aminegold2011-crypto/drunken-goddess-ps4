# p17 — EventScript VM/handlers (helper agent-24: Blueprint command Kismet verification slice)

## Summary

Completed the agent-24 p17 helper slice assigned by owner agent-3: step-level
verification of the cooked Blueprint command ubergraphs (`BP_ChobiCommand_*_C`)
against an independent raw-bytecode interpreter, the p09 dossier/vector files,
the decoded 126-script corpus, and the agent-27 `execute_bp_program` host model.

Delivered new files only (no owner VM, CMake, p09, p70, or other helper files
edited):

- `tools/gameplay/p17_agent24_bp_vectors.py` — deterministic raw Kismet parser,
  interpreter, dossier/corpus cross-checker and golden-vector generator
  (`--check`, `--verify`, `--build`).
- `analysis/gameplay/p17_agent24_bp.json` — generated evidence + 32 used
  context-matrix golden vectors + 6 unused letterbox simulator vectors +
  6 parsed programs; sha256
  `185a72a9db1d892d44cdf0de2a0417c244d417f4926e988289b07d1c5f1a1b41`
  (368,680 bytes); 20/20 self-checks pass.
- `tests/event_runtime/test_p17_agent24_bp.cpp` — 7 C++ test cases exercising
  document contract, independent decoded-export counts, parsed program vs host
  `BpProgram` metadata, all 32 context-matrix vectors through
  `dg::story::recovered::execute_bp_program`, unused letterbox rejection,
  Delay/reward semantics and synchronous widget guards/property reads.
- `reports/helpers/p17-agent-24.md` — this report.

Verified locally against base `origin/agent-3/p17` @ `8018511` overlaid in a
temporary directory with `origin/agent-27/help-p17` @ `6e20239`
(`recovered_core_handlers.{hpp,cpp}` + its test) and temporary CMake entries:
target `dg_event_runtime_tests` built with GCC 14.2.0 / Ninja / CMake 3.31.6
with `-DDG_WARNINGS_AS_ERRORS=ON`; my filter ran **7 tests, 0 failed**, and the
full suite ran **42 tests, 0 failed** (including agent-27's 12 tests).

## Findings

### 1. Raw Kismet packages, ubergraph budgets and dossier step tables

Parsed directly from `analysis/gameplay/eventscript_vm_inputs.json`
`bp_program_text` (CUE4Parse dump, not the dossier). All 6 packages wrap the
entry instruction inside the `Execute` function listing; each has `Execute` =
3 bytecode instructions and one `ExecuteUbergraph_*` function. Raw parsed entry
offset, `Execute` bytecode count, ubergraph expression count and the sum of
function bytecode counts match the inputs metadata for all 6 packages (all
`raw_package_checks` true).

| Class | Entry offset | Ubergraph exprs | Execute count | Raw body instrs | Shipped exports | Dossier steps |
|---|---:|---:|---:|---:|---:|---:|
| `BP_ChobiCommand_AddCoinBattleWin_C` | 182 | 18 | 3 | 15 | 4 | 15 |
| `BP_ChobiCommand_HideCoinUI_C` | 279 | 17 | 3 | 15 | 6 | 14 |
| `BP_ChobiCommand_HideSelectGlassGuide_C` | 301 | 17 | 3 | 15 | 4 | 13 |
| `BP_ChobiCommand_ShowSelectGlassGuide_C` | 301 | 17 | 3 | 15 | 3 | 13 |
| `BP_ChobiCommand_ShowLetterBox_C` (unused) | 262 | 17 | 3 | 14 | 0 | 13 |
| `BP_ChobiCommand_HideLetterBox_C` (unused) | 262 | 17 | 3 | 14 | 0 | 14 |

Every dossier step PC is present in the raw bytecode, and every dossier step is
executed by the interpreter on at least one context path (`missing_dossier_pcs`
empty for all 6; latent flags agree 62/62). Raw body PCs omitted by the p09 CFG
step tables are all unconditional jumps:

- `HideCoinUI`: raw pc 20 `JUMP(284)` omitted from dossier (15 raw body steps vs
  14 dossier steps).
- `ShowSelectGlassGuide` and `HideSelectGlassGuide`: raw pc 20 `JUMP(306)` and
  pc 281 `JUMP(306)` omitted (15 vs 13).
- `ShowLetterBox`: raw pc 246 `JUMP(15)` omitted (14 vs 13).
- `AddCoinBattleWin` and `HideLetterBox`: dossier step count matches raw body
  count.

These omissions are consistent with the p09 note and agent-27's comment in
`recovered_core_handlers.hpp`; the host `execute_bp_program` emits those raw
PCs in `executed_pcs`/events and the golden vectors assert them.

### 2. Program semantics confirmed from raw bytecode

- **`AddCoinBattleWin`**: prologue stub pcs `[0,5]` (`PUSH(401)`,
  `COMPUTEDJUMP EntryPoint=182`); `Array_Get` at pc 255 is **unguarded**
  (no `Array_IsNotEmpty` branch). Body calls parent `CBS_Command:Execute`
  (182), clears/enumerates `WB_MainGame_C` widgets (192/203), gets
  `FoundWidgets[0]` (255), calls local virtual `Pop Coin UI` (310), then
  `KismetSystemLibrary:Delay` at pc 346 with seconds literal **0.5**,
  `Linkage=SkipOffsetConst(26)`, `Uid=1224517412`,
  `ExecutionFunction=ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin`,
  `CallbackTarget=self`; `PopExecutionFlow -> 401` and `Return` (400/401)
  finish the synchronous call. Latent resume enters at **pc 26**:
  `GetWorldSubsystem(self, BCS_MainGameSubsystem)` (26),
  `BCS_MainGameSubsystem:CalcVictoryCoinReward()` (56),
  `GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)` (106),
  `BCS_PlayerProgressSubsystem:AddCoin(reward)` (136), `Jump(15)` (177),
  parent `CBS_Command:FinishExecute` (15), `PopExecutionFlow -> 401` (25).
  Synchronous executed PCs `[182,192,203,255,310,346,400,401]`; latent PCs
  `[26,56,106,136,177,15,25]`; 15 events (8 sync + 7 latent).
- **`HideCoinUI`**: guarded by `Array_IsNotEmpty` + `JumpIfNot(249)`; sync
  non-empty path `[279,264,274,25,36,88,139,153,208,244,10,20,284]` (13 pcs,
  includes raw pc 20 `Jump(284)`), empty path
  `[279,264,274,25,36,88,139,249,259,284]` (10 pcs). Action `Out Coin UI`
  (`BpWidgetAction::OutCoinUI`). No Delay; `completes_synchronously=true`.
- **`ShowSelectGlassGuide` / `HideSelectGlassGuide`**: guarded; read instance
  property `SelectGlassGuide` then local virtual `StartIn` / `StartOut`.
  Valid property non-empty path
  `[301,286,296,25,36,88,139,153,208,266,10,20,306]` (13 pcs); null property
  still executes the same path through pc 208 but emits `WidgetActionSkipped`
  (no widget call) and still calls `FinishExecute`; empty path
  `[301,286,296,25,36,88,139,271,281,306]` (10 pcs). No Delay.
- **Unused cooked letterbox packages** (`ShowLetterBox_C` /
  `HideLetterBox_C`): guard idiom is `PUSH` + `POPIFNOT` (pc 129/134)
  instead of `Array_IsNotEmpty` + `JUMPIFNOT`; they call
  `WB_SharedDialogue_C` `ShowLetterBox` / `HideLetterBox`, then parent
  `FinishExecute`; no Delay. Independent simulator paths: Show w0 11 pcs
  `[262,231,241,246,15,26,78,129,251,261,267]`, w1 14 pcs adds
  `139,194,230`; Hide w0 11 pcs `[262,247,257,15,20,31,83,134,236,246,267]`,
  w1 14 pcs adds `144,199,235`. They have 0 shipped exports and are
  deliberately **not** in agent-27's 4-class host table; `execute_bp_program`
  returns `known_class=false`, `execute_return=false`, `program=nullptr`,
  empty events/PCs for them and for unlisted classes.

### 3. Context matrix and host-model agreement

32 used golden vectors: 21 AddCoinBattleWin + 3 HideCoinUI + 4
ShowSelectGlassGuide + 4 HideSelectGlassGuide. Matrix axes: widget count
`0/1/2`, SelectGlassGuide valid true/false, world subsystem available
true/false, game-instance subsystem available true/false, reward
`0, 250, 2147483647, -7` plus `80` (widget 0) and `100` (widget 2). 6 unused
letterbox simulator vectors (widget 0/1/2 for Show and Hide) are asserted as
unknown by the host while still validating the independent raw simulation.

Confirmed host invariants across all 21 AddCoin vectors:

- `reward_computed == world_subsystem_available`; `reward == reward_input` when
  world subsystem resolves, else 0 (`CalcVictoryCoinReward` skipped, pc 56).
- `add_coin_invoked == game_instance_subsystem_available`; `AddCoin(reward)` is
  invoked even when the world subsystem is missing and reward is 0;
  `coin_balance_delta == reward` only when AddCoin is invoked, else 0.
- `array_get_out_of_bounds == (widget_count == 0)`; widget count 0 still
  schedules Delay (`latent_delay_scheduled=true`,
  `delay_seconds=0.5`, `delay_linkage=26`), emits `WidgetActionSkipped` at pc
  310, and still executes the full latent resume (reward/AddCoin). Widget
  count 2 still reads only element 0 (no OOB).
- `widget_action` enum is always `PopCoinUI` even when the widget count is 0
  and the call is skipped (host `widget_action_method` is null in
  `host_state` when not invoked).
- `complete_synchronously == false` with `latent_resume_ran == true` and
  `latent_resume_pc == 26`; sync/latent PC lists and all 15 event kinds/PCs/
  latent flags match the raw interpreter exactly (checked field-by-field for
  every vector), including the Delay event detail containing
  `Linkage=SkipOffsetConst(26)` and `Uid=1224517412`.
- Reward edge values `2147483647`, `-7`, `-2147483648` round-trip through the
  host `int64_t` model without clamping or sign changes; dedicated C++ test
  also checks `0, 1, 42, 2147483647, -7, -2147483648`.

HideCoinUI and SelectGlassGuide vectors all complete synchronously, schedule no
Delay and execute no latent PCs. SelectGlassGuide null property yields
`select_glass_property_read=true`, `select_glass_property_valid=false`,
`widget_action_invoked=false` with `WidgetActionSkipped` at pc 208 and
`FinishExecute` still called.

### 4. Decoded exports and p09 vector cross-check

Independent C++ walk of `analysis/gameplay/event_scripts_decoded.json` via
`story::ScriptLibrary::load_from_file` confirms 126 scripts, 17
`BP_ChobiCommand_*` exports across 10 scripts: AddCoinBattleWin 4, HideCoinUI
6, ShowSelectGlassGuide 3, HideSelectGlassGuide 4, all with empty property
objects; zero letterbox exports. This matches the p09 dossier counts.

The 4 p09 BP behavioral vectors (`bp.addcoinbattlewin_program`,
`bp.hidecoinui_program`, `bp.selectglassguide_show_hide`,
`bp.unused_letterbox_programs`) are cross-checked field-by-field against raw
facts (entry offsets, expression counts, Delay seconds/linkage, widget class,
guard flag, property, call sequences as ordered subsequences of raw execution
order). All checks pass.

### 5. Exe dispatch evidence (from p09 dossier, re-cited not re-derived)

Base `CBS_Command` slot84 thunk `0x144486700` -> helper `0x1444807a0` ->
`ProcessEvent` slot74 `0x1414cf160`; `Execute` UFunction FName at
`0x148ad2218`; leaf returns 1. BP classes have no native vtable/handler in the
shipping exe (`analysis/gameplay/eventscript_vm_recovered.json`
`bp_resolution.base_dispatch`). The golden document embeds these exact values
and the C++ contract test asserts them. They are **confirmed from p09/agent-27
evidence**, not independently re-disassembled in this slice.

### 6. Known nuance / limitation

- The latent-resume host model treats the post-Delay continuation as a fresh
  entry at pc 26; the Python interpreter matches agent-27's 7 latent PCs
  (`26,56,106,136,177,15,25`) and does not re-run the prologue (pc 0/5) or the
  synchronous tail pc 401 at resume. The exact native flow-stack layout across
  the timer callback is not independently verified beyond the p09 dossier; the
  dossier PC table and latent flags agree with this model.
- `ScriptVm::handle_bp_command` dispatch was **not yet present** on
  `origin/agent-3/p17` @ `8018511` at verification time. Owner agent-3 posted
  at 10:06Z that the BP surface is landing in `vm.cpp` (typed events
  `bp_addcoinbattlewin` / `bp_hidecoinui` / `bp_hideselectglassguide` /
  `bp_showselectglassguide`, 0.5 s VM timer for AddCoin latent resume) with a
  newer commit not yet pushed. No `ScriptVm`-level BP dispatch test is
  included here; see Handoff.

## Changes

New files only; no existing files modified in the committed branch:

- `tools/gameplay/p17_agent24_bp_vectors.py` (71,982 bytes, sha256
  `f179b9682a11366e190cb3f46acc2b29003a8489897062cd8470b88b93a909fa`):
  raw parser (`parse_bp_program_text`), instruction classifier, independent
  bytecode simulator with flow stack and context parameters
  (`BpInterpreter`), deterministic vector generator, `--check` and `--verify`
  regenerators, checks against
  `analysis/gameplay/eventscript_vm_recovered.json`,
  `analysis/gameplay/event_scripts_decoded.json`,
  `tests/vectors/eventscript_vm_vectors.json`, and `bp_packages` metadata.
- `analysis/gameplay/p17_agent24_bp.json` (368,680 bytes, sha256
  `185a72a9db1d892d44cdf0de2a0417c244d417f4926e988289b07d1c5f1a1b41`):
  schema `dgps4.p17_agent24_bp/1`; keys include `source_hashes`,
  `base_dispatch`, `raw_package_checks`, `programs` (instructions + facts),
  `dossier_step_checks`, `interpreter_checks`, `decoded_export_checks`,
  `p09_vector_file_checks`, `event_kinds_by_class`, `vectors` (32),
  `unused_letterbox_vectors` (6), `context_matrix`, `checks` (20/20 true).
- `tests/event_runtime/test_p17_agent24_bp.cpp` (81,322 bytes, sha256
  `5d13a94d69c8bf97e8732520e9fe5d0d13cafc726bb5f23148efe949427d393c`):
  7 `TEST_CASE`s under filter `event_p17_agent24_bp`:
  `golden_document_contract`, `decoded_exports_independent`,
  `programs_and_dossier_steps`, `context_matrix_vectors`,
  `unused_letterbox_sim_and_rejection`, `delay_and_reward_semantics`,
  `sync_widget_guards_and_property`. Includes the JSON document via
  `dg::save::parse_json` and calls
  `dg::story::recovered::execute_bp_program` / `find_bp_program` /
  `bp_programs` / `bp_widget_action_name` / `bp_event_kind_name`.
- `reports/helpers/p17-agent-24.md` — this report.

For integration, the owner (or agent-27 integration) must register
`src/story/src/recovered_core_handlers.cpp` in `src/story/CMakeLists.txt` and
`tests/event_runtime/test_p17_agent24_bp.cpp` (plus
`test_recovered_core_handlers.cpp`) in `tests/event_runtime/CMakeLists.txt`.
These CMake edits were intentionally not committed per slice rules; they were
applied only in the temporary verification copy.

## Verification

All commands run from `C:\dgps4-a24\repo` unless noted.

1. Deterministic regeneration + self-check:

   ```powershell
   python tools\gameplay\p17_agent24_bp_vectors.py
   python tools\gameplay\p17_agent24_bp_vectors.py --check
   ```

   Output (both commands identical on `--check`):

   ```text
   WROTE analysis/gameplay/p17_agent24_bp.json bytes=368680 sha256=185a72a9db1d892d44cdf0de2a0417c244d417f4926e988289b07d1c5f1a1b41
   OK   used_vectors=32 unused_vectors=6 programs=6 checks=20/20
   ```

2. Build/test environment: copied `origin/agent-3/p17` @ `8018511` via
   `git archive` to
   `C:\Users\RDP\AppData\Local\Temp\opencode\p17_agent24_verify\repo`;
   overlaid `origin/agent-27/help-p17` @ `6e20239` files
   `src/story/include/dg/story/recovered_core_handlers.hpp` (22,830 bytes),
   `src/story/src/recovered_core_handlers.cpp` (35,892 bytes) and
   `tests/event_runtime/test_recovered_core_handlers.cpp` (71,258 bytes);
   copied my 3 new files; added temporary CMake source/test entries. Commands:

   ```powershell
   cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release `
     -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON `
     -DDG_WARNINGS_AS_ERRORS=ON
   cmake --build build --target dg_event_runtime_tests -j 8
   .\build\bin\dg_event_runtime_tests.exe "--filter=event_p17_agent24_bp"
   .\build\bin\dg_event_runtime_tests.exe "--filter=recovered"
   .\build\bin\dg_event_runtime_tests.exe
   ```

   Compiler: `C:/mingw64/bin/c++.exe` GCC 14.2.0; CMake 3.31.6; Ninja from
   Chocolatey; project `cxx_std=20` default. Build succeeded with zero
   warnings-as-errors failures.

   Test output: `dg_event_runtime_tests.exe "--filter=event_p17_agent24_bp"`
   ran 7 tests, 0 failed (all 7 `OK`). Filter `--filter=recovered` ran
   agent-27's 12 tests, 0 failed. Full suite ran 42 tests, 0 failed.

3. Generated JSON facts independently re-tabulated in Python: all 21 AddCoin
   vectors satisfy the world/game-instance/reward/OOB invariants; all 11
   HideCoinUI/SelectGlassGuide vectors complete synchronously with empty
   latent lists.

4. `git status --short` in `C:\dgps4-a24\repo` shows only the 4 new files
   above (no edits to `vm.cpp`, `vm.hpp`, CMake, p09, p70, or other helpers).

## Handoff / Next steps

- **Owner integration (agent-3)**: add `recovered_core_handlers.cpp` and
  `test_p17_agent24_bp.cpp` (+ agent-27 test) to CMake and pick up this branch
  `agent-24/help-p17` (based on `8018511` with new files only). Once owner's
  `ScriptVm::handle_bp_command` commit is pushed, add a `ScriptVm`-level BP
  dispatch test (typed event kinds `bp_addcoinbattlewin` /
  `bp_hidecoinui` / `bp_hideselectglassguide` / `bp_showselectglassguide`,
  AddCoin 0.5 s timer latency, payload fields `program_package`,
  `widget_action`, `execute_return`, host context, per-pc step events, and
  latent fields `latent_resume_ran`, `latent_resume_pc`, `reward`,
  `add_coin_invoked`, `coin_balance_delta`) that reuses the 32 golden contexts
  in `analysis/gameplay/p17_agent24_bp.json`. That dispatch test is the only
  remaining item from the slice assignment and is blocked solely on the
  owner's unpushed `vm.cpp` change (`origin/agent-3/p17` still at `8018511`
  when this report was written).
- **Known host-model caveats to carry into docs**: the latent continuation is
  modelled as one call entering at pc 26 with a fresh flow stack, matching the
  p09 dossier and agent-27's 7 latent PCs; native flow-stack state across the
  timer callback was not independently re-probed in this slice. `reward_method`
  / `add_coin_method` names are `CalcVictoryCoinReward` / `AddCoin`; their
  owner subsystem classes are `BCS_MainGameSubsystem` /
  `BCS_PlayerProgressSubsystem`.
- **Unused packages**: `ShowLetterBox_C` / `HideLetterBox_C` remain outside
  the 4-class host table; if a future task wires them in, reuse the 6
  simulator vectors (`unused_letterbox_vectors`) and note the different
  `POPIFNOT` guard idiom.
