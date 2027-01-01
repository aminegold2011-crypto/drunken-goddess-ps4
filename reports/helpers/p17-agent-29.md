# p17 — agent-29 helper: standalone recovered EventScript VM oracle + public-API vector regression

## Summary

Helper slice on `agent-29/help-p17`, based on `origin/agent-3/p17`
(`8018511d389ff95fcaefed50dc4045ba2a2ce1b5`). All changes are **new files only**;
no owner files (`vm.cpp`, `vm.hpp`, `command_table.cpp`, `command_handlers.hpp`,
owner tests), no CMake edits, and no other helper's files were modified.

Two independent deliverables are included:

1. **Standalone C++ recovered VM oracle** (`dg::story::recovered_vm`) generated
   from the checked-in p09 contract (`analysis/gameplay/eventscript_vm_recovered.json`).
   It implements the recovered core state machine, all 173 command contracts, all
   53 condition contracts, condition policy / native-yield-policy hooks, timer and
   callback resume, BP command dispatch, Jump/Switch/Case/Random/RunScript
   semantics, and runs all 126 decoded scripts deterministically (dry-run parity)
   with the Python p09 reference (`tools/gameplay/eventscript_vm_reference.py`).
   It is a reference model/oracle and is **not wired into the owner `ScriptVm`**.
2. **Public `ScriptVm` / `run_trace_scripts` vector regression file**
   (`tests/event_runtime/test_p17_agent29_vectors.cpp`, 12 tests) driving the
   existing public API against the recovered p09 expectations. On base
   `8018511` exactly **1 passes / 11 fail as expected**, with each failure
   identifying an integration gap the owner is landing (BP dispatch, Wait,
   four RunScript diagnostics, Jump TargetPath, Random weights, Case, and the
   126-script strict corpus). It is intentionally not CMake-registered until
   owner integration makes it green.

## Findings

### Generated contract table

Deterministic regeneration from `analysis/gameplay/eventscript_vm_recovered.json`
(SHA-256 `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642`):

- 173 commands: 157 `BCS_ChobiCommand_*`, 12 `CBS_Command_*`, 4
  `BP_ChobiCommand_*_C`; 35 curated, 169 schema-mapped; 173 command dispatch
  classes.
- 53 conditions; 18 constructor-default classes / 37 constructor fields.
- 962 schema properties, 377 own properties.
- Return classes: returns_false 91, true_and_false 54, void_or_unspecified 13,
  false_or_dynamic 6, blueprint_ubergraph_event 4, true 3, dynamic_bool 2.
- Condition schema properties 109; decoded condition exports 367 / 41 used classes.
- Decoded corpus: 126 assets, 6547 exports, 6054 command exports (173 classes),
  153 RunScript exports (152 resolved, 1 dangling), 17 BP exports.
- Table output `src/story/src/recovered_vm_table.inc`: 40,312 bytes, 283 lines,
  SHA-256 `0a0a11624633a131820796c40611015805db1f1a9bbcffdad56f4a7b2ba2bff0`.

### Recovered semantics covered by the oracle and vector tests

- **Core state machine:** Idle/Active/Waiting/Aborting/Stopped, tick budget,
  one-shot `stop_run`, `loop()` mapping, PendingCallback queue, external resume,
  diagnostics and fail-loudly behavior on unknown command/condition classes.
- **Wait:** `Seconds` is authoritative with constructor default `0.0`; negative
  values are forwarded raw by the oracle, and native handler integration is
  expected to clamp `<= 0` to zero duration. `MaxWaitSeconds` is **not** used as
  a fallback (base `vm.cpp:1075-1082` still falls back to it).
- **RunScript:** exact recovered diagnostic literals from
  `origin/agent-27/help-p17` / p09 disassembly:
  - missing asset `"the script asset could not be resolved"` (`0x14756c310`);
    no sibling-name aliasing (`Event/EVENT_060/CS_EVENT_060_01` must not resolve
    the dangling `Search/CS_Serach_ConfirmFinishSearch#44 -> .../CS_EVENT_060_00`);
  - self recursion `"the target script is the one that started this run"`
    (`0x14756c430`);
  - indirect recursion `"the target script is already running further up the call chain"`
    (`0x14756c3b0`);
  - nested depth limit diagnostic containing `"the nested script depth limit"`
    (`0x14756c4a0`; full native format includes the limit value).
  Rejections are diagnostics, not VM faults, and the calling frame continues.
