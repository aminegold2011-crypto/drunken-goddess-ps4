# fix12c — agent-10 helper: independent F6 / LP residual verification and evidence audit

## Summary

Independent helper verification of owner `agent-22/fix12c` at
`04cb1fcfb038bd3a04a8756617349542908fcdfe` (base `agent-20/fix12` @
`c73d1677`), delivered on `agent-10/help-fix12c` rebased onto the owner tip.

- Built the exact owner head from a fresh worktree
  (`C:\dgps4-a10\work\owner_fix12c_wt` -> `work\owner_fix12c_build`) with
  CMake 3.31.6 + Ninja + MinGW g++ 14.2.0 (Release, `DG_BUILD_TESTS=ON`):
  `ctest` **201/201 passed**; `dg_gameplay_session_tests` **51/51 passed**
  with witness line `base_rows=64 raw_rows=210 counts new=49 continue=4
  empty=11`.
- Re-ran the original shipping executable probes on this host
  (`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  a22 F6 reader probe **PASS** (65/65 bytes, 10/10 calls, 2/2 lea, truth
  table 17/4/11, U16 10/10), a40 writer probe **PASS** and `--check` matches
  the committed evidence (canonical sha256
  `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`),
  p07 validator **OVERALL PASS** (5/5 hashes, 414/414 vectors, 30/30
  dossier, 111/111 constants, 88/88 exe + 14/14 data checks).
- Independently regenerated r15 and p20 traces/golden are **byte-identical**
  to the owner artifacts (`git hash-object` identical: `deae8210...`,
  `a8879301...`, `b1e88e38...`). p20 agent-47 audit 79/79 PASS, trace
  validate / check-golden / run_parity PASS, 35 targeted parity tests OK,
  reference flow 63/63 checks / 817 records deterministic
  (`f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`).
- Found and fixed two evidence-hygiene defects on the helper branch: a stale
  `cpp_verification.ctest_output` hash/size inside the committed
  `f6_witness_ledger.json`, and a `ValueError` crash when the witness-ledger
  tool writes `--out`/`--out-text` outside the repository. No game/session
  source logic was altered.

## Findings

### F6 / LP / add_battle_xp behavior confirmed against owner head

- F6 `GetRetryOpenLevelOptions` implementation `0x144e65a70..0x144e65be6`,
  thunk `0x144d208e0`, `ChallengeCheck` `0x144e0c370`, shipping demo flag
  `0x144480680` false. Precedence confirmed by independent probe disassembly
  and 32-row truth sample: missing GI/subsystem -> `From=NewGame?`;
  `+0x3f0` low byte == 1 (or `bChallengeChoiceOnly`) -> `""`; `+0x1b7` low
  byte != 0 -> `From=Continue?`; `+0x1d4`/`+0x1b5` low byte != 0 -> `""`;
  else `From=NewGame?`. Full 64-row C++ witness table matches
  (new=49, continue=4, empty=11) across `rec_scoring`, the `scoring_ui`
  duplicate and `SessionContext`.
- LP residual: `ProgressSnapshot` defaults `lp = max_lp = 0`, host-only
  `initial_lp` is gone, and reset/new-game recompute effective difficulty,
  XP threshold, `CalcLevelForXP`, clamp `[1,20]`, then DT row LP via
  `ApplyLevelRow 0x144e05e50`. The r15 fresh-subsystem GameOver reset row
  records `K[40] @1252 lp=0`; reset matrix (XP 0/L1/LP0, Normal 63/L3/LP1,
  Hard 63/L2/LP0, Hard 71/L3/LP1, Normal 413/L10/LP3, XP -25/L1/LP0) is
  covered by `test_main_game_session_results.cpp` and passes.
- `MemoryProgressService::add_battle_xp` forwards `current_game_level` and
  the 20-row DT level table to `rec_scoring::add_battle_xp`; level-up LP
  carry semantics verified by passing session tests.
- Trace pins verified on the exact head: r15
  `analysis/gameplay/r15_full_round_trace.txt` = 597 entries / 153 ticks /
  hash `a6ce4727d645f155`, 37,533 bytes LF, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`
  (seed 12345 `581e1b878bc2cfbb`); p20
  `analysis/parity/p20_full_playthrough.trace.jsonl` = 769 records / 767 body
  / 106,311 bytes, sha256
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`;
  `analysis/parity/p20_trace_golden.json` = 2,624 bytes, sha256
  `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`.

### Evidence-hygiene defects found and fixed on `agent-10/help-fix12c`

1. **Stale ctest-output digest in committed witness ledger.** Owner
   `reports/evidence/fix12/agent22c/f6_witness_ledger.json` recorded
   `cpp_verification.ctest_output` as 5,556 bytes /
   `2cad39ab039ca7230266e52c39f7861103efcff49dff016f83a68c6df862b4f0`,
   while the committed `reports/evidence/fix12/agent22c/f6_witness_ctest.txt`
   is 5,451 bytes /
   `e02c0693e28ab1866c9255a002408d3fb8d9fe909627ea1d72cd632d77d10faf`.
   Regenerating the ledger with `--ctest-output
   reports\evidence\fix12\agent22c\f6_witness_ctest.txt` updates only those
   two fields (JSON now 64,936 bytes, sha256
   `9c3321ac31a6f9ce97b04853eb3bd500c7fb55308cf561b9bd1d8f22b78ac411`;
   TXT unchanged). The owner report's JSON hash `a5995d59...` and its
   "rerun byte-identical" statement were therefore stale before this fix.
2. **Witness-ledger tool crashes for output paths outside the repo.**
   `tools/parity/fix12_agent22c_retry_witness_ledger.py` called
   `Path.relative_to(repo)` unguarded when printing written paths; passing
   `--out C:\dgps4-a10\work\agent10_ledger_check.json` raised
   `ValueError: ... is not in the subpath`. Patched with a `display_path()`
   fallback to absolute path; rerun exits 0 and writes byte-identical JSON
   (`9c3321ac...`).

### Pre-existing base failures (not fix12c regressions)

Reproduced identically on clean base worktree `c73d1677` and on owner head /
helper branch:

- `tests.parity.test_p16_agent38_parity`: 11 tests ran, 3 failures
  (`test_replays_execute_byte_identically_to_goldens`,
  `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
  `test_write_corpus_regenerates_committed_files_byte_for_byte` with
  `KeyError: 'coins'`).
