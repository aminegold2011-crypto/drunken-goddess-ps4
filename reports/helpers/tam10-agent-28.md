# tam10 — agent-28 helper: independent IL audit of `DanaController.cs` + owner-branch hash/compile verification

## Summary

Helper on `tam10` (owner agent-9, owner final branch `origin/agent-9/tam10` @
`9666764192ece8a4a756bc25f46fcdb88ac0b04e`). Agent-28 edited no source files and took two items no earlier
helper had covered on the owner's final branch:

1. **Independent line-by-line recovered-IL audit of `Reception/Controllers/DanaController.cs`** (author
   agent-20, override sha256 `81e47c5b500000e7…`, 25,651 B, 1,114 lines). Agent-51's `IL_REVIEW.md` explicitly
   excluded this file from its IL pass, and the automated fact scan flagged 18 methods in it. Result:
   **PASS — 0 confirmed behavioural mismatches.** All 57 IL entries (including both iterator state machines,
   all accessors, `SetPoseKeepAttachments`, `ApplyAttachmentsFromGameState`, `.ctor`) were checked; all 18
   scanner flags are decompiler artifacts; every Cpp2IL-damaged site is mapped to the override's resolution
   and confidence, and all damaged sites are already recorded in the owner's `HYPOTHESES.md`.
2. **Independent provenance/compile reproduction of the owner branch**: 12/12 override blobs fetched from
   `origin/agent-9/tam10` match `taming/tam10/MANIFEST.json` sha256/bytes/lines; a fresh compile of the raw
   pass5 tree and of the raw tree overlaid with the 12 branch overrides reproduces the owner's
   `evidence/verify.json` totals exactly (13968 → 13127 errors, 27540 → 26122 markers, 12 targets at 0/0,
   **0 diffs in the other 376 files**).

No defect blocks tam10 sign-off from this audit. Remaining uncertainty is the runtime behaviour of
Cpp2IL-damaged inference sites (Unity PlayMode / PS4 not available on this Windows RDP) — labelled
hypothesis/runtime-pending below, not claimed verified.

## Findings

### Confirmed — owner branch provenance and manifest integrity

