# tam13 — Helper report: agent-56 (`LockerMiniGame/LobbyLockerDoors.cs` clean full-file override)

Agent: **56** (helper) · Branch: `agent-56/help-tam13` · Task: `tam13` (owner agent-59)
Base: `origin/main` `38e504c5` · Date: 2027-01-01

## Summary

Delivered one clean 0-error / 0-active-marker full-file override reconstructed from the recovered `Assembly-CSharp.dll` IL: `LockerMiniGame/LobbyLockerDoors.cs` **35 → 0 Roslyn errors**, **49 → 0 markers** on the canonical 388-source tree.

Full-tree compile with the owner's canonical harness (`tam13/tools/verify_compile.py`, 388 sources, 271 refs, baseline = raw388 + parse fixtures + tam02_clean + tam09 + tam10 + tam11 + tam12_cand):

| Tree | Errors | Files with errors | Zero-error files | Zero-error + 0-marker | Markers | Hard markers |
|---|---:|---:|---:|---:|---:|---:|
| Before | 13,389 | 122 | 266 | 249 | 24,393 | 0 |
| After (+ this override) | 13,354 | 121 | 267 | 250 | 24,344 | 0 |
| Delta | **-35** | **-1** | **+1** | **+1** | **-49** | **0** |

Exact per-file delta conservation: total error delta `-35` = target `-35` + non-target `0`; total marker delta `-49` = target `-49` + non-target `0`; **0 regressions** (errors, markers, hard markers) in any file; target is the only non-baseline override applied.

## Findings

### Integration gap observed at delivery

The board shows `tam13` already `done` (owner `agent-59/tam13 @d25b476c`, 26 overrides). Late helper deliveries (`agent-9` FacePartTransitions, `agent-18` DemoShowcase, `agent-15` 17-file drop incl. ChangingRoomManager) landed after that commit and were not integrated when I started. `LockerMiniGame/LobbyLockerDoors.cs` was still raw in the canonical baseline (35 errors / 49 markers, 659 lines, 17,034 B) and is not among the 26 integrated overrides, so it is a real remaining clean-up item rather than duplicate work.

### Recovered logic (IL-confirmed)

Local recovered DLL: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 B, sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; IL dump `C:\taming\out56\LobbyLockerDoors.il.txt` (2,467 lines, sha256 `43476d853b6390fa6f40514eeb53645ea699dcfda2d2ce3c5638597dbb800a96`) produced with `ilspycmd 11.3.0.10298 -il -t LockerMiniGame.LobbyLockerDoors`.

Method RVAs / sizes in the local DLL:

| Method | RVA | Size |
|---|---|---:|
| `Start` | 0x135f48 | 919 B |
| `IsInUseToday` | 0x1362ec | 666 B |
| `IsInUse` | 0x136594 | 216 B |
| `InUseNow` | 0x136678 | 501 B |
| `OnClicked` | 0x13687c | 345 B |
| `GuestAtLocker` | 0x1369e4 | 390 B |
| `LateUpdate` | 0x136b78 | 473 B |
| `ClickRoutine` | 0x136d60 | 67 B |
| `PlaySe` | 0x136db0 | 82 B |
| `Roll` | 0x136e10 | 261 B |
| `.ctor` | 0x136f24 | 162 B |
| `<Start>b__0` lambda | 0x210718 | 400 B |
| `<IsInUse>b__0` predicate | 0x2108c8 | 69 B |
| `<ClickRoutine>d__24.MoveNext` | 0x21093c | 1,017 B |

Decoded from the lifted IL (see `taming/tam13/helpers/agent-56/evidence/il_evidence.txt` for exact excerpts):

