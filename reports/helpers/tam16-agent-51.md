# tam16 helper a51 — WRMY/Lobby/MeasureDetailPage.cs CreateLayout reconstruction

## Summary
Reconstructed `MeasureDetailPage.CreateLayout(Font font)` (106 Cpp2IL errors -> 0, 0 active markers) on top of the a58 candidate (`sha256 18347fead5cae0568c9d52c0507105d3417ba13f1cf690e28fc8c239c983b987`, 260 MDP errors, 0 markers). The resulting WIP full file `wip/MeasureDetailPage.wip_a51.cs` (`sha256 7d16c7425a61198cdd6b242bff8dfefbf08cb1be53cc672a13d939975ac5ed8d`) compiles with Roslyn against the 271-reference wave-3 tree and leaves only Bind (122) and Refresh (32) clusters in `WRMY/Lobby/MeasureDetailPage.cs` (154 errors, 0 markers).

## Findings
- Raw IL and ILSpy decompile of `WRMY.Lobby.MeasureDetailPage.CreateLayout` (`il_CreateLayout.txt`, 2028 lines; RVA 0x187fec, code size 6470) contain 106 compile errors: 86 CS0030, 17 CS0037, 2 CS0266, 1 CS0019 (Cpp2IL lifted stack/type corruption, synthetic NullReference/IndexOutOfRange returns, `Unsafe.AsPointer(ref obj2, ...)` misuse).
- Surviving IL evidence used in the clean method:
  - `Find("Detail")` early return; `_font = font`; lazy `MakeSprite(Shape.Circle/Ring/Triangle)`.
  - `new GameObject("Detail", typeof(RectTransform))`, `SetParent(base.transform, false)`, and sibling placement after `"Database"` (`GetSiblingIndex()+1`) or at `"XButton"`'s index.
  - All object names and order: PopupUpper, PopupLower, `SetActive(false)` on PopupLower, marker loop over `PartIds`/`DefaultSpots` with `i < 2 ? PopupUpper : PopupLower`, FileName + `FitOneLine.Add(t, 11)`, Photo, LineDiag, LineFlat, Zoom, DataLabel (Bold `(FontStyle)1`), PartName, Table, head array `{"Item","First","Now"}`, column x array `{21,217,381}`, row loop `"Row"+r` with `y = r*40 + 74`, row sample array `{"Size","37mm","37mm"}`, col loop `"Col"+c`, NameLabel, Name (Bold), Age, PagePrev (`Internal_FromEulerRad` with `Math.PI`/180 deg, `raycastTarget=true`, Navy), PageNext (`raycastTarget=true`, Navy), PageText (`supportRichText=true`), BackButton (`raycastTarget=true`, `SetActive(false)`), `return root`.
  - Surviving float literals in `NewText` calls map consistently as `x, y, width, font size`: FileName 44/139/480/25; DataLabel 573/600/200/37; PartName 692/600/400/33; NameLabel 859/445/300/30; Name 604/461/500/60; Age 1059/482/100/30; PageText 497/916/200/30; Heads `colX[i]`/16/200/25; Cols `colX[c]`/0/200/25. Spill frames confirm PagePrev x=462,y=482; PageNext x=712; BackButton x=62,y=18; Zoom 296/378.
  - Text colors come from `ldsfld Navy/Pink` residues: FileName Navy, DataLabel Pink, PartName Navy, Heads/Cols Navy, NameLabel Navy, Name Pink, Age Navy, PagePrev/PageNext/PageText Navy; BackButton color is an unresolved static data load `[181F44DC0]` and is assumed Navy (HYPOTHESIS).
- Lost-in-IL operands (explicitly marked `// HYPOTHESIS:` in code, 6 blocks):
  - Root pivot/anchors/sizeDelta all collapse to one unresolved Vector2 local (`num4`); top-left pivot/anchors + 1197x972 sizeDelta chosen, matching the Database layout pattern.
  - `NewImage`/`NewText` x/y/w/h and sprite arguments surface as four unassigned float locals (`ldloc 130..133`) and bogus `(Sprite)N`/`(Color)N` casts. Popups/Photo/LineDiag/LineFlat/Table are centered in the 1197x972 root; popup/photo frame uses 510x765 from CreateMarker's `Place(...,510,765,...)`; table uses 608x248 from the Head/Col parent frames; text heights are estimated from font size; text alignments are lost (MiddleLeft, PageText MiddleCenter).
  - Zoom's NewImage rect and its pivot/anchoredPosition Vector2 args are unresolved; `(0.5,0.5)` pivot + anchoredPosition `(296,378)` inferred from spilling 296/378 literals.
  - Row `Place(...)` x/w/h are lost; Col's parent frame (608x25) supplies row height 25, full-width 608 centered at x=304 assumed.
  - PagePrev/PageNext use the generated triangle sprite (rotated 180 for prev), 40x40 buttons, PageNext y=482; BackButton uses ring sprite and Navy.
- `CreateLayout` has zero diagnostics (no errors and no warnings) across its 116 lines in the candidate; the method body has no forbidden tokens (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, `NotImplemented`, `TODO`, `FIXME`, placeholder, stub, `Cpp2ILHelpers`).

## Changes
- `taming/tam16/helpers/agent-51/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs`: WIP full-file candidate (a58 candidate + clean CreateLayout).
- `taming/tam16/helpers/agent-51/wip/CreateLayout.cs`: standalone clean method (`sha256 482878b30f960ff71d032c9b28d722109ca9092e5ab3ea1497619e80f81908a7`).
- `taming/tam16/helpers/agent-51/wip/MeasureDetailPage.wip_a51.cs`: WIP full-file copy (`sha256 7d16c7425a61198cdd6b242bff8dfefbf08cb1be53cc672a13d939975ac5ed8d`).
- `taming/tam16/helpers/agent-51/evidence/wip_a51_summary.json`: hashes, Roslyn before/after deltas, method diagnostics, forbidden-token scan.
- `taming/tam16/helpers/agent-51/evidence/compile_after_wip_a51.json`: raw Roslyn summary for the overlay tree.

## Verification
Commands run:
- `python C:\taming\tools\compile_real.py --src <overlay tree: baseline_wave3 + wip_a51 candidate> --log out\cand_wip_a51.log --json out\cand_wip_a51.json`
- `python make_wip_evidence.py`

Observed Roslyn results (`compile_real.py`, 388 sources, 271 refs):
- Wave-3 baseline: 12849 errors, 111 files with errors, 271 files 0e/0mk; MDP 403 errors / 717 markers.
- a58 candidate: 12706 errors, 276 files 0e/0mk; MDP 260 errors / 0 markers.
- a51 WIP: 12600 errors, 276 files 0e/0mk; MDP 154 errors / 0 markers; delta a58 -> a51 = -106 errors, 0 marker change; only `WRMY/Lobby/MeasureDetailPage.cs` error count changed (260 -> 154); baseline -> a51 WIP = -249 errors, -717 markers, no other file changed.
- MDP error split: CreateLayout 0, Bind 122, Refresh 32.
- Candidate sha256: `7d16c7425a61198cdd6b242bff8dfefbf08cb1be53cc672a13d939975ac5ed8d` (92834 bytes, 2784 lines).

## Handoff / Next steps
- CreateLayout is ready for integration on top of the a58 Bind slice once Bind and Refresh land (owner a52 on Refresh; a58 on Bind).
- Next: merge clean Bind (a58) and Refresh (a52), rebuild full-file override, re-run Roslyn full-tree check (expect MDP 0 errors / 0 markers) and preserve the HYPOTHESIS ledger.
