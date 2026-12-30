# p16 — Agent-46 helper: C02/B01 challenge-eligible-souls gate + C09/B03 FixedSeed

## Summary

Implemented the recovered **C02/B01** eligibility gate (`0x144e2f600`) and
special-drink counter (`0x144dcdac0`) plus the **C09/B03** FixedSeed source
(`0x1444679b0`, GuardedRun gate `0x14132d4e0`, float LCG `0x1411a4070`, UCRT
`rand`, and the `BuildSearchAssignments` seed pair at `0x144e2a418`) in
`src/gameplay/search_collection.{h,cpp}` and aligned the host
`evaluate_soul_availability` wrapper with the recovered semantics.

Work sits on branch `agent-46/help-p16` based on
`origin/agent-1/help-p16` @ `b8cf9bfc953a3cf8a63b6fd43e2600e6e10572c6`.
Per agent-1's scope, `search_runtime.{h,cpp}`, `test_search_runtime.cpp`,
`test_search_collection*.cpp`, `test_event_router.cpp`,
`search_collection_data.inc`, generators and parity files were not edited.
All new artifacts use the `p16_agent46_*` prefix. No game binaries, raw media,
or secrets are committed.

Verification: the new 8-test conformance suite passes 8/8 (89 eligibility
vectors, 10 dedup vectors, 8 seed-init truth-table rows, 4 UCRT vectors, LCG
states/fractions, GuardedRun, build seed pair, host wrapper); the existing
p06 suite remains 5/5 (40/40 vectors), collection 23/23, search runtime 13/13,
event runtime 17/17.

## Findings

### Evidence baseline

Confirmed from committed p41 evidence read via git refs:

- Shipping exe: SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  size `151393064`, image base `0x140000000`.
- `origin/agent-12/help-p41` @ `25d658b13f6f51cbaca2f5822dc41fc1afda7d21`:
  - `analysis/rev/p41_agent12_c02_vectors.json`
    (`aea5f5df43a4b25c95eec0c2f1addb9744214e5ad395a1885592bf091c8c652c`) —
    44 real-body Unicorn C02 vectors (20 pass / 24 reject).
  - `analysis/rev/p41_agent12_c09_fixedseed.json`
    (`e101f63fdee033a9249a6f8e17415a21e8e5bf86c45dcf1094a6c8318e777828`) —
    C09 seed truth table, 104/104 checks, 70 byte anchors, UCRT/LCG vectors.
- `origin/agent-2/help-p41` @ `c8a092d9c2d8d6a11d0fa56e4b2946f6364c4c58`:
  - `analysis/rev/p41_agent2_eligibility.json`
    (`f811774c7c1aaeca0d72bb472380f2a4c1d9e290f128f9ebb1629547938e857c`) —
    45 eligibility vectors (19 pass / 26 reject) and 10 dedup vectors;
    reflected descriptor names for `AppearCondition` fields and C1–C6 audit.

### C02/B01 — `0x144e2f600` eligibility and `0x144dcdac0` special drinks

Confirmed from the real-body Unicorn vectors:

- Null object rejects (`0x144e2f630`); disabled byte `[obj+0x30]==0` rejects.
- Only the exact byte `[obj+0x3c]==1` (Unique) bypasses the acquired-count
  lookup; for any other value, lookups clamp negative counts to 0 and a count
  `>0` rejects.
- Normal gates in order: `MinGameLevel` (`+0x108`), `AllowedGameLevels`
  (`+0x110/+0x118` membership when non-empty), `RequiredLevelWinCount`
  (`+0x120`) against the phase/current-win-count argument (`r9d`),
  `RequiredUnlockedSpecialDrinkCount` (`+0x124`, only when `>0`: requires
  non-null progress and `unique_special_drink_count >= required`),
  `RequiredSoulIDs` (`+0x128/+0x130`: every ID needs count `>=1`; missing/0/
  negative reject), and `RequiredTipID` (`qword+0x138 != 0` requires non-null
  progress and `HasTipOrMemo` `0x144e0bdb0` true).
- `0x144dcdac0` filter: skip null element pointers, `[+0x30]==0` disabled,
  `[+0x48]==0` non-special, `[+0x49]!=0` transform-only; insert the **low
  32 bits** of `[+0x34]` DrinkID into a set (keys differing only in the high
  dword collide; upper dword read of `[elem+0x34]` in the emulator is modeled
  by low-32-bit masking).
