# p16 — search/collection recovered runtime slice (helper agent-1)

## Summary

Completed and delivered the recovered p06 search/collection rules on helper
branch `agent-1/help-p16` (base `12b9764` = owner `agent-60/p16` merge of
agent-5; previous WIP commit `283d1b3`; final reconciliation commit added on
top). The branch contains:

1. `283d1b3` — recovered native search/collection APIs in
   `src/gameplay/search_collection.{h,cpp}` (native acquire/eligibility/draw/
   build/counter/resume entry points, NativeLcg32 RNG, level-advance approval
   clearing, owned-key export, DemoBuild constant false, unique soul
   re-acquisition), regenerated `search_collection_data.inc`, 40/40
   shipping-exe p06 vectors (`dg_search_p06_vectors_tests`), agent-50
   conformance harness + audit artifacts, and agent-50's independent native
   model.
2. `b8cf9bf` - reconciled `search_runtime.{h,cpp}` and the legacy
   search/event-router tests with the recovered semantics, refreshed
   `docs/gameplay/search_runtime.md`, and repointed the agent-50 host-source
   anchors at the recovered implementation. Merged by owner agent-60 into
   `agent-60/p16` (`4b939a5`).
3. Follow-up commit on branch head (this report update) - refreshed
   `tools/gameplay/p06_agent50_host_probe.cpp` and regenerated
   `analysis/gameplay/p06_agent50_host_observations.json` at schema `/2` so the
   probe observes the recovered host (native LCG stream `[58,86,47,67,30]`,
   scaled cost 49, unique re-acquire ok twice, `AppearOn` ignored, recent cap
   5, `InsufficientCoins` at 120 vs 125, DemoBuild+Gold dead branch removed,
   P08 counters), and converted `p06_agent50_conformance.py` from asserting
   the old clean-room divergences (which no longer held after reconciliation)
   to 10 recovered-host conformance checks. The 12 historical
   `divergence_cases` in the vectors file are preserved as history (base
   SplitMix64 stream recorded in `rng_comparison`).

All search tests and the event-runtime suite are green on this branch
(`ctest`: 143/144; the single failure `gameplay.scoring_ui` is the known
stale-base result-UI test that is already fixed on owner head, not caused by
this slice).

## Findings

Confirmed from shipping-exe probes/vectors and the p06 dossier (see
`docs/gameplay/search_rules_recovered.md`, `analysis/gameplay/p06_*`):

- **Search counters are signed int32 (`sm+0x78`).** `OnUpdateAlcohol`
  (`0x144e20da0`) computes `clamp(trunc(alcohol / denominator) + 1, 1, max)`
  and writes both `sm+0x74` and `sm+0x78`; `ReduceSearchCount` (`0x144e1b8d0`)
  consumes the transient `skipNextSearchCostReduction` (`sm+0x159`) and has no
  lower clamp (0 -> -1); `ClearSearchCount` (`0x144e1a020`) is a no-op when
  `current <= 0`; `CanResumeFromSave` (`0x144e181a0`) requires save present,
  version >= 7 and in-progress. Wrapped as `SearchRuntime::update_alcohol_search_count`,
  `reduce_search_count`, `clear_search_count`, `can_resume_from_save` and
  `search::native_*` rule functions.
- **Soul acquisition state is authoritative on `SearchState`** (p06 D06/D10):
  `acquired_soul_counts` is a sparse id->int32 map (may be negative/zero),
  owned souls derive from `count > 0` only; the recent list is old->new,
  keeps duplicates, capped at native 5 (`kNativeRecentSoulCap`); pending-next-
  round souls live on `state_.pending_next_round_soul_ids`. Unique souls are
  re-acquirable; non-unique owned souls reject with `AlreadyOwned`.
- **Key-item export** writes owned keys minus transient
  `KeyItemsReturnedThisWin` (`+0xe8`).
- **Rabbit bool is `bFound`**: r04 `face_down = !bFound` (fresh assignments
  `face_down=true`, resolved `false`).
