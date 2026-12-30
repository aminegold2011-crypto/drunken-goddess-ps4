# tam02 helper report - agent-37 (Assembly-CSharp IL-repair slice)

## Summary

HELPER (`agent-37`) on `tam02`. Branch `agent-37/help-tam02`, based on `origin/main` @ `b4cdd43`; prior slice commit `37ab9df` delivered 23 IL-repaired overrides. This continuation completes the claimed 7-file slice and delivers **26 zero-error override files** under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

- **23 prior overrides** from `37ab9df` retained byte-identically (all 23 SHA-256/bytes re-verified against `MANIFEST.agent-37.json`).
- **`Reception/UI/ExpFullPulse.cs`** (3 -> 0 errors, 4 -> 0 markers) and **`RoundedSprite.cs`** (4 -> 0 errors, 6 -> 0 markers): authored on `agent-14/help-tam02` @ `520a8da`, independently compile-validated and IL spot-checked here, copied with attribution (hashes identical to agent-14 manifest).
- **`GambleRoulette.cs`** (2 -> 0 errors, 20 -> 0 markers): clean reconstruction. `Awake`, `Fade`, `SetNeedle`, `PickStop`, `SetText`, the `Roll` factory and field defaults are backed by recovered IL; the lost `Roll/<Roll>d__19::MoveNext` coroutine body (RVA `0x1c3098`, code size 101) is reconstructed around the recovered lifted fields (`target`, `distance`, `t`) and every inferred line is labeled as a hypothesis below. This is **not** claimed as recovered native logic.

Continuation harness (`C:\taming\compile_real.py`, Roslyn csc 10.0.405, 388 sources, 240 refs from `C:\taming\unityrefs\refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`):

- Baseline `C:\taming\baseline\newpass7`: **17,033 errors / 282 files / 106 zero-error / 81 zero-error+zero-marker / 33,287 markers**.
- Combined overlay (`23 prior + GambleRoulette + ExpFullPulse + RoundedSprite`): **16,938 errors / 256 files / 132 zero-error / 106 zero-error+zero-marker / 33,051 markers**.
- **Delta: -95 errors, -26 files with errors, -236 markers, 0 regressions, 26 files improved (exactly the 26 override files).**
- GambleRoulette-only overlay: 17,033 -> 17,031 errors, 282 -> 281 files, markers 33,287 -> 33,267; only `GambleRoulette.cs` changed (2 -> 0 errors, 20 -> 0 markers).
- Prior 168-ref harness slice result (kept for provenance): 17,031 / 282 -> 16,945 / 259, -86 errors across the prior 23 files, 0 regressions. The 240-ref baseline has 2 additional unrelated diagnostics, so only deltas within the same run/ref set are comparable.

## Findings

### Current recovered artifact and IL source

- Continuation IL/recovered assembly: `C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`, **3,726,848 bytes**, SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; IL saved in `C:\taming\full_acs.il` and `C:\taming\work_gr.il`.
- The prior slice manifest's `2B28D301...` DLL and RVAs `0x1c2ec8` / `0x1c2e30` came from the earlier export artifact. Current verified RVAs are different due to artifact layout drift: `<Fade>d__22::MoveNext` RVA `0x1c2d80` (626 bytes), `<Roll>d__19::MoveNext` RVA `0x1c3098` (101 bytes), `Awake` `0x603c0` (97 bytes), `Roll` factory `0x60430` (67 bytes), `SetNeedle` `0x60670` (111 bytes).

### Cpp2IL loss patterns observed

