# p94 agent-47 — independent release-claims reconciliation audit

## Summary

Added a new, deterministic, stdlib-only release-claims reconciliation checker for
p94 / p95: `tools/ps4/release_gate/check_release_claims_agent47.py` (17 unit
tests in `test_check_release_claims_agent47.py`), plus its audit output
`analysis/release_gate/p94_release_claims_agent47.json`. No shared docs,
`tools/ci`, board, or other agents' reports were edited; all four files are new
and cherry-pickable from `agent-47/help-p94` (base `origin/main` @ `f585f5d`).

The checker cross-checks the release-claims contract against evidence bytes:
p85 final verdict/14-component/15-blocker truth, 36-file manifest re-hash
(1,080,011 B), 12-gate machine truth (0 PASS / 12 PENDING / 0 FAIL) across
`final_verdict.json`, `truth_gate.json`, `signoff_12gate_truth_agent58.json`,
`analysis/release_gaps.json`, `docs/ps4/release_signoff.md`,
`docs/ps4/device_testing.md` section 2.4, and the wave-5 register; v2.0
published-artifact verification versus the v2.1 repack requirement; the
agent-25 15-blocker audit (`PASS_15_OF_15_OPEN_BLOCKED_AT_P85`); active-doc
requirements, fake-pass absence, archive-marker safety, and cited evidence path
resolution. It fails closed (exit 2) on any required-check failure and supports
`--strict` for advisories.

Audit on pushed owner tip `agent-35/p94` @
`b4b9ec5624387b9de6a8acc46826305d808022c2`: **FAIL, 21/23 required checks pass
(2 fail), 4/5 advisories flagged, 0 PASS / 12 PENDING console gates**. The two
required failures are the same real stale citation in two places:
`docs/project_status.md:449` and `docs/RELEASE_NOTES.md:311` cite
`host_build_tests.json`, but the p85 bundle ships
`analysis/release_gate/final/host_build_ctest.json` (1,869 B) and no file named
`host_build_tests.json` exists. No fake-pass wording, blocker closure, gate
PASS, or manifest mismatch was found.

## Findings

Confirmed on `agent-35/p94` @ `b4b9ec5` (`tree.head` in the JSON):

- **Required failure — stale evidence filename (root cause of both FAILs):**
  - `docs/project_status.md:449`: `evidence (\`analysis/release_gate/final/host_build_tests.json\`). Standalone`
  - `docs/RELEASE_NOTES.md:311`: `see \`host_build_tests.json\` / \`host_ctest_final.txt\`.`
  - Actual file present: `analysis/release_gate/final/host_build_ctest.json`
    (1,869 B). Fixing those two citations to `host_build_ctest.json` (and
    `host_build_p85.txt` / `host_ctest_final.txt` as appropriate for the CMake log)
    should turn both required checks green on the owner branch.
- **Required checks that pass (21/23):** final verdict truth (`BLOCKED`, exit 2,
  `release_ready=false`, `host_checks_passed=false`, 15 blockers, 14 verdict
  components = 8 PASS / 5 BLOCKED / 1 FAIL, blocking split
  `release_artifacts=2, parity_original=2, no_placeholder=1, p28_runtime=4,
  p30_release=2, docs_claims=4`); manifest re-hash 36/36 files, 1,080,011 B,
  0 missing/mismatch/extra/duplicate; components/verdict/evidence_integrity
  anchors consistent; truth_gate pending/exit 3/0 verified PASS/12 pending/
  `truth_errors=[]`; signoff-12-gate agent-58 truth 4/4; live release
  `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`/exit 3/v2.1 repack required/
  PKG embeds p21 ELF; bundle-uniform720-v2 24/24 checks, 102/102 assets,
  PASS/exit 0; wave-5 register 927 remaining items, 15/15 partial subsystems,
  17 rejected claims, 79 branch gaps, main gate 44/41/85, NOT_RELEASE_READY,
  0 PASS / 12 PENDING gates; agent-25 blocker audit 15/15 OPEN_BLOCKED, 0
  closed, 36/36 evidence, 4/4 anchors, 44/44 required checks;
  `docs/ps4/release_signoff.md` 12 rows numbered 1..12 all PENDING with
  canonical gate keys (row 12 key `evaluation` inferred from row number;
  `final_verdict.json` uses the documented `workflow_evaluation` alias) and an
  unfilled hardware record (12/12 placeholder/template fields);
  `docs/ps4/device_testing.md` 2.4 has 10 rows all `**PENDING**`; active docs
  state 0 PASS / 12 PENDING, BLOCKED, not release-ready, no physical console,
  v2.1 repack, and 15 blockers; no active-doc fake-pass/overclaim lines; no
  active stale clean-room/wave-4 wording hits (0); archive safety passes.
