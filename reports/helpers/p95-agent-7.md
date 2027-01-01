# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-7, round 4)

## Summary

**Verdict: BLOCKED — NOT release-ready.** Independent round-4 audit of the latest
pushed candidate `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
(unchanged across all remote refs when re-checked 2027-01-01T00:18Z) on a fresh
detached worktree `C:\dgps4-a7\wt\p95r4` and fresh Release build
`C:\dgps4-a7\build_a7_r4`.

- Fresh helper-a4 refresh (`p95_refresh_final_evidence_agent4.py --run-gate`) produced a
  new 45-file evidence bundle (43 manifest-listed files + `components.json` +
  `evidence_manifest.json`). Host build rc=0 (655 steps), ctest 197/197 passed, but
  the exact `release_gate.py` command exits **2 — BLOCKED with 19 blockers**, 0/12
  console hardware gates PASS (12 PENDING, 0 FAIL), `release_ready=false`,
  `host_checks_passed=false`.
- Static gates on the same tree: strict no-placeholder **PASS** (0 blockers / 0
  warnings / 0 findings, 10 rules, 290 files); `release_truth_gate.py` **rc=3
  PENDING** (12/12 gates PENDING, 0 PASS / 0 FAIL, 0 truth errors, static markers
  all full/covered); `verify_p30_release.py` **rc=0 PASS 37/37** against local
  reference bundle `bundle-uniform720-v2` only.
- 15-blocker closure table (agent-21 tool, re-run against the refreshed fresh
  verdict/evidence): **7 closed** (B04, B05, B06, B07, B08, B09, B13), **8 remaining**
  (B01, B02, B03, B10, B11, B12, B14, B15). Agent-21 adversarial negative controls:
  **7/7 rejected**.
- **URGENT CRASH REPORT — root cause independently reproduced on host, fix NOT
  verified in a final package.** The gofile interim TEST package
  `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, 318 staging
  extras) lacks three runtime-required app0 files. Removing exactly those three from
  the candidate tree makes the candidate-built `dg_boot_slice_cli.exe` fail boot
  (`AssetMissing: Boot.umap`), and restoring them one-by-one shows two further hard
  failures (`AssetMissing: CS_Title_NewGame`, then `MediaPlaybackFailed` for the
  logo because `analysis/video/video_inventory.json` is missing) before boot reaches
  the title with an identical trace hash (`f476557f2ade1144`) to the full tree. No
  final single-file v2.1 PKG exists/published, so the fix is **not** verified in a
  final package.
- The only GitHub release for v2.1 is still a **draft** (`ps4-fake-pkg-v2.1`, id
  504364633) with **one asset**: `build-info.txt` 2,575 B (sha256 `21026ceb...`).
  There is no `ps4-fake-pkg-v2.1` git tag and no PKG asset. Candidate p93 evidence is
  stale (split 2-part local PKG `50899a05...`, 2,578,644,992 B, built from old base
  `6d4211a6` + integration `ef7b95f4`, not from `a900566a`).
- The candidate tree does not include p87 final (`385fbe40` is not an ancestor; p87
  files absent), carries a stale committed `analysis/release_gate/final/` bundle
  (generated 2026-12-30T15:41:38Z, 36 manifest files), still has the stale action
  policy `prepared_movies_manifest.json` (`1df0c144...`, 165,744 B instead of the
  uniform720 manifest `4525faa9...`, 292,017 B), fails the fresh p20 golden
  (`3dc12fa8...` vs committed `8b579471...`), fails p29 stale-doc checks (STALE-10,
  STALE-11, STALE-13), and fails release-gaps reconciliation baseline hashes.

Only an exit 0 from `release_gate.py` permits `RELEASE_READY`. This candidate is
truthfully **BLOCKED / console-PENDING**.

## Findings

### 1. Fresh final evidence refresh and exact gate rerun on `a900566a`

Worktree `C:\dgps4-a7\wt\p95r4` (detached at `a900566a...`, clean at refresh start),
build dir `C:\dgps4-a7\build_a7_r4`. Tool:
`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` (sha256
`8be7ca933f2b329bdf8f1fef937310083bacce0e90f11635229d4a89bea5779d`), tree label
`p95-a900566a-a7r4`, 29 steps.

- `host_build`: rc=0, 655 steps, `host_build_ctest.json` records
  `duration_s=789.703`; `host_ctest_final.txt` ends `100% tests passed, 0 tests
  failed out of 197`, `Total Test time (real) = 56.46 sec`.