1. **Struct/local type collapse** - Cpp2IL emits `object obj = default; ... (Color)(&obj)` or same-local Vector2 loads and drops struct constructor operands. Seen in `GambleRoulette::Awake` (`0x603c0`), `GambleRoulette::SetNeedle` (`0x60670`), `ExpFullPulse::StartPulse/StopPulse`, `RoundedSprite::Create`.
2. **Lost coroutine/switch bodies** - `GambleRoulette/<Roll>d__19::MoveNext` (`0x1c3098`, code 101) has only `if (state > 5) break` plus `NoteDecompilerIssue("Unmanaged memory load ...")` / `NoteDecompilerIssue("Indirect jump ...")`; all state bodies are absent. `OptionButtons` (caller) is also heavily lost (73 errors / 175 markers), so the `Roll` call site does not survive.
3. **Lost helper calls** - `RoundedSprite::Create` (`0xb6f08`) contains `NoteDecompilerIssue("Method not found @1804A2640")` inside the pixel loop (same missing helper in 5 other rounded-texture generators).
4. **Lost Color operands** - `ExpFullPulse::StartPulse` (`0xd71b8`) and `StopPulse` (`0xd72bc`) pass uninitialized object locals via `ldloca` to `Graphic::set_color` / `DOColor`; `minBrightness` is never loaded in the recovered IL.
5. **Bogus NullReferenceException artifacts** - `<Fade>d__22::MoveNext` contained `return (byte)(int)ex != 0` from an uninitialized `NullReferenceException`; real control flow is a group-null end-of-coroutine, repaired without throwing.
6. **Strength-reduced integer modulo** - prior slice (`TitleLanguageSelector::Step`, two `imul` markers); unchanged in this continuation.

### GambleRoulette continuation facts

- `Awake` (`0x603c0`): `successZoneImage != null` guard; `Graphic::get_color` -> Color local -> `stfld zoneBaseColor` (Cpp2IL invalidly emitted `.color.r` cast and non-empty stack warning `-38`).
- `<Fade>d__22::MoveNext` (`0x1c2d80`, code 626): state 0 initializes `<t>5__2 = 0`; state 1 adds `Time.deltaTime`; loop while `fadeDuration > t`; `u = Clamp01(t / fadeDuration)`; `group.alpha = (to - from) * u + from`; yields `null`; on exit `group.alpha = to`; null `group` exits.
- `Roll(float percent)` factory (`0x60430`, code 67): `new <Roll>d__19(0)`, state 0, `<>4__this = this`, `percent = percent`. The iterator class has only lifted fields `<>1__state`, `<>2__current`, `<>4__this`, `percent`, `<target>5__2`, `<distance>5__3`, `<t>5__4`. Max state 5 implies five yield sites.
- `SetNeedle` (`0x60670`, code 111): null guard, then `set_anchorMin`, `set_anchorMax`, `set_anchoredPosition` all receive the same typed Vector2 local (struct loss; warning `-48`). Restored as anchors `(x, 0.5f)` and `anchoredPosition = Vector2.zero`, consistent with the scene's Needle RectTransform (anchorMin/Max `(0,0.5)`, anchoredPosition `(0,0)`, size 10x84, pivot `0.5,0.5`) inside Bar 800x44.
- `PickStop` and `SetText` IL are recovered; code matches: success `Random.Range(zoneMin + margin, zoneMax - margin)` with `margin = max(0.02, (zoneMax-zoneMin)*0.25)`; failure `Random.Range(0, before+after)` with `before = max(0, zoneMin-0.02)`, `after = max(0, 1-zoneMax-0.02)`, mapping values >= before to `value - before + zoneMax + 0.02`, and 0 when no space. `SetText`: if text != null set `.text`; if font != null set `.font`.
- Scene `Assets/Scenes/MassageRoom.unity`: `UndressGamble` GO 162 inactive, RectTransform 818, CanvasGroup 1019 alpha 0, GambleRoulette 1213; Card 960x400; Bar 800x44; SuccessZone anchors `(0.4,0)-(0.6,1)` image color `(0.9059,0.7176,0.4745,0.55)`; serialized fields `group=1019, titleText=1227, chanceText=1278, successZone=689, successZoneImage=1065, needle=971, resultText=1118`, timing 0.25 / 2.8 / 4 / 1.1, successColor `(1,0.8353,0.4196,1)`, failColor `(0.8980,0.3373,0.3882,1)`.
- Localization (`Assets/Resources/localization/MassageTexts.txt` lines 183-186): `undress_gamble_title="Begging"`, `undress_gamble_chance="Success chance {0}%"`, `undress_gamble_success="Success!"`, `undress_gamble_fail="Failed..."`. No references survive in recovered C# or raw DLL strings, consistent with literals lost with the Roll body.
- Caller clue: `OptionButtons.cs` has private field `GambleRoulette gamble` (no surviving call site) and `<EarlyRoutine>d__55` lifted fields `<state>5__2`, `<stopKey>5__3`, `int <chance>5__4`, supporting an integer percent chance argument (0..100).

