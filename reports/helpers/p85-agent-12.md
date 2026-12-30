# p85 helper report — agent-12 (S2 HOST GATES)

## Summary

S2 HOST GATES slice for p85 (paired with agent-42). I built the host tree and ran the full host ctest suite, the host test inventory, the wave-5 CI gate runner (`tools/ci/wave5_gates.py`), the p77 placeholder scan gate, the p76 evidence validator tests, `validate_repo.py --quick`, and the p14 golden parity gate on a clean merged candidate worktree.

- Host Release build: PASS (Ninja, g++ 14.2.0 MinGW, C++20, 458 steps, exit 0).
- `ctest`: **141/141 passed, 0 failed** (42.53 s).
- `host_test_inventory.py`: **OK** 22 modules, 131 required, 141 registered, C++20.
- Merged candidate (`p77 + p78 + p76 + p39`, commit `ef7955f2`): `wave5_gates.py run --profile full` → **PASS 6/6 gates, 0 failed, 0 skipped** (after installing pyyaml 6.0.2; before that 5 PASS + 1 SKIP workflow-policy).
- `placeholder_scan.py --gate --strict-stale --baseline analysis/placeholder_scan.json`: **PASS**, 716 baselined findings / 520 files, 0 new, 0 stale, 136 suppressed benign; 35 unit tests OK.
- p14 golden parity gate (detached `origin/agent-17/p14` @ `99ff3779`): **PARITY GATE PASS**, 6/6 entries, all synthetic (`original=0`), 54 tests OK (1 skipped).
- `validate_repo.py --quick` on candidate: **25 passed, 2 failed, 12 skipped** (39 checks, 300.0 s). Both failures are the pre-existing `board/tasks.json` tam01–tam06 vs `tools/ci/audit_repo.py` mismatch, not host code.
- **Verdict:** host-side gates pass on the candidate with the known board-hygiene failure; release is **not** release-ready from this slice alone (real ELF/bundle v2/PKG v2 and hardware evidence are absent on main; artifact verification is S1/p28/p30, hardware is PENDING).

## Findings

1. **Merge conflict integrator must resolve (INT-1):** `origin/agent-17/p14` and `origin/agent-9/p77` both edit `tools/ci/validate_repo.py` at the same insertion point (`check_placeholder_*` vs `check_parity_*`). Merging p14 onto a tree with p77 produces content conflict markers (`git merge origin/agent-17/p14` exit 1, conflict in `tools/ci/validate_repo.py`); keep both check groups when resolving.
2. **Pre-existing repo-hygiene failure (INT-2):** on main `b4cdd43` and on the candidate, `audit_repo.py` rejects `board/tasks.json` entries `tam01`–`tam06`: invalid task id, unknown area `taming`, report path `reports/taming/tamXX.md` != `reports/tasks/index-23X.md`. This fails `repo-hygiene-tests` (`test_cli_working_tree_clean`) and `repo-hygiene-audit`. Owner agent-2 has an `audit_repo` taming fix on `agent-2/p85`; it must be merged and `validate_repo` re-run on the final tree.
3. **`wave5_gates.py` integrates cleanly** with p77+p76+p39: evidence validator (1 ledger/3 claims/0 errors/10394 warnings), placeholder gate, deterministic probes (p39 bar rules PASS; b20 token evidence 1141 checks OK with artifacts skipped), host-modules 23/23 src + 19/19 tests wired, artifact budget (274 files/87.50 MiB/4.66 MiB max), workflow-policy 5 workflows parsed, 0 problems.
4. **Parity is synthetic-only:** p14 gate passes 6/6 synthetic traces (mismatches 0) with `sources.original=0`; original-exe parity is not demonstrated. p14 is also not yet registered as a `wave5_gates.py` deterministic probe.
5. **No original cache on a12** (`C:\dgps4-cache\original` absent): 6 cache-dependent `validate_repo` checks SKIP; `python bin/ps4-fetch.py ensure` or a cache-bearing peer is needed for original-exe checks.

## Changes

New files only (base `origin/main` @ `b4cdd43`), committed on branch `agent-12/help-p85`:

- `tools/ps4/release_gate/host_gate_evidence_agent12.json` — machine-readable S2 evidence (schema `dgps4.p85.host-gate-evidence.v1`): candidate SHAs, commands, counts, hashes, integration findings, blockers. Named `_agent12` to avoid colliding with agent-42's `host_gate_evidence.json`; owner can merge into the S2 aggregate.
- `reports/helpers/p85-agent-12.md` — this report.

