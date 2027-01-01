# MeasureDetailPage.Bind — IL recovery notes (agent-58, tam16)

Clean full-file override delivered by owner agent-52 on `agent-52/tam16` (and closed in
`done/tam16`): `taming/tam16/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs`
sha256 `6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6`
(45,738 B, 1,455 lines). This branch's corrected-comment copy:
`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs` sha256
`b80b41e3174fbfc73da79078b263df5ff636d126628b8f9bf371b8bab8526e61` (45,853 B, 1,458
lines), differing from the delivered file only in comments and one blank line; stripped
code identity `e939aaa3f568b89ab34e0033fd77340b75bc624a6a13cb458eee980427cadfb1`
(26,397 chars) is identical.

Base: `agent-52/tam16` @ `4d9179e7` WIP
`taming/tam16/helpers/agent-52/wip/MeasureDetailPage.cs` sha256
`d87a3c0ffc49188be8296df4c7d65ca6c24d06bdc3c581aac57d036727240a13` (88,846 B), which
already contained a51's CreateLayout plus agent-52's clean Refresh/FitColumns; all 122
remaining MeasureDetailPage errors were in `Bind` (WIP lines 900-2196). Only `Bind` was
rewritten (to lines 900-1078 in the delivered file; 179 lines); prefix lines 1-899 and the
suffix from `FindImage` onward are identical to that WIP base.

## IL source

