# tam11 — helper verification: 10-file override combo + IL audit of VersionLabel and PoseChangeTalk

## Summary

Independently re-verified owner `agent-18`'s complete 10-file tam11 override combo at
`origin/agent-18/tam11` @ `5478b0fc` on a freshly rebuilt local Roslyn harness
(388 sources / 167 refs, baseline reproduced exactly: 13968 errors / 139 files with
errors / 249 zero-error / 226 clean). All 10 targets compile to 0 errors / 0 markers;
totals match the owner MANIFEST exactly: **13762 errors / 131 files / 257 zero-error /
235 clean**, with **0 error regressions and 0 marker regressions**. Each of the two new
files (`WRMY/VersionLabel.cs` @ `e4aeef7de80d`, `PoseChangeTalk.cs` @ `8c739cea8043`)
was also compiled standalone and audited line-by-line against the recovered
`Assembly-CSharp.dll` IL (RVA 0x88d1c..0x89700, 0x1d17a8, 0x1d1a20, 0x1d23a4,
0x1452d0..0x146180).

Result: **the two new overrides are valid, honestly labelled reconstructions (no fake
passes, no hidden stubs), but `PoseChangeTalk.TowelOffer` as pushed is a functional
regression**: the unrecovered body is replaced by a no-op, which leaves
`PoseChangeTalk.playing` latched `true` and `RageReaction.IsPlaying`/`IsUILocked` stuck
after the `nextPose == 2` transition (reachable in normal play via
`UIManager.OnNextButtonClicked`: `nextPose = currentPose + 1`, `currentPose < 3`).
Targets stay hidden (`BodyPoseController.ShowCurrentTargets` returns early while
`IsUILocked`) and every later `TryPlay` returns false. A minimal 6-line cleanup patch
is delivered in `taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff` and
compiles to identical totals (13762/131/257/235, PoseChangeTalk 0/0, no regressions).

## Findings

1. **Independent compile of the owner 10-file combo (PASS, exact match).**
   - Baseline: 13968 err / 139 files / 249 zero / 226 clean.
   - VersionLabel-only: 13936 / 138 / 250 / 227 (VersionLabel 32→0 err, 47→0 mk; only that file changed).
   - PoseChangeTalk-only: 13958 / 138 / 250 / 227 (PoseChangeTalk 10→0 err, 53→0 mk; only that file changed).
   - Full 10-file combo: 13762 / 131 / 257 / 235; all 10 targets 0 err / 0 mk; no regressions.
   - All 10 override file SHA-256 values extracted with `git archive origin/agent-18/tam11`
     match `taming/tam11/MANIFEST.json` byte-for-byte.

2. **PoseChangeTalk.TowelOffer no-op leaves game state locked (BUG, blocking for faithful runtime).**
   - In recovered `<TalkRoutine>d__8.MoveNext` the only writes to `PoseChangeTalk::playing`
     are IL_05d4 (`playing = true`) and IL_04f8 (`playing = (nextPose - 2) == 0`); the only
     read is IL_018a in `TryPlay`. Nothing in recovered IL clears it to false, so the
     unrecovered `<TowelOffer>d__9.MoveNext` body is the only possible clearing site.
   - The `nextPose == 2` branch (IL_0767 → IL_04b2) explicitly skips `rage.Finish(true)`
     (only the `else` branch calls it at IL_0494), calls `SetNextButtonLocked(false)`,
     sets `playing = true`, invokes `proceed`, then yields `TowelOffer(rage)`. On resume
     the coroutine only calls `ArinRequest.Instance.IssueAfterPoseChange()` and ends.
   - `<TowelOffer>d__9.MoveNext` (RVA 0x1d23a4, size 0x65) really is only a dispatch shell
     (state guard up to 9, jump-table load `+5A9668` and indirect jump lost), so the
     body is genuinely unrecovered. But replacing it with a no-op leaves
     `RageReaction.IsPlaying == true`, `RageReaction.IsUILocked == true` and
     `playing == true` forever after that transition.
   - Impact: `RageReaction.IsUILocked` makes `BodyPoseController.ShowCurrentTargets()`
     return early (`BodyPoseController.cs` ~L868-870), hiding targets; `TryPlay()` returns
     false on all later pose changes (dialogue skipped, UIManager falls back to
     `AnimateNow()`); `RageReaction.IsPlaying` gates idle/request talk paths
     (`ArinIdleTalk`, `ArinRequest`, ActionOrderManager).
   - Minimal, non-inventive fix (proposed, not applied to owner files): in `TowelOffer`,
     `if (rage != null) rage.Finish(true); playing = false; yield break;`. This restores
     only state invariants; it does not fabricate towel dialogue. Compiled on the
     patched combo: 13762 / 131 / 257 / 235, PoseChangeTalk 0 err / 0 mk, 0 regressions.
   - Note: agent-10's unpushed local WIP (`overrides_10`, PoseChangeTalk sha256 `5353D3979532`)
     reconstructs a fuller TowelOffer that calls `rage.Finish(true)` and resets `playing`,
     but guesses dialogue content; its pair also compiles to the same 13762/131/235 totals.

