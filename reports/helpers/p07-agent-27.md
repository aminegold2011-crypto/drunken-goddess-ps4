# p07 helper (agent-27) — U13 board count-up duration/play rate, B3 ShowGrowthScreenLeftOnly/retry text, U20 gauge static flow

## Summary

Helper slice on branch `agent-27/help-p07` (branched from `origin/main` at `6ed57ab`; originals fetched with `python bin\ps4-fetch.py ensure`).

- **U13 / `B_BOARD_DURATION`: resolved statically.** `GetAlcoholUpdateEffectDuration` implementation and CDO defaults (`0x144de95d0`, exec thunk `0x144d1e290`), UMG `GetEndTime` thunk (`0x143d50e00`), and the `WB_MainGame_Board_Score` Kismet algebra (`@747..@1560`, fallback `@1588`) are recovered and vector-tested. `GetEndTime(Change) = float32(30001 / 60000) = 0.5000166893005371` (bits `0x3f000118`), and `CountUpPlayRate = 1.0 / ((((double)duration / CountUpLength) / endTime))` with fallback `1.0` when `endTime <= 0 || CountUpLength <= 0 || duration <= 0`. Duration is `lerp(0.5f, 1.0f, clamp((count - 1) / 4, 0, 1))` at shipped CDO defaults.
- **B3 / `B_SHOW_GROWTH_LEFT`: resolved statically.** Parent and LeftOnly wrappers, ctors, class records, and vtables are identified; all 93 vtable qwords below slot `+0x2e8` are identical, while slot `+0x2e8` holds `0x144479830` (parent, `ret 0`) vs `0x144d872c0` (LeftOnly). LeftOnly vfunc `0x144d872c0` writes an empty `FText` into widget `+0x330` and sets `[widget+0x340] = 1`. `ResolveRetryButtonText` (exec `0x144d274e0`, helper `0x144e65ec0`) returns empty when `+0x340` is set, else empty/fallback when `+0x330` is empty, else override. Event scripts: 8 parent usages with override key `SYS_05BTN_END_020`; 2 LeftOnly usages (`EVENT_CHALLENGE_100`, `EVENT_END10`) with no retry text. `WB_GameOver` Show Choise UI sets `UseMoney=false`.
- **U20 / `B_AUDIO_ORDER`: static bytecode order recovered; live runtime audio remains PENDING.** Gauge tick finish branch clears timer, stops `ExpGauge_Loop` via `StopManagedSEOfOwner(ProgressBar)`, plays `ExpGauge_Stop`, and returns (`@1120 PopExecutionFlow`) without falling through to the `@1121` level-up check. Level-up issues `PlayAnimation(LevelUp, 0.5)` `@1523`, then `PlayManagedSE(LevelUp)` `@1608`, then `PlayManagedSE(LevelCountUp)` `@1714`. `SkipToEnd` (`@4088`) updates XP/level/text and, only when `SkipStartLevel != CurrentLevel` (`@3831/@3869`), broadcasts `OnLevelUp`, plays animation, then `PlayManagedSE(LevelUp)` `@3615` before `LevelCountUp` `@3508`; it does not clear the 0.05 s timer, stop `ExpGauge_Loop`, or broadcast `OnFinishUpdate`. The next tick takes the finish branch. Live mixer/output order and the timer-vs-button race remain runtime-PENDING.

All derived artifacts are deterministic and committed; no original game binaries/assets are committed and no owner/other-agent files were modified.

## Findings

### U13 — `BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration` and board count-up

Confirmed from shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (size 151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) and StateProbe metadata (SHA-256 `d6908c8d8b87a99ed33a0b785c214bdea15ae6f79874543a70da7cbfbe4132a2`):

