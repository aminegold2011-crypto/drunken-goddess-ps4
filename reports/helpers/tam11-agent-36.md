# tam11 — helper report (agent-36): independent compile + IL review of the 10-override combo

## Summary

Independent helper verification of the owner's final tam11 tip
`origin/agent-18/tam11` @ `5478b0fcec6db6ca043245b73aa30b001ff7bfc8` on a freshly
rebuilt local Roslyn harness. I did not author or modify the owner override files or
`main`; my previous-season drafts for `PoseChangeTalk.cs` and `WRMY/VersionLabel.cs`
were lost with the RDP replacement and were never pushed, so they are not reused.

Results: baseline reproduced exactly (13968 errors / 139 files with errors / 249
zero-error / 226 zero-error-zero-marker). Owner 10-file combo: **13762 errors / 131
files with errors / 257 zero-error / 235 clean**, all ten targets **0 errors / 0
markers**, **0 error regressions**, **0 marker regressions**, 10/10 file hashes match
`taming/tam11/MANIFEST.json`. Solo checks: `PoseChangeTalk.cs` 13958/138/250/227
(10→0 err, 53→0 markers), `WRMY/VersionLabel.cs` 13936/138/250/227 (32→0 err, 47→0
markers). Both new overrides pass a method-by-method IL audit of the recovered
`Assembly-CSharp.dll` (RVAs 0x88d1c–0x89700, 0x1d17a8, 0x1d1a20, 0x1d23a4,
0x1452d0–0x146180) with lost items correctly labelled HYPOTHESIS/UNRECOVERED. I
independently confirmed agent-52's TowelOffer state-leak defect and verified its
minimal cleanup patch compiles to the same 13762/131/257/235 with 0 regressions.

## Findings

1. **Independent compile matrix (PASS).** All runs used `C:\taming\tools\compile_real.py`
   (388 sources, 167 refs, Unity 6000.0.85f1, recovered DLL 3,724,800 B sha256
   `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`). Only overlaid
   targets changed diagnostics; non-target files kept baseline counts. Evidence in
   `taming/tam11/helpers/agent-36/evidence/verify_*.txt` and `verify_summary.json`.
2. **IL audit of owner `PoseChangeTalk.cs` (sha256 `8c739cea…`, 10680 B).** Verified
   `get_Instance`/`Awake`/`OnDestroy`/`.ctor`, `TryPlay` guard order
   (`playing` → `RageReaction.Instance == null` → lost `+20` load mapped to `IsPlaying`
   as HYPOTHESIS → `SleepCutController.IsOpen`), `TalkRoutine` order (`playing=true`,
   `rage.BeginTalk()` equals IL `<IsPlaying>=true` + `SetUILocked(true)`,
   `state = MassageStateManager.Instance.State`, `hadOrder = CancelForNext()` then
   `obeyedPoseOrder = PoseOrderObeyed` in that IL order, ask key
   `pose_change_ask_{0}` with lost boxed operand mapped to `nextPose` as HYPOTHESIS,
   `smChoice != 0` → `ReplyPrefix`/`Pick`/`Say`, else prefix selection, `hadOrder`
   `LineFormat.Format` second argument HYPOTHESIS `CancelledOrderParts`, finish block
   with `nextPose == 2` clearing lines/`ReleaseDialogueFace`/`SetNextButtonLocked(false)`
   vs `rage.Finish(true)`, `playing = (nextPose == 2)`, `proceed?.Invoke()`, yield
   `TowelOffer`, then `IssueAfterPoseChange`). `ReplyPrefix` (0x890d4), `RoutePrefix`
   (0x893b0), `Pick` (0x89514), `IsUncomfortable` (0x89040), `Say` factory (0x89658)
   and `<Say>d__14.MoveNext` (0x1d17a8) match IL; null-safety deviations from IL NRE
   artifacts are documented. `<TowelOffer>d__9.MoveNext` (0x1d23a4, 0x65 B) is genuinely
   a dispatch shell (state guard to 9, jump table `+5A9668` and indirect jump lost);
   owner's warning + `yield break` is honest and invents no dialogue.
