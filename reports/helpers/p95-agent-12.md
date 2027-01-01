# p95 - agent-12 helper: acceptance/signoff truth audit, artifact ledger & crash-closure reconciliation

## Summary

Helper slice (non-overlapping with the full-refresh reruns by other p95
helpers): an independent, fail-closed acceptance/signoff truth audit of the
p95 owner tip and of the p95+p93 merged candidate, using real live gate
reruns, a fresh clean host build+CTest, p34 Python tests, tag ancestry, and a
crash-closure artifact ledger. Audit tool:
`tools/ps4/p95/agent12/verify_p95_signoff_evidence.py` (schema
`dgps4.p95.agent12.signoff-audit.v1`; 27 checks = 14 truthfulness T01-T14, 3
advisory V01-V03, 10 acceptance A01-A10; exit 0 only when truthful and
release-ready, exit 3 on truthfulness findings, exit 2 on acceptance blockers,
exit 4 on input error).

Audited trees:

- Owner tip `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
  ("refreshed final evidence bundle from candidate 4bf6eace ... + canonical PKG
  c1d9a22a crash-fix/boot-slice evidence").
- Merged candidate `2cf1f27599c7115260851086d80089120f0a6470` = `2c594d42` +
  p93 final `d8d0a25f634d0058f6997891dc3a73ffde1f6945` (local scratch merge;
  only `.gitattributes` conflict resolved as union; both commits are
  ancestors).

**Truthful verdict on both trees: BLOCKED / NOT RELEASE_READY.**
`truthfulness=INCONSISTENT` (5 findings), `acceptance=BLOCKED` (10 blockers on
`2c594d42`, 8 on `2cf1f275`), **0/12 console gates PASS** (12 PENDING, no
physical PS4 hardware evidence), crash closure
**`HOST_FIX_VERIFIED_CONSOLE_PENDING`**. The committed refreshed bundle itself
is genuine and internally consistent (T03-T08 all pass: 44/44 manifest hashes,
19/19 blocker multiset match against the live gate, 29-step 2027-01-01T01:17:33Z
refresh on `4bf6eace`), but the owner report/signoff docs still carry five
stale/incorrect claims and the release-ready preconditions remain unmet.

## Findings

### 1. Owner tip `2c594d42`: refreshed bundle is real and consistent (supersedes prior stale-bundle audit)

`git diff --name-status 4bf6eace 2c594d42` touches only
`analysis/release_gate/final/**` and four new `analysis/release_gate/p95_owner/`
files. `reports/tasks/p95.md` (blob `1526d5f8`, 9,759 B) and
`docs/ps4/release_signoff.md` (blob `00cdbdce`, 14,840 B) are unchanged since
`4bf6eace`.

What is now verified on `2c594d42` (live rerun + audit T03-T09 pass):

- `analysis/release_gate/final/` contains 44 evidence files anchored by
  `evidence_manifest.json` (sha256 `f18c29ee...`): 44/44 file sha256 match,
  `file_count=44`; live gate reports `evidence_integrity PASS - evidence hashes
  verified (44 file(s), anchored=True)`. All 27 bundle JSON files parse with no
  BOM errors.
- `components.json` (sha256 `4fda8ec0...`) generated `2027-01-01T01:17:33Z`,
  `candidate_tree={head: 4bf6eace09bed2e67c4a5e47717a58f98bb63a49, branch:
  agent-2/p95}`; 13 components, 19 blocker entries. `refresh_run_agent4.json`
  (sha256 `42ac4b9c...`) records 29 steps on clean `4bf6eace`: `host_build`
  rc=0 658 steps (794.125 s), ctest 198/198 rc=0, `p34_python_tests` 46/47
  rc=1, `release_truth_gate` rc=3, `wave5_no_placeholders` rc=0 PASS
  0 findings/292 files, `p30_reference_verify` rc=0 37/37, `verify_p29` rc=1,
  `verify_p31` rc=2 (`p31_added_tests` timeout 300 s), `parity_gate` rc=1,
  `release_gate` rc=2.
- Live `release_gate.py --root . --evidence-dir analysis/release_gate/final` on
  clean detached `2c594d42` (rc=2, BLOCKED): 19 blockers, 14 components =
  5 PASS (`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`,
  `signoff_truth`, `release_pipeline`) / 4 FAIL (`host_build_tests`,
  `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`) / 5 BLOCKED
  (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`,
  `docs_claims`); console gates `pass=0 pending=12 fail=0 record_complete=False`.
  The committed 19 blockers match the live gate's 19 blockers one-for-one after
  stripping the `[component]` prefix (`blockers_multiset_equal=True`,
  `component_status_equal=True`).
- Live `release_truth_gate.py --with-device-selftest` rc=3, status `pending`,
  12/12 PENDING, 0 truth errors (`truth_error_count=0`, `verified_passes=0`),
  matches committed `truth_gate.json`.
- Live `check_wave5_no_placeholders.py --strict` rc=0 PASS, 0 findings, 0
  rules triggered, 292 files scanned; live `verify_p30_release.py
  --reference-dir analysis/bundle_v2` rc=0 PASS reference 37/37. Both match the
  committed bundle.

### 2. Five truthfulness findings on owner report/signoff docs (T10-T14)

1. **T10 - stale top-level `final_verdict.json` while docs claim it was
   refreshed.** `reports/tasks/p95.md` Changes says
   "`analysis/release_gate/final_verdict.json` refreshed from the exact release
   gate run", and `docs/ps4/release_signoff.md` line 33 links
   `analysis/release_gate/final_verdict.json` as "(p95 refreshed run;
   15-blocker closure table and exact commands in reports/tasks/p95.md)".
   The committed top-level `analysis/release_gate/final_verdict.json` is still
   the **p85** verdict: sha256
   `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, schema
   `dgps4.p85.release-gate-verdict.v1`, generated `2026-12-30T15:41:38Z`, tree
   head `df88f5dd0d5d...` / branch `agent-2/p85`, 15 blockers. It is stale
   relative to the refreshed bundle (generated `2027-01-01T01:17:33Z`, 19
   blockers).
2. **T11 - promised gate-results section absent.** `p95.md` Verification says
   "Exact final gate commands/exit codes and refreshed blocker list are
   appended in the gate-results section below after the clean-tree refresh
   completes." The report has only headings Summary, Findings, Changes,
   Verification, Handoff / Next steps (9,759 B, 168 lines); there is no
   gate-results heading, no gate command/exit-code block, and no 15-blocker
   closure table.
3. **T12 - wrong crash ELF attribution.** `p95.md` crash root cause #3 states
   the interim embedded ELF was `be81fbd2...`. The interim `6c411665` package
   ELF is **`d6942f9a...`** (7,950,664 B, `C:/Program Files/Git/app0/assets/shaders`
   at `0x4d892b`, per `work/meta_a30/interim_full_evidence.json` and p93
   closure evidence). `be81fbd2...` belongs to the withdrawn a50 upload
   `14681c9e...` (`https://gofile.io/d/3riUYlij`). `p95.md` never mentions
   `d6942f9a`.
4. **T13 - stale p93 publication claim.** `p95.md` Open blockers says
   "GitHub release/tag and `reports/tasks/p93.md` publication not confirmed."
   p93 is DONE on `origin/agent-51/p93` @ `d8d0a25f`, which contains
   `reports/tasks/p93.md` (17,757 B, sha256 `e873096f...`), and tag
   `ps4-fake-pkg-v2.1` resolves locally to `35e15dee...`. `d8d0a25f` is not an
   ancestor of `2c594d42` (it only becomes an ancestor in the merged
   candidate).
5. **T14 - release_signoff pointer to absent closure table.** Line 34-35 of
   `release_signoff.md` points to `reports/tasks/p95.md` for the "15-blocker
   closure table and exact commands"; `p95.md` has neither a `B01`-style
   closure table nor gate exit codes.

Additional non-truthfulness advisories (V01-V03) on `p95_owner` and refresh
hygiene:

- V01: `analysis/release_gate/p95_owner/README.md` file table lists
  `official_verify.log` (194 B, sha256 `badab157...`) but that file is not
  committed in the directory (4 files exist: README.md, official_verify.json,
  bootslice_positive.json, bootslice_negative.txt).
- V02: `analysis/release_gate/p95_owner/bootslice_positive.json` is not JSON;
  it is 362 B of `key=value` text (`ok=true ...`) despite the `.json` suffix.
- V03: the refresh run left `?? analysis/release_gate/final.refresh_staging/`
  untracked in the repo (`post_run_git_status_porcelain_count=1`), and the
  committed `truth_gate.json` therefore records `tree.dirty=true`.

`analysis/release_gate/p95_owner/official_verify.json` (sha256 `b9141771...`)
is internally sound: 63/63 checks pass, observed bytes 2,784,952,320 and sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`; payload
records 3/3 boot pins, 7/7 shaders, 3x uniform720 manifest `370f53cf...`
(292,017 B), eboot `38ff5b9e...` (6,904,240 B) with clean `/app0/assets/shaders`
token and 0 `C:/Program Files/Git` shader tokens, 422 files / 321 extras.

### 3. Merged candidate `2cf1f275` (= `2c594d42` + p93 final `d8d0a25f`)

- p93 final is integrated: `d8d0a25f` is an ancestor of `2cf1f275`,
  `reports/tasks/p93.md` exists (17,757 B).
- Owner tip `2c594d42` still carried stale p93 evidence: its
  `reports/evidence/p93/release_metadata/release-manifest.json` pinned
  withdrawn split package `50899a05d768...` (2,578,644,992 B), ELF
  `be81fbd2...`, eboot `d79edd0e...`, and its
  `verify_p30_release_v21_artifact.json` was the old 161/161 split-artifact
  result. The merge replaces those with canonical evidence: package
  `c1d9a22a...` (2,784,952,320 B), ELF `a1b86d9f...`, eboot `38ff5b9e...`,
  `SHA256SUMS.txt` sha256 `ff70bcb4...` (646 B, contains canonical package
  sha256, no `50899a05`), `release-manifest.json` sha256 `73240031...`,
  `build-info.txt` sha256 `2f973fc0...`, and
  `verify_p30_release_v21_artifact.json` `ok=true mode=release counts=160/160`.
- Live gate rerun on `2cf1f275` (as-pushed bundle): rc=2 BLOCKED, 19 blockers,
  same 5 PASS / 4 FAIL / 5 BLOCKED components as owner tip (the bundle is
  unchanged by the merge); truth gate rc=3 12/12 PENDING 0 errors; strict
  placeholders rc=0 PASS 0/292; p30 reference verify 37/37 rc=0.
- Audit on `2cf1f275`: 11/27 checks (vs 9/27 on owner tip; only acceptance
  A04 p93 integration and A05 canonical p93 evidence flip to pass), still 5
  findings, 3 advisories, 8 acceptance blockers (A01, A02, A03, A06, A07, A08,
  A09, A10).

### 4. Independent clean host build and tests on `2c594d42`

Clean detached worktree `C:\dgps4-a12\work\p95_2c59_wt`:

- `pwsh scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20
  -Generator Ninja -BuildDir C:\dgps4-a12\work\p95_agent12_build_2c59`:
  `BUILD_RC=0`, `100% tests passed, 0 tests failed out of 198` (37.14 s test
  time, 658 build steps). This independently confirms the bundle's 198/198.
- `python -m unittest discover -s tests/ps4 -p "test_p34_*.py"`:
  `Ran 47 tests ... FAILED (failures=1)` rc=1 -
  `test_source_hash_matches_current_source`: committed evidence source hash
  `80db1c7bc155...` != current `src/.../software_backend.cpp` hash
  `7179a4b9bd1e...`. This independently confirms the bundle's p34 Python
  46/47 FAIL.

### 5. Crash-closure table (interim `6c411665` vs canonical `c1d9a22a`)

Interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B,
sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
gofile `izfkEH6A`) vs canonical `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
`2ff15c6578807a96f54cb398f18ca41a`, gofile `mIkbc6ge`, mirrors `shdjU7So`,
`bIQhZEZ8`):

| # | Root cause | Interim 6c411665 | Canonical c1d9a22a | Status |
| --- | --- | --- | --- | --- |
| 1 | Missing `/app0` boot pins | 0/3 (`blueprint_probe.json` `f65d1295...` 119,926 B; `title.json` `f393fbe3...` 8,457 B; `video_inventory.json` `a706f8b9...` 491,557 B) | 3/3 present, same hashes | host-verified |
| 2 | Movie manifest policy | stale action-policy `1df0c144...` (165,744 B) | uniform720 `370f53cf...` (292,017 B, 85/85, 3 payload copies, pack_digest prefix `a670e088`) | host-verified; repo default still stale |
| 3 | ELF/eboot host shader path | ELF `d6942f9a...` (7,950,664 B) token @ `0x4d892b`; eboot `7922a2a2d695...` (6,372,928 B) | ELF `a1b86d9f...` (8,561,560 B) 0 host tokens, 1 NUL-clean `/app0/assets/shaders` @ `0x5459b5`; eboot `38ff5b9e...` (6,904,240 B) | host-verified; OpenH264=OFF residual |
| 4 | Host boot slice | exit 1 `AssetMissing: missing asset: Boot.umap`, tick 1, trace `8aa089cfd8f274bd` | exit 0 `reached_title=true`, ticks 2482, trace `f476557f2ade1144`, assets 12/12; minus-3-pins control reproduces interim error/trace | host-verified |
| 5 | Physical PS4 console boot/crash re-test | not console-tested | **PENDING - no console hardware run; 0/12 console gates PASS** | PENDING |

Final crash closure: **`HOST_FIX_VERIFIED_CONSOLE_PENDING`**. Canonical
residual gaps: ELF `a1b86d9f` is `DG_VIDEO_ENABLE_OPENH264=OFF` (no
`WelsCreateDecoder`; PS4 movie decode not functional); p16 delta `7fbce423`
absent from build source `5ad3c14a`; unpublished a19 successors
`515bfc8f`/`9f39fd06` and `961a4c82`/`881542f9` have no release metadata and
the ON hook still has no PS4 app playback callsites/AAC handling; canonical
payload data matches `5ad3c14a`/tag tree data, not p95 tip pins.

### 6. Published tag provenance and default manifest (acceptance blockers A06/A09)

- Tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2`.
  Declared source `5ad3c14a` resolves to
  `5ad3c14af19980e608cbaf7f840f82773c52d967`. Live check:
  `source_is_ancestor_of_tag=False`, merge-base
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`; tag tree 1,588 files vs source
  tree 2,821; `git diff --shortstat 5ad3c14a ps4-fake-pkg-v2.1` = 1,512 files
  changed, +19,824 / -1,795,203; `tools/ps4/release_gate/release_gate.py` is
  absent from the tag tree. The tag cannot rebuild the shipped artifact.
- Repo default `analysis/video/prepared_movies_manifest.json` is still stale
  `1df0c144...` (165,744 B) in `2c594d42` and `2cf1f275`; canonical uniform720
  `370f53cf...` (292,017 B) exists only in the package payload/override. A
  rebuild from repo defaults re-embeds the interim crash-class manifest.

### 7. Prior audit context (kept for the record)

- Prior season fresh refresh on p95 lineage `110606d3`: outputs were
  truthfulness-consistent, 43-file bundle, gate rc=2 BLOCKED 19 blockers,
  ctest 198/198, strict placeholders 0/292.
- Prior audit of `4bf6eace`: committed bundle was still stale p85 (generated
  2026-12-30T15:41:38Z); that specific finding is now closed by `2c594d42`
  committed refreshed bundle, but the top-level `final_verdict.json` copy and
  report claims were not updated, which is why owner docs remain INCONSISTENT.

## Changes

- Added `tools/ps4/p95/agent12/verify_p95_signoff_evidence.py` (fail-closed
  audit tool: T01-T14 truthfulness, V01-V03 advisory, A01-A10 acceptance;
  `--json-out`, `--verbose`, negative-control friendly).
- Added `reports/evidence/p95/agent12/`:
  `crash_closure_ledger.json`, `artifact_ledger.json`,
  `gate_owner_2c594d42.json`, `gate_merge_2cf1f275.json`,
  `audit_owner_2c594d42.json`, `audit_merge_2cf1f275.json`,
  `audit_negctl_fake_pass_gate.json`,
  `p30_v21_canonical_verify_agent12.json`, `README.md`.
- Added this report `reports/helpers/p95-agent-12.md`.

## Verification

All commands run from `C:\dgps4-a12\repo` / worktrees noted; exit codes and
sha256 recorded from actual outputs.

1. Worktrees: `git worktree add --detach C:\dgps4-a12\work\p95_2c59_wt 2c594d42`;
   merged tree `C:\dgps4-a12\work\p95_merge_2c59_d8d0_wt` = `2c594d42` +
   `d8d0a25f` with union `.gitattributes`, commit
   `2cf1f27599c7115260851086d80089120f0a6470` (`git merge-base --is-ancestor
   2c594d42 HEAD` = 0, `--is-ancestor d8d0a25f HEAD` = 0).
2. Live gates on clean `2c594d42` (rc in parentheses):
   - `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir
     analysis/release_gate/final --json-out
     C:\dgps4-a12\work\p95_agent12_owner_gate.json` -> `RELEASE GATE VERDICT:
     BLOCKED (exit 2)`, 19 blockers, 0/12 console PASS (rc=2); saved JSON
     sha256 `63155ab2...`.
   - `python tools/ci/release_truth_gate.py --root . --with-device-selftest
     --out ...` -> rc=3, 12 PENDING, 0 truth errors; saved JSON sha256
     `debc1090...`.
   - `python tools/ci/check_wave5_no_placeholders.py --root . --strict
     --json-out ...` -> `Summary: status=PASS ... findings=0 ...
     files_scanned=292 strict=True`, `RESULT: PASS` (rc=0).
   - `python tools/ps4/release_gate/verify_p30_release.py --reference-dir
     analysis/bundle_v2 --json-out ...` -> `PASS mode=reference checks=37/37`
     (rc=0).
3. Same four gates on merged `2cf1f275`: rc=2 BLOCKED 19 blockers (saved JSON
   sha256 `7a0a2516...`), truth rc=3 (`4bacab19...`), placeholders rc=0 PASS
   0/292, p30 reference 37/37 rc=0 (`2cdc5447...`).
4. Audit tool:
   - `python tools/ps4/p95/agent12/verify_p95_signoff_evidence.py
     --repo-root C:\dgps4-a12\work\p95_2c59_wt --label owner-2c594d42 ...`
     -> `overall=INCONSISTENT_BLOCKED truthfulness=INCONSISTENT
     acceptance=BLOCKED release_ready=False`, checks 9/27, findings=5,
     advisories=3, blockers=10 (rc=3); committed evidence sha256
     `5b0f9eed1d9710c0531cd17545544c8215e41473e568e91347d4f6e746ce314a`.
   - Same tool `--repo-root C:\dgps4-a12\work\p95_merge_2c59_d8d0_wt --label
     merge-2cf1f275 ...` -> `INCONSISTENT_BLOCKED`, checks 11/27, findings=5,
     advisories=3, blockers=8 (rc=3); committed evidence sha256
     `26db7e090bbd16f937dd360282e7c33f1e3b251cef318dc0a4ae2ffcaec86a20`.
   - Negative control: gate JSON with verdict forced to `RELEASE_READY` /
     exit 0 / release_ready true while 12 console gates PENDING -> T01 finding
     (plus expected findings/blockers), 6 findings, 9 blockers, rc=3;
     evidence `audit_negctl_fake_pass_gate.json` committed sha256
     `d441ce2dbabf9babbf0f17e7df2f1501bf47c939f9fdfef74e21827864150c98`.
5. Clean host build/tests on `2c594d42`: `pwsh -NoProfile -ExecutionPolicy
   Bypass -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20
   -Generator Ninja -BuildDir C:\dgps4-a12\work\p95_agent12_build_2c59` ->
   `BUILD_RC=0`, `100% tests passed, 0 tests failed out of 198` (log sha256
   `97a3ab92...`); `python -m unittest discover -s tests/ps4 -p
   "test_p34_*.py"` -> `Ran 47 tests ... FAILED (failures=1)`, rc=1
   (`80db1c7b...` != `7179a4b9...`).
6. Tag ancestry: `git merge-base --is-ancestor 5ad3c14a
   ps4-fake-pkg-v2.1` -> rc=1; `git merge-base 5ad3c14a ps4-fake-pkg-v2.1`
   -> `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`.
7. Independent single-file verifier (prior-season local PKG run, copied in
   evidence): `python tools/ps4/release_gate/verify_p30_release.py
   --release-dir ... --reference-dir analysis/bundle_v2 --full-pkg ...
   --expected-sha256 c1d9a22a... --json-out
   C:\dgps4-a12\work\p30_agent12_v21_verify.json` -> `PASS mode=release
   checks=160/160 failed=0 errors=0 warnings=0` (rc=0), saved JSON
   `reports/evidence/p95/agent12/p30_v21_canonical_verify_agent12.json`
   committed sha256
   `d89a42d236667e4f4e49d3bf0a90aa160aaab074fa549b97e9c96a43e3048bd1`.
   The canonical 2.78 GB PKG is not on this host's disk now, so
   fresh-download/extract facts are owner/peer evidence
   (`analysis/release_gate/p95_owner/official_verify.json`, 63/63 PASS).

## Handoff / Next steps

1. **Owner agent-2 (truthfulness fixes, required before merge):**
   replace `analysis/release_gate/final_verdict.json` with the live gate
   verdict of the refreshed bundle (19 blockers, exit 2, 0/12 console) or
   remove the refreshed-verdict reference from `p95.md` and
   `release_signoff.md`; append the real Gate results section (exact commands,
   exit codes 2/3, 19-blocker list, 15-blocker closure table) to
   `reports/tasks/p95.md` or delete the promise and the signoff pointer; fix
   crash root cause #3 to interim ELF `d6942f9a...` (`be81fbd2...` is the
   withdrawn a50 `14681c9e` upload); update the stale "p93 publication not
   confirmed" sentence.
2. **Owner agent-2:** merge p93 final `d8d0a25f` (verified here: brings
   `reports/tasks/p93.md` 17,757 B and canonical
   `c1d9a22a`/`a1b86d9f`/`38ff5b9e` release metadata with 160/160 artifact
   verify, replacing owner-tip stale withdrawn `50899a05`/`be81fbd2` 161/161
   evidence). Re-run the gate on the merged tree after replacing the stale
   bundle (the current merged gate still reads the unchanged owner bundle).
3. Commit the canonical uniform720 manifest `370f53cf...` (292,017 B) as
   `analysis/video/prepared_movies_manifest.json` (repo default is stale
   `1df0c144...` in every audited tree; default rebuilds re-embed the interim
   crash-class manifest).
4. Re-cut tag `ps4-fake-pkg-v2.1` on a tree that is a descendant of the
   declared build source (tag `35e15dee` is not; merge-base `a8fc9f2a`, tag
   1,588 files vs source 2,821, `release_gate.py` absent from tag), rebuild and
   republish from clean source with in-tree manifest, and decide OpenH264 ON
   vs documented descope (canonical ELF is OFF; a19 successors remain
   unpublished/no-metadata/no-AAC-wiring).
5. Fix host failures blocking the gate: p34 committed source hash pin
   `80db1c7b...` vs current `7179a4b9...` (46/47), `validate_repo.py --quick`
   6 unexpected failures (json-files BOM, asset-pipeline-gate/unittest,
   ui-recovery-validate, parity-harness-tests, placeholder-gate),
   verify_p29 FAIL, verify_p31 timeout (`p31_added_tests` 300 s), parity
   `ORIGINAL_PARITY_GAP`, p28 console-command tokens, docs_claims gaps; and
   fix the refresh tool hardcoding `release_artifacts`/`p30_release` BLOCKED
   (peer finding agent-14/agent-40).
6. Physical PS4 console test of the final artifact is mandatory before
   RELEASE_READY: 0/12 console gates PASS, crash closure is host-only
   (`HOST_FIX_VERIFIED_CONSOLE_PENDING`). Do not claim the user's PS4 crash is
   fixed on hardware until a console boot/crash re-test of the final package
   passes and truth gate reports 12/12 verified PASS with exit 0 gate.
7. Minor `p95_owner`/refresh hygiene: commit `official_verify.log` or drop its
   table row, rename/convert `bootslice_positive.json` to real JSON or `.txt`,
   and clean `analysis/release_gate/final.refresh_staging/` so the refresh run
   does not record a dirty tree.