- `GetAlcoholUpdateEffectDuration` UFunction record `0x147915170` (name pointer `0x1478e5500`), exec thunk `0x144d1e290`, implementation `0x144de95d0` (81 bytes).
- Implementation reads `range_min` at `+0x1fc`, `range_max` at `+0x200`, `duration_min` at `+0x1b8`, `duration_max` at `+0x1bc`. It computes `t = clamp((float)(count - range_min) / (float)(range_max - range_min), 0.0f, 1.0f)` (`CVTDQ2PS`, `DIVSS`, `MINSS` with `1.0f` constant at `0x146926338`, `MAXSS` with `0.0f`), then `lerp(duration_min, duration_max, t)` via `MULSS`/`ADDSS`.
- CDO constructor immediates (`0x144de810b`..`0x144de82ab`): `duration_min = 0.5f` (`0x3f000000` -> `+0x1b8`), `duration_max = 1.0f` (`0x3f800000` -> `+0x1bc`), `range_min = 1` (`+0x1fc`), `range_max = 5` (`+0x200`).
- UMG `GetEndTime` UFunction slot `0x14737c520` -> exec thunk `0x143d50e00` (141 bytes); `GetStartTime` slot `0x14737c530` -> exec thunk `0x143d51ce0` (141 bytes). They read `[widget+0x68]` (MovieScene), upper bound `(int32)([ms+0x1c8] >> 32)` / start `(int32)([ms+0x1c0] >> 32)`, `TickResolution` numerator `low32([ms+0x1d0]) = 60000`, denominator `high32([ms+0x1d0]) = 1`, and return `(float)((double)((int64)end * D) / (double)N)` (`movsxd`/`imul`/`cvtsi2sd`/`cvtdq2pd`/`divsd`/`cvtpd2ps`).
- `Change_INST` layout playback range is frames `0..30001` (end exclusive), TickResolution `60000/1`, DisplayRate `20/1`; DisplayRate is not used by `GetEndTime`.
- **Recovered formula (Kismet `@747..@1560`, fallback `@1588`):**
  - `CountUpLength = Abs(AlcoholCurrent - AlcoholPrevious)` (`@610..@720`).
  - `endTime = float32(GetEndTime(Change)) = 0.5000166893005371` (bits `0x3f000118`); `GetStartTime(Change) = 0.0`.
  - `duration = GetAlcoholUpdateEffectDuration(CountUpLength)`.
  - If `endTime > 0 && CountUpLength > 0 && duration > 0`: `CountUpPlayRate = 1.0 / (((double)duration / (double)CountUpLength) / (double)endTime)`; else `1.0`. `PlaybackSpeed = (float32)CountUpPlayRate` passed to `NewPlayAnimationProxyObject`.
  - `@1680` guards `CountUpLength > 0`; otherwise count-up is not called and fallback speed `1.0` stands.
- Shipped-default vectors (10 in `analysis/rev/p07_agent27_vectors.json`):

| CountUpLength | duration f32 | branch | PlaybackSpeed f32 | bits |
| --- | --- | --- | --- | --- |
| 0 | 0.5 | fallback 1.0 | 1.0 | `0x3f800000` |
| 1 | 0.5 | computed | 1.0000333786010742 | `0x3f800118` |
| 2 | 0.625 | computed | 1.6000534296035767 | `0x3fccce8d` |
| 3 | 0.75 | computed | 2.0000667572021484 | `0x40000118` |
| 4 | 0.875 | computed | 2.2857906818389893 | `0x40124a65` |
| 5 | 1.0 | computed | 2.5000834465026855 | `0x4020015e` |
| 6 | 1.0 | computed | 3.0001001358032227 | `0x404001a4` |
| 10 | 1.0 | computed | 5.000166893005371 | `0x40a0015e` |
| 35 | 1.0 | computed | 17.50058364868164 | `0x418c0132` |
| 100 | 1.0 | computed | 50.001670837402344 | `0x424801b6` |

