# p16 - helper agent-20: independent search verification, U10 overflow fix, U11/U18/U19 native rules + a6 parity integration

## Summary

Helper slice for p16 (agent-20) on branch `agent-20/help-p16` based on owner
head `agent-60/p16` @ `5a820621175c23d5402cbf2f92e7d5d2a93b5670`.

1. **Independent verification of owner head 5a82062** (fresh configure +
   Ninja Release build, 505/505 targets compiled): full CTest **162/162
   passed**, including `gameplay.p16_agent45_signed_number` (the earlier
   ctest 161/162 `signed_number` drift is fixed; `python -m unittest
   tests.gameplay.test_p16_agent45_signed_number` = **8 tests OK**). Full
   search conformance matrix re-run independently and PASS:
   p06 oracle 281 vectors, exe probe 128/128, agent-50 40/40+10+12, agent-29
   STRICT 88/88, agent-51 200/200, agent-53 15/15, agent-28 provenance 81/81,
   agent-20 p89 trace fixture, agent-57 audit, agent-52 literal audit,
   agent-46 C02/C09 vectors, generated data check.
2. **Real search-gap closure - U10 `native_can_advance_challenge` overflow
   defect (confirmed against the shipping exe, not just the oracle):** agent-6
   parity found 5 mismatches at `win_count` near `INT_MAX`. I disassembled the
   original `0x144e08170..0x144e08241` and proved the exe does 32-bit
   `inc eax` for `win+1`, signed `cmp eax,1; jl` reject, then sign-extends
   `win+1` and `rounds` to 64-bit and compares the sum against sign-extended
   `required_wins`. The C++ Release build had folded `win + 1 < 1` to `win < 0`
   and wrapped the sum in 32 bits (signed-overflow UB), returning true where
   both the exe and oracle reject. Fixed with explicit `uint32_t` wrap +
   `memcpy` + `long long` sum, added 2 regression tests (edge cases + 1080-case
   can/advance agreement matrix), and verified **1284/1284** parity items PASS
   (previously 1279/1284).
3. **Integrated two outstanding verified helper branches** onto the helper
   branch: `origin/agent-23/help-p16` (`e5ae214`, recovered U11/U18/U19 native
   predicates, 27 oracle vectors + edge tests = **4/4 tests OK**) and
   `origin/agent-6/help-p16` (`c02784e`, independent runtime parity harness,
   now registered in CMake/CTest as `gameplay.p16_agent6_search_parity`).
   Post-integration full CTest: **165/165 passed**.

The earlier agent-20 p89 trace slice (already merged at `c59f5fa`) remains in
place and was re-verified: 2 captures, 2 windows, 2 derived traces, 3
localization pins, 14 unit tests.

## Findings

- **Owner head correctness:** all owner-report claims reproduced on an
  independent host build (`g++ 14.2.0`, CMake 3.31.6, Ninja 1.13.2, Python
  3.12.10, Windows RDP agent-20; PS4 console still PENDING). No regression from
  the signed_number test-only fix; ctest count rose to 165 with the new tests.
- **U10 defect (confirmed):** shipping-exe bytes at `0x144e08212..0x144e08241`:
  `mov eax,[rdi+0x274] / inc eax / cmp eax,1 / jl fail / ... / movsxd rdx,
  [rsi+0xa8] / ... / movsxd rcx,eax / add rcx,rbx / cmp rcx,rdx / jg fail`.
  Pre-fix agent-6 parity mismatches were `u10_can_advance[12..16]` (win_count
  2147483647, 2147483646, 2147483642, plus required_wins=INT_MAX variants)
  where actual=true, expected=false. Post-fix evidence
  `analysis/gameplay/p16_agent6_search_parity_results.json` is `PASS`,
  `total_compared_items=1284`, `mismatch_count=0` (pre-fix evidence at
  `c59f5fa` recorded 5 mismatches; git history retains it).
- **U11/U18/U19 native rules (verified):** agent-23's module provides 1:1
  recovered predicate bodies (`native_soul_endures_recall`
  `0x144d92950 -> HasKeyItem 0x144e2e7e0`; `native_has_escape_special_soul`
  `0x144d91a70` / `IsSoulAcquired 0x144e2ea20`; `native_reward_effect_decision`
  and `native_reward_slot` 10-slot map; `native_notify_fam_defeated_by_skill_item`
  `0x144e2f190` + `native_grant_key_item` `0x144e2e240`). It checks all 27 p06
  U11/U18/U19 vectors (5+16+6) plus edge cases and builds cleanly.
- **Oracle vector generator inconsistency (reported, NOT edited):**
  `tools/gameplay/p06_search_rules_oracle.py:1774` computes vector
  `U19_grant_challenge_gate` with `challenge_mode=False` (`reason=not_found`)
  but stores the vector input with `challenge_mode=True`; calling the oracle
  on that input returns `challenge_gate`. The pinned vectors JSON
  (`sha256 f46131ac...`) and oracle were intentionally left untouched
  (owned/hash-pinned by owner/a52; a23's C++ test pins boolean result and
  asserts the gate separately). Fixing it requires regenerating the vectors
  and refreshing 8 pins (oracle/docs/tests/agent51 extra vectors).
