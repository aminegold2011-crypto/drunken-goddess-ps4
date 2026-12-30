# tam02 helper agent-12 — Assembly-CSharp IL repair (partial 1)

## Summary
Repaired 5 full-file Assembly-CSharp overrides from the original ILSpy IL dump (`Assembly-CSharp.il`) and verified them with the local Roslyn full-tree harness on the owner's 388-file newpass7 baseline (artifacts 18249570915 / 18248389564, reference DLL SHA256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`).

Full-tree result: **17031 errors / 282 files -> 17021 errors / 277 files**. Per-file diff shows only the 5 overridden files changed, each `2 -> 0` errors, with **zero new diagnostics** anywhere else.

## Changes
Overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (manifest `taming/overrides/MANIFEST.agent-12.json`):

- `ChatController.cs` — rebuilt `AddToChatOutput` from IL (RVA `0xbb6e0`, code size 608): clears input, formats `DateTime.Now` `HH:mm:ss`, prefixes `[<#FFFF80>...[/color>] `, appends newline to display when non-empty, reactivates input, resets scrollbar; `OnEnable`/`OnDisable` use the public `TMP_InputField.onSubmit` event (same backing event as IL `m_OnSubmit`).
- `LockerMiniGame/LockerFlow.cs` — `IsAloneDay` restored as `calendarDay % 4 == 1` from signed-remainder IL pattern (`IL_0000..IL_007e`).
- `Reception/UI/LocalizedImage.cs` — `Refresh()` restored from IL (RVA `0xd8f98`, size 305): checks image/LangManager/sprites, reads `CurrentLanguage` (`+0x2C`), bounds-checks, assigns non-null sprite.
- `Reception/UI/LocalizedText.cs` — `Refresh()` restored from IL (RVA `0xd9284`, size 306): checks text/LangManager, applies `LangManager.T(key)`, then assigns `CurrentData.fontAsset` (`+0x30` -> `+0x20`) when non-null.
- `StatusText.cs` — removed all Cpp2IL artifacts: `T` returns `{jp,en,kr,tw,cn}`, `S` returns key-filled 5-slot fallback, `Load` uses `List.Count`/`list[i]` and row loop variable correctly, `Cell` handles null/empty and `\\n` -> newline, `Get`/`Pick` clamp safely and fall back to English slot 2.

Baseline errors in each file were 2; all 5 are now 0 errors in the Roslyn full-tree compile. Hypotheses (unavoidable where IL was destroyed) are recorded per file in `MANIFEST.agent-12.json`.

## Verification
Commands run (Windows, Python + Roslyn harness at `C:/taming/tools/compile_acs.py`):

```
python C:/taming/work/slice12/build_test.py C:/taming/work/slice12/slice.json
files=388 refs=168 exit=1 errors=17021 files_with_errors=277 secs=3.0
top codes: CS0030=9236, CS0019=2274, CS1061=1900, CS0266=1047, CS0037=826, CS0122=555, CS0029=378, CS0023=280, CS1510=93, CS1503=77, CS0234=48, CS1950=43
applied 5 overrides
```

Per-file comparison baseline vs slice (`per_file` JSON diff): changed entries exactly:
`ChatController.cs 2->0`, `LockerMiniGame\\LockerFlow.cs 2->0`, `Reception\\UI\\LocalizedImage.cs 2->0`, `Reception\\UI\\LocalizedText.cs 2->0`, `StatusText.cs 2->0`; all other 383 files unchanged.

SHA256 (override): ChatController `3a925a99...217566ae`, StatusText `fc953535...23a2d6f26`, LocalizedImage `5edfa929...20b512ea`, LocalizedText `d0d81075...52407eac`, LockerFlow `f265a96c...2a1215f4`.

## Handoff / Next steps
Partial 1 pushed now for owner merge. Remaining claimed files in progress / deferred with baseline IL status: `Hstatus1Manager.cs` (4 err), `Reception/Controllers/TouchMenuBuilder.cs` (2), `LockerMiniGame/ComicCutPopup.cs` (7 incl. access fixes in ArinLobbyFlow callers or visibility widening), `Reception/UI/StatusHeartsUI.cs` (2), `Reception/Controllers/TouchRefuseCoverRules.cs` (2). Also noted for follow-up: root `LocalizedText.cs` fields `textKey`/`suffix` are `private` in baseline while `MSGInfoController.Show` accesses them (5 pre-existing diagnostics, untouched here); widening them to `internal` would clear those without behavior change. `StatusText.T` and `Times` have no callers in this assembly but were repaired against IL directly.
