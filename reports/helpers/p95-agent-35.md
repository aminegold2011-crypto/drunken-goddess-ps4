# p95 helper (agent-35) — p94 docs/claims audit + p85 15-blocker closure verification

## Summary

Helper subtask on `p95` (final release-gate rerun & truthful signoff refresh, p28 split 6/6), assigned the **p94 docs/claims audit** angle: verify that candidate docs/sign-off claims are truthful and independently re-derive the 15 p85 release-gate blockers from real candidate-tree evidence.

Delivered a read-only, fail-closed audit tool (`tools/ps4/release_gate/p95_docs_claims_audit_agent35.py`) with 11 unit tests, ran it on the current published candidate `origin/agent-2/p95` @ `6d4211a677f80b335d576c0be6a12a5e36df1bd3` (18:12:10Z), and measured the exact delta of merging p94's reconciled docs in a scratch worktree.

**Verdict on `6d4211a6`: `BLOCKED` (gate exit 2, `release_ready_claim_allowed=false`), 0 truth violations, 1/15 blockers CLOSED, 6 PARTIAL, 8 OPEN.** `RELEASE_READY` must not be claimed: the gate verdict on the tree is the stale p85 baseline (`df88f5dd`, BLOCKED exit 2), 12/12 console gates remain PENDING, the strict placeholder scan fails with 44 blockers, and p94's reconciled docs are not merged onto the candidate.

## Findings

### Candidate facts (`origin/agent-2/p95` @ `6d4211a6`, clean worktree)

| Item | Observed |
| --- | --- |
| `analysis/release_gate/final_verdict.json` | sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, generated `2026-12-30T15:41:38Z`, verdict tree `df88f5dd0d5d06f03e421d0278679261cf76d727` |
| Verdict | `BLOCKED`, exit 2, `release_ready=false`, 15 blockers; components `8 PASS / 5 BLOCKED / 1 FAIL`; console gates `0 PASS / 12 PENDING` |
| Freshness | `fresh_for_tree=false` — p85 verdict was produced on `df88f5dd`, not on candidate `6d4211a6` |
| Strict placeholder scan (`check_wave5_no_placeholders.py --strict`) | rc 1, `FAIL`: **44 blockers / 36 warnings / 80 findings**, rules triggered 9/10, files 279 (W5-UI-5X7-FALLBACK 24, W5-REPLAY-PLACEHOLDER-DEMO 21, W5-UI-PLACEHOLDER-BLOCKS 17, W5-RENDER-STUB-PROTOTYPES 6, W5-VIDEO-DECODE-STUB-FALLBACK 4, W5-PLATFORM-WINDOW-STUB 4, W5-PS4-BLACKFRAME-SHELL 2, W5-VIDEO-FFMPEG-DEFAULT-OFF 1, W5-GAMEPLAY-UNRESOLVED-HOOKS 1) |
| Truth gate (`release_truth_gate.py`) | rc 3, `pending`: 12 documented PENDING, 0 verified PASS, `truth_error_count=0` |
| `doc_claim_audit_agent8.py` | rc 0, `BLOCKED_NOT_RELEASE_READY`, stale high/medium **4** (all medium), archived ignored 2, links 402 checked / 0 missing, signoff rows 12 `{PENDING: 12}`, p-task reports on tree 42 |
| Docs claim scan (agent-35) | **0** affirmative release-ready / 12-gate PASS / parity-demonstrated / placeholder-free claims in non-archived docs; sign-off table 12/12 PENDING with no unverified PASS rows |

The 4 medium stale claims reported by `doc_claim_audit_agent8.py` on the candidate:
`docs/ps4/real_port_plan.md:281` (`PLAN-P84-ONLY`), `docs/ps4/packaging.md:11` (`PKG-CLEANROOM-PORT`), `docs/ps4/packaging.md:283` and `:487` (`PKG-CLEANROOM-ICON`).

### p85 15-blocker closure on candidate `6d4211a6` (evidence-derived, fail-closed)

