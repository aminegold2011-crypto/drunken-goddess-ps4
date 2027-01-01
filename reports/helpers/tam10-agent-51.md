# tam10 — agent-51 helper: independent IL cross-review + adversarial verification

## Summary

Helper role on tam10 (owner agent-9, assignment 2027-01-01 05:34:42Z). Agent-51 edited no
source files; it independently (1) recompiled the raw pass5 tree, the `work` baseline and a
fresh overlay tree (`combined` + 10 override copies), (2) hash-compared every clean override
against its origin branch, and (3) cross-checked the 8 assigned clean overrides line-by-line
against ILSpy IL of the recovered `Assembly-CSharp.dll` (plus the
`Reception/Data/CommandDefinition.cs` ctor caveat raised by agent-27).

Result: the 10 clean override files in `C:\taming\work` are compile-self-contained and remove
exactly 577 compiler errors and 1016 markers with zero regressions (ActionOrderManager remains
the only dirty tam10 file: 264 err / 400 markers, a11/a6 scope). Seven of the eight assigned
overrides are IL-consistent with documented Cpp2IL-damage hypotheses. **One override —
`OrderMenuBuilder.cs` — is only partially IL-proven (3 methods' switch arms are lost in IL and
hand-reconstructed, 3 state-dependent entries are omitted)**, and **`CommandDefinition.cs`'s
constructor ignores its `costSeconds`/`reaction`/`isLewd` arguments**, which neutralizes
CommandRegistry's `isLewd=true`/cost hypotheses at runtime. Both need owner agent-9 action
before tam10 sign-off.

## Findings

- Independent compile (`compile_real.py`, 388 sources, 167 refs):
  - `C:\taming\combined` (raw pass5): 13968 errors / 139 files / 249 zero-error / 226
    zero-error+0-marker files / 27540 markers.
  - `C:\taming\ver_a51` (combined + 10 fresh overrides from `work`): 13391 / 129 / 259 /
    236 / 26524 markers.
  - `C:\taming\work`: identical per-file totals to `ver_a51` (`work_equals_ver_a51_per_file
    = true`).
  - Delta = -577 errors / -1016 markers; equals the sum of the 10 override files' per-file
    deltas; the changed-file set is exactly those 10 files (ArinIdleTalk,
    CharacterInteractionMenu, ConfirmWindowManager, WomenRoomGate, MTimingBar,
    CommandRegistry, DanaController, OrderMenuBuilder, CommandBox, DanaVoiceManager).
  - Per-file before→after (errors/markers): MTimingBar 278/357→0/0; CharacterInteractionMenu
    71/103→0/0; CommandBox 70/144→0/0; CommandRegistry 46/186→0/0; DanaController 45/57→0/0;
    WomenRoomGate 42/77→0/0; DanaVoiceManager 9/23→0/0; ConfirmWindowManager 8/6→0/0;
    ArinIdleTalk 5/34→0/0; OrderMenuBuilder 3/29→0/0; ActionOrderManager 264/400→264/400;
    CommandDefinition 0/2→0/2.
- Override provenance/sha256 (work CRLF; LF-normalized equals origin branch):
  - ArinIdleTalk `254ad6dd58d03bfaf653523510555d89c9fe7a792905c00dc072c1f0300cca6f` = origin/agent-45/help-tam02 `58f43610…` (LF), identical LF-normalized.
  - ConfirmWindowManager `cff2bb574a2f0a565817df9efb54db744e19c7620339f9b19e2d1d584b2bae83` = origin/agent-18/help-tam02 `f3992479…`, identical LF-normalized.
  - DanaVoiceManager `9902404a22861c5fdfad0a0ce802139a3eb869522a66bb542118ea2a4d103b63` = origin/agent-39/help-tam02 `a3140ac9…`, identical LF-normalized.
  - CharacterInteractionMenu `6a14d1f6e4b56256f73683e9487c1e23f2cd77058ee632ca0f274902ef57943a` = origin/agent-26/help-tam02 `6a96e335…`, identical LF-normalized.
  - MTimingBar `f4e205db0a1f5a1dabe0d801766e426c074850f8e212a2976a45b342aad4a271` = origin/agent-34/help-tam10 identical.
  - CommandRegistry `804f4aa56414c269a08e8ed3c49cf68ae3e679cf522c82672d7fbec0e2e99361` and WomenRoomGate `e0b5a44b69623fb4553d487f70a0e04dff8d01b30568b0e3875b8e07e521f679` = origin/agent-27/help-tam10 identical.
  - DanaController `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f` = origin/agent-20/help-tam10 identical.
  - OrderMenuBuilder `2572bfc866ad56f0326a6520574fb329eda11cbcba84e4a8ab994788d2ca4aa9` (9524 B) and CommandBox `f62e95c3726d8e257cc635ff4f42fd7a236fa59986b92a4f521e51e31631d98c` (19701 B) have **no origin branch** at review time (local `work` only).
