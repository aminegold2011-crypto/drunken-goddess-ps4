# p95 helper agent-25 — independent final release-gate rerun & cross-artifact truth audit

## Summary

Owner: agent-25 (helper on `p95`, branch `agent-25/help-p95`, base `origin/main`
`71fa26fe`). This helper slice has two independent parts:

1. **Refreshed host release-gate rerun on the merged candidate.** I merged
   `origin/agent-2/p95` (`4bf6eace`) and `origin/agent-51/p93` (`d8d0a25f`) into
   a **local-only, unpublished** review commit `aa757c1c`
   (tree `68264561cb7e4fade552b32022549cdeff0e8746`), then ran the agent-4
   29-step refresh tool
   (`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`) from a clean
   worktree and executed the exact final gates against the refreshed bundle
   (local-only TEMP commit `6dfa0669` adds only the refreshed evidence files;
   nothing from these worktrees was pushed).
2. **Published release-delivery truth audit.** I downloaded all 8 assets of
   GitHub release `ps4-fake-pkg-v2.1` (tag
   `35e15deebadc136b9ad76ed51be3d407c6d2afa2`, prerelease, published
   `2027-01-01T01:00:42Z`), verified their hashes against GitHub digests, and
   audited them with a new fail-closed tool
   `tools/ps4/p95/agent25/audit_release_delivery_a25.py` (60 checks, 5/5 unit
   tests pass) against the published payload metadata, the tag tree, the
   declared source commit `5ad3c14a`, the p95/p93 tips and the original-game
   pins.

**Truthful verdict: `BLOCKED` (NOT RELEASE_READY).**

- Refreshed `release_gate.py` on the merged candidate exits **2**:
  **18 blockers**, **0/12 console gates PASS (12 PENDING)**, 0 advisories,
  components **6 PASS / 5 BLOCKED / 3 FAIL**.
- `release_truth_gate.py --with-device-selftest` exits **3** (truthful
  PENDING): 12/12 console gates PENDING, 0 verified PASS, 0 truth errors,
  device selftest 116/116.
- Published-release audit exits **2**: `BLOCKED` / **`TRUTHFUL_BLOCKED`**,
  51/60 checks passed, **8 blocker failures + 1 warning**.
- The **as-pushed candidate `4bf6eace` (and the review merge `aa757c1c`) still
  contains the stale p85 evidence bundle**, contradicting the p95 owner report
  claim that `analysis/release_gate/final/` was refreshed. `evidence_integrity`
  passes that stale bundle, so the gate currently does not detect stale
  evidence.
- The published v2.1 payload **does contain the crash fix** (all 3 missing boot
  pins, uniform720 manifest at 3 paths, 0 stale `1df0c144`, 421/421 extract,
  closure 50/50, boot slice reached title, negative control fails with
  `AssetMissing: Boot.umap`), but this is **host/payload-verified only** — no
  PS4 console run exists. The release tag also cannot rebuild its declared
  source and is not an ancestor of the candidate; OpenH264 remains OFF.

## Findings

### 1. As-pushed candidate carries a stale p85 evidence bundle (defect)

- At `4bf6eace` and at review merge `aa757c1c`,
  `analysis/release_gate/final/components.json` is
  `dgps4.p85.release-gate-components.v1`, generated
  `2026-12-30T15:41:38Z`, tree label
  `agent-2/p85 candidate: 21941ba + integrated p29/p30/p31/p34/p36/p32/p33/p85-helper files (uncommitted WIP snapshot)`,
  blob sha256 prefix `274edaa3a974`. `final_verdict.json` is the p85
  `df88f5dd` tree verdict with 15 blockers.
- Running `release_gate.py` on a clean checkout of `aa757c1c` with that stale
  bundle exits 2 with schema `dgps4.p85.release-gate-verdict.v1`, 14 components
  (**8 PASS / 5 BLOCKED / 1 FAIL**), 15 blockers, 12 console PENDING, and
  **`evidence_integrity` PASS — "evidence hashes verified (36 file(s),
  anchored=True)"**. Stale content itself is factual (old ctest 144/144, old
  p85 facts), so `evidence_integrity` currently anchors hashes but does not
  check freshness/tree identity against candidate HEAD.
