# tam11 — agent-42 independent IL / compile evidence

All work was done on agent-42's own RDP (`C:\dgps4-a42`) with a fresh 388-source
`combined` baseline tree, 166 Unity 6000.0.85f1 reference assemblies plus the real
`System.Runtime.CompilerServices.Unsafe.dll` (167 refs), and Roslyn `csc` via
`tools/compile_real.py`.

Recovered assembly: `C:\taming\dll\Assembly-CSharp.dll`, 3,724,800 bytes,
SHA-256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`
(read-only, never committed). IL was dumped with `ilspycmd -il` into
`C:\taming\refs_42\*.il` and `C:\taming\refs_tam11\*.il` (hashes in MANIFEST.json).
The original Windows `GameAssembly.dll` (native static data / method bodies that
Cpp2IL could not lift) is not available on this RDP or in the shared cache, so
native-only losses are documented as such and never guessed as facts.

## 1. Compile matrix (full 388-source Roslyn builds)

Source tree inputs were extracted from git refs (never from chat claims) and
SHA-256 verified. Raw per-build JSON is embedded in `compile_matrix.json`.

| build | errors | files w/ errors | zero-error | zero-err+zero-marker | regressions | marker regressions |
|---|---:|---:|---:|---:|---:|---:|
| baseline (pristine combined 388 src) | 13968 | 139 | 249 | 226 | — | — |
| owner `agent-18/tam11` @ `bcb6b6e8` (6 overrides) | 13806 | 134 | 254 | 232 | 0 | 0 |
| a37 `agent-37/help-tam11` @ `d1edef51` (2 overrides) | 13966 | 138 | 250 | 227 | 0 | 0 |
| owner `bcb6b6e8` + a37 2 overrides | 13804 | 133 | 255 | 233 | 0 | 0 |
| owner `bcb6b6e8` + a37 + my 2 patches | 13804 | 133 | 255 | 233 | 0 | 0 |
| a55 pair `agent-55/help-tam11` @ `61df69ec` | 13967 | 138 | 250 | 228 | 0 | 0 |
| owner `bcb6b6e8` HeartGauge.cs ONLY on baseline | 13969 | 139 | 249 | 227 | 1 (CS0122 x2) | 0 |

Per-file before → after (errors / markers):

| file | baseline | owner `bcb6b6e8` | owner+a37 |
|---|---|---|---|
| LockerMiniGame/LockerCutscene.cs | 32 / 127 | 0 / 0 | 0 / 0 |
| Reception/Controllers/TouchMenuBuilder.cs | 2 / 8 | 0 / 0 | 0 / 0 |
| Reception/UI/HeartGauge.cs | 1 / 12 | 0 / 0 | 0 / 0 |
| Reception/UI/StatusHeartsUI.cs | 0 / 40 | 0 / 0 | 0 / 0 |
| WRMY/Lobby/HintTooltip.cs | 75 / 167 | 0 / 0 | 0 / 0 |
| WRMY/Lobby/LobbyEasterEggs.cs | 52 / 119 | 0 / 0 | 0 / 0 |
| GambleRoulette.cs | 2 / 20 | 2 / 20 | 0 / 0 |
| LockerMiniGame/LockerHotspot.cs | 0 / 0 | 0 / 0 | 0 / 0 |
| WRMY/VersionLabel.cs | 32 / 47 | 32 / 47 (unchanged) | 32 / 47 |
| PoseChangeTalk.cs | 10 / 53 | 10 / 53 (unchanged) | 10 / 53 |

`VersionLabel.cs` and `PoseChangeTalk.cs` remain at baseline because helper a36
never pushed `agent-36/help-tam11`: `git ls-remote origin refs/heads/agent-36/*`
at 2027-01-01 ~05:10Z returned 19 agent-36 refs and none for `help-tam11`
(a36 only claimed local 0/0 in #tam11 chat at 04:47:46Z). Agent-42 could not
independently verify any a36 override.

## 2. LobbyEasterEggs (owner override @ bcb6b6e8)

Verified correct against recovered IL:

- `FlickerSteps` is a FieldRVA blob: `<PrivateImplementationDetails>::AEDCACA1...`
  RVA 0x23b0, file offset 0x5b0, 28 bytes
  `295c8f3d 8fc2753d 8fc2f53d cdcc4c3d ae47613e 0ad7a33d 8fc2753d` =
  `[0.07, 0.06, 0.12, 0.05, 0.22, 0.08, 0.06]` — matches owner line 70.
- `PotBase` cctor RVA 0x15d580: `ldc.i4 1150648320` (0x44958000 = 1196.0f),
  `ldc.i4 1152729088` (0x44b54000 = 1450.0f) — matches owner.
- `s_lampScoldedDate = -1` matches cctor.
- `SetUpPot` RVA 0x15bcfc (681 B), `ShowPot` RVA 0x15bfb4, `Update` RVA 0x15c1cc,
  `Break` RVA 0x15cb98 etc.: control flow, dialogue keys, `Today` math,
  `Blocked` alpha test, `Break` delays (0.3/0.7) and `Dana_PotBroken`/`FadeThrough`
  calls all correspond to owner logic.

**DEFECT 1 (fabricated call, high confidence).** `SetUpPot` IL (RVA 0x15bcfc)
contains **zero** `CreateOutline` calls and zero `"PotOutline"` strings. Its
`ldstr` operands are only: `FlowerPot_Normal`, `FlowerPot_Broken`, `PotHit`,
`PotSparkle`, `LobbyProps/pot_sparkle`, `PotPivot`; call targets are only
`Find`, `NewRect`, `CreateHit`, `Resources.Load`, `ShowPot`, setters, etc. At
IL_0113 `ldstr "PotHit"`, IL_0122–IL_012a load lost locals 15/18/19, IL_012e
calls `CreateHit`; raw Cpp2IL C# likewise shows `GameObject outline = default;`
passed to `CreateHit` (no outline construction). DLL UTF-16 string scan:
`PotOutline` 0 hits, `LampOutline` 1 hit, `pot_outline` 0, `lamp_outline` 0,
`ptover` 0, `LobbyProps/pot_sparkle` 1. Exported
`Assets/Resources/lobbyprops` contains only `lamp_ptover`, `pot_ptover`,
`pot_sparkle` (asset + png); no `lamp_outline`/`pot_outline`.

Owner override lines 268–269 nevertheless add
`CreateOutline("PotOutline", _potPivot, PotBox, potPos, "LobbyProps/pot_outline")`
and pass it to `CreateHit`, and line 231 passes `"LobbyProps/lamp_outline"`.
Both `Resources.Load` paths are nonexistent, so at runtime they return null and
`CreateOutline` still creates an empty `PotOutline`/`LampOutline` GameObject +
`Image`; the extra object and guessed path are not in the original assembly.
Patch `patches/LobbyEasterEggs.SetUpPot-remove-invented-outline.patch` removes
the fabricated call and passes `null`; it applies cleanly to `origin/agent-18/tam11`
and still compiles 0 err / 0 mk (build `owner6_bcb6b6e8_patched_a37`).

**Defect 2 (labelling).** `LampBox`/`PotBox`/`SparkleBox` come from native static
data (`[181F45560]`, `[181F45590]`, `[181F45490]` in Cpp2IL output) and are
zeroed in recovered IL; owner marks these "reconstruction estimates" (good).
`ToLocal` IL RVA 0x15cf3c is a 5-byte truncated stub (`ldloc 0; ret`); owner
reconstructs it and labels it unrecovered (good). `SetUpPot` IL uses the same
lost local 15 for `_potPivot.anchoredPosition`, `_potPivot.sizeDelta`,
`sparkleRt.anchoredPosition` and `sparkleRt.sizeDelta`; owner substitutes
`potPos`, `Vector2.zero`, `Vector2.zero`, `SparkleBox`, which should be stated
as a hypothesis, not fact. `CreateHit` IL loads a lost Color local; transparent
`Color(0,0,0,0)` is a documented reconstruction (OK).

## 3. HintTooltip (owner override @ bcb6b6e8)

- `.cctor` RVA 0x17b92c: `CursorOffset` gets `ldc.i4 1102053376` (0x41B00000 =
  22f) then a popped `ldc.i8 3251634176` (0xC1D00000 = -26f) — owner's
  (22,-26) matches. `ldloc 2; stsfld Bg; ldloc 2; stsfld Ink` where local 2
  (`Color`) is never constructed: both colors are fully lost.
- `PadX=18`, `PadY=10`, `SortingOrder=20`, `FontSize=26`, referenceResolution
  1080, `LegacyRuntime.ttf` fallback, `Rounded()` Sprite.Create 32x32, object
  names `HintTooltip`/`Box`/`Text` all present in IL.
- **Correction to owner comment:** owner says Ink is "corroborated by the
  DLL-recovered sibling WRMY/Lobby/XwitterPage.cs Ink palette constant". Raw
  Cpp2IL `XwitterPage.cs` lines 976–988 show all XwitterPage colors lost
  (`Color color = default; Back = color; Ink = color; ...`). The value
  `(0.95,0.96,0.97,1)` exists only in `combined/WRMY/Lobby/XwitterPage.cs`
  (lines 597–605), a tam02 override authored in agent-6 commit `7b756e7a`,
  which is itself a reconstruction. Therefore Ink is **not** IL/DLL-byte
  corroborated, only consistent with a prior reconstructed sibling; Bg
  `(0.10,0.08,0.07,0.92)` is arbitrary (owner already labels it UNRECOVERED).
- Owner comments (lines 14/38) cite `reports/taming/tam11.md`, which does not
  exist on `origin/agent-18/tam11` @ `bcb6b6e8`. Also owner's Bg comment calls
  it an "arbitrary placeholder palette value", which conflicts with the tam11
  "no placeholders" rule unless the tam11 report explicitly records it as a
  lost constant with a documented visible fallback.

## 4. HeartGauge + StatusHeartsUI (owner == a55, byte-identical)

- `refs_42/HeartGauge.il`: line 296 `.field private float32 shownValue`;
  line 303 `get_ShownValue` (RVA 0xd8558); line 326 `.param [4] = bool(true)`
  for `SetValue` (RVA 0xd856c); lines 197/380/469/722 `numberTweened`.
- `refs_42/StatusHeartsUI.il`: line 786 `IL_0300: ldfld ...shownValue`,
  line 877 `IL_0426: ldfld ...shownValue`; `SetValue` calls at IL_0099,
  IL_01f6, IL_0373 pass `ldloc 19` (never assigned in IL); `CheckDemoCap`
  (line 1390), `CheckExpFull` (1513), `CheckLevelUp` (1675) exist.
  `Mathf.RoundToInt`/`Mathf.Approximately` and `99.95f` appear in IL; exact
  managed API mapping for unresolved native addresses is labelled HYPOTHESIS
  in owner/a55.
- Owner `HeartGauge.cs` (SHA-256 9558028946...) and `StatusHeartsUI.cs`
  (e2ec6b8319...) are byte-identical to a55's delivered pair. **Pairing
  caveat:** the new HeartGauge makes `shownValue` private and exposes
  `ShownValue`; the baseline combined StatusHeartsUI reads `heartGauge.shownValue`
  directly, so overlaying HeartGauge alone regresses 2 CS0122 in
  StatusHeartsUI (verified fresh: 13969 errors, 1 regression). Owner's
  StatusHeartsUI uses `ShownValue`, so the owner branch's pair compiles 0/0.
  Integrators must merge these two files together (or keep the baseline
  public field compatibility).

## 5. TouchMenuBuilder (owner override @ bcb6b6e8)

- `Build(GameState)` RVA 0x11d460, code size 0x97 (151 B): prologue allocates
  `List<MenuEntry>`, evaluates `OutfitHelper.IsBotSlightlyExposed` then
  `IsBotFullyExposed` only if false; then four
  `"Invalid instruction ... Jump target not found in method"` notes at
  0x1804882CF / 0x1804885D5 / 0x18048853B / 0x1804882C5 and tail
  `ldc.i8 6442450944; ret` (a 64-bit sentinel returned from a List-returning
  method). Build's menu composition is unrecoverable from IL.
- `AddDildoMenu`, `AddVibeMenu`, `AddById`, `IsTopExposed` recovered IL matches
  owner logic (AddVibeMenu: `!vibeOn ? vibe_on : vibe_off`, then
  `vibe_remove` only when bot exposed; AddDildoMenu: unattached requires
  exposure for `dildo_in`; attached adds `dildo_torment` then `dildo_out`).
- Owner Build is a documented reconstruction in a `NOTE` comment and uses
  only registered `touch.*` command IDs: all 26 unique IDs it references exist
  in `Reception/Controllers/CommandRegistry.cs` (lines 609–638, 31 unique
  `touch.*` IDs total). Registry IDs not referenced by the reconstruction:
  `touch.dildo_stop`, `touch.vibe_stop`, `touch.sex_tempo_slow/normal/fast`.
  Because Build's IL is truncated this remains a reconstruction, and needs to
  be recorded in `reports/taming/tam11.md`.

## 6. LockerCutscene (owner override @ bcb6b6e8)

- `.ctor` RVA 0x138040 (225 B) matches owner defaults exactly:
  `minigameScene="LockerMiniGame"`, `dressingRoomScene=""`, popInTime 0.5,
  popInOffset 120, openTime 0.25, cut1To2Time 0.4, enterFadeTime 0.5,
  nutInterval 0.5, gotInHold 2, doorCloseFade 1, endHold 1.5; array lengths
  nutSfx 0, nuts 4, outOfOrderByLanguage 5 (`ldc.i4 4` / `ldc.i4 5` newarr).
- All public fields/methods referenced by the owner and LockerHotspot exist in
  `refs_42/LockerCutscene.il` (State enum Hidden/Busy/Cut1/Cut2, `_state`,
  `IsOpen`, `SetVisible`, `OnHotspotHover`, `OnHotspotClick`, iterator state
  machines). `ClearedRoutine` MoveNext RVA 0x210c0c is a 106-B stub (owner
  labels it HYPOTHESIS). `OpenRoutine` MoveNext reconstruction (home/offset
  pop-in loop) is **not** labelled HYPOTHESIS; reviewer a37 flagged this too —
  owner should label it or leave the recovered-only skeleton.

## 7. GambleRoulette + LockerHotspot (helper a37 @ d1edef51)

- `LockerHotspot.cs`: IL RVAs 0x138580 / 0x138680 / 0x138740 contain inlined
  copies of LockerCutscene hover/click logic that touch non-public members.
  a37 delegates to public `owner.OnHotspotHover(kind, enter)` /
  `owner.OnHotspotClick(kind)` with null guard and `e.button == Left` for
  click. Independent IL read confirms the left-button check and delegation
  semantics; no invented logic. Standalone-safe.
- `GambleRoulette.cs`: `.ctor` RVA 0x607d0 (71 B) sets fadeDuration 0.25,
  spinDuration 2.8, sweeps 4, resultHoldDuration 1.1, successColor/failColor
  from lost Color local — matches. `Awake` 0x603c0, `SetText` 0x60748,
  `PickStop` 0x60480 verified; `Roll` MoveNext 0x1c2ec8 is 101 B with
  unmanaged/indirect jump (unrecoverable), owner code marks HYPOTHESIS and
  reconstructs five yield states from recovered fields — acceptable as
  hypothesis.
- **DEFECT (wrong operator, high confidence).** a37 `PickStop` success branch
  uses `Mathf.Max(0.02f, (zoneMax - zoneMin) * 0.25f)`. `refs_42/GambleRoulette.il`
  PickStop RVA 0x60480:
  `IL_00e1..IL_011e`: `width = zoneMax-zoneMin; m = width*0.25;
   flag = !(0.02 > m) [cgt; ldc.i4.0; ceq]; IL_0103 ldc.r4 0.02; stloc 12;
   IL_010c ldloc 7; IL_0110 brtrue IL_0176; IL_0115 br IL_011a;
   IL_011a ldloc 6; stloc 12`.
  So `num12 = (0.02 > m) ? 0.02 : m` = **Mathf.Min**, not Max. The raw
  Cpp2IL C# (lines 334–344) shows the same `if (!(0.02f > num11)) num12 = num11;`
  shape. Max only coincides with Min when `width <= 0.08` (m <= 0.02); for
  wider zones a37's version shrinks the range more than the original.
  `patches/GambleRoulette.PickStop-min.patch` fixes it and applies cleanly.
- a37 `SetNeedle`: IL 0x60670 loads one lost `Vector2` local (loc 1) for all
  three setters (`anchorMin`, `anchorMax`, `anchoredPosition`); `ldarg x` is
  never used in the stub. a37's (x,0.5)/zero is explicitly HYPOTHESIS; raw
  C# shows `default` for all three. Cannot be resolved without native IL;
  labelled hypothesis is acceptable.

## 8. HintTooltip owner comment path check / report status

Owner `agent-18/tam11` @ `bcb6b6e8` does **not** contain `reports/taming/tam11.md`
(required by the TASK acceptance). Both HintTooltip and LobbyEasterEggs comments
reference that file. As of 2027-01-01 ~05:10Z the owner has not delivered it.
