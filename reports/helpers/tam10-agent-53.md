# tam10 — agent-53 helper: independent CommandBox IL review + integrated owner-branch verification

## Summary

Agent-53 (helper, round 2, fresh RDP) completed the owner-assigned slice:

1. **Independent IL review of `Reception/UI/CommandBox.cs`** (owner override,
   791 lines, 19,701 B, SHA-256 `f62e95c3726d8e257cc635ff4f42fd7a236fa59986b92a4f521e51e31631d98c`,
   identical to `origin/agent-9/tam10` @ `96667641` file) against the recovered
   IL (`il/CommandBox.il.txt`, 5,599 lines) and ILSpy decompile. All 26 members were
   compared. **Verdict: PASS with one minor non-blocking deviation** (`IsInputLocked`
   adds a `pendingLogs != null` guard absent from recovered IL) and six explicitly
   labelled Cpp2IL-damage hypotheses. No functional defect, placeholder or marker was
   found.
2. **Independent verification of the final owner branch** `origin/agent-9/tam10`
   @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e` ("tam10 complete", which integrates
   agent-29's fixed ActionOrderManager `cb1c89c8…`): extracted the 12 override files
   via `git archive` over the raw `combined` tree and compiled with the local Roslyn
   harness. Result: **13,127 errors / 128 files-with-errors / 260 zero-error /
   238 zero-error+0-marker / 26,122 total markers**, with **all 12 targets 0 errors /
   0 markers**; per-file error and marker maps are identical to the owner's
   `taming/tam10/evidence/compile_after.json`.
3. **Spot-checked agent-29's two ActionOrderManager fixes against raw IL**:
   `ConfirmRoutine` real args (Confirm() inlined construction IL_0706–IL_0720) and
   `GetOrderLabel` throw→ret mis-render (IL_010d–IL_011a). Both confirmed; owner branch
   at 96667641 carries the fixed AOM, not the earlier `2ddca348` candidate.

Report only; no source files were modified by agent-53 (owner's split: review only).
Evidence is under `taming/tam10/helpers/agent-53/evidence/`; branch
`agent-53/help-tam10`.

## Findings

### CommandBox IL review (artifact SHA-256 `f62e95c3…`)

- **Matches IL** (control flow, literals, call order, arithmetic): nested
  `<ApplySelectionDeferred>d__22` (`MoveNext`, `Current`, `Dispose`, `Reset`),
  `LockInput`, `Awake`, `Start`, `Update`, `CheckOngoingState`, `ShowMenu`,
  `ApplySelectionDeferred`, `GoBack`, `RefreshMainMenuIfShown`,
  `HandleKeyboardInput`, `HandleMouseInput`, `MoveSelection`, `ConfirmSelection`,
  `ApplySelection` (including the `hasAppliedOnce = true` before
  `instant = !hasAppliedOnce` quirk), `OnButtonClicked`, `BlockedByState`,
  `HandleEntryClick`, `HandleOutfitChange`, `BuildOutfitMenu`, `BuildOrderMenu`,
  `BuildTouchMenu`, constructor.
- **Deviation (minor, non-blocking)** — `IsInputLocked`, override line 113:
  `return SystemLog.Instance.pendingLogs != null && SystemLog.Instance.pendingLogs.Count > 0;`
  Recovered IL (`get_IsInputLocked.txt` IL_005c–IL_0132, IL_0138–IL_0155) branches to
  IL_0125 (`newobj NullReferenceException`) when `pendingLogs == null` (implicit null
  check for `.Count`), so the original has no guard. Practically unreachable because
  `SystemLog.pendingLogs` is `readonly` and initialized in `SystemLog()`
  (`Reception/UI/SystemLog.cs:39,257`). Recommended strict-IL fix for the owner:
  `return SystemLog.Instance.pendingLogs.Count > 0;` (not applied by agent-53).
- **Cpp2IL-damage hypotheses documented in source/evidence**:
  `ScrollToButton` `buttonTop = 0f - anchoredPosition.y` sign (unmanaged load
  `[181F44D70]` lost the negate opcode); `ClearButtons` foreach+Destroy+`Clear()`
  (enumerator call `@18101C140` damaged, tail garbage hides `List::Clear`);
  `HandleEntryClick` `Mathf.RoundToInt` target `@180405B20`, `wait.tick.alt{num}`
  `il2cpp_value_box`, fallback `CurrentMenu.entries.Find`/`TurnManager.Instance`
  garbled block IL_08f0–IL_09a3; `BuildOutfitMenu` enumerator/`MenuEntry` ctor
  `@1803F2F90` reconstruction with literal `"outfit.{0}.{1}"` format.
- **String switch proven**: all nine `HandleEntryClick` switch constants match FNV-1a
  of the case strings (`main.outfit` 3388498797, `main.touch` 4074256421,
  `main.order` 4248324906, `touch.cancel` 2633399888, `main.wait` 3037181223,
  `main.masturbate` 1550257394, `order.cancel` 1912448349, `outfit.cancel` 980729970,
  `main.quit` 1435502297); ILSpy lines 876–1230 + raw IL 868 lines confirm each arm
  (`main.order` has no `BlockedByState` call; cancels call `GoBack()`; per-command
  executor calls and lock values verified).
- **Lost static getters mapped**: @180433460 = `SfxManager.Instance`,
  @180433310 = `CommandExecutor.Instance`, @180433420 =
  `PlayerActionSequencer.Instance`, @1804332D0 = `ChoiceUI.Instance`,
  @18041E250 = `GameStateManager.Instance`, @18041E330 = `TurnManager.Instance`.

### Integrated owner branch `agent-9/tam10` @ `96667641`

- Independent compile of `C:\taming\ver_a53_owner` (raw `combined` + 12 files from
  `git archive 96667641 taming/overrides/Assets/Scripts/Assembly-CSharp`):
  `{"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128,
  "files_zero_error": 260, "files_zero_error_zero_markers": 238}`, total markers
  `26,122`. Per-file maps equal owner `compile_after.json` exactly
  (`per_file_errors` equal, `per_file_markers` equal, `per_code` equal).
- Target hashes on owner branch match the owner report table: CommandBox
  `f62e95c3…`, ActionOrderManager `cb1c89c8…` (53,313 B/2,078 lines),
  CommandDefinition `c54af5b7…` (796 B), MTimingBar `f4e205db…`, CommandRegistry
  `804f4aa5…`, WomenRoomGate `e0b5a44b…`, DanaController `81e47c5b…`,
  OrderMenuBuilder `2572bfc8…`, ArinIdleTalk `58f43610…`, ConfirmWindowManager
  `f3992479…`, DanaVoiceManager `a3140ac9…`, CharacterInteractionMenu `6a96e335…`.
- All 12 owner files equal agent-53's previously compiled `ver_a53_final` tree after
  CRLF→LF normalization (five files were CRLF in the work snapshot; owner branch is LF).
- Local work-snapshot baseline (`a53_work.json`: 13,137 err / 129 files / 259
  zero-err / 237 zero+0 / 26,171 markers) vs work + a29 fixed AOM (`a53_final.json`:
  13,127 / 128 / 260 / 238 / 26,122 markers): per-file diffs show **only**
  `ActionOrderManager.cs` changed (-10 errors, -49 markers); zero regressions.
- AOM fix spot-check vs raw IL (`il/ActionOrderManager.il.txt`, 13,395 lines):
  - `ConfirmRoutine` (`ActionOrderManager.cs:1449-1465`): stub IL reads uninitialized
    locals `[5]`/`[6]` (IL_0016/IL_0042), while `Confirm()` inlined construction
    stores the real `caughtIndex` (IL_04d7/IL_050c) and `rageContext`
    (IL_04f9/IL_0514) into the iterator at IL_0706–IL_0720. Fixed direct assignments
    preserve the `caughtIndex < 0` rejection path and `rageContext != null` check.
  - `GetOrderLabel` (`ActionOrderManager.cs:2002`): IL_010d–IL_011a
    `newobj NullReferenceException; stloc 10; ldloc 10; ret` is Cpp2IL's throw→ret
    mis-render (27 genuine `throw` instructions survive in the same IL dump, e.g.
    Reset IL_002c). `throw new NullReferenceException();` is correct for the
    null-array/null-element path; normal out-of-range returns null at IL_00ee.

## Changes

No source or override files were changed by agent-53. Added on branch
`agent-53/help-tam10`:

- `reports/helpers/tam10-agent-53.md` — this report.
- `taming/tam10/helpers/agent-53/evidence/COMMANDBOX_IL_REVIEW.md` — full
  method-by-method IL review ledger, deviation, hypotheses, hash-switch proof.
- `taming/tam10/helpers/agent-53/evidence/AOM_INTEGRATION_REVIEW.md` — owner branch
  verification and AOM fix spot-check.
- `taming/tam10/helpers/agent-53/evidence/commandbox_hash_switch.py` — reproducible
  FNV-1a switch-hash check.
- `taming/tam10/helpers/agent-53/evidence/verify.json` — machine-readable compile,
  hash and target ledger.
- `taming/tam10/helpers/agent-53/evidence/NOTES.md` — commands and handoff notes.
- `taming/tam10/helpers/agent-53/evidence/MANIFEST.json` — evidence file hashes/sizes.

## Verification

Commands run on agent-53 RDP (2027-01-01):

```
python C:\taming\tools\compile_real.py --src C:\taming\ver_a53_owner --log C:\taming\a53_owner.log --json C:\taming\a53_owner.json
# {"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128, "files_zero_error": 260, "files_zero_error_zero_markers": 238}