### Agent-14 files validated

- **`Reception/UI/ExpFullPulse.cs`** (SHA-256 `bde8636b8fa4fe37e137df08f6f6deb2fddcc5ecbc1e6d6e1c5e45c93030daa9`, 1,319 B): current `full_acs.il` lines 456499-456699 confirm field tooltips/Range, StartPulse RVA `0xd71b8` guards `!isPulsing && target != null`, kills existing tween, calls `DOColor(..., pulseDuration)` -> `SetEase(Ease 4 = InOutSine)` -> `SetLoops(-1, 1 = Yoyo)`, StopPulse RVA `0xd72bc` kills/nulls tween and restores color, OnDisable calls StopPulse. Recovered IL omits color operands; agent-14 documents `Color.white` (matches all 3 scene Image colors `(1,1,1,1)`) and `new Color(minBrightness, minBrightness, minBrightness, 1f)` as hypotheses.
- **`RoundedSprite.cs`** (SHA-256 `13c9f271a230daead2fb6343b8436863cb4ba3beca1363f51e097a3857d6fc20`, 1,857 B): current `full_acs.il` lines 379857-380394 confirm Filled->Create(0f), Ring->Create(6f), Apply sprite selection/Sliced/32f/radius, Create RVA `0xb6f08` 66x66 RGBA32 Texture2D, wrap/filter mode 1, per-pixel px/py +0.5, clamp bounds 32/34, outer alpha `32 - dist + 0.5`, ring inner term `dist - (32 - ringThickness) + 0.5`, `Sprite.Create(..., 100f, extrude 0)`. The missing helper call `@1804A2640` (Euclidean distance) and lost struct operands remain documented agent-14 hypotheses: white Color `(1,1,1,alpha)`, ring combine `alpha *= 1 - innerAlpha`, Sprite.Create rect `(0,0,66,66)`, pivot `(0.5,0.5)`, FullRect, border `(32,32,32,32)`.

## Changes

All files committed on `agent-37/help-tam02` under `taming/overrides/`:

- **26 overrides** in `taming/overrides/Assets/Scripts/Assembly-CSharp/` (23 prior + 3 added this session).
- Updated `taming/overrides/MANIFEST.agent-37.json` (`status: final`, 26 `overrides`, continuation metrics, `unresolved_claimed: []`, one pending-native-verification entry for GambleRoulette Roll body, per-override hypotheses).
- Updated `taming/overrides/COMPILE_EVIDENCE.agent-37.json` (prior 168-ref evidence retained; current 240-ref baseline/gamble-only/combined results, hashes, 26-file improved list, agent-14 validation).
- Updated `reports/helpers/tam02-agent-37.md` (this report).

New this session (all compile to 0 errors / 0 markers in the combined overlay):

| Override file | Baseline errors | After | Markers before -> after | Confidence | SHA-256 | Bytes | Attribution |
|---|---:|---:|---|---|---|---:|---|
| `GambleRoulette.cs` | 2 | 0 | 20 -> 0 | mixed: high recovered methods; medium-low Roll body | `f419bbd0cf18f8cb6d1654accb0c245d877c046d9f9e37d66682958a96e19d61` | 3839 | agent-37 |
| `Reception/UI/ExpFullPulse.cs` | 3 | 0 | 4 -> 0 | medium (agent-14: logic high; color constants inferred) | `bde8636b8fa4fe37e137df08f6f6deb2fddcc5ecbc1e6d6e1c5e45c93030daa9` | 1319 | agent-14 @ `520a8da` |
| `RoundedSprite.cs` | 4 | 0 | 6 -> 0 | medium-high (agent-14: geometry high; ring combine/border inferred) | `13c9f271a230daead2fb6343b8436863cb4ba3beca1363f51e097a3857d6fc20` | 1857 | agent-14 @ `520a8da` |