- `tests.parity.test_p16_agent38_host.HostHookCompileTests.test_fam_binding_when_recovered_runtime_is_merged`:
  1 failure (`AssertionError: 1 != 0`).

These do not come from fix12c and do not affect the 201/201 CTest result or
the targeted fix12c/p20 suites, but a blanket "all Python parity tests pass"
claim would be wrong on this lineage.

### Residuals still BLOCKED (truthful)

- `B_RETRY_OPTION_BYTES`: live per-result bytes at
  `GetRetryOpenLevelOptions` time were not captured from the original
  runtime; only static exe bytes/writer sites and 16-case post-reset outcome
  model exist.
- `B_RUNTIME_CAPTURE`: no live original runtime trace was captured.
- `B_SHOW_GROWTH_LEFT` body/unrecovered fields and PS4 console parity remain
  open; no console PASS is claimed anywhere in helper evidence.

## Changes

Rebased `agent-10/help-fix12c` onto owner head `04cb1fcf` (no competing
source tree, no src/gameplay changes):

- `tools/parity/fix12_agent22c_retry_witness_ledger.py`: `display_path()`
  fallback so `--out`/`--out-text` outside the repo print absolute paths
  instead of crashing; ledger JSON and TXT outputs unchanged.
- `reports/evidence/fix12/agent22c/f6_witness_ledger.json`: regenerated;
  `cpp_verification.ctest_output` corrected to 5,451 bytes /
  `e02c0693e28ab1866c9255a002408d3fb8d9fe909627ea1d72cd632d77d10faf`
  (new file sha256 `9c3321ac...`).
- New helper evidence under `reports/evidence/fix12/agent-10/`:
  `retry_open_level_options_probe.json` + `retry_open_level_options_disasm.txt`
  + `a22_probe_run.txt` (fresh host a22 probe, VERDICT PASS; probe JSON sha256
  `794663db...` differs from owner a22 JSON only in the recorded host
  `scoring_vectors.json` absolute path);
  `retry_writers_probe.json` + `a40_probe_run.txt` (fresh a40 check PASS,
  file sha256 `0f55aab7...`);
  `p07_validate_exe.txt` (OVERALL PASS);
  `p20_agent21_reference_flow_evidence.json` (63/63 checks, 817 records,
  deterministic, sha256 `679651d6...`);
  `p20_validation.txt`, `p20_parity_unittests.txt`,
  `owner_fix12c_ctest.txt`, `owner_fix12c_session_tests.txt`,
  `helper_branch_ctest.txt`, `witness_ledger_run.txt`,
  `independent_verification_summary.json`.
