# tam10 round-2 IL red-flag audit (agent-29)

Date: 2027-01-01. Scope: the 12 overrides on `origin/agent-9/tam10`
@ `9666764192ece8a4a756bc25f46fcdb88ac0b04e` (same files/bytes as the 12-file
overlay in `overlay_manifest.json`). Motivation: round-1 AOM review found two
defects that the 0-error/0-marker gate could not see — (1) `default` values for
Cpp2IL-uninitialized iterator locals (`ConfirmRoutine` `rageContext`/`caughtIndex`)
and (2) a Cpp2IL null-check `newobj NullReferenceException` mis-rendered as
`return` (`GetOrderLabel`). This audit scans all 12 overrides for the same two
classes.

## Method

- IL source: `ilspycmd -il` dumps of the recovered `C:\taming\dll\Assembly-CSharp.dll`
  (Cpp2IL-recovered IL; **not** the original native Taming binary — no original
  `GameAssembly.dll`/`global-metadata.dat`/APK exists on this RDP, so native
  operands/jump tables the recovered IL lost cannot be resolved here).
- Dumps used: `C:\taming\il\{ActionOrderManager,CommandBox,CommandRegistry,DanaController,MTimingBar,OrderMenuBuilder,WomenRoomGate}.il.txt`
  plus fresh dumps in `C:\taming\r2\{ArinIdleTalk,CharacterInteractionMenu,ConfirmWindowManager,DanaVoiceManager,CommandDefinition}.il.txt`.
- Scripted scans:
  1. `newobj System.NullReferenceException::.ctor()` followed within 14 IL lines
     by `ret` and no `throw` ("NRE-as-ret": Cpp2IL rendering of an implicit
     null-dereference throw branch).
  2. Per method: locals loaded (`ldloc`) but never stored (`stloc`) — the
     uninitialized-local pattern behind the round-1 `ConfirmRoutine` defect.
  3. Text scan of all 12 overrides for `new NullReferenceException`,
     `default`, `return null`, `(Text)(object)`, and `HYPOTHESIS`/`PARTIAL`
     markers.
- Each hit was checked against the corresponding override method; only concrete
  differences are listed below.

## Scan counts

| Type (IL dump) | NRE ctor sites | NRE-as-ret sites | load-without-store locals |
|---|---:|---:|---:|
| ActionOrderManager | 33 | 21 | 50 |
| ArinIdleTalk | 2 | 2 | 9 |
| CharacterInteractionMenu | 9 | 2 | 19 |
| ConfirmWindowManager | 0 | 0 | 1 |
| DanaVoiceManager | 4 | 0 | 4 |
| MTimingBar | 21 | 1 | 50 |
| WomenRoomGate | 8 | 5 | 4 |
| CommandRegistry | 1 | 1 | 27 |
| DanaController | 7 | 3 | 19 |
| OrderMenuBuilder | 2 | 2 | 0 |
| CommandBox | 11 | 3 | 27 |
| CommandDefinition | 0 | 0 | 3 |

## Per-file findings

- **ActionOrderManager** (reviewed in round 1, `NOTES.md` there): 2 real defects
  fixed (`ConfirmRoutine` args, `GetOrderLabel` throw). Remaining NRE-as-ret
  sites are null-check throw branches reconstructed as normal C# null flow or
  documented `throw new NullReferenceException()`; remaining uninit locals are
  reviewed HYPOTHESIS items (13 source comments + ctor Color comment).
- **ArinIdleTalk**: 2 NRE-as-ret sites are in `CanTalk` (`SleepCutController`/
  `Object` null-check branches for dropped native lookups). Override restores
  the null-guard control flow (`return false` when the lookups are null); no
  semantic defect found. `a51` IL review PASS.
- **CharacterInteractionMenu**: uninit locals in `BuildArinOptions` /
  `BuildDanaOptions` (`local[22]`, `local[30]`, `local[32]`) are array-element
  temps read by `stelem` right after array allocation; override writes normal
  array initializers. `a51` IL review PASS.
- **ConfirmWindowManager**: no NRE sites; single uninit local is the documented
  `b__11_1` callback HYPOTHESIS (source comment lines 63/91). `a51` PASS.
- **DanaVoiceManager**: no NRE-as-ret; documented `Awake` foreach IL loss. `a51` PASS.
- **MTimingBar**: 1 NRE-as-ret is `<Run>d__17.MoveNext` at IL_0779, the null
  check before `transform.SetAsLastSibling()` (IL_0754-0758). Override calls
  `SetAsLastSibling()` directly on the transform, so a null transform throws
  naturally — faithful. Layout/easing numeric inferences are disclosed
  HYPOTHESIS items (checked by a27 round 2).
- **WomenRoomGate**: 5 NRE-as-ret sites are Cpp2IL null checks in
  `SpotKey`/`DoorSpotImage`/`FacingDoorSprite`/iterators; override uses ordinary
  null guards and returns null. `get_CanEnter` `local[2]` is the loop-result
  bool (override returns `false` after the loop). 3 explicit IL-loss hypotheses
  remain (`Blocked` callback, `womenRoomBargedDay`, display-class `this`).
  `a51` IL review PASS with those disclosures.
- **CommandRegistry**: 1 NRE-as-ret is `Get(string)` IL_0043-IL_0050, the
  `commands == null` check before `commands.TryGetValue`. Override returns
  `null` on that path (`CommandRegistry.cs:64-70`) instead of throwing; only
  reachable if `EnsureInitialized()` failed to create the table, so this is a
  benign defensive deviation, noted not fixed. The 24 non-object uninit locals
  in the `Build*` methods are the lost `CommandDefinition` ctor operands
  (`costSeconds`, `reaction`, `isLewd`), explicitly documented as HYPOTHESIS in
  the override header (`cost=5`, default reaction, `isLewd=true`) and in
  `HYPOTHESES.md`. Since a27's `CommandDefinition` ctor now stores these
  arguments, these values are live at runtime and remain a runtime-fidelity
  check item (not a compile/blocker item).
