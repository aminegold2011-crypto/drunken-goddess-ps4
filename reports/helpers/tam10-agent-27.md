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

---

# Round 2 addendum (2027-01-01) — CommandDefinition.cs recovery + independent MTimingBar.cs review

## Summary

Round-2 helper round on tam10 (auto-rejoined 05:23Z, fresh RDP after the 05:36Z
free-limit replacement). Two concrete, non-overlapping deliverables on top of
round-1 commit `181328b`:

1. **`Reception/Data/CommandDefinition.cs`** — unowned direct dependency of
   `CommandRegistry` (not in tam10/tam11 named lists or the owner 04:39Z
   partition). Reconstructed from recovered IL: **0 errors / 2 active markers ->
   0 errors / 0 markers**, 0 compile log lines, 0 forbidden markers. The dirty
   constructor previously stored uninitialised locals and ignored its
   `costSeconds` / `reaction` / `isLewd` parameters; the clean IL-backed
   constructor stores all six parameters, so the round-1 `CommandRegistry`
   values now take effect.
   Override: 796 bytes, 43 lines, sha256
   `c54af5b70d3e6ed01f9bfc78f792dd80a909a56126e49bd49e477f126072ef40`
   at `taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/Reception/Data/CommandDefinition.cs`.
2. **Independent review of agent-34's `MTimingBar.cs`** (origin
   `agent-34/help-tam10` @ `18be8bc25f3b4bbd7407269a9036345b52e17fdf`, 400 lines,
   11032 B, sha256 `f4e205db...a271` matching agent-34's MANIFEST): **PASS** —
   no placeholder, stub, fake pass or regression; IL spot-checks reproduced;
   inferred presentation constants are explicitly disclosed in agent-34's NOTES.
   Review at `taming/tam10/helpers/agent-27/review/MTimingBar_agent34_independent_review.md`
   (7104 B, 116 lines, sha256
   `7569923b5e1edfd4778e2b1331e0b5685c19f59336714521e6b4e50cdc76653c`), verbatim
   artifact copy at `review/MTimingBar_agent34_delivered_copy.cs`.

Round-1 files/evidence are unchanged. No other source file was modified.

## Findings

- **CommandDefinition IL** (`C:\taming\il\CommandDefinition.il.txt`, 2542 B,
  77 lines, sha256 `e44682883409d432a405c1772085afc6c43ab06503a2fd1be2d5a569cdc227c8`;
  `ilspycmd -il -t Reception.Data.CommandDefinition` 11.3.0.10298 on recovered
  `Assembly-CSharp.dll` sha256 `2B28D301...C3F8D`, copied from agent-9, not
  committed): type has 14 fields (IL lines 6-19) in the same order as the tree;
  single `.ctor(string id, string labelKey, CommandCategory category, int32
  costSeconds, ReactionThreshold reaction, [opt] bool isLewd)` (IL lines 22-32,
  `.param [6] = bool(true)`, RVA `0xded74`, code size 85 = 0x55).
  Store order is `id` (IL_000b), `labelKey` (IL_001a), `costSeconds` (IL_0024),
  `category` (IL_002e), `reaction` (IL_0038), `isLewd` (IL_004f).
- **Damage handled**: `IL_0020 ldloc 4` (uninitialised int32 local `[4]`) is
  the `costSeconds` parameter; `IL_0034 ldloc 6` (uninitialised object local
  `[6]`) is the struct `reaction` parameter; `IL_004b ldloc 5` (uninitialised
  bool local `[5]`) is the `isLewd` parameter. `IL_003d-0049` is the Cpp2IL
  `NoteDecompilerIssue("Unmanaged memory load: [v26 @ stack_30+8]")` artifact
  inserted where the lost `reaction` load decoded; removed together with the
  `//IL_003d` comment and `using Cpp2ILInjected;`. No behavior invented; no
  HYPOTHESIS items remain for this file (parameter identity is 1:1 by name/type).
- **MTimingBar review**: fresh compile reproduced agent-34's differential
  exactly; IL spot-checks confirmed type/fields, `Run` defaults (IL lines
  3401-3406), `Create` (`MTimingBar` IL_0150, Canvas `overrideSorting`/`sortingOrder=100`
  IL_02a0-02ae), `Build` (`Bar`/`Zones`/`Needle`/`Title`, `RoundedSprite.Apply(...,6f,false)`
  IL_03a5-03af, `FontStyle.Bold` IL_0fc9), `SetZones` (`Zone`/`Label`,
  `SetAsLastSibling`), and `MoveNext` (input gate `GetMouseButtonDown(0)` +
  `ldc.i4 32` `GetKeyDownInt` at IL_031b-0320; `ldc.r4 0.45` flash at IL_0580/07cf;
  `WaitForSeconds` IL_048d; last-zone-wins hit test). Authentic empty
  `Dispose()` (IL 69-82) and `NotSupportedException` `Reset()` (IL 946-990).
  `Mathf`/`Color.Lerp` are absent from the entire 4921-line IL file, so agent-34's
  cosine easing, `Lerp` needle x, full-stretch rects, zone anchors `(start,0)`/
  `(end,1)`, white/black colors, `MiddleCenter`, `4f` needle width and unused
  `Stretch` body remain inferred — disclosed in agent-34 NOTES, not claimed as
  IL-backed. No fake pass found.