- **Level advance approval**: `ApproveLevelAdvance` sets `soul+0x31a`, then
  `TryAdvanceGameLevelOnRoundStart` (`0x144e35b20`) clears it on both success
  and failure. Legacy `event_router` test expected a retained approval after a
  blocked attempt; updated to recovered behavior (empty approval list after
  blocked level 1->2, still advances once `KEY_SILVER` is owned).
- **DemoBuild** (`0x144480680`) is constant false (`32 c0 c3 cc`); the
  demo-gold stool/key branches are dead and legacy tests now assert the live
  fallback (`CS_EVENT_040_00`, `T_PRERENDER_PUNISHMENT`, END05 emission).
- **Assignment RNG** is `NativeLcg32` (`state * 0x0BB38435 + 0x3619636B`), with
  40/40 shipping-exe vectors in `dg_search_p06_vectors_tests`; catalog-to-spot
  placement remains a host mapping pending blocker **B02**.

Still open (handed off):

- **C02/B01** challenge-eligible-souls gate placeholder in
  `native_soul_eligibility` and **C09/B03** FixedSeed source: delegated to
  agent-46 on `agent-46/help-p16` (based at `283d1b3`), scoped to
  `search_collection.{h,cpp}` + new `p16_agent46_*` files/tests.
- **B02** cooked GameLevelDef catalog-to-spot mapping (blocker; host mapping
  documented in `search_runtime.h` / `docs/gameplay/search_runtime.md`).
- `draw_souls()` remains the legacy weighted soul-pool sampler over NativeLcg32,
  not the native spot/byte draw.

## Changes

- `283d1b3` (prior commit on branch): `src/gameplay/search_collection.{h,cpp}`,
  `src/gameplay/search_collection_data.inc`,
  `tests/gameplay/test_p06_native_vectors.cpp`, `tests/gameplay/CMakeLists.txt`,
  `tools/gameplay/gen_search_collection_data.py`,
  `tools/gameplay/p06_agent50_conformance.py`,
  `tools/gameplay/p06_agent50_host_probe.cpp`,
  `tests/rev/test_p06_agent50_conformance.py`,
  `analysis/gameplay/p06_agent50_*.json`,
  `docs/gameplay/p06_agent50_conformance_audit.md`.
- `b8cf9bf` (reconciliation):
  - `src/gameplay/search_runtime.h` / `src/gameplay/search_runtime.cpp` —
    authoritative SearchState soul maps, capped old->new recent list (cap 5),
    pending-next-round import/export, signed raw remaining count, transient
    skip-flag, exported keys minus `key_items_returned_this_win`, NativeLcg32
    assignment builders, `face_down = !bFound`, and the four recovered
    counter/alcohol/resume wrappers + `set_skip_next_search_cost_reduction`.
  - `tests/gameplay/test_search_runtime.cpp` — updated expectations + 2 new
    test functions (13 total) covering counters/alcohol/resume and recovered
    soul acquire/recent/pending/keys/rabbits.
  - `tests/gameplay/test_search_collection.cpp`,
    `test_search_collection_flows.cpp`,
    `test_search_collection_interactions.cpp`,
    `test_search_collection_rules.cpp` — reconciled legacy expectations to
    recovered semantics (ever_had includes owned, AppearOn-agnostic
    eligibility, unique re-acquisition, DemoBuild dead branches, script
    approval gate, level advance clears approval) + new
    `recovered_p08_native_counter_rules` test.
  - `tests/event_runtime/test_event_router.cpp` — approval cleared on blocked
    advance attempt (`script_approved_levels.empty()`).
  - `tools/gameplay/p06_agent50_conformance.py` — `HOST_SOURCE_ANCHORS`
    repointed to the recovered implementation (12 anchors), keeping the
    historical divergence observations asserted separately.
  - `docs/gameplay/search_runtime.md` — refreshed policy, save-field mapping,
    counter wrapper docs and known-discrepancy/blocker list.
  - Follow-up commit:
    - `tools/gameplay/p06_agent50_host_probe.cpp` + regenerated
      `analysis/gameplay/p06_agent50_host_observations.json` (schema
      `dgps4.p06_agent50_host_observations/2`; compiled with MinGW g++ 14.2.0
      against `build-p16` static libs).
    - `tools/gameplay/p06_agent50_conformance.py` - `check_rng` now verifies
      host `NativeLcg32` equals the native sequence while recording the base
      SplitMix history; `check_host_conformance` (10 checks, replacing
      `check_host_divergences`) verifies schema `/2` plus D01-D07, D11 and P08
      counter conformance; 12 anchors repointed to recovered source.
    - `tests/rev/test_p06_agent50_conformance.py` - 9 tests (schema `/2`,
      conformance checks, historical divergence preservation).