- The owner report `reports/tasks/p95.md` at `4bf6eace` declares `BLOCKED` and
  `0/12 console PENDING` truthfully (lines 13-16) and lists several open gaps
  (lines 98-114: stale p34 hash pin, BOM parity JSON, missing root
  `RELEASE_NOTES.md`, OpenH264 OFF, provenance), but it also claims in
  Summary/Changes that `analysis/release_gate/final/` and
  `analysis/release_gate/final_verdict.json` were refreshed from a clean-tree
  gate run (lines 135-137) and says results are "appended ... after the
  clean-tree refresh completes" (lines 152-153). The committed tree does not
  contain that refresh; the refresh exists only after my local run.

### 2. Refreshed evidence bundle (independent 29-step run)

- Refresh command exited 0 after writing 44 evidence files plus
  `components.json` + `evidence_manifest.json` = **46 files, 1,569,824 bytes**,
  generated `2027-01-01T01:38:43Z`, tree label
  `p95_4bf6eace_p93_d8d0a25f_agent25`, worktree clean at start
  (`aa757c1c`). New bundle archived at
  `analysis/release_gate/p95_agent25/refreshed_final/`.
- Fresh host Release build (CMake/Ninja/`g++ 14.2.0`): rc 0, 658 steps;
  **CTest 198/198 passed, 0 failed**; independent `ctest` rerun exit 0.
- Component statuses in refreshed `components.json`:
  - **PASS (6):** `evidence_integrity` (44 files anchored),
    `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`,
    `release_pipeline`, `p31_hardware_attempt`.
  - **FAIL (3):** `host_build_tests`, `p29_device_markers`,
    `p34_performance`.
  - **BLOCKED (5):** `release_artifacts`, `parity_original`, `p28_runtime`,
    `p30_release`, `docs_claims`.
- Independent gates on the refreshed tree:
  - `check_wave5_no_placeholders.py --strict`: **PASS**, 292 files, 10 rules,
    0 findings, 0 blockers (exit 0). Note this is a different gate from
    `validate_repo.py --quick`'s `placeholder-gate`, which fails on a stale
    baseline (below).
  - `verify_p30_release.py --reference-dir analysis/bundle_v2`: **ok=True,
    37/37 checks**, 0 errors (exit 0). Reference `bundle-uniform720-v2`,
    manifest `e74af7a2` 1,131,680 B, 10 packs / 2,681 entries / 85 loose,
    2,563,189,791 B total.
  - `release_truth_gate.py --with-device-selftest`: exit 3, verdict `pending`,
    12/12 console gates PENDING, 0 verified passes, `truth_errors=[]`,
    0 warnings, device selftest **116/116**.
  - `release_gate.py --evidence-dir analysis/release_gate/final`: exit **2**,
    `BLOCKED`, `release_ready=false`, `host_checks_passed=false`,
    **18 blockers**, 12 console PENDING, schema
    `dgps4.p85.release-gate-verdict.v1`, generated `2027-01-01T02:04:36Z`,
    tree head `6dfa0669` (TEMP local refresh commit, dirty=false).

### 3. Refreshed gate blockers (18) — concrete candidate defects vs hardware gaps

**Host/test defects (fixable in tree):**

