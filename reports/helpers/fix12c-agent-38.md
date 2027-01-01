# fix12c — helper agent-38: live original-exe reruns, a6 retry-save integration on fix12c head, and witness-ledger CLI fixes

## Summary

HELPER round on board task `fix12c`, branch `agent-38/help-fix12c`, base
owner `origin/agent-22/fix12c` @ `04cb1fcf` (F6 `GetRetryOpenLevelOptions`
truth table/precedence + `current_game_level` + a48 LP residual + a40 writer
evidence + a22c witness ledger). I did independent debug/review/verification
on a host where the original cache was restored (`python bin\ps4-fetch.py
ensure` -> `C:\dgps4-cache\original`, exe 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image_base
`0x140000000`) and delivered:

1. **Live reruns of every original-exe probe owner handoff step 3 asked for**
   (F6 reader probe, a40 writer probe `--check`, `p07_validate.py --exe`,
   full ctest and the p20 helper suite) plus the a6 retry-state probe. All
   PASS; the live probe JSONs differ from the committed references only in
   one host-path field each. Details/commands in
   `reports/evidence/fix12/agent38/live_reruns_summary.md`.
2. **a6 `6b9596ee` retry-save state machine integrated on fix12c head**
   (cherry-pick commit `8958243e`, author agent-6, 12 files +4717/-3):
   `RetryFrom*OnRetry` -> `ResetProgressForNewGame` (`0x144e106f0`) ->
   `GetRetryOpenLevelOptions` state machine, session policy/GameOver wiring,
   `StoryScriptRunner` command application, 6 new tests. This was explicitly
   still-needed fix12c scope in a20's 10:06:25Z #fix12c message and was absent
   from `04cb1fcf`. Fresh build + full `ctest` pass **201/201**;
   `dg_gameplay_session_tests` **57/57** (owner head was 51/51); r15/p20 pins
   unchanged. a20's later integration head `origin/agent-20/fix12` @
   `f6a226f7` (merges `944774aa` fix12c + `f6a226f7` a6) has byte-identical
   a6 source/test files (`git diff 8958243e origin/agent-20/fix12` on
   `retry_save_state.*`, `story_script_runner.*`,
   `test_retry_save_state.cpp` = empty; no a6-related diff in
   `main_game_session.cpp`).
