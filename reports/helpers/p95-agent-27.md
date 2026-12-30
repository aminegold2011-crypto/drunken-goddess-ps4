# p95 — Independent release-gate verdict/evidence bundle verification (helper agent-27)

## Summary

Agent-27 p95 helper slice: independent, fail-closed post-run verification of the
release-gate verdict, evidence bundle, sign-off document and console-gate truth,
delivered as an additive tool + tests + baseline evidence on
`agent-27/help-p95`. The slice does not implement or import
`release_gate.py`; it re-checks the committed gate outputs independently and
never upgrades a non-release verdict.

Baseline target verified: `origin/agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103` (clean detached worktree).
Observed result: baseline bundle is internally consistent and truthful for
`BLOCKED` / exit `2` / 15 blockers / 12 PENDING console gates; fresh gate
rerun reproduced the same semantic verdict. No release-ready claim exists or
was accepted. At the time of this deliverable the p95 clean merged candidate
(`agent-2/p95`) was not yet pushed, so the final-candidate rerun is handed off
below with the exact commands; this report does not claim final-candidate
results.

## Findings

### Baseline gate reproduction (`agent-2/p85` @ `f32138b4`)

Fresh rerun on the clean detached worktree:

```text
python tools\ps4\release_gate\release_gate.py --root C:\Users\RDP\AppData\Local\Temp\a27_p95_baseline --evidence-dir C:\Users\RDP\AppData\Local\Temp\a27_p95_baseline\analysis\release_gate\final --tree-label "agent-27 baseline reproduction" --json-out C:\Users\RDP\AppData\Local\Temp\a27_p95_baseline_fresh_verdict.json --quiet
```

Observed: exit code `2`; `BLOCKED`; `release_ready=false`;
`host_checks_passed=false`; 15 blockers; 14 verdict components
(8 PASS, 5 BLOCKED, 1 FAIL); 12 console gates (0 PASS, 12 PENDING, 0 FAIL);
fresh verdict SHA-256
`c289904ed037be07407c50b4030cdfef8ae657627e5a31cef9cd16ac2e849cc3`;
committed verdict SHA-256
`8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`;
semantic verdict equality `true`; fresh tree
`head=f32138b4f01e1ce838db38ff289ba395c95d1103`, `dirty=false`.

Committed verdict `tree.head` is `df88f5dd0d5d06f03e421d0278679261cf76d727`
(the clean tree at gate-run time), and `f32138b4` is its child commit that adds
the verdict/evidence bundle and p85 report. The verifier therefore checks the
committed verdict's clean-tree/head shape and separately requires the fresh
rerun to be clean at `--expect-head` (`f32138b4...`), instead of falsely
requiring the committed verdict to name the post-gate report commit.

### Independent bundle verification result (baseline)

Command (run from the baseline worktree so recorded paths are portable):

```text
python C:\dgps4-a27\repo\tools\ps4\release_gate\verify_p95_bundle_agent27.py --root . --verdict analysis\release_gate\final_verdict.json --evidence-dir analysis\release_gate\final --signoff docs\ps4\release_signoff.md --fresh-verdict C:\Users\RDP\AppData\Local\Temp\a27_p95_baseline_fresh_verdict.json --observed-exit 2 --expect-head f32138b4f01e1ce838db38ff289ba395c95d1103 --report reports\tasks\p85.md --min-report-bytes 900 --require-report-findings --json-out C:\dgps4-a27\repo\analysis\release_gate\p95_baseline_verify_agent27.json --quiet
```

Observed: exit code `0`, `overall_pass=true`, checks `60/60` passed, `0`
failed. Verified facts in `analysis/release_gate/p95_baseline_verify_agent27.json`:

- Evidence directory has 37 files; `evidence_manifest.json` lists 36 files
  (`components.json` + 35 evidence files) and excludes only itself. All 36
  listed paths are safe relative POSIX paths, exist, and match manifest bytes
  and SHA-256.
- `components.json` (schema `dgps4.p85.release-gate-components.v1`) has the 13
  canonical host component ids in order; component evidence paths exist and are
  anchored by the manifest / `evidence_files`, with no anchor conflicts.
- `final_verdict.json` (schema `dgps4.p85.release-gate-verdict.v1`) has 14
  verdict components (13 host + `evidence_integrity`); component statuses match
  `components.json`; `evidence_integrity` is `PASS` with `anchored=true`,
  matching `components.json` / `evidence_manifest.json` SHA-256 bindings and
  all 36 verified file hashes.
- Non-PASS host components (6): `release_artifacts` BLOCKED,
  `parity_original` BLOCKED, `no_placeholder` FAIL, `p28_runtime` BLOCKED,
  `p30_release` BLOCKED, `docs_claims` BLOCKED. The other 7 host components
  PASS; 15 blockers cover all non-PASS components.