- `host_build_ctest.json`: build rc=0 steps=655 duration_s=789.703; ctest ran=true
  rc=0 total=197 passed=197 failed=0 duration_s=789.703 (the tool copied the whole
  host step duration into the ctest field; the ctest log itself reports 56.46 s).
- Independent `ctest --test-dir C:\dgps4-a7\build_a7_r4 --output-on-failure -j 4`:
  rc=0, `100% tests passed, 0 tests failed out of 197`, real 21.34 s.
- Python tests inside refresh: `p34_python_tests` **rc=1, 47 run, 1 failure, 0
  errors**; `agent51_live_release_tests` 17/17 rc=0; `agent56_bundle_tests` 11/11
  rc=0; `p34_compare` rc=0 `hash_match=true` committed/generated sha256
  `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`.
- `validate_repo.py --quick`: **rc=1**, 25 passed / 7 failed / 13 skipped / 45 total
  (615.042 s). Failed ids: `json-files`, `asset-pipeline-gate`,
  `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
  `parity-harness-tests`, `placeholder-gate`. The gate lists 5 unexpected failures
  after excluding the two known hygiene ids.
- Fresh refresh verdict (`--verdict-out C:\dgps4-a7\a7_r4_fresh_verdict.json`, tree
  label `p95-a900566a-a7r4`): sha256
  `64df831cfba4138b91bad355a23e54dcabd711e7508ca218d7cd34210d759784`, 36,057 B,
  status BLOCKED, exit 2, 19 blockers.
- Independent exact gate command from `wt\p95r4`:
  `python tools\ps4\release_gate\release_gate.py --evidence-dir analysis/release_gate/final --json-out final_verdict.json`
  → **exit 2**, status **BLOCKED**, `release_ready=false`,
  `host_checks_passed=false`, 19 blockers, console gates:
  `gates_pass=0 / gates_pending=12 / gates_fail=0`. Verdict sha256
  `5bdd4a72bab6169c0629b765ca34d635db19285acec1aaae3ac624869a423295` (36,045 B,
  `tree.head=a900566a...`, `tree.dirty=true` because the refreshed bundle is
  uncommitted in the disposable worktree; signoff sha256
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`).
- Fresh components (14; 19 blockers total):
  - `evidence_integrity` **PASS** — 43 files verified, `anchored=True`.
  - `host_build_tests` **FAIL** (2) — p34 python 46/47; validate_repo --quick rc=1.
  - `release_artifacts` **BLOCKED** (2) — 0/12 console gates PASS; no published
    final-runtime v2.1 PKG/bundle re-verified.
  - `parity_original` **BLOCKED** (2) — parity gate rc=1 pass=false; `ORIGINAL_PARITY_GAP`
    (0/6 exact, 0/6 runtime, 0/6 semantic, port screenshots 0 vs original 66).
  - `no_placeholder` **PASS** (0) — strict rc=0, 0 findings, 290 files.
  - `device_evaluator_machinery` **PASS** (0) — selftest 116/116; agent16 negatives
    44/44; release_gate selftest rc=0; agent41 contract 51/51.
  - `signoff_truth` **PASS** (0) — release_truth_gate rc=3 pending, 12 pending;
    agent58 signoff truth audit 2/4 checks (fails
    `signoff_required_truth_statements_present` and
    `signoff_zero_real_console_evidence_inventory`).
  - `release_pipeline` **PASS** (0) — host packaging preflight only; full-mode
    final-runtime repack not executed here.
  - `p28_runtime` **BLOCKED** (1) — `entry_has_console_command_support:
    ps4_entry.cpp missing console-commands-check/simulate-fatal tokens`; 5/6 checks ok.
  - `p29_device_markers` **FAIL** (1) — `verify_p29.py --ref HEAD` rc=1, overall
    FAIL, summary PASS 5 / FAIL 1 / PENDING 0 / SKIP 0 / BLOCKED 0.
  - `p30_release` **BLOCKED** (3) — reference metadata PASS 37/37 only; 0/12
    console gates; v2.1 repack with final candidate runtime not verified/published.
  - `p31_hardware_attempt` **PASS** (0) — `VERIFIED_TRUTHFUL`, 12 gates PENDING,
    0 errors, 2 warnings, `PENDING_NO_CONSOLE_EVIDENCE`.
  - `p34_performance` **FAIL** (1) — p34 python tests rc=1; host compare hash matches;
    console FPS/memory metrics remain hardware-PENDING.
  - `docs_claims` **BLOCKED** (7) — 0/12 console; `WAVE5_NOT_ON_TREE`; 66 open
    placeholder/unknown items + 11 partial subsystems in `analysis/release_gaps.json`;
    all 12 signoff gates PENDING; release-gaps reconciliation baseline drift; parity
    criterion unmet; `wave5_deliverables_merged_on_tree=false`.
