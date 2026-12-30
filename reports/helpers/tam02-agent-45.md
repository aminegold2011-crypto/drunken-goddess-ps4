# tam02 — agent-45 helper report: clean IL-reconstructed overrides (ArinIdleTalk, SoundManager, StrainResolver, ArinHonorific)

## Summary

HELPER final delivery on branch `agent-45/help-tam02` for `tam02` (Taming Massage Parlor Assembly-CSharp IL recompile). This supersedes the earlier partial WIP delivery (commit `c90b98eb`), which was rejected for marker-laden overrides.

I replaced the rejected marker-laden `ArinIdleTalk.cs` with a clean IL-reconstructed iterator implementation, withdrew the marker-laden `Reception/Controllers/OrderMenuBuilder.cs` override as unresolved, and added two additional clean zero-error/zero-marker overrides (`SoundManager.cs`, `Reception/Controllers/StrainResolver.cs`). `ArinHonorific.cs` was already clean and identical to the owner's final pass5 tree.

Verification against the owner's final pass5 integrated tree (`agent-59/tam02` @ `39551715`, 388 sources, 240 refs):

| Tree | Errors | Files with errors | Zero-error | Zero-error & zero-marker |
|---|---:|---:|---:|---:|
| Owner pass5 baseline | 13,936 | 139 | 249 | 226 |
| + agent-45 overrides | **13,918** | **136** | **252** | **229** |
| Delta | **-18** | **-3** | **+3** | **+3** |

All four delivered override files compile with **0 Roslyn errors and 0 decompiler markers** (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, `Dummy class`, `throw null`, `new NullReferenceException`). This is a host Roslyn result; Unity Editor 6000.0.85f1 batch import/compile remains PENDING.

## Findings