- **Jump:** uses `TargetPath[0].Index`; base `vm.cpp:912` uses `.back()`.
- **Random:** omitted candidate `Weight` uses constructor default `1.0` (`0x14448f210`
  / `0x14448e150`); total weight `<= 0` selects no candidate and pushes no frame;
  candidate frame is keyed by candidate ordinal. Base falls back to uniform
  selection with `weight=0.0` / `uniform_fallback=true`.
- **Case / Weight:** shared Execute at `0x14448e150`; `Case` pushes `Commands`
  unconditionally, with `Conditions` evaluated by the enclosing `Switch`. Base
  `handle_case` (`vm.cpp:709-720`) evaluates Case conditions first and skips the
  body when they are false.
- **BP slice:** all four `BP_ChobiCommand_*_C` classes are recognized command
  contracts and dispatch without incrementing unknown counts or faulting in
  strict mode.
- **Conditions:** 53-class dispatch table, CBS/BCS condition policy, `cond_array`,
  Switch case matching, `condition_resolver` / `bcs_condition_resolver` hooks
  (including the reference quirks around `bNegate` XOR and skipping the resolver
  for `BCS_ChobiCondition_DemoBuild`).

### Corpus dry-run parity (oracle vs Python reference)

Default configuration, deterministic FNV-1a 64 hashes (`offset 0xcbf29ce484222325`,
`prime 0x100000001b3`):

| mode | scripts | finished/stopped | ticks | cmds | conds | BP | diagnostics | events (cmd/run/call) | cmd_hist | cond_hist | trace |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|
| `all_false` | 126 | 126 stopped | 4864 | 4582 (163 unique) | 282 (34 unique) | 18 | 0 | 4582 / 143 / 13 | `b4dcf3bccabd897e` | `d3d69d371104a5b8` | `a38b43eec2997496` |
| `all_true` | 126 | 126 stopped | 5074 | 4911 (165 unique) | 163 (36 unique) | 21 | 0 | 4911 / 155 / 13 | `3a99460d55f83afa` | `00e1ddfc7e07b2a1` | `02eed59c118e13a7` |

These hashes and the full per-command/per-condition histograms are asserted by
the two `corpus_*_parity` C++ tests. Input corpus
`analysis/gameplay/event_scripts_decoded.json` SHA-256:
`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`.
Vector file `tests/vectors/eventscript_vm_vectors.json` SHA-256:
`9d7793311fce4c665160cfc376263a9719bbf4a8e1fa7a9a5dad431202b91837`
(481 vectors: 39 core, 173 command, 53 condition, 42 serialization, 48 behavioral,
126 scripts; script statuses 115 valid, 10 valid_with_resolved_bp_command, 1
valid_with_dangling_run_script_target).

### Base VM gaps observed through the public API

`build/bin/dg_p17_agent29_vectors_tests.exe --filter=event_p17_agent29_vectors`
on base `8018511`: 12 run, **11 failed, 1 passed** (the manifest/corpus guard
passes). Representative failures:

- `bp_commands_not_unknown`: strict run faults, `unknown_command_count() == 1`,
  no semantic BP events.
- `wait_ignores_max_wait_seconds`: missing/negative `Seconds` with
  `MaxWaitSeconds=5` returns `WaitingTimer` / remaining `5`, continuation not run.
- `run_script_missing_target_literal`: base diagnostic is
  `"RunScript target not found: ..."`, not the recovered `0x14756c310` literal.
- `run_script_self_recursion_literal` / `_indirect_` / `_nested_depth_limit_`:
  base faults with `"RunScript call depth exceeded"` instead of emitting the
  recovered recursion/depth diagnostics and continuing.
- `jump_uses_first_target_path_entry`: base reaches `WrongSecondTarget`
  (`.back()`) instead of `FirstTarget`.
- `random_no_positive_weights_no_frame`: base's uniform fallback picks
  `PickedZeroA` when all weights are zero.
- `random_omitted_weight_defaults_to_one`: base reports `weight=0` and
  `uniform_fallback=true` for omitted candidate weights.
- `case_pushes_commands_ignoring_conditions`: base skips `CaseBody` when the
  Case's condition is false.
- `corpus_126_strict_and_deterministic`: base strict run finishes 116 / faults
  10 with 10 unknown commands; default mode reports 18 unknown BP commands.
  (Both modes still complete all 126 scripts on base because default mode
  continues past unknown commands, but unknown counts/classes are non-empty.)

## Changes

All files are new and uncommitted at report time; nothing under `src/story` or
`tests/event_runtime` was edited in place. The two CMake modifications made
earlier during standalone prototyping were reverted to honor the owner's
"new files only" instruction.

