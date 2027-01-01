# p95 — agent-9 helper: independent final-gate rerun, crash-closure review and original-game comparison

## Summary

- **Truthful verdict: BLOCKED — NOT RELEASE_READY.** On the newest candidate
  (`origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`),
  `release_gate.py` exited **2** (`BLOCKED`, 19 blockers, 14 components, 0/12
  console gates PASS). On a clean `4bf6eace` tree with a fresh 40-file
  independent refresh bundle, the same gate exited **2** (`BLOCKED`, 17
  blockers). No `exit 0` / `RELEASE_READY` evidence exists, so no sign-off is
  valid.
- **Newest candidate:** `2c594d42` differs from `4bf6eace` only under
  `analysis/release_gate/` (0 source/test/tool/report paths). I independently
  ran a clean Release Ninja build of `4bf6eace` (rc 0), `ctest` **198/198 PASS**,
  the p20 host integration checker on `2c594d42` (**10/10 PASS** deterministic
  trace `47417b66…`, 733 records), and all final gate commands on `2c594d42`.
  Source identity lets the clean `4bf6eace` build/refresh results and the
  `2c594d42` gate/p20 results be combined, as recorded below.
- **Owner refreshed bundle:** `2c594d42` now commits a 44-file refreshed bundle
  (`analysis/release_gate/final/`, 44/44 manifest hashes verified, generated
  `2027-01-01T01:17:33Z`, candidate tree `4bf6eace`, 13 bundle components / 19
  blockers). However, top-level `analysis/release_gate/final_verdict.json` is
  **still the stale p85 snapshot** (`8f615b4d…`, tree `df88f5dd…`, 15 blockers)
  and `reports/tasks/p95.md` (9,759 B, 167 lines, unchanged from `4bf6eace`)
  still promises a gate-results section that is absent. `p95_owner/bootslice_positive.json`
  is invalid JSON (key=value text with a `.json` suffix).
- **User crash closure (host-side verified, console PENDING):** the interim
  TEST-ONLY package `6c411665…` failure is explained and the canonical v2.1
  artifact fixes every identified payload defect. On the canonical extract on
  this RDP: 3/3 boot pins match (`blueprint_probe f65d1295…`,
  `title f393fbe3…`, `video_inventory a706f8b9…`), canonical uniform720 manifest
  is `370f53cf…` (292,017 B) versus stale tracked repo copy `1df0c144…` (165,744 B),
  canonical ELF `a1b86d9f…` and eboot `38ff5b9e…` pass token audit (rejected
  `be81fbd2…` fails on host-mangled shader paths), and the boot slice reaches
  title (`ticks=2482`, `trace_hash=f476557f2ade1144`, 12/12 assets) while the
  minus-3-boot-pins negative control fails at tick 1 with
  `AssetMissing: missing asset: Boot.umap` (`trace=8aa089cfd8f274bd`), matching
  the missing-boot-file failure class. **PS4 console re-test is still PENDING**
  and the canonical ELF has OpenH264 **OFF**; this is not proof the user's
  console crash is gone until tested on hardware.
- **Original-game comparison:** original exe `9c657b78…` (151,393,064 B) and
  original pak `5ce71aed…` (592,471,391 B) verified on disk; the recovered-logic
  cross-review against the original exe passes **14 PASS / 2 WARN / 0 FAIL**.
  The two warnings are real wiring gaps (level-advance/rule-change-cost and
  reroll cost-multiplier layer). The port's p89 original-vs-port parity remains
  unmet (0/6 replays, 0 vs 66 screenshots); the refresh parity-gate failure is
  partly a helper-tool binary-selection bug, which I isolated, but the real
  parity gap remains a release blocker.
- **Evidence:** `reports/evidence/p95/agent9/` (49 files, 768,832 B,
  `sha256sums.txt` included). My earlier primary split row P93-12
  (host integration/save-load/trace) is already delivered on
  `agent-9/help-p93`; this report is the p95 continuation and evidence review.

## Findings

### 1. Candidate state and exact gate outcomes

`2c594d42` (`2027-01-01 01:51:16 +0000`) adds the refreshed bundle and canonical
PKG `c1d9a22a` crash-fix evidence. `git diff --name-only 4bf6eace 2c594d42`
contains only `analysis/release_gate/*` paths; non-evidence diff count = 0.
The working tree `work\p95\w4bf6` stayed clean.

Observed results (all JSON/text evidence copied under
`reports/evidence/p95/agent9/`):

