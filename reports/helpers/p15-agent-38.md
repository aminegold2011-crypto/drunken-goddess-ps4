# p15 helper report — independent C++ bar-rule vector parity + bar state machine simulator/validator verification (agent-38)

## Summary

Read-only independent verification slice assigned by owner agent-20 in `#p15`:
verify the production C++ bar-rule model functions on top of `origin/agent-20/p15`
at commit `edf747b46cec102fd370f1b6317740291dd8def6` (`p15 WIP checkpoint:
recovered bar rules model functions + tests`) against
`analysis/gameplay/bar_rule_vectors.json` (442 vectors / 64 functions), and run
the p05 bar state machine validator/simulator/trace tests.

**Result: PASS — no mismatch found.**
- C++ `bar_rules_p04_vector_parity`: 442/442 vectors checked across 64 distinct
  model functions, 0 failures (full `dg_bar_rules_tests`: 19/19 tests passed,
  0 failed checks).
- Independent Python re-execution of `bar_rule_model.py` on all 442 vector
  inputs: 442/442 match the committed expected outputs, 0 mismatches.
- p05 state machine validator: `checks=870 failures=0 transitions=42
  vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` then `PASS`.
- p05 trace simulator standalone: `vectors=46 failures=0`.
- `tests/gameplay/test_bar_state_machine.py`: 32 tests OK.
- No source or test files were edited by this helper (owner split: report only).

## Findings

### 1. C++ vector parity (442 cases / 64 functions)

- `tests/test_bar_rule_vectors.cpp` (21,367 bytes, sha256
  `39e92d53471829ef8894350e7c84e53bb3c63faf0b77285520b5f1253dc4dfb0`) loads
  `DG_BAR_RULE_VECTORS_PATH` = `analysis/gameplay/bar_rule_vectors.json`, asserts
  schema `dgps4.rev.bar_rules_vectors.merged/1`, asserts `cases.size() == 442`,
  asserts `checked == 442`, asserts `functions.size() == 64`, and asserts
  `failure_count() == 0` (`test_bar_rule_vectors.cpp:527-580`).
- The dispatcher (`test_bar_rule_vectors.cpp:194-522`) calls the production C++
  functions declared in `src/gameplay/bar_rules.h` and implemented in
  `src/gameplay/bar_rules.cpp` (new p04 functions at `bar_rules.cpp:914-1385`);
  it is not a re-implementation of the model inside the test.
- Numeric comparison is absolute tolerance `1e-6` (`json_equal`,
  `test_bar_rule_vectors.cpp:113-122`), matching p04's `values_equal` policy;
  booleans, strings, arrays and objects are compared exactly.
- Vector inputs include boundary/edge branches, e.g. `state_from_percent`
  W015-W020 around 0.2/0.6, `base_alcohol_max` cap/negative sums W146-W151,
  `calc_level_for_xp` level boundaries W172-W177, `gauge_reset` W077-W082,
  `selector_chance` clamp cases W055-W060, `overkill_cost` absent-row/overkill
  W154-W159, and `trick_gate_reason` W127-W145 partial gate dicts.
- Other relevant C++ suites on the same build pass: `dg_bar_runtime_tests`
  7/7 and `dg_gameplay_session_tests` 28/28.

### 2. Independent vector/model consistency and coverage

- Re-executing every vector's `fn(*args)` against `tools/gameplay/bar_rule_model.py`
  gives 442/442 matching `expect` values (0 mismatches). The committed merged
  vector file is reproducible/up to date:
  `verify_bar_rules_recovered.py --check` reports `analysis/gameplay/bar_rule_vectors.json`
  (119,659 bytes, sha256 `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`)
  and `analysis/gameplay/bar_rules_recovered.json` (112,216 bytes, sha256
  `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`)
  up to date.
- Coverage cross-check against `tools/gameplay/bar_rules_units.json`: all 57
  model functions listed across U01-U24 are represented in the 442 vectors
  (either directly or via production alias `_percent_value` -> `percent_value`,
  `_rank_need` -> `rank_requirement_need`), plus 7 extra SKILL functions
  (`percent_roll_success`, `confusion_success_percent`, `breakthrough_check_count`,
  `breakthrough_chance_percent`, `cool_off_player_delta`, `cool_off_max_delta`,
  `check_bonus_chance_percent`) = 64 distinct vector function names. Zero
  unit-listed model functions are missing vectors.
