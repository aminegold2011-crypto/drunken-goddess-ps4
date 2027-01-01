# tam11 — agent-10 independent IL / behavior audit

Artifact under audit: recovered managed `Assembly-CSharp.dll`
(`C:\taming\dll\Assembly-CSharp.dll`, 3,724,800 B, SHA-256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`).
No native `GameAssembly.dll` is available on this host, so native-lost operands stay
labelled HYPOTHESIS/UNRECOVERED.

IL text dumps parsed independently for this audit:

| file | bytes | sha256 |
|---|---:|---|
| `C:\taming\il\PoseChangeTalk.il.txt` | 71,423 | `5cd21dd847acbad31bd001ea7e7a5270b8128924e7c33faca00972083e926fda` |
| `C:\taming\il\VersionLabel.il.txt` | 44,616 | `3f13c094a7452ac7064cd0dfaeaee4ce47008df50770f6f477d846b409a6a048` |

Provenance: these two files are ilspycmd text dumps of the recovered DLL made on agent-57
(`C:\taming\a57\il\`) from the same shared DLL and copied locally; method RVAs and
ownership below match the owner manifest (`taming/tam11/MANIFEST.json`, 10/10 file
hash matches reproduced in `MANIFEST.json`).

## 1. BLOCKING state leak in owner `PoseChangeTalk.TowelOffer` no-op (confirmed)

Owner artifact: `PoseChangeTalk.cs` (10,680 B, sha256
`8c739cea804373c325ac69814e4edb5462c7881db72e24c5f202d74364eaa75f`).
Its `TowelOffer` body only logs `Debug.LogWarning(...)` and executes `yield break`.

### 1.1 `playing` is the re-entrancy latch checked by `TryPlay`

`PoseChangeTalk::TryPlay` (RVA 0x88dbc) lines 1744-1754 of the IL dump:

```
IL_0180: ldsfld RageReaction RageReaction::'<Instance>k__BackingField'
IL_0185: stloc 8
IL_0189: ldarg.0
IL_018a: ldfld bool PoseChangeTalk::playing
IL_018f: ldc.i4 0
IL_0194: ceq
IL_0196: ldc.i4.0
IL_0197: ceq
IL_0199: stloc 9
IL_019d: ldloc 9
IL_01a1: brtrue IL_0129        // IL_0129: ldc.i4.0 -> return false
```

So any true `playing` makes every later `TryPlay` return false.

### 1.2 `TalkRoutine.MoveNext` sets the latch and the RageReaction lock at entry

`PoseChangeTalk/'<TalkRoutine>d__8'::MoveNext` (RVA 0x1d1a20, 2,270 bytes), prologue
block lines 915-950:

```
IL_059d: ldarg.0
IL_059e: ldc.i8 4294967295
IL_05a7: stfld int32 PoseChangeTalk/'<TalkRoutine>d__8'::'<>1__state'   // state = -1
...
IL_05cb: ldloc 4                // local 4 = <>4__this (set at IL_06ed from IL_06ee)
IL_05cf: ldc.i4 1
IL_05d4: stfld bool PoseChangeTalk::playing
...
IL_0602: ldloc 9
IL_0606: ldc.i4 1
IL_060b: stfld bool RageReaction::'<IsPlaying>k__BackingField'
IL_0610: ldarg.0
IL_0611: ldfld ... rage
IL_0616: ldc.i4 1
IL_061b: call instance void RageReaction::SetUILocked(bool)
```

That is exactly `playing = true; rage.BeginTalk();` (BeginTalk = IsPlaying=true +
SetUILocked(true)), as reconstructed by the owner.

### 1.3 Only the `nextPose != 2` branch calls `rage.Finish(true)` and clears `playing`

Finish block at lines 1052-1063:

```
IL_0767: ldarg.0
IL_0768: ldfld ... rage
IL_076d: stloc 13
IL_0771: ldarg.0
IL_0772: ldfld int32 ... nextPose
IL_0777: ldc.i4 2
IL_077c: ceq
IL_077e: ldc.i4.0
IL_077f: ceq
IL_0781: stloc 25              // local25 = !(nextPose == 2)
IL_0785: ldloc 25
IL_0789: brtrue IL_0475        // nextPose != 2 -> IL_0475
IL_078e: br IL_00a3            // nextPose == 2 -> towel-path finish block
```

* `nextPose != 2` path: `IL_0475` → `IL_0494..IL_049f` calls
  `RageReaction::Finish(true)` (line 837), then falls into `IL_04b2`.
* `nextPose == 2` path: `IL_00a3..IL_0169` clears player/arin lines, calls
  `ReleaseDialogueFace()`, finds `UIManager`, calls `SetNextButtonLocked(false)`, then
  `IL_0180: br IL_04b2`. **No `Finish` call and no `SetUILocked(false)` anywhere on
  this path.**

Both paths then converge at `IL_04b2` → `IL_04d1..IL_04f8` (lines 842-863):

```
IL_04d1: ldarg.0
IL_04d2: ldfld int32 ... nextPose
IL_04d7: ldc.i4 2
IL_04dc: sub
IL_04dd: stloc 60
IL_04e1: ldloc 60
IL_04e5: ldc.i4 0
IL_04ea: ceq
IL_04ec: stloc 61              // local61 = (nextPose == 2)
IL_04f0: ldloc 4               // this
IL_04f4: ldloc 61
IL_04f8: stfld bool PoseChangeTalk::playing
```

So `playing = (nextPose == 2)`: false (cleared) on the normal branch **after**
`Finish(true)`, **true** on the towel branch.

Then `proceed` is invoked (IL_0507..), followed by lines 881-898:

```
IL_0536: ldc.i4 2
... ceq ... stloc 53
IL_0545: brtrue IL_0569         // nextPose == 2 -> IL_0569 -> IL_07da
IL_054f: br IL_07bc             // nextPose != 2 -> ArinRequest.Instance.IssueAfterPoseChange()
```

and `IL_07da..IL_0801` constructs `PoseChangeTalk/'<TowelOffer>d__9`, copies `rage`
(IL_0578), sets current, sets state 4 and yields at `IL_059c`.

### 1.4 The lost `TowelOffer.MoveNext` is the only remaining clearing site

`PoseChangeTalk/'<TowelOffer>d__9'::MoveNext` (RVA 0x1d23a4, code size 0x65 = 101 B),
IL lines 1342-1372, is only a dispatch shell:

```
IL_0000: br IL_0036
IL_0005: ldc.i8 6442450944
...
IL_0012: ldstr "Unmanaged memory load: [v50 @ rdx_v1+5A9668+v31 @ rax_v2 (System.Int32)*4]"
IL_0017: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
...
IL_002c: ldstr "Indirect jump: v52 @ rcx_v3 (should have been resolved before IL gen)"
IL_0031: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
IL_0036: ...
IL_0040/0041: ldfld <>1__state
IL_0046: ldc.i4 9
IL_004b: cgt
...
IL_005f: ldc.i4 0
IL_0064: ret
```

State guard `state > 9` with a lost jump table (`+5A9668`); the coroutine had up to
nine yield states and its body is unrecoverable from this DLL. Within the recovered IL
there is **no other write to `playing`** (`IL_04f8`, `IL_05d4` only) and **no other
`Finish` / `SetUILocked(false)`** on the `nextPose == 2` path. The original TowelOffer
body therefore had to perform the post-towel state restoration; a no-op stub cannot.

### 1.5 Reachability and player-visible consequences

* Reachable: `UIManager.OnNextButtonClicked()` (`C:\taming\combined\UIManager.cs`
  lines 1316-1339) checks `currentPose < 3`, builds `nextPose = currentPose + 1` and
  calls `PoseChangeTalk.TryPlay(nextPose, proceed)`; when `currentPose == 1`,
  `nextPose == 2`.
* `RageReaction.Finish(bool unlockUI)` (`combined/RageReaction.cs` lines 2069-2090):
  stops annoyed pose, `ClearLine(playerText)`, `ClearLine(arinText)`, `IsPlaying = false`,
  and if `unlockUI` calls `SetUILocked(false)`.
* `RageReaction.SetUILocked(bool)` (lines 2092-2116): writes `IsUILocked`; when false
  calls `bodyPoseController.ShowCurrentTargets()`; when true calls
  `bodyPoseController.HideCurrentTargets()`, hides `ActionListPanel` and calls
  `uiManager.SetNextButtonLocked(true)`.
* `BodyPoseController.ShowCurrentTargets` (lines 854-872) returns immediately while
  `RageReaction.Instance.IsUILocked` is true.
* Therefore with the owner no-op: after the first pose 1→2 transition, `playing`,
  `IsPlaying` and `IsUILocked` stay true. Body targets stay hidden, the Next button
  stays locked, and every later `TryPlay` returns false (`IL_0189` guard).

### 1.6 Proposed cleanup (state restoration only; no dialogue invented)

`PROPOSED_TowelOffer_cleanup_agent10.diff` replaces the warning-only stub with:

```csharp
if (rage != null)
{
    rage.Finish(true);
}
playing = false;
yield break;
```

with an in-file `HYPOTHESIS (state restoration only; no dialogue is invented)` comment.
`Finish(true)` + `playing = false` is the same ending state as the normal branch
(`IL_049f` + `IL_04f8` with `nextPose != 2`). This is semantically identical to
agent-52's independently proposed diff (verified against
`origin/agent-52/help-tam11` at `c2362e5`); agent-10 derived it from the IL above before
comparing.

