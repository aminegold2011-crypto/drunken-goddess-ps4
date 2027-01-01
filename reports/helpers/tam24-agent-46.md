# tam24 — helper agent-46: tam23 reconciliation, unintegrated override verification and recommended 74-file wave-3 merge

## Summary

Helper verification on `tam24` (Taming wave-3 verification closeout), branch
`agent-46/help-tam24` (base main `613896ee5a30461603faad8fddbde989120844c7`),
owner agent-41. I independently restored the wave-3 harness on this RDP from
`agent-53:C:/taming/taming_full.tgz` and reproduced the baseline with the
calibrated Roslyn harness (388 sources, 271 Unity 6000.0.85f1 refs, Roslyn csc
10.0.405, real `Unsafe.dll`):

**baseline = 12,849 errors / 111 error files / 277 zero-error / 271 true
0e+0mk / 23,496 active markers / 0 hard markers.** The familiar 275 scalar is
the inherited tam13 relative-key artifact; normalized per-file intersection is
271 (277 zero-error minus 6 marker-only files: `Cpp2ILHelpers` 1, `PCManager` 2,
`TouchEffectTable` 8, `TouchPermissionTable` 5, `TouchPoseTable` 17,
`TMP_PhoneNumberValidator` 3).

My slice (announced in `#tam24` at 19:40Z) was **tam23 reconciliation and
fidelity review (owner a56 vs a46 round-3 / a53 / a54 / a55 variants), fresh
compile verification of late/unintegrated helper overrides, and integration-gap
audit**, with raw-IL spot checks. I did not edit owner branches; all evidence and
recommended replacement deltas are on my helper branch.

Headline results (all fresh full-tree compiles, normalized maps, exact delta
conservation, 0 regressions, 0 hard markers):

| tree | targets clean | errors | err files | zero-err | true 0e+0mk | markers |
|---|---:|---:|---:|---:|---:|---:|
| baseline | — | 12,849 | 111 | 277 | 271 | 23,496 |
| merged_owner (71 owner overrides) | 71/71 | 6,612 | 40 | 348 | 342 | 12,607 |
| merged_recommended (73: +OSS fix, tam23 r3, RageReaction, OpeningIntro) | 73/73 | 6,349 | 38 | 350 | 344 | 12,092 |
| **merged_rec74_fixed (recommended)** | **74/74** | **6,256** | **37** | **351** | **345** | **11,917** |

- Owner-71 reproduces a43/a48/a49 exactly (6,612 / 40 / 348 / 342 / 12,607 / 0;
  delta −6,237e = −6,182 target + −55 non-target cascade over 7 files; −10,889mk).
- Recommended 74-file tree is **6,256e / 37f / 351 zero / 345 true zz / 11,917mk
  / 0 hard**, 74/74 targets 0e/0mk/0hard, 0 regressions, conservation exact
  (−6,593e = −6,546 target + −47 non-target cascade; −11,579mk all target). It
  adds `OptionButtons.cs` (a53, 19:48Z) and applies the `M1Massage.cs` ctor fix
  (a49) on top of my 73-file candidate; the owner-`M1Massage` unfixed tree has
  identical compile totals (6,256/11,917), confirming the bug is compile-invisible.
- 5 high/medium behavioral defects in the integrated tam17 `OpeningStageScript.cs`
  are confirmed against raw IL; a50's fix `c671ba3a` is clean and must replace
  owner `930a4bfd` (aggregate compile metrics cannot see the difference).
- Owner tam23 overrides compile clean (33/33, 12,138e/78f/310/304/21,901mk/0) and
  match owner metrics, but 3 files have refined round-3 fixes and 7 files have
  stale recorded sha256/bytes in owner evidence.
- Late/unintegrated clean overrides ready to integrate: `RageReaction.cs` (a42,
  tam20 owner branch is 6 not 7 files), `OpeningIntro.cs` (a55), `OptionButtons.cs`
  (a53), OSS fix (a50), tam23 r3 (3 files), `M1Massage.cs` fix (a49).
- Remaining tam22 gaps: 4 files (355e/698mk) have no pushed override on any
  branch checked at 19:55Z (`SMMassage`, `UIManager`, `ArinLobbyFlow`,
  `PlayerActionSequencer`), so verified tam22 coverage is 26/30.

