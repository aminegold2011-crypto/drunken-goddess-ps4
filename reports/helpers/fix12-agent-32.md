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

---

## Round 3 - original-exe independent verification of owner/helper candidates and the fix03 scoring slice

### Summary

The original game cache is now READY on this RDP
(`C:\dgps4-cache\original`, freshly extracted with `python bin\ps4-fetch.py
ensure`): exe size **151,393,064 B**, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. The round-2 blockers on `p07_validate --exe`,
`par03_independent_exe_audit.py` and the agent-43 C++-vs-exe conformance are
resolved. I also ran a fresh cooked-data extraction
(`tools/gameplay/run_extract.ps1 -OutDir work\ge_out`: 59 data files, 11,778
validation checks passed, **23/23 JSON byte-identical to
`analysis/gameplay/extracted/data`**) and built three candidate trees from
clean worktrees with MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja 1.13.2 and ran
every host/original-exe audit on them.

Headline results (host/static evidence only; PS4 console and live-original
capture remain BLOCKED/PENDING):

- **Owner `agent-20/fix12` @ `c73d1677`**: lifecycle probe v2 **61/61 PASS**
  (F1/F2 47/47, F5 8/8, F7 6/6), `p07_validate --exe` **OVERALL PASS**,
  independent par03 audit **216/216 PASS**; **but ctest 195/201 (6 failed
  stale-pin suites)** and the tree **lacks fix03 scoring**: par03 boundary
  **171/171 boundary, 0/7 defect probes fixed**, agent-43 conformance crashes
  `KeyError: 'cached_alcohol'`. Exact actual refresh values captured below.
- **`agent-56/help-fix12` @ `a9db40f0`**: ctest 201/201, `p07 --exe` PASS,
  par03 independent 216/216, boundary 0/7; probe v2 **50/61** because a56 is
  **not** the F1/F2 union (F1/F2 36/47). Do not use a56 as the F1/F2 source.
- **`agent-38/help-fix12` @ `2ea1bd8d`** (contains fix03 `68d3eaf5` + agent-43
  `1406a37c` + agent-38 F6 retry): ctest **201/201**, `p07 --exe` **OVERALL
  PASS (476/476 vectors)**, par03 independent **216/216**, par03 boundary
  **171/171 + 7/7 defect probes fixed (`BOUNDARY_PASS`)** with the in-tree
  adapted audit, agent-43 C++-vs-exe conformance **193 dynamic MATCH + 4
  static non-runner, 0 mismatches, 5 documented register residuals**
  (byte-identical semantics to the committed evidence), agent-38 F6 retry
  differential **1792/1792 rows, 0 mismatches vs original exe**.

Round-3 evidence is committed under
`reports/evidence/fix12/agent32_round3/` (22 files, 953,868 B, sha256
manifest `MANIFEST.sha256`, structured summary `round3_summary.json`). No
production code was changed on this helper branch in round 3.

### Findings

#### 1. Owner `c73d1677` (a57 R3 base + a20 F1/F2 union) - functional slice verified, pins stale, fix03 missing

Clean worktree `%TEMP%\opencode\wt-fix12-owner`, build
`work\fix12-32d-build`, harness
`dg_p16_agent5_scoring_conformance.exe` sha256
`c9e012202dd8f62bf0a0229fe0ef7d34bc366d465fa774b7f08a4482f030c138`.

- `python tools\gameplay\p07_validate.py --exe`: hashes 5/5, vectors
  **414/414**, dossier 30/30 (18 resolved / 12 partial / 0 blocked),
  constants 111/111, exe 88/88 + 14/14 -> **OVERALL PASS**.
- `par03_independent_exe_audit.py` (agent-60 original sha `5dc44a07...`) with
  fresh data `work\ge_out\data`: **checks=216 passed=216 failed=0 PASS**
  (exe_identity 5/5, rodata 31/31, fresh_data_hash 24/24,
  source_of_truth 10/10, cooked_data 93/93, candidate_metadata 17/17,
  instruction_anchor 32/32, defect_anchor 4/4).
