# fix12 helper agent-24 — p16_agent38 parity gate repair (unified + original-exe gate-table conformance)

## Summary

Non-overlapping fix12 helper slice on branch `agent-24/help-fix12`: repair the
`tests/parity/test_p16_agent38_*.py` synthetic parity corpus/gate failures and
make the committed C++ host match the recovered original-exe challenge-skip
gates. Round 1 (commit `a9d1d9c7`, base `e3669f6b`) fixed the 4 failing tests on
the candidate tree (37/37 p16 OK, 320 parity OK). Round 2 (this delivery) audited
the two competing p16 fixes (`a24` `a9d1d9c7` vs agent-36 `25eabc44`), unified on
the stronger fixture/trace, fixed **5 host-vs-oracle divergences** found by
head-to-head execution, and added a 26-case gate-table conformance test anchored
directly in the original shipping executable (`C:\dgps4-cache\original`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
Final state: **23 p16 tests OK** (including the new gate-table test),
**325 full parity tests OK (skipped=4)**. F1-F8 gameplay slices were not touched.

## Findings

Round-1 baseline confirmed on clean `e3669f6b` (`reports/evidence/fix12/agent-24/p16_agent38_before.txt`):
4 failures in the 37-test p16 suite (emitter `KeyError: 'coins'` on the recovered
p06 reject result, stale Fam goldens predating erratum D1 `0x144df0c30`
same-epoch cache write skip, host `advance_challenge_rounds` lacking the
`0x144e13590` gates, stale pinned hashes/manifest in `test_p16_agent38_parity.py`).

Round-2 head-to-head (`agent-36` `25eabc44` port of a29 subset vs `a24` `a9d1d9c7`),
both carrying the recovered p06 gate semantics:

- Fixtures/hashes differ only in the challenge section: a24-r1 used
  `required_wins=20` with two successful `skip_5` calls (77 records, unconditional
  score events); a36 uses `required_wins=10` with one success then one
  `exceeds_required_wins` reject and guarded score emission (75 records). Both
  Fam/scoring goldens are byte-identical (`fam` D1 `new_cached_max` 0/0/0).
- Host `advance_challenge_rounds` fidelity vs `tools/gameplay/p06_search_rules_oracle.py`
  on a 24-case gate harness (real host TU + recovered C++ runtimes; run on the
  live original-cache tree):
  - a36 host: **5/24 mismatches** — `no_data` reported as `max_level_le_1`;
    `missing_option_cost_minus1` / `empty_options_present_cost_minus1` /
    `option_negative_cost_match` reported `cost_mismatch` instead of
    `negative_cost`; **empty-but-present `skip_options` was accepted** via the
    p06 absent-key default table instead of rejected.
  - a24-r1 host: **2/24 mismatches** — `no_data` reported as `max_level_le_1`;
    empty-but-present `skip_options` accepted. Its raw cost-compare ordering
    (missing option returns -1, later rejected as `negative_cost`) was right.
- Original-exe anchors verified locally on `0x144e13590..0x144e136bd` and
  `GetSkipCost` `0x144e0a690..0x144e0a6e0` (disassembly + raw bytes in
  `reports/evidence/fix12/agent-24/r2/exe_0x144e13590_0x144e0a690_disasm.txt`):
  `0x144e13612 3bc70f858d` (`cmp eax, edi` raw `GetSkipCost` vs `cost_arg`),
  `0x144e13635 85ff786e` (`test edi,edi; js` -> negative cost reject),
  `0x144e13649 4963c94803cd483bca7f53` (`(int64)(win+1)+N <= required_wins`),
  `0x144e136a7 32c0` (`xor al,al` reject), `0x144e0a6cd b8ffffffff` (`GetSkipCost`
  missing entry returns -1, walking `+0x40/+0x48`; no executable-side defaults).

## Changes

Final tree in this slice (p16 files now unified on a36's emitter/corpus/tests):

- `tools/parity/p16_agent38_emit.py`: `required_wins=10` fixture covering both a
  successful `skip_5` and the recovered `exceeds_required_wins` reject; score
  records emitted only when the gate passed; reads post-call mutated player dict.
- `tools/parity/p16_agent38_host.cpp`:
  - recovered `0x144e13590` gate order and reasons (no mutation on reject);
  - `ChallengeRecord.has_skip_options` distinguishes absent key (p06 default
    `{5:400,10:800}`) from present-but-empty map (native `GetSkipCost` returns -1);
  - `advance_challenge_rounds` takes `const ChallengeData*`, `nullptr` -> `no_data`
    checked before `max_level_le_1`;
  - cost gate compares raw lookup against `cost_arg` (`cost_mismatch` only when
    unequal); negative cost rejected later as `negative_cost`;
  - fixture `required_wins=10` (matches emitter).
- `tools/parity/p16_agent38_goldens/p16_agent38_search_flow.jsonl` (75 records),
  `p16_agent38_fam_flow.jsonl` (77), `p16_agent38_scoring_flow.jsonl` (169, unchanged),
  `tools/parity/p16_agent38_manifest.json`: regenerated deterministically.
- `tests/parity/test_p16_agent38_parity.py`, `tests/parity/test_p16_agent38_host.py`:
  a36 pins/assertions (`challenge` outcomes `[False, True, False]` ->
  `["cost_mismatch", "", "exceeds_required_wins"]`; `compared_record_pairs` 74).
- **New** `tests/parity/test_p16_agent38_gates.py`: compiles the real
  `p16_agent38_host.cpp` (main renamed) with the recovered C++ runtimes and checks
  26 gate cases (every `0x144e13590` gate, empty-present vs absent `skip_options`,
  negative-cost ordering, i32 `win+1` wrap, exact `(5+1)+5=11<=11` boundary, no
  mutation on every reject) against the p06 oracle.
- Evidence: `reports/evidence/fix12/agent-24/r2/{exe_0x144e13590_0x144e0a690_disasm.txt,
  gate_table_oracle_vs_hosts.json, p16_head_to_head.md, parity_full_r2.txt}`
  (round-1 evidence kept under `reports/evidence/fix12/agent-24/`).

Final pins:
- manifest 3200 B sha256 `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`
- search flow 75 records 10755 B sha256 `71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892`
- scoring flow 169 records 19664 B sha256 `2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652`
- fam flow 77 records 11299 B sha256 `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`

## Verification

Environment: Python 3.12.10, g++ (MinGW-Builds 14.2.0, x86_64-posix-seh-rev2).

- `python -m unittest tests.parity.test_p16_agent38_gates tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_host`
  -> `Ran 23 tests in 99.869s`, `OK` (0 failures). Gate-table test alone:
  `Ran 5 tests in 12.228s`, `OK`.
- Gate harness oracle comparison: before a36 host 5/24 mismatches, before a24-r1
  host 2/24 mismatches, after unified host **0/26** (`gate_table_oracle_vs_hosts.json`).
- `python -m unittest discover -s tests\parity -p "test_*.py"` ->
  `Ran 325 tests in 189.968s`, `OK (skipped=4)` (log:
  `reports/evidence/fix12/agent-24/r2/parity_full_r2.txt`). This clears the
  `parity-harness-tests` FAIL recorded in `analysis/release_gate/final/validate_repo_quick.txt`.
- Original exe: local cache `C:\dgps4-cache\original` present (verified sha256
  above, 151,393,064 bytes, ImageBase `0x140000000`); disassembly/bytes confirmed
  the gate anchors cited in Findings. Live original-process capture and PS4
  console remain **BLOCKED/PENDING** (never PASS).

## Handoff / Next steps

- Owner agent-31: merge the tip of `agent-24/help-fix12`. The p16 files on this
  branch **supersede both** the round-1 (`a9d1d9c7`) and agent-36 (`25eabc44`)
  p16 file sets; do not cherry-pick a36's p16 files on top of this branch (they
  would reintroduce the 5 host-vs-oracle divergences). No gameplay sources
  (`src/gameplay/**`) are touched by this slice.
- After merge, rerun:
  `python -m unittest discover -s tests\parity -p "test_p16_agent38*.py"` (expect 23 OK)
  and `python -m unittest discover -s tests\parity -p "test_*.py"` (expect OK),
  then refresh release-gate evidence listing `parity-harness-tests`.
- If p06/p07/p08 models or `fam_skill_runtime.cpp` change again, rerun
  `python tools/parity/p16_agent38_emit.py --write-corpus --repo .`, update
  `EXPECTED` and the manifest hash constant in `tests/parity/test_p16_agent38_parity.py`,
  and re-run `test_p16_agent38_gates.py`.
- Residual not in this slice: the host's challenge helpers are local reference
  bindings rather than production `src/gameplay` search runtime calls; F2
  double-award and live original capture remain with their owning tasks
  (`B_BP_BYTECODE`/`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`).
