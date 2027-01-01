# p95 — agent-16 helper: independent final-gate rerun, release/artifact audit, original-media comparison, provenance audit and crash-fix/boot-slice verification

Task: p95 (P95-xx helper slice) · Agent: 16 · Branch: `agent-16/help-p95` · Date: 2027-01-01

## Summary

**Truthful verdict: BLOCKED / NOT RELEASE_READY.** No exact final-gate run exits 0; the final
gate on candidate `4bf6eace` exits 2 with 18 blockers, PS4 console sign-off is 0/12 PASS
(12 PENDING), and the owner tip `2c594d42` committed bundle still carries the stale p85
`final_verdict.json` (`8f615b4d`, 2026-12-30T15:41:38Z, 15 blockers) next to a refreshed
`components.json` (2027-01-01T01:17:33Z, 19 blockers).

What I independently verified on this RDP:

1. **Fresh full refresh + exact gate on candidate `4bf6eace`** (clean worktree
   `work/p95_a16_4bf`, host build rc=0 / 658 steps, **ctest 198/198 PASS**): `release_gate.py`
   **rc=2 BLOCKED, 18 blockers, 6 PASS / 3 FAIL / 5 BLOCKED** components + `evidence_integrity`
   PASS (44 files anchored); `release_truth_gate.py --with-device-selftest` **rc=3 PENDING
   12/12, 0 truth errors**; strict placeholder gate **PASS 0/292**; `verify_p30_release.py`
   reference **PASS 37/37**.
2. **Owner tip `2c594d42` committed-bundle audit**: exact gates reproduce `BLOCKED` (my rerun
   of the committed bundle gives 19 blockers; the 19th is `p31_hardware_attempt` FAIL because
   the owner ran `--p31-full-tests` and the p31 added tests timed out at 300 s; my default
   `--skip-tests` run is **PASS `VERIFIED_TRUTHFUL`**, 12 PENDING gates). All other 12
   gate-listed components match. The committed `analysis/release_gate/final_verdict.json` is
   still the p85 blob and `reports/tasks/p95.md` (9,759 B, sha256 `a4d20011…`) is unchanged
   and still says publication is not confirmed, while the v2.1 GitHub release exists.
