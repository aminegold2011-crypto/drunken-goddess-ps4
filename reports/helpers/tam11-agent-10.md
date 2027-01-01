# tam11 — helper report (agent-10): independent audit of the 10-file override set and TowelOffer state-leak fix

## Summary

Agent-10 independently rebuilt the Roslyn compile harness, reproduced the baseline,
compiled the owner's final 10-file override set (`origin/agent-18/tam11` @
`5478b0fcec6db6ca043245b73aa30b001ff7bfc8`) on a clean overlay of the recovered 388-source
tree, and audited the two newly reconstructed files (`PoseChangeTalk.cs`,
`WRMY/VersionLabel.cs`) against the recovered IL. Every numeric claim in the owner manifest
was reproduced exactly and independently.

One **blocking runtime state leak** in the owner `PoseChangeTalk.TowelOffer` no-op stub was
independently confirmed from IL: on the `nextPose == 2` path `TalkRoutine` skips
`rage.Finish(true)`, sets `playing = (nextPose == 2)` (true), and yields the unrecovered
`<TowelOffer>d__9`; a no-op stub leaves `playing`, `RageReaction.IsPlaying` and
`RageReaction.IsUILocked` latched true forever (later `TryPlay` returns false and body
targets stay hidden). A minimal state-restoration patch (`rage.Finish(true); playing =
false;`) was derived independently from the IL, compiled with no regressions, and matches
agent-52's proposal semantically. It does not invent the lost towel dialogue.

Two minor advisories from other helpers were independently verified (VersionLabel shared
Color local comment; GambleRoulette `undress_gamble_*` strings absent from the recovered
DLL/repo), and the HeartGauge+StatusHeartsUI pair requirement was reproduced with a solo
negative control.

Verdict: owner tip `5478b0fc` is compile-clean and manifest-faithful; **do not integrate
`PoseChangeTalk.cs` without the TowelOffer state-restoration patch** (or an equivalent
fix) and regenerated manifest hash. All non-recovered items remain labelled hypotheses;
none were rubber-stamped.

## Findings

### F1 (blocking, confirmed): owner `PoseChangeTalk.TowelOffer` no-op leaks state after `nextPose == 2`

Owner file: `PoseChangeTalk.cs`, 10,680 B, sha256
`8c739cea804373c325ac69814e4edb5462c7881db72e24c5f202d74364eaa75f`.

IL evidence (`PoseChangeTalk.il.txt`, sha256 `5cd21dd8...`, from the recovered DLL
`2b28d301...`; full quotes in `taming/tam11/helpers/agent-10/IL_AUDIT.md` section 1):

* `TryPlay` lines 1744-1754: loads `PoseChangeTalk::playing`; if true branches to
  `IL_0129` (`ldc.i4.0` → return false). `playing` is the re-entrancy latch.
* `TalkRoutine` prologue lines 915-950: `IL_05d4` sets `playing = true`, `IL_060b` sets
  `RageReaction::<IsPlaying>k__BackingField = true`, `IL_061b` calls
  `RageReaction::SetUILocked(true)`.
* Finish block lines 1052-1063: local25 = `!(nextPose == 2)`; `IL_0789: brtrue IL_0475`
  sends only the non-towel path to `IL_0494..IL_049f: rage.Finish(true)`. The
  `nextPose == 2` path (`IL_00a3..IL_0169`, then `IL_0180: br IL_04b2`) clears lines,
  calls `ReleaseDialogueFace()` and `UIManager.SetNextButtonLocked(false)` but never
  calls `Finish` or `SetUILocked(false)`.
* Both paths reach `IL_04f8: stfld bool PoseChangeTalk::playing` with
  `local61 = (nextPose == 2)` (lines 852-863): false/normal path clears it, towel path
  sets it true.
* After `proceed` is invoked, `IL_0536/IL_0545` branches `nextPose == 2` to `IL_0569 →
  IL_07da`, constructing `<TowelOffer>d__9`, yielding it at state 4 (`IL_059c`). The
  non-towel path calls `ArinRequest.Instance.IssueAfterPoseChange()` at `IL_0554`.
