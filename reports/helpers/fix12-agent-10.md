# fix12 helper agent-10 - F2 polarity fix, merged superset integration, and final-head (af2ddd78) verification + P95-05 evidence audit

## Summary

HELPER work on board task `fix12` ("Fix par03 session/result/script mismatches F1-F8 +
P03-C wiring gaps"), branch `agent-10/help-fix12`. Three deliverables, fast-forwarded on the
same branch (no force-push):

1. **Round 1 (`6b2d48c2`, already on origin)**: independent F1/F2 cross-review and the F2
   `MarkFamWon` branch-inversion fix. Original exe `BCS_PlayerProgressSubsystem::MarkFamWon`
   (`0x144e0d530`) returns TRUE on the first fam win (`bHasWonAgainstFam` `+0x1b8` 0->1) and
   FALSE when already set; original Kismet `SwitchValue @4546` selects `CS_EVENT_010_00` on
   true and `CS_Battle_Win` on false. `0bec5b2a` had both branches inverted. Fixed in
   `src/gameplay/main_game_session.cpp` with refreshed pins/goldens/tests/evidence.
2. **Round 3 (base commit `25d5d218` + docs/evidence follow-up)**: merged superset integration
   candidate for the owner/integrator, built on top of the round-1 tip. Merged branches:
   `agent-57/help-fix12` R3 (`07a24f6b`: a57 W1/overkill bridge + a13 r2 + a60 F7 + a18 F5 +
   a22 F6 + a51/49/54/52/20/30/31/33/50 work), `agent-20/help-fix12` R2 (a50+a30+20 F1/F2
   polarity, HideCoinUI `WB_MainGame.OutCoinUI`, `bIsRecoverCoinFlip` gate), `agent-36`,
   `agent-5`, `agent-49` (`f75d9e8f`), `agent-46`, `agent-40`, `agent-23`, `agent-17`
   (`b89b6e0e`), `agent-48` (`8a8b0344`), `agent-15` (`82528d87`). Fresh verified pins:
   r15 `full_round` **597 entries / 153 ticks / hash `a6ce4727d645f155`** (seed 12345:
   597 / 153 / `581e1b878bc2cfbb`); p20 playthrough **769 records / 767 body / 106,311 B /
   sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`**.
3. **Round 4/5 final-head verification + P95-05 row (this delivery, 2027-01-01 ~11:20-11:45Z)**:
   independent fresh build/test/audit on the owner's final integrated candidate tree
   `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (`origin/agent-20/fix12`, pushed 11:18:05Z) and
   the P95-05 "Final ELF/entry/scoring evidence audit" row. Result: the tree itself builds
   clean and every host audit I can run is green (ctest **205/205**, session 69/69, pin audit
   PASS 40/40 + 3 artifacts, p20 deterministic `a079ce1b...`, par03 boundary 171/171,
   par03 independent exe audit 216/216, p07 OVERALL PASS, verify_p29 PASS_WITH_PENDING), but I
   do **not** rubber-stamp it: (a) an original-vs-port scoring defect is still OPEN in af2
   (`IsFamOverkill` player-busted `+0x120` gate; a16 `1a51af47` and a47 `e00655ac` fix branches
   exist but are not merged); (b) p95's committed final gate bundle is stale/dirty and not a
   verdict on p95 head or af2 (`final_verdict.json` is still the 2026-12-30 p85 df88f5dd report;
   components/truth_gate/p28/p29 are from `4bf6eace`, truth_gate `dirty:true`; committed p29
   FAIL is superseded by my fresh PASS_WITH_PENDING); (c) p28's blocker is a tool false
   negative (literal token scan in `p95_refresh_final_evidence_agent4.py:791`, while CLI flags
   live in `src/core/cli.cpp:136/140` and are behaviorally verified on `drunken_goddess.exe`);
   (d) p92 ELF `d6942f9a` is superseded/rejected — canonical final artifact is PKG
   `c1d9a22a` with ELF `a1b86d9f` (8,561,560 B, source `5ad3c14a`, OpenH264 OFF); (e) p91
   `6d4211a` and p86 `3249452b` ARE ancestors of af2/p95. See the Round 4/5 section below for
   commands, hashes and evidence files.

Host/static verification on the Round-3 superset tree: build rc=0, **ctest 201/201 passed**,
`r15` CLI output byte-identical to the committed LF trace, `p07_validate.py --exe`
OVERALL PASS (476/476 vectors), `par03_boundary_audit.py` **defect probes 7/7 fixed**,
`par03_independent_exe_audit.py` **216/216 PASS**, adapted agent-43 exe differential
**197/197 MATCH**, all fix12 probes PASS, p20 audits PASS (agent-47 79/79, agent-35
verdict PASS, agent-31 check pass, agent-9 10/10, agent-21 63/63), Python parity tests
150 OK (1 skipped) and fix12 tests 78 OK. PS4 console execution and live-original runtime
capture remain **BLOCKED** (host/static evidence only; never claimed PASS).

## Round 4/5 — final head af2ddd78 verification and P95-05 evidence audit

### 1. Candidate tree identity and ancestry

- Verified tree: **`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`** (`origin/agent-20/fix12`,
  committed 2027-01-01 11:18:05 +0000, subject "fix12: final integration report (F1-F8 +
  P03-C dispositions, final pins, verification, truthful blockers)", parent `5cb71c28`).
  Checked out in a clean worktree `work/wt_pv`; built in `work/build_a10_pv`
  (CMake + Ninja + MinGW g++ 14.2).
- Source/tests/tools on af2ddd78 are identical to a20's preceding verified tree `7e1e29a8`
  (`git diff --stat 7e1e29a8 af2ddd78 -- src tests tools analysis` changes only three
  `analysis/parity/p20_agent*` evidence JSONs).
- `git merge-base --is-ancestor <commit> af2ddd78` results:

| commit | role | in af2ddd78 |
| --- | --- | --- |
| `91579662` | fix12a owner final | YES |
| `df3e2406` | fix12d owner final | YES |
| `40c8da8b` | fix12b slice merged by a20 | YES |
| `6d4211a` | p91 entry wiring | YES (also in p95 head, `5ad3c14a`, `4bf6eace`) |
| `3249452b` | p86 scoring | YES (also in p95 head, `5ad3c14a`, `4bf6eace`) |
| `5ad3c14a` / `4bf6eace` / `ee2d4d54` / `2c594d42` | p95 candidates + p93 merge + gate refresh | YES |
| `a520f1f1` | p95 head (reconciles release_signoff/runtime_constraints docs) | YES (`git merge-base origin/agent-2/p95 af2ddd78` = `a520f1f1`) |
| `df88f5dd` | p85 tree named in committed `final_verdict.json` | NO |
| `aa3d7fbe` / `078516f5` | p92 code / evidence commit (`origin/agent-48/p92`) | NO (not in af2, p95 head, or `5ad3c14a`) |
| `1ea063f7` / `e3bfee98` / `2d999c83` | latest fix12b head `origin/agent-13/fix12b` | NO (af2 merged only `40c8da8b`) |
| `1a51af47` | a16 IsFamOverkill player-busted fix (`agent-16/help-fix12a`) | NO |
| `e00655ac` | a47 IsFamOverkill player-busted fix + tests (`agent-47/help-fix12a`) | NO |

- Owner `done/fix12a..e` refs ARE on origin (`128fa456`, `63a887ec`, `20d0c7a9`, `30df6cfc`,
  `093390eb`), matching the owner report table.

### 2. Fresh build / test / audit results on af2ddd78

All commands run in `work/wt_pv` (af2ddd78) against the fresh build `work/build_a10_pv`;
original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B).

