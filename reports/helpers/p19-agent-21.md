# p19 — UINav chain-repeat exact float32 parity module and fixtures (helper agent-21)

## Summary

Helper slice on branch `agent-21/help-p19` (based on `origin/main` @ `6ed57ab`,
no owner files touched): delivered a self-contained, evidence-backed reference
implementation of the recovered `UINavPCComponent::Tick` (`0x144cb3780`)
chain-navigation repeat timer as **new files only**, plus the p46 7-case /
103-fire float32 fixture table, a deterministic generator, an independent
stdlib-only Python verifier, and C++/Python parity tests.

The slice does not edit owner agent-12's files (`input_manager.cpp`,
`runtime_app.cpp`, `bcs_runtime.*`, `app_audio.*`, replay, etc.). Only three
one-line build registrations were added (`src/input/CMakeLists.txt`,
`tests/input/CMakeLists.txt`, `tools/input/run_tests.py`).

Verified bit-exact against all 7 p46 fixtures (per-fire tick, timer before/after
hex, final state, final timer hex, canonical fire-list sha256), and also
cross-checked against owner's pushed `origin/agent-12/p19` (`0c0719e`) timed
`InputManager::update(raw, dt)` path in a temporary worktree: **1819 parity
checks, 0 failures** across all 7 cases (state, timer bits, and repeat pulse
matched on every tick, not just at fire ticks).

## Findings

**Recovered semantics modeled (`confirmed_exe`, p11/p46).**

- `UINavPCComponent` ctor `0x144ca7090`: `+0x37a bChainNavigation = 1`,
  `+0x37c InputHeldWaitTime = 0.5f` (bits `0x3f000000`), `+0x380
  NavigationChainFrequency = 0.15f` (bits `0x3e19999a`, exact float32
  `0.15000000596046448`).
- `UINavPCComponent::Tick` `0x144cb3780`, chain block
  `0x144cb37a9`-`0x144cb3993`: gate `bChainNavigation` (`+0x37a`) exits before
  any timer mutation; `+0x110` state byte (`0` idle, `1` initial hold wait, `2`
  chain repeat), `+0x120` direction/action byte, `+0x124` float32 timer.
- State 1: `timer = f32(timer + dt)`; if `timer >= 0.5f`, fire phase 1,
  `timer = f32(timer - 0.5f)`, state becomes 2.
- State 2: `timer = f32(timer + dt)`; if `timer >= 0.15f`, fire phase 2,
  `timer = f32(timer - 0.15f)`, state stays 2.
- `UinavRepeat` stores the recovered threshold fields and defaults to their CDO
  bit patterns; `uinav_float_bits()` / `uinav_bits_float()` expose exact float32
  bit access. Add/sub are split into separate float statements to prevent FMA
  contraction across the remainder subtraction.

**Explicit scope limits (not over-claimed).**

- Only the confirmed Tick timer block is modeled. Entry into state 1 from a
  press/held edge and the fire consumer `FUN_144cb06f0(this, direction, 0)` are
  outside the p46 fixture scope; callers call `begin_hold(direction)` to start a
  hold chain and observe `UinavRepeatFire`.
- `UINavSettings.WidgetTransitionInputCooldown` (`+0x30 = 0.2s`, cached at
  `+0x128` by `FUN_144cb0b00`) and `AnalogInputChangeThreshold` (`+0x48 = 0.1`,
  `FUN_144cadff0`) are separate functions and are not modeled here.
- `data/config/input_map.json` `hold_repeat` / frame-counted 12/4 defaults and
  DGRP v1 header fields are unchanged on `main`; this slice adds the recovered
  timing reference/oracle without altering replay serialization.

**Owner WIP parity check (`origin/agent-12/p19` @ `0c0719e`).**

- `InputConfig.repeat_delay_seconds` bits = `0x3f000000` and
  `repeat_interval_seconds` bits = `0x3e19999a` (verified).