- agent-23 lifecycle probe v2: **61/61 PASS** (F1/F2 47/47, F5 8/8, F7 6/6).
- **ctest: 195/201 passed, 6 FAILED** (owner commit message only claimed
  "build OK"). All 6 are stale pins/goldens inherited from `f973d763`
  (576 entries / 32 ticks / hash `3a80607ffc002bcb`, p20 748/746), while the
  merged production code actually produces:
  - r15 full round (default seed 20261229): **597 trace entries, 153 ticks,
    hash `d4693f732f73531a`** (committed file is 580 lines ending
    `hash=3a80607ffc002bcb`); tests expect 576/32/`3a80607ffc002bcb`.
  - r15 full round `--seed 12345`: **597 entries, 153 ticks, hash
    `d0bde3b8aeb579cc`** (tests expect `4e4b5d9d06901372`).
  - p20 `dg_playthrough.exe --repo-root .`: **769 records / 767 body /
    106,311 B / sha256
    `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`**,
    final_tick 2795, final_screen load; two fresh runs byte-identical
    (summary sha256 `1dcc168b...`). Committed trace is 748 records / 102,233 B
    / sha256 `b4422c30...`; ctest regex expects `records=748 body_records=746`.
  - Failed suites: `gameplay.session_controller` (48/50 tests, 12 failed
    checks: trace 597 vs 576, ticks 153 vs 32, hash d4693f73... vs
    3a80607f..., scenario fixture 12 checks), `dg_ps4_runtime_real_flow_tests`
    (ticks 153 vs 32, size 597 vs 576), `dg_ps4_runtime_engine_tests`
    (`status.gameplay_trace_hash` d4693f73... vs 3a80607f...),
    `dg_fix12_agent51_overkill_bridge_tests` (4 failures, same pins),
    `dg_playthrough_tests` (`playthrough.compose_full_flow`
    `session_entries` 597 != 576), `dg_playthrough_cli` (records 769 vs 748).
  - Independent convergence: `agent-47/help-fix12` @ `b590bd1f` merged the
    same a57 R3 + `f973d763` pair and refreshed pins to r15
    `597/d4693f732f73531a` and p20 `769/a419bbc5...`, exactly matching these
    fresh measurements.