3. **Canonical PKG `c1d9a22a…` fresh local verification**: downloaded from agent-30 to this
   RDP, hash `2,784,952,320 B` sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`;
   the 108-check fail-closed verifier (unchanged blob from `agent-16/help-p93`) returns
   **PASS 108/108** (43.79 s). Host boot-slice on the extracted uroot reaches title in
   **2,482 ticks, trace `f476557f2ade1144`**, 12/12 assets; removing the 3 boot pins
   (`blueprint_probe.json`, `title.json`, `video_inventory.json`) reproduces
   **AssetMissing: missing asset: Boot.umap, 1 tick, trace `8aa089cfd8f274bd`**.
   This is host-side crash-fix closure only; **PS4 console re-test is still PENDING**.
4. **GitHub release `ps4-fake-pkg-v2.1` audit**: local release audit **PASS 140/140** with
   **10/10 negative controls caught**. **Provenance audit 36/36 factual checks with 11 open
   gaps**: tag `35e15dee` is NOT a descendant of its declared `source_commit` `5ad3c14a`
   (merge-base `a8fc9f2a`; 1,588 vs 2,821 files), tracked movie manifest is still the stale
   `1df0c144` blob vs the shipped `370f53cf` uniform720 manifest, `reproduce.sh` hard-codes
   `dgps4-a30` paths (636 refs), `build-info.txt` `pkg_report_sha256` equals the PKG sha not
   the report sha, and origin/main `eb38eb2d` contains none of the candidate commits.
5. **Original-game media comparison 28/28 PASS**: 85/85 original pak/extracted movies
   (484,012,981 B, exe `9c657b78…`, pak `5ce71aed…`) match the uniform720 manifest inputs;
   85/85 outputs are 1280×720 (118,386,369 B, pack digest `a670e088…`); payload copies of the
   manifest, 3 boot pins and clean eboot `38ff5b9e…` match.
6. **Canonical ELF static check**: `a1b86d9f…` (8,561,560 B) has the clean shader literal
   `/app0/assets/shaders` at `0x5459b5` and zero `C:/Program Files/Git` strings, but
   `WelsCreateDecoder`/`ISVCDecoder` strings are absent (OpenH264 remains **OFF**;
   `DG_VIDEO_ENABLE_OPENH264` ×2, `ps4OpenH264HookCompiled` ×1).
7. **15-blocker p85 closure (my classification): 5 CLOSED / 6 PARTIAL / 4 OPEN** — table in
   F6. `no_placeholder` is closed; console hardware, p30 merge to main, parity-vs-original
   and the open gap register keep the release blocked.

## Findings

### F1. Exact final gates — owner tip `2c594d42` vs fresh `4bf6eace` refresh

Owner tip `2c594d42` committed bundle (`analysis/release_gate/final/`): rerunning
`release_gate.py --evidence-dir analysis/release_gate/final --json-out …` yields
**rc=2, BLOCKED, 19 blockers, console 0/12 PASS / 12 PENDING**. Committed
`components.json` sha256 `4fda8ec0…` (generated 2027-01-01T01:17:33Z) shows 13 components:
5 PASS / 3 FAIL / 5 BLOCKED; `evidence_integrity` PASS (44 files).

My fresh refresh on clean `4bf6eace` (`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`
with `--run-gate`, default p31 skip-tests; output staged in
`work/p95_a16_4bf/analysis/release_gate/p95_agent16_final/`, generated 2027-01-01T02:08:54Z):
**exit 2, BLOCKED, 18 blockers, 0/12 console PASS, evidence_integrity PASS (44 files)**.

| Component | Owner 2c594d42 | a16 fresh 4bf6eace | Key evidence (a16) |
|---|---|---|---|
| evidence_integrity | PASS (separate) | PASS | 44 files, anchored |
| host_build_tests | FAIL | FAIL | build rc0 steps=658; ctest 198/198; p34 python 46/47; validate_repo --quick 27 PASS/8 FAIL/10 SKIP |
| release_artifacts | BLOCKED | BLOCKED | 0/12 console PASS; no live re-download inside refresh |
| parity_original | BLOCKED | BLOCKED | parity gate rc1, 3 original + 6 synthetic entries, host_smoke_ok=false; p89 ORIGINAL_PARITY_GAP |
| no_placeholder | PASS | PASS | strict 0 findings/292 files |
| device_evaluator_machinery | PASS | PASS | selftest 116/116; agent16 negatives 44/44; release_gate selftest rc0 |
| signoff_truth | PASS | PASS | truth gate rc3 PENDING 12/12, 0 truth errors, static markers full/covered |
| release_pipeline | PASS | PASS | preflight 5 files; bundle_reference rc0; p30 ref ok |
| p28_runtime | BLOCKED | BLOCKED | 5/6 checks ok; only `entry_has_console_command_support` false (see F2) |
| p29_device_markers | FAIL | FAIL | `verify_p29.py --ref HEAD` rc1, summary PASS 5 / FAIL 1 |
| p30_release | BLOCKED | BLOCKED | local reference verify 37/37 rc0; published final-runtime artifact not re-verified in refresh |
| p31_hardware_attempt | FAIL | PASS | owner `--p31-full-tests`: p31 added test timeout 300 s → rc2 FAILED; a16 default `--skip-tests`: rc0 VERIFIED_TRUTHFUL, 12 PENDING gates, 0 errors |
| p34_performance | FAIL | FAIL | p34_compare hash_match=True (c36220d8… both); p34 python 46/47; console FPS/memory PENDING |
| docs_claims | BLOCKED | BLOCKED | doc_audit_agent8 rc0, 7/8 checks true, `wave5_deliverables_merged_on_tree=false`; 6 blockers |

Blockers in the fresh a16 run (18): host_build_tests 2, release_artifacts 2, parity_original 2,
p28_runtime 1, p29_device_markers 1, p30_release 3, p34_performance 1, docs_claims 6.

Host test details:
- Fresh Release build in `work/p95_a16_build`: rc=0, 658 steps; ctest `100% tests passed,
  0 tests failed out of 198`.
- `p34` python tests: `Ran 47 tests, failures=1` —
  `test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`
  (`AssertionError: '80db1c7b…' != '7179a4b9…'`).
- `validate_repo.py --quick`: 45 total, 27 PASS, 8 FAIL, 10 SKIP (727 s). Failures:
  `json-files` (1 JSON error), `asset-pipeline-gate`, `asset-pipeline-unittest`,
  `repo-hygiene-tests`, `repo-hygiene-audit`, `ui-recovery-validate` (screen_trees golden hash
  mismatch `cf3ce81b…` vs `abe9336b…`), `parity-harness-tests`, `placeholder-gate`. The gate
  classifies 6 of these as unexpected failures (`json-files`, `asset-pipeline-gate`,
  `asset-pipeline-unittest`, `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`).

Other gate outputs (fresh a16 refresh):
- `release_truth_gate.py --root . --with-device-selftest`: rc=3, `PENDING: 12 gate(s)
  documented PENDING, 0 verified PASS`, `truth_errors=0`, `static_marker_all_full=True`,
  `static_marker_all_covered=True`.
- `check_wave5_no_placeholders.py --strict --root .`: rc=0 PASS, findings=0 blockers=0
  warnings=0 rules=0 files=292.
- `verify_p30_release.py --reference-dir analysis/bundle_v2`: rc=0, 37/37.
- `verify_p29.py --ref HEAD`: rc1, PASS 5 / FAIL 1.
- `p28_runtime`: `runtime_engine.h/.cpp` present, `ps4_entry.cpp` references `RuntimeEngine`,
  binds telemetry, host tests present, `docs/ps4/runtime_entry_v2.md` 14,105 B with all 9
  states. Only `entry_has_console_command_support` fails because the audit looks for the
  literal CLI tokens `console-commands-check`/`simulate-fatal` in `ps4_entry.cpp`, while the
  file actually contains `options.console_commands_check` (line 331) and
  `options.simulate_fatal` (line 378, flips to `--simulate-fatal` in a log string). This is a
  token-spelling false negative in the audit check (agent-45 reported the same); the separate
  agent16 entry audit is absent so p28 remains BLOCKED regardless.
- `parity_original`: parity tool + manifest present (`entries=9`: 3 original, 6 synthetic
  unit vectors); gate rc1 `pass=false coverage_ok=true require_original=true host_smoke_ok=false`;
  `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`: 2 port replays
  (60 records each), 3 source=original goldens, exact-profile diffs 0/6 pass, runtime-profile
  diffs 0/6 pass, semantic matches 0/6, port screenshots 0 vs original 66.
- `docs_claims`: 6 blockers — 0/12 console PASS; `WAVE5_NOT_ON_TREE`; `OPEN_GAPS_ON_MAIN`
  (66 placeholder/unknown items, 11 partial subsystems per `analysis/release_gaps.json`
  generated 2026-12-29T19:15:10Z, base-commit distance 285); `HARDWARE_PENDING` (12);
  original-vs-port parity unmet; `wave5_deliverables_merged_on_tree=false`.
  **Nuance:** the `WAVE5_NOT_ON_TREE` blocker text says no p*.md reports / runtime_entry_v2 /
  RELEASE_NOTES / evidence are present, but the actual failing condition (doc_claim_audit_agent8
  line 964) is only that tracked `RELEASE_NOTES.md` is absent: 53 `reports/tasks/p*.md`
  reports and `docs/ps4/runtime_entry_v2.md` are present on `4bf6eace`. The blocker wording is
  inaccurate; the check is still fail-closed on the missing `RELEASE_NOTES.md`.

### F2. Owner tip `2c594d42` evidence hygiene (why the committed verdict cannot be signed off)

`work/p95_a16_ev/owner_tip_audit.json` (copied to evidence) records:

- `analysis/release_gate/final_verdict.json` on `2c594d42` = blob `8f615b4d954b8572…`, byte-identical
  to the p85-era file at `f32138b4` (last touched 2026-12-30T15:44:04Z): generated
  2026-12-30T15:41:38Z, tree `df88f5dd`, 15 p85 blockers, host_checks_passed unset. It was
  **not** regenerated by the 2c594d42 refresh (only `components.json` was committed, 13
  components / 19 blockers, generated 2027-01-01T01:17:33Z at tree `4bf6eace`).
- `reports/tasks/p95.md` is unchanged in 2c594d42 (sha256 `a4d20011…`, 9,759 B); it still
  states the GitHub release/tag and p93 publication are unconfirmed (v2.1 is published at
  tag `35e15dee`, prerelease, 8 assets).
- `docs/ps4/release_signoff.md` (sha256 `159693ab…`, 14,840 B) points at
  `analysis/release_gate/final_verdict.json` as the refreshed p95 run, which is stale.
- Owner bundled refresh was run with `--p31-full-tests`, and `verify_p31` test
  `test:p31_added_tests` timed out after 300 s → p31 FAIL and 19 blockers. The default
  refresh invocation (skip p31 tests) yields p31 PASS and 18 blockers; both are BLOCKED.
- `analysis/release_gate/final/components.json` and the fresh a16 `final_verdict.json` agree
  on every other component status and blocker text.

Origin/main `eb38eb2d` (fetched 2027-01-01) does not contain `4bf6eace`, `2c594d42`,
`5ad3c14a` or `d8d0a25f`, has no `tools/ps4/release_gate/`, no `reports/tasks/p28.md`,
`p30.md` or `p95.md`, and its `docs/ps4/release_signoff.md` is the older 5,358 B blob
`90950afc…` (candidate: 14,840 B `159693ab…`); `analysis/release_gaps.json` is identical
(`d49d1d5cb1fc`, 74,360 B). The final candidate is branch-local, not merged to main.

### F3. Canonical PKG `c1d9a22a…` and boot-slice verification

- Local copy (scp from agent-30): `work/p95_a16_local/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  **2,784,952,320 B**, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`.
- ELF `drunken_goddess.elf`: 8,561,560 B, sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`.
- Verifier `tools/ps4/p95/agent16/verify_final_v21_agent16.py` is the exact blob from
  `origin/agent-16/help-p93` (83,314 B, sha256
  `5e30bca83100e8c3575b714fe439f16aaa1d714889acd98b288ecbe35571f45f`); fresh run with
  PkgTool.Core.exe dir from agent-30, build-info/package-report from the release assets,
  expected extras catalog `25ae8640adf7931c305cdfe653cdc8d9b8649955e2ad19d3dac5be886fb70dee`:
  **PASS 108/108 checks, 0 failed, 43.79 s** (`canonical_c1d9a22a_verdict_fresh_local.json`,
  2027-01-01T02:05:00Z).
