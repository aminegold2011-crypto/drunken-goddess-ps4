# p15 recovered bar-rule / state-machine parity corpus (p14 harness)

Helper slice `agent-26` on task p15. Wires the committed p04 bar-rule vectors
and p05 state-machine trace vectors into the shared p14 golden trace harness
(`tools/parity/`) with a drift check, a dedicated manifest and unit/integration
tests. It does not modify the p14 seed manifest (`tools/parity/goldens/manifest.json`,
6 synthetic fixtures) or any production C++ source.

## Files

| path | role |
|---|---|
| `tools/gameplay/p15_bar_parity.py` | deterministic corpus generator, p14 `command` replay producer (`emit`), drift + gate checker (`check`) |
| `tools/parity/goldens/p15/manifest.json` | dedicated `dg-parity-golden-index` v1 manifest (2 gated entries) |
| `tools/parity/goldens/p15/p04_bar_rules.jsonl` | 444 records = header + 442 `event` records + summary, SHA-256 `fe525b2a7bdcdd4a1e7187ad23801bfdc6dad3cf194228de1a2c8841b393a469` (59,946 bytes) |
| `tools/parity/goldens/p15/p05_state_machine.jsonl` | 48 records = header + 46 `event` records + summary, SHA-256 `8c9542adde1c242646a0dbee55ee3ecc175f10e45f0db80cc74ff6be50c5268c` (20,496 bytes) |
| `tools/parity/goldens/p15/replays/p04_bar_rules.replay.json` | `command` producer replay spec for p04 |
| `tools/parity/goldens/p15/replays/p05_state_machine.replay.json` | `command` producer replay spec for p05 |
| `tests/parity/test_p15_bar_vectors.py` | 7 tests: byte determinism/drift, manifest/reference contract, real p14 gate replay, direct emit/diff, numeric tolerance + exact mismatch detection, golden tamper rejection |

Reference inputs (unchanged, owned by p04/p05):

- `analysis/gameplay/bar_rule_vectors.json` schema
  `dgps4.rev.bar_rules_vectors.merged/1`, 442 cases, 64 distinct model
  functions, SHA-256 `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`.
- `analysis/gameplay/bar_state_machine_recovered.json` schema
  `dgps4.gameplay.bar_state_machine_recovered/1`, 42 transitions, 46 trace
  vectors (T01-T29, G01-G13, extra real-world variants).

## Trace encoding

Both entries use `dg-parity-trace-v1` `event` records (one event per vector,
`tick` = vector index, summary at `tick = count`). The header `screens` list is
only the schema envelope: p04 uses `["bar_round"]`; p05 uses
`["boot","title","bar_round","other"]` with summary `final_screen: "other"`.

- **p04 event** `name = "p04.<case id>"`, `data`:
  - `fn`: model function name;
  - `args_json`: canonical compact JSON of the vector arguments (catches input
    drift);
  - flattened expected/actual result under `result...` keys (nested objects
    `result.key`, lists `result.index`). Max 20 result leaves + 2 input keys,
    within the schema's 32-key scalar-map limit.
  - Golden uses the recovered `expect`; the producer (`emit --kind p04`) calls
    the committed Python model `tools/gameplay/bar_rule_model.py`.
- **p05 event** `name = "p05.<vector id>"`, `data`: `state`, `inputs_json`,
  `next`, `transition.<i>`, `trace.<i>`, `outcome`, `blocker_id`, `resume`
  (empty string means absent). Golden uses the recovered `expected_next`,
  `transition_ids`, `trace`, `outcome`, `blocker_id`, `expected_resume`; the
  producer (`emit --kind p05`) runs
  `tools/gameplay/bar_state_machine/bar_state_machine_model.py` `RecoveredMachine.step`.

Summary `counters` pin the reference file SHA-256 (`reference_sha256`) plus
`cases`/`functions` (p04) and `vectors`/`transitions`/`blocked` (p05), so an
upstream vector change is also visible as a summary counter mismatch even
before regeneration.

### Tolerance profiles

- p04: `numeric` (`float_abs = float_rel = 1e-6`, same tolerance as the C++
  `bar_rules_p04_vector_parity` test). Justification: the committed JSON rounds
  display floats (e.g. `V022` expects `0.8571429` vs float32
  `0.8571428656578064`, delta `3.4e-8`; `W061` expects `0.3` vs
  `0.30000001192092896`, delta `1.2e-8`). Ints, booleans, strings and null stay
  exact under p14's numeric profile (booleans are never numbers).
- p05: `exact` (all fields are strings or integers, no float tolerance).

### Provenance honesty

