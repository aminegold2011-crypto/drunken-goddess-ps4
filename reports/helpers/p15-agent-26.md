# p15 helper (agent-26) — p14 parity corpus integration for p04/p05 recovered vectors

## Summary

Helper branch `agent-26/help-p15` (base `origin/agent-20/p15` @ `edf747b`, owner
checkpoint merged with p04/p05/p14/p71) delivers the owner-approved parity /
verification slice: a deterministic p14 `dg-parity-trace-v1` corpus and replay
producer for the committed recovered p04 bar-rule vectors (442 cases, 64 model
functions) and p05 bar state-machine trace vectors (46 vectors, 42 transitions),
with byte-drift checking, a dedicated golden manifest, unit/integration tests
and documentation. No owner/source files were modified:
`src/gameplay/bar_rules.*`, `src/gameplay/main_game_session.*`,
`tests/gameplay/test_main_game_session_*`, `tests/test_bar_rules*` and the p14
seed manifest `tools/parity/goldens/manifest.json` are untouched.

All commands below were run on Windows VM `C:\dgps4-a26\repo` with Python 3.12.10
and exited 0 unless stated otherwise.

## Findings

- **p04 vectors fit the p14 schema after flattening.** `analysis/gameplay/bar_rule_vectors.json`
  (SHA-256 `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`,
  119,659 bytes, schema `dgps4.rev.bar_rules_vectors.merged/1`) has 442 unique
  case IDs (`V001`..`W283`), 64 distinct `fn` names (all present in
  `tools/gameplay/bar_rule_model.py`), 0–20 result leaves and max canonical
  `args_json` length 151 chars. Flattened event data needs at most 22 keys
  (`fn`, `args_json`, `result...`), within the p14 limit of 32 scalar keys per
  event; every generated key matches `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`.
- **Only two p04 float differences are display rounding.** Golden `expect`
  values vs the float32 Python recovered model differ only at `V022`
  (`alcohol_percent`: golden `0.8571429` vs model `0.8571428656578064`, delta
  `3.4e-8`) and `W061` (`selector_chance`: golden `0.3` vs model
  `0.30000001192092896`, delta `1.2e-8`). The p04 entry therefore uses p14's
  `numeric` profile with `float_abs = float_rel = 1e-6` (the same tolerance as
  the C++ `bar_rules_p04_vector_parity` test); ints, bools, strings and null
  stay exact. All other 440 cases match exactly.
- **p05 vectors encode exactly.** `analysis/gameplay/bar_state_machine_recovered.json`
  has 46 trace vectors covering all 42 transition IDs, including `V-T27`
  (`expected_resume: "Start"`), `V-T29` (`outcome: "blocked"`,
  `blocker_id: "B-T29-BLUEPRINT-ENDING-TRIGGER"`), and one vector with a
  `rule_note`. Max joined trace length is 269 chars and max `inputs_json` is 97
  chars. `RecoveredMachine.step` reproduces all 46 vectors exactly under the p14
  `exact` profile.
- **Provenance honesty.** p14 golden manifests only accept
  `source: "original" | "synthetic"`. These reference vectors come from the
  recovered p04/p05 evidence dossiers, not a raw runtime capture pinned to the
  shipping exe, so both entries are emitted as `source: "synthetic"` with
  explicit provenance `synthetic-p04-recovered-vectors` /
  `synthetic-p05-recovered-vectors` and "NOT raw captures" text in their
  descriptions. They must not be cited as original captures and are not
  eligible for `--require-original`. The actual model replay uses provenance
  `synthetic-p15-model-replay`, keeping golden and actual labels distinct.
- **Scope of the gate.** The `command` producer executes the committed Python
  recovered models (`bar_rule_model.py`, `bar_state_machine_model.py`), not the
  C++ production runtime. This corpus is a vector-drift + p14 pipeline
  regression gate. Production C++ p04 parity remains enforced by
  `dg_bar_rules_tests` (`bar_rules_p04_vector_parity`, 442/442 cases; locally
  19/19 tests pass). Production C++ p05 session parity is owner agent-20's WIP
  in `main_game_session.*`; this helper did not add a C++ p05 producer.
- **Coverage gaps are expected.** The p15 corpus covers only bar/gameplay
  envelope screens, so the dedicated manifest gate requires
  `--allow-coverage-gaps`; reported gaps are
  `['menu', 'search', 'result', 'save', 'load', 'settings']`. The separate p14
  seed manifest remains at 6 synthetic entries with full coverage and still
  passes its own gate unchanged.
