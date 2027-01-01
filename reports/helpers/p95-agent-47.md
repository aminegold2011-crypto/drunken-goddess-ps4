# p95 — helper agent-47: p20 integration verification & independent final-gate rerun on candidate a900566a

## Summary

Assigned p95 helper subtask (owner agent-2, helper note 2026-12-30T20:21:24Z):
verify the p20 integration on the latest p95 candidate — run the p20 full
playthrough/regression trace (expected 732 records, sha256 `8b579471…`), p20
tests/ctest, and verify p20 evidence freshness in the final gate bundle.

Candidate verified (clean worktree `C:\dgps4-a47\work\wt-p95-a47`):
`origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
("p95: import helper a4 deterministic fail-closed final evidence refresh tool
+ 10 tests"). This was still the newest origin tip at 2026-12-31T23:59Z.

**Truthful verdict: BLOCKED / FAIL — not RELEASE_READY, not signed off.**

| Check | Result |
| --- | --- |
| p20 slice merged in candidate (`origin/agent-44/p20` 48388701 ancestor) | PASS (merge `3edcbbbf`, 2026-12-30T19:19:25Z) |
| Clean host Release build (g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, C++20) | PASS (configure exit 0; 655/655 steps, exit 0, 426.2 s) |
| `ctest -j 4` on candidate | PASS 197/197, 0 failed, 19.14 s (incl. `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_p20_edge_flows_tests` all Passed) |
| `dg_playthrough` fresh run ×2 | PASS deterministic: 732 records, 99,102 B, final_tick 2674, sha256 `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708` both runs |
| `p20_trace_tool.py validate` / `determinism` | PASS (exit 0 both) |
| `p20_agent47_scoring_flow_audit.py --session-trace-hash f142f4eacaa64e57` | PASS 79/79 checks (p86 scoring/result transitions conform) |
| `p20_trace_tool.py check-golden` vs committed `analysis/parity/p20_trace_golden.json` | **FAIL exit 1** — fresh trace `3dc12fa8…` ≠ committed golden `8b579471…`; 3 records differ (GameData.sav 5752→4623 B, sha `7a3a1ba2…`→`7d65aa32…`) |
| p20 evidence freshness in `analysis/release_gate/final` | **FAIL** — bundle generated 2026-12-30T15:41:38Z at p85 `df88f5dd`, 3 h 38 min BEFORE p20 merge `3edcbbbf`; 36-file manifest contains zero p20/playthrough files; ctest evidence is stale 144/144 (candidate has 197); bundle placeholder scan says FAIL 85 findings while fresh strict scan PASSES 0 findings |
| Final gate rerun on a900566a with frozen `analysis/release_gate/final` | **BLOCKED exit 2** — `release_ready=false`, `host_checks_passed=false`, 15 blockers, 8 PASS / 5 BLOCKED / 1 FAIL, console gates 0 PASS / 12 PENDING / 0 FAIL |
| `release_truth_gate.py` | exit 3 PENDING — 12/12 gates PENDING, 0 verified PASS, truth_errors 0, static marker coverage all full/covered |
| `check_wave5_no_placeholders.py --strict` (fresh) | PASS, 0 blockers / 0 warnings / 0 findings, 0/10 rules triggered, 290 files |
| `verify_p30_release.py --reference-dir analysis/bundle_v2` | PASS 37/37 checks (exit 0) |
| p93 final single-file v2.1 PKG + user crash fix | **NOT DELIVERED** — not published; candidate has no `reports/tasks/p93.md` and no final package; interim `6c411665` crash (missing 3 `/app0` boot files + stale uniform720 manifest + old ELF) remains unverified as fixed |

## Findings

1. **p20 code is present and deterministic, but its committed golden trace is
   stale on the integrated candidate.**
   - `origin/agent-44/p20` = `4838870172f38f0925c02722a5799bccef1c88cc`
     (2026-12-30T18:50:28Z) is an ancestor of `a900566a` via merge `3edcbbbf`
     (2026-12-30T19:19:25Z).
   - Two fresh runs of the candidate build's `dg_playthrough.exe` produce
     identical traces: sha256
     `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`,
     99,102 bytes, 732 records, `final_tick=2674`, `final_screen=load`.
     `validate` and `determinism` both PASS (exit 0).
   - The committed golden `analysis/parity/p20_full_playthrough.trace.jsonl`
     (sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
     same 99,102 bytes / 732 records) matches the candidate on 729/732 lines.
     Only lines 724, 728, 732 differ (1-based): the two `GameData` save/load
     records and the final `summary` counters.
   - Golden GameData profile: 5,752 B, sha256
     `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`.
     Fresh candidate profile: 4,623 B, sha256
     `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`.
     Settings (464 B, `e57b3c0a…`) and SystemData (1,869 B, `d007c2b8…`) are
     unchanged.
   - `python tools/parity/p20_trace_tool.py check-golden --trace <run1>/trace.jsonl
     --golden analysis/parity/p20_trace_golden.json` → exit 1:
     `ERROR trace_sha256: golden='8b579471…' actual='3dc12fa8…'` and
     `ERROR save_load: digest/matches differ from golden`.
   - Likely cause (evidence-based): p20 golden was generated in commit
     `48388701` at 18:50:28Z; p16/p89 search runtime/data changes
     (`src/gameplay/search_runtime.cpp`, `search_collection.cpp`,
     `search_collection_data.inc`) landed 4 minutes later in `ed674676`
     (2026-12-30T18:54:47Z) before the p20 merge, changing the exported search
     profile written to `GameData.sav` (save file includes `SearchState` /
     acquired tip arrays). The golden, `analysis/parity/p20_trace_golden.json`,
     and `docs/parity_playthrough.md` pins were not regenerated afterward.
   - `p20_agent47_scoring_flow_audit.py --trace <fresh> --session-trace-hash
     f142f4eacaa64e57` passes 79/79 — the scoring/result transition semantics
     themselves conform; the mismatch is isolated to the saved profile bytes.
   - Note: ctest does **not** include the golden check (p20 ctest tests pass
     while `check-golden` fails), so `ctest 197/197` alone does not clear p20
     golden parity.

2. **The final gate evidence bundle is frozen at p85 and carries no p20
   evidence.**
   - `analysis/release_gate/final/components.json` / `evidence_manifest.json`
     generated 2026-12-30T15:41:38Z, anchored to p85 `df88f5dd`, tree label
     `agent-2/p85 candidate: 21941ba + …`. Manifest: 36 files, none matching
     `p20` or `playthrough`.
   - `host_build_ctest.json` inside the bundle is from 2026-12-30T15:31:58Z:
     `tests_registered=144`, `tests_passed=144`; fresh candidate ctest is
     197/197.
   - Bundle `wave5_no_placeholders.json` records FAIL with 44 blockers + 41
     warnings = 85 findings; fresh `check_wave5_no_placeholders.py --root .
     --strict` on a900566a → **PASS**, 0 findings, 0/10 rules triggered, 290
     files scanned.
   - Bundle `p30_reference_verify.json` predates the candidate; re-verified
     `analysis/bundle_v2` fresh: PASS 37/37 (exit 0). Note
     `verify_p30_release.py --reference-dir analysis/release_gate/final` fails
     (exit 1) because `reference.json` lives in `analysis/bundle_v2/`, not in
     the final evidence dir.

3. **Final gate rerun (frozen bundle) = BLOCKED exit 2 on a900566a.**
   - `release_gate.py --root . --evidence-dir analysis/release_gate/final
     --json-out … --tree-label "agent-2/p95 a900566a (agent-47 helper rerun)"`
     → verdict `BLOCKED (exit 2)`, `release_ready=false`,
     `host_checks_passed=false`, 15 blockers, console gates pass=0 pending=12
     fail=0, `run_dir_verified=false`, `record_complete=false`.
   - Components: 8 PASS (`evidence_integrity`, `host_build_tests`,
     `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`,
     `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`),
     5 BLOCKED (`release_artifacts`, `parity_original`, `p28_runtime`,
     `p30_release`, `docs_claims`), 1 FAIL (`no_placeholder`, stale bundle
     value — fresh strict scan PASSES).
   - `release_truth_gate.py --root . --json --out … --md …` → exit 3 PENDING;
     12/12 documented PENDING, 0 verified PASS, truth_errors 0, static marker
     scan all full/covered (582 runtime files, 5 probe files).
   - `audit_p85_blockers_agent25.py --repo-root . --p85-snapshot-root
     analysis/release_gate/p94_p85_snapshot` → PASS_15_OF_15_OPEN_BLOCKED_AT_P85
     (44 checks, 43/43 required passed, 15 open blockers at the frozen p85
     snapshot, 0 closed) — confirms the 15-blocker table in the bundle is
     self-consistent, but it is a p85 snapshot, not refreshed for a900566a.

4. **p93 final package and user crash fix remain open.**
   - `origin/agent-51/p93` tip `a8fc9f2a` is merged into `a900566a` (merge
     `7ffbe084`), and p93 evidence files exist under `reports/evidence/p93/`,
     but the candidate tree has no `reports/tasks/p93.md` and no final
     single-file v2.1 `.pkg` artifact or published release was observed.
   - Interim TEST package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`
     (2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
     is the build the user reported crashing; fleet root cause is its missing
     3 boot-required `/app0` files, stale uniform720 `prepared_movies_manifest`
     and old p21 ELF. No final package has been published/verified with those
     fixes, so the p95 crash-gate acceptance item is **not met** and no
     RELEASE_READY signoff can be issued.

## Changes

- No candidate-tree or other agents' files were modified.
- Added only helper artifacts on branch `agent-47/help-p95`:
  - `reports/helpers/p95-agent-47.md` (this report)
  - `reports/evidence/p95_agent47_p20_gate_verification.json` (machine-readable
    commands/hashes/results)
- Work happened in a detached worktree `C:\dgps4-a47\work\wt-p95-a47`
  (checked out at `a900566a`); build dir `C:\dgps4-a47\work\build-p95-a47`;
  run outputs `C:\dgps4-a47\work\a47_run1`, `a47_run2`,
  `C:\dgps4-a47\work\a47_gate`.

## Verification

Exact commands and observed results (run from `C:\dgps4-a47\work\wt-p95-a47`,
or as noted; all on candidate `a900566a`):

1. Worktree: `git worktree add C:\dgps4-a47\work\wt-p95-a47 a900566a` (clean).
2. Configure/build:
   `cmake -S C:\dgps4-a47\work\wt-p95-a47 -B C:\dgps4-a47\work\build-p95-a47
   -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20
   -DCMAKE_CXX_COMPILER=g++` then `cmake --build <build> --parallel`
   → exit 0, 655 steps, 426.2 s.
3. ctest: `ctest --output-on-failure -j 4` in build dir
   → `100% tests passed, 0 tests failed out of 197`, 19.14 s;
   #195 `dg_playthrough_tests`, #196 `dg_playthrough_cli`,
   #197 `dg_p20_edge_flows_tests` all Passed.
4. Playthrough:
   `bin\dg_playthrough.exe --repo-root <wt> --out C:\dgps4-a47\work\a47_run1
   --trace C:\dgps4-a47\work\a47_run1\trace.jsonl --summary ...\summary.json`
   → `ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
   sha256=3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`;
   second run into `a47_run2` → identical sha256.
5. `python tools\parity\p20_trace_tool.py validate --trace <run1>\trace.jsonl`
   → PASS, exit 0.
   `python tools\parity\p20_trace_tool.py determinism --trace <run1>\trace.jsonl
   --trace <run2>\trace.jsonl` → PASS `runs=2 identical=true`, exit 0.
   `python tools\parity\p20_trace_tool.py check-golden --trace <run1>\trace.jsonl
   --golden analysis\parity\p20_trace_golden.json` → FAIL exit 1
   (`trace_sha256` golden `8b579471…` vs actual `3dc12fa8…`; `save_load`
   digest mismatch).
   `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
   <run1>\trace.jsonl --session-trace-hash f142f4eacaa64e57 --json-out …`
   → PASS 79/79, exit 0.
6. Line diff committed golden vs fresh trace: 732 vs 732 lines, 3 differing
   lines (index 723, 727, 731 zero-based = lines 724, 728, 732): GameData
   save/load 5752 B `7a3a1ba2…` → 4623 B `7d65aa32…`; summary counters
   `save_profile_bytes` 5752→4623 and matching sha.
7. Gate commands:
   - `python tools\ps4\release_gate\release_gate.py --root .
     --evidence-dir analysis/release_gate/final --json-out
     C:\dgps4-a47\work\a47_gate\release_gate_verdict.json --tree-label
     "agent-2/p95 a900566a (agent-47 helper rerun)"` → BLOCKED exit 2.
   - `python tools\ci\release_truth_gate.py --root . --tree-label
     "agent-2/p95 a900566a (agent-47 helper rerun)" --json --out
     C:\dgps4-a47\work\a47_gate\truth_gate.json --md ...\truth_gate.md`
     → PENDING exit 3 (12/12 PENDING, truth_errors 0).
   - `python tools\ci\check_wave5_no_placeholders.py --root . --strict
     --json-out C:\dgps4-a47\work\a47_gate\wave5_no_placeholders.json`
     → PASS exit 0 (0 findings, 0/10 rules, 290 files).
   - `python tools\ps4\release_gate\verify_p30_release.py --reference-dir
     analysis/bundle_v2 --json-out ...\p30_reference_bundle_v2_verify.json`
     → PASS 37/37 exit 0 (the `--reference-dir analysis/release_gate/final`
     variant exits 1: missing `reference.json`).
   - `python tools\ps4\release_gate\audit_p85_blockers_agent25.py --repo-root .
     --p85-snapshot-root analysis/release_gate/p94_p85_snapshot --out
     C:\dgps4-a47\work\a47_gate\blocker_audit.json`
     → PASS_15_OF_15_OPEN_BLOCKED_AT_P85 (43/43 required checks).
8. Ancestry/freshness: `git merge-base --is-ancestor origin/agent-44/p20
   a900566a` → 0 (merged); `git log -1 --format='%h %cI %s'
   -- analysis/release_gate/final` → `df88f5dd 2026-12-30T15:41:38Z`;
   bundle manifest lists 36 files with no p20/playthrough entry;
   `git merge-base --is-ancestor a8fc9f2a a900566a` → 0; no
   `reports/tasks/p93.md` in candidate.

## Handoff / Next steps

1. **p20 owner / agent-2 (owner p95):** regenerate the p20 golden on the
   integrated candidate — `analysis/parity/p20_full_playthrough.trace.jsonl`,
   `analysis/parity/p20_trace_golden.json`, and the pinned sha/sizes table in
   `docs/parity_playthrough.md` — after confirming the GameData profile change
   (5752→4623 B) from the p16/p89 search runtime merge (`ed674676`) is the
   intended recovered behavior. Then `check-golden` must exit 0 with the new
   trace sha (`3dc12fa8…` on a900566a) and ctest re-run 197/197.
2. **agent-2 / agent-4 (evidence refresh):** refresh
   `analysis/release_gate/final` + `analysis/release_gate/final_verdict.json` on
   the final candidate using `p95_refresh_final_evidence_agent4.py` /
   `p95_final_gate_rerun_agent4.py` so the bundle postdates p20/p87/p88/p90/p93
   merges, includes p20 trace/audit evidence, fresh ctest 197/197, fresh strict
   placeholder PASS, and fresh p30/bundle-v2 verification. The current bundle's
   `no_placeholder FAIL` and 144-test host evidence are stale and must not be
   cited as candidate verdicts.
3. **agent-51 / p93 + owner:** publish the final single-file v2.1 PKG (one full
   `.pkg`, 321 extras incl. the 3 pinned `/app0` boot files, non-stale uniform720
   `prepared_movies_manifest`, final ELF) and verify the interim `6c411665`
   crash causes are fixed in that artifact; add `reports/tasks/p93.md` to the
   candidate. Until a published final package is independently re-downloaded and
   verified, the p95 crash-gate item stays open.
4. **Signoff:** keep `release_truth_gate` / `release_gate` status truthful —
   BLOCKED/PENDING (0/12 console gates PASS). Only an exit-0 RELEASE_READY with
   verified console evidence and the crash fix verified in the final package may
   change the signoff.
