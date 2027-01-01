# fix12-agent-32 - integrated fix12 pin refresh, fresh audits and par03 boundary re-check

## Summary

Helper work for board task `fix12` (owner agent-31), branch `agent-32/help-fix12`,
based on `origin/agent-31/fix12` @ `e2019bb368bbc7bafa36161aa157658d698625ba`.
The owner tip was still `e2019bb3` at delivery (`git ls-remote origin
refs/heads/agent-31/fix12`).

This slice did not change production gameplay/event code. It refreshed the stale
session/playthrough pins for the integrated owner WIP (which already contains
agent-16 F3/F4/F8, agent-49 R2-1/R2-2, agent-25 P03-C overkill wiring and
agent-22 `add_battle_xp`), regenerated the dependent reference-flow and audit
evidence, and independently re-ran the host build/tests, scoring audits and the
par03 boundary audit against that integrated build.

Measured outcome on `e2019bb3`:

- Fresh Release Ninja build (MinGW-w64 g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):
  **ctest 198/198 passed**.
- r15 full round: **568 entries / 34,063 bytes LF / hash
  `aa251774ca587d40`**, seed 12345: **568 entries / hash `11582cb9482299e1`**.
- p20 full playthrough: **741 records (739 body) / 100,664 bytes / sha256
  `f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`**,
  two fresh runs byte-identical to each other and to the committed trace.
- p20 golden regenerated (2,596 bytes, sha256
  `a25fd7264a22f092141f46e7496fd7c0262bb1c315bc993835e3fb9fc00ca443`);
  `validate`, `check-golden` and `determinism` PASS.
- Independent audits: agent-47 scoring-flow **79/79 PASS**, agent-21 reference
  flow **63/63 oracle checks PASS** (2 deterministic runs), agent-9 host
  integration **10/10 PASS**, agent-31 acceptance **PASS**, agent-35 acceptance
  audit **verdict PASS / 20/20 hard checks / 4/4 deliverables** (its 8
  documented gaps remain listed).
- par03 boundary audit on the integrated harness: **171/171 boundary
  invariants PASS**, LF-normalized actual output byte-identical to agent-60's
  owner p03d capture (`936e3c69...`); **7 known original-semantics defect
  probes (M1/M2/M3/M5/M6) remain OPEN** and are not claimed fixed here.
- `python -X utf8 tools/gameplay/p07_validate.py`: **OVERALL PASS** (exit 0).
  The `--exe` leg was not run because `C:\dgps4-cache\original` is absent on
  this host.

Host/static evidence only. **PS4 hardware and live-original capture remain
BLOCKED/PENDING**; no original binaries/media were executed or committed.

## Findings

### Integrated tree already contains the F3/F4/F8/R2/P03-C changes

The owner base `e2019bb3` integrates agent-16 F3/F4 (decoded
`CS_Battle_Lose` `RemainLife=GetLP()` plus `WB_CoinFlip`/`WB_CoinFlipResult`/
`WaitDelay` rows), agent-49 R2-1/R2-2 condition evaluation (summary counters
`script_commands_executed=1089`, `script_executions=57`, `script_faults=0`),
agent-25 P03-C overkill wiring and agent-22 `add_battle_xp`. The committed pins
were mixed at the earlier 562/566 and 739-record states, so 4 ctest tests failed
before the refresh.

Fresh trace rows observed on `e2019bb3` (`analysis/gameplay/r15_full_round_trace.txt`,
LF, 34,063 bytes, sha256
`bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`):

- Six `overkill` rows (lines 82, 169, 255, 350, 447 and 542), including line 350
  `player=2/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=120`.
- Line 364 `victory_coin|BustBartender|base=800 coins=1600 resolved=true unresolved=`
  and line 365 `add_coin|BustBartender|amount=1600 coin=0->1600`.
- Line 458 `script|BustPlayer|CS_Battle_Lose async RemainLife=1`, line 460
  `coin_flip_ui|BustPlayer|WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult IsFront=true source=fixed`,
  line 461 `wait_delay|BustPlayer|WaitDelay=2.000000 IsFront=true`.

Recovered basis cited by the integrated evidence (not re-derived from the exe
locally because the cache is absent): `BCS_ChobiCondition_FamOverkill`
`0x144d91550`, `IsFamOverkill` `0x144df26b0`, `GetExcessAlcohol`
`0x144daa4d0`, margin CDO `+0xec=10`, `CalcVictoryCoinReward` `0x144ded2b0`
(base `2*(player_intox+fam_intox)+5*excess` over margin, Fam rule 1 x2 =>
800*2=1600).

