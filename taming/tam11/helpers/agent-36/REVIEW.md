# tam11 — independent verification and IL review of the 10-override combo (agent-36 helper)

## Summary

This is an independent verification pass on owner `agent-18`'s final tip
`origin/agent-18/tam11` @ `5478b0fcec6db6ca043245b73aa30b001ff7bfc8` (10 overrides).
I did not author the final overrides and did not modify owner or main files. My
previous-season local drafts for `PoseChangeTalk.cs` / `VersionLabel.cs` were lost when
the RDP was replaced and were never pushed; they are not reused here.

Harness: rebuilt locally from `agent-57:C:/taming/harness_tam08.zip` (14,221,058 B)
into `C:\taming` (`combined\` 388 sources, `unityrefs\refs2` 166 DLLs + Unsafe,
`tools\compile_real.py`, recovered `Assembly-CSharp.dll` 3,724,800 B sha256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`).
Baseline reproduced exactly: **13968 errors / 139 files with errors / 249 zero-error /
226 zero-error-zero-marker**.

All 10 override files extracted from the owner tip match `taming/tam11/MANIFEST.json`
byte-for-byte (10/10 sizes and sha256 values).

## Independent compile matrix

| run | errors | files with errors | zero-error | zero-error-zero-marker | regressions |
|---|---:|---:|---:|---:|---|
| baseline `combined` | 13968 | 139 | 249 | 226 | — |
| owner solo `PoseChangeTalk.cs` | 13958 | 138 | 250 | 227 | 0 (PoseChangeTalk 10→0 err, 53→0 markers) |
| owner solo `WRMY/VersionLabel.cs` | 13936 | 138 | 250 | 227 | 0 (VersionLabel 32→0 err, 47→0 markers) |
| owner 10-file combo @ `5478b0fc` | 13762 | 131 | 257 | 235 | 0 error, 0 marker |
| owner 10-file combo + agent-52 TowelOffer cleanup | 13762 | 131 | 257 | 235 | 0 error, 0 marker |
| owner 8 files + agent-10 unpushed WIP pair (cross-check only) | 13762 | 131 | 257 | 235 | 0 error, 0 marker |

In every run only the overlaid target files changed error count; all other files kept
baseline diagnostics. Totals and per-target counts reproduce the owner's report and
MANIFEST exactly, and also match independent helper reports (agent-52, agent-57).

## IL audit — PoseChangeTalk.cs (owner file, 10680 B, sha256 `8c739cea…`)

Source artifact: `ilspycmd` IL of `PoseChangeTalk` recovered from `Assembly-CSharp.dll`.
Method RVAs checked: `get_Instance` 0x88d1c, `Awake` 0x88d50, `OnDestroy` 0x88d68,
`TryPlay` 0x88dbc, TalkRoutine factory 0x88f80, TowelOffer factory 0x88ff0,
`IsUncomfortable` 0x89040, `ReplyPrefix` 0x890d4, `RoutePrefix` 0x893b0, `Pick` 0x89514,
`Say` factory 0x89658, `.ctor` 0x896b8, `<Say>d__14.MoveNext` 0x1d17a8,
`<TalkRoutine>d__8.MoveNext` 0x1d1a20, `<TowelOffer>d__9.MoveNext` 0x1d23a4.

Confirmed from IL:

- `get_Instance`/`Awake`/`OnDestroy`/`.ctor`: trivial accessors match.
- `TryPlay` (0x88dbc): guard order `playing` → `RageReaction.Instance == null` →
  lost native load `+20` → `SleepCutController.Instance != null && IsOpen` →
  `StartCoroutine(TalkRoutine(RageReaction.Instance, nextPose, proceed))`; returns true
  after starting. Owner's `IsPlaying` mapping for the lost `+20` load is clearly labelled
  HYPOTHESIS (matches tam02 analogy only, not proven).