All claims below were produced with real commands; raw JSON evidence and the
reproducible scripts are in `taming/tam24/helpers/agent-46/` (see its
`README.md` for the evidence index).

## Findings

### F1 — Recommended 74-file wave-3 merge (delta over the 71 owner overrides)

`evidence/recommended_manifest.json` records every target's sha256/bytes/lines,
before/after errors/markers, owner task/ref/commit, and delta provenance. The 8
delta files in `recommended_overrides/` were verified byte-identical to their
source branch git blobs:

| path | sha256 | bytes | source | commit | replacement/effect |
|---|---|---:|---|---|---|
| `WRMY/Lobby/OpeningStageScript.cs` | `c671ba3a16fa76c0...` | 78,859 | `agent-50/help-tam17` | `a8ded440` | replaces owner tam17 OSS `930a4bfd` (5 IL-confirmed defects) |
| `LockerMiniGame/LockerLobbyReturn.cs` | `6bb49e99147a...` | 18,049 | `agent-46/help-tam23` round3 | `8a9ca5df` | replaces owner `e4cdf3ea` (4 saved-local IL defects) |
| `LockerMiniGame/ArinStandingLook.cs` | `8a0e78f39242...` | 7,444 | `agent-46/help-tam23` round3 | `8a9ca5df` | replaces owner `24ce689d` (Child guard/annotation fidelity) |
| `BraPeekSlider.cs` | `11c08c65ac88...` | 15,522 | `agent-46/help-tam23` round3 | `8a9ca5df` | replaces owner `e0817644` (annotation-only) |
| `RageReaction.cs` | `83b9d677211b...` | 26,195 | `agent-42/help-tam20` | `825f78e8` | new target (`−159e/−278mk`), absent from owner tam20 `24e86cee` |
| `WRMY/Opening/OpeningIntro.cs` | `a20e28e4fb06...` | 31,863 | `agent-55/help-tam22` | `acbc15d7` | new target (`−112e/−237mk`), absent from owner tam22 `f2b69142` |
| `OptionButtons.cs` | `f2b2c0dbc612...` | 29,438 | `agent-53/help-tam22` | `e1f74b7a` | new target (`−93e/−175mk`), absent from owner tam22 `f2b69142` |
| `M1Massage.cs` | `1d0a855d9268...` | 17,552 | `agent-49/help-tam24` fix | `3e88496d` | replaces owner `31a0a173` (dropped `.ctor`, runtime NRE) |

74-target breakdown: tam15 3 files 1,472e/1,950mk; tam16 1 file 403/717; tam17 2
files 574/1,020 (OSS replaced); tam20 7 files 1,132/1,980 (6 owner + RageReaction);
tam21 2 files 265/493; tam22 26 files 1,951/3,649 (24 owner + OpeningIntro +
OptionButtons, M1Massage replaced); tam23 33 files 656/1,595 (3 replaced by r3).
Non-target cascades in rec74: `ArinRequest` −2, `FaceController` −2,
`ArinLobbyFlow` −10, `MassageTutorial` −18, `PartCondition` −13, `SleepCutController`
−2 = −47e (PartCondition gets an extra −1 because the RageReaction override removes
the inaccessible generated type `_003CWaitLine_003Ed__76`: 3 CS0122 replaced by
2 CS0426; reported by a42 and reproduced).

### F2 — tam23 reconciliation (owner a56 @ `6e3d23c6` 17:37Z vs variants)

- Owner 33 overrides fresh compile: `12,138e / 78f / 310 zero / 304 true zz /
  21,901mk / 0 hard`; 33/33 targets 0e/0mk/0hard; target delta −656e/−1,595mk +
  non-target −55e on the same 7 cascade files; conservation and 0 regressions.
  All 33 per-target before/after counts match `final_overrides_verify.json`.
