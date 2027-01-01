# p95 — HELPER agent-37: strict / UI / runtime cleanup verification on latest p95 candidate

## Summary

Independent verification of the p90 strict/no-placeholder cleanup and UI/runtime
claims on the latest p95 candidate `origin/agent-2/p95` @
`a900566a502579624460917ada274978ec62195b` (unchanged during verification,
ls-remote confirmed) against the p90 head `9837ec6aebc9847e5bef7eec8932bd9e929dd85a`.

- **PASS — strict wave-5 no-placeholder gate** on candidate `a900566a`: exit 0,
  `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10
  files_scanned=290 strict=True` (fresh rerun; p90 head is 0 findings / 273
  files; 17 extra files from later merges still scan clean).
- **PASS — p90 head claims reproduced exactly** on `9837ec6a`: strict 0/0/0
  (273 files), p77 gate PASS 554/0/0, ctest **184/184**, `dg_ui_tests`
  **114/114**, `dg_scoring_ui_tests` **11/11**, `dg_runtime_app_tests`
  **26/26**, `drunken_goddess.exe` exit 0 with `ticks=120 ... framebuffer_sha256=6eb8a5a2…`.
- **FAIL — p77 placeholder ratchet gate on candidate `a900566a`**:
  `placeholder_scan.py --gate --strict-stale` exits **1** with **28 new / 60
  stale** findings vs the committed 554-finding p90 baseline
  (`1be35d7b…`); current findings 522 (down 32). All 28 new findings are in 15
  files changed after p90 by later merges (`ed674676` assemble, p92 GNM-ON
  port `b59ed033`/`8e3c1545`, p20 `a35c7023`), all legacy p77 rules
  (GAME-RULEHOOK 16, PH-GENERIC-PLACEHOLDER 5, GAME-HYPOTHESIS 3,
  STUB-PS4-BUILD-GNM-OFF 2, STUB-RENDER-BACKEND 2). The p90 ratchet audit
  tool classifies them as 22 `same_path_rule_changed_line` + 6
  `rule_exists_other_path`, `unexplained_new_rules=0`, total -32 → **PASS**,
  so a baseline refresh on the merged candidate is justified; the committed
  baseline is stale until the owner refreshes it.
- **PASS — UI/runtime tests on candidate `a900566a`**: build 657 steps exit 0,
  ctest **197/197** (0 failed, 23.15 s), `dg_ui_tests` **122/122**,
  `dg_scoring_ui_tests` **11/11**, `dg_runtime_app_tests` **26/26**,
  `dg_settings_ui_tests` **15/15**, `dg_ps4_app_tests` all checks passed,
  `dg_ps4_window_fallback_tests` 46/0, `dg_ps4_runtime_real_flow_tests` all
  checks passed, `dg_ps4_gnm_tests` 497/0; `drunken_goddess.exe` exit 0 with
  the same real runtime session log as p90. No p90 UI/runtime cleanup
  regression.
- **Truthful overall verdict: BLOCKED.** Fresh `release_gate.py` on `a900566a`
  exits **2** (verdict BLOCKED, 15 blockers; committed evidence bundle is still
  p85 `df88f5dd`), `release_truth_gate.py` exits 3 PENDING 12/12, and the p93
  final single-file v2.1 PKG / crash-fix evidence is not yet live and verified.
  No RELEASE_READY signoff.

## Findings

### 1. Strict scanner (wave-5 blockers) — all reruns match committed evidence

Command in each clean worktree:
`python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out <file>`

| Tree | Commit | Blockers | Warnings | Findings | Rules | Files | Exit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| p85 release gate | `df88f5dd` | 44 | 41 | 85 | 10/10 | 213 | 1 |
| p95 base | `44401792` | 45 | 36 | 81 | 10/10 | 273 | 1 |
| p90 head | `9837ec6a` | 0 | 0 | 0 | 0/10 | 273 | 0 |
| p95 candidate | `a900566a` | 0 | 0 | 0 | 0/10 | 290 | 0 |

