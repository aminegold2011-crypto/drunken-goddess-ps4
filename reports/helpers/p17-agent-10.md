# p17 — helper agent-10: presentation / UI / fade / effect / sublevel / stop-effect handler slice

## Summary

Delivered the additive 20-class BCS presentation handler slice for task p17 as
`dg::story::recovered_bcs_presentation`, recovered from the original Windows UE
5.8 shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, SHA256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
All 20 modeled handlers were disassembled from the exe (`Execute` and ctor
bodies), implemented with explicit host calls/field accesses/weak-object
checks, and cross-checked against an independent Python mirror oracle through
116 canonical-trace vectors. The slice is additive on top of the owner's final
`620561e`: new files only plus two additive CMake entries; no existing source,
tests, reports, `bin/**`, or board files were modified. Final state: probe
`checks=317 failures=0 handlers=20 vectors=116`; C++ test binary 5/5 tests
passed replaying all 116 vectors with exact yield and ordered trace equality;
CTest `2/2` passed.

Scope is **confirmed** against the p17 class inventory and owner report
(`reports/tasks/p17.md`): p17 names 24 presentation classes; four
(`SetScreenDark`, `ResetScreenDark`, `SetVignette`, `ResetVignette`) are already
modeled by agent-36 in `recovered_bcs_state_handlers`, and four
(`EnableDrunkEffect`, `SetDrunkEffectLevel`, `SetPresentationLevel`,
`SetKeyItemDisplayHidden`) are claimed elsewhere. This slice owns the 20
remaining unique classes.

## Findings

### Confirmed exe evidence (manifest pins execute/ctor SHA256 and sizes)

- `analysis/gameplay/p17_agent10_presentation_handlers.json` records for each
  handler its `execute_va`, `execute_size`, `execute_sha256`, `ctor_va`,
  `ctor_size`, `ctor_sha256`, `ctor_calls`, immediate ctor stores, direct and
  required call targets, referenced UTF-16 strings, and return contract.
- Return contracts: 17 handlers always return false (`ConstantFalse`:
  `HideFrame`, `HideGlowImages`, `HideInputGuide`, `HideNoise`,
  `HideOverkillBonus`, `HideScreenImage`, `HideWhiteOut`, `ShowBlackBelt`,
  `ShowGlowImage`, `ShowInputGuide`, `ShowMainGameHud`, `ShowNoise`,
  `ShowOverkillBonus`, `ShowScreenImage`, `SpawnEffect`, `StopEffect`,
  `StopEffectImmediate`); 3 are conditional-yield on their wait/timer path
  (`HideSubLevel`, `ShowSubLevel`, `WhiteOut`). The vectors cover yield
  (`state` 5..7 for `HideSubLevel`, `ShowSubLevel` wait state !=6, and both
  `WhiteOut` armed paths) plus their non-yield branches.
- Inline weak-object checks are modeled as `weak_object_matches(target,
  candidate)`. Disassembly shows the compared inner object is loaded via
  `load_u64(inst/obj, 0x10)` for `ShowGlowImage`, `ShowScreenImage`,
  `SpawnEffect`, `ShowOverkillBonus` (fast and fallback paths), and
  `HideOverkillBonus`; the vectors encode the inner handle explicitly and test
  both matching and mismatching candidates.
- `ShowInputGuide` / `HideInputGuide` resolver: after the weak2 selected-target
  check, the exe unconditionally calls weak3 (`0x144d0c9b0`), returns 0 when
  weak3 is null, and compares the selected object against weak3 even when the
  selected handle is null. Vectors include weak3-null, weak3-match-false,
  weak2-match-false, and selected-zero cases.
- `WhiteOut`: disassembly calls the run helper `0x144d5ca30` with register order
  `{component, f32 duration, u32 color, local ptr 0x20}`. On the armed path
  (`Wait` byte `0xa0 != 0`, `Duration > 0`) it creates the timer/delegate and
  returns true when busy. On the else path (`Wait == 0` or `Duration <= 0`) the
  exe calls `0x144d5ca30` and returns false directly; it does **not** call the
  continuation helper `0x144d56700`. The implementation and oracle both follow
  this behavior.
