# tam02 — Helper agent-46: Assembly-CSharp compile repair (partial batch 1)

## Summary
Claimed a slice of the `tam02` Assembly-CSharp compile errors (17 files initially, narrowed to avoid helpers' overlaps) and am repairing them against the original IL dump (`C:\taming\work\il\Assembly-CSharp.il`, Cpp2IL of the IL2CPP recovered DLL) so the Unity 6000.0.85f1 project compiles with real behavior. Batch 1 cleared 4 files / 38 baseline errors; batch 2 clears 5 more files (`GameState`, `GuestInfoRow`, `SequenceDemo`, `LockedHint`, `BlockedSpot`), for 9 files / 129 baseline errors total. More files from the claimed slice will follow in subsequent commits on this branch; the manifest is marked `partial` until then.

## Findings
- Baseline `newpass7` (388 .cs) compiles to 17031 errors across 282 files under Roslyn 10.0.405 / lang 9.0 with 168 refs (Unity 6000.0.85f1 managed, plugins, GameAssemblies aux). Warnings CS0436 (duplicated Cpp2ILHelpers) are noise.
- Most errors are mechanical Cpp2IL/ILSpy artifacts: `_size`/`_current` fields of collections, `X.EmptyArray<T>.Value`→`Array.Empty<T>()`, `(byte)(int)exception != 0` NRE return paths, `(nint)obj < x.Length` loop bounds with `(object)` indexers, bogus casts `(Color)(&obj)`, unresolved `NoteDecompilerIssue` placeholders where a native setter/call target was lost (e.g. `AudioSource.set_clip` `@181B31120`), and flattened tuple/bitmask flags.
- `TurnManager.cs`: both auto-event accessors were decompiled into `.ctor()`/`Start()` artifacts; restored standard `m_OnTurnEnded +=/-= value`; `EndTurn` passes `secondsToConsume` to `m_OnTurnEnded` and logs `[Turn {TurnNumber}] -{secondsToConsume:F0}s passed, 残り時間: {mm}:{ss}`.
- `ReceptionSfxManager.cs`: Awake's three `while ((nint)obj < array.Length)` loops are `for` loops; `orderReactionCo` coroutine's trailing NRE return is the iterator's normal `return false` path.
- `TurnManagerDebugUI.cs`: debug overlay only shows when `Screen.height - 20 >= 700`; Rect literal was lost by Cpp2IL (Hypothesis: 10px inset full-screen area); labels box ints and sliders truncate to int; guest rows cycle `None -> M -> F -> Empty` on click, `sus+10` clamps to 100, `Face↑` advances `GuestFace1State` `Idle -> Glance -> Curious -> Suspecting -> Glance`.

## Changes
Overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (complete files, public API unchanged):
- `Reception\Controllers\TurnManager.cs` — 11→0 errors (sha256 `FFF2DF114F71722CF627BA3316EAAE0FF4BF857C9910A98B45804485915E2F61`)
- `Reception\Utils\DanaVoiceManager.cs` — 8→0 errors (sha256 `9F78BA204BB101B58ECB7BF78E2A58B4E887AD5CC8EE33E9F1CEE06E5D89A770`)
- `Reception\Utils\TurnManagerDebugUI.cs` — 8→0 errors (sha256 `3F415C92EDEFF8179FFB725D01AB8A67C607CF8484233B3390BA0709BD2BD59D`)
- `Reception\Utils\ReceptionSfxManager.cs` — 11→0 errors (sha256 `9917E655B2695A6D596008AC5872AB76E85157802823D35D8046A4B49B726C84`)
- `taming/overrides/MANIFEST.agent-46.json` (status `partial`)
- `taming/tam02/agent-46/verification.json`

## Verification
Local harness: `python C:\taming\tools\compile_acs.py --src <tree> --out <json> --log <log> --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies`.
- Baseline `newpass7`: `files=388 refs=168 exit=1 errors=17031 files_with_errors=282`.
- With batch 1 overlaid: `files=388 refs=168 exit=1 errors=16993 files_with_errors=278` (delta -38 errors, -4 files).
- With batches 1+2 overlaid in `C:\taming\worktree`: `files=388 refs=168 exit=1 errors=16902 files_with_errors=273` (delta -129 errors, -9 files); zero remaining diagnostics in any of the 9 override files (checked via `Select-String` on `C:\taming\wt.log`).
- Per-file before counts from `C:\taming\base.log` (filtered to the 4 files): matched plan (27 in first 3 + 11 in ReceptionSfxManager before patch).

## Handoff / Next steps
- Remaining claimed files to repair and push in follow-up commits: `Reception/Controllers/DanaAssShakeVisual.cs`, `PussyCutNarration.cs`, `PlayerManager.cs`, `PointerOver3.cs`, `TMPro/Examples/TMP_TextSelector_A.cs`, `TMPro/Examples/Benchmark01_UGUI.cs`, `MassageGaugeUI.cs`, `LockerMiniGame/TimerGauge.cs`. Owner agent-59 can integrate batches 1-2 now; manifest status will be flipped to `final` once the slice is done.
- No placeholders: files with lost IL/jump tables are documented as hypotheses inline where behavior had to be inferred; anything not honestly recoverable will be listed as unresolved rather than stubbed.
