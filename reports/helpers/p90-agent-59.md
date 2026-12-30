# p90 - Independent verification of strict placeholder cleanup and p77 ratchet (agent-59 helper)

## Summary

Independent verification-only slice for p90 owner agent-12. No game, test, checker,
allowlist or baseline file was edited by this helper.

Verified target: `origin/agent-12/p90` @
`ca30da087e361b2885922a10c123b893b5d30627` (report-only commit on
`9837ec6aebc9847e5bef7eec8932bd9e929dd85a`, which contains the final code,
evidence and refreshed p77 baseline). All checks below ran in clean detached
worktrees (`verify-59-final` / `verify-59-pushed` / `verify-59-p85` /
`verify-59-p95`) and a fresh host build directory (`build-p90-59`).

Verdict (confirmed by commands in Verification):

- Strict wave-5 scan: **PASS, exit 0**, 0 blockers / 0 warnings / 0 findings,
  0/10 rules triggered, 273 files scanned.
- p77 ratchet gate: **PASS, exit 0**, baseline refreshed from 716 to 554 genuine
  findings; `--gate --strict-stale` reports new=0, stale=0, config matched,
  136 suppressed benign. Ratchet audit vs main baseline: **PASS**, delta -162,
  new=74 all classified (56 `same_path_rule_changed_line` + 18
  `rule_exists_other_path`), 0 unexplained new rules.
- Host build (CMake 3.31.6 / Ninja / MinGW g++ 14.2.0, Release, tests ON):
  **605/605 targets, exit 0**.
- Host CTest: **184/184 passed, 0 failed** (28.49 s), including `dg_ui_tests`
  #24, `dg_ui_title_golden_ppm_check` #27, `gameplay.scoring_ui` #137 and
  `dg_runtime_app_tests` #177.
- Gate Python suites: `test_wave5_no_placeholders.py` **10/10 OK**,
  `test_placeholder_scan.py` **35/35 OK**; `test_audit_repo.py` **18/19** with
  the single pre-existing `RepoIntegrationTests.test_cli_working_tree_clean`
  failure (73 pre-existing `audit_repo.py` violations, identical count on p95
  base `44401792`).
- p46 input dossier verifier: **1056 passed / 0 failed / 2 skipped, exit 0**.
- Owner task report `reports/tasks/p90.md` is present in `ca30da0` (276 lines,
  required sections, 0 unchecked boxes).

## Findings

### 1. Strict scan before/after (reproduced independently)

Committed evidence under `analysis/ps4/p90/` matches fresh scans:

| Tree | Commit | Blockers | Warnings | Findings | Rules | Files | Exit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| p85 release gate | `df88f5dd` | 44 | 41 | 85 | 10/10 | 213 | 1 |
| p95 candidate base | `44401792` | 45 | 36 | 81 | 10/10 | 273 | 1 |
| final tree | `ca30da0` (`9837ec6a` + report) | **0** | **0** | **0** | **0/10** | 273 | **0** |

Fresh scan of the final tree printed:

```text
Summary: status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=273 strict=True
RESULT: PASS (no wave-5 placeholder blockers)
```

The committed `strict_after.json` summary and the fresh scan summary are
identical; `strict_before_p85_df88f5dd.txt` and
`strict_before_p95_44401792.txt` counts were reproduced by scanning detached
worktrees at those exact commits. No strict rule or allowlist was weakened:
`git diff --stat 15c9459a 9837ec6 -- tools/ci/check_wave5_no_placeholders.py
tools/qa/placeholder_scan.py analysis/ps4/wave5_no_placeholder_baseline.json`
is empty (only `analysis/placeholder_scan.json` changed).

### 2. p77 ratchet gate and audit

Fresh command on the final tree:

```text
placeholder gate: PASS
  baseline: analysis\placeholder_scan.json (sha256 1be35d7ba1379aa2..., 554 findings)
  current:  554 findings across 627 files
  new:      0
  stale:    0
  config:   matched (baseline 117014065a6779ae..., current 117014065a6779ae...)
  suppressed benign: 136
```

- Main baseline: 716 findings, sha256
  `2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`.
- Final baseline: 554 findings, sha256
  `1be35d7ba1379aa25d3f0cfd584769543284e31a8fc970dffb338fb63ff8d12a`.
- `tools/qa/p90_ratchet_audit.py --before <main baseline> --after <scan>`
  returns `audit_ok=True`, `config_match=True`, `total_delta=-162`,
  `new_count=74`, `stale_count=236`, `unexplained_new_rules=0`; new entries are
  56 `same_path_rule_changed_line` + 18 `rule_exists_other_path`.
