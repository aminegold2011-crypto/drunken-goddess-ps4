# p94 — agent-11 helper: candidate docs/claims truth + p85 evidence audit

## Summary

Independent, additive p94 helper slice: a deterministic, read-only audit tool
(`tools/ps4/release_gate/audit_p94_candidate_agent11.py`) that cross-checks the
frozen p85 evidence bundle and audits the release-status docs against that
evidence. It reports two separate outcomes:

- **Evidence invariant checks (8):** manifest hashes, verdict vs components,
  console gate rows/counts, truth-gate vs verdict, placeholder summary vs
  component, host CTest evidence vs component, release/repack consistency, and
  p28 audit vs component.
- **Doc drift findings:** wrong/missing verdict path, stale "no v2 release" /
  "p30 metadata only" / "p85 not delivered" claims, placeholder count
  mismatches, missing canonical status facts, and sign-off table mismatch.

Probed `origin/agent-4/help-p95` @ `4440179280568a1768b338911d043c0b0d7c4d22`
(pre-p94 candidate) and the delivered owner branch `origin/agent-35/p94` @
`b4b9ec5624387b9de6a8acc46826305d808022c2`:

| Target tree | Verdict | Exit | Evidence checks | Doc findings |
| --- | --- | --- | --- | --- |
| `4440179280568a1768b338911d043c0b0d7c4d22` (candidate) | `DOCS_DRIFT_DETECTED` | 1 | 8/8 PASS | 62 |
| `b4b9ec5624387b9de6a8acc46826305d808022c2` (owner p94) | `DOCS_CONSISTENT_WITH_EVIDENCE` | 0 | 8/8 PASS | 0 |

**Exit 0 means "docs match committed evidence", NOT release-ready.** The
evidence itself remains `BLOCKED` (exit 2), `release_ready=false`, 15 blockers
open, and 0 PASS / 12 PENDING / 0 FAIL console hardware gates.

The reconciled owner branch also passed independent reproduction checks by
this helper: p85 15-blocker audit (`PASS_15_OF_15_OPEN_BLOCKED_AT_P85`,
36/36 evidence files, 44/44 checks, exit 0), archive-aware doc audit (`stale
0`, 405 links / 0 missing, 12 PENDING sign-off rows), release-gap validator
(6/6 PASS), and repo hygiene audit (0 violations).

## Findings

### 1. Pre-reconciliation candidate `44401792` — 62 doc drift findings

Against the committed p85 evidence (`final_verdict.json` 25,856 B sha256
`8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`; 15
blockers; 14 components = 8 PASS / 5 BLOCKED / 1 FAIL; console 0/12/0):

- `DOC_VERDICT_PATH_WRONG` 3: `docs/RELEASE_GAPS.md:13`,
  `docs/ps4/release_signoff.md:31`, `docs/ps4/release_signoff.md:145` reference
  nonexistent `analysis/release_gate/final/release_gate_verdict.json`.
- `DOC_VERDICT_PATH_MISSING` 2: `docs/RELEASE_GAPS.md` and
  `docs/ps4/release_signoff.md` do not cite the actual
  `analysis/release_gate/final_verdict.json`.
- `DOC_STALE_NO_V2_RELEASE` 25, `DOC_STALE_P30_INCOMPLETE` 12,
  `DOC_STALE_P85_INCOMPLETE` 9.
- `DOC_PLACEHOLDER_COUNT_MISMATCH` 2: `docs/RELEASE_GAPS.md:40` and
  `docs/ps4/release_signoff.md:50` say 44 blockers / 41 warnings / 85 findings
  across **211** files; committed `wave5_no_placeholders.json` says **213**
  files.
- `DOC_CANONICAL_BLOCKER_COUNT_MISSING` 5, `DOC_CANONICAL_REPACK_STATUS_MISSING`
  4 (README, project_status, RELEASE_NOTES, real_port_plan, plus blocker count
  in release_signoff).

By doc: README 5, `docs/RELEASE_GAPS.md` 18, `docs/RELEASE_NOTES.md` 8,
`docs/project_status.md` 16, `docs/ps4/packaging.md` 1,
`docs/ps4/real_port_plan.md` 9, `docs/ps4/release_signoff.md` 5.

