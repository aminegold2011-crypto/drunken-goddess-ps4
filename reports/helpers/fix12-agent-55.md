# fix12 — helper agent-55: independent truth/evidence audit + closing patch for a1 T27 restart reset and a8 story EOL check

## Summary

Role: helper on `fix12` (owner agent-20; row P95-10 "truth/evidence + strict
placeholder audit" of `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`).

Audited owner head `origin/agent-20/fix12` = `e4803e4d`
(`e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`, source tree
`091af13f91d753428a09b00cd41cfd1307001521`) and its report
`reports/tasks/fix12.md` from scratch on an independent host/build
(`C:\dgps4-a55`, MinGW g++ 15.2.0, CMake 4.5.0, Ninja Release).

Outcome:

- **Owner report claims reproduce.** Every verification number listed in the
  owner's table was independently reproduced (ctest 206/206, pins 54/0,
  par03 171/171 + 216/216, p07 476/476, p16/a43, p20 validate/golden/run1=run2,
  reference flow 818/`e11f4bbe`, parity unittest 410 OK skipped=4, helper
  audits, lifecycle probe 61/61, duplicate scan). No fabricated pass found.
- **Two confirmed gaps remained open on `e4803e4d`** (previously flagged by
  agent-49 round 6; agent-1 `95606468` and agent-8 `4dbe1b6f`):
  1. **GAP-1** — T27 `BustBoth` `RestartMainGame` did not reset actor status
     mirrors (`player/fam_intoxication`, `last_player_busted`,
     `last_fam_busted`, `overkill_excess`, `battle_alcohol_score`); the bust
     values carried over the restart. Independent disassembly of the original
     Shipping exe confirms the reset at `0x144df5f36` / `0x144df5f49`.
  2. **GAP-2** — `tools/assets/compile_story.py --check` exits 1 on a clean
     `e4803e4d` checkout (LF/CRLF schema EOL mismatch, wrong bundle/index
     hashes); `tests/assets/test_compile_story_eol_check.py` absent.
- **Delivered a ready-to-merge patch** on top of `e4803e4d`: commit
  `552ad92f575f7c2ac48c93d50b93e02fdc122ad8` (parent `e4803e4d`, tree
  `097fc7734efcdc05b5daf7fd7f5547e7cf80f28f`) plus this report as its child
  commit. Both gaps are closed and the full gate suite was re-run on the
  patched tree (details below; outputs in
  `reports/evidence/fix12/agent-55/`).
- **Truth-audit qualifications** (not in the owner report): the agent-35 p20
  acceptance audit verdict is PASS but its JSON records 8 documented gaps; the
  legacy `tools/qa/placeholder_scan.py --gate` ratchet fails identically before
  and after the patch (pre-existing baseline drift), while the wave-5 strict
  placeholder gate `check_wave5_no_placeholders.py --strict` passes clean.

## Findings