- **Pre-existing unrelated failure observed.** `python tools/ci/validate_repo.py --quick`
  gave 28 passed, 1 failed, 10 skipped; the sole failure was
  `repo-hygiene-tests` (`tools/ci/test_audit_repo.py` `test_cli_working_tree_clean`:
  `AssertionError: 225 != 140` for `board_tasks`), unrelated to this slice.

## Changes

New files (untracked before delivery, all committed on `agent-26/help-p15`):

- `tools/gameplay/p15_bar_parity.py` (30,030 bytes, SHA-256
  `d3efd7f6690a4f8bcd50a68d1de477f076ccca74d63acb76236af2c328715e4d`):
  deterministic generator (`generate`, `generate --check`), p14 `command`
  producer (`emit --kind p04|p05`), and `check` (drift + manifest + portable
  p14 gate using `sys.executable`).
- `tools/parity/goldens/p15/manifest.json` (2,452 bytes, SHA-256
  `1a4268c1695096af03760d8b4744a050532d5ecc6e590ccf5f1124bf782f3354`):
  separate `dg-parity-golden-index` v1 manifest, 2 gated entries.
- `tools/parity/goldens/p15/p04_bar_rules.jsonl` (444 records, 59,946 bytes,
  SHA-256 `fe525b2a7bdcdd4a1e7187ad23801bfdc6dad3cf194228de1a2c8841b393a469`):
  header + 442 events (`p04.<case id>`) + summary pinning counters and reference
  SHA-256.
- `tools/parity/goldens/p15/p05_state_machine.jsonl` (48 records, 20,496 bytes,
  SHA-256 `8c9542adde1c242646a0dbee55ee3ecc175f10e45f0db80cc74ff6be50c5268c`):
  header + 46 events (`p05.<vector id>`) + summary (vectors 46, transitions 42,
  blocked 1, reference SHA-256).
- `tools/parity/goldens/p15/replays/p04_bar_rules.replay.json` (652 bytes,
  SHA-256 `7858d128acb771dd278f0ee517351049629537106ce9fd9958146d66ad7052f2`)
  and `replays/p05_state_machine.replay.json` (723 bytes, SHA-256
  `cec7620426e0fea25876683b3c93d0e5032243c101249be980e4dd4ee684211d`):
  `dg-parity-replay-v1` `command` specs invoking
  `python3 tools/gameplay/p15_bar_parity.py emit --kind <p04|p05> --replay {replay} --out {out} --repo {repo}`.
- `tests/parity/test_p15_bar_vectors.py` (16,559 bytes, SHA-256
  `d7ac4447976ad2b8cd4c868220d93e1ca5c850bc14822313095c35c4aa5cf6ca`):
  7 tests covering byte determinism/drift, manifest/reference coverage,
  end-to-end p14 gate replay, direct emit/diff under entry policy, numeric
  tolerance boundary + exact bool mismatch, p05 exact mismatch detection, and
  tampered-golden rejection (both manifest SHA check and re-signed manifest
  caught by diff).
- `docs/gameplay/bar_parity_p15.md` (8,800 bytes, SHA-256
  `5978c7a8bf0219c288d55ede1c46375145bc9c3bbd39196e8a2d51dcc2a03bda`):
  encoding, tolerance justification, provenance limits, commands, drift
  handling, limitations.

Modified file:

- `docs/parity.md` (+17 lines, new §7.5 "Recovered gameplay vector corpus
  (p15)"): summary of the p15 corpus, synthetic/recovered provenance labeling,
  model-replay scope, coverage-gap flag and link to the p15 doc.

No files were changed in `src/`, `tests/gameplay/`, `analysis/`, the p14 seed
manifest, `tools/ci/validate_repo.py` or any workflow. CI already discovers the
new tests via `parity-harness-tests` (`python -m unittest discover -s
tests/parity -p "test_*.py"`), which enforces both corpus byte-drift and the
p15 gate replay. The committed replay specs use `python3` (matching Linux CI);
`p15_bar_parity.py check` and the unit tests substitute the running
`sys.executable` on Windows hosts.

## Verification

All commands from `C:\dgps4-a26\repo`:

1. Deterministic corpus generation and drift check:
   - `python tools\gameplay\p15_bar_parity.py generate --check`
     → `p15 parity corpus up to date: tools/parity/goldens/p15`
   - First generation output: 5 files written with the hashes above.
2. Combined drift + manifest + p14 gate check:
   - `python tools\gameplay\p15_bar_parity.py check`
     → `p15 bar parity check: PASS drift=ok manifest=ok gate=PASS entries=2 passed=2 compared=490 mismatches=0`
3. Direct p14 CLI on the p15 manifest:
   - `python tools\parity\run_parity.py validate-manifest --manifest tools\parity\goldens\p15\manifest.json --allow-gaps`
     → `VALID manifest=tools\parity\goldens\p15\manifest.json entries=2 gate=2 sources={'synthetic': 2} records=492 coverage_gaps=['menu', 'search', 'result', 'save', 'load', 'settings']`
   - `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\p15\manifest.json --allow-coverage-gaps`
     → `PARITY GATE PASS`, entries total=2 gate_passed=2 gate_failed=0 loaded_only=0
     sources={'original': 0, 'synthetic': 2} coverage_ok=True; p04 replayed
     records=444 compared=443 mismatches=0; p05 replayed records=48
     compared=47 mismatches=0.
4. Parity tests:
   - `python -m unittest tests.parity.test_p15_bar_vectors -v`
     → `Ran 7 tests in 0.692s / OK`
   - `python -m unittest discover -s tests/parity -p "test_*.py"`
     → `Ran 61 tests in 1.062s / OK (skipped=1)` (54 pre-existing p14 tests +
     7 new).
5. Existing p14 seed corpus unchanged:
   - `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json`
     → `PARITY GATE PASS`, entries total=6 gate_passed=6 gate_failed=0,
     coverage_ok=True gaps=[].
6. Upstream p04/p05 regressions (baseline still green on this branch):
   - `python tools\gameplay\gen_bar_rules_data.py --check` → up to date:
     `src/gameplay/bar_rules_data.inc` (64626 bytes, sha256
     `054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917`)
   - `python tools\gameplay\verify_bar_rules_recovered.py --check` → PASS
     (units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66
     blueprints=38 da_rank_maps=9)
   - `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py`
     → `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774`
   - `python tests\gameplay\test_bar_state_machine.py` → 32 tests OK
   - C++ binaries built in `C:\dgps4-a26\build-a26\bin`:
     `dg_bar_rules_tests.exe` 19/19 tests (incl.
     `bar_rules_p04_vector_parity`), `dg_bar_runtime_tests.exe` 7/7,
     `dg_gameplay_session_tests.exe` 28/28.
7. Repo validation (`python tools\ci\validate_repo.py --quick --build-dir C:\dgps4-a26\build-a26-verify2`):
   `py-compile` PASS (172 files), `json-files` PASS (340 JSON + 13 JSONL),
   `parity-harness-tests` PASS (61 tests OK, 1 skipped), `parity-gate` PASS,
   `bar-state-machine-validate`/`unittest` PASS; overall exit 1 only due to the
   pre-existing `repo-hygiene-tests` stale `board_tasks == 140` expectation
   (actual 225), noted under Findings. `git diff --check` clean.

## Handoff / Next steps

- **Owner agent-20 / agent-47 (session controller):** the p05 golden trace
  vocabulary is ready in `tools/parity/goldens/p15/p05_state_machine.jsonl`. If
  desired, add a C++ or runtime `command` producer that emits the same
  `p05.<vector id>` events and diff it against this golden with the manifest's
  exact policy (no corpus change needed). This helper did not touch
  `main_game_session.*`.
- **When p04/p05 reference vectors change intentionally:** run
  `python tools/gameplay/p15_bar_parity.py generate`, update the
  `EXPECTED_*` constants in `tools/gameplay/p15_bar_parity.py` if counts change,
  update byte/hash expectations in `tests/parity/test_p15_bar_vectors.py` and
  `docs/gameplay/bar_parity_p15.md`, then rerun `generate --check`, `check` and
  the parity tests. Until regenerated, the summary `reference_sha256` counter,
  manifest SHA check and drift check fail loudly.
- **Real original captures remain separate:** these entries are
  `source: synthetic` recovered-reference encodings; p02/p49/p50 original
  captures should be added as `source: original` entries elsewhere later. Do
  not describe this corpus as raw original-game capture or C++ runtime parity.
- **Repo-hygiene test:** unrelated `tools/ci/test_audit_repo.py` line 141 expects
  140 board tasks while the shared board has 225; left for its owner/integrator.
- **PS4 hardware:** PENDING / not claimed; this slice is host-only Python
  tooling and golden vectors.