The `df88f5dd` and `44401792` reruns are byte-identical (SHA-256) to the
committed `analysis/ps4/p90/strict_before_*.json`; the `9837ec6a` rerun is
byte-identical to committed `analysis/ps4/p90/strict_after.json`. Scanner and
baseline files are unchanged across all trees:
`tools/ci/check_wave5_no_placeholders.py` `910d193ea77498c2…`,
`tools/qa/placeholder_scan.py` `ef735d88b310ffc3…`,
`analysis/ps4/wave5_no_placeholder_baseline.json` `751b4b22665b6e60…`.
Scanner unit tests: `test_wave5_no_placeholders` 10/10 OK,
`test_placeholder_scan` 35/35 OK.

### 2. p77 ratchet gate — PASS on p90 head, FAIL on merged candidate (stale baseline)

Command: `python tools/qa/placeholder_scan.py --root . --gate --strict-stale --json-out <file>`
(baseline `analysis/placeholder_scan.json` sha256 `1be35d7ba1379aa2…`, config
`117014065a6779ae…` matched in both).

| Tree | Exit | Baseline | Current | New | Stale | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| p90 head `9837ec6a` | 0 | 554 | 554 | 0 | 0 | PASS |
| candidate `a900566a` | 1 | 554 | 522 | 28 | 60 | **FAIL** (`--strict-stale: refresh the baseline`) |

Candidate scan: 522 genuine findings across 659 files, 136 suppressed benign.
New by rule: GAME-RULEHOOK 16, PH-GENERIC-PLACEHOLDER 5, GAME-HYPOTHESIS 3,
STUB-PS4-BUILD-GNM-OFF 2, STUB-RENDER-BACKEND 2. Stale by rule: GAME-RULEHOOK
24, GAME-HYPOTHESIS 21, GAME-CLEANROOM-MARKER 7, PH-GENERIC-PLACEHOLDER 5,
STUB-PS4-BUILD-GNM-OFF 3. `git diff --name-only 9837ec6a a900566a` shows 297
changed files; all 15 new-finding files are among them and none of the 28 new
findings existed with the same rule+path+text in the p90 baseline (they are
reworded/moved lines and 3 newly added files from the post-p90 merges:
`src/playthrough/playthrough.cpp`, `src/render/ps4/gnm_scene3d_ps4.h`,
`src/render/ps4/ps4_scene3d_main.cpp`).

`python tools/qa/p90_ratchet_audit.py --before analysis/placeholder_scan.json
--after <fresh candidate scan>` returns **PASS** (exit 0): findings 554 → 522
(delta **-32**), new=28 classified 22 `same_path_rule_changed_line` + 6
`rule_exists_other_path`, stale=60, `config_match=True`,
`unexplained_new_rules=[]`. So the baseline needs a legitimate refresh to the
merged candidate (owner action); the p90 report's "p77 gate exits 0" claim is
true for `9837ec6a` only and does not hold on `a900566a` as committed.

This also breaks the repo full profile on the candidate:
`python tools/ci/wave5_gates.py run --root . --profile full` → exit 1, 3
passed / 2 failed / 1 skipped; failed = `placeholder-scan` (stale baseline) and
`artifact-budget` (`analysis/` 668 files / 161.48 MiB over 400 files / 120 MiB;
also fails on the p90 head); skipped = `workflow-policy` (PyYAML not
installed). `python -m unittest tools.ci.test_wave5_gates`: 48 passed, 12
skipped, 1 failed (`test_real_repo_full_profile_passes`); on p90 head the same
test fails only on `artifact-budget` (pre-existing).

### 3. UI / runtime tests — p90 claims reproduced; candidate green

