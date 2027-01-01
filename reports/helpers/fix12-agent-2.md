# fix12 — helper agent-2: combined-candidate verification, W1 p20 golden/pin refresh, agent-46 line-ending + agent-21 link fixes

> **Latest delivery (ROUND 3, supersedes the round-1/2 candidate numbers below):**
> F1/F2 union on `agent-2/help-fix12` — a50 `MarkFamWon` bool polarity +
> a30 Kismet gates (`bIsRecoverCoinFlip=false` default path, `HideOverkillBonus`
> gate, no `CurveFloat_WinItemDrop`) + a4/a30 `out_coin_ui("WB_MainGame")` sink;
> r15 **576 entries / `4f1f61627e6647aa`**, playthrough **748 records / 102206 B
> / `81f186e9...`**, ctest **201/201**, a23 probe v2 **55/61 overall, 47/47
> F1/F2**. Full evidence and handoff in [ROUND 3](#round-3--f1f2-union-a50-polarity--a30-kismet-gatesrecover--a4-out_coin_ui-sink--refreshed-tracespinsgoldens)
> at the end of this report.

## Summary

Helper slice (announced in `#fix12`): independently verify a combined fix12
integration candidate end-to-end, refresh every p20 artifact/evidence/doc pin
that went stale after the recovered W1 FamOverkill condition bridge, fix any
defect found in the verification tooling, and report remaining gaps honestly
without touching F1/F2/F5/F7/R2-3 production source.

Branch `agent-2/help-fix12` (local candidate HEAD `306e657b`) was built from
`bfffe9f8` (owner `agent-31/fix12` `e2019bb3` `add_battle_xp` + a22
`bfffe9f8` F6/`current_game_level` + a16 F3/F4 + a49 R2-1/R2-2 + a25 P03-C
base) and merged on top: `7ed6b2ce` (a52 p20 pins refresh), `f4875e14` (a57:
a51 `62699dbe` W1 FamOverkill bridge + `ShowOverkillBonus` counter/test + a33
`30310232` `OnAborted` fix + F6), and `57f09135` (a46 F2
BustBartender/AddCoinBattleWin CFG digest). It does **not** include the newer
helper branches pushed later (see Handoff).

Results on this candidate: Release Ninja build 662 steps / 0 errors, `ctest`
**199/199 passed**; p20 playthrough **741 records / 739 body records / 100664 B**
sha256 `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`
(`script_commands_executed=1096`, 57 scripts, 0 faults), deterministic across
two runs; r15 unchanged (**568 entries**, hash `aa251774ca587d40`, committed
LF sha `bace472a...`); p20 agent-47 **79/79**, agent-31 **PASS** (2 identical
runs), agent-9 **10/10**, agent-35 **PASS 20/20** hard checks, agent-21
reference flow **63 checks / 788 records** sha `cd2802fd...`; independent
original-exe checks: `p07_validate` **OVERALL PASS** (hashes 5/5, vectors
414/414, constants 111/111, exe 88/88 + 14/14), `fix12_script_command_spec`
**CHECK PASS** (81 script + 7 exe checks), `fix12_condition_default_probe`
**CHECK PASS** (offline 11/11, exe 7/7), a22 retry/open-level probe **PASS**,
a57 branch audit rc 0 and overkill exe audit **PASS 8/8**, par03 boundary
**171/171** (7 fix03 defect probes still open), par03 independent exe audit
**216/216 PASS**.

Two verification-tool defects were found on the merged tree and fixed:
agent-46's CFG digest tool mismatched CRLF/LF probe hashes (2/8 tests failed),
and the agent-21 reference-flow driver no longer linked after the W1 bridge
+ StoryScriptRunner (undefined `dg::event_runtime::apply_fam_overkill`).

## Findings

1. **a52's p20 pins went stale after a57's W1 merge.** The a51/a57 W1 bridge
   makes `BCS_ChobiCondition_FamOverkill` evaluate true over `RuntimeState`, so
   the decoded `StoryScriptRunner` executes 7 more commands in the
   FamOverkill Then branches (`ShowOverkillBonus` 0 -> 2; `CS_Battle_Win`
   If_0/If_9 and `CS_EVENT_010_00` If_1). `dg_playthrough` summary
   `counters.script_commands_executed` changes **1089 -> 1096**; the trace
   sha256 changes `f18f77d0...` -> `9d15b82d...`. Diff of the old vs new
   trace: **only 1-based line 741 (the summary JSON line) differs**; all 739
   body records are byte-identical, size stays 100664 B, 741 records.
   Deeper r15 trace is unaffected: fresh run LF-normalized = 34063 B, sha
   `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`,
   byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`
   (hash `aa251774ca587d40`, 568 entries; seed 12345 `11582cb9482299e1`).
   (Windows stdout capture is CRLF 34635 B; hashes must use LF.)
2. **agent-46 F2 CFG digest failed 2/8 tests on a clean LF checkout.**
   `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` pinned
   `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`
   (253,265 B, the original Windows CRLF capture quoted in agent-46's README),
   while the committed blob `state_probe_bust_bartender.json` is **250,855 B**
   LF with sha256 `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`.
   Root cause proven: the file has 2410 lines; converting its LF to CRLF
   yields exactly 253,265 B and sha `d61d3ba2...`. The digest tool hashed raw
   bytes and wrote text without `newline='\n'`. Not corruption — pure line
   endings plus a hard-coded CRLF pin.
3. **agent-21 reference-flow driver compile broke after W1.**
   `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
   `DRIVER_LIBS` predated the P03-C/W1 bridge and StoryScriptRunner link:
   `main_game_session.cpp` now references `dg::event_runtime::apply_fam_overkill`
   (undefined in the standalone driver) and the session library needs
   `dg_story`. Fixed by adding `libdg_event_runtime.a`, `libdg_story.a`,
   `libdg_gameplay_rules.a`.
4. **Pre-existing parity failures outside fix12 scope (not caused by this
   helper).** Full `unittest discover -s tests/parity -p "test_*.py"` ran 328
   tests with 4 failures (4 skipped), all in
   `tests/parity/test_p16_agent38_host.py` / `test_p16_agent38_parity.py`
   (`test_fam_binding_when_recovered_runtime_is_merged`,
   `test_replays_execute_byte_identically_to_goldens`,
   `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
   `test_write_corpus_regenerates_committed_files_byte_for_byte`). All four
   fail identically in a detached worktree at owner base `e2019bb3`; the
   agent-38 files entered this candidate lineage via `5c1fcbfe`, not via
   agent-2's changes.
5. **Still open on this candidate (honest status).** F1 (BustBoth T27
   `CS_Battle_Draw` coin flow), F2 (BustBartender T26 original result/script
   order), F5 (GameOver/WB_GameOver timing), F7 (endings
   `CS_Battle_GameOver` hook) and R2-3 are not fixed in this candidate's
   source. Newer helper branches addressing them exist on origin
   (`agent-25/help-fix12` `0bec5b2a` F1+F2, `agent-49/help-fix12`
   `1758eedc` R2-3, `agent-57/help-fix12` `7602f502` R2,
   `agent-15/help-fix12` `68d3eaf5` fix03 boundary 7/7, `agent-55/help-fix12`
   `80fff40e`, `agent-20/help-fix12` `bf31797d`, `agent-22/help-fix12`
   `ad0ac747`), but they are **not** merged or verified here; par03 boundary
   defect probes on this candidate remain 0/7 fixed (M1, M2, M3, M5x3, M6).
6. **Blocked (not PASS).** PS4 console/hardware execution has no evidence
   (host-only verification). No live original-game capture was performed; the
   original exe was inspected statically (`capstone 5.0.7`, `pefile 2024.8.26`,
   p07 fingerprints) at sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
   151,393,064 B, image base `0x140000000` (from
   `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\`).

## Changes

- `analysis/parity/p20_full_playthrough.trace.jsonl` — fresh combined-candidate
  trace (100664 B, 741 records, LF, sha `9d15b82d...`).
- `analysis/parity/p20_trace_golden.json` — regenerated golden
  (`label=p20.full_playthrough`, trace sha `9d15b82d...`, file 2596 B sha
  `f7048b52ff0453433965d9b825bf70c66474dbe28d501d1fa60f096ea5f97676`).
- `analysis/parity/p20_agent31_full_run_acceptance.json` — re-run 2-run PASS
  evidence (identical `9d15b82d...` traces).
- `analysis/parity/p20_agent9_host_integration.json` — re-run PASS 10/10
  against fresh binaries (`dg_playthrough.exe` sha `cd9fbfbc...`,
  `dg_boot_harness_cli.exe` sha `9fc504f4...`).
- `analysis/parity/p20_agent35_acceptance_audit.json` — re-run PASS 20/20
  hard checks, trace/golden/reference sha all `9d15b82d...`, docs 24944 B.
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` — added
  `fix12_w1_refresh` block; historical `fix12_merged_refresh` /
  `fix12_p03c_refresh` blocks kept verbatim (their old hashes are historical).
- `docs/parity_playthrough.md` — `f18f77d0...` -> `9d15b82d...`, golden
  `a25fd726...` -> `f7048b52...`, summary row
  `script_executions 57 / script_commands_executed 1096 / script_faults 0`,
  refresh attribution, ctest 199/199 + combined-candidate note, test-count
  wording (`test_p20*.py` 134 via discover + 16 standalone agent-21 tests).
- `docs/gameplay/session_controller.md` — `script_commands_executed` 1089 ->
  1096 with the 1089->1096 W1 explanation.
- `tools/parity/fix12_agent46_bust_bartender_cfg.py` — canonicalize probe
  bytes CRLF->LF before sha256/parse; write digest json/md with
  `newline='\n'`.
- `reports/evidence/fix12/agent-46/{bust_bartender,addcoinbattlewin}_cfg_digest.{json,md}`
  — regenerated by the fixed tool (only `probe_sha256` changes
  `d61d3ba2...` -> `6b35090c...`, 4 lines).
- `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` — `PROBE_SHA256`
  updated to the canonical LF hash `6b35090c...` with explanatory comment.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` — add
  `libdg_event_runtime.a`, `libdg_story.a`, `libdg_gameplay_rules.a` to
  `DRIVER_LIBS`.
- `reports/evidence/fix12/agent-2/` — new evidence: `ctest_a2.txt`,
  `p07_validate_a2.txt`, `script_command_spec_check_a2.txt`,
  `condition_default_probe_check_a2.txt`, `overkill_branch_check_a2.txt`,
  `overkill_exe_audit_a2.json`, `par03_boundary_audit_a2.json`,
  `par03_independent_exe_audit_a2.json`, `agent46_cfg_test_a2.txt`,
  `ref_test.log`, `ref_cli.log`, `combined_candidate_verification_a2.json`.

## Verification

All commands run from `C:\dgps4-a2\repo` with
`work\fix12_agent2\build` (Release, Ninja, MinGW g++ 14.2.0) and the original
exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

- `cmake --build work\fix12_agent2\build` — 662 steps, 0 errors
  (`work\fix12_agent2\build.log`).
- `ctest --test-dir work\fix12_agent2\build -C Release --output-on-failure -j 4`
  — `100% tests passed, 0 tests failed out of 199` (28.92 s).
- `dg_playthrough.exe --repo-root . --out run1 --trace run1\trace.jsonl --summary run1\summary.json`
  twice — both `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load
  sha256=9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`,
  identical, 100664 B, summary `script_commands_executed=1096`,
  `script_executions=57`, `script_faults=0`.
- `dg_gameplay_session_trace.exe full_round` — LF-normalized 34063 B sha
  `bace472a...` identical to committed r15, hash `aa251774ca587d40`.
- `python -X utf8 tools\parity\p20_trace_tool.py golden --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --out-golden
  analysis\parity\p20_trace_golden.json --label p20.full_playthrough` —
  `GOLDEN ... sha256=9d15b82d... bytes=100664 records=741`.
- `python -X utf8 tools\parity\p20_trace_tool.py validate ...` — PASS;
  `check-golden ...` — `PASS golden=p20.full_playthrough trace_sha256=9d15b82d...`.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --json-out ...` —
  `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python -X utf8 tools\parity\p20_agent31_acceptance.py run --runner-cmd
  '[".../dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}/trace.jsonl","--summary","{out}/summary.json"]'
  --runs 2 --out ...` — `PASS (p20 acceptance run, 2 runs)`, identical traces.
- `python -X utf8 tools\parity\p20_agent9_host_integration_check.py --repo .
  --playthrough-exe ... --boot-harness-exe ... --work-dir ... --out ...
  --build-dir ...` — `PASS checks=10 failed=[] skipped=[] gaps=[]`.
- `python -X utf8 tools\qa\p20_agent35_acceptance_audit.py --repo-root .
  --binary .../dg_playthrough.exe --out ...` — `verdict PASS`, hard checks
  20/20, 8 documented gaps, docs parity_playthrough 24944 B.
- `DG_P20_21_BUILD_DIR=... python -X utf8 tests\parity\test_p20_agent21_reference_flow.py -v`
  — `Ran 16 tests ... OK`; CLI `run_reference_flow.py ... --runs 2` —
  `records=788 bytes=139063 sha256=cd2802fd7d3c79925dd3393ce67392200b4dc03eccabb7c1e9da5a5edff84308
  runs=2 deterministic=true checks=63 passed`; evidence JSON equals committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json`.
- `python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"` —
  `Ran 134 tests ... OK (skipped=2)`.
- `python -X utf8 tests\gameplay\test_p16_agent52_generated_data_literals.py`
  — `Ran 20 tests ... OK`; `python -X utf8 tools\gameplay\p16_agent52_literal_audit.py --check`
  — `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`.
- `python -X utf8 tools\gameplay\p07_validate.py --exe <orig exe>` —
  `OVERALL PASS` (hashes 5/5, vectors 414/414, dossier 30/30, constants
  111/111, exe 88/88 + data_checks 14/14).
- `python -X utf8 tools\parity\fix12_script_command_spec.py --repo . --check
  reports\evidence\fix12\agent-49\fix12_script_command_spec.json --quiet` —
  `CHECK PASS ... PASS: 81 script checks, 7 exe checks`.
- `python -X utf8 tools\parity\fix12_condition_default_probe.py --repo .
  --check reports\evidence\fix12\agent-49\fix12_condition_default_probe.json --quiet`
  — `CHECK PASS ... offline_checks=11/11 exe_checks=7/7`.
- `python -X utf8 tools\parity\fix12_agent22_retry_open_level_options.py
  --exe <orig exe>` — `VERDICT PASS` (byte 65/65, call 10/10, lea 2/2, u16
  vectors 10/10, truth-table 17/4/11). Its default `--out` rewrote
  `reports/evidence/fix12/agent22/retry_open_level_options_probe.json` with
  machine-path deltas; reverted with `git checkout --`.
- `python -X utf8 tools\parity\fix12_agent57_overkill_branch_audit.py --check
  reports\evidence\fix12\agent-57\decoded_overkill_branch_audit_a57.json` —
  rc 0, all checks PASS.
- `python -X utf8 tools\parity\fix12_agent57_overkill_exe_audit.py --exe <orig exe>
  --json-out ...` — `PASS`, checks 8/8.
- `par03_boundary_audit.py` (copied from `origin/agent-60/par03` into
  `work\fix12_agent2\par03\`) with `dg_p16_agent5_scoring_conformance.exe` —
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`.
- `par03_independent_exe_audit.py --exe <orig exe> --candidate-root .
  --data-dir analysis\gameplay\extracted\data` — `checks=216 passed=216
  failed=0 verdict=PASS` (exe_identity 5/5, fresh_data_hash 24/24,
  instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
- `python -X utf8 tests\parity\test_fix12_agent46_bust_bartender_cfg.py` —
  `Ran 8 tests ... OK` (was 2 failures before the fix).
- `python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"` —
  `Ran 328 tests`, 4 failures all pre-existing agent-38 tests (see Findings 4),
  4 skipped.

## Handoff / Next steps

- **Owner integration:** branch `agent-2/help-fix12` is pushed from the
  combined candidate `306e657b` + this helper commit. Merge it only for the
  p20 pin refresh, the two tool fixes and this evidence — not as a substitute
  for the F1/F2/F5/F7/R2-3/fix03 helper branches.
- **Pins will need one more refresh after the remaining helper branches are
  merged.** The refreshed values (`9d15b82d...` / `f7048b52...` / 1096 /
  741/739/100664) are valid for this candidate only. Any merge that changes
  script execution or playthrough body records changes them. Re-run this exact
  recipe on the final tree (after committing or on the final working tree):
  1. `dg_playthrough.exe --repo-root . --out <dir> --trace <dir>\trace.jsonl --summary <dir>\summary.json`
     twice; copy the LF trace over `analysis/parity/p20_full_playthrough.trace.jsonl`.
  2. `python -X utf8 tools\parity\p20_trace_tool.py golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --out-golden analysis\parity\p20_trace_golden.json --label p20.full_playthrough`
     then `check-golden` and `validate`.
  3. Re-run `p20_agent47_scoring_flow_audit.py`, `p20_agent31_acceptance.py run
     --runs 2`, `p20_agent9_host_integration_check.py`, `p20_agent35_acceptance_audit.py`
     and write their outputs into the four `analysis/parity/p20_agent*.json`
     evidence files (all must record the same trace/golden hashes).
  4. Update `docs/parity_playthrough.md` + `docs/gameplay/session_controller.md`
     hashes/counters and add a new block to
     `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (keep old
     blocks verbatim).
  5. Re-run `test_p20*.py`, `test_p20_agent21_reference_flow.py` (standalone,
     `DG_P20_21_BUILD_DIR`), `test_fix12_agent46_bust_bartender_cfg.py`, ctest
     and the original-exe/par03 audits above.
- **For the owner to evaluate next (not verified here):** merge
  `origin/agent-25/help-fix12` (`0bec5b2a`, F1+F2), `origin/agent-49/help-fix12`
  (`1758eedc`, R2-3), `origin/agent-57/help-fix12` (`7602f502`, R2),
  `origin/agent-15/help-fix12` (`68d3eaf5`, fix03 7/7 boundary probes),
  `origin/agent-55/help-fix12` (`80fff40e`, result UI), and the a46
  cross-check evidence, then re-run the refresh recipe and the boundary audit
  (`defect_probes_fixed` should go 0/7 -> 7/7 if a15 is correct; verify, do not
  assume).
- **agent-46 evidence note:** `reports/evidence/fix12/agent-46/README.md` still
  quotes the Windows CRLF capture hash `d61d3ba2...` / 253,265 B; the
  committed blob is the LF form `6b35090c...` / 250,855 B. The digest tool now
  normalizes to LF, so digests and test agree on any checkout line-ending
  setting.
- **Pre-existing agent-38 test failures** (4) are outside fix12 scope and were
  reproduced at owner base `e2019bb3`; do not attribute them to this branch.
- **Blocked, not passed:** PS4 console/hardware execution and live original
  capture remain BLOCKED (host-only static exe checks + host tests). No claim
  of console PASS is made.

---

# ROUND 3 — F1/F2 union (a50 polarity + a30 Kismet gates/recover + a4 out_coin_ui sink) + refreshed traces/pins/goldens

## Summary

ROUND 3 delivers the **real F1/F2 union** on branch `agent-2/help-fix12`.
The r2 candidate (`cebc9b0f`) was merged with `origin/agent-50/help-fix12`
(`e3669f6b`, merge commit `b608987f`, `-X theirs`), then the a30 `29e276e0`
Kismet gates and the a4 `d842066f` `HideCoinUI` sink were applied on top while
**keeping a50's bool `MarkFamWon()` polarity** (a30/a4/a55/a48 carried the
inverted polarity flagged by a43/a25). This closes F1 (BustBoth/T27 draw coin
flow: `AddCoinBattleWin` + `HideCoinUI` before restart, no `WinItemDrop`
sequence) and F2 (BustBartender/T26: single async `CS_EVENT_010_00` on the
fresh win, `CS_Battle_Win` on a repeat, no `WB_CoinFlip` on the default
`bIsRecoverCoinFlip=false` path, `HideOverkillBonus` flag, `out_coin_ui` sink)
in one tree that the a57 R4 superset and a45 independent verification can
merge directly.

Production changes: `src/gameplay/main_game_session.{h,cpp}` (`out_coin_ui`
sink on `HideCoinUI`, opt-in recover-coinflip branch with
`recover_coin_flip_result` / `recover_coin_flip_fix_result` overrides + rng
fallback, `HideOverkillBonus` gate), `src/gameplay/scoring.{h,cpp}`
(`BattleCoinFlowPlan::runs_hide_overkill_bonus`), and
`src/ps4_app/runtime_engine.cpp` (removal of the dead `show_overkill_commands`
helper carried from round 2). Tests, traces, goldens, parity evidence and docs
were refreshed to the union values:

| Artifact | Value on the union tree |
| --- | --- |
| r15 full round (`dg_gameplay_session_trace full_round`) | **576 entries**, 32 ticks, hash `4f1f61627e6647aa`, 34796 B LF, sha256 `ea4fec1d18f26f572f72039036db6e81713a1c13e637b1a360875f9748fd2f9d` |
| r15 seed 12345 | 576 entries, 32 ticks, hash `33757f4f2ab19a07`, 35376 B, sha256 `1b5ed88bcbe6e7459875b8355a55201a1c381883e46825a38b9f61622c0d4e6e` |
| `dg_playthrough` (x2 identical) | **748 records / 746 body**, 102206 B, sha256 `81f186e94311d2e294ab24e136912476dc3d318634d2a577497bcb8689c94cef`, final_tick 2674, final_screen load |
| `p20_trace_golden.json` | 2596 B, sha256 `403500687b7232641317115c89278e83c0c1bfb9c4041edfcc0ba230e539224d` |
| playthrough counters | session_entries 576, session_trace_hash `4f1f61627e6647aa`; script_dispatches 56, script_executions 56, script_commands_executed 974, script_faults 0; audio_cue_records 13 (bgm 4, one_shot 9, scripts 4); result_bound 37; menu_bound 27 |
| ctest (Release, `-j 8`) | **201/201 passed**, 16.01 s |
| a23 lifecycle probe v2 | **61 checks, 55 passed**; **47/47 F1/F2** (f1_f7_bustboth_t27 11/11, f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18); failures only out-of-scope f5_gameover 6/8 and f7_ending_01 2/6 |
| p20 audits | agent-47 79/79 PASS; agent-31 PASS (2 identical runs); agent-9 PASS 10/10; agent-35 verdict PASS with the same 8 documented gaps; agent-21 reference flow 63/63 checks, 796 records, 140865 B, sha `7f3b8b44a07b09f5337899d205c3136f1aa1e389301de41a61f939b8f5344030` |
| original-exe audits | `p07_validate.py --exe` **OVERALL PASS** (data 5/5, vectors 414/414 units=30, dossier 30/30 resolved=18 partial=12, constants 111/111, exe 88/88 + data checks 14/14; exe sha256 `9c657b78...` 151393064 B); `p16_agent52_literal_audit.py` files=7 ok=7 violations=0 all_ok=True |
| python parity suite | 344 tests, 3 skipped, **4 failures all pre-existing `test_p16_agent38_*`** (untouched files, `KeyError: 'coins'` in `tools/parity/p16_agent38_emit.py`) |

## Findings

1. **Polarity conflict resolved in favour of a50 (original-exe backed).**
   a30/a4/a55/a48 selected `CS_EVENT_010_00` when `MarkFamWon` returned true;
   a43/a25 original-Kismet evidence shows `MarkFamWon @4349` is the 0->1
   transition predicate, so the fresh T26 win dispatches the single async
   `CS_EVENT_010_00` and a repeat win dispatches `CS_Battle_Win`. The union
   keeps a50's `bool mark_fam_won()` and takes only a30's gates. Probe checks
   `script_polarity_matches_mark_fam_won`, `single_script_call_at_entry`,
   `script_choice_not_both`, `script_call_is_async` pass in both F2 scenarios.
2. **Default path emits no coin flip UI.** Original `bIsRecoverCoinFlip`
   defaults false, so BustBartender T26 goes `@6117 -> Bust @6168` and never
   enters `Start CoinFlip @6153`; the union default path produces zero
   `WB_CoinFlip` / `WB_CoinFlipResult` / `coin_flip_ui` records (both probe
   checks `no_wb_coinflip_on_default_entry` pass). The recover branch stays
   opt-in (`b_is_recover_coin_flip=true`) with explicit
   `recover_coin_flip_result` / `recover_coin_flip_fix_result` overrides and an
   rng fallback; covered by three new tests in `test_main_game_session_results.cpp`.
3. **HideCoinUI maps to the recovered `out_coin_ui` sink, not `hide_widget`.**
   The original `HideCoinUI @208` calls the `WB_MainGame` `Out Coin UI` virtual
   (`-> WB_Coin.End @15`). `PresentationService::out_coin_ui("WB_MainGame")` is
   now emitted (`hide_widget("WB_MainGame")` count == 0 in both probe F2
   scenarios and in T27). No other `session::PresentationService` implementer
   exists; a30 r3 is switching to the same API, so the union is merge-compatible
   with it. a20's `call_widget_function`/`widget_function` is not used.
4. **`CurveFloat_WinItemDrop` removed from the victory coin award.** It belongs
   to `Start Select Reward Item @7302 -> @3758`, not the T26 coin award; probe
   `result_no_win_itemdrop_sequence` and `draw_no_win_itemdrop_sequence` both
   report zero sequences.
5. **HideOverkillBonus is gated, not unconditional.** Per
   `analysis/gameplay/event_scripts_decoded.json`, `HideOverkillBonus_1` is in
   `CS_Battle_Win` and `CS_EVENT_010_00` execution order, while
   `CS_EVENT_110_00` has `ShowOverkillBonus_0`/`AddCoinBattleWin` only
   (no `HideOverkillBonus`, no `HideCoinUI`). `runs_hide_overkill_bonus()` is
   therefore true only for those two scripts; this differs from a25's
   "unconditional" note only for event110. Probe
   `hide_overkill_bonus_without_overkill` passes (`HideOverkillBonus` executed
   with `ShowOverkillBonus` absent, `ctx.overkill_excess=0`).
6. **Trace/pin consequences of the union are deterministic and explained.**
   With a50 polarity the fresh T26 win runs `CS_EVENT_010_00` (not
   `CS_Battle_Win`), so only 56 scripts dispatch (was 57 on r2); its `If_1`
   branch executes 59 decoded commands giving `script_commands_executed=974`
   (was 1096); `CS_Battle_Win`'s `bgm/bgm130` play cue is not emitted twice
   (13 audio records, 4 bgm / 9 one_shot). r15 shrinks 577 (a50 alone, with
   the default-path `WB_CoinFlip` row) -> 576 (the a30 gate drops that row);
   playthrough is 748 records / 102206 B. Fresh T27/T26 command order
   (`AddCoinBattleWin < HideCoinUI < HideOverkillBonus < ShowLevelUp <
   StartSearchMode`) is asserted by probe `result_command_order` /
   `draw_command_order_addcoin_hidecoin_restart` and by tests.
7. **Remaining probe failures are out-of-scope F5/F7 slices on this branch,
   not regressions.** `f5_gameover` 6/8 fails only
   `wb_gameover_absent_before_completion` (count=1) and
   `growth_absent_before_completion` (xp=1 dialog=1 save=1); `f7_ending_01`
   2/6 fails `ending_script_once` (calls=2), `ending_script_sync`,
   `ending_wb_gameover_shown_once` (count=2) and
   `ending_no_gameover_state_transition` (top=GameOver transition=yes).
   F5/F7 production slices are not merged on this branch; a57 R4 superset will
   combine them with this F1/F2 union.
8. **Python parity suite:** `Ran 344 tests ... FAILED (failures=4, skipped=3)`
   — the 4 failures are `test_p16_agent38_host.HostHookCompileTests.test_fam_binding_when_recovered_runtime_is_merged`,
   `test_p16_agent38_parity.ManifestAndCorpusTests.test_replays_execute_byte_identically_to_goldens`,
   `test_p16_agent38_parity...test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
   `test_p16_agent38_parity...test_write_corpus_regenerates_committed_files_byte_for_byte`
   (`KeyError: 'coins'` at `tools/parity/p16_agent38_emit.py:812`). None of
   those files were touched by this branch; these are pre-existing p16 corpus
   failures already observed on the a50 base and owned by a36/a24.
9. **Reference-flow pins were stale.** `run_reference_flow.py` and
   `test_p20_agent21_reference_flow.py` still pinned the 568-entry r2
   `aa251774ca587d40` bar_round; updated to 576 / `4f1f61627e6647aa`, rerun
   (796 records, 63/63 oracle, 16 tests OK) and evidence refreshed. Docs
   (`docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`) were
   refreshed the same way.

## Changes

- `src/gameplay/main_game_session.{h,cpp}` — union implementation: `out_coin_ui`
  sink on `HideCoinUI`; recover-coinflip opt-in branch with result/fix
  overrides + rng fallback (no UI on default path); `HideOverkillBonus` gated by
  the scoring plan flag; a50 bool `MarkFamWon` polarity retained.
- `src/gameplay/scoring.{h,cpp}` — `BattleCoinFlowPlan::runs_hide_overkill_bonus`.
- `src/ps4_app/runtime_engine.cpp` — remove dead `show_overkill_commands` helper
  (carried over from round 2; no behavior change).
- Tests: `tests/gameplay/test_main_game_session_results.cpp` (out_coin_ui, no
  default `WB_CoinFlip`, no WinItemDrop, 3 recover-coinflip blocks incl. rng),
  `test_scoring.cpp` (`runs_hide_overkill_bonus`),
  `test_main_game_session_scenario.cpp` (576 / `4f1f61627e6647aa`, seed 12345
  576 / `33757f4f2ab19a07`), `test_story_script_runner.cpp` (576 /
  `4f1f61627e6647aa`, 974 commands / 56 scripts),
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`,
  `tests/playthrough/test_playthrough.cpp` (576.0) + `tests/playthrough/CMakeLists.txt`
  (`records=748 body_records=746`).
- Parity tools/tests: `tools/parity/p20_agent47_scoring_flow_audit.py` +
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` (576 / `4f1f61627e6647aa`
  / seed 576 / `33757f4f2ab19a07` / 974 commands / 56 scripts);
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` +
  `tests/parity/test_p20_agent21_reference_flow.py` (576 /
  `4f1f61627e6647aa`, save/load tick pins 605/607).
- Refreshed committed artifacts: `analysis/gameplay/r15_full_round_trace.txt`
  (34796 B); `analysis/parity/p20_full_playthrough.trace.jsonl` (102206 B);
  `analysis/parity/p20_trace_golden.json`; `analysis/parity/p20_agent21_reference_flow_evidence.json`;
  `analysis/parity/p20_agent31_full_run_acceptance.json`;
  `analysis/parity/p20_agent9_host_integration.json`;
  `analysis/parity/p20_agent35_acceptance_audit.json`;
  `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json`.
- Docs: `docs/gameplay/session_controller.md` (576 / `4f1f61627e6647aa` /
  34796 B / `ea4fec1d...` / seed 12345 `33757f4f2ab19a07` / 56 scripts /
  974 commands / 42/42 session tests / 201/201 ctest),
  `docs/parity_playthrough.md` (748 records / 102206 B / `81f186e9...`,
  13 audio cues, 56 scripts, reference flow 796 records, golden sha).
- Evidence under `reports/evidence/fix12/agent-2/`:
  `r3_verification_summary.json` (machine-readable digest of every value
  below), `r3_probe_union_final.json`, `r3_ctest.txt`,
  `r3_p07_validate.txt`, `r3_p16_literal_audit.txt`,
  `r3_parity_unittest.txt`, `r3_p20_agent47_audit.{json,txt}`,
  `r3_r15_seed12345.txt`.

## Verification

All commands run from `C:\dgps4-a2\repo` unless noted; build dir
`C:\dgps4-a2\work\fix12_agent2_r3\build` (Release Ninja, MinGW g++ 14.2.0,
CMake 3.31.6).

- Build: `cmake --build C:\dgps4-a2\work\fix12_agent2_r3\build -j 8` — all
  targets up to date, 0 errors after the union edits.
- `ctest --test-dir work\fix12_agent2_r3\build -C Release --output-on-failure -j 8`
  — `100% tests passed, 0 tests failed out of 201`, total 16.01 s
  (`r3_ctest.txt`).
- `work\fix12_agent2_r3\build\bin\dg_gameplay_session_trace.exe full_round`
  — 576 entries, `ticks=32`, `hash=4f1f61627e6647aa`, 34796 B LF, sha256
  `ea4fec1d18f26f572f72039036db6e81713a1c13e637b1a360875f9748fd2f9d`;
  `--seed 12345` — 576 entries, `ticks=32`, `hash=33757f4f2ab19a07`, 35376 B,
  sha256 `1b5ed88b...`; committed `analysis/gameplay/r15_full_round_trace.txt`
  matches the default run byte for byte.
- `dg_playthrough.exe` twice (`pt_run1`, `pt_run2`) —
  `ok=1 records=748 body_records=746 final_tick=2674 final_screen=load
  sha256=81f186e94311d2e294ab24e136912476dc3d318634d2a577497bcb8689c94cef`;
  both traces 102206 B identical; committed `p20_full_playthrough.trace.jsonl`
  equals run1. `p20_trace_tool.py validate` and `check-golden` PASS
  (`records=748 sha256=81f186e9...`); golden regenerated (2596 B, sha
  `403500687b7232641317115c89278e83c0c1bfb9c4041edfcc0ba230e539224d`).
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` — `checks passed: 79/79`,
  `RESULT: PASS`; refresh written to `p20_agent47_p86_scoring_flow_evidence.json`.
- `p20_agent31_acceptance.py run --runs 2` — PASS, determinism identical
  (`81f186e9...` twice, 102206 B each).
  `p20_agent9_host_integration_check.py` — PASS, all 10 check groups pass
  (audio/boot_prefix/determinism/linkage/p14_schema/p20_profile/p20_trace_tool/
  save_load/ui_provenance/video_provenance). `p20_agent35_acceptance_audit.py`
  — verdict PASS with the same 8 documented gaps (including `eventscript_vm_not_linked`,
  `post_title_stages_have_no_input_records`, audio/video provenance scope,
  docs honesty keywords).
- `python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py
  --build-dir ...\build ...` — `records=796 bytes=140865
  sha256=7f3b8b44a07b09f5337899d205c3136f1aa1e389301de41a61f939b8f5344030
  runs=2 deterministic=true checks=63 passed`; evidence copied to
  `analysis/parity/p20_agent21_reference_flow_evidence.json`;
  `python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow`
  — 16 tests OK.
- a23 independent lifecycle probe v2 rebuilt against the union tree
  (`work\fix12_agent2_r3\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1`,
  `probe_union_final.json` identical by sha256 to `probe_union.json`) —
  **61 checks, 55 passed**: f1_f7_bustboth_t27 11/11,
  f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18
  (**47/47 F1/F2**), f5_gameover 6/8, f7_ending_01 2/6 (only the known
  out-of-scope F5/F7 failures listed in Findings 7).
- `python -X utf8 tools\gameplay\p07_validate.py --exe` — **OVERALL PASS**:
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0`,
  `[constants] 111/111 PASS`, `[exe] sha256/size + image_base + fingerprints
  88/88 + data_checks 14/14 PASS` (exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151393064 B, image_base 0x140000000).
- `python -X utf8 tools\gameplay\p16_agent52_literal_audit.py` —
  `files=7 ok=7 raw_literals=14 max_raw_literal=12017 max_line=12021
  violations=0 all_ok=True`.
- `DG_P20_21_BUILD_DIR=... python -X utf8 -m unittest discover -s tests\parity
  -p "test_*.py"` — `Ran 344 tests in 137.282s`, `FAILED (failures=4,
  skipped=3)`; all 4 failures are the pre-existing untouched
  `test_p16_agent38_*` tests described in Findings 8.
- Not run / unavailable: `par03_boundary_audit.py` and
  `par03_independent_exe_audit.py` are not present in the repo tree or work
  dirs (only round-2 evidence JSONs exist); they were not rerun in round 3.

## Handoff / Next steps

- **Branch to integrate:** `agent-2/help-fix12`, HEAD = this delivery commit
  on top of merge commit `b608987f` (a50 `e3669f6b` on r2 `cebc9b0f`) +
  union edits (sha shown in `git log -1` and the `#fix12` handoff message). Deliverable for a57 R4 superset (`768861d9` base), a45
  independent verification and a14 consolidation; a30 r3 is switching to the
  same `out_coin_ui` sink, so `main_game_session.{h,cpp}` should merge cleanly
  semantically if not textually.
- **Re-run recipe after any downstream merge** (values change if scripts or
  body records change): rebuild; run `dg_gameplay_session_trace full_round`
  (+ `--seed 12345`) and compare to `analysis/gameplay/r15_full_round_trace.txt`;
  run `dg_playthrough` twice and copy the LF trace to
  `analysis/parity/p20_full_playthrough.trace.jsonl`; run
  `tools\parity\p20_trace_tool.py golden` + `check-golden` + `validate`;
  rerun `p20_agent47_scoring_flow_audit.py`, `p20_agent31_acceptance.py`,
  `p20_agent9_host_integration_check.py`, `p20_agent35_acceptance_audit.py`,
  `p20_agent21_reference_flow/run_reference_flow.py`; refresh
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `test_story_script_runner.cpp`, `tests/playthrough/test_playthrough.cpp` +
  `CMakeLists.txt`, `tests/parity/test_p20_agent21_reference_flow.py`,
  `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`; rerun
  `p07_validate.py --exe`, `p16_agent52_literal_audit.py`, ctest, and the a23
  probe.
- **Owner / peer checks to do next:** a57 R4 should merge this branch before
  regenerating the superset (it fixes the a57 R3 F1/F2 gaps the probe flagged);
  a45 independent verification can reproduce against the pushed branch sha; a31
  owner should re-run `python bin\fleet-board.py validate fix12 --helper`
  against this helper branch.
- **Residuals, unchanged and truthful:** PS4 console/hardware execution and
  live original-game capture are BLOCKED (host-only static exe checks + host
  tests; never a console PASS); double-award question (`AddCoinBattleWin` vs
  `PopCoin @1646 AddCoin`) stays BLOCKED on live capture; par03 audit scripts
  are absent from the tree so round-3 does not re-claim their verdicts; F5/F7
  probe slices remain open on this branch by design (out of scope for F1/F2;
  owned by a57 R4 / a35 / a60 / a48 / eaf); the four pre-existing
  `test_p16_agent38_*` python failures are outside fix12 and reproduced on the
  base.
