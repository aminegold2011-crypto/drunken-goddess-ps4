# fix12 — helper agent-52: p20 trace/golden/audit refresh on merged owner WIP + independent verification

## Summary

Helper slice: refresh the p20-side pins, artifacts, Python tests and docs
for the merged owner-WIP tree and independently verify the combined branch
(owner `agent-31/fix12` `e2019bb3` + helper `agent-22/help-fix12`
`bfffe9f8`), without touching F1/F2/F5/F6/F7/R2-3/W1 production source.

Branch `agent-52/help-fix12` is based on `origin/agent-22/help-fix12`
`bfffe9f8` (which already carries agent-22's F6 retry policy /
`current_game_level` / `add_battle_xp` work and its ctest pin refresh:
`ctest` 198/198 on that base). On top of it this helper commit refreshes
**every remaining stale p20 pin/artifact/test/doc** that was still pinned to
agent-25's branch-only values (`566` / `1f78bbcd77032a08` / `739` /
`0ff5ad29…` / golden `a3b3cb8e…`) after the owner merged a16 + a49 + a25 +
a22, and adds independent original-exe verification evidence.

Result: `ctest` **198/198**, all `tests/parity/test_p20*.py` **150 tests OK
(1 skipped)**, p20 agent-47 audit **79/79**, agent-9 integration **10/10**,
agent-31 acceptance **PASS** (2 identical runs), agent-21 reference flow
**63/63** (788 records), agent-35 acceptance audit exit 0, par03 boundary
**171/171** (7 fix03 defect probes still open, out of fix12 scope),
par03 independent exe audit **216/216 PASS**, p07 validate **OVERALL PASS**.

Independent agreement: helper agent-32 (`origin/agent-32/help-fix12`
`ebdc0a77`, based directly on `e2019bb3`) refreshed the same p20 artifacts
in parallel; the three key artifacts are **byte-identical** between the two
independent builds:
`analysis/gameplay/r15_full_round_trace.txt` =
`bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2` (34,063 B),
`analysis/parity/p20_full_playthrough.trace.jsonl` =
`f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`
(100,664 B, 741 records),
`analysis/parity/p20_trace_golden.json` =
`a25fd7264a22f092141f46e7496fd7c0262bb1c315bc993835e3fb9fc00ca443` (2,596 B).

Console/PS4 hardware and live-original capture remain **BLOCKED/PENDING**
(no console or original-runtime capture on this host); all results are
host-only.

## Findings

### Root cause of the stale pins

- Owner merge `7b6872e1` merged agent-25's P03-C overkill wiring into the
  a16/a49 base but kept a16/a49 trace pins/tests (`562` /
  `0518e3a233655d38`) and a16's pre-P03-C r15 trace; agent-25's branch had
  refreshed pins to `566` / `1f78bbcd77032a08` on its own base
  (`a520f1f1` + P03-C, without a16's two extra rows).
- The merged code produces **568** r15 entries (32 ticks, hash
  `aa251774ca587d40`; seed 12345 -> 568 / `11582cb9482299e1`):
  - a16's `CS_Battle_Lose async RemainLife=1` argument + `coin_flip_ui` +
    `wait_delay` rows (+2 over agent-25's 566; verified by diffing the fresh
    trace against `origin/agent-25/help-fix12:analysis/gameplay/r15_full_round_trace.txt`),
  - agent-25's six `overkill` Cheer rows (indices 82, 169, 255, 350, 447,
    542) and `victory_coin base=800 coins=1600 resolved=true unresolved=` /
    `add_coin amount=1600 coin=0->1600` (lines 364/365).
- `agent-22`'s `bfffe9f8` refreshed only the ctest pins
  (`tests/gameplay/*`, `tests/ps4_app/*`, `tests/playthrough/CMakeLists.txt`)
  and left all p20 tooling/tests/artifacts/docs at agent-25's `566` /
  `1f78bbcd` / `739` / `0ff5ad29` / `a3b3cb8e` values, so
  `tests/parity/test_p20_agent21_reference_flow.py` errored
  (`bar_round.completed`, `bar_round.step_events`: actual 568 /
  `aa251774ca587d40`), `p20_agent47_scoring_flow_audit.py` failed 2/79
  (`session.entries`, `session.trace_hash`), and `check-golden` failed on
  trace sha/bytes/records/event counts.