- `StopEffect` / `StopEffectImmediate` (shared Execute VA `0x144d69160`, distinct
  ctors): the loop initializes local array `{ptr@0x30, count@0x38}` and index
  `-1@0x40`, fills the array via `0x1414f3910`, increments/scans non-zero
  entries, reloads `{index,count,array}` after processing an entry, checks
  FName flags `0x10200000`, world owner (`load_u64(entry,0xb0)` or fallback
  `0x142629a30`), name array at `0x68`/`0x70`, optional name matcher
  `0x1423f3900` at `0xa8`, and calls vtable slot `0xad0` (immediate byte
  `0xa0 != 0`) or `0x2b0`, then frees the array via `0x1411c4430`.
- `SpawnEffect`: `0x144484390` creates the instance, next weak type is
  `0x1447e33d0`, `0x14475d590` receives `{cmd, inst, Location24, Rotation24,
  ones24 (three 1.0 doubles), u8 1, u8 1, u8 0, u8 1}`; if spawned and
  `cmd.u64(0xd8) != 0`, calls `0x1412bc710(field_ptr(spawned,0x68),
  cmd_ptr(0xd8))`.
- `ShowMainGameHud`: creates instance via `0x144484390`, vcall slot 8 with
  weak1 arg, world vcall `0x170`, `0x143dcc070` with `u8(1)` as 4th arg,
  stack out ptr/count, flag check `0x10200000`, init call
  `0x1413e9c20(init_owner, cmd.u64(0xac), u32(1))` when `cmd.u64(0xac) != 0`,
  byte check `+0xb4`, fallback lookup `0x144d61c90`, HUD vcall `0x250` with
  `{handle(init_owner), u32(0)}`, z-order `0x143dc4f40(hud, u32(0xa8))`, and
  `0x1411c4430(out_ptr)` cleanup.
- SubLevel `Execute` paths use `0x144d6fb20` base ctor defaults: `Wait` byte at
  `0xa8` = 1 and `MaxWaitSeconds` f32 at `0xac` = `0x41a00000` (20.0), and write
  zero to `0x98..0xaf`; `HideSubLevel` invokes vtable `0x2c0(0)` then
  `0x2e0`/`0x2d8` and yields on state bytes 5..7; `ShowSubLevel` invokes
  `0x2c0(1)`, then `0x2e8(u8 state, local 0x38)` and yields when state != 6.
- Ctor immediate-store anomalies and p09 mismatches are recorded in the
  manifest `schema_mismatches` and reproduced by `initialize_command`:
  `HideNoise` ctor writes `0x3dcccccd` (0.1f) at `0x98` while p09 top metadata
  says 0.2; `ShowSubLevel`/`HideSubLevel` base ctor writes `Wait=1` and
  `MaxWait=20.0f` while p09 presets say Wait=false / MaxWait 5.0 and 3.0;
  `ShowMainGameHud` Execute reads a qword at unaligned `0xac` overlapping the
  p09 `InitFunction`/`NameProperty` fields; `SpawnEffect` has Location24 at
  `0xa8`, Rotation24 at `0xc0`, Name qword at `0xd8` (p09 places Rotation at
  `0xb8`/Name at `0xc8`); `WhiteOut` places Duration f32 at `0x98`, Color u32 at
  `0x9c` (global `0x146945600` = `0xffffffff`), and Wait u8 at `0xa0` (p09 lists
  Color at `0xa0`/Wait at `0xb0`); `ShowInputGuide` ctor sets byte `0x98=4`,
  zeros `0xa0..0xaf` and `0xb0`, and calls `0x1411e5940` on `+0xa0`.
- `ShowGlowImage` ctor class size is 216 per PE/CFG metadata; field defaults
  include Position (50,50), Height 50, R/G/B/A `1/0.85/0.5/1`, Pulse 1.2,
  Fade 0.5.

