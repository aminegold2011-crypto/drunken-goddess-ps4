# Frozen p85 candidate snapshot (p94 audit reference)

This directory preserves the exact p85 final release-gate context from branch
`agent-2/p85` at commit `f32138b4f01e1ce838db38ff289ba395c95d1103` (verdict
candidate tree `df88f5dd0d5d06f03e421d0278679261cf76d727`, generated
2026-12-30T15:41:38Z). It exists so the p85 blocker audit
(`tools/ps4/release_gate/audit_p85_blockers_agent25.py`) can be reproduced and
re-verified after main is reconciled by p94, without copying other agents'
task reports into the canonical `reports/tasks/` paths or reverting the
reconciled docs.

The canonical p85 evidence bundle is also present at its normal repository
paths (copied byte-for-byte from the same p85 tree):

- `analysis/release_gate/final/` (37 files: 35 evidence files + `components.json`
  + `evidence_manifest.json`)
- `analysis/release_gate/final_verdict.json`

This snapshot holds the p85 candidate-tree files needed for the
`--require-p85-tree` context observations and the `docs/ps4/release_signoff.md`
anchor that were deliberately changed or not carried on the p94 docs tree:

| Snapshot path (relative to this directory) | p85 tree path | bytes | sha256 |
| --- | --- | ---: | --- |
| `docs/ps4/release_signoff.md` | `docs/ps4/release_signoff.md` | 16466 | `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b` |
| `reports/tasks/p30.md` | `reports/tasks/p30.md` | 25201 | `51ae2e923903a118dc77f1aef28e2753529cfb11dbb76cd27eb42d45eeffe7c3` |
| `reports/tasks/p85.md` | `reports/tasks/p85.md` | 21687 | `484e5bcb5673ed982e6c11909bf7e2d84fb9c46f4c67aaae80f872902c27f261` |
| `src/ps4_app/device_markers.cpp` | `src/ps4_app/device_markers.cpp` | 24368 | `6aa92f0871bf1ee92d71637f6488917284637ed557f2ca4fa1c498aebc6017c1` |
| `analysis/release_gaps_wave5.json` | `analysis/release_gaps_wave5.json` | 621220 | `e6d4163e9ccdefe18fde299e6e8a5111cec1c9c355407c96b4651e2ca8e1d226` |
| `docs/ps4/release_gaps_wave5_reconciliation.md` | `docs/ps4/release_gaps_wave5_reconciliation.md` | 48126 | `79980a7e7f9659364591e449d1afae1e02e26ab40679c638fd635240de722c19` |

Reproduce the p85 audit against the reconciled tree:

```powershell
python -X utf8 tools\ps4\release_gate\audit_p85_blockers_agent25.py `
  --p85-snapshot-root analysis/release_gate/p94_p85_snapshot `
  --require-p85-tree --quiet
```

Expected: `PASS_15_OF_15_OPEN_BLOCKED_AT_P85 blockers=15 open_blocked=15 closed=0
evidence=36/36 checks=44/44 exit=0` (see
`analysis/release_gate/p94_p85_blocker_audit.json` for the full deterministic
audit record generated on the p85 tree). All 15 p85 blockers remain OPEN until
fresh candidate evidence closes them; this snapshot does not close any blocker.
