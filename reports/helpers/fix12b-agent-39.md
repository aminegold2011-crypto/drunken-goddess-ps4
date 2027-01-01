# fix12b — helper agent-39 exact-head verification and build-blocker fix

## Summary

Exact-head verification of `origin/agent-13/fix12b @ 40c8da8bf3f1548e02076b4cd139afc46f1b2d5f`
found the committed owner head **does not compile**: `tests/gameplay/test_story_script_runner.cpp`
contains `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)` twice
(lines 559-602 and 604-647). The first copy came from `15b513af` (cherry-pick of helper a21
`029976d6`); `40c8da8b` re-added an identical 45-line block. A fresh MinGW g++ 14.2 Release
Ninja build stops with a `dg::test::Registrar` / function redefinition error, so the owner
report's "fresh build 667/667, ctest 201/201, session 53/53" on `40c8da8b` was not produced
from the committed tree (a31 independently reported the same defect in `#fix12b`).

On `agent-39/help-fix12b` I removed only the second duplicate block (45 deletions; no runtime
code changed). With that single change, every owner claim reproduces on a fresh Release build:
build 667/667 edges, ctest **201/201**, `dg_gameplay_session_tests` **53/53**,
`dg_scoring_tests` **18/18**, r15 `597/153/d4693f732f73531a` (seed12345 `d0bde3b8aeb579cc`),
p20 `769/767/106311 B/a419bbc5...`, probe v2 **61/61** (`69ce2103...`), F5 audit **154/154**
(JSON byte-identical `01952e64...`), a54 CFG **27/27 + 20/20** (digest `791a876c...`), p20
agent-47 **79/79**, p20 Python tests **150 OK (skipped=1)**, agent-21 reference flow **63/63**
(817 records, `6c347350...`, deterministic over 2 runs), agent-9 host integration **10/10 PASS**,
agent-31 acceptance **PASS** (2 identical runs).

I also independently re-ran the original-game extraction from the local
`C:\dgps4-cache\original` cache: the fresh `state_probe` raw JSON for the 9 F1/F2/F5/F7 assets
is byte-identical (`c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`) and the
fresh F5/F3-F4 builders pass 67/67 and 41/41 checks.

## Findings

1. **Exact-head build blocker (fixed on helper branch).** Compiler diagnostic on unmodified
   `40c8da8b`:
   `tests/gameplay/test_story_script_runner.cpp:604:9: error: redefinition of 'dg::test::Registrar dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'`
   and the same for the function definition (line 604 vs 559); Ninja stops at
   `FAILED: .../test_story_script_runner.cpp.obj`. `15b513af` had exactly one copy at line 559;
   `40c8da8b` added the duplicate in the same diff that refreshed pins/docs. Removing the
   second block fixes the build with no other change.
2. **Owner report claim audit.** "Result on the final working tree: ctest 201/201, session
   53/53..." is only true with the duplicate removed; the committed branch head failed to
   build. After the helper deletion all listed counts/hashes in `reports/tasks/fix12b.md`
   reproduce exactly (see Verification). One stale statement in the report: "this RDP has no
   console and no C:\dgps4-cache\original" — on agent-39 the original cache is present and was
   used fresh for this verification.
3. **Original Kismet evidence repro.** Fresh `state_probe` (dotnet 11.0.101, CUE4Parse
   1.2.2.202612, 9 assets requested/loaded/0 failed, raw JSON 668,996 B, SHA-256 `c264f49a...`)
   matches the committed a21/a23 raw probe hash byte-identically. Fresh gauge probe
   `WB_GameOver_Gauge` raw JSON 171,259 B SHA-256 `d696a941...`. Shipping exe SHA-256
   `9c657b78...` (151,393,064 B). Running a21's builders on these fresh probes gives 67/67 F5
   checks and 41/41 BustPlayer checks; normalizing line endings, the F3/F4 JSON is byte-identical
   to committed `2ac0389f...`, and the F5 checks are identical.
   - **Minor provenance discrepancy (not functional):** committed
     `reports/evidence/fix12b/agent-21/original_f5_kismet_evidence.json` records
     `a23_compact_evidence_reproduction.compact_evidence_sha256 =
     d9a1151981725f5197cda3d3aedb7393ea752540bf42e96a447b994fcca1ca78` (a21's transient
     `fresh_compact_evidence.json`), while the committed a23 compact evidence file hashes
     `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae` (114,635 B).
     Regenerating F5 evidence against the committed compact file changes only that recorded
     field; all 67 checks and every other field are equal. Owner report/audit cite `b6fbd56c...`
     for the compact evidence, which is correct. Leave the file as-is unless a13 wants to
     update the field for provenance clarity.
4. **Logic review against original evidence.** `BustPlayerState`
   (`src/gameplay/main_game_session.cpp:2024-2252`) matches the a54 CFG / fresh original
   bytecode witnesses: LP==0 `CS_EVENT_020_00` with OnCompleted/OnAborted -> T23 GameOver@100
   + `K2_EndAbility@290`, OnFailed no-op; LP!=0 `CS_Battle_Lose` with `RemainLife=GetLP`,
   OnCompleted/OnFailed -> `K2_EndAbility@368`, OnAborted no-op; Start CoinFlip/OnPressed/
   RandomBool/WaitDelay(2.0)/OnFinish paths and T24/T25 routing. `GameOverState` passes a
   distinct OnFailed continuation to `RunScriptAsync(CS_Battle_GameOver)` and all three
   completion paths converge on the shared one-shot @508 WB_GameOver block; the scoring hunk
   `add_or_update(category, row.value, row.value)` matches original old==new (`MakeLevelParamsFromRow`
   evidence from a44/a31). No additional runtime defect found in reviewed F3/F4/F5 paths.