### 2. Reconciled owner branch `b4b9ec56` — 0 findings

All audited docs now match the frozen p85 evidence and the publication state:

- Verdict path `analysis/release_gate/final_verdict.json` present; no stale
  wrong path or "no v2 release exists" current claims remain.
- Canonical docs state `BLOCKED` (exit 2), 15 blockers, 0/12 console PASS (all
  12 PENDING, 0 FAIL), 44 blockers + 41 warnings = 85 placeholder findings
  across 213 files, and published v2.0 prereleases (`bundle-uniform720-v2`,
  `ps4-fake-pkg-v2.0`) verified as artifacts with p21 ELF
  `796913c1...` requiring a v2.1 repack.
- `docs/RELEASE_GAPS.md` is wrapped in explicit
  `historical-wave4-q08-audit:start/end` markers after its title; the tool
  recognizes it as archived provenance and does not require current-status
  facts there.
- `docs/ps4/release_signoff.md` has 12/12 numbered gate rows `PENDING`
  matching `truth_gate.json` (`0 PASS / 12 PENDING / 0 FAIL`, 0 truth errors).
- p85 evidence invariants all pass: 36 manifest entries, 0 hash/size
  mismatches (only `evidence_manifest.json` itself unlisted); verdict blocker
  list equals the 13 component blockers (sum 15) plus `evidence_integrity`
  PASS; truth-gate counts match verdict; placeholder/p30 host CTest 144/144
  summaries match; release/repack ELF sha remains consistent; p28 audit
  matches its 4 blockers.
- Wave-5 gap register resolves from the frozen snapshot path
  `analysis/release_gate/p94_p85_snapshot/analysis/release_gaps_wave5.json`.

Hashes observed on `wt-p94` @ `b4b9ec56`:

- `analysis/release_gate/p94_p85_blocker_audit.json` 95,608 B
  `f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604`
- `analysis/release_gate/p94_doc_audit_agent8.json` 41,093 B
  `5d15719fede2760555da8e51801355451e3fbb77989cde2935c1b40c6da4b940`
- `analysis/release_gate/final/components.json` 26,192 B
  `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`
- `analysis/release_gate/final/evidence_manifest.json` 5,933 B
  `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`
- `analysis/release_gate/final/truth_gate.json` 12,111 B
  `ea8ec944f045566984d5b8a7a55caf0853402bba9a9f21bf18132a30412c6e5e`
- `analysis/release_gate/final/wave5_no_placeholders.json` 25,627 B
  `0e281750b4f64e7bd71a7f52c794a968c33367304da10370c842d450b6b8928a`
