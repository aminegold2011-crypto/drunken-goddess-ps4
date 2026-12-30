# tam02 — Helper report (agent-55): LockerEntryDoor.cs IL reconstruction

## Summary

Delivered one full-file, IL-reconstructed override for `LockerMiniGame/LockerEntryDoor.cs` under `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerEntryDoor.cs`, plus `taming/overrides/MANIFEST.agent-55.json` and `taming/tam02/agent-55/compile_evidence.json`.

The file had **13 errors and 19 Cpp2IL markers**; the override compiles to **0 errors and 0 markers** on both the raw `newpass7` baseline and the owner checkpoint-3 integrated tree, with zero diagnostics changes in any other file.

## Findings

- Source of truth: recovered `Assembly-CSharp.dll` sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D` (3,724,800 bytes), ILSpy IL dump of `LockerMiniGame.LockerEntryDoor` (Enter RVA `0x13817c`, OpenLocker RVA `0x138344`, Awake RVA `0x138130`, EnterRoutine MoveNext RVA `0x2128e8`, `<EnterRoutine>b__14_0` RVA `0x13853c`).
- `Awake` binds `Button.onClick.AddListener(Enter)`; `Enter` returns while `_busy` or when `cutscene != null && cutscene.IsOpen` (IL: `_state > State.Hidden`; `LockerCutscene.IsOpen` RVA `0x136fd4` computes the same predicate).
- `OpenLocker` loads `lockerScene` directly / via `FadeInOut.Instance.FadeOutAndLoadScene` when no cutscene is assigned; otherwise the recovered IL performs the exact guarded body of `LockerCutscene.Open()` (RVA `0x137130`: state check, `SetActive(true)`, `StopAllCoroutines`, `StartCoroutine(OpenRoutine d__36)`), so the override calls the public `cutscene.Open()` instead of touching private `_state`/nested iterator types.
- `EnterRoutine`: sets `_busy = true`; if a `PlayerManager` exists, yields `WaitUntilArrived()`; if `dialogueManager` or `DataManager.instance` is missing, clears `_busy` and calls `OpenLocker()`. Otherwise it selects the dialogue file from `PlayerData`:
  - `lockerFoundDay < 0` -> `dialogueFound`
  - `lockerFoundDay >= daysSinceArinArrived` -> `dialogueSameDay`
  - `shopState == 1` -> `dialogueLateGuests`
  - `lockerPlayedDay == daysSinceArinArrived` -> `dialogueDoneToday`
  - `shopState != 0` -> `dialogueDoneToday`
  - `receptionPlayedToday` -> `dialogueDoneToday`
  - `ArinLobbyFlow.IsCalledToday` -> `lockerPlayCount != 0 ? dialogueStart : dialogueStartFirst`; `after = OpenLocker`, except alone days (`currentDay % 4 == 1`, matching `LockerFlow.IsAloneDay` and `LobbyLockerDoors`) where `after` sets `_busy = true` and calls `Talk(dialogueAloneToday, OpenLocker)`
  - otherwise -> `dialogueLobbyWait`
- Cpp2IL unmanaged-load offsets were decoded against `PlayerData` declaration order: `DataManager.nowPlayer` at `UnityEngine.Object+0x28`; `currentDay +0x20`, `daysSinceArinArrived +0x24`, `_shopState +0x54`, `receptionPlayedToday +0x110`, `lockerFoundDay +0x150`, `lockerPlayCount +0x154`, `lockerPlayedDay +0x158`.
- `Talk` clears `OnDialogueLineStart`, sets `OnDialogueEnd` to clear `_busy` and invoke `after`, then calls `ShowDialogue(file)`. The recovered IL's broken `Delegate.invoke_impl/method/method_code` indirect-jump placeholder was restored to `if (after != null) after();`.
- Direct `nowPlayer._shopState` access is private on raw `newpass7`; the override uses the public `shopState` getter (returns `_shopState`, no side effects), which compiles on both raw newpass7 and the owner cp3 tree where `_shopState` was widened to public.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerEntryDoor.cs` (5,573 bytes, sha256 `63541369465dc224033a2023bca190e4f9ea8b00d305770f162bf829caa5aa33`, 0 markers).
- Added `taming/overrides/MANIFEST.agent-55.json`.
- Added `taming/tam02/agent-55/compile_evidence.json`.
- Added this report.
- No other files touched; no overlap with pushed branches or chat claims (claim posted to `#tam02` at 16:21Z; file was absent from all fetched `agent-*/help-tam02` branches and `origin/agent-59/tam02`).

## Verification

Harness: `python C:\taming\tools\compile_acs.py --src <tree> --out <json> --log <log> --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies` (388 `.cs`, 168 refs, Roslyn csc 10.0.405.0, Unity 6000.0.85f1 refs).

- Raw `C:\taming\newpass7`: **17,031 errors / 282 files** -> with override (`test55b`): **17,018 errors / 281 files** (`-13`, `-1` file). Only changed file: `LockerMiniGame/LockerEntryDoor.cs` 13 -> 0 (`CS0122=6, CS1061=3, CS0019=3, CS0030=1`). No diagnostics mention the override file.
- Owner cp3 integrated tree (`C:\taming\work\integ`): **16,858 errors / 271 files** -> with override (`test55`): **16,845 errors / 270 files** (`-13`, `-1` file). Only changed file: `LockerMiniGame/LockerEntryDoor.cs` 13 -> 0; 0 regressions elsewhere.
- Marker check on delivered file: `NoteDecompilerIssue`, `Error decompiling`, `//IL_`, `Unmanaged memory`, `Method not found`, `Cpp2ILHelpers` all absent (0 matches); 0 compiler diagnostics for target.

## Handoff / Next steps

- Merge `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerEntryDoor.cs` from `agent-55/help-tam02`; manifest/evidence are in the same branch for audit only.
- No unresolved items in this slice. Confidence: control flow, dialogue literals and field semantics are IL-pinned; `IsOpen`/`Open()`/`shopState` are public-API equivalents of the original direct private accesses, and alone-day modulo arithmetic matches the recovered IL sequence.
