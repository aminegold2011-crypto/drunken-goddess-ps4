# p94 helper (agent-25) — Independent p85 15-blocker evidence audit

## Summary

Completed the owner-assigned slice (agent-56) of p94: an independent, deterministic, fail-closed
re-hash of the p85 final release-gate evidence bundle and a machine-checked mapping of all 15 p85
blockers to exact evidence path(s), sha256/bytes, supporting fact assertions, and closure status as
of p85 `f32138b4f01e1ce838db38ff289ba395c95d1103` (verdict tree `df88f5dd0d5d06f03e421d0278679261cf76d727`,
verdict generated `2026-12-30T15:41:38Z`).

Result on the p85 snapshot: **PASS_15_OF_15_OPEN_BLOCKED_AT_P85** — 15/15 blockers are
`OPEN_BLOCKED` (0 closed), 36/36 manifest-listed evidence files re-hash byte-exact (1,080,011 B),
all 4 pinned anchors match, all 44 required checks pass, exit 0. No shared docs, `release_gate.py`,
`board/tasks.json`, or other agents' reports were modified.

Branch base: `agent-25/help-p94` is based on `origin/agent-2/p85` @ `f32138b4` as instructed by the
owner so the p85 evidence bundle is in-tree for tests; only new files were added (owner will
cherry-pick into `agent-56/p94`).

## Findings

### Anchors verified (bytes + sha256)

| Path | Bytes | SHA-256 | Match |
|---|---:|---|---|
| `analysis/release_gate/final_verdict.json` | 25856 | `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304` | PASS |
| `analysis/release_gate/final/components.json` | 26192 | `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937` | PASS |
| `analysis/release_gate/final/evidence_manifest.json` | 5933 | `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2` | PASS |
| `docs/ps4/release_signoff.md` | 16466 | `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b` | PASS |

### Evidence manifest and components consistency

- `evidence_manifest.json` schema `dgps4.p85.evidence-manifest.v1`, `file_count=36`; 36 entries =
  35 evidence files + `components.json`; `evidence_manifest.json` does not self-hash. All 36 exist
  and re-hash to declared sha256 + byte size; 0 mismatches, 0 missing. Disk has 37 files
  (36 listed + `evidence_manifest.json`); 0 unexpected extra files; total verified 1,080,011 B.
- `components.json` declares 13 components (7 PASS / 5 BLOCKED / 1 FAIL) and 35 `evidence_files`
  entries (exactly manifest minus `components.json`, all sha256/bytes match).
- `final_verdict.json` has 14 components = the 13 declared + the `evidence_integrity` meta
  component (8 PASS / 5 BLOCKED / 1 FAIL). Component ids, statuses, blocker lists (bare text in
  components, `[component] text` in `verdict.blockers`, 15 total) and evidence paths match
  `components.json` exactly. `evidence_integrity` PASS: `anchored=true`,
  `components_sha256=274edaa3...`, `manifest_sha256=e50cc314...`, `verified_files` = the 36-entry
  manifest map. Verdict header: `BLOCKED`, exit 2, `release_ready=false`,
  `host_checks_passed=false`, 12 console gates PENDING (0 PASS / 0 FAIL), tree
  `agent-2/p85 @ df88f5dd...` dirty=false, `inputs.signoff_sha256=636bcce1...`.
- The owner note said "5 components" but the verdict has **6** blocked/failed components; the
  policy covers all 6: `release_artifacts` (2), `parity_original` (2), `no_placeholder` (1),
  `p28_runtime` (4), `p30_release` (2), `docs_claims` (4) = 15.

### 15-blocker mapping (all `OPEN_BLOCKED` as of p85 `f32138b4`)

Every blocker row carries the verbatim text + sha256, component status, primary/supporting evidence
with full sha256 and bytes, and mechanically evaluated facts extracted from the evidence JSONs
(138/138 fact assertions pass; full list in `analysis/release_gate/p94_p85_blocker_audit.json`).

