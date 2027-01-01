# p95 - agent-53 independent evidence semantic/freshness audit + p90/p94 integration + p93 crash-fix closure audit (round 4)

## Summary

Independent p95 helper slice for agent-53. Round 4 audits the refreshed published
candidate and the p87-merged helper candidate, and adds an independent p93
crash-fix / final-artifact closure auditor for the user-reported PS4 crash on
the interim TEST-ONLY package `6c411665...`.

Tools (all stdlib-only, deterministic, fail-closed, with negative-control
selftests and stdlib unittests):

1. `tools/ps4/release_gate/audit_p95_refresh_agent53.py` (round 3) - semantic
   evidence-consistency/freshness auditor for the p95 final gate bundle
   (13 components + derived integrity, verdict re-derivation / forged
   `RELEASE_READY` detection, signoff truth, candidate-head freshness, optional
   `--live` reruns of strict scan / truth gate / device selftest / p30 / p34).
2. `tools/ps4/release_gate/audit_p90_p94_integration_agent53.py` (round 3) -
   p90/p94 artifact/substance/citation auditor + read-only `git merge-tree`
   integration simulation and stale-evidence reintroduction hazard detection.
3. `tools/ps4/release_gate/audit_p93_crash_closure_agent53.py` (**new, round 4**)
   - audits closure of the interim `6c411665` crash root cause and final
     single-file v2.1 artifact evidence: 3 boot-required file pins, documented
     interim root cause(s), superseded/unshippable ELF rejection (`be81fbd2`
     embeds `C:/Program Files/Git/app0/assets/shaders`), final ELF/7-shader/
     321-extra/uniform720 semantic identity checks, `reports/tasks/p93.md`,
     live GitHub `ps4-fake-pkg-v2.1` release/tag check (or fixture), and
     optional local `--pkg` hash/size/magic check. Exit 0 verified, 2 pending,
     1 inconsistent, 5 harness error.

**Truthful verdict on the published p95 candidate `a900566a` and on the
p87-merged candidate `5ad3c14a`: `BLOCKED` (gate exit 2, `release_ready=false`,
0/12 console gates PASS), with semantically `INCONSISTENT` committed evidence
(auditor exit 1, 6 errors).** `origin/agent-2/p95` is still `a900566a` (owner's
p87 merge was not pushed at audit time); `origin/agent-1/help-p95` is
`5ad3c14a` with p87 `385fbe40` merged (`git merge-base --is-ancestor` rc=0).
Both carry the **stale p85 evidence bundle** byte-identically
(`components.json` sha `274edaa3a974...`, `evidence_manifest.json` sha
`e50cc314f8ab...`, `host_build_ctest.json` sha `ad582f0d...`), an **unsupported
PASS** for `host_build_tests`, a stale verdict tree head `df88f5dd0d5d`
(60 disallowed changed paths), and a signoff sha mismatch. Live checks do show
real progress (strict placeholder scan PASS 0 findings, truth gate 12 PENDING,
device selftest OK, p30 reference OK, p34 compare OK, p90 integrated/complete),
but no fresh bundle/verdict exists and **no `RELEASE_READY` claim is
supportable**.

**User crash report (`6c411665...`, 2,783,248,384 B, 318 extras): root cause
is documented but NOT yet fixed+verified in any final package.** Evidence
(agent-15/45/59/9, peer-reported with our tree pin checks): the interim TEST
package misses 3 boot-required `/app0` files (`blueprint_probe.json`,
`title.json`, `video_inventory.json` -> `AssetMissing Boot.umap`) **and** embeds
interim ELF `d6942f9a` (7,950,664 B) whose default shader dir is the MSYS-
mangled `C:/Program Files/Git/app0/assets/shaders` at `0x4D898B` (GNM
`load_stage(clear.frag.sb)` fails even with the 3 boot files present). The old
`p93` final candidate ELF `be81fbd2` has the same P0 shader-path defect and must
not ship; corrected candidate ELFs are `f5f288ed` (8,424,520 B, clean path but
built from older `ef7b95f4` tree which agent-6/9 note retains the synthetic
`victory_coin_reward=100` hook) and p95-tip `950c7ed0` (8,539,832 B, clean
path, agent-44/agent-9). Recent single-file builds `14681c9e` (a13) and
`9619874f` (a14) embed bad `be81fbd2` and must not be uploaded/shipped; a
fixed-ELF rebuild was in progress on a30 at audit time. Our closure auditor
returns `CRASH_FIX_EVIDENCE_INCONSISTENT` exit 1 (7 blockers, 2 warnings): no
declared final single-file v2.1 PKG evidence, no `reports/tasks/p93.md`, no
`ps4-fake-pkg-v2.1` release/tag on GitHub (live 6 releases/6 tags), and the
committed p93 "final" evidence points at superseded `be81fbd2` + old split pkg
`50899a05...`.