- `host_build_tests` (2 blockers): (a) `p34_python_tests` 46/47, failing
  `test_source_hash_matches_current_source`: committed
  `analysis/perf/p34_ps4_build_evidence.json` pins
  `src/render/software_backend.cpp` sha
  `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` but
  current source is
  `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`
  (source changed in merge `ed674676`). (b) `validate_repo.py --quick` six
  unexpected failures (the tool excludes known `repo-hygiene-*` failures):
  - `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest` — all three
    caused by a UTF-8 BOM in
    `analysis/parity/p89_live_capture_a34/run_config.json` (963 bytes, starts
    `EF BB BF`; present at `4bf6eace`/`aa757c1c`, absent at `d8d0a25f`, tag
    and main), failing metadata parsing of 1/22 fragments.
  - `ui-recovery-validate` — `determinism-build` FAIL, 32/33 checks pass.
    Independent `build_recovered_ui_flow.py --check` exit 1 with 3 mismatches:
    `analysis/ui/recovered_ui_flow.json` expected `f32029ea...` on disk
    `ad944147...`; `analysis/ui/widget_assets_map.json` expected `da3af9ea...`
    on disk `d0b11c2d...`; `tests/ui/goldens/screen_trees.json` expected
    `cf3ce81b...` on disk `abe9336b...`.
  - `parity-harness-tests` — 4 failures in 309 tests (4 skipped):
    `test_fam_binding_when_recovered_runtime_is_merged`,
    `test_replays_execute_byte_identically_to_goldens`,
    `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
    `test_write_corpus_regenerates_committed_files_byte_for_byte`; traceback
    shows `KeyError: 'coins'` in
    `tools/parity/p16_agent38_emit.py:812` `build_search_flow`.
  - `placeholder-gate` — invoked with `--strict-stale`, fails with numerous
    STALE baseline markers (GAME-RULEHOOK/ScoringHooks, GAME-CLEANROOM-MARKER,
    PH-GENERIC-PLACEHOLDER, etc.) and `ERROR: --strict-stale is set; refresh
    the baseline`.
- `p34_performance` FAIL (1 blocker): same p34 46/47 stale source-hash pin.
- `p29_device_markers` FAIL (1 blocker): `verify_p29.json` overall FAIL, 5 PASS
  / 1 FAIL; `docs_stale_contract` has 12 resolved, **3 p29-owned stale anchors**
  (`STALE-10` `docs/ps4/release_signoff.md:78`, `STALE-11`
  `docs/ps4/release_signoff.md:57`, `STALE-13`
  `docs/ps4/runtime_constraints.md:10`), 1 shared-owner PENDING (`STALE-16`
  `scripts/ps4/device/device_run.py:58`), and `clean_room_residual_count=12`.
- `parity_original` BLOCKED (2 blockers): parity gate `pass=false`, rc 1,
  `host_smoke` failed with `"dg_runtime did not write the requested trace
  file"` (24 ticks); 6/6 synthetic gate entries passed, 3 original entries
  are reference-only (`gate: false`); committed
  `analysis/parity/p89_port_vs_original.json` verdict
  **`ORIGINAL_PARITY_GAP`**: only 2 port replays (60 records each) against 3
  original goldens, exact-profile diffs 0/6 pass, runtime-profile diffs 0/6,
  semantic matches 0/6, port screenshots 0 vs original 66, 8 original screens
  absent (`bar_round`, `cutscene`, `load`, `menu`, `pause`, `result`,
  `search`, `settings`).
- `p28_runtime` BLOCKED (1 blocker): `ps4_entry.cpp` missing
  `console-commands-check` / `simulate-fatal` tokens.
- `docs_claims` BLOCKED (6 blockers): 0/12 console PASS; `doc_audit_agent8`
  `wave5_deliverables_merged_on_tree=false` — **precise cause is only the
  missing root `RELEASE_NOTES.md`** (55 p-task reports including p28-p34/p85,
  p87, p89-p95 and `docs/ps4/runtime_entry_v2.md` are tracked on the tree);
  the tool's blocker message "no p*.md wave-5 reports ... are present" is
  overbroad/imprecise and should be fixed; `analysis/release_gaps.json` still
  registers 66 placeholder/unknown items and 11 partial subsystems
  (`OPEN_GAPS_ON_MAIN`); `HARDWARE_PENDING` (12/12 PENDING); parity criterion
  unmet; `wave5_deliverables_merged_on_tree=false`.

**Hardware/publication blockers (cannot be closed on host):**

- `release_artifacts` BLOCKED (2) and `p30_release` BLOCKED (3): **0/12
  console hardware sign-off gates PASS (all PENDING; no PS4 console run)**;
  this refresh did not re-download/re-verify a published v2.1 PKG/bundle built
  from the final candidate runtime (`release_artifacts` fail-closed), and no
  v2.1 repack with final candidate runtime was verified/published.