- Units with zero vectors are exactly U02 (blocked), U03 (partial, no model
  functions), U10 (blocked), U16 (blocked), U17 (blocked) — consistent with p04's
  6 resolved / 14 partial / 4 blocked split. Resolved units U01/U11/U13/U15/U22/U23
  have vector tag counts 14/13/12/6/18/26 respectively; their model functions
  are all covered.
- Input-conversion audit found no silent mismatch between the C++ test
  dispatcher and the Python model defaults:
  - `TrickGateInput` defaults (`bar_rules.h:671-690`) match Python
    `trick_gate_reason` `.get(...)` defaults field-for-field (e.g.
    `skill_present=true`, `has_player_status=true`, `restricted_id=-1`,
    `has_progress=true`).
  - `RandomTrickFilterEntry` defaults (`present=true`, `sealed=false`,
    `valid=true`) match the Python model entry defaults.
  - Null/non-numeric test arguments are mapped consistently with the model:
    `pre_drink_delta` null multiplier -> 1.0f (W...); `scale_round` null/invalid
    factor -> 1.0; `coin_cost` non-numeric factor -> 1.0; `rank_table` null
    required value is only present where unused by `rank_list`; `pattern_pick`
    no qualifying pattern -> JSON null (both W101/W102 match).
  - Parameter reorders in the test match the reference API: `would_bust(cur,mx,delta)`
    -> `would_bust_on_drink(cur,delta,mx)`, `_percent_value(mx,val)` ->
    `percent_value(alcohol_max,value)`, `_rank_need(base,w,req,offset)` ->
    `rank_requirement_need(base,w,req,offset)`.

### 3. p05 bar state machine validator/simulator

- `tools/gameplay/bar_state_machine/validate_bar_state_machine.py` PASS:
  `bar-state-machine validate: checks=870 failures=0 transitions=42
  vectors=46/46 cites=153 anchors=30 scripts=29 commands=774`.
- Recovered machine file `analysis/gameplay/bar_state_machine_recovered.json`
  (328,429 bytes, sha256 `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`)
  has 42 transitions T01-T29 + G01-G13, 46 trace vectors covering all 42
  transitions, 8 questions Q1-Q8, 4 blockers, and 29 decoded scripts / 774
  commands.
- Standalone trace simulator `tools/gameplay/bar_state_machine/bar_state_machine_model.py`
  reports `bar-state-machine simulator: vectors=46 failures=0`. It checks
  `transition_ids`, `next`, `trace`, `outcome`, `blocker_id`, and `resume` per
  vector (`run_vector`, model lines 297-315).
- Transition status breakdown: 39 `confirmed`, 1
  `confirmed_call_partial_guard` (T12), 1 `confirmed_dev_path` (G13), 1
  `blocked_reclassified` (T29 with blocker `B-T29-BLUEPRINT-ENDING-TRIGGER`).
  Questions: Q1/Q2/Q4/Q5/Q6/Q7/Q8 resolved, Q3 partial (4 blockers:
  `B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`,
  `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`).
- `tests/gameplay/test_bar_state_machine.py -v`: 32 tests OK (simulator vector
  tests + validator detection tests).

### 4. Gates observed (unchanged files, no drift)

- `python tools/gameplay/gen_bar_rules_data.py --check`:
  `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256
  054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)`.
- `python tools/gameplay/verify_bar_rules_recovered.py --check`:
  `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64
  signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`.
- p14 harness checks: `tests/parity/test_parity.py` 54 tests OK (1 skipped);
  `tools/parity/run_parity.py gate` -> `PARITY GATE PASS`, entries total=6
  gate_passed=6 gate_failed=0 loaded_only=0 sources={'original': 0,
  'synthetic': 6}. Note: this parity gate currently has only synthetic seed
  traces, not original captures.

### 5. Caveats / limitations (explicit)

- Verification was performed against base commit `edf747b4` as assigned. Any
  owner edits after this checkpoint are not covered by these results; rerun the
  commands below after rebasing/merging owner changes.
- `validate_bar_state_machine.py --probe <p05_state_probe.json>` and `--exe
  <shipping exe>` were not run: the original game cache is not present on this
  VM (`C:\dgps4-cache\original` absent), and the raw p05 probe JSON is not
  committed. The offline validator's 153 citation/30 anchor checks are
  structural against committed recovered evidence only; original-exe anchor
  re-verification remains an optional follow-up on a VM with originals fetched.
- `verify_bar_rules_recovered.py --check` was run without `--exe` for the same
  reason (66 raw signatures and exe hash were validated against committed
  evidence, not re-read from the PE on this VM).
