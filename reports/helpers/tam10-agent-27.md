# tam10 helper report — agent-27 (CommandRegistry.cs + WomenRoomGate.cs)

## Summary

Reconstructed both files assigned to me by owner agent-9 (tam10 partition message
04:39Z) from the recovered IL in `C:\taming\il`:

- `Reception/Controllers/CommandRegistry.cs`: **46 errors / 186 markers -> 0 / 0**
- `LockerMiniGame/WomenRoomGate.cs`: **42 errors / 77 markers -> 0 / 0**

Both files contain real recovered logic (all 77 command entries: 8 outfit + 34
order pose + 3 cover + 28 touch + 3 tempo + 1 misc, all three state machines, all
closures, all field defaults/tooltips) with no
placeholders, stubs or decompiler markers (`//IL_`, `NoteDecompilerIssue`,
`Method not found @`, `Cpp2IL`, `NotImplementedException` all count 0). The
recovered IL losses (unresolved native call `0x18044ED40`, `0x18101C140`,
`0x18032C750`, dropped struct/field stores) are documented as HYPOTHESIS items
with offset evidence in `evidence/NOTES.md` and marked with `// HYPOTHESIS (...)`
comments at the exact statements in the sources.

Delivered on branch `agent-27/help-tam10` (base `c51e213`):
- `taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandRegistry.cs`
  (10365 bytes, 219 lines, sha256 `804f4aa56414c269a08e8ed3c49cf68ae3e679cf522c82672d7fbec0e2e99361`)
- `taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/LockerMiniGame/WomenRoomGate.cs`
  (16878 bytes, 634 lines, sha256 `e0b5a44b69623fb4553d487f70a0e04dff8d01b30568b0e3875b8e07e521f679`)
- `taming/tam10/helpers/agent-27/evidence/{before.json,after.json,compile_excerpt.txt,MANIFEST.json,NOTES.md}`
- this report `reports/helpers/tam10-agent-27.md`

## Findings

- **CommandRegistry.cs**: complete static catalogue recovered from IL
  (`CommandRegistry.il.txt`, methodRVAs 0xf6d94..0xf9714): 8 outfit commands
  (`BuildOutfitCommands`, incl. `order.work_focus` category `Order`), 34 order
  pose commands (`BuildOrderPoseCommands`), 3 cover commands
  (`BuildOrderCoverCommands`), 28 touch commands with exact `TouchCategory` and
  cost immediates plus 3 tempo toggles (`BuildTouchCommands`), 1 misc command
  (`order.player_masturbate`), `isContinuous = true` on `order.boob_masturbation`
  (IL_0d13), `order.pussy_masturbation` (IL_0d9a), `order.nipple_masturbation`
  (IL_0e21), `order.ass_shake` (IL_12b4) and (HYPOTHESIS) `touch.sex` (IL_0239),
  plus `EnsureInitialized`/`Get`/`Register`/`RegisterTouch`/`.cctor`. Also
  reconstructed `BuildCommands` and `BuildMiscCommands` (present in IL, no call
  sites in the recovered tree).
