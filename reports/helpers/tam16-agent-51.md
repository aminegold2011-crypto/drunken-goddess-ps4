# tam16 helper a51 - WRMY/Lobby/MeasureDetailPage.cs CreateLayout + Refresh reconstruction

## Summary
Reconstructed `MeasureDetailPage.CreateLayout(Font font)` (106 Cpp2IL errors -> 0) and `MeasureDetailPage.Refresh()` (32 errors -> 0) on top of the a58 candidate (`sha256 18347fead5cae0568c9d52c0507105d3417ba13f1cf690e28fc8c239c983b987`, 260 MDP errors, 0 markers). The resulting WIP full file `wip/MeasureDetailPage.wip_a51.cs` (`sha256 890246bdb5810bb3ef7da9bfa96130ae413b87a14165165ede8771637cb193de`, 88027 bytes, 2522 lines) compiles with Roslyn against the 271-reference wave-3 tree and leaves only the a58-owned `Bind` cluster (122 errors) in `WRMY/Lobby/MeasureDetailPage.cs` (122 errors, 0 markers, 0 method warnings). No other file in the 388-source tree changes error or marker count.

## Findings
### CreateLayout (finished earlier, unchanged)
- Raw IL and ILSpy decompile of `WRMY.Lobby.MeasureDetailPage.CreateLayout` (`il_CreateLayout.txt`, 2028 lines; RVA 0x187fec, code size 6470) contain 106 compile errors: 86 CS0030, 17 CS0037, 2 CS0266, 1 CS0019 (Cpp2IL lifted stack/type corruption, synthetic NullReference/IndexOutOfRange returns, `Unsafe.AsPointer(ref obj2, ...)` misuse).
- Surviving IL evidence used in the clean method:
  - `Find("Detail")` early return; `_font = font`; lazy `MakeSprite(Shape.Circle/Ring/Triangle)`.
  - `new GameObject("Detail", typeof(RectTransform))`, `SetParent(base.transform, false)`, and sibling placement after `"Database"` (`GetSiblingIndex()+1`) or at `"XButton"`'s index.
  - All object names and order: PopupUpper, PopupLower, `SetActive(false)` on PopupLower, marker loop over `PartIds`/`DefaultSpots` with `i < 2 ? PopupUpper : PopupLower`, FileName + `FitOneLine.Add(t, 11)`, Photo, LineDiag, LineFlat, Zoom, DataLabel (Bold `(FontStyle)1`), PartName, Table, head array `{"Item","First","Now"}`, column x array `{21,217,381}`, row loop `"Row"+r` with `y = r*40 + 74`, row sample array `{"Size","37mm","37mm"}`, col loop `"Col"+c`, NameLabel, Name (Bold), Age, PagePrev (`Internal_FromEulerRad` with `Math.PI`/180 deg, `raycastTarget=true`, Navy), PageNext (`raycastTarget=true`, Navy), PageText (`supportRichText=true`), BackButton (`raycastTarget=true`, `SetActive(false)`), `return root`.
  - Surviving float literals in `NewText` calls map consistently as `x, y, width, font size`: FileName 44/139/480/25; DataLabel 573/600/200/37; PartName 692/600/400/33; NameLabel 859/445/300/30; Name 604/461/500/60; Age 1059/482/100/30; PageText 497/916/200/30; Heads `colX[i]`/16/200/25; Cols `colX[c]`/0/200/25. Spill frames confirm PagePrev x=462,y=482; PageNext x=712; BackButton x=62,y=18; Zoom 296/378.
  - Text colors come from `ldsfld Navy/Pink` residues: FileName Navy, DataLabel Pink, PartName Navy, Heads/Cols Navy, NameLabel Navy, Name Pink, Age Navy, PagePrev/PageNext/PageText Navy; BackButton color is an unresolved static data load `[181F44DC0]` and is assumed Navy (HYPOTHESIS).
- Lost-in-IL operands for CreateLayout (explicitly marked `// HYPOTHESIS:` in code, 6 blocks):
  - Root pivot/anchors/sizeDelta all collapse to one unresolved Vector2 local (`num4`); top-left pivot/anchors + 1197x972 sizeDelta chosen, matching the Database layout pattern.
  - `NewImage`/`NewText` x/y/w/h and sprite arguments surface as four unassigned float locals (`ldloc 130..133`) and bogus `(Sprite)N`/`(Color)N` casts. Popups/Photo/LineDiag/LineFlat/Table are centered in the 1197x972 root; popup/photo frame uses 510x765 from CreateMarker's `Place(...,510,765,...)`; table uses 608x248 from the Head/Col parent frames; text heights are estimated from font size; text alignments are lost (MiddleLeft, PageText MiddleCenter).
  - Zoom's NewImage rect and its pivot/anchoredPosition Vector2 args are unresolved; `(0.5,0.5)` pivot + anchoredPosition `(296,378)` inferred from spilling 296/378 literals.
  - Row `Place(...)` x/w/h are lost; Col's parent frame (608x25) supplies row height 25, full-width 608 centered at x=304 assumed.
  - PagePrev/PageNext use the generated triangle sprite (rotated 180 for prev), 40x40 buttons, PageNext y=482; BackButton uses ring sprite and Navy.