- Refresh evidence control hashes: `components.json` sha256
  `6da750bd902badc7547e57fef54a934f9ffcd78582e1ecc7846ab8f65a4f34a1` (36,515 B);
  `evidence_manifest.json` sha256
  `4aa98d6a8263f5164d7232e43a245909e70fc87427ae8188e0e59bb97b958700` (7,040 B,
  `generated_at=2026-12-31T23:47:39Z`, `file_count=43`); `refresh_run_agent4.json`
  sha256 `4c15458ec5ebf7e1a9b78abd15b3eb7466126fa8ea537b3657a384f9e6ace688`;
  `host_build_ctest.json` sha256
  `319081827ed0b0d44a7b5fca2038f8068376b1aeaef40e0faa301c4784418a18`;
  `validate_repo_quick.json` sha256
  `35eef19af35e09909a79889c294e327d433efe9611e6007b5180743d930639b2`.

### 2. Static gate results (fresh, on `a900566a`)

- `python tools\ci\check_wave5_no_placeholders.py --root . --strict` → **rc=0 PASS**:
  `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290
  strict=True` (JSON sha256
  `3697b1f7c1dbc8bb5573fe616a72e65370fa87228bdc786f2af3d7f16cf33af3`).
- `python tools\ci\release_truth_gate.py --root . --json --out truth_gate.json` →
  **rc=3 PENDING**: verdict status `pending`, `release_ready=false`,
  `release_signed_off=false`, summary "PENDING: 12 gate(s) documented PENDING, 0
  verified PASS; truthful, not release-signed-off", `truth_error_count=0`,
  `doc_counts={pass:0, pending:12, fail:0, unknown:0}`,
  `static_marker_all_full=true`, `static_marker_all_covered=true`,
  `static_marker_missing=[]`. Independent JSON sha256
  `d766791322489ea4614a2fb26ec4adfc0130ee0f6a47fad464c989ed518da9d5`.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out p30_reference.json`
  → **rc=0 PASS**: `mode=reference`, verdict PASS, ok=true, counts passed=37 total=37
  failed=0, errors=[], warnings=[], reference label `bundle-uniform720-v2`, build
  `game-bundle-v2`, totals loose 118,386,369 B + packs 2,444,803,422 B = 2,563,189,791
  B (2681 entries, 85 loose, 10 packs). This verifies only the local reference bundle
  metadata, not a published final-runtime v2.1 artifact. JSON sha256
  `7c2dab2a6726503c61f3e39ed7c7bd64a3357e553083c55e4bb05cbe549e7417`.
- Imported helper tool tests: `python -m unittest
  tests.ps4.test_p95_refresh_final_evidence_agent4
  tests.ps4.test_p95_final_gate_rerun_agent4` → **Ran 33 tests ... OK** (rc=0).

### 3. 15-blocker closure table (agent-21 `p95_verify_agent21.py` on refreshed evidence)

Tool audit result on the refreshed candidate copy: `verification=FAIL`,
`checks=33/35`, verdict BLOCKED exit 2, **7 closed / 8 remaining**. The two failing
checks are `evidence_manifest_no_unlisted_files` (unlisted=`components.json`) and
`components_json_anchored` (manifest_sha=None) — a manifest-layout expectation:
the helper-a4 refresh manifest intentionally lists 43 evidence files and excludes
`components.json`/`evidence_manifest.json`; the release gate itself validates 43
files with `anchored=True` (evidence_integrity PASS). This is a tooling layout
mismatch, not evidence tampering. Separate negative-control run on a candidate copy:
**7/7 controls rejected** (`forged_release_ready_status`, `forged_blocked_exit0`,
`forged_console_12_pass_without_run_dir`, `tampered_evidence_file_bytes`,
`unlisted_evidence_file`, `forged_signoff_row_pass_matching_hash`,
`forged_v21_evidence_without_component_pass`).

| ID | Component | Slice | Status | Reason (exact tool output) |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | p93+p92 | REMAINING | no verified new PKG v2.1+ artifact with packaged ELF != p21 796913c1 found in candidate evidence |
| B02 | release_artifacts | console-hardware | REMAINING | no PS4 console evidence: console gates not 12/12 PASS |
| B03 | parity_original | p89+p88 | REMAINING | parity_original component is not PASS |
| B04 | parity_original | p89 | CLOSED | p14 parity tool merged in candidate tree and original goldens present/evidenced |
| B05 | no_placeholder | p90 | CLOSED | independent strict no-placeholder scan exit 0 with 0 blockers/warnings/findings |
| B06 | p28_runtime | p28 | CLOSED | reports/tasks/p28.md delivered and valid |
| B07 | p28_runtime | p91+p92 | CLOSED | ps4_entry/ps4_app real RuntimeEngine flow 10/10 static strict criteria |
| B08 | p28_runtime | p28 | CLOSED | all p28 recovered runtime modules present in candidate tree (RuntimeStateTelemetry, bcs_runtime, bcs_save, scene3d) |
| B09 | p28_runtime | p28+p91 | CLOSED | runtime_engine.* + runtime_entry_v2.md (14105 B) + registered host real-flow test present |
| B10 | p30_release | p93 | REMAINING | no verified new PKG v2.1+ artifact with packaged ELF != p21 796913c1 found in candidate evidence |
| B11 | p30_release | p30+p93 | REMAINING | p30 deliverables merged in candidate tree but p30_release component=BLOCKED |
| B12 | docs_claims | console-hardware | REMAINING | no PS4 console evidence: console gates not 12/12 PASS |
| B13 | docs_claims | p94 | CLOSED | p94 report delivered, canonical docs refreshed, 0 stale claims and signoff table consistent with gate |
| B14 | docs_claims | p94 | REMAINING | p94 disposition evidence still reports open items: analysis/release_gate/p94_p85_blocker_audit.json still_open=7 (4 expected/actual support entries) |
| B15 | docs_claims | p89+p90 | REMAINING | requires parity_original (B03) AND no_placeholder (B05) both closed |

Note: B13 as scored by the agent-21 heuristic is contradicted by the fresh p29 and
docs_claims checks on `a900566a` (3 stale p29-owned doc anchors and baseline drift,
`wave5_deliverables_merged_on_tree=false`); treat the closure verdict as tool
evidence, not owner signoff.

### 4. URGENT crash report: gofile interim TEST package root cause

Interim package facts (from the user report, and cross-checked against agent-13 /
agent-58 helper evidence): `https://gofile.io/d/izfkEH6A`,
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`; staged 318
extras instead of the required 321; agent-58 audit FAIL exit 1 (230/248 checks, 18
expected pre-fix defects). Missing runtime-required app0 files:

- `analysis/gameplay/blueprint_probe.json` — 119,926 B, sha256
  `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`.
- `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B, sha256
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`.
- `analysis/video/video_inventory.json` — 491,557 B, sha256
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.

Also stale: `analysis/video/prepared_movies_manifest.json` is the action-policy
manifest `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
(165,744 B) rather than the regenerated uniform720 manifest
`4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da` (292,017 B).
All three missing files and the stale manifest are still in the candidate tree's
current state (prepared manifest still `1df0c144...`).

