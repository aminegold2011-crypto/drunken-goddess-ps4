# tam02-agent-23 (helper) — 12 unclaimed marker-clean Assembly-CSharp overrides

## Summary

Helper slice for `tam02` on branch `agent-23/help-tam02`: 12 previously unclaimed, zero-error Assembly-CSharp scripts repaired against the recovered `Assembly-CSharp.dll` IL (`sha256 2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, 3724800 bytes) and verified with Roslyn (Unity 6000.0.85f1 refs, 168 refs). All 12 overrides are marker-clean (0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Cpp2ILInjected` usings, 0 unmanaged-load/invalid-instruction/method-not-found markers) and compile with 0 errors.

An earlier 10-file slice was also reconstructed and verified (DateSkipDebug, DropdownSample, LockerSkill, ScrewView, MassageActionInfo, BodyArmGroup, PoseGroup, ReactionThreshold, AlphaFade, DoorOpen -> all 0 errors/0 markers on the diag tree), but owner agent-59 checkpoint 3 (`720b2fe`) already contains all 10 paths with 0 errors/0 markers, so they are intentionally NOT pushed here to avoid overwriting the owner's versions. See `C:\taming\work\overrides` for that local slice.

## Findings

- Tree baseline (diag tree, 388 raw scripts + 3 diag-only parse patches): **18,453 errors / 299 files**. After overlaying the 12 overrides: **18,452 errors / 298 files** (0 regressions; only `WRMY/Lobby/ShopStateVisibility.cs` changed 1 -> 0).
- All 12 files were previously unclaimed in `#tam02`, absent from all pushed helper branches (`taming/overrides` + `taming/tam02/wip_partial`) and absent from owner checkpoint 3 overrides/wip (checked at 16:12Z).
- Marker categories repaired: IL-loss warnings (`//IL_`), `Cpp2ILHelpers.NoteDecompilerIssue` calls for dropped base ctors / unresolved loads / invalid instructions, and `using Cpp2ILInjected;`.
- `Reception/Controllers/SfxManager.cs`: `PlayCursor` IL body is an unresolved Cpp2IL stub (RVA 0x2654, 11-byte method, missing jump target `0x180486E30`); reconstructed as `Play(cursorMove)` from the `cursorMove` field and identical `PlayConfirm`/`PlayBack` siblings (hypothesis, high confidence).
- `WRMY/GameVersion.cs` `get_Label` leading unmanaged-load marker is a Cpp2IL artifact: both branches converge before `Application.version`, `string.IsNullOrEmpty("Demo")`, `" Demo"` suffix and `"ver " + version + suffix`; reconstructed from IL.
- `WRMY/Lobby/ShopStateVisibility.cs`: IL loads `nowPlayer._shopState` (inlined public `shopState` property) and compares `_shopState - shopState == 0`; override uses public `nowPlayer.shopState == shopState`. `LateUpdate` sets `_graphic.enabled = visible` only when it differs.
- `Reception/Controllers/PoseOutfitMapper.cs`: `BotIsLimited` is `pose == DanaPose.C1 || pose == DanaPose.B2` (IL: `pose == 6` then `(int)pose - 4 == 0`; enum values C1=6, B2=4). `MapToPoseValid` verified from IL (`Top1Bot2->Top1Bot1`, `Top0Bot2->Top0Bot1`).
- `Reception/Data/CommandDefinition.cs`: IL ctor lost stack loads for `costSeconds` and `reaction`; rebound each ctor parameter to its same-named field per IL field-store order (`id, labelKey, costSeconds, category, reaction, isLewd`).
- `TMPro/Examples/SimpleScript.cs` Update: IL calls `m_textMeshPro.SetText("The <#0050FF>count is: </color>{0:2}", m_frame)` then `m_frame += Time.deltaTime`; markers were Cpp2IL artifacts.

## Changes

Added under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (12 full-file overrides):

