# tam21 — Helper agent-55: WRMY/Lobby/SensitivityPage.cs clean override

## Summary

Reconstructed `WRMY/Lobby/SensitivityPage.cs` as a full-file clean override (0 Roslyn errors, 0 active markers, 0 hard markers) from the recovered Assembly-CSharp IL (Cpp2IL lifted IL dump of 4,502 lines / 15 methods, cross-checked against ILSpy 11.3.0.10298 decompilation and the baseline wave-3 source). Delivered on branch `agent-55/help-tam21` under `taming/tam21/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SensitivityPage.cs` (sha256 `54dc97292c7ee8e22af1b421263554848507df0b38532f35309c47f2bf3265fd`, 18,730 bytes), with compile logs, per-file conservation JSON, the lifted IL and the verification script under `taming/tam21/evidence/helpers/agent-55/`.

Full-tree Roslyn compile delta is exactly conserved: 12,849 → 12,715 errors (-134), 111 → 110 files with errors (-1), 23,496 → 23,246 markers (-250), 271 → 272 zero-error+zero-marker files (+1). `SensitivityPage.cs` alone changed (134 errors / 250 markers → 0 / 0); all other 387 sources have zero error/marker delta and no API change.

Split agreed in `#tam21` chat: agent-55 owns `SensitivityPage.cs`, agent-60 owns `MeasureDatabasePage.cs`, owner agent-24 keeps `LobbyCuts.cs`.

## Findings

Source of truth: `C:\taming\tam21\SensitivityPage.il` (lifted IL from `C:\taming\GameAssemblies\Assembly-CSharp.dll`), method RVAs: `OnEnable` 0x18e99c, `Pct` 0x18ea0c, `Avg` 0x18eaa0, `TopOff` 0x18ead0, `BottomOff` 0x18eb68, `Lewdness` 0x18ec80, `TraitKey` 0x18ed8c, `DescKey` 0x18ee64, `Refresh` 0x18f070, `FillName` 0x18fcc8, `Build` 0x1901cc, `FitDescription` 0x191400, `Place` 0x191514, `NewText` 0x1917fc, `.ctor` 0x19193c, `.cctor` 0x191990.