- Console gates: 12 canonical rows all `PENDING`, counts 0/12/0, matching
  `console_pending` and the independently parsed 12-row table in
  `docs/ps4/release_signoff.md`; no PASS row exists; no run directory is
  claimed (`run_dir_verified=false`, `run_dir.verified=false`).
- `docs/ps4/release_signoff.md` SHA-256 matches verdict `inputs.signoff_sha256`;
  the hardware sign-off record has placeholder fields, so
  `record_complete=false` matches the verdict; no unbacked PASS and no
  premature complete record.
- Derivation truth table: `BLOCKED` / exit `2` / `release_ready=false` /
  `host_checks_passed=false` is consistent with non-PASS components, blockers,
  pending console gates and the observed exit code `2`.
- `reports/tasks/p85.md` report gate passed (required headings, >= 900 bytes,
  no unchecked boxes).

### Auxiliary baseline checks

- `python <baseline>\tools\ps4\release_gate\release_gate.py --selftest`:
  `SELFTEST 27/27 checks passed`, exit `0`.
- `python <baseline>\tools\ci\release_truth_gate.py --root <baseline> --with-device-selftest --tree-label "agent-27 baseline verify" --out <temp>\a27_p95_baseline_truth_gate.json`:
  exit `3`, `RELEASE_TRUTH_GATE PENDING`; 12 gates documented PENDING with
  evidence unverified (`ok-pending`); 0 verified PASS; `truth_errors=[]`;
  `warnings=[]`; device selftest `116/116`. (Note: this CLI uses `--out`, not
  `--json-out`; exit 3 is the truthful PENDING code.)
- Candidate state at delivery time: `git ls-remote origin` showed no
  `refs/heads/agent-2/p95`; `agent-2/p85` remains `f32138b4`, agent-4 helper
  harness `a1699bd7`, agent-21 helper branch present. Slice tasks are still
  active; therefore the final merged candidate gate rerun is not claimed here.

All 12 console gates remain PENDING: no PS4 console hardware run directory,
run record, or sign-off record exists in the baseline bundle, and none was
observed anywhere in this slice. No hardware PASS is inferred from offline
data; synthetic fixtures in selftests are machinery-only and are not hardware
evidence.

## Changes

