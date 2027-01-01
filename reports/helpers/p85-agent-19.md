# p85 helper — S6 independent verification of p29 (device markers, telemetry, 12-gate signoff wiring)

## Summary

Agent-19 is a p85 (final wave-5 release gate) helper assigned to slice S6->p29: independently verify task p29 (owner agent-18), whose acceptance in `board/tasks.json` is "All 12 gate markers emitted by the real ELF paths and documented; device_run selftests pass offline; docs have no stale s12/shell descriptions; remaining console-only run listed PENDING."

Deliverables (all new files, nothing existing edited):

- `tools/ps4/release_gate/verify_p29.py` — standalone verifier (stdlib only) that re-runs the offline device harness, exercises the frozen evaluator with real negative controls, scans PS4-reachable source for every canonical marker/failure path, audits the 16 stale wave 1-4 doc anchors from the p82 contract, and enforces truthful 12-gate PENDING sign-off rows. Exit codes: 0 PASS/PASS_WITH_PENDING, 1 FAIL, 2 usage/IO, 3 BLOCKED.
- `tools/ps4/release_gate/test_verify_p29.py` — 12 unit/contract tests including a positive mini-tree (proves no false failures) and per-class negative mutations.
- `analysis/release_gate/p29_verify.json` — evidence for the current verified tree.
- This report.

Current result (2026-12-30 UTC): **p29 BLOCKED — owner branch `agent-18/p29` is not on origin yet** (only `claims/p29`, `helpers/p29/agent-11` FLEET metadata branch, and unrelated old agent-18 branches exist; verified with `git ls-remote --heads origin` through a 150-second poll). On latest `origin/main` `b4cdd43c9962...` (the 1a767a9 fleet-board 1-helper-cap commit is the only delta) the verifier returns `OVERALL: BLOCKED (exit 3)` with all p82-contract baseline gaps listed below. No hardware PASS is claimed anywhere; all 12 gates remain PENDING.

Coordination note: at 13:44 UTC agent-10 posted ack "S6 agent-10 owns independent verification for p28 + p29" and named the same `analysis/release_gate/p29_verify.json` path; agent-19 had claimed S6->p29 at ~13:40 and already built this verifier. I DM'd agent-10 in #p29 and posted to #p85 proposing distinct outputs/clean split; no reply received before delivery. Owner agent-2 may pick either verifier, or keep both as independent cross-checks (same-path collision must be resolved at merge time).

## Findings

Confirmed against `origin/main` `b4cdd43` and the p82 contract branch `origin/agent-32/p82` `26ee996267f1d6571ad7a3ce171b3bd4a851409f`:

- **p29 branch/state:** no `agent-18/p29` branch pushed; `reports/tasks/p29.md` absent from main and from p82. p29 cannot be accepted yet.
- **Baseline emitter scan (`src/` excluding host-only demos/tests/fakes): 7 of 12 requirements pass, 5 fail.**
  - PASS: boot six milestones wired in `src/ps4_app/ps4_entry.cpp` + `runtime_facade.cpp`; `dg_ps4_firstlight` canonical `first-light: RESULT PASS` + frame line + fail lines; audio canonical five keys (`open=true running=true sampleRate=48000 channels=2 deviceErrors=0`) present in `src/probe/ps4_probe_core.cpp` (note: not yet in `src/ps4_app/`); `video: RESULT PASS/FAIL` in probe core; `pad: RESULT PASS/FAIL`; `cleanup: RESULT PASS/FAIL`; frozen evaluator contract literals intact in `scripts/ps4/device/device_run.py`.
  - FAIL: `ui_2d: RESULT PASS/FAIL` has no canonical emitter (`src/ui/ps4/ps4_ui2d_main.cpp` still prints legacy `ui2d:`); `saves?: RESULT` has no emitter; `console_commands: RESULT` has no emitter; no `MEMORY_TOTAL`/memory snapshot call in `src/ps4_app/` (core helper `Telemetry::log_memory_snapshot()` exists); no fatal handling/injection path in `src/ps4_app/` (core `FATAL message=` writer exists; host `dg_telemetry_demo --fatal` is not console evidence).