Additional fallback/edge vectors: 4 fallback cases (`length=0`, `length=-1`, `endTime=0`, `duration=0`) and 7 duration-range edge cases (zero denominator -> `lerp` at `+inf`/`-inf` clamp ends, below/at/above range bounds), plus 3 SSE `MINSS/MAXSS` NaN/ordering checks.

### B3 — `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` and retry-button text

Confirmed from exe + repo event-command schema/decoded event scripts:

- Parent `BCS_ChobiCommand_ShowGrowthScreen`: registration wrapper `0x144ce1200`, class record `0x147889dd8`, class slot `0x148afc210`, ctor thunk `0x144ce18d0` -> ctor `0x144d86e30`, exec `0x144d86f30`, vtable `0x14788a288`, vtable `+0x2e8` -> `0x144479830` (`ret 0`, no-op).
- LeftOnly `BCS_ChobiCommand_ShowGrowthScreenLeftOnly`: registration wrapper `0x144ce17a0`, class record `0x147882330`, class slot `0x148afb910`, ctor thunk `0x144ce18e0` -> ctor `0x144d87290`, vtable `0x14788a5c8`, vtable `+0x2e8` -> `0x144d872c0`. Class size `0xb8`; own property count 0, super `BCS_ChobiCommand_ShowGrowthScreen`, total properties 5 (`RetryText`, `ActiveWidget`, `RequiredContextClass`, `ActiveInstance`, `TimerWorld`).
- Vtable comparison: 93 qwords below `+0x2e8` identical; only slot `+0x2e8` differs.
- LeftOnly vfunc `0x144d872c0` writes empty `FText` (TLS static `0x1488121d0`) into widget `+0x330` via helper `0x144e65f60`, then sets byte `[widget+0x340] = 1`.
- Parent exec `0x144d86f30` flow: resolve `WB_GameOver` widget and reject unless `BCS_GrowthScreenWidget`; store `ActiveWidget +0xa8`; `0x144e65f50(widget, 0)` sets `bLevelUpOnly +0x328 = 0`; `0x144e65f60(widget, &this+0x98)` copies command `RetryText` into `RetryButtonTextOverride +0x330`/flags `+0x338`; call `[vtable+0x2e8](this, widget)` (LeftOnly override at this call site, confirmed at `0x144d870eb`..); then show widget and finish.
- `BCS_GrowthScreenWidget::ResolveRetryButtonText` exec `0x144d274e0` -> helper `0x144e65ec0`:
  - If `byte [widget+0x340] != 0`: return static empty `FText` (`0x1488121d0`).
  - Else if `FText [widget+0x330]` is empty (`0x141205d30`): return fallback argument.
  - Else return `[widget+0x330]` override.
- Net effect: `ShowGrowthScreenLeftOnly` leaves the retry button label empty (override cleared and hide flag set), so `ResolveRetryButtonText` returns empty instead of `SYS_05BTN_TTL_000`; normal `ShowGrowthScreen` uses its `RetryText` override or fallback.
- Event-script usages (`analysis/gameplay/event_scripts_decoded.json`):
  - Parent (8): `EVENT_100/CS_EVENT_100_00`, `EVENT_END02/CS_EVENT_END02_00`, `EVENT_END03/CS_EVENT_END03_00`, `EVENT_END05/CS_EVENT_END05_00`, `EVENT_END06/CS_EVENT_END06_00`, `EVENT_END07/CS_EVENT_END07_01`, `EVENT_END08/CS_EVENT_END08_00`, `EVENT_END09/CS_EVENT_END09_00`; all have retry key `SYS_05BTN_END_020` in `DA_LocalizeTextData_UI`.
  - LeftOnly (2): `EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00` and `EVENT_END10/CS_EVENT_END10_00`; retry key `null`.
- `WB_GameOver` Show Choise UI (`@2771..@3095`) creates `WB_Choise`, sets `Text_Left = SYS_05BTN_END_000`, `Text_Right = ResolveRetryButtonText(SYS_05BTN_TTL_000)`, sets `UseMoney` with `EX_False` (`@3095`), binds left to Title / right to Retry, adds to player screen.