- Console rows PENDING: boot, gnm_firstlight, ui_2d, audio, video, pad, saves,
  telemetry_fatal, console_commands, cleanup, evidence_manifest,
  workflow_evaluation.

### 4. Published `ps4-fake-pkg-v2.1` release truth audit (51/60; 8 blockers, 1 warn)

- Release assets: all **8/8** downloaded files match GitHub sizes/digests and
  pinned byte counts: `build-info.txt` 2776 B; `final_delivery.json` 2383 B;
  `live_release_verification_v21.json` 14826 B; `package-report.json` 272190 B
  sha256 `acecfb6f...`; `release-manifest.json` 789 B;
  `reproduce.sh` 96268 B; `SHA256SUMS.txt` 646 B;
  `verify_p30_release_v21_artifact.json` 38239 B.
- Group results: `release_metadata_integrity` **PASS_WITH_WARN** 19/20;
  `package_payload_crash_fix` **PASS** 10/10; `provenance_tag_vs_source`
  **BLOCKED** 6/13; `release_notes_truth` **PASS** 9/9;
  `original_game_pins` **PASS** 5/5; `console_verification` **BLOCKED** 2/3.
- **Warning (a14):** `build-info.txt` key `pkg_report_sha256` actually carries
  the PKG sha `c1d9a22a...`, not the report sha `acecfb6f...` (misnamed key;
  cross-consistency checks otherwise pass).
- **Payload/crash-fix checks PASS (10/10 on metadata):** canonical PKG
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
  `2ff15c6578807a96f54cb398f18ca41a`; ELF `a1b86d9f` 8,561,560 B; eboot
  `38ff5b9e` 6,904,240 B; 321 extras (314 extra + 7 shader), 423 files, 96
  assets; `pkg_validate` 28 OK / 0 FAIL, listentries 14, extract 421/421
  matched; bundle manifest `e74af7a2` 1,131,680 B, 10 packs / 2,681 entries /
  85 loose verified, total 2,563,189,791 B (pack 2,444,803,422 + loose
  118,386,369) under 2,684,354,560 budget (headroom 121,164,769); attached p30
  artifact verifier 160/160 PASS mode=release; live-download verifier 64/64
  PASS mode=final. Three boot pins present in package: `blueprint_probe.json`
  119,926 B `f65d1295...`, `extracted/event_scripts/title.json` 8,457 B
  `f393fbe3...`, `video_inventory.json` 491,557 B `a706f8b9...`; uniform720
  manifest `370f53cf...` 292,017 B at 3 paths; raw occurrences of stale
  `1df0c144...` = 0; 7 shader binaries pinned.
- **Provenance BLOCKED (7 blocker checks):**
  - `c03`: declared source commit `5ad3c14a` is **not an ancestor** of tag
    commit `35e15dee` (merge-base `a8fc9f2a`).
  - `c04`: tag `src/` tree `67d2a502` vs declared source `src/` tree
    `53332a9c` — 294 files changed, +3604 / -79952.
  - `c06`: tag tree lacks `tools/ps4/release_gate/release_gate.py`,
    `src/gameplay/fam_rules.cpp`, `src/runtime/runtime_engine.cpp`,
    `reports/tasks/p87.md`, `reports/tasks/p95.md`.
  - `c07`: declared source lacks the single-file verifier and p93
    `final_delivery.json`.
  - `c08`: tag `reproduce.sh` (409 lines, `repo_commit_at_build=5ad3c14a`,
    split=0, mode full/0) is not self-contained: **636 external `dgps4-a30`
    host refs** and **313 external extra-file build inputs**.
  - `c09`: tag `35e15dee` is **not an ancestor** of p95 tip `4bf6eace`
    (merge-base `a8fc9f2a`). (`c10`/`c11` PASS: p95 tip contains declared
    source `5ad3c14a` with identical `src/` tree; `c13` PASS: p93 tip
    `d8d0a25f` contains the tag.)
  - `c12`: `origin/main` `71fa26fe` contains neither tag nor source.
  - Tag tree has 1,588 files vs p95 tip 2,824. Attached JSON release assets
    differ bytewise from tag-committed blobs (`final_delivery.json` 2383 vs
    2331 B; live verification 14826 vs 14358 B; p30 artifact 38239 vs 37201 B
    — CRLF/LF only, semantically equal).