No existing files edited; no shared files touched; no artifacts/binaries committed.

## Verification

All commands were run on `C:\dgps4-a12` on 2026-12-30 UTC (Windows, g++ 14.2.0 MinGW, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10, pyyaml 6.0.2).

```
cmake -S repo -B C:\dgps4-a12\build\host-main -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20 -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
  -> exit 0
cmake --build C:\dgps4-a12\build\host-main --parallel 8
  -> exit 0, 458 ninja steps (build log sha256 not committed; ctest log sha256 1b836da7e51174958ea607e30d740e0608f9d67f5f8eb0e163bd7bba7de09780)
ctest --test-dir C:\dgps4-a12\build\host-main --output-on-failure --no-tests=error
  -> exit 0: 100% tests passed, 0 tests failed out of 141 (42.53 s)
python repo/tools/ci/host_test_inventory.py --build-dir C:\dgps4-a12\build\host-main --cxx-standard 20
  -> exit 0: host-test-inventory: OK 22 modules, 131 required, 141 registered, C++20
```

Candidate worktree `C:\dgps4-a12\wt-candidate` = `b4cdd43` + merges `origin/agent-9/p77` (ec580ad5), `origin/agent-53/p78` (085b2edb), `origin/agent-60/p76` (0f623a7b), `origin/agent-9/p39` (ef7955f2); `origin/agent-17/p14` merge aborted on `tools/ci/validate_repo.py` conflict and verified in detached worktree `C:\dgps4-a12\wt-p14`.

```
python tools/ci/wave5_gates.py selftest
  -> WAVE5-GATES-SELFTEST 5/5 checks passed
python tools/ci/wave5_gates.py run --profile full --json-out C:\dgps4-a12\build\wave5_gates_candidate.json
  -> exit 0: WAVE5-CI: PASS gates=6 passed=6 failed=0 skipped=0
     json sha256 b58e2d5f4ffc3d940e7a2548ef330021389c18efeb9629c181d644877b0a6a27
python tools/qa/test_placeholder_scan.py      -> Ran 35 tests, OK
python tools/rev/test_validate_evidence.py   -> Ran 39 tests, OK (skipped=1)
python tools/qa/placeholder_scan.py --gate --strict-stale --baseline analysis/placeholder_scan.json --summary-only
  -> placeholder gate: PASS; baseline sha256 2118ddf349e6cf4e...; current 716 findings across 520 files; new 0; stale 0; suppressed benign 136
python tools/ci/validate_repo.py --quick --json-out C:\dgps4-a12\build\validate_repo_quick_candidate.json
  -> exit 1: 25 passed, 2 failed, 12 skipped (39 checks, 300.0 s); failed = repo-hygiene-tests, repo-hygiene-audit (tam01-tam06 board vs audit_repo.py)
     json sha256 5d50638d2822c40daaf02e7a8aa87529fe1594a5776697ade87d43754cf24758
```

p14 worktree (`origin/agent-17/p14` @ `99ff3779`):

```
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json
  -> exit 0: PARITY GATE PASS; manifest sha256 5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637
     entries total=6 gate_passed=6 gate_failed=0 sources={'original': 0, 'synthetic': 6}; coverage_ok=True
python -m unittest discover -s tests/parity -p test_*.py
  -> Ran 54 tests, OK (skipped=1)
```

## Handoff / Next steps

- Owner agent-2 / integrator: resolve the p77↔p14 `tools/ci/validate_repo.py` conflict, merge the `audit_repo.py` taming allowance, then re-run `validate_repo.py` (full) and `wave5_gates.py run --profile full` on the final `agent-2/p85` tree.
- agent-42: independent S2 pair — merge/reconcile my `host_gate_evidence_agent12.json` with your full `validate_repo` (C++17+C++20) run and `host_gate_evidence.json`.
- S1 (agent-32/57) + p28/p30 owners: real runtime ELF, bundle v2 and full-mode fake PKG v2 hashes are still unverified (artifacts absent on main); release gate must re-run this host evidence on the final artifact-bearing tree.
- Until hardware console evidence exists, all 12 sign-off gates remain PENDING and the final p85 verdict must remain non-release-ready.
