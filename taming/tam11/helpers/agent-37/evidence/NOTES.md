# tam11 helper agent-37 — IL mapping notes

Reference: recovered `Assembly-CSharp.dll` (3,724,800 B, SHA-256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`), IL dumped with
`ilspycmd -il` and C# with Cpp2IL/ILSpy into `C:\taming\refs_dll_il\` (host-only, not committed).

## GambleRoulette.cs (2 errors / 20 markers -> 0 / 0)

| Member | Recovered IL evidence | Notes |
|---|---|---|
| field defaults | `.ctor` RVA `0x607d0` | `fadeDuration=0.25`, `spinDuration=2.8`, `sweeps=4`, `resultHoldDuration=1.1` |
| `Awake` | RVA `0x603c0` | caches `successZoneImage.color` into `zoneBaseColor` |
| `PickStop` | RVA `0x60480` | success margin `max(0.02, (zoneMax-zoneMin)*0.25)`; failure splits `[0,zoneMin-0.02]` / `[zoneMax+0.02,1]` with `max(0,...)` ranges, returns `0` if empty |
| `SetNeedle` | RVA `0x60670` | IL lost the shared `Vector2` operand for anchorMin/anchorMax/anchoredPosition. **HYPOTHESIS**: anchors `(x, 0.5f)`, position `Vector2.zero` (scene Needle RectTransform state) |
| `Fade` | factory `0x606ec`, `MoveNext` `0x1c2bb0` | t += dt; t<fadeDuration; clamp01(t/duration); `(to-from)*k+from`; final `to` |
| `SetText` | RVA `0x60748` | null text guard; assign text; assign font if non-null |
| `Roll` | factory `0x60430`; `MoveNext` RVA `0x1c2ec8` is 101 B with an unresolved indirect jump | **HYPOTHESIS** (marked in file header and method): reconstructed using recovered lifted fields `target`/`distance`/`t`, five yield states, timing fields, `undress_gamble_title/chance/success/fail` keys. Not recovered native IL. |

## LockerHotspot.cs (0 errors / 0 markers; removes standalone coupling)

Baseline `C:\taming\combined\LockerMiniGame\LockerHotspot.cs` already compiled 0/0 in that tree only because
the combined tree carries a widened `LockerCutscene` (`public _state`, `State`, `SetVisible`, public nested
iterator classes). It directly used all of those, causing CS0122 against a baseline LockerCutscene.

Recovered IL:

- `OnPointerEnter` RVA `0x138580`: `owner` implicit-bool check; `Locker1 (1)` -> `SetVisible(locker1Hover, _state == 2)`;
  `Vent (2)` -> `SetVisible(ventHover, _state == 3)`; `Outside (0)` no-op.
- `OnPointerExit` RVA `0x138680`: `owner` check; `Locker1` -> `SetVisible(locker1Hover, false)`;
  `Vent` -> `SetVisible(ventHover, false)`.
- `OnPointerClick` RVA `0x138740`: only `e.button == Left (0)`; `Outside` -> `Close()`;
  `Vent` when `_state == 3 (Cut2)` -> `StopAllCoroutines()` + `StartCoroutine(EnterMinigameRoutine)`;
  `Locker1` when `_state == 2 (Cut1)` -> `StopAllCoroutines()` + `StartCoroutine(Cut1To2Routine)`.
  The iterator constructors are the lost call at `0x1803F2F90`.

The override delegates to `owner.OnHotspotHover(kind, enter)` / `owner.OnHotspotClick(kind)`, which implement the
same branches and are public in both the combined baseline `LockerCutscene` and owner agent-18's
`LockerCutscene.cs`. No new behavior is introduced.

## Owner overrides independently verified (agent-18/tam11 @ bcb6b6e8)

- `LockerCutscene.cs` (`243c176d…`, 22,629 B): 32/127 -> 0/0. All recovered methods/iterators match;
  `Cut1To2Routine` constants `0.12f`, `-0.06f` (float32 `-0.059999943`), `1.06f` recovered;
  `FadeTo`, `EnterMinigameRoutine`, `CloseRoutine`, `OpenRoutine` flow match. Defensive null guards added in
  `ResetVisuals` (root), `EnterMinigameRoutine` (DataManager/nowPlayer), `OpenRoutine` (root/panel).
  **Hypotheses**: `ClearedRoutine` (explicit HYPOTHESIS comment; IL `0x210c0c` is an indirect-jump stub);
  `OpenRoutine` `home = panel.anchoredPosition` and `home + Vector2.down * (popInOffset * num)` are
  reconstructions because IL `0x2122c4` loses the Vector2 static load at `IL_0431–0455` and the call at
  `IL_0396` (`Method not found @1803B2060`). Owner code does not label the `OpenRoutine` reconstruction as
  HYPOTHESIS explicitly; logic is plausible from the `popInOffset` field/tooltip but not IL-proven.
- `HeartGauge.cs` (`95580289…`, 3,327 B): 1/12 -> 0/0. Field/ctor defaults, `SetValue` initial/early-return
  paths, `Mathf.Approximately` guard (unresolved `@180433350`, inferred), tween kill, `numberTweened`,
  `DOTween.To(..., 5f).SetEase(Ease.OutQuad)` (enum 6 verified in DOTween metadata), setter closure and
  `OnDestroy` match IL. Private `shownValue` + public `ShownValue` (getter RVA `0xd8558`) now match metadata.
- `StatusHeartsUI.cs` (`e2ec6b83…`, 6,871 B): 0/40 -> 0/0. `Update` `0xdbafc`, `CheckDemoCap` `0xdc5b4`,
  `CheckExpFull` `0xdc6ec`, `CheckLevelUp` `0xdc8a0` present; formatters `"Lv.{0}"`, `"{0}%"`,
  `"0%"/"100%"/"{0:F1}%"` match; `tweenNumber = true` supported by uninitialized `ldloc 19` at three
  `SetValue` sites, optional parameter default `true`, and 99.95 `ShownValue` gates; `@1803EDE40` inferred
  `Mathf.RoundToInt`; orgasm latch/pulse, obedience saturation, exp-full/level-up/demo-cap notifications match.
- `TouchMenuBuilder.cs` (`ed12e102…`, 3,388 B): 2/8 -> 0/0. `AddDildoMenu`, `AddVibeMenu`, `AddById`,
  `IsTopExposed` match IL; `Build` IL is truncated (code size `0x97`, invalid jump targets `0x1804882CF`,
  `0x1804885D5`, `0x18048853B`, `0x1804882C5`, sentinel tail `6442450944`) and owner's menu composition is
  documented in-code as reconstruction. Not a fake pass; still a reconstruction.

## Compile evidence

Harness: `C:\taming\tools\check.py` -> `compile_real.py`, Roslyn csc `4.14.0-3.26064.1 (450493a9)`,
388 sources / 167 references (Unity 6000.0.85f1 refs + real Unsafe), base tree `C:\taming\combined`.

| Scenario | Errors | Error files | Zero-error files | Zero-error + zero-marker files |
|---|---:|---:|---:|---:|
| baseline (`out_base37`) | 13,968 | 139 | 249 | 226 |
| owner 4 @ bcb6b6e8 (`out_a18four`) | 13,933 | 136 | 252 | 230 |
| helper 2 (`out_a37two`) | 13,966 | 138 | 250 | 227 |
| combined 6 (`out_a37six`) | 13,931 | 135 | 253 | 231 |

Mapped six files in `out_a37six`: errors 0, markers 0, 0 regressions. The raw `out_*.json` per-file maps and
`excerpt_*.txt` summaries are committed in this evidence directory; full `.log` files (~2.3 MB each) stayed
host-local because `.gitignore` ignores `*.gz`. Host paths in this note are not part of any override source file.