`WRMY.Lobby.MeasureDetailPage.Bind` from recovered
`C:\taming\GameAssemblies\Assembly-CSharp.dll` (sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`), dumped with
`ilspycmd -il -t WRMY.Lobby.MeasureDetailPage` (ILSpy 11.3.0.10298), 14,163 lifted lines,
sha256 `5bafb2e590e94fc88aa343bcb3d291e1a4e3165aa7b322304b3206c1cd380240` (413,509 B):

- method declaration line 6384 (`instance void Bind () cil managed`),
- line 6386 `// Method begins at RVA 0x184f5c`,
- lines 6387-6388 `// Header size: 12`, `// Code size: 11418 (0x2c9a)`,
- first instruction `IL_0000` at line 6721, last instruction `IL_2c95` at line 10165,
- end marker line 10166 (`} // end of method MeasureDetailPage::Bind`),
- `FindImage` declaration starts line 10168 (end marker line 10243),
- 3,055 IL instruction lines in the method,
- main flow returns at `IL_265d`; out-of-line blocks start at `IL_265e` (NRE throw stub
  `newobj NullReferenceException; throw` at `IL_265e-2663`, then landing pads at
  `IL_266a`, `IL_27a5`, `IL_285e`, `IL_288c`, `IL_2a4c`, `IL_2a6d`, `IL_2bff`, `IL_2c2c`
  and following, through `IL_2c95`),
- compiler-generated `<Bind>b__75_0` at lifted lines 14017-14080 and `<Bind>b__75_1` at
  lifted lines 14083-14161.

Correction note: earlier delivered comments cited RVA `0x18a0d0` and `IL_266a-2c60`.
Those were wrong; the values above are from the fresh regenerated dump and are used in
this branch's corrected-comment copy. The delivered override's code is unaffected.

## Recovered from surviving IL (no inferred behavior)

| Region | Surviving IL | Recovered managed code |
|---|---|---|
| Prologue | `IL_0005-0155` (entry `IL_0000` branches to pad `IL_266a`) | `detail = base.transform.Find("Detail"); if (detail == null) return; _root = detail as RectTransform; _font = null; _popupUpper/_popupLower/_zoom = FindImage(detail, "PopupUpper"/"PopupLower"/"Zoom");` |
| Zoom pulse | `IL_015a-0338` | `if (_zoom != null) { _analPulse = _zoom.GetComponent<AnalPulse>(); if (_analPulse == null) _analPulse = _zoom.gameObject.AddComponent<AnalPulse>(); _analPulse.enabled = false; }` |
| Photo sibling order | `IL_0361-057a` | `photo = detail.Find("Photo"); if (_zoom != null && photo != null && _zoom.transform.GetSiblingIndex() < photo.GetSiblingIndex()) _zoom.transform.SetSiblingIndex(photo.GetSiblingIndex());` |
| Lines | `IL_057f-05f4`, pads `IL_270b-277b` | `_lineDiag = detail.Find("LineDiag") as RectTransform; _lineFlat = detail.Find("LineFlat") as RectTransform;` |
| Header texts | `IL_06c4-07c6` | `_name = FindText(detail,"Name"); _age = FindText(detail,"Age"); _partName = FindText(detail,"PartName"); _pageText = FindText(detail,"PageText"); if (_pageText != null) _pageText.supportRichText = true;` |
| Markers | `IL_1e77-2487`, pads `IL_2a6d-2ba5` | `for (part = 0; part < PartIds.Length; part++)` (PartIds = 4 entries from cctor); new `_003C_003Ec__DisplayClass75_0` with `_003C_003E4__this = this`, `part = (Part)part`; `popup = part >= 2 ? _popupLower : _popupUpper`; `popup.transform.Find("Marker_" + PartIds[part])`; when found `_markers[part] = new Marker { root = markerTransform as RectTransform, ring = FindImage(...,"Ring"), dot = FindImage(...,"Dot") }`; `hit = markerTransform.Find("Hit")`; if non-null `OnEvent(hit.gameObject, PointerEnter/PointerExit/PointerClick (ids 0/1/4), new Action(displayClass.<Bind>b__2/3/4))`. The display-class lambdas were already clean in the base file. |
| Pager/back tail | `IL_248c-265d` (out-of-line pads through `IL_2c95`) | `tp = detail.Find("PagePrev"); _pagePrev = tp != null ? tp.GetComponent<Image>() : null; tn = detail.Find("PageNext"); _pageNext = tn != null ? tn.GetComponent<Image>() : null; OnClick(_pagePrev, () => { if (_page > 0 && PageOpen(_page - 1)) SetPage(_page - 1); }); OnClick(_pageNext, () => { if (_page < Pages.Length - 1 && PageOpen(_page + 1)) SetPage(_page + 1); }); tb = detail.Find("BackButton"); back = tb != null ? tb.GetComponent<Image>() : null; OnClick(back, Back);` |
| `<Bind>b__75_0/1` | lifted 14017-14161 | the two pager lambdas above: guard (`cgt`/`clt`) + `PageOpen` + `SetPage`, early return after `SetPage` |

## Inferred / lost IL (labelled HYPOTHESIS or BLOCKER inline)

1. **BLOCKER — `_fileName` guard body** (`IL_0662-06bf`, landing pad `IL_27a5-27e2`):
   Cpp2IL dropped the body. Only a static field load at
   `Il2CppClass<MeasureDetailPage>+B8` (`[v250 @ rax_v281 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]`)
   and an unresolved indirect call on `_fileName` at UnityEngine.Object vtable slot
   `+2A8` survive. Neither the static field nor the called member is recoverable, so the
   override keeps `if (_fileName != null) { ... }` with a commented empty body (BLOCKER
   comment lines ~935-946 in delivered file) and invents no behavior.
2. **HYPOTHESIS — `Table/Head{i}` and `Table/Row{r}/Col{c}` loops**:
   `IL_07df-0957` (landing pads `IL_285e-2887`) builds `"Table/Head" + i.ToString()` for
   `i = 0..2` (bound `ldc.i4 3`), checks the Transform for null, resolves
   `GetComponent<Text>()` and assigns `_head[i]` only when the Text is non-null.
   `IL_0957-0a26` (landing pads `IL_288c-28c1`) iterates row 0..3 (bound `ldc.i4 4` at
   `IL_0a12`) and col 0..2 (bound `ldc.i4 3` at `IL_09df`), builds
   `"Table/Row" + row.ToString() + "/Col" + col.ToString()` and stores the `FindText`
   result in `_cells[row, col]`. The array-store helper at `IL_09c3` is unresolved
   (`0x1800043E0`, `Method not found @1800043E0`), so the store is written as a direct
   2-D index assignment consistent with the loop bounds and ctor field type `Text[4, 3]`.
3. **HYPOTHESIS — `array[2..9]` element expressions**: Cpp2IL emitted `(Text)0` for
   `array[2..9]` (`Unmanaged memory load` notes lost the `_cells[...]` element
   expressions). Surviving element-offset notes on the row-major `Text[4, 3]` array
   (`+0x28` / `+0x30` offsets for flat columns 1 / 2, advancing by row stride 3) give
   flat indices 1,2,4,5,7,8,10,11 = columns 1 and 2 of rows 0..3; combined with
   `_baseX` usage in FitColumns (column 0 handled via `_head[0]` + `_cells[0..3, 0]`) the
   10-element list is `_head[1], _head[2], _cells[0,1], _cells[0,2], _cells[1,1],
   _cells[1,2], _cells[2,1], _cells[2,2], _cells[3,1], _cells[3,2]`.
4. **HYPOTHESIS — `_baseX` loop** (`IL_1cd5-1e72`, landing pad `IL_2a4c`): loops
   `i` over `array.Length`, skips null entries (UnityEngine.Object op_Inequality), reads
   `array[i].rectTransform.anchoredPosition`, and writes `anchoredPosition.x` to
   `_baseX[array[i]]` (the lifted set_Item receives the whole Vector2 while the
   dictionary value type is float; `.x` is the same coordinate FitColumns reads back).
5. **HYPOTHESIS — markers loop details** (`IL_1e77-2487`, pads `IL_2a6d-2ba5`): per-part
   display class, popup selection (`part >= 2 ? _popupLower : _popupUpper`), `Marker_`
   lookup, Marker field assignment and Hit child OnEvent wiring are reconstructed from
   the surviving IL; the comment at the loop records these inferences.
6. **HYPOTHESIS — `FindImage`/`FindText` null-return artifact** (earlier slice by
   agent-58, already merged in the base): the baseline's `(Image)(object)new
   NullReferenceException()` / `(Text)(object)new NullReferenceException()` returns were
   Cpp2IL artifacts; raw IL shows the natural `parent.Find(path)` NRE path and `ldnull`
   null return, implemented as `if (transform == null) return null; return
   transform.GetComponent<Image>()/GetComponent<Text>();` (HYPOTHESIS notes inline).
7. **HYPOTHESIS — `OnClick`/`OnEvent` lambdas** (earlier slice by agent-58): display-class
   lambda bodies had unresolved indirect jumps; written as `action()` / `action();` on
   the captured Action (see lines 248-286 / 316-355 of the original IL dump and the
   inline HYPOTHESIS comments).

Total inline `HYPOTHESIS` labels in the delivered override: **33** (lines 559, 565, 568,
633, 643, 664, 694, 714, 729, 744, ... in the full file; full list matches
`taming/tam16/evidence/hypothesis_ledger.json` line-for-line). `BLOCKER` labels: lines
905 and 935 in the delivered file.

## Independent verification

- Fresh full-tree `verify_override.py` on delivered override `6b6a0518...`: pass=True,
  MeasureDetailPage 403e/717mk/0hard -> 0e/0mk/0hard; tree 12,849 -> 12,446 errors and
  23,496 -> 22,779 markers; 0 regressions; conservation all True.
- Same command on corrected-comment file `b80b41e3...`: pass=True with identical counts.
- Code identity (strip `//` comments + whitespace): both files hash
  `e939aaa3f568b89ab34e0033fd77340b75bc624a6a13cb458eee980427cadfb1`.
- See `reports/helpers/tam16-agent-58.md` and `evidence/review/` on branch
  `agent-58/help-tam16` for outputs, commands and hashes.
