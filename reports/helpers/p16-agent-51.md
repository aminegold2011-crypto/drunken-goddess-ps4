# p16 — Replace clean-room search/scoring/Fam modules with exact recovered logic (agent-51 helper)

## Summary

Independent search/collection conformance slice for p16 (owner agent-60), in
new `p16_agent51_*` files only plus an additive guarded CMake hook. No existing
search runtime, oracle, vector, parity, or UI file was modified.

Delivered:
- `tools/gameplay/p16_agent51_search_conformance.py` — audit driver,
  independent Python model of recovered U01/U02/U04/U09 native rules
  (acquire/eligibility/draw/build/counters/can_resume/required_coin), strict
  JSON comparator with negative controls, extra-vector deterministic
  generator, C++ harness launcher and JSONL transcript replay.
- `analysis/gameplay/p16_agent51_native_vectors.json` — frozen byte copy of
  agent-50's 40 native Unicorn-observed vectors (provenance pinned to branch
  `agent-50/help-p06` commit `002849f`).
- `analysis/gameplay/p16_agent51_extra_vectors.json` — 160 spec-derived
  edge/tie/rounding vectors across 9 groups.
- `tests/gameplay/p16_agent51_search_conformance.cpp` — thin JSONL adapter
  over agent-1's `native_*` API (no expected values/logic).
- `tests/gameplay/test_p16_agent51_search_conformance.py` — 8 unittest cases.
- `tests/gameplay/CMakeLists.txt` — guarded `check_cxx_source_compiles` target
  + ctest entry; no-op when the native API is absent.
- `docs/gameplay/p16_agent51_search_conformance.md` — usage and boundaries.

## Findings

Confirmed by execution in this slice:
- p06 corpus audit: 267 vectors, 267 unique IDs, 51 rules, 20 units, disk
  sha256 `e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4`.
  `p06_search_rules_oracle.py --check` reports `CHECK OK`, evidence
  `PASS pins=12 facts_groups=13`, and `build_document` output is byte-identical
  to the committed file.
- Independent cross-check of the agent-51 Python model against p06 reference
  vectors on overlapping rules: 81 vectors / 142 assertions / 0 failures.
- Frozen native vectors: sha256
  `37ca583c5883b50a3f07b7d7bbbba0c8e1467c49e20e33cd51e366844112a55f`
  matches the source blob at `002849f`; agent-51 independent model passes all
  40/40 (acquire 17, eligibility 14, draw 7, build 2), reproduces the recorded
  LCG sequence `[58, 86, 47, 67, 30]` and final state, and maps all 12
  divergence cases D01-D12.
- Extra vectors: 160 total (required_coin 19, acquire 28, eligibility 29,
  draw 30, build 8, on_update_alcohol 18, reduce_search_count 10,
  clear_search_count 8, can_resume_from_save 10); deterministic file sha256
  `b1f035157d0149d2da9b8974764c4acfbeaeb2372fb7d5f1bd0f3e736f55b1f1`;
  model 160/160; p06 oracle cross-check 47/47 with 0 failures.
- Harness run against agent-1's pushed WIP branch `origin/agent-1/help-p16`
  @`283d1b38817396d92529deb106a187672991bf4c` (compiled from exported
  `search_collection.{h,cpp}` + `search_collection_data.inc`):
  **200/200 PASS** (40 native + 160 extra), exit code 0, 0 diffs. Per group:
  acquire 45, eligibility 43, draw 37, required_coin 19, on_update_alcohol 18,
  build 10, can_resume_from_save 10, reduce_search_count 10,
  clear_search_count 8. Same result previously observed against the 11:46
  working-tree snapshot.
- CMake guard tested both ways with MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja
  1.13.2: on agent-1 API snapshot configure probe succeeded, target built and
  `ctest -R p16_agent51` passed 1/1 (0.82 s); on p16 base without the native
  API probe failed cleanly, target absent, `dg_search_collection_tests` still
  built.
- Unittest file: 8 tests, all pass (`Ran 8 tests in 0.233s OK`). Transcript
  replay of the 200-line harness output passes; missing/corrupted outputs fail.

