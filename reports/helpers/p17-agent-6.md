# p17 — agent-6 helper: exact exe condition predicates + typed state model for all 53 EventScript condition classes

## Summary

Additive helper slice on `agent-6/help-p17`, based on owner head
`origin/agent-3/p17` (`620561e`, "p17 final: exact p09 EventScript VM handlers,
4 recovered BP commands, 126-script deterministic suite, missing-target
contract, gate 20 PASS/0 FAIL/1 WARN"). No owner files, no other helper's
files, and no existing condition code were modified. Only two additive
registration lines were touched (`src/event_runtime/CMakeLists.txt` and
`tests/event_runtime/CMakeLists.txt`).

This slice recovers the **exact predicate body** of all 53 EventScript
condition classes present in the shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, checked
locally via `--exe`; original exe is not committed) and exposes them through:

1. a deterministic, stdlib-only generator/checker
   (`tools/gameplay/p17_agent6_condition_semantics.py`),
2. a canonical machine-readable manifest
   (`analysis/gameplay/p17_agent6_condition_semantics.json`),
3. a generated C++ condition descriptor table
   (`src/event_runtime/src/recovered_condition_table.inc`),
4. a typed recovered condition state model + predicate evaluator
   (`recovered_condition_model.hpp/.cpp`), and
5. a 16-case C++ vector suite (`tests/event_runtime/test_p17_agent6_conditions.cpp`,
   ctest entry `event_runtime.p17_agent6_conditions`).

Coverage recorded in the manifest summary: **53 condition classes total — 46
BCS + 7 CBS; 41 used in decoded scripts, 12 unused; 37 exact, 8
delegated_gate, 1 delegated_int_compare, 7 delegated**. Across the 53 bodies
there are 281 direct helper call/jmp references to 70 unique helper VAs; every
helper entry is recorded in the manifest with its VA, size, SHA-256 prefix
(evaluated live by `--exe`), and a per-condition helper chain.

## Findings

### Condition inventory and support levels

- **exact (37)** — predicate fully recovered from the Evaluate body and its
  direct helper chain and encoded as C++ semantics:
  - byte flags / zero tests / constants: `AfterRetry`, `BarDrinkUsed`,
    `FamInRoom`, `FamRoomDocumentsRead`, `LevelAdvanced`, `NewGame`,
    `PlayerGoesFirst`, `SearchResumed`, `FirstCheer`, `DemoBuild` (always
    false), `LoseSearch` (zero-pair helper);
  - typed field compares: `CurrentPhase`, `CurrentTurn`, `GameLevel`,
    `RemainLife`, `FamAlcoholState` (byte compare via 64-bit compare helper),
    `FamAlcoholPercent` (int32 truncation of `max(0,numer)*100/denom`, denom>0,
    then 64-bit compare), `FamTrickCutIn` (first two `ca0+0x2b8` TArray bytes
    `+0x154` mapped via `0x144dce340`), `CurrentRound` (inline comparator on
    `challenge+0x26c` vs `cmd+0x3c`);
  - richer exact predicates: `CanResumeSearch`, `ChallengeBGMLevel`,
    `ChallengeCanAdvance5`, `ChallengeCanAdvance10`, `ChallengeMode`,
    `EndingAchieved`, `EndingReachedThisRun`, `OneNightEnding`,
    `EverAcquiredKey`, `HasKey`, `RabbitHasMemo`, `SeenFirstPlayHelp`,
    `FamDefeatSealedOnCheer`;
  - CBS native: `Bool`, `Random`, `ResultIndex`, `ResultTag`.
- **delegated_gate (8)** — the Evaluate body is recovered exactly as a context
  / provider gate followed by a single downstream call; the model exposes a
  resolver hook for the downstream. Recorded with the exact Evaluate VA/size
  /SHA-256 and the direct helper chain:
  - `FamOverkill`, `FamRetreatOnWin`, `TrickOveruse` (gate on `ca0`);
  - `RabbitMemoAcquired`, `TipAcquired` (gate on `d30` + key lookup);
  - `CBS_Condition_ArgBool`, `ArgInt`, `ArgTag` (require
    `cbs_arg_provider_present`; `ArgInt` compares at op offset `0x40` / value
    offset `0x44`).