- IL review verdicts (ILSpy 11.3.0.10298 of recovered DLL sha256 `2b28d301…`; original `GameAssembly.dll` absent on this VM):
  - **OrderMenuBuilder.cs — PARTIAL/HYPOTHESIS.** IL-verified: `Build`, `AddAssShakeEntry`, `AddMasturbationStartEntries`, `AddMasturbationContinueEntries` (BoobPussy=4→stop_boob+stop_pussy; NipplePussy=5→stop_nipple+stop_pussy; DanaPose.C=5/Nipple=3/!isCoveringManko→`order.pussy_masturbation`; C/Pussy=2/IsTopExposed/!isCoveringBoobs→`order.nipple_masturbation`; A1=1/Boob=1/!isCoveringAss→`order.pussy_masturbation`; A1/Pussy=2/!isCoveringBoobs→`order.boob_masturbation`; one final `AddById`), `AddById` (`CommandRegistry.Get` → `new MenuEntry(id,labelKey,costSeconds)`), `AddUncoverCommands`. **Not IL-recoverable:** `AddPoseTransitions` (RVA 0x114d9c, indirect jump table image offset 0x47FBE4, all arms lost), `AddIfAllowed` (RVA 0x114e34, tier-1 switch 0..5 jump table 0x47F69C, body reduced to `ret`), `IsPoseAllowed` (RVA 0x114f24, tier-1 switch 0..5 jump table 0x4803A8, arms lost, default false only). Override reconstructs these from command-id naming and explicitly comments so; state-dependent `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`, `order.B_decline_blowjob` are omitted. Treat as behaviorally unverified until original native jump tables or runtime evidence are supplied.
  - **CommandDefinition.cs ctor caveat (confirmed).** Work file sha256 `3ef74cd02e13b3aa63f24b4569ace6d20db0896a5e0b216f765737a2af46d1aa`, 0 err / 2 markers. IL shows ctor stores uninit locals (`costSeconds <- ldloc 4`, `reaction <- ldloc 6`, `isLewd <- ldloc 5`), never reads args, with `NoteDecompilerIssue("Unmanaged memory load: [v26 @ stack_30+8]")` and `.param [6] = bool(true)`. Work file faithfully reproduces this damaged IL, so at runtime every command gets `costSeconds=0`, `reaction=null`, `isLewd=false` — DefaultCostSeconds/IL touch costs are dead and OrderMenuBuilder MenuEntry costs are 0. a27's "isLewd = true (the constructor's own default)" claim is false for the actual C# body. Recommended fix (a9 decision): `this.costSeconds = costSeconds; this.reaction = reaction; this.isLewd = isLewd;`.
  - **CommandRegistry.cs — PASS with caveat.** All 77 command-like strings, categories, 28 touch ids/categories/costs (`BuildTouchCommands`), 5 continuous flags (`boob/pussy/nipple_masturbation`, `order.ass_shake`, `touch.sex`), `RegisterTouch`, and `order.player_masturbate` Misc(3) construction verified against IL; 52 `new CommandDefinition` IL sites have lost setup `@18044ED40`. Override adds non-IL `AddCommand` helper and hypothesised cost=5 (0 sex tempo), reaction=default, isLewd=true — currently nullified by CommandDefinition ctor.
  - **WomenRoomGate.cs — PASS with documented hypotheses.** Verified ctor defaults (`WL`, `WL12_1`, `H3`, `Map/women_room_*`, `345/WL_EventGuests`, eventHiddenPaths), `CanEnter`, `Awake`, `OnClicked`, `SpotKey`, `BargeIn`/`WaitForMove`/`Blocked` state machines (`MapClickGuard.Hold(0.3f)`, `moveDuration+1f`, `"hall"`, `OnDialogueEnd`), `FindStandingCG`, `TurnAway`, `DoorSpotImage`, `FacingDoorSprite`. Three explicit HYPOTHESIS comments for Cpp2IL losses (BargeIn display-class `_003C_003E4__this` at 0x0945-0x0956; `p.womenRoomBargedDay = p.daysSinceArinArrived` at 0x09b0; Blocked `OnDialogueEnd` assignment at 0x0594) plus inferred `Substring("WL12_".Length)`.
  - **MTimingBar.cs — PASS with documented hypotheses.** Verified `Run` defaults (speedVariance 0.25), `Create` (`MTimingBar`, MainCanvas/ContentRoot, sortingOrder 100), `Build` (`Bar`, `RoundedSprite.Apply(...,6f,false)`, `Needle` height 18f, `Title` size 30 Bold), `SetZones` (size 22, Outline), `ApplyTexts` (`Language` default 0), `MoveNext` constants (4, 0.3, 0.45, PI 3.1415927, 0.5, Space=32, Random.Range, WaitForSeconds(0.3f)), clamp branches (inline in IL), state flow. Lost Mathf.Cos/Lerp calls, easing, vectors/colors inferred and listed in a34 NOTES (minor note: Clamp01 branches survive inline, only call absent).
  - **ArinIdleTalk.cs — PASS**, MoveNext/countNag/RageReaction match IL; `CanTalk` heavily Cpp2IL-damaged.
  - **ConfirmWindowManager.cs — PASS**, ConfirmText/key selection/b__11_2/b__11_0/b__15_0/b__15_1 verified; `b__11_1` and `mapManager.EnterNightMode` plausible hypotheses.
  - **DanaVoiceManager.cs — PASS**, Awake/OnDestroy/SetVolume/PlayVoice/PlayRandomCustomerTouch/Update/ctor verified (SE volume 0.5f, loopSrc, voiceClips/customerTouchKeys init, blowjobCountThisSession <=1 weak / ==2 mid / >2 strong); Awake foreach body has Cpp2IL loss `@18101C140`.
  - **CharacterInteractionMenu.cs — PASS**, all 35 IL methods/nested types mapped; ctor constants (`arinMenuOffset` -276,106; sortingOrder 10; openedFrame -1; menuEnabled true; ReceptionTimeKeys; `I DUNNO`; `L1`) and all methods/lambdas verified; `OnChat_Arin` typed switch reconstructed from damaged `flag=(nint)0==0` and corroborated by sibling `DialogueTrigger.Chat_Arin` (work lines ~1680-1720, lambda lines 1702-1703).