### Confidence labels

- **Confirmed:** all exe addresses/sizes/call targets/ctor stores above were
  observed from PE bytes/disassembly and rechecked by the probe's 317 checks;
  all 20 handler implementations replay the independent Python oracle's 116
  vector traces byte-for-byte in the C++ test; CTest passes.
- **Hypothesis:** none claimed as ported behavior. Semantic names for
  `semantics_id` are descriptive labels for the recovered code paths; the
  manifest now uses the same IDs as the C++ handler table.
- **Blocker:** none within this helper slice. This module is host-testable
  recovered handler semantics; wiring its `Host` interface to the PS4 runtime
  and console verification remain integration work outside this helper scope
  (console hardware was not tested here and is not claimed).

## Changes

New files (all LF, final newline, no trailing whitespace):

- `src/story/include/dg/story/recovered_bcs_presentation_handlers.hpp`
  (5,543 bytes, 159 lines, SHA256
  `6fd3c3cf93e3ad9b599e53d1b88ec2d469c9b77e39d9b47118b5aa1aa7117006`):
  `CommandBytes`, `Arg`/`ArgKind` (including `FieldPtr`/`Bytes`), `Result`,
  `Host`, `HandlerInfo`, `handlers()`, `find_handler()`,
  `initialize_command()`, `execute_handler()`.
- `src/story/src/recovered_bcs_presentation_handlers.cpp` (41,751 bytes, 1,005
  lines, SHA256
  `047ce32e4bb0d1485df3d2580764e2a093e1ffca6f6dd41ddffbc2e12f8525aa`):
  recovered `Execute` implementations for all 20 classes, weak/component
  helpers, ctor defaults, handler table. Unknown class names are refused before
  zeroing/writing bytes, so `initialize_command` leaves the caller's struct
  untouched on false.
- `tools/gameplay/p17_agent10_presentation_probe.py` (77,996 bytes, 1,561 lines,
  SHA256 `6955a5fd7e0b875898d46b32214b2a64d484a11ce9b9bbcea52d83beaefc93bb`):
  PE/CFG/ctor verifier, manifest builder, independent Python mirror oracle,
  vector generator/checker (`--build`/`--check`). Simulation now runs on a
  deep copy of the host config so stored stack/field mutations cannot leak into
  the saved initial host state.
- `analysis/gameplay/p17_agent10_presentation_handlers.json` (24,753 bytes,
  SHA256 `467551dd188fd71bb7d14e07277eed718804720be93ed328564fead6f81a06a7`):
  exe-derived 20-handler manifest with exe pins, ctor stores, call references,
  strings, return contracts, and schema mismatches.
- `tests/vectors/p17_agent10_presentation_vectors.json` (157,499 bytes, 7,034
  lines, SHA256 `e232c68b767cf9b96037d29f06da8354ea127ae1eacf4d565899ce518b4c8477`):
  116 vectors across 20 handlers (min 2, max 11 per handler; 4 yield vectors),
  each with command fields, encoded host config, expected yield, and expected
  ordered trace.
- `tests/event_runtime/test_p17_agent10_presentation.cpp` (28,012 bytes, 745
  lines, SHA256 `1f372a9575841a60c0d44f57a8f4c4a82d74517ba155a894f38744f172b8bbd3`):
  JSON-driven `RecordingHost` mirroring the Python `PyHost` encoding/trace
  format exactly; 5 tests (`handler_table`, `manifest_catalog_matches_module`,
  `ctor_defaults_and_zeroing`, `handler_vectors`,
  `vector_replay_deterministic`).

Additive edits only:

- `src/story/CMakeLists.txt`: appended
  `src/recovered_bcs_presentation_handlers.cpp` to `dg_story` sources.
- `tests/event_runtime/CMakeLists.txt`: appended
  `dg_event_bcs_presentation_tests` executable and tests
  `event_bcs_presentation.recovered` / `event_bcs_presentation.all`.