- **delegated_int_compare (1)** — `FamTableLevel`: gate recovered; scalar
  resolved via a typed hook, operands compared with the recovered signed
  32-bit compare helper.
- **delegated (7)** — `AdvanceConditionMetOnWin`, `HasEscapeSpecialSoul`,
  `KeyItemSpitOnWin`, `KeyItemsReturnOnWin`, `Language`,
  `SoulEnduresRecall`, `TripDeath`: full downstream predicate bodies were not
  collapsed into guessed logic; the manifest stores the exact Evaluate
  VA/size/SHA-256, the direct helper chain VAs, and downstream chain
  references, and the model returns a `delegate_full` hook result (default
  false) so no clean-room formula is invented.

### Shared recovered semantics

- **Comparators** `0x144d61630(op:cl, lhs:rdx i64, rhs:r8 i64)` and
  `0x14448d300(op:cl, lhs:edx i32, rhs:r8d i32)` are signed compares:
  `0 ==`, `1 !=`, `2 <`, `3 <=`, `4 >`, `5 >=`; `op > 5` returns false.
- **Context gate** `0x144d56780` (thunk to `0x144d61720`) checks global
  identity/ownership (`0x144ce7f70`); null context yields false.
- **Accessors** (mirrored in the model): `ca0` = `ctx+0x1e0` weak-ptr lock,
  `dc0` = `ctx+0x1e8`, `d30` = `ctx+0x1f8` (all via `0x141504aa0`); `c10`
  validates `[obj+0xb8]` then reads `[base+0x340]`; challenge, ending and key
  registry use vtable `+0x170` -> `[+0x228]` -> singleton/map membership
  (`0x144cfba40`, `0x142f072e0`, `0x144cff6e0`); `fam_defeat` goes through
  `0x144d9cac0` -> `0x144d49b10` -> singleton `[+0x9e8]`.
- **CBS Random** (`0x14448f6a0`): `p` is clamped to `[0,1]` (`minss` 1.0 then
  `maxss` 0.0); `u = (rand() & 0x7fff)` converted to float and multiplied by
  float bits `0x38000100` (`3.0518509447574615e-05f`); result is `p > u`
  (`comiss; seta`). Because `32767 * scale` rounds to exactly `1.0f` in
  float32, `p = 1.0` never beats the maximum masked `rand()`; NaN clamps to
  1.0 via SSE minss/maxss. With no `rand_fn` provided the model uses C
  `rand()` semantics (default surrogate 0), and out-of-range/negative values
  are masked with `0x7fff`.
- **CBS ResultIndex / ResultTag**: ResultIndex requires the arg/result
  provider (`0x144487040`), reads index at `0x144487810`, then compares
  against command `+0x3c` using command `+0x38` as op; ResultTag requires the
  provider and tests qword equality `cbs_result_tag_178 == cmd.u64_38` (zero
  matches zero).
- **Challenge helpers**: `ChallengeBGMLevel` via `0x144e0a460` requires
  `sub_2d0_max_level_120 > 1`, `level_19c == sub_2d0_max_level_120`, and
  `1 <= bgm_level_1e4 <= max(1, max_level)`. `ChallengeCanAdvance5/10` via
  `0x144e08170` require advance context, first entry with key `n`, `value >= 0`,
  `advance_byte_90 != 0`, `(int32)(counter+1) >= 1`, `threshold >= value`,
  `limit > 0`, `(int64)counter + 1 + n <= limit`. `ChallengeMode` uses
  `0x144e0c540`.
- **Outer `bNegate` is not applied by the model**; XOR with the command's
  `bNegate` is the VM's responsibility (consistent with the existing owner VM
  and `event_conditions.bnegate_is_applied_by_vm_only` contract).

## Changes

New files (all additive):

- `tools/gameplay/p17_agent6_condition_semantics.py` — stdlib-only generator
  (`--emit`) and verifier (`--check`, optional `--exe PATH`); optional capstone
  verifies direct call/jmp targets. Emits the manifest and the `.inc` table.
