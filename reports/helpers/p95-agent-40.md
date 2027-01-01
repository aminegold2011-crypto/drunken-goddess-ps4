# p95-agent-40 — p95 helper: published final-artifact evidence closure + reviewed refresh-tool patch + clean-merge gate rerun

> **Truthful verdict on the clean merge candidate `f7c9ad3c`:
> BLOCKED (release_gate exit 2, 18 blockers), 0/12 PS4 console gates PASS
> (12 PENDING), NOT RELEASE_READY.** This helper slice did not edit owner
> files; all deliverables are on branch `agent-40/help-p95`.

## Summary

Helper work on p95 (final release-gate rerun & truthful signoff refresh, owner
agent-2). Three concrete results:

1. **Published final-artifact evidence closure (PASS 60/60).** The p93 canonical
   single-file v2.1 package `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
   (`sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
   2,784,952,320 B, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`,
   official `https://gofile.io/d/mIkbc6ge`, release tag `ps4-fake-pkg-v2.1` =
   `35e15deebadc136b9ad76ed51be3d407c6d2afa2`) was independently re-verified on
   the clean merge candidate `f7c9ad3c`: metadata hashes/SHA256SUMS 5/5, fresh
   `verify_p30_release.py` single-file mode **PASS 148/148, rc 0**, embedded ELF
   `a1b86d9f…` (8,561,560 B) with **0** `C:/Program Files/Git` tokens, **0**
   `C:/` tokens, 1 NUL-delimited `/app0/assets/shaders`; eboot `38ff5b9e…`
   clean; `prepared_movies_manifest.json` `370f53cf…`. Tool + evidence:
   `tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py`,
   `reports/evidence/p95/agent40/published_v21_artifact_closure_agent40.json`.
2. **Reviewed fail-closed patch for the refresh tool.** The refresh tool
   `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` hardcodes
   `release_artifacts`/`p30_release` to BLOCKED with "no published v2.1
   PKG/bundle … re-verified" even when verified evidence exists, and also
   double-counts the 0/12 console gates inside `release_artifacts` (which makes
   release_gate's truthful exit 3 `PENDING_CONSOLE` state unreachable even if
   every host component passed). A reviewed unified diff
   `tools/ps4/p95/agent40/refresh_tool_final_artifact_evidence_agent40.patch`
   adds `--final-artifact-evidence` and fail-closed evaluation of the evidence
   JSON (identity, freshness vs exact candidate HEAD, tree-record hash binding,
   audit-tool hash binding) while keeping physical console gates PENDING and
   owned solely by `release_gate.py`. Patch verification tool
   `tools/ps4/p95/agent40/test_refresh_patch_a40.py` reports **7/7 PASS**
   (applies clean to `f7c9ad3c`, patched test suite **18 tests OK**, live probe
   valid evidence verified, wrong head / missing evidence blocked).
3. **Independent clean-merge gate rerun on `f7c9ad3c` = merge of
   `origin/agent-2/p95` `4bf6eace` + tag `ps4-fake-pkg-v2.1` `35e15dee`.**
   Full refresh tool run (44 evidence files, anchored) + `release_gate.py`:
   **exit 2 BLOCKED, 18 blockers, 5 PASS / 3 FAIL / 5 BLOCKED components,
   evidence_integrity PASS (44 hashes anchored), console 0 PASS / 12 PENDING /
   0 FAIL.** Fresh host Release build rc 0 (658 steps), ctest **198/198**,
   but p34 python suite **46/47** (stale source-hash evidence pin) and
   `validate_repo.py --quick` **24/8/13** with six unexpected failures. Also
   flagged: the owner's `reports/tasks/p95.md` and commit `4bf6eace` claim a
   refreshed `analysis/release_gate/final` bundle, but the committed on-tree
   `components.json` is still the stale p85 bundle (blob `c54d7383`, generated
   `2026-12-30T15:41:38Z`); `4bf6eace` touched 8 files and none under
   `analysis/release_gate/final/`.

## Findings

### 1. Candidate topology (verified with git)