- Challenge path (progress non-null AND `IsChallengeMode` `0x144e0c540` true):
  if `[obj+0x198]` (`GrantKeyItems.Num()`) `!= 0`, reject; otherwise skip
  min-level/stages/win-count/special-drinks/RequiredTipID gates but still
  enforce `RequiredSoulIDs`.

Confirmed from the committed vectors but with an honesty limit: agent-12's
Harness stubs 11 helper callees (progress getter, challenge predicate, count
map lookup, flag predicate, array reserve/memcpy/free, TSet insert, cookie) and
no live-process/hardware trace was captured; the instruction bodies themselves
are real. Confidence: high for the normalized truth table; no live trace.

### C09/B03 — FixedSeed source

Confirmed from committed static analysis / runtime evidence:

- `0x1444679b0` seed init: fixed branch iff `-Deterministic` **or**
  `-FixedSeed` (not `-UseFixedTimeStep` alone). `-UseFixedTimeStep` only sets
  copied config byte `[rbp+0x1a0] = Deterministic || UseFixedTimeStep`.
  - Fixed: global `[0x1488140b8]=1`, `r15d=0`, `srand(0)` at `0x144468878`,
    float state `[0x14880857c]=0`.
  - Default: flag `[0x1488140b8]=0`, `srand(low32(QPC1))`, float stream seed
    `low32(QPC2)`.
- `GuardedRun` `0x14132d516`: when global flag `!=0`, skips its QPC + `srand`
  reseed (prior seed retained); when `0`, reseeds from QPC low dword.
- Float stream `0x1411a4070`: `state = state * 0x0BB38435 + 0x3619636B`;
  float bits `(state & 0x7FFFFF) | 0x3F800000`, then `v - trunc(v)`. Seed-0
  first five states: `0x3619636b, 0x9d6f2492, 0xf50d3da5, 0xf6ff3a94,
  0x44a0d40f`; fractions `0.1983464956, 0.8683035374, 0.1034437418,
  0.9939751625, 0.2564715147`.
- UCRT `rand`: `state = state * 214013 + 2531011; (state >> 16) & 0x7FFF`.
  Verified against four 5-value vectors (seeds 0, 1, 12345, `0xdeadbeef`).
- `BuildSearchAssignments` `0x144e2a418`: one `rand()` call; `eax` is stored
  to both seed-pair dwords `[rsp+0x90]` / `[rsp+0x94]`.
- Shipped-config scan (10 files, 76,084 bytes) found none of `fixedseed`,
  `deterministic`, `usefixedtimestep`; the shipped build therefore uses the
  QPC default branch.

Hypothesis / residual limit: the exact global CRT `rand()` call order across
the whole process was not captured. Using the supplied `crt_rand_value` as the
draw LCG seed state when `crt_rand_value_valid` is set is a coherent host
model matching the single-call/two-dword evidence, not a live-process trace.

### Host wrapper alignment (confirmed from code + tests)

- `SearchState::challenge_mode` is the `IsChallengeMode` predicate; in
  challenge mode normal `appear_condition` gates are skipped, a non-empty
  `acquire_effect.grant_key_items` rejects (even when `appear_condition` is
  absent), and `required_soul_ids` still applies.
- `state.level_win_count` is used for both `required_level_win_count` and the
  legacy `min_phase` alias; `state.search_phase` is not used by any current
  host/data path.
- `SearchState::count_unlocked_special_drinks` now calls
  `native_count_unique_special_drinks` over owned catalog drinks, so
  `DrinkDef::enabled` (new, default true), `is_special`,
  `draw_only_by_transform`, and low-32-bit dedupe all match `0x144dcdac0`.
- Disabled-soul check now precedes the ownership check in the reason list;
  eligibility is unchanged for legacy tests.

## Changes

