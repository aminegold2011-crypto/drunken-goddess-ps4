# agent-17 p95 evidence (owner tip 2c594d42 audit + independent gate reruns)

All commands run on a fresh RDP at `C:\dgps4-a17\repo`, branch
`agent-17/help-p95` starting from `origin/agent-2/p95` @
`2c594d427ecd8ce812937b0572227aa940326d69`.

## Commands and raw results (clean tree, HEAD 2c594d42)

| Command | rc | Result |
|---|---:|---|
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out <tmp>\final_verdict_clean_2c594d42.json` | 2 | BLOCKED, `release_ready=False`, `host_checks_passed=False`, 19 blockers, 14 components with `evidence_integrity` (5 PASS / 4 FAIL / 5 BLOCKED), 0/12 console PASS (12 PENDING); tree head `2c594d427e...`, dirty=false; verdict sha256 `042b6741b4266d459c4c15030f710f8faf5f7bfc04eb5eb633076af6956d05e7` |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out <...> --md <...>` | 3 | pending, gates PASS 0 / PENDING 12 / FAIL 0, truth_errors 0, device selftest 116/116 |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <...>` | 0 | PASS, blockers 0 warnings 0 findings 0 rules 0/10, 292 files |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out <...>` | 0 | PASS mode=reference checks=37/37 failed=0 |
| `python tools\ps4\p95\agent17\audit_p95_owner_tip_agent17.py --repo-root . --json-out ...` | 0 | 8/15 checks pass, 7 truth/integration gaps (see audit JSON) |

## Findings on owner tip 2c594d42

1. **`analysis/release_gate/final_verdict.json` is stale p85, not refreshed.**
   sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`
   (25,856 B), generated `2026-12-30T15:41:38Z`, tree head
   `df88f5dd0d5d06f03e421d0278679261cf76d727` branch `agent-2/p85`, 15 blockers,
   components include `host_build_tests PASS`, `no_placeholder FAIL`,
   `p29 PASS`, `p31 PASS`, `p34 PASS`. `reports/tasks/p95.md` claims this file
   was "refreshed from the exact release gate run" — contradicted by the bytes.
   The refreshed `analysis/release_gate/final/components.json` (44-file anchored
   manifest, verified by `evidence_integrity PASS`) instead has 13 components /
   19 blockers for candidate `4bf6eace`.
2. **Report gate-results section absent.** `reports/tasks/p95.md` still says
   exact commands/exit codes/blocker list "are appended ... below after the
   clean-tree refresh completes"; no such section exists.
3. **Owner refresh blockers (real evidence in committed bundle):**
   - `host_build_tests FAIL`: build rc0 658 steps, ctest 198/198 PASS, but
     p34 python 46/47 (1 failure) and `validate_repo.py --quick` 27 PASS /
     8 FAIL / 10 SKIP of 45: `json-files`, `asset-pipeline-gate`,
     `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
     `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate`.
   - `p29_device_markers FAIL`: STALE-10/STALE-11 (`docs/ps4/release_signoff.md`
     lines 78/57), STALE-13 (`docs/ps4/runtime_constraints.md:10`), STALE-16
     pending shared.
   - `p31_hardware_attempt FAIL`: `test:p31_added_tests` timeout after 300 s;
     warning `manifest_verify:analysis/release_gate/final rc=2`.
   - `p28_runtime BLOCKED`: ps4_entry.cpp missing console-command tokens.
   - `parity_original BLOCKED`: ORIGINAL_PARITY_GAP 0/6, 0 port screenshots vs 66.
   - `release_artifacts`/`p30_release BLOCKED`: 0/12 console gates, no
     published final-runtime PKG re-verified by refresh, v2.1 repack not
     verified in refresh.
   - `p34_performance FAIL`: same p34 python failure.
   - `docs_claims BLOCKED`: console 0/12, WAVE5_NOT_ON_TREE, OPEN_GAPS_ON_MAIN
     66 items, HARDWARE_PENDING, parity unmet, doc_audit false.
4. **p93 final `d8d0a25f` is not merged into owner tip.** `reports/tasks/p93.md`
   absent; `reports/evidence/p93/release_metadata/SHA256SUMS.txt` present;
   `tools/ps4/release_gate/verify_p30_release.py` lacks single-file release
   verifier mode (`SINGLE_RELEASE_SCHEMA` absent).
5. **Mechanical re-evaluation of committed bundle is stable:** release_gate
   rerun reproduces the 19-blocker BLOCKED verdict with `evidence_integrity
   PASS` (44 files anchored).

## Files

- `gates/final_verdict_clean_2c594d42.json` + `.txt` — clean-tree rerun verdict.
- `gates/release_truth_gate.{json,md,txt}`, `gates/wave5_no_placeholders.{json,txt}`,
  `gates/p30_reference.{json,txt}` — independent gate outputs.
- `audit_owner_tip_2c594d42_agent17.json` — structured audit (15 checks).