- agent-22's `add_battle_xp`/`current_game_level` changes do not change the
  r15 trace text (a22 base and `e2019bb3` produce identical 568-entry traces;
  the `add_battle_xp` GameOver row stays at line 560: `xp=0 total_xp=0 level=1`).

### Fresh merged-tree values

| Item | Value |
| --- | --- |
| r15 trace (`seed=20261229`) | 568 entries, 32 ticks, hash `aa251774ca587d40` |
| r15 trace file | 34,063 B LF, sha256 `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2` |
| r15 trace (`seed=12345`) | 568 entries, hash `11582cb9482299e1`, 34,063 B, sha256 `7cf876aa0ff883c40657a16b0c6ca859a58e09cd09106f5fb2aa00d0b6dc5a44` |
| p20 playthrough | `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load` |
| p20 trace | 100,664 B, sha256 `f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926` |
| p20 record counts | event 566 (was 564), state 74, input 39, ui 32, audio 14, save 8, score 4, video 2, header 1, summary 1 |
| p20 golden | 2,596 B, sha256 `a25fd7264a22f092141f46e7496fd7c0262bb1c315bc993835e3fb9fc00ca443` |
| agent-21 reference flow | 788 records, 139,063 B, sha256 `cd2802fd7d3c79925dd3393ce67392200b4dc03eccabb7c1e9da5a5edff84308`, 63/63 checks, 2 runs identical |
| save slotted ticks (reference flow) | save `tick_offset + 597`, load `tick_offset + 599` (+9 vs old 588/590: 6 P03-C rows + 1 p16 search event + 2 merged rows) |

### P03-C wiring confirmation (a25 code on merged tree)

- `run_full_round_scenario` records six `overkill` trace rows; turn-4
  BustBartender row: `player=2/14 fam=118/6 excess=112 margin=10
  overkill=true alcohol_score=120`; `victory_coin` `base=800 coins=1600`
  and `add_coin amount=1600 coin=0->1600` (recovered p07 reward model).
- Note (already flagged by agent-33/agent-51/agent-13/agent-57, not touched
  here): `RuntimeEngine::launch_gameplay` builds `StoryScriptRunner` without
  `Options::condition_state = story_state` (W1), so on the `launch_gameplay`
  path the `BCS_ChobiCondition_FamOverkill` script conditions still read
  false. The session scenario/trace path and the P03-C rows above are
  correct; W1 is still an owner merge item.

### item 9 — `test_p16_agent52_generated_data_literals` 6 -> 7

Already updated on `e2019bb3` by agent-25 `d010fbbf` (adds
`src/scoring/../search_collection_data.inc`; 7 files). Verified here:
`python -X utf8 -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
-> `Ran 20 tests ... OK`; `python -X utf8 tools/gameplay/p16_agent52_literal_audit.py --check`
-> `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`.

## Changes

All changes are on `agent-52/help-fix12` on top of `bfffe9f8`
(`origin/agent-22/help-fix12`); production C++ source is untouched.

- Regenerated artifacts:
  - `analysis/gameplay/r15_full_round_trace.txt` (568 entries, 34,063 B LF, sha `bace472a…`),
  - `analysis/parity/p20_full_playthrough.trace.jsonl` (741 records, 100,664 B, sha `f18f77d0…`),
  - `analysis/parity/p20_trace_golden.json` (regenerated with `p20_trace_tool.py golden --label p20.full_playthrough`, sha `a25fd726…`),
  - `analysis/parity/p20_agent21_reference_flow_evidence.json` (788 records / 139,063 B / sha `cd2802fd…`, 63/63),
  - `analysis/parity/p20_agent31_full_run_acceptance.json` (2 runs identical, 741/100,664/`f18f77d0…`),
  - `analysis/parity/p20_agent35_acceptance_audit.json`, `analysis/parity/p20_agent9_host_integration.json`,
  - `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json`: added `fix12_merged_refresh` block (current pins + results); all pre-p86 / owner-WIP / p86 / `fix12_p03c_refresh` blocks kept verbatim as historical evidence.
- Tool pins:
  - `tools/parity/p20_agent47_scoring_flow_audit.py`: defaults `aa251774ca587d40` / 568 / seed12345 `11582cb9482299e1` / 568; comments and `--session-trace-hash` help updated.
  - `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: bar_round entries/hash/step pins 568 / `aa251774ca587d40`; provenance text updated.
