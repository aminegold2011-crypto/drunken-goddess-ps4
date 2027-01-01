# fix12 — helper agent-2: combined-candidate verification, W1 p20 golden/pin refresh, agent-46 line-ending + agent-21 link fixes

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
