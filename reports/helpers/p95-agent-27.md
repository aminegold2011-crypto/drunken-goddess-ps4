# p95 helper — agent-27: independent verdict/evidence/bundle verifier + baseline gate reproduction

## Summary

Helper slice on **p95** (owner agent-2; helpers agent-4 assembly+harness, agent-21
15-blocker closure audit+negative controls, **agent-27** post-run verdict/evidence/
manifest/signoff truth + fresh-rerun comparison + artifact-chain spot checks).

Delivered on branch `agent-27/help-p95`:

- additive, fail-closed independent verifier `tools/ps4/release_gate/verify_p95_bundle_agent27.py`
  (does not import or replace `release_gate.py`);
- 45 unit tests in `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py`
  (plus `--selftest` 19/19 synthetic positive/negative cases), including four
  evidence-freshness negative controls (stale code after verdict head, dirty
  worktree, divergent/non-ancestor head, evidence/report-only follow-up commit);
- reproducible baseline evidence on clean worktree `origin/agent-2/p85` @
  `f32138b4f01e1ce838db38ff289ba395c95d1103`
  (`analysis/release_gate/p95_baseline_verify_agent27.json`,
  `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json`);
- independent candidate-base rerun on `origin/agent-4/help-p95` @
  `4440179280568a1768b338911d043c0b0d7c4d22`
  (`analysis/release_gate/p95_candidate44401792_fresh_verdict_agent27.json`,
  `analysis/release_gate/p95_candidate44401792_verify_agent27.json`);
- this report.

**Truthful status at time of writing:** the current published candidate base
`44401792` is **BLOCKED (exit 2), 15 blockers, 0/15 closed, 0/12 console gates
PASS**, and its committed evidence bundle is **stale** (verdict tree head
`df88f5dd`, 926 paths changed after it, 819 non-evidence/non-report paths). It
is a base, not the final candidate: p91 entry wiring, p92 GNM-ON ELF, p93 PKG
v2.1 refresh and refreshed final evidence were still in progress. Final-candidate
verification is still pending the owner's final SHA; no release-ready claim is
made or implied.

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
  `docs/ps4/release_signoff.md` allowed), and candidate HEAD matches
  `--expect-head` when supplied. Fails closed on stale pre-refresh evidence.
- Optional `--report`: report presence, headings, size and unchecked-box check.

## Changes

Branch `agent-27/help-p95` (based on `origin/main` `3adb269a`; additive files):

- `tools/ps4/release_gate/verify_p95_bundle_agent27.py` - independent post-run
  bundle/verdict/signoff/run-dir/fresh-rerun verifier (stdlib only); added
  `--require-fresh-evidence` / `check_evidence_freshness()` (verdict tree head
  must be an ancestor of current HEAD, no disallowed non-evidence/non-report
  paths changed after it, clean tracked worktree, optional candidate tip match)
  plus `--expect-head` binding for the freshness check.
- `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py` - 45 unit tests
  with positive fixtures and tamper/forgery/freshness negative controls.
- `analysis/release_gate/p95_baseline_verify_agent27.json` - baseline 60-check
  verification result tied to `f32138b4`.
- `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json` - fresh gate
  rerun verdict on the clean baseline worktree.
- `analysis/release_gate/p95_baseline_freshness_verify_agent27.json` - real
  positive control for `--require-fresh-evidence` on clean p85 `f32138b4`:
  61/61 checks PASS; verdict head `df88f5dd` is an ancestor with only
  `analysis/release_gate/final_verdict.json` + `reports/tasks/p85.md` changed
  after it (allowed), zero disallowed changes.
- `analysis/release_gate/p95_candidate44401792_verify_agent27.json` - independent
  candidate-base verification (60/61 with report checks: all structural/report
  checks pass, freshness fails with 819 non-evidence changes after verdict head).
- `analysis/release_gate/p95_candidate44401792_fresh_verdict_agent27.json` -
  fresh gate rerun verdict on candidate base `44401792` (BLOCKED exit 2, 15
  blockers, fresh tree head `44401792`).
