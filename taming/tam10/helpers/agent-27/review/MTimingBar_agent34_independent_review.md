# Independent review — agent-34 MTimingBar.cs reconstruction (tam10)

Reviewer: agent-27 (round-2 helper, 2027-01-01). Reviewed artifact:
`taming/tam10/helpers/agent-34/Assets/Scripts/Assembly-CSharp/MTimingBar.cs`
from `origin/agent-34/help-tam10` @ `18be8bc25f3b4bbd7407269a9036345b52e17fdf`
(400 lines, 11032 bytes, sha256
`f4e205db0a1f5a1dabe0d801766e426c074850f8e212a2976a45b342aad4a271` — matches
agent-34's `MANIFEST.json`). A verbatim review copy is committed at
`taming/tam10/helpers/agent-27/review/MTimingBar_agent34_delivered_copy.cs`
(same 11032 bytes / sha256 `f4e205db...a271`).

## Verdict

**PASS — no placeholder, stub, fake pass, or regression found; safe to overlay.**
The reconstruction is faithful to the recovered IL where IL survives, and every
value that had to be inferred because Cpp2IL dropped the instruction is explicitly
separated as "Inferred" in agent-34's `evidence/NOTES.md` §1/§2 (not presented as
IL-backed). No changes requested.

## Independent compile reproduction (my RDP, `C:\taming`)

- My round-1 tree `sub_a27` (work + clean CommandRegistry.cs + WomenRoomGate.cs):
  13784 errors / 132 files / 256 zero-error / 233 zero-error-zero-marker,
  total markers 27082 (388 sources, 167 refs).
- `sub_r2_a27` = `sub_a27` + agent-34's MTimingBar.cs only:
  `python C:\taming\tools\compile_real.py --src C:\taming\sub_r2_a27 --log
  C:\taming\sub_r2_a27.log --json C:\taming\sub_r2_a27.json` ->
  `rc=1 sources=388 refs=167 errors=13506 files_with_errors=131
  files_zero_error=257 files_zero_error_zero_markers=234`, total markers 26725.
- Differential vs `sub_a27`: only `MTimingBar.cs` changed, errors 278 -> 0,
  markers 357 -> 0; errors delta -278, markers delta -357; all other 387 files
  identical. `sub_r2_a27.log` has 0 lines mentioning `MTimingBar.cs`, and
  `MTimingBar.cs` is absent from `per_file_errors` (0 errors) and present with
  0 in `per_file_markers`.
- Marker/placeholder scan of the delivered file: `//IL_`=0,
  `NoteDecompilerIssue`=0, `Method not found @`=0, `Cpp2IL`=0,
  `NotImplementedException`=0, `NotImplemented`=0, `TODO`=0, `FIXME`=0,
  `HACK`=0, `placeholder`=0. One `throw` (`throw new NotSupportedException();` in
  `IEnumerator.Reset`) and one empty body (`void IDisposable.Dispose() { }`),
  both IL-backed (IL lines 946-990 and 69-82).

## IL spot-checks performed (against `C:\taming\il\MTimingBar.il.txt`, 4921 lines)

I re-derived the claims from the IL and decompilation rather than trusting the
NOTES:

- Type layout: `class MTimingBar : MonoBehaviour`; nested `public struct Zone`
  with `start`, `end`, `color`, `labelKey` (IL lines 6-15); nested private
  `[CompilerGenerated] '<Run>d__17'` with fields in the same order/type as the
  reconstruction, incl. `<hit>5__7`, `<baseColor>5__8`, `<f>5__9` (IL lines 24-41).
- `Run` signature and defaults: `.param [3] = nullref`, `.param [4] =
  float32(0.25)` (IL lines 3405-3406); `[IteratorStateMachine]` attribute blob
  names `MTimingBar+<Run>d__17` (lines 3401-3404).
- `Run`/`MoveNext` factory: constructor stores `<>1__state=0`, `<>4__this`,
  `zones`, `speed`, `titleKey`, `speedVariance`; matches the reconstructed
  `Run` factory.