### U20 — `WB_GameOver_Gauge` / `WB_GameOver` static order (static only)

Confirmed bytecode indices (StateProbe metadata, `OCL`/Kismet statements):

- Function entry offsets: `Construct @15`, `Init @182`, `Start Update @271`, `Update @463`, `Update Next XP @1816`, `Update Text @2139`, `SkipToEnd @4088`.
- `Start Update`: bind `Update` `@271`; `K2_SetTimerDelegate(Update, 0.05, looping=true)` `@294`; `PlayManagedSE(ExpGauge_Loop, Name=ExpGaugeLoop, Owner=ProgressBar, Vol=1)` `@378`.
- Tick `Update` true branch: `InRange(CurrentLevel, 0, len(NeedTotalXPList)) && (CurrentXP != GetTotalXP())`; increments `CurrentXP` `@737`, `Update Text` `@838`, then reaches level-up check `@1121`.
- Tick finish (false) branch: guarded once (`HasBeenInitd`/`IsClosed`) `CallMulticastDelegate(OnFinishUpdate)` `@899`; `K2_ClearAndInvalidateTimerHandle` `@918`; `StopManagedSEOfOwner(ProgressBar)` `@968` (stops `ExpGauge_Loop`); `PlayManagedSE(ExpGauge_Stop, Name=None, Owner=NoObject, Vol=1)` `@1044`; `@1120 PopExecutionFlow` returns from `Update` and does **not** fall through to `@1121`.
- Level-up branch `@1121`: `CurrentXP == NeedTotalXPList[CurrentLevel]` and `InRange(CurrentLevel, 0, MaxPlayerLevel)`; `CurrentLevel += 1` `@1319`, `Update Next XP` `@1415`, `Update Text` `@1429`, `OnLevelUp(CurrentLevel-1, CurrentLevel)` multicast `@1486`, `PlayAnimation(LevelUp, start=0, loops=1, mode=0, speed=0.5)` `@1523`, `PlayManagedSE(LevelUp, Vol=1)` `@1608`, `PlayManagedSE(LevelCountUp, Vol=1)` `@1714`.
- `SkipToEnd` `@4088`: `SkipStartLevel = CurrentLevel`; `CurrentXP = GetTotalXP()` (`@3976..@4056`); `CurrentLevel = GetPlayerLevel()` (`@3696..@3776`); `Update Next XP` `@3803`; `Update Text` `@3817`; compare `SkipStartLevel != CurrentLevel` `@3831`, `@3869 PopExecutionFlowIfNot` returns early when equal (no `OnLevelUp`, animation, or level-up sounds). When different: `OnLevelUp @3879` -> `PlayAnimation(LevelUp, 0.5) @3916` -> `@3971 Jump @3585` -> `PlayManagedSE(LevelUp) @3615` -> `@3691 Jump @3478` -> `PlayManagedSE(LevelCountUp) @3508` -> `@3584 PopExecutionFlow`.
- `SkipToEnd` does not clear the 0.05 s timer, does not stop `ExpGauge_Loop`, and does not broadcast `OnFinishUpdate`. The next 0.05 s tick sees `CurrentXP == GetTotalXP()` and takes the finish branch (`OnFinishUpdate`, clear timer, stop `ExpGauge_Loop`, play `ExpGauge_Stop`).
- `WB_GameOver` flow: Construct `@2338` hides skip for challenge or initializes gauge/status-up, binds `OnFinishUpdate @905` / `OnLevelUp @969`, saves, resets/sets skip available `@1114`; `OnFinishUpdate @4367` disables skip then 0.2 s delay to `@1650 IsLevelUpOnly? NotifyGrowthFinished @1684 : Show Choise UI @1695`; `SkipGrowth` calls `WB_GameOver_Gauge.SkipToEnd(); SkipButton.SetSkipAvailable(false)`; Skip button `OnSkipRequested @4460` calls `SkipGrowth`.