- Python test pins:
  - `tests/parity/test_p20_agent21_reference_flow.py`: bar_round 568/`aa251774ca587d40`/568 steps; reference-flow save/load tick pins `+597`/`+599`.
  - `tests/parity/test_p20_agent47_scoring_flow_audit.py`: fixture `session_entries` 568, `session_trace_hash` `aa251774ca587d40`.
- Docs:
  - `docs/parity_playthrough.md`: r15 hash/entries, record composition (741 = header + 739 body + summary, event 566), bar_round section (586 records, event 511), summary counters, artifact digests/sizes, determinism table, validation output examples, agent-47/agent-31/agent-9/agent-35/agent-21 evidence, `dg_playthrough_cli` regex (`records=741 body_records=739`), ctest matrix 198/198.
  - `docs/gameplay/session_controller.md`: stale r15 text pins updated (568 entries / `aa251774ca587d40` / 34,063 B / sha `bace472a…`, seed 12345 `11582cb9482299e1`).
- Evidence: `reports/evidence/fix12/agent52/par03_boundary_audit.json`, `reports/evidence/fix12/agent52/par03_independent_exe_audit.json`.

## Verification

Run from `C:\dgps4-a52\repo` on `agent-52/help-fix12` (Release Ninja build in
`build`, MinGW g++ 14.2.0); original exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B), provisioned with `python bin\ps4-fetch.py ensure`.

- `ninja -C build -j 4` -> up to date; `ctest --test-dir build -C Release --output-on-failure -j 4`
  -> `100% tests passed, 0 tests failed out of 198`.
- `build\bin\dg_gameplay_session_trace.exe full_round` -> 568 entries, hash
  `aa251774ca587d40`, 34,063 B LF, sha256 `bace472a…` (byte-identical to
  `analysis/gameplay/r15_full_round_trace.txt`); `--seed 12345` -> 568 /
  `11582cb9482299e1`.
- `build\bin\dg_playthrough.exe --repo-root . --out <run1|run2> --trace <...>\trace.jsonl --summary <...>\summary.json`
  -> both runs `ok=1 records=741 body_records=739 final_tick=2674
  final_screen=load sha256=f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`,
  traces byte-identical (100,664 B).
- `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"`
  -> `Ran 150 tests in 23.276s OK (skipped=1)` (includes agent-21, agent-31,
  agent-47, agent-9, trace tool suites).
- `python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  -> `PASS ... sha256=f18f77d0... bytes=100664 records=741`.
- `p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json`
  -> `PASS golden=p20.full_playthrough trace_sha256=f18f77d0... bytes=100664 records=741`.
- `p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  -> `checks passed: 79/79`, `RESULT: PASS`.
- `p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir build --cxx C:/mingw64/bin/g++.exe ...`
  -> `reference_flow ... records=788 bytes=139063 sha256=cd2802fd… runs=2 deterministic=true checks=63 passed`.
- `p20_agent31_acceptance.py run --runs 2 ...` -> `PASS (p20 acceptance run, 2 runs)`,
  `runs_completed`, `determinism`, `acceptance_all_runs` all ok.
- `p20_agent9_host_integration_check.py ... --build-dir build` -> `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=f18f77d0… records=741`.
- `p20_agent35_acceptance_audit.py --repo-root . --binary build\bin\dg_playthrough.exe --out analysis\parity\p20_agent35_acceptance_audit.json`
  -> exit 0; all hard checks PASS (`victory_coin=['base=800 coins=1600 resolved=true unresolved=']`),
  remaining entries are the 8 pre-existing documented project gaps.
