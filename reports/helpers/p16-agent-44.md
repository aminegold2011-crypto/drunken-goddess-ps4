# p16 — Agent-44 independent verification of owner head `8204932`

## Summary

Independent verification of owner `agent-60/p16` head
`82049320af660877495aec987cf447d9341f760f` (merge of agent-12 FAM session
adapter `1f5b02e` on top of owner wiring `eed9761` and agent-46
`4ee7e6f`/`fd9d638`). Confirmed on a fresh clean g++ Release build that every
requested gate passes:

- `p07_validate --exe`: OVERALL PASS (414/414 vectors, 106/106 constants,
  81/81 fingerprints + 14/14 data checks, shipping exe SHA-256 confirmed).
- Generators: scoring recovered data, search collection data, and agent-12
  FAM level-deck include all up to date (`--check` / check mode).
- Agent-5 scoring conformance: PASS 486/486 (414 p07 + 72 extra), 0 parse
  errors.
- Agent-29 strict real-exe search conformance: PASS (STRICT), 73/73 matched,
  0 known-open, 0 unexpected, 15 skipped_no_api (count API).
- Agent-51 search conformance: PASS 200/200 (160 extra + 40 native), 0 failed.
- Parity trio: 37 tests OK (`test_p16_agent38_host`,
  `test_p16_agent38_parity`, `test_p16_agent38_runner`).
- Full clean build ctest: 152/152 passed (36.80 s).

No p16 code changes were needed from this verification. Helper branch adds
only this report on base `8204932`.

## Findings

- Owner head `8204932` contains the complete agent-46 C02/B01 eligibility gate
  plus C09/B03 FixedSeed source, owner `eed9761` agent-29 adapter wiring and
  agent-51 extra-vector refresh, and agent-12 recovered-Fam session adapter.
- The agent-29 adapter in `eed9761` is functionally complete for the agent-29
  vector schema: `final_level_gate` maps to `final_gate` and native
  `native_soul_eligibility` falls back to `grant_key_items_num = final_gate
  ? 1 : 0`; `required_flag_key` maps to `required_flag` which covers the
  `required_tip_id != 0 || required_flag` gate; `unlocked_drinks` maps
  `enabled`/`special`/`draw_only` into `NativeDrinkElement` (nulls /
  non-objects become `present=false`). Strict run observes 73/73 matches.
- All 414 p07 scoring vectors, 72 agent-5 edge vectors, 49 runtime-checked
  agent-29 eligibility/required-coin vectors (15 count vectors are
  `skipped_no_api`), 200 agent-51 vectors, and 37 parity tests pass without
  skipped failures on this host.