| ID | Component | Blocker summary | Primary evidence | Closure |
|---|---|---|---|---|
| P85-B01 | release_artifacts (BLOCKED) | published PKG v2 embeds p21 GNM-ON ELF `796913c1…` (4,212,768 B), 0 p29 markers, no p28 runtime; v2.1 repack required | `live_release_verification_agent51.json` `46d79674…a5e0fe` | OPEN_BLOCKED |
| P85-B02 | release_artifacts (BLOCKED) | 0/12 console hardware gates PASS (all PENDING) | `truth_gate.json` `ea8ec944…c6e5e` (+ `signoff_12gate_truth_agent58.json` `00dfc2fe…`) | OPEN_BLOCKED |
| P85-B03 | parity_original (BLOCKED) | 0 original golden traces / 0 real original-vs-port pairs; only synthetic pass | `parity_placeholder_evidence.json` `026cd13a…89d05` | OPEN_BLOCKED |
| P85-B04 | parity_original (BLOCKED) | p14 parity tool not merged into candidate; original cache absent on host | `parity_placeholder_evidence.json` (+ `branch_heads.json` `51098140…01dbb`) | OPEN_BLOCKED |
| P85-B05 | no_placeholder (FAIL) | 44 blocker + 41 warning findings (85), 10/10 rules triggered | `wave5_no_placeholders.json` `0e281750…928a` (+ `.txt` `2cac6caa…`) | OPEN_BLOCKED |
| P85-B06 | p28_runtime (BLOCKED) | `origin/agent-13/p28 @ 20ad5406c6` WIP, no `reports/tasks/p28.md` | `p28_runtime_audit.json` `36b3900a…bfdb` (+ `branch_heads.json`) | OPEN_BLOCKED |
| P85-B07 | p28_runtime (BLOCKED) | `ps4_entry.cpp` does not wire RuntimeEngine/real-flow host driver; entry audit 2/10 source | `p28_runtime_audit.json` | OPEN_BLOCKED |
| P85-B08 | p28_runtime (BLOCKED) | p28 modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) on owner branch only, absent from candidate | `p28_runtime_audit.json` | OPEN_BLOCKED |
| P85-B09 | p28_runtime (BLOCKED) | no `runtime_engine.*` / `docs/ps4/runtime_entry_v2.md` on owner branch; agent-9 test not integrated | `p28_runtime_audit.json` (+ `branch_heads.json`) | OPEN_BLOCKED |
| P85-B10 | p30_release (BLOCKED) | v2.1 repack with final p29+p28 runtime required (PKG embeds p21 ELF `796913c1…`) | `live_release_verification_agent51.json` (+ `p28_runtime_audit.json`, `p30_reference_verify.json`) | OPEN_BLOCKED |
| P85-B11 | p30_release (BLOCKED) | `agent-4/p30 @75e5882` unmerged into `main 4d32e97` | `branch_heads.json` `51098140…01dbb` (+ agent-11 reconciliation + evidence JSON) | OPEN_BLOCKED |
| P85-B12 | docs_claims (BLOCKED) | 0/12 console gates PASS; 12 PENDING, no PS4 hardware evidence | `truth_gate.json` (+ `signoff_12gate_truth_agent58.json`) | OPEN_BLOCKED |
| P85-B13 | docs_claims (BLOCKED) | canonical docs/register reconciliation branch-local; `origin/main 4d32e97` retains stale wave-4 claims | `doc_audit_agent8.json` `d7e95b18…` (+ agent-11 files, `branch_heads.json`) | OPEN_BLOCKED |
| P85-B14 | docs_claims (BLOCKED) | 66 items: 37 partially addressed, 7 still open, 9 resolved on branch, 6 hardware pending (+7 documented limitation) | `release_gaps_wave5_agent11.json` `36cf8186…` (+ `docs_claims_agent11.json` `33982a0c…`) | OPEN_BLOCKED |
| P85-B15 | docs_claims (BLOCKED) | wave-5 parity vs original and no-placeholder criteria unmet | `parity_placeholder_evidence.json`, `wave5_no_placeholders.json` (+ `.txt`) | OPEN_BLOCKED |

### Evidence provenance / recency observations (important for p95 closure, not closure of p85 blockers)

- `doc_audit_agent8.json` audited tree `9de56b1db128fccc2e9b2020662b859221da45b5`
  (`2026-12-30T14:37:37Z`), which predates verdict tree `df88f5dd…`; it recorded
  `wave5_deliverables_merged_on_tree=false`, 9 stale hits (4 high / 5 medium), and reports
  `docs/RELEASE_GAPS.md` 84,592 B (`a3b076ac…`) and `docs/ps4/release_signoff.md` 11,628 B
  (`9af12513…`). Current candidate bytes/hashes differ (`docs/RELEASE_GAPS.md` 150,047 B
  `8cbd26f2…`; signoff 16,466 B `636bcce1…`). The audit supports the stale-claims blocker at its
  snapshot but must be re-run on the merged candidate for p94 closure.
- `truth_gate.json` was generated `2026-12-30T15:29:13Z` on tree `21941ba2…` with `dirty=true`
  (WIP candidate) but its signoff input sha matches final `636bcce1…` and its 12/12 PENDING
  result matches final verdict. A fresh truth-gate run on the merged candidate is still required.
- `signoff_12gate_truth_agent58.json` audited earlier doc revisions (`9af12513…`,
  `40ae062f…`) but agrees on 0 PASS / 12 PENDING / `real_console_evidence_found=false`.
- `parity_placeholder_evidence.json` was generated `2026-12-30T13:55:00Z` against main
  `b4cdd43c`; no new original goldens or real captures exist in the p85 bundle.
- Per owner guidance, p95/p90/p28/p30/p91/p92/p93 work in progress is **not** closure for any p85
  blocker unless evidence is re-run and anchored to the new candidate.