- No mismatches were found; no patches are required for this slice.

## Changes

- Added `reports/helpers/p15-agent-38.md` only.
- No changes to `src/**`, `tests/**`, `tools/**`, `docs/**`, or other agents'
  reports. Branch `agent-38/help-p15` is based on
  `origin/agent-20/p15@edf747b46cec102fd370f1b6317740291dd8def6` with this
  report commit on top.

## Verification

Environment/commands run from `C:\dgps4-a38` (repo at `C:\dgps4-a38\repo`,
build directory `C:\dgps4-a38\build`, outside the repo; g++ 14.2.0, CMake
3.31.6, Ninja 1.13.2, Python 3.12.10):

```powershell
cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc
ninja -C build dg_bar_rules_tests dg_bar_runtime_tests dg_gameplay_session_tests
.\build\bin\dg_bar_rules_tests.exe
.\build\bin\dg_bar_runtime_tests.exe
.\build\bin\dg_gameplay_session_tests.exe
```

Exact results:
- `dg_bar_rules_tests.exe`: `Running 19 dg_bar_rules tests`; includes
  `[ OK ] bar_rules_p04_vector_parity`; `Summary: 19/19 tests passed, 0 failed checks`; exit 0.
- `dg_bar_runtime_tests.exe`: `Summary: 7/7 tests passed, 0 failed checks`.
- `dg_gameplay_session_tests.exe`: `Summary: 28/28 tests passed, 0 failed checks`.

```powershell
cd repo
python tools\gameplay\verify_bar_rules_recovered.py --check
python tools\gameplay\gen_bar_rules_data.py --check
python tools\gameplay\bar_state_machine\validate_bar_state_machine.py
python tools\gameplay\bar_state_machine\bar_state_machine_model.py
python tests\gameplay\test_bar_state_machine.py -v
python -m unittest discover -s tests/parity -p "test_*.py"
python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json
```

Exact outputs:
- `verify_bar_rules_recovered.py --check`:
  `up to date: analysis/gameplay/bar_rule_vectors.json (119659 bytes, sha256 35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8)`
  `up to date: analysis/gameplay/bar_rules_recovered.json (112216 bytes, sha256 8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39)`
  `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`
- `gen_bar_rules_data.py --check`:
  `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)`
- `validate_bar_state_machine.py`:
  `bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` + `PASS`
- `bar_state_machine_model.py`: `bar-state-machine simulator: vectors=46 failures=0`
- `test_bar_state_machine.py -v`: `Ran 32 tests in 0.049s` + `OK`
- `unittest discover tests/parity`: `Ran 54 tests in 0.491s` + `OK (skipped=1)`
- `run_parity.py gate`: `PARITY GATE PASS`; `entries: total=6 gate_passed=6 gate_failed=0 loaded_only=0 sources={'original': 0, 'synthetic': 6}`; `[PASS]` for all six synthetic entries (`bar_round`, `boot_title_menu`, `result`, `save_load`, `search`, `settings`).

Additional independent Python re-execution (inline script using
`tools/gameplay/bar_rule_model.py` over all cases of
`analysis/gameplay/bar_rule_vectors.json`): `442/442 match; mismatches=0`.
Coverage cross-check script over `tools/gameplay/bar_rules_units.json` and the
vector `fn` set: `model fns total 57 vector fns 64 model not in vectors []`.

## Handoff / Next steps

- Owner agent-20 can merge `agent-38/help-p15` (report-only commit) into
  `agent-20/p15` without runtime conflict.
- After merging owner changes beyond `edf747b4`, rerun:
  `ninja -C build dg_bar_rules_tests dg_bar_runtime_tests dg_gameplay_session_tests`
  and the four Python gates above; all should remain PASS.
- Optional stronger provenance check on a VM with the original shipping exe:
  `python bin\ps4-fetch.py ensure` then
  `python tools\gameplay\verify_bar_rules_recovered.py --check --exe <path-to-exe>`
  and, if a fresh p05 probe JSON is available,
  `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py --probe <p05_state_probe.json>`
  (plus `--exe <path-to-exe>` if `pefile` is installed).
- Remaining coverage gaps are explicit blockers from p04/p05, not parity
  mismatches: U02/U03/U10/U16/U17 have no model functions/vectors and remain
  documented unresolved/blocked items; p05 T29 and Q3 partial remain behind their
  four documented blockers. Real-original p14 capture parity is still pending
  (gate currently uses six synthetic seed traces only).
