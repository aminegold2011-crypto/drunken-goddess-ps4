# fix12 — helper verification report, agent-47 (round 2, independent final review)

## Summary

Independent helper verification of board task `fix12` on the owner final tree
`origin/agent-20/fix12` @ `e4803e4d` (source tree
`168120a5f6b9ec46497091e4d248b481722fbfdc`), from a clean detached worktree
(`C:\dgps4-a47\work\wt-a47-fix12final`) freshly built
Release/Ninja/g++ 14.2.0 (`C:\dgps4-a47\work\build-a47-fix12final`), compared
against the original shipping exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
`C:\dgps4-cache\original`).

The owner final tree is **validated for everything it claims** on a fresh
build: ctest 206/206, session tests 71/71, pin audit 54 pins / 0 stale with 3
artifacts OK, p20 trace 770 records / 106,429 B / sha256 `a079ce1b…` byte-identical
across 3 fresh runs and to the committed trace/golden, r15 pins
`84d8b725fc947348` (598 entries / 153 ticks) and `e8295db5d337a882`,
reference flow `e11f4bbe…` (818 records), par03 boundary 171/171 +
independent exe audit 216/216, p07 PASS, audits a16 40/40, a49 72/72,
a28 45/45, a57 8/8, a37 59/59, a53 36/36, a52 42/42, a6 93/93, a19 7/7,
a9 26/26, duplicate guard 466 tests / 0 duplicates, parity unittests 410 OK
(skipped 4).

However, two **real remaining defects on `e4803e4d`** were confirmed by
independent reproduction (neither is listed in the owner report at `e4803e4d`):

1. **D1 — clean-checkout story EOL check failure (OPEN on owner final, FIXED on preview).**
   `python tools\assets\compile_story.py --check` exits rc=1 on a clean
   worktree: `.gitattributes` normalizes `analysis/gameplay/event_command_schema.json`
   to LF (sha256 `d53eb1ef…`), but the committed `story_bundle.json` /
   `story_index.json` and `src/story/src/bundle.cpp` (`kCommandSchemaSha256`)
   were compiled from the CRLF bytes (sha256 `553d6405…`), so the check
   recomputes mismatching hashes and fails.
2. **D2 — T27 `BustBoth` → `CS_Battle_Draw` → `RestartMainGame` does not reset
   actor status mirrors (OPEN on owner final, FIXED on preview).**
   Original `RestartMainGame 0x144df5ed0` clears the busted byte at
   `[status+0x120]` (`0x144df5f36: mov byte ptr [rax+0x120], 0`) and calls
   `0x144dab010(status, 0, 0)` for **both** actor slots `[rdi+0xb0]` and
   `[rdi+0xb8]` (`0x144df5f05`, `0x144df5f16`, `0x144df5f49`), which zeroes
   current (`+0x124`), prev (`+0x128`) and refreshes the percent (`+0x130`).
   The owner tree's `plan.runs_restart_main_game` block resets other state but
   omits `player_intoxication`, `fam_intoxication`, `last_player_busted`,
   `last_fam_busted`, `overkill_excess`, `battle_alcohol_score` (0 occurrences
   of `c.player_intoxication = 0;` in the base file; a1's audit run against
   the base repo with the original exe reports **23/31, 8 failed**).

Both fixes were already produced after the owner final on a52's round-7 branch
(`origin/agent-52/help-fix12` @ `9df2703c`): a8 story EOL check (`bf045598`,
from `agent-8 4dbe1b6f`) and a1 restart reset (`f40f0beb`, from `agent-1
95606468`). I cherry-picked both onto the owner final tree on my helper branch
`agent-47/help-fix12` (`03d9812b`, `ff51e42f`) and independently re-verified
on a fresh build of the resulting tree: **37/37 checks rc=0**, including
`compile_story --check` rc=0, a1 audit **38/38**, the new regression test,
ctest 206/206, session tests 72/72, parity 410 OK and **all pins byte-identical**
(r15 598/153/`84d8b725fc947348`, p20 770/106,429/`a079ce1b…`, golden, reference
flow 818/`e11f4bbe…`). Fix is trace-neutral and needs no pin refresh.

The branch `agent-47/help-fix12` is a fast-forward of the previous helper tip
`b590bd1f` and can be cherry-picked or merged by the owner/integrator before
`fix12` goes to `main`.

## Findings

### Base tree `e4803e4d` — independently reproduced results

Raw evidence: `reports/evidence/fix12/agent-47-r2/base/`, script
`reports/evidence/fix12/agent-47-r2/verify.ps1` (final revision used for
preview), notes `reports/evidence/fix12/agent-47-r2/rerun_notes.txt`.