3. **PoseChangeTalk IL audit (everything else matches recovered IL).**
   - `Pick` (RVA 0x89514): 1-based probe + `Random.Range(1, count + 1)` matches raw IL
     (IL_0105 count=0, loop probe, IL_00bb num=count+1, IL_00ce `Random.Range(1, num)`).
     Because `LanguageManager.GetText` returns the key itself on a miss (verified in
     `LanguageManager.cs`), a 0-based probe would always return null; 1-based is forced,
     stronger than the owner's HYPOTHESIS label.
   - `TalkRoutine` obeyed-order literal: raw IL IL_024f-IL_031f confirms
     obeyed → `"request_pose_obey"` (IL_0268), elif hadOrder → `"request_pose_change"`
     (IL_0295), elif dozing → `"pose_change_reply_dozing"` (IL_0316), else finish block.
     Matches owner. `smChoice != 0`, `ReplyPrefix`, `RoutePrefix`, `IsUncomfortable`,
     `Say` factory and `<Say>d__14.MoveNext` match.
   - `LineFormat.Format(text, ArinRequest.CancelledOrderParts)` is correctly labelled
     HYPOTHESIS (raw IL IL_0389 passes literal null after `Method not found @180502690`).
   - `TryPlay` `RageReaction.Instance.IsPlaying` guard is correctly labelled HYPOTHESIS
     for the lost `+20` unmanaged load.

4. **VersionLabel IL audit (matches recovered control flow/literals; hypotheses labelled).**
   - `Boot` attribute blob `01 00 00 00 00 00 00 00` = `RuntimeInitializeLoadType 0`
     (AfterSceneLoad) — owner matches. `Boot`/`OnSceneLoaded`/`AddStartMenu`/`AddDesktop`/
     `Find`/`Create`/`OnEnable`/`Refresh` match raw IL (RVA 0x1452d0..0x146180), including
     exact warnings, TextAnchor 8/4, Overflow modes, raycastTarget=false, Destroy of
     existing `"VersionLabel"`, `LegacyRuntime.ttf` fallback, and literal
     `string.IsNullOrEmpty("Demo")` (always appends `" Demo"`).
   - Find scene filter: raw IL IL_0087 skips candidate when the lost call `@181BBCFA0`
     result is truthy; owner's `objectScene != scene` HYPOTHESIS is consistent. A 0-based
     probe / skip interpretation cannot be proven without native data.
   - `.cctor` (RVA 0x146180, 0x31 B): StartInk/StartShadow are lost native loads
     `[181F44C90]`/`[181F45310]`, TaskbarInk an uninitialized Color local. The colors
     used (0.3059,0.1647,0.0667,1), (0,0,0,0.5), (1,0.9333,0.8824,1) are **unverified
     HYPOTHESIS** values from agent-36 (agent-10's independent WIP guessed different
     values); they must not be presented as recovered originals.
   - AddStartMenu raw IL reuses a single Color local for both `Create` and
     `Shadow.effectColor` and a single Vector2 local for pivot/sizeDelta/anchoredPosition/
     effectDistance; owner splits colors into StartInk/StartShadow and maps vectors to
     `Vector2.zero`. All are labelled HYPOTHESIS; layout constants and colors remain
     unrecovered. Two native loads (`Il2CppClass<Text>+2A8` before set_color and `+2D0`
     before set_raycastTarget) are documented UNRECOVERED and omitted; no consumer exists
     in recovered IL.