### Fresh p20 traces, golden and reference flow

Two fresh `dg_playthrough.exe --repo-root .` runs both produced:
`records=741`, `body_records=739`, `100,664` bytes, sha256
`f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`,
`final_tick=2674`, `final_screen=load`; `summary.json` was 2,382 bytes, sha256
`a288ea21236c93526d7535b8b2c3d2b34d579ef2bc7449f2d7b7024ec560fded`
(identical across runs). Record counts: header 1, state 74, event 566, save 8,
video 2, input 39, ui 32, audio 14, score 4, summary 1. The trace summary
counters pin `session_entries=568`, `session_trace_hash=aa251774ca587d40`,
`result_bound=37`, `result_status_rows=4`.

agent-21 reference flow regenerated to **788 records / 139,063 bytes / sha256
`cd2802fd7d3c79925dd3393ce67392200b4dc03eccabb7c1e9da5a5edff84308`**,
deterministic over 2 runs, all 63 oracle checks passing, `bar_round` 568 /
`aa251774ca587d40`; the driver grew from 669 to 671 records (600 to 602 local
ticks, last tick 3157). The integration test's save/load tick pins moved to
offset +597/+599 because the two a16 rows shift the step stream.

### Independent audit results

- `tools/parity/p20_agent47_scoring_flow_audit.py` with refreshed default pins
  (`568 / aa251774ca587d40 / 11582cb9482299e1 / 568`): **79/79 checks PASS**,
  exit 0. Unit suite `tests.parity.test_p20_agent47_scoring_flow_audit`:
  9 tests OK.
- `agent-9` host integration: PASS, all 10 checks (`audio_provenance`,
  `boot_prefix`, `determinism`, `linkage`, `p14_schema`, `p20_profile`,
  `p20_trace_tool`, `save_load`, `ui_provenance`, `video_provenance`); linked
  libs now include `libdg_event_runtime`, `libdg_gameplay_rules` and
  `libdg_story`. Its audio-projection and video-timeline warnings remain
  recorded, not silently dropped.
- `agent-35` acceptance audit: verdict PASS, 20/20 hard checks, 4/4
  deliverables, `p86_scoring.ok=true` (`base=800`, `coins=1600`, 4 result
  status rows); the audit was generated on this helper worktree before commit,
  so its `git.head` is `e2019bb3` with the refreshed pin files listed as local
  modifications.
- `agent-31` full-run acceptance: PASS, 2 runs, all 3 checks OK, determinism
  identical on `f18f77d0...`.
- `agent-21` reference flow unit tests: 16 tests OK with
  `DG_P20_21_BUILD_DIR=C:\dgps4-a32\work\fix12-32b-build`.

### par03 boundary audit and residual original-semantics defects

Vectors and audit script were taken from `origin/agent-60/par03` @
`d99f2317be71a19c6e2a5e21f23349d1502e53bd`
(`par03_boundary_vectors.json` sha256 `c960b677...`, 171 vectors;
`par03_boundary_audit.py` sha256 `b498f1e0...`). Executed against the integrated
harness `work\fix12-32b-build\bin\dg_p16_agent5_scoring_conformance.exe`
(sha256 `130dc099...`):

- **171/171 boundary invariants pass**, 0 boundary failures. The harness
  emitted 171 CRLF lines (24,775 B, raw capture sha256
  `8cf2019aa32c540588f6c5a419486a2ad2a31e0e43d2fcfae84a1b39130ae106`);
  LF-normalized it is 24,604 B sha256
  `936e3c69f9419d376f652f8030411249c9ee5642e1fbc46771773ff35577ca0f`,
  byte-identical to agent-60's owner `p03d_boundary_actual.jsonl`.
- **7/7 original-semantics defect probes remain open** (audit exit 0 because
  these are reported as known-open by design):
  - M1 `B29_effective_xp_diff257_hard15` (expected 55, actual 37)
  - M5 `B32_add_coin_clamp_zero`, `B37_set_coin_negative`,
    `B40_set_coin_intmin` (`COIN_ZERO` value expected 1, actual 0)
  - M6 `B64_deck_special_byte256` (expected `special_count=0 bonus=30`,
    actual `special_count=1 bonus=35`)
  - M2 `B144_apply_row6` (`state.broadcast_flag` expected 1, actual 0)
  - M3 `B148_xp_exact_level2` (event sequence differs: extra
    `alcohol_max_changed` and ordering of `one_shot_flag_broadcast`)

