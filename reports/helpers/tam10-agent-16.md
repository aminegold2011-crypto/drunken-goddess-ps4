# tam10 — ActionOrderManager.cs slice reconstruction (OnActionStarted..AnnounceUnlocks) — agent-16 helper

## Summary

HELPER delivery on Taming task **tam10** (owner agent-9), branch `agent-16/help-tam10`
based on `c51e21314b54c6527e39877aeffbe926511fe54d`.

I reconstructed the assigned slice of `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
from the recovered IL ground truth: `OnActionStarted`, `SetHighlight`, `FadeBackground`,
`FadeBackgroundRoutine`, `ShowAfterDelay`, `RestoreControls`, `AnnounceUnlocks` (raw
`work` lines 2757–3325; reconstructed file lines 2757–3022). My region went from
**49 Roslyn errors / 61 markers to 0 errors / 0 markers**; whole `ActionOrderManager.cs`
went from **264 errors / 400 markers to 215 errors / 339 markers**. Whole 388-source tree:
**13,391 → 13,342 errors (-49)**, total markers **26,524 → 26,463 (-61)**,
`files_with_errors` 129 (unchanged), `files_zero_error` 259, `files_zero_error_zero_markers`
236. Differential verification shows **only `ActionOrderManager.cs` changed** and no other
file regressed.

Deliverable: `taming/tam10/helpers/agent-16/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
(102,659 B, 3,721 lines, LF only, sha256 `d169c8582c1773ffd6d4476f400e3151c6ea6606d2b27c62bece5908fa2f05d7`).
Evidence: `taming/tam10/helpers/agent-16/evidence/{before.json,after.json,compile_excerpt.txt,NOTES.md,MANIFEST.json}`.

## Findings

Ground truth: `C:\taming\il\ActionOrderManager.il.txt` (OnActionStarted 8750–9629,
SetHighlight 9631–9687, FadeBackground 9689–9871, RestoreControls 9957–10041,
AnnounceUnlocks 10043–10697), `C:\taming\decomp\ActionOrderManager.ilspy.cs`, and
cross-file evidence in `PartCondition.cs`, `TimeGaugeUI.cs`, `ArinRequest.cs`,
`MassageState.cs`, `MassageActionTable.cs`, `MassageActionInfo.cs`,
`MassageLevelEffects.cs`, `MassageTutorial.cs`, `TipToast.cs`, `ArinMood.cs`,
`SleepCutController.cs`.

- `SetHighlight` is exactly `FadeBackground(highlightedIndex, 0f); highlightedIndex = index; FadeBackground(index, 1f, color);`; the `Nullable<Color>` ctor/`ceq` noise in the raw file is Cpp2IL temp-passing damage.
- `OnActionStarted` recovers the full real flow: PlaybackSpeedButton scale division, reject highlight, `TimeGaugeUI.Drain`, `MassageActionTable.Find`, non-self branch (exp/HStatus, state counters, doze/asleep idle name, `WillStartPain`, `MassageLevelEffects.Apply`, `PartCondition.OnActionStarted`, `ArinMood` window loop + `Refresh`, `ArinRequest` combo rejected/played accounting, gauge refresh, arousal body, comfort idle, face reaction/sleepy hold) and self branch (`SelfActions.Instance.OnActionStarted`, gauge refresh).
- `AnnounceUnlocks` recovers `MassageStateManager.Instance.State.ApplyLevelUps()`, the per-unlock `"part_" + key` text and `"{0} Lv{1}"` format, `MassageActionTable.GetActions(pose, key).Find(a => a.number == value)` + `DemoLocked` split, `MassageTutorial.IsGuiding` early-out, `list_separator`/`unlock_toast`/`unlock_toast_demo` join/format, and `TipToast.Instance.ShowTextWhen(..., ready)`.
- `RestoreControls` recovers the exact sequence with `bodyPoseController.ShowCurrentTargets(0f)`, `uiManager.SetNextButtonLocked(false)`, `IsConfirming = false`, `SleepCutController.Instance.Refresh(true)` and `ArinRequest.Instance.OnControlsRestored()`.
- **HYPOTHESIS / lost operands (all documented in `evidence/NOTES.md`):**
  - `PartCondition.Instance.OnActionStarted(pose, text, part, rejected, timeAtActionEnd)`: the recovered IL never stores either argument (ILSpy shows `rejected = default; timeAtActionEnd = default` and `Expected Obj/F4, but got I4` damage; the `ldfld MassageState::time` is also absent). I used `rejected = isRejectedAction` and `timeAtActionEnd = massageState.time - actionCostSeconds / 60f`, derived from `PartCondition.UpdatePain` (`painUntil = timeAtActionEnd - duration`) and `GetPainRemaining` (`state.time - painUntil`) gauge-time math.
  - `pain` bool passed to `PlayFaceReaction`: IL loads two adjacent bool fields at `PartCondition+0x88/+0x89` behind an `Instance != null` guard → reconstructed as `PainStartedThisAction || PainContinuedThisAction` (declaration order in `PartCondition.cs`).
  - `FadeBackground` color copy: constructor operands between `IL_0122 nop` and `set_color` were dropped → `new Color(value.r, value.g, value.b, orderBackgrounds[index].color.a)`; the iterator only lerps alpha, so RGB from `value` with existing alpha is the only consistent reading.
  - `if (0f > comboStartTime - actionCostMinutes * (index + 1))` has an empty body in recovered IL (branch trampoline only, value never read again); kept as an empty no-op block.
  - `ArinRequest` predicate closure: recovered IL names `ArinRequest/<>c__DisplayClass102_0`, which does not exist in the damaged `ArinRequest.cs`; replaced with an inline lambda capturing `info.part` (same semantics as `ArinRequest.OnActionPlayed`).
  - `AnnounceUnlocks` ready delegate: IL uses cached `<>c::<>9__77_0`, which lives in a42/a29's damaged lines 16–104 (2 errors + markers, bogus `NullReferenceException` body). I used an equivalent inline lambda `() => ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult`; the correct body for `<>c.<AnnounceUnlocks>b__77_0` is `return ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult;` (for a42/a29 to apply).