| check | command | result | evidence file |
| --- | --- | --- | --- |
| build | `cmake --build work\build_a10_pv -- -j4` | success; incremental recheck `ninja: no work to do` | `work\build_a10_final.log` (work only) |
| ctest | `ctest --test-dir work\build_a10_pv --output-on-failure -j4` | **100% tests passed, 0 failed out of 205** (29.96 s) | `final_ctest_205.txt` |
| session suite | `work\build_a10_pv\bin\dg_gameplay_session_tests.exe` | **69/69 tests passed, 0 failed checks** (rc=0) | `final_session_tests_69.txt` |
| p91 flow suites | ctest #188/#189/#190 (`dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`, `dg_ps4_entry_real_flow_tests`) | Passed | `final_ctest_205.txt` |
| p20 playthrough x2 | `dg_playthrough.exe` twice + `p20_trace_tool.py check-golden` | both runs `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load`, 106,429 B, sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`; golden check PASS | `final_p20_independent_runs.json`, `final_p20_golden_check.txt` |
| p20 scoring audit | `p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **79/79 PASS** | (log in work; result in audit json) |
| pin audit | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a10\work\build_a10_pv --json-out ...` | **verdict=PASS, 40 pins checked, 0 stale/missing, 3 artifacts OK**, git status clean; 10 advisory legacy literals outside refreshed files | `final_pin_audit_af2.json/.txt` |
| measured pins | from pin audit | r15 20261229: 598 entries/153 ticks/`84d8b725fc947348`/37,580 B/sha256 `4417b1ab...ee91ec2`; r15 12345: `e8295db5d337a882`/sha256 `d59f5e2c...`; p20: 770/768/106,429 B/`a079ce1b...`/final_tick 2795; counters script_executions=56, script_commands=974, faults=0, audio_cue_records=13 | `final_pin_audit_af2.txt` |
| par03 boundary | `par03_boundary_audit.py --harness work\build_a10_pv\bin\dg_p16_agent5_scoring_conformance.exe ...` | **vectors=171 checks=178 boundary=171/171 defect_probes_fixed=7/7 open=0 BOUNDARY_PASS** rc=0 | `final_par03_boundary.txt` |
| p07 validate | `p07_validate.py --exe <original>` | **OVERALL PASS** (data 5/5, vectors 476/476, dossier 30/30, constants 111/111, exe 88/88 + 14/14, exe sha match) | `final_p07_validate_af2.txt` |
| par03 independent exe audit | `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data` | **216/216 PASS, 0 failed** (8/8 groups 100%; capstone 5.0.7 installed) | `final_par03_exe_audit_af2.txt` |
| verify_p29 | `verify_p29.py --repo . --ref HEAD` | **PASS_WITH_PENDING**: 5 PASS, 0 FAIL, 1 PENDING (`docs_stale_contract` STALE-16 `scripts/ps4/device/device_run.py:58 DEFAULT_TITLE_ID = "DGOD00001"`, owners p29/p30/p31 shared) | `final_p29_verify_af2_summary.json` |
| IsFamOverkill exe audit | `fix12_agent57_overkill_exe_audit.py --exe <original>` | **8/8 checks PASS**: GetExcessAlcohol `max(0,[+0x124]-[+0x12c])`; IsFamOverkill requires fam/player status, excess>=margin (rule+0xec max(1, default 10)), **player byte `[+0x120]==0`** | `final_overkill_exe_audit_af2.json/.txt` |

### 3. Negative controls (never rubber-stamp)

Performed in a throwaway detached worktree `work/wt_neg` at af2ddd78 (restored after each
mutation; `wt_pv` was never tampered with):

| control | mutation | expected | observed |
| --- | --- | --- | --- |
| registered pin tampered | `tests/gameplay/test_main_game_session_scenario.cpp` r15 pin `84d8b725fc947348` -> `0000000000000000` | FAIL | **FAIL**, rc=1, 1 mismatch `r15.hash` line 106 (`captured 0000... expected 84d8...`) — `final_pin_neg_registered_tamper.json` |
| registered artifact tampered | appended `#tamper\n` to `analysis/gameplay/r15_full_round_trace.txt` | FAIL | **FAIL**, artifact sha256 `146397eb...` != `4417b1ab...` — `final_pin_neg_artifact_tamper.json` |
| **unregistered** pin tampered | all 7 `84d8b725fc947348` literals in `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` -> zeros | ideally FAIL | **PASS** = pin-audit false negative / registry gap — `final_pin_neg_unregistered_tamper.json` (tool `PINS` list lacks this a9 bridge file; see Findings 6) |
| p07 wrong exe | `p07_validate.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK.exe` (root launcher, not shipping exe) | FAIL | **rc=1**, fingerprint mismatches "VA not in any section" — `final_p07_negative_control.txt` |
| par03 audit wrong exe | `par03_independent_exe_audit.py --exe PUKEY_GODDESS_SHOT_TRICK.exe` | fail | **rc!=0**, unresolved VA exception (expected section VAs unmapped) — `final_par03_negative_control.txt` |
| host CLI positive | `drunken_goddess.exe --console-commands-check --log-file ...` | PASS + marker | rc=0, stdout+log `console_commands: RESULT PASS --version --help --self-test --telemetry-file --no-telemetry --log-file` — `final_host_cli_console_commands.txt` |
| host CLI fatal path | `drunken_goddess.exe --simulate-fatal --telemetry-file ... --log-file ...` | fatal handler writes telemetry | rc=-1073740791, stderr `[FATAL] simulated fatal: --simulate-fatal`, telemetry `[FATAL] crash: FATAL message=simulated fatal: --simulate-fatal` — `final_host_cli_simulate_fatal*.txt` |
| original-vs-port scoring | original exe disasm vs af2 scoring code | gate must match | original requires player `[+0x120]==0`; af2 hardcodes 0 -> **mismatch confirmed** (see 5.1) — `final_overkill_exe_audit_af2.json` |