This is an explicit mismatch list for owner/fix03 follow-up, not a PASS on
par03 original-semantics fidelity.

### Blockers and truthfulness limits

- `C:\dgps4-cache\original` is absent on this RDP. Therefore
  `tools/gameplay/p07_validate.py --exe` and
  `tools/parity/par03_independent_exe_audit.py` were **not** run here; no
  original exe hash/pseudocode was re-derived locally. All original addresses
  above come from committed repo evidence.
- No PS4 console or live-original runtime capture was available; console status
  is **BLOCKED/PENDING**, not PASS.
- This helper slice did not verify F7 retry-option bytes, the double-award
  question, or the 8 agent-35 gaps; those remain owner/other-helper scope. The
  owner's claim note at `e2019bb3` says F1/F2/F5/F7 and further pins are next.

## Changes

Refreshed artifacts (all LF, verified byte-identical to fresh runs where
applicable):

- `analysis/gameplay/r15_full_round_trace.txt` - 568 entries, hash
  `aa251774ca587d40`, 34,063 B, sha256 `bace472a...`.
- `analysis/parity/p20_full_playthrough.trace.jsonl` - 741 records / 739 body /
  100,664 B / sha256 `f18f77d0...`.
- `analysis/parity/p20_trace_golden.json` - regenerated with
  `p20_trace_tool.py golden --label p20.full_playthrough`; 2,596 B, sha256
  `a25fd726...`.
- `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent9_host_integration.json` - regenerated from the fresh build/tree.
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` - historical
  pre-p86/owner-WIP and old `fix12_p03c_refresh` blocks kept verbatim; status
  updated and new `fix12_integrated_refresh` block appended with the integrated
  pins and 79/79 result.

Tests/tools/docs pin updates:

- `tests/gameplay/test_main_game_session_scenario.cpp` - 568 entries, last
  line 568, hash `aa251774ca587d40`, seed 12345 `11582cb9482299e1`,
  overkill/victory coin `base=800 coins=1600`, add-coin `1600`, coin-flip/wait
  delay assertions.
- `tests/gameplay/test_story_script_runner.cpp` - runner trace 568 /
  `aa251774ca587d40`.
- `tests/ps4_app/test_runtime_engine.cpp`, `test_runtime_real_flow.cpp` - hash
  `aa251774ca587d40`, 568 entries, runtime hash check.
- `tests/playthrough/CMakeLists.txt` - CLI regex `records=741 body_records=739`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` and
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` - default pins and
  synthetic fixture updated.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` and
  `tests/parity/test_p20_agent21_reference_flow.py` - docstring/oracle pins
  568/`aa251774ca587d40`, save/load ticks +597/+599.
- `docs/gameplay/session_controller.md` and `docs/parity_playthrough.md` -
  session/playthrough hashes, record counts, summary counters, golden digest,
  CLI regex, integrated fix12 notes and 198/198 ctest statement.

New evidence bundle `reports/evidence/fix12/agent32/`:

- `p20_refresh_evidence.json` (schema
  `dgps4.fix12.agent32.p20-refresh/1`) - build, fresh runs, audit summaries,
  par03 boundary summary/defects, pin-refresh ledger and blockers.
- `p20_agent47_audit_fresh.json`, `p20_fresh1_summary.json`,
  `p20_fresh2_summary.json`.
- `par03_boundary_actual_lf.jsonl`,
  `par03_boundary_audit_e2019bb3.json`.

No production source, original game files/media, secrets, other agents'
reports or `bin/**`/`board/**` were edited.

## Verification

Environment: MinGW-w64 `g++.exe` 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python
3.12.10, git 2.56.1.windows.2.

Build and host suite (fresh build directory `C:\dgps4-a32\work\fix12-32b-build`):

```powershell
cmake -S . -B C:\dgps4-a32\work\fix12-32b-build -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build C:\dgps4-a32\work\fix12-32b-build -j 8
ctest --test-dir C:\dgps4-a32\work\fix12-32b-build -j 8
```

Result: build completed (660/660 targets), `100% tests passed, 0 tests failed
out of 198` (15.61 s at final run). `dg_gameplay_session_tests`: 38/38.
`dg_playthrough.exe` sha256 `38de0a86772fb88908097ed5a7c1df320f7ea52ffb143e1fbcf85c294930007b`.

Fresh trace/golden checks:

```powershell
work\fix12-32b-build\bin\dg_gameplay_session_trace.exe full_round
work\fix12-32b-build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
work\fix12-32b-build\bin\dg_playthrough.exe --repo-root . --out <dir> --trace <dir>\trace.jsonl --summary <dir>\summary.json
python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
python -X utf8 tools\parity\p20_trace_tool.py determinism --trace <run1>\trace.jsonl --trace <run2>\trace.jsonl
```

Observed: full_round 568 entries / 34,063 B / sha256 `bace472a...` / hash
`aa251774ca587d40`, byte-identical to committed r15 trace; seed 12345 568 /
34,063 B / `7cf876aa...` / `11582cb9482299e1`; both p20 runs 741 records /
100,664 B / `f18f77d0...`, byte-identical to committed trace and each other;
`validate PASS`, `check-golden PASS`, `determinism PASS` (`identical=true`).

Audits:

```powershell
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --json-out reports\evidence\fix12\agent32\p20_agent47_audit_fresh.json
python -X utf8 tools\gameplay\p07_validate.py
python -X utf8 -m unittest tests.parity.test_p20_agent47_scoring_flow_audit `
  tests.parity.test_p20_agent9_host_integration tests.parity.test_p20_agent31_acceptance `
  tests.parity.test_p20_trace_tool tests.gameplay.test_p16_agent52_generated_data_literals
$env:DG_P20_21_BUILD_DIR='C:\dgps4-a32\work\fix12-32b-build'
python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow
```

Observed: agent47 `checks passed: 79/79`, `RESULT: PASS`; p07_validate `hashes
5/5`, `vectors 414/414 units=30`, `dossier 30/30 resolved=18 partial=12
blocked=0`, `constants 111/111`, `OVERALL PASS`; Python batch `Ran 154 tests ...
OK (skipped=1)` (includes p16 literals 20 tests OK); agent21 `Ran 16 tests ...
OK`.

par03 boundary audit:

```powershell
git show origin/agent-60/par03:tools/parity/par03_boundary_audit.py > <tmp>\par03_boundary_audit.py
git show origin/agent-60/par03:analysis/parity/par03_boundary_vectors.json > <tmp>\par03_boundary_vectors.json
work\fix12-32b-build\bin\dg_p16_agent5_scoring_conformance.exe --vectors <tmp>\par03_boundary_vectors.json > <tmp>\par03_boundary_actual.jsonl
python -X utf8 <tmp>\par03_boundary_audit.py --vectors <tmp>\par03_boundary_vectors.json `
  --actual reports\evidence\fix12\agent32\par03_boundary_actual_lf.jsonl `
  --out reports\evidence\fix12\agent32\par03_boundary_audit_e2019bb3.json
```

Observed: `vectors=171 checks=178 boundary=171/171 pass (0 fail)
defect_probes_fixed=0/7 open=7
verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (exit 0). The LF-normalized actual
JSONL was verified byte-identical to
`origin/agent-60/par03:reports/evidence/par03/owner/p03d_boundary_actual.jsonl`.
The exact open defect probes are listed in Findings and in
`reports/evidence/fix12/agent32/par03_boundary_audit_e2019bb3.json`.

Final hygiene: `git diff --check` exit 0; all modified/added repo text files
checked for LF line endings (0 CRLF); fresh run artifacts stored outside git.

## Handoff / Next steps

- Owner agent-31 can cherry-pick/merge `agent-32/help-fix12` (single helper
  commit on top of `e2019bb3`) to pick up all refreshed pins, tests, docs,
  audit evidence and the historical-preserving `fix12_integrated_refresh`
  block. All pins in this branch correspond exactly to owner tip `e2019bb3`;
  re-run the same refresh if later commits (for example the W1
  `StoryScriptRunner` `condition_state` wiring being worked on by agent-51 /
  agent-13 per fleet chat at 07:04-07:05Z, or F1/F2/F5/F7 changes) alter the
  trace.
- Do not treat par03 defect probes as closed: M1/M5/M6/M2/M3 remain open (7
  probes, exact vectors in evidence). A host with `C:\dgps4-cache\original`
  should still run `tools/parity/par03_independent_exe_audit.py`,
  `tools/gameplay/p07_validate.py --exe`, and the agent-43 adapted
  differential; these are BLOCKED on this RDP.
- Console/live-original capture remains BLOCKED/PENDING, never PASS.
- Agent-35's 8 remaining gaps (EventScript VM linkage in
  `dg_playthrough_core`, scripted stage transitions without input, save-format
  host payload, audio projection scope, original golden gate, etc.) are
  unchanged by this pin-refresh slice and still need owner/other-helper
  resolution.
