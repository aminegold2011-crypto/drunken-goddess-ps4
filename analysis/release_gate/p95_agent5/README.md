# p95 helper agent-5 — refreshed final evidence + closure + crash-gate controls (P95-13)

Provenance for the evidence files in this directory. All results are from the
unchanged candidate branch `origin/agent-2/p95` @
`a900566a502579624460917ada274978ec62195b` (2026-12-30 19:30:02 +0000),
re-checked with `git ls-remote` on 2027-01-01 before delivery.

## Tree preparation

- Clean disposable worktree: `C:\dgps4-a5\work\p95-cand` at `a900566a` (created in this session; fresh RDP had no restored `work/`).
- Refreshed bundle produced by:
  `python -u tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --tree-label "agent-2/p95@a900566a refreshed by helper agent-5" --build-dir C:\dgps4-a5\work\build-p95-a5 --run-gate --verdict-out C:\dgps4-a5\work\a5-gate\refresh_verdict.json`
  (exit 0, 2027-01-01T00:20:33Z). The refreshed bundle was committed in the
  disposable worktree on local branch `tmp/a5-p95-refreshed-a900566a` as commit
  `d92963582b3be53ba3096a738db6a49c9b6a2121` (never pushed) so the closure
  rerun could execute on a clean tree.
- `final_refreshed/` is a byte copy of `analysis/release_gate/final/` after the refresh (45 files, 1,464,608 B).
- `refresh/refresh.log` and `refresh/refresh_verdict.json` are the refresh tool log and the release-gate verdict it produced on tree `a900566a` (verdict sha256 `15911090cf68c1dfd8405bacb99cc2cae46b97437169c7b246d4ea0ae8018c40`).

## Closure rerun

Command (run in `p95-cand` on clean commit `d9296358`):

```
python tools/ps4/release_gate/p95_final_gate_rerun_agent4.py --repo-root . --out-dir C:\dgps4-a5\work\a5-gate\rerun --tree-label "agent-5 refresh of agent-2/p95@a900566a (bundle commit d9296358)" --baseline-verdict C:\dgps4-a5\work\a5-gate\p85_baseline_verdict.json --build-dir C:\dgps4-a5\work\build-p95-a5
```

Result: exit 0; `release_gate` rc=2 BLOCKED (19 blockers); overall `BLOCKED`,
0 truthfulness errors, 0 advisories; closure closed=1 (B05), remaining=14,
unverified=0, verdict `PRIOR_BLOCKERS_REMAIN`.
`rerun/` contains `final_verdict.json` (sha256 `8144164401d399e064ab399c5aa9229bc38c78e392703274f0ce382d9914c4d2`),
`p95_rerun_summary.json` (`85ce461d...`), `p95_blocker_closure.json` (`bc67af2e...`),
`summary.md`, `truth_gate.json`, `p30_reference_verify.json`,
`wave5_no_placeholders.json`, and `logs/`.

`baseline/p85_baseline_verdict.json` is the committed p85 verdict from candidate
`a900566a` (sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`),
used only as the fixed 15-blocker baseline.

## Crash-gate boot-slice controls

`crash_gate/run_boot_crash_controls.ps1` was run from `p95-cand` using the
fresh Release build (`C:\dgps4-a5\work\build-p95-a5\bin\dg_boot_slice_cli.exe`,
build from the refresh: rc=0, 655 steps). It links temporary repo roots under
`C:\dgps4-a5\work\a5-boot-controls\root_1..4` that copy the candidate tree except
for the named boot inputs, then runs `dg_boot_slice_cli.exe --repo-root <root>`.
Transcript: `crash_gate/crash_gate_boot_controls.txt` (sha256 `4ee96789...`).
All 5 scenarios ran; S0 + all-files-present control PASS, S1–S4 fail with
`AssetMissing: missing asset: Boot.umap` (blueprint missing), or
`AssetMissing: missing asset: CS_Title_NewGame` (title.json missing), or
`MediaPlaybackFailed: logo ... load analysis/video/video_inventory.json: cannot open file`
(video inventory missing). The script contains agent-5 local absolute paths.

## p20 playthrough trace check

`playthrough/p20_trace_check_full.txt` is the transcript of
`build-p95-a5\bin\dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...`
(exit 0, trace sha256 `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`,
99,102 B, 732 records), `p20_trace_tool.py validate` (exit 0) and
`p20_trace_tool.py check-golden --golden analysis/parity/p20_trace_golden.json`
(exit 1: golden expects `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`).
`playthrough/p20_trace_golden.json` is the committed golden (sha256 `48d78693...`);
`playthrough/run_summary.json` is the run summary.

## Post-refresh clean-tree validate_repo check

`validate_repo_post/validate_repo_quick.txt` and `.json` are a second
`python tools/ci/validate_repo.py --quick --json-out ...` run executed in
`p95-cand` at clean commit `d9296358` after cleaning the tree, to confirm that
the 7 failing check IDs in the refreshed bundle are candidate-tree state and
not refresh staging artifacts. Result: exit 1, summary total 45 / passed 25 /
failed 7 / skipped 13 / elapsed 623.275 s; same failed IDs (`json-files`,
`asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`,
`repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate`).
`validate_repo_quick.json` sha256 `89a95d75af68757aaad03e9b94bb08b2de05dda0ba3d265ec48a191c5e68aa00`.

## Note on the refreshed bundle vs baseline

The refreshed `final_refreshed/components.json` has 14 components
(`evidence_integrity`, `host_build_tests`, `release_artifacts`,
`parity_original`, `no_placeholder`, `device_evaluator_machinery`,
`signoff_truth`, `release_pipeline`, `p28_runtime`, `p29_device_markers`,
`p30_release`, `p31_hardware_attempt`, `p34_performance`, `docs_claims`).
Compared with the p85 snapshot, `no_placeholder` is now PASS (0 findings on
290 files), `p29_device_markers` now FAILS (`verify_p29.py` docs stale
contract), `p34_performance` now FAILS (p34 unittest source hash mismatch),
and `host_build_tests` FAILS on the p34 unittest and `validate_repo.py
--quick` failures even though the fresh build and ctest 197/197 pass.
