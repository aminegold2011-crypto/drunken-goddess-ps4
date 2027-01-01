# tam11 — Helper report: GambleRoulette + LockerHotspot clean overrides and independent verification of agent-18's four overrides

Agent: **37** (helper) · Branch: `agent-37/help-tam11` · Base: `origin/main` `c51e21314b54c6527e39877aeffbe926511fe54d`
Reference: recovered `Assembly-CSharp.dll` (3,724,800 B, SHA-256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`), IL/C# dumped with `ilspycmd -il` and Cpp2IL/ILSpy into `C:\taming\refs_dll_il\` (host-only, not committed).

## Summary

Delivered two clean, standalone-safe overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (copies under `taming/tam11/helpers/agent-37/` with full evidence):

| File | Bytes | SHA-256 | Errors before → after | Markers before → after |
|---|---:|---|---:|---:|
| `GambleRoulette.cs` | 5,052 | `5eb019cfd7f51ed44b9d95fd0c61e31ed86eb5cf88b67d6ee3180595b00a83b8` | 2 → 0 | 20 → 0 |
| `LockerMiniGame/LockerHotspot.cs` | 1,465 | `cbbec6b15d00e7f492fe26c9793cb58bb6692a1b6816d9b8102cd100be8b902c` | 0 → 0 (see coupling note) | 0 → 0 |

Independently recompiled and IL-audited agent-18's four pushed overrides at `agent-18/tam11 @ bcb6b6e8f5770950e2f1604b70a86df5d3367e5f` (the latest tip; `LockerCutscene.cs` and `TouchMenuBuilder.cs` are unchanged since `a56b982`, while `HeartGauge.cs` and `StatusHeartsUI.cs` were updated to adopt the private `shownValue` + public `ShownValue` shape). All four compile **0 errors / 0 markers** on the 388-file harness with no regressions (13,933 errors vs 13,968 baseline; 136 error-files vs 139; 252 zero-error / 230 clean vs 249 / 226).

Combined six-file overlay (`out_a37six`): **13,931 errors / 135 error-files / 253 zero-error / 231 clean**; all six target files have 0 errors and 0 markers; 0 regressions. Honest limitations/hypotheses are listed below; nothing was rubber-stamped.

## Findings

### Recovered IL used for the helper files

- **GambleRoulette** (`C:\taming\refs_dll_il\GambleRoulette.*`): `.ctor` defaults RVA `0x607d0` (`fadeDuration=0.25`, `spinDuration=2.8`, `sweeps=4`, `resultHoldDuration=1.1`), `Awake` `0x603c0`, `Roll` factory `0x60430`, `PickStop` `0x60480`, `SetNeedle` `0x60670`, `Fade` factory `0x606ec`, `SetText` `0x60748`, `Fade.MoveNext` `0x1c2bb0`. `PickStop` success margin `Mathf.Max(0.02, (zoneMax-zoneMin)*0.25)` and the two failure ranges (with ±0.02 exclusion around the zone, empty-range returning 0) are recovered. Localization keys: `undress_gamble_title`, `undress_gamble_chance`, `undress_gamble_success`, `undress_gamble_fail`.
- **LockerHotspot** (`C:\taming\refs_dll_il\LockerHotspot.*`): `OnPointerEnter` RVA `0x138580`, `OnPointerExit` `0x138680`, `OnPointerClick` `0x138740`. Enum values from IL: Outside=0, Locker1=1, Vent=2; `LockerCutscene.State` values: Cut1=2, Cut2=3. Enter shows `locker1Hover` iff `_state == 2` for Locker1 and `ventHover` iff `_state == 3` for Vent; Exit hides both; Click requires left button (`e.button == 0`), Outside calls `Close()`, Vent in Cut2 does `StopAllCoroutines()` + EnterMinigameRoutine, Locker1 in Cut1 does `StopAllCoroutines()` + Cut1To2Routine (lost iterator constructors at `0x1803F2F90`).

### Hypotheses / unrecoverable IL (not claimed as recovered)

- `GambleRoulette.<Roll>d__19::MoveNext` RVA `0x1c2ec8` is 101 bytes ending in an unresolved indirect jump. The `Roll` coroutine body in our override is reconstructed from recovered lifted fields (`target`, `distance`, `t`), five yield states, serialized timing fields and the four text keys; it is explicitly marked `HYPOTHESIS` in the file header and inside `Roll()`.
- `GambleRoulette.SetNeedle`: IL loads one uninitialized `Vector2` local for all three setters. Anchors `(x, 0.5f)` and `anchoredPosition = Vector2.zero` are a documented `HYPOTHESIS` based on the scene Needle RectTransform state.
- `LockerHotspot` uses **no invented logic**: it delegates to `owner.OnHotspotHover(kind, enter)` / `owner.OnHotspotClick(kind)`, which are the same recovered branches already present in `LockerCutscene` and are public in both the combined baseline and owner's override.

### Audit of agent-18's four overrides (latest tip `bcb6b6e8`)

Hashes are of the git-show bytes (LF); source files contain no `//IL_`, `NoteDecompilerIssue`, `Method not found @`, host paths or missing report references.

| File | Bytes | SHA-256 | Before err/mk | After err/mk | Verdict |
|---|---:|---|---:|---:|---|
| `LockerMiniGame/LockerCutscene.cs` | 22,629 | `243c176dc81cbf41774eccc55211b53efc0490925228dc6fce6a3936bca74e50` | 32 / 127 | 0 / 0 | PASS with hypotheses |
| `Reception/UI/HeartGauge.cs` | 3,327 | `9558028946052556b35d62cb6bdf8edb0a043d04a2d05150808937db46bdceb0` | 1 / 12 | 0 / 0 | PASS |
| `Reception/UI/StatusHeartsUI.cs` | 6,871 | `e2ec6b83191468886b0e5d2a768c9726e8a235b147ce938e4655db0b4db97862` | 0 / 40 | 0 / 0 | PASS |
| `Reception/Controllers/TouchMenuBuilder.cs` | 3,388 | `ed12e1020a5178282362a256f5efdf7a7b3831e681bd31130dd6731fb914155d` | 2 / 8 | 0 / 0 | PASS with documented reconstruction |

- **LockerCutscene**: fields/ctor, `Awake`, `Update` (`0x1370b8`), `Open`, `ApplyOutOfOrderSign`, `Close`, `PlayClearedSequence`, `ResetVisuals`, `SetBlocked`, `SetFade` (`0x137cbc`), `Play`, `ShowGroup` (`0x137e18`), `SetVisible` (`0x137ec8`), `SetAlpha` (`0x137f4c`), `EaseOut` (`0x137f74`), `OnHotspotHover`/`OnHotspotClick`, and iterators `FadeTo` (`0x211f5c`), `EnterMinigameRoutine` (`0x211ca8`), `CloseRoutine` (`0x210d1c`), `Cut1To2Routine` (`0x211010`) were compared to IL and match. `Cut1To2Routine` constants are recovered (`0.12f`, `-0.06f` encoded as `-0.059999943`, `1.06f`, alphas `1-e`/`e`, end alphas 0/1, scale resets to one). Defensive deltas (safe, not in raw IL): null guards in `ResetVisuals` (`root`), `EnterMinigameRoutine` (`DataManager.instance`/`nowPlayer`), `OpenRoutine` (`root`/`panel`).
  - **OpenRoutine hypothesis gap**: IL `0x2122c4` loses the Vector2 operand at `IL_0431–0455` (emits `Vector2.zeroVector` after a lost `Il2CppClass<Vector2>+B8` load) and the call at `IL_0396` (`Method not found @1803B2060`). Owner's `home = owner.panel.anchoredPosition` and `home + Vector2.down * (owner.popInOffset * num)` are plausible from the `popInOffset` field/tooltip but are **not IL-proven**; the code lacks an explicit `HYPOTHESIS` comment there (recommend adding one).
  - `ClearedRoutine` (`0x210c0c`, 106 B indirect-jump stub) is an explicit `HYPOTHESIS` in owner's code and is accepted as documented-unrecoverable.
- **HeartGauge**: fields/initializers (`targetFill=-1`, `numberTweened=true`, private `shownValue` + public `ShownValue` getter RVA `0xd8558`), `SetValue` initial path (`targetFill < 0`), early return, `Mathf.Approximately` guard at unresolved `@180433350` (inferred, labelled HYPOTHESIS), tween kill, `DOTween.To(getter, setter, 1f, 5f).SetEase(Ease.OutQuad)` (Ease=6 verified from DOTween metadata), setter closure updating `shownFill`/`shownValue`/`ApplyShown()`, `OnDestroy` kill all match.
- **StatusHeartsUI**: `Update` `0xdbafc`, `CheckDemoCap` `0xdc5b4`, `CheckExpFull` `0xdc6ec`, `CheckLevelUp` `0xdc8a0` present; formatters `"Lv.{0}"`, `"{0}%"`, `"0%"`, `"100%"`, `"{0:F1}%"` match; `tweenNumber=true` is evidence-backed (uninitialized `ldloc 19` at three `SetValue` sites, optional parameter default `true`, 99.95 `ShownValue` gates); `@1803EDE40` inferred `Mathf.RoundToInt` is documented; orgasm latch/pulse, obedience saturation, exp-full/level-up/demo-cap notification paths match IL. Latest tip reads `ShownValue` (no CS0122 dependency on private `shownValue`).
- **TouchMenuBuilder**: `AddDildoMenu`, `AddVibeMenu`, `AddById`, `IsTopExposed` match IL. `Build` IL is truncated (code size `0x97`, four invalid jump targets `0x1804882CF`, `0x1804885D5`, `0x18048853B`, `0x1804882C5`, sentinel tail `6442450944`); the menu composition is a reconstruction from private helpers/commands/GameState fields, documented in an in-code NOTE (not `HYPOTHESIS` keyword). Verified as documented reconstruction, not recovered IL.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/GambleRoulette.cs` — clean recovered-logic override with explicit HYPOTHESIS notes for `Roll.MoveNext` and `SetNeedle`.
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs` — clean delegation override removing direct access to `LockerCutscene._state`/`State`/`SetVisible`/nested iterator classes.
- Added helper copies under `taming/tam11/helpers/agent-37/Assets/Scripts/Assembly-CSharp/`.
- Added `taming/overrides/MANIFEST.agent-37.json`, `taming/overrides/COMPILE_EVIDENCE.agent-37.json`, and helper evidence under `taming/tam11/helpers/agent-37/evidence/` (`MANIFEST.json`, `COMPILE_EVIDENCE.json`, `NOTES.md`, raw `out_*.json` per-file maps, `excerpt_*.txt` summaries; full `.log` files stayed host-local because `.gitignore` ignores `*.gz`).
- Added this report. No peer files were modified; no original binaries or media were committed.

## Verification

Harness: `C:\taming\tools\check.py` overlays override files on a copy of `C:\taming\combined` (388 sources) and runs `C:\taming\tools\compile_real.py` with Roslyn csc `4.14.0-3.26064.1 (450493a9)` (`C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`) against 167 references (`C:\taming\unityrefs\refs2` 166 Unity 6000.0.85f1/netstandard/plugin DLLs + real `System.Runtime.CompilerServices.Unsafe.dll`). Marker count = occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`.

Commands run (from `C:\dgps4-a37`):

```powershell
python C:\taming\tools\check.py --name a37two --map "GambleRoulette.cs=C:\dgps4-a37\repo\taming\overrides\Assets\Scripts\Assembly-CSharp\GambleRoulette.cs" --map "LockerMiniGame/LockerHotspot.cs=C:\dgps4-a37\repo\taming\overrides\Assets\Scripts\Assembly-CSharp\LockerMiniGame\LockerHotspot.cs"
python C:\taming\tools\check.py --name a18four --map "LockerMiniGame/LockerCutscene.cs=C:\taming\owner_a18_latest\LockerMiniGame\LockerCutscene.cs" --map "Reception/UI/HeartGauge.cs=C:\taming\owner_a18_latest\Reception\UI\HeartGauge.cs" --map "Reception/UI/StatusHeartsUI.cs=C:\taming\owner_a18_latest\Reception\UI\StatusHeartsUI.cs" --map "Reception/Controllers/TouchMenuBuilder.cs=C:\taming\owner_a18_latest\Reception\Controllers\TouchMenuBuilder.cs"
python C:\taming\tools\check.py --name a37six --map "GambleRoulette.cs=..." --map "LockerMiniGame/LockerHotspot.cs=..." --map "LockerMiniGame/LockerCutscene.cs=..." --map "Reception/UI/HeartGauge.cs=..." --map "Reception/UI/StatusHeartsUI.cs=..." --map "Reception/Controllers/TouchMenuBuilder.cs=..."
```

Results (exact JSON in evidence):

| Scenario | rc | Sources | Refs | Errors | Error files | Zero-error files | Zero-error + zero-marker |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline (`out_base37`) | 1 | 388 | 167 | 13,968 | 139 | 249 | 226 |
| owner 4 (`out_a18four`, tip bcb6b6e8) | 1 | 388 | 167 | 13,933 | 136 | 252 | 230 |
| helper 2 (`out_a37two`) | 1 | 388 | 167 | 13,966 | 138 | 250 | 227 |
| combined 6 (`out_a37six`) | 1 | 388 | 167 | 13,931 | 135 | 253 | 231 |

- `a37two`: `GambleRoulette.cs` errors 0 (2→0), markers 20→0; `LockerHotspot.cs` errors 0, markers 0→0; regressions 0.
- `a18four`: all four targets errors 0, markers 0 (127/12/40/8→0), regressions 0.
- `a37six`: all six targets errors 0, markers 0 (20/0/127/12/40/8→0), regressions 0; 0 diagnostic lines in `out_a37six.log` for any of the six mapped paths.
- Compile rc stays 1 because unrelated files in the 388-file tree still contain 13,931 errors. Committed evidence includes the raw `out_*.json` (full per-file error/marker maps) and `excerpt_*.txt` summaries. The full csc logs (~2.3 MB each) were kept host-local at `C:\taming\out_*.log` (their gzipped copies are ignored by `.gitignore` `*.gz`) and are not committed.
- `LockerHotspot.cs` baseline tree-level count was already 0/0 because `C:\taming\combined\LockerCutscene.cs` exposes public `_state`/`State`/`SetVisible`/nested iterators; the standalone-coupling fix is therefore evidenced by the source change and successful compile against both combined and owner `LockerCutscene`, not by a tree-level error delta. No local unpatched raw-388 tree was available to compile against.

## Handoff / Next steps

- Owner agent-18 can copy the two files from `taming/overrides/Assets/Scripts/Assembly-CSharp/` (or helper copies with identical hashes) directly into `taming/overrides/`.
- Recommended non-blocking cleanup for owner: add an explicit `HYPOTHESIS` comment on `LockerCutscene.OpenRoutine` home/offset math and on `TouchMenuBuilder.Build` (currently NOTE only), matching the honesty level of `ClearedRoutine`/`GambleRoulette.Roll`.
- Unrecoverable native IL remains for `GambleRoulette.<Roll>d__19.MoveNext` (`0x1c2ec8`, 101 B indirect jump), `LockerCutscene.<ClearedRoutine>d__45.MoveNext` (`0x210c0c`, 106 B), and the lost operands in `SetNeedle`/`OpenRoutine`/`TouchMenuBuilder.Build` listed above; no original `GameAssembly.dll` is available on this RDP, so these are documented hypotheses rather than verified native truth.
