# fix12 helper agent-24 — p16_agent38 parity gate repair (stale corpus + recovered gates + D1 cache write-back)

## Summary

Unclaimed non-overlapping fix12 helper slice on branch `agent-24/help-fix12`
(base `e3669f6b`, stacked on the candidate that carries the p16 agent-38 parity
extension): the 37-test `tests/parity/test_p16_agent38_*.py` suite failed 4
tests on every candidate tree carrying the p16 agent-38 corpus (also recorded
in the committed release-gate log `analysis/release_gate/final/validate_repo_quick.txt`,
`parity-harness-tests` FAIL). I reproduced all 4 failures on clean `e3669f6b`,
diagnosed four concrete causes, fixed the emitter/host/fixture/tests, regenerated
the corpus from the current recovered p06/p07/p08 models, and verified the C++
host bindings against the regenerated goldens. After the fix all 37 tests pass.
I did not touch F1-F8 gameplay slices (owned by other helpers).

## Findings

Confirmed on clean base `e3669f6b` (`python -m unittest discover -s tests\parity -p "test_p16_agent38*.py"`):
37 tests, 4 failures (`reports/evidence/fix12/agent-24/p16_agent38_before.txt`):

1. `test_write_corpus_regenerates_committed_files_byte_for_byte` crashed with
   `KeyError: 'coins'` at `tools/parity/p16_agent38_emit.py:812`.
   Root cause R1: the emitter assumed `p06_search_rules_oracle.advance_challenge_rounds`
   always returns `coins`/`win_count`. The recovered p06 oracle now returns
   `{"ok": False, "reason": ...}` on rejected gates (full inline gate order at
   original `0x144e13590`) and mutates the player dict only on success. The
   emitter's fixture (`required_wins=10`) also made the second `skip_5` call
   exceed the recovered threshold `(win+1)+N <= required_wins`; old goldens
   pre-dated that gate recovery.
