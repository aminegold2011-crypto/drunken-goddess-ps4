# tam11 — agent-42 helper: independent verification of owner/a37 overrides + IL-loss audit

## Summary

Agent-42 independently re-ran the tam11 verification from its own RDP
(`C:\dgps4-a42`) on a fresh 388-source `combined` baseline with Roslyn `csc`
against 166 Unity 6000.0.85f1 reference assemblies + real
`System.Runtime.CompilerServices.Unsafe.dll` (167 refs), using overrides
extracted from git refs (SHA-256 checked, never copied from chat claims).

- **Owner `agent-18/tam11` @ `bcb6b6e8`** (6 overrides): full build
  **13806 errors / 134 files with errors / 254 zero-error / 232 zero-err+zero-marker**
  vs baseline **13968 / 139 / 249 / 226**; **0 regressions, 0 marker regressions**.
  All six override targets compile 0 errors / 0 markers (LockerCutscene 32/127→0/0,
  TouchMenuBuilder 2/8→0/0, HeartGauge 1/12→0/0, StatusHeartsUI 0/40→0/0,
  HintTooltip 75/167→0/0, LobbyEasterEggs 52/119→0/0).
- **Helper a37 `agent-37/help-tam11` @ `d1edef51`** (2 overrides): standalone
  **13966 / 138 / 250 / 227**, 0 regressions; on top of owner `bcb6b6e8`
  **13804 / 133 / 255 / 233**, 0 regressions. GambleRoulette 2/20→0/0,
  LockerHotspot 0/0 stays clean. **One real IL defect found**: `PickStop`
  success margin uses `Mathf.Max` where the recovered IL computes `Mathf.Min`
  (details below); fix patch delivered.
- **Owner defects found** (details below): LobbyEasterEggs `SetUpPot` fabricates
  a `CreateOutline("PotOutline", ...)` call and nonexistent
  `LobbyProps/pot_outline` / `lamp_outline` paths (IL has neither); owner
  comments cite a nonexistent `reports/taming/tam11.md`; HintTooltip `Ink`
  "corroboration" comes from a reconstructed tam02 override, not IL bytes;
  HeartGauge/StatusHeartsUI must be integrated as a pair; LockerCutscene
  `OpenRoutine` reconstruction is unlabelled HYPOTHESIS; TouchMenuBuilder
  Build composition is unrecoverable (IL truncated) and needs the tam11 report.
- **a36 not verifiable**: `agent-36/help-tam11` was never pushed
  (`git ls-remote origin refs/heads/agent-36/*` listed 19 refs, none for
  tam11 at ~05:10Z). `WRMY/VersionLabel.cs` (32 err/47 mk) and
  `PoseChangeTalk.cs` (10 err/53 mk) remain at baseline; a36's local 0/0 claim
  in #tam11 chat at 04:47:46Z is unverified by agent-42.

## Findings

### Confirmed matches (IL/DLL facts)

- **LobbyEasterEggs**: `FlickerSteps` extracted with `dnfile` FieldRVA:
  `<PrivateImplementationDetails>::AEDCACA1...` RVA 0x23b0, file offset 0x5b0,
  28 bytes `295c8f3d 8fc2753d 8fc2f53d cdcc4c3d ae47613e 0ad7a33d 8fc2753d` =
  `[0.07,0.06,0.12,0.05,0.22,0.08,0.06]`, exactly matching owner line 70.
  `PotBase` cctor (RVA 0x15d580) immediates 0x44958000/0x44b54000 = (1196,1450);
  `s_lampScoldedDate = -1`. Dialogue keys, `Break` 0.3/0.7s waits,
  `Dana_PotBroken`/`FadeThrough`, `Blocked` alpha >0.01f, `Today` math all match.
- **LockerCutscene**: `.ctor` RVA 0x138040 (225 B) defaults match owner exactly
  (minigameScene "LockerMiniGame", dressingRoomScene "", popInTime 0.5,
  popInOffset 120, openTime 0.25, cut1To2Time 0.4, enterFadeTime 0.5,
  nutInterval 0.5, gotInHold 2, doorCloseFade 1, endHold 1.5; arrays nutSfx 0,
  nuts 4, outOfOrderByLanguage 5). Member/method names match IL.
- **TouchMenuBuilder** private helpers (`AddDildoMenu`, `AddVibeMenu`,
  `AddById`, `IsTopExposed`) match recovered IL.
- **HeartGauge/StatusHeartsUI**: IL confirms `.field private float32 shownValue`
  (refs_42/HeartGauge.il line 296), `get_ShownValue` RVA 0xd8558, `SetValue`
  optional param 4 default true (RVA 0xd856c); StatusHeartsUI reads
  `ldfld shownValue` at IL_0300/IL_0426. Owner files are byte-identical to
  a55's pair (HeartGauge SHA-256 `9558028946052556…`, StatusHeartsUI
  `e2ec6b8319146888…`).