- **Remaining blockers are still explicit and not claimed closed:** U07/C01
  IMC modifier math (agent-52 branch still at merged `3e870fa`, no new push),
  rabbit native assignment/layout generation, C09 packaged FixedSeed activation
  and CRT `rand()` order, C10/U08 targeting collision matrix, C14/U12 BP K2
  summary-only, C04/U05 repeat interactions, C05/U11 battle/drink consumption
  combination (predicates now exposed; grouping/consumption not modeled),
  C06/U18 effect bodies beyond 10-slot map, C08/U19 battle caller wiring,
  C12/U20 Start wrapper ordering, U21 non-en/ja strings, PS4 hardware PENDING.

## Changes

Branch `agent-20/help-p16` commits on top of owner `5a82062`:

- `6992cc5` merge `origin/agent-23/help-p16` (`e5ae214`):
  `src/gameplay/search_native_rules.{h,cpp}` (9,024 B sha256 `9bd8cc2e...`,
  7,847 B sha256 `14114924...`), `tests/gameplay/test_p16_agent23_search_native_rules.cpp`
  (sha256 `28de889d...`), `src/gameplay/CMakeLists.txt` (+13),
  `tests/gameplay/CMakeLists.txt` (+10), `reports/helpers/p16-agent-23.md`.
- `b2f47b8` merge `origin/agent-6/help-p16` (`c02784e`):
  `tests/gameplay/p16_agent6_search_parity_probe.cpp` (877 lines),
  `tools/gameplay/p16_agent6_{search_parity,parity_model,parity_flows}.py`
  (1017/937/498 lines), `analysis/gameplay/p16_agent6_search_parity_results.json`,
  `reports/helpers/p16-agent-6.md`.
- `e8abe70` U10 fix + tests + harness registration:
  - `src/gameplay/search_collection.cpp`: `native_can_advance_challenge`
    now computes wrapped `win_plus_one` via `uint32_t` + `memcpy` (matching
    `native_advance_challenge_rounds`), rejects `<1`, and compares
    `long long` `win_plus_one + rounds` against `required_wins`; comment pins
    the `0x144e08212..0x144e0823f` disassembly. File sha256 `6a7ee7e5...`.
  - `tests/gameplay/test_p16_agent20_search_native_overflow.cpp` (new, sha256
    `c15631a2...`): 2 tests - explicit INT_MAX/INT_MAX-1/INT_MAX-5/INT_MAX-6/
    INT_MIN/rounds-INT_MAX edges and a 1080-case agreement matrix
    (`can_advance == advance.ok`, reasons and no-mutation on rejects).
  - `tests/gameplay/CMakeLists.txt`: registers
    `dg_search_p16_agent20_overflow_tests` (CTest
    `gameplay.p16_agent20_can_advance_overflow`) and CMake target
    `dg_p16_agent6_search_parity_probe` + CTest
    `gameplay.p16_agent6_search_parity` (runs the 1284-item harness).
  - `analysis/gameplay/p16_agent6_search_parity_results.json` regenerated
    post-fix: `result=PASS`, `mismatch_count=0`, `total_compared_items=1284`,
    sha256 `960c7bf2...` (pre-fix: FAIL/5 mismatches).
- `reports/helpers/p16-agent-20.md` (this report).

No scoring/Fam logic, generated search data, pinned oracle/vectors, or other
agents' reports were modified.

## Verification

Commands run from `C:\dgps4-a20\repo` (host Windows; `PATH` includes
`C:\mingw64\bin`, `C:\Program Files\CMake\bin`, `C:\ProgramData\Chocolatey\bin`;
`capstone 5.0.7` installed via pip for optional probe CFG checks):

- Configure/build: `cmake -S . -B build\ninja -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++` then
  `cmake --build build\ninja --parallel 8` -> 505/505 targets.
- Owner-head CTest: `ctest --test-dir build\ninja --output-on-failure -j 8` ->
  `100% tests passed, 0 tests failed out of 162` (including test
  `gameplay.p16_agent45_signed_number`; direct unittest = 8 tests OK).
- Post-integration CTest: `ctest --test-dir build\ninja --output-on-failure
  -j 8` -> `100% tests passed, 0 tests failed out of 165` (12.50 s), including
  new `gameplay.p16_agent20_can_advance_overflow`,
  `gameplay.p16_agent23_search_native_rules`, and
  `gameplay.p16_agent6_search_parity`.