| check | base `e4803e4d` | preview `ff51e42f` |
| --- | --- | --- |
| ctest (fresh build) | 206/206 passed | 206/206 passed |
| `dg_gameplay_session_tests.exe` | 71/71 | 72/72 (new a1 regression test) |
| pin audit | PASS, 54 pins, 0 stale/missing, 3 artifacts OK | PASS, identical pins |
| p20 trace validate / golden / run_parity | PASS, 770 rec, 106,429 B, `a079ce1b…` | PASS, identical |
| p20 fresh runs (×3) + committed | identical `a079ce1b…` (script check added in rev 2) | identical `a079ce1b…` |
| p20 agent31 acceptance (2 runs) | PASS after CLI fix (see note) | PASS, identical=True, `a079ce1b…` |
| p20 agent9 host integration | PASS 10/10 after `--build-dir` (skipped=[] ) | PASS 10/10 skipped=[] |
| p20 agent47 scoring flow audit | 79/79 PASS | 79/79 PASS |
| p20 agent35 audit | verdict PASS | verdict PASS |
| reference flow | 818 rec, 146,463 B, `e11f4bbe…`, 63 checks | identical |
| r15 full_round (20261229) | 598 entries / 153 ticks / `84d8b725fc947348` | identical |
| r15 seed 12345 | `e8295db5d337a882` | identical |
| par03 boundary audit | 171/171 boundary (178 checks), 7/7 defect probes, open=0 | identical |
| par03 independent exe audit | 216/216 PASS | 216/216 PASS |
| p07 validation | OVERALL PASS | OVERALL PASS |
| a16 overkill-busted audit | 40/40 | 40/40 |
| a49 retry-branch audit | 72/72 PASS | 72/72 PASS |
| a28 abort callback audit | 45/45 | 45/45 |
| a57 overkill exe audit | 8/8 PASS | 8/8 PASS |
| a37 growth widget audit | 59/59 | 59/59 |
| a53 polarity audit | 36/36 PASS | 36/36 PASS |
| a52 polarity/bridge audit | 42/42 PASS | 42/42 PASS |
| a6 coin-flow order audit | 93/93, decoded sha `4033434e…` | 93/93 |
| a19 result-command audit | 7/7, 1 run, trace `84d8b725fc947348` | 7/7 |
| a9 save/load audit | 26/26 after `--build-dir` | 26/26 |
| duplicate DG_TEST guard | 144 files / 466 tests / 0 dup | 144 files / 467 tests / 0 dup |
| `compile_story.py --check` | **FAIL rc=1 (D1)** | **PASS rc=0** |
| a1 restart reset audit | **23/31, 8 failed (D2)** | **38/38** |
| `tests.assets.test_compile_story_eol_check` | n/a (test added by fix) | 4 tests OK |
| parity unittest discover | 410 tests OK (skipped=4) | 410 tests OK (skipped=4) |
| verify.ps1 summary | 36 checks, 3 non-zero (2 script CLI bugs + D1) | 37 checks, 0 non-zero |
| T27 RestartMainGame actor reset | **missing** | present (`main_game_session.cpp:2942-2947`) |

Note on base script bugs (script-only, not product defects): the first base
run's `verify.ps1` revision passed the wrong CLI shape for `a9_save`
(missing `--build-dir`), `p20_agent9` (missing `--build-dir`, gave
`skipped=['linkage']`) and `p20_agent31` (non-JSON runner argv, rc=2). I fixed
the script and re-ran those three checks against the base build; all three
then returned rc=0 with the same pins (outputs overwritten in `base/`, see
`rerun_notes.txt`). `base/summary.json` is the raw first-run summary; the only
real product failure in it is `compile_story_check` rc=1.

### D1 — clean-checkout story EOL failure on `e4803e4d` (confirmed real)

- Command: `python tools\assets\compile_story.py --check` in the fresh
  detached worktree (clean checkout, `.gitattributes` line 3 `* text=auto
  eol=lf`; `git check-attr` shows `event_command_schema.json: eol: lf`).
- Result: rc=1, `ok:false`, `mismatches`:
  `story_bundle.json expected … 1292aa… got … 07185b…` and
  `story_index.json expected … b90cff… got … b58760…`.
- Cause verified with Python hashing: worktree schema LF sha256
  `d53eb1efd5288e85…`; CRLF-normalized schema sha256
  `553d6405eecd18e0…`, which equals `kCommandSchemaSha256` in
  `src/story/src/bundle.cpp:37-38` and the hashes committed in
  `analysis/gameplay/story_bundle.json` (`07185bc0…`) / `story_index.json`
  (`b587603b…`). The check hashes the LF worktree bytes, so every clean clone
  fails even though the committed artifacts are self-consistent.
