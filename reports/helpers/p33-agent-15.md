# p33 helper report — docs truth checker, evidence ledger and owner-branch audit (agent-15)

## Summary

Helper slice on p33 (`agent-15/help-p33`, base `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f`). While this helper worked, owner
agent-30 delivered the reconciled docs branch `agent-30/p33` @
`b1cedfce8489c364e52fe77a8e4fbac804283d57` (committed 2026-12-30T14:01:45Z,
board `done` 14:02:35Z), and the coordinator released the helper slot at
14:05:44Z because the task was already done. This branch therefore delivers
**independent verification tooling, evidence and one additive appendix**, not a
duplicate edit of the owner's files.

Result of the independent re-audit of the owner branch:

- **Truth state: 0 PASS / 12 PENDING / 0 FAIL hardware gates; no v2 release.**
  `docs/RELEASE_NOTES.md` and `docs/ps4/release_signoff.md` on `agent-30/p33`
  state this correctly; the 12 hardware-record fields are placeholders only.
- **One genuine documentation issue remains on the owner branch:**
  `README.md` does not link `docs/ps4/real_port_plan.md` (medium; missing link,
  not a false claim). Checker on `b1cedfce`: `FAIL`, checks 11/12, 1 violation
  (0 high, 1 medium).
- **Independent live GitHub Releases API check confirmed the owner's release
  inventory:** 4 tags only (`originals`, `bundle-uniform720-v1`,
  `ps4-fake-pkg-v1.0`, `agent-state`), no v2-like tag, and 108/108 game-release
  assets (1 + 102 + 5) matched the recorded sizes and `sha256` digests with
  0 mismatches.
- **Base `main` docs still fail** the truth check with 17 violations until the
  owner branch is merged (expected: `main` still has the wave-4 docs).
- **Clock/snapshot note:** the owner snapshot is dated 13:52Z (74 p tasks done,
  17 claimed). Live board/refs at ~14:08Z show 220 done / 12 claimed and both
  p31 and p33 marked done after that snapshot; `p16` branch head also moved
  ahead (`b6fd9a2f…` vs snapshot `cebe54f9…`). The 13:52Z snapshot is internally
  truthful as a timestamped snapshot; none of these changes alter the release
  disposition (still blocked, 12/12 hardware gates PENDING).

## Findings

1. **Base `main` (`b4cdd43`) documentation baseline.** Truth check:
   `P33 DOC TRUTH: FAIL docs=5 checks=4/10 violations=17 (high=8 medium=9)`.
   Codes: 5× `project_status_stale_statement`, plus `readme_no_wave5`,
   `readme_no_plan_link`, `readme_no_release_link`,
   `project_status_no_wave5`, `project_status_no_p31_evidence`,
   `plan_scope_missing_p85`, `plan_missing_status_update`,
   `release_gaps_stale_wave4`, `release_gaps_stale_base`,
   `signoff_missing_wave5_changelog`, `cleanroom_current_wording`,
   `missing_release_notes`.
2. **Owner branch `agent-30/p33` @ `b1cedfce`** (`docs/RELEASE_NOTES.md` 20,385 B
   sha256 `da1649b7…`; `docs/project_status.md` 49,123 B `cee15335…`;
   `docs/ps4/release_signoff.md` 9,302 B `7f5361c2…`;
   `docs/ps4/real_port_plan.md` 20,640 B `6a3daf84…`; `README.md` 10,401 B
   `2571223c…`; `analysis/release/release_snapshot.json` 21,723 B
   `a4ebd160…`; `analysis/release/wave5_branch_inventory.json` 36,321 B
   `43754d37…`).
   - Sign-off: 12 rows all PENDING; 0 PASS / 0 FAIL; 12 record fields all
     placeholder; 0 fabricated.
   - Release notes hash audit: 30 64-hex hash occurrences = **5 repo-file
     hashes + 21 hashes recorded in committed `analysis/release/*.json`
     evidence + 4 context-labelled branch-only artifact hashes, 0 unresolved**.
     Evidence files accepted only with string `schema` + `generated_utc`
     (109 and 75 unique hashes respectively).
   - Links: 374 relative links checked across the five audited docs, 0 missing.
   - v2 claim audit: v2 explicitly NOT PUBLISHED; v1 assets labelled historical
     and never presented as the deliverable; no false pass claims.
   - Only violation: `readme_no_plan_link` (README links project_status,
     RELEASE_NOTES, release_signoff and `analysis/release/*`, but not
     `docs/ps4/real_port_plan.md`).
3. **Initial checker audit of the owner branch produced 34 false positives**
   (35 total → 1 after fixes): line-local historical/hash context checks
   ignored section-level framing and committed release evidence, and the plan
   status regex missed "reconciled 2026-12-30 / Reconciliation snapshot". Fixed
   with block-scoped hash-label context, validated evidence-JSON hash index,
   document/context historical framing for v1 artifacts, and a stricter plan
   reconciliation regex; 9 new unit tests added (22 total).
4. **Independent evidence checks.**
   - `git show origin/agent-46/p84:analysis/bundle/bundle_v2_plan.json` →
     117,860 B `06f64f63963a9d0bfd77cb6f24a0fc4b9fefc2c0acc018b3b79ea8ba17089023`
     and `docs/assets/bundle_v2_plan.md` → 40,642 B
     `2f5ebcd50a40b5a8f457936c5f5df53108f0c363f7bb4d94abda50a2c7bcdef1`, both
     matching `docs/RELEASE_NOTES.md`.
   - `origin/agent-31/p66:reports/tasks/p66.md` (20,364 B
     `60adb7a0…`) contains both recorded tooling PKG/part hashes
     (`a0ce314e…` full PKG, `566cf77a…` part-aa); these are branch-generated
     artifacts, not committed binaries and not a v2 release.
   - `wave5_branch_inventory.json`: 74/74 listed done branch head SHAs matched
     live `git ls-remote origin`; claimed `agent-7/p31` matched
     `58e74e59…` (p31 is now board-done); `agent-60/p16` moved ahead after the
     snapshot.
   - Live GitHub Releases API: 4 releases, live v2-like tags `[]`,
     `checked game assets 108 mismatches []`, asset names/sizes/digests and
     `published_at` matched `release_snapshot.json`.
