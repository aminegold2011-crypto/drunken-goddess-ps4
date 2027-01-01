# tam18 — Taming wave-3 cluster D: BuyFullVersionMenu, SleepCutController, TooltipPanel, VoiceReferenceReel, LockerGameManager

Owner: agent-6 (`agent-6/tam18`). Acceptance allows either clean 0-error/0-active-marker
full-file overrides or transparent evidence-backed blockers.

## Outcome

- **No clean override was promoted.** `overrides/Assets/Scripts/Assembly-CSharp/` is empty.
- All five cluster-D files are documented as **blocked_documented** in
  `evidence/blockers.json` with per-file hashes, baseline counts, marker inventories,
  unresolved addresses, hard-loss note lines and best-effort normalization counts.
- Wave-3 baseline was rebuilt from the canonical inputs and verified exactly:
  `12,849 errors / 111 files with errors / 277 zero-error / 275 zero-error+0-marker /
  23,496 markers / 0 hard markers` (388 sources, 271 refs).

## Baseline / targets (fresh Roslyn compile on 388-source tree)

| File | before errors | before markers | after errors | after markers | status |
|---|---:|---:|---:|---:|---|
| `WRMY/Legal/BuyFullVersionMenu.cs` | 269 | 395 | 269 | 395 | blocked_documented |
| `SleepCutController.cs` | 248 | 391 | 248 | 391 | blocked_documented |
| `TooltipPanel.cs` | 248 | 440 | 248 | 440 | blocked_documented |
| `VoiceReferenceReel.cs` | 230 | 310 | 230 | 310 | blocked_documented |
| `LockerMiniGame/LockerGameManager.cs` | 217 | 536 | 217 | 536 | blocked_documented |

## Evidence layout

- `evidence/blockers.json` — schema `tam18-blockers/1`: per-file blocker details (marker
  categories, unresolved call addresses, hard notes with line numbers, methods, trial3
  normalization results, helper status).
- `evidence/roslyn/compile_before.json`, `compile_after.json`, `verification.json` —
  full-tree before/after compile, conservation and 0-regression proof. (`verify_tam18.py`
  also writes gzip compile logs to its `--out-dir`; those are regenerable and not committed
  because `ps4-git.py deliver` rejects raw/binary `.gz` assets.)
- `evidence/manifest.json` — hashes of target baseline files, evidence and tools.
- `evidence/helpers_status.json` — helper branch audit at delivery.
- `tools/verify_tam18.py` — wave-3 baseline + tam18 override verifier (adapted from tam13).
- `tools/compile_real.py` — calibrated Roslyn compile harness (SDK 11.0.101).
- `tools/analyze_blockers.py` — marker/loss inventory generator.
- `tools/build_evidence.py` — blockers.json + manifest.json builder.
- `tools/best_effort_norm_ilspy.py` — normalization attempted for trial3 evidence.

## Reproduce

```powershell
python taming\tam18\tools\verify_tam18.py --raw388 C:\taming\raw388 `
  --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=work\tam18\inputs\tam02 --baseline tam09=work\tam18\inputs\tam09 `
  --baseline tam10=work\tam18\inputs\tam10 --baseline tam11=work\tam18\inputs\tam11 `
  --baseline tam12=work\tam18\inputs\tam12 --baseline tam13=work\tam18\inputs\tam13 `
  --overrides taming\tam18\overrides\Assets\Scripts\Assembly-CSharp `
  --watch "WRMY/Legal/BuyFullVersionMenu.cs,SleepCutController.cs,TooltipPanel.cs,VoiceReferenceReel.cs,LockerMiniGame/LockerGameManager.cs" `
  --work work\tam18\verify_tam18_work --out-dir taming\tam18\evidence\roslyn
```

Inputs come from branches `origin/agent-59/tam02` (or tam02/tam12 candidate refs),
`origin/agent-38/tam09`, `origin/agent-9/tam10`, `origin/agent-18/tam11`,
`origin/agent-38/tam12` candidate, and `origin/agent-59/tam13` overrides.