- `python -X utf8 -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
  -> 20 tests OK; `tools\gameplay\p16_agent52_literal_audit.py --check` ->
  `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`.
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>` ->
  `[data] hashes 5/5 PASS; [vectors] 414/414 PASS; [dossier] 30/30 PASS;
  [constants] 111/111 PASS; [exe] 88/88 + 14/14 PASS; OVERALL PASS`.
- par03 audits (tools from `origin/agent-60/par03` `d99f2317`, run from a
  local copy because that branch is not merged here):
  - `par03_boundary_audit.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe`
    -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
    defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`
    (M1 1, M2 1, M3 1, M5 3, M6 1 — fix03 scope, out of fix12 scope);
    evidence `reports/evidence/fix12/agent52/par03_boundary_audit.json`.
  - `par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data`
    -> `checks=216 passed=216 failed=0 verdict=PASS`;
    evidence `reports/evidence/fix12/agent52/par03_independent_exe_audit.json`.
- Independent cross-check vs agent-32 (`ebdc0a77`): r15 trace, p20 trace and
  p20 golden SHA-256 values are identical to this branch's regenerated files.

## Handoff / Next steps

- **Owner agent-31:** merge `agent-52/help-fix12` (base `bfffe9f8`, i.e.
  a22's F6 slice included) or merge `agent-22/help-fix12` + this commit on
  top. Agent-32's `ebdc0a77` on `e2019bb3` independently produced
  byte-identical p20 artifacts, so merging either a32 or this p20 refresh is
  sufficient; if both are merged expect only same-content conflicts in the
  same files (resolve by keeping the `568` / `aa251774ca587d40` /
  `f18f77d0…` values).
- **After F1/F2/F5/F7/R2-3/W1 land**, re-run the refresh recipe (values will
  change if any agent alters the r15 trace or p20 records):
  1. `build\bin\dg_gameplay_session_trace.exe full_round > analysis\gameplay\r15_full_round_trace.txt` (LF bytes; record entries/hash/file sha).
  2. `build\bin\dg_playthrough.exe --repo-root . --out out\run1 --trace out\run1\trace.jsonl --summary out\run1\summary.json` (run twice for determinism; record records/body/sha).
  3. Update the pins in `tools/parity/p20_agent47_scoring_flow_audit.py`, `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`, `tests/parity/test_p20_agent21_reference_flow.py`, `tests/parity/test_p20_agent47_scoring_flow_audit.py`, `tests/gameplay/test_main_game_session_*.cpp`, `tests/ps4_app/test_runtime_*.cpp`, `tests/playthrough/CMakeLists.txt`, `docs/parity_playthrough.md`, `docs/gameplay/session_controller.md`.
  4. Regenerate artifacts: copy trace to `analysis\parity\p20_full_playthrough.trace.jsonl`, `p20_trace_tool.py golden --label p20.full_playthrough`, then re-run the five audit tools above (agent-47, agent-21 reference flow, agent-31 acceptance, agent-9 integration, agent-35 acceptance) and update `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (`fix12_merged_refresh` block).
  5. Re-run `ctest --test-dir build -C Release --output-on-failure -j 4` and `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"`.
- **Still open on owner/other helpers (untouched here):** F1/F2 BustBartender
  & BustBoth coin wiring (a25/a10), F5 GameOver/CS_Battle_GameOver hook
  (a18/a60), F7 Ending hooks (a60), R2-3 bridge (a49/a20), W1
  `StoryScriptRunner` `condition_state=story_state` in
  `RuntimeEngine::launch_gameplay` (a33/a51/a13/a57), fix03 M1/M2/M3/M5/M6
  scoring defects (separate board task, still open per par03 boundary audit).
- Console/PS4 hardware and live-original capture remain **PENDING/BLOCKED**
  on this host — do not claim hardware PASS.