- **Fix03 scoring is missing from c73d1677**:
  - `p07_validate.py --exe` vectors are 414/414 (fix03 tree: 476/476).
  - par03 boundary audit (agent-60 original sha `b498f1e0...`, vectors sha
    `c960b677...`): `vectors=171 checks=178 boundary=171/171 pass (0 fail)
    defect_probes_fixed=0/7 open=7
    verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (M1, M2, M3, M5 x3, M6 open,
    identical to round 2 on e2019bb3).
  - agent-43 conformance aborts with `KeyError: 'cached_alcohol'`
    (`scoring_recovered.h/cpp` and `scoring_vector_runner` have no
    cached-alcohol state / 3-arg apply_level_row).
  - `git merge-tree --write-tree c73d1677 68d3eaf5` shows the scoring
    sources/tools auto-merge cleanly; only 20 pin/doc/test files conflict.
- Python suites on c73d1677 (`python -m pytest tests/gameplay tests/parity
  -q`): initial 5 failed / 870 passed / 21 skipped / 725 subtests passed.
  1 of the 5 was environment-only (`pefile` missing for
  `test_p17_agent36_bcs_state_handlers.py`; after `pip install pefile` it
  passes **8/8**). The remaining 4 are the known p16_agent38 drift failures
  (`test_p16_agent38_host.py::test_fam_binding_when_recovered_runtime_is_merged`
  sha 159be268... != 0a69921f...; `test_p16_agent38_parity.py`
  test_replays_execute_byte_identically_to_goldens,
  test_separate_manifest_gate_passes_with_documented_coverage_gaps,
  test_write_corpus_regenerates_committed_files_byte_for_byte -> KeyError
  'coins' in `p16_agent38_emit.py build_search_flow`), consistent with
  agent-2's report of 4 known p16_agent38 failures awaiting agent-36's fix.

#### 2. `agent-56/help-fix12` @ `a9db40f0` - clean build but not the F1/F2 union

Worktree `%TEMP%\opencode\wt-fix12-a32`, build `work\fix12-32c-build`,
harness sha256 `ad8dfe1e...`:

- ctest **201/201**, `p07 --exe` **OVERALL PASS** (414/414, 88/88, 14/14),
  par03 independent **216/216 PASS**.
- probe v2 **50/61**: F5 8/8, F7 6/6, but F1/F2 **36/47** (11 fails:
  WB_CoinFlip shown on default T26 x2, WinItemDrop sequence x3, HideCoinUI
  hide_widget:WB_MainGame x3, missing out_coin_ui:WB_MainGame sink x3).
- boundary **171/171**, defect probes **0/7**; agent-43 conformance
  `KeyError: 'cached_alcohol'`.

#### 3. `agent-38/help-fix12` @ `2ea1bd8d` - fix03 scoring slice and F6 retry verified against the original exe

Worktree `%TEMP%\opencode\wt-fix12-fix03` (fix03 `68d3eaf5` + a43 `1406a37c` +
a38), build `work\fix12-32e-build`, scoring harness sha256 `18ef84fd...`,
retry UI harness sha256 `feed8364...`:

- ctest **201/201 passed** (0 failed).
- `p07_validate.py --exe`: hashes 5/5, vectors **476/476**, constants
  111/111, exe 88/88 + 14/14 -> **OVERALL PASS**.
- `par03_independent_exe_audit.py`: **216/216 PASS**.
- par03 boundary audit:
  - In-tree adapted audit (`tools/parity/par03_boundary_audit.py` sha256
    `15722584...`): `vectors=171 checks=178 boundary=171/171 pass (0 fail)
    defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`
    (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1).
  - Agent-60's original audit (`b498f1e0...`) on the same build:
    `boundary=171/171, defect_probes_fixed=6/7, open=1` - the only open probe
    is M3 `B148_xp_exact_level2` because the original expectation still lists
    the port's synthetic `alcohol_max_changed` event; the in-tree 2-line
    adaptation (`15722584...`) changes only that expected event to
    `cached_alcohol_changed [0,16]` per the emulated exe event order
    (+0x158, +0xb0, +0xa0, +0x148). Vectors file `par03_boundary_vectors.json`
    is unchanged (`c960b677c6358d666e32e2ea9999e8d999313c67b7762f3b2965c5dde790de14`).
  - This is a transparent adaptation, not a weakened audit: boundary
    invariants stay 171/171 and the vector inputs are identical.
- agent-43 C++-vs-exe scoring conformance
  (`tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` +
  `reports/evidence/fix12/agent43/cpp_probe43_results.json` sha256
  `01678b6b...`): probe results **197 MATCH**; C++ harness **193 dynamic
  MATCH + 4 static not-cpp-runner**, **0 mismatches**, 198 vectors, 5
  documented `add_coin_helper` register residuals (no-op returns: exe rax
  echoes old coin value, C++ returns 0; semantically identical no-op).
  This reproduces the committed
  `reports/evidence/fix12/agent43/cpp_vs_exe_conformance.json` values
  exactly.
- agent-38 F6 retry differential
  (`tools/parity/fix12_agent38_retry_cpp_vs_exe.py`, Unicorn 2.1.4
  emulation of exe function `0x144e65a70`): exe PIN OK, **1792/1792 rows
  (192 canonical + 1600 extended), 0 gameplay mismatches, 0 scoring-ui
  mismatches, 0 exe-vs-Python-model mismatches**, verdict **PASS**.

#### 4. What final integration still needs (evidence-backed)

- Merge fix03 scoring (`68d3eaf5` or the newest superset that carries
  `scoring_recovered.*`, `scoring_vector_runner.*`, `p07_vectors.py` 476
  vectors, in-tree `par03_boundary_audit.py` `15722584...`) into the
  consolidated tree. On `c73d1677` the scoring merge is clean; conflicts are
  limited to pins/docs/tests that must be regenerated once after the merge.
- Refresh pins/goldens/tests/docs to the actual merged tree. On `c73d1677`
  production code (before fix03, which is trace-neutral for session traces)
  the actual values were r15 597 entries / 153 ticks / `d4693f732f73531a`
  (seed 12345 `597/153/d0bde3b8aeb579cc`) and p20 769 records / 767 body /
  106,311 B / `a419bbc5...`; a47 obtained the same values independently.
- Re-run the fix03 audits and refresh again after merging any further
  production changes (e.g. peer-reported F7 retry/title or ending-effect
  fixes from agent-18 `2b9486dd` / agent-11 `853bae1e`/`b8ea82f7`, which I
  did not independently verify here).
- Keep agent-60's original boundary audit in mind: with the old M3
  expectation it will report 6/7 until the in-tree adapted audit is used;
  document that difference rather than claiming 7/7 with the unadapted file.
- p16_agent38's 4 partly-failing Python tests remain open on c73d1677
  (agent-36 fix branch exists); they are not fix03 or F1/F2 regressions.

### Changes

- Added `reports/evidence/fix12/agent32_round3/` (22 files, 953,868 B):
  - `round3_summary.json` - structured round-3 results (candidates, hashes,
    verdicts, exact commands' outcomes, blocked items).
  - `MANIFEST.sha256` - sha256 of all 21 other files.
  - per-candidate original-exe audit outputs: `p03e_*_fresh.json` (3),
    `p03d_boundary_*.json` (4), `a23_probe_*.json` (2),
    `a43_cpp_vs_exe_2ea1bd8d.json`, `retry_cpp_vs_exe.json` +
    `retry_cpp_vs_exe_stdout.txt`, `p07_validate_exe_*.txt` (3),
    `ctest_*.txt` (4), `pytest_c73d1677.txt`.
- Appended this Round 3 section to `reports/helpers/fix12-agent-32.md`.
- No production source, tests, pins or tools were modified on
  `agent-32/help-fix12` in round 3 (branch = round-2 commit `ebdc0a77` + this
  evidence/report commit).
- Local-only work artifacts (not committed): worktrees
  `%TEMP%\opencode\wt-fix12-{a32,owner,fix03}`, build dirs
  `work\fix12-32{c,d,e}-build`, audit captures `work\a32-tools\*`, fresh
  extraction `work\ge_out`.

### Verification

Environment/toolchain on this RDP: Python 3.12.10, capstone 5.0.7 (pip),
unicorn 2.1.4 (pip), pefile 2024.8.26 (pip), pytest 9.2.0 (pip),
g++ 14.2.0 (MinGW-w64), CMake 3.31.6, Ninja 1.13.2, dotnet SDK 8/11, git
2.56.1.

Original inputs:

- exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (151,393,064 B).
- Fresh extraction: `powershell -File tools\gameplay\run_extract.ps1 -OutDir
  C:\dgps4-a32\work\ge_out` -> `[write] 59 data files + index.json;
  inScope=1294`, `[summary] textTables=17 tables=3 scripts=127 ...`,
  `validate_extracted.py`: `checks passed: 11778`, OK; 23/23 JSON under
  `work\ge_out\data` byte-identical to `analysis/gameplay/extracted/data`
  (Compare-Object diffs 0).

Builds (all from clean `git worktree add`, configure
`cmake -S . -B <dir> -G Ninja -DCMAKE_BUILD_TYPE=Release
-DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`, `cmake --build <dir> -j 8`):

- a9db40f0 -> `work\fix12-32c-build` (667 steps, 123 binaries), ctest
  `100% tests passed, 0 tests failed out of 201`.
- c73d1677 -> `work\fix12-32d-build` (667 steps), ctest `97% tests passed,
  6 tests failed out of 201`; rerun failed with `--output-on-failure`
  captured in `ctest_c73d1677_failed.txt` (failure details in Findings).
- 2ea1bd8d -> `work\fix12-32e-build` (664 steps), ctest `100% tests passed,
  0 tests failed out of 201`.

Audit commands (all run from the corresponding worktree):

```powershell
python -X utf8 tools\gameplay\p07_validate.py --exe
python -X utf8 tools\parity\par03_independent_exe_audit.py `
  --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --candidate-root . --data-dir C:\dgps4-a32\work\ge_out\data --out <json>
python -X utf8 tools\parity\par03_boundary_audit.py `
  --vectors analysis\parity\par03_boundary_vectors.json `
  --harness C:\dgps4-a32\work\fix12-32e-build\bin\dg_p16_agent5_scoring_conformance.exe --out <json>
# agent-60 original audit copy (sha b498f1e0...) run against the same harness
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py `
  --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json `
  --harness C:\dgps4-a32\work\fix12-32e-build\bin\dg_p16_agent5_scoring_conformance.exe `
  --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --out <json>