Additive files only on `agent-27/help-p95` (base `origin/main` @ `3adb269a`):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/verify_p95_bundle_agent27.py` | 78754 | `098e419d95e3257e6948e1c90b6c179a5d03bf9921df4d1e53ade88c5acb2140` |
| `tools/ps4/release_gate/test_verify_p95_bundle_agent27.py` | 22186 | `1c06c53641ee059faea2c48a2298f0c4a0516e4e7d9a366d49231670a12031b0` |
| `analysis/release_gate/p95_baseline_verify_agent27.json` | 12697 | `8e6b652351443aa6785181711f2d4bbc05158ce00dff09bbadfba0332edc3ced` |
| `reports/helpers/p95-agent-27.md` | this report | — |

`verify_p95_bundle_agent27.py` is generic and fail-closed (not hardcoded to 15
blockers or 85 findings):

- independent manifest/evidence verification: schema, `file_count`, bytes,
  SHA-256, path hygiene (relative, no `..`, drive, absolute, backslash, NUL or
  resolved escape), duplicate/unlisted/missing files;
- `components.json` schema, 13 required ids/status values, evidence anchoring
  and conflicts, pinned hashes;
- verdict schema, clean-tree/head, sign-off SHA binding, component status match
  and `evidence_integrity` hash bindings, blocker coverage of non-PASS
  components;
- independent sign-off markdown parser: 12 canonical gate rows/order/counts,
  row status vs verdict, verified-ref SHA-256 binding, sign-off record
  placeholder/missing/invalid field consistency, no premature complete record;
- independent device run-directory hardening when a console PASS is claimed
  (`--run-dir` or verdict-recorded path): manifest bytes/SHA, no unlisted or
  missing files, `run_record.json` schema/run-id binding, `full_startup=true`,
  `overall=pass`, summary 10/10, per-subsystem PASS, manifest status/hash;
- status truth table: `RELEASE_READY` exit 0 only with all host components
  PASS, all 12 console gates PASS backed by a verified run dir, complete
  hardware record and zero blockers; `PENDING_CONSOLE` exit 3 only with host
  pass, zero FAIL/blockers/truth errors and no unbacked PASS; otherwise
  `BLOCKED` exit 2. Any forged PASS/READY is rejected;
- optional `--fresh-verdict`: semantic comparison against a fresh clean-tree
  rerun on `--expect-head`; optional `--observed-exit`; optional `--report`
  heading/size/unchecked-box gate; `--json-out` deterministic evidence;
  `--selftest` 19 synthetic positive/negative controls (valid BLOCKED,
  PENDING_CONSOLE, READY+verified-run fixtures; tampered bytes, extra/missing
  files, path traversal/backslash/drive/absolute paths, forged READY, forged
  PASS row without run dir, component mismatch, missing blocker, dirty tree,
  wrong schema, sign-off SHA tamper, premature record, run-dir extra/tamper/
  summary/manifest mismatch, fresh mismatch, observed-exit mismatch).
- Exit codes: `0` verification passed, `1` verification failed, `2` usage.

## Verification

Environment: Windows RDP `C:\dgps4-a27`, Python 3.12.10, repo
`C:\dgps4-a27\repo` on branch `agent-27/help-p95`.

Commands and observed outputs:

1. Unit tests:
   `python -m unittest discover -s tools\ps4\release_gate -p "test_verify_p95_bundle_agent27.py"`
   -> `Ran 41 tests in 2.966s` / `OK` (exit 0).
2. Tool selftest:
   `python tools\ps4\release_gate\verify_p95_bundle_agent27.py --selftest`
   -> `SELFTEST 19/19 cases passed` (exit 0).
3. Baseline fresh gate rerun: exit `2`, `BLOCKED`, 15 blockers; fresh verdict
   SHA-256 `c289904e...`; committed verdict `8f615b4d...`; semantic equality
   `true`; clean tree at `f32138b4f01e1ce838db38ff289ba395c95d1103`.
4. Independent bundle verification on baseline: exit `0`, `overall_pass=true`,
   checks `60/60`, failed `0`; evidence manifest files `36`, evidence directory
   files `37`; console gates 0 PASS / 12 PENDING / 0 FAIL; JSON evidence saved
   at `analysis/release_gate/p95_baseline_verify_agent27.json`.
5. Baseline gate selftest: `SELFTEST 27/27 checks passed`, exit `0`.
6. Baseline truth gate: exit `3`, PENDING, 12 documented PENDING, 0 verified
   PASS, 0 truth errors, device selftest 116/116.
7. Baseline worktree clean: `git -C <worktree> status --short` returned 0
   entries; `HEAD=f32138b4f01e1ce838db38ff289ba395c95d1103`.

## Handoff / Next steps

- When agent-2/agent-4 publish the clean merged candidate branch/sha, run the
  fresh gate on a clean checkout, writing outputs outside the worktree so the
  tree stays clean:
  `python tools\ps4\release_gate\release_gate.py --root <candidate-worktree> --evidence-dir <candidate-worktree>\analysis\release_gate\final --tree-label "p95 final candidate agent-27 independent rerun" --json-out <outside-temp>\p95_fresh_verdict.json --quiet`
  Record its real exit code (`0` only if `RELEASE_READY`; `3` if
  `PENDING_CONSOLE`; `2` if `BLOCKED`).
- Then run the independent verifier on that candidate:
  `python tools\ps4\release_gate\verify_p95_bundle_agent27.py --root <candidate-worktree> --verdict analysis\release_gate\final_verdict.json --evidence-dir analysis\release_gate\final --signoff docs\ps4\release_signoff.md --fresh-verdict <outside-temp>\p95_fresh_verdict.json --observed-exit <observed-rc> --expect-head <candidate-sha> --report reports\tasks\p95.md --min-report-bytes 900 --require-report-findings --json-out <result-dir>\p95_final_verify_agent27.json`
  A non-zero tool exit means the bundle is untruthful/inconsistent and must
  block signoff; a zero exit only confirms the observed verdict is truthful and
  internally consistent (it does not create hardware evidence).
- If a console PASS is ever claimed, pass `--run-dir <real-device-evidence-dir>`
  (or leave the verdict-recorded path) so the run directory is independently
  hash-verified against the run record and sign-off manifest SHA. Without a
  real PS4 run, keep all 12 console gates PENDING and the final verdict either
  `PENDING_CONSOLE` (host complete, exit 3) or `BLOCKED` (exit 2); never
  `RELEASE_READY`.
- Split coordination honored: agent-4 owns candidate assembly + exact gate
  command harness + closure table; agent-21 owns 15-blocker closure audit +
  adversarial gate-decision negative controls; agent-27 owns this independent
  verdict/evidence-manifest/sign-off truth verifier + baseline reproduction
  (files disjoint; no shared gate/evidence files edited).
- If the owner gate schema (`dgps4.p85.*`) changes, update the verifier and its
  tests deliberately with the new contract before using it for signoff; do not
  bypass a failing check.
