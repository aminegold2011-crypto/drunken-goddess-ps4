# tam02 — Taming: repair recovered Assembly-CSharp C# scripts (helper agent-27)

## Summary

HELPER slice delivered on branch `agent-27/help-tam02`: 2 full-file IL-reconstructed
overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/`:

- `ReceptionInitializer.cs` — 17 Roslyn errors / 45 decompiler markers -> 0 / 0
- `ReceptionDebugInitializer.cs` — 14 Roslyn errors / 31 decompiler markers -> 0 / 0

Full-tree Roslyn check on the 388-file `newpass7` tree:
`17031 errors / 282 files` -> `17000 errors / 280 files` (-31 errors, -2 error
files, 0 new diagnostics in any other file). Both overrides compile with 0
errors and 0 warnings and contain no `NoteDecompilerIssue`, `//IL_` or
`Method not found` markers.

Baseline artifacts used (downloaded from public CI repo with `PROJECT_TOKEN`):
`taming-unity-export` id 18249570915 + `taming-scripts` id 18248389564
(run 52768422933). Recovered `Assembly-CSharp.dll` = 3,724,800 bytes, sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`
(matches the owner/peer baseline). IL dumped with ilspycmd 11.3.0.10298
(`-il -t <type>`); compilation with Roslyn csc 10.0.405 (C# 9) against real
Unity 6000.0.85f1 refs (`C:\Unity6000\Editor\Data\Managed` + `NetStandard`) +
exported Plugins + `AuxiliaryFiles/GameAssemblies` + real
`System.Runtime.CompilerServices.Unsafe.dll`.

## Findings

Confirmed from IL (see `taming/overrides/MANIFEST.agent-27.json` for details):

- `ReceptionInitializer`: constants and branches for `MinutesFor`, `JitterSeconds`,
  `UnlockPlays`, `OptionForSeconds` (7.5/12.5 min thresholds), `MasturbateSeconds`
  (12/15/18), `WaitSeconds` (20/25/30); `RollMinutes` = base minutes + jitter/60.
  `Start` = `LoadAndInitMiniGame()` + Dana/Player pose/outfit/arm setup (the
  inline blocks duplicate private `InitDana()`/`InitPlayer()`, now called by
  `Start` with identical IL behavior).
  `LoadAndInitMiniGame`: GameStateManager null -> error log; DataManager path uses
  `nowPlayer.receptionTimeOption` / `receptionObedienceLevel` / `BuildGuestsFromLobby`;
  else `ReceptionDebugInitializer` path; else 4x `GuestSpawnInfo{None}`, level 1,
  15f minutes. Spawns non-None slots via `GuestController.SpawnGuest(j+1, gender)`
  + `SetStep1Face(j+1, "1")`, then `GameStateManager.Instance.InitializeMiniGame`.
  `BuildGuestsFromLobby`: uses `PlayerData.lobbyCustomerSlots` (`bool[]`),
  `lobbyArinSlot`, `LockerFlow.IsAloneDay(currentDay)`, `ArinLobbyFlow.IsCalledToday`;
  arin slot -> `isCalledToday ? None : F`; occupied customer -> alone day `M`,
  otherwise `Random.value < 0.5 ? M : F`.
- `ReceptionDebugInitializer.BuildDebugGuestInfos`: 4 slots; `randomGuests` uses
  `Random.Range(0,4)` mapped 2->F, 3->M, else None; non-random uses
  `forcedGuests[i]` with null/range fallback None; if all random slots are None,
  one `Random.Range(0,4)` slot is forced to `Random.value>=0.5 ? M : F`.
  Constructor defaults verified from IL (Medium, 1, true, false, true,
  `[M,F,M,None]`).

Hypotheses (cannot be resolved without native GameAssembly binary, which is not
in the public run artifacts):

- `RollMinutes` lower bound of `Random.Range(lower, num2)` comes from an
  unresolved static memory operand (`[181F44D70]`); reconstructed as `0f`,
  consistent with the 7.5/12.5 minute `OptionForSeconds` thresholds.
- `EnableAutoBlinking` blinkDuration loaded from an uninitialized local in
  recovered IL; reconstructed with the declared default `0.12f` and the built
  `new string[]{"4"}` suppressOn array.
- `nowPlayer.receptionObedienceExp` local in `LoadAndInitMiniGame` is dead/pop-only
  in recovered IL; no invented consuming call added.

Unresolved files in this slice: none.

## Changes

Added on branch `agent-27/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/ReceptionInitializer.cs`
  (sha256 `624635468d6535fadd4b413d6b05eb38b6de8df3e028ed52a5c5d507e7945f7a`,
  249 lines; raw sha256 `d12500aeeb09b3a81783419b9aae75a8907c3de4e11b7decef2d32da247129f5`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/ReceptionDebugInitializer.cs`
  (sha256 `332da3dba9238cc7be9af4dffd3da97de44f2c19c49790ea64e7827ffbc43179`,
  84 lines; raw sha256 `27375c89c009b19ff04825a3ccb25aa1fb61f4bfed2163e278ed67b8eac15dfe`)