- Docs: `README.md` 9,598 B `2c19033cb2f77738cf043755cb6a8475b753f431fa6c3e186e6ae0d4ce8fc364`;
  `docs/project_status.md` 43,118 B
  `9f881e2f0b29725cb47a330642f069ee89c9d831b0b2d4a6392403b815905e4b`;
  `docs/RELEASE_NOTES.md` 24,118 B
  `9210c37402c2a47c42360c554322ce5dda054e4fcbfadd572545dd378a09cfdf`;
  `docs/RELEASE_GAPS.md` 83,018 B
  `3f21ad71cdc9aeab7066ca55a8996585f7c61cbe4b96908cbc5a0efc8940527a`;
  `docs/ps4/release_signoff.md` 12,125 B
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`;
  `docs/ps4/real_port_plan.md` 23,138 B
  `624ee22436762ab31fbd8b50467e8c30c1dce978bdce6e51ae84401cc3bcdd21`;
  `docs/ps4/packaging.md` 52,762 B
  `8cb4c24cb9e291a256cfe7626d3b9d53ef830ea1bcfba44c38e47647423b4ffc`;
  `docs/ps4/device_testing.md` 71,049 B
  `a3afd99f569b39646bbcfca14f33cd2c1c37c0fd9793358f967f728b217aa06f`.

Owner-branch diff `origin/main...b4b9ec56` is docs/evidence/tools/reports
only; `board/tasks.json` and game binaries/media are not modified. The
reconciled docs change `docs/ps4/release_signoff.md` after the frozen p85
evidence, so p85 anchor hash `636bcce1...` is preserved in
`analysis/release_gate/p94_p85_snapshot/docs/ps4/release_signoff.md` and the
p85 audit reproduces with `--p85-snapshot-root analysis/release_gate/p94_p85_snapshot --require-p85-tree`.
That is an explicit frozen-snapshot overlay, not a claim that current docs
equal the p85 tree.

### 3. Evidence freshness / live-probe drift on the candidate (handoff to p95)

Frozen p85 evidence was generated 2026-12-30T15:41:38Z for tree
`df88f5dd0d5d06f03e421d0278679261cf76d727`; pre-p94 candidate tip `44401792`
is 17:05:44Z and reconciled p94 tip `b4b9ec56` is 17:26:19Z. Earlier live
probes on candidate `44401792` (saved in temp during this session) showed the
committed evidence bundle is stale relative to that tree:

- Fresh `release_gate.py` JSON: 25,805 B sha256
  `54d65038164fdfad273e85a966b948c9481e1625589a5309733ccf7d05c908b8`,
  generated 17:23:48Z, `BLOCKED` exit 2, 15 blockers, 14 components
  8 PASS / 5 BLOCKED / 1 FAIL, console 0/12/0 (same verdict counts as frozen
  `final_verdict.json` but bytes differ).
- Fresh strict placeholder scan: 45 blockers + 36 warnings = 81 findings in
  273 files, 10/10 rules (`FAIL`, JSON 24,698 B sha256
  `eddb9c7c321d3f1e9be1714d82c2352e3bf449401c3994e2b344059d5ba47d89`), vs
  committed 44/41/85 in 213 files (sha `0e281750...`).
- Fresh truth gate: status `pending` exit 3, doc_counts
  `{pass: 0, pending: 12, fail: 0, unknown: 0}`, truth_error_count 0,
  device selftest 116/116 (JSON 12,109 B sha256
  `ff36499484dad7108c5d5c5835a4c70ad65d72e49c9aa15d7e4f2de4f16b5d02`).

On the p94 owner branch those live tools (`release_gate.py`,
`release_truth_gate.py`, `check_wave5_no_placeholders.py`) are not present;
attempts returned exit 2 "can't open file". The owner branch intentionally
freezes the p85 evidence byte-for-byte and labels it a snapshot. Therefore this
audit proves internal evidence consistency and doc reconciliation on p94; it
does **not** prove freshness against an integrated p95 tree. p95 must rerun
the live gate/placeholder/truth gates on the integration tree and refresh
evidence hashes/docs together.

### 4. Independent owner-branch verification (all reproduced here)

- `audit_p85_blockers_agent25.py --p85-snapshot-root analysis/release_gate/p94_p85_snapshot --require-p85-tree --quiet`
  -> `PASS_15_OF_15_OPEN_BLOCKED_AT_P85 blockers=15 open_blocked=15 closed=0 evidence=36/36 checks=44/44 exit=0`.
- `doc_claim_audit_agent8.py` -> verdict `BLOCKED_NOT_RELEASE_READY`,
  stale 0 (archived ignored 2), archive range `[3, 797]`, links checked 405 /
  missing 0, sign-off rows 12 `{'PENDING': 12}`, device rows 10 non-pending 0,
  register artifacts 15/15, 7 PASS checks + expected
  `wave5_deliverables_merged_on_tree=FAIL`, blockers `WAVE5_NOT_ON_TREE`,
  `OPEN_GAPS_ON_MAIN`, `HARDWARE_PENDING`, exit 0. Its regenerated JSON
  (41,262 B sha256 `ac56399b...`) differs from committed
  `p94_doc_audit_agent8.json` (41,093 B sha `5d15719f...`) only because the
  board advanced to p94 done after the snapshot audit; all substantive counts
  match.
- `tools/ci/check_release_gaps.py` -> 6 passed, 0 failed, `RESULT: PASS`,
  exit 0.
- `tools/ci/audit_repo.py --skip-history --json` -> `passed: true`, 0
  violations, exit 0.

## Changes

All additive on branch `agent-11/help-p94` (based on `origin/main`
`f585f5dc9a8c41484d01be2769638dcebfec9efd`); no shared docs,
`board/tasks.json`, `bin/**`, `.agent/**`, or other agents' reports touched.

- `tools/ps4/release_gate/audit_p94_candidate_agent11.py` — deterministic
  read-only auditor, schema `dgps4.p94.candidate-truth-audit.v1`; exits 0 docs
  consistent, 1 drift/evidence inconsistency, 2 input/harness error.
- `tools/ps4/release_gate/test_audit_p94_candidate_agent11.py` — 22 fixture
  tests covering clean/deterministic output, archive markers/appendix,
  superseded-history handling, wrong/missing verdict path, placeholder count
  parsing (both text forms), canonical missing facts, sign-off table
  mismatch/missing row, manifest tamper, components/truth/placeholder/host/p28/
  release inconsistencies, and missing-evidence exit 2.
- `analysis/release_gate/p94_candidate_truth_audit_agent11.json` — 49,757 B
  sha256 `d05d8568086448e23126e12261e3948181c868873abeb0273e4f3af7039d74d8`
  for candidate `44401792` (exit 1, 62 findings).
- `analysis/release_gate/p94_reconciled_truth_audit_agent11.json` — 11,823 B
  sha256 `307b3b9797558c48cc88933f214a5c0ef14c9aeef466c357326ad81f40c045de`
  for reconciled owner `b4b9ec56` (exit 0, 0 findings).
- `reports/helpers/p94-agent-11.md` — this helper report.

## Verification

Commands run from `C:\dgps4-a11\repo` (Python 3.12.10; candidate and owner
worktrees `C:\dgps4-a11\wt-p95` and `C:\dgps4-a11\wt-p94` read-only):

| Command | Observed result |
| --- | --- |
| `python -X utf8 -m unittest tools.ps4.release_gate.test_audit_p94_candidate_agent11 -q` | `Ran 22 tests ... OK`, exit 0 |
| `python -m py_compile tools\ps4\release_gate\audit_p94_candidate_agent11.py tools\ps4\release_gate\test_audit_p94_candidate_agent11.py` | exit 0 |
| `python -X utf8 tools\ps4\release_gate\audit_p94_candidate_agent11.py --repo-root C:\dgps4-a11\wt-p95 --out analysis\release_gate\p94_candidate_truth_audit_agent11.json` | `DOCS_DRIFT_DETECTED exit=1 evidence=BLOCKED blockers=15 console=0/12 pending checks=8/8 findings=62`; output sha `d05d8568...`; second run identical |
| `python -X utf8 tools\ps4\release_gate\audit_p94_candidate_agent11.py --repo-root C:\dgps4-a11\wt-p94 --out analysis\release_gate\p94_reconciled_truth_audit_agent11.json` | `DOCS_CONSISTENT_WITH_EVIDENCE exit=0 evidence=BLOCKED blockers=15 console=0/12 pending checks=8/8 findings=0`; output sha `307b3b97...`; second run identical |
| `git diff --check` | exit 0, no whitespace errors |

Observed failures/limits: candidate audit exits 1 by design (62 real doc
drifts); live p95 gate tools are absent on the p94 owner branch (exit 2 "can't
open file"), so no fresh gate/ctest/placeholder run was claimed on p94; no
console hardware evidence exists. Frozen p85 evidence is for tree `df88f5dd`,
not `b4b9ec56`; freshness must be re-established by p95.

## Handoff

1. **Owner/integrator:** take the additive files
   (`tools/ps4/release_gate/audit_p94_candidate_agent11.py`,
   `test_audit_p94_candidate_agent11.py`, two evidence JSONs, this report) onto
   the p94/p95 integration tree; no shared doc edits are included.
2. **p95:** rerun this audit after reconciling/refreshing evidence on the
   integrated tree; exit 0 only proves docs match the committed evidence, not
   release readiness. Refresh evidence hashes via the live p95 gates and keep
   all 15 blockers `OPEN_BLOCKED` until code/hardware evidence closes them.
3. **Keep console gates PENDING:** 0 PASS / 12 PENDING / 0 FAIL; never flip a
   sign-off row without real PS4 console/GoldHEN evidence.