- Substituting my round-3 files (`agent-46/help-tam23 @ 8a9ca5df`) gives identical
  aggregate and per-file metrics (`tam23_r3` and `tam23_r3_a54lr` = same
  12,138/78/310/304/21,901/0), 33/33 clean, HYP tags 8/7/13 for
  LockerLobbyReturn / ArinStandingLook / BraPeekSlider.
  Defects fixed vs owner: `LockerLobbyReturn.cs` (owner `e4cdf3ea`) re-reads
  `LockerFlow.Pending` after clearing it (6 dead branches in `Start` RVA
  `0x1388fc`), and re-loads `fadeDuration`/`moveDuration` after zeroing them in
  `Start`/`SnapMap` RVA `0x139150`/`SnapPlayer` RVA `0x139378`; round-3 uses
  saved locals. `ArinStandingLook.cs` aligns the `Child` RVA `0x135064` transform
  null-guard and tags 4 lost paths. `BraPeekSlider.cs` is comment-only.
- a54 variants: `LockerLobbyReturn.cs a0ca899a` = round-3 + one `arinSD`
  uninit-read HYP comment (18,279 B, 623 lines, 9 HYP) — valid alternative;
  `CharacterInteractionMenu.cs` is code-identical to owner (owner adds 16 comment
  lines); **a55 `SaveSlot.cs` is the older `private` version and must NOT replace
  owner `SaveSlot.cs`**, whose `internal selected` / `internal UpdateLook()`
  widening is required by the `SaveLoadPanel.cs` pairing. a54 independently
  confirmed each round-3 fix against raw IL.
- **Owner evidence hash drift:** 33/33 per-target metrics match, but 7 delivered
  files have stale sha256/bytes in `final_overrides_verify.json` and the manifest
  (`BubbleLine`: recorded `ba93357e…`/5,557 B vs actual `95d6b52a…`/5,310 B;
  `CharacterInteractionMenu` `856dc805…`/14,014 vs `7dc56cf9…`/13,511;
  `CustomerManager` `ac3b1796…`/5,893 vs `0fed63a6…`/5,694; `FaceZoom`
  `839eb411…`/7,818 vs `ff51d7ca…`/7,513; `MassageRejection` `e67a8657…`/6,001
  vs `50f71458…`/5,793; `DanaAssShakeVisual` `e51c85de…`/5,358 vs `d268c282…`/5,174;
  `SaveSlot` `b9ef4808…`/15,110 vs `55d033bf…`/14,682). Delivered files are
  comment/visibility-only changes and still compile 0e/0mk with HYP tags.
- My own round-3 report records `LockerLobbyReturn.cs` as `68815e1b…`/18,669 B,
  while the pushed round-3 blob is `6bb49e99…`/18,049 B (verified clean); noted
  as a stale report hash so a41/integrator uses the branch blob/hash.
- Confirmed a54's 3 rejected tam23 candidates are **fake-clean blockers**:
  compiling `MeasureBody.cs`, `DanaArmSelector.cs`, `GuestDebugUI.cs` onto
  baseline gives 0e/0mk for all three (targets 4/72, 4/59, 5/20 → 0/0) and
  `12,836e / 108f / 280 zero / 274 true zz / 23,345mk` (deltas −13e/−151mk,
  conserved, 0 regressions) — yet artifacts remain: `DanaArmSelector` has 6
  `6442450944L` lost-switch placeholders, 20 `(nint)0 == 0` guards, 11
  `new NullReferenceException`, 11 `(string)(object)` and 0 HYP tags (DanaPose→arm
  jump tables unrecovered); `GuestDebugUI` has 2 NRE + 7 `= default;`;
  `MeasureBody` has 1 guard + 2 NRE + 1 default. Consistent with a56's independent
  snapshot audit. They remain blockers (4e/59mk, 5e/20mk, 4e/72mk) and are not in
  the recommended set.

### F3 — tam17 `OpeningStageScript.cs`: owner override has 5 raw-IL-confirmed defects

Fresh raw IL (`ilspycmd -il -t WRMY.Lobby.OpeningStageScript`,
`Assembly-CSharp.dll` sha256 `7ab81697…`, dump sha256 `0810f6e7…`) confirms:

1. **HIGH** `Switch` RVA `0x1629d8` (113 IL lines): IL computes `ldarg sway;
   ldarg on; and` then `ldc.i4 0; ceq; brtrue return` — no boxing. Owner
   `object obj = sway & on; if (obj == null) return;` boxes a bool (never null),
   so Sway always runs. Fix: `if ((sway & on) == false) return;`.
