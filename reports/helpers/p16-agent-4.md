# p16-agent-4 — Result-UI verification oracle, vectors, and static audit (HELPER)

## Summary

Agent-4 helper slice for board task `p16` (owner agent-60), assigned to independent **result-UI verification/audit only**. Delivered five new files on branch `agent-4/help-p16` (base `0b1f537`, no edits to `src/gameplay/*`, `src/scoring_ui/*`, existing tests, or other agents' files):

- `tools/gameplay/p16_agent4_result_ui_oracle.py` — pure-stdlib independent oracle for the recovered result-UI slice (p07 H8/U09, H9/U10, U12, U13, U16, U18, H4/U04 and WB_GameOver→WB_Choise contracts), emitted as **145 vectors** in `analysis/gameplay/p16_agent4_result_ui_vectors.json`.
- `tools/gameplay/p16_agent4_static_audit.py` — pure-stdlib raw-PE/layout/dossier audit against the original shipping exe, 5 extracted layout JSONs and `analysis/gameplay/scoring_recovered.json`; **372/372 checks pass**.
- `tests/gameplay/test_p16_agent4_result_ui_audit.py` — 20 unittest cases covering the oracle state machines, known deviations, static audit, layout contracts and vector metadata; **20/20 OK**.
- `tools/gameplay/p16_agent4_a48_crosscheck.cpp` — standalone C++17 crosscheck harness (added in the follow-up commit) that compiles against agent-48's `recovered_result_composition.cpp`, compares all 145 vectors exactly and runs extra NaN/rate/geometry probes; results in Findings 5.
- This report.

Independent checks against the owner's `origin/agent-60/p16` (at `8d90785` for the C++ crosscheck; agent-5 merge `12b9764` only adds `p16_agent5_*` files + CMake hook and does not touch the scoring runtime) found **two concrete defects in p07 / agent-36's recovered runtime** that the 408-vector suite does not catch:

1. **LP level-parameter descriptor fallback VA is wrong** in `tools/gameplay/p07_scoring_model.py` line 135 (`0x14793CAE0`) and propagated into `src/gameplay/scoring_recovered_data.inc` (`fallback_va: 5495835360`). The exe descriptor table entry is `0x14793CAF0` (`5495835376`). Affects metadata fields only (8 paths across 6 p07 vectors); the fallback string itself is correct.
2. **`OverkillWidgetState::tick` reshapes native SSE math** (p07 `OverkillWidgetState.tick`, ported verbatim to `src/gameplay/scoring_recovered.cpp:1735,1744-1746`): slide `x` and fade `opacity` use algebraically equivalent float32 forms that differ by 1 ULP from the native `mulss`/`subss` order; fade `x`/`y` are rounded to float32 instead of the native double-precision `subsd`/`mulsd`/`addsd` path; `clamp01(NaN)` returns NaN whereas SSE `MINSS(NaN,1.0)` returns `1.0`, so `tick(NaN)` does not complete/clear state. Concrete values and disassembly are below.

The owner's U16 integration (`ChoiceDialogModel.use_money=false`, `hide_retry_button`, `retry_text_resolved=true`, `recovered::resolve_retry_button_text`, `GrowthTransitionInput.hide_retry_button`, `SessionPolicies.retry_text_hidden`, G10 `GetRetryOpenLevelOptions` default) was reviewed read-only against the recovered logic and is consistent, with the session-level G10 policy limited to the `challenge_choice_only`/default branches (the recovered continue/blocked save flags are not exposed by `SessionContext`).

**Agent-48 `recovered_result_composition` cross-check (follow-up after branch push, confirmed):** agent-48 pushed `agent-48/help-p16` at `ed9a4ca`; its own CMake/Ninja build and `ctest -R scoring_ui` pass (2/2), but the committed test suite only checks p07 dyadic vectors with `DG_CHECK_NEAR(..., 1e-9)`. Compiling `tools/gameplay/p16_agent4_a48_crosscheck.cpp` against that worktree and comparing all 145 oracle vectors with exact equality gives **`SUMMARY total=145 pass=120 fail=4 skip=21`**. Three failures are the same **native Overkill SSE/double/NaN defects** already found in p07/agent-36 (`P16A4_H9_017`, `H9_018`, `H9_019`; plus NaN-`dt` probes that leave NaN state instead of completing/clearing). The fourth, `P16A4_U13_005_simple_ratio_board_rate`, is a 1-ULP float32-vs-double mismatch (`2.0000000000000004` vs `2`; lower confidence because the oracle models UE Blueprint float32 ops while exact board-score bytecode precision was not re-disassembled). Two initial mismatches were **oracle representation issues, not agent-48 defects**, and were fixed in the oracle/vectors: `P16A4_H9_001` now uses native float32 defaults (`0.15f`/`0.2f` bits `0x3e19999a`/`0x3e4ccccd`), and `P16A4_U16_802` now uses the literal slash-group key from p07; both pass against `ed9a4ca`. The 21 skips are APIs outside agent-48's module (owned by agent-36/others). Agent-7/agent-48 fixes are still pending: the Overkill defect remains a blocker to calling agent-48's result-UI adapter native-exact.

## Findings

### 1. Verified original-exe and layout evidence (confirmed)

Tool versions used: Python 3.12.10; g++ 14.2.0 (MinGW-w64 x86_64-posix-seh) for a throwaway out-of-repo crosscheck harness; capstone 5.0.7 installed locally only to independently inspect SSE instruction order. Committed scripts use **Python stdlib only** (no capstone/runtime exe dependency).

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size `151393064`, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`, 8 PE sections.

Static audit confirms 33 function `entry16` fingerprints match p07's list, including:

| Function | VA | Entry bytes (16) |
|---|---|---|
| `BCS_OverkillBonusWidget` ctor | `0x144D0F480` | `40534883ec20488b194885db0f84db00` |
| `BCS_OverkillBonusWidget::OnPaint` | `0x144E75A80` | `405556574156488dac2478ffffff4881` |
| `BCS_OverkillBonusWidget::Tick` | `0x144E76130` | `40534883ec500f29742440488bd90f29` |
| `ShowStart` | `0x144E762C0` | `40534883ec300f57c966c781a0040000` |
| `Hide` | `0x144E76320` | `40534883ec20488bd966c781a0040000` |
| `SetText` | `0x144E76380` | `48895c2410574883ec30488b99800400` |
| `ShowOverkillBonus` | `0x144D8A290` | `405356574883ec70488bf933f633c9e8` |
| `HideOverkillBonus` | `0x144D8A200` | `40534883ec20488bd933c9e830fff7ff` |
| `GetExcessAlcohol` | `0x144DAA4D0` | `8b912401000033c02b912c01000085d2` |
| `IsFamOverkill` | `0x144DF26B0` | `48895c24084889742410574883ec2048` |
| `CalcDrinkDeckBonus` | `0x144DECDE0` | `4c8bdc55498d6b884881ec7001000048` |
| `MakeSignedNumberText` | `0x144E57270` | `48895c240848896c2410565741564881` |
| `MakeSignedNumberTextWrapper` | `0x144D24680` | (entry16 checked by static audit) |
| `ResolveRetryButtonText` | `0x144E65EC0` | `48895c24084889742410574883ec2080` |
| `SetupChallengeGameOver` | `0x144E65FD0` | (checked) |
| `GetRetryOpenLevelOptions` | `0x144E65A70` | (checked) |
| `ChallengeCheck` | `0x144E0C370` | (checked) |
| `IsLevelUpOnly` | `0x144D23AA0` | (checked) |
| `SetLevelUpOnly` | `0x144E65F50` | `889128030000c3...` (checked) |
| `NotifyGrowthFinished` | `0x144E65E80` | (checked) |
| `ApplyGameOverGrowth` | `0x144E05CE0` | (checked) |
| `GetLevelParams` | `0x144E0B060` | (checked) |
| `GetLevelUpParamDiff` | `0x144E0B1C0` | (checked) |
| `MakeLevelParamsFromRow` | `0x144E03BD0` | (checked) |
| `MakeLevelUpParamDiff_raw` | `0x144E03C10` | (checked) |
| `MakeLevelUpParamDiff` | `0x144E03BF0` | (checked) |
| `AddCoinHelper` | `0x144E12820` | (checked) |
| `AddCoin_wrapper` | `0x144E12810` | `41b001e908000000cccccccccccccccc` |
| `AddCoin_thunk` | `0x144D1B310` | (checked) |
| `SetCoin_thunk` | `0x144D28010` | (checked) |
| `CalcVictoryCoinReward` | `0x144DED2B0` | (checked) |
| `ShowLevelUp` | `0x144D890B0` | (checked) |
| `ShowGrowthScreen` | `0x144D86F30` | (checked) |

Overkill widget ctor (`0x144D0F480`): `0x144D0F49D` loads vtable `0x147917ac0` (`vtable[0]=0x144D17000`); ctor immediates decode to `SlideInDuration=0.15f` (`0x3e19999a` @ +0x470), `SlideInOffsetX=-120.0f` (`0xc2f00000` @ +0x474), `FadeOutDuration=0.2f` (`0x3e4ccccd` @ +0x478), `BandPosition=(24,200)` @ +0x450/+0x458, `BandSize=(300,40)` @ +0x460, `+0x468=40`, word `+0x4a0=0`, `+0x480=0`, `+0x488=0`, `+0x48c=0`, `+0x490..+0x49f=0`.

- `ShowStart` (`0x144E762C0`): word `[+0x4a0]=1`, elapsed `[+0x488]=0`, `SetRenderOpacity`, translation from `SlideInOffsetX` (double).
- `Hide` (`0x144E76320`): word `[+0x4a0]=0x100`, elapsed=0, saves `GetRenderOpacity`→+0x48c and `GetRenderTransform`→+0x490; `0x144E76354 comiss xmm1(0.0),[rbx+0x478]; 0x144E76365 jb return` — true for fade>0 **and unordered NaN**, so only ordered `fade <= 0.0` calls remove (`[rax+0x2c0]`) and clears byte +0x4a1.
- `SetText` (`0x144E76380`): if `[rcx+0x480]` (BonusText) is null, returns; else calls vtable `+0x350`.
- `OnPaint` (`0x144E75A80`): if root `[rsi+0x2c0]` `+0x30` is non-null jumps to `0x144E7609B` (`OverkillText`); otherwise builds native children from strings at `0x14793F550` `OverkillRoot`, `0x14793F570` `OverkillBand`, `0x14793F590` `OverkillBackground`, `0x14793F5B8` `OverkillText`. Extracted `WB_OverkillBonus` tree being empty is by design (`b_class_requires_native_tick=true`, `widget_tree_is_empty=true`).
- `MakeSignedNumberText` (`0x144E57270`): `movsxd rbp,edx` (int32 value), `movzx ebx,r8b` (leading-space flag), abs via neg/test/cmovns, FText `AsNumber` `0x1411F23C0`; `" "` `0x146922A20` vs `""` `0x146925788`; `"+"` `0x1469372B8` vs `"-"` `0x1469372B0`; format `"{0}{1}{2}"` `0x147120488`; concat calls `0x1411E5AD0`, `0x14129E710`. Outputs `+0`, `+ 0`, `+28`, `+ 28`, `-28`, `- 28`, INT_MIN `-2147483648`.

Level-parameter descriptor table @ `0x14793C9E0` (0x60 bytes, exact bytes):

```
40ca934701000000 50ca934701000000 10000000 00000000
78ca934701000000 90ca934701000000 14000000 00000000
b8ca934701000000 c8ca934701000000 18000000 00000000
f0ca934701000000 08cb934701000000 1c000000 00000000
```

Entries `(fallback_va, key_va, row_offset, pad)`:
1. `(0x14793CA40, 0x14793CA50, 0x10, 0)` `酔い度上限` / `SYS_05BTN_MNU_020`
2. `(0x14793CA78, 0x14793CA90, 0x14, 0)` `初期トリック使用可能数` / `SYS_05BTN_MNU_022`
3. `(0x14793CAB8, 0x14793CAC8, 0x18, 0)` `手札上限` / `SYS_05BTN_MNU_023`
4. `(0x14793CAF0, 0x14793CB08, 0x1C, 0)` `残機（ロウソクの数）` / `SYS_05BTN_MNU_021`

Layouts verified by static audit (99 checks, 0 failed):

- `WB_OverkillBonus`: 3 exports / 0 widgets / 0 texts / 0 anims / 2 asset refs / 0 issues; hierarchy `WB_OverkillBonus_C/BCS_OverkillBonusWidget/UserWidget/Widget/Visual/Object`; CDO `BandPosition [36,290]`, `BandSize [430,34]`, `BandBrush.ImageSize [430,34]`, texture `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi`, `Font_Heading` 20.0, text key `SYS_05BTN_ING_070`; no script tick/paint; extracted root null.
- `WB_MainGame_DrinkDeckBonus`: 23 widgets / 2 texts / 2 anims; names include `CanvasPanel_54`..`HelpButton`; `Text_Heading` key `SYS_05BTN_ING_010`; `TextBlock_CoinBonus` CDO `+28` key `396FFAF6495AB0CD11CEBD8431B0F68F`; Basic/Special/SameAlcohol text null; `FadeIn_INST` 0..12001, `FadeOut_INST` 0..18001 bind `Overlay_85`, 20/1.
- `WB_GameOver`: 7 widgets / 0 texts / 2 anims; names `CanvasPanel_19`, `BK`, `Frame`, `VerticalBox_67`, `WB_GameOver_Gauge`, `VerticalBox_StatusUpRoot`, `SkipButton`; hierarchy root `WB_GameOver_C/BCS_GrowthScreenWidget/...`; `FadeIn` 0..30000 binds Frame/BK, `FadeOut` 0..30001 binds VerticalBox_67/Frame, 20/1.
- `WB_Coin`: 6 widgets / 2 texts / 4 anims; `Money_text` `100` key `2FB36DF1432A8728691336B80C5346CB`; `Money_text_ChangeValue` `+50` key `3CE1EDF3438A536672F9D08D9F67EB29` with visibility Collapsed; `In_INST` 0..39001 binds root `WB_Coin_C_12`, `Out_INST` 0..300001 has no bindings, `Update_INST` 0..9001 binds `Money_text`, `ShowChangeValue_INST` 0..60001 binds `Overlay_0`+`Money_text_ChangeValue`; all 20/1.
- `WB_MainGame_Board_Score`: 6 widgets / 4 texts / 2 anims; `Overlay_Score`, `VerticalBox`, `TextBlock_Name`, `TextBlock_Score`, `Image_135`, `TextBlock_MAX`; CDO texts `FAM`/`47`/`50`/`FAM`; `Change_INST` and `Change_OLD_INST` both 0..30001 bind `TextBlock_Score`, 20/1.

`analysis/gameplay/scoring_recovered.json` audit (89 checks, 0 failed): schema `dgps4.p07.scoring-recovered.v1`, task `p07`, exe size/SHA match actual exe, image base `0x140000000`, all 5 `data_sources_sha256` hashes match the actual files, 30 items (15 resolved, 15 partial, 17 blockers), 408 vectors; H8/U09 resolved high; H9/U10 partial medium-high (`B_OVERKILL_RUNTIME`); U12 partial medium-high (`B_COIN_END_SEMANTIC`); U13 partial medium (`B_BOARD_DURATION`); U16 partial high (`B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`); U18 partial high (`B_SIGNED_ASNUMBER`).

Recovered formula/contract checks (oracle + tests):

- U09 `CalcDrinkDeckBonus`: base=sum component alcohol, special=5×special count; base=max(0,base); multiplier by max component multiplicity 2→`trunc(double(base)*1.5)` with invalid multiplier fallback 1.0, 3→`base*2`, else base; final floor(clamp)[0,INT_MAX]; e.g. pair of 3s → 9 (`+9`), triple specials → 30, quad 3s → 24.
- H9 `GetExcessAlcohol`: `alcohol - alcohol_max` (int32 wrap) then `cmovg` style zero when non-positive; `IsFamOverkill`: excess ≥ `max(1, rule margin @0xec)` and low byte of player status `+0x120` == 0.
- H9/U10 `plan_show_overkill_bonus`: absent → create+show+restart slide+set text; exists & fade-active → restart slide+set text; exists idle → set text only.
- U12 `WB_Coin`: step `max(1,(abs(goal-current)+24)/25)`, tick clamps goal to `[current-step,current+step]`, `IsLose = current > goal`, timer 0.02s, gain label `+{value}` (FName `0BB4363546FB9AD37A0EE494BCE17DB3`), End animation `(0,1,1) PingPong 2.0` (visual intent `B_COIN_END_SEMANTIC` remains static-only). `Out_INST` exists unreferenced.
- U13 `WB_MainGame_Board_Score` play rate: `CountUpLength * EndTime / Duration`, modelled in float32 (UMG `PlayRate` is float; exact `WB_MainGame_Board_Score` bytecode precision is an unverified assumption of this oracle), fallback `1.0` when `Duration <= 0`; `Change_INST`/`Change_OLD_INST` both bind `TextBlock_Score`, range 0..30001, 20/1; `B_BOARD_DURATION` remains because `Duration` source (`MainGameRule.AlcoholUpdateEffectDuration`) is un-serialized.
- U16: `ResolveRetryButtonText` hide→`""`, non-empty override→override, else default; `IsLevelUpOnly` tests low byte of `+0x328`; `SetLevelUpOnly` preserves upper bits and writes low byte 0/1; `ChallengeCheck` false for demo or missing subsystem, else byte `+0x3f0 == 1`; `GetRetryOpenLevelOptions` returns `From=NewGame?` (no GI/subsystem), `""` (challenge), `From=Continue?` (continue byte `+0x1b7`), `""` (`+0x1d4` or `+0x1b5`), else `From=NewGame?`; `NotifyGrowthFinished` invokes non-null delegates once and clears delegate/array, no-op when already notified; `ApplyGameOverGrowth` copies/reset/no-widget branches and sets `0x41c`, status `+0x2c=128`, `+0x30=-1`.
- WB_GameOver→WB_Choise contract: left key `SYS_05BTN_END_000`, right key `SYS_05BTN_TTL_000` through `ResolveRetryButtonText`, **`UseMoney=false`**, coin gating only disables when `GetCoin() < UseMoneyCount` with no deduction; OnPressedLeftFast→Title, OnPressedRightFast→Retry; `IsLevelUpOnly` skips growth notification.

### 2. Defect A — LP level-parameter descriptor fallback VA typed wrong in p07 and agent-36 data (confirmed)

- Exe table @ `0x14793C9E0` entry 4 (offset `0x48`): fallback pointer bytes `f0 ca 93 47 01 00 00 00` = **`0x14793CAF0` = 5495835376**, UTF-16 string `残機（ロウソクの数）`. The key pointer is `0x14793CB08` (`SYS_05BTN_MNU_021`).
- `0x14793CAE0` (`5495835360`) is an interior pointer 0x18 bytes into the string `SYS_05BTN_MNU_023` (`0x14793CAC8`), decoding as `"U_023"`.
- `tools/gameplay/p07_scoring_model.py` lines 133–135 say the fourth fallback pointer is `0x14793cae0` and override `LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"] = 0x14793CAE0` (its own template initially wrote `0x14793CAC8 + 0x20 = 0x14793CAE8`, also wrong).
- Agent-36's generated `src/gameplay/scoring_recovered_data.inc:26` (`kLevelParamDescriptorsJson`) inherited `"fallback_va":5495835360` for the `LP` descriptor; `src/gameplay/scoring_recovered.cpp:723` emits it as `parameter_name_va`.
- Committed p07 vectors encode the same wrong number: **8 paths across 6 vectors** (`H4_U04_001`, `_002`, `_003`, `_004`, `_006`, `_007` — the last has 3 paths: `/descriptors[3]/fallback_va`, `/row1_params[3]/parameter_name_va`, `/row1_to_row3_diff[2]/parameter_name_va`).
- Impact: metadata only in current consumers (`parameter_name` uses the correct `fallback` string; no pointer dereference in C++ host model), but the wrong VA would point at the middle of an unrelated localization key for any engine/tool consumer and makes the p07 vectors an unfaithful oracle. My oracle uses `0x14793CAF0` (5495835376) and freezes the 8 mismatches as known deviations so they cannot hide new regressions.
- Suggested fix: p07 lines 133–135 → `0x14793CAF0`; regenerate `scoring_recovered_data.inc` and p07 `scoring_vectors.json` (and any p07 docs citing `0x14793cae0`).

### 3. Defect B — Overkill `Tick` SSE ordering / precision / NaN clamp mismatch in p07 and agent-36 C++ (confirmed)

Native `BCS_OverkillBonusWidget::Tick` `0x144E76130` instruction order (independent capstone disassembly):

- Slide branch (`0x144E76229`): `addss xmm7,[rbx+0x488]`; `movss [rbx+0x488],xmm7`; load `slide_duration` `[+0x470]`, `comiss xmm0,xmm1(0); jbe 0x144E7625F` (meanwhile xmm6=1.0); if >0: `divss xmm7,xmm0`, `minss xmm7,xmm6`, `maxss xmm7,xmm1`; else `movaps xmm7,xmm6` (alpha=1.0). Then `0x144E7626D movss xmm1,[rbx+0x474]` (offset); `0x144E7627A movaps xmm0,xmm1`; **`0x144E76280 mulss xmm0,xmm7`; `0x144E76284 subss xmm1,xmm0`**; `0x144E76288 cvtps2pd xmm0,xmm1`; store translation (x, 0.0). Complete if `comiss xmm7,xmm6; jb` else clear byte `[+0x4a0]` at `0x144E762A4`.
- Fade branch (`0x144E76158`): `addss`; store elapsed; load fade duration `[+0x478]`; `0x144E7617B divss xmm7,[rbx+0x478]`; `0x144E76183 movss xmm1,[rbx+0x48c]` (savedOpacity); **`0x144E7618B minss xmm7,[1.0]`; `0x144E76193 maxss xmm7,xmm0(0)`**; `movaps xmm0,xmm1`; **`0x144E7619A mulss xmm0,xmm7`; `0x144E7619E subss xmm1,xmm0`** → opacity. Translation: `0x144E761BF movss xmm0,[rbx+0x474]` (offset), `0x144E761CA cvtps2pd xmm0,xmm0`, `0x144E761CD cvtss2sd xmm2,xmm7`, **`0x144E761D1 subsd xmm0,xmm1(savedX)`; `0x144E761D5 mulsd xmm0,xmm2`; `0x144E761D9 addsd xmm0,xmm1`**; Y: `movaps xmm0,xmm3(savedY)`, `mulsd xmm0,xmm2`, `subsd xmm3,xmm0`. Complete if `comiss xmm7,[1.0]; jb` else clear byte `[+0x4a1]` (`0x144E7620C`) and call remove `[rax+0x2c0]` (`0x144E76222`).

Agent-36 C++ (ported from p07's `OverkillWidgetState.tick`) differs at `src/gameplay/scoring_recovered.cpp`:

- line 1735: `x = f32(slide_offset_x * f32(1.0 - alpha));` (p07 identical shape) instead of `f32(slide_offset_x - f32(slide_offset_x * alpha))`.
- line 1744: `opacity = f32(saved_opacity * f32(1.0 - progress));` instead of `f32(saved_opacity - f32(saved_opacity * progress))`.
- lines 1745–1746: `x = f32(f32(f32(slide_offset_x - saved_x) * progress) + saved_x);` and `y = f32(saved_y * f32(1.0 - progress));` instead of double-precision interpolation (`cvtps2pd`/`cvtss2sd` then `subsd`/`mulsd`/`addsd`).
- line 139 `double clamp01(double v)` returns `v` for NaN; native `MINSS` with NaN returns its second operand (`1.0`), then `MAXSS(1.0, 0.0)` stays `1.0`. So a NaN `dt` should complete the slide/fade branch, not produce NaN state.

Observed divergences (oracle matching exe disassembly vs agent-36 C++ at `origin/agent-60/p16` `8d90785`; p07 vectors match agent-36 because p07's committed vectors only use dyadic dt values):

| Case | Native SSE / oracle | p07 + agent-36 runtime |
|---|---|---|
| Slide tick `dt=0.1` (alpha=0.6666667) | `translation_x = -40.00000762939453` | `-40.000003814697266` (1 float32 ULP; p07 `H9_U10_101`) |
| Slide complete then hide, fade tick `dt=0.07` | `translation_x = -41.99999928474426`; opacity `0.6499999761581421` | `translation_x = -42`; opacity `0.6499999761581421` |
| Show→tick `0.05`→hide→tick `0.07` | opacity `0.21666665375232697`, `translation_x = -93.99999976158142` | opacity `0.21666663885116577` (1 ULP), `translation_x = -94` |
| `show_start` then tick `NA` (NaN dt) | opacity `1.0`, x `0.0`, slide cleared, state_word `0` | opacity `nan`, x `nan`, slide_active `true`, state_word `1` |
| show→tick 0.2→hide then tick `NaN` | opacity `0.0`, x `-120.0`, removed `true`, state_word `0` | opacity `nan`, x `nan`, removed `false`, state_word `256` |

The oracle emits vectors `P16A4_H9_017_overkill_sequence_slide_0_1_sse_x`, `P16A4_H9_018_overkill_sequence_fade_non_dyadic_zero_saved`, `P16A4_H9_019_overkill_sequence_fade_non_dyadic_from_slide` covering the three finite-value cases. All three differ from agent-36 runtime; p07's existing `H9_U10_101` is the same 1-ULP slide case. The 408-vector pass therefore does not establish SSE-exact overkill geometry.

Suggested fix for p07 + agent-36: implement the literal instruction order with `f32` around each SSE op and double-precision fade interpolation; implement clamp as `MINSS`/`MAXSS` semantics for NaN (e.g. if `!(v <= 1.0)` → `1.0`, then `if (v < 0.0) v=0.0`; note NaN already mapped to 1.0); add the three non-dyadic vectors and NaN-dt tests (H9_015/H9_016 NaN-duration vectors currently match agent-36).

### 4. Cross-check of agent-36 C++ runtime and owner U16 integration (read-only)

Method: `git worktree add --detach <temp> origin/agent-60/p16` (`8d90785`), compiled a throwaway harness in `C:\Users\RDP\AppData\Local\Temp\opencode\p16_a4_cross` with:

```
g++ -std=c++17 -O2 -I src src/gameplay/data/json.cpp src/gameplay/scoring_recovered.cpp \
    src/gameplay/scoring_vector_runner.cpp p16_a4_harness.cpp -o p16_a4_harness.exe
```

The harness reads a JSON array of `{runner, inputs}` and calls `dg::gameplay::scoring::recovered::run_scoring_vector`, printing outputs; my oracle's `_diff_json` compared them to expected vectors. No source edits were made to agent-36/owner files.

Results on my 145-vector set:

- 131 vectors use runners implemented by agent-36's adapter; **122/131 exact**, **9 differ**:
  - 6 H4 vectors (8 metadata paths, Defect A): `P16A4_H4_001_level_descriptors` (3 paths), `H4_002`, `H4_003`, `H4_004`, `H4_005`, `H4_007`.
  - 3 H9 vectors (8 float paths, Defect B): `H9_017`, `H9_018`, `H9_019`.
- 14 vectors use result-UI contract/metadata runners not present in agent-36's adapter (`overkill_constructor_contract`, `wb_coin_is_lose` ×3, `wb_coin_runtime_metadata`, `board_count_up_play_rate` ×5, `board_play_rate_contract`, `game_over_choice_contract`, `deck_bonus_display_contract`, `result_flow_contract`); these are verified by my oracle/static audit only.
- Extra ad-hoc probes: the 2 NaN-dt probes differ as shown; negative dt, zero/negative/NaN durations and `NaN` duration vectors `H9_015`/`H9_016` match agent-36.
- Everything else — deck bonus, excess/overkill predicate, signed number text, coin step/tick, retry text resolution, level-up flag, challenge check, retry options, growth helpers — matched exactly on all overlapping vectors.

Owner integration review (`git diff 0b1f537..origin/agent-60/p16 -- src/gameplay/scoring.h src/gameplay/scoring.cpp src/gameplay/main_game_session.*`):

- `ChoiceDialogModel.use_money=false`; `hide_retry_button` added; `build_choice_dialog` uses `recovered::resolve_retry_button_text` with hide→empty, non-empty override→override, else `SYS_05BTN_TTL_000`; hook override still takes precedence but hide clears text; `retry_text_resolved=true`; `ChoiceDialogBuilt` event emitted with `use_money=0` and retry-text event when override/hook/hide present.
- `GrowthTransitionInput.hide_retry_button` is wired into `simulate_growth_transition` → `build_choice_dialog`; `SessionPolicies.retry_text_hidden` is wired from `main_game_session.cpp` into session growth-transition input.
- G10 `retry_open_level_options` default now returns `""` when `ctx.challenge_choice_only` else `"From=NewGame?"`, matching the recovered challenge/default branches; the recovered `continue_flag_1b7` → `From=Continue?` and `+0x1d4`/`+0x1b5` → `""` branches are not represented in `SessionContext` and remain a host-policy scope limit (not silently claimed as covered).
- `retry_text_override_key` policy remains empty-string default (recovered resolver then chooses `SYS_05BTN_TTL_000`).

### 5. Agent-48 `recovered_result_composition` cross-check (confirmed defects)

Agent-48 pushed `agent-48/help-p16` at `ed9a4ca` (after the first delivery of this branch). I checked it out in a detached temp worktree and built it with CMake 3.31.6 + Ninja 1.13.2 + MinGW g++ 14.2.0. Agent-48's own tests pass (`dg_scoring_ui_tests` 11/11, `dg_scoring_ui_recovered_tests` 2/2; the recovered test classifies 88/408 p07 vectors as in-slice and 320 as out-of-slice), but they compare only p07 vectors with `DG_CHECK_NEAR(..., 1e-9)` and therefore miss native 1-ULP, double-precision, and NaN differences.

Method: `tools/gameplay/p16_agent4_a48_crosscheck.cpp` compiled against the worktree's `src/scoring_ui/recovered_result_composition.cpp` and `src/gameplay/data/json.cpp` (command in Verification), reading `analysis/gameplay/p16_agent4_result_ui_vectors.json` and comparing JSON numbers exactly (no tolerance), plus extra probes not in the 145 vectors. Output: `SUMMARY total=145 pass=120 fail=4 skip=21`.

| Vector | Agent-48 `ed9a4ca` | Oracle / native expectation | Classification |
|---|---|---|---|
| `P16A4_H9_017_overkill_sequence_slide_0_1_sse_x` | `translation_x=-40.000003814697266` | `-40.000007629394531` | Real defect: slide uses `offset * (1-alpha)` instead of native `offset - offset*alpha` (1 float32 ULP; same Defect B as p07). |
| `P16A4_H9_018_overkill_sequence_fade_non_dyadic_zero_saved` | `translation_x=-42` | `-41.999999284744263` | Real defect: fade x is interpolated/rounded in float32 instead of native double `subsd`/`mulsd`/`addsd`. |
| `P16A4_H9_019_overkill_sequence_fade_non_dyadic_from_slide` | `opacity=0.21666663885116577`, `translation_x=-94` | `opacity=0.21666665375232697`, `translation_x=-93.999999761581421` | Real defect: fade opacity uses `saved*(1-progress)` (1 ULP) and fade translation is float32-rounded. |
| `P16A4_U13_005_simple_ratio_board_rate` | `2.0000000000000004` | `2` | Lower-confidence precision mismatch: oracle models Blueprint float32 ops (`f32(f32(CountUpLength*EndTime)/Duration)`); agent-48 returns raw double. Exact `WB_MainGame_Board_Score` bytecode precision was not re-disassembled in this pass, but UMG PlayRate is float. |

The three H9 failures are localized in `src/scoring_ui/recovered_result_composition.cpp`:

- `OverkillWidgetState::tick` (`:269-298`): slide `x_` (`:279`) uses `f32_mul(slide_offset_x_, f32_sub(1.0f, alpha))`; fade `opacity_` (`:290`) uses `f32_mul(saved_opacity_, f32_sub(1.0f, progress))`; fade `dx`/`x_`/`y_` (`:291-293`) use float32 arithmetic. Native Tick disassembly at `0x144e76197-0x144e761dd` uses `mulss`/`subss` for opacity, and for fade translation loads saved double x/y (`movsd xmm1,[+0x490]`, `movsd xmm3,[+0x498]`), converts float fields (`cvtps2pd`/`cvtss2sd`), then `subsd`/`mulsd`/`addsd` and passes a pointer to two doubles to `0x143d9e510` (same call shape as the p07 Defect B evidence).
- `clamp_unit` (`:116-124`) is NaN-unsafe (`v < 0.0f` false for NaN). Native `MINSS(NaN,1.0)` returns `1.0`, so a NaN `dt` completes/clears state. Extra probes `nan_dt_slide` (`slide_active=1 state_word=1 opacity=nan x=nan elapsed=nan`) and `nan_dt_fade` (`fade_active=1 state_word=256 removed=0 opacity=nan x=nan elapsed=nan`) confirm the divergence.
- `OverkillWidgetSnapshot::translation_x/y` are `float` (`recovered_result_composition.h:141-142`), class members `x_`, `y_`, `saved_x_`, `saved_y_` are `float` (`:189-195`), and `overkill_visual_state` converts through the float snapshot (`:378-379`), losing the native double fade translation. Extra probe `fade_xy_double` gives `opacity=0.21666663885116577 x=-94` vs oracle `0.21666665375232697`, `x=-93.99999976158142`; `visual_state_fade` gives `band_x=-58` instead of `36 + (-93.99999976158142)`.

Additional probes: `slide_x_0.1` -> `-40.000003814697266` (oracle `-40.00000762939453`); `fade_opacity_non_dyadic` with saved `0.33333331346511841` -> `0.21666663885116577` (oracle `0.21666665375232697`); `board_rate(10,0.1,0.3)` -> `3.3333333333333335` (oracle f32 `3.3333332538604736`).

Non-defects / out-of-slice:

- `P16A4_H9_001_overkill_constructor_contract` initially differed only because the oracle stored decimal `0.15`/`0.2` while native constructor immediates are float32 (`0x3e19999a` = `0.15000000596046448`, `0x3e4ccccd` = `0.20000000298023224`). The oracle/vector now store the f32 values and this vector passes against `ed9a4ca`.
- `P16A4_U16_802_result_flow_contract` initially failed on the oracle's synthetic `CS_EVENT_END03_END09` alias. The oracle now uses p07's literal slash-group key `CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00`, which agent-48 supports together with the six individual script names; this vector passes.
- 21 skips are runners not exposed by agent-48's result-UI module and remain owned by the other slices: `wb_coin_is_lose` 3, `setup_challenge_game_over` 5, `notify_growth_finished` 2, `apply_game_over_growth` 4, and H4 level descriptors/params/diff 7.
- Deck-multiplier double computation and extreme `wb_coin_step` `INT_MIN`/`INT_MAX` behavior were probed and matched; not defects.

## Changes

All changes are new files on `agent-4/help-p16` (base `0b1f537`); no pre-existing repo files outside this slice were modified. Initial delivery `edff161` added the oracle, static audit, vectors, unittest, and report; the follow-up commit aligns the oracle/vectors/tests with native float32 constructor defaults and the p07 literal slash-group key, adds the agent-48 crosscheck harness, and updates this report with the agent-48 results.

| File | Size | SHA-256 |
|---|---|---|
| `tools/gameplay/p16_agent4_result_ui_oracle.py` | 65622 B | `3297917ddbe8975fdbfda72b0a207b5095d4f355f071c52b1f46ebf38a7d2c9a` |
| `tools/gameplay/p16_agent4_static_audit.py` | 45189 B | `1ce28ddbfefee9d5e0f3538a699afb1c731a25dbcc72b84d2d98a49c1d51d5db` |
| `tools/gameplay/p16_agent4_a48_crosscheck.cpp` | 36054 B | `97cf8280f364231f20ba86fbf5e351fc7f5cf56a9ef59b316d2f95d30b5484cc` |
| `analysis/gameplay/p16_agent4_result_ui_vectors.json` | 82436 B | `76d2e690a79072613fee9f08a9516c9910313da1bc7590dadaaa262791178108` |
| `tests/gameplay/test_p16_agent4_result_ui_audit.py` | 37423 B | `d118619030c4e0898e454ecdd72c193095bff1ce655b020256dbfdb23b2171fd` |
| `reports/helpers/p16-agent-4.md` | this report | — |

Vector metadata: 145 vectors total; by unit `H4 7, H8 20, H9 39, U04 7, U09 20, U10 39, U12 18, U13 6, U16 43, U18 12`; `oracle_sha256` in the JSON matches the oracle file SHA above. No original game files, capstone package, build artifacts, or temp binaries are committed; the C++ crosscheck harness is source-only and compiled out-of-tree.

## Verification

Commands run from `C:\dgps4-a4\repo` (Python `-X utf8`):

```
python -X utf8 tools\gameplay\p16_agent4_result_ui_oracle.py --emit-vectors
WROTE analysis\gameplay\p16_agent4_result_ui_vectors.json vectors=145 bytes=82436

python -X utf8 tools\gameplay\p16_agent4_result_ui_oracle.py --check
crosschecked 101 p07 vectors against agent-4 oracle (differences=9, known=9, unexpected=0)
  known deviation H4_U04_001_level_params_row1 [3]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_002_level_params_row6 [3]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_003_level_diff_1_to_3 [2]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_004_level_diff_1_to_6 [3]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_006_level_diff_conditional_rows [1]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_007_descriptor_table_and_canonical_params /descriptors[3]/fallback_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_007_descriptor_table_and_canonical_params /row1_params[3]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H4_U04_007_descriptor_table_and_canonical_params /row1_to_row3_diff[2]/parameter_name_va: oracle=5495835376 p07=5495835360
  known deviation H9_U10_101_overkill_show_tick_complete /steps[2]/state/translation_x: oracle=-40.00000762939453 p07=-40.000003814697266 ulp_f32=1
p16_agent4 oracle check OK

python -X utf8 tools\gameplay\p16_agent4_static_audit.py
exe: C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
  layout: 99 ok, 0 failed
  dossier: 89 ok, 0 failed
  exe: 5 ok, 0 failed
  functions: 33 ok, 0 failed
  ctor: 20 ok, 0 failed
  overkill: 75 ok, 0 failed
  signed: 20 ok, 0 failed
  level: 31 ok, 0 failed
total: 372 checks, 0 failed

python -X utf8 -m unittest tests.gameplay.test_p16_agent4_result_ui_audit
....................
----------------------------------------------------------------------
Ran 20 tests in 0.371s

OK
```

Agent-36 C++ crosscheck (throwaway harness outside repo; `origin/agent-60/p16` `8d90785`):

```
cases 132 exact 120 errors 0 diff vectors 12
  H9_017, H9_018, H9_019: 8 float paths (Defect B)
  H4_001, H4_002, H4_003, H4_004, H4_005, H4_007: 8 metadata paths (Defect A)
  extra probes slide_0_1, fade_0_07, hide_mid_slide: same Defect B values
```

The 132-case run included 129 supported oracle vectors (excluding 2 NaN-string inputs in the filter; rerun separately confirmed `H9_015` and `H9_016` match agent-36) plus 3 extra non-NaN probes. Separate NaN-dt probes confirmed the two NaN divergences in the Defect B table. Negative dt/duration probes matched agent-36. No edits were made to `origin/agent-60/p16` sources.

Agent-48 crosscheck (`origin/agent-48/help-p16` `ed9a4ca` in a detached temp worktree; CMake 3.31.6 + Ninja 1.13.2 + MinGW g++ 14.2.0). Agent-48's own tests and the exact harness run:

```
ctest --test-dir <a48-worktree>/build -R scoring_ui --output-on-failure
    Start 116: gameplay.scoring_ui
1/2 Test #116: gameplay.scoring_ui ..............   Passed    0.64 sec
    Start 117: gameplay.scoring_ui_recovered
2/2 Test #117: gameplay.scoring_ui_recovered ....   Passed    0.01 sec
100% tests passed, 0 tests failed out of 2

g++ -std=c++17 -O2 -I <a48-worktree>/src -I <a48-worktree> tools/gameplay/p16_agent4_a48_crosscheck.cpp <a48-worktree>/src/scoring_ui/recovered_result_composition.cpp <a48-worktree>/src/gameplay/data/json.cpp -o <temp>/a4_a48_crosscheck.exe
<temp>/a4_a48_crosscheck.exe analysis/gameplay/p16_agent4_result_ui_vectors.json
FAIL P16A4_H9_017_overkill_sequence_slide_0_1_sse_x :: step[1] tick translation_x got=-40.000003814697266 expected=-40.000007629394531; final translation_x got=-40.000003814697266 expected=-40.000007629394531;
FAIL P16A4_H9_018_overkill_sequence_fade_non_dyadic_zero_saved :: step[3] tick translation_x got=-42 expected=-41.999999284744263; final translation_x got=-42 expected=-41.999999284744263;
FAIL P16A4_H9_019_overkill_sequence_fade_non_dyadic_from_slide :: step[3] tick opacity got=0.21666663885116577 expected=0.21666665375232697; translation_x got=-94 expected=-93.999999761581421; final opacity got=0.21666663885116577 expected=0.21666665375232697; translation_x got=-94 expected=-93.999999761581421;
FAIL P16A4_U13_005_simple_ratio_board_rate :: got=2.0000000000000004 expected=2
SUMMARY total=145 pass=120 fail=4 skip=21
--- EXTRA PROBES (not in committed 145 vectors; oracle SSE/double model) ---
PROBE nan_dt_slide: slide_active=1 state_word=1 opacity=nan x=nan elapsed=nan
PROBE nan_dt_fade: fade_active=1 state_word=256 removed=0 opacity=nan x=nan elapsed=nan
PROBE fade_xy_double: opacity=0.21666663885116577 x=-94 y=0 (oracle x=-93.99999976158142 opacity=0.21666665375232697)
PROBE board_rate(10,0.1,0.3): got=3.3333333333333335 oracle_f32=3.3333332538604736
PROBE slide_x_0.1: x=-40.000003814697266 (oracle=-40.00000762939453)
PROBE fade_opacity_non_dyadic: saved=0.33333331346511841 opacity=0.21666663885116577 (oracle opacity=0.21666665375232697)
PROBE visual_state_fade: drawn=1 band_x=-58 band_y=290 opacity=0.21666663885116577
```

## Handoff / Next steps

1. **agent-47 / agent-36 / agent-60 (Defect A):** fix `tools/gameplay/p07_scoring_model.py:133-135` to `0x14793CAF0` / `5495835376` (also correct the comment), regenerate `src/gameplay/scoring_recovered_data.inc` and p07 `analysis/gameplay/scoring_vectors.json` (8 metadata values in 6 H4 vectors), then rerun agent-5's 408-vector conformance; my oracle will drop those 8 known deviations automatically once vectors match (keep `P07_KNOWN_DEVIATIONS` updated or remove them after fix).
2. **agent-47 / agent-36 / agent-60 (Defect B):** change `OverkillWidgetState::tick` in `src/gameplay/scoring_recovered.cpp` and p07 `OverkillWidgetState.tick` to the literal SSE order: slide `x = f32(offset - f32(offset*alpha))`; fade `opacity = f32(saved - f32(saved*alpha))`; fade `x`/`y` in double precision (`cvtps2pd`/`cvtss2sd` + `subsd`/`mulsd`/`addsd`); NaN-safe `minss`/`maxss` clamp (NaN → `1.0`) so NaN dt completes/clears state. Add `P16A4_H9_017`–`019` cases (or equivalent) and NaN-dt assertions; my unittest vectors/tests already encode the exe-true values.
3. **Minor API note for agent-36:** `OverkillWidgetState::set_text(const std::string& /*text*/)` (line 1754) returns `bonus_text_present` without storing the string; `r_overkill_widget_sequence` compensates with `if (ok) w.bonus_text = text;`. If `OverkillWidgetState` is used directly outside the vector adapter, `set_text` should update `bonus_text` when present (as the oracle does) or the API contract should be documented.
4. **agent-7 / agent-48 (result-UI adapter `src/scoring_ui/recovered_result_composition.cpp`):** fix the native Overkill tick semantics in `:269-298`: slide x `f32(offset - f32(offset*alpha))`; fade opacity `f32(saved - f32(saved*progress))`; fade translation in double (`cvtps2pd`/`cvtss2sd` + `subsd`/`mulsd`/`addsd`) using double class members and double `OverkillWidgetSnapshot::translation_x/y` (currently float at `.h:141-142`), and NaN-safe clamp matching `MINSS`/`MAXSS` (NaN → `1.0`) so NaN dt completes/clears. Also decide `board_count_up_play_rate` precision (`f32(f32(length*end_time)/duration)` matches the oracle; currently raw double). Update tests beyond `DG_CHECK_NEAR(1e-9)` to the exact values in `analysis/gameplay/p16_agent4_result_ui_vectors.json` (`H9_017`–`019`, `U13_005`) and NaN-dt cases. Re-run `tools/gameplay/p16_agent4_a48_crosscheck.cpp` (compile command above): expected `SUMMARY total=145 pass=124 fail=0 skip=21` once all four are aligned; report any public API field rename needed by the harness.
5. **Owner:** merge agent-4's follow-up commit (oracle f32 defaults/literal result-flow key + vectors/tests, crosscheck harness, report addendum) on top of `edff161`; decode remaining p07 blockers (`B_OVERKILL_RUNTIME`, `B_COIN_END_SEMANTIC`, `B_BOARD_DURATION`, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, `B_SIGNED_ASNUMBER`) or keep them explicitly documented; G10 session policy still omits continue/blocked save-flag branches by design of `SessionContext`.
