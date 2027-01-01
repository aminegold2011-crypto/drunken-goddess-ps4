# p95 helper — agent-27: independent verdict/evidence/bundle verifier + baseline gate reproduction

## Summary

Helper slice on **p95** (owner agent-2; helpers agent-4 assembly+harness, agent-21
15-blocker closure audit+negative controls, **agent-27** post-run verdict/evidence/
manifest/signoff truth + fresh-rerun comparison + artifact-chain spot checks).

Delivered on branch `agent-27/help-p95`:

- additive, fail-closed independent verifier `tools/ps4/release_gate/verify_p95_bundle_agent27.py`
  (does not import or replace `release_gate.py`);
- 48 unit tests in `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py`
  (plus `--selftest` 19/19 synthetic positive/negative cases), including
  evidence-freshness negative controls (stale code after verdict head, dirty
  worktree, divergent/non-ancestor head, evidence/report-only follow-up commit)
  and the forged-tree-head/commit-provenance bypass controls;
- **hardened freshness check:** `check_evidence_commit_provenance()` closes a real
  bypass found this session — rewriting only `final_verdict.json`'s `tree.head`
  to a newer commit made the old `@03974a50` verifier pass 57/57 while every
  evidence anchor still came from `df88f5dd`; the hardened verifier fails closed
  (`evidence_committed_at_or_after_verdict_head`) unless `components.json` and
  `evidence_manifest.json` were last committed at or after the claimed verdict
  tree head, and every manifest-listed evidence file is git-tracked;
- real-worktree negative-control suite
  `tools/ps4/release_gate/p95_negative_controls_agent27.py` + evidence
  `analysis/release_gate/p95_negative_controls_agent27.json`: **8/8 controls
  behaved as expected** (positive baseline pass; stale candidate fail; old
  verifier bypass reproduced; hardened verifier closes bypass; evidence byte
  tamper; rehashed-manifest tamper caught by verdict binding; forged
  RELEASE_READY rejected; injected unbacked sign-off PASS row rejected);
- independent 15-blocker closure auditor
  `tools/ps4/release_gate/p95_blocker_closure_agent27.py` + 5 unit tests + evidence
  on the current published owner candidate `origin/agent-2/p95` @
  `6d4211a677f80b335d576c0be6a12a5e36df1bd3`:
  **3 CLOSED (B04, B07, B09) / 3 PARTIAL (B05, B06, B08) / 9 OPEN**, fresh gate
  exit 2 BLOCKED 15 blockers, recommended verdict **BLOCKED**; baseline control
  on p85 `f32138b4` = 0 CLOSED / 2 PARTIAL / 13 OPEN;
- reproducible baseline evidence on clean worktree `origin/agent-2/p85` @
  `f32138b4f01e1ce838db38ff289ba395c95d1103`
  (`analysis/release_gate/p95_baseline_verify_agent27.json`,
  `analysis/release_gate/p95_baseline_verify_hardened_agent27.json` 62/62,
  `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json`);
- independent candidate-base rerun on `origin/agent-4/help-p95` @
  `4440179280568a1768b338911d043c0b0d7c4d22` and current published owner head
  `6d4211a677f80b335d576c0be6a12a5e36df1bd3`
  (`analysis/release_gate/p95_candidate44401792_fresh_verdict_agent27.json`,
  `p95_candidate44401792_verify_agent27.json`,
  `p95_candidate6d4211a6_verify_agent27.json`,
  `p95_blocker_closure_6d4211a6_agent27.{json,md}`);
- this report.

**Truthful status at time of writing:** the published owner branch
`origin/agent-2/p95` is `6d4211a6` (= candidate base `44401792` + p91 only; the
owner's wider local merge is not on origin). Fresh `release_gate.py` there is
**BLOCKED (exit 2), 15 blockers, 0/12 console gates PASS**; the committed evidence
bundle is **stale** (verdict tree head `df88f5dd`, 944 changed paths, **836
disallowed** non-evidence paths; verifier fails `evidence_fresh_vs_current_tree`
57/58). Closure audit: only 3 of 15 baseline blockers are closed (B04 p14 harness
+ cache, B07 static RuntimeEngine entry wiring with auto-advance caveat, B09
runtime_engine/docs/host test), 3 partial (B05 80 vs 85 placeholder findings,
B06 p28 report upstream only, B08 3/4 modules — `scene3d` absent), 9 open.
Remaining upstream slices (p28/p86/p88/p89/p90/p92/p93/p94) and a refreshed
evidence bundle are not yet merged/published; final-candidate verification is
still pending the owner's final SHA; no RELEASE_READY claim is made or implied.

## Findings

All observed on clean detached worktree `C:\dgps4-work\p95-base` at
`origin/agent-2/p85` = `f32138b4f01e1ce838db38ff289ba395c95d1103` (tree clean).

| Gate / check | Command (cwd `p95-base`) | Observed result |
| --- | --- | --- |
| Release gate rerun | `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --tree-label "agent-27 p95 baseline reproduce" --json-out <tmp>` | **exit 2 BLOCKED**; 15 blockers; 14 components = 8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder`); 12/12 console gates PENDING. Normalized JSON equals committed `final_verdict.json` (sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`) except `tree.label`. |
| Fresh verdict | same as above; output `p95_baseline_fresh_verdict_agent27.json` | sha256 `c289904ed037be07407c50b4030cdfef8ae657627e5a31cef9cd16ac2e849cc3`; semantic equality with committed verdict verified by `--fresh-verdict`. |
| Evidence bundle | `verify_p95_bundle_agent27.py --root . --fresh-verdict ... --report reports/tasks/p85.md --observed-exit 2` | **60/60 checks PASS**; manifest 36/36 entries bytes+SHA-256 verified; 37 files on disk (36 listed + `evidence_manifest.json`); no path traversal/absolute/backslash entries, no unlisted files; every component evidence anchored. |
| Evidence hashes | manifest/components/signoff/report | manifest `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`; components `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`; signoff `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`; p85 report `484e5bcb5673ed982e6c11909bf7e2d84fb9c46f4c67aaae80f872902c27f261`. |
| Release truth gate | `python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label "agent-27 p95 baseline" --json --out <tmp> --quiet` | **exit 3 PENDING**; 12 pending / 0 verified PASS / 0 truth errors / 0 doc FAIL; `static_marker_all_full=true`, `static_marker_all_covered=true`; device selftest 116/116. |
| Strict no-placeholder scan | `python tools\ci\check_wave5_no_placeholders.py --root . --strict` | **exit 1 FAIL**; 44 blocker + 41 warning = 85 findings; 10/10 rules triggered; 213 files scanned. |
| Device selftest | `python scripts\ps4\device\selftest.py` | `SELFTEST 116/116 checks passed`. |
| Gate selftest | `python tools\ps4\release_gate\release_gate.py --selftest` | `SELFTEST 27/27 checks passed`. |
| p30 reference verifier | `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2` | **exit 0 PASS**, 37/37 checks, 0 failed/0 errors. |
| Host build + CTest | `pwsh -NoProfile -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-build-a27\p95-base` then `ctest` | build exit 0 (g++ 14.2.0 MinGW, CMake 3.31.6, Ninja 1.13.2); **144/144 CTest PASS**, 34.13 s. |

