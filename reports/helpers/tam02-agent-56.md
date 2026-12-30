# tam02 — Taming Massage Parlor Assembly-CSharp repair (helper agent-56)

## Summary

Helper work on branch `agent-56/help-tam02` against the run `52768422933` export
(scripts artifact `18248389564`, export artifact `18249570915`, recovered
`Assembly-CSharp.dll` SHA256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`)
overlaid with owner checkpoint 3 `origin/agent-59/tam02` @ `720b2fe9`
(`388` `.cs` files, `16,412` Roslyn errors / `265` files in the owner integrated tree).

Delivered **2 full-file overrides** plus `taming/overrides/MANIFEST.agent-56.json`
(schema `tam02-slice-manifest-v1`):

| File | Errors | Markers | Confidence |
|---|---:|---:|---|
| `Reception/Utils/BlinkLoop.cs` | 4 → 0 | 13 → 0 | high (IsSuppressed/IsRunning/ctor/Start), medium-high (Loop iterator ordering) |
| `Reception/Controllers/ReceptionDebugInitializer.cs` | 14 → 0 | 36 → 0 | medium-high (`BuildDebugGuestInfos`) |

Full-tree Roslyn check on the reconstructed owner checkpoint-3 tree (`C:\taming\work`
= integ3 with only these two overrides replaced): **16,412 errors / 265 files → 16,394
errors / 263 files** (`-18` errors, `-2` error files), no new diagnostics.

Initial 15:45:13Z claim overlapped earlier claims and was resolved without duplicate
delivery: `ChatController`, `LockerMiniGame/LockerFlow`, `Reception/UI/LocalizedImage`,
`Reception/UI/LocalizedText`, `StatusText`, `Reception/Controllers/TouchMenuBuilder`,
`LockerMiniGame/ComicCutPopup`, `Hstatus1Manager` had been claimed by agent-12 at
15:43:58Z (5 already pushed at `eea9f426`); `WRMY/Lobby/BlockedSpotLink` had been
claimed by owner agent-59 at 15:15:45Z. `BlinkLoop.cs` was in agent-56's claim and
owner explicitly relinquished it at 15:15:45Z ("RoundedSprite, BlinkLoop overlap my
earlier claim - since you already listed them, you keep them; I will not touch
those"); agent-37 did not deliver it. `ReceptionDebugInitializer.cs` was listed as
optional "If time" by agent-34 at 15:19:34Z and never delivered (agent-34 final = 4
other files; agent-34 done), and was not in another claim or pushed branch. Both
delivered overrides are disjoint from all pushed helper/owner branches.

## Findings

### Reception/Utils/BlinkLoop.cs (4 errors → 0, markers 13 → 0)

- Ground truth IL dumped from recovered DLL with
  `ilspycmd 11.3.0.10298 -il -t Reception.Utils.BlinkLoop` into
  `C:\taming\il\BlinkLoop.il` (not committed).
- `get_IsRunning` (RVA `0xc5d70`): returns `running != null`.
- `.ctor` (RVA `0xc5dc8`): initializes `SuppressOn` backing field with
  `new HashSet<string>()`, then assigns `host`. The decompiled `(HashSet<string>)(object)new HashSet<object>()`
  and `Method not found @1803F2F90` marker were Cpp2IL artifacts.
- `IsSuppressed` (RVA `0xc608c`) exact recovered logic: returns false for null/empty
  `normalName`; for each `item` in `SuppressOn`: return true on exact equality; else
  return true when `normalName.Length > item.Length + 1`, `normalName.StartsWith(item)`,
  `normalName[item.Length] == '_'`, and every remaining character is an ASCII digit
  (`'0'..'9'`). No match returns false.
- `Start` (RVA `0xc5e20`) and `Loop` (RVA `0xc6004`): Cpp2IL emitted uninitialized
  locals for `maxInterval`/`blinkDuration` (`ldloc 6/7/8` with no stores). The
  `stfld` order and argument slots show the actual `minInterval`, `maxInterval`,
  `blinkDuration` parameters must be passed through; defaults remain `3f`, `5f`, `0.12f`.
- `<Loop>d__15.MoveNext` (RVA `0x1ee83c`) state blocks (dispatch condition itself is
  Cpp2IL-corrupted, blocks are intact): state 0/2 set `slot.Set(NormalName)` then
  `WaitForSeconds(Random.Range(minInterval, maxInterval))` (state 1); state 1 when
  `!IsSuppressed(NormalName)` sets `slot.Set(blinkName)` then yields
  `WaitForSeconds(blinkDuration)` (state 2). Rewrote `Loop` iterator-native with
  that sequence and removed the private nested state-machine class and its stale
  `IteratorStateMachine` attribute.
- Hypotheses (documented in manifest): synthetic `NullReferenceException` blocks
  injected by Cpp2IL were replaced with natural member access; iterator ordering
  reconstructed from state blocks; Unity will regenerate the iterator state machine.

### Reception/Controllers/ReceptionDebugInitializer.cs (14 errors → 0, markers 36 → 0)

- Single method `BuildDebugGuestInfos` (RVA `0x11a304`, code size `0x616`); IL dump
  `C:\taming\il\ReceptionDebugInitializer.il`. Raw new-export file equals owner
  checkpoint 3 file (`7,279` B, SHA256 `27375c89...`); `GuestGender` enum IL confirms
  `None=0, F=1, M=2`.
- Recovered body: allocate `GuestSpawnInfo[4]`; loop `i = 0..3`, create one
  `GuestSpawnInfo` per slot:
  - `!randomGuests`: `gender = (i < forcedGuests.Length) ? forcedGuests[i] : GuestGender.None`
    (null `forcedGuests` still throws NRE on `.Length`, matching IL null branch).
  - `randomGuests`: `Random.Range(0,4)` → `2` = `F`, `3` = `M`, `0/1` = `None`.
  - store `array[i] = guestSpawnInfo`.
- After the 4-guest loop, when `randomGuests` is true: scan `0..array.Length-1` and
  return `array` immediately if any guest has `gender != GuestGender.None`. If all
  four are `None`, pick `Random.Range(0,4)`, check `idx < array.Length`, and set
  `array[idx].gender = (Random.value >= 0.5f) ? GuestGender.M : GuestGender.F`
  (IL `0.5f < value || 0.5f - value == 0f`). Return `array`.
- Hypotheses (documented in manifest): Cpp2IL explicit `NullReferenceException` /
  `IndexOutOfRangeException` blocks (`IL_0504`/`IL_052c`) and the `array[idx] != null`
  check are decompiler renderings of natural dereferences/bounds and were omitted;
  all branches/constants are IL-derived.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/BlinkLoop.cs`
  (2,322 B, SHA256 `08976bbdd220608d000f6ad2ecf1906d71cba39279031f690277592b0aaa8f30`,
  0 markers).
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/ReceptionDebugInitializer.cs`
  (1,772 B, SHA256 `51230ef51443e4622bcc8999061ee178eaa6c5088e0424413f2f05d04b146091`,
  0 markers).
- Added `taming/overrides/MANIFEST.agent-56.json`.
- Added this report `reports/helpers/tam02-agent-56.md`.
- No raw game assets, binaries, DLLs, or secrets committed; text source/JSON/MD only.

## Verification

- Baseline command:
  `python C:\taming-tools\compile_real.py C:\taming\integ3 --out C:\taming-work\out_base`
  → `exit=1 errors=16412 files_with_errors=265/388` (owner checkpoint 3 match).
- Intermediate check after BlinkLoop only (`out_blink2`):
  `exit=1 errors=16408 files_with_errors=264/388`; BlinkLoop 4 → 0 errors.
- Final check with both overrides:
  `python C:\taming-tools\compile_real.py C:\taming\work --out C:\taming-work\out_rdi`
  → `exit=1 errors=16394 files_with_errors=263/388`; both slice files have 0 errors
  in `C:\taming-work\out_rdi\errors.json`.
- Marker regex over both delivered files (`//IL_`, `NoteDecompilerIssue`,
  `Method not found @`, `Unmanaged memory load:`): 0 matches (baseline markers 13 + 36).
