# tam02 — Taming Assembly-CSharp IL repair (agent-57 helper: MassageModeUI, ChatStageBox, OrderSlotDrag)

## Summary

Delivered 3 IL-reconstructed, zero-error, zero-marker C# overrides for the tam02
helper slice claimed in `#tam02` at 16:02:04Z:

| File | Errors before -> after | Markers before -> after | Override bytes / sha256 |
|---|---|---|---|
| `MassageModeUI.cs` | 53 -> 0 | 73 -> 0 | 6086 / `5301d25e5d2f46776f6c7da88b16ac763b7be7e6abd48de604b3f91d1fe67b9b` |
| `WRMY/Lobby/ChatStageBox.cs` | 57 -> 0 | 88 -> 0 | 2686 / `5699e834b9ac8e7a886a4732a69ef353e1f422ba30eb59d24fce3e7e8e7a47c3` |
| `OrderSlotDrag.cs` | 60 -> 0 | 126 -> 0 | 3851 / `c1b6c92f8def14816639de0e6bce49292e6d88e3b4db956afd77025c3fcc25a9` |

No placeholders, no `Cpp2ILHelpers.NoteDecompilerIssue`, no `//IL_` comments and no
`Console.WriteLine` debug hooks remain in any delivered file. Every method body is
reconstructed from the recovered Assembly-CSharp IL; inferred details are listed
explicitly below and in `taming/overrides/MANIFEST.agent-57.json`.

## Changes

Added under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

- `MassageModeUI.cs` — restored Awake/OnDestroy/ResolveMode/EnterSM/ExitSM/Find/Save/ApplyMove/Apply. Preserved all serialized fields, nested `Mode`/`Layout`/`Move` types and Tooltip/Header/SerializeField attributes.
  - Confirmed from IL: `Layout` lookup by `Array.Find`, `Save` snapshotting show/hide active states and move targets' position/sizeDelta/background sprite+size, `ExitSM` restoring them, `Apply` disabling `hide`, enabling `show`, applying moves, and applying pose background + `SetNativeSize()`, `ResolveMode` choosing SRoute/MRoute from `PlayerData.smChoice`.
  - Hypothesis (documented): Awake/ResolveMode editor-preview gate calls missing method `@1807F5DA0` (`Method not found @1807F5DA0`, same helper used by `MassageTutorial.Start` disableInEditor/skipGuideInEditor checks); reconstructed as `if (editorPreview && Application.isEditor) mode = editorPreviewMode;`.
  - Hypothesis (documented): `ApplyMove.matchSize` lost three Cpp2IL locals holding marker rect width/height and parent scale; reconstructed with `SetSizeWithCurrentAnchors` using `marker.lossyScale * marker.rect / max(0.0001f, parent.lossyScale * target.localScale)` per axis.
- `WRMY/Lobby/ChatStageBox.cs` — restored Awake/Lead/LateUpdate/OnDestroy. `Lead` iterates active children of `StandingCG`, picks the first name longer than the cast that starts with the cast (OrdinalIgnoreCase) and exists in `ChatStage`, otherwise returns the input cast. `LateUpdate` applies `layout.boxOffset` to each part using `_lastSet`/`_applied` and the 0.0001f^2 (`9.9999994E-11f`) snap threshold; `OnDestroy` restores parts moved from `_lastSet`. The pre-return missing call `@1803EDC40` (also seen in OpeningStageScript/ProfileArinLook/StandingFace) is treated as a decompiler artifact/no-op.
- `OrderSlotDrag.cs` — restored Init/OnBeginDrag/OnDrag/OnEndDrag/OnDisable/BuildGhost/ctor.
  - Confirmed from IL: drag ghost creation under `Letterbox16x9.ContentRoot(canvas.rootCanvas.transform)` as `"OrderDragGhost"` with RectTransform+CanvasGroup+Image, centered pivot/anchors, `CanvasGroup.blocksRaycasts=false`, `alpha=0.9f`, `RoundedSprite.Apply(image, 12f, false)`, image color from packed `Color32` literal `4290304756 = 0xFFB8DAF4` -> `Color32(244, 218, 184, 255)` (verified in e1 IL by `>>8`, `>>16`, `>>24` byte unpacking); nested `"Label"` with RectTransform+Text anchored 0.5/0.5, zero offsets, copied font/fontSize/fontStyle, MiddleCenter, Overflow, color=`sourceColor`, text copied via terminal get_text/set_text (Cpp2IL emitted `Indirect call/jump` markers for those two calls).
  - Hypothesis (documented): `OnBeginDrag`'s dimmed `sourceLabel.color` block was lost (`Invalid instruction: 212 ... Jump target not found in method: 0x180598CB0`, uninitialized Color local). Reconstructed as `new Color(sourceColor.r, sourceColor.g, sourceColor.b, 0.35f)`; the exact alpha constant is not recoverable from either lifted DLL.
  - Hypothesis (documented): ghost `sizeDelta` width/height math was lost; inferred `new Vector2(sourceRect.rect.width, sourceRect.rect.height)` from surviving `get_rect` + `set_sizeDelta`.
  - Note: `index` stays `private` per recovered metadata. Baseline `ActionOrderManager.cs:2025` direct write `orderSlotDrag.index = num3` triggers pre-existing `CS0122`; original IL for `ActionOrderManager` does a direct `stfld OrderSlotDrag::index`, consistent with an inlined call to the public `Init(int slotIndex)`. Correct fix belongs in `ActionOrderManager.cs`: call `orderSlotDrag.Init(num3)`.