* `<TowelOffer>d__9::MoveNext` (RVA 0x1d23a4, code size 0x65/101 B; IL lines 1342-1372)
  is only a dispatch shell: `state > 9` guard and lost jump-table loads
  (`Unmanaged memory load: [v50 @ rdx_v1+5A9668+...*4]`, `Indirect jump: v52 @ rcx_v3`).
  The only writes to `playing` in the whole method are `IL_04f8` and `IL_05d4`; there is
  no other `Finish`/`SetUILocked(false)` on the towel path, so the lost TowelOffer body
  is the only possible state-restoration site.

Consequences confirmed in recovered code: `RageReaction.Finish(true)`
(`combined/RageReaction.cs` lines 2069-2090) is what clears `IsPlaying` and calls
`SetUILocked(false)`; `SetUILocked(false)` (lines 2092-2116) is what re-shows the body
targets and unlocks the Next button; `BodyPoseController.ShowCurrentTargets` (lines
854-872) early-returns while `IsUILocked` is true. Reachability: `UIManager.
OnNextButtonClicked` (`combined/UIManager.cs` lines 1316-1339) calls
`TryPlay(nextPose = currentPose + 1)` while `currentPose < 3`, so `nextPose == 2` occurs
on the pose-1→2 click. With the owner no-op, after that click `playing` stays true,
every later `TryPlay` returns false, targets stay hidden, and the Next button stays
locked.

### F2 (proposed fix, verified): minimal state restoration in `TowelOffer`

`taming/tam11/helpers/agent-10/PROPOSED_TowelOffer_cleanup_agent10.diff` replaces the
warning-only body with:

```csharp
if (rage != null)
{
    rage.Finish(true);
}
playing = false;
yield break;
```

plus an in-file `HYPOTHESIS (state restoration only; no dialogue is invented)` comment.
This yields the same end state as the normal branch (`IL_049f` + `IL_04f8` with
`nextPose != 2`), is independently derived from the IL, and is semantically identical to
`origin/agent-52/help-tam11:taming/tam11/helpers/agent-52/PROPOSED_TowelOffer_cleanup.diff`
(branch tip observed `c2362e50732247cbb8f852e21a7ba43806b3efdb`; agent-36/52/57
corroborated the same bug). Patched `PoseChangeTalk.cs` = 11,461 B, sha256
`32b99574c35379824fa50d8d90ce3d36a738bd185e12bf3543eaa65ba86e6de1`.

Residual gap (honest): the original towel offer dialogue/choice flow
(`BodyPoseController.SetTowel/TowelOn`, `PlayerData.towelCoveredBefore`, `UIManager`,
keys `towel_offer_reply_first_1`, `towel_skip_reply_1`, ...) remains UNRECOVERED because
the jump table is lost; recovering it requires native `GameAssembly.dll` or a runtime
trace. The patch only prevents the latched-state regression.

### F3 (minor advisory, confirmed): `VersionLabel.AddStartMenu` shared Color local