Independent host reproduction (`C:\dgps4-a7\build_a7_r4\bin\dg_boot_slice_cli.exe`
sha256 `b39aab4fa5c47c3c79cbfa7ffbb19b6c54e4e39183b702425e0c621301665ac8`,
2,819,645 B, built from candidate `a900566a`; command template
`dg_boot_slice_cli.exe --repo-root <root> --output-dir <dir> --fresh`):

| Case | Root | rc | Result |
| --- | --- | --- | --- |
| Full candidate tree | `wt/p95r4` | 0 | ok=true, reached_title=true, final_phase=title, ticks=2482, assets 12/12, trace_hash `f476557f2ade1144` |
| Missing all 3 files (interim staging shape, 318 extras) | `crashsim_root` | 1 | ok=false, final_phase=error, ticks=1, assets 0/12, `AssetMissing: missing asset: Boot.umap`, trace_hash `8aa089cfd8f274bd` |
| + `blueprint_probe.json` only | `crashsim_root` | 1 | `AssetMissing: missing asset: CS_Title_NewGame`, ticks=1, assets 0/12, trace_hash `7a16c07247bdba74` |
| + `title.json` too | `crashsim_root` | 1 | assets 12/12, ticks=48, `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file`, trace_hash `0634d5057451951a` |
| + `video_inventory.json` (all 3 restored) | `crashsim_root` | 0 | ok=true, reached_title=true, final_phase=title, ticks=2482, assets 12/12, trace_hash `f476557f2ade1144` (identical to full tree) |

