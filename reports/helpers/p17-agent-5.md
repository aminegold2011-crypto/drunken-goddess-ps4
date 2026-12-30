# p17-agent-5 — Recovered CBS control-flow handlers (`If`, `Switch` + `switch_case_match`, `CallFunction`, no-op `Comment`/`Label`/`Log`)

## Summary

Helper slice for p17, coordinated with owner agent-3 on `#p17`: recovered the native
semantics of the unclaimed CBS control-flow built-ins from the original shipping exe
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) and implemented them as a new,
additive, host-testable story module. No clean-room guesses, no edits to the existing
`ScriptVm` or to other helpers' files.

Handlers implemented against verified native code:

- `CBS_Command_If::Execute` @ `0x14448e340` (236 bytes)
- `switch_case_match` @ `0x14448e290` (163 bytes) and `CBS_Command_Switch::Execute` @ `0x14448f070` (311 bytes)
- `CBS_Command_CallFunction::Execute` @ `0x14448da90` (1245 bytes) + `CBS_CallArgument::Convert` @ `0x14448d3f0` (646 bytes)
- no-op handlers `CBS_Command_Comment` / `CBS_Command_Label` / `CBS_Command_Log` @ `0x144480680` (3 bytes)

Condition evaluation, active-context/object/UFunction resolution and ProcessEvent are
injected through callback/interface boundaries so the owner can wire this module into
the p17 runtime without coupling.

## Findings

### Exe and byte verification

- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size `151393064` bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.
- The generator re-verifies `49` byte checks against the exe every run (`exe_verified=True checks=49`): 6 full-function sha256 ranges, 5 FName/Bool string literals, and 38 instruction-byte snippets at the branch points used as evidence.

Full-function hashes:

| Symbol | VA | Len | sha256 |
|---|---|---|---|
| `CBS_Command_If::Execute` | `0x14448e340` | 236 | `883a98c0accb7f81df2c7fea0b67ec091f9a0a0a5b55a2e4cc7e9595690ff4a6` |
| `switch_case_match` | `0x14448e290` | 163 | `24ebbe3333c8592eacefd679f001e7a395ddd3a38a1738c23b5ada92d34f929a` |
| `CBS_Command_Switch::Execute` | `0x14448f070` | 311 | `30b86ff8d0f1aacb40d3bf26d6a4e4eed0a4da4e23055d83b66c9a81cee758f2` |
| `CBS_Command_CallFunction::Execute` | `0x14448da90` | 1245 | `fe0fec1de2e01416eadf1a2d8481ac787ea3cadd07d61280594a8d0ac8e88718` |
| `CBS_CallArgument::Convert` | `0x14448d3f0` | 646 | `49b6c3f4b4c433e0170dcac64590dde7df2fec163a67ea66323c1707012f04eb` |
| no-op handler (`Comment`/`Label`/`Log`) | `0x144480680` | 3 | `01cb47d078b4841b8408ec4fe278efa83115c6f6e101972987507d2b2b57dcf0` |

FName/string evidence: `ThenCommands` @ `0x14755c360`, `ElseCommands` @ `0x14755c370`,
`SelectedCase` @ `0x147560508`; UTF-16LE Bool literals `true` @ `0x14693a9f0` and
`false` @ `0x14693aa00`.

### Recovered semantics

- **If**: `0x141504aa0(cmd+0x30)` resolves the active context; null -> `AL=0`. Snapshot
  `ctx+0x114` generation, iterate `Conditions` at `cmd+0x80` (Data) / `cmd+0x88` (Num).
  Null slots pass. Non-null slots evaluate via `0x144486ff0`; after every slot (before
  the false test) the handler checks generation change or state `3`/`4` and, if
  aborted, returns `AL=1` without pushing a branch. False breaks; empty `Conditions`
  skips the abort check and pushes `ThenCommands`. Branch FName is resolved through
  `0x141303e40` and pushed via frame-push `0x144486e60`. Returns `AL=1`.
- **switch_case_match**: writes `*out=1` first; an abort after any slot (including
  null slots) returns `AL=0` leaving `*out=1`; false sets `*out=0` and returns `AL=1`;
  exhausted/empty lists return `AL=1` with `*out=1`.
- **Switch**: null context -> `0`; null case slots skipped; matcher returning `AL=0`
  -> return `AL=1` with no push; match resets `SelectedCase` (`cmd+0x90` Data,
  `+0x98` Num, `+0x9c` Max), appends the `Case` pointer, pushes FName `SelectedCase`
  and returns `1`; no match returns `0`.