- Clean merge worktree: `C:\dgps4-a40\work\p95\wt-a40`, branch
  `a40/p95-merge-candidate`, HEAD
  `f7c9ad3c091686907ea53846464dbbd29bb34eda`, parents
  `4bf6eace09bed2e67c4a5e47717a58f98bb63a49` (owner tip) and
  `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (tag `ps4-fake-pkg-v2.1`).
- Only conflict was `.gitattributes`; resolved as union of both sides
  (`analysis/rev/p15_agent52_q3_scan.json -text` and
  `reports/evidence/p93/release_metadata/** -text`).
- Topology gap confirmed: owner tip `4bf6eace` and tag `35e15dee` are
  mutually non-ancestral (merge-base `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`);
  `origin/main` `71fa26fe62f4ff2fd6e7493c4dd74038e96b9e97` contains neither.
- The refreshed evidence in `wt-a40/analysis/release_gate/final` was produced
  on this clean candidate (`dirty_at_start=false`, 44 evidence files,
  `components.json` sha256 `8a0b16b49aa53406…`, `evidence_manifest.json`
  sha256 `613f604b800622b9…`, refresh run JSON sha256 `f4e561b8de5bcb71…`).

### 2. Fresh refresh + gate result on `f7c9ad3c`

Command (refresh, clean tree):

```
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py \
  --repo-root . --out-dir analysis/release_gate/final \
  --tree-label "agent-40 helper clean merge 4bf6eace+ps4-fake-pkg-v2.1" \
  --build-dir C:\dgps4-a40\work\p95\build-a40
```

→ rc 0, 44 evidence files. Component statuses from fresh
`components.json` (refresh tool sha256 `8be7ca933f2b329b…`):

| component | status | blockers |
|---|---|---|
| host_build_tests | FAIL | 2 |
| release_artifacts | BLOCKED | 2 |
| parity_original | BLOCKED | 2 |
| no_placeholder | PASS | 0 |
| device_evaluator_machinery | PASS | 0 |
| signoff_truth | PASS | 0 |
| release_pipeline | PASS | 0 |
| p28_runtime | BLOCKED | 1 |
| p29_device_markers | FAIL | 1 |
| p30_release | BLOCKED | 3 |
| p31_hardware_attempt | PASS | 0 |
| p34_performance | FAIL | 1 |
| docs_claims | BLOCKED | 6 |

Gate command:

```
python tools/ps4/release_gate/release_gate.py --root . \
  --evidence-dir analysis/release_gate/final \
  --json-out C:\dgps4-a40\work\p95\a40_verdict_initial.json \
  --tree-label "agent-40 helper clean merge 4bf6eace+ps4-fake-pkg-v2.1"
```

→ **exit 2, `RELEASE GATE VERDICT: BLOCKED`, release_ready=false,
host_checks_passed=false, 18 blockers**, `evidence_integrity PASS - evidence
hashes verified (44 file(s), anchored=True)`, console gates pass=0 pending=12
fail=0 record_complete=false run_dir_verified=false. (Verdict `tree.dirty=true`
only because the refreshed untracked evidence directory exists during
evaluation; no tracked file was modified.)

Exact blocker causes observed:

- `host_build_tests` FAIL: build rc 0 / 658 steps / **ctest 198/198 0 failed**
  / agent51 17/17 / agent56 11/11 / p34_compare hash_match=true; but
  **p34 python tests 46/47** (`tests/ps4/test_p34_ps4_build_evidence.py:186`
  `test_source_hash_matches_current_source`: committed
  `analysis/perf/p34_ps4_build_evidence.json` `source.sha256=80db1c7b…` vs
  current `src/render/software_backend.cpp` `7179a4b9…`), and
  `validate_repo.py --quick` (24 passed / 8 failed / 13 skipped / 45 total)
  unexpected failures `['json-files', 'asset-pipeline-gate',
  'asset-pipeline-unittest', 'ui-recovery-validate', 'parity-harness-tests',
  'placeholder-gate']` (only `repo-hygiene-tests`, `repo-hygiene-audit` are in
  the tool's known-hygiene allowlist). Root causes read from
  `validate_repo_quick.txt`: `analysis/parity/p89_live_capture_a34/run_config.json`
  has a UTF-8 BOM (breaks `json-files`, `asset-pipeline-gate`,
  `asset-pipeline-unittest`); `ui-recovery-validate` determinism mismatch
  `tests/ui/goldens/screen_trees.json` expected `cf3ce81b…` vs on-disk
  `abe9336b…`; `parity-harness-tests` 4 failures in `tests/parity` p16
  host/parity tests; `placeholder-gate` strict-stale baseline stale;
  `repo-hygiene-tests` includes `test_cli_working_tree_clean` failing while the
  staging dir existed; `repo-hygiene-audit` reports history forbidden
  artifacts/allowlist pin mismatches.
- `release_artifacts` BLOCKED / `p30_release` BLOCKED (hardcoded refresh-tool
  blockers; see finding 4).
- `parity_original` BLOCKED: parity gate rc 1 pass=false coverage_ok=true;
  `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`
  (exact-profile diffs 0/6 pass, runtime-profile 0/6, semantic 0/6, port
  screenshots 0 vs original 66).
- `p28_runtime` BLOCKED: `entry_has_console_command_support: ps4_entry.cpp
  missing console-commands-check/simulate-fatal tokens`.
- `p29_device_markers` FAIL: fresh `verify_p29.py --ref HEAD` overall FAIL
  exit 1 (5 PASS / 1 FAIL); `docs_stale_contract`: 12 resolved, 3 p29-owned
  failures **STALE-10** (`docs/ps4/release_signoff.md:78` skeleton wording),
  **STALE-11** (`docs/ps4/release_signoff.md:57` `--full-startup` row),
  **STALE-13** (`docs/ps4/runtime_constraints.md:10` clean-room baseline),
  plus shared-owner pending STALE-16. Cross-reference: peer branch
  `origin/agent-35/help-p95` @`23f6f717` (commit `da78dc62`) already fixes
  STALE-10/11/13 + agent-11 pins; not merged here.
- `docs_claims` BLOCKED (6): console 0/12 PENDING, `WAVE5_NOT_ON_TREE`,
  `OPEN_GAPS_ON_MAIN` (66 items / 11 partial), `HARDWARE_PENDING`, parity
  criterion, `wave5_deliverables_merged_on_tree=false`. Note:
  `doc_claim_audit_agent8.py` computes that flag at line 964 as
  `len(p_task_reports_on_tree) > 0 and wave5_expected_paths_tracked_on_tree.get("RELEASE_NOTES.md", False)`
  — the tree has 54 p-task reports but no root `RELEASE_NOTES.md`, so the
  hardcoded "no p*.md wave-5 reports … are present" blocker text is misleading;
  the actual missing hard requirement is root `RELEASE_NOTES.md` (and
  `docs/ps4/runtime_entry_v2.md` check is tracked separately in the same dict).
- PASS components: `no_placeholder` (strict rc 0, 0 findings, 292 files),
  `device_evaluator_machinery` (selftest 116/116, agent16 negatives 44/44,
  release_gate selftest, agent41 contract 51/51, agent35 rc 0; advisories
  agent26 36/39 and agent58 44/46), `signoff_truth` (truth gate rc 3 pending,
  0 truth errors, markers full/covered), `release_pipeline` (bundle ref ok,
  pipeline tests ok), `p31_hardware_attempt` (`VERIFIED_TRUTHFUL`, 12 PENDING).

### 3. Published v2.1 final-artifact verification (60/60 PASS)

Command:

```
python tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py \
  --candidate-wt C:\dgps4-a40\work\p95\wt-a40 \
  --release-dir C:\dgps4-a40\work\p95\a40_final_release \
  --elf-dir C:\dgps4-a40\work\p93\release44 \
  --json-out reports/evidence/p95/agent40/published_v21_artifact_closure_agent40.json --quiet
```

→ rc 0, **60/60 checks PASS**. `--release-dir` = exact 5 metadata files from
tag `ps4-fake-pkg-v2.1:reports/evidence/p93/release_metadata/` (byte-identical
to tree blobs) + hardlink to the previously downloaded canonical PKG
`work/p93/dl_official/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`. Highlights:

- `final_delivery.json` schema `dgps4.p93.final-delivery/1`, sha256/bytes/md5/
  magic/source_commit `5ad3c14af19980e608cbaf7f840f82773c52d967`, embedded ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`,
  movies manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`.
- `release-manifest.json` package SHA/bytes/magic canonical; listed
  `package-report.json` / `build-info.txt` / `reproduce.sh` byte sizes + sha256
  match; `SHA256SUMS.txt` 5/5 entries verified against release dir (pkg +
  report + build-info + reproduce + manifest).
- `package-report.json` mode `full`, status `ok`, dry_run false, budget
  compliant (headroom 121,164,769 B).
- Fresh `verify_p30_release.py --release-dir … --expected-sha256 c1d9a22a…
  --expected-bytes 2784952320 --reference-dir analysis/bundle_v2` → rc 0,
  `ok=true`, `verdict=PASS`, `mode=release`, `release_layout=single-file`,
  **148/148 passed, 0 failed**. (The tree's recorded p93 run reports 160/160
  because that run's report included 12 extra `reference.expected.*` /
  `report.bundle.expected.*` fields; both are PASS with 0 failed.)
- ELF/eboot/oelf policy scan: ELF `a1b86d9f…` 0 × `C:/Program Files/Git`,
  0 × `C:/`, 1 × `/app0/assets/shaders`; eboot `38ff5b9e…` 0 host-mangled
  token, 1 × `/app0/assets/shaders`; oelf `8314eaeb…` clean.
- Crash-fix closure (prior-season p93 proof plus current ELF/token checks):
  interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B,
  sha256 `6c411665…`, gofile `izfkEH6A`) was missing the 3 boot pins
  (`blueprint_probe` `f65d1295…`, `title` `f393fbe3…`, `video_inventory`
  `a706f8b9…`), carried 3× stale `prepared_movies_manifest` `1df0c144…`, and a
  host-mangled eboot; the canonical final fixes all three at package level
  (host boot slice reaches title, 2482 ticks, trace `f476557f2ade1144`, vs
  negative control minus-3-boot-pins `AssetMissing Boot.umap`, 1 tick, trace
  `8aa089cfd8f274bd`). **No PS4 console ran the final package: crash fix is
  host/payload-proven only and console-unverified (0/12 PENDING).**

### 4. Refresh-tool hardcoded blockers and reviewed patch

In `p95_refresh_final_evidence_agent4.py` (sha `8be7ca93…`):
`step_release_artifacts` unconditionally appends "0/12 console … PASS" and
"no published v2.1 PKG/bundle … re-verified in this refresh" and returns
BLOCKED; `build_components` hardcodes `final_runtime_artifact_verified=False`
and `p30_release` BLOCKED with a third hardcoded "v2.1 repack … not
verified/published". Two defects: (a) stale blocker once canonical v2.1 is
verified; (b) console PENDING is duplicated as a host-component blocker, which
contradicts `release_gate.py`'s own exit-3 `PENDING_CONSOLE` semantics (that
state requires all host components PASS while 12 console rows stay PENDING).

Reviewed patch `tools/ps4/p95/agent40/refresh_tool_final_artifact_evidence_agent40.patch`
(2 files, +376/−49):

- Adds `--final-artifact-evidence` (default
  `reports/evidence/p95/agent40/published_v21_artifact_closure_agent40.json`)
  and `evaluate_final_artifact_evidence(root, path, tree_head)` with
  fail-closed checks: evidence JSON exists/parses; schema
  `dgps4.p95.agent40.published-artifact-closure.v1`; `verdict == PASS`;
  `summary.failed == 0`, `passed == total >= 60`; recorded
  `candidate_tree.head == current HEAD`; `tracked_dirty_at_audit is False`;
  canonical artifact identity pins `c1d9a22a…` / 2,784,952,320 / md5
  `2ff15c65…` / magic `7f434e54`; `fresh_verify` ran rc 0 ok PASS mode release
  layout single-file 148+/148 with expected sha/bytes; hash binding to the
  candidate tree's committed `reports/evidence/p93/{final_delivery,
  verify_p30_release_v21_artifact,live_release_verification_v21}.json`;
  audit tool `tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py`
  present in tree with matching `tool_sha256`.
- `step_release_artifacts` stages a copy of the evidence into the bundle
  (`final_artifact_evidence_agent40.json`), records console gate counts in
  details/`console_gates` (not as component blockers), and only returns PASS
  when evidence is verified and p30 reference verify ok; otherwise BLOCKED
  with the exact reasons. `build_components` derives `release_artifacts` and
  `p30_release` PASS/BLOCKED from that result (no hardcoded BLOCKED/PASS).
- Adds 8 unit tests in `tests/ps4/test_p95_refresh_final_evidence_agent4.py`
  (verified evidence passes; head mismatch blocked; non-PASS/incomplete
  blocked; tree-record drift blocked; missing evidence blocked; canonical
  identity mismatch blocked; audit-tool hash mismatch blocked; absent audit
  tool blocked) alongside the existing 10 tests.

Applying this patch does **not** make the candidate RELEASE_READY: other
host blockers in finding 2 remain, and physical console gates stay 0/12
PENDING (maximum truthful gate outcome after all host fixes is exit 3
`PENDING_CONSOLE`, never exit 0 without console evidence).

### 5. Owner candidate report/bundle mismatch (truth audit)

- Commit `4bf6eace` changed 8 files (`analysis/gameplay/README.md`,
  `analysis/release_gate/docs_claims_agent11.json`,
  `analysis/release_gate/release_gaps_wave5_agent11.json`,
  `..._evidence_agent11.json`, `docs/formats/gameplay_data.md`,
  `docs/ps4/release_gaps_wave5_reconciliation.md`,
  `docs/ps4/release_signoff.md`, `reports/tasks/p95.md`); it did **not** touch
  `analysis/release_gate/final/`.
- On tree at `origin/agent-2/p95` (`4bf6eace`) and `f7c9ad3c`,
  `analysis/release_gate/final/components.json` is blob
  `c54d73834710988315d114a0a12519ef52570d86`, still the p85 bundle header
  `generated_utc 2026-12-30T15:41:38Z`, label "agent-2/p85 candidate …".
  `reports/tasks/p95.md` states the refreshed evidence bundle and final
  verdict are in `analysis/release_gate/final/` and
  `analysis/release_gate/final_verdict.json`; that is not true of the pushed
  tree (owner must commit the refreshed 44-file bundle + final verdict on the
  candidate branch, not leave it as a local untracked run).

## Changes

All files added on branch `agent-40/help-p95` (base `origin/main`
`71fa26fe`); no owner files or `bin/**` edited:

- `tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py` — independent
  fail-closed published v2.1 artifact/metadata/ELF evidence verifier (60
  checks; invokes the candidate tree's `verify_p30_release.py` fresh in
  single-file mode).
- `reports/evidence/p95/agent40/published_v21_artifact_closure_agent40.json` —
  its 60/60 PASS evidence record on candidate `f7c9ad3c`.
- `tools/ps4/p95/agent40/refresh_tool_final_artifact_evidence_agent40.patch` —
  reviewed unified diff for `p95_refresh_final_evidence_agent4.py` + its test
  file (git-applyable to `f7c9ad3c`).
- `tools/ps4/p95/agent40/test_refresh_patch_a40.py` — applies the patch in a
  temp dir, runs the patched suite, and probes real evidence + negative
  controls; JSON result in
  `reports/evidence/p95/agent40/refresh_patch_verification_agent40.json`
  (7/7 PASS).
- `reports/evidence/p95/agent40/merged_candidate_gate_rerun_agent40.json` —
  machine-readable record of topology, refresh components/blockers, gate
  verdict/exit code, validate_repo quick detail, p29 stale items, doc audit.
- `reports/helpers/p95-agent-40.md` — this report.

## Verification

Commands actually run and observed outputs (this session, 2027-01-01 UTC):

- `git -C C:\dgps4-a40\work\p95\wt-a40 apply --check
  C:\dgps4-a40\repo\tools\ps4\p95\agent40\refresh_tool_final_artifact_evidence_agent40.patch`
  → rc 0.
- `python tools\ps4\p95\agent40\test_refresh_patch_a40.py --candidate-wt
  C:\dgps4-a40\work\p95\wt-a40 --evidence
  C:\dgps4-a40\repo\reports\evidence\p95\agent40\published_v21_artifact_closure_agent40.json
  --repo-tools ... --json-out ...` → rc 0, **7/7 PASS**: `git apply rc=0`;
  `Ran 18 tests in 0.256s OK`; `--final-artifact-evidence` default correct;
  candidate head `f7c9ad3c…` == recorded head; valid evidence
  `{"verified": true, "blockers": []}`; wrong head blocked with "stale evidence
  rejected"; missing evidence blocked fail-closed.
- `python tools\ps4\p95\agent40\verify_published_v21_evidence_a40.py … --quiet`
  → rc 0, **60/60 PASS** (fresh verify_p30_release 148/148 PASS rc 0).
- Full refresh run on clean `f7c9ad3c` (command in finding 2) → rc 0,
  44 evidence files; host build rc 0/658 steps; ctest 198/198; p34 python
  46/47; agent51 17/17; agent56 11/11; p34_compare hash_match true
  (`c36220d8…`); validate_repo quick 24/8/13.
- `release_gate.py` on the fresh bundle → **rc 2 BLOCKED**, 18 blockers,
  `evidence_integrity PASS` 44 files anchored, console 0/12 PENDING.
- `verify_p29.py --ref HEAD` (inside refresh) → rc 1 FAIL, STALE-10/11/13 +
  STALE-16 pending. `verify_p31.py` → rc 0 `VERIFIED_TRUTHFUL`.
- `git -C repo ls-tree origin/agent-2/p95 analysis/release_gate/final` /
  `git show --stat 4bf6eace` → bundle blob unchanged since p85; commit does
  not touch `analysis/release_gate/final/`.

## Handoff / Next steps

- **Owner agent-2 / integrator:** merge `agent-40/help-p95` files (audit tool
  + evidence JSON) into the final candidate and apply
  `refresh_tool_final_artifact_evidence_agent40.patch` (or cherry-pick the
  reviewed diff to `p95_refresh_final_evidence_agent4.py` + its tests). Rerun
  the patched refresh on the exact final candidate HEAD so the evidence JSON's
  recorded `candidate_tree.head` matches that HEAD; `release_artifacts` and
  `p30_release` will then PASS on verified v2.1 evidence while console gates
  remain 0/12 PENDING (truthful max outcome exit 3 `PENDING_CONSOLE` once all
  host components pass). Do not claim RELEASE_READY without PS4 console
  evidence (12/12 verified run dir + complete signoff record).
- **Fix remaining host blockers on the candidate branch:**
  refresh/regenerate `analysis/perf/p34_ps4_build_evidence.json` so
  `source.sha256` matches `src/render/software_backend.cpp` `7179a4b9…`
  (p34 suite 47/47); remove UTF-8 BOM from
  `analysis/parity/p89_live_capture_a34/run_config.json`; refresh
  `tests/ui/goldens/screen_trees.json` digest; refresh strict placeholder
  baseline; fix the 4 `tests/parity` p16 failures; merge the p29 stale-doc fix
  from `origin/agent-35/help-p95` (`da78dc62`); add
  `console-commands-check`/`simulate-fatal` tokens to `ps4_entry.cpp` for
  p28; close parity originals (real original golden traces/screenshots); add
  root `RELEASE_NOTES.md` + resolve open gaps for doc audit; keep the final
  evidence bundle committed (not untracked) so the tree is clean when the gate
  runs.
- **Owner report correction:** update `reports/tasks/p95.md` to point at the
  actually committed refreshed bundle/verdict once committed on
  `agent-2/p95`; currently the pushed tree still carries the stale p85 bundle.
- **Crash-fix closure:** final v2.1 package is host-verified (boot pins,
  uniform720 manifest `370f53cf`, clean ELF/eboot shader path, boot slice
  reaches title) but **still requires a real PS4 console run** to verify the
  user's crash is fixed on hardware; console gates 12/12 PENDING.