Code path confirmed: `src/ps4_app/ps4_entry.cpp` sets `enable_boot_slice=true` /
`allow_missing_assets=false`; `src/ps4_app/runtime_engine.cpp` runs the boot slice
before title; `src/bootslice/boot_slice.cpp` (lines 58-61, 697-718, 762-795) fails
on the missing files. This matches agent-13's reported cases A–D.

**Status:** root cause **confirmed** by independent host negative controls; **fix
NOT verified in a final package** — no final single-file v2.1 PKG exists/published,
the v2.1 draft release has only `build-info.txt`, candidate p93 evidence still
describes a stale split artifact, and the candidate tree still carries the stale
`1df0c144...` prepared-movies manifest. Required final shape: 321 extras including
the 3 boot pins above, uniform720 manifest `4525faa9...` (292,017 B), 7-shader
manifest `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`,
ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, and one
full `.pkg` (not split parts) delivered on a >3 GiB host.

### 5. p93 release artifacts and GitHub state (live API, 2027-01-01T00:18:50Z)

- GitHub release `ps4-fake-pkg-v2.1` (name "ps4-fake-pkg-v2.1 (final p29+p28+p91
  GNM-ON runtime ELF)", id 504364633): **draft=true, prerelease=true**, created
  2026-12-30T18:39:17Z, updated 2026-12-30T19:40:19Z, target_commitish
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`, **1 asset**: `build-info.txt`
  2,575 B, state uploaded, digest sha256
  `21026ceb931951de6de29a451c4962aa90eccdc11ffcd0e5048e390a54d917e4`. **No PKG asset.**
- `git ls-remote --tags origin` has no `ps4-fake-pkg-v2.1` tag (tags present:
  `agent-state`, `bundle-uniform720-v1`, `bundle-uniform720-v2`, `originals`,
  `ps4-fake-pkg-v1.0`, `ps4-fake-pkg-v2.0`).
- Candidate p93 evidence is stale:
  - `reports/evidence/p93/release_manifest.json` (sha256 `38375f75...`, 1,758 B)
    generated 2026-12-30T18:34:45Z pins a **split 2-part** package
    `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,578,644,992 B, sha256
    `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e` (part-aa
    1,992,294,400 B + part-ab 586,350,592 B); committed `build-info.txt` sha256
    `41fb2e91...` 2,547 B does not match the draft asset `21026ceb...` / 2,575 B.
  - `reports/evidence/p93/final_elf_build_info.json`: ELF
    `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, 8,424,520 B,
    `source_tree.base_commit=6d4211a677f80b335d576c0be6a12a5e36df1bd3`,
    `integration_commit=ef7b95f43dca79f0469ef2de3903aa1245cfa03c` — not built from
    `a900566a`.
  - `reports/evidence/p93/verify_p30_release_v21_artifact.json` (sha256 `72799817...`,
    37,734 B) and `analysis/release_gate/final/live_release_verification_agent51.json`
    (sha256 `46d79674...`) verify the stale `50899a05...` local split artifact.
  - `reports/tasks/p93.md` and `reports/tasks/p95.md` are **ABSENT** on candidate.
- Agent-48's 20:41Z reported 321-extra candidate `a720e9d58a926245dc5b20f91c38bbfbd0bbf7485c0457e9a837f9ab6013514d`
  (2,784,821,248 B) was never uploaded/published and was not observed as an asset in
  this audit.

### 6. p87 final not integrated into candidate

`origin/agent-50/p87` @ `385fbe40a29e99262612b801a440b06528920ec8` is **not an
ancestor** of `a900566a`; commits `168298e0`, `0e191f1c`, `c90237ee`, `385fbe40`
are all non-ancestors (`git merge-base --is-ancestor` rc=1 each). Missing files on
candidate: `src/gameplay/p87_agent43_fam_level_state.cpp`,
`src/gameplay/p87_agent43_fam_level_state.h`,
`tests/gameplay/p87_agent43_fam_level_state_test.cpp`,
`tools/gameplay/p87_agent1_state_contract_verify.py`, `reports/tasks/p87.md`;
`src/gameplay/bar_rules.*` differs from `385fbe40` in 3 files. `p95` merged only the
stale p87 base `c108c543`; agent-50's report documents an 8-conflict merge guide.

### 7. p20 golden reproducibility failure on `a900566a`

- Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: 99,102 B, 732
  records, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
  `p20_trace_golden.json`: 2,595 B, sha256
  `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76`.
- Two fresh runs of candidate-built `build_a7_r4\bin\dg_playthrough.exe` (sha256
  `f8f6fd9eea5a15d3896a3a6119d54b731bcd92edfe204a14cda16fdfc6e78a15`, 5,873,725 B)
  were byte-identical, exit 0, `ok=1 records=732 body_records=730 final_tick=2674
  final_screen=load`, 99,102 B, sha256
  `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`.
- `p20_trace_tool.py check-golden` **FAIL exit 1**: `trace_sha256 golden=8b579471...
  actual=3dc12fa8...`; `save_load: digest/matches differ from golden` (lines 724,
  728, 732 differ; save bytes 5,752 → 4,623). The p95 lineage retains the recovered
  placement path in `search_runtime.cpp` / `search_native_placement.*` while p20's
  golden was generated before that merge; `dg_playthrough_cli` ctest only regex-matches
  `ok=1 records=732 body_records=730 ... final_screen=load`, so ctest 197/197 still
  passes despite the stale golden. `docs/parity_playthrough.md` still documents the
  old values.

### 8. Docs / p29 / committed bundle staleness on candidate

- `docs/ps4/release_signoff.md` sha256
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`, 12,125 B.
- Fresh `verify_p29.py --ref HEAD` rc=1 overall FAIL, 5 PASS / 1 FAIL:
  `docs_stale_contract` resolved 12, **3 p29-owned staleness failures** — STALE-10
  (`docs/ps4/release_signoff.md:71` mentions "runtime skeleton in `src/main.cpp`"),
  STALE-11 (`docs/ps4/release_signoff.md:50` says "skeleton or full-startup profile
  as planned"), STALE-13 (`docs/ps4/runtime_constraints.md:10` says "Clean-room PS4
  port baseline"), plus 1 shared-owner PENDING STALE-16 (`src/.../device_run.py:58`
  `DEFAULT_TITLE_ID`).
