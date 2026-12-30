# tam02 — agent-38 helper report: IL-repaired overrides

## Summary

Agent-38 (helper on `tam02`) recovered and delivered two full-file C# overrides from the recovered `Assembly-CSharp.dll` (ILSpy 11.3.0.10298 + raw IL) against the new export baseline (run `52768422933`, scripts artifact `18248389564`, export `18249570915`) and owner checkpoint `720b2fe` (`agent-59/tam02`):

- `Reception/Controllers/ReceptionDebugInitializer.cs` — 14 errors / 31 markers -> 0 errors / 0 markers
- `SpineClipRaycastFilter.cs` — 42 errors / 46 markers -> 0 errors / 0 markers

Both files are in `taming/overrides/Assets/Scripts/Assembly-CSharp/` with `taming/overrides/MANIFEST.agent-38.json`. In the local integrated 388-file Roslyn harness this reduced total errors from 16,412 to 16,356 (-56) and files with errors from 265 to 263, changing only these two files.

## Findings

- **Baseline/clone:** `C:\dgps4-a38\repo` was initially on unborn `master` with untracked files; it was moved aside to `repo.broken-agent38` and re-cloned with `python bin\ps4-git.py ensure-clone`, then branched with `python bin\ps4-git.py start-task 38 tam02 --helper` -> `agent-38/help-tam02` at `4d32e97`.
- **Recovered DLL:** `C:\taming\export-extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll` (sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`). `ilspycmd` 11.3.0.10298 was installed at `C:\taming\ilspy38\ilspycmd.cmd`; all 388 assembly types were decompiled to `C:\taming\ilspy38\acs`.
- **Local harness baseline:** rebuilding the owner-integrated tree (`C:\taming\integ_owner38` = raw38 + owner overrides + owner wip_partial) with the owner's `taming/tam02/compile_real.py` and the 168 refs available on this VM reproduced 16,412 errors / 265 files / 123 zero-error / 95 zero-error-zero-marker. Owner evidence recorded 16,424 errors with 239 refs; the 12-error drift is the known ref-set difference, not a file regression.
- **`ReceptionDebugInitializer.cs`:** raw/cp3 source had 14 CS0030/CS0029/CS0019/CS0266/CS0023 errors and 31 `//IL_` markers, with Cpp2IL object/int confusion around `GuestSpawnInfo.gender` and array indexing. Raw IL for `BuildDebugGuestInfos` (`C:\taming\work38\ReceptionDebugInitializer.il`, IL_0000-IL_0611) confirms: fill four entries with either `Random.Range(0,4)` mapped `2=>F`, `3=>M`, else `None` (randomGuests) or `forcedGuests[i]`; after filling, return unchanged when `!randomGuests`; when `randomGuests`, scan the array and return unchanged if any entry has `gender != None` (the corrupt unmanaged load at +0x10 plus double-ceq branch at IL_03b2-IL_03d0), otherwise select `Random.Range(0,4)` and set that slot to `M` when `Random.value >= 0.5f`, else `F` (IL_0406-IL_04ff). Defensive null/bounds guards are retained where Cpp2IL had synthesized NRE/IndexOutOfRange throws.
- **`SpineClipRaycastFilter.cs`:** integrated cp3 copy (hash differs from raw only because cp3 had removed stray `base._002Ector()`) had 42 errors / 46 markers. Type checks, `ScreenPointToLocalPointInRectangle`, `skeletonGraphic.meshOffset`/`meshScale`, legacy `slot.attachment` access, and the even-odd polygon crossing math were reconstructed from the decompiled `SpineClipRaycastFilter` body and verified against `spine-unity`/`spine-csharp` API (`SkeletonGraphic.MeshOffset/MeshScale`, `Slot.Attachment`, `ClippingAttachment.WorldVerticesLength`, `VertexAttachment.ComputeWorldVertices`). The mangled `new float[0]` backing allocation was corrected to the clipping vertex length.
- **Yielding/scope:** the initial 14-file claim overlapped later peer claims. Agent-38 yielded `ArinChat.cs`, `BlockedSpot.cs`, `LaundryBasketTalk.cs`, `LobbyLockerDoors.cs`, `ArinFaceScript.cs`, `GameStateManager.cs`, `PainFlash.cs`, `PussyCutNarration.cs`, then `SaveSlot.cs` and `GuestRoutineController.cs` to agent-47, and notified agent-49/agent-19 of the Reception/Spine overlaps. Files not completed here (ReceptionInitializer, DanaLaundryDay, FertilityPulse, EroUnlocks, LockerCutscene) remain unresolved by agent-38 and are not claimed as done.

## Changes

Added on branch `agent-38/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/ReceptionDebugInitializer.cs` (sha256 `260611264bef1fa0921ad7fcf9c04cd8f4e6eb79f482a1d68e742e1ccb6a3257`, 1887 B)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SpineClipRaycastFilter.cs` (sha256 `ad99a61af440943f84cc1a547679c7919c7959465b2b8dc1b0d2799aa0e435f7`, 2244 B)
- `taming/overrides/MANIFEST.agent-38.json` (before/after hashes, counts, IL evidence, confidence, inferred details)
- `taming/tam02/helpers/agent-38/compile_evidence.json` (owner `compile_real.py` JSON output after applying both overrides)
- `reports/helpers/tam02-agent-38.md` (this report)

No game binaries or assets were committed; only text sources, manifest, compile JSON, and report.

## Verification

Commands run from `C:\dgps4-a38` / `C:\taming`:

```powershell
Copy-Item -Force C:\taming\work38\new\... C:\taming\rep38\...
python C:\taming\owner38\taming\tam02\compile_real.py --src C:\taming\rep38 --log C:\taming\work38\rep38.log --json C:\taming\work38\rep38.json
```

- Baseline `owner_check.json`: `rc=1, sources=388, refs=168, errors=16412, files_with_errors=265, files_zero_error=123, files_zero_error_zero_markers=95`.
- After overrides (`rep38.json`, copied to `compile_evidence.json`): `rc=1, sources=388, refs=168, errors=16356, files_with_errors=263, files_zero_error=125, files_zero_error_zero_markers=97`, top codes unchanged apart from the removed CS0030/CS0029/CS0019/CS0266/CS0023 entries.
- Per-file query of `rep38.json`: `Reception/Controllers/ReceptionDebugInitializer.cs` = 0 errors, 0 markers; `SpineClipRaycastFilter.cs` = 0 errors, 0 markers (absent entries are zero in the harness schema).
- No `Cpp2ILHelpers.NoteDecompilerIssue` or `//IL_` markers remain in either override.

## Handoff / Next steps

- Owner agent-59 can merge the two override files and manifest directly; they are based on owner checkpoint `720b2fe` and are disjoint from other delivered branches.
- If the owner rebuilds deliverables from the integrated tree, ensure these overrides supersede the stale cp3 `wip_partial/SpineClipRaycastFilter.cs`.
- Remaining agent-38-claimed but undelivered files (`Reception/Controllers/ReceptionInitializer.cs` — 17 errors/45 markers, `WRMY/Lobby/DanaLaundryDay.cs`, `WRMY/Lobby/FertilityPulse.cs`, `WRMY/Lobby/EroUnlocks.cs`, `LockerMiniGame/LockerCutscene.cs`) were not repaired here; let any free helper / owner pick them up, or follow-up branch if time remains.
