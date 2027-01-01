# p95-agent-38 — independent final-gate rerun, interim/canonical crash differential, and bundle freshness audit

## Summary

Helper agent-38 (`agent-38/help-p95`, branch based on `main` `71fa26fe`) independently
re-ran the p95 final release gate and supporting checks on a clean detached worktree at
the p95 owner tip `agent-2/p95` = `2c594d427ecd8ce812937b0572227aa940326d69`. Evidence is
committed under `analysis/release_gate/p95_agent38/` (11 files, all valid JSON/Markdown).
This was a fresh RDP with no prior worktrees; the original cache was fetched with
`python bin/ps4-fetch.py ensure` and the exact final-gate tools/tests were re-executed
rather than trusting owner summaries.

**Truthful verdict: BLOCKED (exit 2), NOT RELEASE_READY.** Fresh
`tools/ps4/release_gate/release_gate.py` on 2c594d42 reports `host_checks_passed=false`,
`release_ready=false`, 19 blockers, and **0/12 PS4 hardware sign-off gates PASS
(12 PENDING; no console exists in the fleet)**. The bundle's 44 files hash-verify
(anchored), but the refreshed committed `components.json` (4 PASS / 4 FAIL / 5 BLOCKED
components, 19 blockers) is accompanied by a **stale p85 top-level
`analysis/release_gate/final_verdict.json`** (15 blockers) and the owner report references
a missing gate-results section; I also found a new invalid-JSON regression in the
owner's p95 evidence (`bootslice_positive.json`).

**User crash (interim TEST-ONLY `6c411665...`) is root-caused and fixed at host/package
level in canonical `c1d9a22a...`, not yet console-verified.** I independently
fresh-downloaded both gofile packages and verified them with `PkgTool.Core` (OpenOrbis
v0.5.4, LibOrbisPkg 0.2.231.0): interim `https://gofile.io/d/izfkEH6A` PASSed the
crash-profile verifier 32/32 (2,783,248,384 B, sha256 `6c411665...`), canonical
`https://gofile.io/d/mIkbc6ge` PASSed 64/64 (2,784,952,320 B, sha256 `c1d9a22a...`,
eboot `38ff5b9e...`). Full sha256 diff of the extracted `/app0` roots: 419 interim files
vs 422 canonical, 415 identical, 4 changed, 3 only in canonical (the 3 missing boot JSON
files), 0 only in interim. A freshly built `dg_boot_slice_cli.exe` from 2c594d42 reaches
title on the canonical payload (rc 0, ticks 2482, trace `f476557f2ade1144`, assets 12/12,
logo played, 2 saves) and fails on the **real interim payload** (rc 1, tick 1, trace
`8aa089cfd8f274bd`, `AssetMissing: missing asset: Boot.umap`), with per-file controls
mapping each of the 3 boot files to its failure mode. Restoring only those 3 files into
the interim payload makes it reach title identically — proving they are the host boot
blocker, alongside the interim's stale movie manifest and host-mangled eboot shader path
(both fixed in canonical).

