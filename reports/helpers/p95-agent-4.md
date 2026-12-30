# p95-agent-4 — p95 helper: deterministic final evidence refresh generator + final gate rerun

> Truthful status at delivery: **BLOCKED (no RELEASE_READY)**. The owner's
> final assembled candidate was still not published on `origin/agent-2/p95`
> (latest observed: `6d4211a6`, 44401792 + p91 only; missing p86/p87/p88/p89/p90/
> p92/p93/p94/p16/p20 slices). The refresh generator and unit tests are
> delivered; a full real refresh on candidate base `44401792` is recorded below.
> The exact final gate must be rerun on the owner's final candidate commit.

## Summary

Helper work for p95 (final release-gate rerun & truthful signoff refresh, owner
agent-2). Delivered a deterministic, fail-closed evidence-refresh generator
(`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`) that re-runs the
real host-side verifiers on the candidate tree and rebuilds
`analysis/release_gate/final/` (`components.json`, `evidence_manifest.json`,
fresh evidence files, `refresh_run_agent4.json`) from scratch with full SHA-256
anchoring, plus unit tests. The generator never copies old p85 evidence and
never flips a component to PASS without backing command output; external
release-artifact (live GitHub v2.1 repack) and physical-PS4 console evidence
remain explicitly BLOCKED/PENDING.

The owner's final assembled candidate branch `agent-2/p95` was not published to
`origin` during this helper session (checked at ~18:10 UTC and again before
delivery), so the exact final gate command set could not be run against that
final head. The generator and the existing independent gate harness
(`tools/ps4/release_gate/p95_final_gate_rerun_agent4.py`) are ready for the
owner to run at the final commit; interim results below are from real commands
on candidate base `44401792` (clean detached worktree) and the helper branch.

Truthful release status: **BLOCKED** (never claimed RELEASE_READY). On
`44401792`: `release_gate.py` returns exit 2 `BLOCKED`; `release_truth_gate.py`
exit 3 `PENDING` (12/12 console gates PENDING, truth_errors=0); strict
placeholder scan FAIL (45 blockers + 36 warnings = 81 findings, 10/10 rules);
original parity not demonstrated; p28 runtime absent; p34 pinned source hash
stale; docs reconciliation check fails on signoff drift.

## Findings

1. **Refresh generator ready** (`tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`):
   - Rebuilds the evidence dir in a staging dir and swaps atomically; refuses a
     dirty candidate tree unless `--allow-dirty` (final run must be clean).
   - Runs fresh: clean host Release build (`scripts/build_host.ps1 -Clean
     -Config Release -CxxStandard 20 -Generator Ninja -NoTests`), `ctest
     --output-on-failure`, Python suites (`p34`, agent51 live-release, agent56
     bundle), `p34_compare.py` recheck vs committed
     `analysis/perf/p34_optimization.json`, `validate_repo.py --quick`
     (optional flag), `release_truth_gate.py --with-device-selftest`,
     `device_signoff_agent58.py`, strict `check_wave5_no_placeholders.py`,
     `verify_p30_release.py --reference-dir analysis/bundle_v2`, device
     selftest + agent26 evaluator gate + agent16 negatives + `release_gate.py
     --selftest` + agent41 independent suite + agent35 verifier, `verify_p29.py`,
     `verify_p31.py --skip-hardware-probe --skip-tests` (full tests opt-in),
     parity harness audit (`run_parity.py gate --require-original --host-smoke`,
     passing built `dg_runtime` binary when found, plus port-vs-original
     comparison reports), p28 source audit, docs (`doc_claim_audit_agent8.py`,
     `reconcile_release_gaps_agent11.py --check --json`), release-pipeline
     preflight (`bundle_reference.py verify` + bundle/split unit tests), and a
     local `branch_heads.json` snapshot.
   - Writes a fresh `components.json` covering all 13 required component IDs
     with per-evidence `{path, sha256}`, plus `evidence_manifest.json`
     (`dgps4.p85.evidence-manifest.v1`) over every non-control file.
   - Fail-closed rules: `release_artifacts` and `p30_release` stay BLOCKED
     because this refresh does not re-download published GitHub assets and no
     verified v2.1 final-runtime artifact evidence exists; `parity_original`
     PASS requires original goldens in the manifest, parity gate rc=0, and a
     genuine port-vs-original report (requires `diffs_exact`, `diffs_runtime`
     and original/replay fields; generic screenshot reports such as
     `analysis/parity/sample_report.json` are ignored); `no_placeholder` PASS
     only on strict rc=0; `signoff_truth` requires truth_errors=0 and intact
     static markers; `host_build_tests`/`p34_performance` fail on ctest/unit
     test/p34 hash mismatch; non-hygiene `validate_repo.py` failures fail
     `host_build_tests` while the two known pre-existing repo-hygiene failures
     are recorded as advisories.