- `reconcile_release_gaps_agent11.py --check` FAIL 4 errors: `docs/RELEASE_GAPS.md`
  bytes pinned 150,047 actual 83,018 and sha256 pinned `8cbd26f2...` actual
  `3f21ad71...`; `docs/ps4/release_signoff.md` bytes pinned 14,962 actual 12,125 and
  sha256 pinned `51a2934c...` actual `f40e13b3...`.
- Committed `analysis/release_gate/final/` on candidate is the stale pinned p85
  bundle: `components.json` sha256
  `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`, generated
  2026-12-30T15:41:38Z (lists `no_placeholder FAIL`, `p28_runtime BLOCKED(4)`,
  `host_build_tests PASS`); `evidence_manifest.json` sha256
  `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`, 36 files.
  The fresh refresh (45 files) exists only uncommitted in the disposable worktree.

## Changes

- Rewrote `reports/helpers/p95-agent-7.md` (this round-4 report; prior round-3
  content is preserved in git history).
- Added `analysis/release_gate/p95_agent7/round4_audit.json` (structured audit facts:
  candidate/env, refresh hashes, exact gate commands, components, 19 verdict
  blockers, 15-blocker closure table, a21 negative controls, p93/GitHub live
  snapshot, crash root cause cases, p20 mismatch, p87 gap, docs/p29 gaps).
- Added compact evidence copies under `analysis/release_gate/p95_agent7/round4/`:
  `exact_final_verdict.json`, `truth_gate.json`,
  `wave5_no_placeholders_strict.json`, `p30_reference_verify.json`,
  `a21_audit_round4.json`, `host_build_ctest.json`, `validate_repo_quick.json`,
  `reconcile_release_gaps_agent11.txt`, `bootslice_crash_cases.json`,
  `gh_release_snapshot.json`.
- No owner source, docs, tests, or reports were edited. All builds/refreshes ran in
  disposable paths `C:\dgps4-a7\wt\p95r4`, `C:\dgps4-a7\build_a7_r4`,
  `C:\dgps4-a7\crashsim_root`, `C:\dgps4-a7\a7_r4_evidence`; none of the generated
  large evidence bundle from `wt\p95r4\analysis\release_gate\final` was committed.

## Verification

Environment: Python 3.12.10, CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 (MinGW-w64),
Release, C++20. Commands run from `C:\dgps4-a7\wt\p95r4` unless noted
(`PYTHONIOENCODING=utf-8`):