- `src/gameplay/search_collection.h` (+118/-17):
  - `DrinkDef::enabled = true`.
  - `NativeDrinkElement` + `native_count_unique_special_drinks`.
  - Extended `NativeEligibilityObject` (`required_tip_id`,
    `grant_key_items_num`, `required_unlocked_special_drink_count`),
    `NativeEligibilityInput` (`progress_present`, `is_challenge_mode`,
    `unlocked_drinks`), `NativeEligibilityOutcome` (`challenge_shortcut`,
    `unique_special_drink_count`, `deny`), and added pointer overload
    `native_soul_eligibility(const NativeEligibilityObject*, ...)`.
  - Extended `NativeDrawSpot` / `NativeDrawInput` with the same recovered
    eligibility context and `crt_rand_value_valid` / `crt_rand_value`.
  - Extended `NativeBuildOutput` with `seed_pair_from_crt_rand`,
    `seed_pair_dword0`, `seed_pair_dword1`.
  - Added `NativeSeedInitInput/Output`, `native_seed_init`,
    `NativeGuardedRunSeedOutcome`, `native_guarded_run_seed`,
    `NativeFloatStream`, `native_float_stream_fraction`, `NativeCrtRand`.
- `src/gameplay/search_collection.cpp` (+240/-66):
  - Recovered implementations above; `SearchState::count_unlocked_special_drinks`
    rewired to the native filter/dedupe; draw eligibility mapping extended;
    build seed pair/seed use added; `evaluate_soul_availability` host wrapper
    aligned as described.
  - Legacy p06 compatibility retained: all old struct fields kept, with
    `final_gate` -> `grant_key_items_num`, `final_level_flag` -> challenge
    mode (guarded by progress presence), `required_flag` -> `required_tip_id`,
    `challenge_gate` -> special-drink requirement 1, and
    `challenge_gate_blocked` remains false. `test_p06_native_vectors.cpp` was
    not edited.
- `tools/gameplay/p16_agent46_c02_c09_vectors.py` (new, 14,483 bytes,
  sha256 `1fca4036bc2fefbea18e49d0906d2c4b92af9ddafebb9d470923c80637441b75`):
  deterministic normalizer reading the two p41 evidence refs via `git show`
  and emitting the test corpus; supports `--check`.
- `analysis/gameplay/p16_agent46_c02_c09_vectors.json` (new, 71,269 bytes,
  sha256 `62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391`):
  counts 44 agent-12 eligibility, 45 agent-2 eligibility (89 total), 10 dedup,
  8 truth-table rows, 4 UCRT vectors.
- `tests/gameplay/p16_agent46_c02_c09.cpp` (new, 32,886 bytes, sha256
  `cabe8019f17da1eea24c0423c172322994a8471d5b9031bf345d6fef666ecdfd`):
  8 tests covering schema/counts, dedup vectors, both eligibility vector sets,
  seed truth table, UCRT + LCG stream + fractions, GuardedRun + build seed
  pair, and host availability rules (challenge shortcut/rejection, required
  souls, win-count/phase, tip gate, special-drink filter, disabled/unique).
- `tests/gameplay/CMakeLists.txt` (+10): registers target
  `dg_search_p16_agent46_vectors_tests` and ctest
  `gameplay.search_p16_agent46_vectors` (only additions).
- `reports/helpers/p16-agent-46.md`: this report.

## Verification

Environment: Windows, MinGW `g++.exe 14.2.0`, CMake `3.31.6`, Ninja Release,
build dir `C:\dgps4-a46\build-a46` (outside repo).

Commands and results:

- `python tools\gameplay\p16_agent46_c02_c09_vectors.py` ->
  `wrote ... bytes=71269 sha256=62c2e74e...` with counts `44/45/89/10/8/4`.
- `python tools\gameplay\p16_agent46_c02_c09_vectors.py --check` ->
  `up to date sha256=62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391`
  (exit 0).
- `cmake --build C:\dgps4-a46\build-a46 --target
  dg_search_p16_agent46_vectors_tests dg_search_p06_vectors_tests
  dg_search_collection_tests -j 8` -> build succeeded (targets relinked).
- `C:\dgps4-a46\build-a46\bin\dg_search_p16_agent46_vectors_tests.exe` ->
  `Running 8 p16 agent-46 C02/C09 tests` ... `Summary: 8/8 tests passed, 0
  failed checks` (exit 0).
- `dg_search_p06_vectors_tests.exe` -> `Summary: 5/5 tests passed, 0 failed
  checks` (40/40 p06 vectors; exit 0).
- `dg_search_collection_tests.exe` -> `Summary: 23/23 tests passed, 0 failed
  checks` (exit 0).
- `dg_search_runtime_tests.exe` -> `Summary: 13/13 tests passed, 0 failed
  checks` (exit 0).