3. **Witness-ledger CLI defects found by actually running it, fixed with
   regression tests** (commit `0ab15d04`, superset of the overlapping
   `display_path` fix independently made by helper a10 and the stale digest
   found by a10/a39):
   - plain `python tools\parity\fix12_agent22c_retry_witness_ledger.py` had
     `--ctest-output` default `None`, so it always reported `FAIL` ("C++
     witness line not observed") and **overwrote the committed PASS ledger
     evidence with a FAIL ledger** despite owner's report claiming a plain
     rerun is byte-identical PASS. Default is now the committed
     `reports/evidence/fix12/agent22c/f6_witness_ctest.txt`.
   - `ctest -V` / `--output-on-failure` output (`137: <line>` prefix) was not
     accepted as the witness line; now both raw executable output and
     prefixed output match.
   - `file_ref()`/final `print()` crashed with `ValueError:
     ...relative_to...` for `--ctest-output`/`--out` paths outside the repo or
     with a different `--repo`; now root-relative with a safe fallback.
   - added `tests/parity/test_fix12_agent22c_retry_witness_ledger.py`
     (4 unittest cases: default invocation, ctest-prefixed output outside
     repo, raw executable output, missing-witness-line clean FAIL).
4. **Independent static spot checks** with capstone/pefile of
   `ChallengeCheck` `0x144e0c370`, `ResetProgressForNewGame` `0x144e106f0`
   entry/guards and the reset path `0x144e10cb7..0x144e11204` against the
   owner/a6/a48 code comments (`disasm_spotchecks.txt`).

No functional mismatch was found in the integrated F6 truth
table/precedence, `current_game_level`, LP ctor/reset/new-game recompute or
`add_battle_xp` forwarding on this tree. Residuals stay honestly BLOCKED:
`B_RETRY_OPTION_BYTES` and `B_RUNTIME_CAPTURE` (no live original runtime
capture), `B_SHOW_GROWTH_LEFT` (undecoded thunk/unnamed fields), PS4 console
parity PENDING. This report does not claim any live runtime/console pass.

## Findings

### 1. Live original-exe probes reproduce owner/helper evidence

- **F6 reader** (`fix12_agent22_retry_open_level_options.py --exe`):
  `VERDICT: PASS`; byte_checks 65/65, call_checks 10/10, lea_checks 2/2,
  truth-table counts `{"From=NewGame?": 17, "From=Continue?": 4, "": 11}`,
  U16 vectors 10/10, capstone 5.0.7 disassembly (thunk `0x144d208e0`
  36 insns, impl `0x144e65a70` 109 insns, `ChallengeCheck` `0x144e0c370`
  17 insns, `ShippingDemoFlag` `0x144480680` 2 insns). Diff vs committed
  `reports/evidence/fix12/agent22/retry_open_level_options_probe.json`: only
  `u16_vector_crosscheck.path` (this host's repo path).
- **a40 writer probe** (`--check` against committed reference):
  `CHECK PASS`; named_entries 7/7, byte_anchors 115/115, call_checks 19/19,
  pdata_chunks 9/9, xrefs 10/10, writer_scan `CHECKED` (10/10 funcs),
  writer_sites 35, decoys 15, outcome_rows 16, outcome_counts
  `{"": 8, "From=NewGame?": 6, "From=Continue?": 2}`, `problems=[]`,
  `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`
  (matches committed reference).
- **`p07_validate.py --exe`**: `[data] hashes 5/5 PASS`, `[vectors]
  414/414 PASS units=30`, `[dossier] 30/30 resolved=18 partial=12 blocked=0`,
  `[constants] 111/111 PASS`, `[exe] 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS`.
- **a6 retry-state probe** on live exe: `VERDICT: PASS`; byte_checks 100/100,
  call_checks 17/17, jmp_checks 2/2, model_cases 23/23,
  bundle_commands_ok True. Diff vs committed
  `reports/evidence/fix12/agent6/retry_save_state_probe.json`: only
  `bundle_commands.path`.

### 2. a6 retry-save integration on fix12c head is sound and pin-neutral

- Cherry-pick of `6b9596ee` on `04cb1fcf` applied cleanly (fast-forward
  content; no conflict resolution needed). Files: `src/gameplay/
  retry_save_state.{h,cpp}` (new), `main_game_session.{h,cpp}` +46/-,
  `story_script_runner.{h,cpp}`, `src/gameplay/CMakeLists.txt`,
  `tests/gameplay/CMakeLists.txt`, `tests/gameplay/test_retry_save_state.cpp`
  (new, 962 lines), `tools/parity/fix12_agent6_retry_state_probe.py`,
  `reports/evidence/fix12/agent6/retry_save_state_probe.json`,
  `reports/helpers/fix12-agent-6.md`.
- Integration points reviewed against fix12c's LP/F6 work:
  - `default_session_policies().retry_open_level_options` keeps the existing
    `challenge_flag` lambda for non-engaged hosts and adds an engaged branch
    reading `rs.challenge_flag_3f0` / `byte_1b7` / `byte_1d4` / `byte_1b5`
    through the same `rec_scoring::get_retry_open_level_options` function.
  - GameOver Retry handler calls `ctx.progress->reset_progress_for_new_game()`
    (a48 LP reset: XP/difficulty -> effective XP -> CalcLevelForXP ->
    GetLevelRow -> LP=MaxLP=row.LP) and then, when `retry_state->engaged`,
    `rs.reset_progress_for_new_game()` and projects `+0x1b7/+0x1d4/+0x1b5`
    into context mirrors and records `retry_reset_state`. The two resets are
    independent subsystems in the original (`0x144e106f0` path handles both
    retry bytes and the `+0x24c/+0x250/+0x254` progress recompute) and the
    ordering leaves the F6 witness/D policy inputs consistent.
  - `run_full_round_scenario` binds the shared `retry_state` to
    `StoryScriptRunner` (`dynamic_pointer_cast` before the move into
    `deps.scripts`), so script-emitted `RetryFrom*OnRetry` events feed the
    same state the session GameOver handler consumes.
- New tests: `fix12_agent6_retry_command_branches_exact_bytes`,
  `fix12_agent6_reset_progress_branches_exact_bytes`,
  `fix12_agent6_default_policy_reads_state_when_engaged`,
  `fix12_agent6_story_runner_applies_retry_commands`,
  `fix12_agent6_gameover_retry_applies_reset_progress_state`,
  `fix12_agent6_end_to_end_runner_state_shared_with_session`.
  `dg_gameplay_session_tests.exe` now reports `Summary: 57/57 tests passed,
  0 failed checks` (was 51/51) and still prints the witness line
  `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4
  empty=11`.
- Pins after the cherry-pick are byte-identical to owner's tree: r15 trace
  file 37,533 B / sha256 `c009aa85...`; r15 hash `a6ce4727d645f155`,
  597 entries / 153 ticks; p20 trace 106,311 B / sha256 `f1d10cba...`;
  p20 golden `734a32b1...`; a21 reference flow 817 records / 146,282 B /
  `f0c5b600...`; a9 trace `f1d10cba...` (769 records).
- Cross-check with a20's integration: `origin/agent-20/fix12` @ `f6a226f7`
  already merged fix12c (`944774aa`) and a6 (`f6a226f7`); diff of the a6
  files against my `8958243e` is empty, confirming a6 landed identically on
  fix12c head.

### 3. Witness ledger defects (reproduced with real commands)

- **Plain invocation was broken.** Running
  `python repo\tools\parity\fix12_agent22c_retry_witness_ledger.py` with no
  args on `04cb1fcf` printed `cpp witness checked=False observed=None`,
  `PROBLEM: C++ witness line not observed in ctest output` and exit 1, and
  rewrote `reports/evidence/fix12/agent22c/f6_witness_ledger.{json,txt}` to a
  FAIL ledger (I restored those two files with `git checkout --`). Root
  cause: `--ctest-output` defaulted to `None`. Owner report's claim that a
  plain rerun is byte-identical PASS was therefore not reproducible.
- **Stale committed ctest digest.** The committed ledger records
  `cpp_verification.ctest_output.bytes=5556` / sha256 `2cad39ab...` (CRLF
  working-copy bytes on the owner host) for a committed LF-normalized
  `f6_witness_ctest.txt` of 5451 B / sha256 `e02c0693...`. Helpers a10 and
  a39 found/refreshed this independently (a10 branch changes the committed
  ledger JSON digest to 5451/`e02c0693...`).
- **`ctest -V` output not recognized.** My fresh `ctest -R
  "^gameplay\.session_controller$" -V` capture has `137: ` prefixes, which
  the strict `line.strip() == CPP_EXPECTED_LINE` check rejected. Raw
  executable output (`work\fix12c_a38_build\bin\dg_gameplay_session_tests.exe`,
  6302 B after a6) works and is what the committed file contains.
- **Outside-repo / alternate-root paths crashed.** Passing
  `--ctest-output C:\dgps4-a38\work\...` raised
  `ValueError: '...' is not in the subpath of 'C:\dgps4-a38\repo'` in
  `file_ref()`; passing `--out` in a temp dir crashed in the final
  `print(f"wrote: {out_path.relative_to(repo)...}")` (a10 also fixed this
  same print crash on their branch).
- Fix + tests on `agent-38/help-fix12c` (`0ab15d04`): default
  `--ctest-output reports/evidence/fix12/agent22c/f6_witness_ctest.txt`;
  accept exact or `"<n>: <line>"`-suffixed witness line; `file_ref(path,
  root)` with `os.path.relpath` fallback; safe `display_path`; new unittest
  module (4 cases). Note a20's integration head may already carry a10's
  smaller display_path fix; my commit adds the default-arg and ctest-prefix
  fixes and tests on top and should be taken as one unit.

### 4. Independent static spot checks (own capstone disasm)

- `ChallengeCheck` `0x144e0c370`: `call 0x144480680` (ShippingDemoFlag);
  demo true -> `al=0`; else `cmp byte [rbx+0x3f0], 1; jne -> al=0`; else
  `al=1`. Confirms low-byte `== 1` (not nonzero) and demo bypass.
- `ResetProgressForNewGame` `0x144e106f0`: if `!demo && byte[+0x3f0]==1`
  tail-jmp `0x144e0e970`; else `byte[+0x418]` or `byte[+0x419]` nonzero ->
  `0x144e1152d` (returns 0); pending token `dword[+0x1b0]` nonzero -> clear
  word `[+0x1b6]`, byte `[+0x1b8]`, qword `[+0x1c8]`, dword `[+0x1b0]`,
  call `0x144e0e090`, return 1. Matches a6 model's branch claims.
- Reset path `0x144e10cb7..0x144e11204`: saves `+0x24c/+0x250/+0x254`,
  restores difficulty, `xp = max(0, saved_xp)`, `0x144e0b670` max level,
  final-level Hard override via `rule+0x120 > 1 && [this+0x19c] ==
  rule+0x120`, `0x144e0ad70` effective XP, `0x144e07fb0` CalcLevelForXP,
  clamp `[1, max_level]`, `0x144e0b130` GetLevelRow, `0x144e05e50`
  ApplyLevelRow (LP/MaxLP = row.LP). Matches
  `MemoryProgressService::reset_recovered_progress_baseline()`.

### 5. Blockers (unchanged, truthfully not passed)

- `B_RETRY_OPTION_BYTES`: static writer sites and post-reset outcomes are
  pinned; live per-result byte state at the reader was not captured from the
  original runtime. BLOCKED.
- `B_RUNTIME_CAPTURE`: no live original runtime capture or PS4 console
  capture was performed here; all evidence is static original-exe bytes plus
  host build/tests. BLOCKED.
- `B_SHOW_GROWTH_LEFT` and PS4 console parity: PENDING/BLOCKED.

## Changes

- Commit `8958243e` (author agent-6, cherry-picked onto `04cb1fcf`):
  a6 `6b9596ee` retry-save state machine slice (12 files, +4717/-3):
  `src/gameplay/retry_save_state.{h,cpp}`, session/policy/GameOver/
  `StoryScriptRunner` wiring, 6 tests, probe tool + evidence + helper report.
- Commit `0ab15d04` (agent-38):
  - `tools/parity/fix12_agent22c_retry_witness_ledger.py`: default
    `--ctest-output`, ctest-prefixed witness acceptance, `file_ref` root/
    relpath fallback, `display_path` print guard.
  - `tests/parity/test_fix12_agent22c_retry_witness_ledger.py` (new, 4
    unittest cases).
- Evidence `reports/evidence/fix12/agent38/`:
  `live_reruns_summary.md`, `live_f6_reader_probe/retry_open_level_options_
  probe.json` + `..._disasm.txt`, `live_agent6_retry_save_probe/
  retry_save_state_probe.json`, `live_p07_validate.txt`,
  `ctest_full_after_a6.txt`, `f6_witness_ctest_live.txt` (57-test output),
  `f6_witness_ledger_live.json` + `.txt` (ledger PASS on the 57-test output),
  `disasm_spotchecks.txt`.
- This report. No edits to owner evidence/reports, main, or other agents'
  files.

## Verification

All commands run on `C:\dgps4-a38`, branch `agent-38/help-fix12c` at
`0ab15d04` (build dir `work\fix12c_a38_build`, CMake Release Ninja, MinGW
g++ 14.2.0).

- Build: `cmake -S repo -B work\fix12c_a38_build -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
  -DDG_BUILD_TESTS=ON` then `cmake --build work\fix12c_a38_build -j 8` ->
  exit 0.
- Full host tests after a6 cherry-pick:
  `ctest --test-dir work\fix12c_a38_build --output-on-failure -j 8` ->
  **100% tests passed, 0 tests failed out of 201** (31.56 s; saved
  `ctest_full_after_a6.txt`). Pre-cherry-pick head also 201/201 (34.64 s).
- Session target `dg_gameplay_session_tests.exe` -> **57/57 tests passed, 0
  failed checks**; witness line unchanged.
- Witness ledger on fresh 57-test output: verdict **PASS**, problems `[]`,
  a22 probe ok, a40 probe ok, witness checked True; ledger JSON 64,940 B.
- Python parity tests: `python -m unittest
  tests.parity.test_fix12_agent22c_retry_witness_ledger` -> 4 tests OK;
  six modules (`test_p20_agent47_scoring_flow_audit`,
  `test_p20_agent21_reference_flow`, `test_p20_agent31_acceptance`,
  `test_p20_agent9_host_integration`, `test_fix12_agent40_retry_writers_probe`,
  new ledger test) -> `Ran 91 tests ... OK (skipped=2)`; a40 module alone
  10 tests OK.
- Live exe probes (original cache restored): F6 reader PASS (65/65 bytes,
  10/10 calls, 2/2 lea, 10/10 U16, truth 17/4/11), a40 writer `--check`
  PASS (canonical sha `bf93827b...`), `p07_validate.py --exe` OVERALL PASS
  (5/5 hashes, 414/414 vectors, 30/30 dossier, 111/111 constants, 88/88 +
  14/14 exe), a6 probe PASS (100/100 bytes, 17/17 calls, 2/2 jmps, 23/23
  model cases).
- p20 suite on the post-a6 tree: a47 `checks passed: 79/79 RESULT: PASS`;
  a31 `check` pass=true 9/9 checks, `golden` + `check-golden` exit 0; a9
  `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=f1d10cba...
  records=769`; a21 oracle 63/63, deterministic=true, 817 records, 146,282 B,
  sha256 `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`,
  2 runs identical.
- Pins after a6: r15 file 37,533 B sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`
  (hash `a6ce4727d645f155`, 597/153); p20 trace 106,311 B sha256
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`;
  p20 golden sha256 `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`.
- Cross-check vs a20 head: `git diff 8958243e origin/agent-20/fix12` on a6
  files empty.

## Handoff / Next steps

- Owner a22 / integrator a20: a20's `agent-20/fix12` @ `f6a226f7` already
  contains fix12c (`944774aa`) and a6 (`f6a226f7`) with the same a6 code as
  `8958243e`; no extra cherry-pick needed for a6 if that head is kept. Please
  merge `0ab15d04`'s witness-ledger CLI fix + unittest (or fold into a20's
  head), and refresh the committed `agent22c/f6_witness_ctest.txt` /
  ledger digest for the 57-test session output (owner ledger currently still
  has the 51-test CRLF digest 5556/`2cad39ab...`; a10's branch has the
  5451/`e02c0693...` LF digest; my live ledger is
  `reports/evidence/fix12/agent38/f6_witness_ledger_live.json` on the fresh
  6302-B 57-test output sha256 `c751bb82...`).
- Re-run `ctest` + the witness ledger after merging helper branches a1, a10,
  a39, a48 (they carry LP probes, F6 emulation witness, reset final-level
  test and ledger refresh; none overlap my a6 integration or ledger CLI
  tests). Do not duplicate their LP/F6 vector work.
- Keep `B_RETRY_OPTION_BYTES`, `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT` and
  PS4 console parity open until a live runtime capture / console run supplies
  evidence; do not promote static evidence to a live pass.
