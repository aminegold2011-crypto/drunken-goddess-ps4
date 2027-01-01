# p16-agent-50 — p16 parity host search binding + agent-32 native FAM corpus/pin refresh

## Summary

Helper slice on `agent-50/help-p16` based on owner head `5e517b5`
(`origin/agent-60/p16`, includes agent-1 final recovered search runtime
`b8cf9bf`, agent-34 rules `bbd630f`, agent-32 native FAM cost scaler and
agent-29 Unicorn verification vectors).

1. Regenerated the p16_agent38 Family corpus + pins so the committed synthetic
   golden matches the recovered native-exact `CostScaler` (agent-32), removing
   the 4 stale parity assertions on current head.
2. Bound `p16_agent38_host.cpp::emit_search_flow` to the real merged
   `src/gameplay/search_collection.{h,cpp}` (`dg::gameplay::search`) native
   runtime and emitted a `source=port` trace for `p16_agent38_search_flow`.
   The runner reports 77 records, 76 compared record pairs, 0 mismatches,
   `profile=exact` against the committed synthetic golden.
3. Added `test_search_binding_when_recovered_runtime_is_merged` and verified
   all three host scenarios (`fam`, `scoring`, `search`) pass via the parity
   runner; base tree without `-Isrc` still reports all three `unavailable`.

No changes were made to `src/` runtime logic, owner code, or other agents'
reports.

## Findings

### Stale p16_agent38 FAM corpus after agent-32 native CostScaler

On `4b939a5` agent-32's recovered native-exact `CostScaler` (float32 b/c,
1.0f invalid fallbacks, clamp 700000000) replaced the earlier rounded model
outputs, so the committed synthetic golden and pins no longer matched the
recovered Python model emitter (`tools/parity/p16_agent38_emit.py`):

| Case | Old golden | Regenerated recovered-model output |
|---|---:|---:|
| `fam.cost_scaler` basic | 135 | 134 |
| `fam.cost_scaler` negative_b_fallback | 90 | 89 |
| `fam.cost_scaler` negative_c_fallback | 90 | 100 |
| `fam.cost_scaler` clamp_cap | 600000000 | 700000000 |
| `fam.rule_change_cost` non_combo_third_change | 270 | 269 |
| `fam.rule_change_cost` combo_cached_cost | 45 | 44 |
| `fam.reroll_cost` epoch_match_count2_free1 | 45 | 44 |

Regenerated with `python tools\parity\p16_agent38_emit.py --write-corpus --repo .`:

- `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl`:
  77 records, sha256 `1a1c123c...` -> `0a69921fcd303de60f8296402e74e4c8173ea66846a2435e8f3d3e5fb7b00c96`
- `tools/parity/p16_agent38_manifest.json`: fam entry bytes `11298 -> 11299`,
  sha256 `0a69921f...`; manifest sha256 `873241e2...` -> `7ef15c8e2d7e8143f716655dab1aa3657de9862c19a4605666c662bf928e24d1`
- Search and scoring goldens were unchanged (`p16_agent38_search_flow.jsonl`
  sha256 remains `4e11974a170714ac3c1a6d428a11e9f10771d5348366c34346f7514badeb13ce`).

### Search binding to recovered runtime

`tools/parity/p16_agent38_host.cpp` now detects
`gameplay/search_collection.h` via `__has_include` when compiled with `-Isrc`
(guard `P16_AGENT38_HAVE_SEARCH_COLLECTION`). The `emit_search_flow` binding
calls the real recovered C++ runtime directly for:

- `dg::gameplay::search::NativeLcg32::index/state` — LCG draws for
  `search.lcg` / `search.rng_index` and host pick adapters;
- `native_acquire_soul` + `native_required_coin` — all 7 acquire cases
  (suppressed spawn gate `f0=1.0f`, unique re-acquire, disabled/not-found,
  insufficient coin, coin-changed events and coin scores);
- `native_soul_eligibility` — all 9 eligibility gate cases;
- `native_on_update_alcohol`, `native_reduce_search_count`,
  `native_clear_search_count` — alcohol-derived count, skip-once reduction,
  can-search, force-end and search_count scores;
- `resolve_stool_flow` + `default_catalog()` — all 5 confirm-finish-search
  branches and blocking UI message token;
- `grant_key_item` — key catalog lookup/dedupe/owned+ever state for the
  grant-key cases;
- `check_level_advance` + `advance_level` — 5 advance-condition cases and
  round-start level-up/lost-key stripping.

Where the public runtime API has no value-level entry point, the host uses
deterministic adapters that mirror the committed `tools/gameplay/p06_search_rules_oracle.py`
formulas: pass1 byte select, Fisher-Yates forward swaps, grouped/weighted/slot
pick grouping over `NativeLcg32`, save search-count clamp, speed quantization
(`std::llrint`, ties-to-even), MaxWalkSpeed float math (`300 * 1.10f` ->
`43a50000`), challenge lookup/can-advance/skip-round accounting, plus
caller-side guard flags that the collection API models outside those functions
(progress-null acquire guard, challenge-mode key-grant gate, soul+0x319 lock
flag). These adapter paths are labelled in the host source; they are not
claimed as linked runtime entry points.

### Trace parity