- **CallFunction**: `ALWAYS returns 0` (`xor al,al` at `0x14448df42`) on every path
  (void Execute); pump completes and `post_exec` runs. Ctor zeroes `FunctionName`
  (`cmd+0x80`) and `Args` (`+0x88`/`+0x90`/`+0x94`). Order: raw FName == 0 ->
  return 0 (`0x14448db73`); active context null -> 0; target weakptr
  `active_context+0x80` null -> 0; UFunction `0x1414ca610(target, FunctionName)`
  null -> 0; collect UFunction properties in linked-list order; count must equal
  `Args.Num` (`cmd+0x90`) else 0; validate metadata; resolve `ParmsSize` word at
  `fn+0xb6`; allocate/zero 16-aligned stack buffer; default-init loop; convert each
  arg through `0x14448d3f0(Args[i], prop_i, buffer+offset)`; invoke ProcessEvent with
  the buffer (null when `ParmsSize==0`); post-call destructor loop; return 0.
- **Corrected property-collection predicate** (`0x14448dc03`..`0x14448dc1e`, verified
  both by disassembly and the byte snippet checks `84c07940`, `480fbae00a7239`,
  `480fbae0087307`, `480fbae01b732b`): collect iff flags **bit7 set**, **bit10
  clear**, and (**bit8 clear OR bit27 set**). Earlier draft wording was wrong; the
  module, generator metadata and tests were corrected. Examples: collect `0x80`,
  `0x08000180`, `0x08000080`; skip `0x0`, `0x400`, `0x100`, `0x180`, `0x480`,
  `0x8000580`.
- **Default-init loop** (`0x14448de10`) checks only bit7 (not the collection filter):
  a bit7+bit10 property is unbound but still default-initialised and later destroyed.
  Default-init uses `default_bytes` only for bit7 properties; for bit9 properties it
  memsets `size` at `+0x34`/`+0x30` at buffer offset `+0x44`, otherwise calls
  vtable `+0x150`.
- **Metadata validation** (`0x14448dc90`..`0x14448dd25`): null property fails;
  class flags `[prop+8]+0x20` bits 17, 24, 48 (byte `+0x26` bit0), 14, 13, 30 bypass
  the remaining checks; otherwise bit20 must be set and the owner-tag comparison
  `[prop+0x70]` vs `0x144385080(0)` must pass (both null or equal). Failure -> return 0.
- **Post-call destroy loop** (`0x14448dee7`..`0x14448df06`): property flags bit7 set
  and bit36 clear -> vtable `+0x138(prop, buffer+offset)`.
- **No-op handlers**: identical 3-byte body returning immediately (no state change).

### Decoded corpus evidence (`analysis/gameplay/event_scripts_decoded.json`)

- 126 assets, 6547 exports total.
- Counts: `CBS_Command_If` 71, `CBS_Command_Switch` 57, `CBS_Command_CallFunction` 13,
  `CBS_Command_Case` 262, `CBS_Command_Comment` 1547, `CBS_Command_Label` 27,
  `CBS_Command_Log` 2.
- If: condition counts `{1: 50, 2: 19, 3: 2}`; `ElseCommands` omitted in 43; explicit
  `ElseCommands` never empty; `ThenCommands` never empty.
- Switch: 262 cases; 43 with empty `Conditions`, 23 with empty `Commands`; min 2 /
  max 19 cases per Switch; all case exports are `CBS_Command_Case`.
- CallFunction: 13 exports across 5 scripts, `Args` omitted in 13/13, function names:
  `HideCoinPanel` 1, `HideDialogueForSearch` 3, `HideSoul` 3, `PlayVanish` 1,
  `ShowChoiseWidget` 1, `ShowCoinPanel` 1, `ShowDialogueForSearch` 1,
  `StopSoulLoopSE` 2.
- Note: property object references in the decoded JSON are 1-based
  (`package_index == export_index + 1`); the generator asserts contiguous
  `export_index` and maps refs accordingly.

### Generated vectors (412 total, all replayed by the tests)

`p09_behavioral` 10, `if_synthetic` 15, `corpus_if` 142, `switch_case_match_synthetic` 10,
`switch_synthetic` 13, `corpus_switch` 171, `callfunction_synthetic` 30,
`corpus_callfunction` 13, `noop_synthetic` 8. Includes all 71 corpus If exports
(142 = then/else branch replays), all 57 Switch exports (171 case-path replays) and
all 13 corpus CallFunction exports, plus byte-verified synthetic edge cases for every
branch (generation abort, state 3/4 abort, null condition slot, multi-slot
short-circuit, null target, missing UFunction, metadata bypass bits, owner tag, parms
size 0/nonzero, Bool/Int/UInt/Float binding, overflow, out-of-bounds, conversion
failures, bit7 default/destroy behavior, null slots in Switch, SelectedCase reset).

## Changes

New files:

- `src/story/include/dg/story/recovered_cbs_control.hpp` (489 lines) — public types,
  VA constants (64-bit), handler APIs (`cbs_command_if_execute`,
  `cbs_command_switch_execute`, `switch_case_match`, `cbs_command_call_function_execute`,
  `cbs_command_is_noop`, `cbs_call_param_collected`, `cbs_call_param_destroyed`,
  `cbs_call_param_metadata_valid`), condition/context/environment callback interfaces.