### Refresh (new)
- Recovered from raw IL dump `out/il_Refresh.txt` (RVA 0x182a1c, code size 5236, 1395 lifted instructions) plus skeleton `out/refresh_skel.txt`; the lifted C# in `ilspy_all/WRMY.Lobby/MeasureDetailPage.cs` lines 826-1335 had 32 compile errors (Cpp2IL frame-slot corruption, dropped operand stores).
- Decoded and reconstructed behavior:
  - Font prologue: `player = DataManager.instance?.nowPlayer` (the +0x28 probe), `font = DataManager.instance?.GetCurrentFont()`; when `font != null && font != _font`, sets `_font` and assigns `font` to every `Text` under `_root` except `NameLabel`, `DataLabel`, `PageText` (`GetComponentsInChildren<Text>(true)`).
  - Popup gating: `_page == 0` -> `_popupUpper.SetActive(true)`, `_popupLower.SetActive(false)`; lower page is the inverse. `_fileName` key = `_page != 0 ? "measure.file.lower" : "measure.file.upper"` (raw `UIText.Get` resolved as the dropped indirect call +5E8 = `Text.set_text(string)` per MDB calibration).
  - Zoom sprite: `BreastLeft -> zoomBreastLeft`, `BreastRight -> zoomBreastRight`, `Pussy -> zoomPussy`, else `zoomAnal`. `_zoom.sprite = sprite`; `_analPulse.Use(Shape.Anal/Pussy)` for the matching part and `_analPulse.enabled = _part == Anal || _part == Pussy`; zoom rect size from `sprite.rect` (HYPOTHESIS on the dropped Vector2 constructor).
  - Name/Age/Part: `_name` = `UIText.Get("measure.arin")`; `_age` = `"(" + age.ToString() + ")"` (HYPOTHESIS on the dropped spill-slot age source; uses `PlayerData.age` +0xA0 with 0 fallback); `_partName` = `UIText.Get(PartKeys[(int)_part])`.
  - Snapshot/date: on `_page == 0`, `EroUnlocks.MeasureSnapshot(out month, out day, out boobs, out nipples)` is called (out order raw IL_0742-078a: month=frame-105, day=frame-101, boobs=frame-93, nipples=frame-97); on success the date is `string.Format(UIText.Get("ui.date.month_day"), UIText.Get("ui.month." + month), day)`. On lower page or failed snapshot the date falls back to the current in-game date (`player.currentMonth`/`currentDay`, HYPOTHESIS on the source per MDB precedent). The head[2] string gets `" (" + UIText.Get("measure.table.now") + ")"` appended when there is no snapshot (HYPOTHESIS on the dropped head[2] set operand).
  - Heads/cells: `_head[0] = "measure.table.item"`, `_head[1] = "measure.table.first"`, `_head[2] = date(+now suffix)`; rows from `Rows(_part)` (PussyRows/AnalRows/BreastRows) over 4 rows x 3 columns (`_cells` is `Text[4,3]`, confirmed from Bind ctor IL). Row keys via `UIText.Get`. `first = Value(_part, r, false, out unit)`, `now = Value(_part, r, true, out unit)`; col1 = `WithSize(...) + Format(first) + unit`; col2 = `WithSize(...) + Format(now) + unit` plus suffix `" (+" + Format(now - first) + ")"` only when `now > first + 0.0001f`; col2 color HYPOTHESIS `suffix.Length > 0 ? Pink : Navy` (raw IL_0de2 Length>0 -> IL_1354 Pink else IL_1362 Navy, the only Pink/Navy `ldsfld`s in Refresh). Missing rows write `""` to columns 1 and 2.
  - Footer: `_pageText` = `"PAGE  <color=#D62873>" + (_page + 1) + "</color> / " + Pages.Length` (raw IL_0f42-0fc3; frame+119 is a reused int temp). PagePrev/PageNext: for an in-range target the raw IL calls `EroUnlocks.IsUnlocked("measure_lower"/"measure_upper")` (`target != 0 ? lower : upper`) but both branches converge on a single `Graphic.set_color` whose Color load producer is dropped by Cpp2IL — HYPOTHESIS `open ? Pink : Navy` (the only UI palette pair in the class).
  - Tail: `FitColumns(); PlaceLine(); Animate();` (raw IL_13e7-13f9), then return.