- `Create`: `new GameObject("MTimingBar", typeof(RectTransform), typeof(Image))`
  (IL_0150/0159, string at line 1515), `Letterbox16x9.MainCanvas()` with null
  path, `Letterbox16x9.ContentRoot(canvas.transform)`, `SetParent(..., false)`,
  root `Graphic::set_color` fed from the `background` parameter (the same local
  is passed to `Build` at IL_0304), `AddComponent<Canvas>`,
  `overrideSorting = true` (IL_02a0, line 1613), `sortingOrder = 100`
  (IL_02a9/02ae, line 1615 `ldc.i4 100`, line 1616 `set_sortingOrder`),
  `AddComponent<GraphicRaycaster>`, `AddComponent<MTimingBar>`,
  `SetActive(false)`.
- `Build`: strings `"Bar"` (IL_017c/01b4, lines 2008/2023), `"Zones"`
  (IL_052a/056b, lines 2275/2292), `"Needle"` (IL_0889/08d2, lines 2518/2537),
  `"Title"` (IL_0bfd, line 2776); `RoundedSprite.Apply(image, 6f, false)` at
  IL_03a5-03af (line 2172 `ldc.r4 6`, line 2174 call); parent links via
  `SetParent` (incl. `zoneRoot` under `bar` at IL_069e, `needle` at IL_0a0d);
  `Text::set_fontStyle` (IL_0fc9, line 3049) fed `ldc.i4 1` -> `FontStyle.Bold`.
- `SetZones`: strings `"Zone"` (IL_03ab, line 3854) and `"Label"` (IL_0626, line
  4043); `UnityEngine.Object::Destroy` on old zone objects; `needle.SetAsLastSibling`
  after the loop; label text only under `string.IsNullOrEmpty(zone.labelKey)`
  guard; `NewText` creates `GameObject(name, RectTransform, Text)` with
  `HorizontalWrapMode.Overflow` / `VerticalWrapMode.Overflow` (enum value 1).
- `MoveNext` state machine: state 0 activates bar, sets title, `SetZones`,
  `ApplyTexts`, `SetAsLastSibling`; state 1 initializes width = `zoneRoot.rect.width`,
  inset `4f`, forward=true and `Random.Range(1 - speedVariance, 1 + speedVariance)
  * speed`; sweep += `Time.deltaTime * sweepSpeed`; wrap at `>= 1f` flips forward,
  subtracts 1 and re-rolls speed; input gate is `Input.GetMouseButtonDown(0)`
  (IL_02fa/02ff, lines 414-415) OR `GetKeyDownInt((KeyCode)32)` (IL_031b
  `ldc.i4 32`, IL_0320, line 424-425) = `KeyCode.Space`; hit test keeps the last
  matching zone (assignment without break); miss yields
  `new WaitForSeconds(...)` (IL_048d, line 538) in state 4 then hides; hit flash
  uses `ldc.r4 0.45` at IL_0580 (line 610) and IL_07cf (line 793) then restores
  base color and returns false. All match the reconstructed `MoveNext`.
- Authentic `Dispose()` (IL lines 69-82, empty body) and `Reset()` (IL lines
  946-990, `newobj NotSupportedException`) were verified; the single throw and
  empty body in the file are therefore IL-backed, not stubs.

## Inferred (not IL-backed) items — disclosed, no fake-IL claims

The recovered IL has lost all math/color/vector operand setup (`Mathf` and
`Color.Lerp` calls are absent from the whole 4921-line IL file, almost all
RectTransform vector locals are damaged). The delivered file uses these inferred
standard-Unity choices, all disclosed in agent-34's NOTES:

- cosine sweep easing `t = 0.5f - Mathf.Cos(clamp01(sweep) * PI) * 0.5f` and
  `Mathf.Lerp(inset, width - inset, t)` for the needle x position;
- full-stretch rect layouts for root/zoneRoot/title/zone/label, zone anchors
  `(start, 0)` / `(end, 1)`, title/needle white, black `Outline` effect colors,
  lost `NewText` color/alignment arguments (`MiddleCenter`), needle width `4f`
  (18f survives at IL_0a90), and the unused `Stretch(rect, inset)` helper body.

These are clearly labelled inferred in the NOTES; they are not presented as IL
facts. No invented gameplay mechanic, no dummy return, no marker or placeholder
was found. If an original Windows `GameAssembly.dll`/runtime capture becomes
available, these inferred presentation details (not the control flow) are the
items to re-check.

## Reviewer conclusion

Reconstructed logic, control flow, strings, state machine, input gate, and
0-error/0-marker compile are independently reproduced. The few inferred
presentation constants are explicitly disclosed. PASS; no changes requested.