Verification on the independent harness:

* Patched combo (10 files): 13762 errors / 131 files / 257 zero-error / 235
  zero-error-zero-marker; PoseChangeTalk 10→0 errors, 53→0 markers; 0 error regressions,
  0 marker regressions (identical aggregate to owner combo).
* Patched PoseChangeTalk solo: 13958 / 138 / 250 / 227; PoseChangeTalk 0/0; 0
  regressions (identical aggregate to owner solo).
* Residual gap (unchanged, honest): the original towel dialogue/choice flow
  (`BodyPoseController.SetTowel/TowelOn`, `PlayerData.towelCoveredBefore`, `UIManager`,
  keys `towel_offer_reply_first_1`, `towel_skip_reply_1`, ...) remains UNRECOVERED
  because the 101-byte jump table is lost; recovering it needs native
  `GameAssembly.dll` or a runtime trace. The cleanup only prevents the latched-state
  regression.

## 2. `VersionLabel.AddStartMenu` shared uninitialized Color local (minor advisory)

Owner `WRMY/VersionLabel.cs` (8,080 B, sha256
`e4aeef7de80d23cdb2dbf12b8c3f5e73da0b4a875208cf2f560c73463f069989`) comment says the
IL "passes an uninitialised local Color to Create and reuses **another** uninitialised
local for the Shadow effectColor".