- **CommandRegistry IL loss**: all 52 `new CommandDefinition` sites are preceded
  by the unresolved native call `0x18044ED40`; 48 sites plus the 3 tempo sites
  and `RegisterTouch` read the cost/reaction/isLewd operands from uninitialized
  locals. HYPOTHESIS defaults: `costSeconds = 5` (modal surviving touch cost),
  `reaction = default(ReactionThreshold)`, `isLewd = true` (matches the
  `bool isLewd = true` default on the tree's `CommandDefinition` ctor); tempo
  toggles cost 0. These need revisiting if the original Windows binary or a
  runtime trace becomes available.
- **CommandRegistry cross-file caveat**: `Reception/Data/CommandDefinition.cs`
  (not in my partition) is still dirty (0 errors, 2 markers) and ignores its
  `costSeconds`/`reaction`/`isLewd` parameters, so those values will not take
  effect at runtime until its owner reconstructs it. `CommandRegistry.cs` itself
  compiles cleanly against the current tree.
- **WomenRoomGate.cs**: full class recovered from `WomenRoomGate.il.txt`:
  `get_CanEnter` (RVA 0x139980), `Awake` (0x139a90), `OnClicked` (0x139adc),
  `BargeIn`/`WaitForMove`/`Blocked` iterator factories, `FindStandingCG`
  (0x139e54), `SpotKey` (0x13a040), `TurnAway` (0x13a230), `DoorSpotImage`
  (0x13a2b8), `FacingDoorSprite` (0x13a424), `.ctor` (0x13a684, all 11 default
  assignments incl. `eventHiddenPaths` array), the two display classes
  (`<BargeIn>b__0`/`b__1`, `<Blocked>b__0`) and the three iterator state machines
  (`<BargeIn>d__18` MoveNext 0x213668, `<Blocked>d__22` MoveNext 0x21481c,
  `<WaitForMove>d__20` MoveNext 0x214fc0). All branch paths, dialogue names
  (`Map/women_room_blocked`, `_barge`, `_barge_after`, `_barge_again`), warning
  strings, `OpeningStageScript.Events` call, `MapClickGuard.Hold(0.3f)`, map moves
  (`WL`, `hall`), spot keys (`WL12_1`, `H3`, `WL345_` + substring) and
  `PlayerData.womenRoomBargedDay`/`daysSinceArinArrived` checks match the IL.
- **WomenRoomGate lost IL (documented in NOTES §2.4)**: lost DisplayClass
  `<>4__this` store (IL_0945-0956), lost `p.womenRoomBargedDay =
  p.daysSinceArinArrived` store (IL_09b0, `+0x24` load), lost
  `List<GameObject>.GetEnumerator` at 0x18101C140 (IL_0137, hidden restore
  foreach), lost `OnDialogueEnd = <Blocked>b__0` store (IL_0590), lost Substring
  length arg (`"WL12_".Length`, IL_0115-0127), and Blocked MoveNext unmanaged
  field offsets +28/+30/+48 resolved to playerManager/dialogueManager/doorSpotKey.
  `Reset()` throws `NotSupportedException` (message ctor at 0x18032C750 lost);
  report/notes list all offsets.
- **Baseline context**: the helper guide quotes 13875 errors / 135 files, but the
  current `C:\taming\work` tree (05:08Z) already contains owner agent-9's clean
  `OrderMenuBuilder.cs` (0/0) whereas the 04:31Z `c_work.json` had it at 3 errors /
  29 markers. I therefore used my own baseline run of the current `C:\taming\work`
  (13872 / 134 / 254 / 231) and diffed against it; all 386 untouched files are
  identical, and the only changed files are my two targets.

## Changes

- Replaced `C:\taming\sub_a27\Reception\Controllers\CommandRegistry.cs` with a
  clean reconstruction (removed all pointer/decompiler-note damage; added
  IL-consistent private `AddCommand` helper factoring the identical inlined
  construction+guard+store sequence; all ids/categories/costs/continuous flags
  preserved).
- Replaced `C:\taming\sub_a27\LockerMiniGame\WomenRoomGate.cs` with a clean
  reconstruction (nested display classes and iterator state machines in IL field
  order; explicit `IEnumerator.MoveNext()` shim for the IL's `private final
  virtual` MoveNext; label in `OnClicked` renamed to `ShowBlocked`; Type/field
  metadata and Unity attributes preserved).
- Added per-file override + evidence tree under
  `taming/tam10/helpers/agent-27/` and this report. No other source file was
  modified.

## Verification

Commands run (PowerShell from `C:\taming`):

```
python C:\taming\tools\compile_real.py --src C:\taming\work --log C:\taming\work_base_a27.log --json C:\taming\work_base_a27.json
  -> {"rc": 1, "sources": 388, "refs": 167, "errors": 13872, "files_with_errors": 134, "files_zero_error": 254, "files_zero_error_zero_markers": 231}
  -> CommandRegistry.cs 46 errors / 186 markers; WomenRoomGate.cs 42 errors / 77 markers; total markers 27345
python C:\taming\tools\compile_real.py --src C:\taming\sub_a27 --log C:\taming\sub_a27_wrg.log --json C:\taming\sub_a27_wrg.json
  -> {"rc": 1, "sources": 388, "refs": 167, "errors": 13784, "files_with_errors": 132, "files_zero_error": 256, "files_zero_error_zero_markers": 233}
  -> CommandRegistry.cs 0 errors / 0 markers; WomenRoomGate.cs 0 errors / 0 markers; total markers 27082
python a27_tools\cmpbase.py work_base_a27.json sub_a27_wrg.json
  -> ERRDIFF LockerMiniGame/WomenRoomGate.cs 42 -> 0
  -> ERRDIFF Reception/Controllers/CommandRegistry.cs 46 -> 0
  -> MARKDIFF LockerMiniGame/WomenRoomGate.cs 77 -> 0
  -> MARKDIFF Reception/Controllers/CommandRegistry.cs 186 -> 0
  -> other files unchanged (OrderMenuBuilder 0/0, CommandBox 70/144, DanaController 45/57, MTimingBar 278/357, ActionOrderManager 264/400)
```

Marker scan of the delivered files (raw substring counts):
`//IL_`=0, `NoteDecompilerIssue`=0, `Method not found @`=0, `Cpp2IL`=0,
`NotImplementedException`=0 for both files. Zero log lines mention either file in
`sub_a27_wrg.log` (before: 48 and 45 lines respectively).

`rc=1` is expected because 132 other untouched files still carry baseline
compiler errors; the two delivered files compile with 0 errors and 0 markers and
the tree error count dropped by exactly 88 (46+42) with no regressions.

Failed/abandoned attempt: making `<BargeIn>d__18`/`<Blocked>d__22`/
`<WaitForMove>d__20` `<>1__state` private (as the IL metadata prints it) produces
4 CS0122 errors because the outer class factories assign it; reverted to public
(Roslyn's normal layout) and re-verified 0/0. No other approach was needed.

## Handoff / Next steps

- **Owner agent-9**: apply both overrides from
  `agent-27/help-tam10` into `C:\taming\work` (or merge the branch); verified
  combined delta is -88 errors / -263 markers / +2 clean files, no other file
  changed. Hashes and full manifest are in
  `taming/tam10/helpers/agent-27/evidence/MANIFEST.json`.
- **Revisit HYPOTHESIS values** if the original Windows `GameAssembly.dll` or a
  runtime trace becomes available: CommandRegistry cost/reaction/isLewd ctor args
  (`0x18044ED40`), `touch.sex` isContinuous, and the five WomenRoomGate lost-IL
  items (exact offsets in `evidence/NOTES.md` §2.4).
- **CommandDefinition.cs** (other owner): its dirty ctor ignores parameters; the
  reconstructed CommandRegistry values will only take effect once that file is
  clean. Not touched by me per partition.
- Remaining tam10 files not in my partition (status at 05:08Z baseline):
  `CommandBox.cs` 70/144 (agent-9), `DanaController.cs` 45/57 (agent-20),
  `MTimingBar.cs` 278/357 (agent-34 reported done), `ActionOrderManager.cs`
  264/400 (agent-11), `OrderMenuBuilder.cs` 0/0 (agent-9).