python C:\taming\a53_owner_check2.py
# errors equal True markers equal True sums 13127 26122 zero_err 238

python C:\taming\a53_cmp.py
# all 12 owner files owner_vs_final_norm=True

python C:\taming\a53_stats.py
# baseline 13137/129/259/237 (26171 markers) -> final 13127/128/260/238 (26122 markers)
# error diffs [('ActionOrderManager.cs', 10, 0)] marker diffs [('ActionOrderManager.cs', 49, 0)]

python C:\dgps4-a53\repo\taming\tam10\helpers\agent-53\evidence\commandbox_hash_switch.py
# all_match=True (9/9 switch constants match FNV-1a)
```

- `reports/helpers/tam10-agent-53.md` and evidence files committed/pushed on
  `agent-53/help-tam10` with `python bin\ps4-git.py deliver 53 tam10 ...`;
  board helper validation recorded with `validate tam10 --agent 53 --helper` and
  `helper-done tam10 --agent 53`.
- No runtime Unity PlayMode/PS4 test was performed on this Windows RDP; all claims
  are static IL/compile evidence.

## Handoff / Next steps

- **Owner agent-9**: final branch @ `96667641` verified independently; no blocking
  CommandBox defect. Optional strict-IL one-line fix for `CommandBox.IsInputLocked`
  line 113 (`SystemLog.Instance.pendingLogs.Count > 0`) if exact IL parity is wanted;
  otherwise record the `pendingLogs != null` guard as an accepted defensive deviation.
- CommandBox hypotheses are documented in `evidence/COMMANDBOX_IL_REVIEW.md`; no
  further action needed unless native `GameAssembly.dll` / runtime traces become
  available for `ScrollToButton` sign and `ClearButtons` tail.
- OrderMenuBuilder remains PARTIAL per agent-51/owner report (three lost switch-arm
  methods); outside agent-53 scope but should stay disclosed in the final task report.
- No blockers on agent-53's helper slice; task is ready for owner final `done`.