`dg-parity-golden-index` only accepts `source: "original" | "synthetic"` for
goldens. These vectors are recovered from original-executable evidence
dossiers, not from a raw runtime capture, so they cannot be
`source: "original"` (which requires a capture pinned to the shipping exe hash).
They are emitted as `source: "synthetic"` with explicit provenance
`synthetic-p04-recovered-vectors` / `synthetic-p05-recovered-vectors`
(manifest and header) and `NOT raw captures` in the description. The actual
model replay trace uses `provenance: "synthetic-p15-model-replay"` so golden
and actual labels stay distinct. They are **not** eligible for
`--require-original` and must never be cited as raw original captures.

The replay producer executes the committed Python recovered model, **not** the
C++ production runtime. This corpus is therefore a vector-drift and p14
pipeline regression gate. Production C++ parity is enforced separately by:

- `dg_bar_rules_tests` (`bar_rules_p04_vector_parity`): all 442 p04 vectors
  through `src/gameplay/bar_rules.*`;
- the p15 session-controller tests owned by agent-20 for p05 Q1-Q8/T01-T29.

The p04 golden records are at `tools/parity/goldens/p15/` alongside the p14
seed corpus files but use a separate manifest, so p14's seed tests (6 entries,
manifest hash) remain unchanged. The corpus covers only bar gameplay envelope
screens, so the gate must be run with `--allow-coverage-gaps`
(`coverage_gaps = ["menu","search","result","save","load","settings"]` is
expected and reported honestly).

## Commands

Run from the repository root (Windows `python`, Linux `python3`):

```powershell
# regenerate committed corpus deterministically (5 files)
python tools/gameplay/p15_bar_parity.py generate

# drift check: regenerate in memory and byte-compare with committed files
python tools/gameplay/p15_bar_parity.py generate --check

# drift check + manifest validation + portable p14 gate (2 entries replayed/diffed)
python tools/gameplay/p15_bar_parity.py check

# direct p14 gate on the separate manifest (replay argv uses python3)
python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/p15/manifest.json --allow-gaps
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/p15/manifest.json --allow-coverage-gaps

# tests (also run by CI parity-harness-tests discovery)
python -m unittest tests.parity.test_p15_bar_vectors -v
```

Expected `check` line:

```text
p15 bar parity check: PASS drift=ok manifest=ok gate=PASS entries=2 passed=2 compared=490 mismatches=0
```

Expected gate output summary:

```text
PARITY GATE PASS
  entries: total=2 gate_passed=2 gate_failed=0 loaded_only=0 sources={'original': 0, 'synthetic': 2}
  coverage_ok=True coverage_gaps=['menu', 'search', 'result', 'save', 'load', 'settings']
  [PASS] p15.p04_bar_rules source=synthetic status=replayed records=444 compared=443 mismatches=0
  [PASS] p15.p05_state_machine source=synthetic status=replayed records=48 compared=47 mismatches=0
```

`check` runs the gate on a temporary copy of the corpus and substitutes the
running interpreter (`sys.executable`) for the replay spec's `python3` argv[0],
so it is portable on hosts that only expose `python`/`python.exe`. Direct
`run_parity.py gate` uses the committed replay specs (`python3` on PATH).

## Drift handling

If p04/p05 analysis vectors change intentionally:

1. re-run `python tools/gameplay/p15_bar_parity.py generate`;
2. update the counts/constants in `tools/gameplay/p15_bar_parity.py` if
   `EXPECTED_P04_CASES` / `EXPECTED_P04_FUNCTIONS` / `EXPECTED_P05_VECTORS` /
   `EXPECTED_P05_TRANSITIONS` changed (the generator fails loudly otherwise);
3. update the byte/hash expectations in `tests/parity/test_p15_bar_vectors.py`
   and this document;
4. re-run `generate --check`, `check` and the test suite.

The separate production data drift check remains
`python tools/gameplay/gen_bar_rules_data.py --check`
(`src/gameplay/bar_rules_data.inc`, owner/other-helper scope).

## Limitations / next steps

- Not raw original captures; no `source: "original"` entry exists here.
- Actual replay is the Python recovered model, not the C++ runtime; the C++
  p04 vector parity test lives in `tests/test_bar_rule_vectors.cpp` and must be
  built/run to verify production C++.
- p05 has no C++ production trace-vector test yet at the time of this helper
  slice; owner agent-20 is implementing Q1-Q8/T01-T29 in
  `src/gameplay/main_game_session.*`. Once that lands, a future port-side
  producer can emit the same p05 event vocabulary from C++ and diff against
  this golden trace without changing the corpus.
- PS4 console parity is PENDING (host Python tooling only; no console
  execution claimed).