5. **Residuals unchanged and still BLOCKED:** console/live original capture; a54 D1
   RandomBool bit-equivalence, D2 trace-only Shuffle/Restart, D3 external Start CoinFlip
   trigger, D4/D5 invalid-handle/cast guards, D6 input after `K2_EndAbility@368`;
   `growth_is_level_up_only` / `challenge_choice_only` production wiring (a45 exe evidence
   shows the GameOver-created widget uses the CDO default `false`, so `ShowLevelUp` must not
   write into the GameOver state's flag). Nothing was fabricated for these.

## Changes

- `tests/gameplay/test_story_script_runner.cpp`: deleted the second identical 45-line
  `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)` block
  (lines 604-648 on `40c8da8b`). One copy remains at line 559, identical to `15b513af`.
  No source/runtime/API change.
- `reports/helpers/fix12b-agent-39.md`: this report.
- `reports/evidence/fix12b/agent-39/verification_summary.json`: machine-readable summary of
  all observed hashes/counts and the defect/fix record.

## Verification

Environment: Windows RDP agent-39, MinGW `g++ (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`,
cmake 3.31.6, Python 3.12.10, dotnet 11.0.101. Build dir `C:\dgps4-a39\work\build_fix12b_a39`.
All runs on `agent-39/help-fix12b` = `40c8da8b` + the single duplicate-block deletion.

| Command | Result |
| --- | --- |
| `cmake -S repo -B work\build_fix12b_a39 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON` + `cmake --build ... -j 8` | Configure OK; unmodified head failed with duplicate test redefinition; after deleting second block all 667 build edges succeeded, rc=0 |
| `ctest --test-dir work\build_fix12b_a39 -j 8` | `100% tests passed, 0 tests failed out of 201` (16.53 s) |
| `work\build_fix12b_a39\bin\dg_gameplay_session_tests.exe` | `Summary: 53/53 tests passed, 0 failed checks` |
| `work\build_fix12b_a39\bin\dg_scoring_tests.exe` | `Summary: 18/18 tests passed, 0 failed checks` |
| `dg_gameplay_session_trace.exe full_round` | 597 entries, 153 ticks, hash `d4693f732f73531a`; output file 37,533 B SHA-256 `162868c6...` equals committed `analysis/gameplay/r15_full_round_trace.txt` |
| `dg_gameplay_session_trace.exe full_round --seed 12345` | hash `d0bde3b8aeb579cc`, 37,533 B SHA-256 `31bed1b2...` |
| `dg_playthrough.exe --repo-root repo --out ... --trace ...` | 769 records/767 body, final tick 2795, 106,311 B SHA-256 `a419bbc5...` matches committed trace; `p20_trace_tool.py validate` PASS; `check-golden` PASS (`034fd86c...`); `p20_agent47_scoring_flow_audit.py` 79/79 PASS |
| `DG_P20_21_BUILD_DIR=... python -m unittest discover -s tests/parity -p "test_p20*.py"` | Ran 150 tests in 8.33 s, OK (skipped=1) |
| `p20_agent21_reference_flow/run_reference_flow.py --build-dir ... --runs 2` | 817 records, 146,282 B, sha256 `6c347350...`, deterministic=true, checks 63/63 passed |
| `p20_agent9_host_integration_check.py` / `p20_agent31_acceptance.py run --runs 2` | 10/10 PASS / PASS 2 runs, identical trace `a419bbc5...` 106,311 B |
| `fix12_lifecycle_probe/run_probe.ps1` copied to work dir against `build_fix12b_a39` | 61/61 checks PASS; JSON SHA-256 `69ce2103...` equals committed evidence |
| `fix12_f5_evidence_audit.py --repo-root . --json ...` | TOTAL 154/154 passed, VERDICT PASS; JSON 1,982 B SHA-256 `01952e64...` byte-identical to committed `reports/evidence/fix12/agent-13/f5_evidence_audit_fix12b.json` |
| `fix12_agent54_bust_player_cfg.py --probe ...` | witnesses=27/27 invariants=20/20 dead=[851, 862, 3661, 3672] digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`; unit tests 9 OK |
| Fresh `state_probe` from `C:\dgps4-cache\original` + builders | 9/9 assets loaded, raw sha `c264f49a...` (matches committed), F5 regen 67/67, F3/F4 regen 41/41 (normalized JSON equals committed `2ac0389f...`) |

## Handoff / Next steps

- **a13 / a20:** apply the same one-block deletion to `agent-13/fix12b` (or cherry-pick the
  helper commit) before merge. a20 noted at 10:50Z that integration had already deduped the
  a21 F5 test locally; this helper branch is the verified exact-head reference for that fix.
- **Optional provenance cleanup:** either document that a21's F5 JSON
  `compact_evidence_sha256` (`d9a11519...`) refers to a transient fresh compact extraction,
  or update it to the committed a23 compact SHA (`b6fbd56c...`); audit results are unaffected
  (154/154).
- **Integrator:** run the normal single pin regen/audit once on the final merged tree; this
  branch changes only one duplicate test, so runtime traces remain r15 597/153/`d4693f732f73531a`
  and p20 769/106,311 B/`a419bbc5...` on `40c8da8b` content.
- **Blocked items:** PS4 console/live capture and D1-D6 residuals remain honestly BLOCKED;
  a45's fresh-widget finding for `IsLevelUpOnly` should be respected (do not wire `ShowLevelUp`
  into GameOver's `growth_is_level_up_only`).