### 4. P95-05 row — ELF / entry / scoring evidence audit

Row text: "Final ELF/entry/scoring evidence audit. Verify p92 final ELF d6942f9a, p91 wiring
6d4211a, p86 scoring 3249452b in final gate evidence; negative controls; compare original
logic." Machine-readable audit: `p95_05_evidence_audit.json`.

1. **p92 ELF `d6942f9a` is NOT final and NOT canonical.** `reports/tasks/p92.md:10-11` reports
   `drunken_goddess.elf` 7,950,664 B sha256 `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
   on `agent-48/p92` (evidence commit `078516f5`, code `aa3d7fbe`). That branch/commit is NOT
   an ancestor of `af2ddd78`, `origin/agent-2/p95`, or `5ad3c14a`. The canonical final artifact
   is PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,784,952,320 B sha256
   `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, embedding ELF
   **`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`** (8,561,560 B, clean
   git-archive rebuild of source `5ad3c14af19980e608cbaf7f840f82773c52d967`, eboot `38ff5b9e...`
   6,904,240 B). `reports/tasks/p93.md:31-35` explicitly lists `d6942f9a` among **"Rejected
   ELFs never uploaded"** (host shader path lineage); `reports/evidence/p93/agent27/closure_ledger_a44_c1d9a22a.json`
   pins `elf_sha256 = a1b86d9f...`, `source_commit = 5ad3c14a...`; `p93` final delivery sha256
   `c1d9a22a...`. Also `reports/evidence/p92/SHA256SUMS.txt` is self-inconsistent against the
   committed p92 files: 5 entries match, 2 mismatch (`drunken_goddess.readelf-header.txt`,
   `shader-manifest.json`), 14 binary/log entries not committed. The p92 committed static
   audits read 10/10 source, 5/5 state, 7/7 ELF, 22/22 verify, 19/19 p91 verify (pass) but they
   are claims on the rejected p92 build, not the final ELF. Known canonical limitation
   (documented by p93/p95): `a1b86d9f` was built with `DG_VIDEO_ENABLE_OPENH264=OFF` (null
   decode hook, PS4 movie playback not functional).
2. **p91 wiring `6d4211a` IS in the final tree and p95 head**, and is exercised: ctest suites
   #188/#189/#190 pass on af2; `src/ps4_app/ps4_entry.cpp` references `RuntimeEngine` (6),
   `RuntimeFlowState` (3), `attachTelemetry` (2), `finishStateTelemetry` (1), `D04RenderSink`
   (7); CLI parsing delegated to `dg::core::parse_cli` at `ps4_entry.cpp:310`; host binary
   behavioral checks pass (`--console-commands-check`, `--simulate-fatal`). Committed
   `p91_verify.json` 19/19 is static-only (tool not vendored on af2).