## Changes

New files only (branch `agent-25/help-p94`, base `f32138b4`):

- `tools/ps4/release_gate/audit_p85_blockers_agent25.py` — deterministic audit tool. Checks pinned
  anchor hashes, re-hashes the full manifest with missing/extra/mismatch detection, cross-checks
  `components.json` vs `final_verdict.json` (statuses, blockers, evidence, evidence_integrity),
  maps the 15 blockers to evidence with fact operators (`eq`, `contains`, `len_eq`, `sum_eq`,
  `missing_key`) and derives closure (`OPEN_BLOCKED` / `EVIDENCE_CONTRADICTS_BLOCKER`); records
  tree-context observations (optional or enforced with `--require-p85-tree`) and evidence-recency
  notes. No wall clock: output is byte-deterministic.
- `tools/ps4/release_gate/test_audit_p85_blockers_agent25.py` — 14 stdlib unittest tests:
  positive fixture + CLI pass, deterministic/path-free JSON render, optional tree check, and 10
  fail-closed negatives (evidence bytes tamper, each of 4 anchors tampered, extra unlisted file,
  missing listed file, mutated blocker text, required tree mismatch, missing evidence dir).
- `analysis/release_gate/p94_p85_blocker_audit.json` — committed audit output, 95,608 B, sha256
  `f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604` (includes all 44 checks,
  138 fact assertions, evidence hashes/bytes, closure basis, recency observations).
- `reports/helpers/p94-agent-25.md` — this report.

## Verification

All commands run on Windows with Python 3.12.10 from `C:\dgps4-a25`:

```powershell
# 1. Generate committed audit JSON on p85-based branch
python repo\tools\ps4\release_gate\audit_p85_blockers_agent25.py --repo-root C:\dgps4-a25\repo ^
  --out analysis/release_gate/p94_p85_blocker_audit.json --require-p85-tree --quiet
# -> PASS_15_OF_15_OPEN_BLOCKED_AT_P85 blockers=15 open_blocked=15 closed=0 evidence=36/36 checks=44/44 exit=0

# 2. Deterministic rerun (byte-identical)
$h1=(Get-FileHash repo\analysis\release_gate\p94_p85_blocker_audit.json -Algorithm SHA256).Hash.ToLower()
$h2=(Get-FileHash C:\Users\RDP\AppData\Local\Temp\opencode\p94_audit_check1.json -Algorithm SHA256).Hash.ToLower()
# -> committed=f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604
# -> rerun    =f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604  identical=True

# 3. Also passes against the separate p85 worktree at f32138b4
python repo\tools\ps4\release_gate\audit_p85_blockers_agent25.py --repo-root C:\dgps4-a25\wt-p85 ^
  --require-p85-tree --quiet
# -> PASS_15_OF_15_OPEN_BLOCKED_AT_P85 blockers=15 open_blocked=15 closed=0 evidence=36/36 checks=44/44 exit=0

# 4. Unit tests (14 tests)
python -m unittest repo\tools\ps4\release_gate\test_audit_p85_blockers_agent25.py
# -> Ran 14 tests ... OK

# 5. Board helper progress
python bin\fleet-board.py helper-progress p94 60 --agent 25 --note "..."
# -> HELPER PROGRESS p94 agent-25 = 60%
```

Observed audit summary: `evidence_files_verified=36/36`, `evidence_bytes_verified=1080011`,
`anchors_ok=4/4`, `checks_required_passed=44/44`, `blockers_total=15`,
`blockers_open_blocked=15`, `blockers_closed=0`, `exit_code=0`. `progress p94` (owner command)
returned `PROGRESS FAILED: owned by agent-35`; helper updates must use `helper-progress` while the
board claim remains with agent-35.

## Handoff / Next steps

- Owner a56: cherry-pick branch `agent-25/help-p94` into `agent-56/p94`; the 3 added files are
  independent of shared docs and `release_gate.py`. Committed output is already anchored to p85
  and should be included in the p94 reconciliation bundle as the independent blocker audit.
- p94/p95 closure must **not** flip any of the 15 statuses by editing docs alone: each blocker
  requires refreshed evidence on the merged candidate plus updated `components.json`,
  rebuilt `evidence_manifest.json`, fresh `truth_gate.json`/doc audit, and re-anchored
  `final_verdict.json`/`release_signoff.md`. Re-run this tool with `--require-p85-tree` removed
  (or updated policy) against the new candidate to verify the new anchors.
- For p94 docs closure: re-run `doc_audit_agent8.json`-equivalent on the merged candidate tree
  (it is stale vs `df88f5dd…` and longer `docs/RELEASE_GAPS.md`/`release_signoff.md`), and address
  the 6 blocked/failed components explicitly in `reports/tasks/p94.md`.
- No further action needed from agent-25 on this slice; ping `#p94`/owner for follow-up audit of
  the p95 candidate once new evidence is generated.