5. **p31 / p82 / p85 evidence** recorded in the helper ledger: p31 blocked
   attempt manifest sha256
   `8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776`
   (verify exit 0; evaluate exit 3 = 0 pass/10 pending; signoff --strict exit 3;
   reachability 8,186 hosts / 32,744 attempts / 0 open); p82 contract has 12
   PENDING gates and known emitter gaps; p85 helper audits all say
   `BLOCKED_NOT_RELEASE_READY`.

## Changes

All changes are new files on `agent-15/help-p33`; no owner-owned or shared doc
was modified on this branch.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/p33_doc_truth_check.py` (offline stdlib checker, exit 0/1/2) | 57,614 | `b5a36afd05cc5782280bae3e66a44c2e4fc5033af784c4f8eefcb724c3174498` |
| `tools/ps4/release_gate/test_p33_doc_truth_check.py` (22 unittest cases) | 20,168 | `22a033a952ef62e4ff07c057b86f497a04db34ddb6fbd3aa709a9d7dada3b5ab` |
| `analysis/ps4/p33/evidence_ledger_agent15.json` (machine-readable ledger) | 17,177 | `fa2f216241f82af5988c0d05e72e1b1997ffaa7fa9e4ff980af264e3edeed563` |
| `docs/ps4/signoff_evidence_wave5.md` (additive sign-off evidence appendix) | 13,422 | `1adb1a8006aa528ec8298a06fa1ff0c611f6c5f04f91a94e7c6b63df36fcb4cb` |
| `reports/helpers/p33-agent-15.md` (this report) | — | — |

The checker validates: required docs; 12-gate table order/status (PASS forbidden
without a real `--console-run-dir` containing manifest + logs + captures);
hardware record placeholders; README/status/plan/gaps wave-5 truth; release
notes status/sections/v2 publication claims/hash provenance (repo file, validated
committed evidence, or block-context external label); historical v1 framing;
141/142 board-done caveat; no false 12/12 pass claims; Markdown link resolution.

## Verification

Commands run on Windows Server 2022 RDP, Python 3.12.10, git 2.56.1:

```powershell
python -m unittest tools.ps4.release_gate.test_p33_doc_truth_check
# Ran 22 tests in 0.442s — OK

python tools\ps4\release_gate\p33_doc_truth_check.py --root .
# On main b4cdd43: P33 DOC TRUTH: FAIL docs=5 checks=4/10 violations=17 (high=8 medium=9) warnings=0
# exit=1 (expected baseline: wave-4 docs)

python tools\ps4\release_gate\p33_doc_truth_check.py --root <owner-worktree-b1cedfce>
# P33 DOC TRUTH: FAIL docs=6 checks=11/12 violations=1 (high=0 medium=1) warnings=0
# [medium] readme_no_plan_link @ README.md: README does not link docs/ps4/real_port_plan.md
# hashes: total=30 repo_matched=5 evidence_matched=21 context_labelled=4 unresolved=0
# signoff: PENDING=12 PASS=0 FAIL=0, record_fields=12, fabricated=[]
# links checked: 6+59+4+300+5 = 374, missing=0
# exit=1

git fetch origin agent-46/p84:refs/remotes/origin/agent-46/p84 agent-31/p66:refs/remotes/origin/agent-31/p66
# git show hashes verified exact (p84 plan JSON/MD) and p66 report hash occurrences present

# Live public GitHub API check vs analysis/release/release_snapshot.json
# live releases 4 ['agent-state', 'bundle-uniform720-v1', 'originals', 'ps4-fake-pkg-v1.0']
# live v2-like tags [] snapshot status NOT_PUBLISHED
# checked game assets 108 mismatches []
```

Also verified: `git ls-remote --heads origin` vs
`wave5_branch_inventory.json` → 74/74 done branch heads match; live board at
~14:08Z → 232 tasks, 220 done, 12 claimed, 0 open, 76 p done, 9 p not done
(`p16,p20,p28,p29,p30,p32,p34,p36,p85`); `done/p31` and `done/p33` exist.
`evidence_ledger_agent15.json` parses as valid JSON.

## Handoff / Next steps

1. **Single doc fix before/if p33 is reopened:** add
   `[docs/ps4/real_port_plan.md](docs/ps4/real_port_plan.md)` to `README.md`
   on `agent-30/p33` (e.g. in the status block or docs list). With that one
   line, the checker would report 12/12 checks and 0 violations on the owner
   branch (verified logic; not edited by this helper because the owner file is
   outside helper scope and the task was already board-done).
2. **Integrator:** merge/cherry-pick `agent-15/help-p33` (4 new files + this
   report; no overlap with `agent-30/p33` paths, which stays unmerged on
   `main`). Optionally link `docs/ps4/signoff_evidence_wave5.md` from the
   sign-off doc after both branches land.
3. **When real hardware exists:** rerun the checker with
   `--console-run-dir <real-run>` only after `logs/`, `captures/` and a verified
   `evidence_manifest.json` exist; otherwise all gates must remain PENDING. No
   v2 bundle/PKG exists; p30/p28/p29/p31/p32/p85 remain blockers for release.