Prior 23 overrides (unchanged, 0 errors each): `LanguageSettings.cs`, `LockerMiniGame/FitOneLine.cs`, `LockerMiniGame/LockerOutOfOrderSign.cs`, `LockerMiniGame/LockerTexts.cs`, `LockerMiniGame/LockerUiFx.cs`, `LogoVoice.cs`, `MSGInfoController.cs`, `MassageStateManager.cs`, `PointerOver.cs`, `PointerOver2.cs`, `PointerOver4.cs`, `ProfileManager.cs`, `Reception/Controllers/OngoingCommandRunner.cs` (retains 2 benign markers), `Reception/UI/GuestInfoTable.cs`, `Reception/Utils/PingPongLoop.cs`, `TMPro/Examples/ShaderPropAnimator.cs`, `TMPro/Examples/TMP_ExampleScript_01.cs`, `TMPro/Examples/TMPro_InstructionOverlay.cs`, `TMPro/Examples/TextMeshSpawner.cs`, `TMPro/TMP_DigitValidator.cs`, `TargetGroupFader.cs`, `VibrationAnimation.cs`, `WRMY/Legal/TitleLanguageSelector.cs`. Hashes and per-file details remain in the manifest.

### GambleRoulette hypotheses (not recovered IL)

The delivered file removes all Cpp2IL markers and implements the class around recovered facts, but the following `Roll` body behavior is inferred and recorded in `MANIFEST.agent-37.json`:

- Outcome RNG: `LastSuccess = Random.value < percent / 100f` (alternatives such as `Random.Range(0,100) < percent` cannot be distinguished without native IL).
- Text setup: localized `undress_gamble_title` and `string.Format(undress_gamble_chance, Mathf.RoundToInt(percent))`, using `LanguageManager.GetCurrentFont()` at each `SetText` (a stored font local would have required an additional lifted field not present in original metadata).
- Panel activation: `gameObject.SetActive(true)` at start and `SetActive(false)` after fade-out (scene starts inactive with CanvasGroup alpha 0).
- Five yield sites to match max state 5: initial `yield return null`, nested `Fade(0,1)`, spin-loop `yield return null`, `WaitForSeconds(resultHoldDuration)`, nested `Fade(1,0)`; exact order of the extra initial yield is inferred.
- Spin motion: `target = PickStop(zoneMin, zoneMax, LastSuccess)`, `distance = sweeps + target`, `t = 0`; `progress = Clamp01(t / spinDuration)`, `eased = 1 - (1-progress)^3`, needle x = `Repeat(eased * distance, 1)`, final `SetNeedle(target)`. Easing polynomial and normalized target are inferred from lifted `<target>/<distance>/<t>` fields and the `sweeps` tooltip.
- Result UI: sets result text to `undress_gamble_success` / `undress_gamble_fail`, colors resultText and successZoneImage with `successColor`/`failColor`, and resets successZoneImage to `zoneBaseColor` at roll start; exact color targets are inferred from serialized fields.

## Verification

### Continuation compile (Roslyn, 240 refs)

Commands run from `C:\dgps4-a37`:

```powershell
python C:\taming\prep_gamble.py
python C:\taming\compile_real.py --src C:\taming\work\gamble_only --log C:\taming\out_gamble_only.log --json C:\taming\out_gamble_only.json
python C:\taming\prep_combined.py
python C:\taming\compile_real.py --src C:\taming\work\combined_targets --log C:\taming\out_combined_targets.log --json C:\taming\out_combined_targets.json
python C:\taming\diff_gamble.py
python C:\taming\diff_combined.py
```

Observed results:

```text
baseline   (C:\taming\baseline\newpass7):        388 src / 240 refs, 17033 errors / 282 files / 106 zero-error / 81 zero-error+zero-marker; markers 33287
gamble_only (baseline + GambleRoulette.cs):     388 src / 240 refs, 17031 errors / 281 files / 107 zero-error / 82 zero-error+zero-marker; markers 33267
combined   (23 prior + 3 new overrides):        388 src / 240 refs, 16938 errors / 256 files / 132 zero-error / 106 zero-error+zero-marker; markers 33051
```

