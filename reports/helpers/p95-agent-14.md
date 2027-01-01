# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-14)

## Summary

Helper slice for p95 on branch `agent-14/help-p95` (agent-14). The slice
independently (a) re-ran the full p85 refresh tool + `release_gate.py` on a clean
merged candidate of `origin/agent-2/p95` (`4bf6eace`) and `origin/agent-51/p93`
(`d8d0a25f`), (b) verified all 15 prior p85 blockers against the refreshed
outputs, (c) diffed artifact provenance between the released tag
`ps4-fake-pkg-v2.1`, the ELF build source `5ad3c14a`, the p95 candidate and the
canonical v2.1 PKG payload, and (d) verified the user-reported interim TEST-only
PKG crash root cause and its fix state in the canonical final PKG.

**Truthful verdict: BLOCKED (NOT RELEASE_READY).** Refreshed `release_gate.py`
exit code **2**, `release_ready=false`, `host_checks_passed=false`, **18
blockers**, **0/12 physical PS4 console gates PASS (12 PENDING, 0 FAIL)**.
Components: **6 PASS / 3 FAIL / 5 BLOCKED** of 14. No hardware sign-off is
claimed. The canonical v2.1 artifact `c1d9a22a…` is real and passes the p30
single-file artifact verifier 160/160 plus an independent fresh re-download
check, and its host boot slice reaches the title screen, but the console gates
are PENDING and the refreshed gate still fails closed on host checks and
hardcoded refresh-tool blockers.

Candidate tree audited: local scratch merge commit
`d66a16de51a3471326aa2c92fa1f4651a942049a` on local branch `a14/p95-cand`
(parents `4bf6eace09bed2e67c4a5e47717a58f98bb63a49` + `d8d0a25f634d0058f6997891dc3a73ffde1f6945`,
only `.gitattributes` conflicted, resolved as union). This merge was not pushed
to any owner branch; origin/main at audit time was `71fa26fe`.

## Findings

### 1. Refreshed final gate verdict (candidate d66a16de)

Command (run in `C:/dgps4-a14/work/p95_cand` at `d66a16de`, clean at start):

```
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/p95_agent14 --tree-label "agent14 merged 4bf6eace+p93 d8d0a25f" --build-dir C:/dgps4-a14/work/a14_p95/build --run-gate --verdict-out C:/dgps4-a14/work/a14_p95/verdict_refreshed_d66a16de.json
```

Result: refresh tool rc=0 (`REFRESH_RC=0`), `release_gate.py rc=2`
(`BLOCKED`). Verdict schema `dgps4.p85.release-gate-verdict.v1`, generated
`2027-01-01T01:38:35Z`, tree head `d66a16de…` (`dirty=true` at generation only
because the new refresh bundle directory was untracked). The bundle was moved
out of the worktree to `C:/dgps4-a14/work/a14_p95/bundle_d66a16de` (46 files,
1,566,598 B) so the worktree is clean again.

| Component | Status | Blockers | Key evidence |
|---|---|---:|---|
| evidence_integrity | PASS | 0 | 44 bundle files anchored by sha256 |
| host_build_tests | FAIL | 2 | build rc=0 steps=658; ctest **198/198 PASS** (573 s); agent51 live-release 17/17; agent56 bundle 11/11; p34 hash_match=True; p34 python 46/47; validate_repo.py --quick 28 passed / 8 failed / 9 skipped of 45 |
| release_artifacts | BLOCKED | 2 | 0/12 console gates; refresh tool does not re-verify a published v2.1 artifact (hardcoded, see §6) |
| parity_original | BLOCKED | 2 | gate rc=1 pass=False coverage_ok=True require_original=True host_smoke_ok=False; p89 verdict ORIGINAL_PARITY_GAP; 3 source=original goldens + 6 synthetic, 2 port replays, exact-profile diffs 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs original 66 |
| no_placeholder | PASS | 0 | wave-5 strict scan rc=0 findings=0 blockers=0 warnings=0 rules=0 files=292 |
| device_evaluator_machinery | PASS | 0 | selftest 116/116; agent16 negatives 44/44; release_gate selftest ok; agent41 51/51 CONTRACT_OK HARDENED_OK; agent35 rc=0; agent26 36/39 rc=2 advisories; agent58 44/46 rc=1 advisories |
| signoff_truth | PASS | 0 | release_truth_gate rc=3 status=pending pass=0 pending=12 fail=0 truth_errors=0; static marker full/covered True |
| release_pipeline | PASS | 0 | 5 files hashed; bundle_reference verify rc=0; bundle_reference_tests/release_split_tests True; p30 reference ok |
| p28_runtime | BLOCKED | 1 | entry_has_console_command_support: `ps4_entry.cpp` missing `console-commands-check`/`simulate-fatal` tokens; 5/6 checks ok (runtime_engine sources, entry references runtime engine, entry binds state telemetry, host runtime tests 10,975 B + 24,064 B, runtime_entry_doc 14,105 B missing_states=[]) |
| p29_device_markers | FAIL | 1 | `verify_p29 --ref HEAD` rc=1 overall=FAIL PASS=5 FAIL=1 SKIP=0: docs_stale_contract FAIL (12 resolved, 3 p29-owned stale hits + 1 shared pending) |
| p30_release | BLOCKED | 3 | 0/12 console; no published v2.1 artifact re-verified by refresh tool; p30 reference 37/37 PASS only |
| p31_hardware_attempt | PASS | 0 | `verify_p31 --ref HEAD --skip-hardware-probe --skip-tests` rc=0 VERIFIED_TRUTHFUL gates 12 PENDING errors 0 warnings 2 (report_has_code_fence absent; manifest_verify analysis/release_gate/final rc=2) |
| p34_performance | FAIL | 1 | p34_compare hash_match=True generated=committed sha256 `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`; p34 python tests 46/47; PS4 metrics hardware-PENDING |
| docs_claims | BLOCKED | 6 | 0/12 console; WAVE5_NOT_ON_TREE; OPEN_GAPS 66 items/11 partial; HARDWARE_PENDING; parity unmet; doc_audit_agent8 wave5_deliverables_merged_on_tree=false |