| Check | Tree / input | Exit / result |
| --- | --- | --- |
| `release_gate.py` (owner committed bundle) | `2c594d42` clean | **rc 2 BLOCKED**, 19 blockers, 14 components |
| `release_gate.py` (fresh refreshed bundle, clean tree) | `4bf6eace` clean | **rc 2 BLOCKED**, 17 blockers, 14 components |
| `release_gate.py` (old committed bundle) | `4bf6eace` clean | rc 2 BLOCKED, 15 stale p85 blockers |
| `release_truth_gate.py --with-device-selftest` | `2c594d42` clean | **rc 3 PENDING**, 12/12 gates PENDING, 0 PASS, 0 truth errors, device selftest 116/116 |
| `verify_p30_release.py --reference-dir analysis/bundle_v2` | `2c594d42` | rc 0 PASS 37/37 |
| `verify_p30_release.py --release-dir reports/evidence/p93/release_metadata` | `2c594d42` | **rc 1 FAIL** 35/45 (10 failed) |
| `check_wave5_no_placeholders.py --strict` | `2c594d42` | rc 0 PASS, 0 blockers / 0 warnings / 0 findings / 292 files |
| p34 Python unit tests | `2c594d42` | **rc 1**, 46/47 (failed stale source-hash pin) |
| p34 optimization recheck | `2c594d42` | rc 0, hash match `c36220d8…` (generated == committed) |
| `compile_gameplay_data.py --check --json` + unit tests | `2c594d42` | rc 0; gameplay dataset check OK; unit tests 22/22 |
| Original-exe cross-review | `2c594d42` + real exe | rc 0; 14 PASS / 2 WARN / 0 FAIL |
| `reconcile_release_gaps_agent11.py --check --json` | `2c594d42` | rc 0 `ok=true` |
| Parity gate with correct `dg_runtime.exe` | `2c594d42` | rc 0 PASS (9 entries, 3 originals loaded / 6 synthetic replayed, 0 mismatches, host-smoke 41 records `dd7b82db…`) |
| `ctest -j 8` | `build_4bf6`, source identical | rc 0 **198/198 PASS** (22.72 s) |
| p20 host integration checker | `2c594d42` + freshly built exes | rc 0 **10/10 checks PASS**, deterministic trace `47417b66…`, 733 records, save files identical |
| p20 golden check | `2c594d42`/`4bf6eace` + fresh exe | **rc 1**, stale golden `8b579471…` (732 rec) vs fresh `47417b66…` (733 rec) |
| Clean Release host build | `4bf6eace` | rc 0, 119 exes, log 127,887 B |

**Fresh clean-tree components (`4bf6eace`, 17 blockers):** PASS
`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`,
`signoff_truth`, `release_pipeline`, `p31_hardware_attempt`; FAIL
`p29_device_markers`, `p34_performance`; BLOCKED `host_build_tests` (only
because the refresh used `--skip-host-build`; build/ctest separately PASS),
`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`,
`docs_claims`.

**Owner-tip components (`2c594d42`, 19 blockers):** same 14 components, but
`host_build_tests` is FAIL (p34 Python test + `validate_repo --quick` failures)
and `p31_hardware_attempt` is FAIL (owner refresh's optional full p31 tests
timed out at 300 s). `evidence_integrity` PASS is gate-level and is added on
top of the 13 components stored in the owner bundle.

**Common blocker themes (17 fresh / 19 owner):**

1. 0/12 physical PS4 console hardware gates PASS (all PENDING; no console run).
2. No published v2.1 PKG/bundle with the final candidate runtime was
   independently re-verified inside the refresh; v2.1 repack not verified in
   refresh (release_artifacts/p30).
3. Parity gate failed in refresh (tool picked wrong exe; see §3) and the real
   original-vs-port gap remains `ORIGINAL_PARITY_GAP` (0/6 exact/runtime/semantic,
   0 vs 66 screenshots, missing screens).
4. p28 `entry_has_console_command_support` false negative (see §3).
5. p29 verify FAIL: 3 p29-owned stale-doc anchors (see §3).
6. p34 Python tests fail on a stale committed source hash (see §3).
7. `docs_claims`: WAVE5_NOT_ON_TREE (misleading root `RELEASE_NOTES.md` check),
   OPEN_GAPS_ON_MAIN (66 placeholder/unknown items + 11 partial subsystems),
   HARDWARE_PENDING, parity criterion unmet, `wave5_deliverables_merged_on_tree=false`.
8. Owner-tip-only: p34 + `validate_repo --quick` unexpected checks in
   `host_build_tests`; p31 timeout FAIL; top-level `final_verdict.json` stale.

### 2. Prior p85 15-blocker closure check