2. **Smoke run on `44401792`** (real execution, `--skip-host-build
   --skip-validate-repo-quick --allow-dirty`, ~104 s):
   - Fresh bundle: 39 evidence files + `components.json` +
     `evidence_manifest.json`; `release_gate.py` verified
     `evidence_integrity PASS` (39 files, anchored=True), verdict `BLOCKED`
     exit 2, `release_ready=False`, console gates 0 PASS / 12 PENDING / 0 FAIL.
   - Component statuses: PASS `device_evaluator_machinery` (selftest 116/116,
     agent16 negatives 44/44 ok gaps_found=0, release_gate selftest rc=0,
     agent41 51/51 contract + 0/11 gaps, agent35 rc=0, agent26 37/39 with 0 open
     hardening gaps, agent58 44/46), `signoff_truth` (`release_truth_gate.py`
     rc=3 PENDING, 0 truth_errors, static markers full/covered), `release_pipeline`
     (bundle reference verify + bundle/split unit tests), `p29_device_markers`
     (PASS_WITH_PENDING exit 0: 5 PASS/1 PENDING), `p31_hardware_attempt`
     (VERIFIED_TRUTHFUL, 12/12 PENDING); FAIL `no_placeholder` (45 blockers + 36
     warnings = 81 findings, 10/10 rules, 273 files), `p34_performance`
     (p34_compare hash matches committed `c36220d8…` but p34 Python tests are
     46/47 — 1 failure); BLOCKED `release_artifacts` (0/12 console + no verified
     v2.1 artifact), `parity_original` (0 original goldens, gate rc=1, no valid
     port-vs-original report), `p28_runtime` (0/6 source checks: no
     `runtime_engine.*`, no RuntimeEngine in ps4_entry.cpp, no runtime tests/
     doc), `p30_release`, `docs_claims` (console pending, doc8 blockers,
     `reconcile_release_gaps_agent11 --check` rc=1: baseline
     `docs/ps4/release_signoff.md` bytes/sha256 drift, no-placeholder and parity
     criteria unmet).
   - `doc_audit_agent8.py` rc=0; `device_signoff_agent58.py` rc=1 with 44/46
     checks (failed `signoff_record_section_unfilled_placeholders`,
     `signoff_zero_real_console_evidence_inventory`) and truth JSON 2/4 — these
     are recorded as advisories in `device_evaluator_machinery`/`signoff_truth`
     because `release_truth_gate.py` itself reports 0 truth errors and 0 PASS
     claims; no PASS was fabricated.
3. **Real candidate gaps found (for owners, not silently fixed)**:
   - `src/render/software_backend.cpp` on `44401792` differs from the pinned
     p34 source hash: `tests/ps4/test_p34_ps4_build_evidence.py` fails
     `test_source_hash_matches_current_source` — committed
     `analysis/perf/p34_ps4_build_evidence.json` source sha256
     `80db1c7b…` vs actual `7179a4b9…` (46/47 p34 tests). This makes
     `host_build_tests`/`p34_performance` FAIL in a fresh full refresh until
     p34 evidence is re-pinned/confirmed by its owner.
   - `reconcile_release_gaps_agent11.py --check --json` exits 1 on
     `44401792`: `docs/ps4/release_signoff.md` bytes drift (pinned 14962 vs
     actual 16466) and sha256 drift (pinned `51a2934c…` vs actual
     `636bcce1…`).
   - `p28_runtime` remains absent from the candidate base (no
     `src/ps4_app/runtime_engine.*`, no RuntimeEngine binding, no
     `docs/ps4/runtime_entry_v2.md`, no host real-flow tests).
   - Parity on `44401792` has only 6 synthetic manifest entries / 0 original
     goldens and host-smoke fails without a built `dg_runtime`; p89 branch
     head earlier showed `analysis/parity/p89_port_vs_original.json` verdict
     `ORIGINAL_PARITY_GAP` (0/6 exact, 0/6 runtime, 0 port screenshots vs 66
     original) even with 3 original goldens.