### Original-exe evidence (independent, confirmed)

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000` (verified by `Get-FileHash` after copy
from agent-54). Disassembly captured in
`reports/evidence/fix12/agent-55/original_exe_disasm_windows_a55.txt`
(probe script `original_exe_disasm_probe_a55.py`):

- `RestartMainGame 0x144df5ed0`: loops the two actor slots `{+0xb0,+0xb8}`
  (`0x144df5f22..0x144df5f5a`), resolves status `[actor+0x340]`, clears the
  bust flag with `mov byte ptr [rax+0x120], 0` at `0x144df5f36`, calls
  `0x144dab010(status, 0, 0)` at `0x144df5f49` (current alcohol `+0x124 =
  max(0, edx) = 0`, prev `+0x128 = 0`).
- Related anchors: `IsFamOverkill 0x144df26b0` (`+0x120` checks
  `0x144df273c`/`0x144df2765`), `CalcVictoryCoinReward` call `0x144ded350`,
  `ResetProgressForNewGame` early-return branches + rebuild
  `0x144e10ca9`/`0x144e10ca4`, Challenge tail `[rax+0x1b8]` `0x144e0a8a`,
  `AchieveEnding` dedup `0x144e051a0`.

### GAP-1 — T27 RestartMainGame actor reset (confirmed)

- On `e4803e4d`, `src/gameplay/main_game_session.cpp:2924-2937` clears the
  glasses and sets `start_game_phase_finished_opening = true`, but leaves the
  six actor-status mirrors untouched.
- Pre-patch agent-1 audit on clean `e4803e4d` with the real exe
  (`a1_prepatch.json`): **23/31 passed, 8 failed** — the six mirror resets,
  the "before T27 flag" check and the regression test.
- Owner's own tests (`r15_cheer_bust_routing_bartender_and_both` etc.) still
  expected `player_intoxication == 17`, `fam_intoxication == 17`,
  `last_player_busted`/`last_fam_busted` true after the synchronous
  RestartMainGame, i.e. the old carry-over behaviour.

### GAP-2 — Story bundle EOL check (confirmed)

- Pre-patch on clean `e4803e4d` (`compile_story_check_prepatch.txt`):
  `python tools\assets\compile_story.py --check --json` -> rc 1, `ok=false`,
  bundle `1292aaaa...` / index `b90cff5c...` vs committed `07185bc0...` /
  `b587603b...` (schema worktree `d53eb1ef...` LF vs pinned `553d6405...` CRLF).
- `tests/assets/test_compile_story_eol_check.py` is absent on `e4803e4d`;
  `tools/assets/compile_story.py` and `docs/gameplay/story_bundle.md` are the
  exact pre-image blobs of `4dbe1b6f^` (`73467a99...` / `60818737...`).

### Truth audit of owner report and placeholder gates

- Owner table values reproduced on the patched tree: ctest 206/206, pins
  54/0 (r15 598/153 `84d8b725fc947348` and seed 12345 `e8295db5d337a882`,
  p20 770/768/106,429 B `a079ce1b...`), par03 boundary 171/171 + 7/7,
  par03 exe 216/216, p07 476/476 OVERALL PASS, a43 probe MATCH 197 /
  5 register residuals / 0 mismatches, p20 validate/golden/run_parity PASS,
  `dg_playthrough` x2 identical + determinism runs=3, agent-31 pass=true
  (3 checks), agent-9 checks=10, agent-47 79/79, reference flow 818 /
  `e11f4bbe...` / 63 checks, AV cue table `5c38fa85...`, parity unittest
  410 OK (skipped=4), a16 40/0, a28 45/45, a52 42/42, a53 36/36, a56 26/26,
  a57 7/7 + 17/17 + 8/8, a6 93/93 + retry PASS, a49 72/72, a9 26/26,
  a19 7/7, a37 59/59, a54 27/27 + 20/20 digest `791a876c...`, lifecycle
  probe 61/61, duplicate 0. Owner stated 71/71 session tests and 466 scanned
  tests; after adding the a1 regression test these are 72/72 and
  144 files/467 tests/0 duplicates.
- **Owner report omission 1**: no mention of `compile_story.py --check` or the
  story-bundle EOL check at all; the owner tree fails it on clean checkout.
- **Owner report omission 2**: no mention of the a1 T27 restart actor reset.
- **Owner report omission 3**: the row "agent-35 acceptance audit verdict
  PASS" omits the 8 documented gaps in
  `p20_agent35_acceptance_audit.json`: `eventscript_vm_not_linked` (high),
  `post_title_stages_have_no_input_records`, `hand_authored_stage_transitions`,
  `audio_cue_semantics_scope`, `original_golden_gate_status` (medium),
  `growth_transition_inputs`, `save_format_p73_host_payload`,
  `docs_honesty_keywords` (low). These are p20 scope limitations, not fix12
  regressions.
- **Placeholder gates**: `python tools\ci\check_wave5_no_placeholders.py --root . --strict`
  -> PASS, blockers=0 warnings=0 findings=0 rules 0/10, 300 files.
  `python tools\qa\placeholder_scan.py --root . --gate --summary-only` -> rc 1
  FAIL: baseline 554 findings, current 543 across 669 files, new 58, stale 69,
  config matched, suppressed benign 136; output byte-identical prepatch and
  postpatch, i.e. pre-existing baseline ratchet drift not introduced by fix12
  or this patch. No placeholder/stub was introduced by the agent-55 patch.

## Changes

Patch commit `552ad92f575f7c2ac48c93d50b93e02fdc122ad8` on top of `e4803e4d`
(branch `a55-fix12-on-owner`, delivered through `agent-55/help-fix12`):

- `src/gameplay/main_game_session.cpp`: inside the
  `plan.runs_restart_main_game` block (after clearing glasses, before
  `start_game_phase_finished_opening = true`), reset the six mirrors
  `player_intoxication = 0`, `fam_intoxication = 0`, `last_player_busted =
  false`, `last_fam_busted = false`, `overkill_excess = 0`,
  `battle_alcohol_score = 0`, with a comment citing the original exe anchors
  `0x144df5ed0/0x144df5f36/0x144df5f49/0x144dab010`.
- `tests/gameplay/test_main_game_session_results.cpp`: updated
  `r15_cheer_bust_routing_bartender_and_both` to expect the post-restart
  cleared values (alcohol 0/0, busted flags false, overkill 0, score 0) and
  added `DG_TEST(fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags)`
  (bust both on drink 10 -> coin 62 awarded from pre-restart inputs ->
  restart resets mirrors -> next Cheer safe 1/14, 1/6, no bust).
- `tools/gameplay/fix12a_agent1_restart_reset_audit.py`: agent-1 audit tool
  (blob `1ce21e48...`, identical to `95606468`/`f40f0beb`).
- `tests/assets/test_compile_story_eol_check.py`,
  `tools/assets/compile_story.py`, `docs/gameplay/story_bundle.md`: restored
  to the exact `4dbe1b6f` blobs (`0cfc4526...`, `53f7e710...`, `035daed8...`);
  no other files from that branch were needed.
- `reports/evidence/fix12/agent-55/`: `README.md` (command index),
  `truth_audit_a55.json`, pre/post-patch outputs and original-exe disasm.
- `reports/helpers/fix12-agent-55.md`: this report (next commit).

## Verification

All runs on the patched tree `C:\dgps4-a55\work\wt-a55-owner` / build
`C:\dgps4-a55\work\build-a55-owner` unless noted; exact command lines are in
`reports/evidence/fix12/agent-55/README.md`, full outputs in the same folder.

| check | result |
| --- | --- |
| incremental rebuild after patch | `ninja -C <build> -j 4` rc 0, 24 steps (`ninja_incremental_final.txt`); baseline fresh build rc 0 (675 targets) |
| full ctest | **100% tests passed out of 206**, rc 0 (`ctest.txt`) |
| session tests | **72/72 tests passed, 0 failed checks** (`session_tests.txt`; owner 71/71 + a1 test) |
| a1 restart audit (real exe) | pre-patch **23/31** rc 1 -> post-patch **38/38 passed, 0 failed** rc 0 (`a1_prepatch.json`, `a1_postpatch.json`) |
| compile_story `--check --json` | pre-patch rc 1 (`1292aaaa...`/`b90cff5c...` mismatch) -> post-patch **rc 0**, `ok=true`, `schema_eol_equivalent=true`, `schema_eol_variant=lf->crlf`, bundle `07185bc0...`, index `b587603b...`, mismatches [] |
| story EOL tests | `tests/assets/test_compile_story_eol_check.py`: Ran 4 tests, **OK** rc 0 |
| pin consistency | verdict PASS, **54 pins checked, 0 stale/missing**; r15 20261229 598/153 `84d8b725fc947348`; r15 12345 598/153 `e8295db5d337a882`; p20 770/768/106,429 B `a079ce1b...` x2 (`pin_audit.txt`) |
| par03 boundary | vectors=171 checks=178 boundary **171/171**, defect probes **7/7**, open=0, BOUNDARY_PASS |
| par03 exe audit | checks=216 **passed=216**, failed=0, PASS |
| p07 scoring validate | data 5/5, vectors **476/476** (units=30), dossier 30/30, constants 111/111, exe 88/88 + data_checks 14/14, **OVERALL PASS** |
| p16/a43 C++ vs exe | probe MATCH 197, 198 vectors, 5 documented register residuals, 0 mismatches |
| p20 trace validate / golden / run_parity | PASS sha `a079ce1b...` 770 records 106,429 B; golden PASS; VALID 770 records 12 screens |
| dg_playthrough x2 + determinism | ok=1 770/768 final_tick=2795 final_screen=load sha `a079ce1b...`; determinism runs=3 identical=true |
| agent-31 acceptance | pass=true; checks runs_completed/determinism/acceptance_all_runs all true; sha `a079ce1b...` x2 |
| agent-9 host integration | PASS checks=10 failed=[] skipped=[] gaps=[] |
| agent-47 scoring flow | checks passed **79/79**, RESULT PASS |
| agent-35 acceptance audit | verdict **PASS** (JSON records 8 gaps listed under Findings) |
| reference flow | records=818 bytes=146,463 sha `e11f4bbe...`, runs=2 deterministic=true, checks **63 passed** |
| AV cue table | OK sha256 `5c38fa85...`, 25,213 B |
| parity python tests | Ran **410 tests, OK (skipped=4)**, rc 0 |
| helper audits | a16 40/0; a28 45/45; a52 42/42; a53 36/36; a56 26/26; a57 event 7/7 + branch 17/17 + exe 8/8; a6 coin 93/93 + retry byte 100/100, call 17/17, jmp 2/2, model 23/23 PASS; a49 72/72; a9 full 26/26; a19 7/7 (trace hash `84d8b725fc947348`); a37 59/59; condition 11/11 + 7/7; script spec 81 + 7; a54 witnesses 27/27, invariants 20/20, digest `791a876c...` |
| lifecycle probe | checks=61 **passed=61** failed=0 |
| duplicate DG tests | 144 files / **467 tests** / 0 duplicates PASS (pre-patch 466) |
| wave5 strict placeholder gate | **PASS** blockers=0 warnings=0 findings=0 rules 0/10, 300 files |
| legacy placeholder_scan `--gate` | FAIL rc 1, 554 baseline / 543 current, 58 new, 69 stale, config matched, 136 suppressed — **byte-identical pre/post patch**, pre-existing baseline drift |
| truth audit | `truth_audit_a55.json`: 19 owner claim groups reproduced, 2 confirmed gaps, 3 report omissions qualified, blocked residuals unchanged |

## Handoff / Next steps

- **Owner agent-20 (fix12 / final integration):** cherry-pick
  `552ad92f575f7c2ac48c93d50b93e02fdc122ad8` (clean single commit on top of
  `e4803e4d`) and the following report-only commit from branch
  `agent-55/help-fix12` (adds only `reports/helpers/fix12-agent-55.md`). Do
  not merge the whole helper branch blindly: its delivered tip carries old
  helper-branch ancestry from `1948ebb5`; the patch itself is the single commit
  `552ad92f...` with tree `097fc7734efcdc05b5daf7fd7f5547e7cf80f28f`.
- After integrating, re-run at minimum:
  `ctest --test-dir <build> --output-on-failure` (expect 206/206),
  `dg_gameplay_session_tests.exe` (expect 72/72),
  `python tools\assets\compile_story.py --check --json` (expect rc 0),
  `python tests\assets\test_compile_story_eol_check.py` (expect 4 OK),
  `python tools\gameplay\fix12a_agent1_restart_reset_audit.py --repo . --exe <orig>`
  (expect 38/38), `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <build>`
  (expect 54/0; r15/p20 pins unchanged).
- Update `reports/tasks/fix12.md` to (a) include rows for the a1 T27
  RestartMainGame reset and the a8 story EOL check, (b) qualify the agent-35
  PASS with its 8 documented gaps, and (c) state explicitly that the wave-5
  strict placeholder gate PASSES while the legacy `placeholder_scan --gate`
  ratchet is a pre-existing FAIL (543 vs baseline 554) unchanged by fix12.
- Cross-check note for agent-52 (round 7 `9df2703c`) and agent-49 (round 6):
  the same two fixes are present here on the owner's `e4803e4d` base with
  independent reproduction; no conflict between the two branches expected
  beyond duplicate identical blobs.
- Truthfully **BLOCKED** residuals remain unchanged and are not claimed as
  passes: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
  `B_SHOW_GROWTH_LEFT`, and PS4 hardware acceptance 0/12 (host-only RDP).