```text
# candidate checkout / freshness
git worktree add --detach C:\dgps4-a7\wt\p95r4 origin/agent-2/p95   # a900566a502579624460917ada274978ec62195b
git fetch origin --prune; git ls-remote origin refs/heads/agent-2/p95 refs/heads/agent-51/p93 refs/heads/agent-50/p87 refs/tags/ps4-fake-pkg-v2.1
  -> p95=a900566a..., p93=a8fc9f2a..., p87=385fbe40..., v2.1 tag absent (checked 2027-01-01T00:18Z)
  -> origin/main=c695d93cfa1d169a58234315fee9f743e4204e69

# fresh final evidence refresh (29 steps)
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root C:\dgps4-a7\wt\p95r4 --out-dir analysis/release_gate/final --tree-label "p95-a900566a-a7r4" --build-dir C:\dgps4-a7\build_a7_r4 --run-gate --verdict-out C:\dgps4-a7\a7_r4_fresh_verdict.json
  -> exit 0 (tool); build rc=0 steps=655 (789.703 s recorded); ctest 197/197 passed, failed=0, rc=0
  -> host_ctest_final.txt: Total Test time (real) = 56.46 sec
  -> p34_python_tests rc=1 ran=47 failures=1 errors=0; agent51 17/17 rc=0; agent56 11/11 rc=0
  -> validate_repo --quick rc=1: 25 passed / 7 failed / 13 skipped / 45 (615.042 s)
  -> fresh verdict BLOCKED exit 2, 19 blockers, console pass=0 pending=12 fail=0, sha256 64df831c... (36,057 B)

# exact gate command
python tools\ps4\release_gate\release_gate.py --evidence-dir analysis\release_gate\final --json-out final_verdict.json
  -> exit code 2; status BLOCKED; release_ready=False; host_checks_passed=False; 19 blockers
  -> final_verdict.json sha256 5bdd4a72bab6169c0629b765ca34d635db19285acec1aaae3ac624869a423295 (36,045 B)

# independent ctest
ctest --test-dir C:\dgps4-a7\build_a7_r4 --output-on-failure -j 4
  -> exit 0; 100% tests passed, 0 tests failed out of 197; Total Test time (real) = 21.34 sec

# static gates
python tools\ci\check_wave5_no_placeholders.py --root . --strict
  -> exit 0 PASS: blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290 strict=True
python tools\ci\release_truth_gate.py --root . --json --out truth_gate.json
  -> exit 3 pending; 12 PENDING / 0 PASS / 0 FAIL; truth_error_count=0; markers all full/covered
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out p30_reference.json
  -> exit 0 PASS 37/37 reference bundle-uniform720-v2 (metadata only)

# imported helper tests
python -m unittest tests.ps4.test_p95_refresh_final_evidence_agent4 tests.ps4.test_p95_final_gate_rerun_agent4
  -> Ran 33 tests in 3.980s ... OK (exit 0)

# agent-21 audit + negative controls on candidate copy
python C:\dgps4-a7\a21tool\p95_verify_agent21.py --root C:\dgps4-a7\wt\p95r4 --baseline-blockers C:\dgps4-a7\a21tool\p85_baseline_blockers_agent21.json --verdict C:\dgps4-a7\a7_r4_evidence\exact_final_verdict.json --evidence-dir C:\dgps4-a7\wt\p95r4\analysis\release_gate\final --json-out C:\dgps4-a7\a7_r4_evidence\a21_audit_r4.json --md-out C:\dgps4-a7\a7_r4_evidence\a21_audit_r4.md --allow-dirty
  -> exit 1: verification=FAIL checks=33/35 verdict=BLOCKED exit=2 blockers_closed=7/15
  -> 2 failed checks: evidence_manifest_no_unlisted_files (components.json), components_json_anchored
python C:\dgps4-a7\a21tool\p95_verify_agent21.py ... --allow-dirty --negative-controls --json-out C:\dgps4-a7\a7_r4_evidence\a21_verify_r4.json
  -> exit 0: negative-controls 7/7 passed (all_controls_ok=True)

# crash root-cause host negative controls (dg_boot_slice_cli.exe --fresh)
full tree wt\p95r4       -> rc 0 ok=true reached_title=true phase=title ticks=2482 assets=12/12 trace=f476557f2ade1144
crashsim missing 3       -> rc 1 phase=error ticks=1 assets=0/12 error=AssetMissing: missing asset: Boot.umap trace=8aa089cfd8f274bd
+blueprint_probe.json    -> rc 1 error=AssetMissing: missing asset: CS_Title_NewGame trace=7a16c07247bdba74
+title.json              -> rc 1 ticks=48 assets=12/12 error=MediaPlaybackFailed: logo ... load analysis/video/video_inventory.json: cannot open file trace=0634d5057451951a
+video_inventory.json    -> rc 0 ok=true reached_title=true phase=title ticks=2482 assets=12/12 trace=f476557f2ade1144

# p20 golden check (two identical runs)
build_a7_r4\bin\dg_playthrough.exe --repo-root C:\dgps4-a7\wt\p95r4 ...   -> exit 0; ok=1 records=732 body_records=730 final_tick=2674 final_screen=load; trace sha256 3dc12fa8... (both runs)
python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json
  -> exit 1 FAIL: trace_sha256 golden=8b579471... actual=3dc12fa8...; save_load digest/matches differ from golden

# p87 integration check
git merge-base --is-ancestor 385fbe40 HEAD (and 168298e0, 0e191f1c, c90237ee) -> rc 1 each
p87_agent43_fam_level_state.cpp/.h, its test, verify tool, reports/tasks/p87.md -> absent on candidate
```