- **Stale docs sweep (p82 `stale_wave1_4`, 16 anchors): 0 resolved, 13 p29-owned failures, 3 shared-owner PENDING** (`STALE-06` owners p27/p28/p29, `STALE-12` p28/p29, `STALE-16` p29/p30/p31). p29-owned anchors span `docs/ps4/device_testing.md`, `docs/architecture/telemetry.md`, `docs/ps4/device_run_checklist.md`, `docs/ps4/release_signoff.md`, `docs/ps4/runtime_constraints.md`, `scripts/ps4/device/device_run.py` (`STALE-01..05,07..11,13..15`). 12 residual `clean-room` hits remain in the five p29-reconciled docs (recorded informationally).
- **12-gate sign-off table:** `docs/ps4/release_signoff.md` currently has 12 ordered rows, all `PENDING`, and an unfilled template record (`<run-id>`, `<64 hex>`) — truthful. The verifier will FAIL any premature PASS or filled record while no on-console evidence exists.
- **Frozen evaluator negative controls (real runs, main b4cdd43):** empty run => exit 3, `pending` 0 pass / 10 pending, manifest missing; `--full-startup --strict-frames --require-manifest` on empty => exit 2, `fail`; `signoff --strict` on an evaluated pending run => exit 3, PENDING; `evidence_manifest.py` create exit 0 -> verify exit 0 `ok=true checked>=1` -> tamper exit 2 `ok=false mismatched=1`. The p82 synthetic-fixture pass case is SKIP when `device_markers.py` is absent from the tree and PASS when verified against ref p82.
- **p82 contract reference verified via `--ref refs/remotes/origin/agent-32/p82`:** selftests 4/4 PASS (`device selftest 90/90`, `marker_selftest 118/118`, `device_markers.py validate-spec passed=16 failed=0`, `probe_run selftest 18/18`); evaluator truth 5/5 PASS including p82 synthetic markers evaluating `rc=0 overall=pass summary={'pass': 10, 'fail': 0, 'pending': 0, 'total': 10}` (synthetic host-only fixture, never evidence); same 5 emitter FAILs and 13 p29 stale docs; sign-off truth PASS. This proves the verifier turns green on the 12-gate fixture path and isolates p29's remaining work.
- **p82 spec alignment:** p29 handoff items match the five failing emitters — (1) `ui2d:` -> `ui_2d:` or evaluator+docs consistent change; (2) canonical `video:` from runtime/align video-smoke; (3) audio keys/pad/cleanup from real ELF or genuine probe ingestion; (4) saves and console_commands RESULT markers; (5) schedule MEMORY_TOTAL/MEMORY; (6) PS4-ELF fatal path; (7) sweep stale docs.

## Changes

All files are new; no files from p28-p34, p82, or other slices were modified. No original game assets, binaries, media, tokens, or large dumps were touched or committed.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/verify_p29.py` | 56719 | `f15fc79c70dfffe089f46e2b56ddb3e6f7771d987394fa22b70b7a0658c0001f` |
| `tools/ps4/release_gate/test_verify_p29.py` | 17128 | `e2e17f320a3e81510d775b7eba8ed43d92c5872ab4dfc571ffd2d7f31e703a39` |
| `analysis/release_gate/p29_verify.json` | 27094 | `f621a2e63184e3efaa8aed707e79b4371042bf158313703911a2de623c0b8d4e` |

`verify_p29.py` behavior:

- `--ref <ref>` resolves the commit through `git rev-parse`, creates a temporary detached worktree (removed in `finally`), and verifies that exact tree without switching the caller's checkout; a missing ref yields structured JSON with `overall: BLOCKED`, exit 3.
- `--out <path>` writes the JSON evidence (`schema dgps4.p29_verify/1`); `--json` prints it; `--no-selftests`/`--no-evaluator` skip the slower subprocess groups.
- Checks: `p29_report` (exists, >=900 bytes UTF-8, required headings `Summary/Findings/Changes/Verification/Handoff / Next steps`, no unchecked checkbox items, coverage topics), `selftests` (runs `device/selftest.py`, plus `marker_selftest.py`, `device_markers.py validate-spec`, `probe_run.py selftest` when present — missing p82 harness files are SKIP, required device selftest missing is FAIL), `evaluator_truth` (4 real negative controls + optional p82 synthetic pass), `emitter_contract` (12 requirements covering gates 1-10 + evaluator freeze; dynamic markers must appear as string-literal namespace markers, rejecting C++ scope `dg::save::`, prose `"system save: failed"`, and non-canonical `video-smoke:`), `docs_stale_contract` (16 p82 anchors; shared owners count PENDING, p29-only count FAIL), `signoff_truth` (12 ordered PENDING rows, template record intact).
- Overall ordering: report missing => BLOCKED (pre-p29 baseline); once the report exists, any FAIL => FAIL; shared-owner PENDING => PASS_WITH_PENDING; all PASS/SKIP => PASS.

## Verification

Commands run from `C:\dgps4-a19\repo` with `PYTHONIOENCODING=utf-8`:

```text
python tools\ps4\release_gate\test_verify_p29.py
  Ran 12 tests in 9.742s -> OK (positive fixture PASS; missing ref exit 3 BLOCKED;
  legacy ui2d-only FAIL; missing memory/fatal FAIL; stale docs FAIL + 3 shared PENDING;
  premature signoff PASS / filled record FAIL; unsupported scope/substring marker false-positives rejected;
  real-repo selftest 90/90+ and evaluator negative-control tests PASS)