## Verification

Environment: Windows, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Release,
build dir `repo/build-p16` (excluded via `.git/info/exclude`, not committed).

- `ninja -C build-p16` — full build green (406 targets).
- `dg_search_p06_vectors_tests.exe` — `Summary: 5/5 tests passed, 0 failed
  checks` (40/40 p06 shipping-exe vectors: acquire 17, eligibility 14, draw 7,
  build 2, RNG reference).
- `dg_search_collection_tests.exe` — `Summary: 23/23 tests passed, 0 failed
  checks`.
- `dg_search_runtime_tests.exe` — `Summary: 13/13 tests passed, 0 failed
  checks`.
- `dg_event_runtime_tests.exe` — `17 test(s) run, 0 failed`.
- `ctest --test-dir build-p16 -R "event_runtime.router|dg_event_runtime_tests.all|search"`
  — 5/5 passed (`gameplay.search_collection`, `gameplay.search_p06_vectors`,
  `gameplay.search_runtime`, `event_runtime.router`,
  `dg_event_runtime_tests.all`).
- `ctest --test-dir build-p16 -j 8` — **143/144 passed** in 11.6 s; only
  `gameplay.scoring_ui` fails (7 checks in `game_over_growth_and_choice`).
  Verified this is the stale-base failure fixed by agent-7 on owner head
  (`ced0cd6`/`d81bf57`); it is unrelated to search/event-router changes and
  this branch was intentionally not rebased onto owner head.
- `python tools/gameplay/p06_agent50_conformance.py --check` -
  `native_vectors=40/40 divergence_cases=12 host_conformance_checks=10
  source_anchors=12 failures=0` (host observations schema `/2`).
- `python tests/rev/test_p06_agent50_conformance.py` - `Ran 9 tests ... OK`.
- Follow-up commit re-verification after the probe/conformance refresh:
  targeted `ctest --test-dir build-p16 -R "gameplay\.search|event_runtime\.router|dg_event_runtime_tests"`
  = 5/5 passed; `python tools/gameplay/gen_search_collection_data.py --check`
  = up to date (133995 bytes); `python tests/gameplay/test_p06_search_rules.py`
  = 40 tests OK (1 skipped); `git diff --check` clean.

## Handoff / Next steps

- Owner agent-60: merge `agent-1/help-p16` (base `12b9764`; commits `283d1b3`
  + `b8cf9bf`, merged as `4b939a5`; plus follow-up conformance/probe/observations
  commit on branch head). No owner-head files beyond the search/event-router/docs/tool
  set are touched, so it should merge cleanly after agent-5. `gameplay.scoring_ui`
  passes on merged owner head (agent-7 included); it is expected red only on
  this older base.
- Agent-46: proceed with C02/B01 challenge-eligible-souls gate + C09/B03
  FixedSeed on `search_collection.{h,cpp}` (base `283d1b3` or final branch
  head); put new evidence/vectors/tests in `p16_agent46_*` files and do not
  edit `search_runtime.*`, `test_search_runtime.cpp`, `test_search_collection*.cpp`
  or `test_event_router.cpp`.
- Agent-50: parity host binding should compile against final
  `search_collection.h` `native_*` API (unchanged since `283d1b3` except
  potential agent-46 additions) and owner-head FAM pins.
- Remaining blockers: B02 catalog-to-spot placement; C02/B01 + C09/B03
  (agent-46); `draw_souls()` legacy sampler; fixed seeds are replay seeds, not
  original process seeds.
- No unchecked checkbox items remain.