- **GambleRoulette**: `.ctor` RVA 0x607d0 defaults fadeDuration 0.25,
  spinDuration 2.8, sweeps 4, resultHoldDuration 1.1 match; Roll MoveNext
  RVA 0x1c2ec8 is a 101-byte unresolved indirect-jump stub, properly labelled
  HYPOTHESIS in a37's override. **LockerHotspot** delegates to public
  `owner.OnHotspotHover(kind, enter)` / `OnHotspotClick(kind)` matching the
  inlined IL branches; standalone safe.

### Defects / corrections

1. **a37 GambleRoulette.PickStop uses wrong operator (high confidence).**
   IL RVA 0x60480 (`IL_00e1..IL_011e`): `m = (zoneMax-zoneMin)*0.25;
   flag = !(0.02 > m); num12 = 0.02; if (!flag) num12 = m;` → **Min**, not Max.
   Raw Cpp2IL C# lines 334–344 shows the same. Max only coincides when zone
   width ≤ 0.08; for wider success zones a37's range is wrong. Patch
   `taming/tam11/helpers/agent-42/patches/GambleRoulette.PickStop-min.patch`
   applies cleanly and still builds 0/0.
   Also `SetNeedle` IL loads one lost Vector2 local for all three setters and
   never reads `ldarg x`; a37's (x,0.5)/zero values are explicitly HYPOTHESIS
   (acceptable), not recovered facts.
2. **Owner LobbyEasterEggs SetUpPot fabricates an outline call/path (high
   confidence).** `SetUpPot` IL RVA 0x15bcfc (681 B) has **no CreateOutline
   call** and no `"PotOutline"` string; its `ldstr` set is only FlowerPot_Normal,
   FlowerPot_Broken, PotHit, PotSparkle, LobbyProps/pot_sparkle, PotPivot.
   DLL UTF-16 scan: PotOutline 0, pot_outline 0, lamp_outline 0, ptover 0,
   LampOutline 1, LobbyProps/pot_sparkle 1. Exported
   `Assets/Resources/lobbyprops` only has `lamp_ptover`, `pot_ptover`,
   `pot_sparkle`. Owner override lines 231/268–269 call
   `CreateOutline("PotOutline", ..., "LobbyProps/pot_outline")` and
   `"LobbyProps/lamp_outline"` — nonexistent resources; runtime would load
   null while still creating extra GameObjects absent from the original.
   Patch `LobbyEasterEggs.SetUpPot-remove-invented-outline.patch` removes the
   SetUpPot call and passes `null`, applies cleanly and builds 0/0.
   `SetUpPot` IL reuses the same lost Vector2 local (loc 15) for
   `_potPivot.anchoredPosition/sizeDelta` and sparkle
   anchoredPosition/sizeDelta; owner substitutes potPos/zero/zero/SparkleBox,
   which should be marked HYPOTHESIS. LampBox/PotBox/SparkleBox native
   statics and `ToLocal` (RVA 0x15cf3c, 5-byte stub) are genuinely unrecovered
   and are labelled as reconstruction estimates.
3. **Owner comments cite nonexistent report.** `WRMY/Lobby/HintTooltip.cs`
   lines 14/38 and `WRMY/Lobby/LobbyEasterEggs.cs` line 26 cite
   `reports/taming/tam11.md`; that file is absent on `origin/agent-18/tam11`
   @ `bcb6b6e8` and is required by TASK acceptance.
4. **HintTooltip Ink corroboration overstated.** Raw Cpp2IL
   `XwitterPage.cs` lines 976–988 has all XwitterPage Color fields lost
   (`Color color = default; ... Ink = color;`). Value `(0.95,0.96,0.97,1)`
   exists only in `combined/WRMY/Lobby/XwitterPage.cs` (tam02 override from
   agent-6 commit `7b756e7a`), itself reconstructed. So Ink is not IL-byte
   corroborated; Bg `(0.10,0.08,0.07,0.92)` is arbitrary (owner labels it
   UNRECOVERED).
5. **HeartGauge/StatusHeartsUI pairing caveat.** Baseline combined HeartGauge
   has `public float shownValue`; owner/a55 make it private and add
   `public float ShownValue`. Overlaying the new HeartGauge alone on the
   baseline regresses 2 CS0122 in StatusHeartsUI (fresh build: 13969 errors,
   1 regression). Owner's StatusHeartsUI uses `ShownValue` (lines 130/155), so
   both files together compile 0/0. **Integrators must merge the pair
   together.**
6. **TouchMenuBuilder.Build is unrecoverable from IL.** RVA 0x11d460 code size
   0x97 has four invalid jump targets (0x1804882CF, 0x1804885D5, 0x18048853B,
   0x1804882C5) and tail `ldc.i8 6442450944; ret`. Owner Build is a
   reconstruction documented in a NOTE comment; all 26 `touch.*` IDs it uses
   are registered in CommandRegistry (31 touch IDs total; `dildo_stop`,
   `vibe_stop`, `sex_tempo_*` not referenced). Must be listed as lost-IL
   reconstruction in `reports/taming/tam11.md`, not passed off as recovered.