| Blocker | Component | Status | Evidence observed |
| --- | --- | --- | --- |
| P85-B01 | release_artifacts | OPEN | 0 evidence files reference final p92 ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (7,950,664 B) together with a v2.1 repack; 16 files still mention the old p21 ELF `796913c1cd43`; verdict component `release_artifacts=BLOCKED` |
| P85-B02 | release_artifacts | OPEN | 0/12 console gates verified PASS, 12 PENDING |
| P85-B03 | parity_original | OPEN | candidate `tools/parity/goldens/manifest.json` (sha256 `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`) has **0 original / 6 synthetic** entries; no `analysis/parity/p89_port_vs_original.json` on candidate |
| P85-B04 | parity_original | PARTIAL | `tools/parity/goldens/` and `tests/parity/test_parity.py` present; 0 original goldens |
| P85-B05 | no_placeholder | OPEN | live strict scan fails: 44 blockers / 80 findings |
| P85-B06 | p28_runtime | PARTIAL | `runtime_engine.{h,cpp}` present; `reports/tasks/p28.md` absent (`reports/tasks/p91.md` present) |
| P85-B07 | p28_runtime | PARTIAL | `RuntimeEngine` wired in `src/ps4_app/ps4_entry.cpp` (sha256 `13911fba020929341ecf9d16056761f6f63fe12c4008b34c8d99c7548372d5c1`) but entry still carries legacy auto-flow `RecoveredFlowDriver`; no `runtime_entry_flow.cpp` / input-driven flow router (p92 fixes this on `origin/agent-48/p92` @ `078516f5b2bb18b582b5f602115b110b82889f88`) |
| P85-B08 | p28_runtime | PARTIAL | runtime_engine, runtime_state_telemetry, bcs_runtime, bcs_save present; **scene3d absent** (0 files) |
| P85-B09 | p28_runtime | **CLOSED** | `src/ps4_app/runtime_engine.{h,cpp}` and `docs/ps4/runtime_entry_v2.md` present on candidate |
| P85-B10 | p30_release | OPEN | 0 v2.1 artifact evidence files on candidate; verdict component `p30_release=BLOCKED` |
| P85-B11 | p30_release | PARTIAL | p30 files/report not on `origin/main` @ `f585f5dc9a8c41484d01be2769638dcebfec9efd`; p30 component exists on candidate verdict |
| P85-B12 | docs_claims | OPEN | 0/12 console gates PASS |
| P85-B13 | docs_claims | OPEN | p94 docs not merged: 1/8 key docs hash-match p94 (`docs/ps4/device_testing.md` only); `reports/tasks/p94.md` absent; sign-off has no p94 reconciliation marker; 4 stale medium claims; origin/main sign-off not reconciled |
| P85-B14 | docs_claims | PARTIAL | `analysis/release_gate/release_gaps_wave5_agent11.json` (sha256 `9ed09ed0a632800cd71fa7f87c76e40281a31b0726d6c4744af1995a0a6657a4`, 66 items): 37 partially addressed, 7 still open, 9 resolved on branch, 6 hardware pending, 7 documented limitation |
| P85-B15 | docs_claims | OPEN | parity criteria and no-placeholder criteria both unmet |

Totals: **CLOSED 1 (B09), PARTIAL 6 (B04, B06, B07, B08, B11, B14), OPEN 8 (B01, B02, B03, B05, B10, B12, B13, B15).** Cross-check of verdict components against live facts found 0 unsupported PASS values; the stale `final_verdict.json` still matches live p85-era conclusions but is not anchored to the candidate HEAD.

### p94 reconciliation delta (scratch worktree at `6d4211a6` + p94 docs checked out uncommitted)

Method: `git worktree add --detach wt-p95-a35-p94docs origin/agent-2/p95`, then `git checkout origin/agent-35/p94 -- README.md docs/... reports/tasks/p94.md analysis/release_gate/p94_doc_audit_agent8.json analysis/release_gate/p94_p85_snapshot`. Nothing was committed; candidate was not modified.

| Metric | Candidate `6d4211a6` | Candidate + p94 docs |
| --- | --- | --- |
| Key p94 docs hash-matched | 1/8 | **8/8** |
| Stale high/medium claims (doc audit) | 4 medium | **0** |
| Forbidden release/PASS claims (agent-35 scan) | 0 | 0 |
| P85-B13 | OPEN | **PARTIAL** (candidate-side reconciled; `origin/main` not) |
| Blockers | 1 closed / 6 partial / 8 open | 1 closed / **7 partial** / **7 open** |
| Verdict / gate freshness | BLOCKED / stale | BLOCKED / stale (verdict not regenerated) |

