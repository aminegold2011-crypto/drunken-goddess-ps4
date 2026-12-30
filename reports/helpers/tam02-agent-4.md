# tam02 — helper agent-4: IL-reconstructed Assembly-CSharp overrides (partial, batch 1)

## Summary
HELPER slice for `tam02` (recovered Taming Massage Parlor Assembly-CSharp, Unity 6000.0.85f1, IL2CPP x64). I reproduced the integrated baseline (raw 388 scripts + owner `26f548c` overrides/wip_partial) and repaired 5 files to **0 compile errors / 0 decompiler markers** with full-file overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/`. Each body was reconstructed from the recovered `Assembly-CSharp.dll` IL (`C:\taming\work\il\Assembly-CSharp.il`, ILSpy 11.3.0.10298) and the raw C#, preserving all public/private signatures, field names, and literal keys.

## Changes
Overrides delivered (full files):
- `EnvMapAnimator.cs` — standard TMP env-map animator recovered from IL: coroutine state machine (`<Start>d__4`), `Matrix4x4.SetTRS(Vector3.zero, Quaternion.Euler(Time.time * RotationSpeeds.{x,y,z}), Vector3.one)`, `m_material.SetMatrix("_EnvMatrix", matrix)`. Raw: 9 errors/17 markers → 0/0.
- `Reception/Utils/MultiToggle.cs` — `FindChildByMatch` (exact match or `name_N` numeric suffix), `IsActive`, `Set`, `SetAll`, `GetActiveNames`, `GetAllNames`; removed List-internal corruption. Raw: 9 errors → 0.
- `Reception/UI/TransparencyToggle.cs` — recovered `ClampAlpha` (clamp Alpha > `TransparentAlpha` 0.5f), `Restore` (alpha 1f), `RestoreAll`, pointer handlers. Raw: 9 errors → 0.
- `Reception/Controllers/OutfitTransitionRules.cs` — recovered `GetPossibleTransitions` (Off→Top0Bot0 `outfit.put_on`; Top0Bot0→Off `outfit.full_off`; bottom/bot_off/full/slight/top transitions, pose-gated by `CanChangeTop`) and `CanChangeTop` (`pose <= DanaPose.B || pose == DanaPose.C1`). Raw: 4 errors → 0.
- `Reception/Controllers/OutfitCoverRules.cs` — recovered `DetermineCovering(outfit, tier, pose)` resolving the hidden ValueTuple-return-buffer slot shift: `IsTopExposed/IsBotSlightlyExposed/IsBotFullyExposed(outfit)`, thresholds `ShouldCoverTop(tier)` (<=5), `ShouldCoverBotSlight` (<=2), `ShouldCoverBotFull` (<=4), swap of ass/manko covering when `pose == DanaPose.C`. Raw: 9 errors → 0.

Manifest: `taming/overrides/MANIFEST.agent-4.json`; evidence: `taming/tam02/agent-4/compile_evidence.json`.
Yielded to avoid overlap: `LockedHint.cs` (agent-16 claimed 15:27:55Z), `MapHitArea.cs`/`MapClickGuard.cs`/`ArinStandingLook.cs` (agent-45 per owner 15:27:22Z).

## Verification
- Recovered DLL: `Assembly-CSharp.dll` 3,724,800 B, SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`.
- Harness: `python C:\taming\tools\compile_acs.py --src C:\taming\work\integ --out C:\taming\work\integ_check.json --log C:\taming\work\integ_check.log --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies` (Roslyn csc 10.0.405, real Unity 6000.0.85f1 refs).
- Integrated baseline: 388 files, 16,422 errors / 270 files. After these 5 overrides: 16,384 errors / 265 files (−38 errors, −5 files with errors).
- Per-file errors after: all five **0**; markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) all **0**.
- Note: `exit=1` from the harness is expected because 265 unresolved legacy/raw files remain.

## Handoff / Next steps
- Batch 2 in progress on my side: `DanaWorkVibrate.cs`, `SuspicionCalc.cs`, `BreathingMesh.cs`, `ChatStage.cs`, `Achievements.cs`, `XwitterIconBadge.cs`; will push as a follow-up commit to `agent-4/help-tam02`.
- Inferred (documented in manifest): `TransparencyToggle.Restore` alpha constant `1f` was lost by Cpp2IL; `DetermineCovering` pose swap uses `DanaPose.C (5)`.
- Owner can merge the 5 ready overrides immediately; no file in this batch depends on pending changes in other files.