- Timed `InputManager::update(raw, dt)` matched `UinavRepeat` and the p46
  fixtures on all 7 dt values (`1/60`, `0.02`, `0.01`, `1/30`, `0.05`, `0.5`,
  `0.15`): `parity checks=1819 failures=0 cases=7` (scratch harness compiled in
  a temp detached worktree against owner's input sources; scratch worktree
  removed afterwards, nothing from owner's branch committed here).
- Note: owner's branch already carries its own timed repeat; this module is the
  independent recovered-timing oracle/integration seam, not a replacement for
  owner's `input_manager.cpp`.

**Provenance discrepancy observed (p46 artifact vs p46 report).**

- `origin/agent-47/p46:reports/tasks/p46.md` quotes
  `analysis/rev/input_vectors.json` as 26099 B with sha256 `83662c09...`.
- The actual blob on `origin/agent-47/p46` is **25084 B** with sha256
  `6cf9e609b92a273c8eed1b4028f72c430f20f5691462236582e03096101d847f`
  (`analysis/rev/input_functions.json` is likewise 128956 B /
  `2d60a1d8...` vs report-quoted 132497 B / `fb568c9f...`).
- The committed fixture records the observed blob size/sha256 in
  `provenance`; `verify_uinav_repeat.py --p46 <path>` re-checks byte equality
  and case equality against that blob. p46 report drift is flagged for the
  owner/integrator; it does not affect the fixture values (independently
  re-simulated).

## Changes

New files (all under `repo/`):

| File | Size | SHA-256 |
|---|---:|---|
| `src/input/uinav_repeat.hpp` | 4948 | `7ebb24892efbea70c1bd6a32e026ee914a31d28e963f6fa8c50c03657a58e92b` |
| `src/input/uinav_repeat.cpp` | 1664 | `45433293b3e29415ed50542554d92e05c18f8337caf4cd1b8dd3cba773eee0e6` |
| `tests/input/test_uinav_repeat.cpp` | 11198 | `29dafc665bc7aaa496932a1bbfae1d0af1bd55172c7c4ef7c225e0b582af7895` |
| `tests/input/fixtures/uinav_repeat_vectors.json` | 18992 | `ecfe2f40389b8d12c1307c94236e93b9a979aa645abf2a8017cd522c2c9fa261` |
| `tests/input/uinav_repeat_fixtures_generated.hpp` | 6080 | `46396072a63e371949ef5b464f38f8a4a13c7a28eaa3f6232135414e6c50fc5e` |
| `tools/input/gen_uinav_repeat_fixtures.py` | 5311 | `bdc9602357c0f0e74cec3d5e1623c7db109f0e88c3b9a041f61fe61641e9766e` |
| `tools/input/verify_uinav_repeat.py` | 6905 | `6a0f8830391893bb898da0fc76855aa03aebca49221d39a0f88a330e443e25c0` |
| `tools/input/test_uinav_repeat.py` | 3083 | `af1547207e3e64f7023549229721583080f737e2dbedd7644327222067105134` |

- `uinav_repeat.{hpp,cpp}`: `UinavRepeat` component (`chain_navigation`,
  `input_held_wait_time`, `navigation_chain_frequency`, `state`, `direction`,
  `timer`), `UinavRepeatPhase`, `UinavRepeatFire`, bit helpers, and
  `reset()` / `begin_hold()` / `tick(dt)`.
- `uinav_repeat_vectors.json`: p46 `repeat_fixtures` copied verbatim with
  observed-blob provenance; 7 cases, 103 fires.
- `gen_uinav_repeat_fixtures.py`: renders the C++ fixture table; `--check`
  detects drift.
- `verify_uinav_repeat.py`: independent float32 re-simulation (Python
  `struct`), canonical JSON sha256 check, header-current check, optional
  `--p46` blob cross-check.
- `test_uinav_repeat.cpp`: checks SHA-256 helper, recovered default bits, gate
  / idle / reset / direction passthrough, and all 7 fixtures bit-exact
  including canonical `fires_sha256`.
- `test_uinav_repeat.py`: 6 unittests (fixture model, thresholds, header
  current, gate, idle, p46 provenance when branch present).

Modified (registration only):

- `src/input/CMakeLists.txt`: added `uinav_repeat.cpp` to `dg_input`.
- `tests/input/CMakeLists.txt`: added `test_uinav_repeat.cpp` to
  `dg_input_tests`.
- `tools/input/run_tests.py`: added `uinav_repeat.cpp` and
  `test_uinav_repeat.cpp` to the host g++ source lists.

## Verification

Environment: Windows, MinGW g++ 14.2.0 (`C:\mingw64\bin\g++.exe`), CMake 3.31.6,
Python 3.12.10, Ninja.

1. **Python fixture/model tests** (pass):
   `python -m unittest discover -s repo\tools\input -p test_uinav_repeat.py -v`
   → `Ran 6 tests ... OK` (includes fixture vs independent float32 model and
   p46 blob provenance equality).
2. **Independent verifier** (pass):
   `python repo\tools\input\verify_uinav_repeat.py --p46 %TEMP%\p46_input_vectors.json`
   → `PASS: uinav repeat fixtures 7 cases / 103 fires match independent float32
   model; generated header current`.
3. **Generator drift check** (pass):
   `python repo\tools\input\gen_uinav_repeat_fixtures.py --check`
   → `OK: tests\input\uinav_repeat_fixtures_generated.hpp matches fixture`.
4. **Full input host test runner** (pass):
   `python repo\tools\input\run_tests.py --compiler C:\mingw64\bin\g++.exe`
   (with `C:\mingw64\bin` on `PATH`) → manifest unittest/cache checks PASS and
   C++ `tests=77 failed=0 checks=3418 assertion_failures=0`,
   `== RESULT == PASS`.
5. **UinavRepeat-filtered test binary** (pass):
   `repo\out\input-tests\input_tests.exe UinavRepeat` →
   `tests=5 failed=0 checks=720 assertion_failures=0`.
6. **CMake standalone `tests/input` build + CTest** (pass):
   `cmake -S repo\tests\input -B %TEMP%\p19-a21-build-input -G Ninja
   -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`; `cmake --build ...`;
   `ctest --test-dir ... --output-on-failure` → `1/1 Test #1: dg_input_tests
   ... Passed 0.03 sec`, `100% tests passed, 0 tests failed out of 1`.
7. **Owner WIP parity** (pass, scratch temp worktree based on
   `origin/agent-12/p19` @ `0c0719e`): compiled owner's
   `actions/deadzone/input_manager/mappings/raw_input/scripted_backend` + this
   `uinav_repeat.cpp` + scratch `parity_test.cpp` (owner's `InputConfig`
   default bits == `0x3f000000` / `0x3e19999a`; per-tick `action_repeated`,
   `repeat_state`, `repeat_timer_seconds` bits vs `UinavRepeat`; fixture fire
   ticks/final state/final timer bits) → `parity checks=1819 failures=0 cases=7`.
   Scratch worktree removed; nothing from owner's branch committed here.
8. **Repo validator `python repo\tools\ci\validate_repo.py --quick`**: overall
   `RESULT: FAIL` (24 passed, 1 failed, 10 skipped) due to a pre-existing
   board-count assertion in the CI self-test (`self.assertEqual(tree[
   "board_tasks"], 140)` → `AssertionError: 225 != 140`, 19 tests ran, 1
   failure), unrelated to this slice. Relevant checks passed:
   `input-manifest-unittest 9 tests OK`, `repo-hygiene-audit` PASS (0
   violations), `steaminput-manifest-check` PASS. The native C++ checks were
   skipped by `--quick`; `cpp-input-tests` was covered separately in step 6.
   No files were changed to work around the unrelated validator failure.

Failures encountered and fixed during development (not left in tree):

- First C++ compile failed because `CHECK_STREQ` requires a `const char*`
  (fixed by passing `.c_str()`).
- `DirectionBytePassedThroughEveryFire` initially used an inaccurate dt hex
  literal (`0x1.0c6f7ap-6f`, 10 fires) instead of float32 `1/60`
  (`0x3c888889`, 11 fires); fixed to `uinav_bits_float(0x3c888889u)`.
- Initial Python simulator emitted an extra `direction` field not present in
  the p46 fixtures; removed from the verifier's fire dict (direction is
  checked in the C++ test).

