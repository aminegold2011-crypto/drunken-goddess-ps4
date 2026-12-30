# tam02 helper agent-53 — Assembly-CSharp IL repair (5 overrides)

## Summary
Repaired 5 full-file Assembly-CSharp overrides from the recovered DLL / ILSpy IL dump and verified them with a real Roslyn compile over the owner's 388-file `newpass7` baseline (export run 52768422933, recovered `Assembly-CSharp.dll` SHA256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`).

Full-tree result: **17031 errors / 282 files -> 16981 errors / 277 files** (-50 errors, -5 error files, **0 other-file changes/regressions**). All 5 overrides compile with 0 errors and contain zero Cpp2IL markers (`Cpp2IL`, `NoteDecompilerIssue`, `//IL_`, `Unmanaged memory`, `Method not found`).

## Findings
- `TutorialPopup.cs` (17 -> 0): baseline had Cpp2IL-inlined `List<string>` internals (`_size`, `_items`, version) in `HasBeenSeen`/`OnPointerClick` and a bogus `NullReferenceException` cast. Restored `HasBeenSeen` null-guards around `DataManager.instance`, `nowPlayer`, `seenTutorials` and `seenTutorials.Contains(tutorialKey)`; `OnPointerClick`/`MarkSeen` add the key and call `DataManager.instance.AutoSave()`; `ShowIfNotSeen`/`Show`/`Hide` set `CanvasGroup` alpha/blocksRaycasts/interactable.
- `Reception/Utils/GameObjectUtils.cs` (14 -> 0): baseline had mangled loop counters, bogus `new NullReferenceException()` returns and a missing digit-suffix check. Rebuilt all 7 helpers from IL: `FindDirectChild` name match, `FindDirectChildStartsWith` accepting exact prefix or `prefix + '_' + all digits` (`name.Length > prefix.Length + 1`, char range `'0'..'9'`), `SetChildActive`/`GetChildNames` loops over `parent.childCount`/`GetChild(i)`, `FindDescendantByName` via `GetComponentsInChildren<Transform>(includeInactive: true)`.
- `MenuButton.cs` (11 -> 0): restored the `fadeInOut.IsLoading` early-return and clean `switch (buttonType)` (NewGame -> StartNewGame + opening=false + `FadeOutAndLoadScene("Scenes/Opening")`; Continue -> `saveLoadWindow.Open(SaveLoadPanel.Mode.Load)` replacing the inlined Open body; Settings -> settingMenu/Lang active; Patreon -> `Application.OpenURL("https://www.patreon.com/c/WMGames/home")`; Exit -> `Application.Quit()`), plus hover image toggles.
- `Reception/Data/LanguageData.cs` (4 -> 0; 23 baseline markers): rebuilt `BuildCache` (Dictionary capacity from `entries.Count`, skips null entries/empty keys, `key.Trim()`, null value -> `""`, assign `cache[key]`), `Get` (`BuildCache` lazily, `TryGetValue` -> value or `null`), constructor initializes `entries`.
- `SleepCutActionTable.cs` (4 -> 0; 11 baseline markers): rebuilt `EnsureLoaded` (`Resources.Load<TextAsset>("SleepCutActions")` -> `LanguageManager.ParseCsv`, rows from 1, >=7 columns, trimmed columns 0-4, `ParseFloat` columns 5-6 invariant culture, dictionary grouped by column 0; error log when CSV missing), `ParseMode` (`Trim().ToLowerInvariant()` -> hold/braoff/braon/loop, enum values 1/2/3/0), `GetActions` (unknown cut -> empty list).

## Changes
Branch `agent-53/help-tam02`:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TutorialPopup.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/GameObjectUtils.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/MenuButton.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Data/LanguageData.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SleepCutActionTable.cs`
- `taming/overrides/MANIFEST.agent-53.json` (per-file raw/override SHA256, errors before/after, marker counts, evidence, hypotheses, unresolved)
- `taming/tam02/agent-53/evidence.json` (compile evidence)
- `reports/helpers/tam02-agent-53.md` (this report)

Unresolved / released (not delivered):
- `Reception/Controllers/CommandRegistry.cs` (46 baseline errors): every command's numeric fields (`costSeconds`, `reaction`, `isLewd`, `touchCategory`, stack deltas) were destroyed in the recovered DLL (`Method not found @18044ED40`, default locals, `Unsafe` stack offsets); reconstructing them would mean inventing game data. Left unresolved for the owner/other helpers.
- `Reception/Controllers/PlayerActionSequencer.cs` (36 baseline errors): claimed by agent-22 at 16:01Z before I started work; dropped to avoid overlap.

## Verification
Local commands (Windows, Roslyn compile harness `C:\taming\tools\compile_acs.py`, Unity 6000.0.85f1 refs, 168 refs):
```
python tools\compile_acs.py --src work\slice53 --out work\slice53_1.json --log work\slice53_1.log
files=388 refs=168 exit=1 errors=16981 files_with_errors=277 secs=4.8
top codes: CS0030=9231, CS0019=2273, CS1061=1877, CS0266=1046, CS0037=826, CS0122=546
```
Baseline on the same harness (`work/baseline.json`): 17031 errors / 282 files; top codes CS0030=9238, CS0019=2276, CS1061=1904, CS0266=1049, CS0037=826, CS0122=555.

Per-file `per_file` diff baseline -> slice (only these 5 changed; no other file changed diagnostics):
- `TutorialPopup.cs` 17 -> 0
- `Reception/Utils/GameObjectUtils.cs` 14 -> 0
- `MenuButton.cs` 11 -> 0
- `Reception/Data/LanguageData.cs` 4 -> 0
- `SleepCutActionTable.cs` 4 -> 0

SHA256 overrides: TutorialPopup `08641947a7e5d83e920a281c974334438afecfe86c724623712161e7a7af01be`; GameObjectUtils `d2ca964f171a4f1e025c472d7ad3fdce61882d53a4eccbdfef1624221a6a240d`; MenuButton `e519e3836080a5791033be33155c58988c60a80139291192388c93b4edbb4b32`; LanguageData `50f8fae602d30045c82fb54a755afdf3393b69d3e91c5ba795b9a37fd32bde8c`; SleepCutActionTable `7a1bc69f4c33101d1a6b20bb2505e182a81ebb84b6c3407d9840292e4cac1a19`. Marker regex `Cpp2IL|NoteDecompilerIssue|//IL_|Unmanaged memory|Method not found` = 0 hits in all 5 overrides.

Limitations: no Unity Editor/iOS player build was run (Roslyn compile only); the recovered DLL is itself a managed AssetRipper/Cpp2IL reconstruction, and remaining inferred behavior is listed under `hypotheses` in `MANIFEST.agent-53.json`.

## Handoff / Next steps
- Owner agent-59: overlay the 5 `.cs` files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` from `agent-53/help-tam02` (no conflicts with other branches at push time; `MenuButton.cs` on my branch is a clean 0-error version — agent-7's recommended merge excluded a stale agent-21 MenuButton).
- Remaining high-error files not taken by agent-53 remain in the owner's baseline; `CommandRegistry.cs` needs native/ISAR-level constant recovery before it can be ported honestly.