Notes for merging p94 (`origin/agent-35/p94` @ `b4b9ec5624387b9de6a8acc46826305d808022c2`):
- Candidate already carries two p94 helper artifacts: `analysis/release_gate/p94_p85_blocker_audit.json` (blob `66e72d01`, byte-identical to p94) and `tools/ps4/release_gate/doc_claim_audit_agent8.py` (blob `57a34d15`, identical). `tools/ps4/release_gate/audit_p85_blockers_agent25.py` on candidate is an **older version** (`f900bfe6`, 71,212 B vs p94 `aeb858bd`, 73,907 B).
- Merging p94 docs clears B13 only on the candidate side and does not close any other blocker. p94's docs are a *p85 snapshot* (v2.0 published, v2.1 repack pending, p28 WIP, 15 blockers) and will need a final refresh to p95 state/verdict after slices land, keeping all 12 sign-off gates PENDING until hardware evidence exists.

### Truthfulness rules enforced

- `RELEASE_READY` requires a committed gate verdict with `status == RELEASE_READY`, `exit_code == 0`, `release_ready/host_checks_passed=true`, empty blockers, 12/12 verified console PASS, **and** the verdict anchored to the audited HEAD (or followed only by evidence-only commits under `analysis/release_gate/` or `reports/evidence/`).
- Any affirmative release-ready, release signed-off, 12-gate PASS, console-gates PASS, parity-demonstrated, or placeholder-free statement in current non-archived docs is a truth violation while the gate is not exit 0. Negated/rejected/conditional wording, requirement/definition-of-done lists, and historical archive blocks are ignored.
- A PASS component unsupported by direct evidence (e.g. `no_placeholder=PASS` with 44 live blockers) is a truth violation; the tool exits 1 on violations, 2 on `--strict` when not `RELEASE_READY`, 0 otherwise.

## Changes

- `tools/ps4/release_gate/p95_docs_claims_audit_agent35.py` — new read-only docs/claims + 15-blocker closure audit tool (`dgps4.p95.docs-claims-audit.v1`). Runs the live strict placeholder scan, truth gate, and `doc_claim_audit_agent8.py`; parses the sign-off table; scans docs; compares p94 key docs by git blob hash; inspects parity corpus, p28/p91/p92 runtime files, v2.1 artifact evidence, `origin/main` state, and the wave-5 reconciliation register; emits deterministic structured JSON (`--out`) and a one-line summary. `--inject-live-json` is a test-only hook.
- `tools/ps4/release_gate/test_p95_docs_claims_audit_agent35.py` — 11 unit tests: affirmative/negated claim scanner, archive/requirement-context exemptions, sign-off parsing, truthful BLOCKED candidate, RELEASE_READY positive fixture (15/15 closed), doc release-claim violation, unsupported PASS component violation, verdict exit-code mismatch, p28 auto-flow vs input-driven progression, `--strict` exit codes.
- `analysis/release_gate/p95_agent35/candidate_6d4211a6_docs_claims_audit.json` — candidate audit evidence, 27,548 B, sha256 `9fa8ca1d65fdaf8257f147572e5aff399243d0f6d358d8e5f3e53005317f6eb1`.
- `analysis/release_gate/p95_agent35/candidate_6d4211a6_plus_p94docs_docs_claims_audit.json` — p94-docs delta evidence (scratch dirty worktree), 25,324 B, sha256 `c389d5fdcdd43ae9831645c7187349cd102f2b665c85c8ba15d51fd6bd78617f`.
- `reports/helpers/p95-agent-35.md` — this report.

No candidate or other-agent files were modified; all work is on branch `agent-35/help-p95`.

## Verification

Commands run from `C:\dgps4-a35\repo` on branch `agent-35/help-p95` (base `f585f5dc`):