Against the original shipping game (`C:\dgps4-cache\original`, exe 151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
`tools/gameplay/p95_agent1_original_crossreview.py` returns PASS 14 PASS / 2 WARN / 0 FAIL.
The 2 WARNs are real recovered-logic gaps: session never advances `game_level_index` /
charges Fam rule-change cost, and `MultiplyCostCoin` is layered after native
`GetRerollCost`.

p85 15-blocker closure audit: **7 CLOSED / 6 PARTIAL / 2 OPEN** (CLOSED = the specific
p85 statement is resolved/superseded, not that the current component passes). The current
candidate still has 19 blockers across 13 components (see below).

## Findings

### 1. Live gate, truth and placeholder results (2c594d42)

- `release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out <out>`:
  **exit 2, BLOCKED**, `release_ready=false`, `host_checks_passed=false`, console
  pass=0 pending=12 fail=0, record_complete=false, run_dir_verified=false. Components:
  5 PASS (`evidence_integrity` plus 4), 4 FAIL (`host_build_tests`, `p29_device_markers`,
  `p31_hardware_attempt`, `p34_performance`), 5 BLOCKED (`release_artifacts`,
  `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`). `evidence_integrity`
  PASS: 44 files hashed and anchored (`evidence_manifest.json` + `components.json`),
  matching its committed bundle statuses/blockers exactly.
- `release_truth_gate.py --root . --with-device-selftest`: **exit 3, pending**;
  12 documented gates PENDING, 0 PASS/FALSE claims, 0 truth errors, device selftest
  116/116. Committed `truth_gate.json` matches on all verdict fields.
- `check_wave5_no_placeholders.py --strict`: **exit 0 PASS**, 0 findings / 0 blockers /
  0 warnings, rules triggered 0/10, 292 files scanned. Committed JSON matches.
- `verify_p30_release.py --reference-dir analysis\bundle_v2`: **exit 0 PASS**, 37/37
  checks, mode reference (host-local bundle-v2 metadata; not final-runtime artifact proof).
- `verify_p29.py --repo . --ref HEAD`: **exit 1 FAIL**, summary PASS 5 / FAIL 1; only
  failure `docs_stale_contract`: 12 resolved, 3 p29-owned stale items still present
  (`STALE-10` `docs/ps4/release_signoff.md:78`, `STALE-11` same file `:57`, `STALE-13`
  `docs/ps4/runtime_constraints.md:10`) plus shared `STALE-16`
  `scripts/ps4/device/device_run.py:58` PENDING.
- p34 Python suites: **47 ran / 46 passed / 1 failed**. Failure
  `test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`:
  committed `analysis/perf/p34_ps4_build_evidence.json` pins
  `source.sha256=80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc`
  but current `src/render/software_backend.cpp` sha256 is
  `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`.
- Fresh p31 rerun (`verify_p31.py --repo . --ref HEAD --skip-hardware-probe`): rc 2, verdict FAILED (matches committed `p31_verify.json`): 12/12 gates found PENDING, error `test:p31_added_tests` returncode 124 timeout after 300s, warnings `report_has_code_fence` (no fenced command block) and `manifest_verify:analysis/release_gate/final` rc 2. This is a real host FAIL, not merely console-pending; the 300s added-tests timeout should be investigated/fixed or the suite split.
- Fresh clean host Release build (`scripts/build_host.ps1 -Clean -Config Release
  -CxxStandard 20 -Generator Ninja`, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):
  **658/658 targets built, ctest 198/198 PASS (0 failed), exit 0**. The first invocation
  compiled 445/658 targets before the agent's 600 s client timeout; the resumed
  invocation (same build dir) completed the remaining targets and ran all 198 tests.
  FFmpeg/OpenH264 were not enabled in the default host build, consistent with the
  canonical ELF being OPENH264=OFF.

### 2. Targeted validate_repo failure repro (fresh)

Full `validate_repo.py --quick` takes ~601 s; I did not re-run all of it, but reproduced
each fast failing check directly on 2c594d42, confirming committed failures and finding a
new one introduced by the p95 owner commit:

- `analysis/parity/p89_live_capture_a34/run_config.json` (963 B, sha256
  `f3fb2af3d8afb51584ae950ce4797e1f2172ac5a8367810c996efd824076b562`) begins with a UTF-8
  BOM, so JSON parsers fail (pre-existing).
- **New in 2c594d42:** `analysis/release_gate/p95_owner/bootslice_positive.json` (362 B,
  sha256 `c455c0cf8f8d4ca2c5c305f0515d7bac7c7f947c924f7ca19e77a889a0d058ff`) is plain
  `key=value` text, not JSON (`JSONDecodeError: Expecting value: line 1 column 1`).
  Fresh `tools/assets/check_asset_pipeline.py` now fails (`ASSET-PIPELINE-GATE: FAIL
  subchecks=5 failed=1`, rc 1) listing **two** invalid JSON files, and
  `tests/assets/test_check_asset_pipeline.py` fails 1/14 tests expecting zero parse
  errors. The committed `validate_repo_quick.json` (from 4bf6eace, before the owner
  evidence directory was added) recorded 8 failed checks/45; the refreshed bundle's
  `validate_repo.py --quick` result is therefore already stale for the tip and the
  owner's own evidence adds a new repo-gate failure.
- `tools/ui/validate_ui_recovery.py`: rc 1 (`determinism-build` mismatch:
  `tests/ui/goldens/screen_trees.json` expected `cf3ce81b...`, on disk `abe9336b...`).
- `tools/qa/placeholder_scan.py --gate --strict-stale`: rc 1, legacy baseline stale
  (`ERROR: --strict-stale is set; refresh the baseline`); this is distinct from the
  wave-5 strict placeholder gate which PASSes.

### 3. Fresh download verification and uroot differential

| Item | Interim `izfkEH6A` (`6c411665`) | Canonical `mIkbc6ge` (`c1d9a22a`) |
|---|---|---|
| Size / sha256 | 2,783,248,384 B / `6c41166548b9588d...` | 2,784,952,320 B / `c1d9a22a29b881b2...` |
| Verifier | v1.3.0 mode interim, 32/32 PASS | v1.3.0 mode final, 64/64 PASS |
| PkgTool validate | rc 0, 28 OK / 0 FAIL | rc 0, 28 OK / 0 FAIL |
| Extracted files | 419 | 422 |
| Boot pins | 0/3 present | 3/3 present (`f65d1295...`, `f393fbe3...`, `a706f8b9...`) |
| Movie manifests (x3) | 165,744 B `1df0c144...` (stale action-policy) | 292,017 B `370f53cf...` (uniform720 85/85) |
| Shaders | 7/7 present | 7/7 present |
| eboot | 6,372,928 B `7922a2a2...`, bad host shader path present, no clean `/app0/assets/shaders` | 6,904,240 B `38ff5b9e...`, 0 bad host path, clean NUL `/app0/assets/shaders` present |

Full root diff (`uroot_diff_interim_vs_final.json`): 415 identical files; 4 changed
(three `prepared_movies_manifest.json` copies + `eboot.bin`); 3 only in canonical
(`analysis/gameplay/blueprint_probe.json` 119,926 B, `analysis/gameplay/extracted/
event_scripts/title.json` 8,457 B, `analysis/video/video_inventory.json` 491,557 B);
0 only in interim. Delivery-elapsed: interim 165.8 s total, canonical 154.4 s total.
Note: the embedded ELF pin `a1b86d9f...` (8,561,560 B, built from `5ad3c14a`) is
documented in `reports/helpers/p95-agent-1.md` and owner docs; my delivery verifier
v1.3.0 mode final verifies the eboot hash `38ff5b9e...` and payload but does not extract
the embedded ELF, so that pin remains second-hand in this slice.

### 4. Boot-slice crash matrix (host binary built from 2c594d42)

`dg_boot_slice_cli.exe --repo-root <uroot> --output-dir <tmp> --no-write-outputs --max-ticks 12000`

| Payload | rc | Result |
|---|---:|---|
| Canonical `c1d9a22a` uroot | 0 | `ok=true`, reached title, ticks 2482, trace `f476557f2ade1144`, assets 12/12, logo_played true, save_writes 2 |
| Real interim `6c411665` uroot | 1 | tick 1, trace `8aa089cfd8f274bd`, `AssetMissing: missing asset: Boot.umap` |
| Canonical minus `blueprint_probe.json` | 1 | identical failure: tick 1, trace `8aa089cfd8f274bd`, `Boot.umap` |
| Canonical minus event_scripts/`title.json` | 1 | tick 1, trace `7a16c07247bdba74`, `AssetMissing: missing asset: CS_Title_NewGame` |
| Canonical minus `video_inventory.json` | 1 | plays logo then fails tick 48, trace `34fcd640d1f6673e`, `MediaPlaybackFailed` loading `analysis/video/video_inventory.json` |
| Interim uroot + only the 3 boot files restored | 0 | reaches title identically: ticks 2482, trace `f476557f2ade1144`, assets 12/12, logo_played true |

This independently reproduces the user's interim crash at host boot-slice level and
confirms the 3-file omission is the immediate boot abort; the stale manifest and
host-mangled eboot shader path are additional interim package defects fixed in canonical.
No claim of on-console boot/crash PASS is made (PS4 hardware unavailable).

### 5. Original-game comparison

`python tools/gameplay/p95_agent1_original_crossreview.py --root . --exe
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: **exit 0, PASS** (16 checks: 14 PASS,
2 WARN, 0 FAIL): exe identity 151,393,064 B sha256 `9c657b78...`; 8/8 real-body pins;
5/5 entry16 pins (CalcVictoryCoinReward/AddCoin path); CDO default reroll base
`0x144de68a8` bytes `c743500a000000`; 19/19 cooked Fam skill assets vs dossier with
0 issues; main game rule vs dossier 0 issues; 5 levels / 111 rounds / 51 items /
30 combos consistent; data source pins match extracted index `1163b513...`.
WARN 1 (`code.level_advance_and_rule_change_cost_wiring`): p87 level-advance and
rule-change-cost APIs exist but are never called from the session/PS4 playthrough;
`game_level_index` writes are 0 so levels 2-5 (reroll base 20-50, Fam tables, etc.) are
unreachable. WARN 2 (`code.reroll_cost_rule_multiplier_layer`): `handle_reroll` stacks
`MultiplyCostCoin` x2/x3 after native `GetRerollCost`, while `SessionContext::price_scale`
is never written from active Fam rule id (stays 1.0). These are real gameplay parity
gaps and must be tracked, not waived.

### 6. p85 15-blocker closure audit

Full per-row evidence is in `blocker_closure_15.json`.

| Old | Component | Closure | Basis |
|---|---|---|---|
| B01 | release_artifacts | CLOSED | Canonical v2.1 PKG `c1d9a22a` published at gofile `mIkbc6ge`, fresh PASS 64/64, supersedes v2 p21 ELF; component still BLOCKED by console/OPENH264/provenance (new blockers) |
| B02 | release_artifacts | OPEN | 0/12 console gates PASS; 12 PENDING |
| B03 | parity_original | PARTIAL | 3 original goldens loaded / 2 port replays 60 records, tooling works, but parity gate fails `ORIGINAL_PARITY_GAP`: 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original |
| B04 | parity_original | CLOSED | p14 parity tool+manifest present; original cache present; original cross-review PASS 14/2/0 |
| B05 | no_placeholder | CLOSED | Fresh strict wave-5 scan PASS: 0 findings (was 85) |
| B06 | p28_runtime | CLOSED | `reports/tasks/p28.md` present; modules compiled; p28 audit 5/6 checks ok |
| B07 | p28_runtime | PARTIAL | RuntimeEngine/state-telemetry wiring true; console-command support still missing, agent16 entry audit absent |
| B08 | p28_runtime | CLOSED | p28 recovered modules in tree and compiled (runtime_engine, runtime_state_telemetry, gnm_scene3d, scene3d, bcs) |
| B09 | p28_runtime | CLOSED | `runtime_engine.*`, host runtime tests and `docs/ps4/runtime_entry_v2.md` (14,105 B) present |
| B10 | p30_release | PARTIAL | v2.1 repack exists and verifies host-side, but not from-source of evidenced tip (`5ad3c14a` + injected ELF a1b86d9f), pre-refresh gameplay pin, OPENH264=OFF, 0/12 console; p30_release still BLOCKED |
| B11 | p30_release | CLOSED | p30 tooling/report/bundle-v2 reference present; fresh reference verify 37/37 PASS (literal commit 75e5882 not ancestor; content integrated) |
| B12 | docs_claims | OPEN | 0/12 console gates PASS; 12 PENDING |
| B13 | docs_claims | PARTIAL | Candidate docs/signoff internally consistent (fresh truth gate 0 errors; 407 links; 12/12 PENDING), but branch-local and doc_audit emits an overstated missing-wave5 blocker |
| B14 | docs_claims | PARTIAL | Reconcile artifacts refreshed and consistent, but `analysis/release_gaps.json` still registers 66 placeholder/unknown items + 11 partial subsystems on tree |
| B15 | docs_claims | PARTIAL | No-placeholder criterion now PASS; original parity criterion still failed |

Counts: **7 CLOSED / 6 PARTIAL / 2 OPEN**. Current gate remains BLOCKED with 19 blockers:
host_build_tests (2: p34 46/47 + validate_repo unexpected failures), release_artifacts
(2: 0/12 console + no final-runtime published artifact re-verified in owner refresh),
parity_original (2: gate fail + original-vs-port parity gap), p28_runtime (1: console
commands), p29_device_markers (1: docs stale), p30_release (3), p31_hardware_attempt
(1: test timeout), p34_performance (1), docs_claims (6). Note the 5 PASS components are
`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`,
`release_pipeline`; none are release-qualifying without console gates.

### 7. Bundle freshness / truthfulness findings for the owner

Details in `bundle_audit.json`:

1. **Stale top-level `analysis/release_gate/final_verdict.json` (HIGH).** It is still the
   p85 verdict: generated `2026-12-30T15:41:38Z`, tree `df88f5dd`/`agent-2/p85`,
   15 blockers, unchanged since `f32138b4` and identical in 2c594d42; not listed in
   `evidence_manifest.json`. Yet `reports/tasks/p95.md` (Changes) says
   `analysis/release_gate/final_verdict.json refreshed from the exact release gate run`.
   The refreshed `components.json` is 13 components / 19 blockers at `4bf6eace`.
   Regenerate/remove the stale file and correct the report.
2. **Invalid JSON `analysis/release_gate/p95_owner/bootslice_positive.json` (HIGH).**
   Rename to `.txt` (update README sha) or write real JSON; otherwise it poisons
   repo-wide JSON/asset-pipeline gates (second parse error beyond the BOM file).
3. **Missing `official_verify.log` referenced by `p95_owner/README.md` (MEDIUM).**
   README lists it (194 B, sha `badab157...`), but 2c594d42 only contains README.md,
   `bootslice_negative.txt`, `bootslice_positive.json`, `official_verify.json`.
   README also cites ELF `a1b86d9f` while `official_verify.json` contains no ELF/elf
   fields; cite the actual artifact or commit the extraction evidence.
4. **`reports/tasks/p95.md` refers to a gate-results section that does not exist
   (MEDIUM).** Two places say final gate commands/exit codes/refreshed blocker list are
   appended "below"/"after the clean-tree refresh completes"; the file ends at
   Handoff/Next steps.
5. **`doc_audit_agent8.json` `WAVE5_NOT_ON_TREE` blocker is factually overstated
   (MEDIUM).** It claims no p*.md wave-5 reports, `runtime_entry_v2.md`,
   `RELEASE_NOTES.md` or wave-5 evidence exist on 4bf6eace; actual 4bf6eace has
   `p_task_reports_on_tree` = 53 (including p95.md/p28.md/p30.md),
   `docs/ps4/runtime_entry_v2.md` (14,105 B), and the 44-file `analysis/release_gate/final`
   bundle; only root `RELEASE_NOTES.md` (docs/RELEASE_NOTES.md exists) and
   `reports/tasks/p93.md` are absent. Fix the audit message/tool and regenerate;
   docs_claims remains BLOCKED for the real missing deliverables.
6. **p34 committed build evidence source hash stale (MEDIUM).** `80db1c7b...` vs current
   `src/render/software_backend.cpp` `7179a4b9...`.
7. **Committed bundle refresh tree is `4bf6eace`, candidate tip is `2c594d42`.**
   2c594d42 only adds/changes evidence/docs files (including the invalid JSON above);
   my live rerun on 2c594d42 still yields identical component statuses/blockers, but the
   refreshed bundle's own manifest cannot cover its own commit and now under-reports the
   bootslice JSON failure introduced later.

## Changes

No product code or main-branch changes. Added on helper branch `agent-38/help-p95`:

- `reports/helpers/p95-agent-38.md` (this report).
- `analysis/release_gate/p95_agent38/README.md` — evidence index, exact commands, verdict.
- `analysis/release_gate/p95_agent38/verdict_2c594d42.json` — live release_gate output.
- `fresh_reruns.json`, `host_build_ctest.json`, `download_final_c1d9a22a.json`,
  `download_interim_6c411665.json`, `uroot_diff_interim_vs_final.json`,
  `bootslice_matrix.json`, `original_crossreview.json`, `blocker_closure_15.json`,
  `bundle_audit.json`.

## Verification

All commands were run on this RDP against detached worktree `C:\dgps4-a38\work\p95_a38`
at `2c594d42` (dirty=false at gate run; git status clean after runs). Tool versions:
Python 3.12.10, CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0, git 2.56.1.windows.2,
PkgTool.Core from OpenOrbis v0.5.4 (`toolchain-llvm-18.tar.gz` 158,688,666 B sha256
`3c7cd5bb...`, LibOrbisPkg 0.2.231.0, Windows PkgTool.Core.exe sha256
`0e689d8f...`).

| Check | Exact result |
|---|---|
| `release_gate.py` on 2c594d42 | rc 2, BLOCKED, 19 blockers, console 0/12 PASS 12 PENDING, evidence_integrity PASS 44 files anchored |
| `release_truth_gate.py --with-device-selftest` | rc 3, PENDING 12/12, 0 truth errors, selftest 116/116 |
| `check_wave5_no_placeholders.py --strict` | rc 0, PASS, 0 findings, 292 files |
| `verify_p30_release.py --reference-dir analysis\bundle_v2` | rc 0, PASS 37/37 |
| `verify_p29.py --repo . --ref HEAD` | rc 1, FAIL, 5 PASS / 1 FAIL (`docs_stale_contract`) |
| p34 unittest suite x3 | 47 ran, 46 passed, 1 failed (`software_backend.cpp` hash pin) |
| `verify_p31.py --ref HEAD --skip-hardware-probe` | rc 2, FAILED: 12/12 gates PENDING; error `test:p31_added_tests` timeout 300s (rc 124); 2 warnings |
| Clean host build + ctest | 658 targets, rc 0; ctest 198/198 passed, 0 failed, rc 0 |
| `verify_delivery_download.py` final `mIkbc6ge` | rc 0, 64/64 PASS, 2,784,952,320 B, sha256 `c1d9a22a...` |
| `verify_delivery_download.py` interim `izfkEH6A` | rc 0, 32/32 PASS, 2,783,248,384 B, sha256 `6c411665...` |
| uroot sha256 diff | 419 vs 422 files; 415 same, 4 changed, 3 only final, 0 only interim |
| bootslice matrix (6 scenarios) | canonical rc 0 trace `f476557f2ade1144`; interim rc 1 trace `8aa089cfd8f274bd`; single-file controls; interim+3 rc 0 identical |
| `p95_agent1_original_crossreview.py` | rc 0, PASS 14 PASS / 2 WARN / 0 FAIL |
| Evidence JSON validity | all 10 JSON files in `analysis/release_gate/p95_agent38/` parse |
| `helper-progress p95 45 --agent 38` | recorded 45% mid-task; owner task progress command rejected (owned by agent-2) as expected |

Limitations (truthful): no PS4 console/hardware exists in this fleet, so no on-console
boot/crash/render gate is claimed; full `validate_repo.py --quick` (~601 s) was not
re-run end-to-end (only failing fast checks were independently reproduced);
`verify_p31.py` fresh run is reported above; embedded ELF `a1b86d9f...` pin is cited
from owner/agent-1 evidence rather than extracted by this slice's delivery verifier;
host boot slice and package-integrity evidence do not prove PS4 runtime behavior.

## Handoff / Next steps

1. **Owner agent-2 (p95) fix before final package:** regenerate or remove stale
   `analysis/release_gate/final_verdict.json`; rename/emit valid JSON for
   `bootslice_positive.json`; commit or drop missing `official_verify.log`; fix ELF
   citation; append real gate results/19-blocker list to `reports/tasks/p95.md`; correct
   overstated `WAVE5_NOT_ON_TREE` audit text; fix p34 source hash pin; fix BOM in
   `analysis/parity/p89_live_capture_a34/run_config.json`; then rerun the clean refresh
   and `release_gate.py` until truthful status is recorded (currently BLOCKED exit 2).
2. **Console / release:** run the physical PS4 test on canonical `c1d9a22a` (boot, crash
   re-test and all 12 hardware gates); no gate can PASS without console evidence. Choose
   and rebuild with OPENH264=ON (or explicitly disable video) and rebuild/package from
   the evidenced source tip (5ad3c14a + injected ELF is not a from-source rebuild of
   2c594d42; data/gameplay pin pre-refresh).
3. **Gameplay parity:** close the two original-crossreview WARNs (level-advance/rule
   cost wiring, MultiplyCostCoin layering) and the original-vs-port parity gap
   (`ORIGINAL_PARITY_GAP`: 0/6 diffs, 0 port screenshots vs 66 original).
4. **Repo hygiene:** clear the remaining validate_repo failures (JSON BOM/bootslice
   invalid JSON, asset-pipeline, ui-recovery determinism golden, legacy placeholder
   baseline, repo-hygiene/parity tests) and re-run p29 stale-doc fixes; keep no-console
   gates PENDING, never sign RELEASE_READY on host evidence alone.