- New tests directly: `build\ninja\bin\dg_search_p16_agent20_overflow_tests.exe`
  -> `Summary: 2/2 tests passed, 0 failed checks`;
  `dg_search_p16_agent23_tests.exe` -> `Summary: 4/4 tests passed, 0 failed
  checks` (27 U11/U18/U19 vectors).
- Exe disassembly: capstone 5.0.7 on
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  at VA `0x144e08170` (section `.text`, file offset `0x4e07770`) confirmed the
  227-byte `CanAdvanceChallenge` body and `inc eax`/`movsxd`/`add rcx,rbx`
  gates at `0x144e08212..0x144e0823f`.
- Parity harness: `python tools\gameplay\p16_agent6_search_parity.py --check
  --probe build\ninja\bin\dg_p16_agent6_search_parity_probe.exe` ->
  `total_items=1284 mismatches=0 RESULT: PASS`; inputs sha256
  `7db13c19cf635c7f587ea08d0ad64a7b5a64d84d75bd56acfd4fdb93d9000ba9`, probe
  output sha256 `20c3e0b45e672634c29c2384b4a0b8ba62d08054f9f8dc4c4d671abccef64521`.
- Search conformance matrix (run independently on owner head and re-run on the
  final branch): `p06_search_rules_oracle.py --check` PASS 281 vectors
  (sha256 `f46131ac...`); `p06_search_rules_probe.py --check --expect-json
  analysis\rev\p06_search_rules_probe.json` 128/128 (exe size 151393064 sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`);
  `p06_agent50_conformance.py --check` 40/40 + 10 + 12, failures=0;
  `p16_agent29_search_conformance.py --harness
  build\ninja\bin\dg_p16_agent29_search_exe_conformance.exe --quiet` PASS STRICT
  88/88, known_open=0; `p16_agent51_search_conformance.py --harness ...
  --extra-vectors analysis\gameplay\p16_agent51_extra_vectors.json` 200/200;
  `p16_agent53_count_drinks_conformance.py --harness ...` 15/15;
  `p16_agent28_search_provenance_probe.py --check` 81/81;
  `p16_agent20_p89_search_trace.py --check` PASS
  (fixture sha256 `bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f`).
- Audits: `gen_search_collection_data.py --check` ok (134,499 B);
  `p16_agent52_literal_audit.py --check` PASS (6 files, 14 raw literals, 0
  violations); `p16_agent57_cleanroom_audit.py --diff` 0 new unclassified
  generic markers, 170 drift items; `p16_agent46_c02_c09_vectors.py --check`
  up to date sha256 `62c2e74e...` (needed fetching `agent-12/help-p41` and
  `agent-2/help-p41` refs); `p16_agent56_gap_audit.py` exit 0, 117 residual
  markers (search 34).
- Python unittests:
  `python -m unittest tests.gameplay.test_p06_search_rules
  tests.gameplay.test_p16_agent20_p89_search_trace
  tests.gameplay.test_p16_agent29_search_conformance
  tests.gameplay.test_p16_agent51_search_conformance
  tests.gameplay.test_p16_agent53_count_drinks_conformance
  tests.gameplay.test_p16_agent45_signed_number
  tests.gameplay.test_p16_agent57_cleanroom_audit
  tests.rev.test_p16_agent28_search_provenance_probe` -> 111 tests OK (2
  skipped).

## Handoff / Next steps

- Owner: merge `agent-20/help-p16` as a whole (or cherry-pick `6992cc5`,
  `b2f47b8`, `e8abe70`) to get the U10 overflow fix, a23 U11/U18/U19 native
  rules, and the registered a6 parity harness. Run full ctest and confirm
  165/165.
- Optional next closure for the only known oracle defect: fix
  `tools/gameplay/p06_search_rules_oracle.py:1774` to pass `{"challenge_mode":
  True}` into `g3`, regenerate `analysis/gameplay/p06_search_rules_vectors.json`
  (expected `U19_grant_challenge_gate.reason = "challenge_gate"`), refresh the 8
  hash pins and agent-23's semantic-only assertion. Not done here to avoid
  editing hash-pinned owner/a52 artifacts.
- U07/C01 IMC modifiers: agent-52 owned; branch `agent-52/help-p16` remains at
  merged `3e870fa`. Merge/verify when delivered; static chat facts (DeadZone
  ctor `0x1444bfe90`, mrv `0x1444cf350`; Scalar ctor `0x1444bffe0`, mrv
  `0x1444cfd40`; Negate ctor `0x1444bff10`, mrv `0x1444cfa60`; SwizzleAxis ctor
  `0x1444c0130`, mrv `0x1444d0830`; LookSettings ctor `0x144d0ea10`, mrv
  `0x144dc2b30`, sensitivity table `[0.2,0.4,0.6,0.8,1.0,1.25,1.5,1.75,2.0,2.5]`)
  are the next probe basis.
- Other blockers remain as listed in Findings; PS4/Orbis hardware runs remain
  console-PENDING (host verification only, no console claim).