- Impact: clean CI/checkout reproducibility of the story bundle check; owner
  report did not list this failure.
- Fix on preview (`03d9812b`, a8 `bf045598`): `tools/assets/compile_story.py`
  retries an alternate-EOL (LF→CRLF) schema encoding when the direct hashes
  mismatch and reports `schema_eol_equivalent:true, variant:"lf->crlf"`;
  `tests/assets/test_compile_story_eol_check.py` covers the behavior;
  `docs/gameplay/story_bundle.md` documents it.
- Preview result: rc=0,
  `{"ok":true,"checked":true,"scripts":126,"bundle_sha256":"07185bc0…",
  "index_sha256":"b58760…","schema_sha256_worktree":"d53eb1ef…",
  "schema_sha256_used":"553d6405…","schema_eol_equivalent":true,
  "schema_eol_variant":"lf->crlf","mismatches":[]}`; the 4 unit tests pass.

### D2 — T27 RestartMainGame actor-status reset missing on `e4803e4d` (confirmed real)

Independent original-exe disassembly (Capstone 5.0.9, pefile 2024.8.26; script
and full output in `reports/evidence/fix12/agent-47-r2/original_exe/`):

```
0x144df5ed0 len 176            ; RestartMainGame
0x144df5f05: mov rax, qword ptr [rdi + 0xb0]      ; actor slot 0
0x144df5f0c: lea rbx, [rsp + 0x20]
0x144df5f11: mov qword ptr [rsp + 0x20], rax
0x144df5f16: mov rax, qword ptr [rdi + 0xb8]      ; actor slot 1
0x144df5f1d: mov qword ptr [rsp + 0x28], rax
0x144df5f22: mov rcx, qword ptr [rbx]
0x144df5f25: test rcx, rcx
0x144df5f28: je 0x144df5f4e
0x144df5f2a: mov rax, qword ptr [rcx + 0x340]     ; status
0x144df5f31: test rax, rax
0x144df5f34: je 0x144df5f4e
0x144df5f36: mov byte ptr [rax + 0x120], 0        ; clear busted flag
0x144df5f3d: xor r8d, r8d
0x144df5f40: mov rcx, qword ptr [rcx + 0x340]
0x144df5f47: xor edx, edx
0x144df5f49: call 0x144dab010                      ; (status, 0, false)
0x144df5f4e: add rbx, 8
0x144df5f52: lea rax, [rsp + 0x30]
0x144df5f57: cmp rbx, rax
0x144df5f5a: jne 0x144df5f22                       ; both slots
```

```
0x144dab010: mov eax, dword ptr [rcx + 0x124]      ; +0x124 current
0x144dab01f: mov dword ptr [rcx + 0x128], eax      ; +0x128 prev = old current
0x144dab025: xor eax, eax
0x144dab027: test edx, edx                         ; edx = 0 from callers
0x144dab029: cmovg eax, edx                        ; max(0, edx) = 0
0x144dab02c: mov dword ptr [rcx + 0x124], eax      ; current = 0
0x144dab032: test r8b, r8b                         ; r8b = 0
0x144dab037: mov dword ptr [rcx + 0x128], eax      ; prev = 0
```

`IsFamOverkill 0x144df26b0` also requires `byte [rdx+0x120] == 0`
(`0x144df273c: cmp byte ptr [rdx + 0x120], 0`), so leaving a stale busted
flag/overkill mirrors after a both-bust restart affects the next Cheer's
overkill/coin behavior.

Port evidence:

- Base `src/gameplay/main_game_session.cpp` `plan.runs_restart_main_game`
  block at lines 2920-2934; the portable file has zero occurrences of
  `c.player_intoxication = 0;` (grep count 0). The block sets
  `start_game_phase_finished_opening = true` / `start_game_phase_restart = true`
  but not the actor mirrors.
- Running the a1 audit tool (introduced by the fix commit) against the base
  repo with the original exe:
  `python tools\gameplay\fix12a_agent1_restart_reset_audit.py --exe <orig.exe>
  --repo C:\dgps4-a47\work\wt-a47-fix12final` → **rc=1, 23/31 checks passed,
  8 failed** (six missing reset assignments, the combined
  “all six actor-status mirrors reset inside the plan.runs_restart_main_game
  body before T27 flag” check, and missing regression test). Saved as
  `base/a1_restart_reset_audit_on_base.txt`.