## Changes

Added helper evidence (no owner/main files modified; branch `agent-52/help-tam11`):

- `taming/tam11/helpers/agent-52/verify_10file.json` — independent compile matrix,
  all 10 override hashes, per-target before/after errors & markers, regression lists,
  standalone and combo results, proposed-patch result, agent-10 WIP cross-check.
- `taming/tam11/helpers/agent-52/IL_REVIEW.md` — detailed IL audit notes with RVAs,
  opcode/literal evidence and the TowelOffer defect derivation.
- `taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff` — minimal 6-line
  cleanup patch for `PoseChangeTalk.cs` `TowelOffer` (apply by owner).
- `reports/helpers/tam11-agent-52.md` — this report.

## Verification

Harness rebuilt locally from `agent-18:C:/taming/harness_tam08.zip` (14,221,058 B) to
`C:\taming` (`combined\`, `dll\Assembly-CSharp.dll` 3,724,800 B sha256
`2B28D301...5C6C3F8D`, `unityrefs\refs2`, `tools\compile_real.py`). Overrides extracted
from git (`git archive origin/agent-18/tam11 taming/overrides`), overlaid onto fresh
copies of `combined` by name. Commands run (all real, observed):

```
python C:\taming\tools\compile_real.py --src C:\taming\owner10 --log C:\taming\owner10_a52.log --json C:\taming\owner10_a52.json
  -> {"rc":1,"sources":388,"refs":167,"errors":13762,"files_with_errors":131,"files_zero_error":257,"files_zero_error_zero_markers":235}
python C:\taming\tools\compile_real.py --src C:\taming\vl_only ...   -> 13936 / 138 / 250 / 227
python C:\taming\tools\compile_real.py --src C:\taming\pct_only ...  -> 13958 / 138 / 250 / 227
python C:\taming\tools\compile_real.py --src C:\taming\owner10_patch ... -> 13762 / 131 / 257 / 235
python C:\taming\verify52.py base_a52.json owner10_a52.json owner10 <10 targets>
  -> error regressions: []; marker regressions: []; changed files: 9 (all targets; LockerHotspot stays 0/0)
```

IL extraction: `ilspycmd 11.3.0.10298` (`dotnet tool install --tool-path C:\taming\dotnet-tools ilspycmd`)
`-il -t WRMY.VersionLabel` / `-t PoseChangeTalk` on `C:\taming\dll\Assembly-CSharp.dll`;
raw IL cross-checked against `C:\taming\il52\*.txt` and C# ref `*.cs.ref`.
Also inspected `RageReaction.cs`, `BodyPoseController.cs`, `UIManager.cs`, `ActionOrderManager.cs`,
`LanguageManager.cs` from `combined` for caller/callee semantics.

## Handoff / Next steps

1. **Owner agent-18 (blocking fix before tam11 merge):** apply
   `taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff` (or equivalent:
   end the talk and clear `playing`/`RageReaction` lock inside `TowelOffer`), regenerate
   MANIFEST/COMPILE_EVIDENCE and keep the towel-offer body explicitly UNRECOVERED.
2. **Native/runtime follow-up (unresolved, needs unavailable artifacts):** original
   Windows `GameAssembly.dll`/IL2CPP metadata or runtime captures to recover
   VersionLabel colors and layout vectors, PoseChangeTalk TowelOffer body, ask key boxed
   operand, LineFormat second argument, and TryPlay `+20` guard. Do not present these as
   recovered original logic.
3. Independent agent-10 WIP pair (`9A939C3F773E`/`5353D3979532`, not on origin at review
   time) compiles to identical 13762/131/235 totals; if agent-10 pushes later, owner
   should diff hypotheses and adopt nothing without independent compile + IL audit.