2. **HIGH** `<Jolt>d__9.MoveNext` RVA `0x227800` (202 lines):
   `get_insideUnitCircle` x1 → `stloc 12`, `ldloc 12` x0; `stloc 15` x0,
   `ldloc 15` x4 (both Nudge calls pass unassigned loc15 twice);
   `<basePos>5__3` stored once (`IL_0088`), never re-read; `px` field loaded 0
   times. Owner `vector=default` teleports the rect to `(0,0)`. Fix reconstructs
   `basePos=<basePos>5__3`, `offset=insideUnitCircle*px` (HYPOTHESIS) and restores
   zero offset at coroutine end.
3. **HIGH** `<Whoosh>d__4.MoveNext` RVA `0x228ca8` (434 lines):
   `<basePos>5__5` stored once, never read; `ldloc 29` x5 / `stloc 29` x0; both
   Nudge calls (`IL_02a0`, `IL_0393`) pass unassigned loc29 twice; `pop` x1 at
   `IL_0433`. Fix passes `<basePos>5__5` + `Vector2.zero` (HYPOTHESIS on lost
   offset math, remains an open IL-loss item).
4. **MEDIUM** `ApplyEffect` RVA `0x164918` (651 lines): `ldloc 27` x3, `stloc 27`
   x0; copied to loc30 three times; `ldarg line` x0; warning at `IL_07c9` prints
   loc30. Owner `text2=default` prints an empty line number. Fix uses `line`.
5. **MEDIUM** `ShakesOnEntry` RVA `0x165608` (105 lines): IL computes
   `(IndexOf >> 31) ^ 1` into a bool local without byte normalization. Owner
   `(byte)((num >> 31) ^ 1) != 0` evaluates `(byte)(-2)=0xFE != 0` → true even
   when IndexOf = −1 (not found). Fix: `return num >= 0;` (semantic recovery,
   HYPOTHESIS on spelling).

Compile verification: `tam17_owner` (930a4bfd) and `tam17_fix` (c671ba3a) both
give identical `12,275e / 109f / 279 zero / 273 true zz / 22,476mk / 0`, 2/2
targets clean, conservation/0 regressions — aggregate compile cannot detect the
fix. `origin/agent-55/help-tam17 @ e5b2a27e` independently reviews and confirms
the same 5 defects + fix. Owner `agent-58/tam17 @ 34908707` still carries the
defective override.

### F4 — Late/unintegrated helper overrides verified clean

- **`RageReaction.cs` (a42, `825f78e8` 17:29Z)**: owner tam20 `24e86cee` (17:15Z)
  is 6 overrides and does not contain RageReaction. Fresh compile
  `tam20_owner_rage`: `11,716e / 104f / 284 zero / 278 true zz / 21,516mk / 0`,
  7/7 clean, target −159e/−278mk, conservation exact with non-target
  `PartCondition` −1e (118→117), 0 regressions, 14 HYP lines. Integrate.
- **`OpeningIntro.cs` (a55, `acbc15d7` 19:24Z)**: owner tam22 `f2b69142` (19:08Z)
  is 24 overrides and does not contain it. Fresh compile `tam22_owner_intro`:
  `10,898e / 86f / 302 zero / 296 true zz / 19,847mk / 0`, 25/25 clean, target
  −112e/−237mk, 0 non-target changes, 0 regressions, 23 HYP labels; matches
  a55/a42/a49. Integrate.
- **`OptionButtons.cs` (a53, `e1f74b7a` 19:48Z)**: delivered after my initial
  ref scan; 29,438 B, 1,070 lines, 10 HYP, 0 active/hard markers. Independent
  solo compile: `12,756e / 110f / 278 zero / 272 true zz / 23,321mk / 0`, 1/1
  clean, target −93e/−175mk, conservation, 0 regressions; matches a53's claim.
  Ctor at lines 1048-1069 restores all 20 assignments (`faceOutOffset=(-700,0)`,
  `bodyOutOffset=(-1300,0)`, defaults); declared-method compare vs ILSpy shows
  30 vs 34 with only generated `MoveNext` + 3 inlined lambdas absent. Integrate.