3. **p86 scoring `3249452b` IS in the final tree and p95 head** and the scoring surface is green
   against the original exe (p07 476/476 vectors, par03 171/171 + 216/216, session 69/69,
   IsFamOverkill exe audit 8/8) — **but** the original's player-busted `+0x120` gate is not
   implemented in af2 (5.1), so "scoring verified" must not be read as closing that mismatch.
4. **p95 committed final gate bundle is stale/dirty and is NOT a verdict on p95 head `a520f1f1`
   or on af2ddd78:**

| file (`analysis/release_gate/...`) | generated_utc | tree / state | committed status |
| --- | --- | --- | --- |
| `final_verdict.json` | 2026-12-30T15:41:38Z | `df88f5dd` (`agent-2/p85`) | BLOCKED, exit 2, 15 blockers (p85 report only, never regenerated) |
| `final/components.json` | 2027-01-01T01:17:33Z | `4bf6eace` | 13 components: 5 BLOCKED, 4 FAIL, 4 PASS |
| `final/truth_gate.json` | 2027-01-01T01:40:52Z | `4bf6eace`, **`dirty: true`** | — |
| `final/p28_runtime_audit.json` | 2027-01-01T01:48:26Z | (no tree) | BLOCKED; 6 checks, 5 ok, 1 blocker (false negative, 4.5); `entry_audit_agent16: null` |
| `final/p29_verify.json` | 2027-01-01T01:42:59Z | (no tree) | **FAIL** (5 PASS, 1 FAIL `docs_stale_contract`: STALE-10/11 `release_signoff.md`, STALE-13 `runtime_constraints.md`, STALE-16 pending) |

   Provenance: `2c594d42` (01:51:16Z) refreshed the bundle from candidate `4bf6eace`; p95 head
   `a520f1f1` (02:09:36Z) then fixed `docs/ps4/release_signoff.md` and
   `docs/ps4/runtime_constraints.md` WITHOUT regenerating the gate evidence. My fresh
   `verify_p29.py` run on af2 gives **PASS_WITH_PENDING** (0 FAIL), proving the committed p29
   FAIL is stale. The bundle must be regenerated on the actual final tree before release
   signoff, or explicitly labelled a `4bf6eace` snapshot.
5. **p28 runtime audit blocker `entry_has_console_command_support` is a tool false negative.**
   `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py:789-795` checks literal tokens
   `console-commands-check` / `simulate-fatal` in `src/ps4_app/ps4_entry.cpp`; the entry
   delegates to `dg::core::parse_cli` (`src/ps4_app/ps4_entry.cpp:310`) where the flags are
   parsed (`src/core/cli.cpp:136` `--simulate-fatal`, `:140` `--console-commands-check`) and
   consumes `options.console_commands_check` (`ps4_entry.cpp:331-335` ->
   `run_console_commands_check_cli`) and `options.simulate_fatal` (`:378`). Behavioral proof on
   af2's host binary is in section 3. Also `tools/ps4/p28/` is entirely absent from af2ddd78
   and `origin/agent-2/p95` (only `origin/agent-48/p92` carries
   `tools/ps4/p28/agent16/entry_audit.py`), hence `entry_audit_agent16: null` in the committed
   audit.

### 5. Open issues / residual blockers found in af2ddd78 (must be fixed before release sign-off)

1. **OPEN original-vs-port scoring defect — `IsFamOverkill` player-busted gate.** Original
   `IsFamOverkill 0x144df26b0` returns false when player status byte `[+0x120] != 0`
   (`final_overkill_exe_audit_af2.json` 8/8 PASS, check
   `is_fam_overkill_player_status_byte_0x120_must_be_zero`); `CalcVictoryCoinReward 0x144ded2b0`
   gates the `+OverkillCoinPerAlcohol*excess` bonus on it. Port in af2:
   `src/gameplay/scoring.cpp:2135-2165` `evaluate_overkill(int intoxication, int alcohol_max, hooks)`
   has no `player_busted` input and hardcodes `status_obj["byte_0x120"]=0` (`:2151-2154`);
   `evaluate_victory_coin_reward` hardcodes the same at `:1886-1888`;
   `src/gameplay/main_game_session.cpp:2203` (CheerState) calls `evaluate_overkill` BEFORE
   `player_busted` is computed at `:2242-2245`, sets `ctx.overkill_excess` at `:2205`, which
   feeds `evaluate_session_victory_coin` (`:2528`) and the ShowOverkillBonus/AddCoin gate
   (`:2593-2599`). On BustBoth (T22/T27 both-bust) with fam excess >= margin the port would
   award `+5*excess` overkill bonus the original excludes. Fix branches exist but are NOT in
   af2: `1a51af47` (`agent-16/help-fix12a`, 11:23:37Z) and `e00655ac` (`agent-47/help-fix12a`,
   11:28:01Z, includes BustBoth/event-runtime propagation, tests, disasm tool). af2 was pushed
   11:18:05Z, before both. One cross-reviewed fix + regression test must be merged into the
   final tree (and pins refreshed if traces change).
2. **Stale p95 gate bundle** (4.4) and **p28 false negative / p28 audit tool absent** (4.5).
3. **fix12b latest head not merged:** af2 has `40c8da8b`; `origin/agent-13/fix12b` `2d999c83`
   additionally has `1ea063f7` (remove duplicate F5 test — af2 deduped independently at
   `8f8587f4`/`48ed3305`), `e3bfee98` (refresh stale `docs/parity_playthrough.md` bar_round row)
   and `2d999c83` (`tools/gameplay/check_duplicate_dg_tests.py`, report corrections).
   `git cat-file -e af2ddd78:tools/gameplay/check_duplicate_dg_tests.py` is missing; docs file
   differs by 94 lines. Low impact, but the duplicate-test guard tool is not on the final tree.