- **DanaController**: 3 NRE-as-ret sites in iterator / `AnalyzePose` /
  `HeadSlotHas`; the `HeadSlotHas` (IL_00dd) and `FindFirstMatch` uninit locals
  are foreach-enumerator artifacts and the override uses `foreach` over
  `State.headSlot.GetAllNames()` / slot names, matching IL. `a51` did not
  review this file (compile-verified only); this audit is a spot check, not a
  full line-by-line review of all 1,114 lines.
- **OrderMenuBuilder**: 2 NRE-as-ret sites: `<Build>b__0_0` `e == null` check
  (override uses `x => ...` style lambda, natural null behaviour) and `Build`
  IL_0abf. The three lost-switch methods remain HYPOTHESIS (see below).
- **CommandBox**: 3 NRE-as-ret sites are `<HandleEntryClick>b__0` (`e == null`
  before `e.id == entryId`, IL_003a-0047), an iterator, and
  `get_IsInputLocked` (IL_0125); all are Cpp2IL null-check artifacts, override
  behaviour is ordinary null-guarded C#. `BuildOrderMenu`/`BuildTouchMenu`
  `local[18]`/`local[19]` are artifacts around the lost `new MenuEntry("order.cancel",
  "cmd.cancel", 0)` / `"touch.cancel"` construction (IL 5265-5275 shows the literal
  fields); override constructs exactly those values. `HandleOutfitChange`
  `local[3]` is the `int.TryParse(..., out int result)` result; override matches.
  BuildOrderMenu/BuildTouchMenu add `manager != null` guards not present in IL
  (IL dereferences `GameStateManager.Instance.State` directly) — defensive only.
- **CommandDefinition**: no NRE sites; 3 uninit locals were in the old work
  ctor (which ignored the parameters); a27 round-2 override now assigns
  `this.costSeconds = costSeconds; this.category = category; this.reaction =
  reaction; this.isLewd = isLewd;` (dumped IL shows `.param [6] = bool(true)`),
  fixing the earlier round-1 caveat.

## OrderMenuBuilder omitted-entry cross-reference

The override's `AddPoseTransitions`/`AddIfAllowed`/`IsPoseAllowed` switches lost
their native jump tables in recovered IL (image offsets `0x47FBE4`, `0x47F69C`,
`0x4803A8`). Cross-checking order IDs:

- `CommandRegistry` override registers 36 `order.*` IDs; `OrderMenuBuilder`
  override contains 28 of them literally; none are extra.
- 8 registry IDs do not appear literally in `OrderMenuBuilder`:
  `order.B1_to_B_voluntary`, `order.B_to_B1_voluntary`, `order.B_decline_blowjob`,
  `order.anal_clench`, `order.dildo_push_out`, `order.fellatio_accept`,
  `order.player_masturbate`, `order.vibe_push_out`.
- In the baseline tree the three omitted entries from the owner's notes
  (`order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`) occur only in
  `CommandRegistry.cs`; `order.B_decline_blowjob` also occurs in
  `CommandExecutor.cs` and `SuspicionCalc.cs`. The other five are non-pose
  commands handled outside `OrderMenuBuilder` (CommandExecutor / MenuRegistry /
  CommandBox). This is consistent with the owner's PARTIAL blocker note: the
  lost switch arms are the only place the two voluntary IDs could be emitted,
  and they cannot be proven without the original native binary or runtime
  evidence.

## Additional finding: newer AOM override from agent-11

`origin/agent-11/help-tam10` (commit `6266fce3`) carries
`ActionOrderManager.cs` sha256 `1d8bf4f8a465b684eb966c04a46d76144e6bed50653cafe7b687a9fac6e0a13a`
(54,201 B / 2,090 lines) = owner branch's `CB1C89C8...` plus:

1. `GetOrderText` / `GetOrderBackground`: drop the `orderTexts == null` /
   `orderBackgrounds == null` early-return guard so a null array throws NRE as
   in IL. Confirmed in `il/ActionOrderManager.il.txt`: `GetOrderText`
   IL_0077-IL_0084 (lines 4846-4849) and `GetOrderBackground` IL_0077-IL_0084
   (lines 4914-4917) are the same Cpp2IL mis-rendered throw pattern as the
   `GetOrderLabel` defect fixed in round 1.
2. A HYPOTHESIS comment on `GetSelectedParts` (`list.Add(info.part)` when Cpp2IL
   dropped the enumerator/Current loads).

I compiled the owner overlay with this AOM substituted
(`compile_after_a11_variant.json`): identical totals
13,127 / 128 / 260 / 238, 26,122 markers, and identical per-file maps to the
owner branch. It is an optional IL-fidelity follow-up, not a blocker: the owner
branch's `CB1C89C8` already meets the 0-error/0-marker gate.

## Conclusion

No new compile-blocking or clear runtime-showstopper defect was found in the
non-AOM overrides beyond the hypotheses already documented in source and
`taming/tam10/HYPOTHESES.md`. Open fidelity items are the documented
OrderMenuBuilder PARTIAL (native jump tables unavailable), CommandRegistry
hypothesis cost/reaction/isLewd values (now live through CommandDefinition),
and the other runtime-pending HYPOTHESIS items. No Unity PlayMode/PS4 runtime
was run on this RDP.