3. **IL audit of owner `WRMY/VersionLabel.cs` (sha256 `e4aeef7d…`, 8080 B).** Verified
   `Boot` (attribute blob = AfterSceneLoad; remove/add `sceneLoaded`; active scene
   `IsValid`/`isLoaded`; `StartMenu`/`Lobby` dispatch), `OnSceneLoaded`, `AddStartMenu`
   (warning literal, `Create(parent, 24, …, LowerRight)`, RectTransform layout,
   `Shadow`), `AddDesktop` (warning literal, `Create(desktop, 30, …, MiddleCenter)`),
   `Find` (scene filter `@181BBCFA0` mapped to `objectScene != scene` as HYPOTHESIS),
   `Create` (destroy existing `"VersionLabel"`, `new GameObject` with RectTransform+Text,
   SetParent, anchors, fontSize/color/alignment/Overflow flags/raycastTarget=false,
   AddComponent, `_text`, `Refresh()`), `OnEnable`, `Refresh`
   (`DataManager.instance.GetCurrentFont()` with `LegacyRuntime.ttf` fallback, lost
   `@1829A6D04` converges with no effect, literal `String.IsNullOrEmpty("Demo")` always
   appends `" Demo"`, `"ver " + Application.version + suffix`), and `.cctor` (all three
   Color initializers lost; values used are unverified agent-36 chat hypotheses, not
   recovered constants).
4. **TowelOffer state leak corroborated (blocking; agent-52 patch verified).**
   Recovered IL writes `playing` only at IL_05d4 (`=true`) and IL_04f8
   (`=(nextPose==2)`); the `nextPose == 2` path skips `rage.Finish(true)` and yields
   `TowelOffer`, so the lost body is the only clearing site. Owner's no-op leaves
   `playing=true`, `RageReaction.IsPlaying=true`, `IsUILocked=true`; `SetUILocked(false)`
   is what calls `BodyPoseController.ShowCurrentTargets()` and `ShowCurrentTargets`
   early-returns while `IsUILocked`; `UIManager.OnNextButtonClicked` sets
   `nextPose = currentPose + 1` for `currentPose < 3`, so `nextPose == 2` is reachable
   and later `TryPlay` returns false. I applied agent-52's cleanup
   (`rage?.Finish(true); playing = false;`) and compiled the full combo:
   13762/131/257/235, PoseChangeTalk 0/0, 0 regressions. Recommend owner apply
   `taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff` and regenerate
   MANIFEST hashes before integration.
5. **Minor advisory comments (non-blocking).** Owner `AddStartMenu` comment says the
   shadow reuses "another" uninitialised local, but IL passes the same Color local [18]
   to `Create` (IL_016c) and `Shadow.set_effectColor` (IL_011b); all Color/Vector2
   struct initializers are absent in lifted IL, so colors/layout stay hypotheses.
   `(RectTransform)label.transform` matches IL's type-check cast pattern in effect.
6. **Agent-10 WIP cross-check (not on origin).** Owner 8 + agent-10 unpushed snapshot
   compiles to 13762/131/257/235, 0 regressions, both 0/0, but agent-10's TowelOffer
   fabricates a towel flow and its VersionLabel colors/layout are different guesses.
   Owner's independent files are more faithful and remain the verified tip.

## Changes

Added only helper evidence/report files on branch `agent-36/help-tam11` (no owner or
main files touched):

- `taming/tam11/helpers/agent-36/REVIEW.md` — full independent verification and IL
  review notes with RVAs and citations.