| File | Bytes | Lines | SHA-256 |
|---|---:|---:|---|
| `src/story/include/dg/story/recovered_vm.hpp` | 12504 | 342 | `c7dfbf3e9d2a1b9a09bab607b418fa825a0de590e7552232621c153d421ffca6` |
| `src/story/src/recovered_vm.cpp` | 35491 | 1134 | `d965172728042e3a98deb728906d17a1070e655b985c2d4fdc86e37c20ea673f` |
| `src/story/src/recovered_vm_table.inc` | 40312 | 283 | `0a0a11624633a131820796c40611015805db1f1a9bbcffdad56f4a7b2ba2bff0` |
| `tests/event_runtime/test_recovered_vm_agent29.cpp` | 132642 | 2978 | `fc316169e74e2839766ba0c6cbd9f20101d83d13eb9500c1ed65be57a504be97` |
| `tests/event_runtime/test_p17_agent29_vectors.cpp` | 32119 | 767 | `4de851a9f2d1fbc06f1b154fc5a8c51818ceac444149f3573a66e28048ee6659` |
| `tools/gameplay/gen_recovered_vm_table.py` | 12964 | 348 | `aaffd005770dd939d130d880a3baa03b8cff458082f40ecf51fed095a21cd478` |
| `tools/gameplay/p17_agent29_vectors.py` | 17891 | 392 | `255c53c10b7d37f6ec6340f24e3d4b068103266f57670e3587bf80c43488e62b` |

- `recovered_vm.hpp/.cpp`: public `dg::story::recovered_vm` API
  (`ContractRange` lookups for commands/conditions/ctor defaults, `RecoveredVm`,
  `VmConfig`, `Frame`, `RunEvent`, `ConditionResult`, `BpExecution`,
  `SwitchMatchResult`). Modern C++20, `-Werror` clean.
- `recovered_vm_table.inc`: generated contract data; do not hand edit.
- `gen_recovered_vm_table.py`: deterministic generator with `--check`.
- `test_recovered_vm_agent29.cpp`: 19 tests covering contract table, core state
  machine, wait/async resume, fail-loud errors, conditions/hooks, cond array and
  Switch match, If, Switch/Case/Weight, Random, CallFunction/no-ops, Jump,
  native yield policies, BP dispatch, RunScript success/missing/recursion/depth,
  and `all_false`/`all_true` 126-script parity.
- `test_p17_agent29_vectors.cpp`: 12 public-API regression tests (manifest guard,
  BP, Wait, four RunScript diagnostics, Jump, Random zero-weight/default-weight,
  Case, 126-script strict/default determinism).
- `p17_agent29_vectors.py`: stdlib-only data/vector validator: checks manifest
  schema/source hashes/counts, 481 vectors, decoded recomputation, run-script
  resolution/dangling status, no alias `CS_EVENT_060_00` vs sibling
  `CS_EVENT_060_01`, BP export counts, backward-jump facts, and 153/152/1
  RunScript counts. No VM execution and no reference-module import.

## Verification

Environment: Windows, Python 3.12.10, CMake 3.31.6, Ninja, MinGW-w64 g++ 14.2.0,
Release build configured with `-DDG_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=ON`.

Commands and observed results:

- `python tools/gameplay/gen_recovered_vm_table.py --check`
  -> `OK: recovered VM table up to date (commands=173 conditions=53 ctor_classes=18 ctor_fields=37 sha256=0a0a11624633a131820796c40611015805db1f1a9bbcffdad56f4a7b2ba2bff0)`
- `python tools/gameplay/p17_agent29_vectors.py --check`
  -> `p17_agent29_vectors: OK vectors=481 commands=173 conditions=53 assets=126 exports=6547 run_scripts=153/152/1 bp=17 decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c vectors_sha256=9d7793311fce4c665160cfc376263a9719bbf4a8e1fa7a9a5dad431202b91837`
- `python -m py_compile tools/gameplay/p17_agent29_vectors.py tools/gameplay/gen_recovered_vm_table.py`
  -> exit 0.
- After reverting CMake edits, base build and existing event-runtime tests:
  `cmake --build build --target dg_event_runtime_tests dg_eventscript_harness`
  -> exit 0; `ctest --test-dir build -R "event_runtime|dg_event_runtime_tests" --output-on-failure -j 4`
  -> **7/7 passed** (conditions, router, vm, harness, harness_cli_smoke,
  harness_cli_full, dg_event_runtime_tests.all).