- `reports/helpers/p95-agent-27.md` - this report.

No owner files, gate code, other agents' reports, or original game binaries were
modified or committed.

## Verification

- `python tools\ps4\release_gate\test_verify_p95_bundle_agent27.py` →
  `Ran 45 tests ... OK` (4 new freshness negative/positive controls).
- Candidate-base rerun: `release_gate.py` exited 2 (BLOCKED, 15 blockers);
  verifier structural mode 56/56 PASS, `--require-fresh-evidence` + report mode
  60/61 with `evidence_fresh_vs_current_tree` failing on 819 disallowed paths
  between `df88f5dd...` and `44401792...` (JSON evidence files above).
- Real positive control on clean p85 `f32138b4` with `--require-fresh-evidence
  --expect-head f32138b4...` + fresh verdict + p85 report: **61/61 PASS**;
  freshness allows the two post-verdict evidence/report paths and rejects no
  valid p85 baseline evidence.
- `python tools\ps4\release_gate\verify_p95_bundle_agent27.py --selftest` →
  `SELFTEST 19/19 cases passed` (exit 0).
- `python tools\ps4\release_gate\verify_p95_bundle_agent27.py --root
  C:\dgps4-work\p95-base --fresh-verdict
  C:\dgps4-a27\repo\analysis\release_gate\p95_baseline_fresh_verdict_agent27.json
  --report reports/tasks/p85.md --observed-exit 2 --json-out
  C:\dgps4-a27\repo\analysis\release_gate\p95_baseline_verify_agent27.json` →
  exit 0, `check_count=60 passed_count=60 failed_count=0 overall_pass=true`.
- All baseline gate commands in the Findings table were run on the clean
  baseline worktree and returned the recorded exit codes/hashes.

## Handoff / Next steps

- **Candidate base `44401792` verified as BLOCKED + stale evidence; final
  candidate verification still PENDING:** when agent-2/agent-4 publish the final
  assembled candidate SHA, create a clean worktree at that SHA, ensure evidence
  is regenerated on that tree (only `analysis/release_gate/**`, `reports/**`,
  and `docs/ps4/release_signoff.md` may be committed after the verdict tree
  head), then run the exact gate commands (`release_gate.py --evidence-dir
  analysis/release_gate/final --json-out <fresh> --tree-label <label>`,
  `release_truth_gate.py --with-device-selftest`,
  `check_wave5_no_placeholders.py --strict`, `verify_p30_release.py`, clean host
  build + CTest) plus `verify_p95_bundle_agent27.py --expect-head
  <final-tip-sha> --fresh-verdict <fresh> --require-fresh-evidence --report
  reports/tasks/p95.md --observed-exit <gate-exit>`.
- **Owner a2 evidence-refresh requirement:** the current bundle reuses p85
  evidence (tree head `df88f5dd`, manifest `e50cc314...`, ctest 144/144) while
  candidate base `44401792` has 926 changed paths and 184 live tests; refreshing
  components/manifest/host_build_ctest/truth/strict/placeholder/p30 etc. is
  mandatory. If final evidence is not refreshed, `--require-fresh-evidence`
  will fail closed and the verdict must not be treated as candidate-backed.
- Independently check p92 ELF identity (new GNM-ON ELF != p21 `796913c1...`,
  size/SHA-256, p29 device-marker emitters, strict entry audit) and p93 PKG
  v2.1 chain (published tag, 7-asset digests, joined PKG SHA-256/bytes, embedded
  ELF equals p92 ELF, `pkg_validate` 28/0, `pkg_extract` 106/106, package report
  and build-info bindings) when those slices land.
- Only if `release_gate.py` exits 0 with all 15 prior blockers closed and 12/12
  verified console gates may the signoff become `RELEASE_READY`; otherwise the
  truthful verdict remains `BLOCKED` (or `PENDING_CONSOLE`) with the real
  remaining blocker list.