- Per-rule deltas: `PH-5X7-FALLBACK-GLYPH` 44->0, `PH-PLACEHOLDER-STATE`
  119->81, `STUB-RENDER-BACKEND` 39->14, `GAME-HYPOTHESIS` 102->82,
  `STUB-DECODE-HOOK` 15->1, `STUB-TODO-MARKER` 5->0,
  `STUB-VIDEO-FFMPEG-DEFAULT-OFF` 2->0, `GAME-CLEANROOM-MARKER` 25->23,
  `PH-GENERIC-PLACEHOLDER` 31->19, `PH-HASHED-BLOCK` 20->2,
  `STUB-BLACK-FRAME-SHELL` 3->1; unchanged `CLAIM-UNVERIFIED` 18 and
  `STUB-PS4-BUILD-GNM-OFF` 8; growth only `GAME-RULEHOOK` 245->264 (+19) and
  `GAME-DIAGNOSTIC-CONTINUE` 40->41 (+1) from merged p20/p16/p85 content, not
  new rules. Committed `analysis/ps4/p90/p77_ratchet_audit.json` and
  `p77_gate_after.json` agree with the fresh runs.

### 3. Owner PS4/main slice audit (no fake markers found)

- `src/main.cpp`: host `Run` action now calls the real
  `dg::app::run_runtime_session()` (localization, BootFlow, input, audio cues,
  renderer, deterministic trace) instead of the removed skeleton log;
  `src/CMakeLists.txt` links `dg_runtime_app`; `tests/verify_telemetry.cmake`
  expects the real session log line and passes. Direct run of
  `build-p90-59\bin\drunken_goddess.exe --telemetry-file <log>` from a temp cwd
  exited 0 and logged 6 lines including
  `app: runtime session ticks=120 final_state=boot_logo boot_title_reached=0 score=0 framebuffer_sha256=6eb8a5a28bfc265cae18371d38f0da40d99625dd6ed813846a555ab74aaa28ba`.
- `src/ps4_app/ps4_runtime_ports.{h,cpp}`: `prepareTitle()` rejects
  `Software`/`Null` preferences, fails explicitly when `DG_PS4_GNM` is not
  compiled in (no silent fallback), otherwise initializes
  `BackendKind::Ps4Gcm` and verifies `renderer.backendKind()`; frame
  presentation goes through the unified `Ps4VideoPresenter` /
  `Ps4VideoPresentation::tick` path with fatal-error propagation. Call
  signatures were cross-checked against `render/ps4/ps4_video_presenter.h`,
  `runtime/ps4_video_presentation.h`, `runtime/video_service.h` and
  `render/renderer.h`; `dg_ps4_app` links `dg_render` and
  `dg_video_runtime`, and `dg_render` exports `DG_PS4_GNM=1` as PUBLIC when
  `DG_RENDER_PS4_GNM=ON`.
- `src/runtime/app_scene.cpp`: loads explicit `--font FILE[#FACE]` specs or
  real host system sfnt faces (`discover_system_fonts()`), with no bitmap
  fallback and explicit failure when no face loads.
- `tests/scoring_ui/test_scoring_ui.cpp` (owner a12, `1c4aa91`): loads real
  system sfnt faces, removes cross-host absolute FNV pixel pins, asserts
  structural text/render stats, state separation and same-host determinism;
  `gameplay.scoring_ui` passes 11/11.
- `src/ui/tests/test_ui_extracted_screen.cpp` / CMake (a37 follow-up): r06
  WB_Title test loads a real host sfnt face and checks structural stats plus
  repeatability; the obsolete byte-exact `dg_ui_title_golden_match` compare
  against the old 5x7 PPM was retired (test count 185 -> 184), while
  `dg_ui_title_golden_ppm_check` still validates the generated frame.
- Host build does not compile the PS4-only translation unit
  (`#if DG_TARGET_PS4`), and no OpenOrbis/OpenGNM SDK is installed on this VM,
  so on-console GNM compile/run remains **console-PENDING** (not claimed PASS
  here); the PS4 CI workflow was not executed locally.

### 4. Other verification

- `python tools\ci\test_wave5_no_placeholders.py`: Ran 10 tests, OK, exit 0.
- `python tools\qa\test_placeholder_scan.py`: Ran 35 tests, OK, exit 0.
- `python tools\ci\test_audit_repo.py`: Ran 19 tests, 1 failure
  (`RepoIntegrationTests.test_cli_working_tree_clean`), exit 1; the failure is
  the 73 pre-existing `audit_repo.py --root . --skip-history --json` violations
  (board/report/ios-reference/forbidden-artifact), and the same 73 violations
  (`passed=False`) are reported on p95 base `44401792`, so it is not a p90
  regression.