## Verification

Commands and exact observed results:

- `python tools/gameplay/p17_agent10_presentation_probe.py --build`:
  `wrote analysis/gameplay/p17_agent10_presentation_handlers.json (24753 bytes,
  sha256 467551dd188fd71bb7d14e07277eed718804720be93ed328564fead6f81a06a7)`,
  `wrote tests/vectors/p17_agent10_presentation_vectors.json (157499 bytes,
  sha256 e232c68b767cf9b96037d29f06da8354ea127ae1eacf4d565899ce518b4c8477)`,
  `checks=317 failures=0 handlers=20 vectors=116`.
- `python tools/gameplay/p17_agent10_presentation_probe.py --check`:
  `OK manifest sha256 467551dd188fd71bb7d14e07277eed718804720be93ed328564fead6f81a06a7`,
  `OK vectors sha256 e232c68b767cf9b96037d29f06da8354ea127ae1eacf4d565899ce518b4c8477`,
  `checks=317 failures=0 handlers=20 vectors=116`.
- Configure/build:
  `cmake -S . -B build_p17_a10 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++`
  then `cmake --build build_p17_a10 --target dg_event_bcs_presentation_tests -j 8`
  (built `dg_story` and the test binary cleanly).
- `.\\build_p17_a10\\bin\\dg_event_bcs_presentation_tests.exe --filter=p17_agent10`:
  all 5 tests OK; `5 test(s) run, 0 failed`.
- `ctest --test-dir build_p17_a10 -R event_bcs_presentation --output-on-failure`:
  `100% tests passed, 0 tests failed out of 2` (`event_bcs_presentation.recovered`,
  `event_bcs_presentation.all`).
- `git diff --check`: clean (no whitespace errors). Python JSON parse check and
  newline/trailing-whitespace audit over all six generated/source files: JSON
  valid, LF-only, final newline, zero trailing-whitespace lines.

What failed during development and was fixed before final verification:

- Initial probe run exposed that `VBuilder` passed the live config dict to the
  Python host, whose `stack_store_u32`/`store_u64` mutations leaked into the
  saved vector host config (StopEffect initial index appeared as mutated 6
  instead of `-1`). Fixed by simulating on `copy.deepcopy(host)` and encoding
  the untouched initial config; regenerated manifest/vectors (hashes above).
- C++ test initially flagged manifest `semantics_id` mismatches (`short.lower()`
  in probe vs descriptive table IDs in C++); fixed by sharing a single
  `SEMANTICS` map in the probe and regenerating.
- C++ test initially flagged `initialize_command` zeroing bytes for unknown
  classes; fixed the implementation to reject unknown classes before filling
  zero, preserving the input struct.
- Earlier C++/Python sync fixes (already applied before final build) aligned
  weak3 handling, inner weak targets (`load_u64(inst/obj,0x10)`), WhiteOut
  argument order/else-branch no-continuation, and StopEffect loop trace order.
  No mismatches remain in the final run.

Tool versions observed: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, CMake
3.31.6, Ninja 1.13.2, g++ 14.2.0 (MinGW-Builds).

## Handoff / Next steps

- Branch `agent-10/help-p17` is ready for integrator review/merge on top of
  owner final `620561e`; changes are additive and conflict-free with existing
  `dg_story` sources/tests.
- To re-verify independently: run
  `python tools/gameplay/p17_agent10_presentation_probe.py --check`, configure
  with CMake/Ninja, build `dg_event_bcs_presentation_tests`, then run the test
  binary or `ctest -R event_bcs_presentation`.
- Next integration step (outside this helper slice): bind
  `recovered_bcs_presentation::Host` to the runtime command host/PS4 path so
  these recovered Execute semantics replace any remaining presentation stubs
  in the runtime dispatcher; run console verification on the PS4 CI path when
  that wiring lands.
- No blockers; no original game binaries/assets were committed (only small
  manifests, vectors, source, and tools).