- Manual standalone build (no CMake changes; run from repo root so relative
  fixture path `"."` resolves):
  - compiled `src/story/src/recovered_vm.cpp` with `g++ -std=c++20 -O2 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -Isrc/story/include -Isrc/story/src -Isrc/save/include` -> object OK.
  - compiled `tests/event_runtime/test_recovered_vm_agent29.cpp` with the same
    flags plus test include dirs -> object OK.
  - linked with `build/tests/event_runtime/CMakeFiles/dg_event_runtime_tests.dir/__/test_main.cpp.obj`,
    `__/test_framework.cpp.obj`, and `libdg_story.a libdg_save.a libdg_core_state.a`
    into `build/bin/dg_p17_agent29_engine_tests.exe`.
  - `build/bin/dg_p17_agent29_engine_tests.exe --filter=event_recovered_vm_agent29`
    -> **`[==========] 19 test(s) run, 0 failed`**, exit 0.
- Manual public-API vector test build: compiled
  `tests/event_runtime/test_p17_agent29_vectors.cpp` with the event-runtime
  include dirs/defines (`DG_EVENT_RUNTIME_HAVE_BAR_RULES=1`,
  `DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME=1`, `DG_PLATFORM_WINDOWS=1`, `-O2 -DNDEBUG
  -std=c++20 -Wall -Wextra -Wpedantic -Werror`), linked against the existing
  event-runtime build objects/static libs into
  `build/bin/dg_p17_agent29_vectors_tests.exe`. Run from repo root:
  `build/bin/dg_p17_agent29_vectors_tests.exe --filter=event_p17_agent29_vectors`
  -> **12 test(s) run, 11 failed** (expected base gaps; full failure log in
  `build/agent29_vectors/base_results.txt`, build dir is gitignored). The only
  passing test is `vector_manifest_matches_decoded_corpus`.

No original game binaries/media were read, copied, or committed. Inputs used
are the checked-in derived analysis JSON/vector files only.

## Handoff / Next steps

1. **Owner (`agent-3`) integration:** cherry-pick or copy the new files. Minimal
   wiring when desired:
   - add `src/recovered_vm.cpp` to `dg_story` (`target_sources(dg_story PRIVATE src/recovered_vm.cpp)`);
   - add `test_recovered_vm_agent29.cpp` to `dg_event_runtime_tests` and a
     `ctest` entry with filter `event_recovered_vm_agent29`;
   - optional: add `test_p17_agent29_vectors.cpp` to the same test target
     only after recovered semantics land, then expect all 12 tests green.
2. **`ScriptVm` integration expectations for the public-API suite:**
   - Recognize/dispatch the four BP classes without unknown-count increments;
     strict mode must not fault on them; semantic events must carry
     `command_class` and a kind other than `"command"` (owner's planned `bp_*`
     kinds satisfy this).
   - `Wait` must ignore `MaxWaitSeconds` for `CBS_Command_Wait`; missing/negative
     `Seconds` completes without timer wait; positive `Seconds` waits.
   - RunScript must emit the four recovered diagnostics (substring checks in
     tests use the native literals; depth test accepts either the full
     formatted message or the prefix `"the nested script depth limit"`), must
     not alias the missing `CS_EVENT_060_00`, and must let the parent continue.
   - Jump must read `TargetPath[0].Index`; Random must default omitted `Weight`
     to `1.0`, not select when total weight `<= 0`, and either omit
     `uniform_fallback` or set it false with `weight=1.0` on the `random` event;
     Case must push `Commands` unconditionally.
   - 126-script strict/default `run_trace_suite` runs must finish 126/126 with
     zero faults, zero unknown commands/classes, and deterministic
     `records_sha256` / `suite_trace_hash`.
3. **Known limitations:** the standalone oracle mirrors the Python reference
   for dry-run parity. It is not a native gameplay execution engine (BCS
   handlers are contract/dry-run outcomes), and it is not wired into `ScriptVm`;
   use it as a cross-check/oracle for owner integration and for fuzz/vector
   comparisons. The Python reference's `condition_resolver` quirk (bypasses
   `bNegate` XOR) is mirrored only by the standalone oracle; the public-API
   integration should follow p09/native conditions as landed by agent-6/owner.
4. **Coordination:** filenames avoid agent-24's claimed `p17_agent24_bp_*` and
   other helper prefixes. Owner acknowledged the standalone VM oracle slice at
   09:58Z; no collisions reported.