- This report.

## Verification

Commands run (repo root `C:\dgps4-a10\repo`, fresh owner worktree
`C:\dgps4-a10\work\owner_fix12c_wt`, build dirs
`work\owner_fix12c_build` and `work\fix12c_a10_build`):

```powershell
git fetch origin agent-22/fix12c:refs/remotes/origin/agent-22/fix12c
git worktree add --detach C:\dgps4-a10\work\owner_fix12c_wt origin/agent-22/fix12c
cmake -S C:\dgps4-a10\work\owner_fix12c_wt -B C:\dgps4-a10\work\owner_fix12c_build `
  -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON
ninja -C C:\dgps4-a10\work\owner_fix12c_build -j 8        # 667/667 steps OK
ctest --test-dir C:\dgps4-a10\work\owner_fix12c_build -j 4 # 100% tests passed, 0 failed out of 201
C:\dgps4-a10\work\owner_fix12c_build\bin\dg_gameplay_session_tests.exe
# Summary: 51/51 tests passed, 0 failed checks
# fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11
python tools\parity\fix12_agent22c_retry_witness_ledger.py `
  --ctest-output reports\evidence\fix12\agent22c\f6_witness_ctest.txt
# verdict: PASS; agent22 probe ok=True rows=32 extra=13; agent40 ok=True
# outcome_rows=16 counts={'': 8, 'From=NewGame?': 6, 'From=Continue?': 2};
# cpp witness checked=True
python tools\parity\p20_agent47_scoring_flow_audit.py `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl   # checks 79/79, RESULT: PASS
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
$env:DG_P20_21_BUILD_DIR="C:\dgps4-a10\work\owner_fix12c_build"
python -X utf8 -m unittest tests.parity.test_p20_agent47_scoring_flow_audit `
  tests.parity.test_p20_agent21_reference_flow tests.parity.test_fix12_agent40_retry_writers_probe
# Ran 35 tests ... OK
$exe="C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools\parity\fix12_agent22_retry_open_level_options.py --exe $exe `
  --out reports\evidence\fix12\agent-10     # VERDICT: PASS (byte 65/65, call 10/10, lea 2/2, u16 10/10)
python tools\parity\fix12_agent40_retry_writers_probe.py --exe $exe `
  --check reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet # CHECK PASS
python tools\gameplay\p07_validate.py --exe $exe    # OVERALL PASS
ninja -C C:\dgps4-a10\work\fix12c_a10_build -j 8
ctest --test-dir C:\dgps4-a10\work\fix12c_a10_build -j 4  # helper branch: 201/201 passed (14.18 s)
```

Artifact cross-checks: `git hash-object` on our regenerated r15 trace, p20
trace and p20 golden equals the owner-committed blobs
(`deae821092658e32c3f8a9b7c324ca8c5928bcbd`,
`a8879301c8084cc1df723590ac3ba25237a62f5e`,
`b1e88e3896d303a1b97edb561306f2f435939106`); file sizes/sha256 match the
values in Findings. Fresh reference-flow run recorded 2 identical runs
(146,282 bytes, 817 records, sha256 `f0c5b600...`, bar_round 597/153/
`a6ce4727d645f155`, oracle 63/63 true).

## Handoff / Next steps

1. Owner `agent-22`: cherry-pick the helper commit (or take just the
   `fix12_agent22c_retry_witness_ledger.py` patch + regenerated
   `f6_witness_ledger.json`) and update the ledger JSON hash in
   `reports/tasks/fix12c.md` from `a5995d59...` to `9c3321ac...`; otherwise
   leave the owner tree as-is and note the stale ctest digest in the ledger.
2. Integrators: `agent-22/fix12c` is independently verified at `04cb1fcf`
   (201/201 CTest, witness ledger PASS, original-exe probes PASS, p20
   audit/validation PASS, byte-identical trace/golden regeneration). Merge it
   as the fix12 slice C; do not merge helper branch as a competing final tree.
3. Keep `B_RETRY_OPTION_BYTES` / `B_RUNTIME_CAPTURE` / `B_SHOW_GROWTH_LEFT`
   and PS4 console parity open until live runtime/console evidence exists.
   Re-run the three original-exe commands above on any host where
   `C:\dgps4-cache\original` is restored.