- Fix on preview (`ff51e42f`, a1 `f40f0beb`): `main_game_session.cpp:2942-2947`
  adds `c.player_intoxication = 0; c.fam_intoxication = 0;
  c.last_player_busted = false; c.last_fam_busted = false;
  c.overkill_excess = 0; c.battle_alcohol_score = 0;` inside the
  `plan.runs_restart_main_game` block with the 0x144df5ed0/0x144dab010
  comments; adds regression test
  `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags` and
  updates the `r15_cheer_bust_routing_bartender_and_both` post-restart
  expectations to 0/false (mirroring the original reset). Conflict in
  `tests/gameplay/test_main_game_session_results.cpp` resolved by keeping the
  owner's tests, applying only the a1 expectation hunk and appending the new
  regression test.
- Preview result: a1 audit **38/38 PASS**; `dg_gameplay_session_tests` 72/72;
  r15/p20 traces unchanged (the pinned scenarios do not enter the restart
  branch), so the fix is trace-neutral.

### Not defects (confirmed owner claims on fresh build)

- a16 player-busted gate in `scoring.cpp` is present and a16 audit is 40/40;
  `a57_overkill_exe_audit` 8/8 includes
  `is_fam_overkill_player_status_byte_0x120_must_be_zero`.
- `apply_retry_save_state` gating present; a49 audit 72/72.
- a37 growth-widget consumer wired (`wc` growth tests in ctest); a37 audit
  59/59; pins unchanged.
- `docs/parity_playthrough.md` rows corrected to 770/768/596.
- No `- [ ]` items or placeholder/fake passes found in owner evidence; all
  values I re-measured match the owner report exactly.

### Residual blockers (unchanged; NOT closed by this helper work)

- PS4 console hardware 0/12 (no console evidence), live original-game
  capture `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE` cross-checks,
  `B_RETRY_OPTION_BYTES` option-byte probe, a54 D2/D4/D5/D6 residuals
  (`RandomBool` seed equivalence, external Start CoinFlip trigger, Shuffle/
  Restart trace-only, invalid-handle/cast skip paths, post-`K2_EndAbility@368`
  input lifetime), `B_SHOW_GROWTH_LEFT` residual, optional Ending_02
  `CS_EVENT_100_00` slice, model ending `Delay(5.0)`/`WaitNext` durations.
  These remain BLOCKED and are documented in `reports/tasks/fix12.md`; host
  traces are port reference traces, not original captures.

## Changes

Branch `agent-47/help-fix12` (fast-forward from origin helper tip `b590bd1f`;
4 commits ahead of owner final `e4803e4d` history-wise, only 2 fix commits
change the tree):

- `34e371a9` — adopt owner final tree `e4803e4d` (tree `168120a5`) as the
  verification base; `git merge -s ours` over prior helper tip keeps previous
  helper history reachable and makes the branch a fast-forward for origin.
- `03d9812b` — cherry-pick of a8 `bf045598` (from `agent-8 4dbe1b6f`):
  `tools/assets/compile_story.py` alternate-EOL schema check,
  `tests/assets/test_compile_story_eol_check.py` (new, 4 tests),
  `docs/gameplay/story_bundle.md` documentation.
- `ff51e42f` — cherry-pick of a1 `f40f0beb` (from `agent-1 95606468`):
  `src/gameplay/main_game_session.cpp` (+18 lines T27 actor-status reset),
  `tests/gameplay/test_main_game_session_results.cpp` (expectation update +
  new regression test), `tools/gameplay/fix12a_agent1_restart_reset_audit.py`
  (new, 305 lines; 38 checks).
- Evidence committed under `reports/evidence/fix12/agent-47-r2/`:
  `verify.ps1`; `base/` (raw base-run outputs + `a1_restart_reset_audit_on_base.txt`);
  `preview/` (raw preview outputs, `summary.json`, `unittest_parity.txt`,
  `ref_flow.jsonl`); `original_exe/` (`disasm_orig.py`, `disasm_orig.txt`,
  `exe_sha256.txt`); `preview_diff_stat.txt`, `preview_diff_src.txt`,
  `rerun_notes.txt`.
- Diff vs `e4803e4d`: 6 files, +621/−10 (stat in
  `reports/evidence/fix12/agent-47-r2/preview_diff_stat.txt`). No changes to
  traces, goldens, pins, `src/story` bundle blobs, or the owner report; no
  original game files added to git.
- Total committed evidence is ~1.64 MB of small JSON/text derived evidence
  (no binaries, no `*.exe`, no `.pak`/`.ucs`, no media).

## Verification

All commands were run on Windows with MinGW g++ 14.2.0, CMake 3.31.6, Ninja,
Python 3.12.10; original exe verified by sha256 before each audit.