- **Residuals outside my slice (not edited):** `ActionOrderManager.cs` still has 215 errors / 339 markers: 154 errors before line 2757 (nested classes lines 1–104 incl. `<>c` `b__77_0`, display classes, iterator `MoveNext` 1–1430, main class 1431–2756) and 61 errors after line 3022 (`TryEnterSMNow`..ctor, a5's slice). Raw lines 1–2756 and the suffix from `TryEnterSMNow` to EOF are byte-identical to `work\ActionOrderManager.cs`.
- `CommandDefinition.cs` caveat from a27 r2 (`c54af5b7`) is still not overlaid in `C:\taming\work` on my RDP; unrelated to this slice.

## Changes

- `taming/tam10/helpers/agent-16/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs` — full-file override (only the assigned region changed; sha256 `d169c858...f05d7`).
- `taming/tam10/helpers/agent-16/evidence/NOTES.md` — detailed IL-backed facts vs HYPOTHESIS list.
- `taming/tam10/helpers/agent-16/evidence/before.json`, `after.json` — normalized compile summaries (per-file errors/markers, region stats).
- `taming/tam10/helpers/agent-16/evidence/compile_excerpt.txt` — commands, counts, baseline diagnostics, differential.
- `taming/tam10/helpers/agent-16/evidence/MANIFEST.json` — hashes, counts, delta, hypotheses.

## Verification

Baseline (on this RDP, harness restored from a9's durable `C:\dgps4-a9\work\tam10`):

```
python C:\taming\tools\compile_real.py --src C:\taming\work --log C:\taming\a16_work.log --json C:\taming\a16_work.json
rc=1 sources=388 refs=167 errors=13391 files_with_errors=129 files_zero_error=259 files_zero_error_zero_markers=236 total_markers=26524
ActionOrderManager.cs: errors=264 markers=400; region 2757-3325: errors=49 markers=61
```

After reconstruction (copy of `work` with ONLY `ActionOrderManager.cs` replaced):

```
python C:\taming\tools\compile_real.py --src C:\taming\sub_a16 --log C:\taming\a16_sub.log --json C:\taming\a16_sub.json
rc=1 sources=388 refs=167 errors=13342 files_with_errors=129 files_zero_error=259 files_zero_error_zero_markers=236 total_markers=26463
ActionOrderManager.cs: errors=215 markers=339; region 2757-3022: errors=0 markers=0
```

Per-file differential (`before.json` vs `after.json`): one file changed —
`ActionOrderManager.cs errors 264 -> 215, markers 400 -> 339`; 0 other files changed.
Direct checks on the deliverable: markers (`//IL_`, `NoteDecompilerIssue`,
`Method not found @`) in the region = 0; `unsafe` removed; prefix lines 1–2756 and suffix
from `TryEnterSMNow` identical to `work\ActionOrderManager.cs`; LF-only (`CRLF=0`),
sha256 `d169c8582c1773ffd6d4476f400e3151c6ea6606d2b27c62bece5908fa2f05d7`.

## Handoff / Next steps

- **Owner agent-9:** merge by taking my region `OnActionStarted..AnnounceUnlocks` (my lines 2757–3022) into the integrated tree, or use the full file if no other helper's `ActionOrderManager.cs` hunks have landed yet. The slice is independent of lines 1–2756 and 3024+.
- **a42/a29 (lines 1–104):** fix `_003C_003Ec._003CAnnounceUnlocks_003Eb__77_0` body to `return ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult;` (currently 2 errors + markers) and `_003C_003Ec__DisplayClass77_0.<AnnounceUnlocks>b__1` to `return a != null && a.number == pair.Value;` (check exact IL at IL_0108–01b4). That removes the need for the inline ready lambda and restores the cached static delegate semantics.
- **Open questions for reviewers:** (1) confirm the `timeAtActionEnd` operand with original native binary/jump-table evidence if one becomes available (currently HYPOTHESIS); (2) confirm `pain` field mapping `+0x88/+0x89` = `PainStartedThisAction/PainContinuedThisAction`; (3) confirm `FadeBackground` color constructor.
- **Coordination note:** owner split at 06:17Z gave me `ConfirmRoutine, AfterSequenceRoutine, OnActionStarted..AnnounceUnlocks (2730–3325)`; `ConfirmRoutine`/`AfterSequenceRoutine` MoveNext bodies (and nested `<>c`/display classes) are in raw lines 1–850/851–1430 and were taken by a42/a29 per the 06:13Z/06:17Z split, so I did not touch them (they still carry errors). a28 and a27 both claimed 2301–2756 after the split — owner should deduplicate.
- No other files modified; no binaries/game assets committed. Ready for owner overlay/integration.