`release_truth_gate` details: `status=pending`, pass 0 / pending 12 / fail 0,
`truth_errors=[]`; PENDING gates = boot, gnm_firstlight, ui_2d, audio, video,
pad, saves, telemetry_fatal, console_commands, cleanup, evidence_manifest,
workflow_evaluation. Advisories (non-blocking, owner should review):
agent58's audit JSON on the candidate records `truthful_pending=false`,
`release_signoff_allowed=false`, `hardware_gates_pass=0`,
`hardware_gates_pending=12`, `real_console_evidence_found=true` with 2 of 4
checks failed (`signoff_required_truth_statements_present`,
`signoff_zero_real_console_evidence_inventory`) — its own verdict string says
all 12 hardware gates are PENDING and the table/statements are truthful; this
contradiction inside agent58's tool is recorded as an advisory only.

### 2. 15 p85 blocker closure table

Prior baseline: `analysis/release_gate/p95_agent4/baseline/summary.md`
(`closed=0 remaining=15 PRIOR_BLOCKERS_REMAIN`) and the stale committed
`analysis/release_gate/final/components.json` (generated 2026-12-30, head
`df88f5dd`, 13 components, 15 blockers). Refreshed tally: **4 closed outright**
(B05, B06, B08, B09), **1 resolved as stated with parity still blocked** (B04),
**2 superseded by the real v2.1 artifact while the gate stays BLOCKED** (B01,
B10), **3 partially remaining** (B07, B11, B15), **5 remaining** (B02, B03, B12,
B13, B14). Machine-readable copy: `reports/evidence/p95/agent14/blocker_closure_table.json`.

| ID | Comp | Prior p85 blocker | Refreshed evidence (d66a16de) | Status |
|---|---|---|---|---|
| B01 | release_artifacts | Published PKG v2 embeds p21 GNM-ON ELF `796913c1` (4,212,768 B) with zero p29 markers and no p28 runtime: v2.1 repack required | Canonical v2.1 single-file PKG `c1d9a22a` embeds ELF `a1b86d9f…` / eboot `38ff5b9e…` (not p21 `796913c1`), 321 extra asset files, uniform720 manifest; p30 artifact-mode PASS 160/160. Gate component stays BLOCKED: refresh tool does not re-verify artifact and 0/12 console gates PENDING | SUPERSEDED_BY_V2_1_ARTIFACT_GATE_STILL_BLOCKED |
| B02 | release_artifacts | 0/12 console hardware sign-off gates PASS (all PENDING) | Refreshed console_gates pass=0 pending=12 fail=0 | REMAINING |
| B03 | parity_original | 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass | entries=9 (original=3, synthetic=6); p89 ORIGINAL_PARITY_GAP: diffs 0/6 exact, 0/6 runtime, 0/6 semantic, host_smoke_ok=false, port screenshots 0 vs original 66 | REMAINING |
| B04 | parity_original | p14 parity tool not merged into candidate tree; original game cache not present | Refreshed: tool_present=True, manifest_present=True, 3 original goldens + 6 synthetic; parity component still BLOCKED via B03 | RESOLVED_AS_STATED_PARITY_STILL_BLOCKED |
| B05 | no_placeholder | 44 blocker + 41 warning findings (85 total, 10/10 rules) | `check_wave5_no_placeholders.py --strict` rc=0 findings=0 blockers=0 warnings=0 rules_triggered=0/10 files_scanned=292 | CLOSED |
| B06 | p28_runtime | origin/agent-13/p28 WIP @20ad5406 no reports/tasks/p28.md | `reports/tasks/p28.md` present/tracked; markdown report gate PASS (192 task reports) | CLOSED |
| B07 | p28_runtime | ps4_entry.cpp does not wire RuntimeEngine/real-flow; entry audit 2/10 | 5/6 checks ok: entry references RuntimeEngine, binds telemetry, host runtime tests present; remaining blocker `entry_has_console_command_support` (`ps4_entry.cpp` missing `console-commands-check`/`simulate-fatal` tokens) and agent16 entry audit absent | PARTIAL_REMAINING |
| B08 | p28_runtime | p28 modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) absent | Present on merged tree: `src/ps4_app/runtime_engine.{h,cpp}`, `runtime_state_telemetry.cpp`, `device_markers.cpp`, `src/runtime/bcs_runtime.{h,cpp}`, `src/render/scene3d/scene3d.h`, `src/save/include/dg/save/bcs_save.hpp`, `src/boot_harness/boot_harness.cpp` | CLOSED |
| B09 | p28_runtime | no runtime_engine.*, docs/ps4/runtime_entry_v2.md, real-flow host test | runtime_engine_sources ok; host_runtime_tests ok (`tests/ps4_app/test_runtime_engine.cpp` 10,975 B; `test_runtime_real_flow.cpp` 24,064 B); runtime_entry_doc 14,105 B missing_states=[] | CLOSED |
| B10 | p30_release | v2.1 repack with final p29+p28 runtime required | Canonical v2.1 `c1d9a22a` exists with ELF `a1b86d9f…`, 321 extra assets, uniform720 manifest `370f53cf…`; p30 artifact 160/160. Refreshed p30_release stays BLOCKED (refresh hardcode + console) | SUPERSEDED_BY_V2_1_ARTIFACT_GATE_STILL_BLOCKED |
| B11 | p30_release | agent-4/p30 @75e5882 unmerged into main 4d32e97 | p30 verifier (`verify_p30_release.py`, p93 updated) + `tests/ps4/test_p30_release_verifier.py` + `releases/` metadata present and PASSing on candidate; still branch-local vs origin/main | RESOLVED_ON_CANDIDATE_REMAINING_VS_MAIN |
| B12 | docs_claims | 0/12 console gates PASS; 12 PENDING | release_truth_gate pending 0/12/0 truth_errors=0; p31 VERIFIED_TRUTHFUL; console_gates PENDING | REMAINING |
| B13 | docs_claims | canonical docs/register branch-local; origin/main stale wave-4 claims | Candidate has 54 p*.md reports + runtime_entry_v2.md; docs_claims BLOCKED with 6 blockers. `doc_audit_agent8` shows only `RELEASE_NOTES.md` missing among expected wave-5 paths (`wave5_expected_paths_tracked_on_tree`: RELEASE_NOTES.md false; runtime_entry_v2.md and p28–p34/p85 reports true), yet the blocker text claims no p*.md reports exist — overbroad message. origin/main still lacks wave-5 merge | REMAINING |
| B14 | docs_claims | 66-item dispositions 37 partial / 7 open / 9 branch-only / 6 hardware pending | `reconcile_release_gaps_agent11` rc=0: 66 items = 37 partially_addressed_on_branch, 7 still_open, 9 resolved_on_branch, 6 hardware_pending, 7 verified_documented_limitation; blockers_by_disposition 1 open, 6 partial, 1 hardware pending; done_tasks_not_cited 13 ids | REMAINING |
| B15 | docs_claims | parity vs original and no-placeholder criteria unmet | no-placeholder criterion PASS (0 findings / 292 files); parity criterion still unmet (0/6 diffs, 0 screenshots vs 66) | PARTIAL_REMAINING |