`p16_agent38_runner run --scenario p16_agent38_search_flow` against the bound
host: `status=passed`, `pass=true`, actual `source=port`, 77 records,
76 compared record pairs, 160 numeric fields compared, 3 float fields,
`max_float_delta=0.0`, `mismatches=0`, `profile=exact`. Port trace file sha256
`9358a885b1d2521d75153a1687e7575917670f33bf5b421ce80cd0c5bfb58f43`; it differs
from the golden file hash because the runner compares records semantically
(header fields such as `source`/`provenance`/description are expected to
differ for a port trace, and JSON object key order differs in emitted text).

### Compatibility note for agent-46

The golden's synthetic eligibility cases were emitted before agent-46's
C02/B01/C09 + final-level-shortcut fix to `native_soul_eligibility`. None of
the 9 scenario cases set `challenge_gate`, and the `final_flag_blocked` case
currently denies under the recovered final-level gate; if agent-46 changes
native eligibility ordering/semantics for that case, refresh the synthetic
golden via `p16_agent38_emit.py --write-corpus` (after the oracle update) and
rerun the parity suite.

## Changes

- `tools/parity/p16_agent38_host.cpp`: added `gameplay/search_collection.h`
  guarded include, full `emit_search_flow` binding (native runtime APIs +
  documented host adapters), updated header comment and scenario
  availability/detail string (`agent-1/help-p16 recovered search runtime @
  b8cf9bf`).
- `tests/parity/test_p16_agent38_host.py`: added conditional
  `test_search_binding_when_recovered_runtime_is_merged` (requires recovered
  header markers `native_acquire_soul` and `NativeLcg32`, compiles host with
  `_runtime_sources()` and `-Isrc`, asserts scenario available, runs through
  runner and asserts `source=port`, 0 mismatches, 76 compared pairs).
- `tests/parity/test_p16_agent38_parity.py`: updated FAM golden/manifest
  sha256 pins and native-exact FAM cost/change/reroll assertions
  (134/89/100/700000000, 269/44, 44).
- `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl`: regenerated
  from recovered model emitter (agent-32 native CostScaler values).
- `tools/parity/p16_agent38_manifest.json`: regenerated fam bytes/sha pins.
- `reports/helpers/p16-agent-50.md`: this report.

## Verification

Commands run from `C:\dgps4-a50\repo` on base `5e517b5` + working changes:

1. Corpus regeneration determinism:
   `python tools\parity\p16_agent38_emit.py --write-corpus --repo .`
   then `test_write_corpus_regenerates_committed_files_byte_for_byte` -> ok.
2. Standalone bound compile (g++ 14.2.0, `C:\mingw64\bin\g++.exe`):
   `g++ -std=c++17 -O2 -Wall -Wextra -Itools/parity -Isrc tools/parity/p16_agent38_host.cpp src/gameplay/search_collection.cpp src/gameplay/scoring_recovered.cpp src/gameplay/fam_skill_runtime.cpp src/gameplay/data/json.cpp -o <tmp>\host_search.exe`
   -> exit 0, no warnings. `--p16-list-scenarios` reports all 3 `available`
   including `p16_agent38_search_flow  available  bound to gameplay/search_collection.h (agent-1/help-p16 recovered search runtime @ b8cf9bf)`.
3. Runner:
   `python -m tools.parity.p16_agent38_runner run-all --host-binary <tmp>\host_search.exe --json`
   -> exit 0, `status=passed`, counts `{passed:3, failed:0, blocked:0}`:
   fam 76 pairs / 0 mismatches; scoring 168 pairs / 0 mismatches;
   search 76 pairs / 0 mismatches.
   Single search run: actual records 77, compared 76, numeric fields 160,
   float fields 3, `max_float_delta=0.0`, `mismatches=0`, golden records 77.
4. Base compile without `-Isrc`:
   `g++ -std=c++17 -O2 -Wall -Wextra -Itools/parity tools/parity/p16_agent38_host.cpp -o <tmp>\host_base.exe`
   -> exit 0; `--p16-list-scenarios` reports all 3 `unavailable` (search
   detail mentions `agent-1/help-p16`); `--p16-emit p16_agent38_search_flow`
   -> exit 3 with `UNAVAILABLE scenario=p16_agent38_search_flow: ...`, no
   output file written.
5. Parity suite:
   `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_runner tests.parity.test_p16_agent38_host -v`
   -> `Ran 37 tests in 87.368s` / `OK` (exit 0), including all 7 host tests
   (contract/unavailable CLI, writer selftest, scoring binding, fam binding,
   new search binding, probe/blocked).

## Handoff / Next steps

- Branch `agent-50/help-p16` is ready on base `5e517b5`; merge it into
  `agent-60/p16` (touches only parity host/test/goldens/manifest + report).
- Owner: after merging agent-46's upcoming `native_soul_eligibility` fix,
  rerun the parity trio; if any eligibility golden outcome changes, update
  the oracle/emitter and regenerate corpus + pins with
  `python tools\parity\p16_agent38_emit.py --write-corpus --repo .`.
- No remaining blockers for this slice; real-exe verification of the
  host-adapter helpers (pass1/fisher/grouped/weighted/slot/challenge/speed)
  remains with owner runtime/conformance work (agent-29 vectors cover the
  native eligibility/acquisition/count APIs).