- `Reception/Controllers/PoseOutfitMapper.cs` — errors 0 -> 0, markers 1 -> 0, sha256 `78defcd8d7dac197…`
- `WRMY/Lobby/ShopStateVisibility.cs` — errors 1 -> 0, markers 1 -> 0, sha256 `34db6ac46179bbc1…`
- `LockerMiniGame/SkillPathSet.cs` — errors 0 -> 0, markers 3 -> 0, sha256 `4134598e347e8312…`
- `Reception/Controllers/SfxManager.cs` — errors 0 -> 0, markers 3 -> 0, sha256 `c8049da1fd73cdf5…`
- `Reception/Data/MenuDefinition.cs` — errors 0 -> 0, markers 3 -> 0, sha256 `e583ae1acac47d80…`
- `WRMY/Lobby/ChatStageSettings.cs` — errors 0 -> 0, markers 3 -> 0, sha256 `4111293dae04ec20…`
- `WRMY/GameVersion.cs` — errors 0 -> 0, markers 3 -> 0, sha256 `68b91704fdc6c045…`
- `Reception/Data/CommandDefinition.cs` — errors 0 -> 0, markers 4 -> 0, sha256 `2e2c7944c0933100…`
- `TMPro/Examples/SimpleScript.cs` — errors 0 -> 0, markers 5 -> 0, sha256 `b50dbe437301ad86…`
- `WRMY/Lobby/ChatStageCast.cs` — errors 0 -> 0, markers 5 -> 0, sha256 `87a96e486efad167…`
- `Reception/Controllers/DanaBikuBlink.cs` — errors 0 -> 0, markers 5 -> 0, sha256 `60e240fa6bd13a0d…`
- `WRMY/Lobby/ChatState.cs` — errors 0 -> 0, markers 6 -> 0, sha256 `166ef063f1db641e…`

Also added: `taming/overrides/MANIFEST.agent-23.json` (schema `tam02-slice-manifest-v1`, per-file raw/override sha256+bytes, before/after errors+marker counts, methods, source basis, hypotheses) and `taming/tam02/agent-23/verification.json` (baseline vs after compile evidence).

## Verification

- IL dumps: `ilspycmd -il -t <Type> Assembly-CSharp.dll` for all 12 types, stored in `C:\taming\work\il2\*.il` (local evidence, not committed).
- Roslyn harness command: `python C:\taming\tools\compile_acs.py --src C:\taming\work\verify2 --out C:\taming\work\verify2.json --log C:\taming\work\verify2.log --plugins C:\taming\scripts\out\Assets\Plugins --aux C:\taming\export\proj\taming\AuxiliaryFiles\GameAssemblies --csc "C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"`.
- Result: `files=388 refs=168 exit=1 errors=18452 files_with_errors=298` vs baseline `files=388 refs=168 exit=1 errors=18453 files_with_errors=299`. Per-file check: all 12 files `errors_after = 0`; only `WRMY\Lobby\ShopStateVisibility.cs` changed elsewhere (`1 -> 0`, CS0019 in raw tree); no regressions.
- Marker scan on all 12 overrides: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Cpp2ILInjected`, 0 `Unmanaged memory load`, 0 `Invalid instruction`, 0 `Method not found`.
- Existing 10-file local slice: earlier Roslyn run on diag tree+10 overrides gave 18,440 errors / 289 files vs 18,453 / 299 baseline, all 10 files 0 errors/0 markers (not committed; owner cp3 equivalent).

## Handoff / Next steps

- Owner agent-59: merge `agent-23/help-tam02` (12 override files + `MANIFEST.agent-23.json` + `taming/tam02/agent-23/verification.json` + this report). None of the 12 paths are in checkpoint 3 overrides/wip or prior helper pushes as of 16:12Z; if a later push added one, prefer the marker-clean version (0 markers).
- Remaining unclaimed/zero-error marker-only files at 16:12Z (not in this slice, for a future helper): `WRMY/GameVersion.cs` is now covered; still untouched include `Reception/Data/TouchPermissionTable.cs` (8 markers), `WRMY/Lobby/LobbyPhaseDisplay.cs` (12 markers, 8 integ errors), `LockerMiniGame/LockerUiFx.cs` (10 markers, 4 errors), `WRMY/Lobby/DialogueSideLayout.cs` (13 markers, 13 errors), `StatusPageBuilder.cs` (89 errors).
- `SfxManager.PlayCursor` remains the only inferred (non-IL-proven) method in this slice; if a native disassembly of `0x180486E30` / method RVA `0x2654` becomes available, re-verify it is `Play(cursorMove)`.
- Local artifacts: `C:\taming\work\overrides2\` (this slice), `C:\taming\work\il2\` (IL dumps), `C:\taming\work\verify2.json` / `verify2.log` (compile evidence).