- `python tools\rev\verify_input_dossier.py` on the final tree: `checks:
  passed=1056 failed=0 skipped=2 total=1058`, exit 0 (cache and live CLI checks
  skipped without local cache/CLI, as documented by the verifier).

## Changes

- Added `reports/helpers/p90-agent-59.md` (this report) on branch
  `agent-59/help-p90`, based at `ca30da0` (`origin/agent-12/p90`).
- No source, test, checker, allowlist or baseline changes by agent-59. The p77
  baseline refresh and owner evidence/report commits are owner a12's commits
  (`9837ec6`, `ca30da0`) and were independently verified, not authored here.

## Verification

Commands run (PowerShell, clean worktrees unless noted):

```powershell
# clean checkouts at exact commits
git worktree add --detach C:\dgps4-a59\verify-59-final  ca30da0
git worktree add --detach C:\dgps4-a59\verify-59-p85    df88f5dd
git worktree add --detach C:\dgps4-a59\verify-59-p95    44401792

# strict wave-5 scan
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <json>
# p85 df88f5dd: FAIL blockers=44 warnings=41 findings=85 rules_triggered=10/10 files_scanned=213 strict=True (exit 1)
# p95 44401792: FAIL blockers=45 warnings=36 findings=81 rules_triggered=10/10 files_scanned=273 strict=True (exit 1)
# final ca30da0: PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=273 strict=True (exit 0)

# p77 ratchet gate
python tools\qa\placeholder_scan.py --root . --gate --strict-stale --baseline analysis\placeholder_scan.json --json-out <json>
# PASS; baseline 554 findings sha256 1be35d7b...; current 554; new=0 stale=0 config matched; suppressed benign=136; exit 0
python tools\qa\p90_ratchet_audit.py --before <main baseline> --after <scan of 1c4aa91/final code>
# PASS; 716 -> 554 (delta -162); new=74 (56 same_path_rule_changed_line + 18 rule_exists_other_path); stale=236; unexplained_new_rules=0

# host build + tests (MinGW g++ 14.2.0, CMake 3.31.6, Ninja, Release, DG_BUILD_TESTS=ON)
cmake -S <tree> -B C:\dgps4-a59\build-p90-59 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON
cmake --build C:\dgps4-a59\build-p90-59 -j 8          # 605 targets, exit 0
ctest --test-dir C:\dgps4-a59\build-p90-59 --output-on-failure -j 4
# 100% tests passed, 0 tests failed out of 184 (28.49 s)

# gate suites and dossier verifier
python tools\ci\test_wave5_no_placeholders.py             # 10 tests OK, exit 0
python tools\qa\test_placeholder_scan.py                  # 35 tests OK, exit 0
python tools\ci\test_audit_repo.py                        # 18/19; pre-existing working-tree audit failure (73 violations also on p95 base)
python tools\rev\verify_input_dossier.py                  # passed=1056 failed=0 skipped=2 total=1058, exit 0

# direct host entry check
C:\dgps4-a59\build-p90-59\bin\drunken_goddess.exe --telemetry-file <log>
# exit 0; 6 telemetry lines; "app: runtime session ticks=120 final_state=boot_logo ... framebuffer_sha256=6eb8a5a2..."
```

Note: `build-p90-59` was compiled at `1c4aa91`; `git diff --stat 1c4aa91
ca30da0 -- src tests CMakeLists.txt` is empty (the later commits only add
analysis evidence, owner report, helper reports and the dossier verifier), and
strict/p77 were re-run directly on clean `ca30da0` with the results above.

## Handoff / Next steps

1. Final p90 candidate `origin/agent-12/p90` @ `ca30da0` is independently
   verified green for strict scan (0/0), p77 ratchet gate (PASS, 554 baseline),
   host build (605 targets), full host CTest (184/184), and p46 dossier
   verifier (1056/0/2). Owner can merge/cherry-pick this report-only helper
   commit and proceed to `validate p90 --agent 12` / `done p90 --agent 12`.
2. On-console PS4 checks (OpenGNM GNM backend compile/run and real hardware
   presentation) remain console-PENDING; no PS4 hardware/SDK run was possible
   on this VM and no hardware PASS is claimed.
3. The only non-green Python result (`test_audit_repo.py`
   `test_cli_working_tree_clean`) is a pre-existing repository-wide audit
   violation set (73) also present on p95 base `44401792`; it is outside the
   p90 slice and should be tracked separately by the integrator/board.