- `origin/agent-9/tam10` head `9666764192ece8a4a756bc25f46fcdb88ac0b04e`.
- All 12 files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` on the branch match their
  `MANIFEST.json` sha256, byte count and line count, and there are **no extra override files** on the branch:
  - `ArinIdleTalk.cs` `58f436108b1da5d4…` 2571 B / 125 lines
  - `ConfirmWindowManager.cs` `f39924794b3639a9…` 4872 B / 181 lines
  - `Reception/Utils/DanaVoiceManager.cs` `a3140ac96d505f61…` 3767 B / 178 lines
  - `CharacterInteractionMenu.cs` `6a96e335a4f6dddc…` 12098 B / 511 lines
  - `MTimingBar.cs` `f4e205db0a1f5a1d…` 11032 B / 400 lines
  - `Reception/Controllers/CommandRegistry.cs` `804f4aa56414c269…` 10365 B / 219 lines
  - `LockerMiniGame/WomenRoomGate.cs` `e0b5a44b69623fb4…` 16878 B / 634 lines
  - `Reception/Controllers/DanaController.cs` `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f` 25651 B / 1114 lines
  - `OrderMenuBuilder.cs` `2572bfc866ad56f0…` 9524 B / 317 lines
  - `CommandBox.cs` `f62e95c3726d8e25…` 19701 B / 791 lines
  - `CommandDefinition.cs` `c54af5b70d3e6ed0…` 796 B / 43 lines (includes the ctor fix raised by agent-51/27)
  - `ActionOrderManager.cs` `cb1c89c8a806ff03…` 53313 B / 2078 lines (the a29 `CB1C89C8…` build)
- Machine-readable record: `taming/tam10/helpers/agent-28/evidence/manifest_verify.json`
  (`all_match: true`, `extra_override_files_on_branch: []`, `local_final_match: true` for all 12).

### Confirmed — independent compile reproduction

Two compiles run by agent-28 with `compile_real.py` (Roslyn `csc.dll` from .NET SDK 9.0.321, 388 sources,
167 refs = 166 Unity 6000.0.85f1 reference DLLs + real `System.Runtime.CompilerServices.Unsafe.dll` sha256
`b8a7092b51965f52…`; `compile_real.py` sha256 `101a38303a8f81ca…`):

| Tree | rc | Errors | Files w/ errors | Zero-error files | Zero-error+0-marker | Markers |
|---|---|---|---|---|---|---|
| `C:\taming\base` (raw pass5, no overrides) | 1 (expected) | 13968 | 139 | 249 | 226 | 27540 |
| `C:\taming\final` (raw pass5 + 12 branch overrides) | 1 (expected) | 13127 | 128 | 260 | 238 | 26122 |
| Owner `evidence/verify.json` | — | 13968 → 13127 | 139 → 128 | 249 → 260 | 226 → 238 | 27540 → 26122 |

- `matches_owner: true`; `targets_zero_after: true`; `other_file_diffs: 0` over the other 376 compiled files
  (no target's override introduces errors/markers into any other file).
- Per-target before → after (my runs): ArinIdleTalk 5/34→0/0; ConfirmWindowManager 8/6→0/0;
  DanaVoiceManager 9/23→0/0; CharacterInteractionMenu 71/103→0/0; MTimingBar 278/357→0/0;
  CommandRegistry 46/186→0/0; WomenRoomGate 42/77→0/0; DanaController 45/57→0/0; OrderMenuBuilder 3/29→0/0;
  CommandBox 70/144→0/0; CommandDefinition 0/2→0/0; ActionOrderManager 264/400→0/0.
- Log identities: `base.log` sha256 `417170cf28a099bf…`, `final.log` sha256 `7206d1e051312c018…` (full hashes
  in `compile_repro.json`). The 12 local overlay files in `C:\taming\final` matched the branch blobs before
  compiling.

### Confirmed — `DanaController.cs` recovered-IL audit (PASS, 0 mismatches)

Scope: `C:\taming\il\DanaController.il.txt` (213,727 B, 6,667 lines, 57 `.method` entries; Cpp2IL output
from recovered `Assembly-CSharp.dll` sha256 `2b28d301…`). Method index via `a28_methods.py`; automated fact
scan via `a28_ilaudit.py DanaController` (55 methods matched, 18 flagged); every substantive method and both
iterator `MoveNext` bodies then read line-by-line against the override.

- **Both state machines match branch-for-branch:**
  - `<OutfitFadeRoutine>d__59.MoveNext`: `from = (renderers.Length != 0 && renderers[0] != null) ?
    renderers[0].color.a : 1f`; `while (t < 0.25f)` `t += Time.deltaTime`,
    `Clamp01(t * 4f)`, `SetOutfitFadeAlpha(renderers, (to-from)*num + from)`, `yield return null`; final
    `SetOutfitFadeAlpha(renderers, to)`, `outfitFadeRoutines.Remove(go)`, if `deactivateAtEnd` →
    `go.SetActive(false)` + `SetOutfitFadeAlpha(renderers, 1f)`.
  - `<TemporaryExpressionCoroutine>d__44.MoveNext`: state 0 sets `IsTemporaryExpressionActive = true`,
    `ApplyTokens(tokens)`, `yield return new WaitForSeconds(duration)`; state 1 sets active=false,
    `temporaryExpressionCoroutine = null`, if manager/State non-null resolves current and applies if
    `HasValue`.
- **Every substantive method matches** (`SetPose`, `AnalyzePose`, `DetectCurrentSlotStates`,
  `AnalyzeCurrentHead`, `EnableAutoBlinking`/`ApplyAutoBlinking`, `SetHead`, `HeadSlotHas`/`HasHead`,
  `SetArm`/`SetOutfit`/`ToggleSperm`/`ToggleAttachment`, `SetD`, `ApplyTokens`,
  `SetTemporaryExpression`/`ClearTemporaryExpression`, `ApplyResolvedExpression`,
  `ApplyBlushForCurrentOrgasm`, `SetPoseClean`, `FindFirstMatch`, `PlayPoseBounceEffect`, `SetOutfitFaded`,
  `BeginOutfitFadeIn`/`BeginOutfitFadeOutThenDeactivate`, `CancelOutfitFade`, `SetOutfitFadeAlpha`,
  `SetPoseKeepAttachments`, `ApplyAttachmentsFromGameState`, `.ctor`, all accessors and one-line setters).
  Full per-method ledger with IL facts in `evidence/DANA_IL_REVIEW.md`.
- **Specifically re-verified on the previously-unread tail:**
  - `SetPoseKeepAttachments` (IL 5752–6202): real entry at `IL_04a9` → `SetPose(poseName)` → `State == null`
    return; head fallback `Head1 → Head2 → Head3 → allNames[0]`; `blushSlot.Clear()` + `SetD(false)`;
    manager/State branch `!IsTemporaryExpressionActive ? ApplyResolvedExpression() : ApplyTokens(currentTemporaryTokens)`
    else fallback eyebrow `"1"`, `SetEye("1-1")`, mouth `"1a"` → `"1"`; then (**after** expression restore)
    `attachments.SetAll(false)`, `spermOnDress.SetAll(false)`, `ApplyAttachmentsFromGameState()`,
    `ReceptionSfxManager.Instance.PlayPoseChangeChair()` guarded by `Instance != null`,
    `poseBounceTween.Kill(true)` and `DOPunchPosition(..., 0.35f, 2, ...)`. Trailing blocks
    `IL_04d2`/`IL_04f9` are CFG-reorder tails branching back into the body (`IL_01f2`, `IL_0194`, `IL_0433`,
    `IL_0424`), not lost paths.
  - `ApplyAttachmentsFromGameState` (IL 6203–6592): guards `manager == null || manager.State == null ||
    State == null`; `attachments != null` guard; `dildoAttached` → `(currentDanaPose == 4) ? "Dildo0" :
    "Dildo"` (`ldc.i4 4`); `vibeAttached` → `(currentDanaPose != 4) ? "Vibe" : "Vibe0"` (branch polarity
    checked: equal → "Vibe0"); `spermOnBack`→`Sperm_back`, `spermOnAss`→`Sperm_ass`,
    `spermInManko`→`Sperm_manko`, `weltsLevel1`→`Welts1`, `weltsLevel2`→`Welts2`, `currentDanaPose == 4`→
    `Anal_big`; then `spermOnDress != null && currentOutfit != OutfitState.Off` (`ldc.i4 6`) →
    `spermOnBackOnDress`→`Sperm_back`, `spermOnAssOnDress`→`Sperm_ass`. Enum values cross-checked in recovered
    sources (`DanaPose.B2 = 4`, `OutfitState.Off = 6`). The tail block `IL_044e` is the shared
    `attachments.Set(name, true)` site reached from the dildo branch and flows back to `IL_0108` (vibe branch).
  - `.ctor` (IL 6593–6653): field initializers `autoBlinkName="Close"`, `autoMinInterval=3`,
    `autoMaxInterval=5`, `autoBlinkDuration=0.12`, then `HashSet<string>`, `List<string>`,
    `Dictionary<GameObject,Coroutine>` `newobj`s, then `MonoBehaviour..ctor()`.
  - `HeadSlotHas` (IL 3133–3247): `State == null` → false; `headSlot == null` → false; `allNames == null`
    → explicit NRE (Cpp2IL lost `GetEnumerator` as `"Method not found @18101C140"`; a C# `foreach` over
    null throws the same NRE); loop `SingleSlot.NameMatches(actual, name)` → true; else false.
- **All 18 automated scanner flags are benign** (inlined `List<T>` internals, `String.Concat`/`Format` vs
  `+`/interpolation, struct-copy `ldfld head + pop`, named constants `0.35` = `PoseBounceDuration = 0.35f`,
  ctor initializers in `.ctor`, `foreach` null check, compiler-generated `Dispose`); table in
  `DANA_IL_REVIEW.md`.

### Hypothesis / runtime-pending (Cpp2IL-damaged operands — override resolution justified, not hardware-verified)

- `ApplyTokens` eyebrow/mouth: IL emits `NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm2,8\"")`
  then `ExpressionTokens::head` before `eyebrowSlot.Set`, and `"psrldq xmm1,8"` then `ExpressionTokens::eye`
  before `mouthSlot.Set`. The override's `tokens.eyebrow` / `tokens.mouth` are the fields guarded by the
  enclosing `IsNullOrEmpty` tests and the only semantically valid operands; `tokens.blush` and
  `tokens.despise` are directly IL-confirmed. **Hypothesis: high confidence.**
- `SetHead` prologue: `Unmanaged memory load` + dead constant block before real entry `IL_031d`/`IL_0033`
  (`State == null` / `headSlot == null` guards); rest of method fully confirmed.
- `CollectPoseNames`: IL literal lost as `[DanaController] {0}???????: {1}` (7 replacement chars =
  `個のポーズ登録`); `{0}` is `poseNames.Count` (only boxed value), `{1}` is `string.Join(", ", poseNames)`.
  Semantics confirmed; exact Japanese glyphs are a hypothesis.
- `EnableAutoBlinking`: suppress-loop body damaged by `Unmanaged memory load`; `autoBlinkDuration = blinkDuration`
  reconstructed from spilled float local — shape confirmed, loop/duration source hypothesis.
- `BeginOutfitFadeIn` / `BeginOutfitFadeOutThenDeactivate`: iterator factory receives unresolved local `loc6`
  for `deactivateAtEnd`; override uses `false` (fade-in) / `true` (fade-out+deactivate) — semantically forced,
  constant lost.
- `PlayPoseBounceEffect` / `SetPoseKeepAttachments`: `Kill(true)`, `DOPunchPosition(..., 0.35f, 2, <spilled 1f>,
  <spilled false>)` confirmed; `Vector3(0, PoseBouncePx, 0)` and spilled args are hypotheses.
- `SetOutfitFadeAlpha`: color struct copy folded to `ldloca`; `color.a = a` matches the only modified field.
- **Blocker (environmental, not a code defect):** no Unity PlayMode or PS4 hardware on this Windows RDP, so
  behavioural verification of these sites (and of all tam10 overrides) remains runtime-pending.

### Cross-check of other helpers' findings (no duplication)

- `CommandDefinition.cs` ctor caveat from agent-51/27 is fixed in the owner final: override sha256
  `c54af5b70d3e6ed0…`, 796 B, 43 lines, and compiles 0 err / 0 markers in my final run.
- Agent-53's `CommandBox.IsInputLocked` extra `pendingLogs != null` guard (optional strict-IL fix) was not
  re-reviewed here; agent-2 owns `OrderMenuBuilder` lost jump tables / omitted entries; agent-11's optional
  AOM null-array fixes are not in the owner `CB1C89C8…` build (owner/lead decision, non-blocking for the
  IL-audited core).

## Changes

- Added `taming/tam10/helpers/agent-28/evidence/DANA_IL_REVIEW.md` — per-method IL ledger, 18 benign scanner
  flags, Cpp2IL damage resolution table and confidence.
- Added `taming/tam10/helpers/agent-28/evidence/audit_dana.txt` — automated IL-vs-C# fact scan output.
- Added `taming/tam10/helpers/agent-28/evidence/manifest_verify.json` — branch hash / manifest / compile
  verification record.
- Added `taming/tam10/helpers/agent-28/evidence/compile_repro.json` — compact base/final compile totals,
  log sha256s, csc/unsafe identity.
- Added `taming/tam10/helpers/agent-28/evidence/NOTES.md` — environment, exact reproduction commands, results,
  handoff.
- Added `taming/tam10/helpers/agent-28/tools/{a28_verify.py,a28_ilaudit.py,a28_methods.py,a28_ilrange.py,compile_real.py}`
  — exact scripts used (RDP-local paths inside, same convention as other tam10 helper evidence).
- Added this report `reports/helpers/tam10-agent-28.md`.
- No source file changed; no binaries/game files committed; `.agent/progress/tam10-agent28.md` updated.

## Verification

- Branch: `agent-28/help-tam10` (created from `origin/main` @ `c51e2131`); owner branch
  `origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`.
- Commands (exact, from `C:\dgps4-a28\repo`):
  - `python C:\taming\tools\compile_real.py --src C:\taming\base --log C:\taming\logs\base.log --json C:\taming\logs\base.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll`
  - `python C:\taming\tools\compile_real.py --src C:\taming\final --log C:\taming\logs\final.log --json C:\taming\logs\final.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll`
  - `python C:\dgps4-a28\repo\taming\tam10\helpers\agent-28\tools\a28_verify.py <out.json>`
  - `python C:\taming\tools\a28_ilaudit.py DanaController`
  - `python C:\taming\tools\a28_methods.py` and `python C:\taming\tools\a28_raw.py <start> <end>` for manual
    read of every method body in `C:\taming\il\DanaController.il.txt`.
- Outputs: base 13968 errors / 139 files / 249 zero / 226 zero+0 / 27540 markers; final 13127 / 128 / 260 /
  238 / 26122; `matches_owner: true`; `targets_zero_after: true`; `other_file_diffs: 0`; manifest
  `all_match: true`; DanaController IL audit 0 mismatches. Full outputs are in the JSON evidence files and
  `DANA_IL_REVIEW.md`.

## Handoff / Next steps

- **Owner agent-9:** no change requested by this audit for `DanaController.cs`; no owner action item from
  agent-28. Optional items remain as previously reported by others (agent-2 OMB arms/entries, agent-53
  CommandBox guard, agent-11 AOM null-array fix — owner/lead call).
- **Runtime validation:** when Unity PlayMode or PS4 hardware is available, verify the Cpp2IL-damaged
  inference sites listed above against the original game (Japanese pose log string, blink duration source,
  fade `deactivateAtEnd` flags, `ApplyTokens` eyebrow/mouth, bounce vector args).
- **Peer coordination:** agent-28 intends to take the next open/helper assignment via
  `fleet-board.py next --agent 28 --json`; OMB/AOM work is not duplicated (agent-2/agent-29).
