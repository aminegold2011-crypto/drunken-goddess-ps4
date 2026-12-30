# tam02 helper agent-12 - Assembly-CSharp IL repair (partial 2)

## Summary
Repaired 7 full-file Assembly-CSharp overrides from the original IL dump (`Assembly-CSharp.il`) and verified them with the local Roslyn full-tree harness on the owner's 388-file `newpass7` baseline (artifacts 18249570915 / 18248389564, reference DLL SHA256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`).

Full-tree result: **17031 errors / 282 files -> 17012 errors / 276 files**. Six files dropped to 0 errors, root `LocalizedText.cs` cleared 2 pre-existing `CS0122` errors in `MSGInfoController.cs` (5 -> 3), and `ArinLobbyFlow.cs` dropped 94 -> 88 via `ComicCutPopup` visibility widening; **zero new diagnostics** anywhere else.

## Findings
- `LockerMiniGame/ComicCutPopup.cs` baseline error was `return (byte)(int)ex != 0` (`CS0030`) in `MoveNext`; the IL null-failure block is `newobj NullReferenceException; ret`, i.e. Cpp2IL lost the `throw`. Fixed to `throw new NullReferenceException()`. `Init` IL (`RVA 0x135268`, size 476) is `transform as RectTransform` -> `GetComponent<CanvasGroup>` -> throw if `_rt == null` -> `_rest = _rt.anchoredPosition` -> `_ready = true`.
- `ArinLobbyFlow.cs` lines ~1716-1730 directly call `ComicCutPopup.Init()`, assign `IsShown = true`, call `Animate(...)` and touch `_anim`; baseline had them `private`. Widening them cleared all 6 cross-file errors (`CS0122`/`CS0272`).
- Root `LocalizedText.cs` `textKey`/`suffix` are `private` in baseline but `MSGInfoController.Show` assigns both (`CS0122` x2). `SetKey` IL (`RVA 0x64190`, size 36) stores both fields then has one lost call (`0x18056EEA0`) -> `UpdateText()` (only matching instance method, immediate refresh).

## Changes
Overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (manifest `taming/overrides/MANIFEST.agent-12.json`):

- `ChatController.cs` - rebuilt `AddToChatOutput` from IL (RVA `0xbb6e0`, size 608): clears input, formats `DateTime.Now` `HH:mm:ss`, prefixes `[<#FFFF80>...[/color>] `, appends newline to display when non-empty, reactivates input, resets scrollbar; uses public `TMP_InputField.onSubmit` (same event as IL `m_OnSubmit`).
- `LockerMiniGame/LockerFlow.cs` - `IsAloneDay` restored as `calendarDay % 4 == 1` from signed-remainder IL pattern.
- `Reception/UI/LocalizedImage.cs` - `Refresh()` from IL RVA `0xd8f98` size 305: uses `CurrentLanguage` (`+0x2C`), bounds-checks, assigns non-null sprite.
- `Reception/UI/LocalizedText.cs` - `Refresh()` from IL RVA `0xd9284` size 306: `LangManager.T(key)`, then `CurrentData.fontAsset` (`+0x30` -> `+0x20`).
- `StatusText.cs` - `T` returns `{jp,en,kr,tw,cn}`, `S` 5-slot key fallback, `Load` CSV row loop, `Cell` null/empty + `\\n` newline, `Get`/`Pick` clamp with English slot fallback.
- `LockerMiniGame/ComicCutPopup.cs` - all 13 markers removed; `Init`, `IsShown` setter, `Animate`, `_anim` widened to public; `IEnumerator.Reset` throws `NotSupportedException`; `MoveNext` null-failure paths throw `NullReferenceException`; **hypothesis reconstruction** of interpolation/easing and Show/Hide arguments (details below).
- `LocalizedText.cs` (root) - `textKey`/`suffix` public; `SetKey` calls `UpdateText()`; constructor marker removed; **hypothesis** on lost call target.

