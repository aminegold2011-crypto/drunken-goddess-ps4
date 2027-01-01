# Taming wave-3 merged evidence (helper agent-47, tam24)

Independently rebuilt and audited on branch `agent-47/help-tam24` (base main `613896ee`).
All numbers below are host Roslyn results on the post-tam13 388-source baseline using
`C:\taming\tools\compile_real.py` (sha256 `511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`) with
per-file keys normalized (fixes the tam13 275-vs-271 zero-zero scalar bug; true baseline is 271).

## Merged candidate result (73 overrides = 66 owner-identical + 5 verified replacements + 2 helper-only)

| metric | baseline (after tam13) | merged wave-3 candidate | delta |
|---|---:|---:|---:|
| errors | 12,849 | 6,349 | -6,500 |
| files with errors | 111 | 38 | -73 |
| zero-error files | 277 | 350 | +73 |
| zero-error + 0 markers (true) | 271 | 344 | +73 |
| markers | 23,496 | 12,092 | -11,404 |
| hard markers | 0 | 0 | 0 |

- Targets clean: **73 / 73** at 0 errors / 0 markers / 0 hard markers.
- Conservation: {"total_error_delta": -6500, "sum_target_error_delta": -6453, "sum_non_target_error_delta": -47, "error_delta_conserved": true, "total_marker_delta": -11404, "sum_target_marker_delta": -11404, "sum_non_target_marker_delta": 0, "marker_delta_conserved": true, "total_hard_delta": 0, "sum_target_hard_delta": 0, "hard_marker_delta_conserved": true, "zero_regressions": true, "zero_marker_regressions": true, "zero_hard_marker_regressions": true, "all_deltas_conserved_with_0_regressions": true}
- Non-target error improvements (-47e across 6 files, 0 marker regressions):
  ArinRequest.cs -2, FaceController.cs -2, LockerMiniGame/ArinLobbyFlow.cs -10, MassageTutorial.cs -18, PartCondition.cs -13, SleepCutController.cs -2
- Residual: 44 files (38 error files / 6,349 errors; 6 marker-only zero-error files / 36 markers); 0 hard markers.
- Reference runs in `verification.json`: owner71 (6,612e/40f/342z0/12,607mk), all73 (6,349e/38f/344z0/12,092mk), fixed73, q72 (without M1Massage), merged_final (with round3), merged_oss (= final candidate).

## Files in this directory

- `compile_before.json`, `compile_after.json` — normalized full-tree Roslyn outputs (388 sources, 271 refs) + per-file markers/hard markers.
- `verification.json` — per-file deltas, conservation, zero regressions, non-target improvements, reference runs.
- `manifest.json` — 73-file wave-3 manifest: sha256, bytes, lines, task, provenance, before/after counts, HYPOTHESIS counts; task totals.
- `baseline_ranking.json` — full 388-file before/after ranking, residual 44-file list, top remaining errors, marker-only files.
- `blockers.json` — residual files with cluster attribution, IL-loss blockers, tam19 incomplete delivery, rejected fake-clean candidates, integrated helper fixes.
- `quarantine.json` — quarantined owner M1Massage + 3 rejected tam23 fake-clean candidates + superseded owner originals; archive under `quarantine/files/`.
- `patches/` — unified diffs for the 5 owner -> candidate replacements.
- `claims_check.json` — 71 owner evidence cross-checks: 0 count mismatches; 7 stale tam23 manifest sha256 entries.
- `audit_scan.json` — static audit of 73 candidate files (0 markers, 0 hard, HYPOTHESIS counts, uninit-readonly heuristic, token triage).
- `pushlist.json`, `tam12_comparison.json` — 99 overlay files change vs tam12 base (92 added, 7 modified); plan for MDRG tam12/candidate @ 92e9bda107.
- `compile_before.log.gz`, `compile_after.log.gz` — gzipped Roslyn logs.
- `validation.log` — exact commands and outputs.

## Reproduce

```powershell
python taming\wave3\tools\verify_wave3.py --check-only
python taming\wave3\tools\verify_wave3.py --work C:\taming\runs\wave3_verify --out C:\taming\runs\wave3_verify_out
```

The verifier applies `taming/wave3/overrides/Assets/Scripts/Assembly-CSharp` (73 files) onto a copy of
`C:\taming\baseline_wave3`, compiles with `C:\taming\tools\compile_real.py`, normalizes keys, checks
sha256 against `manifest.json` and compares the metrics/conservation with `verification.json`.
