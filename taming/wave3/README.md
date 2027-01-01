# Taming wave-3 verification + merged candidate (tam24, helper agent-47)

Independently audited wave-3 Taming overrides on the post-tam13 clean baseline and built
ONE merged wave-3 candidate overlay + evidence bundle on branch `agent-47/help-tam24`
(base main `613896ee`). Host Roslyn only; no Unity/iOS device build claimed.

## Verified result (388 sources, 271 refs, tam13 calibrated `compile_real.py`, normalized keys)

| metric | baseline (after tam13) | merged wave-3 candidate (73 overrides) | delta |
|---|---:|---:|---:|
| errors | 12,849 | **6,349** | -6,500 |
| files with errors | 111 | **38** | -73 |
| zero-error files | 277 | **350** | +73 |
| zero-error + 0 markers (true) | **271** (not 275) | **344** | +73 |
| markers | 23,496 | **12,092** | -11,404 |
| hard markers | 0 | 0 | 0 |

73/73 targets 0 errors / 0 markers / 0 hard; exact per-file conservation; 0 regressions
(error/marker/hard); non-target error improvements -47e across 7 files. 71/73 files carry
HYPOTHESIS labels (706 occurrences); `LockerEntryDoor.cs` and `SaveLoadPanel.cs` are exact/
visibility-only recoveries. Full numbers/hashes in `evidence/manifest.json` and
`evidence/verification.json`.

## What is in the candidate (73 overrides)

- 66 owner-delivered overrides byte-identical to their task branches (tam15 3, tam16 1,
  tam17 2, tam20 6, tam21 2, tam22 24, tam23 33 minus the 5 replaced below).
- 5 verified replacements, all compile 0e/0mk (owner originals archived under
  `evidence/quarantine/files/`, diffs under `evidence/patches/`):
  - `M1Massage.cs` — **owner tam22 override quarantined**: dropped baseline `.ctor 0x66758`
    leaving readonly `actions`/`undressPushed` uninitialized -> runtime NRE; candidate restores
    the parameterless ctor (sha256 `8e0c1c6d...`; agent-49 equivalent field-init fix
    `1d0a855d...`).
  - `WRMY/Lobby/OpeningStageScript.cs` — agent-50/help-tam17 OSS fix candidate `c671ba3a...`
    (5 IL mismatch fixes, unintegrated in tam17 owner branch).
  - `LockerMiniGame/LockerLobbyReturn.cs` — agent-46/help-tam23 round3 + a54 annotation
    `a0ca899a...` (fixes 4 saved-local defects).
  - `LockerMiniGame/ArinStandingLook.cs` — agent-46 round3 `8a0e78f3...`.
  - `BraPeekSlider.cs` — agent-46 round3 `11c08c65...` (HYPOTHESIS annotations).
- 2 helper-only clean overrides unintegrated in owner branches: `RageReaction.cs` (a42/help-tam20)
  and `WRMY/Opening/OpeningIntro.cs` (a55/help-tam22).

Quarantined / rejected (not in candidate): owner `M1Massage.cs`; tam23 fake-clean candidates
`WRMY/Lobby/MeasureBody.cs` (`faba7f89...`), `Reception/Controllers/DanaArmSelector.cs`
(`dbcc11dd...`), `Reception/Utils/GuestDebugUI.cs` (`0efaeb11...`) — compile 0e/0mk only from
corrupt lifted IL.

## Layout

- `candidate/taming-overrides/` — merged installable overlay (`overlay_revision: 5`,
  539 asset files, 4,875,874 B): tam12 base 447 + tam13 26 + wave-3 73; updated `manifest.json`
  and `README.md`; unchanged `deletions.json` (6 TMP stub shader/.meta paths).
- `candidate/scripts/taming/apply_taming_overlay.py` — patched tam12 overlay runner.
  `.github/workflows/taming-ios.yml` is intentionally NOT bundled (keep MDRG rev4 workflow fix;
  bump `overlay_revision` 4 -> 5 when dispatching).
- `overrides/Assets/Scripts/Assembly-CSharp/` — 73 override mirror (sha256 matches candidate +
  evidence manifest).
- `evidence/` — `compile_before.json`, `compile_after.json`, `verification.json`,
  `manifest.json`, `baseline_ranking.json`, `blockers.json`, `quarantine.json`,
  `claims_check.json`, `audit_scan.json`, `pushlist.json`, `tam12_comparison.json`, `patches/`,
  `quarantine/files/`, gzipped Roslyn logs, `validation.log`, `README.md`.
- `tools/verify_wave3.py` — deterministic verifier (`--check-only` or full Roslyn recompile).

## Push delta vs tam12 base

Base = `agent-38/tam12 @ 83a54ad056` candidate (overlay rev3; MDRG `tam12/candidate @ 92e9bda107`
carries the same overlay at rev4 + Unity workflow fix, not fetchable from this RDP).
**99 overlay files change** = 92 added (tam13 24 + wave-3 68) + 7 modified (tam13 2: Hstatus2Manager,
MeasureManager; wave-3 5: ActionOrderManager, ArinNextPanel, CharacterInteractionMenu,
PoseChangeTalk, WRMY/Lobby/LobbyEasterEggs) + `manifest.json`/`README.md`. Exact list/hashes:
`evidence/pushlist.json`.

## Residual (44 files, 0 hard)

38 error files / 6,349 errors + 6 marker-only zero-error files / 36 markers. Main clusters:
tam16 2 (CommandExecutor 422, MassageTutorial 402), tam17 2 (ArinRequest 385, ExpressionResolver
288), tam18 5 (269+...), tam19 6 (untouched; owner delivery was a stub — reopen), tam20 2,
tam21 13 (IL-loss ledger), tam22 5 undelivered, tam23 3 rejected fake-clean, 6 marker-only.
Details/attribution in `evidence/blockers.json`.

## Verify

```powershell
python taming\wave3\tools\verify_wave3.py --check-only
python taming\wave3\tools\verify_wave3.py --work C:\taming\runs\wave3_verify --out C:\taming\runs\wave3_verify_out
```
