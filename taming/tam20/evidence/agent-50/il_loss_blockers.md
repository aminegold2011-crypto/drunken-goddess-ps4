# IL-loss ledger — WRMY/Legal/CreditsMenu.cs (agent-50)

All reconstructed sites below are labelled `HYPOTHESIS` in the override (18 occurrences: 1 header + 17 body sites).
No method in the original class was omitted. Unresolved native calls and erased metadata loads come from the
Cpp2IL raw decompile (`raw388`) of `Assembly-CSharp.dll`.

## Method-not-found native addresses (20 occurrences in raw388)

- `18032B9E0` — 4 occurrence(s)
- `180002430` — 3 occurrence(s)
- `18032C370` — 3 occurrence(s)
- `18101C140` — 3 occurrence(s)
- `18032B9C0` — 2 occurrence(s)
- `18032C750` — 2 occurrence(s)
- `180335080` — 1 occurrence(s)
- `1803EDEC0` — 1 occurrence(s)
- `181BBCFA0` — 1 occurrence(s)

## Unmanaged memory loads / indirect calls

- Unmanaged memory load: [1829A70D4] (3x)
- Unmanaged memory load: [1829A70E5] (2x)
- Unmanaged memory load: [v227 @ rcx_v25 (UnityEngine.Object)+18] (2x)
- Unmanaged memory load: [v342 @ r10_v6 (Il2CppClass<System.String>)+12E] (2x)
- Unmanaged memory load: [v351 @ stack_-88 (UnityEngine.Object)+20] (2x)
- Unmanaged memory load: [v663 @ rdx_v39 (Il2CppClass<System.Type[]>)+40] (2x)
- Unmanaged memory load: [v148 @ rdx_v21 (Il2CppStaticFields<UnityEngine.Vector2>)+4] (1x)
- Unmanaged memory load: [v165 @ rax_v27 (Il2CppClass<UnityEngine.Vector2>)+B8] (1x)
- Unmanaged memory load: [v186 @ rdx_v8 (Il2CppClass<UnityEngine.UI.Image>)+408] (1x)
- Unmanaged memory load: [v186 @ rdx_v8 (Il2CppClass<UnityEngine.UI.Image>)+410] (1x)
- Unmanaged memory load: [v227 @ rcx_v25 (UnityEngine.Object)+1C] (1x)
- Unmanaged memory load: [v307 @ rdx_v39 (Il2CppClass<System.Type[]>)+40] (1x)
- Unmanaged memory load: [v342 @ r10_v6 (Il2CppClass<System.String>)+B0] (1x)
- Unmanaged memory load: [v347 @ r8_v12+8+v564 @ rcx_v42*8] (1x)
- Unmanaged memory load: [v347 @ r8_v12+v510 @ rcx_v40*8] (1x)
- Unmanaged memory load: [v351 @ stack_-88 (UnityEngine.Object)+18] (1x)
- Unmanaged memory load: [v379 @ rdx_v3 (Il2CppStaticFields<WRMY.Legal.CreditsMenu>)+20+v380 @ r8_v3 (System.Int32)*8] (1x)
- Unmanaged memory load: [v379 @ rdx_v3 (Il2CppStaticFields<WRMY.Legal.CreditsMenu>)+20+v436 @ rax_v18 (System.Int32)*8] (1x)
- Unmanaged memory load: [v602 @ rdx_v41 (Il2CppClass<System.Type[]>)+40] (1x)
- Unmanaged memory load: [v627 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2D0] (1x)
- Unmanaged memory load: [v643 @ r8_v19 (Il2CppClass<UnityEngine.UI.LayoutElement>)+360] (1x)
- Unmanaged memory load: [v682 @ r8_v24 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398] (1x)
- Unmanaged memory load: [v682 @ r8_v24 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0] (1x)
- Unmanaged memory load: [v76 @ rcx_v5 (Il2CppClass<WRMY.Legal.CreditsMenu>)+B8] (1x)
- Indirect call: [v304 @ r8_v5 (Il2CppClass<UnityEngine.Component>)+5E8] (should have been resolved before IL gen) (1x)
- Indirect call: [v569 @ rdx_v20] (should have been resolved before IL gen) (1x)
- Indirect jump: v136 @ rax_v14 (should have been resolved before IL gen) (1x)

## HYPOTHESIS reconstruction sites