Recovered directly from IL (confirmed):
- `OnEnable`: `oldContents.SetActive(false)` when non-null, then `Build()` and `Refresh()`.
- `Pct(v)`: `Math.Floor(v)` (lifted call pushed 0.0 because `cvtss2sd` was dropped; arg is `v`), `< 0 → 0`, `> 100 → 100`, else `(int)`.
- `Avg(a,b) = (a+b)*0.5f`; `TopOff(p) = p.boobsS > 50`; `BottomOff(p)`: `Avg(buttS,pussyS) > 50` or `Avg(analS,buttS) > 50` (lifted `!(x<50) && !(x-50==0)` sequences).
- `Lewdness(p)`: `smChoice==1 → s`, `==2 → m`, else `max(s,m)`, through `Pct`.
- `TraitKey(p)`: `sens.trait.sadist` / `sens.trait.masochist` / `sens.trait.vanilla`.
- `DescKey(p)`: vanilla if `smChoice==0 || pct < 20`, else `sens.desc.s` (choice 1) or `sens.desc.m` + tier suffix; thresholds `<40`, `<60`, `>=60` recovered (suffix digits lost, see HYPOTHESIS).
- `Refresh`: null guards (`DataManager.instance`, `nowPlayer` at DataManager +0x28, `_root`), font refresh over `_root.GetComponentsInChildren<Text>(true)` when `GetCurrentFont()` differs, row values from PlayerData offsets +0x88/+0x80/+0x8C/+0x94/+0x98 = `mouthS, boobsS, pussyS, buttS, analS` matching `RowKeys`; `_title`/`_labels`/`_values`/`_lewd`/`_trait`/`_traitValue`/`_desc` text; trait label built as `sens.trait + " : <color=#000000>" + trait + "</color>"`; `FillName(..., korean: UIText.Language == 2, bold: true)`; inlined `FitDescription` (`fontSize=24`, shrink while `>14` and `preferredHeight > BoxRect.height - 40`); inlined `BottomOff`; shirt `SetActive(boobsS <= 50)` with sprite `bottomOff ? shirtPantsOff : shirtPantsOn` assigned only when non-null; `pants`/`legPants` `SetActive(!bottomOff)`.
- `FillName`: empty text early return; `name ?? ""`; bold wraps `<b>...</b>` only when no `<`/`>`; Korean particle selection for Hangul last char (`U+AC00..U+D7A3`, final consonant via `(c - 0xAC00) % 28 != 0`; lifted `imul ebx` missing) replacing `{0}은(는)`, `{0}이(가)`, `{0}을(를)`, `{0}과(와)` with `은/는`, `이/가`, `을/를`, `과/와`; final `{0}` replacement with the (possibly bolded) name. UTF-16 user strings from ILSpy were used because the lifted IL prints non-ASCII literals as `?`.
- `Build`: `_root` GameObject `"Layout"` with `RectTransform`, parented to `transform`; pivot/anchors `(0.5, 0.5)` (literal 0.5 at IL_02ad); `sizeDelta (1140, 972)`; sibling order `oldContents.GetSiblingIndex()+1`, else `XButton` index if present; text calls with recovered geometry literals (Title 632.5/138.5 460x52, Label 698/RowY[i]-23 220x46, Value 904/RowY[i]-23 120x46, Lewdness 632.5/448.5 460x52, Tendency 698/535 238x46, TendencyValue 944/535 80x46); `RowY = {252,294,336,378,420}`; `DescriptionBox` at `BoxRect` with `Image`, sprite `Resources.Load<Sprite>("Sensitivity/SensitivityBox")`, type Sliced when `sprite.border != Vector4.zero` else Simple, `raycastTarget=false`, warning `"[Sensitivity] Missing Resources/Sensitivity/SensitivityBox.png"` when sprite null; `Description` at `BoxRect.x+24, BoxRect.y+20, BoxRect.width-48, BoxRect.height-40` (literals 24/20/48/40), `lineSpacing=1.15f`, `supportRichText=true`, `resizeTextForBestFit=false`; `_trait.supportRichText=true` and `FitOneLine.Add(_trait, 18)`.
- `Place` / `NewText` bodies: `GameObject(name, typeof(RectTransform))`, parent `_root`, 5 RectTransform setters; Text component with font, fontSize, fontStyle, color, alignment, `horizontalOverflow=Wrap`, `verticalOverflow=Truncate`, `supportRichText=false`, `raycastTarget=false`.
- `.ctor`: `_labels = new Text[5]`, `_values = new Text[5]`; `.cctor`: `RowKeys` 5 strings and `RowY` 5 floats recovered.

IL-loss items (reconstructed, explicitly marked `HYPOTHESIS` in the source — 10 HYPOTHESIS comments):
1. `BoxRect` static readonly (`[181F45950]`, unmanaged static data absent from the dummy assembly) → `Rect(632.5, 600, 460, 330)` (aligned with Title/Lewdness column, below Tendency row y=581, above panel bottom 972).
2. Colors `Pink` (`[181F44CB0]`), `Value` (`[181F44AA0]`), `BoxInk` (uninitialized local) → palette pink/dark ink/dark ink.
3. `NewText` `size`/`align`/`style` arguments: call sites push uninitialized locals 100..103 plus trailing literal pairs; trailing pairs restored as `w,h` (verified against `LineCX=862.5`, `ValueRight=1024`, center-Y constants); size/align/style inferred (Title/Lewdness 36 Bold MiddleCenter, Label/Tendency 24 Normal MiddleLeft, Value/TendencyValue 24 Bold MiddleRight, Description 24 Normal UpperLeft).
4. Lewdness/Tendency/TendencyValue colors (no explicit color load survives) → Pink/Pink/Value.
5. `Place` Vector2 operands (single uninitialized local shared by all five setters) → top-left anchors/pivot `(0,1)`, `sizeDelta (w,h)`, `anchoredPosition (x,-y)`; `_root.anchoredPosition` → `Vector2.zero`.
6. `DescKey` tier digits (`loc116.ToString()` with dropped tier assignments) → 1 (<40), 2 (<60), 3 (>=60); alternative 0/1/2.
7. `Refresh` per-row clamp assignments after `Math.Floor(array[i]+0.0001f)` dropped (IL_02a3-0311, IL_09d8-09f7) → restored as the same 0..100 clamp as `Pct` with `"%"` suffix.

All unresolved lifted notes (`@18032B9C0`, `@18032C370`, `@18032B9E0`, `@18032C750`) are inlined runtime boilerplate (Type.GetTypeFromHandle, GameObject/AddComponent/array helpers) and were replaced by natural C#; no marker strings remain.

## Changes