Hypotheses (unavoidable where IL was destroyed) are recorded per file in `MANIFEST.agent-12.json`; notably `ComicCutPopup.MoveNext` interpolation math and `Show`/`Hide` argument computations were absent from the IL (locals never assigned / easing block empty), reconstructed as linear `Vector2.LerpUnclamped` with `1-(1-t)^2` ease-out and offsets from the field tooltips (`enterOffset` left of rest on show, `exitOffset` right on hide, alpha 0->1 / current->0, `showTime` / `hideTime`). These are not byte-exact and need runtime validation.

## Verification
Commands run (Windows, Python + Roslyn harness at `C:/taming/tools/compile_acs.py`):

```
python C:/taming/work/slice12/build_test.py C:/taming/work/slice12/slice.json
files=388 refs=168 exit=1 errors=17012 files_with_errors=276 secs=3.0
top codes: CS0030=9235, CS0019=2274, CS1061=1900, CS0266=1047, CS0037=826, CS0122=548, CS0029=378, CS0023=280, CS1510=93, CS1503=77, CS0234=48, CS1950=43
applied 7 overrides
```

Per-file `per_file` JSON diff vs baseline (`baseline.json` -> `slice.json`):
- `ChatController.cs 2->0`, `LockerMiniGame/LockerFlow.cs 2->0`, `Reception/UI/LocalizedImage.cs 2->0`, `Reception/UI/LocalizedText.cs 2->0`, `StatusText.cs 2->0` (partial 1)
- `LockerMiniGame/ComicCutPopup.cs 1->0`
- `MSGInfoController.cs 5->3` (`CS0122 2->0`, remaining CS0019x2 + CS0030x1)
- `LockerMiniGame/ArinLobbyFlow.cs 94->88` (`CS0122 33->28`, `CS0272 1->0`)
- No other file changed; no new diagnostics.

SHA256 (override): ChatController `3a925a99...217566ae`, StatusText `fc953535...23a2d6f26`, LocalizedImage `5edfa929...20b512ea`, LocalizedText (Reception.UI) `d0d81075...52407eac`, LockerFlow `f265a96c...2a1215f4`, ComicCutPopup `b72dc3f7e908fc96e112e67cf858e4bee50cfdddc0c47fb5fe103ae8795adfa5`, LocalizedText (root) `be2e8b6a787f9f6428aa4e45bf069de6a8afcbef123775aedf821c2c3ae0a151`.

Override marker check: all 7 files contain zero `NoteDecompilerIssue`/`Cpp2ILHelpers`/`//IL_` occurrences (baseline files had 13 markers in ComicCutPopup, 2 in root LocalizedText).

## Handoff / Next steps
Remaining files I had claimed and did not deliver (exact baseline diagnostics in `newpass7`, unchanged):
- `Hstatus1Manager.cs` - 4 errors (`CS0030` x3 at lines 272/363/392 + `CS0161` line 241 `CollectRows(int)`), 29 Cpp2IL markers; `CollectRows` IL spans ~2910 lines and body was not recoverable in available time.
- `Reception/Controllers/TouchMenuBuilder.cs` - 2 errors (`CS0030` x2: `IsTopExposed` NRE-return artifact and `Build` `return (List<MenuEntry>)6442450944L`); `Build` body (RVA `0x11d460`, 151 bytes) is destroyed with 4 invalid jump targets, requires reconstruction from `CommandRegistry` touch categories (not guessing in this pass).
- `Reception/Controllers/TouchRefuseCoverRules.cs` - 2 errors (`CS0019` x2, `>>` on `(int,int)` tuple at lines 113/364), 48 markers, heavily destroyed body.
- `Reception/UI/StatusHeartsUI.cs` - 2 errors, both `CS0122` on `HeartGauge.shownValue`. `Reception/UI/HeartGauge.cs` was claimed by agent-39 after my initial claim message; I did not override it. Once `HeartGauge` exposes `shownValue` (`internal`/`public`) or is repaired by agent-39, `StatusHeartsUI.cs` should compile with zero errors without needing an override.

Ready for owner integration: branch `agent-12/help-tam02`, 7 overrides + this manifest + report.