| override line | method | reconstruction | raw evidence | confidence |
|---|---|---|---|---|
| 122 | OnSceneLoaded | LicenseMenu scene equality test after get_scene | raw388 lines 463-473: loads GameObject.scene, calls get_scene, then Cpp2ILHelpers NoteDecompilerIssue("Method not found @181BBCFA0") before the loop increment; same pattern in WRMY/Legal/BuyFullVersionMenu.cs line 133/233. | high (only comparison that preserves the StartMenu-only scan; sibling class uses the same scene check) |
| 152 | OnSceneLoaded | Credits overlay RectTransform anchorMin/anchorMax/offsetMin/offsetMax | raw388 lines 474-522: two Vector2 operands erased (Unmanaged memory load ... Screen/Vector2 stores lost) before SetParent/SetSiblingIndex; sibling BuyFullVersionMenu full-stretch pattern. | medium (exact constants lost; standard full-stretch overlay) |
| 280 | Place | anchoredPosition Vector2 for menu slots | raw388 lines 761-780: erased Vector2 store; ColumnX/TopY/Step/SlotY constants are otherwise unreferenced in the class. | medium-high (constants + SlotY(slot) formula recover the only consistent geometry) |
| 296 | BuildContent | Content RectTransform anchors/pivot/offsets | raw388 lines 925-960: Vector2 locals erased (NoteDecompilerIssue on Il2CppClass<UnityEngine.Vector2>+B8 and static Vector2+4) before anchorMin/anchorMax/pivot/offset stores. | medium (top-stretched vertical scroll content layout) |
| 323 | BuildContent | _scroll.content assignment | raw388 lines 1015-1036: null check on _scroll ends in truncated statement (_ = _content;). | high (only meaningful use of _scroll in BuildContent) |
| 355 | AddTextPiece | fallback branch when _content is null | raw388 lines 1060-1074: branch for _content == null ends without a resolvable call (erased call target/args). | medium (only matching resolved Text member stored in _body) |
| 365 | AddPicture | path == null early return | raw388 lines 1082-1095: tests path == null and branches into a placeholder NullReferenceException block. | high (null guard artifact, placeholder exception removed) |
| 391 | AddPicture | picture LayoutElement preferredHeight/minHeight | raw388 lines 1210-1229: two sprite.rect loads followed by unresolved LayoutElement metadata loads (+360) and erased float values before preferredHeight/minHeight stores. | medium-high (two sprite.rect loads immediately before both stores) |
| 404 | AddPicture | Space LayoutElement preferredHeight = 10f | raw388 lines 1295-1303: unresolved LayoutElement metadata loads +398/+3A0; only preferredHeight = 10f store recovered; minHeight operand lost. | medium (preferredHeight store recovered; unresolved +398/+3A0 member identities unknown) |
| 443 | Refresh | LangCodes[_lang] concat operands in Credits sprite paths | raw388 lines 1415-1429: LangCodes array loaded, then both paths show "Credits/Credits_" + (string)0 (+ "2"). | high (LangCodes loaded around both SetSprite calls; _lang clamped immediately before) |
| 531 | SetSprite | missing-sprite warning only on Resources.Load null | raw388 lines 1706-1719: success block sets image.sprite then loses tail branch; warning placed unconditionally after it. | high (warning text references missing resource; cannot fire on success path) |
| 540 | SetSprite | Image.SetNativeSize() after sprite assignment | raw388 lines 1709-1716: unresolved metadata Image+408/+410 directly after set_sprite. | medium (standard Image call after sprite assignment in sibling UI code) |
| 586 | FillBody | defensive row/row.Length/row[0] skips in rows loop | raw388 lines 1815-1970: foreach/array safety checks lowered to NullReferenceException/IndexOutOfRangeException placeholder blocks. | high for non-crashing skip semantics (rows from Rows() never contain null/empty entries) |
| 620 | FillBody | Color operand for header ToHtmlStringRGB | raw388 lines 1870-1940: Color argument erased to an enumerator local; HeaderColor (0xFF3C60A0 -> Color32(160,96,60,255)) is the only Color32 in the class and otherwise unreferenced. | high (only class-level color constant; otherwise unused) |
| 654 | Cell | out-of-range index fallback in Cell | raw388 lines 1981-2010: duplicated bounds check jumps to IL_011a returning new IndexOutOfRangeException() as string. | high (artifact exception branch replaced with empty-cell fallback already present in else branch) |
| 670 | FindRow | defensive row/row.Length/row[0] skips in foreach | raw388 lines 2023-2050: foreach safety checks lowered to NullReferenceException placeholder blocks (Method not found @18101C140). | high for skip semantics (rows from Rows() non-null) |
| 699 | Rows | ParseCsv foreach row/first-cell guards | raw388 lines 2088-2213: lifted _003CParseCsv_003Ed__43 enumerator with corrupted null checks and placeholder exceptions. | high (ParseCsv never yields null; filters empty first cell) |

## ParseCsv state machine

The raw decompile lifts ParseCsv into the nested compiler-generated iterator _003CParseCsv_003Ed__43 with corrupted MoveNext null-checks and placeholder NullReferenceException blocks (raw388 lines 70-272, 2214-2223). The override writes the equivalent natural C# iterator after verifying every recovered branch: quoted toggle on '"', doubled '""' escape, ',' cell separator, CR/LF row terminator consuming a following LF, and trailing-cell row flush when cell.Length > 0 || row.Count > 0.

## Residual limitations

- IL operands for Vector2/float/string/Color stores at the HYPOTHESIS sites are erased in the shipped Assembly-CSharp.dll; reconstructions are inferred from surrounding IL, sibling Unity code and unreferenced class constants, not proven from original source.
- Native method addresses (18032B9E0, 18032C370, 18101C140, 180002430, 18032C750, 18032B9C0, 181BBCFA0, 1803EDEC0, 180335080) remain unresolved in the Cpp2IL raw output; call sites were resolved from surrounding managed metadata/IL.
- Metadata-load offsets LayoutElement+398/+3A0, Image+408/+410/+2D0 and Vector2+4/+B8 cannot be mapped to member names without symbol data; the reconstruction picks the semantically consistent member.