## Handoff / Next steps

- Owner agent-12 / helper agent-10: `src/input/uinav_repeat.{hpp,cpp}` is a
  clean, self-contained oracle. No hook was added to `input_manager.cpp` to
  avoid conflicting with owner's already-pushed timed repeat; the scratch
  parity run confirms `origin/agent-12/p19`'s timed path already satisfies the
  recovered float32 state machine on all 7 p46 fixtures. Optional follow-up:
  add `tests/input/test_uinav_repeat.cpp` (and generated fixture table) to the
  p19 branch and, if desired, a small unit test calling owner's
  `InputManager::update(raw, dt)` against the same fixture table.
- Integrator: the only shared-file edits are three registration lines
  (`src/input/CMakeLists.txt`, `tests/input/CMakeLists.txt`,
  `tools/input/run_tests.py`); all other files are new and non-overlapping.
- Evidence/caveats to carry forward: p46 report's quoted sizes/sha256 for
  `analysis/rev/input_vectors.json` and `input_functions.json` do not match the
  blobs on `origin/agent-47/p46` (fixture provenance records observed values;
  p46 owner/integrator should reconcile the report or regenerate artifacts).
- Not covered here: non-repeat UINav cooldown (`0.2s`), analog threshold
  (`0.1`), DS4 mask parity tests, replay determinism harness (agent-43's
  acceptance harness / agent-10's input slice), and console hardware
  verification.