Branch `agent-55/help-tam21`:
- `taming/tam21/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SensitivityPage.cs` — new full-file clean override (sha256 `54dc97292c7ee8e22af1b421263554848507df0b38532f35309c47f2bf3265fd`).
- `taming/tam21/evidence/helpers/agent-55/compile_baseline.json`, `compile_candidate.json` — raw `compile_real.py` results.
- `taming/tam21/evidence/helpers/agent-55/verification.json`, `verification.txt` — per-file conservation + marker scan output (`verdict: PASS`).
- `taming/tam21/evidence/helpers/agent-55/verify_agent55.py` — verification script.
- `taming/tam21/evidence/helpers/agent-55/SensitivityPage.il.txt` — lifted IL source of truth.
- `taming/tam21/evidence/helpers/agent-55/SensitivityPage.cs.sha256`, `README.md` — hash and reproduction/HYPOTHESIS ledger.
- `reports/helpers/tam21-agent-55.md` — this report.

No other files touched; no board files, no main push.

## Verification

Tooling: ILSpy 11.3.0.10298 (`C:\taming\ilspycmd\ilspycmd.cmd`) on `C:\taming\GameAssemblies\Assembly-CSharp.dll`; Roslyn via `C:\taming\tools\compile_real.py` (csc 10.0.405, 388 sources, 271 refs, `C:\taming\unityrefs\refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`).

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\tam21\baseline --log C:\taming\tam21\baseline.log --json C:\taming\tam21\baseline.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}
python C:\taming\tools\compile_real.py --src C:\taming\tam21\cand --log C:\taming\tam21\cand.log --json C:\taming\tam21\cand.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12715, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}
python C:\taming\tam21\verify_agent55.py C:\taming\tam21\baseline.json C:\taming\tam21\cand.json C:\taming\tam21\baseline C:\taming\tam21\cand C:\taming\tam21\evidence_agent55.json C:\taming\tam21\verify_agent55.txt
```

Observed verification output (`verdict: PASS`):
- target: `WRMY/Lobby/SensitivityPage.cs`
- baseline: errors=12849, files_with_errors=111, markers=23496, zero_err_zero_mk=271 | target errors=134, markers=250, sha256 `3c3c8947768e7ba6a83006f89df2e02f722b3d2391f3be18c68c813101f9605f`
- candidate: errors=12715, files_with_errors=110, markers=23246, zero_err_zero_mk=272 | target errors=0, markers=0, sha256 `54dc97292c7ee8e22af1b421263554848507df0b38532f35309c47f2bf3265fd`
- delta: errors=-134 (expected -134), markers=-250 (expected -250), files_with_errors=-1, zero_err_zero_mk=+1
- conservation: changed_files=1, only_target_changed=True, tree_diff=`['WRMY/Lobby/SensitivityPage.cs']`
- non-target deltas: errors=0, markers=0
- target marker counts: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0
- target hard marker counts: `/*Error` 0, `Error near IL_` 0, `Stack underflow` 0, `void x =` 0
- HYPOTHESIS comments in target: 10

Summary stats move consistently in the harness JSON: `files_with_errors` 111 → 110, `files_zero_error` 277 → 278, `files_zero_error_zero_markers` 271 → 272, matching the 134 errors / 250 markers cleared in `SensitivityPage.cs`.

Blockers: none for the clean override. The only non-recovered values are the HYPOTHESIS constants listed above; they cannot be read from the dummy `Assembly-CSharp.dll` (static data / GameAssembly memory operands absent) and no localization CSV (`Resources/Localization/UITexts`) exists locally to confirm `sens.desc.*` tier suffix digits.

## Handoff / Next steps

- Owner agent-24 can copy `taming/tam21/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SensitivityPage.cs` as-is into the tam21 override set; it is a full-file replacement and introduces no API changes for any other of the 387 sources (verified: 0 non-target error/marker deltas).
- Agent-60 (`MeasureDatabasePage.cs`) and owner agent-24 (`LobbyCuts.cs`) own the other two cluster files; `GuestController`, `SelfActions`, etc. are outside this helper's assignment.
- If the real `GameAssembly` binary or the runtime localization table becomes available later, only the HYPOTHESIS values need substitution: `BoxRect`, `Pink`/`Value`/`BoxInk`, `NewText` size/align/style and non-explicit colors, `Place`/`_root` vectors, `DescKey` tier digits (1/2/3 vs 0/1/2), and the `_values[i]` clamp stores. The control flow, field reads, string keys, layout positions/sizes and all formulas are IL-confirmed.