### Discrepancies found against existing docs (not edited here)

- Owner draft `docs/gameplay/scoring_recovered.md` on `origin/agent-25/p07` (`ec3fbeb`) line 333 (U20 summary) says the skip path `@3478 plays LevelCountUp then LevelUp`; actual jump order is `@3615 LevelUp` -> `@3691 Jump @3478` -> `@3508 LevelCountUp`, i.e. **LevelUp then LevelCountUp**, matching the normal level-up branch order. Its U20 row also still lists `B_AUDIO_ORDER`; static order is now proven, live runtime order remains pending.
- `docs/gameplay/scoring.md` line 86 says the finish path "then reaches the same level-up check"; actual finish branch ends with `@1120 PopExecutionFlow` (returns from `Update`), so it skips `@1121`.
- `docs/gameplay/scoring.md` line 109 says Show Choise UI sets `UseMoney=true`; bytecode `@3095` sets `UseMoney` with `EX_False`, i.e. `false` (matching owner draft `scoring_recovered.md` line 341 on `origin/agent-25/p07`).
- `docs/gameplay/scoring.md` line 90 lists `LevelUp`/`LevelCountUp` SE "before returning" after the conditional `OnLevelUp`/`PlayAnimation`; bytecode `@3831/@3869 PopExecutionFlowIfNot` returns before those SEs when `SkipStartLevel == CurrentLevel`, so the SEs only play when the level changed.
- `docs/gameplay/scoring.md` lines 85-88 do not mention that `SkipToEnd` leaves the 0.05 s timer and `ExpGauge_Loop` running; the next tick plays `ExpGauge_Stop` while `LevelUp`/`LevelCountUp` may still sound.

## Changes

New files only (no existing files modified):

- `tools/rev/p07_agent27_probe.py` — deterministic stdlib verifier (`PROBE_VERSION = 1.1.0`, 88,483 bytes, SHA-256 `6023312b5a34e56f12d2508697cf0fad9aee1cb34db826f0bba53d39ffab29b2`): PE parsing of the shipping exe (full-body anchors, CDO immediates, property descriptor blocks, registration records, UFunction records/slots, vtable diff), repo-artifact checks (`analysis/gameplay/scoring.json`, layout JSON, event schema, decoded event scripts), pure float32/SSE models, StateProbe metadata checks (`--state-json`), emits verify JSON and vectors JSON. Supports `--skip-exe`.
- `tests/rev/test_p07_agent27.py` — 26 unit tests (26,784 bytes, SHA-256 `412494c7d1f559492839a938c061ae55e58233adc49e22bf338c482d6d0b27c4`) covering U13 float32/SSE model and shipped vectors, B3 resolver truth table/usages, U20 static flow/vector ordering, committed verify/vectors structure (including the `GetAlcoholUpdateEffectDuration` UFunction record and `GetEndTime`/`GetStartTime` slots), and deterministic `--skip-exe` CLI run.
- `analysis/rev/p07_agent27_verify.json` — verify artifact generated against the original exe + StateProbe metadata (`probe_version 1.1.0`, 103,744 bytes, SHA-256 `c39236157cf0191b503c9d614a1d69a676030d4de2fd65342bd7146354eaf9d9`).
- `analysis/rev/p07_agent27_vectors.json` — deterministic vectors (12,678 bytes, SHA-256 `9918a2108c9d6d6e9f7b2647668b65293446a756320d0043a84006cae5caa191`).
- `reports/helpers/p07-agent-27.md` — this report.

## Verification

Environment: Windows, Python 3.12.10; shipping exe verified SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (size 151,393,064) and original cache fetched via `python bin\ps4-fetch.py ensure`.

