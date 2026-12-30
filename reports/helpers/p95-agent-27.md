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