### 3. User crash report: interim `6c411665` root cause → fixed and verified in canonical v2.1 `c1d9a22a`

Confirmed defects of the gofile interim TEST-only package
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, 244 golden
entries):

- Missing boot-critical payload pins (`analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`). Host boot slice
  `work/p93/evidence_runs/boot_interim318/summary.json` (sha256 `4d06ec90…`):
  `ok=false`, `reached_title=false`, `ticks=1`, `final_phase=error`,
  `error="AssetMissing: missing asset: Boot.umap"`, `trace.hash=8aa089cfd8f274bd`.
  Missing title pin → `CS_Title_NewGame` `7a16c07247bdba74`; missing
  video_inventory → `MediaPlaybackFailed` tick 48 `e0ee01734e2d814b`.
- Stale action-policy `prepared_movies_manifest.json` `1df0c144` (repo default
  instead of the uniform720 build override `370f53cf`).
- Host-mangled shader path `C:/Program Files/Git/app0/assets/shaders` in the
  withdrawn a50 upload `14681c9e` (embeds host-mangled ELF `be81fbd2`;
  `work/p93/final_out*` builds `2f3fd939`/`9619874f`/`3cdf7961`, ELF `be81fbd2`).

Canonical final package verified here:
`work/p93/canonical_c1d9a22a/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
md5 `2ff15c65…`, PKG magic `7f434e54`):

| Item | Value |
|---|---|
| ELF | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B |
| eboot.bin / oelf | eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` 6,904,240 B; oelf `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` 8,797,320 B |
| package-report.json | sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`, schema `dg.ps4-package-report/1` status ok, staging 417 hardlink / 0 copy, 2,762,861,862 B, 423 entries |
| boot pins present in payload | `analysis/gameplay/blueprint_probe.json` `f65d1295…` (119,926 B); `analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3…` (8,457 B); `analysis/video/video_inventory.json` `a706f8b9…` (491,557 B) |
| manifest | `analysis/video/prepared_movies_manifest.json` `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, uniform720 override) |
| data pins | `data/gameplay/index.json` `7599992a…` (13,794 B; source pins censusSha256 `abc96512…`, extractedIndexSha256 `6d350bec…`); `data/gameplay/config.json` `6e3e8cdd…` (8,675 B) |
| extraction | canonical uroot 422 files, 2,762,823,233 B; all pins above verified present |
| ELF token scan | 0 occurrences of `C:/Program Files/Git`; 1 NUL-terminated `/app0/assets/shaders` literal in context `BC7\0/app0/assets/shaders\0ps4 gnm device resize` |
| boot slice | `work/p93/evidence_runs/boot_final3/summary.json` sha256 `f76a703d…`: `ok=true`, `reached_title=true`, `final_phase=title`, `ticks=2482`, `trace.hash=f476557f2ade1144`, assets 12/12, logo played=true, `golden_entry_count=319` |
| fresh re-download (agent59) | 64/64 checks PASS against live mirror (gofile id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, uploaded_utc `2027-01-01T00:44:22Z`, openorbis `3c7cd5bb` v0.5.4, supersedes v2.0 `9fa31ab5`; mirrors shdjU7So/bIQhZEZ8) |