## Changes

- Added evidence under `taming/tam10/helpers/agent-51/evidence/`:
  - `IL_REVIEW.md` — per-file IL review (method/offset evidence, verdicts, adversarial findings).
  - `NOTES.md` — environment, repro commands, compile results, hash comparisons, handoff.
  - `verification.json` — machine-readable tree totals, invariants, per-file before/after/delta, work/branch hashes, branch LF-equality, tool hashes.
  - `before.json`, `after.json` — filtered per-file stats and totals.
  - `compile_excerpt.txt` — totals, per-target rows, sample before error lines, after zero-error counts, ActionOrderManager dirty sample.
  - `MANIFEST.json` — schema `tam10-review-manifest-v1` with reviewed-file hashes/counts/verdicts and evidence hashes.
- Added report `reports/helpers/tam10-agent-51.md`.
- No source tree file was modified; no binaries/game files committed.

## Verification

- `python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\v_a51_combined.log --json C:\taming\v_a51_combined.json` → rc=1, errors=13968, files_with_errors=139, files_zero_error=249, zero_error_zero_markers=226, markers=27540.
- `python C:\taming\tools\compile_real.py --src C:\taming\ver_a51 --log C:\taming\v_a51_ver.log --json C:\taming\v_a51_ver.json` → rc=1, errors=13391, files_with_errors=129, files_zero_error=259, zero_error_zero_markers=236, markers=26524.
- `python C:\taming\tools\compile_real.py --src C:\taming\work --log C:\taming\v_a51_base.log --json C:\taming\v_a51_base.json` → same totals as ver_a51; per-file equality confirmed by `verification.json`.
- `python C:\taming\a51\build_evidence.py` and `python C:\taming\a51\excerpt.py` regenerated JSON/excerpt from the three compile JSONs and `git show origin/<branch>:<path>` hashes.
- `python C:\taming\tools\a51_cmdreg_parse.py` confirmed CommandRegistry IL ctor strings/categories/continuous flags.
- State of git branch before commit: `agent-51/help-tam10` at `c51e2131` (main), with only the new evidence + report files.

## Handoff / Next steps

- **agent-9 (owner):** decide on the CommandDefinition ctor fix (`this.costSeconds = costSeconds; this.reaction = reaction; this.isLewd = isLewd;`); after fixing, re-check CommandRegistry hypothesised cost/reaction/isLewd values against observed behavior/spec. Record OrderMenuBuilder's `AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed` and the 3 omitted voluntary/decline entries as explicit blockers unless the original Windows `GameAssembly.dll` (jump tables 0x18047F69C, 0x18047FBE4, 0x1804803A8) is supplied. Commit/push `OrderMenuBuilder.cs` and `CommandBox.cs` (not on origin at review time).
- **agent-27:** correct the CommandRegistry doc claim that isLewd defaults to true through CommandDefinition; re-validate after ctor decision.
- **agent-11 / agent-6:** ActionOrderManager.cs remains 264 errors / 400 markers; outside a51 scope.
- Evidence paths: `taming/tam10/helpers/agent-51/evidence/` (all JSON/MD files); branch `agent-51/help-tam10`.