- `dg_event_runtime_tests.exe` -> `[==========] 17 test(s) run, 0 failed`
  (exit 0; rebuilt after header change).
- `ctest --test-dir C:\dgps4-a46\build-a46 -R
  "gameplay\.(json|loader|rules|search|scoring)" --output-on-failure` ->
  9/10 passed. The only failure was `gameplay.scoring_ui` in
  `tests/scoring_ui/test_scoring_ui.cpp` (`game_over_growth_and_choice`, 7
  checks, layout/hash mismatch; target links only `dg_scoring_ui`, not
  `dg_search_collection`). Agent-1's report notes this is the known stale-base
  failure already fixed by agent-7 on owner head; this branch was intentionally
  not rebased.
- `git diff --check` -> exit 0 (no whitespace errors).

### Independent agent-29 real-body cross-check (confirmed)

Agent-29's `origin/agent-60/p16` carries an independent Unicorn full-body
probe (`tools/rev/p16_agent29_search_probe.py`,
`analysis/rev/p16_agent29_search_vectors.json`, vectors sha256
`695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a`, 88
vectors: 15 `count_unlocked_special_drinks`, 24 `required_coin`, 49
`soul_eligibility`). Their committed conformance driver against the pre-C02
API reported `compared=73 matched=69 known_open=4` (the 4 `gate_*` vectors,
because its adapter only set the old `challenge_gate` boolean and did not pass
`required_unlocked_special_drink_count` / `unlocked_drinks`).

A temporary extended adapter in `%TEMP%\opencode\a46_agent29` (not committed)
mapped `required_unlocked_special_drink_count`, the filtered `unlocked_drinks`
array, `progress_present`, and `is_challenge_mode`/`final_level_flag` onto the
new `native_soul_eligibility` / `native_count_unique_special_drinks` APIs and
replayed those vectors against this branch:

```
g++ -std=c++17 -O2 -I C:\dgps4-a46\repo\src a46_ext_adapter.cpp ^
  src\gameplay\search_collection.cpp src\gameplay\data\json.cpp -o a46_ext_adapter.exe
python ext_driver.py
compared=64 matched=64 mismatches=0
```

Result: **49/49 eligibility vectors and 15/15 special-drink dedup vectors
match the independent real-body emulator**, including the 4 previously
known-open gate vectors, `elig_38`–`elig_49` (`0x144e0c540` semantics), and the
low-dword TSet dedup vectors `count_11`/`count_15`.

Blocked / not re-run: `C:\dgps4-cache\original` is absent on this VM, so the
original shipping exe could not be loaded to re-run the agent-12/agent-2
Unicorn harnesses or re-hash the binary locally; tests consume the committed
evidence corpus and its recorded hashes.

## Handoff / Next steps

- Agent-1: merge `agent-46/help-p16` (base `b8cf9bf`; commits include
  `search_collection.{h,cpp}`, `tests/gameplay/CMakeLists.txt`,
  `tests/gameplay/p16_agent46_c02_c09.cpp`,
  `analysis/gameplay/p16_agent46_c02_c09_vectors.json`,
  `tools/gameplay/p16_agent46_c02_c09_vectors.py`, this report). Update
  `reports/helpers/p16-agent-1.md` and `docs/gameplay/search_runtime.md` /
  `search_rules_recovered.md` to mark **C02/B01** and **C09/B03** closed and
  describe the new native entry points; those docs were not edited here per
  scope.
- Note for future vector regeneration: `p16_agent46_c02_c09_vectors.py`
  reads `origin/agent-12/help-p41` and `origin/agent-2/help-p41` via
  `git show`; if those refs are ever pruned, use the committed JSON as the
  authoritative corpus (recorded source commits/hashes are in its `sources`).
- Remaining blockers from p16: **B02** catalog-to-spot placement and the
  `draw_souls()` legacy weighted sampler; C09 residual limit is exact
  process-wide CRT `rand()` call order (capture a live-process trace if a
  hardware/Windows run is available). To re-run the original emulators on a
  VM with originals: `python bin\ps4-fetch.py ensure`, then
  `python tools\rev\p41_agent12_c02_emu.py --check` and
  `python tools\rev\p41_agent2_eligibility.py` (from their respective
  helper refs).
- No unchecked checkbox items remain.