| Check | p90 head `9837ec6a` | p95 candidate `a900566a` |
| --- | --- | --- |
| Host build (g++ 14.2.0 MinGW, Ninja, Release) | rc 0 (607 steps total) | rc 0 (657 steps total; configure 8.3 s) |
| `ctest -j 4 --output-on-failure` | **184/184**, 0 failed (21.5 s) | **197/197**, 0 failed (23.15 s) |
| `dg_ui_tests.exe --out-dir <existing dir>` | **114/114** | **122/122** |
| `dg_scoring_ui_tests.exe` | **11/11** | **11/11** |
| `dg_runtime_app_tests.exe` | **26/26** | **26/26** |
| `dg_settings_ui_tests.exe` | n/a (not run) | **15/15** |
| `dg_ps4_app_tests.exe` | n/a | all checks passed |
| `dg_ps4_window_fallback_tests.exe` | n/a | 46 checks / 0 failures |
| `dg_ps4_runtime_real_flow_tests.exe` | n/a | all checks passed (`boot=Title flow_final=gameplay score=30 telemetry_coverage=9/9`) |
| `dg_ps4_gnm_tests.exe` | n/a | 497 checks / 0 failures |
| `drunken_goddess.exe` (temp `DG_CACHE_DIR`) | exit 0, `ticks=120 final_state=boot_logo framebuffer_sha256=6eb8a5a2…` | exit 0, identical runtime-session line |

The +8 UI tests and +13 ctest cases on the candidate come from merged later
slices (p88/p20/p91/p92 etc.), not from a p90 regression; p90 commits
`8b606fed`, `9667c8c3`, `ca30da08`, `6fe4e857`, `9837ec6a` are all ancestors of
`a900566a`, and `analysis/placeholder_scan.json` matches the claimed
`1be35d7b…` baseline. Caveat from p90 still applies: run `dg_ui_tests.exe` with
an already-created `--out-dir` (nonexistent dir fails one d04 saveScreenshot
check, same as before).

### 4. Overall gate context on `a900566a` (truthful status, not a signoff)

- `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir
  analysis/release_gate/final --json-out <file> --tree-label agent-2/p95@a900566a`
  → exit **2**, verdict **BLOCKED**, 15 blockers, 0/12 console gates PASS.
  Components: evidence_integrity PASS, host_build_tests PASS,
  release_artifacts BLOCKED, parity_original BLOCKED, no_placeholder **FAIL**,
  device_evaluator_machinery PASS, signoff_truth PASS, release_pipeline PASS,
  p28_runtime BLOCKED, p29_device_markers PASS, p30_release BLOCKED,
  p31_hardware_attempt PASS, p34_performance PASS, docs_claims BLOCKED.
  The committed final evidence bundle / `final_verdict.json` is still the p85
  `df88f5dd` bundle (generated 2026-12-30T15:41:38Z), so its `no_placeholder`
  FAIL (85 findings from p85) is stale; however the fresh p77 baseline drift
  above and the p93 artifact gap are independent real blockers.
- `python tools/ci/release_truth_gate.py --root . --tree-label
  agent-2/p95@a900566a --out <file> --quiet` → exit **3**, PENDING 12/12 gates,
  0 verified PASS, `truth_errors=0`, static marker scan full/covered.
- `python tools/ps4/release_gate/verify_p30_release.py --reference-dir
  analysis/bundle_v2 --json-out <file>` → exit 0, `PASS mode=reference
  checks=37/37` (reference metadata only, not the final PKG).
- p93 final single-file v2.1 PKG: not yet verified/live; #p93 chat at
  2027-01-01T00:10–00:11Z reports a bad ELF (`be81fbd2`, mangled
  `C:/...` shader path) in a running build, a fixed ELF `F5F288ED` on agent-30,
  and that final build/upload is still pending. Peer-reported crash root cause
  for gofile interim `6c411665…`: 3 missing boot-required `/app0` files
  (`blueprint_probe.json`, `extracted/event_scripts/title.json`,
  `video_inventory.json`) + stale manifest + old ELF. Agent-37 did not
  independently verify those PKG bytes; p95 must stay **BLOCKED** until a final
  single-file PKG is live, re-download verified, crash-gate passes, and a
  physical PS4 run exists.

## Changes

Helper branch `agent-37/help-p95` (based on `origin/main`), no edits to other
agents' code, scanner tools, baselines or `main`:

- `reports/helpers/p95-agent-37.md` — this report.
- `analysis/release_gate/p95_agent37/` — 31 small evidence files + `summary.json`
  + `sha256sums.txt` (33 files, ~1.15 MB): strict reruns (`strict_p95_a900566a.json`,
  `strict_p90_9837ec6a.json`, `strict_before_p85_df88f5dd.json`,
  `strict_before_p95base_44401792.json`), p77 gate JSONs and candidate scan
  (`p77_gate_*.json`, `p77_scan_p95_a900566a.json`,
  `p90_ratchet_audit_p95.{json,txt}`), wave5 gates outputs, ctest/UI/scoring/
  runtime logs, host run logs, release/truth/p30 rerun JSONs, config/build
  logs.

## Verification

All commands were run on this RDP (MinGW g++ 14.2.0, CMake 3.31.6, Ninja,
Python 3.12.10) in clean detached worktrees under `work/a37/` repaired after
checkpoint restore (`wt-a900566a` @ `a900566a`, `wt-p90-9837ec6a` @
`9837ec6a`, `wt-p85-df88f5dd`, `wt-p95base-44401792`; `git status` clean).

- Strict gate: `python tools/ci/check_wave5_no_placeholders.py --root . --strict`
  → candidate PASS 0/0/0 290 files exit 0; p90 head PASS 0/0/0 273 files exit 0;
  p85 FAIL 85 (44+41) 213 files exit 1; base FAIL 81 (45+36) 273 files exit 1.
- p77 gate: `python tools/qa/placeholder_scan.py --root . --gate --strict-stale`
  → p90 head PASS exit 0 (554=554, 0/0); candidate FAIL exit 1 (522 vs 554,
  28 new / 60 stale). Ratchet audit PASS (554→522, delta -32, unexplained 0).
- Builds: `cmake --build build-p95-a900566a -j 4` rc 0 (657 steps, 521 s
  resumed); `cmake --build build-p90-9837ec6a -j 4` rc 0 (607 steps, 483 s
  resumed).
- Tests: ctest 197/197 on candidate, 184/184 on p90 head; `dg_ui_tests`
  122/122 vs 114/114; `dg_scoring_ui_tests` 11/11 both; `dg_runtime_app_tests`
  26/26 both; additional candidate binaries all rc 0 as tabulated above;
  `drunken_goddess.exe` exit 0 both with identical 120-tick runtime session.
- Gate context: release_gate exit 2 BLOCKED 15 blockers; release_truth_gate
  exit 3 PENDING 12/12; verify_p30_release reference 37/37 exit 0; wave5 gates
  full profile 3 pass / 2 fail / 1 skip; scanner unit tests 10/10 and 35/35 OK.

## Handoff / Next steps

1. **Owner a2 (p95 gate refresh):** refresh
   `analysis/placeholder_scan.json` with `placeholder_scan.py --write-baseline`
   on the merged candidate (ratchet audit already PASS 554→522, delta -32,
   0 unexplained) so p77 `--gate --strict-stale` and full-profile
   `placeholder-scan` pass; keep the 28 new findings' provenance recorded.
2. **Owner a2:** regenerate the final evidence bundle
   (`analysis/release_gate/final`, `final_verdict.json`) on the latest candidate
   — committed bundle is still p85 `df88f5dd`; rerun release_gate after p93.
3. **p93/p95:** do not sign off until the final single-file v2.1 PKG (321
   extras incl. 3 boot files, fixed ELF with clean `/app0/assets/shaders` path,
   7 shaders, uniform720 manifest, one >2 GiB file) is built, re-download
   verified, crash-gate passes with a live artifact, and a real PS4 console run
   provides hardware evidence; `artifact-budget` full-profile failure is
   pre-existing and also needs triage.
4. Truthful p95 status remains **BLOCKED**; strict wave-5 gate (0 findings on
   candidate, 290 files) and p90 UI/runtime cleanup are verified good.
