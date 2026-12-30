# tam02 — agent-45 helper report: Assembly-CSharp IL-broken script repair (partial WIP)

## Summary

HELPER slice on branch `agent-45/help-tam02` against the NEW IL-recovery export from run 52768422933 (`taming-unity-export` 18249570915, `taming-scripts` 18248389564; `Assembly-CSharp.dll` sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`).

**This is an incremental partial delivery** — more files from the assigned slice are being repaired and will be appended in follow-up commits.

Delivered so far (3 files, each now compiles with 0 Roslyn diagnostics):

| File | Baseline errors | After |
|---|---:|---:|
| `ArinHonorific.cs` | 14 | 0 |
| `ArinIdleTalk.cs` | 2 | 0 |
| `Reception/Controllers/OrderMenuBuilder.cs` | 3 | 0 |

Full-tree compile harness on the owner-integrated 388-file tree: **16,412 errors / 265 files -> 16,393 errors / 262 files** (delta -19 / -3; only these three files claimed).

## Findings

- `ArinHonorific.cs`: rewritten from recovered IL. The Hangul final-consonant check lost an x86 `imul ecx` in Cpp2IL; reconstructed from the preserved Hangul range guard `(uint)(21504 + c) <= 11171u` as standard `(c - 0xAC00) % 28 != 0`. Rewrote `Apply`, `Name`, `HasFinalConsonant`, `Level`, and the closure `<>c__DisplayClass3_0.<Apply>b__0`; removed all `NoteDecompilerIssue`/`NullReferenceException` artifacts.
- `ArinIdleTalk.cs`: fixed the two `NullReferenceException` cast artifacts in the `<TalkRoutine>d__6` state machine to `throw new NullReferenceException();`. Owner wip version had additional Cpp2IL markers still present (5 IL warnings, 18 NoteDecompilerIssue calls) — compiles cleanly, semantic cleanup pending in next pass.
- `Reception/Controllers/OrderMenuBuilder.cs`: fixed the `RemoveAll` predicate delegate type (`Predicate<object>` / lambda parameter mismatch) to `Predicate<MenuEntry>` and replaced the `NullReferenceException` cast artifact with a throw. Remaining Cpp2IL markers noted for cleanup.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinHonorific.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinIdleTalk.cs`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/OrderMenuBuilder.cs`
- `taming/overrides/MANIFEST.agent-45.json`
- `reports/helpers/tam02-agent-45.md`

## Verification

Local Roslyn 10.0.405 harness (`C:\taming\tools\compile_acs.py`, 388 files, 168 refs, Unity 6000.0.85f1 refs + real Unsafe.dll). Error delta -19 matches the three files' baseline error counts; zero diagnostics remain in these files.

## Handoff / Next steps

Remaining assigned files in progress: `DanaArmSelector`, `MeasureBody`, `MapHitArea`, `MapClickGuard`, `LockerLobbyReturn`, `LockerEntryDoor`, `ArinStandingLook`, `BraPeekSlider`, `TipToast`, `LicenseMenu`, `StrainResolver`.