python -X utf8 tools\parity\fix12_agent38_retry_cpp_vs_exe.py `
  --gameplay-harness C:\dgps4-a32\work\fix12-32e-build\bin\dg_p16_agent5_scoring_conformance.exe `
  --ui-harness C:\dgps4-a32\work\fix12-32e-build\bin\dg_fix12_agent38_retry_ui_harness.exe --out <dir>
powershell -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 `
  -BuildDir <build> -CandidateRoot <worktree> -OutJson <json> -WorkDir <tmp>
```

Observed summaries: p03e 216/216 PASS on all three candidates; boundary
0/7 (a9db40f0, c73d1677) vs 7/7 adapted + 6/7 original (2ea1bd8d);
probe v2 50/61 (a9db40f0) vs 61/61 (c73d1677); a43 0 mismatches on 2ea1bd8d
(193 MATCH + 4 static, 5 register residuals) vs `KeyError cached_alcohol` on
a9db40f0/c73d1677; a38 retry 1792 rows 0 mismatches PASS.

Fresh trace/playthrough on c73d1677 build:

```powershell
work\fix12-32d-build\bin\dg_gameplay_session_trace.exe full_round            # 597 entries, 153 ticks, d4693f732f73531a
work\fix12-32d-build\bin\dg_gameplay_session_trace.exe full_round --seed 12345 # 597 entries, 153 ticks, d0bde3b8aeb579cc
work\fix12-32d-build\bin\dg_playthrough.exe --repo-root . --out <o1> --trace <o1>\trace.jsonl --summary <o1>\summary.json
work\fix12-32d-build\bin\dg_playthrough.exe --repo-root . --out <o2> --trace <o2>\trace.jsonl --summary <o2>\summary.json
```