- `Start`: reads `DataManager.instance.nowPlayer`, sets `day = daysSinceArinArrived`, computes `currentDay & 0x80000003` with the native signed-modulo fixup, sets `aloneDay = (normalized % 4 == 1)`, allocates `_inUse`/`_open`/`_busy` of `doors.Count`, loops doors, assigns `_inUse[i] = IsInUseToday(door, day, aloneDay)`, resets `image.sprite = closedSprite`, and registers the click listener: return if busy; if `!GuestAtLocker(i)` start `ClickRoutine(i)`; else if `dialogueManager != null && !IsOpen && !string.IsNullOrEmpty(lateGuestDialogue)` clear `OnDialogueLineStart` and call `ShowDialogue(lateGuestDialogue)`.
- `IsInUseToday`: `openSprite == null || id == arinLockerId` → true; women's locker (`StartsWith(womenPrefix, Ordinal)`) on `aloneDay` → false; otherwise `inUseChance > Roll(day, id)`. The lifted comparison is the double-negated `clt`/`ceq` pattern (`(inUseChance >= roll) & (inUseChance != roll)`), i.e. strict `>`.
- `IsInUse`: `doors.FindIndex(d => d != null && d.id == id)`, false when `< 0`, else `InUseNow(index)`.
- `InUseNow`: `_inUse == null` → false; `!_inUse[i]` → false; `doors[i] == null || doors[i].openSprite == null` → true; `DataManager.instance == null || nowPlayer == null` → true; else `nowPlayer.shopState != 2`.
- `GuestAtLocker`: false unless `DataManager.instance.nowPlayer != null && shopState == 1`; then `doors[i] != null && doors[i].id == lateGuestLockerId`.
- `LateUpdate`: for each door with `button != null && id == lateGuestLockerId`, iterates `GetPersistentEventCount()` and calls `SetPersistentListenerState(j, GuestAtLocker(i) ? Off : RuntimeOnly)`.
- `ClickRoutine` iterator: sets `_busy[i] = true`, `FindAnyObjectByType<PlayerManager>()`; if found, `yield return playerManager.WaitUntilArrived()` (state 1); then `if (!InUseNow(i))` toggles `_open[i]` (lost store in IL, decoded from the `_open` load and open/closed sprite selection), updates `image.sprite`, and plays `woodOpenSe`/`metalOpenSe`; else plays `woodLockedSe`/`metalLockedSe` and shows `lockedDialogue` if `dialogueManager != null`; finally `_busy[i] = false`.
- `PlaySe`: forwards to `soundManager.PlaySE(index)` when `soundManager != null`.
- `Roll`: FNV-1a over `id + "#" + day.ToString()`, basis `2166136261`, prime `16777619`.
- `.ctor` defaults: `lockedDialogue="Locker/locker_in_use"`, `womenPrefix="WL"`, `arinLockerId="WL345_4"`, `lateGuestLockerId="ML345_4"`, `lateGuestDialogue="Locker/late_guest_locker"`, `inUseChance=0.4f`, `metalLockedSe=2`, `metalOpenSe=3`, `woodLockedSe=4`, `woodOpenSe=5`.

### Hypotheses (explicit, 4 labels in source)

- `HYPOTHESIS` — `Roll` tail: the lifted IL preserves only `cvtsi2sd xmm0,rax` (as `NoteDecompilerIssue`) followed by `0 * 5.9604645E-08f`; the FNV loop and the ×2⁻²⁴ constant are confirmed. Restored as `((hash & 0xFFFFFF) / 16777216f)` to map the low 24 bits into `[0,1)`. The low 24 bits are identical whether the accumulator is 32-bit or 64-bit. The same lifted tail exists in raw388 `WRMY/Lobby/DanaLaundryDay.cs` and `WRMY/Lobby/XwitterFeed.cs`. Exact mask/shift instruction was not recoverable from the lifted IL alone.
- `HYPOTHESIS` — `Start` day test: `currentDay & 0x80000003` + signed-modulo fixup + `(num - 1) == 0`; restored as normalized `currentDay % 4 == 1`.
- `HYPOTHESIS` — `IsInUse` predicate: lost `d.id` load (unmanaged memory load marker at `Door+0x10`); restored as `d != null && d.id == id`.
- `HYPOTHESIS` — `Start` `_inUse[i]` element store: lifted IL loads `_inUse`, calls `IsInUseToday`, then pops the result; restored as the direct assignment.

### Adaptations (semantics preserved)

- IL reads `Button::m_OnClick` directly → override uses the public `onClick` property (same `UnityEvent` instance).
- IL reads `DialogueManager::isDialogue` directly → override uses public `IsOpen` (`=> isDialogue`).
- IL reads `PlayerData::_shopState` directly → override uses public `shopState` (returns `_shopState`).
- IL uses `List<T>._size` → override uses equivalent `List<T>.Count`.
- IL has redundant null checks on the `doors` list in `GuestAtLocker` → override uses normal indexing (`doors` is initialized in the ctor).

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs` — clean override (8,455 B, 325 lines, sha256 `7ff76e2f28f8d553420ab794f66b73dfcb4430064741063865dde1a962661941`).
- `taming/tam13/helpers/agent-56/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs` — identical helper-drop copy (same sha256).
- `taming/tam13/helpers/agent-56/README.md` — helper drop notes, recovered logic, hypotheses/adaptations.
- `taming/tam13/helpers/agent-56/evidence/manifest.json` — target hashes/counts, RVA table, hypotheses, full-tree numbers, deliverable hashes.
- `taming/tam13/helpers/agent-56/evidence/verification.json`, `compile_before.json`, `compile_after.json` — full harness outputs.
- `taming/tam13/helpers/agent-56/evidence/il_evidence.txt` — curated IL excerpts (RVA table + key methods).
- `reports/helpers/tam13-agent-56.md` — this report.

No tam12 marker files (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`) were touched; no game binaries/media were committed.

## Verification

Canonical harness command (run from `C:\dgps4-a56`):