4. **Pin-audit registry gap:** `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`
   contains 7 literal `84d8b725fc947348` copies and is not in the tool's `PINS` registry, so
   tampering all 7 still yields verdict PASS (section 3). Registered 40-pin surface and the 3
   artifacts are tamper-evident.
5. **Console/hardware evidence PENDING:** 0/12 physical PS4 gates, no PS4 boot of canonical
   package; OpenH264 OFF in canonical ELF `a1b86d9f`; not claimed PASS here.

### 6. Evidence files added in this round (`reports/evidence/fix12/agent-10/`)

- `final_head_af2_audit.json` — consolidated machine-readable record of all checks above.
- `p95_05_evidence_audit.json` — P95-05 row verdicts, p92/p93 ELF provenance, gate staleness,
  p28 false negative, recommendations.
- `final_ctest_205.txt`, `final_session_tests_69.txt`, `final_pin_audit_af2.json/.txt`,
  `final_pin_negative_controls.json` (+ three `final_pin_neg_*_tamper.json`),
  `final_p20_independent_runs.json`, `final_p20_golden_check.txt`,
  `final_p29_verify_af2_summary.json`, `final_overkill_exe_audit_af2.json/.txt`,
  `final_par03_boundary.txt`, `final_p07_validate_af2.txt`, `final_par03_exe_audit_af2.txt`,
  `final_p07_negative_control.txt`, `final_par03_negative_control.txt`,
  `final_host_cli_console_commands.txt`, `final_host_cli_simulate_fatal.txt`,
  `final_host_cli_simulate_fatal_telemetry.txt`.
- This helper round changed **no** source/tests/tools of the candidate tree; only report and
  evidence files on `agent-10/help-fix12`. No original binaries/media committed.

## Findings

### 1. Round-1 F2 defect (MarkFamWon polarity) — fixed

- Original exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  `MarkFamWon` name `0x1478e2c00` -> thunk `0x144d248f0` -> `0x144e0d530`; loads
  `BCS_SaveGame* [rcx+0x3d8]`, `cmp byte ptr [rbx+0x1b8],0`; nonzero -> `xor al,al; ret`
  (FALSE), zero -> set `[rbx+0x1b8]=1` + first-win delegate + `mov al,1; ret` (TRUE).
- Original Kismet `GA_MainGameState_BustBartender`: `@4349 MarkFamWon` ->
  `@4391 Temp_bool_Variable` -> `@4546 RunScriptAsync(SwitchValue: true -> CS_EVENT_010_00
  @4410, false -> CS_Battle_Win @4429))` — exactly one script.
- Fix: `const bool mark_fam_won_result = ctx.progress->mark_fam_won();` then
  `script_id = mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"` with the trace
  line `MarkFamWon=<result> -> <script> (SwitchValue @4546)`. `tests/gameplay/test_main_game_session_results.cpp`
  covers both fresh-save (true -> `CS_EVENT_010_00`) and repeat-win (false -> `CS_Battle_Win`)
  paths. Round-1 artifacts are preserved at commit `6b2d48c2` under
  `reports/evidence/fix12/agent10/` (exe disasm, Kismet dump, trace diff, ctest tail).

### 2. Superset merge resolutions (a48, a15) — manual, verified by build/tests

- Merge of `agent-48/help-fix12` (`8a8b0344`): unioned
  `RuntimePresentationState` fields in `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`
  (a57 overkill/level_up/select_glass_guide + a55/a48 victory_coin_* and
  `widget_actions_skipped`); unified `src/event_runtime/src/event_router.cpp` presentation
  handlers (kept `show_overkill_bonus`/`hide_overkill_bonus`/`show_level_up` and a5
  `coin_ui_pops`/`coin_ui_outs` + a48/a55 `coin_ui_hides`); took `src/ps4_app/runtime_engine.h`
  with both a57 `gameplay_script_show_overkill_bonus_commands` and a55/a48 fields; rebuilt
  `tests/gameplay/test_story_event_bridge.cpp` with both branches' tests.
- Merge of `agent-15/help-fix12` (`82528d87`): conflicts were pins/docs/tests/tools only,
  resolved `--ours` (a57+a20 tree already had the newer superset pins); a15's functional
  content (fix03 scoring model 476 vectors, par03 boundary/independent audit tools + vectors,
  p07 tooling, `reports/tasks/par03.md`) merged via auto-merge / already-present main ancestry
  (`f8a5d236`); `src/gameplay/scoring_recovered.*` and `scoring_vector_runner.*` match main.
- `agent-48`/`agent-55` decoded result-UI and LP-residual changes are in the tree: `lp=0`
  after `reset_progress_for_new_game` (not lp=3), result rows `wb_gameover_create`,
  `skip_button`, `gauge_init`, `status_up_item`, `xp`, `gauge_update`, `finish_update`,
  `choice_ui` appear in the fresh trace.

### 3. Actual fresh pins on this tree