```text
python -X utf8 tools\ps4\release_gate\test_p95_docs_claims_audit_agent35.py
  -> Ran 11 tests in 5.193s, OK
python -X utf8 tools\ps4\release_gate\p95_docs_claims_audit_agent35.py --repo-root C:\dgps4-a35\wt-p95-a35 --out analysis\release_gate\p95_agent35\candidate_6d4211a6_docs_claims_audit.json --quiet
  -> P95-A35-AUDIT tree=6d4211a6 dirty=False gate=BLOCKED exit=2 fresh=False overall=BLOCKED
     release_ready_claim_allowed=False blockers_closed=1/15 partial=6 open=8
     forbidden_doc_claims=0 stale_docs=4 signoff_rows=12 {'PENDING': 12}
     p94_docs_matched=1/8 placeholder_blockers=44 truth_passes=0 truth_violations=0
  -> EXIT=0
python -X utf8 tools\ps4\release_gate\p95_docs_claims_audit_agent35.py --repo-root C:\dgps4-a35\wt-p95-a35-p94docs --out analysis\release_gate\p95_agent35\candidate_6d4211a6_plus_p94docs_docs_claims_audit.json --quiet
  -> P95-A35-AUDIT tree=6d4211a6 dirty=True gate=BLOCKED exit=2 fresh=False overall=BLOCKED
     release_ready_claim_allowed=False blockers_closed=1/15 partial=7 open=7
     forbidden_doc_claims=0 stale_docs=0 signoff_rows=12 {'PENDING': 12}
     p94_docs_matched=8/8 placeholder_blockers=44 truth_passes=0 truth_violations=0
  -> EXIT=0
```

Raw live tool checks on the candidate worktree (`wt-p95-a35` @ `6d4211a6`):
- `python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict` -> exit 1, blockers 44, warnings 36, findings 80 (rule counts in Findings).
- `python -X utf8 tools\ci\release_truth_gate.py --root . --json --out <tmp>` -> exit 3, `pending`, 12 PENDING / 0 verified PASS, 0 truth errors.
- `python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --repo-root . --out <tmp> --quiet` -> exit 0, `BLOCKED_NOT_RELEASE_READY`, 4 medium stale claims, 402 links / 0 missing.

Environment: Windows, Python 3.12.10, git worktrees `C:\dgps4-a35\wt-p95-a35` (detached at `6d4211a6`) and scratch `C:\dgps4-a35\wt-p95-a35-p94docs`.

## Handoff / Next steps

1. **Owner a2 / integrator:** merge p94 (`origin/agent-35/p94` @ `b4b9ec56`) reconciled docs, `reports/tasks/p94.md`, `p94_doc_audit_agent8.json`, and `p94_p85_snapshot/`, and pick up the newer `audit_p85_blockers_agent25.py` (`aeb858bd`). Then refresh the merged docs from the p85 snapshot to the final p95 candidate state and keep the 12 sign-off gates PENDING.
2. **Close B07/B01/B10:** merge p92 (`origin/agent-48/p92` @ `078516f5`) to replace the legacy `RecoveredFlowDriver` auto-flow with the input-driven `runtime_entry_flow`, then build and live-verify the v2.1 repack anchored to final ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (7,950,664 B). Do not publish a v2.1 PKG built from the earlier auto-flow ELF (`931aa31a`).
3. **Close B03/B15 parity:** p89 @ `890d7b8b` adds 3 original goldens but its `analysis/parity/p89_port_vs_original.json` is `ORIGINAL_PARITY_GAP` (semantic 0/6, 0 port screenshots vs 66 original); closure needs real original-vs-port semantic matches, not fixtures.
4. **Close B05/B15 placeholders:** drive the strict scan to 0 blockers/0 findings (currently 44/80, 9/10 rules) before any RELEASE_READY claim.
5. **Final gate rerun:** regenerate `analysis/release_gate/final_verdict.json` on the final candidate HEAD (the current file is the stale p85 `df88f5dd` verdict) and rerun this audit on that tree:
   `python -X utf8 tools\ps4\release_gate\p95_docs_claims_audit_agent35.py --repo-root <candidate> --out <json>`
   Exit 0 = truthful (may still be BLOCKED); exit 1 = truth violation; exit 2 with `--strict` = not release-ready. Only a gate `RELEASE_READY` exit 0 with 15/15 blockers closed may be reported as `RELEASE_READY`; otherwise report `BLOCKED` with exit 2 truthfully.