4. **Unit tests**: `python -m unittest
   tests.ps4.test_p95_refresh_final_evidence_agent4 -v` — 10 tests OK
   (parsers, sanitize, fail-closed component synthesis, truth error demotion,
   validate-repo unexpected failure demotion, p34 mismatch demotion, p28
   auto-flow advisory surfaced without failing status).
5. **p28 audit advisory on p91 candidate**: on `origin/agent-2/p95 @6d4211a6`
   `ps4_entry.cpp` now has RuntimeEngine sources/tests/docs; the p28 audit
   records (if token scan shows auto-advance) an advisory that `RecoveredFlowDriver`
   advances 7 transitions automatically without an input read/poll token
   (`readInput|InputState|replay_input|ReplayRuntimeInput|--input|controllerState|padState`).
   This is surfaced in the component summary and evidence JSON, not hidden.

## Changes

- Added `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`:
  deterministic final evidence-refresh generator (CLI documented in module
  docstring; exit 0 = bundle refreshed, 2 = precondition/failure; optional
  `--run-gate --verdict-out`).
- Added `tests/ps4/test_p95_refresh_final_evidence_agent4.py`: 10 unit tests.
- Updated this helper report. No owner/main files, no original game files, no
  secrets committed. Additive only on `agent-4/help-p95`.

## Verification

Commands actually run (Windows, Python 3.12.10, repo root `C:\dgps4-a4\repo`):

```
python -m py_compile tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py
python -m unittest tests.ps4.test_p95_refresh_final_evidence_agent4 -v
  -> Ran 10 tests ... OK

python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py \
  --repo-root . --out-dir analysis/release_gate/_refresh_test_a4 \
  --skip-host-build --skip-validate-repo-quick --allow-dirty \
  --tree-label "agent4 refresh smoke test 2"
  -> REFRESHED ... (39 evidence files + components.json + evidence_manifest.json)
  -> evidence_integrity PASS (39 files, anchored=True)
  -> 5 PASS / 2 FAIL / 6 BLOCKED components (host_build_tests BLOCKED because
     skipped in smoke mode; details in Findings)

python tools/ps4/release_gate/release_gate.py --root . \
  --evidence-dir analysis/release_gate/_refresh_test_a4 \
  --json-out <temp>/refresh_verdict.json ...
  -> RELEASE GATE VERDICT: BLOCKED (exit 2); release_ready=False;
     host_checks_passed=False; console gates 0/12 PENDING.

# full refresh on clean detached worktree C:\dgps4-wt-p95-a4 @ 44401792
python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py \
  --repo-root C:\dgps4-wt-p95-a4 --out-dir analysis/release_gate/final \
  --build-dir C:\dgps4-build-p95-refresh-a4 --allow-dirty \
  --skip-validate-repo-quick --tree-label "agent4 full-refresh verification"
```

Full-refresh result (real clean detached worktree `C:\dgps4-wt-p95-a4` at
`44401792`, separate build dir `C:\dgps4-build-p95-refresh-a4`, tests enabled,
`validate_repo.py --quick` enabled, wall time 961.2 s, rc=0):