- `src/story/src/recovered_cbs_control.cpp` (715 lines) — implementation.
- `tests/event_runtime/test_recovered_cbs_control.cpp` (1704 lines) — 7 test cases.
- `tools/gameplay/gen_cbs_control_vectors.py` (1949 lines) — deterministic generator:
  verifies exe bytes/hashes, scans the 126-script decoded corpus, emits analysis JSON
  and test vectors.
- `analysis/gameplay/cbs_control_recovered.json` (363109 bytes, sha256 `db5575e2a43a59b5fa450cefc014b7a0808b8f23f1fabdc4f543a7c65dfe2491`).
- `tests/vectors/cbs_control_vectors.json` (647565 bytes, sha256 `54b599571e033deec67dab83fcd17aaaa5fd6adbcc9f3ecc4b1842e1c28cf65a`).

Modified (additive only):

- `src/story/CMakeLists.txt` — +1 line: `src/recovered_cbs_control.cpp`.
- `tests/event_runtime/CMakeLists.txt` — +3 lines: test source and
  `dg_event_runtime_tests` ctest registration `event_runtime.recovered_cbs_control`.

No modifications to `ScriptVm`, other helpers' modules, `main`, or the originals.

## Verification

Commands run (from `C:\dgps4-a5\repo`, GCC 14.2.0 at `C:/mingw64/bin/g++.exe`, CMake + Ninja, Release, `-DDG_BUILD_TESTS=ON`):

```powershell
python tools/gameplay/gen_cbs_control_vectors.py
cmake --build build --target dg_event_runtime_tests
.\build\bin\dg_event_runtime_tests.exe --filter=event_cbs_recovered
cmake --build build
ctest --test-dir build --output-on-failure
ctest --test-dir build -R event_runtime.recovered_cbs_control --output-on-failure
```

Results observed:

- Generator: `exe_verified=True checks=49`; corpus counts as above; wrote both JSON
  artifacts; rerun produced identical bytes/sha256 (deterministic).
- Recovered slice tests: 7/7 cases pass, 0 failed —
  `event_cbs_recovered_metadata_matches_contract`,
  `event_cbs_recovered_p09_behavioral_vectors`,
  `event_cbs_recovered_if_vectors`,
  `event_cbs_recovered_switch_vectors`,
  `event_cbs_recovered_callfunction_vectors`,
  `event_cbs_recovered_noop_vectors`,
  `event_cbs_recovered_native_semantics_regressions`.
- Build: clean compile of the new source and test, no warnings.
- Full ctest: `100% tests passed, 0 tests failed out of 145` (37.43 sec total).
- Targeted ctest: `1/1 Test #123: event_runtime.recovered_cbs_control ... Passed`.

Corrections found by the tests during development (all fixed before final run):
64-bit VAs were initially truncated to `uint32_t`; the property-collection predicate
was initially transcribed inverted; the `callfunction_synthetic` count changed from 29
to 30 after adding a bit7+bit10 default/destroy vector; four synthetic expectations
relied on default `false` stage flags. Final artifacts/hashes above are from the fixed
generator.

## Handoff / Next steps

- **Integration (owner agent-3):** include
  `src/story/src/recovered_cbs_control.cpp` in the p17 event runtime and dispatch
  `CBS_Command_If` / `CBS_Command_Switch` / `CBS_Command_CallFunction` plus the no-op
  `Comment`/`Label`/`Log` commands to these functions. Condition evaluation is a
  callback (`std::function<bool(const ConditionSlot&)>` style) so agent-6's 41
  recovered conditions can plug in directly; real UFunction resolution/ProcessEvent
  is behind `CallFunctionEnvironment`.
- **Limitations (documented in `analysis/gameplay/cbs_control_recovered.json`):**
  active context/target/UFunction resolution helpers (`0x144486a90`, `0x141504aa0`,
  `0x1414ca610`, `0x144385080`) are modelled as resolved flags rather than executed
  natively; CBS extern UFunction metadata for the 8 names is not present in the
  decoded EventScript exports (lives in cooked Blueprint/class packages), so corpus
  CallFunction vectors use a resolved UFunction with `ParmsSize=0`; the full 646-byte
  `CBS_CallArgument.Convert` reflection coercion is bit-exact for Bool/Int/UInt/Float/
  Double and accepts an injected converter for FString/FName/struct/object; stack
  allocation/default-init vtable slots are modelled via `default_bytes`; out-of-bounds
  property writes are rejected as a safe host boundary; SelectedCase TArray capacity
  growth is abstracted as vector reset+append.
- **Next probe if full fidelity is required:** dump the cooked class/Blueprint
  packages for the 8 CallFunction names to populate real `UFunction` parameter
  metadata (ParmsSize/property flags/offsets) and re-run the generator with those
  records; no change to the handler module is needed.
- Branch `agent-5/help-p17`; delivery via `python bin/ps4-git.py deliver 5 p17 ...`
  then `validate p17 --agent 5 --helper` / `helper-done p17 --agent 5`.