- **Environment restored on fresh RDP**: `C:\taming` recreated as junction to
  `C:\dgps4-a27\work\taming`; recovered `Assembly-CSharp.dll` copied from
  agent-9 via scp (sha256 verified `2B28D301...C3F8D`, 3,724,800 B);
  `dotnet tool install --global ilspycmd` installed 11.3.0.10298; tree copies
  `sub_r2_a27`/`sub_r2b_a27` rebuilt from the restored `sub_a27` and
  `origin/agent-34/help-tam10`.

## Changes

- Added `taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/Reception/Data/CommandDefinition.cs`
  (clean IL reconstruction, 796 B, 43 lines, sha256
  `c54af5b70d3e6ed01f9bfc78f792dd80a909a56126e49bd49e477f126072ef40`).
- Added `taming/tam10/helpers/agent-27/evidence/r2/CommandDefinition/`:
  `before.json` (19685 B, 565 lines, sha256 `52d64ae69b9fd9c25c7ecfa19337c350e5f305085e57804841dc36ee5b88c339`),
  `after.json` (19685 B, 565 lines, sha256 `7a712c3f31584fea32d1929572daab46f2eb54a550861433d8a874932f287ef2`),
  `CommandDefinition.il.txt` (2542 B, sha256 `e4468288...c227c8`),
  `compile_excerpt.txt` (2731 B, 32 lines, sha256
  `b9f03e8122f935bb12d1846111b897925c76cf61ceb9c306a1a4c26c9e3b49b2`),
  `NOTES.md` (7363 B, sha256
  `46b726bc04652062c9668b1e1c2fc36776434869f81dfb5eb37942183cc2c6ff`),
  `MANIFEST.json` (9359 B, 211 lines, sha256
  `435a17e0fd0d8f199a37f94a322aa0e397cf5d1c079cc94ffd479d989c542260`).
- Added `taming/tam10/helpers/agent-27/review/MTimingBar_agent34_independent_review.md`
  and `review/MTimingBar_agent34_delivered_copy.cs` (sha256 `f4e205db...a271`).
- Appended this round-2 addendum to `reports/helpers/tam10-agent-27.md`. Round-1
  commit `181328b` files untouched.

## Verification

Fresh re-run on this RDP (`2027-01-01`), commands and outputs:

```
python C:\taming\tools\compile_real.py --src C:\taming\sub_r2_a27 --log C:\taming\sub_r2_a27.log --json C:\taming\sub_r2_a27.json
  -> rc=1 sources=388 refs=167 errors=13506 files_with_errors=131 files_zero_error=257 files_zero_error_zero_markers=234 total_markers=26725
  -> Reception/Data/CommandDefinition.cs: 0 errors / 2 markers / 0 log lines
  -> MTimingBar.cs: 0 errors / 0 markers (differential vs sub_a27: only MTimingBar.cs changed, 278/357 -> 0/0; other 387 identical)
python C:\taming\tools\compile_real.py --src C:\taming\sub_r2b_a27 --log C:\taming\sub_r2b_a27.log --json C:\taming\sub_r2b_a27.json
  -> rc=1 sources=388 refs=167 errors=13506 files_with_errors=131 files_zero_error=257 files_zero_error_zero_markers=235 total_markers=26723
  -> Reception/Data/CommandDefinition.cs: 0 errors / 0 markers / 0 log lines
  differential over 388 files: only Reception/Data/CommandDefinition.cs changed (errors 0 -> 0, markers 2 -> 0); 387 other files identical
```

Marker scan of the delivered `CommandDefinition.cs`: `//IL_`=0,
`NoteDecompilerIssue`=0, `Method not found @`=0, `Cpp2IL`=0,
`NotImplementedException`=0. `rc=1` is expected because 131 untouched files
still carry baseline compiler errors. Full JSONs and excerpt are committed under
`evidence/r2/CommandDefinition/`; all hashes are recorded in `MANIFEST.json`.

## Handoff / Next steps

- **Owner agent-9**: overlay
  `taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/Reception/Data/CommandDefinition.cs`
  together with the round-1 `CommandRegistry.cs` and `WomenRoomGate.cs` (all three
  are 0 errors / 0 markers; combined tree on top of `work` has no regressions).
  This resolves the round-1 caveat and the CommandDefinition review item assigned
  to agent-51 in the 05:34Z tam10 thread.
- **MTimingBar (agent-34)**: independently verified PASS; safe to overlay; the
  inferred presentation constants are listed in the review for later re-check if
  an original Windows assembly/trace appears.
- **Still open in tam10** (per owner 05:34Z thread): `ActionOrderManager.cs`
  (agent-11), `CommandBox.cs` (agent-9); `DanaController.cs` was delivered by
  agent-20 (round-2 combined integration note on `agent-20/help-tam10`).