Closure: **root cause identified and fixed in canonical `c1d9a22a` (host boot
slice reaches title; ELF clean of host path; all boot pins present).** Not yet
closed: physical PS4 console boot re-test of `c1d9a22a` is **PENDING** (no
console hardware exists in the fleet) — no hardware PASS is claimed. Additional
open gaps recorded in `crash_fix_closure.json`: embedded ELF `a1b86d9f` was built
with `DG_VIDEO_ENABLE_OPENH264=OFF` (0/85 movies decode; a29 ON ELF `8a3b199b` /
a19 successor `881542f9` exist but are not adopted), PS4 audio playback is
unwired, and the canonical build tree `5ad3c14a` differs from the released tag
tree `35e15dee` (next section).

### 4. Provenance: released tag `ps4-fake-pkg-v2.1` ≠ build source `5ad3c14a` ≠ candidate

- Tag `ps4-fake-pkg-v2.1` resolves to commit
  `35e15deebadc136b9ad76ed51be3d407c6d2afa2`. p93 branch tip `d8d0a25f` is one
  report commit on top of the tag (`p93 report: document stale repo default
  manifest gap, successor candidates, rebuild provenance`), parent `35e15dee`,
  grandparent `a8fc9f2a`.
- Build provenance (`reports/evidence/p93/final_delivery.json`,
  `reports/evidence/p93/release_metadata/reproduce.sh` line 12):
  `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`;
  `final_delivery.json.source_commit = 5ad3c14a…`; ELF `a1b86d9f…`, eboot
  `38ff5b9e…`, oelf `8314eaeb…`, manifest `370f53cf…`, shader_manifest
  `8cfd506e…`, package_report `acecfb6f…`, bundle_reference_label
  `bundle-uniform720-v2`, bundle_manifest `e74af7a2…`, bundle_reference_file
  `11333767…`, extra_asset_file_count 321.
