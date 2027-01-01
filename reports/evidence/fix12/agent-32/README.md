# fix12 helper agent-32 — evidence index

Base tree audited: `af2ddd78` (`origin/agent-20/fix12`, owner final report on
source tree `5cb71c28`/`7e1e29a8`).
Preview integration tree: branch `agent-32/help-fix12` (`af2ddd78` + six
cherry-picked helper commits; see `commits.txt`).
Original shipping exe (never committed): sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064 B, image base `0x140000000`.

## original_exe/

Independent capstone/pefile disassembly written by agent-32 (not reused from
peers) for the F2 `IsFamOverkill` / `CalcVictoryCoinReward` player-busted gate.

- `disasm_original_isfamoverkill.py` — probe script (`--exe`, `--json`, `--text`).
- `original_isfam_overkill_evidence.json` — anchored instruction evidence.
- `original_isfam_overkill_disasm.txt` — annotated disassembly excerpts.

Key original instructions:

- `IsFamOverkill 0x144df26b0`: `0x144df273c cmp byte ptr [rdx + 0x120], 0`;
  `0x144df2743 je 0x144df2749`; `0x144df2745 mov dl, 1` (else `0x144df2749 xor dl, dl`);
  `0x144df2763 test dl, dl`; `0x144df2765 jne 0x144df2779` (returns false when the
  player status byte `+0x120` is non-zero, i.e. player busted).
- `CalcVictoryCoinReward 0x144ded2b0`: base at `0x144ded349 imul rbp, rcx`;
  `0x144ded350 call 0x144df26b0`; `0x144ded355 test al, al`;
  `0x144ded357 je 0x144ded3a1`; only when true `0x144ded367 call 0x144daa4d0`
  (GetExcessAlcohol) and `0x144ded393 imul rcx, rax` (rule `+0xf0` * excess).

## probe/

- `a32_bustboth_overkill_probe.cpp` — drives the shipped session Cheer state
  through BustBoth (player 8/14 + drink 40 -> 17/14; Fam 8/6 + drink 40 -> 17/6),
  BustBartender (player 0/14 + 10 -> 1/14; Fam 17/6) and Safe.
- `build_and_run_probe.py` + `probe_compile_cmd.txt` + `link_cmd_session_tests.txt`
  — reuses the CMake/Ninja compile+link flags of `dg_gameplay_session_tests`.
- `baseline_bustboth_probe.txt` — on owner head `af2ddd78`: BustBoth
  `base=123 coins=123` (bug: overkill bonus added although player busted).
- `preview_bustboth_probe.txt` — on preview (a21 fix): BustBoth `base=68 coins=68`;
  BustBartender `base=91 coins=91`; Safe 0. Matches original-exe semantics.

## baseline/

Fresh Release build of `af2ddd78` (`work\a32-fix12-base`, MinGW g++ 14.2.0 /
CMake 3.31.6 / Ninja / Python 3.12.10). Logs:

- `ctest.txt` — 205/205 passed.
- `session_tests.txt` — 69/69 tests passed.
- `pin_audit.txt` — PASS, 40 pins checked, 0 stale/missing.
- `par03_boundary.txt` — 171/171 boundary, 7/7 defect probes, BOUNDARY_PASS.
- `par03_exe.txt` — 216/216 passed, PASS.
- `p07.txt` — OVERALL PASS (exe vectors/fingerprints).
- `p20_validate.txt`, `p20_golden.txt`, `p20_determinism.txt`, `pt1.txt`,
  `pt2.txt` — trace sha256 `a079ce1b...`, 770 records / 106,429 B, deterministic.
- `a31_acceptance.txt` / `.json`, `a9_host.txt` / `.json`, `a47.txt` / `.json`,
  `a35_acceptance.txt`, `ref_flow.txt`, `parity_unittest.txt` (407 OK, 4 skipped).
- `a28_abort.txt` / `.json` — 44/45, stale expectation
  `[FAIL] gameover_callbacks_shared_completion` (merged fix12b uses 6-arg on_done).
- `a49_retry_branch_audit.txt` — 66/69, VERDICT FAIL on `af2ddd78` source
  (apply helper / rebuild gate absent, header comment not corrected).
- `a52_polarity_bridge.txt` / `.json` — 42/42 PASS.

## preview/