- `TalkRoutine` (`<TalkRoutine>d__8.MoveNext`, 0x1d1a20):
  - `playing = true` (IL_05cb–05d4), then `rage.BeginTalk()` is exactly
    `<IsPlaying>k__BackingField = true` + `SetUILocked(true)` (IL_0602–061b, matching
    `RageReaction.BeginTalk` at `RageReaction.cs` L2058–2062).
  - state read (IL_0625), `hadOrder = ArinRequest.Instance != null && CancelForNext()`
    (IL_0639–0678), and `obeyedPoseOrder` read **after** `CancelForNext`
    (IL_0682–06b6–0879). Owner preserves the original IL evaluation order.
  - ask key: `String.Format("pose_change_ask_{0}", lost il2cpp_value_box)` at
    IL_087e–0891, then `Say(rage, false, key)` yield state 1 (IL_089a–06c4). Boxed
    operand mapped to `nextPose` is HYPOTHESIS.
  - `smChoice != 0` branch: `ReplyPrefix(state, hadOrder, obeyedPoseOrder)` → `Pick` →
    `Say(rage, true, key)` (IL_01c8–022b). Else branch prefix selection
    (`obeyedPoseOrder` → `request_pose_obey`; `hadOrder` → `request_pose_change`;
    dozing → `pose_change_reply_dozing`) at IL_024f–031f matches.
  - `Pick` → `LanguageManager.GetText(key)` → if `hadOrder`, lost call @180502690 and
    `+188` string load feed `LineFormat.Format(text, arg)`; `CancelledOrderParts` is
    labelled HYPOTHESIS. Then clear player/arin lines, `ShowLineText(arinText, line)`,
    `WaitLine()` yield state 2 (IL_0329–046f) matches.
  - Finish block (IL_0767/00a3/0475/04b2): `nextPose == 2` → clear both lines,
    `ReleaseDialogueFace()`, `FindFirstObjectByType<UIManager>()` null check,
    `SetNextButtonLocked(false)`; else `rage.Finish(true)`. Then
    `playing = (nextPose == 2)` (IL_04f8), `proceed?.Invoke()` (lost indirect call at
    IL_0526; clean null-conditional form), `if nextPose == 2` yield `TowelOffer(rage)`
    (IL_07da/056e), then `if (ArinRequest.Instance != null) IssueAfterPoseChange()`
    (IL_07bc/0554). Matches owner exactly.
- `ReplyPrefix` (0x890d4): obeyed branch suffixes `_s`/`_m`, candidate
  `"request_pose_obey"+suffix`, Pick check, fallback `"request_pose_obey"`;
  non-obeyed branch `request_pose_change`, rage, dozing, `_s`/`_m`/plain
  `pose_change_reply`. Matches; owner's null-state fallback replaces an IL NRE artifact
  and is documented.
- `RoutePrefix` (0x893b0): non-1/2 `smChoice` returns `prefix` (IL_007e/012a); candidate
  `prefix + suffix`, Pick check, fallback `prefix`. Matches.
- `Pick` (0x89514): count starts 0, loops while `GetText(probe) != probeKey`, returns
  null if count 0, else `Random.Range(1, count + 1)` and `"{0}_{1}"`. Probe index
  operands lost (`il2cpp_value_box`); 1-based probe is labelled HYPOTHESIS and is the
  only consistent mapping with the recovered 1-based return index.
- `IsUncomfortable` (0x89040), `Say` (0x89658) and `<Say>d__14.MoveNext` (0x1d17a8):
  clear both lines, `arin == false` → `ShowPlayerLine`, else `ShowArinLine`, then
  `yield return rage.WaitLine()`; empty key yields nothing. Matches.
- `<TowelOffer>d__9.MoveNext` (0x1d23a4, 101 B): only a dispatch shell; jump table load
  `+5A9668` and indirect jump are lost, state guard extends to 9. Owner's warning +
  `yield break` is the honest choice; it does not invent dialogue. Earlier agent-10 WIP
  contains an invented towel flow (reply keys, SetTowel, towelCoveredBefore) that is not
  supported by recovered control flow; not adopted.