- `host_build_ctest.json`: configure/Release Ninja build rc=0, 599 build steps,
  453.1 s; CTest **183/184 passed, 1 failed** (`gameplay.scoring_ui`: 9/11
  tests, 3 failed checks — `test_scoring_ui.cpp:456 res.status_rows >= 6`,
  `:496 bound_hash == 0xC63C7FC25AED5837ULL (got 14440449046344901007 vs
  14284432590838257719)`, and `game_over_growth_and_choice`); p34 Python
  tests **46/47** (1 failure —
  `test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`,
  committed `80db1c7b...` vs actual `7179a4b9...` for
  `src/render/software_backend.cpp`); agent51 live-release **17/17**; agent56
  bundle **11/11**; `validate_repo.py --quick` **29/45 passed, 3 failed, 13
  skipped** in 396.2 s — failed ids `repo-hygiene-tests`, `repo-hygiene-audit`
  (known) and `placeholder-gate` (new unexpected failure → host_build_tests
  FAIL).
- Fresh bundle: **43 evidence files** + `components.json` +
  `evidence_manifest.json`; `release_gate.py --root . --evidence-dir
  analysis/release_gate/final` exit **2 BLOCKED**, `evidence_integrity PASS`
  (hash verified, anchored), components: PASS `device_evaluator_machinery`,
  `signoff_truth`, `release_pipeline`, `p29_device_markers`,
  `p31_hardware_attempt` (plus integrity); FAIL `host_build_tests`,
  `no_placeholder`, `p34_performance`; BLOCKED `release_artifacts`,
  `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`. Tree `dirty`
  in that gate run because generated evidence was intentionally left
  uncommitted in the scratch worktree; a final run must commit evidence first.
- All 29 executed steps (git snapshots, build/ctest, Python suites,
  validate_repo quick, p34 compare, truth gate, agent58, strict placeholder
  scan, p30 reference verify, device selftest/agent26/agent16/release_gate
  selftest/agent41/agent35, p29, p31, parity, doc8, reconcile agent11,
  bundle_reference verify/tests, release_split tests) are logged with argv, rc
  and duration in `analysis/release_gate/final/refresh_run_agent4.json` on the
  scratch worktree.

Final candidate observations while this helper ran (real `git ls-remote`,
18:39Z): `origin/agent-2/p95` = `6d4211a6` (44401792 + p91 only). Helper a21
and a34 independently reported: p89 absent (parity 6 synthetic/0 original,
gate fail; even p89 branch has 3 reference-only originals and
`ORIGINAL_PARITY_GAP`), p92 input-driven entry not merged (p91
`RecoveredFlowDriver` auto-advances 7 transitions without input), p94 docs not
merged (`reconcile_release_gaps_agent11 --check` fails on
`docs/ps4/release_signoff.md` drift; p94 tip also has stale citations
`host_build_tests.json`). These are owner blockers, reported not silently
fixed by this helper.

## 15-blocker closure table (truthful, refreshed base `44401792`)

Baseline = p85 committed bundle `analysis/release_gate/final/components.json`
(13 components, 15 blockers). Status below is derived from the fresh full
refresh on `44401792` (not from copying p85 claims). "PARTIAL" means part of
the original blocker text is satisfied on the refreshed tree but the overall
criterion still fails. This table is for the refreshed base; owner candidate
`6d4211a6` (44401792 + p91) changes up to four p28-related rows but is not the
final candidate and was not refreshed by this helper.