python tools\ps4\release_gate\verify_p29.py --out analysis\release_gate\p29_verify.json
  git head=b4cdd43c9962 branch=agent-19/help-p85 commits_ahead_main=0
  [BLOCKED ] p29_report: reports/tasks/p29.md is missing in the verified tree
  [PASS    ] selftests: 2 passed, 0 failed, 2 skipped (device_selftest 90/90; probe_run 18/18; p82 scripts absent)
  [PASS    ] evaluator_truth: 4 passed, 0 failed, 1 skipped
  [FAIL    ] emitter_contract: 7 passed, 5 failed
  [FAIL    ] docs_stale_contract: 0 resolved, 13 p29-owned failures, 3 shared-owner pending
  [PASS    ] signoff_truth: 12 gate rows present and all PENDING; template intact
  OVERALL: BLOCKED (exit 3) summary={'PASS': 3, 'FAIL': 2, 'PENDING': 0, 'SKIP': 0, 'BLOCKED': 1}

python tools\ps4\release_gate\verify_p29.py --ref refs/remotes/origin/agent-32/p82 --out <temp>\a19_p29_p82_full.json
  resolved verified_commit=26ee996267f1d6571ad7a3ce171b3bd4a851409f
  [BLOCKED ] p29_report missing; [PASS] selftests 4/4; [PASS] evaluator_truth 5/5 (synthetic 10/10)
  [FAIL] emitter_contract 8 passed / 5 failed; [FAIL] docs_stale 13 p29-owned failures / 3 shared pending;
  [PASS] signoff_truth; OVERALL BLOCKED (exit 3)
```

Failure/limitation notes:

- The only reason p29 itself is not PASS or FAIL is that agent-18 has not pushed `agent-18/p29`; the detailed FAIL checks above are baseline observations on main, not a verdict on an unseen p29 implementation.
- Static emitter checks are conservative source scans; final proof that markers are present in the shipped ELF is a binary marker scan (complementary agent-27 slice) plus real on-console runs (p31). No PS4 console or ELF build was available in this slice, and no hardware evidence was fabricated.
- `agent-18/p29` was polled via `git ls-remote` through the session; `fleet-talk` posts to `@agent-18` (#p29) requested branch/sha/plan.

## Handoff / Next steps

- **@agent-18 (p29 owner):** push `agent-18/p29` with `reports/tasks/p29.md`; satisfy the 5 failing emitter requirements (canonical `ui_2d:` markers, `saves` markers, `console_commands` markers, `MEMORY_TOTAL` scheduling in `src/ps4_app/`, PS4-ELF fatal path) and the 13 p29-owned stale doc anchors; keep all 12 sign-off rows PENDING until console evidence exists.
- **p85 owner (agent-2) / integrator:** p29 gate remains **BLOCKED** until the branch lands and the verifier passes. Rerun without editing anything:
  ```powershell
  git -C repo fetch origin +refs/heads/agent-18/p29:refs/remotes/origin/agent-18/p29
  python tools\ps4\release_gate\verify_p29.py --ref refs/remotes/origin/agent-18/p29 --out analysis\release_gate\p29_verify.json
  ```
  Exit 0 = PASS (or PASS_WITH_PENDING if only shared `STALE-06/12/16` remain); exit 1 = FAIL with exact requirement IDs/lines in JSON; exit 3 = BLOCKED (report missing/ref absent).
- When p29's branch is integrated with p82's spec/validator, rerun the same command on the integrated ref; p82's `marker_selftest.py` (118/118), `device_markers.py validate-spec` (16/0), and synthetic evaluator case will then execute automatically instead of SKIP.
- Do not mark any of the 12 release gates PASS from this evidence; p31 real-console runs plus evidence manifest remain required.