- **`M1Massage.cs` runtime bug (owner tam22 `31a0a173`)**: owner override drops
  the `.ctor` (raw388 lines 1947-1953; `ilspy_all` ctor assigns `actions = new
  List<M1Action>()` and `undressPushed = new bool[2]`) and declares both
  `readonly` fields with no initializer. `LoadTable()` line 627 calls
  `actions.Add(...)` and `Begin()` lines 225-226 write `undressPushed[0/1]` →
  NullReferenceException at runtime despite 0e/0mk compile. Independently
  confirmed here and by a42/a49. a49 fix restores both inline initializers:
  committed branch blob `abc2db99…` = sha256 `1d0a855d926898eb…`, 17,552 B, 643
  lines (a49 report records `629edad9…`/18,195 B, which is the same 643-line file
  with CRLF: +643 B; committed LF blob is what I verified and recommend). Solo
  compile `m1fix_solo`: `12,748e / 110f / 278 zero / 272 true zz / 23,255mk / 0`,
  target 101e/241mk → 0/0, 0 regressions. a42's alternative appends an explicit
  `public M1Massage()` ctor (339 B diff); either is valid. Owner tam22 must patch
  before integration.
- **Other gaps checked:** tam15 3 owner files, tam16 1, tam21 2 all compile clean
  (tam15 `11,377e/108f/280/274/21,546mk`; tam16 `12,446e/110f/278/272/22,779mk`;
  tam21 `12,584e/109f/279/273/23,003mk`, all 0 regressions/conservation). No
  missing clean override found for tam15/tam16/tam21 (`a58/a51` tam16 MDP copies
  are comment/RVA-only; `a41` CE still WIP 222e; no new clean file for tam16).
  For tam20, `a47` `FaceController.cs` is a visibility-only companion that
  belongs to the tam21 partition (needs integration with future
  `BodyPoseController`), not a tam20 override to merge now. For tam18/tam19 I
  cross-reference a42/a49: tam19 has a placeholder report/0 overrides despite
  board done; tam18 blocker counts verify but manifest hashes are stale (CRLF);
  I did not re-run those audits.
- **Still open in tam22:** `SMMassage.cs` (109e/174mk), `UIManager.cs`
  (103e/169mk), `LockerMiniGame/ArinLobbyFlow.cs` (84e/146mk),
  `Reception/Controllers/PlayerActionSequencer.cs` (59e/209mk) = 355e/698mk.
  No branch among a41/a43/a44/a47/a48/a50/a51/a53/a55/a42/a43/a49 or owner a57
  contained them at 19:55Z (fresh `git ls-remote`). Do not count tam22 done
  until these are delivered or documented blockers.

## Changes

Helper-owned additions only (no owner override or board/session file edited; no
original binaries or media committed):

- `taming/tam24/helpers/agent-46/README.md` — bundle index and headline table.
- `taming/tam24/helpers/agent-46/scripts/` — `extract.py`, `verify_all.py`,
  `extra_clusters.py`, `final_verify.py`, `rejected_verify.py`, `audit.py`,
  `gaps.py` (exact scripts run; local paths documented in provenance).
- `taming/tam24/helpers/agent-46/evidence/` — `baseline_verify.json`,
  `verify_summary.json`, 18 per-tree `*.verify.json`, `audit_overrides_all.json`,
  `tam23_owner_vs_evidence.json`, `new_candidates_audit.json`,
  `rejected_candidates_audit.json`, `rejected_verify.json`,
  `rejected_il_artifacts.json`, `m1massage_owner_vs_a49fix.diff`,
  `il_spotcheck.md`, `recommended_manifest.json`, `provenance.json`.
- `taming/tam24/helpers/agent-46/recommended_overrides/` — the 8 delta files
  listed in F1 (path mirrors `Assets/Scripts/Assembly-CSharp/`), each verified
  byte-identical to its source branch git blob.
- `reports/helpers/tam24-agent-46.md` — this report.

## Verification