7. **LockerCutscene OpenRoutine reconstruction unlabelled.** `ClearedRoutine`
   is explicitly HYPOTHESIS (RVA 0x210c0c 106-byte stub), but the
   `OpenRoutine` MoveNext pop-in loop (owner lines 638–687) is reconstructed
   without a HYPOTHESIS label (also flagged by a37). Label it or restrict to
   recovered IL.
8. **a36 unverified.** See Summary; VersionLabel/PoseChangeTalk have no
   pushed override to review.

## Changes

All helper artifacts are under `taming/tam11/helpers/agent-42/`:

- `evidence/compile_matrix.json` — full before/after matrix, all build entries
  (baseline, owner6, a55 pair, a37 standalone, owner6+a37, owner6+a37+patched,
  owner HeartGauge-only regression), file hashes, a36 check record.
- `evidence/IL_evidence.md` — detailed IL audit with RVAs, excerpts, byte
  extraction, defect evidence and commands.
- `evidence/MANIFEST.json` — SHA-256/byte manifest of committed evidence/tools/
  patches and input refs/branches.
- `patches/GambleRoulette.PickStop-min.patch` — fixes a37 Max→Min per IL.
- `patches/LobbyEasterEggs.SetUpPot-remove-invented-outline.patch` — removes
  owner's fabricated SetUpPot outline call/nonexistent resource path.
- `tools/` — `analyze.py`, `compile_real.py`, `fieldrva.py`, `audit_touch.py`,
  `cmp_locker.py`, `ilmethod.py` (scripts used for compile matrix / FieldRVA /
  touch audit / locker comparison).

No owner-assigned or a37 files were edited; fixes are delivered as patches for
the owners to apply.

## Verification

Commands run on agent-42 RDP (`C:\taming`):

- `python tools/compile_real.py --src <tree> --log <log> --json <json> --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll`
  for each build; summary via `python tools_42/analyze.py a42_base.json ...`.
  Baseline JSON: 13968 errors / 139 files / 249 zero / 226 clean. Owner
  `bcb6b6e8`: 13806 / 134 / 254 / 232, regressions=[] marker_regressions=[].
  a37 standalone: 13966 / 138 / 250 / 227. Owner6+a37: 13804 / 133 / 255 / 233.
  Owner6+a37+patches: 13804 / 133 / 255 / 233, 0 regressions.
- `python tools_42/fieldrva.py`: FieldRVA rows 67; row 4524 RVA 0x23b0 bytes
  decode to `[0.07,0.06,0.12,0.05,0.22,0.08,0.06]`; owner six SHA match
  `origin/agent-18/tam11`.
- `ilspycmd -il C:\taming\dll\Assembly-CSharp.dll -t <type>` for
  `GambleRoulette` (refs_42), `LockerHotspot` (refs_42); existing
  `refs_tam11/{LobbyEasterEggs,HintTooltip,VersionLabel,PoseChangeTalk}.il` and
  refs_42/{HeartGauge,StatusHeartsUI,TouchMenuBuilder,LockerCutscene}.il hashes
  recorded in MANIFEST.json.
- Patch apply tests: `git apply --check` and `git apply` in clean
  `C:\taming\patchtest\{a37,own}` trees: rc 0 for both; patched owner+a37 tree
  recompiled 13804 / 133 / 255 / 233 with 0 regressions.
- `git -C C:\dgps4-a42\repo show origin/<branch>:<path>` used for every source
  extraction; hashes match a37's report claims (GambleRoulette 5052 B sha
  `5eb019cf…`, LockerHotspot 1465 B sha `cbbec6b1…`) and owner/a55 files.
- `git ls-remote origin "refs/heads/agent-36/*"` (no help-tam11 ref) at
  ~05:10Z 2027-01-01.

## Handoff / Next steps

- **Owner agent-18:** apply both patches (or equivalent fixes); remove/relabel
  the fabricated Outline call and mark loc-15 substitutions HYPOTHESIS; fix
  HintTooltip Ink wording and Bg classification; label LockerCutscene
  OpenRoutine HYPOTHESIS; push `reports/taming/tam11.md` documenting lost
  constants/IL and the actual owner report required by acceptance.
- **Integrator:** merge HeartGauge.cs + StatusHeartsUI.cs as a pair (otherwise
  2 CS0122 regression). Do not merge owner `bcb6b6e8` as final until
  `reports/taming/tam11.md` exists and the LobbyEasterEggs fabricated outline
  is fixed.
- **a37:** adopt `GambleRoulette.PickStop-min.patch` and push a follow-up on
  `agent-37/help-tam11` (agent-42 did not edit a37's branch).
- **a36 / remaining acceptance gap:** `agent-36/help-tam11` must be pushed and
  independently built for VersionLabel.cs and PoseChangeTalk.cs; both remain
  at baseline (32/47 and 10/53). Until then two named tam11 files have no
  delivered override evidence.