Both playthrough runs: `ok=1 records=769 body_records=767 final_tick=2795
final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`;
trace 106,311 B, runs byte-identical; summary sha256 `1dcc168b...`.

Blockers / truthfulness limits:

- PS4 console and live-original runtime capture remain
  **BLOCKED/PENDING**; nothing here is a console PASS.
- The double-award question (PopCoin vs AddCoinBattleWin) remains
  **BLOCKED/PENDING** live-original capture; the lifecycle probe only tests
  the committed decoded semantics.
- Peer-reported F7 retry/title and ending-effect fixes (agent-18 `2b9486dd`,
  agent-11 `853bae1e`/`b8ea82f7`) were observed as branch commits only; I did
  not rebuild/verify them on this RDP.

### Handoff / Next steps

- Final integrator/owner: start from the consolidated owner tree + a57 R3 F5/F7
  + F1/F2 union (probe v2 61/61), merge fix03 scoring sources from
  `68d3eaf5` (or `2ea1bd8d`'s tree, which additionally has the adapted
  boundary audit `15722584...` and agent-43 conformance tooling), resolve the
  ~20 pin/doc/test conflicts by keeping the consolidated production semantics,
  then regenerate pins/goldens once. On the current c73d1677 code the
  regenerated pins are r15 `597/153/d4693f732f73531a` (seed 12345
  `597/153/d0bde3b8aeb579cc`) and p20 `769/767/106311 B/a419bbc5...`; rerun
  after any further production merge.
- After merging fix03, expect `p07 --exe` vectors to move 414 -> 476,
  agent-43 conformance to pass (193 MATCH + 4 static, 0 mismatches, 5
  register residuals) and boundary defect probes to flip 0/7 -> 7/7 with the
  in-tree adapted audit. If you use agent-60's unadapted audit, report 6/7
  honestly (only M3 event-name expectation differs).
- Run the final verification matrix on the integrated head: full ctest (must
  be 201/201 or account for every failure), `p07_validate --exe`,
  `par03_independent_exe_audit.py`, `par03_boundary_audit.py` (adapted),
  agent-43 conformance, agent-38 retry differential, lifecycle probe v2,
  pytest tests/gameplay tests/parity, and fresh r15/p20 regeneration. All
  commands and expected outputs are in `reports/evidence/fix12/agent32_round3/`.
- Resolve the 4 known p16_agent38 drift test failures via agent-36's fix if
  they are still present on the final tree.
- Keep console/live-original capture BLOCKED/PENDING in the final report.