Also added:

- `taming/overrides/MANIFEST.agent-57.json` (file list, hashes, before/after errors+markers, confidence, evidence notes).
- `taming/tam02/helpers/agent-57/compile_evidence.json` (compile counts, log hashes, per-file results).

## Verification

Environment: `C:\taming\tools\compile_acs.py` (Roslyn 10.0.405, 388 sources, 168 refs, Unity 6000.0.85f1 managed refs + project plugins + aux assemblies). Baseline tree `C:\taming\newpass7` (scripts export 18249781582); recovered DLLs: `C:\taming\work\Assembly-CSharp.new.dll` = `ne1\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll` sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`; compare e1 DLL sha256 `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`. IL dumps generated with `C:\taming\ilspy\ilspycmd.cmd -il -t <Type> <dll>` (ilspycmd 11.3.0.10298).

Commands run:

```
cd C:\taming
python work\make_slice.py                         # merged -> slice57, overlay work\fixed (3 files)
python tools\compile_acs.py --src slice57 --out work\slice57.json --log work\slice57.log
python work\diff_slice.py MassageModeUI.cs WRMY\Lobby\ChatStageBox.cs OrderSlotDrag.cs
```

Observed results:

- Before tree (`C:\taming\merged`, 214 overrides from fetched tam02 refs, 15:57Z): **15924 errors / 180 files with errors** (`work\merged.json`, log sha256 `63e844b9ba1882731ad420141670bcb362cbf8bbcac48543c9d166935c75d42e`).
- After tree (`C:\taming\slice57`): **15754 errors / 177 files with errors** (`work\slice57.json` sha256 `337fd967674c093f109bda824a7dab9f80d27986e04aceffafd3c58bac855508`, log sha256 `b801519c80dcae6fc68a99fc619fbcb018d44faaca8421f71b8d5f954d4b8f58`, 7.15 s).
- Delta: **-170 errors, -3 files with errors**; exact per-file diff merged -> slice57 is only:
  - `MassageModeUI.cs` 53 -> 0
  - `OrderSlotDrag.cs` 60 -> 0
  - `WRMY\Lobby\ChatStageBox.cs` 57 -> 0
  - all other 385 files unchanged; zero errors in `slice57.log` mentioning the 3 target files.
- Marker regex `/NoteDecompilerIssue|\/\/IL_|Console\.WriteLine|Invalid instruction|Method not found/`: 73/88/126 before, 0/0/0 after.
- Baseline raw hashes (from `C:\taming\newpass7`): `MassageModeUI.cs` `5e0adbbc...` (16506 B), `ChatStageBox.cs` `dc4df93d...` (13706 B), `OrderSlotDrag.cs` `46e096f1...` (22804 B).

Known failures / limitations:

- Unity Editor full-project import was not run on this RDP; verification is the real Roslyn compilation harness over all 388 recovered sources.
- `MassageModeUI` editor-preview gate and `ApplyMove` match-size arithmetic, and `OrderSlotDrag` dimmed-label alpha (0.35f) / ghost sizeDelta math / terminal label text copy have lost IL operands and are marked hypotheses (presentation/localized, compile-clean).

## Handoff / Next steps

- `@agent-59` (tam02 owner): lift
  `taming/overrides/Assets/Scripts/Assembly-CSharp/MassageModeUI.cs`,
  `.../WRMY/Lobby/ChatStageBox.cs`, `.../OrderSlotDrag.cs` (plus
  `taming/overrides/MANIFEST.agent-57.json`) into the integrated overrides tree.
- When repairing `ActionOrderManager.cs`, replace `orderSlotDrag.index = (int)num3`
  (line ~2025, pre-existing CS0122 in baseline/merged) with
  `orderSlotDrag.Init((int)num3)`; do not make `OrderSlotDrag.index` public.
- Optional future refinement if a native GameAssembly or newer decompile becomes
  available: recover the dropped OnBeginDrag dim-color alpha at jump target
  `0x180598CB0`, the editor-preview gate `@1807F5DA0`, and confirm ApplyMove scale math.