- Earlier agent-30 rerun at 2027-01-01T01:13:21Z was also PASS 108/108
  (`canonical_c1d9a22a_verdict_a30_0113z.json`). A later agent-30 rerun FAILed 75/108
  (`a30_rerun_disk_full_fail_75of108.json`) because agent-30's C: drive filled up during
  PkgTool extraction (extract rc≠0, no files extracted); the clean local rerun on a16 rules
  out a candidate regression.
- Boot slice (`work/p95_a16_local/dg_boot_slice_cli.exe --repo-root verify_work/extract/uroot
  --no-write-outputs --max-ticks 12000`), rc=0: `ok=true reached_title=true final_phase=title
  entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title ticks=2482
  trace_hash=f476557f2ade1144 assets_loaded=12/12 save_mode=memory error=`.
- Negative control: hardlink copy of uroot (419 files) minus the 3 boot pins
  (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`), rc=1: `ok=false reached_title=false
  final_phase=error ticks=1 trace_hash=8aa089cfd8f274bd assets_loaded=0/12
  error_code=AssetMissing error=AssetMissing: missing asset: Boot.umap`. This matches the
  interim `6c411665` crash trace and shows the 3 pins are load-bearing for host boot.
- Interim `6c411665` crash causes are confirmed fixed in the canonical payload (3 boot pins
  present, 3× uniform720 manifest `370f53cf…` instead of stale `1df0c144…`, clean eboot
  `38ff5b9e…` and clean shader path in ELF). **PS4 hardware execution of the fixed PKG is
  still PENDING (0/12 console gates).**
- Canonical ELF static facts (`elf_static.json`): bytes 8,561,560; `WelsCreateDecoder` 0,
  `ISVCDecoder` 0, `DG_VIDEO_ENABLE_OPENH264` 2, `ps4OpenH264HookCompiled` 1,
  `/app0/assets/shaders` 1 at 0x5459b5, `C:/Program Files/Git` 0, `ps4 gnm device:` 39,
  `gnm scene3d:` 0. OpenH264 decoding is **OFF** in `a1b86d9f`.
- Successor corrected PKGs from agent-19 on agent-45 (not published): `515bfc8f…` verifier
  **PASS 109/109** (ELF `9f39fd06…`, OpenH264 OFF) and `961a4c82…` **PASS 109/109** (ELF
  `881542f9…`, OpenH264 ON build). Both use the same extras catalog pin `25ae8640…`; neither
  is published on the GitHub release or console-tested. (Peer reports say the OpenH264-ON ELF
  has the hook but 0 app decode callsites and no AAC path; I did not independently re-check
  those callsites — only the verifier passes and hashes above.)

### F4. GitHub release `ps4-fake-pkg-v2.1` audit and git provenance gaps

- `audit_release_v21_agent16.py` on freshly downloaded assets (`work/p95_a16_release`):
  **PASS 140/140** checks; selftest **10/10 negative controls caught** (tampered SHA256SUMS,
  delivery sha, interim identity, stale ELF, etc.). Release: tag `ps4-fake-pkg-v2.1`, id
  504364633, prerelease true, 8 assets, tag commit `35e15dee`, declared `source_commit`
  `5ad3c14a`.
- `audit_provenance_agent16.py`: **36/36 factual checks PASS**, 11 open gaps:
  - `source_commit` `5ad3c14a` is not an ancestor of tag `35e15dee` (and vice versa);
    merge-base `a8fc9f2a`; tag tree 1,588 files vs source 2,821 files; `tools/ps4/release_gate/release_gate.py`
    and `reports/tasks/p87.md` exist at source but not in the tag tree.
  - `analysis/video/prepared_movies_manifest.json` in both tag and source trees is git blob
    `99087cb2…` = sha256 `1df0c14414401366…`, 165,744 B (stale action-policy manifest), not
    the shipped/embedded uniform720 manifest `370f53cf05afeefb…` (292,017 B). A clean rebuild
    from the tracked tree re-embeds the interim-defect manifest.
  - Release assets vs tag blobs: 5 byte-identical (`package-report.json` `acecfb6f…`,
    `release-manifest.json` `73240031…`, `build-info.txt` `2f973fc0…`, `reproduce.sh`
    `7f539d3a…`, `SHA256SUMS.txt` `ff70bcb4…`); 3 JSON uploads are CRLF while tag blobs are LF
    and are JSON-semantic equal (`final_delivery.json` `c0cc0e1b…` vs `4bdaa760…`,
    `live_release_verification_v21.json` `d3caf85c…` vs `aa60cfe6…`,
    `verify_p30_release_v21_artifact.json` `18245bd2…` vs `624cb67f…`).
  - `build-info.txt`: `pkg_report_sha256` holds the PKG sha `c1d9a22a…` (equal to `pkg_sha256`),
    not the `package-report.json` sha `acecfb6f…`; `extra_file_list_count=313` vs
    `extra_asset_file_count=321`.
  - `reproduce.sh` records `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`
    but depends on external host path `dgps4-a30` (636 occurrences).
  - p16 post-closure commit `7fbce423` (2027-01-01T00:30:24Z, "integrate p16 post-closure delta
    (b713d4ef) … U10 overflow fix per exe 0x144e08170 …") is **not** an ancestor of
    `5ad3c14a`, `4bf6eace`, `2c594d42` or tag `35e15dee` (its `reports/tasks/p16.md` exists
    in those trees, but the fix commit content is merged only on a19's branch).

### F5. Original media comparison (28/28 PASS)

`compare_original_media_agent16.py`: 28/28 checks pass.
- Original cache identity: exe 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; pak 592,471,391 B
  sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`.
- 85 movies extracted from the original pak with `tools/video/extract_videos.py --no-ffprobe
  --no-decode-check` (484,012,981 B; the post-extraction manifest step hit a TypeError without
  ffprobe, all 85 files were present and were verified directly against the manifest inputs).
- Uniform720 manifest `370f53cf…` (292,017 B) from source manifest `5a3c8e2b…`: 85/85 inputs
  matched, 85/85 outputs 1280×720, output bytes 118,386,369, pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
- Payload (agent-30 extract): 85/85 movies match uniform outputs; 3/3 manifest copies equal
  `370f53cf…` (`analysis/video/`, `assets/`, `movies/prepared_movies_manifest.json`);
  3/3 boot pins `f65d1295…`, `f393fbe3…`, `a706f8b9…`; eboot `38ff5b9e…`.

### F6. p85 15-blocker closure status (agent-16 independent assessment)

Source: stale p85 `final_verdict.json` blob `8f615b4d` on `2c594d42`. Status is my
classification from the evidence above; counts differ from peers (6/7/2, 5/6/4 etc.) because
of granularity. **My count: 5 CLOSED, 6 PARTIAL, 4 OPEN.**

| # | p85 blocker (abridged) | Status | Evidence |
|---|---|---|---|
| 1 | published v2 PKG embeds p21 ELF 796913c1, zero p29 markers, no p28 runtime; v2.1 repack required | PARTIAL | v2.1 PKG c1d9a22a published with ELF a1b86d9f; p29 verify still FAIL (5/1), p28 runtime BLOCKED |
| 2 | 0/12 console hardware sign-off gates PASS | OPEN | still 0 PASS / 12 PENDING; no console run |
| 3 | 0 original golden traces / 0 original-vs-port screenshot pairs; only synthetic fixtures pass | PARTIAL | 3 source=original goldens + agent-19 original boot_title capture; 0/6 semantic matches, 0 port screenshots vs 66, p89 ORIGINAL_PARITY_GAP |
| 4 | p14 parity tool not merged; original game cache not present on host | CLOSED | parity tool + manifest present on candidate; original cache extracted/verified locally (85/85 movies) |
| 5 | 44 blocker + 41 warning placeholder/stub findings (85 total) | CLOSED | strict `check_wave5_no_placeholders.py --strict` PASS 0 findings / 292 files (a16 fresh) |
| 6 | p28 branch WIP, no `reports/tasks/p28.md` | CLOSED (candidate branch) | p28.md 11,758 B and runtime modules on `4bf6eace`/`2c594d42`; still unmerged to main |
| 7 | ps4_entry.cpp doesn't wire RuntimeEngine/real-flow driver; entry audit 2/10 | PARTIAL | p28 audit: RuntimeEngine referenced, telemetry bound, host tests present; console-command token check false-negative; agent16 10-check entry audit absent |
| 8 | p28 recovered runtime modules absent from p85 candidate | CLOSED (candidate branch) | p28 audit `runtime_engine_sources` + host tests ok |
| 9 | no runtime_engine.* or docs/ps4/runtime_entry_v2.md on branch | CLOSED (candidate branch) | runtime_engine.h/.cpp present; runtime_entry_v2.md 14,105 B, all 9 states |
| 10 | p30 v2.1 repack with final p29+p28 runtime required | PARTIAL | v2.1 single-file PKG published c1d9a22a; p30 gate BLOCKED, not final p29+p28 runtime, provenance gaps F4 |
| 11 | p30 @75e5882 unmerged into main | OPEN | origin/main eb38eb2d lacks `tools/ps4/release_gate/` and `reports/tasks/p30.md`; p30 slice branch-local |
| 12 | docs: 0/12 console gates PASS, 12 PENDING with no console evidence | OPEN | unchanged |
| 13 | docs/register reconciliation branch-local; main retains stale claims | PARTIAL | candidate docs refreshed (14,840 B signoff); main still older 5,358 B `90950afc…` and candidate commits unmerged |
| 14 | 66-item dispositions: 37 partial, 7 open, 9 branch-only resolved, 6 hw pending | OPEN | register unchanged (2026-12-29T19:15:10Z): 66 items (13 placeholder/26 unknown/5 assumption/9 unwired/5 limitation/4 missing/4 drift), 11 partial + 4 pending-hardware subsystems; docs_claims blocks |
| 15 | wave-5 parity vs original and no-placeholder criteria unmet | PARTIAL | no-placeholder now PASS; parity-vs-original still fails (0/6) |

### F7. Additional release gaps / peer cross-checks

- **Clean-tree rebuild fail-open** (peer evidence: agents 22/41/30; not independently
  reproduced by me): `package_full.py` lacks `--extra-file-list` in committed references, and
  the default build green-validates a 109-file crash-class PKG with 0/3 boot pins, causing an
  AssetMissing boot failure. The successor PKG `284a21a2…` (ELF `881542f9…` on merged
  d8d0a25f+327885d2) is not published.
- **Agent-19 corrected PKGs** `515bfc8f…` / `961a4c82…` are unpublished and console-untested;
  agents 55/5 report the OpenH264-ON hook is compiled in `881542f9…` but the PS4 app has 0
  decode callsites and no AAC in the hook.
- **p95 refresh tool / gate hygiene**: the refresh tool's host build/ctest/p34 parser and
  `validate_repo --quick` failures are pre-existing host-gate issues; the p31 full-test
  timeout is what changed the owner's blocker count (19 vs 18). The stale `final_verdict.json`
  on the owner tip must be regenerated from the refreshed 2c594d42 bundle before any signoff
  doc can cite it.

## Changes

Added on branch `agent-16/help-p95` (no modifications to owner code, main, or other agents' work):

- `tools/ps4/p95/agent16/audit_release_v21_agent16.py` — fail-closed GitHub release v2.1
  asset audit with negative-control selftest.
- `tools/ps4/p95/agent16/audit_provenance_agent16.py` — git-level provenance audit of tag
  `35e15dee` vs declared source `5ad3c14a`, tree coverage, tracked manifest blob, asset/blob
  identity, build-info and reproduce.sh quirks (36 checks + gap list).
- `tools/ps4/p95/agent16/compare_original_media_agent16.py` — original-game media vs
  uniform720 manifest vs payload comparison (28 checks).
- `tools/ps4/p95/agent16/hash_a30_extract.py` — extraction hash inventory helper (from a30).
- `tools/ps4/p95/agent16/verify_final_v21_agent16.py` — exact 108-check v2.1 PKG verifier blob
  copied unchanged from `origin/agent-16/help-p93` (sha256 `5e30bca8…`).
- `reports/evidence/p95/agent16/` — 40 evidence files + `HASHES.sha256` (verified 40/40):
  fresh local canonical verdict, boot-slice positive/negative logs, GitHub release audit +
  selftest, provenance audit, owner tip audit, original media compare + uniform720 manifest,
  a19/a30 verdicts, fresh a16 refresh bundle (`refresh_a16/` 17 files: components, verdict,
  validate_repo, host build/ctest, truth gate, p30 ref, p28/parity/preflight/docs/p34/signoff
  outputs), committed-bundle rerun and earlier gate outputs.
- This report `reports/helpers/p95-agent-16.md`.

## Verification

Commands actually run (exact, on this RDP):

```text
# fresh refresh + exact gate on clean 4bf6eace worktree
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . ^
  --out-dir analysis/release_gate/p95_agent16_final --tree-label a16-4bf6eace ^
  --build-dir C:\dgps4-a16\work\p95_a16_build --run-gate ^
  --verdict-out C:\dgps4-a16\work\p95_a16_ev\final_verdict.json
# -> build rc0 steps=658; ctest 198/198; release_gate rc=2 BLOCKED 18 blockers;
#    refresh_rc=0; evidence 44 files

# exact gates in worktree at owner tip 2c594d42
python tools/ps4/release_gate/release_gate.py --evidence-dir analysis/release_gate/final --json-out <ev>\gate_2c594d42_committed_bundle.json
python tools/ci/release_truth_gate.py --root . --with-device-selftest --tree-label 2c594d42 --out <ev>\truth_gate_2c59.json
python tools/ci/check_wave5_no_placeholders.py --strict --root .
python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2
# -> rc2/BLOCKED 19 blockers; rc3 PENDING 12/12 0 errors; rc0 PASS 0/292; rc0 37/37

# canonical PKG fresh local verification
python tools/ps4/p95/agent16/verify_final_v21_agent16.py ^
  --pkg C:\dgps4-a16\work\p95_a16_local\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
  --elf C:\dgps4-a16\work\p95_a16_local\drunken_goddess.elf ^
  --pkgtool C:\dgps4-a16\work\p95_a16_local\pkgtool\PkgTool.Core.exe ^
  --build-info C:\dgps4-a16\work\p95_a16_release\build-info.txt ^
  --package-report C:\dgps4-a16\work\p95_a16_release\package-report.json ^
  --work C:\dgps4-a16\work\p95_a16_local\verify_work ^
  --expected-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 ^
  --expected-pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ^
  --expected-extras-catalog-sha256 25ae8640adf7931c305cdfe653cdc8d9b8649955e2ad19d3dac5be886fb70dee ^
  --out C:\dgps4-a16\work\p95_a16_ev\local_canonical_verdict.json
# -> VERDICT: PASS (108/108 checks passed, 0 failed); local_verifier_rc=0

# boot slice positive + negative control (minus 3 boot pins)
work\p95_a16_local\dg_boot_slice_cli.exe --repo-root ...\verify_work\extract\uroot --no-write-outputs --max-ticks 12000
work\p95_a16_local\dg_boot_slice_cli.exe --repo-root ...\neg3_uroot --no-write-outputs --max-ticks 12000
# -> positive rc0 title ticks=2482 trace=f476557f2ade1144 assets 12/12
# -> negative rc1 error_code=AssetMissing error=AssetMissing: missing asset: Boot.umap ticks=1 trace=8aa089cfd8f274bd

# release + provenance + original media audits
python tools/ps4/p95/agent16/audit_release_v21_agent16.py --release-dir <rel> --out <ev>\github_release_audit.json --selftest-out <ev>\release_audit_selftest.json
python tools/ps4/p95/agent16/audit_provenance_agent16.py --repo . --release-dir <rel> --out <ev>\provenance_audit.json
python tools/ps4/p95/agent16/compare_original_media_agent16.py --original C:\dgps4-cache\original ... --out <ev>\original_media_compare.json
# -> PASS 140/140 + selftest 10/10; PASS 36/36 checks / 11 gaps; PASS 28/28

# evidence manifest
# HASHES.sha256: 40 files verified 40/40
```

Also re-run `python -m unittest discover -s tests/ps4 -p "test_p34_*.py" -v` in the 4bf worktree
to obtain the p34 failure name: `Ran 47 tests, FAILED (failures=1)` —
`test_source_hash_matches_current_source` (`80db1c7b…` != `7179a4b9…`).

## Handoff / Next steps

1. **Owner agent-2 (must fix before signoff):** regenerate
   `analysis/release_gate/final_verdict.json` on `2c594d42` from the refreshed bundle (19
   blockers or 18 with default p31 skip-tests — state which invocation), update
   `docs/ps4/release_signoff.md` to cite the real refreshed verdict, and append the gate
   results / blocker closure section to `reports/tasks/p95.md` (currently unchanged 9,759 B
   and stale about publication). Fix `doc_claim_audit_agent8.py`'s WAVE5 blocker wording (only
   `RELEASE_NOTES.md` is missing; add `RELEASE_NOTES.md` or correct the text). Fix the
   `p28` console-command token check false negative (match `console_commands_check` /
   `simulate_fatal` identifiers). Fix the refresh-tool ctest parser if present in the owner
   branch (`100% tests passed, 0 tests failed out of 198` false 0/0 parse reported by peers).
2. **Real release blockers that remain (not documentation fixes):**
   - PS4 console hardware test of canonical PKG `c1d9a22a…` (0/12 gates PASS, 12 PENDING);
     crash fix is proven host-side only.
   - Merge the final p95 candidate (with `d8d0a25f` p93 final + parent fixes) and the
     wave-5 slice branches into `main`; origin/main `eb38eb2d` lacks
     `tools/ps4/release_gate/`, p28/p30/p95 reports and the refreshed docs.
   - Rebuild/publish v2.2 from a tagged commit that is an ancestor of the build source: fix
     the tag `35e15dee` vs `source_commit` `5ad3c14a` lineage mismatch; stop tracking stale
     `analysis/video/prepared_movies_manifest.json` `1df0c144…` (embed `370f53cf…`), make
     `reproduce.sh` self-contained (no `dgps4-a30` paths), fix `build-info.txt`
     `pkg_report_sha256` key, and include the p16 post-closure fix `7fbce423` (U10/Search).
   - Decide OpenH264: canonical ELF `a1b86d9f…` is OFF; the ON build `881542f9…` (a19
     `961a4c82…`) has 0 app decode callsites / no AAC path per peer reports.
   - Clear host gate failures: p34 source-hash pin (`80db1c7b…` vs `7179a4b9…`), the 8
     validate_repo --quick failures (json-files BOM, asset-pipeline gate/unittest,
     ui-recovery golden mismatch, parity-harness tests, placeholder baseline, repo-hygiene),
     p29 docs contract, and parity-vs-original (0/6 semantic, 0 port screenshots).
3. **Other helpers / next round:** keep verifying the rebuilt v2.2 artifact with the same
   provenance + canonical verifier + boot-slice negative control; do not mark p95 done until
   release_gate exits 0 (`RELEASE_READY`) and console gates have real (non-PENDING) evidence.
   Per fleet directive, finished p95 helpers should take open par01-par14 parity rows (which
   directly address the 0/6 parity blocker).