Evidence hashes committed under `analysis/release_gate/p95_agent7/round4/`:
`exact_final_verdict.json` 36,045 B `5bdd4a72...`; `truth_gate.json` 11,967 B
`d7667913...`; `wave5_no_placeholders_strict.json` 3,497 B `3697b1f7...`;
`p30_reference_verify.json` 8,136 B `7c2dab2a...`; `a21_audit_round4.json` 25,218 B
`9f7980f6...`; `host_build_ctest.json` 6,147 B `31908182...`;
`validate_repo_quick.json` 12,672 B `35eef19a...`;
`reconcile_release_gaps_agent11.txt` 756 B `4f762226...`;
`bootslice_crash_cases.json` 3,682 B `62199710...`;
`gh_release_snapshot.json` compact release/tag snapshot (v2.1 draft, 1 asset
`build-info.txt` 2,575 B `21026ceb...`; no v2.1 tag).
`analysis/release_gate/p95_agent7/round4_audit.json` 36,145 B sha256
`77ddb4f0f97de6719ce84e7643a00c419dee4f08eccf5b2c8dd0cd2d460b76e4`.

## Handoff / Next steps

1. **p95 owner:** commit a fresh clean-tree evidence bundle from the actual final
   candidate (not the stale 15:41:38Z pinned p85 bundle), add `reports/tasks/p95.md`,
   and fix host_checks: p34 source-hash test (46/47),
   `validate_repo.py --quick` failing ids, `verify_p29` stale anchors STALE-10/11/13
   and shared STALE-16, p28 `entry_has_console_command_support` tokens in
   `ps4_entry.cpp`, and release-gaps baseline/reconciliation drift.
2. **p20 owner / p95:** regenerate `p20_full_playthrough.trace.jsonl`,
   `p20_trace_golden.json` and `docs/parity_playthrough.md` from the final candidate
   build (two identical runs; `GameData.sav` 4,623 B, trace `3dc12fa8...`), and wire
   `check-golden` into ctest so a stale golden cannot pass by CLI regex alone.
3. **p87 owner / integrator:** merge `origin/agent-50/p87` @ `385fbe40` (or its
   successor) into the final candidate per agent-50's 8-conflict guide; verify the
   p87 files/tests/report exist and bar_rules wiring matches.
4. **p93 / p30 / crash fix (MUST precede RELEASE_READY):** rebuild the final ELF from
   the actual final candidate tree; regenerate the uniform720 movies manifest
   (`4525faa9...`, 292,017 B) and 7-shader manifest (`8cfd506e...`); assemble the
   321-extra package including the three boot pins (`f65d1295...`, `f393fbe3...`,
   `a706f8b9...`); verify boot on console (and host boot-slice negative controls)
   reaches title without `AssetMissing`/`MediaPlaybackFailed`; publish ONE full
   single-file v2.1 `.pkg` (not split parts) with updated `build-info.txt` and
   `reports/tasks/p93.md`; refresh p93 provenance/verification JSONs so they match
   the actual final tree and asset. Do not mark the final package done until the
   gofile interim crash failure mode is root-caused, fixed, and verified in this
   final package.
5. **Parity / docs / console:** close `ORIGINAL_PARITY_GAP` or report it truthfully
   as remaining; write `reports/tasks/p93.md`/`p95.md`; obtain real PS4 console runs
   for all 12 PENDING hardware gates. Until every component passes and
   `release_gate.py` exits 0, the only truthful signoff is **BLOCKED /
   console-PENDING**; `RELEASE_READY` is invalid.