- `dg_gameplay_session_trace full_round`: **597 entries / 153 ticks / hash
  `a6ce4727d645f155`**, 37,533 B LF, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`; last line
  `597|153|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`.
  Seed 12345: 597 entries / 153 ticks / hash `581e1b878bc2cfbb`, CLI sha256
  `befad2421247dd0b355a3fcfed26dca86a03928780b3efcf2cf937c2e21bc9d2`.
- `dg_playthrough` (two byte-identical fresh runs): **769 records / 767 body /
  final_tick 2795 / final_screen load / sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`**
  (106,311 B); counters: `session_entries 597`, `session_ticks 153`,
  `session_trace_hash a6ce4727d645f155`, `script_dispatches 56`, `script_executions 56`,
  `script_commands_executed 974`, `script_faults 0`, `script_events_routed 333`,
  `script_events_unrouted 0`, `audio_cue_records 13` (bgm 4 / one-shot 9),
  `audio_cue_scripts 4`, `result_bound 37`, `result_status_rows 4`. 16 distinct EventScripts
  dispatched (56 `script`/`script_completed` pairs).
- p20 golden `analysis/parity/p20_trace_golden.json` sha256
  `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437` (2,624 B).
- Updated C++ pins: `tests/gameplay/test_main_game_session_scenario.cpp` (597/153/a6ce...,
  last line, lp=0, seed12345 581e...), `test_story_script_runner.cpp`, `test_story_event_bridge.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`, `test_runtime_engine.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`, `tests/playthrough/CMakeLists.txt` regex
  (`ok=1 records=769 body_records=767 .* final_screen=load`), `tests/playthrough/test_playthrough.cpp`
  (`session_entries 597`). Python pins updated in `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`, and
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` / `test_p20_agent21_reference_flow.py`
  (reference-flow driver advances one output tick per session row, so save/load tick offset
  shifts +8: 618/620 -> 626/628).

### 4. F1-F8 and P03-C status on the superset (full detail in `reports/tasks/par03.md` addendum)

- F1 BustBoth/T27 `CS_Battle_Draw` coin flow: FIXED (`BustBothState` runs decoded
  `plan_battle_coin_flow` + `apply_battle_result_script_commands` before `RestartMainGame` ->
  `Start`; tests at `test_main_game_session_results.cpp:482,2086-2122`).
- F2 BustBartender/T26 order + polarity + `HideCoinUI` (`WB_MainGame.OutCoinUI`): FIXED
  host/static; agent-17 probe `single_award=CONFIRMED_STATIC polarity=CONFIRMED`; original
  runtime double-award multiplicity remains BLOCKED.
- F3 BustPlayer/T23 async gating: FIXED (a13 r2; `CS_EVENT_020_00` completion awaited before
  GameOver; async rows/tick growth in trace).
- F4 BustPlayer T24/T25 args + async coin flip: FIXED (`WaitDelay(2.0)` = 120 ticks, tick
  26 -> 147; `CS_Battle_Lose` `RemainLife=GetLP()` through decoded args bridge;
  `restart_glass`/`K2_EndAbility` rows).
- F5 GameOver lifecycle: FIXED (a18; gated on `RunScriptAsync(CS_Battle_GameOver)` completion;
  13 lifecycle rows including WB_GameOver create/skip/gauge/status/xp/choice).
- F6 retry-options: FIXED for traced/default path (a22 policy returns `From=NewGame?`, final
  trace line shows options `From=NewGame?`); untraced extra branch bytes remain PARTIAL /
  BLOCKED (`B_RETRY_OPTION_BYTES`).
- F7 endings/T29/legacy hooks: FIXED (a60 F7 `Ending_01` + legacy hook de-dup; parity
  harness rows and session tests pass).
- F8 `MemoryScriptRunner` decoded commands/args: FIXED (a49 R2-3 bridge + a20 review;
  `script_commands_executed=974`, `script_executions=56`, `script_faults=0`,
  `script_events_routed=333`, `unrouted=0`).
- P03-C: overkill bridge wired (6 `overkill` rows, `victory_coin` base=800 coins=1600
  resolved=true), LP residual reset `lp=0`, result UI rows, refreshed p20 trace/golden/audits.

### 5. `be83b8a3` (`MemoryProgressService::add_battle_xp`) — documented, no cherry-pick needed

Commit `be83b8a3b18e98bee1709951229f46a75081a735` (agent-22) is functionally equivalent to
what this tree already contains at `src/gameplay/main_game_session.cpp:403`:
`MemoryProgressService::add_battle_xp(int)` delegates to the recovered
`rec::add_battle_xp` semantics (comments cite recovered `0x144e05570`, H3 U03 vectors:
RunAlcoholConsumed read/zeroed first, amount < 0 clamps to 0, early-out <= 0, saturating
total_xp = min(INT_MAX, total+amount), effective XP with difficulty and 20-row level table,
no lower clamp). It is exercised by the 197-case exe differential (add_battle_xp 19/19 MATCH)
and `p07_validate --exe` (476/476 vectors); `a15` also merged the fix03 scoring model.
No separate cherry-pick was required. Residual LP default/current_game_level notes from
agent-22 remain documented by the owner report.

### 6. BLOCKED / honest limits

- PS4 console/PKG execution and a live-original runtime capture are unavailable on this
  host: runtime Blueprint/VM semantics, F2 double-award multiplicity and F6 untraced
  retry-option bytes remain **BLOCKED**, not PASS.
- Historical peer evidence/reports (`reports/evidence/fix12/agent*`, `reports/helpers/fix12-agent-*.md`,
  `reports/tasks/p86.md`) were intentionally not rewritten; only current pins/tests/tools/
  docs/analysis and my own report/evidence were refreshed.
- a13/a60/a18/a22/a51 F3/F4/F5/F6/F7/W1 fixes were delivered by their owners and merged here
  through `agent-57/help-fix12` R3; this helper verified them on the combined tree rather than
  re-authoring them.

## Changes

- **Round-1 commit `6b2d48c2`**: F2 polarity fix in `src/gameplay/main_game_session.cpp`,
  updated `tests/gameplay/test_main_game_session_results.cpp`,
  `test_main_game_session_scenario.cpp`, `test_story_script_runner.cpp`,
  `tests/ps4_app/test_runtime_*.cpp`, `tests/playthrough/*`, p20 tool/test pins, r15/p20
  trace/golden refresh, evidence under `reports/evidence/fix12/agent10/` (kept in history;
  superseded on the branch tip by the superset evidence).
- **Round-3 local merge commits**: `8b818980` (a57 R3), `07a24f6b` (a20), `92bea06f` (a36),
  `cb36a0a9` (a5), `f75d9e8f` (a49), `5530a79b` (a46), `ec9148c4` (a40), `3c57adc4` (a23),
  `b89b6e0e` (a17), `8a8b0344` (a48), `82528d87` (a15), `23e831c5` (keep both test helpers),
  `9fd96ebd` (drop stale round-1 evidence), `25d5d218` (superset pin refresh + verification).
- **Pin refresh commit `25d5d218`**: 8 test files updated (see Findings 3);
  `analysis/gameplay/r15_full_round_trace.txt`, `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`, `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent35_verification.json`, `p20_agent9_host_integration.json`,
  `p20_agent47_p86_scoring_flow_evidence.json`; p20 tools/tests pins; evidence under
  `reports/evidence/fix12/agent-10/`.
- **Follow-up docs/evidence commit**: `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md` refreshed to the 597/153/a6ce... and 769/f1d10cba... pins;
  `reports/tasks/par03.md` superset addendum; `reports/helpers/fix12-agent-10.md`;
  `reports/evidence/fix12/agent-10/` adds `ctest_final_201.txt`, `fix12_condition_default_probe.json`,
  `fix12_script_command_spec.json`, `fix12_agent17_f2_award_reach.json`,
  `fix12_agent36_p16_corpus_anchors.json`, `fix12_agent57_event_id_audit.json`,
  `fix12_python_tests.txt`, refreshed `p20_agent47_scoring_flow_audit.json`.
- No original game binaries/media committed; no changes to `main`, `bin/**`, `.agent/**`,
  board files, or other agents' reports.
- **Round 4/5 (this delivery):** no changes to the candidate tree; added final-head evidence
  under `reports/evidence/fix12/agent-10/` (`final_*`, `p95_05_evidence_audit.json`) and this
  report's Summary/Round 4-5/Changes/Handoff updates.

## Verification

All commands run on this RDP (`C:\dgps4-a10`) on 2027-01-01, original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b78...`, 151,393,064 B), build tree `C:\dgps4-a10\work\build_repo`:

- `cmake --build work\build_repo -j 4` -> rc=0 after every merge and pin edit.
- `ctest --test-dir work\build_repo --output-on-failure -j 4` ->
  **100% tests passed, 0 tests failed out of 201** (21.97 s;
  `reports/evidence/fix12/agent-10/ctest_final_201.txt`).
- `work\build_repo\bin\dg_gameplay_session_trace.exe full_round` ->
  597 entries / 153 ticks / hash `a6ce4727d645f155`, 37,533 B, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`, byte-identical to
  committed `analysis/gameplay/r15_full_round_trace.txt` (LF); `--seed 12345` -> 597 / 153 /
  `581e1b878bc2cfbb` sha256 `befad2421247dd0b355a3fcfed26dca86a03928780b3efcf2cf937c2e21bc9d2`.
- `dg_playthrough` -> `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
  sha256=f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12` (two fresh runs
  byte-identical).
- `python tools\gameplay\p07_validate.py --exe` -> data hashes 5/5, vectors 476/476
  (units=30), dossier 30/30 (resolved=18 partial=12 blocked=0), constants 111/111, exe
  fingerprints 88/88 + data_checks 14/14, **OVERALL PASS**
  (`reports/evidence/fix12/agent-10/p07_validate_exe.txt`).
- `python tools\parity\par03_boundary_audit.py --harness work\build_repo\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json --out ...`
  -> `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0
  verdict=BOUNDARY_PASS` rc=0 (`par03_boundary_audit.{json,txt}`).
- `python tools\parity\par03_independent_exe_audit.py --exe <original> --candidate-root repo --data-dir analysis\gameplay\extracted\data --out ...`
  -> `checks=216 passed=216 failed=0 verdict=PASS` rc=0
  (`par03_independent_exe_audit.{json,txt}`; required `capstone`/`pefile`/`unicorn` pip
  packages installed on this fresh RDP).
- `python -X utf8 reports\evidence\fix03\par03_probe43_fix03b.py` (Unicorn, original exe vs
  `tools/gameplay/p07_scoring_model.py`) -> `MATCH 197 / MISMATCH 0` rc=0
  (`adapted_probe_results_197.json`, `agent43_adapted_probe_stdout.txt`; 5 informational
  void-return RAX notes unchanged from fix03 baseline).
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out ...`
  -> `checks passed: 79/79 RESULT: PASS` (`p20_agent47_scoring_flow_audit.json`).
- `python tools\parity\fix12_condition_default_probe.py --exe <original>` -> 11/11 offline,
  7/7 exe checks PASS, constructors 6/6, exe sha match (`fix12_condition_default_probe.json`).
- `python tools\parity\fix12_script_command_spec.py --exe <original>` -> 81/81 script
  checks, 7/7 exe checks, anchors 23/23, classes 57/57 (`fix12_script_command_spec.json`).
- `python tools\parity\fix12_agent57_event_id_audit.py --json --out ...` -> 7/7 checks PASS
  (`fix12_agent57_event_id_audit.json`); `fix12_agent36_p16_corpus_anchors.py --exe <original>`
  -> status pass (`fix12_agent36_p16_corpus_anchors.json`); `fix12_agent17_f2_award_reach.py`
  -> `single_award=CONFIRMED_STATIC polarity=CONFIRMED` (`fix12_agent17_f2_award_reach.json`).
- `python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"` -> 78 tests OK
  (`fix12_python_tests.txt`); `test_p20*.py` (with `DG_P20_21_BUILD_DIR=work\build_repo`) ->
  150 tests OK (1 skipped).
- p20 refresh: `p20_agent47_p86_scoring_flow_evidence.json` regenerated; `p20_agent31_acceptance.py check`
  pass (all checks ok); `p20_agent35_acceptance_audit.py --work-dir work\p20_agent35_work` ->
  verdict PASS (8 low/medium informational gaps), 769 records sha `f1d10cba...`;
  `p20_agent9_host_integration_check.py` -> PASS checks=10 failed=[] gaps=[],
  records=769, trace_sha256 `f1d10cba...`; `p20_agent35_verify.py` (dg_runtime host trace)
  wrote verification JSON; `p20_trace_tool.py golden/check-golden` PASS (`734a32b1...`);
  agent-21 `run_reference_flow.py` -> `records=817 deterministic=true checks=63 passed`,
  sha256 `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`.

## Handoff / Next steps

1. **Owner a20 / integrator:** `agent-10/help-fix12` tip is a verified merged superset of
   a57 R3 + a20 R2 + a36/a5/a49/a46/a40/a23/a17/a48/a15 help branches (fast-forward over the
   already-pushed round-1 `6b2d48c2`; no force-push). Integrate or cherry-pick the pin-refresh
   and merge-resolution commits into the final fix12 integration tree; avoid building a
   competing duplicate final tree.
2. **Console verification (still BLOCKED):** PS4 hardware/PKG execution and live-original
   runtime capture are required to close runtime Blueprint/VM semantics, F2 double-award
   multiplicity (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`) and F6 untraced
   retry-option bytes (`B_RETRY_OPTION_BYTES`). Do not mark these PASS without console evidence.
3. **Re-run recipe for reviewers:**
   `cmake --build work\build_repo -j 4`; `ctest --test-dir work\build_repo --output-on-failure -j 4`;
   `python tools\parity\par03_boundary_audit.py --harness work\build_repo\bin\dg_p16_agent5_scoring_conformance.exe --out ...`;
   `python tools\parity\par03_independent_exe_audit.py --exe <original> --candidate-root . --out ...`;
   `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`;
   `python tools\gameplay\p07_validate.py --exe`.
4. **Evidence locations:** `reports/evidence/fix12/agent-10/` (this delivery),
   `reports/tasks/par03.md` (superset addendum), `reports/evidence/fix12/agent15/` (a15
   verification), `reports/helpers/fix12-agent-57.md` and `fix12-agent-20.md` (merged slices).

### Round 4/5 final handoff (af2ddd78, 2027-01-01)

1. **Owner a20 / a25 — do not release af2ddd78 as final as-is:** host verification is green
   (205/205, session 69/69, pins PASS, par03/p07/p20 green) but the original-vs-port
   IsFamOverkill player-busted gate (`+0x120`) is still OPEN. Merge ONE cross-reviewed fix
   (`agent-16/help-fix12a` `1a51af47` or `agent-47/help-fix12a` `e00655ac`, the latter also
   propagates BustBoth/event-runtime + tests) plus a BustBoth both-bust regression test
   (`ctx.overkill_excess == 0`, no `+5*excess`), rebuild, rerun pin audit/ctest (traces may
   shift -> `--refresh` once on the new final tree), then push final report.
2. **a20 (optional):** fast-forward fix12b tail `1ea063f7`/`e3bfee98`/`2d999c83` (or at least
   cherry-pick `tools/gameplay/check_duplicate_dg_tests.py` + bar_round doc row); extend
   `fix12_pin_consistency_audit.py` PINS registry to
   `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` (7 literals currently
   tamper-invisible).
3. **p95 owner a2 / p93 owner a51:** regenerate the release-gate bundle on the actual final
   tree (`final_verdict.json` is still the p85 `df88f5dd` report; components/truth_gate/p28/p29
   are from `4bf6eace` with `dirty:true`; committed p29 FAIL is stale — fresh run on af2 is
   PASS_WITH_PENDING with only STALE-16 shared pending). Fix
   `p95_refresh_final_evidence_agent4.py:791` console token scan (follow `parse_cli`/options)
   and vendor/step `tools/ps4/p28` or mark the p28 check unavailable. Keep citing canonical
   artifact PKG `c1d9a22a` / ELF `a1b86d9f` (source `5ad3c14a`, OpenH264 OFF); never cite p92
   `d6942f9a` as the final ELF (it is in p93's rejected-ELF list).
4. **Still console-PENDING:** physical PS4 boot of the canonical package and live-original
   runtime capture are required before any release-ready claim; 0/12 hardware gates PASS.
