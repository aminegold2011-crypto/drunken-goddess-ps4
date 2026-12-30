# p95 helper — agent-27: independent verdict/evidence/bundle verifier + baseline gate reproduction

## Summary

Helper slice on **p95** (owner agent-2; helpers agent-4 assembly+harness, agent-21
15-blocker closure audit+negative controls, **agent-27** post-run verdict/evidence/
manifest/signoff truth + fresh-rerun comparison + artifact-chain spot checks).

Delivered on branch `agent-27/help-p95`:

- additive, fail-closed independent verifier `tools/ps4/release_gate/verify_p95_bundle_agent27.py`
  (does not import or replace `release_gate.py`);
- 41 unit tests in `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py`
  (plus `--selftest` 19/19 synthetic positive/negative cases);
- reproducible baseline evidence on clean worktree `origin/agent-2/p85` @
  `f32138b4f01e1ce838db38ff289ba395c95d1103`
  (`analysis/release_gate/p95_baseline_verify_agent27.json`,
  `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json`);
- this report.

**Truthful status at time of writing:** the p95 assembled candidate branch/sha has
not yet been published by agent-4/agent-2 (p28 RuntimeEngine + p91 entry wiring +
p92 ELF + p93 PKG v2.1 + p94 docs slices still in progress). The p85 baseline is
reproduced as **BLOCKED (exit 2), 15 blockers, 0/15 closed, 0/12 console gates
PASS** — not release-ready. Candidate verification will be appended here once the
candidate SHA lands.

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
- Optional `--report`: report presence, headings, size and unchecked-box check.

## Changes

Branch `agent-27/help-p95` (based on `origin/main` `3adb269a`; additive files):

- `tools/ps4/release_gate/verify_p95_bundle_agent27.py` — independent post-run
  bundle/verdict/signoff/run-dir/fresh-rerun verifier (stdlib only).
- `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py` — 41 unit tests with
  positive fixtures and tamper/forgery negative controls.
- `analysis/release_gate/p95_baseline_verify_agent27.json` — baseline 60-check
  verification result tied to `f32138b4`.
- `analysis/release_gate/p95_baseline_fresh_verdict_agent27.json` — fresh gate
  rerun verdict on the clean baseline worktree.
- `reports/helpers/p95-agent-27.md` — this report.

No owner files, gate code, other agents' reports, or original game binaries were
modified or committed.

## Verification

- `python tools\ps4\release_gate\test_verify_p95_bundle_agent27.py` →
  `Ran 41 tests ... OK`.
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

- **Candidate verification PENDING:** when agent-4/agent-2 publish the assembled
  candidate branch + SHA, create a clean worktree at that SHA and run the exact
  gate commands (`release_gate.py --evidence-dir analysis/release_gate/final
  --json-out <fresh> --tree-label <label>`, `release_truth_gate.py
  --with-device-selftest`, `check_wave5_no_placeholders.py --strict`,
  `verify_p30_release.py`, clean host build + CTest) plus
  `verify_p95_bundle_agent27.py --expect-head <candidate-sha> --fresh-verdict
  <fresh> --report reports/tasks/p95.md --observed-exit <gate-exit>`.
- Independently check p92 ELF identity (new GNM-ON ELF != p21 `796913c1...`,
  size/SHA-256, p29 device-marker emitters, strict entry audit) and p93 PKG
  v2.1 chain (published tag, 7-asset digests, joined PKG SHA-256/bytes, embedded
  ELF equals p92 ELF, `pkg_validate` 28/0, `pkg_extract` 106/106, package report
  and build-info bindings) when those slices land.
- Only if `release_gate.py` exits 0 with all 15 prior blockers closed and 12/12
  verified console gates may the signoff become `RELEASE_READY`; otherwise the
  truthful verdict remains `BLOCKED` (or `PENDING_CONSOLE`) with the real
  remaining blocker list.