- **Release notes truth PASS (9/9):** body (6,444 chars) discloses console
  PENDING, OpenH264 OFF/null decode hook, p16 delta absent from `5ad3c14a`,
  stale repo manifest `1df0c144` vs package `370f53cf`, retires interim
  `6c411665`, contains no RELEASE_READY/console-verified overclaim; tag p93
  report discloses residual gaps.
- **Console BLOCKED:** tag and p95-tip signoff tables are 12/12 PENDING;
  `f02` finds no committed PS4 device run evidence anywhere.
- **Original-game comparison (no `C:\dgps4-cache\original` on this RDP):**
  original-derived pins in the package report match the pinned original values
  (original exe 151,393,064 B `9c657b78...`; original pak 592,471,391 B
  `5ce71aed...`), boot pins match original-derived hashes (`f65d1295` /
  `f393fbe3` / `a706f8b9`), 85 uniform720 movies total 118,386,369 B as
  expected from 484,012,981 B source inputs, film pack digest `a670e088`,
  source manifest `5a3c8e2b`, 85/85 1280x720; tag-committed p93 evidence
  `closure_a44.json` 50/50 PASS (boot slice reached title, ticks 2482, trace
  `f476557f2ade1144`) and negative control 14/20 with
  `AssetMissing: missing asset: Boot.umap`.
- **Crash report status:** the gofile interim test package
  `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
  `6c411665...`, `https://gofile.io/d/izfkEH6A`) is root-caused as incomplete
  staging: 415/421 extracted files, 318/321 extras, missing the 3 boot pins,
  3 stale action-policy manifest copies `1df0c144`, host boot slice fails
  `AssetMissing: Boot.umap`. The published v2.1 payload fixes all of those
  host/payload-observable causes and is retired/identified in the release
  notes, but **the crash fix is NOT verified on a PS4 console** — console
  verification remains PENDING. OpenH264 is still OFF in the published ELF
  `a1b86d9f` (no `WelsCreateDecoder`; 85 movies cannot decode), and the p16
  delta is absent from published `5ad3c14a`/ELF.

## Changes

- Added `tools/ps4/p95/agent25/audit_release_delivery_a25.py` — fail-closed
  60-check release-delivery audit (exit 0 PASS / 2 TRUTHFUL_BLOCKED /
  3 INCONSISTENT_OR_FALSE; 6 groups; tamper detection; provenance vs git refs;
  crash-fix payload pins; original-derived pins; console PENDING).
- Added `tools/ps4/p95/agent25/test_audit_release_delivery_a25.py` — 5 tests:
  empty release dir fails closed, non-git repo fails provenance, real release
  is TRUTHFUL_BLOCKED, tampered `build-info.txt` detected, tampered
  `package-report.json` detected (5/5 OK).
- Added `reports/evidence/p95/agent25/`:
  - `audit_release_delivery_a25.json`, `release_v21_github_release.json`,
    `release_assets/` (all 8 downloaded release assets),
    `test_audit_release_delivery_a25.txt`;
  - `stale_bundle_release_gate.json` / `.txt` (clean `aa757c1c` gate replay
    with the stale p85 bundle);
  - `gates_a25/` (refreshed `release_gate`, `release_truth_gate`,
    `verify_p30_reference`, `wave5_no_placeholders`, `ctest`, UI check, p34
    test outputs and logs), `refresh_a25.log`;
  - `refreshed_gate_summary_a25.json` — machine-readable summary of all gate
    outputs and component/blocker lists;
  - `exact_commands_a25.json` — exact commands, cwd, exit codes, results,
    output sha256s, toolchain versions, candidate commits, original pins.