`VersionLabel::AddStartMenu` (RVA 0x145508) passes the **same** local `[18]`
(`ldloca 18`) to `Create` (`IL_016c..IL_0175`) and to `Shadow.set_effectColor`
(`IL_011b..IL_011f`). The owner comment says the shadow uses "another" uninitialized
local; the owner also maps them to two different statics (`StartInk` vs `StartShadow`).
The three static colors are only written in `.cctor` (`IL_0011`, `IL_0022`, `IL_002b`) and
never read in the recovered IL, so the actual values are unrecoverable here and remain
labelled HYPOTHESIS. Not compile-blocking; doc/comment accuracy only. (Independently
matches agent-36's advisory.)

### F4 (minor advisory, confirmed): `GambleRoulette` `undress_gamble_*` keys are not recovered strings

`GambleRoulette.cs` (5,258 B, sha256 `918f6f65...`) labels the `Roll` body HYPOTHESIS
(RVA 0x1c2ec8, 101 B, lost indirect jump). The body uses `undress_gamble_title`,
`undress_gamble_chance`, `undress_gamble_success`, `undress_gamble_fail`. These four
strings occur 0 times (UTF-8 and UTF-16LE) in `Assembly-CSharp.dll`, and 0 times in
`origin/main:data/localization/localization.json` and
`data/gameplay/localization_keys.json`; recovered keys `towel_offer_reply_first_1` and
`pose_change_ask_` each appear once (UTF-16LE) in the DLL. The four keys should not be
described as recovered localized text without a runtime/localization source. Matches
agent-57's advisory; not compile-blocking.

### F5 (pair requirement, reproduced): `HeartGauge.cs` + `StatusHeartsUI.cs` must land together

Solo `HeartGauge.cs` overlay raises total errors to 13,969 and introduces a regression in
`StatusHeartsUI.cs` (0→2 errors). Solo `StatusHeartsUI.cs` clears its own 40 markers with
no regressions but leaves `HeartGauge.cs` at 1 error / 12 markers. Applying both in the
owner combo gives 0/0 for both and zero regressions. Integrator must merge them as a pair
(confirmed independently; matches owner manifest note and agent-55).

## Changes

Branch `agent-10/help-tam11` (created from `origin/main` `c51e213`), helper-only; no
owner files, no `main`, no game binaries or media:

* `reports/helpers/tam11-agent-10.md` — this report.
* `taming/tam11/helpers/agent-10/MANIFEST.json` — per-target byte counts/sha256 of the
  owner's 10 files, `matches_owner_manifest` (10/10 true), marker/HYPOTHESIS/UNRECOVERED
  counts, patched file hash, IL dump hashes, cross-check metadata.
* `taming/tam11/helpers/agent-10/COMPILE_EVIDENCE.json` — machine-generated per-run
  aggregate numbers, per-target before/after errors and markers, regressions and marker
  regressions for baseline, owner 10-file combo, patched combo, and solo runs.
* `taming/tam11/helpers/agent-10/IL_AUDIT.md` — detailed IL/behavior audit (TowelOffer
  leak, cleanup semantics, VersionLabel, GambleRoulette, pair negative control).
* `taming/tam11/helpers/agent-10/PROPOSED_TowelOffer_cleanup_agent10.diff` — independent
  patch against owner `PoseChangeTalk.cs`.
* `taming/tam11/helpers/agent-10/gen_evidence.py` — generator that reproduces the two
  JSON evidence files from the harness outputs.

No owner override files were modified in the repo. The patched `PoseChangeTalk.cs` was
only compiled in the local overlay (`C:\taming\a10\overrides\...`).

## Verification

Harness: local Roslyn (`C:\Program Files\dotnet\sdk\*\Roslyn\bincore\csc.dll`) against
Unity 6000.0.85f1 reference assemblies, 388 source files / 167 refs, rebuilt from the
harness archive. Recovered DLL `Assembly-CSharp.dll`: 3,724,800 B, sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`.

Owner manifest check (all 10 files present in `origin/agent-18/tam11`):

```
GambleRoulette.cs 5258 918f6f65... True markers 0 HYP 3 UNREC 0
LockerMiniGame/LockerHotspot.cs 1465 cbbec6b1... True markers 0 HYP 0 UNREC 0
LockerMiniGame/LockerCutscene.cs 23101 928e6f47... True markers 0 HYP 2 UNREC 0
Reception/Controllers/TouchMenuBuilder.cs 3427 db6f30c6... True markers 0 HYP 1 UNREC 0
Reception/UI/HeartGauge.cs 3327 95580289... True markers 0 HYP 1 UNREC 0
Reception/UI/StatusHeartsUI.cs 6871 e2ec6b83... True markers 0 HYP 0 UNREC 0
WRMY/Lobby/HintTooltip.cs 6704 88eb6145... True markers 0 HYP 0 UNREC 1
WRMY/Lobby/LobbyEasterEggs.cs 17892 0a0edadf... True markers 0 HYP 2 UNREC 3
WRMY/VersionLabel.cs 8080 e4aeef7d... True markers 0 HYP 8 UNREC 5
PoseChangeTalk.cs 10680 8c739cea... True markers 0 HYP 5 UNREC 2
hash matches 10 / 10
```

(`markers` = count of `//IL_`, `NoteDecompilerIssue`, `Method not found @`; all zero.)

Compile commands (run from `C:\taming`; full per-run data in `COMPILE_EVIDENCE.json`):

```
python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\combined --log ... --json C:\taming\out_base.json
python -X utf8 C:\taming\tools\check.py --name a10_owner10 --map <10 owner maps>
python -X utf8 C:\taming\tools\check.py --name a10_combo_patch --map <same 10, with patched PoseChangeTalk>
python -X utf8 C:\taming\tools\check.py --name a10_solo_pc|a10_solo_vl|a10_solo_hg|a10_solo_sh --map <one owner file>
python -X utf8 C:\taming\tools\check.py --name a10_pct_patch --map "PoseChangeTalk.cs=<patched>"
```

Results (rc=1 on all runs because unrelated baseline files still have errors):

| run | errors | files w/ errors | zero-error | zero-error+0 markers | target deltas | regressions |
|---|---:|---:|---:|---:|---|---|
| baseline (`combined`) | 13968 | 139 | 249 | 226 | — | — |
| owner 10-file combo | 13762 | 131 | 257 | 235 | all 10 targets 0 err / 0 mk | 0 err, 0 mk |
| agent-10 patched combo | 13762 | 131 | 257 | 235 | all 10 targets 0 err / 0 mk | 0 err, 0 mk |
| owner `PoseChangeTalk` solo | 13958 | 138 | 250 | 227 | 10→0 err, 53→0 mk | 0 |
| patched `PoseChangeTalk` solo | 13958 | 138 | 250 | 227 | 10→0 err, 53→0 mk | 0 |
| owner `VersionLabel` solo | 13936 | 138 | 250 | 227 | 32→0 err, 47→0 mk | 0 |
| owner `HeartGauge` solo | 13969 | 139 | 249 | 227 | 1→0 err, 12→0 mk | **StatusHeartsUI 0→2 err** |
| owner `StatusHeartsUI` solo | 13968 | 139 | 249 | 227 | 0→0 err, 40→0 mk | 0 |

Owner combo per-target before→after (errors, markers): `GambleRoulette.cs` 2→0, 20→0;
`LockerHotspot.cs` 0→0, 0→0; `LockerCutscene.cs` 32→0, 127→0; `TouchMenuBuilder.cs` 2→0,
8→0; `HeartGauge.cs` 1→0, 12→0; `StatusHeartsUI.cs` 0→0, 40→0; `HintTooltip.cs` 75→0,
167→0; `LobbyEasterEggs.cs` 52→0, 119→0; `VersionLabel.cs` 32→0, 47→0; `PoseChangeTalk.cs`
10→0, 53→0. No non-target file's error count or marker count increased in the 10-file
combo or the patched combo (checked over all 388 files).

IL audit sources: `PoseChangeTalk.il.txt` (71,423 B, sha256 `5cd21dd847...`) and
`VersionLabel.il.txt` (44,616 B, sha256 `3f13c094a7...`), ilspycmd text dumps of the same
recovered DLL produced on agent-57 and independently parsed here; method RVAs/sizes
verified against the dumps (TryPlay 0x88dbc/437 B, TalkRoutine MoveNext 0x1d1a20/2,270 B,
TowelOffer MoveNext 0x1d23a4/101 B, AddStartMenu 0x145508/416 B). Additional source
checks: `combined/RageReaction.cs` 2069-2116, `combined/BodyPoseController.cs`
854-872, `combined/UIManager.cs` 1316-1339; DLL/repo string scans described in F4.

No PS4 console or native runtime test was run for this audit (managed compile + IL/
source analysis only; no native `GameAssembly.dll` on this host).

## Handoff / Next steps

1. **Owner/integrator (blocking):** apply the TowelOffer state-restoration cleanup from
   `taming/tam11/helpers/agent-10/PROPOSED_TowelOffer_cleanup_agent10.diff` (or cherry-pick
   agent-52's equivalent patch) to `PoseChangeTalk.cs` before merging the 10-file set;
   regenerate `taming/tam11/MANIFEST.json` (new PoseChangeTalk sha256
   `32b99574c35379824fa50d8d90ce3d36a738bd185e12bf3543eaa65ba86e6de1` for the agent-10
   comment variant, 11,461 B) and keep the HYPOTHESIS label on the cleanup.
2. **Integrator:** merge `HeartGauge.cs` and `StatusHeartsUI.cs` as a pair; do not land
   `HeartGauge.cs` alone (2 new errors in `StatusHeartsUI.cs`).
3. **Owner/report accuracy (non-blocking):** fix the `VersionLabel.AddStartMenu` comment
   (same Color local [18] used for Create and Shadow.effectColor) and avoid describing
   `undress_gamble_*` keys as recovered strings (they are hypotheses of the unrecovered
   `Roll` body).
4. **Unrecovered items still open (not solved here):** original TowelOffer dialogue flow
   and the other UNRECOVERED/HYPOTHESIS sites in the 10 files require native
   `GameAssembly.dll` or a runtime trace; no invented content was accepted as recovered.