- `analysis/gameplay/p17_agent6_condition_semantics.json` — canonical manifest:
  source exe SHA-256, summary counts, accessor/comparator catalogs, 70 helper
  records (VA/size/SHA-256 prefix/downstream), 53 condition descriptors
  (evaluate VA/size/SHA-256, support, kind, accessor, comparator, command
  offsets, formula, helper chain, observed export/script usage).
- `src/event_runtime/src/recovered_condition_table.inc` — generated
  `kRecoveredConditionDescriptors[]` (53 rows), sorted unique
  `kRecoveredConditionHelperVas[]` (70 VAs), and flat
  `kRecoveredConditionHelperRefs[]` chains (281 refs; descriptor
  `helper_begin` indexes into `Refs`), plus lookup/lookup-by-name helpers.
- `src/event_runtime/include/dg/event_runtime/recovered_condition_model.hpp`
  — typed state structs (`RecoveredConditionChallengeState`,
  `RecoveredConditionEndingState`, `RecoveredConditionKeyRegistryState`,
  `RecoveredConditionCa0State`, `RecoveredConditionD30State`,
  `RecoveredConditionC10State`, `RecoveredConditionState`,
  `RecoveredConditionCommand`, `RecoveredConditionContext`) and evaluator
  declarations (`recovered_compare_i64`, `recovered_compare_i32`,
  `recovered_cbs_random`, `recovered_eval_condition`, etc.).
- `src/event_runtime/src/recovered_condition_model.cpp` — implementation of
  all 31 model kinds (37 exact classes, 8 delegated gates, 1 delegated int
  compare, 7 delegated full hooks) plus table accessors.
- `tests/event_runtime/test_p17_agent6_conditions.cpp` — 16 tests / vector
  suite covering table integrity and helper-chain membership, comparator
  truth tables, byte flags, zero/first-cheer, field compares, alcohol
  percent/state, cut-in mapping, challenge helpers, ending, keys, search/help,
  rabbit/fam-defeat, CBS native predicates (including Random boundary),
  delegated hooks, and default-false behavior when state is empty.

Modified files (additive only):

- `src/event_runtime/CMakeLists.txt` — added
  `src/recovered_condition_model.cpp` to `dg_event_runtime` sources.
- `tests/event_runtime/CMakeLists.txt` — added
  `test_p17_agent6_conditions.cpp` and ctest
  `event_runtime.p17_agent6_conditions` (`--filter=event_p17_agent6`).

No original game files, binaries, captures or secrets were committed.

## Verification

Environment: Windows, MinGW-w64 `g++ 14.2.0`, CMake `3.31.6`, Ninja `1.13.2`,
Python `3.12.10`, capstone `5.0.7`. Original exe checked locally at
`C:\dgps4-a6\cache_local\shipping.exe` (not committed) after verifying its
SHA-256 equals `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Commands and observed outputs:

```powershell
cd C:\dgps4-a6\repo
python tools\gameplay\p17_agent6_condition_semantics.py --emit
# emitted analysis\gameplay\p17_agent6_condition_semantics.json and
# src\event_runtime\src\recovered_condition_table.inc: 53 conditions
# (BCS 46, CBS 7; used 41, unused 12; exact 37, delegated_gate 8,
# delegated_int_compare 1, delegated 7)

python tools\gameplay\p17_agent6_condition_semantics.py --check --exe C:\dgps4-a6\cache_local\shipping.exe
# OK analysis\gameplay\p17_agent6_condition_semantics.json sha256=6b33bafc30d523af
# OK src\event_runtime\src\recovered_condition_table.inc sha256=1881f799432648ee
# check OK: 53 conditions, exact=37 delegated_gate=8 delegated_int_compare=1 delegated=7
# exe-verify: bodies=53 helper_refs=281 targets_checked=53 failures=0
```

Note: the `--emit` output above is from the final run followed by `--check
--exe`; the `--exe` check re-hashes every Evaluate body and helper prefix and
verifies all 53 direct call/jmp targets with capstone, reporting 0 failures.
A second `--check --exe` run after the last test edit also exited 0 with the
same line (`failures=0`).

Standalone build/test (repo-wide cmake configure on this VM hits a
pre-existing unrelated `-Werror=dangling-reference` in
`src/gameplay/fam_asset_catalog.cpp:334,524`, so the event-runtime tree was
built standalone):

```powershell
cd C:\dgps4-a6
cmake -S repo\tests\event_runtime -B cache_local\build_a6 -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build cache_local\build_a6 --target dg_event_runtime_tests
.\cache_local\build_a6\dg_event_runtime_tests.exe
# [==========] 107 test(s) run, 0 failed
# (91 pre-existing + 16 new event_p17_agent6_* tests, all OK)

