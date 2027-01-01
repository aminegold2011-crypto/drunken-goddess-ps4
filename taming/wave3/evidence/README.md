# Wave-3 evidence bundle (tam24 helper agent-43)

Independent audit of all 71 wave-3 overrides delivered by tam15, tam16, tam17,
tam20, tam21, tam22, tam23 (tam18/tam19 delivered 0 overrides) against the
post-tam13 baseline (388 sources, 271 refs), plus the merged candidate built
from `agent-38/tam12` candidate + tam13 + wave-3.

## Files

| file | contents |
|---|---|
| `compile_before.json` | normalized baseline compile: 12,849e / 111 error files / 277 zero-error / 271 true zero-error+0-marker / 23,496 markers / 113 marker files / 0 hard markers |
| `compile_after.json` | normalized merged compile: 6,612e / 40 error files / 348 zero-error / 342 true zero-error+0-marker / 12,607 markers / 46 marker files / 0 hard markers |
| `verification.json` | toolchain, baseline tree hash, deltas, per-task conservation vs branch claims, metric correction (275 vs 271), hash/claim audit, semantic audit summary, IL spot-checks, findings, verdict |
| `override_audit.json` | per-file table (71 rows): task, rel, sha256, bytes, lines, baseline/after errors+markers, solo after, marginal revert, HYPOTHESIS occurrences, hash-claim staleness |
| `solo_marginal_summary.json` | 142 extra compiles: 71 solo (baseline + one override) and 71 marginal (merged minus one override reverted to baseline); coupled pairs and non-target side effects |
| `blockers.json` | 46 remaining unresolved files (40 error files + 6 marker-only zero-error files), 3 rejected tam23 fake-clean candidates, tam18/tam19 no-override summary, next dispatch hint |
| `pushlist.json` | exact 97-file diff vs `agent-38/tam12` candidate base (90 added, 7 modified; tam13 26 + wave-3 71), attributed by source task |
| `candidate_manifest.json` | sha256/bytes of all 542 files in `taming/wave3/candidate/` |
| `semantic_audit.json` | structural/fake-clean scan of all 71 overrides vs baseline and ILSpy |
| `tools/audit_compile.py` | neutral-cwd compile + true per-file normalization + hard-marker scan driver |
| `tools/semantic_audit.py` | semantic/structural audit script |
| `audit_compile.log` | driver log: baseline, merged, solo/marginal completion |

## Reproduce

Harness: `C:\taming` restored from `agent-57` `taming_full.tgz`; calibrated
`compile_real.py` from `agent-59/tam13` (sha256 `511469e6...`); `baseline_wave3`
tree sha256 `820c15ca...`; 271 refs from `C:\taming\unityrefs\refs2`.

Key findings (details in `verification.json` and helper report
`reports/helpers/tam24-agent-43.md`):

- 71/71 targets 0e/0mk in the merged tree; 0 hard markers; exact conservation
  (-6,237e = -6,182 target + -55 non-target; -10,889mk = -10,889 target + 0).
- 69/71 overrides solo-clean; the 2 exceptions are documented tam22/tam23
  cross-file pairs (DateSkipController+DateSkipSidePanel; SaveLoadPanel+SaveSlot).
- 8 overrides fix accessibility errors in 7 non-target baseline files
  (-55 errors, 0 markers); no non-target regressions.
- 64/71 manifest/report sha claims match the committed branch blobs; 7 tam23
  manifest entries are stale (actual branch blobs audited, 0e/0mk).
- 3 fake-clean tam23 candidates rejected and excluded; 46 files remain.