- `5ad3c14a` is on `origin/agent-2/p95` and is an ancestor of owner
  `4bf6eace` and merged candidate `d66a16de`. Tag `35e15dee` is **not** an
  ancestor of `5ad3c14a` or `4bf6eace`; merge-base(`35e15dee`, `5ad3c14a`) =
  merge-base(`35e15dee`, `4bf6eace`) =
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`.
- Diff tag `35e15dee` → `5ad3c14a`: **1255 A / 22 D / 235 M** files
  (+1,795,203 / −19,824). The tag tree lacks p28/p29 runtime source and docs:
  `src/ps4_app/runtime_engine.{cpp,h}`, `runtime_entry_flow.{cpp,h}`,
  `runtime_state_telemetry.{cpp,h}`, `device_markers.{cpp,h}`,
  `replay_runtime_input.{cpp,hpp}`, `src/event_runtime/src/trace_harness.cpp`,
  `src/boot_harness/boot_harness.cpp`, `reports/tasks/p28.md`, `p29.md`,
  `p87.md`. Consequence: **the canonical PKG cannot be reproduced from the
  released tag tree**; the release tag/artifact are misaligned with the build
  source (owner/integrator decision needed: re-tag a descendant of `5ad3c14a`
  or publish the build commit evidence alongside the release).
- Payload staging comparison (`package-report.json` staging 423 entries vs git
  tree blobs; the 247/243 "missing" are non-git game payload assets):
  base `a8fc9f2a` 175 match / 1 mismatch / 247 missing; tag `35e15dee`
  175/1/247; `5ad3c14a` 179/1/243; owner `4bf6eace` 154/26/243; merged
  `d66a16de` 154/26/243. At `5ad3c14a` the only mismatch is
  `analysis/video/prepared_movies_manifest.json` (PKG override `370f53cf` vs
  repo default `1df0c144` — stale default still on the candidate tree). On
  owner/merged the other 25 mismatches are `data/gameplay/*.json` pin-refresh
  files (`393df311`), including `data/gameplay/index.json` (PKG `7599992a` vs
  merged `ce1c8587`): `git diff 5ad3c14a d66a16de -- data/gameplay` = 27 files,
  28 insertions / 28 deletions, only `source.censusSha256`
  `abc96512→bd61f6a7` and `source.extractedIndexSha256`
  `6d350bec→1163b513` changed (content identical). Paths matching the PKG at
  `5ad3c14a` but absent at base/tag: `analysis/ui/inputs/p44/ui_nav_rules.json`
  `493e71ed`, `analysis/ui/runtime/p18_flow_bindings.json` `33400a83`,
  `analysis/ui/runtime/ui_texture_index.json` `4da351c2`,
  `data/config/boot_harness_scenarios.json` `18edcffc`.
- Merged candidate `d66a16de` = `4bf6eace` + `d8d0a25f`; `git diff 4bf6eace
  d66a16de` = 39 files only (p93 code/tests:
  `scripts/ps4/ci/build-ps4-full-package.sh`, `write_reproduce.py`,
  `tests/ps4/test_p30_release_verifier.py`,
  `tools/ps4/release_gate/verify_p30_release.py`; 33 report/evidence files;
  `reports/tasks/p93.md`; `.gitattributes`), so the p93 merge did not introduce
  any of the host-gate failures listed in §7 (all failing files are identical
  on `4bf6eace`).

### 5. p30 artifact-mode verification: 160/160 PASS on canonical v2.1 staging

A release staging dir `work/a14_p95/release_stage_single` was assembled with a
hardlink of the canonical PKG `c1d9a22a` plus the committed p93 release
metadata (`reports/evidence/p93/release_metadata/`):

| File | Bytes | sha256 |
|---|---:|---|
| IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| build-info.txt | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| package-report.json | 272,190 | `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` |
| reproduce.sh | 96,268 | `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` |
| release-manifest.json | 789 | `732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf` |
| SHA256SUMS.txt | 646 | `ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3` |

```
python tools/ps4/release_gate/verify_p30_release.py --release-dir C:/dgps4-a14/work/a14_p95/release_stage_single --reference-dir analysis/bundle_v2 --full-pkg C:/dgps4-a14/work/a14_p95/release_stage_single/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expected-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --expected-bytes 2784952320 --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out C:/dgps4-a14/work/a14_p95/p30_artifact_verify.json
```

Output: `[p30-verify] PASS mode=release checks=160/160 failed=0 errors=0 warnings=0`
(rc=0; JSON `counts={"failed":0,"passed":160,"total":160}`). Reference mode
`--reference-dir analysis/bundle_v2` → `PASS mode=reference checks=37/37
failed=0 errors=0 warnings=0` (rc=0).

**Checksum-file shape requirement discovered:** the raw build
`work/p93/canonical_meta/SHA256SUMS.txt` (`769eb36c…`, 1,482 B, `*`-prefixed
split paths) fails artifact verification at 157/159 checks
(`sums.coverage`, `sums.comment.full_package_present`). Artifact mode requires
the committed normalized single-file `SHA256SUMS.txt` shape from
`reports/evidence/p93/release_metadata` (`ff70bcb4…`, 646 B). Publishing the raw
`canonical_meta` directory's SHA256SUMS would fail verification; use the p93
release-metadata files.

### 6. Refresh-tool gaps (owned by agent-40, patch pending)

Read from `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` (sha256
`8be7ca933f2b329bdf8f1fef937310083bacce0e90f11635229d4a89bea5779d`):

- `step_p30_reference` (lines 479–506) runs reference mode only on
  `analysis/bundle_v2`; it never runs artifact mode against the canonical PKG.
- `step_release_artifacts` (lines 990–1025) unconditionally appends the
  "not re-verified in this refresh" blocker and sets `status="BLOCKED"` (line
  1004).
- `build_components` release_artifacts (lines 1136–1148) hardcodes the summary
  "Published final-runtime PKG v2.1 evidence absent -> BLOCKED" and
  `final_runtime_artifact_verified: False`.
- `p30_release` synthesis (lines 1353–1366) copies the release_artifacts
  blockers, appends the repack blocker and hardcodes BLOCKED.
- Side effect: the tool stages `analysis/release_gate/<out>.refresh_staging`
  inside the repo and runs `validate_repo.py --quick` while it exists, leaving
  the tree dirty (`dirty=true` in the verdict) and polluting repo-hygiene checks
  during the refresh. Keep `--out-dir` outside the repo or move/clean before
  gate verification; also set `tree_dirty_at_start` accordingly.

Consequence: even with artifact-mode 160/160 PASS, `release_artifacts` and
`p30_release` cannot flip in this tool revision; and even after agent-40's
patch they remain BLOCKED while 0/12 console gates are PENDING.

### 7. Host-gate failures on d66a16de are pre-existing candidate-tree evidence drift

All failures below were reproduced in the refreshed gate; every failing file is
identical on `4bf6eace` and `d66a16de` (none introduced by the p93 merge and none
by the refresh staging except where noted). `validate_repo.py --quick` on the
refreshed tree: 45 total, **28 passed / 8 failed / 9 skipped** (413.0 s). The
refresh verdict's `host_build_tests` blocker lists 6 "unexpected" failures
(json-files, asset-pipeline-gate, asset-pipeline-unittest, ui-recovery-validate,
parity-harness-tests, placeholder-gate); repo-hygiene-tests and
repo-hygiene-audit also exited 1 in the 8-failure summary.

| Check | Exact failure | Attribution / next fix |
|---|---|---|
| json-files | `1 JSON/JSONL error(s)`: `analysis/parity/p89_live_capture_a34/run_config.json` → `JSONDecodeError: Unexpected UTF-8 BOM` | blob `f3fb2af3` already on `4bf6eace`; strip BOM (p89/owner) |
| asset-pipeline-gate | exit 1: `1 metadata error(s) across 22 fragment(s), 2788 entries, 3 manifest(s)` (same BOM) | same root cause / same fix |
| asset-pipeline-unittest | exit 1: `test_committed_metadata_gate_passes` fails with same BOM error | same root cause / same fix |
| ui-recovery-validate | exit 1: 32/33 PASS, `determinism-build: MISMATCH tests/ui/goldens/screen_trees.json expected_sha256=cf3ce81b4265e93ff7811fc5d8d3109d868253cc50484c7db6282a0108b9f0b6 on_disk_sha256=abe9336b317e97569414d53ea2c69a02d5866482def18fab60698408ab689dd9` | same on `4bf6eace`; regenerate golden/hash (ui-recovery owner) |
| placeholder-gate | `python tools/qa/placeholder_scan.py --gate --strict-stale --baseline analysis/placeholder_scan.json` rc=1, **64 STALE entries** (`--strict-stale is set; refresh the baseline`) | legacy baseline blob `1be35d7b` same on `4bf6eace`; distinct from wave-5 strict gate PASS 0/292. Refresh baseline or drop stale entries |
| parity-harness-tests | rc=1 (106.97 s), 4 failures: `test_p16_agent38_host.py:429 HostHookCompileTests.test_fam_binding_when_recovered_runtime_is_merged` (rc 1 != 0); `test_p16_agent38_parity.py:215 ManifestAndCorpusTests.test_replays_execute_byte_identically_to_goldens` (trace sha `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d` != committed `0a69921fcd303de60f8296402e74e4c8173ea66846a2435e8f3d3e5fb7b00c96`); `test_separate_manifest_gate_passes_with_documented_coverage_gaps`; `test_write_corpus_regenerates_committed_files_byte_for_byte` (both in test_p16_agent38_parity.py) | same on `4bf6eace`; p16/p38 owner: rebuild host hook with recovered runtime merged and regenerate committed parity corpus/goldens |
| repo-hygiene-tests | clean-tree rerun `python tools/ci/test_audit_repo.py`: Ran 22 tests in 96.605 s, FAILED (failures=1): `test_cli_working_tree_clean` (`assertEqual(code, 0)` got 1, `passed: false`) | clean-tree attribution, NOT a staging artifact: see below |
| repo-hygiene-audit | clean-tree `python tools/ci/audit_repo.py --json`: `passed=false`, files 2831, bytes 237,137,910, text_scanned 2752, **83 violations** = 49 tree + 34 history | 48/49 tree + all history pre-existing on `4bf6eace`; 1 new file from p93 (see below) |
| p34 Python tests (host_build_tests blocker) | `tests/ps4/test_p34_ps4_build_evidence.py::P34PS4CommittedEvidenceTests::test_source_hash_matches_current_source`: committed source sha `80db1c7b…` / 33,475 B vs current `src/render/software_backend.cpp` `7179a4b9…` / 33,526 B | blob `232e90f6` on origin/main vs `7179a4b9` on `4bf6eace`/`d66a16de`; regenerate `analysis/perf/p34_ps4_build_evidence.json` or restore hash freshness (a40/owner) |
| p29_device_markers (3 stale + 1 shared) | `verify_p29 --ref HEAD` rc=1 overall=FAIL PASS=5 FAIL=1 SKIP=0: docs_stale_contract FAIL (12 resolved; 3 p29-owned FAIL + 1 shared pending). STALE-10 `docs/ps4/release_signoff.md:78` "startup_complete (what the current runtime skeleton in src/main.cpp emits)"; STALE-11 `release_signoff.md:57` "skeleton or full-startup profile as planned"; STALE-13 `docs/ps4/runtime_constraints.md:10` "Target: Clean-room PS4 port baseline"; STALE-16 shared pending `scripts/ps4/device/device_run.py:58` DEFAULT_TITLE_ID. Other 5 checks (p29_report, selftests, evaluator_truth, emitter_contract, signoff_truth) PASS | owner docs edit: remove the three stale clean-room/skeleton lines; device_run.py DEFAULT_TITLE_ID needs a real title id or truth-annotation |
| docs_claims | 6 blockers; WAVE5_NOT_ON_TREE / doc_audit_agent8 `wave5_deliverables_merged_on_tree=false` | only `RELEASE_NOTES.md` is actually missing from the expected wave-5 paths; p_task_reports_on_tree=54, runtime_entry_v2.md present. Add `RELEASE_NOTES.md`; docs_claims will still stay BLOCKED on 0/12 console + open gaps + parity |

Clean-tree repo hygiene detail (from
`reports/evidence/p95/agent14/hygiene_audit_d66a16de.json`, rerun on the clean
worktree at `d66a16de` after the refresh bundle was moved out):
49 tree violations by kind — forbidden-artifact 32 (all
`analysis/rev/captures/shots/001_probe_01.png` … `162_search_bar_choose5.png`),
generated-artifact 4 (`reports/evidence/p92-agent54/final/entry_flow_telemetry.log`,
`gnm-build.log`, `host-ctest-full.log`, `host-ctest.log`), ios-reference 12
(`reports/helpers/p29-agent-11.md`, `reports/helpers/p85-agent-1.md`,
`reports/tasks/p06.md`, `reports/tasks/p33.md`, `third_party/stb/stb_image.h`,
others), line-ending 1
(`reports/evidence/p93/agent59/a59_a30_copy_verify_fast.json`); history
violations 34 = history-forbidden-artifact 32 + history-allowlist 2. 48 of 49
tree violations pre-exist on owner `4bf6eace`; the single new tree violation is
the p93 line-ending file added by `d8d0a25f`. So repo-hygiene fails on the
candidate tree regardless of the refresh tool; the refresh tool's staging only
made the tree dirty at verdict time.

### 8. Other observations

- p31 draft warnings: `report_has_code_fence` absent and `manifest_verify
  analysis/release_gate/final` returncode 2 (the committed
  `analysis/release_gate/final/` bundle is stale from 2026-12-30 and has no
  `final_verdict.json`; the refreshed verdict lives in this helper evidence and
  in `work/a14_p95/`). Owner should refresh the committed bundle paths or point
  the manifest check at the new bundle.
- Candidate docs remain truthful about PENDING hardware, but
  `reports/tasks/p95.md` (owner draft on `4bf6eace`) refers to
  `analysis/release_gate/final_verdict.json` which does not exist in the tree —
  add the refreshed verdict or correct the path when the owner finalizes.

## Changes

No source, build, script, or documentation fixes were made by this helper (gaps
are reported, not silently edited). Added only on branch `agent-14/help-p95`:

- `reports/helpers/p95-agent-14.md` (this report).
- `reports/evidence/p95/agent14/` — 15 small derived JSON evidence files,
  **283,079 B total**:

| File | Bytes | sha256 |
|---|---:|---|
| blocker_closure_table.json | 7,114 | `e61782a445ded0261371b2803632fbe4f960db6703baf7a7789d66559efeaf6f` |
| boot_final3_summary.json | 17,714 | `f76a703dc051b4da7e16ed74e0c0fd0c3febdb679970c159d2a2314f497d4f6d` |
| boot_interim318_summary.json | 7,272 | `4d06ec90efa8e2a15631f53ea61c51c6f657f7622815920176932d9a7ae68fff` |
| components_refresh_d66a16de.json | 50,623 | `40c5b8440d029ac5e725ad33d470e2ac58c5f6ba2335ef7ac6aaf761c2c34b4c` |
| crash_fix_closure.json | 3,175 | `a04ecff2bdec9285c8ecc297e9d314801a114225317e651a9522c68e24d26b30` |
| evidence_manifest_refresh_d66a16de.json | 7,214 | `089ff5afc371505eea1d52ca0d8787a18d742f51889bb6e22238a918ac910507` |
| gate_failures_summary.json | 10,052 | `3f30cd029f416dd45295be8950bcae7b30140167afd0561a760d1c9d936fea05` |
| host_build_ctest.json | 6,173 | `a84f21c41de24d594ca358116b1427ef984bf8c40cbe1205c4e1029e56af0b5e` |
| hygiene_audit_d66a16de.json | 45,205 | `adcd6d73817facafad0d494dde27de21bf066c29701ef89724f9e010c838d764` |
| p30_artifact_verify.json | 37,867 | `3900d580b5e6edd9868b4b44f88014a3f0b1b89beeedc796791d591ae92f79cc` |
| p30_reference.json | 8,136 | `03cc94e06d4a1e0e845469a51f341d3cdbe5cc50f36e967a65b2c92c540f0b9c` |
| p95_refresh_verdict_d66a16de.json | 49,531 | `d77d11ca3e2d658a449b674f7d352da623b8216c5a7b08be879c5ad1e0cc60c1` |
| placeholders_strict.json | 3,497 | `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52` |
| provenance_summary.json | 17,275 | `77e3c59ce493c063ecf6d59f1dbac743cf68469f4e700a16cd6472436a3855f5` |
| validate_repo_quick.json | 12,231 | `44bc0d116a49cdc0be56789104cd607ecf52ee5df13bc3067e548c323658a9c9` |

No original game binaries/media (`.pkg`, `.exe`, `.dll`, `.pak`, `.ucas`, `.utoc`,
audio/video/images) and no secrets are committed. The full 46-file refresh
bundle (1,566,598 B) and the canonical PKG staging remain outside git under
`C:/dgps4-a14/work/a14_p95/` and `C:/dgps4-a14/work/p93/`.

## Verification

Toolchain: `C:/mingw64/bin/c++.exe` (MinGW-Builds x86_64-posix-seh-rev2)
14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10
(`C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe`), Nobara-style
unittest discover (no pytest module installed).

1. Merge candidate: worktree `C:/dgps4-a14/work/p95_cand` branch `a14/p95-cand`
   at `d66a16de`; `git show -s --format="%H%nparents=%P%n%s" d66a16de` →
   parents `4bf6eace… d8d0a25f…`. `git status --porcelain` clean before refresh
   and after moving the bundle out.
2. Refresh + gate command in §1 → refresh rc=0, `release_gate.py rc=2`,
   verdict `BLOCKED exit=2 release_ready=False host_checks_passed=False
   blockers=18 components=14 console pass=0 pending=12 fail=0`. Bundle:
   46 files / 1,566,598 B.
3. p30 reference mode → `PASS mode=reference checks=37/37 failed=0 errors=0
   warnings=0` rc=0.
4. p30 artifact mode on staged canonical v2.1 → `PASS mode=release
   checks=160/160 failed=0 errors=0 warnings=0` rc=0
   (`counts={"failed":0,"passed":160,"total":160}`).
5. Wave-5 placeholder strict gate on clean `d66a16de`:
   `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out
   C:/dgps4-a14/work/a14_p95/placeholders.json` → rc=0
   `Summary: status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10
   files_scanned=292 strict=True`.
6. Host build/test (from refreshed bundle `host_build_ctest.json`): build rc=0
   steps=658; ctest 198/198 passed, failed=0; agent51 live-release 17/17;
   agent56 bundle 11/11; `validate_repo.py --quick` 45 total / 28 passed / 8
   failed / 9 skipped.
7. Clean-tree repo hygiene reruns on `d66a16de`:
   `python tools/ci/test_audit_repo.py` → `Ran 22 tests in 96.605s / FAILED
   (failures=1)` `test_cli_working_tree_clean`;
   `python tools/ci/audit_repo.py --json` → `passed=false`, 83 violations
   (49 tree + 34 history); full JSON copied to evidence.
8. Artifact identity and crash closure: recomputed sha256 of canonical PKG
   (`c1d9a22a…`, 2,784,952,320 B), ELF (`a1b86d9f…`), eboot (`38ff5b9e…`),
   oelf (`8314eaeb…`), package-report (`acecfb6f…`), boot pins, manifest
   (`370f53cf…`), index.json (`7599992a…`), config.json (`6e3e8cdd…`);
   token scan of ELF/eboot/oelf: 0 `C:/Program Files/Git`, 1
   NUL-terminated `/app0/assets/shaders`; boot slice summaries compared
   (`boot_final3` ok=true reached_title=true ticks=2482 trace `f476557f2ade1144`
   vs `boot_interim318` ok=false ticks=1 error `AssetMissing: missing asset:
   Boot.umap` trace `8aa089cfd8f274bd`).
9. Provenance checks: `git rev-parse ps4-fake-pkg-v2.1` → `35e15dee…`;
   `git merge-base`/`git merge-base --is-ancestor` for tag, `5ad3c14a`,
   `4bf6eace`, `d66a16de`, `d8d0a25f`; `git diff --name-status 35e15dee
   5ad3c14a` → 1255 A / 22 D / 235 M; `git diff --stat 5ad3c14a d66a16de --
   data/gameplay` → 27 files, 28+/28−; payload staging 423 entries compared to
   git blobs at base/tag/`5ad3c14a`/`4bf6eace`/`d66a16de` (table in §4).
   Full machine-readable summary:
   `reports/evidence/p95/agent14/provenance_summary.json`.
10. Verdict/component/blocker data cross-checked against
    `components_refresh_d66a16de.json`, `p95_refresh_verdict_d66a16de.json`,
    `gate_failures_summary.json`, and the raw evidence files in
    `work/a14_p95/bundle_d66a16de/`; sha256 of all 15 committed evidence files
    recorded in §Changes.

## Handoff / Next steps

Truthful bottom line for p95: **BLOCKED — do not sign off RELEASE_READY.** The
refreshed gate is exit 2, 18 blockers, 0/12 console gates PASS (12 PENDING).
The complete recompile/package/verification is not finished until console
gates can run on hardware; no agent may mark hardware PASS without console
evidence.

Concrete next actions (owners):

- **agent-2 (p95 owner):** adopt the merged candidate `d66a16de` (or rebase your
  branch on `d8d0a25f`), replace the stale committed
  `analysis/release_gate/final/` bundle with this refreshed evidence (or rerun
  the patched refresh tool after agent-40 lands), fix the report's reference to
  `analysis/release_gate/final_verdict.json`, and keep the verdict BLOCKED.
- **agent-40 (refresh-tool patch):** make `step_p30_reference` also run
  artifact mode against the canonical staged release (`release_stage_single`
  layout with committed p93 release metadata incl. normalized single-file
  `SHA256SUMS.txt` `ff70bcb4…`), honor
  `--expected-sha256/bytes/bundle-*`, remove the hardcoded BLOCKED/repack
  blockers when artifact verification PASSes, stop staging inside the repo
  during `validate_repo.py` (or move staging out before the gate and record
  `tree_dirty_start` truthfully), and include the 49-tree/34-history hygiene
  attribution. Even after the patch, `release_artifacts` and `p30_release`
  stay BLOCKED on 0/12 console gates.
- **p95 owner / integrators for pre-existing host failures (§7):** strip the
  UTF-8 BOM from `analysis/parity/p89_live_capture_a34/run_config.json`;
  refresh `tests/ui/goldens/screen_trees.json` determinism hash; refresh
  `analysis/placeholder_scan.json` legacy baseline (64 stale entries);
  regenerate `analysis/perf/p34_ps4_build_evidence.json`; fix the 4 p16 parity
  host/corpus tests; remove the three stale clean-room/skeleton doc lines in
  `docs/ps4/release_signoff.md:57,78` and
  `docs/ps4/runtime_constraints.md:10`; resolve shared
  `scripts/ps4/device/device_run.py:58` DEFAULT_TITLE_ID; add the missing
  `RELEASE_NOTES.md`; remove the p93 line-ending file
  (`reports/evidence/p93/agent59/a59_a30_copy_verify_fast.json`, LF) and clean
  the pre-existing 48 tree hygiene violations (32 `analysis/rev/captures/shots/*.png`,
  4 `reports/evidence/p92-agent54/final/*.log`, 12 ios-reference mentions).
- **p28_runtime:** add `console-commands-check` / `simulate-fatal` entry tokens
  to `src/ps4_app/ps4_entry.cpp` and land the agent16 entry audit.
- **p93/release provenance:** retag the release on a descendant of build source
  `5ad3c14a` (the current `ps4-fake-pkg-v2.1` tag tree `35e15dee` cannot
  reproduce the canonical PKG), fix the stale repo-default
  `analysis/video/prepared_movies_manifest.json` (`1df0c144` → `370f53cf`), and
  publish only the `reports/evidence/p93/release_metadata/` normalized
  `SHA256SUMS.txt` (`ff70bcb4…`) with the release assets.
- **Console boot re-test:** run the canonical `c1d9a22a` PKG on a physical PS4
  to close the user crash report end-to-end (currently fixed+verified only on
  host boot slice plus fresh re-download 64/64); then work the 12 PENDING
  console gates one by one.
- **Open quality gaps before real release:** embedded ELF `a1b86d9f` has
  OpenH264 OFF (0/85 movies decode; adopt a29/a19 ON successors), PS4 audio
  playback is unwired, and original-vs-port parity is at 0/6 diffs and 0/66
  screenshots — all remain visible in the refreshed verdict.