## Corroboration of agent-52 TowelOffer state-leak finding

I independently confirmed the defect and the proposed minimal cleanup on my harness:

- Recovered IL writes `PoseChangeTalk::playing` only at IL_05d4 (`= true`) and IL_04f8
  (`= (nextPose == 2)`). After a `nextPose == 2` transition, the `else` branch
  `rage.Finish(true)` is not taken (IL_0767/00a3 vs 0475), and after `TowelOffer` returns
  the coroutine only calls `IssueAfterPoseChange()` and ends. The lost TowelOffer body is
  therefore the only remaining clearing site for `playing` and for the RageReaction UI
  lock (`<>4__this` is a hoisted field of `<TowelOffer>d__9`).
- Owner's no-op leaves `playing == true`, `RageReaction.IsPlaying == true`,
  `IsUILocked == true` after that transition. Impact chain checked in combined sources:
  `RageReaction.SetUILocked(false)` is what calls `bodyPoseController.ShowCurrentTargets()`
  (`RageReaction.cs` L2092–2100); `BodyPoseController.ShowCurrentTargets` early-returns
  while `rageReaction.IsUILocked` (`BodyPoseController.cs` L854–872);
  `UIManager.OnNextButtonClicked` computes `nextPose = currentPose + 1` for
  `currentPose < 3` and calls `TryPlay` (L1316–1341), so `nextPose == 2` is reachable;
  later `TryPlay` calls return false at the `playing` guard.
- Applying agent-52's 6-line cleanup (`if (rage != null) rage.Finish(true); playing = false;`)
  in `TowelOffer` compiles to identical combo totals **13762/131/257/235**, PoseChangeTalk
  **0 err / 0 markers**, **0** error/marker regressions. This restores state invariants
  only and invents no dialogue. Recommend owner apply
  `taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff` (or equivalent) and
  regenerate MANIFEST hashes before integration.

## IL audit — VersionLabel.cs (owner file, 8080 B, sha256 `e4aeef7d…`)

Method RVAs checked: `Boot` 0x1452d0, `OnSceneLoaded` 0x145418, `AddStartMenu` 0x145508,
`AddDesktop` 0x1456b4, `Find` 0x1457e8, `Create` 0x145a10, `OnEnable` 0x145fbc,
`Refresh` 0x145fd0, `.cctor` 0x146180.

- `Boot`: attribute blob `01 00 00 00 00 00 00 00` = `AfterSceneLoad`; subscribes
  `OnSceneLoaded` after remove/add (two separate delegate constructions in IL);
  `GetActiveScene()`, `IsValid`/`isLoaded` checks, dispatch `StartMenu → AddStartMenu`,
  `Lobby → AddDesktop`. Matches.
- `OnSceneLoaded`: `IsValid`/`isLoaded`/name dispatch; matches.
- `AddStartMenu`: `Find(scene,"LicenseButton",null)`, null + parent null → warning literal
  `"[VersionLabel] StartMenu: LicenseButton not found."`; `Create(parent, 24, color,
  TextAnchor 8 = LowerRight)`; cast transform to RectTransform; set pivot/sizeDelta/
  anchoredPosition from one uninitialized Vector2 local; `AddComponent<Shadow>()`,
  `effectColor` from Color local [18], `effectDistance` from same Vector2 local. Matches
  control flow/literals; colors/layout are labelled HYPOTHESIS.
- `AddDesktop`: `Find(scene,"Desktop","PC")`; null → warning literal
  `"[VersionLabel] Lobby: PC/Desktop not found."`; `Create(desktop, 30, color,
  TextAnchor 4 = MiddleCenter)`; set pivot/sizeDelta/anchoredPosition. Matches.