- **Archive boundary observation (accepted, with context):**
  `docs/RELEASE_GAPS.md` (797 lines) is intentionally a whole-document
  historical wave-4 q08 archive: the HTML start marker is at line 3 and end
  marker at line 797, with only the H1 outside (`active_nonblank_lines_outside_archive=1`).
  Its header (lines 5-14) explicitly labels it `HISTORICAL WAVE-4 AUDIT` and
  links current status docs (`project_status.md`, `RELEASE_NOTES.md`,
  `real_port_plan.md`, `release_signoff.md`), so the checker's
  `entire_document_archive` branch passes it as historical provenance. Current
  wave-5 status is therefore carried by the other active docs, not by this
  file. If integration expects a current wave-5 register rendered in
  `docs/RELEASE_GAPS.md`, that is a separate owner/integrator decision; the
  checker will re-scan it automatically if the archive boundary moves.
- **Advisories (not failures):**
  1. `evidence.p85_anchor_hashes`: `docs/ps4/release_signoff.md` is now 12,125 B
     sha256 `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`
     versus frozen p85 anchor 16,466 B sha256
     `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`; the
     other 3 pinned anchors (`final_verdict.json` `8f615b4d...`, `components.json`
     `274edaa3...`, `evidence_manifest.json` `e50cc314...`) still match.
  2. `evidence.truth_gate_snapshot_freshness`: frozen `truth_gate.json` records
     `inputs.signoff_sha256=636bcce1...` (p85 bytes), stale versus current
     reconciled signoff `f40e13b3...`; `device_testing_sha256` still matches
     (`a3afd99f...`). Re-run/annotate the truth gate at p95 integration.
  3. `evidence.blocker_audit_staleness`: same expected frozen-p85 snapshot drift
     for `docs/ps4/release_signoff.md` only.
  4. `docs.other_cited_paths`: 2 analysis citations
     (`analysis/ps4/device_markers.json` in `release_signoff.md:78` and
     `RELEASE_NOTES.md:243`) and 7 branch-only template paths (`reports/tasks/p28.md`,
     `reports/tasks/p31.md`, `docs/ps4/runtime_entry_v2.md`) are not on the p94
     branch; 4 paths (`src/ps4_app/device_markers.cpp` at `project_status.md:110`
     and `device_testing.md:615`, `analysis/release_gaps_wave5.json` at
     `project_status.md:110`, `docs/ps4/release_gaps_wave5_reconciliation.md` at
     `project_status.md:111`) resolve only through the frozen
     `analysis/release_gate/p94_p85_snapshot/` mirror. They are tracked as
     advisory diagnostics, not fake-pass or truth failures.
- **Baseline runs on earlier trees (fail-closed demonstration):**
  - `origin/agent-2/p85` @ `f32138b4`: FAIL, 20/21 required pass, 2/5
    advisories; missing verdict path cited by pre-p94 docs
    (`analysis/release_gate/final/release_gate_verdict.json`, 3 occurrences).
  - p95 candidate `agent-4/help-p95` @ `4440179`: FAIL, 21/23 required pass,
    2/5 advisories; active docs do not state the 15 p85 blockers / audit, and
    cite the old `final/release_gate_verdict.json` path. Confirms the checker
    does not rubber-stamp stale docs on candidate trees.
- **Reported to owner in `#p94`:** posted the `host_build_tests.json` stale
  citation finding and p85 snapshot-drift advisories against `b4b9ec5` before
  delivery; no shared-doc edits were made by this helper.

## Changes

All files are new; nothing existing was modified or deleted.

- `tools/ps4/release_gate/check_release_claims_agent47.py` — 69,823 B, sha256
  `f46cee44ba9be0fbe5ef1676e6197b5f4a869535c07e077d21b243ec7c32dfc4`.
  CLI `--repo-root`, `--out`, `--strict`; schema
  `dgps4.p94.release-claims-check.agent47/1`; 23 required checks + 5 advisory
  checks on a full candidate tree.
- `tools/ps4/release_gate/test_check_release_claims_agent47.py` — 29,385 B,
  sha256 `2a65ede8245b9b5c5ecc6f2085a18e8e1f5925b5c3427f96a321fb57f7d89a0d`.
  17 stdlib `unittest` tests using a generated contract-exact fixture (36
  manifest files / 1,080,011 B, 15 blockers over 6 components, 12 PENDING
  gates), including tamper/negative tests for verdict release_ready, console
  gate PASS, signoff row PASS, concrete hardware signoff, device_testing PASS,
  fake-pass active claim, unbalanced archive markers, missing evidence path,
  `host_build_tests.json` citation, wave-5 tamper, blocker-audit tamper,
  truth_gate tamper, optional audit skip, archive-ignored historical fake claim,
  parser helpers/gate alias, deterministic render and CLI exit codes.
- `analysis/release_gate/p94_release_claims_agent47.json` — 18,875 B, sha256
  `2e83a7f3ce791f974331aa4df1e820d9acaa2b5beb65ea8c8c384fb404e0f0b6`;
  deterministic audit of `agent-35/p94` @ `b4b9ec5` (recorded `inputs` hashes,
  per-check evidence, summary).
- `reports/helpers/p94-agent-47.md` — this report.

No original game files, binaries, media, credentials, or secrets were added.

## Verification

Commands actually run from `C:\dgps4-a47\repo` (branch
`agent-47/help-p94`, base `origin/main` @ `f585f5d`):