| # | P85 blocker (abbrev.) | Status now | Basis |
| --- | --- | --- | --- |
| 1 | Published PKG v2 embeds p21 ELF `796913c1`; v2.1 repack required | **PARTIAL / superseded artifact** | Canonical v2.1 `c1d9a22a` (ELF `a1b86d9f`) exists and fixes ELF, but repo metadata is stale (old split `50899a05` + rejected `be81fbd2`) and canonical was built from `5ad3c14a`, not candidate; refresh did not re-verify it |
| 2 | 0/12 console hardware sign-off gates PASS | **OPEN** | Still 0/12 PASS, 12/12 PENDING |
| 3 | 0 original goldens / 0 original-vs-port screenshots; only synthetic | **PARTIAL** | 3 original goldens now load and parity gate passes with correct exe; real p89 gap 0/6 replays and 0 vs 66 screenshots remains |
| 4 | p14 parity tool unmerged; original cache absent | **CLOSED** | Parity tool in tree, originals present/loaded, original exe cross-review ran |
| 5 | 85 placeholder/stub findings (44 blocker + 41 warning) | **CLOSED** | Strict scan: 0 findings / 0 blockers / 0 warnings, 10 rules, 292 files |
| 6 | p28 WIP, no report, branch only | **CLOSED** | p28 report/modules present on candidate tree |
| 7 | p28 entry not wired; RuntimeEngine modules absent | **PARTIAL (source-resolved, audit false negative)** | Audit 5/6 PASS: runtime_engine sources, entry RuntimeEngine reference, telemetry bind, host tests, runtime_entry doc all present; only literal-token check fails (CLI wiring is in `cli.cpp` / option fields); `entry_audit_agent16` tool absent |
| 8 | p28 RuntimeStateTelemetry/bcs/scene3d/save modules absent | **CLOSED** | Modules present; source audit passes |
| 9 | No `runtime_engine.*` / `runtime_entry_v2.md` / tests | **CLOSED** | Present: `runtime_engine.*`, 14,105 B doc with all states, `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp` |
| 10 | p30 v2.1 repack required (published embeds p21 ELF) | **PARTIAL / superseded artifact** | Canonical v2.1 exists (`c1d9a22a`/`a1b86d9f`), but p30 metadata/reference dirs are stale split artifact; canonical ELF OpenH264 OFF; tag `ps4-fake-pkg-v2.1` @ `35e15dee` is not an ancestor of candidate or declared source `5ad3c14a` |
| 11 | p30 `75e58829` unmerged into main | **OPEN** | `git merge-base --is-ancestor 75e58829 <candidate|origin/main>` both exit 1; candidate not merged to main |
| 12 | docs: 0/12 console gates PASS | **OPEN** | Still true; correctly documented PENDING |
| 13 | docs reconciliation branch-local; `origin/main` stale | **OPEN** | Candidate not merged to main; docs audit 7/8 clean but branch-local |
| 14 | 66-item register: 37 partial / 7 open / 9 branch-resolved / 6 hardware | **OPEN (unchanged)** | Reconcile reports same dispositions on candidate; no new closures on main |
| 15 | docs parity + no-placeholder criteria unmet | **SPLIT: no-placeholder CLOSED, parity OPEN** | Strict placeholder scan clean; p89 original parity gap remains |

