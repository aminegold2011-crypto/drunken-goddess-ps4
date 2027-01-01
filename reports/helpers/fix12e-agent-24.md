# fix12e — agent-24 helper: p16_agent38 parity host-fidelity verification + CanAdvanceChallenge int32-wrap fix

## Summary

Verified the p16_agent38 parity slice (agent-36 `9cf43998`, which unifies agent-24
`d228ccf6` host fidelity fixes + agent-36 corpus + gates test + exe anchors) on the
owner's fix12e WIP head `origin/agent-33/fix12e @ be02991b` (c73d1677 + `c0162f7b`
p16 merge + `505ffa15` scoring conformance + `be02991b` fix03 merge `0aafad13`).
The p16 files on `be02991b` are byte-identical to `9cf43998`/`d228ccf6` (`git diff`
empty for the p16 slice).

On the unmodified head, the p16 parity corpus, 26-case gate table, 7 exe byte
anchors, p16 host tests, parity gate and full parity suite all passed. An
independent original-exe audit (Unicorn emulation of `AdvanceChallengeRounds`
`0x144e13590` and `CanAdvanceChallenge` `0x144e08170`, with the original
`GetSkipCost` `0x144e0a690` executing natively) found one remaining real fidelity
defect in `CanAdvanceChallenge`: `win_count == INT_MAX` wraps the 32-bit `inc` at
`0x144e08212..0x144e0821d` and must reject, but the p16 host helper, the recovered
runtime `native_can_advance_challenge` and the p06 oracle used signed `int`
`win + 1` / 32-bit sum arithmetic (GCC folds the signed overflow), returning
`true` where the exe returns `false` (6/326 differential mismatches). The defect
is fixed on this helper branch in host, runtime, oracle and docs with a new
25-case regression test; after the fix the exe/host/oracle differential is
0 mismatches across 326 cases (both gate routines) and the full parity suite is
362 tests OK (skipped=4).

The p16 host-fidelity fixes from `d228ccf6` itself (empty-but-present
`skip_options` rejected via native `GetSkipCost` array walk returning `-1`;
missing option with `cost_arg == -1` passes the raw compare and rejects later as
`negative_cost`) are confirmed correct against original exe bytes and the
26-case + 326-case tables.

## Findings

1. **CONFIRMED BUG (found by this audit, fixed on helper branch):**
   `CanAdvanceChallenge 0x144e08170` computes `win+1` with a 32-bit `inc` and
   rejects when `< 1`:
   - `0x144e08212 mov eax,[rdi+0x274]`
   - `0x144e08218 inc eax` / `0x144e0821a cmp eax,1` / `0x144e0821d jl 0x144e081f0` (reject)
   - `0x144e08236 movsxd rcx,eax` / `add rcx,rbx` / `cmp rcx,rdx` / `jg reject`:
     the final sum is 64-bit (`win+1` sign-extended 32-bit wrapped value + N).
   On `be02991b`, `tools/parity/p16_agent38_host.cpp` (`can_advance_challenge`),
   `src/gameplay/search_collection.cpp` (`native_can_advance_challenge`) and
   `tools/gameplay/p06_search_rules_oracle.py` (`can_advance_challenge`) used
   `win + 1 < 1` and `(win + 1) + rounds > required_wins`. Pre-fix emulation
   evidence: `reports/evidence/fix12e/agent-24/exe_gate_differential_prefix_be02991b.json`
   reports 6/326 `can_advance` host-vs-exe mismatches (`win_intmax`, `rnd38`,
   `rnd96`, `rnd107`, `rnd114`, `rnd238`, all `win_count = 2147483647`: exe
   `false`, host `true`; `oracle_vs_exe` was 0 only because Python's unbounded
   sum exceeded `required_wins`). A large `required_wins = INT_MAX` with
   `win = INT_MAX-1` also exposes the 32-bit sum overflow. Pre-fix regression
   test run on `be02991b`: `FAILED (failures=3)`.
   `advance_challenge_rounds 0x144e13590` already modeled the wrap correctly in
   host (`win_plus_one_bits`), runtime and oracle.
2. **p16 slice on `be02991b` verified (pre-fix):** p16 core tests 22/22 OK
   (`test_p16_agent38_parity`, `test_p16_agent38_gates`,
   `test_fix12_agent36_p16_corpus_anchors`), p16 host tests 7/7 OK, anchors
   tool `status=pass` with 7/7 exe byte anchors match (including `0x144e1363e`,
   `0x144e13649`, `0x144e136a7`, `0x144e13654`, reroll `0x144df0c67`/`0x144df0c79`/
   `0x144df0c87`), parity gate `PARITY GATE PASS` 3/3 synthetic entries
   mismatches 0, full parity discovery 359 tests OK (skipped=4), scoring
   conformance unit tests 11/11 OK. Hashes on `be02991b`: host.cpp
   `98a09af4...`, emit.py `d27041a2...`, manifest
   `15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`,
   anchors tool `02022228...`, goldens fam `159be268...` 11,299 B, scoring
   `2db2e45e...` 19,664 B, search `71312167...` 10,755 B.