```powershell
python -m unittest discover -s tools/ps4/release_gate -p "test_check_release_claims_agent47.py" -v
# Ran 17 tests in 2.136s -- OK

python tools\ps4\release_gate\check_release_claims_agent47.py `
  --repo-root C:\dgps4-a47\wt-p94-owner `
  --out analysis\release_gate\p94_release_claims_agent47.json
# RELEASE CLAIMS CHECK (agent-47, p94)
# tree=b4b9ec5624387b9de6a8acc46826305d808022c2 verdict=FAIL
# required=21/23 advisory_flagged=4/5 console=0P/12Pending
# FAIL docs.final_evidence_paths_resolve: 1 cited release-gate evidence path(s) missing:
#   analysis/release_gate/final/host_build_tests.json
# FAIL docs.host_build_evidence_filename: 2 active-doc citation(s) of host_build_tests.json;
#   p85 evidence ships host_build_ctest.json (exists=True, wrong_name_exists=False)
# wrote analysis\release_gate\p94_release_claims_agent47.json (18875 bytes
#   sha256=2e83a7f3ce791f974331aa4df1e820d9acaa2b5beb65ea8c8c384fb404e0f0b6)
# exit 2

# byte-identical rerun to temp output:
python tools\ps4\release_gate\check_release_claims_agent47.py `
  --repo-root C:\dgps4-a47\wt-p94-owner `
  --out C:\Users\RDP\AppData\Local\Temp\opencode\p94_claims_rerun.json
# wrote ... 18875 bytes sha256=2e83a7f3ce791f974331aa4df1e820d9acaa2b5beb65ea8c8c384fb404e0f0b6
# Get-FileHash both files -> 2e83a7f3ce791f974331aa4df1e820d9acaa2b5beb65ea8c8c384fb404e0f0b6

python tools\ps4\release_gate\check_release_claims_agent47.py --repo-root C:\dgps4-a47\wt-p85
# tree=f32138b4f01e1ce838db38ff289ba395c95d1103 verdict=FAIL required=20/21
# advisory_flagged=2/5 console=0P/12Pending; exit 2

python tools\ps4\release_gate\check_release_claims_agent47.py --repo-root C:\dgps4-a47\wt-audit-p95
# tree=4440179280568a1768b338911d043c0b0d7c4d22 verdict=FAIL required=21/23
# advisory_flagged=2/5 console=0P/12Pending; exit 2
```

Owner-tip audit JSON summary: `required_total=23`, `required_passed=21`,
`required_failed=2`, `advisory_total=5`, `advisory_flagged=4`,
`console_gates={status:PENDING, pass:0, pending:12, fail:0}`,
`p85_verdict={status:BLOCKED, exit_code:2, release_ready:false, blockers:15}`,
`p85_blocker_audit={result:PASS_15_OF_15_OPEN_BLOCKED_AT_P85,
blockers_open_blocked:15, blockers_closed:0, evidence_files_verified:36,
anchors_ok:4, checks_required_passed:44, checks_required:44}`.

Recorded owner-tip input anchors (in `inputs`):
`docs/ps4/release_signoff.md` 12,125 B `f40e13b3...`;
`docs/ps4/device_testing.md` 71,049 B `a3afd99f...`;
`docs/RELEASE_GAPS.md` 83,018 B `3f21ad71...`;
`analysis/release_gate/final_verdict.json` 25,856 B `8f615b4d...`;
`analysis/release_gate/final/components.json` 26,192 B `274edaa3...`;
`analysis/release_gate/final/evidence_manifest.json` 5,933 B `e50cc314...`;
`analysis/release_gate/final/truth_gate.json` 12,111 B `ea8ec944...`;
`analysis/release_gate/p94_p85_blocker_audit.json` 95,608 B `f3b4a328...`.

## Handoff / Next steps

1. Owner/integrator: fix the two stale citations from `host_build_tests.json` to
   `host_build_ctest.json` (`docs/project_status.md:449`;
   `docs/RELEASE_NOTES.md:311`) and re-run the checker on the updated p94/p95
   candidate; both required failures should clear (advisories may remain until
   p95 re-runs gate evidence).
2. p95 integration should merge this helper's 4 new files (or cherry-pick the
   tool/test/JSON/report) and re-run on the merged candidate once
   `analysis/release_gaps_wave5.json` and wave-5 reports are top-level; pass
   `--out analysis/release_gate/p94_release_claims_agent47.json` for a fresh
   deterministic evidence snapshot.
3. At p95 closure, re-run the real release gate/truth gate against the final
   `docs/ps4/release_signoff.md` and `docs/ps4/device_testing.md` bytes (or
   annotate the frozen p85 snapshot explicitly) so the three snapshot-freshness
   advisories resolve; do not claim console PASS without real PS4 evidence
   (still 0 PASS / 12 PENDING, 15 blockers OPEN_BLOCKED at p85).
4. No unresolved work is hidden in this helper slice: 17/17 tests pass; the two
   owner-tip required failures are documented above and are outside this
   helper's new-files-only scope. No console/hardware gate status changed.