- **Recovered IL source:** `Assembly-CSharp.dll` (3,724,800 bytes, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`), Cpp2IL 1.0.11 export plus ILSpy 11.3.0.10298 IL dumps (`ilspycmd -il -t <type> C:\taming\dl\Assembly-CSharp.dll`).
- **`ArinIdleTalk.cs` (5 errors / 34 markers -> 0 / 0):** Replaced the Cpp2IL iterator state-machine `<TalkRoutine>d__6` with a native C# `IEnumerator TalkRoutine(int stage, bool countNag)` coroutine. Stage mapping `0 -> idle_1st`, `1 -> idle_2nd`, `2 -> idle_3rd`, default `-> idle_4th`; `nagCount` increments when `countNag`; `RageReaction.ShowArinText/WaitLine/ClearLines` guarded by `rage != null`; `talking` reset at end; `CanTalk()` guard order preserved (MassageStateManager session-over/relaxation, ActionOrderManager.IsConfirming, SRouteMassage.IsOn, SMMassage.IsActive, RageReaction.IsPlaying/IsUILocked, SleepCutController.IsOpen, ArinRequest.IsBusy, MassageTutorial.IsRunning, `FindFirstObjectByType<UIManager>()`/IsChangingPose). Confidence: high.
- **`SoundManager.cs` (2 errors / 18 markers -> 0 / 0):** Recovered IL (`C:\taming\SoundManager.il`, 791 lines). The five unresolved calls to `@181B31120` immediately preceding `AudioSource.Play()` are `AudioSource.set_clip(AudioClip)`: the same missing target appears in `Reception/Utils/DanaVoiceManager.cs` at the `loopSrc.clip != obj` branch before `loopSrc.Play()`, identifying the shared setter. Clip selection: `PlayBGM(int)` uses `bgmClips[index]` after `0 <= index < Length`; `PlayBGM(AudioClip)` assigns the argument; `PlaySE(int)` uses `seClips[index]`; `PlayComputerBGM()` is guarded by `bgmClips.Length > 7` and selects index 7; `PlayLobbyBGM()` uses `(nowPlayer._shopState == 2) ? 1 : 2`, cross-checked against `MapManager.cs:909`. `Update()` ducking was reconstructed as `Mathf.MoveTowards(duck, target, Time.unscaledDeltaTime * speed)` with `target/speed` `0.5f / 3.3333333f` while `Voice != null && Voice.isPlaying`, otherwise `1f / 1.25f`, matching IL constants and the compare/branch shape. `Start()` reads `BGM`/`SE`/`Voice` PlayerPrefs defaults `0.5f`; `OnConfirmButtonClick()` writes `BGM=bgmVolume`, `SE=SE.volume`, `Voice=Voice.volume` and calls `PlayerPrefs.Save()`. Confidence: high (setter identity inferred from shared missing-target cross-reference).
- **`Reception/Controllers/StrainResolver.cs` (11 errors / 38 markers -> 0 / 0):** Recovered IL (`C:\taming\StrainResolver.il`, 512 lines). Both methods compute distance as `threshold.strainTier - currentTier` (in `TryStrain` the 64-bit packed struct load of `refuseTier`/`strainTier` is shifted right by 32; `GetSuccessProbability` loads `strainTier` directly). Chance table from IL constants and branch ordering: distance `<= 0 -> 0.5f`, `1 -> 0.25f`, `2 -> 0.1f`, else `0.05f`. Roll predicate is `Random.value < chance` (recovered from the IL equality/negation sequence `!(chance < value) && !(chance == value)`); exact log format `"[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}"`; calls `ReceptionSfxManager.Instance.MarkStrainSuccess()` only when success and `Instance != null`. Confidence: high for chance table/logging; medium-high for the `<= 0` boundary on negative distances (normal callers pass `currentTier <= strainTier`; behavior is identical for distance 0, 1, 2, >2).
- **`ArinHonorific.cs` (already 0 / 0 in owner pass5):** Clean Hangul batchim reconstruction kept unchanged; sha256 matches the owner final tree exactly (`f84a8a36...`).
- **`Reception/Controllers/OrderMenuBuilder.cs` withdrawn (unresolved):** The old override (13,510 bytes, sha256 `06acf17a...`, 29 markers) compiled only by retaining placeholders and has been removed from the branch. Three methods are indirect jump tables whose targets are absent from local artifacts: `AddPoseTransitions` (`C:\taming\OrderMenuBuilder.il:1873,1880`, table offset `0x47FBE4`), `AddIfAllowed` (`:1938,1945`, offset `0x47F69C`), `IsPoseAllowed` (`:2047,2054`, offset `0x4803A8`). ILSpy emits `Indirect jump: ... (should have been resolved before IL gen)`; target entries are not in the recovered `Assembly-CSharp.dll`/Cpp2IL export. No native `GameAssembly.dll` was present in the inspected exported artifacts (`outer.zip` contains only logs plus `taming-scripts.zip`/`taming-unity-export.zip`); the Windows source workflow parts are encrypted and require the unavailable `TAMING_SOURCE_KEY`. Do not ship a guess or placeholder for this file.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinIdleTalk.cs` — replaced with clean iterator rewrite (2,571 bytes, sha256 `58f436108b1da5d4ab1e30f1b39412bd12eda573236ac84bec997d57a7f2fdac`).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinHonorific.cs` — clean override retained (2,868 bytes, sha256 `f84a8a36de6cf84eea439d3de508087397bb450260627ff9f9dc4c203a4a26b3`), identical to owner pass5.
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SoundManager.cs` — new clean override (2,285 bytes, sha256 `c9a146dc5d66c03e76c3ff3fc672c8de389973a283b94cee354ad0fd3f521f8a`).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/StrainResolver.cs` — new clean override (1,081 bytes, sha256 `362e40316555951f7f9874fe99a334cc17b1ff4c0efd57e4581d13a0f5f4dd3c`).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/OrderMenuBuilder.cs` — deleted from branch (unresolved jump tables; raw file remains in owner tree).
- `taming/overrides/MANIFEST.agent-45.json` — rewritten as `status: final` with verified hashes/bytes/stats, owner pass5 baseline, overlay result, and withdrawn-file blocker.
- `reports/helpers/tam02-agent-45.md` — this report.

No original game files, DLLs, binaries, media, or tokens were committed.

## Verification

Commands run from `C:\dgps4-a45`:

```powershell
# Owner pass5 integrated tree baseline (copied from owner final tree; 388 sources, 240 refs)
python C:\taming\owner_tools\compile_real.py --src C:\taming\integ_check\Assembly-CSharp --log C:\taming\integ_check.log --json C:\taming\integ_check.json --refs C:\taming\refs_final --real-unsafe C:\taming\unityrefs\System.Runtime.CompilerServices.Unsafe.dll

# Overlay verification: owner pass5 tree + repo clean overrides (ArinIdleTalk, ArinHonorific, SoundManager, StrainResolver)
python C:\taming\owner_tools\compile_real.py --src C:\taming\a45_check\Assembly-CSharp --log C:\taming\a45_check.log --json C:\taming\a45_check.json --refs C:\taming\refs_final --real-unsafe C:\taming\unityrefs\System.Runtime.CompilerServices.Unsafe.dll
```

Results:

- Owner pass5 baseline (`integ_check.json`): `13936 errors / 139 files with errors / 249 zero-error / 226 zero-error-zero-marker`.
- Agent-45 overlay (`a45_check.json`): `13918 errors / 136 files with errors / 252 zero-error / 229 zero-error-zero-marker`.
- Tree diff `integ_check` vs `a45_check` (388 `.cs` files): only `ArinIdleTalk.cs`, `SoundManager.cs`, `Reception/Controllers/StrainResolver.cs` differ; `ArinHonorific.cs` is byte-identical. `C:\taming\a45_check` copies match the branch override sha256 values above.
- Per-file results in `a45_check.json` (`per_file_errors` / `per_file_markers`): `ArinIdleTalk.cs` 0/0, `ArinHonorific.cs` 0/0, `SoundManager.cs` 0/0, `Reception/Controllers/StrainResolver.cs` 0/0. `Reception/Controllers/OrderMenuBuilder.cs` remains raw at 3 errors / 29 markers and is not shipped as an override.
- File-level stats vs raw export: `ArinIdleTalk.cs` raw 8,784 B / 34 markers -> override 2,571 B / 0 markers; `SoundManager.cs` raw 4,152 B / 18 markers -> override 2,285 B / 0 markers; `StrainResolver.cs` raw 4,953 B / 38 markers -> override 1,081 B / 0 markers; `ArinHonorific.cs` raw 7,452 B / 28 markers -> override 2,868 B / 0 markers.
- Marker audit on all four branch override files: 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`, `Dummy class`, `throw null`, `new NullReferenceException`.
- `OrderMenuBuilder.il` evidence lines confirm unresolved indirect jump tables at image offsets `0x47FBE4` (`AddPoseTransitions`), `0x47F69C` (`AddIfAllowed`), `0x4803A8` (`IsPoseAllowed`).

## Handoff / Next steps

- **Integrate:** overlay these four overrides onto owner `agent-59/tam02` pass5: `ArinIdleTalk.cs`, `SoundManager.cs`, `Reception/Controllers/StrainResolver.cs` (new clean replacements; `ArinHonorific.cs` is already identical in owner tree). Do **not** apply any `OrderMenuBuilder.cs` override. Expected owner tree result: `13918 errors / 136 files / 252 zero-error / 229 zero-error-zero-marker`.
- **OrderMenuBuilder follow-up:** obtain native `GameAssembly.dll` or a runtime memory dump and resolve the three jump tables at image offsets `0x47FBE4`, `0x47F69C`, `0x4803A8`; implement `AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed` from the resolved targets, then recompile to 0 errors / 0 markers. Until then it remains unresolved at 3 errors / 29 markers.
- **Boundary probe for StrainResolver:** if a native/runtime test later exposes a caller with `currentTier > strainTier`, verify whether the original first chance branch is `distance <= 0` or `distance == 0`; normal `TryStrain` calls from `CommandExecutor` passed `currentTier` in the strained band (`currentTier <= strainTier`), where both are equivalent.
- **Pending gates:** Unity Editor 6000.0.85f1 batch compile/import and runtime/on-device verification remain PENDING; no Unity build or console pass is claimed here.