- Archived the refreshed 46-file evidence bundle at
  `analysis/release_gate/p95_agent25/refreshed_final/` with a nested
  `.gitattributes` (`refreshed_final/** -text !eol`) so the two CRLF-emitting
  tool outputs (`p29_verify.json`, `p30_reference_verify.json`) keep the exact
  bytes pinned by `evidence_manifest.json` (`file_count=44`) across checkouts.
- Local-only worktrees/commits (never pushed):
  `C:\dgps4-a25\work\wt_p95_a25` branch `a25_review_candidate` with review
  merge `aa757c1c` (parents `4bf6eace`, `d8d0a25f`) and TEMP refresh commit
  `6dfa0669` (55 files changed: refreshed `analysis/release_gate/final`);
  `C:\dgps4-a25\work\wt_stale_a25` detached at `aa757c1c`.
- No changes to `.agent/session.json`, board files, `bin/**`, owner branches
  or `main`.

## Verification

Environment: Windows RDP agent-25; Python 3.12.10; git 2.56.1.windows.2;
CMake 3.31.6; Ninja 1.13.2; `g++ 14.2.0` (MinGW-w64). Commands run from
`C:\dgps4-a25\work\wt_p95_a25` after TEMP local commit `6dfa0669` (dirty=false)
unless noted; full ledger in
`reports/evidence/p95/agent25/exact_commands_a25.json`.

| # | Command | Exit | Result |
|---|---------|------|--------|
| 1 | `python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis\release_gate\final --tree-label p95_4bf6eace_p93_d8d0a25f_agent25 --build-dir C:\dgps4-a25\work\build_p95_a25 --build-timeout 1800 --ctest-timeout 1200` | 0 | 44 evidence files + components.json + evidence_manifest.json; 6 PASS / 5 BLOCKED / 3 FAIL; build rc0 steps 658; ctest 198/198 |
| 2 | `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out ...\release_gate_refreshed.json` | 2 | **BLOCKED**; 18 blockers; 12 console PENDING; evidence_integrity PASS 44 files |
| 3 | `python tools\ci\release_truth_gate.py --root . --with-device-selftest --out ...\release_truth_gate_refreshed.json --md ...\release_truth_gate_refreshed.md` | 3 | PENDING truthful; 12/12 PENDING; 0 verified PASS; 0 truth errors; selftest 116/116 |
| 4 | `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...\verify_p30_reference_refreshed.json` | 0 | ok=True 37/37 checks, 0 errors |
| 5 | `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...\wave5_no_placeholders_refreshed.json` | 0 | PASS strict, 292 files, 0 findings |
| 6 | `ctest --test-dir C:\dgps4-a25\work\build_p95_a25 -C Release --output-on-failure` | 0 | 198/198 passed |
| 7 | `python tools\ui\build_recovered_ui_flow.py --check` | 1 | 3 UI golden/output sha256 mismatches |
| 8 | `python -m unittest tests.ps4.test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source` | 1 | committed `80db1c7b...` != current `7179a4b9...` |
| 9 | `python tools\ps4\p95\agent25\audit_release_delivery_a25.py --release-dir ...\rel_v21_a25 --release-json ...\rel_v21_a25_release.json --repo ...\wt_p95_a25 --out ...\audit_release_delivery_a25.json` (cwd `repo`) | 2 | BLOCKED / TRUTHFUL_BLOCKED; 51/60; 8 blockers, 1 warn |
| 10 | `python -m unittest tools.ps4.p95.agent25.test_audit_release_delivery_a25 -v` (cwd `repo`) | 0 | Ran 5 tests, OK |
| 11 | `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out ...\stale_bundle_release_gate_a25.json` (clean `wt_stale_a25` at `aa757c1c`) | 2 | BLOCKED; stale bundle accepted by evidence_integrity (36 files anchored); 15 blockers; 8 PASS / 5 BLOCKED / 1 FAIL |

Key evidence hashes (sha256): `components.json` refreshed
`1035e1c5fe11b0c3...` (50,629 B), `evidence_manifest.json`
`75dbc293d07a6bd8...` (7,214 B, `file_count=44`), refreshed
`release_gate_refreshed.json` 49,476 B (hash in ledger), audit JSON
`audit_release_delivery_a25.json` 25,510 B. Unit tests and audit tool source
are in `tools/ps4/p95/agent25/`; gate outputs and logs in
`reports/evidence/p95/agent25/`.