| # | Baseline blocker (component) | Status on refreshed `44401792` | Fresh evidence |
|---|---|---|---|
| 01 | v2 PKG embeds p21 ELF, no v2.1 repack (release_artifacts) | REMAINING / BLOCKED | no verified v2.1 final-runtime artifact; p30 reference verify 37/37 local only |
| 02 | 0/12 console hardware sign-off gates PASS (release_artifacts) | REMAINING | truth gate 0 PASS / 12 PENDING / 0 FAIL |
| 03 | 0 original golden traces / real original-vs-port pairs (parity_original) | REMAINING | manifest 6 synthetic / 0 original; no port-vs-original report |
| 04 | p14 parity tool not merged / original cache absent (parity_original) | PARTIAL | `tools/parity/run_parity.py` + manifest present on tree, but require-original gate fails (original_loaded=0) |
| 05 | 44 blocker + 41 warning = 85 placeholder/stub findings (no_placeholder) | REMAINING / FAIL | strict scan 45 blocker + 36 warning = 81 findings, 10/10 rules, 273 files |
| 06 | p28 owner branch WIP, no reports/tasks/p28.md (p28_runtime) | REMAINING on refreshed base | p28 runtime sources/report absent on `44401792`; p28 report exists only on upstream branches |
| 07 | ps4_entry.cpp lacks RuntimeEngine real-flow wiring (p28_runtime) | REMAINING on refreshed base | 0/6 p28 source checks on `44401792`; `6d4211a6` has wiring but auto-advance advisory |
| 08 | p28 modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) absent (p28_runtime) | REMAINING on refreshed base | absent from `44401792`; p91 merge upstream does not satisfy final p92 input-driven entry/scene3d per helper reports |
| 09 | no runtime_engine.* / runtime_entry_v2.md / integrated host test (p28_runtime) | REMAINING on refreshed base | absent on `44401792`; exists on upstream `6d4211a6` but not yet final |
| 10 | p30 v2.1 repack with final runtime required (p30_release) | REMAINING / BLOCKED | no verified final-runtime PKG artifact evidence; fail-closed |
| 11 | agent-4/p30 branch unmerged (p30_release) | REMAINING / BLOCKED | p30 release gate remains BLOCKED (no verified final artifact); no merge claim |
| 12 | 0/12 console gates PASS (docs_claims) | REMAINING | truth gate 12 PENDING; docs_claims BLOCKED |
| 13 | canonical docs reconciliation branch-local/stale (docs_claims) | REMAINING | doc_audit_agent8 blockers WAVE5_NOT_ON_TREE + OPEN_GAPS_ON_MAIN; `reconcile_release_gaps_agent11 --check` rc=1 (signoff drift) |
| 14 | 66-item dispositions partially/open/hardware-pending (docs_claims) | REMAINING | doc_audit_agent8 OPEN_GAPS_ON_MAIN 66 items/11 partial; docs_claims BLOCKED |
| 15 | wave-5 parity vs original and no-placeholder criteria unmet (docs_claims) | REMAINING | parity_original BLOCKED + no_placeholder FAIL -> docs_claims BLOCKED |

Refreshed-base closure: **0 CLOSED, 1 PARTIAL (#04), 14 REMAINING**. No
RELEASE_READY claim. Independent helper reports (a21/a27) on upstream
`6d4211a6` also report BLOCKED with p28/parity/docs/artifacts remaining, but
final closure must be judged by rerunning this refresh + final gate on the
owner's final assembled commit.

## Handoff / Next steps

- Owner `agent-2`: when the final candidate commit is on `origin/agent-2/p95`,
  run from a clean checkout of that commit:
  1. `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py
     --repo-root . --out-dir analysis/release_gate/final --tree-label "<final
     head>"` (full mode: host build + ctest + validate_repo quick unless
     `--skip-validate-repo-quick`; ~8–10 min);
  2. `python tools/ps4/release_gate/p95_final_gate_rerun_agent4.py --repo-root .
     --out-dir analysis/release_gate/p95_final_rerun --tree-label "<final head>"`
     or the exact required gate sequence:
     `release_gate.py --evidence-dir analysis/release_gate/final --json-out
     final_verdict.json`, `release_truth_gate.py`, `verify_p30_release`,
     `check_wave5_no_placeholders --strict`, `ctest`;
  3. Commit the refreshed evidence and rerun the gate on the committed clean
     tree; only exit 0 with `RELEASE_READY` may be reported as released,
     otherwise report `BLOCKED` with the real blockers.
- Fix before final refresh: re-pin/re-confirm p34 source hash for
  `src/render/software_backend.cpp`; reconcile `docs/ps4/release_signoff.md`
  drift for agent11 check; merge p28 runtime, real parity evidence and
  remaining placeholder fixes; v2.1 repack + console gates remain external
  blockers unless real artifacts/hardware evidence are produced.
- Helper status: tool + tests delivered on `agent-4/help-p95`; owner can run it
  directly. No fabricated PASS, no status flips, no placeholder claims.