Summary: 5 fully closed (#4, #5, #6, #8, #9), #15 no-placeholder half closed,
#7 source-resolved but still fails the audit check, and #1/#3/#10/#15-parity
partial or superseded-artifact; #2, #11, #12, #13, #14 remain open.

### 3. Concrete gate/tool defects and owner evidence gaps

**Owner bundle/top-level state on `2c594d42`** (evidence
`owner_tip_audit_2c594d42.json`):

- `analysis/release_gate/final/evidence_manifest.json`: 44 listed files,
  44/44 hashes match, 0 missing; 2 unlisted files (`components.json`,
  `evidence_manifest.json` itself). Bundle generated `2027-01-01T01:17:33Z`,
  candidate tree `4bf6eace`, 13 components / 19 blockers. Refresh tool
  `8be7ca93…`; tool argv used `--p31-full-tests`.
- `analysis/release_gate/final_verdict.json`: **stale p85 snapshot**
  (`schema dgps4.p85.release-gate-verdict.v1`, 25,856 B, SHA-256
  `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`,
  tree `df88f5dd0d5d06f03e421d0278679261cf76d727`, 15 blockers,
  `2026-12-30T15:41:38Z`). This is why the owner-report claim that
  `final_verdict.json` was refreshed is false on the committed tree.
- `reports/tasks/p95.md`: 167 lines, 9,759 B, SHA-256
  `a4d20011103cec472ab4a44cbfff9e412a8016012f807944b2fc189a7cf37595`
  (unchanged from `4bf6eace`); headings end with `## Verification` /
  `## Handoff / Next steps`; it states "Exact final gate commands/exit codes and
  refreshed blocker list are appended in the gate-results section below after
  the clean-tree refresh completes" but no such section exists.
- `analysis/release_gate/p95_owner/bootslice_positive.json` is not JSON
  (`ok=true` key=value text; `json` parse error at line 1 col 1). Its sibling
  `bootslice_negative.txt` is honestly named `.txt`; rename/wrap the positive
  output in valid JSON or use `.txt`.

**Fresh-refresh audit (`4bf6eace`):** Refresh argv (stored in
`fresh_refresh/refresh_run_agent4.json`):

```
p95_refresh_final_evidence_agent4.py --repo-root C:\dgps4-a9\work\p95\w4bf6_a9refresh
  --out-dir analysis/release_gate/final_agent9
  --tree-label "agent-9 independent fresh refresh on 4bf6eace (host build separately verified 198/198; refresh host-build step skipped)"
  --build-dir C:\dgps4-a9\work\p95\build_4bf6 --skip-host-build --skip-validate-repo-quick
  --run-gate --verdict-out analysis/release_gate/final_agent9_verdict.json
```

Manifest: 40 listed / 40 hashes match / 0 missing, generated
`2027-01-01T02:07:28Z`; directory has 42 files (same 2 unlisted self-describing
files). Verdict generated `2027-01-01T02:10:32Z`; its own tree is `dirty=true`
because refresh outputs were written inside the worktree. Re-running the gate
with the same fresh bundle from an external path on clean `4bf6eace` produced
the clean-tree 17-blocker result (`release_gate_fresh_clean_4bf6.json`,
generated `2027-01-01T02:12:04Z`, tree dirty=false).

**Refresh/tool bugs (reported only; I did not edit owner tools):**

1. **Parity host-binary selection false failure.** The refresh tool's
   `find_host_binary` picked the newest `dg_runtime*.exe`, which was the gtest
   executable `dg_runtime_app_tests.exe`, not `dg_runtime.exe`. The refresh
   parity result therefore failed with `dg_runtime did not write the requested
   trace file` (`host_smoke_ok=false`), even though coverage entries showed 6
   PASS + 3 loaded originals. Direct run:
   `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --host-smoke --require-original --host-binary C:\dgps4-a9\work\p95\build_4bf6\bin\dg_runtime.exe --report ...`
   -> rc 0 PASS; 9 entries; 3 original loaded, 6 synthetic replayed with 0
   mismatches; host-smoke PASS ticks=24 records=41 sha256
   `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`
   deterministic=true. **Real residual blocker:** `analysis/parity/p89_port_vs_original.json`
   still says `ORIGINAL_PARITY_GAP`: 2 port replays (60 records each) vs 3
   original goldens, exact 0/6, runtime 0/6, semantic 0/6, screenshots 0 vs 66;
   absent original screens include bar_round, cutscene, load, menu, pause,
   result, search, settings. Fix the tool binary selection so it does not mask
   this real gap with a false failure.
2. **p28 token-location false negative.** `p28_runtime_audit.json` passes 5/6
   checks (runtime_engine sources, entry references RuntimeEngine, telemetry
   binding, host runtime tests, runtime_entry doc 14,105 B/all states), and fails
   only `entry_has_console_command_support` because the audit scans
   `src/ps4_app/ps4_entry.cpp` for literal `"console-commands-check"` /
   `"simulate-fatal"` tokens. Actual CLI parsing is in `src/core/cli.cpp:136`
   (`--simulate-fatal`) and `:140` (`--console-commands-check`), consumed by
   `ps4_entry.cpp:331` (`options.console_commands_check`) and `:378`
   (`options.simulate_fatal`). The audit's optional `entry_audit_agent16` tool
   is absent from the candidate (null). Fix the scan/import or ship the audit
   tool; do not count this as missing runtime support.
3. **p29 stale-doc contract.** `verify_p29.py` overall FAIL (rc 1; 5 PASS / 1
   FAIL). `docs_stale_contract`: 12 resolved, **3 p29-owned failures**
   `STALE-10` `docs/ps4/release_signoff.md:78`, `STALE-11`
   `docs/ps4/release_signoff.md:57`, `STALE-13`
   `docs/ps4/runtime_constraints.md:10` ("Target: Clean-room PS4 port baseline…"),
   plus shared `STALE-16` `scripts/ps4/device/device_run.py:58` pending
   (owners p29/p30/p31). Other p29 checks (report, selftests 2/0/2 skipped,
   evaluator truth, emitter contract 12/0, signoff truth) PASS.
4. **p34 stale committed evidence hash.** Python tests 46/47; failure
   `test_source_hash_matches_current_source`: committed evidence hash
   `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc`
   vs current `src/.../software_backend.cpp` (33,526 B) SHA-256
   `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`.
   `p34_compare.py` optimization output regeneration matches committed
   `analysis/perf/p34_optimization.json` (`c36220d8…`), so the rerun/comparison
   logic works; the committed source-hash pin is stale.
5. **Docs audit WAVE5_NOT_ON_TREE is misleading.** `doc_audit_agent8.json`
   passes 7/8 checks (all audited docs present, all 407 markdown links resolve,
   console testing rows all pending, gap register internally consistent, 0
   unresolved 64-hex hashes, register artifacts match, signoff 12 gates
   consistently PENDING). The only false check is
   `wave5_deliverables_merged_on_tree` because root `RELEASE_NOTES.md` is
   absent; candidate actually has `docs/RELEASE_NOTES.md`, 53 p-task reports,
   and `docs/ps4/runtime_entry_v2.md`. Active stale claims count is 0 (2
   archived high-severity wave-4 hits ignored). Still real: register has 66
   placeholder/unknown items + 11 partial subsystems, HARDWARE_PENDING, and
   parity criterion unmet. Reconcile output unchanged from prior runs:
   `done_tasks_cited=66`, `done_tasks_not_cited=[p01,p02,p14,p39,p49,p50,p52,p58,p76,p78,p79,p80,p83]`,
   items 37 partial / 7 still_open / 9 resolved_on_branch / 6 hardware_pending
   / 7 verified limitation, blockers 6 partially_addressed / 1 hardware_pending
   / 1 still_open.
6. **p30 release metadata still stale.** Reference bundle mode passes 37/37,
   but `reports/evidence/p93/release_metadata` fails 10/45: build-info actual
   `41fb2e91…` (2,547 B) vs manifest `21026ceb…` (2,575 B), missing
   `package-report.json`, missing part-aa/part-ab, SHA entries absent.
   Candidate `reports/evidence/p93/final_elf_build_info.json` embeds rejected
   ELF `be81fbd2…` (8,424,520 B), and
   `reports/evidence/p93/verify_p30_release_v21_artifact.json` validates the old
   split PKG `50899a05…` (2,578,644,992 B), not canonical `c1d9a22a…`.
   `a44_out` metadata staging lacks `release-manifest.json`, so artifact mode
   fails closed (0/1). Canonical v2.1 metadata exists in agent-30's staging per
   peer chat but was not published/verified by this refresh.
7. **p31 timeout / validate_repo tests.** Owner refresh ran
   `--p31-full-tests`: `verify_p31` verdict FAILED only because
   `test:p31_added_tests` returned 124 (`timeout after 300s`); device
   selftest 116/116 PASS and hardware status PENDING_NO_CONSOLE_EVIDENCE.
   My fresh refresh without the optional full tests recorded p31
   `VERIFIED_TRUTHFUL` (warnings only: no fenced command block in p31 report;
   manifest verify warning). Owner refresh `validate_repo.py --quick` (stored
   in `host_build_ctest.json` of owner bundle) recorded total 45, passed 27,
   failed 8, skipped 10: failed IDs `json-files`, `asset-pipeline-gate`,
   `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
   `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`
   (release_gate lists 6 of these as unexpected: json-files, asset-pipeline-gate,
   asset-pipeline-unittest, ui-recovery-validate, parity-harness-tests,
   placeholder-gate). Owner build/ctest itself PASS: 658 steps rc0, ctest
   198/198, 47 p34 tests 46 pass/1 fail, agent51 17/17, agent56 11/11.
8. **p20 golden drift (debugged, not a runtime regression).** Fresh p20 trace
   on `2c594d42`/`4bf6eace`: 99,258 B, 733 records, SHA
   `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`,
   deterministic across runs, trace tool validate PASS. Tracked golden
   `analysis/parity/p20_full_playthrough.trace.jsonl`: 99,102 B, 732 records,
   SHA `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
   check-golden rc 1 (9 semantic hunks, 8 removed / 9 added records). Root
   cause: stale golden predates p87 merge `534cdf28` (adds level_runtime tick
   2571 `fam_alcohol_max=6`, 6 drink records change denominator `1/14` -> `1/6`)
   and p16 search delta `ed674676` (changes `GameData.sav` 5,752 -> 4,623 B).
   Fresh trace matches canonical `5ad3c14a` p93 evidence on this RDP. Refresh
   golden pin rather than calling the changed behavior a regression.
9. **p20 host integration PASS details.** 10/10 checks pass; determinism
   trace `47417b66…`, 733 records, 99,258 B; save files identical between runs
   (`GameData.sav` 4,623 B `7d65aa32…`, `SystemData.sav` 1,869 B `d007c2b8…`,
   `GameUserSettings.ini` 464 B); boot prefix matches 107 records with one known
   emit-snapshot delta (tick 2500 TrickListButton ui focus), playthrough prefix
   108 vs boot harness 117 records; saves parse as GVAS; warnings are explicit
   scope limits (audio cues projected from p13 table, no host video decode).

### 4. Crash-closure verification (interim `6c411665` vs canonical `c1d9a22a`)

- Prior p93 evidence (delivered, `reports/helpers/p93-agent-9.md`): interim
  `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) had 415
  extracted files vs 421/422, missing the 3 boot pins, stale manifest
  `1df0c144…`, and host-mangled shader-path ELF lineage (`d6942f9a`/`be81fbd2`).
  Host boot-slice failure signature is `AssetMissing: missing asset: Boot.umap`.
  The interim PKG is not present on this RDP in this session; these interim
  facts are cited from p93's fresh extraction evidence.
- Fresh checks on this RDP against canonical v2.1 `c1d9a22a…`
  (2,784,952,320 B; see `canonical_crash_closure_checks_agent9.json`):
  - Canonical trimmed extract `work\p93\extract_a44_final\uroot`: 418 files,
    521,060,325 B. Candidate pin files and canonical extract pins match exactly:
    `analysis/gameplay/blueprint_probe.json` 119,926 B
    `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
    `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
    `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
    `analysis/video/video_inventory.json` 491,557 B
    `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
  - `analysis/video/prepared_movies_manifest.json` canonical extract: 292,017 B
    `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`;
    candidate tracked copy: 165,744 B
    `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
    (still stale in repo tree).
  - Canonical ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
    (8,561,560 B) audit PASS: 1 NUL-wrapped `/app0/assets/shaders`, 0
    host-mangled paths/forbidden tokens, 101 `RuntimeEngine` tokens, 0
    `WelsCreateDecoder`/0 `ISVCDecoder` (OpenH264 OFF). Rejected
    `be81fbd2…` (8,424,520 B) audit FAIL: host-mangled shader dir 1, forbidden
    `/Git/`, `C:/`, `Program Files`, 0 clean shader tokens. Canonical eboot
    `38ff5b9e…` (6,904,240 B) audit PASS (only `create-fself` build-path token,
    no runtime host token).
  - Boot slice positive on canonical extract: `ok=true`,
    `reached_title=true`, `final_phase=title`, `ticks=2482`, 12/12 assets,
    `logo_played=true`, trace `f476557f2ade1144`. Negative control with the 3
    boot pins removed (`boot_slice_canonical_neg3.txt`): `ok=false`,
    `final_phase=error`, `ticks=1`, `error_code=AssetMissing`,
    `error=AssetMissing: missing asset: Boot.umap`, trace
    `8aa089cfd8f274bd`.
  - `work\p93\a44_out` metadata staging (8 files, 7,332,760 B): build-info
    2,776 B `2f973fc0…`, package-report 272,190 B `acecfb6f…`, eboot
    `38ff5b9e…`; no `release-manifest.json` (artifact-mode verifier fails
    closed). The canonical full `.pkg` is not local, so I did not re-extract
    422 files or re-run PkgTool validation myself; those remain prior p93/peer
    evidence.
- **Conclusion:** root cause is coherent and fixed on the canonical artifact at
  host-verification level, including a positive boot-to-title test and a
  negative control reproducing the missing-boot-file failure class. **Still
  PENDING:** physical PS4 boot/crash re-test (and all 12 console gates); no
  claim of console PASS is made. Also open on canonical artifact: OpenH264 OFF
  (PS4 movie decode not functional), p16 U10 delta absent from candidate
  `src/gameplay` (only `search_collection.*` present), tag `ps4-fake-pkg-v2.1`
  @ `35e15dee` has merge-base `a8fc9f2a` with declared source `5ad3c14a` and
  candidate `2c594d42` (not an ancestor), and canonical repo metadata still
  points at old split artifacts.

### 5. Original-game comparison

- Original game files on this RDP:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B SHA `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  `...\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B SHA
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`.
- `python tools\gameplay\p95_agent1_original_crossreview.py --root . --exe <original exe> --json-out ...`
  rc 0, verdict PASS, counts 14 PASS / 2 WARN / 0 FAIL: original exe identity,
  8/8 real-body pins, 5/5 entry16 pins, CDO reroll base 10, cooked fam skills
  19/19 vs dossier, main rules, levels, data repro pins/semantics, no synthetic
  victory-coin hook, 8/8 recovered call sites, session defaults match cooked
  (`player_alcohol_max=14`, `fam_alcohol_max=6`, `game_level_index=1`). Warnings:
  - `code.level_advance_and_rule_change_cost_wiring`: recovered level-advance
    and rule-change-cost APIs exist but are not called by main session/PS4
    app/playthrough; `ctx.game_level_index` stays 1, so higher levels (reroll
    base 20-50, Fam skill tables, alcohol max 36-78, level-5 hard modifiers) are
    never reached and T13 rule change never charges cost.
  - `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` stacks
    `fam_session_spend_cost` (MultiplyCostCoin x2/x3) after native
    `GetRerollCost`; `SessionContext::price_scale` is never set from active fam
    rule id (stays 1.0), native writer of `priceScale(+0x39c)` unproven, and
    other callers see unscaled cost.
- Boot pin files and canonical extract payload match the original-derived
  analysis pins (above); candidate tracked uniform720 manifest is still the
  stale 165,744 B copy. The original 85/85 movie payload/manifest comparison
  and pack digest `a670e088` are peer-verified in p93/p95 reports; I did not
  re-run that movie extraction in this session.
- Real parity gap remains: p89 `ORIGINAL_PARITY_GAP` 0/6 exact/runtime/semantic
  and 0 port screenshots vs 66 original screenshots. This is not fixed by the
  parity gate passing with the correct binary.

## Changes

- Added `reports/helpers/p95-agent-9.md` (this report) and
  `reports/evidence/p95/agent9/` (49 files, 768,832 B) on branch
  `agent-9/help-p95`.
- Evidence includes exact gate outputs on `2c594d42` (`release_gate`,
  `truth_gate`, p30 reference/artifact, strict placeholders, p34 tests/compare,
  compile data check, cross-review, reconcile, parity gate with correct binary,
  ctest, p20 host integration), clean `4bf6eace` refresh evidence
  (`fresh_refresh/`, clean-tree gate, refresh log, build log, baseline bundle
  audit), owner-tip audit (`owner_tip_audit_2c594d42.json`), crash-closure
  payload/ELF/boot checks and `sha256sums.txt`. Refresh/build logs are stored
  with `.txt` suffixes (`refresh_4bf6_a9_fast.txt`, `host_build_4bf6.txt`)
  because the repo `.gitignore` ignores `*.log`. No original game binaries or
  media are committed (only hashes/metrics in JSON/text).
- No candidate source, test, tool, docs or other agents' reports were edited;
  all bugs/gaps above are reported for the owner instead of silently patching
  shared files. No `main`, owner branch or force-push.

## Verification

Key commands and observed results (run from
`C:\dgps4-a9\work\p95\w4bf6` unless noted; wrappers redirect output to
`work\p95\agent9\gates` and evidence files copied into the repo):

```text
git checkout --detach origin/agent-2/p95
  -> HEAD 2c594d427ecd8ce812937b0572227aa940326d69, clean tree, git diff
     4bf6eace..2c594d42 only analysis/release_gate paths (non-evidence diff 0)

scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir build_4bf6
  -> rc 0 (clean Release build, 119 exes; log copy host_build_4bf6.txt 127,887 B)
ctest --test-dir C:\dgps4-a9\work\p95\build_4bf6 --output-on-failure -j 8
  -> rc 0; "100% tests passed, 0 tests failed out of 198" (22.72 s)

python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final \
  --tree-label "agent-9 p95 helper 2c594d42" --json-out gates\release_gate_2c594d42.json
  -> rc 2; BLOCKED; 19 blockers; tree 2c594d42 dirty=false
python tools\ci\release_truth_gate.py --root . --with-device-selftest \
  --tree-label "agent-9 p95 helper 2c594d42" --json --out gates\truth_gate_2c594d42.json
  -> rc 3; PENDING 12/12; truth errors 0; device selftest 116/116
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out gates\p30_reference_2c594d42.json
  -> rc 0; PASS 37/37
python tools\ps4\release_gate\verify_p30_release.py --release-dir reports\evidence\p93\release_metadata --json-out gates\p30_artifact_meta_2c594d42.json
  -> rc 1; FAIL 35/45 (10 failed)
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out gates\wave5_no_placeholders_strict_2c594d42.json
  -> rc 0; 0 blockers / 0 warnings / 0 findings / 10 rules / 292 files
python -m unittest discover -s tests\ps4 -p "test_p34_*.py"
  -> rc 1; 47 tests, 1 failure (test_source_hash_matches_current_source)
python tools\ps4\perf\p34_compare.py --runs-dir analysis\perf\p34_runs --repo-root . \
  --json-out gates\p34_opt_recheck_2c594d42.json --md-out gates\p34_opt_recheck_2c594d42.md --quiet
  -> rc 0; generated/committed SHA c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e match
python tools\assets\compile_gameplay_data.py --check --json
  -> rc 0, ok; python -m unittest tests.assets.test_compile_gameplay_data -> rc 0, 22/22
python tools\gameplay\p95_agent1_original_crossreview.py --root . \
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
  --json-out gates\crossreview_2c594d42_with_exe.json
  -> rc 0; 14 PASS / 2 WARN / 0 FAIL
python tools\ps4\release_gate\reconcile_release_gaps_agent11.py --root . --check --json
  -> rc 0; ok=true
python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --host-smoke --require-original \
  --host-binary C:\dgps4-a9\work\p95\build_4bf6\bin\dg_runtime.exe --report gates\parity_gate_2c594d42.json
  -> rc 0; PASS 9 entries; host-smoke PASS ticks=24 records=41 sha dd7b82db... deterministic=true
python tools\parity\p20_agent9_host_integration_check.py --repo . \
  --playthrough-exe C:\dgps4-a9\work\p95\build_4bf6\bin\dg_playthrough.exe \
  --boot-harness-exe C:\dgps4-a9\work\p95\build_4bf6\bin\dg_boot_harness_cli.exe \
  --build-dir C:\dgps4-a9\work\p95\build_4bf6 \
  --work-dir C:\dgps4-a9\work\p95\agent9\p20_host_run_2c594d42 \
  --out C:\dgps4-a9\work\p95\agent9\p20_host_integration_2c594d42.json
  -> rc 0; PASS checks=10 failed=[] skipped=[] gaps=[] trace=47417b66... records=733 saves identical
```

Clean-source refresh and clean-tree gate:

```text
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py \
  --repo-root C:\dgps4-a9\work\p95\w4bf6_a9refresh --out-dir analysis\release_gate\final_agent9 \
  --tree-label "agent-9 independent fresh refresh on 4bf6eace (host build separately verified 198/198; refresh host-build step skipped)" \
  --build-dir C:\dgps4-a9\work\p95\build_4bf6 --skip-host-build --skip-validate-repo-quick \
  --run-gate --verdict-out analysis\release_gate\final_agent9_verdict.json
  -> refresh manifest 40/40 hashes verified; verdict rc 2 BLOCKED 17 blockers
     (refresh tree dirty=true due untracked outputs; host_build_tests BLOCKED only from skip)
python tools\ps4\release_gate\release_gate.py --root . \
  --evidence-dir C:\dgps4-a9\work\p95\w4bf6_a9refresh\analysis\release_gate\final_agent9 \
  --tree-label "agent-9 fresh refreshed bundle 4bf6eace clean-tree gate" \
  --json-out gates\release_gate_fresh_clean_4bf6.json
  -> rc 2; BLOCKED; 17 blockers; tree 4bf6eace dirty=false
```

Crash-closure/host checks: boot-slice positive (`dg_boot_slice_cli.exe` against
the canonical extract) produced `boot_slice_canonical_a44.txt` (ok=true,
reached_title=true, ticks=2482, trace_hash `f476557f2ade1144`, assets 12/12);
minus-3-pins negative control produced `boot_slice_canonical_neg3.txt` (rc 1,
ticks=1, AssetMissing Boot.umap, trace_hash `8aa089cfd8f274bd`). ELF audit
`audit_elf_shader_tokens.py` (or Run-Elf audit wrapper) produced PASS for
`a1b86d9f…`/eboot `38ff5b9e…` and FAIL for `be81fbd2…`; selftest passed 7/7
cases (`elf_audit_selftest.txt`). File hashes/sizes in §4 were recomputed directly from the files on
disk (see `canonical_crash_closure_checks_agent9.json`).

Owner-tip audit reproduction (evidence `owner_tip_audit_2c594d42.json`):
manifest 44/44 hashes match, 0 missing, 2 unlisted self files; top-level
`final_verdict.json` SHA `8f615b4d…`; `reports/tasks/p95.md` 9,759 B SHA
`a4d20011…`; invalid-JSON parse error recorded for
`analysis/release_gate/p95_owner/bootslice_positive.json`.

## Handoff / Next steps

1. **Owner a2/p95 — do not claim release or completed refresh evidence until
   these are fixed:** commit a top-level `final_verdict.json` that matches the
   actual gate run (the current file is the stale p85 15-blocker snapshot),
   append the promised gate-results section to `reports/tasks/p95.md`, and
   rename or JSON-wrap `p95_owner/bootslice_positive.json`. Keep the summary
   block, which is truthful about BLOCKED/PENDING.
2. **Real blockers to exit 2 -> exit 0:** Obtain physical PS4 console evidence
   for all 12 sign-off gates and the user crash re-test (0/12 PASS today);
   resolve the real p89 original-vs-port parity gap (0/6 replays, 0 vs 66
   screenshots); finish level-advance/rule-change-cost and reroll cost-scale
   wiring or document them as open; replace stale repo artifacts with
   canonical/successor metadata and publish a truthful provenance chain
   (canonical `c1d9a22a` or a rebuild from the final evidenced source tree,
   OpenH264 decision, p16 delta, tag ancestry); refresh/remove stale tracked
   manifest `1df0c144…`, stale p20 golden `8b579471…`, and p34 source-hash pin
   `80db1c7b…`; fix p29 stale docs lines (`release_signoff.md:57,78`,
   `runtime_constraints.md:10`, shared `device_run.py:58`); resolve the 8
   `validate_repo --quick` failures and 66 open gap-register items/11 partial
   subsystems; merge final candidate to main only through the authorized
   integrator.
3. **Refresh-tool owners (p40/agent-4):** fix `find_host_binary` to prefer
   `dg_runtime.exe` over `dg_runtime_app_tests.exe`; fix p28 entry scan to
   check CLI option fields/`src/core/cli.cpp` or ship `entry_audit_agent16.py`;
   fix docs audit root `RELEASE_NOTES.md` path/message; avoid runs inside a
   worktree making `tree.dirty=true` (or mark output paths git-ignored);
   document/handle the 300 s p31 full-test timeout.
4. **p20 golden owner:** regenerate the committed golden from the deterministic
   `47417b66…` trace after confirming the p87 level_runtime denominator/p16
   save delta (matches canonical p93 evidence), or explicitly record the trace
   as host-port scope with a versioned manifest; do not regress gameplay to
   match the stale golden.
5. **Console/hardware owner:** no release sign-off is valid until
   `release_gate.py --evidence-dir analysis/release_gate/final --json-out
   final_verdict.json` exits 0; currently exit 2 BLOCKED on both candidate
   tips. The canonical crash-fix evidence supports feasibility but remains
   host-only; PS4 crash/boot and 12 gates are PENDING.

All evidence paths are relative to this report's branch
`agent-9/help-p95`; evidence SHA-256 ledger is
`reports/evidence/p95/agent9/sha256sums.txt`.