- Refresh hypothesis ledger (8 `// HYPOTHESIS:` blocks in `wip/Refresh.cs`): dropped age source, dropped zoom Rectangle/Vector2 size, fallback current-date source, dropped head[2] set operand, col2 color slot identification (+2A8), PagePrev arrow color, PageNext arrow color, plus the MDB-calibrated `UIText.Get`/`set_text` +5E8 identification used throughout.
- `Refresh` has zero Roslyn diagnostics (errors and warnings) across its 130 lines in the candidate; `CreateLayout` likewise zero. Full-file forbidden/hard token scan is all zero (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, `NotImplemented`, `TODO`, `FIXME`, `placeholder`, `stub`, `Cpp2ILHelpers`, `/*Error`, `Error near IL_`, `Stack underflow`, `ILSpy could not decompile`, `Error decompiling`).

## Changes
- `taming/tam16/helpers/agent-51/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs`: WIP full-file candidate (a58 candidate + clean CreateLayout + clean Refresh).
- `taming/tam16/helpers/agent-51/wip/MeasureDetailPage.wip_a51.cs`: WIP full-file copy (`sha256 890246bdb5810bb3ef7da9bfa96130ae413b87a14165165ede8771637cb193de`, 88027 B).
- `taming/tam16/helpers/agent-51/wip/CreateLayout.cs`: standalone clean method (`sha256 482878b30f960ff71d032c9b28d722109ca9092e5ab3ea1497619e80f81908a7`, 6029 B, 116 lines).
- `taming/tam16/helpers/agent-51/wip/Refresh.cs`: standalone clean method (`sha256 c87137ab37e560a9b658c931e5f9b6186209fd2860caea0030f639aa01095c86`, 5758 B, 135 lines).
- `taming/tam16/helpers/agent-51/evidence/wip_a51_summary.json`: hashes, Roslyn delta chain (baseline -> a58 -> a51 stage1 -> a51 CreateLayout+Refresh), per-method error split, diagnostics, forbidden-token scans.
- `taming/tam16/helpers/agent-51/evidence/compile_after_wip_a51.json`: raw Roslyn summary for the overlay tree.

## Verification
Commands run:
- `python C:\taming\tools\compile_real.py --src <overlay tree: baseline_wave3 + wip_a51 candidate> --log out\cand_wip_a51.log --json out\cand_wip_a51.json`
- `python make_wip_evidence.py`

Observed Roslyn results (`compile_real.py`, 388 sources, 271 refs):
- Wave-3 baseline: 12849 errors, 111 files with errors, 271 files 0e/0mk; MDP 403 errors / 717 markers.
- a58 candidate: 12706 errors, 276 files 0e/0mk; MDP 260 errors / 0 markers.
- a51 stage 1 (CreateLayout only): 12600 errors, 276 files 0e/0mk; MDP 154 errors / 0 markers.
- a51 current WIP (CreateLayout + Refresh): 12568 errors, 111 files with errors, 276 files 0e/0mk; MDP 122 errors / 0 markers; delta stage1 -> WIP = -32 errors (all MDP: 154 -> 122), 0 marker change; delta a58 -> WIP = -138 errors, 0 marker change; delta baseline -> WIP = -281 errors, -717 markers.
- Per-file diff: only `WRMY/Lobby/MeasureDetailPage.cs` changed (154 -> 122); marker diffs empty; all other 387 files unchanged.
- MDP error split: CreateLayout 0, Refresh 0, FitColumns 0, other/helpers 0, Bind 122 (a58 slice).
- Candidate sha256: `890246bdb5810bb3ef7da9bfa96130ae413b87a14165165ede8771637cb193de` (88027 bytes, 2522 lines), 0 forbidden tokens, 0 hard tokens.

## Handoff / Next steps
- CreateLayout and Refresh are ready for integration on top of the a58 Bind slice; the remaining MDP errors are exactly the a58-owned `Bind` method (122 errors, lines 851-2147).
- Next: merge clean Bind (a58) into this candidate, rebuild full-file override, re-run Roslyn full-tree check (expect MDP 0 errors / 0 markers), run owner `taming/tam16/tools/verify_override.py`, and preserve the HYPOTHESIS ledgers for both methods.