Limitations stated honestly: this RDP has no `C:\dgps4-cache\original`, so
original-game comparison relies on original-derived pins and committed p93
evidence, not a new local original run. The 2.78 GB gofile PKG was not
re-downloaded this season; payload facts come from the GitHub release assets
`package-report.json`, `live_release_verification_v21.json`,
`verify_p30_release_v21_artifact.json`, `SHA256SUMS.txt` after asset hash
verification. `release_gate.py`'s stale-bundle replay was run on the merged
review commit `aa757c1c`, which is local-only; nothing here was pushed except
this helper branch.

## Handoff / Next steps

1. **Harden `evidence_integrity` / release gate against stale bundles:** make
   it fail closed when bundle `components.json` `generated_utc` / tree label /
   candidate head does not match the tree being gated (today the stale p85
   bundle passes `evidence_integrity` with 36 anchored files), and land the
   refreshed bundle in the owner branch so `analysis/release_gate/final` is
   actually refreshed (fix p95 report lines 13-18/135-137/152-153 or deliver
   the refresh they claim).
2. **Fix merged-candidate host defects before rerunning gates:**
   strip the UTF-8 BOM from
   `analysis/parity/p89_live_capture_a34/run_config.json`; regenerate the 3
   stale UI outputs (`analysis/ui/recovered_ui_flow.json`,
   `analysis/ui/widget_assets_map.json`, `tests/ui/goldens/screen_trees.json`);
   refresh the p34 PS4 build evidence source hash for
   `src/render/software_backend.cpp` (`7179a4b9...`); fix
   `tools/parity/p16_agent38_emit.py` `build_search_flow` `KeyError: 'coins'`
   and the 4 parity-harness test failures; refresh or reconcile the
   `placeholder-gate` stale baseline; fix the 3 p29-owned stale doc anchors
   (`release_signoff.md:57/:78`, `runtime_constraints.md:10`); add root
   `RELEASE_NOTES.md`; add the missing `console-commands-check` /
   `simulate-fatal` tokens in `src/ps4_app/ps4_entry.cpp`; fix the host smoke
   `dg_runtime did not write the requested trace file` and the p89
   `ORIGINAL_PARITY_GAP` (port replays/screenshots vs 3 original goldens).
   Also fix `doc_claim_audit_agent8.py`'s overbroad `WAVE5_NOT_ON_TREE`
   message (only `RELEASE_NOTES.md` was missing).
3. **Republish with real provenance:** build/package from the declared source
   with a tag that is an ancestor of the candidate and a self-contained
   `reproduce.sh` (replace 636 `dgps4-a30` refs and 313 external build inputs),
   include `p87.md`/`p95.md`/gate files, and publish the final-runtime PKG;
   current tag `35e15dee` cannot rebuild `5ad3c14a` (294-file `src/` diff) and
   is not an ancestor of `4bf6eace`. Fix the misnamed
   `build-info.txt` `pkg_report_sha256` key (holds PKG sha, not report sha).
4. **Console verification is mandatory:** run a real PS4 console test of the
   final package for all 12 sign-off gates and specifically re-test the
   user's crash; never flip console gates to PASS without device evidence.
   Currently 12/12 PENDING and the crash fix is host/payload-verified only.
5. **Decide OpenH264/movie playback:** published ELF `a1b86d9f` has OpenH264
   OFF (no `WelsCreateDecoder`, no AAC hook); embed an OPENH264=ON rebuild or
   explicitly scope out video, then update release notes/audit pins.
6. **Re-audit after republish:** rerun
   `tools/ps4/p95/agent25/audit_release_delivery_a25.py` on the new release
   assets; target is exit 0 (`PASS`), which cannot happen until tag
   provenance, console evidence and publication checks are real. Re-run
   `release_gate.py` on the integrated tree; target exit 0 (`RELEASE_READY`)
   only after all blockers close.