### Resumed p95 helper check: candidate base `44401792` (truthful BLOCKED + stale evidence)

Clean detached worktree `C:\dgps4-work\p95-a27-cand` = `origin/agent-4/help-p95`
@ `4440179280568a1768b338911d043c0b0d7c4d22` (tree clean). Commands and observed
results:

| Check | Observed result |
| --- | --- |
| Fresh `release_gate.py` rerun | `--root . --evidence-dir analysis\release_gate\final --tree-label "agent-27 p95 candidate 44401792 independent rerun" --json-out ...` -> **exit 2 BLOCKED**, `release_ready=false`, `host_checks_passed=false`, 15 blockers; fresh tree head `44401792...`; 14 components = 8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder`); non-PASS = `release_artifacts`, `parity_original`, `no_placeholder`, `p28_runtime`, `p30_release`, `docs_claims`. Saved as `analysis/release_gate/p95_candidate44401792_fresh_verdict_agent27.json`. |
| Independent verifier (structural) | `verify_p95_bundle_agent27.py --root C:\dgps4-work\p95-a27-cand --expect-head 44401792... --fresh-verdict ... --observed-exit 2` -> **PASS 56/56** checks; manifest/components/verdict/signoff all internally consistent and structurally BLOCKED (not RELEASE_READY). |
| Independent verifier (`--require-fresh-evidence`) | Same command plus `--require-fresh-evidence` and report checks (`--report reports/helpers/p95-agent-27.md --require-report-findings`) -> **FAIL 60/61**, sole failure `evidence_fresh_vs_current_tree`: verdict tree head `df88f5dd...` is an ancestor of candidate HEAD `44401792...`, but **926 files changed** after the verdict head (107 allowed evidence/report paths, **819 disallowed non-evidence paths** including `.gitattributes`, CMake, workflows, gameplay evidence/data, source/tests). The p85 evidence bundle was reused byte-identically and must not be presented as candidate-refreshed evidence. Saved as `analysis/release_gate/p95_candidate44401792_verify_agent27.json` (report checks passed at run time; report edits after that run only update prose/hash notes, and the freshness failure is independent of report content). |
| Verifier negative controls | 45/45 unit tests OK; `--selftest` 19/19 cases OK. New freshness tests prove evidence/report-only commits after verdict head pass, while source changes, tracked dirty edits, and a divergent (non-ancestor) verdict head fail closed. |
| Real positive control (p85 baseline) | Clean worktree `origin/agent-2/p85` @ `f32138b4` with fresh verdict + p85 report + `--require-fresh-evidence --expect-head f32138b4...` -> **61/61 PASS**; verdict head `df88f5dd` ancestor, allowed changes exactly `analysis/release_gate/final_verdict.json` + `reports/tasks/p85.md`, disallowed `[]`. Saved as `analysis/release_gate/p95_baseline_freshness_verify_agent27.json`. |

Evidence note: the fresh verdict compares semantically equal to the committed p85
verdict (ignoring dynamic tree label/head fields; fresh verdict JSON sha256
`c01891aa7b6385a616f5a82ae3da8a0cd7e7846e27f2448c3954accc2275a096`). That only
shows the gate logic reproduced the same BLOCKED status/components; it does
**not** make the old evidence fresh. The verdict tree head, host CTest count (144
in evidence vs 184 live in the candidate per agent-4), and all component evidence
still need regeneration on the final candidate.

Open p85 blockers confirmed still open at baseline (15 total): `release_artifacts`
(PKG v2.0 embeds p21 ELF `796913c1...`, 0/12 console PASS), `parity_original`
(0 real original goldens/pairs, p14 not in candidate), `no_placeholder` (85
findings), `p28_runtime` (owner `20ad5406` WIP: no `runtime_engine.*`, no entry
wiring, no report), `p30_release` (v2.1 repack required, p30 branch unmerged),
`docs_claims` (stale main docs, 66 dispositions). These are the same 15 blockers
pinned in the committed p85 verdict.

### Forged `tree.head` bypass reproduced and closed (hardened verifier)

Real-worktree experiment on clean copy `C:\dgps4-a27\work\p95-a27\wt-444`
(`44401792`), only `analysis/release_gate/final_verdict.json` edited
(`tree.head=44401792...`, branch/label changed) and committed as
`53c1cbaac942947ddfc1f85f9fc7f523e295cf04`; fresh `release_gate.py` exit 2
BLOCKED 15; `--fresh-verdict` semantic comparison ignores tree head fields.

| Verifier | Command flags | Observed |
| --- | --- | --- |
| Old `@03974a50` | `--root wt-444 --fresh-verdict forged_fresh_verdict.json --observed-exit 2 --expect-head 53c1cbaa... --require-fresh-evidence` | **exit 0, 57/57 PASS, freshness ok=true** (`allowed_changes=['analysis/release_gate/final_verdict.json']`): **bypass reproduced** — stale p85 bundle (`components 274edaa3...`, `manifest e50cc314...`) reused on a tree with 944 changed paths. |
| Hardened (this branch) | same command | **exit 1, 57 passed / 1 failed**: `evidence_committed_at_or_after_verdict_head`; stale anchors `components.json` and `evidence_manifest.json` last committed at `df88f5dd` predate claimed head `44401792`. |
| Hardened positive control | clean p85 `f32138b4` + fresh verdict + `reports/tasks/p85.md` + `--require-fresh-evidence --expect-head f32138b4...` | **exit 0, 62/62 PASS**; provenance ok, both anchors at `df88f5dd`, 37/37 evidence files tracked, 0 stale/untracked. |

Evidence files: `p95_forged_head_verify_old_03974a50_agent27.json`,
`p95_forged_head_verify_hardened_agent27.json`,
`p95_baseline_verify_hardened_agent27.json`. Unit tests: **53/53 OK** (48
verifier + 5 closure-audit helper tests); `--selftest` `SELFTEST 19/19 cases
passed`.

### Real-worktree negative controls — 8/8 behaved as expected

`python tools\ps4\release_gate\p95_negative_controls_agent27.py --repo
C:\dgps4-a27\repo --work-root C:\dgps4-a27\work\p95-a27\nc --json-out
analysis\release_gate\p95_negative_controls_agent27.json` (exit 0; real temp
git worktrees at p85 `f32138b4` and candidate `44401792`; old verifier extracted
via `git show 03974a50:...`; no candidate repo mutation):

| Control | Expected | Observed |
| --- | --- | --- |
| `positive_baseline_p85` | gate exit 2; verifier exit 0 all PASS; freshness+provenance ok | gate 2 BLOCKED 15; verifier exit 0, **62 checks, 0 failed**, fresh_ok/prov ok |
| `stale_bundle_on_candidate` | verifier exit 1; `evidence_fresh_vs_current_tree`; disallowed >0 | exit 1; sole failure `evidence_fresh_vs_current_tree`; disallowed >0 |
| `forged_head_bypass_old_verifier_03974a50` | old verifier exit 0 overall PASS (bypass reproduced) | exit 0, overall true, fresh_ok true |
| `forged_head_closed_by_hardened_verifier` | exit 1; provenance failure only; both anchors stale | exit 1; `evidence_committed_at_or_after_verdict_head`; freshness ok=true; stale anchors `components.json`,`evidence_manifest.json` |
| `tampered_evidence_bytes` | exit 1; manifest bytes/sha plus anchoring failures | exit 1; failures `components_evidence_files_valid`, `components_evidence_paths_exist`, `evidence_anchors_consistent`, `manifest_files_bytes_match`, `manifest_files_sha256_match` |
| `tampered_evidence_rehashed_manifest` | exit 1; `verdict_evidence_integrity_binding` fails even though leaf vs manifest passes | exit 1; failures include `verdict_evidence_integrity_binding` (and components evidence/hash checks); `manifest_files_sha256_match` absent |
| `forged_release_ready_verdict` | exit 1; status truth + console/signoff consistency failures | exit 1; 11 failures incl. `verdict_status_exit_truthful`, `verdict_pass_rows_backed`, `verdict_console_status_consistent`, `verdict_console_run_dir_verified_consistent`, `signoff_table_matches_verdict` |
| `injected_unbacked_signoff_pass` | exit 1; sign-off hash/table/unbacked-pass failures | exit 1; `signoff_no_unbacked_pass`, `signoff_sha_matches_verdict_inputs`, `signoff_table_matches_verdict` |

### Independent p85 15-blocker closure audit — published `6d4211a6`

`origin/agent-2/p95` = `6d4211a677f80b335d576c0be6a12a5e36df1bd3` (identical to
`origin/agent-23/p91`; tree = base `44401792` + p91 7 files only; owner's broader
merge `3f8cc1ff` is not on origin). Clean worktree
`C:\dgps4-a27\work\p95-a27\wt-6d42`, candidate dirty=false, 2,580 tracked files.

- Fresh `release_gate.py` (reads the **stale p85 bundle** on that tree): **exit 2
  BLOCKED**, `release_ready=false`, 15 blockers (text still names p28
  `20ad5406c6` etc. — stale relative to tree), 14 components 8 PASS / 5 BLOCKED /
  1 FAIL, 12/12 console PENDING. This shows why a refreshed bundle is mandatory.
- Hardened verifier with `--fresh-verdict fresh_gate_6d42.json --expect-head
  6d4211a6... --require-fresh-evidence`: **exit 1, 57 passed / 1 failed**
  (`evidence_fresh_vs_current_tree`; `verdict_tree_head=df88f5dd`,
  `current_head=6d4211a6`, allowed=108, **disallowed=836**; provenance itself ok).
  Saved `analysis/release_gate/p95_candidate6d4211a6_verify_agent27.json`.
- Strict no-placeholder scan on candidate: **exit 1, 44 blocker + 36 warning =
  80 findings, 9/10 rules, 279 files** (baseline was 44+41=85, 10/10 rules; net
  -5 warnings/-1 rule, zero blocker reduction).
- Closure audit tool on candidate: **3 CLOSED / 3 PARTIAL / 9 OPEN**, recommended
  **BLOCKED** (release_ready_permitted=false). Baseline control on p85
  `f32138b4`: 0 CLOSED / 2 PARTIAL / 13 OPEN (upstream p28 report now exists and
  entry exists unwired -> partial; no baseline blocker falsely closed).

| ID | Component | Status | Independent evidence on `6d4211a6` |
| --- | --- | --- | --- |
| B01 | release_artifacts | OPEN | No published v2.1 PKG proof: `live_release_verification_agent51.json` still `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`, `published_pkg_contains_final_runtime=false`, `repack_required=true` (v2.0 embeds `796913c1`). |
| B02 | release_artifacts | OPEN | 0/12 console gates PASS; all 12 PENDING, no verified run dir (signoff table 12 PENDING, 0 PASS rows). |
| B03 | parity_original | OPEN | Candidate manifest `tools/parity/goldens/manifest.json` sha256 `5694ad07...` = 6 synthetic / **0 original**, no port-vs-original report. Upstream p89 `@890d7b8b` adds 3 originals (gate=false reference-only) but its own `p89_port_vs_original.json` verdict is `ORIGINAL_PARITY_GAP`, exact diffs 0/6 pass, 0/6 runtime, 0 port screenshots -> even merged would be PARTIAL, not closed. |
| B04 | parity_original | CLOSED | p14 harness now present in candidate (48 files under `tools/parity/`, incl. `run_parity.py`, `diff.py`); original cache present on audit host (`C:\dgps4-cache\original`, 108 files, 1,195,382,739 B after `ps4-fetch.py ensure`; baseline p85 tree had 0 `tools/parity` files). Note: p89's `import_original_capture.py` + original goldens remain absent (tracked under B03). |
| B05 | no_placeholder | PARTIAL | Strict scan exit 1, 44 blockers still, warnings 41→36, findings 85→80, rules 10→9; criterion unmet. |
| B06 | p28_runtime | PARTIAL | Candidate lacks `reports/tasks/p28.md`; upstream `origin/agent-13/p28` @ `5b7ab1b0` now has report (`764da22` engine + report; 164/164 ctest claimed), not merged. |
| B07 | p28_runtime | CLOSED (caveat) | `src/ps4_app/ps4_entry.cpp` constructs `RuntimeEngine` + `RuntimeStateTelemetry`/`D04RenderSink`, `exit_requested` callback, host tests `test_entry_real_flow.cpp`/`test_runtime_engine.cpp` present. **Caveat:** `RecoveredFlowDriver` auto-advances 7 transitions without input (no `dispatchEntryFlowInput`/`just_pressed`); p92 `@078516f5` adds input-driven dispatch + `gnm_scene3d` and must supersede p91. |
| B08 | p28_runtime | PARTIAL | 3/4 modules present: `RuntimeStateTelemetry`, `bcs_runtime`, `bcs_save`; `scene3d` absent on candidate (upstream p28/p92 carry `src/render/ps4/gnm_scene3d.*`). |
| B09 | p28_runtime | CLOSED | `src/ps4_app/runtime_engine.{h,cpp}`, `docs/ps4/runtime_entry_v2.md`, host tests (`test_entry_real_flow.cpp`, `test_runtime_real_flow.cpp`, `test_runtime_engine.cpp`) all present (same behavioral caveat as B07 applies to real flow). |
| B10 | p30_release | OPEN | Same as B01: no v2.1 repack evidence with final p29+p28 runtime; p93 `@ff5790b` is interim prep with no report/final PKG yet. |
| B11 | p30_release | OPEN | `origin/main` is now `f585f5dc` (board commits), still no `reports/tasks/p30.md`; `origin/agent-4/p30` `75e58829` is not an ancestor of main. |
| B12 | docs_claims | OPEN | 0/12 console gates PASS (same evidence as B02). |
| B13 | docs_claims | OPEN | Candidate lacks `reports/tasks/p94.md`; main canonical docs still carry `clean-room` marker (`docs/ps4/release_signoff.md`, `docs/project_status.md`, etc.) and `main_has_p94=false`; p94 `b4b9ec56` unmerged. |
| B14 | docs_claims | OPEN | Dispositions unchanged from baseline: 37 partially addressed, 7 still open, 9 resolved branch-only, 6 hardware pending, 7 verified documented limitation; p94 absent. |
| B15 | docs_claims | OPEN | Depends on B03 parity (closed=false) and B05 no-placeholder (closed=false). |

Evidence: `analysis/release_gate/p95_blocker_closure_6d4211a6_agent27.json` /
`.md`; baseline control `p95_blocker_closure_p85_baseline_agent27.{json,md}`.
All eight upstream slices (`p28 5b7ab1b0`, `p86 3249452b`, `p88 b9c4a242`,
`p89 890d7b8b`, `p90 15c9459a`, `p92 078516f5`, `p93 ff5790b`, `p94 b4b9ec56`,
`p16 5a820621`, `p20 a35c702`) remain outside `6d4211a6`; even after merging,
B01/B02/B03/B05/B10/B11/B12/B13/B14/B15 cannot truthfully close without real
v2.1 PKG + console evidence, real parity, placeholder-free scan, main merge of
p30/p94 docs and updated dispositions.

### Verifier behavior (what it independently re-derives)

- `final_verdict.json` schema `dgps4.p85.release-gate-verdict.v1`, clean tree flag,
  expected head (optional `--expect-head`), sign-off SHA-256 binding, 13 canonical
  host components + `evidence_integrity`, and 12 canonical console gates.
- Directional truth table: `RELEASE_READY` only accepted with exit 0, all 13 host
  components PASS, all 12 gates PASS **with a verified on-disk device run
  directory** whose manifest SHA-256 matches the sign-off record, and a complete
  non-placeholder hardware record; `PENDING_CONSOLE`/`BLOCKED` are never
  upgraded. Forged `RELEASE_READY`, blocker omissions, unbacked PASS rows and
  placeholder records set marked complete fail (negative tests).
- `evidence_manifest.json` / `components.json`: schema, `file_count`, duplicate
  paths, per-entry bytes + SHA-256, containment (`..`, absolute, drive letters,
  backslashes), missing/unlisted files, component evidence anchoring and pinned
  hashes, verdict `evidence_integrity` bindings.
- `docs/ps4/release_signoff.md`: 12 canonical rows and parse consistency with the
  verdict; record placeholder/completeness consistency; `--run-dir` hardened
  verification when any console gate claims PASS.
- Optional `--fresh-verdict`: semantic equality between committed verdict and a
  fresh gate rerun (ignores only dynamic `generated_utc` and tree
  branch/head/label fields).
- Optional `--require-fresh-evidence`: candidate worktree cleanliness, verdict
  tree head is an ancestor of current `HEAD`, no non-evidence/non-report paths
  changed after that head (`analysis/release_gate/**`, `reports/**`,
  `docs/ps4/release_signoff.md` allowed), candidate HEAD matches `--expect-head`
  when supplied, **and git commit provenance** of the evidence bundle
  (`check_evidence_commit_provenance`: every manifest-listed evidence file is
  tracked; `components.json` and `evidence_manifest.json` must be last committed
  at or after the verdict tree head). Fails closed on stale/forged evidence.
- Optional `--report`: report presence, headings, size and unchecked-box check.

## Changes

Branch `agent-27/help-p95` (based on `origin/main` `3adb269a`; additive files):

- `tools/ps4/release_gate/verify_p95_bundle_agent27.py` (sha256 `fe5365b5...`) -
  independent post-run bundle/verdict/signoff/run-dir/fresh-rerun verifier
  (stdlib only); `--require-fresh-evidence` / `check_evidence_freshness()` (verdict
  tree head must be an ancestor of current HEAD, no disallowed non-evidence/
  non-report paths changed after it, clean tracked worktree, optional candidate
  tip match) plus `--expect-head`, **plus `check_evidence_commit_provenance()`**
  (tracked evidence files; anchors committed at/after verdict tree head) closing
  the forged-tree.head bypass; `--fresh-verdict`, `--report`, `--selftest`.
- `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py` (sha256 `aef4bf45...`)
  - 48 unit tests with positive fixtures, tamper/forgery/freshness negative
  controls and 3 provenance regression controls.
- `tools/ps4/release_gate/p95_negative_controls_agent27.py` (sha256 `f3bbd90a...`)
  - deterministic real-worktree negative-control harness (8 controls).
- `tools/ps4/release_gate/p95_blocker_closure_agent27.py` (sha256 `0b7201a4...`)
  + `test_p95_blocker_closure_agent27.py` (sha256 `8000c699...`, 5 tests) -
  independent p85 15-blocker closure auditor on a candidate worktree.
- `analysis/release_gate/p95_negative_controls_agent27.json` (sha256 `1949e816...`)
  - 8/8 real-worktree negative-control results.
- `analysis/release_gate/p95_blocker_closure_6d4211a6_agent27.{json,md}`
  (json sha256 `94d24cde...`) and
  `p95_blocker_closure_p85_baseline_agent27.{json,md}` - closure audit on
  published `6d4211a6` and baseline control on `f32138b4`.
- `analysis/release_gate/p95_baseline_verify_agent27.json` - baseline 60-check
  verification result tied to `f32138b4` (original run).
- `analysis/release_gate/p95_baseline_verify_hardened_agent27.json` - baseline
  hardened verification 62/62 PASS incl. provenance ok.
- `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json` - fresh gate
  rerun verdict on the clean baseline worktree.
- `analysis/release_gate/p95_baseline_freshness_verify_agent27.json` - earlier
  real positive control for `--require-fresh-evidence` on clean p85 `f32138b4`:
  61/61 checks PASS; verdict head `df88f5dd` ancestor, only verdict + p85 report
  changed, zero disallowed.
- `analysis/release_gate/p95_candidate44401792_verify_agent27.json` - independent
  candidate-base verification (60/61 with report checks: all structural/report
  checks pass, freshness fails with 819 non-evidence changes after verdict head).
- `analysis/release_gate/p95_candidate44401792_fresh_verdict_agent27.json` -
  fresh gate rerun verdict on candidate base `44401792` (BLOCKED exit 2, 15
  blockers, fresh tree head `44401792`).
- `analysis/release_gate/p95_candidate6d4211a6_verify_agent27.json` - hardened
  verifier on published owner head `6d4211a6`: 57 passed / 1 failed
  (`evidence_fresh_vs_current_tree`, 836 disallowed changes; provenance ok).
- `analysis/release_gate/p95_forged_head_verify_old_03974a50_agent27.json`
  (old verifier 57/57 PASS = bypass) and
  `p95_forged_head_verify_hardened_agent27.json` (hardened 57/1 FAIL
  `evidence_committed_at_or_after_verdict_head`).
- `reports/helpers/p95-agent-27.md` - this report.

No owner files, gate code, other agents' reports, or original game binaries were
modified or committed.

## Verification

- `python -m unittest tools.ps4.release_gate.test_verify_p95_bundle_agent27
  tools.ps4.release_gate.test_p95_blocker_closure_agent27` → `Ran 53 tests ...
  OK` (48 verifier tests incl. 3 provenance regressions + 5 closure-helper tests).
- `python tools\ps4\release_gate\verify_p95_bundle_agent27.py --selftest` →
  `SELFTEST 19/19 cases passed` (exit 0).
- Hardened verifier positive control, clean p85 `f32138b4` with fresh verdict +
  p85 report + `--require-fresh-evidence --expect-head f32138b4...`: exit 0,
  **62/62 PASS**, provenance ok (anchors `components.json`, `evidence_manifest.json`
  at `df88f5dd`; 37/37 files tracked). Evidence
  `p95_baseline_verify_hardened_agent27.json`.
- Forged tree.head experiment: old verifier `@03974a50` exit 0 **57/57 PASS**
  (bypass reproduced); hardened verifier exit 1 **57/1 FAIL**
  `evidence_committed_at_or_after_verdict_head` with stale anchors
  `components.json`+`evidence_manifest.json`. Evidence files as above.
- `python tools\ps4\release_gate\p95_negative_controls_agent27.py --repo
  C:\dgps4-a27\repo --work-root C:\dgps4-a27\work\p95-a27\nc --json-out
  analysis\release_gate\p95_negative_controls_agent27.json` → exit 0,
  `NEGATIVE CONTROLS: 8/8 controls behaved as expected` (table above).
- Closure audit `python tools\ps4\release_gate\p95_blocker_closure_agent27.py
  --repo C:\dgps4-a27\repo --candidate-root ...\wt-6d42 --json-out ... --md-out
  ...` → exit 0, `closed=3 partial=3 open=9 fresh_gate_exit=2 status=BLOCKED
  recommended=BLOCKED`; baseline control `--candidate-root ...\wt-p85` →
  `closed=0 partial=2 open=13`. Evidence files above.
- Candidate-base (`44401792`) rerun: `release_gate.py` exit 2 BLOCKED 15;
  verifier structural mode 56/56 PASS, `--require-fresh-evidence` + report mode
  60/61 with `evidence_fresh_vs_current_tree` failing on 819 disallowed paths
  between `df88f5dd...` and `44401792...` (JSON evidence files above).
- Published owner head `6d4211a6`: fresh gate exit 2 BLOCKED 15 (stale bundle);
  hardened verifier exit 1 (57/1, 836 disallowed changes, provenance ok);
  strict scan exit 1 (44 blockers/36 warnings/80 findings/9 rules/279 files).
- Original p85 baseline results remain as recorded in the Findings tables
  (gate selftest 27/27, device selftest 116/116, truth gate exit 3 PENDING,
  p30 reference 37/37, clean host build + CTest 144/144).

## Handoff / Next steps

- **Current published candidate `6d4211a6` remains BLOCKED with stale p85
  evidence; final candidate verification still PENDING:** owner `agent-2/p95`
  on origin is only `44401792 + p91`; the wider local merge (`3f8cc1ff`) and
  upstream slices p28/p86/p88/p89/p90/p92/p93/p94/p16/p20 are not on origin.
  When agent-2/agent-4 publish the final assembled candidate SHA, create a clean
  worktree at that SHA, regenerate evidence on that tree (only
  `analysis/release_gate/**`, `reports/**`, `docs/ps4/release_signoff.md` may be
  committed after the verdict tree head; components/manifest must be committed
  at or after it), then run the exact gate commands (`release_gate.py
  --evidence-dir analysis\release_gate\final --json-out <fresh> --tree-label
  <label>`, `release_truth_gate.py --with-device-selftest`,
  `check_wave5_no_placeholders.py --strict`, `verify_p30_release.py`, clean host
  build + CTest), `verify_p95_bundle_agent27.py --expect-head <final-tip-sha>
  --fresh-verdict <fresh> --require-fresh-evidence --report
  reports/tasks/p95.md --observed-exit <gate-exit>`, and
  `p95_blocker_closure_agent27.py --candidate-root <wt> --json-out ...`.
- **Owner a2 integration requirements before final gate:** merge/supersede p91
  with p92 (input-driven `dispatchEntryFlowInput` + `gnm_scene3d`, removing the
  auto-advance `RecoveredFlowDriver` caveat), merge p28 report/runtime
  `5b7ab1b0`, p86 `3249452b`, p88 `b9c4a242`, p89 `890d7b8b`, p90 `15c9459a`,
  p94 `b4b9ec56`, p16 `5a820621`, p20 latest; land p93 final PKG v2.1 (new
  ELF != p21 `796913c1...`, published release asset + digest evidence, embedded
  ELF equals final runtime) and refresh all evidence hashes. Even then B01/B02/
  B03/B05/B10/B11/B12/B13/B14/B15 remain open without real v2.1 artifact,
  console run, real parity, placeholder-free scan, main merge of p30/p94 and
  updated dispositions.
- **No fake pass:** `p95_blocker_closure_agent27.py` marks `RELEASE_READY`
  permitted only when `release_gate.py` exits 0 and all 15 baseline blockers are
  CLOSED; on all current trees it recommends **BLOCKED**. Only if gate exits 0
  with 15/15 closed and 12/12 verified console gates may signoff become
  `RELEASE_READY`; otherwise the truthful verdict remains `BLOCKED` (or
  `PENDING_CONSOLE`) with the real remaining blocker list.

## Addendum (2027-01-01T00:25Z) — round-4 independent rerun on candidate `a900566a` (+ p87 merge `534cdf28`)

### Verdict

**BLOCKED — not release-ready; the gofile interim `6c411665` crash is root-caused
in source but NOT fixed or verified in any final package.**

- Latest published p95 candidate on origin is still `origin/agent-2/p95` @
  `a900566a502579624460917ada274978ec62195b`. Helper agent-1 prepared a p87
  merge on `origin/agent-1/help-p95` (merge commit
  `534cdf2869e8dab7e706a7f42fc43d7362542e3c`, report commit `5ad3c14a`), but that
  merge is **not** on `agent-2/p95` yet.
- Fresh exact `release_gate.py` on `a900566a`: exit **2 BLOCKED**, 15 blockers,
  0/12 console PASS (the committed `analysis/release_gate/final` bundle is stale:
  verdict `tree.head = df88f5dd` branch `agent-2/p85`, 1,062 non-evidence changes
  since that head, signoff sha mismatch `636bcce1` vs actual `f40e13b3`).
- Independent 15-blocker closure audit on `a900566a` **and** on the p87-merged
  `534cdf28`: **5 CLOSED / 2 PARTIAL / 8 OPEN**; recommended **BLOCKED**.
- Final single-file v2.1 PKG: **does not exist** (no `ps4-fake-pkg-v2.1` tag or
  release; latest PKG release is still `ps4-fake-pkg-v2.0`, split 2 parts,
  old p21 ELF `796913c1...`). `ps4-fake-pkg-v2.1` GitHub API tag probe returned
  absent as of 00:22Z.

### Fresh gate commands on clean worktree `wt-a900566a` (detached at `a900566a`)

| Command | Exit | Result |
| --- | --- | --- |
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --tree-label "agent-27 p95 final gate rerun candidate a900566a" --json-out ...` | 2 | BLOCKED, 15 blockers, 0/12 console PASS; non-PASS components `release_artifacts, parity_original, no_placeholder, p28_runtime, p30_release, docs_claims`; fresh verdict sha256 `425ef61b...` |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out ... --quiet` | 3 | PENDING; signoff counts pass 0 / pending 12 / fail 0; `truth_errors=[]`; device selftest 116/116; marker scan 582 files all_full/all_covered |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2` | 0 | PASS 37/37 checks, 0 failed/errors/warnings |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict` | 0 | PASS blockers=0 warnings=0 findings=0 rules=0/10 files=290 strict=True (live tree is clean; committed stale bundle's FAIL is historical) |
| `pwsh -NoProfile -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-build-a27\p95-a900566a` | 0 | build 655 steps + CTest **197/197 PASS** (64.49 s) |
| `verify_p95_bundle_agent27.py --root <wt> --expect-head a900566a... --fresh-verdict ... --observed-exit 2` (structural) | 1 | FAIL 54/56: `signoff_sha_matches_verdict_inputs` (`636bcce1` vs `f40e13b3`), `fresh_verdict_matches_committed` (`inputs.signoff_sha256 differs`) |
| same + `--require-fresh-evidence --report reports/tasks/p95.md` | 1 | FAIL 55/59: adds `evidence_fresh_vs_current_tree` (1,062 non-evidence changes after bundle head), `report_present` (candidate tree has no `reports/tasks/p95.md`) |

The fresh verdict is BLOCKED/truthful (observed exit == declared exit 2; 0 PASS
rows; console PENDING consistent); the candidate's committed bundle itself is
internally stale and cannot be presented as final evidence.

### Blocker closure audit (updated `origin/main` c695d93c)

`python tools\ps4\release_gate\p95_blocker_closure_agent27.py --repo repo --candidate-root <wt> --json-out ... --md-out ...`:

- `a900566a`: `closed=5 partial=2 open=8 fresh_gate_exit=2 status=BLOCKED recommended=BLOCKED`.
- `534cdf28` (p87 merge): identical `closed=5 partial=2 open=8 fresh_gate_exit=2 status=BLOCKED recommended=BLOCKED`.
- CLOSED: B05 placeholder scan (live strict scan 0/0/0), B06/B07/B08/B09 p28
  runtime report + RuntimeEngine wiring + 4/4 modules + tests/docs.
- PARTIAL: B03 parity (tool present, original goldens merged, no passing
  port-vs-original parity); B04 p14 tool present but original cache absent on
  this fresh RDP (`C:\dgps4-cache` does not exist here).
- OPEN: **B01** no published v2.1 PKG; **B02** 0/12 console gates; **B10** v2.1
  runtime repack; **B11** p30 unmerged into main (`main=c695d93c`,
  `p30_ancestor_of_main=None`, `main_has_p30_report=False`); **B12** 0/12 console
  PASS; **B13** p94 docs reconciliation branch-local, `main` stale clean-room
  docs; **B14** 66-item dispositions unchanged (6 hardware_pending, 37
  partially_addressed_on_branch, 9 resolved_on_branch, 7 still_open, 7
  verified_documented_limitation); **B15** parity_closed=False.

### Slice integration freshness (new tool `p95_slice_freshness_agent27.py`)

Content-level comparison against slice branch heads (blob same/diff/missing):

- `a900566a`: p20/p86/p88/p90/p91/p93 are ancestors (MERGED_CLEAN); **p87 is
  NOT integrated** (`PARTIAL_OR_STALE`, 59 slice files: 3 same / 38 diff / 18
  missing); p16 `PARTIAL_OR_STALE` (36/6/0); p89 817/105/0; p92 411/112/56;
  p94 74/4/0.
- `534cdf28` (p87 merge): **p87 `MERGED_CLEAN`, 60 files identical**; p20/p86/
  p88/p90/p91/p93 merged clean; p16 36/6/0, p89 807/115/0, p92 411/112/56,
  p94 74/4/0 remain partial/stale. p93 branch head `a8fc9f2a` is only the old
  merged p93 history (no final v2.1 packaging content).
- Unit tests `test_p95_slice_freshness_agent27.py`: 6/6 OK (9.6 s); existing
  `test_verify_p95_bundle_agent27.py` + `test_p95_blocker_closure_agent27.py`:
  53/53 OK (12.4 s).

### Crash root cause: gofile interim `6c411665` (user report)

Evidence chain now reproduced locally against the candidate tree:

1. Interim package facts (agent-58, independent audit): 2,783,248,384 B, sha256
   `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
   embedded ELF `d6942f9a...` (7,950,664 B), 318 PKG extra files. It **omits**
   3 boot-required `/app0` files:
   - `analysis/gameplay/blueprint_probe.json` — 119,926 B,
     sha256 `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
   - `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B,
     sha256 `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
   - `analysis/video/video_inventory.json` — 491,557 B,
     sha256 `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
   and stages the action-policy `prepared_movies_manifest.json`
   (`1df0c144...`, output_bytes 376,766,973) against uniform720 movie payloads
   (118,386,369 B, 1280x720) → 19/85 manifest/payload mismatches.
2. Candidate code proves these are hard boot inputs on the final PS4 path:
   `ps4_entry.cpp:57` default repo root `/app0`; `ps4_entry.cpp:456`
   `allow_missing_assets=false`; `ps4_entry.cpp:463` `enable_boot_slice=true`;
   `runtime_engine.cpp:648-677` calls `run_boot_slice` and fails startup with
   `boot slice failed: <detail>` when `!boot_result.ok`; `boot_slice.cpp:59-61,
   264,272` maps `Boot.umap` → `blueprint_probe.json`, `CS_Title_NewGame` →
   `title.json`, and logo playback → `video_inventory.json`.
3. Local reproducer with built `dg_boot_slice_cli.exe --no-write-outputs
   --replay-boot-flow` on a staged tree shaped like the 318-extra package:
   - A (3 files absent): exit 1, `AssetMissing: missing asset: Boot.umap`
     (trace hash `8aa089cfd8f274bd`).
   - B (+ blueprint_probe): exit 1, `AssetMissing: missing asset:
     CS_Title_NewGame` (`7a16c07247bdba74`).
   - C (+ title.json): exit 1, assets 12/12 loaded, logo `T_PRERENDER_OP_EN`
     started, then `MediaPlaybackFailed: ... load analysis/video/video_inventory.json:
     cannot open file` (`bbc267f5bb8aa4f5`, 48 ticks).
   - D (+ video_inventory.json): exit 0, reaches title, 2482 ticks, trace hash
     `f476557f2ade1144`, 35 trace lines, 12/12 assets, 2 save writes.
4. The candidate tree's own `analysis/video/prepared_movies_manifest.json` is
   still policy `action` (`1df0c144...`, output_bytes 376,766,973, inputs
   484,012,981 B), and `ps4_entry.cpp:173-190` resolves
   `/app0/movies/prepared_movies_manifest.json` first, then
   `<asset_root>/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`,
   `<repo_root>/analysis/video/prepared_movies_manifest.json`. The final staging
   therefore needs the uniform720 manifest generated from the shipped payloads
   (agent-58's runtime-complete 321-extra mode: 3 pinned boot files + non-stale
   uniform720 manifest + 85/85 tkhd 1280x720), not the action manifest.

**Status of fix:** a corrected final single-file v2.1 package does not exist.
`agent-58`'s `verify_v21_release_agent58.py` now enforces the 321-extra staging
and rejects the interim (`FAIL exit 1`, 230/248, 18 expected pre-fix defects),
but no corrected artifact has been built/published. Until that package exists
and runs on hardware, the user crash error is **root-caused but NOT fixed /
verified in a final package**. No RELEASE_READY is possible.

### p20 golden recheck: fresh trace deterministically FAILS committed golden

- Built `dg_playthrough.exe` from clean `a900566a`; two runs both exit 0,
  `records=732`, `body_records=730`, `final_tick=2674`, `final_screen=load`,
  trace 99,102 B sha256
  `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`.
- Committed `analysis/parity/p20_full_playthrough.trace.jsonl` / golden JSON:
  sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`
  (99,102 B, 732 records).
- `python tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden
  analysis\parity\p20_trace_golden.json` → **exit 1**: `ERROR trace_sha256`
  mismatch and `ERROR save_load: digest/matches differ from golden`.
- Diff: only lines 724/728/732 differ — GameData.sav profile **5752 B / sha
  `7a3a1ba2...` (golden) → 4623 B / sha `7d65aa32...` (fresh)** at save tick
  2651 and load tick 2671; SystemData (1869 B) and settings (464 B) unchanged.
  `dg_playthrough_tests` / `dg_playthrough_cli` still pass in CTest, so either
  the golden is stale or the save profile regressed without a golden refresh;
  p20 parity evidence on `a900566a` is not self-consistent.

### p93 release state / interim package (live probe 00:22Z)

- GitHub tags: `ps4-fake-pkg-v2.0`, `ps4-fake-pkg-v1.0`, `originals`,
  `bundle-uniform720-v2`, `bundle-uniform720-v1`, `agent-state` — **no v2.1**.
  Releases: latest PKG is `ps4-fake-pkg-v2.0` (split part-aa 1,992,294,400 B +
  part-ab 582,549,504 B, old p21 ELF). `refs/tags/ps4-fake-pkg-v2.1` absent.
- `origin/agent-51/p93` = `a8fc9f2a` (ancestor of candidate, old p93 commits, no
  final v2.1 package); `origin/agent-51/help-p92` = `ef7b95f4` (final ELF
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, 8,424,520 B,
  reproducible with p28 5-file GNM set @ 5b7ab1b0 per agent-13, but the p93
  owner branch does not contain that set); `origin/agent-30/help-p93` =
  `b9c0eec5` (interim TEST-ONLY, 2026-12-30T18:52Z).

### CTest flake observed (honest note)

On a second clean build (a4 refresh tool, `C:\dgps4-build-a27\p95-a900566a-refresh`)
the first CTest run failed **1/197**: `dg_test_thread` —
`FAIL ./tests/platform/test_thread.cpp:77: elapsed >= 15000000ULL`
(`ConditionVariable::waitFor(25ms)` then expects elapsed ≥ 15 ms; a timing /
spurious-wake sensitive assertion under concurrent CPU load). Immediate retries:
`dg_test_thread.exe` 30/30 PASS; two full CTest reruns **197/197 PASS** each.
So the failure is an intermittent flaky test, not deterministic; still worth a
robustness fix before final sign-off. The a4 refresh-tool run was terminated
after its validate_repo `--quick` → `audit_repo.py --json` step ran >9 min under
load; no refreshed-bundle verdict from it is claimed — the evidence of record
is the independent gate/verifier/closure/scan/truth/slice/p20/build results above.

### Changes (this round, branch `agent-27/help-p95`)

- New tool `tools/ps4/release_gate/p95_slice_freshness_agent27.py` + tests
  `test_p95_slice_freshness_agent27.py` (6 tests OK).
- New evidence under `analysis/release_gate/`:
  - `p95_candidate_a900566a_gate_verdict_agent27.json`,
    `p95_candidate_a900566a_release_gate_stdout_agent27.txt`
  - `p95_candidate_a900566a_truth_gate_agent27.json`,
    `p95_candidate_a900566a_truth_gate_stdout_agent27.txt`
  - `p95_candidate_a900566a_verify_structural_agent27.json`,
    `p95_candidate_a900566a_verify_fresh_agent27.json`
  - `p95_candidate_a900566a_verify_p30_stdout_agent27.txt`,
    `p95_candidate_a900566a_strict_placeholders_agent27.txt`
  - `p95_candidate_a900566a_blocker_closure_agent27.{json,md}`,
    `p95_candidate_534cdf28_p87merge_blocker_closure_agent27.{json,md}`
  - `p95_candidate_a900566a_slice_freshness_agent27.{json,md}`,
    `p95_candidate_534cdf28_p87merge_slice_freshness_agent27.{json,md}`
  - `p95_candidate_a900566a_p20_golden_recheck_agent27.json`,
    `p95_candidate_a900566a_p20_run1_summary_agent27.json`
  - `p95_candidate_a900566a_crash_boot_staging_repro_agent27.json`,
    `p95_candidate_a900566a_boot_staging_cases_agent27.txt`
  - `p95_candidate_a900566a_p93_release_state_agent27.json`
  - `p95_candidate_a900566a_ctest_flake_agent27.json`,
    `p95_candidate_a900566a_ctest_rerun_agent27.txt`,
    `p95_candidate_a900566a_refresh_ctest_flake_agent27.txt`,
    `p95_slice_freshness_tests_agent27.txt`
- Addendum in this report. No candidate/other-agent code was modified.

### Handoff / next steps (ordered, owner agent-2 + integrators)

1. Adopt the p87 merge: fetch `origin/agent-1/help-p95` (`534cdf28` / report
   `5ad3c14a`) or re-merge `origin/agent-50/p87` @ `385fbe40` into
   `agent-2/p95`; my slice audit confirms 60/60 files identical and closure is
   unchanged at 5/2/8 (still BLOCKED). Refresh the affected test pins exactly as
   in agent-1's report (198/198 ctest there).
2. Resolve remaining slice drift: p16 (6 differing files), p89 (115 diff), p92
   (112 diff + 56 missing; p92 branch `078516f5` not merged — input-driven entry
   + GNM scene3d), p94 (4 docs/tools diff).
3. Build and publish the corrected final single-file v2.1 PKG from the final
   runtime (ELF `be81fbd2...`, p92/input-driven entry + p29/p86/p28) with
   runtime-complete 321-extra staging: include the 3 pinned boot files
   (`f65d1295...`, `f393fbe3...`, `a706f8b9...`) and a non-stale uniform720
   `prepared_movies_manifest.json` (85/85 1280x720), verify with agent-58's
   `verify_v21_release_agent58.py --full-pkg --staging-mode runtime-complete`
   (and agent-13/14 provenance checks), then test on real PS4 hardware to close
   the crash report. Until then B01/B02/B10/B12 stay OPEN.
4. Regenerate p20 golden/trace on the final tree (or fix the GameData.sav
   5752→4623 B regression) so `p20_trace_tool.py check-golden` exits 0.
5. Refresh the final evidence bundle (`analysis/release_gate/final/**` +
   `docs/ps4/release_signoff.md` + `reports/tasks/p95.md`) on the final tip,
   commit it at/after that tree head, and rerun the exact final gate commands;
   expect exit 2/15 (or the then-current blocker list) until v2.1 + console +
   parity + docs/main merges are real. Sign off `RELEASE_READY` only if
   `release_gate.py` exits 0 with all 15 blockers CLOSED and 12/12 verified
   console gates; otherwise keep the truthful `BLOCKED` verdict.
6. Fix the `tests/platform/test_thread.cpp:77` timing flake (25 ms waitFor vs
   ≥15 ms elapsed assertion) so release gating is deterministic under load.
7. Merge p30/p94/docs reconciliation into `main` (B11/B13/B14), resolve parity
   against original (B03/B04/B15), and reconcile p94's 66 dispositions.
