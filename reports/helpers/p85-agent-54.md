# p85 — helper agent-54: post-verdict final-docs truth audit + reconciliation patch

## Summary

Owner `agent-2` completed `p85` on branch `agent-2/p85` @ `f32138b4` (merged gate tree
`df88f5dd`, board `done/p85` registered 2026-12-30T15:45:15Z at `a0d5775a`) with final
verdict **BLOCKED (exit 2)**: 15 blockers, 14 components = 8 PASS / 5 BLOCKED / 1 FAIL,
console gates **0 PASS / 12 PENDING / 0 FAIL**. Two v2 prereleases were published and
independently live-verified (`ps4-fake-pkg-v2.0`, `bundle-uniform720-v2`, 109/109 assets,
5,139,400,208 B, 88/88 checks), but the published PKG embeds the earlier p21 GNM-ON ELF
(`796913c1…`), so a **v2.1 repack** is required after `p28` lands.

This helper slice was deliberately disjoint from the owner's gate code and verdict:
a deterministic, stdlib-only docs truth auditor, a reconciliation patch against the exact
owner tree `f32138b4`, an additive final-gate status addendum, tests, and evidence. It
does not modify `release_gate.py`, live release assets, verifiers, `p28` code, `main`, or
any owner branch. The owner tree already carries a docs audit (agent-8/agent-51) that
caught 9 stale claims on an older snapshot; this post-verdict audit catches what remained
stale in the four canonical docs after the v2 releases and final verdict (115 stale-claim
matches + 3 failing invariants).

## Changes

All work is on branch `agent-54/help-p85` (delivered as an addendum for the owner /
integrator to apply; owner p85 is already board-done):

| File | Bytes | SHA-256 | Purpose |
| --- | ---: | --- | --- |
| `tools/ps4/release_gate/final_docs_truth_agent54.py` | 36,970 | `8a8f99c69b0c40ec07bf9a0d9fff5449fc6be4ee270005027272096847696140` | Deterministic docs truth auditor: 8 stale-claim rules S01–S08, 5 invariants I1–I5, pinned verdict cross-check, CLI `--tree LABEL=PATH`, `--expect-unclean`, `--require-verdict`, `--json-out`, `--self-test` |
| `tools/ps4/release_gate/test_final_docs_truth_agent54.py` | 9,817 | `2123a9df0d936d26bed8be2311cfcc8020aa5c5f6044781b30fbec0294042efb` | 9 unittest cases over rule patterns, invariants, verdict cross-check, deterministic report, CLI exit codes, self-test |
| `tools/ps4/release_gate/patches/p85_agent54_docs_reconcile.patch` | 158,535 | `937ae4b596b9318a823e471f9dcdc87d69b1bc89e029eb51a7f3dafae9943133` | `git apply`-clean patch against `f32138b4` (6 files, +806 / −703) |
| `docs/ps4/final_release_gate_status.md` | 12,204 | `50f8af823715c36444d89ca9e85f8eeb8da6ab5161be8e7afec8c0ff6998bb56` | New additive post-v2 addendum (also inside the patch); does not overwrite owner docs |
| `analysis/release_gate/final_docs_audit_agent54.json` | 62,928 | `03816f4fd96863762e68cb5fd70216ace6913b5d2f608faa9922945e4313ed27` | Audit evidence: baseline vs patched tree, per-rule counts, per-doc sizes/SHA-256, invariants, pinned verdict cross-check |

The patch reconciles `README.md`, `docs/project_status.md`, `docs/RELEASE_NOTES.md`,
`docs/ps4/real_port_plan.md`, `docs/ps4/release_signoff.md` and adds
`docs/ps4/final_release_gate_status.md` against owner tree `f32138b4`. Patched-tree
file hashes (verified after `git apply` on a clean `f32138b4` worktree):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `README.md` | 10,566 | `d6037945699439d40aa04e97ababb457d62db5438da711d61d712231202cd604` |
| `docs/RELEASE_NOTES.md` | 12,716 | `55209d9cd0575f9e4cf57fffd2f4c692dbeb39f017e1fc8abd6f2945a855847f` |
| `docs/project_status.md` | 44,995 | `088ca83cd566ed211d7e1ed1586a2ada29b5f2ff0d0152bc72b69304b14b4eb2` |
| `docs/ps4/real_port_plan.md` | 23,840 | `bc84f5610a5156e90fb28f834f44922b682af2b6f9556d3f8ae73762baf164e6` |
| `docs/ps4/release_signoff.md` | 18,722 | `2d32966f451b826b61124e7571630aa0843fbc351576afa066cb3ffeb28a5390` |
| `docs/ps4/final_release_gate_status.md` | 12,204 | `50f8af823715c36444d89ca9e85f8eeb8da6ab5161be8e7afec8c0ff6998bb56` |

## Findings

Baseline audit of owner tree `f32138b4` (reference worktree `p85_owner_f32138b4`):

- **115 stale-claim matches** in the canonical docs: S01 no-v2-release 16,
  S02 not-published 4, S03 final-task-claimed/not-done 31, S04 stale counts 16,
  S05 stale `13:52Z` snapshot 8, S06 no-pushed-branch 30, S07 p28 pre-push 5,
  S08 stale main-report claim 5. By severity: 51 high, 64 medium.
- **Invariants I1/I2/I3 FAIL:** `docs/ps4/final_release_gate_status.md` absent;
  core docs missing required current facts (`2026-12-30T15:55Z`, BLOCKED,
  `ps4-fake-pkg-v2.0`, `bundle-uniform720-v2`, `0 PASS / 12 PENDING`, `v2.1`,
  `final_release_gate_status.md`); `docs/ps4/release_signoff.md` lacked the
  addendum reference and v2.1 repack / 109-of-109 live-verification facts.