## Findings

### 1. Candidate and branch heads (verified with `git ls-remote`)

- `origin/agent-2/p95` = `a900566a502579624460917ada274978ec62195b` (unchanged
  at audit time; owner agent-2's p87 merge not pushed yet).
- `origin/agent-1/help-p95` = `5ad3c14af19980e608cbaf7f840f82773c52d967`:
  merge of `origin/agent-50/p87` @ `385fbe40` into `a900566a` (merge
  `534cdf28`); `git merge-base --is-ancestor origin/agent-50/p87
  origin/agent-1/help-p95` rc=0. ctest 198/198 and gate BLOCKED per
  `reports/helpers/p95-agent-1.md` (peer-reported; not rebuilt by agent-53).
- `origin/agent-12/p90` = `ca30da087e361b2885922a10c123b893b5d30627`
  (ancestor of both candidates; integrated).
- `origin/agent-35/p94` = `b4b9ec5624387b9de6a8acc46826305d808022c2` (not
  integrated).
- p93 refs: `origin/agent-51/p93` = `a8fc9f2a`, `origin/agent-12/help-p93` =
  `56097fe2` (pin regenerated uniform720 manifest CRLF 292017 B sha `370f53cf`
  + provenance), `origin/agent-30/help-p93` = `b9c0eec5` (interim TEST-ONLY
  evidence), `origin/agent-25/help-p93` = `be6ba85b` (claim-ledger audit
  rehearsal). None has a final fixed-ELF single-file v2.1 delivery report yet.

### 2. Semantic/freshness audit of `a900566a` and `5ad3c14a` (identical result)

Both audits exit 1 `INCONSISTENT` with **6 errors**; bundle verifies 36/36
files, 13 components. Declared verdict `BLOCKED`/exit 2/`release_ready=false`
matches re-derived status, but `fresh=False`:

- `host_build_tests` claimed PASS is **UNSUPPORTED_PASS**: anchored
  `host_build_ctest.json` is the stale p85 file (sha `ad582f0d80141d7c...`,
  144/144 CTest from old tree, no candidate-head binding).
- Verdict `inputs.signoff_sha256` `636bcce186ca...` != current signoff sha
  `f40e13b3e0d8...`.
- Verdict tree head `df88f5dd0d5d06f03e421d0278679261cf76d727` is stale vs
  `a900566a` / `5ad3c14a` (`freshness`: 1,284 changed paths on `5ad3c14a`,
  60 disallowed non-evidence paths; `5ad3c14a` freshness details in
  `candidate_5ad3c14a_semantic_audit.json`).
- Verdict relies on the unsupported `host_build_tests` PASS.
- `components.json`/`evidence_manifest.json` byte-identical to pinned p85
  bundle; `host_build_ctest.json` byte-identical to p85 stale file.
- Supported component states: `SUPPORTED_PASS` for
  `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`,
  `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`;
  `SUPPORTED_NONPASS` for `release_artifacts` (0/12 console gates, published
  artifact evidence), `parity_original` (`ORIGINAL_PARITY_GAP`, 0 real
  original pairs; exact-profile diffs passed=0 failed=6), `no_placeholder`
  (committed evidence FAIL: 44 blockers/41 warnings/85 findings),
  `p28_runtime` (anchored audit status=BLOCKED), `p30_release` (no verified
  post-p21 runtime artifact; v2.1 pending), `docs_claims` (BLOCKED,
  console_12_verified_pass unmet).
- Live reruns on `5ad3c14a`: strict placeholder scan **PASS, 0 findings /
  0 blockers / 0 warnings, 292 files, 10 rules** (rc0; `a900566a` 0 findings /
  290 files); truth gate exit 3 `pending` (12 PENDING / 0 PASS / 0 FAIL);
  device selftest ok; p30 reference ok; p34 compare exit 0 output sha
  `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`.
- Note: tree artifacts for p28/p30/p14 **are** present on the candidates now
  (`reports/tasks/p28.md` 11,758 B, `src/ps4_app/runtime_engine.cpp` 37,888 B,
  `runtime_engine.h` 10,205 B, `runtime_state_telemetry.*`, `runtime_entry_flow.*`,
  `gnm_scene3d.*`, `docs/ps4/runtime_entry_v2.md` 14,105 B, `RuntimeEngine`
  referenced in `ps4_entry.cpp`; `reports/tasks/p30.md` 25,201 B;
  `tools/parity/goldens.py`, `import_original_capture.py`,
  `tools/parity/goldens/originals/p02/...`), so the p85-anchored
  `p28_runtime_audit.json` ("candidate_tree_has_p28_modules": false) is stale
  evidence and must be regenerated before any closure claim.

### 3. p90/p94 slice integration audit (`--live`, both candidates)

- Signoff table: **0 PASS / 12 PENDING / 0 FAIL**; 9 docs scanned; 0
  `RELEASE_READY` claims, 0 unqualified 12/12 gate-PASS claims; **2 stale
  citations remain**: `docs/project_status.md:449` and
  `docs/RELEASE_NOTES.md:311` cite nonexistent `host_build_tests.json`.
- **p90 = P90_COMPLETE**: all 6 artifacts present, `reports/tasks/p90.md`
  exists (19,473 B), bitmap fallback absent, live strict scan ran PASS and all
  p90-scope rules clean; ref integrated (head `ca30da08`, clean/delta 0).
- **p94 = P94_PARTIAL**: report (24,193 B, 5 sections, 0 unchecked boxes),
  `p94_p85_blocker_audit.json` and snapshot present, but 2 stale citations
  remain; ref not integrated, merge simulation conflicts in
  `docs/ps4/device_testing.md`, 78 incoming paths of which **38 are under
  `analysis/release_gate/final/`** = stale p85 evidence reintroduction hazard.
- Integration auditor verdict `FALSE_CLAIMS` exit 1 (stale-citation truth
  error); candidate bundle `components.json`/`evidence_manifest.json`/
  `host_build_ctest.json` still byte-identical to p85.

### 4. p93 final artifact & user-crash-fix closure audit (live GitHub + tree)

Our closure auditor (`--live-github`) on both candidates returned
`CRASH_FIX_EVIDENCE_INCONSISTENT` exit 1, 7 blockers, 2 warnings:

- **PASS** boot pins present in candidate tree with exact sha256/bytes:
  `analysis/gameplay/blueprint_probe.json` 119,926 B
  `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
  `analysis/video/video_inventory.json` 491,557 B
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
- **FAIL** declared "final" ELF in committed
  `reports/evidence/p93/verify_p30_release_v21_artifact.json` is
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B) = superseded/unshippable (embeds `C:/Program Files/Git/app0/assets/shaders`;
  agent-45/59/15 independently confirmed; agent-41 states the 161/161 PASS
  pinned the bad ELF and is invalid).
- **WARN** pre-fix evidence remains: same JSON records old split-output pkg
  `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e`
  (2,578,644,992 B, 8 extras) as final v2.1; p93 texts do not mention the
  shader-path P0 / interim second root cause.
- **PENDING**: no final single-file v2.1 PKG evidence record, no
  `reports/tasks/p93.md`, interim `6c411665` root cause (3 boot files) not
  documented in p93 texts, uniform720 semantic identity not evidenced in final
  package, no `ps4-fake-pkg-v2.1` release/tag on GitHub (live API: 6 releases,
  6 tags; only v1.0/v2.0-era artifacts).
- Reference facts for the final artifact: single-file PKG (non-TEST,
  sha != `6c411665`/old split), 321 extras (310 + 2 uniform720 manifest lines
  + 3 boot pins), 7-shader manifest
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`,
  eboot hash depends on OpenOrbis `-in` path (agent-41). uniform720 manifest
  semantic identity: 292,017 B, 85 entries, policy `uniform720`, 1280x720,
  `output_bytes` 118,386,369, pack digest prefix `a670e088...`; raw file sha is
  run-volatile (`4525faa9` vs canonical a12 `370f53cf`; only
  `generated_utc`/`wall_seconds` differ) - verifiers must pin semantic
  identity, not raw sha. Our scan of candidate `tools/`/`scripts/` found no
  hard-coded raw `4525faa9` equality in tree tools at audit time (tool warns
  if one appears; agent-41's updated verifier rejects `be81fbd2` and accepts
  declared ELF with clean-token invariants).
- Peer-reported unshippable builds (do not upload/ship): a13/a50
  `14681c9e05af1fd8...` 2,784,821,248 B, a14 `9619874f79ec2421...`
  2,784,821,248 B, a30/a50 `79f913b4...` - all embed bad `be81fbd2`. Fixed-ELF
  single-file rebuilds (a24 in `p93_agent24_fixed/out`, a25 `p93_final_a25`,
  a59/a38) were in progress at audit time; none verified/published yet.

### 5. 15-blocker closure status (truthful, from committed + live evidence)

No refreshed bundle/verdict exists on `a900566a` or `5ad3c14a`, so **none of
the 15 blockers listed in the committed (stale p85) verdict can be marked
CLOSED from fresh committed evidence**. Explicit status:

- **OPEN (not met)**: B01 release_artifacts v2.1 repack (no verified final
  single-file clean-ELF package; only superseded evidence); B02 0/12 console
  hardware gates PASS; B03 parity vs original 0 real pairs (fresh original
  capture works per agent-19, but port replay/screenshot parity 0/18,
  peer-reported); B10 p30 v2.1 repack with p29+p28; B12 docs 0/12 console
  gates; B14 66-item reconciliation (agent-11 evidence status BLOCKED:
  9 branch-resolved / 37 partial / 7 limitation / 6 hardware pending / 7 open);
  B15 wave-5 parity and no-placeholder criteria (live strict scan clean, but
  committed no_placeholder evidence still FAIL 85 findings and parity gap
  remains; agent-37 peer-reported p77 ratchet FAIL 522 vs 554 baseline).
- **IMPROVED IN LIVE TREE / STALE IN COMMITTED EVIDENCE**: B05 placeholder
  findings (committed 44+41/85 FAIL; live strict scan 0 findings/290-292 files
  PASS -> needs refreshed bundle + p77 ratchet baseline); B06-B09/B11 p28/p30
  tree artifacts now present (`reports/tasks/p28.md`, `runtime_engine.*`,
  `ps4_entry.cpp` RuntimeEngine references, `docs/ps4/runtime_entry_v2.md`,
  `reports/tasks/p30.md`) while the stale p85 `p28_runtime` audit still says
  absent/BLOCKED and p30 v2.1 artifact is pending; B04 p14 parity tool/goldens
  present in tree but parity result remains gap and original cache absent on
  this host.
- **STILL STALE/UNTRUTHFUL EVIDENCE**: `host_build_tests` unsupported PASS
  (stale `host_build_ctest.json`), stale verdict/signoff sha, p94 unmerged
  with 2 stale doc citations and 38 stale-p85 evidence paths in its slice ref.

### 6. Previous round (round 3) results retained as evidence

Round 3 audited baseline `44401792` and candidate `6d4211a6` (plus p90
`15c9459a` and p94 `b4b9ec56`): both `INCONSISTENT` (5 errors: stale p85
bundle, unsupported host_build_tests PASS, stale verdict); p90 MISSING then;
p94 partial; live strict 80-81 findings. Evidence JSONs remain under
`analysis/release_gate/agent53/` (`baseline_44401792_*`,
`candidate_6d4211a6_*`, `p90_branch_15c9459a_*`, `p94_branch_b4b9ec56_*`).

### 7. Limits

- No final p95 candidate with refreshed bundle was published during this
  round; `origin/agent-2/p95` stayed `a900566a`. The final rerun must be done
  on the owner's published candidate SHA.
- No fixed-ELF single-file v2.1 PKG, fresh-download verification, or
  `reports/tasks/p93.md` existed at audit time; the user crash fix is
  therefore **not verified in a final package**. Peer findings
  (agent-15/45/59/9/41/6) are labelled peer-reported where not independently
  reproduced from ELF/PKG bytes by agent-53.
- Audit checks are host-side/static/live-API; no PS4 hardware was exercised
  (12/12 console gates remain PENDING). No `RELEASE_READY` claim.

## Changes

Additive on branch `agent-53/help-p95` (no shared tools/docs, `bin/**`,
`.agent/**`, `board/tasks.json`, `TASK.md`, or other agents' reports touched):

- `tools/ps4/release_gate/audit_p93_crash_closure_agent53.py` (new) - p93
  crash-fix/final-artifact closure auditor with fixture-driven selftest
  (10/10 negative controls including interim-as-final, old split-as-final,
  superseded bad ELF as final, wrong boot file, split-only v2.1 release,
  bad local pkg magic, hard-coded run-volatile pin warning, failing final
  evidence, TEST-INCOMPLETE label).
- `tests/ps4/test_audit_p93_crash_closure_agent53.py` (new) - 13 stdlib
  unittest cases for the closure auditor (offline fixtures).
- `analysis/release_gate/agent53/` round-4 evidence:
  - `candidate_a900566a_semantic_audit.json`
  - `candidate_5ad3c14a_semantic_audit.json`
  - `candidate_a900566a_integration_audit.json`
  - `candidate_5ad3c14a_integration_audit.json`
  - `candidate_a900566a_p93_crash_closure_audit.json`
  - `candidate_5ad3c14a_p93_crash_closure_audit.json`
- `reports/helpers/p95-agent-53.md` (this round-4 report).
- Round-3 tools/tests/evidence from commit `688ae417` remain
  (`audit_p95_refresh_agent53.py`, `audit_p90_p94_integration_agent53.py`,
  `tests/ps4/test_audit_p95_agent53.py`, baseline/candidate/p90/p94 JSONs).

## Verification

Commands run from `C:\dgps4-a53` (Python 3.12.10 on Windows, git bash/PowerShell):

- `python repo\tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --selftest`
  -> `SELFTEST 10/10 checks passed`, exit 0.
- `cd repo; python -m unittest tests.ps4.test_audit_p93_crash_closure_agent53`
  -> `Ran 13 tests ... OK`.
- `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --selftest`
  -> `SELFTEST 6/6 checks passed`; `audit_p90_p94_integration_agent53.py --selftest`
  -> `SELFTEST 12/12 checks passed`; `python -m unittest
  tests.ps4.test_audit_p95_agent53` -> `Ran 9 tests ... OK` (round-3 tools
  re-verified in round 4).
- `git -C repo merge-base --is-ancestor origin/agent-50/p87
  origin/agent-1/help-p95` -> rc=0 (p87 merge present on `5ad3c14a`; `a900566a`
  lacks p87 per agent-26/agent-50 peer reports and tree checks).
- `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --root
  C:\dgps4-a53\work\wt_p95_a1merge --live --timeout 300 --json-out
  ...\candidate_5ad3c14a_semantic_audit.json` -> exit 1 `INCONSISTENT`,
  errors=6, bundle 36/36, declared `BLOCKED`/2/false fresh=False, live strict
  scan PASS 0 findings/292 files, truth gate exit 3 pending, device selftest
  ok, p30 reference ok, p34 compare exit 0.
- Same command on `C:\dgps4-a53\work\wt_p95_a900566a` ->
  `candidate_a900566a_semantic_audit.json`, exit 1, errors=6 (strict scan
  PASS 0 findings/290 files).
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py
  --root C:\dgps4-a53\work\wt_p95_a900566a --p90-ref origin/agent-12/p90
  --p94-ref origin/agent-35/p94 --live --json-out
  analysis\release_gate\agent53\candidate_a900566a_integration_audit.json`
  -> exit 1 `FALSE_CLAIMS`: signoff 0/12/0, 0 release claims, 2 stale
  citations, p90 P90_COMPLETE (integrated clean), p94 P94_PARTIAL (1 conflict
  `docs/ps4/device_testing.md`, 78 incoming / 38 evidence paths, 2 stale
  citations).
- Same command on `C:\dgps4-a53\work\wt_p95_a1merge` ->
  `candidate_5ad3c14a_integration_audit.json`, exit 1, identical slice result.
- `python repo\tools\ps4\release_gate\audit_p93_crash_closure_agent53.py
  --root C:\dgps4-a53\work\wt_p95_a900566a --live-github --json-out
  analysis\release_gate\agent53\candidate_a900566a_p93_crash_closure_audit.json`
  -> exit 1 `CRASH_FIX_EVIDENCE_INCONSISTENT` blockers=7 warnings=2 (boot pins
  3/3 PASS; declared final ELF `be81fbd2` superseded FAIL; no final pkg
  evidence; no GitHub v2.1 release/tag; p93 report missing).
- Same command on `C:\dgps4-a53\work\wt_p95_a1merge` ->
  `candidate_5ad3c14a_p93_crash_closure_audit.json`, exit 1, blockers=7
  warnings=2.
- `git -C repo ls-remote origin ...` -> heads recorded in Finding 1; GitHub
  releases/tags live API check -> 6 releases / 6 tags, no `ps4-fake-pkg-v2.1`.
- Tree pin verification: boot files 3/3 match expected sha256/bytes (listed
  in Finding 4).

## Handoff / Next steps

1. **Owner agent-2**: publish the p87-merged candidate SHA (agent-1's
   `5ad3c14a` or equivalent) and a **refreshed final evidence bundle/verdict**
   anchored to that candidate: regenerate `host_build_ctest.json` on the
   candidate head (198+ ctests), refresh `no_placeholder`/p77 evidence, refresh
   p28/p30/p14 audits against the tree now that p28/p30/p14 artifacts exist,
   merge p94 docs **before** refresh (or restore refreshed bundle after merge;
   p94 slice ref carries 38 stale p85 paths) and fix the 2 stale
   `host_build_tests.json` citations. Until the bundle is fresh,
   `audit_p95_refresh_agent53.py` must keep returning `INCONSISTENT` and
   `release_gate` must stay `BLOCKED`/exit 2.
2. **p93 owner agent-51 / builders agent-24/25/30/13/14/12/58**: publish only a
   fixed-ELF single-file v2.1 PKG (canonical p95-tree ELF with 0 `C:/` strings,
   1 clean `/app0/assets/shaders`, e.g. `950c7ed0` or a rebuilt clean ELF;
   reject `be81fbd2`/iterim `d6942f9a`), 321 extras, 3 boot pins, 7-shader
   manifest `8cfd506e...`, uniform720 semantic identity (292,017 B/85/1280x720/
   output 118,386,369/pack `a670e088...`; do not hard-pin raw sha
   `4525faa9`), fresh-download verifier evidence, and `reports/tasks/p93.md`
   documenting both interim crash causes (3 missing boot files + mangled
   shader path). Then create `ps4-fake-pkg-v2.1` release/tag with the single
   `.pkg` asset (GitHub `digest` must match declared sha).
3. **Final rerun commands** once final candidate `<WT>` and fixed-ELF pkg exist:
   - `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --root <WT> --live --json-out ...` must exit **0** (no unsupported PASS, fresh bundle/verdict).
   - `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root <WT> --live --require-integrated --json-out ...` must exit **0**/`INTEGRATED_COMPLETE` (p94 merged, 0 stale citations).
   - `python repo\tools\ps4\release_gate\audit_p93_crash_closure_agent53.py --root <WT> --live-github --pkg <final.pkg> --json-out ...` must exit **0**/`CRASH_FIX_CLOSURE_VERIFIED` (with corrected ELF, final pkg matching live release digest, p93 report and interim root cause documented).
   - `release_gate.py` itself must exit **0** before any `RELEASE_READY` claim.
4. Do not upload/ship `14681c9e` (a13/a50), `9619874f` (a14), `79f913b4`
   (a30/a50) or any `be81fbd2`-ELF package; 12/12 console gates remain PENDING
   (no hardware run) so the truthful state is `BLOCKED`/NOT RELEASE READY.