Fresh Release build of `agent-32/help-fix12` (`work\a32-fix12-preview`).
Same suite re-run from scratch:

- `ctest.txt` — 205/205 passed (17.17 s).
- `session_tests.txt` — 71/71 tests passed (2 new tests:
  `fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus`,
  `fix12_agent49_retry_branches_preserve_progress_baseline`).
- `pin_audit.txt` — PASS, 40 pins checked, 0 stale/missing (r15 598/153/
  `84d8b725fc947348`; p20 `a079ce1b...` unchanged).
- `par03_boundary.txt`, `par03_exe.txt`, `p07_validate.txt` — unchanged PASS
  (171/171+7/7; 216/216; OVERALL PASS).
- `p20_validate.txt`, `p20_golden.txt`, `p20_run_parity_validate.txt`,
  `p20_determinism.txt`, `pt1.txt`, `pt2.txt` — PASS, 770 records / 106,429 B /
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`.
- `a31_acceptance.txt` / `.json`, `a9_host.txt` / `.json`, `a47_scoring_flow.txt`
  / `a47.json` (79/79), `a35_acceptance.txt` / `a35.json`, `ref_flow.txt`
  (818 records / 146,463 B / `e11f4bbe...` / 63 checks), `av_cue.txt` — PASS.
- `a9_saved_progress.txt` / `.json` — 26/26 PASS.
- `cond_default.txt` — 11/11 offline + 7/7 exe checks PASS.
- `script_spec.txt` — 81 script checks + 7 exe checks PASS.
- `a43_scoring_conformance.txt` / `a43_conformance.json` — probe 197 MATCH;
  C++ vs exe 193 MATCH, 0 mismatches, 5 documented non-contractual
  `register_residual` early-out rax cases.
- `a22c_ledger.txt` / `.json` + `a22c_retry_ledger.txt` — F6 witness ledger PASS
  (run with `--ctest-output reports/evidence/fix12/agent-32/preview/session_tests.txt`;
  `results.json` records `a22c_retry_ledger: 1` only from the first harness
  invocation without that file, which was rerun successfully as shown in
  `a22c_retry_ledger.txt`).
- `dup_guard.txt` — 143 files, 461 tests, 461 distinct names, 0 duplicates, PASS.
- `parity_unittest.txt` — Ran 407 tests, OK (skipped=4).
- `results.json` — exit codes of the harness run.

## audits/

Preview-tree static/original-exe audits (all pass; each `.txt` paired with
`.json` where the tool emits one):

- `a28_abort.*` — 45/45 PASS (6-arg GameOver callback accepted; a33 patch).
- `a52_polarity_bridge.*` — 42/42 PASS.
- `a49_retry_branch_audit_preview.*` (+ `a49_retry_branch_audit_tool.py`) —
  72/72 PASS (original exe + preview source).
- `a57_overkill_exe.*` — 8/8 PASS (original exe IsFamOverkill anchors).
- `a57_overkill_branch.*` — 17/17 PASS (decoded FamOverkill branches).
- `a57_event_id.*` — PASS.
- `a6_coin_flow.*` — 93/93 PASS.
- `a19_result_command.*` — 7 checks, 0 mismatches (trace hash `84d8b725fc947348`).
- `a56_restart.txt` — 8/8 PASS.
- `a53_polarity.*` — 36/36 PASS.
- `a49_ending_fade.*` — 22/22 PASS.
- `a22_retry_options.txt` — original exe GetRetryOpenLevelOptions PASS.
- `a40_retry_writers_full.*` — original exe + writer scan CHECK PASS
  (named 7/7, byte anchors 115/115, call checks 19/19, pdata 9/9, xrefs 10/10,
  writer_scan 10/10).
- `f5_evidence.*` — 154/154 PASS.

## commits.txt

`git log --oneline --stat af2ddd78..HEAD` for the preview branch. The six
commits are cherry-picks of `9480e9de` (a21), `5c0b84ec` (a14), `f512a599`
(a2), `433895ca` (a33), `2d999c83` (a13; conflict in `reports/tasks/fix12b.md`
resolved to a13's corrected report) and `33532a05` (a49; conflicts resolved in
`src/gameplay/main_game_session.cpp`, `tests/gameplay/test_main_game_session_results.cpp`,
`tests/gameplay/test_story_script_runner.cpp`; owner pin JSONs kept as-is and
re-verified unchanged).