1. StateProbe metadata (git-ignored Release binary from `tools/gameplay/state_probe`):
   ```powershell
   .\tools\gameplay\state_probe\bin\Release\net10.0\StateProbe.exe --out %TEMP%\p07_a27_verify_assets.json --assets "Bacchus/Art/UI/MainGame/Board/WB_MainGame_Board_Score.uasset;Bacchus/Art/UI/GameOver/WB_GameOver_Gauge.uasset;Bacchus/Art/UI/GameOver/WB_GameOver.uasset"
   ```
   Output `%TEMP%\p07_a27_verify_assets.json`: 488,093 bytes, SHA-256 `d6908c8d8b87a99ed33a0b785c214bdea15ae6f79874543a70da7cbfbe4132a2`; 3 assets loaded, 0 asset errors (Board 42 exports/10 functions, Gauge 62/11, GameOver 62/15).
2. Full probe run from `repo`:
   ```powershell
   python tools\rev\p07_agent27_probe.py --state-json C:\Users\RDP\AppData\Local\Temp\p07_a27_verify_assets.json --emit-verify analysis\rev\p07_agent27_verify.json --emit-vectors analysis\rev\p07_agent27_vectors.json
   ```
   Output: `all_checks_passed=True failures=0`, `exe_checked=True state_checked=True`, `B3 usages parent=8 left_only=2`, wrote verify 103,744 bytes and vectors 12,678 bytes.
   - Exe checks: 33/33 anchors ok, 8/8 property blocks ok, 3/3 registration records ok, 1/1 UFunction record + 2/2 UFunction table slots ok, vtable diff ok (93 qwords compared, slot `+0x2e8`), CDO immediates 0.5/1.0/1/5.
   - StateProbe checks: Board Kismet 26/26 checks passed (98 statements), Gauge 29/29 (134 statements), GameOver 27/27 (149 statements), 13/13 function entry checks, `SkipGrowth` tokens `["SkipToEnd","SetSkipAvailable"]`.
3. Deterministic no-exe run:
   ```powershell
   python tools\rev\p07_agent27_probe.py --skip-exe --emit-verify "$env:TEMP\p07_a27_skipex\verify.json" --emit-vectors "$env:TEMP\p07_a27_skipex\vectors.json"
   ```
   Output: `all_checks_passed=True failures=0`, `exe_checked=False state_checked=False`; emitted vectors SHA-256 identical to committed vectors (`9918a210...caa191`).
4. Unit tests:
   ```powershell
   python -m unittest tests.rev.test_p07_agent27 -v
   ```
   Output: `Ran 26 tests in 0.128s` / `OK` (all 26 passed, including `test_probe_skip_exe_passes_and_is_deterministic` and `test_verify_ufunction_records_and_table`).

## Handoff / Next steps

- Owner agent-25 can fold these static findings into `docs/gameplay/scoring_recovered.md` / `analysis/gameplay/scoring_recovered.json`: U13 and B3 are resolved statically (remove `B_BOARD_DURATION`, `B_SHOW_GROWTH_LEFT`), correct the U20 skip-path SE order to `LevelUp` then `LevelCountUp`, and record the U20 finish-branch early return.
- Remaining explicit blockers (runtime-PENDING, not claimed as verified here):
  - U20 live audio/mixer ordering (normal finish `LevelUp`/`LevelCountUp` overlap with `ExpGauge_Stop`; `SkipToEnd` overlap) — requires runtime capture (agent-24 slice).
  - Whether the next 0.05 s tick after `SkipToEnd` always runs before SkipButton becomes unavailable/app teardown — runtime-PENDING.
  - `FBoolProperty` offset metadata encoding (`+0x30` qword `0x3b000010001`) is not decoded; `bLevelUpOnly +0x328` and `bHideRetryButton +0x340` offsets are proven from code reads/writes, not metadata.
- Rerun reproduction: full probe command above (needs `C:\dgps4-cache\original` and `--state-json` generated by the StateProbe command); CI-safe checks: `python -m unittest tests.rev.test_p07_agent27 -v`.