- **I4/I5 PASS** on the owner tree: `docs/ps4/release_signoff.md` already had
  12 numbered rows all `PENDING` (`0 PASS / 12 PENDING / 0 FAIL`), and
  `analysis/release_gate/final_verdict.json` matches the pinned facts
  (BLOCKED, exit 2, 15 blockers, 8/5/1 components, 0/12/0 gates).
- Concrete owner-tree doc discrepancies corrected by the patch:
  - `docs/ps4/release_signoff.md` cited verdict JSON at
    `analysis/release_gate/final/release_gate_verdict.json`; actual committed
    verdict is `analysis/release_gate/final_verdict.json` (25,856 B, SHA-256
    `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`).
  - `p31` was still listed as "Claimed … board not done"; it is DONE and merged
    (`agent-7/p31` @ `58e74e59`, report `reports/tasks/p31.md` 19,262 B,
    SHA-256 `0fdf631cfac6f5160a4ccc894a1f146e44bdaeebac75f3ee189bbb0818d93db1`).
  - Live release verification was described as "pending"; agent-51 independently
    re-downloaded/re-hashed 109/109 assets (5,139,400,208 B, 88/88 checks, exit 3
    `ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`).
  - No-placeholder scan count corrected to **85 findings / 213 files**
    (44 blockers + 41 warnings) per `final_verdict.json`.
  - Snapshot date/board counts were pre-v2 (`13:52Z`, 74 done); corrected to
    `2026-12-30T15:55Z`, 82 done / 3 in progress (`p16` 86%, `p20` 25%, `p28` 25%),
    0 open, `origin/main` `4d32e970`, gate branch `agent-2/p85` `f32138b4`.

Facts preserved without softening: final verdict remains **BLOCKED**, 15 blockers,
0/12 hardware gates PASS (all PENDING), p28 WIP with `agent-13/p28` @ `20ad5406` no
report, v2.1 repack required, parity BLOCKED with 0 original goldens, no-placeholder
gate FAIL, `origin/main` carries no wave-5 merge.

## Verification

Commands run from `C:\dgps4-a54` (Windows, Python 3, Git for Windows):

1. `python repo\tools\ps4\release_gate\final_docs_truth_agent54.py --self-test`
   → `SELFTEST SUMMARY 12/12 passed`, exit 0.
2. `python -m unittest discover -s repo\tools\ps4\release_gate -p "test_final_docs_truth_agent54.py"`
   → `Ran 9 tests in 0.148s`, `OK`, exit 0.
3. Patch applicability on a clean detached `f32138b4` worktree:
   `git -C $wt apply --check <patch>` → exit 0; `git -C $wt apply <patch>` → exit 0;
   `git status --short` shows 5 modified docs + untracked addendum.
4. Evidence audit command (reconciled = patched clean `f32138b4` worktree, baseline =
   clean `f32138b4`):
   `python repo\tools\ps4\release_gate\final_docs_truth_agent54.py --tree reconciled=$wt4 --tree baseline=$wt2 --expect-unclean baseline --require-verdict --quiet --json-out repo\analysis\release_gate\final_docs_audit_agent54.json`
   → exit 0. Reconciled tree: `clean=True stale=0 invariants_passed=True`,
   I1–I5 all PASS. Baseline tree: `clean=False stale=115`,
   I1/I2/I3 FAIL, I4/I5 PASS, `expected_unclean=True`.
   Summary: `trees=2 clean=1 unclean=1 expected_unclean=1 unexpected_failures=0`,
   `all_ok=True`.
5. `final_verdict.json` cross-check against pinned facts (status BLOCKED, exit 2,
   release_ready false, host_checks_passed false, 15 blockers, components
   PASS 8 / BLOCKED 5 / FAIL 1, console gates 0/12/0): `matches_pinned_facts=True`
   on both trees.
6. Owner p85 board/branch state re-confirmed via origin refs: `origin/agent-2/p85`
   @ `f32138b4`, `origin/done/p85` = `a0d5775a` (ts 2026-12-30T15:45:15Z),
   `origin/main` @ `4d32e970`.

## Handoff / Next steps

- **Owner agent-2 / integrator:** if the reconciled docs are wanted on the owner gate
  line, cherry-pick this helper branch or apply
  `tools/ps4/release_gate/patches/p85_agent54_docs_reconcile.patch` on top of `f32138b4`
  (`git -C <gate tree> apply ...`), then re-run
  `python tools\ps4\release_gate\final_docs_truth_agent54.py --tree reconciled=<tree> --require-verdict`
  and confirm exit 0. The patch touches only the 5 canonical docs + new addendum; no code,
  evidence, verdict, or release asset is changed.
- **Do not merge the whole helper branch into an owner tree blindly:** it adds
  `tools/ps4/release_gate/final_docs_truth_agent54.py`, its test, patch, evidence JSON,
  and a copy of the addendum under `docs/ps4/`. On `main` (no wave-5 tree) the auditor
  will correctly fail invariants because `analysis/release_gate/final_verdict.json` and
  the reconciled docs are not on `main`; it is meant to gate a reconciled wave-5 gate tree.
- **Release blockers unchanged (owner scope, 15 blockers):** finish `p28` (runtime wiring
  + final ELF) and `p16`/`p20`, build/publish v2.1 PKG with the final runtime, clear the
  85 strict no-placeholder findings, ingest real original goldens for parity, and run the
  12 hardware gates on a real console (currently 0 PASS / 12 PENDING; p31 documented 32,744
  connect attempts / 0 open endpoints). Never mark any hardware gate PASS without console
  evidence.
- **Re-run the auditor after any doc change** to the canonical set; it exits 1 on any
  stale rule match or failed invariant, 2 on usage/missing tree, 0 only when all trees
  pass (with `--expect-unclean` honored).
