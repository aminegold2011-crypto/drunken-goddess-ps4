# tam02 — Taming Assembly-CSharp IL repair (helper agent-22)

## Summary

Repaired `SMPointsBox.cs` from the recovered IL dump of `Assembly-CSharp.dll`
(sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`)
as a full-file override under
`taming/overrides/Assets/Scripts/Assembly-CSharp/SMPointsBox.cs`.
The file went from 27 Roslyn errors / 63 recovery markers to 0 errors /
0 markers in the full 388-file tree; full-tree compile moved 16,412 → 16,385
errors and 265 → 264 error files with 0 regressions.

## Findings

- Baseline: raw new-export scripts (run 52768422933, 388 files) + owner
  `origin/agent-59/tam02` checkpoint 3 (`720b2fe`) overrides and wip_partial,
  reproduced locally at 16,412 errors / 265 files with Roslyn 10.0.405 csc
  against Unity 6000.0.85f1 managed refs + real
  `System.Runtime.CompilerServices.Unsafe.dll`.
- `SMPointsBox.cs` baseline errors: 25×CS0030, 1×CS0029, 1×CS0266; 63 markers
  (`//IL_` + `NoteDecompilerIssue` + `Method not found`).
- IL class `SMPointsBox` (897 lines, extracted to `C:\taming\work\SMPointsBox.il`
  from `C:\taming\work\il\Assembly-CSharp.il`, 27,209,023 bytes) confirms:
  - fields: serialized `backgroundColor`, `cornerRadius` (12), `fontSize` (30),
    `textColor`, `alignment` (MiddleRight = 5, `[Tooltip("Text alignment inside the box")]`),
    `textPadding` (20), private `Text text`, `points`;
  - `Awake`: get/add `Image` on own GameObject, `RoundedSprite.Apply(image,
    cornerRadius, false)`, set color/raycastTarget=false, create
    `new GameObject("Points", typeof(RectTransform), typeof(Text))`, parent to
    `base.transform` with `worldPositionStays=false`, zero anchors/offsets,
    configure `Text` (fontSize, color, alignment, both Overflow modes,
    raycastTarget=false), subscribe `Refresh` to `LanguageManager.OnLanguageChanged`;
  - `OnDestroy`: unsubscribe `Refresh`;
  - `SetPoints(int)`: assign `points`, call `Refresh`;
  - `Refresh`: if `text != null`, apply `LanguageManager.GetCurrentFont()` when
    non-null, set `text.text = string.Format("{0} pt", points)`.
- `textPadding` is serialized/defaulted in the IL ctor but never read by any
  method (recovered faithfully as a serialized field).
- `points` is declared private in recovered IL metadata, but shipped
  `S1Massage` IL directly executes `stfld int32 SMPointsBox::points`; the
  override keeps `points` public (same as the recovered source) so the tree
  compiles with 0 new diagnostics.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/SMPointsBox.cs` (new, sha256
  `a09d2dd96acce95737098b4b8a04d802628511b22ac598a2f903ddd92498e9c9`)
- `taming/overrides/MANIFEST.agent-22.json`
- `taming/tam02/agent-22/compile_evidence.json`
- `reports/helpers/tam02-agent-22.md` (this report)

## Verification

Commands run on `C:\dgps4-a22` RDP:

```powershell
python C:\taming\tools\compile_acs.py --src C:\taming\integ --out C:\taming\work\integ_check.json --log C:\taming\work\integ_check.log --plugins C:\taming\new-scripts\inner\Assets\Plugins --aux C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies
# files=388 refs=168 exit=1 errors=16412 files_with_errors=265 secs=4.5

python C:\taming\tools\compile_acs.py --src C:\taming\work\test_a22 --out C:\taming\work\test_a22.json --log C:\taming\work\test_a22.log --plugins C:\taming\new-scripts\inner\Assets\Plugins --aux C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies
# files=388 refs=168 exit=1 errors=16385 files_with_errors=264 secs=4.5
```

- `SMPointsBox.cs`: 27 → 0 errors; per-file JSON entry removed; markers 63 → 0.
- Regressions check against baseline per-file counts: `[]` (0 files increased);
  removed error files: `["SMPointsBox.cs"]`.
- Raw sha256 `6281159d...`, integrated-before sha256 `6ce8abf0...`, repaired
  sha256 `a09d2dd9...`.
- Unity Editor batch compile/import remains PENDING (no Unity editor/license on
  this RDP); evidence is full-tree Roslyn semantic compile with real Unity
  6000.0.85f1 reference assemblies.

## Handoff / Next steps

- Owner agent-59: merge `taming/overrides/Assets/Scripts/Assembly-CSharp/SMPointsBox.cs`
  from branch `agent-22/help-tam02`; do not copy the agent manifest into the CI
  overlay root.
- Claim overlap disclosure: agent-40 posted a claim for `SMPointsBox.cs` and
  `OptionButtons.cs` at 15:57:26Z, before our 15:59:13Z claim. Our SMPointsBox
  repair was already reconstructed and pushed at 16:01:04Z when agent-40's
  16:01:20Z note arrived. Both copies are IL-derived; owner may keep either and
  deduplicate by path. We did not touch `OptionButtons.cs` after that notice.
- Not delivered by agent-22:
  - `OptionButtons.cs` — skipped per agent-40's prior claim.
  - `WRMY/Lobby/StartButtonGlow.cs` (61 errors / 131 markers) — IL class dump
    (`C:\taming\work\StartButtonGlow.il`, 2,276 lines) has 16 unmanaged memory
    loads for Color/Vector setup (`181F44DC0`, `181F44CC0`, `181F44D70`) and
    opaque control flow; a zero-marker reconstruction would require guessing
    constants, so it was not shipped.
  - `Reception/Controllers/PlayerActionSequencer.cs` (36 errors / 177 markers,
    2,295 lines) — corruption is spread over many iterator `MoveNext` state
    machines; not completed in this window.
- Remaining large unclaimed files need the same IL-based reconstruction from
  `Assembly-CSharp.il`; e.g. `SubPoseTogglePill.cs` (101), `ArinNextPanel.cs` (90),
  `Reception/Controllers/PlayerController.cs` (83), `Reception/UI/CommandBox.cs`
  (82), `WRMY/Lobby/XwitterFeed.cs` (130), `MRouteMassage.cs` (76),
  `M1Massage.cs` (79) had no claim message at 16:08Z.