- One transient non-p16 host test failure was observed: during the first full
  `ctest` invoked concurrently with other verification processes,
  `dg_ps4_probe_tests` (test #141) failed (151/152). It passed standalone
  twice (`55 checks, 0 failures`), passed 5/5 consecutive direct runs, and the
  subsequent full `ctest` run passed 152/152. No p16 test failed at any point.
- MSVC build/test matrix and final clean-room audit are owned by agent-40 and
  agent-56; PS4 console execution remains pending Linux/PS4 CI and hardware
  evidence (not claimed here).

## Changes

- Added only `reports/helpers/p16-agent-44.md` (this verification report) on
  branch `agent-44/help-p16`, based on
  `82049320af660877495aec987cf447d9341f760f`.
- No runtime, tool, test, generated data, or other agents' files were modified
  by the delivered helper branch. An exploratory local adapter-hardening
  patch was discarded after confirming owner `eed9761` already provides the
  equivalent mappings and passes strict 73/73.

## Verification

Environment: Windows RDP `dgps4-a44`; g++ 14.2.0 (x86_64-posix-seh-rev2,
MinGW-Builds), CMake 3.31.6, Ninja 1.13.2, Python 3.12.10. Clean configure and
full Release build (`cmake -S . -B build-owner -G Ninja
-DCMAKE_BUILD_TYPE=Release && cmake --build build-owner`) completed 484/484
steps with exit 0 (`ninja: no work to do` on re-check).

Exact commands and outputs:

1. `python tools\gameplay\p07_validate.py --exe`

   ```text
   [data]     hashes 5/5 PASS
   [vectors]  414/414 PASS units=30
   [dossier]  items 30/30 resolved=15 partial=15 blocked=0 referenced_vectors=414 PASS
   [constants] 106/106 PASS
   [exe]      sha256/size + image_base + fingerprints 81/81 + data_checks 14/14 PASS
              sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
   OVERALL PASS
   ```

2. Generator checks:

   - `python tools\gameplay\gen_scoring_recovered_data.py --check`:
     `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`
   - `python tools\gameplay\gen_search_collection_data.py --check`:
     `ok: src\gameplay\search_collection_data.inc is up to date (133995 bytes)`
   - `python tools\gameplay\gen_p16_agent12_fam_levels.py` (default check
     mode):
     `ok src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981 sha256=212139ac433780def9302e0d1af679520a976bdfbadb710439ae64f2177cee0a`
     with `levels=5 items=51 combos=30 random_pair_combos=3
     dossier_defaults=9`.

3. `python tools\gameplay\p16_agent5_scoring_conformance.py --harness
   build-owner\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors
   analysis\gameplay\p16_agent5_extra_vectors.json`

   ```text
   [harness] exit=0 records=486 parse_errors=0
   [compare:p07_414] total=414 passed=414 failed=0 missing=0 extra=0 float_near_miss=0
   [compare:p07_414] PASS 414/414 exact expected conformance
   [compare:extra] total=72 passed=72 failed=0 missing=0 extra=0 float_near_miss=0
   [compare:extra] PASS 72/72 exact expected conformance
   [result] PASS
   ```

4. `python tools\gameplay\p16_agent29_search_conformance.py --harness
   build-owner\bin\dg_p16_agent29_search_exe_conformance.exe` (strict mode, no
   `--allow-known-open`):

   ```text
   [provenance] ok=True vectors_sha256=695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a probe_sha256=fdf0ca2b2a7fe5c50d7d6e900e4e0c913128d62a198a6ccbd18b2077dfceb589
   [provenance] vectors=88 passed=88 anchors=40/40 p06_oracle=65 match/8 divergence
   [compare] compared=73 matched=73 (stub_coincidence=0) known_open=0 unexpected=0 parse_errors=0 skipped_no_api=15
   [result] PASS (STRICT)
   ```

5. `python tools\gameplay\p16_agent51_search_conformance.py --harness
   build-owner\bin\dg_p16_agent51_search_conformance.exe --extra-vectors
   analysis\gameplay\p16_agent51_extra_vectors.json`

   ```text
   [PASS] harness: {"by_group": {"acquire": {"fail": 0, "pass": 45}, "build": {"fail": 0, "pass": 10}, "can_resume_from_save": {"fail": 0, "pass": 10}, "clear_search_count": {"fail": 0, "pass": 8}, "draw": {"fail": 0, "pass": 37}, "eligibility": {"fail": 0, "pass": 43}, "on_update_alcohol": {"fail": 0, "pass": 18}, "reduce_search_count": {"fail": 0, "pass": 10}, "required_coin": {"fail": 0, "pass": 19}}, "by_origin": {"extra_agent51": {"fail": 0, "pass": 160}, "native_agent50": {"fail": 0, "pass": 40}}, "failed": 0, "passed": 200, "total": 200}
   RESULT: PASS
   ```

   Additional Python unit tests:
   `python -m unittest tests.gameplay.test_p16_agent29_search_conformance
   tests.gameplay.test_p16_agent51_search_conformance` -> `Ran 18 tests in
   9.189s OK`.

6. Parity trio: `python -m unittest tests.parity.test_p16_agent38_host
   tests.parity.test_p16_agent38_parity
   tests.parity.test_p16_agent38_runner` -> `Ran 37 tests in 78.148s OK`.

7. Full ctest: `ctest --test-dir build-owner --output-on-failure` ->
   `100% tests passed, 0 tests failed out of 152` in 36.80 s. (Initial
   concurrent run: 151/152 with transient `dg_ps4_probe_tests` #141 failure;
   isolated rerun `55 checks, 0 failures`; 5 consecutive direct runs all
   `55 checks, 0 failures`; final full rerun 152/152.)

## Handoff / Next steps

- Owner can use this report as independent verification of `8204932`; the
  helper branch is report-only and has no source changes to merge.
- Remaining p16 work is in other disjoint slices: B02 level-data/draw_souls
  placement (agent-39/agent-2), catalog-side p06 rules (agent-17), U09 count
  vectors (agent-53), input modifiers (agent-10), p07 blockers B_BOARD_DURATION
  (agent-25), B_SIGNED_ASNUMBER (agent-45), and legacy scoring rebind
  (reassigned from agent-24; agent-44 confirmed only verification scope).
- MSVC matrix (agent-40), final clean-room/gap audit (agent-56), and PS4
  console runtime/CI evidence remain separate gates.