`VersionLabel::AddStartMenu` (RVA 0x145508) IL actually passes the **same** local
`[18]` (`Color`) to both calls:

```
IL_0117: ldloc 17
IL_011b: ldloca 18
IL_011f: call instance void [UnityEngine.UI]UnityEngine.UI.Shadow::set_effectColor(valuetype UnityEngine.Color)
...
IL_0163: ldloc 15
IL_0167: ldc.i4 24
IL_016c: ldloca 18
IL_0170: ldc.i4 8
IL_0175: call class WRMY.VersionLabel WRMY.VersionLabel::Create(Transform, int32, Color, TextAnchor)
```

The owner maps `Create` to `StartInk` and the shadow to `StartShadow`, while the IL used
one shared local (so both would be the same color if initialized from one static).
The three static Color fields are written only in `.cctor` (`IL_0011` StartInk,
`IL_0022` StartShadow, `IL_002b` TaskbarInk) and never read in the recovered IL; the
actual color values were lost. Finding: comment wording is inaccurate, and StartInk vs
StartShadow mapping is a HYPOTHESIS (the file already labels the colors UNRECOVERED
HYPOTHESIS / agent-36 hypotheses). Not compile-blocking; no behavior claim beyond
hypothesis.

## 3. `GambleRoulette.Roll` text keys not present in recovered artifacts (advisory)

Owner `GambleRoulette.cs` (5,258 B, sha256
`918f6f655bbf10723a49b54c3b79e63c46decc58ed7c587636c7199cd926a3cd`) labels the `Roll`
iterator body HYPOTHESIS (RVA 0x1c2ec8, 101 bytes, unresolved indirect jump). Its body
uses keys `undress_gamble_title`, `undress_gamble_chance`, `undress_gamble_success`,
`undress_gamble_fail`.

Independent string scans:

* `C:\taming\dll\Assembly-CSharp.dll`: these 4 keys occur 0 times as UTF-8 and 0 times
  as UTF-16LE, whereas recovered keys `towel_offer_reply_first_1` and
  `pose_change_ask_` each occur once as UTF-16LE.
* `origin/main:data/localization/localization.json` (1,489,004 B) and
  `data/gameplay/localization_keys.json` (101,397 B): 0 occurrences of
  `undress_gamble`, `pose_change_ask_`, `towel_offer`.

Finding: the four `undress_gamble_*` keys are invented placeholders inside an already
hypothesized body, not recovered strings; report/manifest wording should not describe
them as recovered localized keys. Not compile-blocking; flagged as advisory.

## 4. HeartGauge + StatusHeartsUI pairing (negative control, confirmed)

Solo overlays against baseline (13968 errors / 139 files / 249 zero / 226 clean):

| solo override | aggregate | target delta (err, mk) | regressions |
|---|---|---|---|
| `HeartGauge.cs` | 13969 / 139 / 249 / 227 | 1→0, 12→0 | **StatusHeartsUI.cs 0→2 errors** |
| `StatusHeartsUI.cs` | 13968 / 139 / 249 / 227 | 0→0, 40→0 | none |
| `VersionLabel.cs` | 13936 / 138 / 250 / 227 | 32→0, 47→0 | none |
| `PoseChangeTalk.cs` (owner) | 13958 / 138 / 250 / 227 | 10→0, 53→0 | none |
| `PoseChangeTalk.cs` (patched) | 13958 / 138 / 250 / 227 | 10→0, 53→0 | none |

`HeartGauge.cs` alone introduces 2 new errors in `StatusHeartsUI.cs`; both files must be
integrated as a pair. `StatusHeartsUI.cs` alone only clears its 40 markers and leaves
`HeartGauge.cs` at 1 error / 12 markers. Matches owner/integrator note and agent-55; not
a rubber stamp — reproduced on this host.