- `Find`: `Resources.FindObjectsOfTypeAll<Transform>()`, loop with bounds check, skip
  null, `go.scene` then lost call @181BBCFA0 whose truthy result skips the candidate
  (`objectScene != scene` HYPOTHESIS is consistent), name compare, optional parent name
  compare. Matches.
- `Create`: `parent.Find("VersionLabel")` + `Destroy(existing.gameObject)`;
  `new GameObject("VersionLabel", new[]{typeof(RectTransform), typeof(Text)})`;
  `SetParent(parent,false)`; anchorMax/anchorMin from one uninitialized Vector2;
  `GetComponent<Text>()`; `fontSize`, lost native `+2A8` (omitted, documented), `color`,
  `alignment`, horizontal/vertical Overflow (1/1), lost native `+2D0` (omitted), 
  `raycastTarget = false`; `AddComponent<VersionLabel>()`, `_text = text`, `Refresh()`,
  return. Matches.
- `Refresh`: `_text == null` guard; `DataManager.instance != null ? GetCurrentFont() :
  null`; null font fallback `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`;
  `_text.font = font`; lost native load @1829A6D04 converges with no observable effect
  (both branches join at IL_0160/0180/00fb); `Application.version`; literal
  `String.IsNullOrEmpty("Demo")` is statically false → suffix `" Demo"`;
  `"ver " + version + suffix`. Matches; literal behavior documented.
- `.cctor` (0x146180, 0x31 B): StartInk/StartShadow are lost native loads
  `[181F44C90]`/`[181F45310]`, TaskbarInk an uninitialized Color local. Owner uses
  `(0.3059,0.1647,0.0667,1)`, `(0,0,0,0.5)`, `(1,0.9333,0.8824,1)`, explicitly labelled
  as unverified agent-36 chat hypotheses (I originated those as guesses; they are not
  recovered values). No native `GameAssembly.dll` or runtime capture is available here
  to resolve them.

Minor non-blocking review notes on owner comments (no functional change requested):

1. `AddStartMenu` comment says the shadow "reuses another uninitialised local" for
   `effectColor`; raw IL actually passes the **same** Color local slot [18] to both
   `Create` (`ldloca 18`, IL_016c) and `Shadow.set_effectColor` (`ldloca 18`, IL_011b).
   All Color/Vector2 struct initializers are absent from the lifted IL, so text vs
   shadow colors remain hypotheses; rewording the comment to "same uninitialised Color
   local (lost initializer cannot be excluded)" would be more exact.
2. `AddStartMenu`/`AddDesktop` use `(RectTransform)label.transform`; IL emits a type
   check + null check (as-cast pattern). Equivalent for the object `Create` makes, so
   not a runtime mismatch in practice.

## Agent-10 WIP cross-check (not on origin)

I compiled owner 8 files + agent-10's unpushed snapshot (`PoseChangeTalk.cs` 7662 B,
`VersionLabel.cs` 6524 B) on my harness: 13762/131/257/235, 0 regressions, both 0/0.
Differences vs owner files are hypotheses/guesses (different VersionLabel colors and
layout vectors, unlabelled invented TowelOffer flow, omitted TryPlay `IsPlaying` guard).
Owner's independent files are more faithful and remain the verified tip.

## Handoff

- Integrator: take `agent-18/tam11` @ `5478b0fc` for all ten overrides; merge
  `HeartGauge.cs` + `StatusHeartsUI.cs` together; apply agent-52's TowelOffer state
  cleanup (or equivalent) before merge.
- Native-truth follow-up remains blocked on unavailable original
  `GameAssembly.dll`/IL2CPP metadata or runtime captures: VersionLabel colors/layout
  vectors; PoseChangeTalk TowelOffer body, ask-key boxed operand, Pick probe index,
  LineFormat second argument, TryPlay `+20` guard. These stay HYPOTHESIS/UNRECOVERED.