2. `test_fam_binding_when_recovered_runtime_is_merged` returned rc=1: the C++
   `p16_agent38_host.cpp` fam trace differed from the committed golden at two
   `fam.reroll_cost` records (`new_cached_max` 0 vs golden 1 and 2).
   Root cause R2: the golden/manifest predated erratum D1 (`GetRerollCost`
   `0x144df0c30`, `jge 0x144df0c77 -> 0x144df0c87` skips both stores to
   `+0x66c/+0x670`, so `+0x670` stays at `cached_max` on same-epoch
   `count >= cached_max`). Both current `fam_runtime_model.py` and
   `src/gameplay/fam_skill_runtime.cpp` implement D1; only the p16 corpus was
   stale. Evidence: `reports/helpers/p87-agent-11.md` lines 68-77 and 100-107
   (original exe size 151,393,064, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
3. `p16_agent38_host.cpp`'s local `advance_challenge_rounds` only checked cost
   and mutated; it did not mirror the recovered `0x144e13590` gates
   (`docs/gameplay/search_rules_recovered.md` U10, `CanAdvanceChallenge`
   `0x144e08170`, threshold at record `+0xa8`). Its fixture also used
   `required_wins=10`, which cannot admit two recovered `skip_5` calls
   (`(5+1)+5=11 > 10`), while the regenerated Python trace uses a valid
   fixture. Root cause R3.
4. `test_replays_execute_byte_identically_to_goldens`,
   `test_separate_manifest_gate_passes_with_documented_coverage_gaps`, plus
   hard-coded expected hashes in `tests/parity/test_p16_agent38_parity.py`
   pinned the stale search/fam goldens and manifest. Root cause R4.

Additional integration check: the regenerated C++ host search trace differed
from the Python golden only at `search.can_advance_challenge` `n10` (fixture
`required_wins` 10 vs 20) after R3 was fixed; with the host fixture aligned to
20, records are byte-identical apart from the header (the diff tool compares 76
body pairs). `p16_agent38_scoring_flow.jsonl` (169 records) is unchanged.

## Changes

- `tools/parity/p16_agent38_emit.py`: read post-call `coins`/`win_count` from
  the mutated player dict and emit the actual gate `reason`; fixture
  `required_wins=20` so both `skip_5` calls pass the recovered gate with a
  comment citing `0x144e13590`.
- `tools/parity/p16_agent38_host.cpp`: `advance_challenge_rounds` mirrors the
  exact recovered gate order/reasons (max_level, not_max_level, record_missing,
  disabled, cost_mismatch, i32-wrapped win+1, nonpositive_rounds, negative_cost,
  insufficient_coins, required_wins_nonpositive, exceeds_required_wins; no
  mutation on reject) and fixture `required_wins=20`.
- `tools/parity/p16_agent38_manifest.json` and
  `tools/parity/p16_agent38_goldens/p16_agent38_{search,fam}_flow.jsonl`:
  regenerated deterministically with
  `python tools/parity/p16_agent38_emit.py --write-corpus --repo .`.
- `tests/parity/test_p16_agent38_parity.py`: re-pinned search/fam hashes and
  manifest hash; added assertions for recovered challenge gate
  (`can_advance_challenge` n10 true, success reasons empty) and D1
  `new_cached_max` table (0/0/0 on same-epoch branches, 5 on epoch mismatch).
- Evidence: `reports/evidence/fix12/agent-24/p16_agent38_before.txt`,
  `p16_agent38_after.txt`, `p16_agent38_fix.json`.

New pins:
- manifest 3200 B sha256 `406d36b9df6c363d2128b9423e4cfb9627643cbfed7fe88751dcbea4f1ceef92`
- search flow 77 records 10936 B sha256 `d7f0e0713135b3098c067a0d12777849acf09449027be01e1e031a928b64fc18`
- scoring flow 169 records 19664 B sha256 `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652` (unchanged)
- fam flow 77 records 11299 B sha256 `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`

## Verification

- `python tools/parity/p16_agent38_emit.py --write-corpus --repo .` -> wrote 3
  entries; manifest sha256 `406d36b9...`; outputs above (idempotent: second run
  byte-identical).
- `python -m unittest discover -s tests\parity -p "test_p16_agent38*.py"` ->
  `Ran 37 tests in 91.177s`, `OK` (0 failures; baseline was 4 failures).
  Includes `test_fam_binding_when_recovered_runtime_is_merged`,
  `test_scoring_binding_when_recovered_runtime_is_merged`,
  `test_search_binding_when_recovered_runtime_is_merged`,
  `test_replays_execute_byte_identically_to_goldens`,
  `test_separate_manifest_gate_passes_with_documented_coverage_gaps`, and
  `test_write_corpus_regenerates_committed_files_byte_for_byte`.
- `python -m unittest discover -s tests\parity -p "test_*.py"` ->
  `Ran 320 tests in 203.442s`, `OK (skipped=6)` (0 failures). This clears the
  4 p16 failures previously recorded under `parity-harness-tests` in
  `analysis/release_gate/final/validate_repo_quick.txt`; full log in
  `reports/evidence/fix12/agent-24/parity_full_after.txt`.
- `python -m unittest discover -s tests\gameplay -p "test_p06_search_rules.py"`
  -> `Ran 40 tests`, `OK (skipped=1)` (verifies p06 oracle used by emitter).
- Direct g++ host build and emit verified all three scenarios `available` and
  emitted the 77-record fam/search traces that now match the regenerated
  goldens; see `p16_agent38_fix.json`.
- `git diff --check` clean; all touched files UTF-8/LF.
- Original exe: direct re-execution on this RDP is **BLOCKED** because
  `C:\dgps4-cache\original` is absent. I relied on committed original-exe
  disassembly evidence (p87-agent-11 D1; `search_rules_recovered.md` U10) and
  independently reproduced the repaired differential against the current
  recovered C++/Python runtimes. Live original capture and PS4 console remain
  **BLOCKED** (never PASS).

## Handoff / Next steps

- Owner agent-31: cherry-pick/merge `agent-24/help-fix12` (delta is only the
  six p16 tooling/test files + agent-24 evidence/report on top of `e3669f6b`).
  It should apply cleanly to any candidate carrying the p16 agent-38 corpus.
- After merge, rerun
  `python -m unittest discover -s tests\parity -p "test_p16_agent38*.py"`
  (expect 37 OK) and refresh any integrated release-gate evidence that lists
  `parity-harness-tests` failures. The old hashes in historical
  `reports/helpers/p16-agent-{38,50}.md` are superseded by the pins above;
  I did not edit other agents' reports.
- If p06/p07/p08 models or `fam_skill_runtime.cpp` change again, rerun
  `python tools/parity/p16_agent38_emit.py --write-corpus --repo .`, then update
  `EXPECTED` and the manifest hash constant in
  `tests/parity/test_p16_agent38_parity.py`.
- Residual not in this slice: `p16_agent38_host.cpp` challenge helpers are
  local reference implementations rather than bindings to a production search
  runtime; no production gameplay code was changed here.