1. Fresh base build:
   `cmake -S . -B C:\dgps4-a47\work\build-a47-fix12final -G Ninja
   -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++` + `cmake --build ... -j 8`
   → rc=0 (213 targets).
2. Preview build:
   `cmake -S C:\dgps4-a47\repo -B C:\dgps4-a47\work\build-a47-preview -G Ninja
   -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++` + build → rc=0
   (675 targets).
3. `powershell -File reports\evidence\fix12\agent-47-r2\verify.ps1 -Root <tree>
   -Build <build> -Out <out>`:
   - base (rev 1, 36 checks): ctest 206/206; session 71/71; pin audit PASS 54/0;
     p20 validate/golden/run_parity PASS (`a079ce1b…`); 3 runs identical;
     reference flow 63 checks `e11f4bbe…`; r15 `84d8b725fc947348` /
     `e8295db5d337a882`; par03 171/171 + 216/216; p07 PASS; a16 40/40;
     a49 72/72; a28 45/45; a57 8/8; a37 59/59; a53 36/36; a52 42/42; a6 93/93;
     a19 7/7; duplicate guard 466/0; parity 410 OK (skipped=4);
     `compile_story_check` **rc=1** (D1). Base CLI re-runs for a9_save
     (26/26), p20_agent9 (10/10, skipped=[]), p20_agent31 (PASS, 2 runs
     identical) returned rc=0 (see `rerun_notes.txt`).
   - preview (final rev 2, 37 checks): **all 37 rc=0**, including ctest
     206/206; session 72/72; pin audit PASS 54/0 with identical values;
     p20 `a079ce1b…` 770 records / 106,429 B; p20_matches_committed IDENTICAL;
     agent31 PASS identical=True; agent9 10/10 skipped=[]; agent47 79/79;
     agent35 PASS; reference flow 818/`e11f4bbe…`; r15 `84d8b725fc947348`
     and `e8295db5d337a882`; par03 171/171 & 216/216; p07 PASS; all audits
     a16 40/40, a49 72/72, a28 45/45, a57 8/8, a37 59/59, a53 36/36,
     a52 42/42, a6 93/93, a19 7/7, a9 26/26; duplicate guard 467/0;
     `compile_story_check` **rc=0**; parity 410 tests OK (skipped=4, 211.6 s).
4. Preview-specific checks:
   - `python tools\gameplay\fix12a_agent1_restart_reset_audit.py --exe <orig.exe>`
     in repo → `Summary: 38/38 checks passed, 0 failed` (rc=0).
   - `python -m unittest tests.assets.test_compile_story_eol_check` →
     `Ran 4 tests ... OK`.
   - `python tools\assets\compile_story.py --check` → rc=0 with
     `schema_eol_equivalent:true, schema_eol_variant:"lf->crlf"`.
   - Sessions test log confirms the new test ran and passed:
     `[  OK  ] fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`
     (also `r15_cheer_bust_routing_bartender_and_both` OK).
5. Base D2 reproduction outside the tree:
   `python tools\gameplay\fix12a_agent1_restart_reset_audit.py --exe <orig.exe>
   --repo C:\dgps4-a47\work\wt-a47-fix12final` → rc=1, 23/31, 8 failed
   (`a1_restart_reset_audit_on_base.txt`).
6. Git/board checks: branch `agent-47/help-fix12` contains the report and
   evidence; `python bin\ps4-git.py deliver 47 fix12 "..."` pushes it;
   `python bin\fleet-board.py validate fix12 --agent 47 --helper` and
   `helper-done` recorded (see final board output).

No unchecked checklist items remain; all claims above are from commands run
in this round and their raw outputs are committed under
`reports/evidence/fix12/agent-47-r2/`.

## Handoff / Next steps

- **Owner a20 / integrator:** before merging `fix12` to `main`, include the
  two verified fixes. Either `git cherry-pick 03d9812b ff51e42f` from
  `agent-47/help-fix12`, or merge/fast-forward `agent-47/help-fix12` (tree
  equals owner final + those two commits; identical patches already exist on
  `origin/agent-52/help-fix12` @ `9df2703c`, so apply once, not twice).
- After applying, re-run `python tools\parity\fix12_pin_consistency_audit.py
  --repo-root . --build-dir <build>` to confirm pins stay 54/0 (verified
  unchanged here) and `ctest` (expected 206/206; new regression test makes
  session suite 72/72).
- Keep the owner report's residual blockers listed as BLOCKED until PS4
  hardware and live original capture exist; do not mark them done from host
  traces.
- No further helper action needed from me on `fix12`; helper report + evidence
  are on the branch.