3. **Independent original-exe differential (new evidence):** original exe
   `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
   sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
   151,393,064 B. Emulated `0x144e13590`, `0x144e08170`; native `GetSkipCost`
   `0x144e0a690`; hooks only at lookup `0x144e0aec0`, SetLevelWinCount
   `0x144e12a30` (write `+0x274`, clamp <0), mark-dirty `0x144e0d290` (`+0x41a`),
   coin broadcast `0x142302eb0`. 326 vectors = 26 gate-table cases + 300
   deterministic random cases (seed 20270101). After the fix:
   `advance_challenge_rounds` host-vs-exe 0/326, oracle-vs-exe 0/326,
   host-vs-oracle 0/326; `can_advance_challenge` host-vs-exe 0/326,
   oracle-vs-exe 0/326, host-vs-oracle 0/326 (44 true); 31 advance success
   cases, all clear `+0x1dc`/`+0x1e0`, all rejections preserve both fields.
4. **Owner head is WIP, not final:** `reports/tasks/fix12e.md` is absent at
   `be02991b`; owner message says ctest/scoring 193/193 + p20 refresh plan still
   in progress; agent-20's message notes `tools/parity/par03_boundary_audit.py`,
   `tools/parity/par03_independent_exe_audit.py`, `analysis/parity/par03_boundary_vectors.json`
   are missing on `be02991b`, plus a26 p87 `levels.json` pin fix pending. These
   are outside the p16 slice and remain for owner/integrator.
5. **Residuals (unchanged, truthful):** p16 corpus is synthetic (model-derived),
   not an original runtime capture; live original capture BLOCKED; PS4 console
   PASS PENDING. The p16 host challenge helpers are local reference bindings
   for trace emission, not calls into the production search runtime (both now
   fixed identically). The host `advance_challenge_rounds` helper does not
   expose `SetLevelWinCount` `record+0x1a0` or broadcast side effects; these are
   modeled by `native_advance_challenge_rounds` and outside the p16 trace fields.
6. **Scoring conformance note:** only the pure-Python unit test for
   `fix12_agent43_cpp_exe_scoring_conformance.py` (11 tests) was run here;
   the 193/193 C++-vs-exe conformance run belongs to agent-43/owner build and
   was not independently re-run in this slice.

## Changes

On `agent-24/help-fix12e` (based on `be02991b`), commit "fix12e helper a24: fix
CanAdvanceChallenge int32 wrap ..." adds:

- `src/gameplay/search_collection.cpp`: `native_can_advance_challenge` now uses
  explicit `uint32` increment + `memcpy` to `int` and 64-bit sum compare
  (`win_plus_one` at `0x144e08212..0x144e0821d`, sum at `0x144e08236..0x144e0823f`).
  New sha256 `e7be6530d2cd05717c9863895d814ca8ca100fa376d4668cf0c19db3ff1fa12e`.
- `tools/parity/p16_agent38_host.cpp`: same fix in `can_advance_challenge`.
  New sha256 `14417fc26dbc7cdd1e63023f0bd26561a1a27cbd64e8fcd6d75f78d4bcfbeeec`
  (was `98a09af40a4cd7238dd4faf1751554c2e9002f5b140e2cbe3a8d2833da20b599`).
- `tools/gameplay/p06_search_rules_oracle.py`: `can_advance_challenge` uses
  `_i32(win + 1)` and the wrapped value in the sum. New sha256
  `fd8a69067e11449902399fbdd82f6a15130184b214171180d9af15dd9454d917`.
- `docs/gameplay/search_rules_recovered.md`: U10 pseudocode shows 32-bit
  `wrap32(win+1)` and 64-bit final compare + audit note.
- `tests/parity/test_fix12e_agent24_can_advance.py` (new, sha256
  `faeb6c518214f8098de4d5afd84adf0d9ea07fccebbafa947f5f51b9e7d82ecf`): 25
  explicit cases drive compiled host vector, `search::native_can_advance_challenge`
  and the p06 oracle against exe-derived expectations (INT_MAX wrap, INT_MAX-1
  with required_wins INT_MAX 64-bit sum, INT_MIN, negative cost option, empty
  present options, absent default options, all gates).
- `reports/evidence/fix12e/agent-24/`:
  `exe_gate_differential.py` (Unicorn differential tool),
  `exe_gate_differential.json` + `.txt` (post-fix pass),
  `exe_gate_differential_prefix_be02991b.json` + `.txt` (pre-fix fail, 6 mismatches),
  `exe_0x144e08170_0x144e13590_0x144e0a690_capstone.txt` (original exe disasm),
  `can_advance_regression_test.txt` (pass), `can_advance_regression_on_prefix.txt`
  (fails 3/3 on `be02991b`), `p16_core_tests*.txt`, `p16_host_tests*.txt`,
  `p16_corpus_anchors*.json/.txt`, `p16_gate*.txt`, `parity_full_suite*.txt`,
  `p06_oracle_tests_after_fix.txt`, `scoring_conformance_test.txt`.
- `reports/helpers/fix12e-agent-24.md`: this report.

No golden JSONL or manifest changes are needed: the p16 emitted traces are
unchanged (search flow uses `win_count = 0`), manifest sha256 remains
`15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d`; it does not
pin the host.cpp hash. Goldens remain fam `159be268...`, scoring `2db2e45e...`,
search `71312167...`.

## Verification

Environment: Windows RDP agent-24, Python 3.12.10, g++ MinGW-Builds 14.2.0,
unicorn 2.1.4, pefile 2024.8.26, capstone 5.0.7; original UE5 cache fetched with
`python bin\ps4-fetch.py ensure` (107 files).

On owner head `be02991b` (unmodified, pre-fix):
- `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_gates tests.parity.test_fix12_agent36_p16_corpus_anchors`
  -> `Ran 22 tests in 16.680s OK`.
- `python -m unittest tests.parity.test_p16_agent38_host` -> `Ran 7 tests in 88.385s OK`.
- `python tools\parity\fix12_agent36_p16_corpus_anchors.py --out ...` -> exit 0,
  `"status": "pass"`, 7/7 exe anchors match, corpus/model checks pass.
- `python tools\parity\run_parity.py gate --manifest tools\parity\p16_agent38_manifest.json --allow-coverage-gaps`
  -> `PARITY GATE PASS`, manifest sha256 `15fc9611...`, entries 3/3 synthetic
  (`fam_flow` 77/76, `scoring_flow` 169/168, `search_flow` 75/74), mismatches 0,
  coverage_gaps `['boot','title','menu','save','load','settings']`.
- `python -m unittest discover -s tests\parity -p "test_*.py"` -> `Ran 359 tests in 210.239s OK (skipped=4)`.
- `python -m unittest tests.parity.test_fix12_agent43_cpp_exe_scoring_conformance` -> `Ran 11 tests OK`.
- Pre-fix differential on `be02991b`: `status=fail ... can_advance(host_vs_exe=6 ...)`
  (evidence JSON/txt above); pre-fix regression test on `be02991b`:
  `Ran 3 tests ... FAILED (failures=3)` (`can_advance_regression_on_prefix.txt`).

On helper branch after fix:
- `python reports\evidence\fix12e\agent-24\exe_gate_differential.py --out reports\evidence\fix12e\agent-24\exe_gate_differential.json`
  -> exit 0, `status=pass total=326 advance(host_vs_exe=0 oracle_vs_exe=0 host_vs_oracle=0) can_advance(host_vs_exe=0 oracle_vs_exe=0 host_vs_oracle=0 true=44) success=31 cleared_ok=True reject_uncleared=True`.
- `python -m unittest tests.parity.test_fix12e_agent24_can_advance -v` -> `Ran 3 tests in 12.727s OK`.
- `python -m unittest tests.parity.test_p16_agent38_parity tests.parity.test_p16_agent38_gates tests.parity.test_fix12_agent36_p16_corpus_anchors`
  -> `Ran 22 tests in 19.390s OK`.
- `python -m unittest tests.parity.test_p16_agent38_host` -> `Ran 7 tests in 89.597s OK`.
- `python tools\parity\fix12_agent36_p16_corpus_anchors.py --out ...` -> `status=pass`.
- `python tools\parity\run_parity.py gate --manifest tools\parity\p16_agent38_manifest.json --allow-coverage-gaps`
  -> `PARITY GATE PASS`, 3/3, mismatches 0, manifest sha256 `15fc9611...`.
- `python -m unittest tests.gameplay.test_p06_search_rules` -> `Ran 40 tests in 1.693s OK`.
- `python -m unittest discover -s tests\parity -p "test_*.py"` -> `Ran 362 tests in 186.771s OK (skipped=4)`.

## Handoff / Next steps

- Owner a33: integrate the helper commit/files from `agent-24/help-fix12e`
  (`tools/parity/p16_agent38_host.cpp`, `src/gameplay/search_collection.cpp`,
  `tools/gameplay/p06_search_rules_oracle.py`, `docs/gameplay/search_rules_recovered.md`,
  `tests/parity/test_fix12e_agent24_can_advance.py`, evidence + report) into the
  final `agent-33/fix12e` head. Goldens and manifest are unchanged; any host.cpp
  hash note/pin must be refreshed to `14417fc2...` if one is added.
- After the final head is pushed: rerun p16 core/host tests, anchors tool, parity
  gate, the new regression test and the Unicorn differential against that exact
  SHA; verify `reports/tasks/fix12e.md` exists and includes the p16 evidence.
- Still open on `be02991b` outside this slice (per agent-20): add
  `tools/parity/par03_boundary_audit.py`, `tools/parity/par03_independent_exe_audit.py`,
  `analysis/parity/par03_boundary_vectors.json` (from 68d3eaf5/2ea1bd8d) and the
  a26 p87 `levels.json` pin fix (`51dc316c`), plus owner ctest / scoring 193/193
  verification.
- Residuals remain truthfully open: live original capture BLOCKED, PS4 console
  execution PENDING, p16 corpus synthetic.