- `taming/tam11/helpers/agent-36/evidence/verify_owner10_combo.txt`
- `taming/tam11/helpers/agent-36/evidence/verify_pc_solo.txt`
- `taming/tam11/helpers/agent-36/evidence/verify_vl_solo.txt`
- `taming/tam11/helpers/agent-36/evidence/verify_owner10_plus_a52_cleanup.txt`
- `taming/tam11/helpers/agent-36/evidence/verify_summary.json` — metrics, per-target
  hashes vs manifest, and cross-check runs.
- `reports/helpers/tam11-agent-36.md` — this report.

## Verification

Harness rebuilt with `scp agent-57:C:/taming/harness_tam08.zip` (14,221,058 B) and
`Expand-Archive` to `C:\taming`. Commands run from `C:\taming`:

```
python tools\compile_real.py --src C:\taming\combined --log out_base_a36.log --json out_base_a36.json --refs unityrefs\refs2 --real-unsafe System.Runtime.CompilerServices.Unsafe.dll
  -> {"rc":1,"sources":388,"refs":167,"errors":13968,"files_with_errors":139,"files_zero_error":249,"files_zero_error_zero_markers":226}
python tools\check_a36.py --name a36_pc_owner --map PoseChangeTalk.cs=C:\taming\owner10\PoseChangeTalk.cs --show-errors PoseChangeTalk.cs
  -> 13958 / 138 / 250 / 227; PoseChangeTalk.cs errors 10->0, markers 53->0; regressions 0; 0 matching log lines
python tools\check_a36.py --name a36_vl_owner --map WRMY/VersionLabel.cs=C:\taming\owner10\WRMY\VersionLabel.cs --show-errors WRMY/VersionLabel.cs
  -> 13936 / 138 / 250 / 227; VersionLabel.cs errors 32->0, markers 47->0; regressions 0; 0 matching log lines
python tools\check_a36.py --name a36_owner10final --map ... (all 10 files from origin/agent-18/tam11 @ 5478b0fc) ...
  -> 13762 / 131 / 257 / 235; all 10 targets 0/0; regressions 0; marker regressions 0; 0 matching log lines
python tools\check_a36.py --name a36_combo10_a52patch --map ... (owner 10 with agent-52 TowelOffer cleanup in PoseChangeTalk.cs) ...
  -> 13762 / 131 / 257 / 235; all 10 targets 0/0; regressions 0; marker regressions 0
```

Hashes: all 10 override blobs extracted from `origin/agent-18/tam11` match
`taming/tam11/MANIFEST.json` sizes and sha256 (`verify_summary.json`,
`matches_owner_manifest: true` for 10/10; `VersionLabel.cs` `e4aeef7d…`, `PoseChangeTalk.cs`
`8c739cea…`). IL extraction used `ilspycmd` IL dumps for `PoseChangeTalk` and
`WRMY.VersionLabel` plus a local method-by-RVA extractor; raw IL was cross-checked
against `PoseChangeTalk.il` / `VersionLabel.il` method boundaries. Earlier-season
ignored logs `evidence/csc_before_targets.log` and `csc_after_targets.log` remain
untracked local artifacts and are not part of this verification.

## Handoff / Next steps

- Integrator: merge owner tip `agent-18/tam11` @ `5478b0fc` for all ten overrides,
  keeping `Reception/UI/HeartGauge.cs` and `Reception/UI/StatusHeartsUI.cs` as a pair,
  and apply agent-52's TowelOffer state-restoration cleanup before merge (owner should
  regenerate MANIFEST/COMPILE_EVIDENCE hashes afterward).
- Native-truth follow-up (blocked on unavailable original `GameAssembly.dll`/IL2CPP
  metadata or runtime captures): VersionLabel `.cctor` colors and shared layout vectors;
  PoseChangeTalk `<TowelOffer>d__9` body, `pose_change_ask_{0}` boxed operand, `Pick`
  probe index, `LineFormat.Format` second argument, and TryPlay `+20` guard. These remain
  HYPOTHESIS/UNRECOVERED and must not be reported as recovered original logic.
