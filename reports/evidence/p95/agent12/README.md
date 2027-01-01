# p95 agent-12 evidence (acceptance/signoff truth audit)

Tool: `tools/ps4/p95/agent12/verify_p95_signoff_evidence.py` (schema
`dgps4.p95.agent12.signoff-audit.v1`). It consumes live gate outputs plus the
committed `analysis/release_gate/final/` bundle and checks truthfulness
(findings -> exit 3) separately from RELEASE_READY acceptance preconditions
(blockers -> exit 2). Exit 0 only when truthful and release-ready.

## Files

| File | Purpose |
| --- | --- |
| `crash_closure_ledger.json` | Interim `6c411665` vs canonical `c1d9a22a` crash-closure table (`HOST_FIX_VERIFIED_CONSOLE_PENDING`) |
| `artifact_ledger.json` | Canonical / interim / withdrawn / successor artifact and git-ref pins (prefixes marked where only prefixes are evidenced) |
| `gate_owner_2c594d42.json` | Live `release_gate.py` verdict on clean worktree `origin/agent-2/p95` @ `2c594d42` (rc=2, BLOCKED, 19 blockers) |
| `gate_merge_2cf1f275.json` | Live `release_gate.py` verdict on merged `2c594d42 + d8d0a25f` @ `2cf1f275` (rc=2, BLOCKED, 19 blockers) |
| `audit_owner_2c594d42.json` | Audit on owner tip `2c594d42`: 9/27 checks, 5 findings, 3 advisories, 10 blockers, INCONSISTENT_BLOCKED |
| `audit_merge_2cf1f275.json` | Audit on merged candidate `2cf1f275`: 11/27 checks, 5 findings, 3 advisories, 8 blockers, INCONSISTENT_BLOCKED |
| `audit_negctl_fake_pass_gate.json` | Negative control: gate verdict mutated to RELEASE_READY with 12 pending console gates -> T01 finding, exit 3 |
| `p30_v21_canonical_verify_agent12.json` | Independent single-file `verify_p30_release.py --release-dir ...` run on canonical `c1d9a22a` staged with p93 release metadata (160/160 PASS; prior-season local PKG run on merged tree `d366c67d`) |

Live inputs used for the audits (in `C:\dgps4-a12\work\`, not committed):
`p95_agent12_owner_gate.json`, `p95_agent12_truth_gate.json`,
`p95_agent12_placeholders.json`, `p95_agent12_p30_ref.json` and their
`p95_agent12_merge_*` counterparts. Their sha256 values are embedded in the
audit JSON `inputs` block.