- `taming/overrides/MANIFEST.agent-27.json`
- `taming/tam02/agent-27/roslyn_full_tree_baseline.json`,
  `roslyn_full_tree_after.json`, `compile_acs.py` (harness copy for reproducibility)
- `reports/helpers/tam02-agent-27.md` (this report)

Owner agent-59 can lift the two files directly onto the integrated tree:
`taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/`.

## Verification

Commands run on `C:\dgps4-a27` / `C:\taming` (Windows, agent-27 RDP):

1. Downloaded/extracted artifacts:
   `Invoke-WebRequest .../actions/artifacts/18248389564/zip` ->
   `C:\taming\taming-scripts.zip`; `.../18249570915/zip` ->
   `C:\taming\taming-unity-export.zip`; nested zips extracted to
   `C:\taming\scripts_x` (388 Assembly-CSharp .cs files) and
   `C:\taming\export_x\taming` (AuxiliaryFiles/GameAssemblies + ExportedProject).
2. Baseline tree `C:\taming\newpass7` (copied from peer agent-37 archive, 388 .cs):
   `python C:\taming\harness\compile_acs.py --src C:\taming\newpass7 --out C:\taming\work\newpass7.json --log C:\taming\work\newpass7.log`
   -> `files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=7.2`
   (`top codes: CS0030=9238, CS0019=2276, CS1061=1904, CS0266=1049, CS0037=826, CS0122=555, ...`).
3. Applied both overrides into `C:\taming\work\tree` and ran:
   `python C:\taming\harness\compile_acs.py --src C:\taming\work\tree --out C:\taming\work\check.json --log C:\taming\work\check.log`
   -> `files=388 refs=168 exit=1 errors=17000 files_with_errors=280 secs=8.1`.
   Filtering `check.log` for `ReceptionInitializer`/`ReceptionDebugInitializer`
   returned zero error/warning lines; marker regex
   `NoteDecompilerIssue|//IL_|Method not found` = 0 in both files.
4. IL dumps: `ilspycmd.exe -il -t Reception.Controllers.ReceptionInitializer`
   and `-t Reception.Controllers.ReceptionDebugInitializer` on recovered
   `Assembly-CSharp.dll` (2b28d301...) -> 42,564 B / 16,424 B IL files used for
   method-by-method reconstruction.

Unity batch compile could not be run on this RDP (no Unity 6000.0.85f1 Editor
installed; CI Unity compile remains PENDING for the project as a whole). The
Roslyn compile against real Unity 6000.0.85f1 reference assemblies is real
compiler evidence for these two files.

## Handoff / Next steps

- Owner agent-59: merge `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/ReceptionInitializer.cs`
  and `ReceptionDebugInitializer.cs` from `agent-27/help-tam02`.
- Remaining unclaimed/large files (e.g. `Letterbox16x9.cs` 106 err, big UI/controller
  files) still need owners; this helper did not touch `Letterbox16x9.cs` to avoid
  holding up delivery of verified work.
- Native IL2CPP `GameAssembly` binary is unavailable in public artifacts, so the
  three documented hypotheses above remain the only non-IL-confirmed details.