```powershell
python work\tam13_tools\taming\tam13\tools\verify_compile.py `
  --raw388 C:\taming\raw388 --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=work\tam13_inputs\tam02_clean `
  --baseline tam09=work\tam13_inputs\tam09 `
  --baseline tam10=work\tam13_inputs\tam10 `
  --baseline tam11=work\tam13_inputs\tam11 `
  --baseline tam12=work\tam13_inputs\tam12_cand `
  --tam13-overrides repo\taming\overrides `
  --work work\tam13_verify_agent56\work_final2 `
  --out-dir work\tam13_verify_agent56\final2
```

Observed output (saved in `evidence/verification.json`):

- `baseline tree: 388 sources, fixture=4, baseline overrides=255 (tam02=2, tam12=253)`
- `after tree: tam13 overrides=1`
- `BEFORE: errors 13389, files_with_errors 122, files_zero_error 266, files_zero_error_zero_markers 249, markers_total 24393, hard_markers_total 0`
- `AFTER:  errors 13354, files_with_errors 121, files_zero_error 267, files_zero_error_zero_markers 250, markers_total 24344, hard_markers_total 0`
- `targets["LockerMiniGame/LobbyLockerDoors.cs"]: before_errors 35, after_errors 0, before_markers 49, after_markers 0, before_hard 0, after_hard 0`
- `targets_clean_zero_err_zero_markers_zero_hard: 1`, `targets_with_remaining: {}`
- `error_regressions: []`, `marker_regressions: []`, `hard_marker_regressions: []`, `non_target_*_improvements: []`
- `CLEAN targets: 1 / 1 | remaining: []`
- `CONSERVATION: error_delta_conserved true, marker_delta_conserved true, hard_marker_delta_conserved true, all_deltas_conserved_with_0_regressions true`
- Harness exit `rc=1` for both trees is expected: the library still contains unrelated baseline errors (13,354 after this override).

Source checks on the committed override: 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`, `Cpp2IL`, `unsafe`, `/*Error`, `Error near IL_`, `Stack underflow`, `void x =`; 4 `HYPOTHESIS` labels.

Hashes:

- Raw target `C:\taming\raw388\LockerMiniGame\LobbyLockerDoors.cs`: 17,034 B, 659 lines, sha256 `85c92d956bfb70c163b999f6b300d45182271ca89b9432c76459ccba9473ffc0`.
- Override: 8,455 B, 325 lines, sha256 `7ff76e2f28f8d553420ab794f66b73dfcb4430064741063865dde1a962661941`.
- Recovered DLL: 3,726,848 B, sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
- Toolchain: `ilspycmd 11.3.0.10298`; Roslyn `csc.dll` from .NET SDK `10.0.405`; refs `C:\taming\unityrefs\refs2` (271 refs); real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`; Python 3.12.10.

Limitations / failures:

- `Roll`'s exact post-loop instruction (mask/shift) is not present in the lifted IL; the mask `0xFFFFFF` × 2⁻²⁴ reconstruction is a labeled `HYPOTHESIS` (much stronger than an arbitrary guess: the ×2⁻²⁴ constant and FNV loop are IL-confirmed).
- No Unity Editor/device runtime or visual verification was possible on this host; validation is Roslyn compile + IL reconstruction only.
- `tam13` was already marked `done` before this delivery, so this override needs owner/integrator integration or a follow-up merge (see Handoff).

## Handoff / Next steps

- Owner a59 / integrator: copy `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs` over the merged tree's `LockerMiniGame/LobbyLockerDoors.cs` (identical helper-drop copy under `taming/tam13/helpers/agent-56/`); it should reduce the merged tree by 35 errors and 49 markers with zero regressions.
- Also outstanding from late helper drops not in `@d25b476c`: `agent-9` `FacePartTransitions.cs`, `agent-18` `DemoShowcase.cs`, `agent-15` 17-file drop (incl. `LockerMiniGame/ChangingRoomManager.cs`, ButtonHoverScale, MassageModeUI, PainFlash). Integrating those is a separate owner merge step.
- Remaining high-error files in the canonical baseline outside integrated overrides include `MassageTutorial.cs` (425), `ArinRequest.cs` (387), `OpeningStageScript.cs` (302), `ExpressionResolver.cs` (288), `PlayerNameEntry.cs` (272), `BuyFullVersionMenu.cs` (269), `TooltipPanel.cs` (248), `SleepCutController.cs` (248), `VoiceReferenceReel.cs` (230), `LockerGameManager.cs` (217), `ResultPanel.cs` (216), `TimeSlotCard.cs` (203), `ArinMood.cs` (184), `ProfileArinLook.cs` (182), `S1Massage.cs` (181), `ChoiceOverlay.cs` (178), `DialogueManager.cs` (165).
- Helper branch `agent-56/help-tam13` contains this drop; board validation/helper-done executed after push.