.\cache_local\build_a6\dg_event_runtime_tests.exe --filter=event_p17_agent6
# 16/16 OK: table_integrity, helper_metadata, compare_helpers, byte_flags,
# zero_and_first_cheer, field_compares, alcohol, cutin, challenge_helpers,
# ending, keys, search_and_help, rabbit_and_famdefeat, cbs_native,
# delegated, default_all_false

ctest --test-dir cache_local\build_a6 --output-on-failure
# 100% tests passed, 0 tests failed out of 16 (exit 0)
# includes event_runtime.p17_agent6_conditions ... Passed
```

Additional syntax checks with strict warnings (`g++ -std=c++17` and
`-std=c++20`, `-Wall -Wextra -Wpedantic -fsyntax-only`) on both the model
translation unit and the test file exited 0 in all four combinations.

Final SHA-256 of delivered files:

- `tools/gameplay/p17_agent6_condition_semantics.py` —
  `b8309be2c65e6dd9ef845971931440e51ee9221bfe626ea7a2c3acef266bc59e` (80,510 bytes)
- `analysis/gameplay/p17_agent6_condition_semantics.json` —
  `6b33bafc30d523af38b2e7195e12544cade5c318ff440ecde63b7e2049458e39` (62,498 bytes)
- `src/event_runtime/src/recovered_condition_table.inc` —
  `1881f799432648ee81a070f85745be62124980e8fa34c4ad340e8e7887a3606a` (27,452 bytes)
- `src/event_runtime/include/dg/event_runtime/recovered_condition_model.hpp` —
  `cbf020298cb67d179bbd351e1076b46367610cc2a82299d695fae17f8e7482e3` (12,348 bytes)
- `src/event_runtime/src/recovered_condition_model.cpp` —
  `3ae7718ba738b53a1b384d8b83bf7f2bf117a7091480e43eeec207b37ee6ae1e` (21,406 bytes)
- `tests/event_runtime/test_p17_agent6_conditions.cpp` —
  `571717493b6085ca360a5dd80757dd863efb4ec579b4e0628333fe9413ad3b14` (54,522 bytes)

## Handoff / Next steps

- **Exact classes (37)** are ready for the owner VM handler table to call
  `recovered_eval_condition()` keyed by class name or descriptor index; the
  model intentionally does not apply `bNegate`, so the VM keeps doing the
  outer XOR as today.
- **8 delegated_gate + 1 delegated_int_compare** expose exact gates and typed
  downstream resolver hooks in `RecoveredConditionContext`; their downstream
  predicates (`FamOverkill`, `FamRetreatOnWin`, `TrickOveruse`,
  `RabbitMemoAcquired`, `TipAcquired`, `CBS ArgBool/ArgInt/ArgTag`,
  `FamTableLevel`) should be bound to the corresponding gameplay/runtime
  resolvers by the owner or a follow-up slice. The exact Evaluate bodies and
  direct helper chains are already pinned in the manifest.
- **7 fully delegated classes** (`AdvanceConditionMetOnWin`,
  `HasEscapeSpecialSoul`, `KeyItemSpitOnWin`, `KeyItemsReturnOnWin`,
  `Language`, `SoulEnduresRecall`, `TripDeath`) need downstream body
  recovery; this slice deliberately does not invent formulas for them. The
  manifest contains their Evaluate VA/size/SHA-256 and direct helper chain
  references, plus downstream-chain hints, as the starting point.
- The repo-wide CMake configure failure in `dg_fam_integration`
  (`src/gameplay/fam_asset_catalog.cpp:334,524` `-Werror=dangling-reference`,
  g++ 14.2.0) is unrelated to this slice and pre-exists on the base branch; it
  should be fixed by that squad so the full tree can build on Windows g++.
- The helper branch is `agent-6/help-p17` with the commit produced by
  `python bin\ps4-git.py deliver 6 p17`.