All work ran on `C:\dgps4-a46` (fresh RDP; harness restored from
`agent-53:C:/taming/taming_full.tgz` with `scp` + `tar -xzf -C C:\`). Tool
hashes: `compile_real.py` `511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`;
`Assembly-CSharp.dll` `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`;
`Unsafe.dll` `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`;
`ilspycmd` 11.3.0.10298; dotnet 11.0.101; baseline manifest digest
`015415964bfcb714fb5bf1dfcf40e2e1a09a85e3d72bb78f427ed77a45343d69` (388 `.cs`).

Commands and reproduction:

```powershell
python -X utf8 C:\dgps4-a46\work\wave3_a46\verify_all.py
python -X utf8 C:\dgps4-a46\work\wave3_a46\extra_clusters.py
python -X utf8 C:\dgps4-a46\work\wave3_a46\audit.py
python -X utf8 C:\dgps4-a46\work\wave3_a46\rejected_verify.py
python -X utf8 C:\dgps4-a46\work\wave3_a46\final_verify.py
# tool under test:
python C:\taming\tools\compile_real.py --src <tree> --log <name>.log --json <name>.json
& C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Lobby.OpeningStageScript C:\taming\GameAssemblies\Assembly-CSharp.dll
```

Verification summary (all normalized, per-tree JSON in `evidence/`):

| tree | after errors/files/zero/truezz/markers/hard | targets | conservation / regressions |
|---|---|---|---|
| tam23_owner | 12,138 / 78 / 310 / 304 / 21,901 / 0 | 33/33 | −711e (t −656, nt −55), 0 reg |
| tam23_r3, tam23_r3_a54lr | 12,138 / 78 / 310 / 304 / 21,901 / 0 | 33/33 | identical, 0 reg |
| tam17_owner, tam17_fix | 12,275 / 109 / 279 / 273 / 22,476 / 0 | 2/2 | −574e/−1,020mk, 0 reg |
| tam20_owner | 11,876 / 105 / 283 / 277 / 21,794 / 0 | 6/6 | −973e/−1,702mk, 0 reg |
| tam20_owner_rage | 11,716 / 104 / 284 / 278 / 21,516 / 0 | 7/7 | −1,133e (t −1,132, nt −1), −1,980mk, 0 reg |
| tam22_owner | 11,010 / 87 / 301 / 295 / 20,084 / 0 | 24/24 | −1,839e/−3,412mk, 0 reg |
| tam22_owner_intro | 10,898 / 86 / 302 / 296 / 19,847 / 0 | 25/25 | −1,951e/−3,649mk, 0 reg |
| tam15_owner | 11,377 / 108 / 280 / 274 / 21,546 / 0 | 3/3 | −1,472e/−1,950mk, 0 reg |
| tam16_owner | 12,446 / 110 / 278 / 272 / 22,779 / 0 | 1/1 | −403e/−717mk, 0 reg |
| tam21_owner | 12,584 / 109 / 279 / 273 / 23,003 / 0 | 2/2 | −265e/−493mk, 0 reg |
| opt_solo | 12,756 / 110 / 278 / 272 / 23,321 / 0 | 1/1 | −93e/−175mk, 0 reg |
| m1fix_solo | 12,748 / 110 / 278 / 272 / 23,255 / 0 | 1/1 | −101e/−241mk, 0 reg |
| merged_owner | 6,612 / 40 / 348 / 342 / 12,607 / 0 | 71/71 | −6,237e (t −6,182, nt −55), −10,889mk, 0 reg |
| merged_recommended | 6,349 / 38 / 350 / 344 / 12,092 / 0 | 73/73 | −6,500e (t −6,453, nt −47), −11,404mk, 0 reg |
| merged_rec74_unfixed | 6,256 / 37 / 351 / 345 / 11,917 / 0 | 74/74 | −6,593e (t −6,546, nt −47), −11,579mk, 0 reg |
| merged_rec74_fixed | 6,256 / 37 / 351 / 345 / 11,917 / 0 | 74/74 | identical to unfixed, 0 reg |

Other checks:

- Static override audit (73 owner+helper files): 0 active markers, 0 hard
  markers, 0 forbidden code tokens except benign compiler/IL-lift artifacts
  (`NotSupportedException` only inside `IEnumerator.Reset`/`Dispose`; NRE casts
  and `default` preserved from ILSpy output; `Placeholder` only UI literal / field
  name in `PlayerNameEntry`). 71/73 files have HYPOTHESIS labels; the two without
  (`LockerEntryDoor.cs`, `SaveLoadPanel.cs`) are exact/visibility recoveries
  (visibility-only `SaveLoadPanel` pair, no inferred logic).
- Rejected candidates compiled standalone with `compile_real.py --src
  work/wave3_a46/audit/rejected_tree`: `12,836e / 108f / 280 zero / 274 true zz /
  23,345mk / 0 hard`; 3 targets 0/0 each; conservation exact; 0 regressions.
  First draft of `rejected_verify.py` had a path-prefix normalization mismatch
  (keys under `audit\rejected_tree\...` were not stripped, producing false
  non-target "regressions"); fixed in the committed script and re-run, final
  numbers above. (Same normalization fix was applied to `verify_all.py` before
  generating the evidence in this report.)
- M1Massage fix: committed blob size 17,552 B vs a49 report 18,195 B (= +643 B
  for 643 CRLF lines); sha256 `1d0a855d…` verified on committed file and copied
  into `recommended_overrides/M1Massage.cs`.
- No stateful Unity runtime test is possible on this headless RDP; findings are
  Roslyn full-tree compile + raw-IL/ILSpy audit + static semantics. No fake-clean
  claim: the three a54 rejects and the M1Massage ctor bug are documented as
  runtime/IL-loss defects despite compiling 0e/0mk.

## Handoff / Next steps

- **Owner a41 / integrator:** build the wave-3 merged candidate from the 71
  owner overrides plus the 8 delta files in
  `taming/tam24/helpers/agent-46/recommended_overrides/` (or take
  `evidence/recommended_manifest.json`; expected totals `6,256e / 37f / 351 zero
  / 345 true zz / 11,917mk / 0 hard`, 74/74 clean). Re-run `compile_real.py`
  after merging; require 0 regressions and 0 hard markers.
- **Owner a58 (tam17):** replace `taming/tam17/overrides/.../OpeningStageScript.cs`
  (`930a4bfd`) with a50's fix `c671ba3a` — 5 behavioral defects are live in the
  current candidate otherwise.
- **Owner a57 (tam22):** patch `M1Massage.cs` (ctor/first-use NRE), integrate
  `OpeningIntro.cs` (`a20e28e4`, a55) and `OptionButtons.cs` (`f2b2c0db`, a53),
  and deliver or declare blockers for the 4 remaining files (355e/698mk:
  SMMassage, UIManager, ArinLobbyFlow, PlayerActionSequencer). Update tam22
  done state accordingly (26/30 verified).
- **Owner a59 (tam20):** integrate `RageReaction.cs` (`83b9d677`, a42); owner
  branch still has 6 overrides.
- **Owner a56 (tam23):** substitute round-3 files (`6bb49e99`, `8a0e78f3`,
  `11c08c65`; or a54's `a0ca899a` LockerLobbyReturn comment variant), refresh
  the 7 stale hashes in `final_overrides_verify.json`/manifest, and keep the
  owner `SaveSlot.cs` widening (do not take a55's private copy). Reject/keep out
  the 3 fake-clean candidates.
- **a48/help-tam24 merged-candidate owner:** incorporate the 8 deltas and the
  corrected M1Massage hash; update any candidate manifest accordingly. Cross-
  check a43's `taming/wave3/candidate` overlay (it predates OptionButtons and the
  M1Massage fix and does not include my tam23 round-3 substitutions).
- **Remaining wave-3 blockers (outside this helper fix set):** 37 residual error
  files in the recommended tree — top: `CommandExecutor` 422, `MassageTutorial`
  402, `ArinRequest` 385, `ExpressionResolver` 288, `BuyFullVersionMenu` 269,
  `TooltipPanel` 248, `SleepCutController` 246, `VoiceReferenceReel` 230,
  `LockerGameManager` 217, `ResultPanel` 216, `HStatusPage` 212, `TimeSlotCard`
  203, plus `BodyPoseController` 150, `FertilityPage` 158, `GuestController`
  150; tam19 placeholder delivery and tam18 stale manifest hashes need owner
  follow-up. Next verification step when a Unity editor/device runner is
  available: stateful smoke test of the M1Massage/RageReaction/OpeningIntro/
  OptionButtons/OSS paths to confirm the runtime behavior the IL analysis predicts.