- `diff_gamble.py`: per-file error diffs `GambleRoulette.cs: 2->0`; markers `20->0`; no other file changed.
- `diff_combined.py`: `regressions 0 []`; improved files = 26; total errors removed = 95; targets: `GambleRoulette.cs 2->0 markers 20->0`, `Reception/UI/ExpFullPulse.cs 3->0 markers 4->0`, `RoundedSprite.cs 4->0 markers 6->0`. 25 of 26 improved files are 0 markers after (`OngoingCommandRunner.cs` retains 2 benign markers from the prior slice).
- Exit code remains 1 because pre-existing decompiler-broken files outside this slice remain; full Assembly-CSharp success is not claimed.
- Output hashes: baseline json `9fcc31b19f5785eca4d3b1e5c3d9dad41d593f41e87a72f02024084b5a0ae95e` / log `2ec9d11a0aa31be8b1683e5897e8848e87599cdda5e71abad7d34694da8fdd04`; gamble-only json `4d7f7fe8c85b39eae000cd432849ee85fc8f7a82a20b8b33261daa4d418fb88b` / log `7ef52d11c9b3d40075bc4abfc3ce891b843061d0931842e5634617b3467f3f30`; combined json `e9b94e4c0efe8d336cb8a5be82eaea74dd352a99e45644386e7b56023a9cf148` / log `3076d52b4f83624ce72c1c260bcef7102c283c45ee5c783f74748e9d237c1e91`.
- Marker scan over the 3 new files for `//IL_|NoteDecompilerIssue|Method not found @|NotImplementedException|Cpp2ILInjected`: 0 matches each.

### Prior slice verification (168 refs, retained)

- Prior `slice_5`: 388 files / 168 refs, 17,031 errors / 282 files -> 16,945 errors / 259 files (-86 errors across 23 files, 0 regressions); log SHA-256 `4de21e4a66c6f5ee817a0bced6e9f2845daa4e7f0ef2069dbb436e7d72afbf96`; full details in manifest/evidence.

### IL / asset checks

- `C:\taming\tools\ilspycmd.cmd -il -t GambleRoulette <current Assembly-CSharp.dll>` reproduced the RVAs above (`<Roll>d__19::MoveNext` `0x1c3098` code 101; `<Fade>d__22::MoveNext` `0x1c2d80` code 626; `Awake` `0x603c0`; `Roll` `0x60430`; `SetNeedle` `0x60670`).
- `full_acs.il` ranges 456499-456699 (ExpFullPulse) and 379857-380394 (RoundedSprite) inspected against agent-14's evidence; no contradictions found.
- Scene hierarchy/serialized fields parsed from `Assets/Scenes/MassageRoom.unity`; localization keys read from `Assets/Resources/localization/MassageTexts.txt` lines 183-186; caller fields from `OptionButtons.cs` and `full_acs.il`.
- **Not run:** Unity 6000.0.85f1 editor compile/runtime test (PENDING). Roslyn compile is the only compiler evidence.

## Handoff / Next steps

1. Owner can lift all 26 overrides from `agent-37/help-tam02` (`taming/overrides/Assets/Scripts/Assembly-CSharp/`); paths and hashes are in `MANIFEST.agent-37.json` and `COMPILE_EVIDENCE.agent-37.json`. ExpFullPulse/RoundedSprite are identical to agent-14's `520a8da` deliveries, so either branch can supply them without conflict.
2. Native verification remains pending for hypothesis-labeled behavior (original `GameAssembly.dll` is absent on this RDP and fleet peers; source archive `tmpfiles.org` links expired):
   - `GambleRoulette.cs`: disassemble RVA `0x1c3098` (`<Roll>d__19::MoveNext`, state jump table and states 0..5); confirm `0x60670` (SetNeedle Vector2 constants), `0x603c0` (Awake Color copy), `0x1c2d80` (Fade loop). Then update the Roll hypotheses (RNG, yield ordering, easing, activation, color targets).
   - `Reception/UI/ExpFullPulse.cs`: disassemble `0xd71b8` (StartPulse), `0xd72bc` (StopPulse) to confirm `Color.white` and `new Color(minBrightness, minBrightness, minBrightness, 1f)`.
   - `RoundedSprite.cs`: disassemble `0xb6f08` (Create) and resolve helper `0x1804A2640` to confirm white color, ring combine formula, Sprite.Create Rect/pivot/border values.
3. Run Unity 6000.0.85f1 editor/project compile when a Linux Unity CI runner is available; record result in the tam02 integration report.