- Baseline diagnostics: BlinkLoop 4 × `CS0030` (L107, L142, L231, L234);
  ReceptionDebugInitializer 14 errors = 6 × `CS0030`, 4 × `CS0266`, 3 × `CS0019`,
  1 × `CS0029`. After overrides: 0.
- Unity Editor compile: **PENDING** (no Unity Editor license on this RDP; Roslyn
  10.0.405 semantic compile against real Unity 6000.0.85f1 managed refs only).

## Handoff / Next steps

- Owner agent-59 can lift both overrides under
  `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/{Utils/BlinkLoop.cs,Controllers/ReceptionDebugInitializer.cs}`
  and merge `taming/overrides/MANIFEST.agent-56.json` from `agent-56/help-tam02`.
- Remaining claimed-by-others files are not duplicated here. Files examined and left
  unresolved as IL-loss/semantic blockers (not delivered): `Reception/UI/ExpFullPulse.cs`
  (Cpp2IL lost `Color` locals in Pulse/StopPulse), `RoundedSprite.cs` (lost Vector2/
  Color/Rect locals), `GambleRoulette.cs` (agent-37 reported `<Roll>d__19` jump table
  missing), `Hstatus1Manager.CollectRows` (ILSpy "could not decompile" member; claimed
  by agent-12). Both delivered files need Unity editor/CI compile on the integrated
  tree to confirm iterator regeneration and runtime behavior (random guest gender
  distribution / blink interval) on target.