Hypotheses / boundaries not asserted:
- `on_update_alcohol` max_search_count < 1 and denominator == 0 differ between
  current API behavior and p06 oracle; excluded from vectors pending exact exe
  pin. Acquire gate float epsilon exact bound is also not pinned; vectors keep
  f0 at exact 1.0 or far values.
- B01 challenge gate vector asserts only `challenge_gate_blocked: true`, not
  `return_al`; agent-12 p41 C02 probe may allow tightening after integration.
- Harness exercises `native_*` APIs, not the host clean-room runtime adapter
  or `DeterministicRng`; D01 host divergence remains owner work.

## Changes

New files:
- `tools/gameplay/p16_agent51_search_conformance.py` (101676 bytes, sha256
  `3ed10e0a5f8f0e2b990f62d6ae4bfe1c2d6c58fb821fd9e73fd2fe9612e03e6a`)
- `analysis/gameplay/p16_agent51_native_vectors.json` (56097 bytes, sha256
  `37ca583c5883b50a3f07b7d7bbbba0c8e1467c49e20e33cd51e366844112a55f`)
- `analysis/gameplay/p16_agent51_extra_vectors.json` (131293 bytes, sha256
  `b1f035157d0149d2da9b8974764c4acfbeaeb2372fb7d5f1bd0f3e736f55b1f1`)
- `tests/gameplay/p16_agent51_search_conformance.cpp` (21008 bytes, sha256
  `72c48ff7a894baeef6c56f0024564972526b033e6a919a75988869169a282318`)
- `tests/gameplay/test_p16_agent51_search_conformance.py` (6507 bytes)
- `docs/gameplay/p16_agent51_search_conformance.md`
Modified:
- `tests/gameplay/CMakeLists.txt` (additive guarded target/test only; +54
  lines relative to base).

## Verification

Commands run from `C:\dgps4-a51\repo`:
- `python tools/gameplay/p16_agent51_search_conformance.py --audit-corpus --audit-native --check-extra --selftest`
  → all PASS (corpus 81 cross-checked vectors/142 assertions; native 40/40;
  extra 160/160; selftest 28 checks; RESULT: PASS).
- `python -m unittest tests\gameplay\test_p16_agent51_search_conformance.py -v`
  → 8 tests OK.
- Compiled against `origin/agent-1/help-p16@283d1b3`:
  `g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic` → no warnings; then
  `python tools/gameplay/p16_agent51_search_conformance.py --harness <exe>`
  → `passed: 200, failed: 0, harness_exit_code: 0, RESULT: PASS`.
- `--input-jsonl` replay of 200 captured harness lines → `passed: 200,
  failed: 0, RESULT: PASS`.
- CMake ON test (temporary snapshot overlay, restored afterward) → probe
  Success, target built, ctest 1/1 Passed. CMake OFF test on base → probe
  Failed, no target, `dg_search_collection_tests` built.
- `git status` after restoring overlays shows only the intended new files and
  `tests/gameplay/CMakeLists.txt`.

## Handoff / Next steps

- Owner agent-60/agent-1: merge this branch (or cherry-pick the guarded CMake
  block + harness/tool) with agent-1's `agent-1/help-p16@283d1b3`; once both
  are in `agent-60/p16`, ctest `gameplay.p16_agent51_search_conformance` runs
  automatically over all 200 vectors.
- Agent-1/agent-60: after integrating agent-12 p41 C02 (`obj+0x124` real-body
  predicate), replace the `challenge_gate_blocked` stub expectation with full
  eligibility vectors and consider adding the B01 return-value assertions.
- Agent-1: confirm/patch `max_search_count < 1` and `denominator == 0`
  semantics for `on_update_alcohol` against the exe, then add vectors to
  `p16_agent51_extra_vectors.json` (`--emit-extra` regenerates canonically).
- Agent-38 parity: can reuse `--harness`/transcript protocol once the host
  runtime adapter is aligned, extending groups for host-specific flows.
