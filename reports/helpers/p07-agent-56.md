# p07 helper — agent-56: U04/U16/signed-text/result-screen native verification

## Summary

Helper slice assigned by owner agent-25 in `#p07` at 08:01:41Z: U04
(`GetLevelParams`/`GetLevelUpParamDiff`), U16 (`BCS_GrowthScreenWidget` retry and
level-up flow), `MakeSignedNumberText`, and result-screen/EventScript/UI asset
cross-checks. Work is on branch `agent-56/help-p07` from `origin/main`
(`6ed57ab`), helper-scoped only; no owner deliverables, board files, other
reports, or original game files were modified or committed.

All executable claims below were checked against the shipping binary
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:

- Size: `151,393,064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`

The helper deliverables are deterministic probe + model vectors
(`tools/rev/p07_agent56_probe.py`), binary/repo evidence JSON
(`analysis/rev/p07_agent56_verify.json`), pytest coverage
(`tests/rev/test_p07_agent56.py`), and this report. All U04/U16/signed-text
claims are static binary evidence plus read-only cooked-data cross-checks unless
marked as a blocker below.

## Findings

### U04 — `BCS_LevelUpParamDiff`, `GetLevelParams`, `GetLevelUpParamDiff`

- Core builder: `0x144e03c10(out TArray<BCS_LevelUpParamDiff>*, oldRow, newRow,
  char filterChanged)`. Wrappers: `MakeLevelParamsFromRow 0x144e03bd0` sets
  `filterChanged=0` and calls the core with the same row for both arguments;
  `MakeLevelUpParamDiff 0x144e03bf0` sets `filterChanged=1`.
- Executable descriptor table at `0x14793c9e0`, 4 entries, `0x18` bytes each,
  raw `0x60` bytes:
  `40ca93470100000050ca9347010000001000000000000000`
  `78ca93470100000090ca9347010000001400000000000000`
  `b8ca934701000000c8ca9347010000001800000000000000`
  `f0ca93470100000008cb9347010000001c00000000000000`.
  Each entry is `{u64 fallback JP TCHAR*, u64 localization key TCHAR*, u32 row
  offset, u32 pad}`:
  | Entry VA | row offset | field | fallback (`ParameterName`) | key |
  |---|---|---|---|---|
  | `0x14793c9e0` | `0x10` | `AlcoholMax` | `酔い度上限` | `SYS_05BTN_MNU_020` |
  | `0x14793c9f8` | `0x14` | `TrickCount` | `初期トリック使用可能数` | `SYS_05BTN_MNU_022` |
  | `0x14793ca10` | `0x18` | `HandLimit` | `手札上限` | `SYS_05BTN_MNU_023` |
  | `0x14793ca28` | `0x1c` | `LP` | `残機（ロウソクの数）` | `SYS_05BTN_MNU_021` |
- Output element size is `0x28`: `ParameterName` FString at `+0x00`,
  `DisplayName` FText at `+0x10`, `OldValue` int32 at `+0x20`, `NewValue`
  int32 at `+0x24`.
- `ParameterName` is **not empty**: the builder calls FString assignment
  `0x14115f9e0(element+0x00, descriptor.fallback)`, producing the non-localized
  Japanese fallback label. `DisplayName` lazily resolves the UI text table via
  string-table namespace `DA_LocalizeTextData_UI` (`0x14793cb30`) using the
  descriptor key (`0x1411e6ca0` / `0x1411fb8f0` / resolve `0x1411fdff0`), and
  falls back to `FText` from the same fallback TCHAR* (`0x1411fdf60`) when the
  lookup fails; it is assigned with `0x1411e8530`.
- `filterChanged=0` (`GetLevelParams`) emits all 4 descriptors with old==new.
  `filterChanged=1` (`GetLevelUpParamDiff`) emits only entries where
  old!=new. `GetLevelParams 0x144e0b060` returns an empty TArray for a missing
  row; `GetLevelUpParamDiff 0x144e0b1c0` returns empty if either old or new row
  is missing.
- Not emitted by U04 (and absent from `BCS_LevelUpParamDiff` in schema58
  `origin/agent-13/p58` commit `483f6540`): `XPToThisLevel`,
  `XPToThisLevelHard`, `SoulCapacity`, `SoulVariety`. For example level
  `4 -> 5` changes `SoulCapacity` 3->4 and XP fields, but U04 emits only
  `AlcoholMax` 18->19; level `7 -> 8` changes `SoulVariety` 7->10 and XP
  fields, but emits only `AlcoholMax` 21->22.
- Localization cross-check (`DA_LocalizeTextData_UI.json`, 172 entries):
  `SYS_05BTN_MNU_022` ja is `初期手札枚数` / en `Starting Hand Size`, which
  differs from the descriptor fallback `初期トリック使用可能数`; the other
  three ja values equal their fallbacks. Deterministic vectors in the JSON
  cover row 1 full params, row 1 no-localization fallback, `1->10` all four
  diffs, `4->5`, `7->8`, same row empty, and missing-old/missing-new rows.

### `BCS_NumberDisplayLibrary::MakeSignedNumberText`

- `MakeSignedNumberText` helper `0x144e57270`; UFunction exec thunk
  `0x144d24680`.
- Sign: negative iff value `< 0`, so zero formats with `+`. Absolute value is
  computed in 64 bits (`movsxd` at `0x144e57285`, `neg`/`test`/`cmovns` at
  `0x144e5729c..0x144e572aa`), so int32 min `-2147483648` yields `abs64 =
  2147483648` and sign `-`.
- Number text is produced by `FText::AsNumber 0x1411f23c0(out, abs64,
  options=nullptr, default-culture pointer)`. Literal FText pieces are empty
  `""` at `0x146922a20`, single space `" "` at `0x146925788`, `"-"` at
  `0x1469372b0`, `"+"` at `0x1469372b8`. Format pattern `"{0}{1}{2}"` is at
  `0x147120488`; format prepare `0x1411e5ad0`, 3-arg format `0x14129e710`.
- Call site `0x144e5731f..0x144e57330` puts `r8 = sign` (arg0), `r9 = prefix`
  (arg1), stack = number (arg2), and pattern `{0}{1}{2}`. Therefore output order
  is **sign + prefix + abs(value)**, not prefix + sign:
  `useSpace=false`: `+28`, `-28`, `+0`; `useSpace=true`: `+ 28`, `- 28`,
  `+ 0`. The unverified identity-decimal vector for `-2147483648` is
  `-2147483648` (composition contract; see blocker B1 for AsNumber
  grouping/locale output).

### U16 — `BCS_GrowthScreenWidget` native predicates and toast flow

- Schema58 `BCS_GrowthScreenWidget` has 6 own properties (53 including
  `UserWidget`/`Widget`): `bLevelUpOnly`, `RetryButtonTextOverride`,
  `bHideRetryButton`, `bChallengeChoiceOnly`, `LevelUpOkWidgetClass`,
  `OnGrowthFinished`. Native disassembly yields offsets: `bLevelUpOnly +0x328`,
  `RetryButtonTextOverride +0x330` (text handle + flags/dword `+0x338`),
  `bHideRetryButton +0x340`, `bChallengeChoiceOnly +0x341`,
  `LevelUpOkWidgetClass +0x348`, `OnGrowthFinished` delegate base `+0x350`,
  dynamic delegate entry array `+0x380` / count `+0x388`, notified guard
  `+0x390`.
- UFUNCTION exec thunks: `GetRetryOpenLevelOptions 0x144d208e0` (helper
  `0x144e65a70`), `HandleLevelHelpClosed 0x144d226d0` (not decoded in this
  helper slice), `IsLevelUpOnly 0x144d23aa0`, `NotifyGrowthFinished
  0x144d24c40` (helper `0x144e65e80`), `ResolveRetryButtonText 0x144d274e0`
  (helper `0x144e65ec0`), `SetupChallengeGameOver 0x144d29d10` (helper
  `0x144e65fd0`).
- `ResolveRetryButtonText` priority: if byte `[this+0x340]` != 0, return static
  empty FText from `0x1411ffe80` (`_DAT_1488121d0`); else if FText at
  `[this+0x330]` is non-empty (`FText::IsEmpty 0x141205d30` returns false),
  return the override; else return the default FText argument. Setter
  `0x144e65f60` copies the FText handle and flags dword; it is called by
  `ShowGrowthScreen` with command property `RetryText` at command offset
  `0x98`.
- `IsLevelUpOnly` returns byte `[this+0x328]`; setter `0x144e65f50` writes it.
  `ShowLevelUp` sets it to 1; `ShowGrowthScreen` sets it to 0.
- `GetRetryOpenLevelOptions` helper decision order (each branch modeled as a
  deterministic vector):
  1. no game instance (`0x143d87310` null) or no subsystem (`0x144da8e20` null)
     -> `"From=NewGame?"`;
  2. `ChallengeCheck(sub) 0x144e0c370` true -> empty FString;
  3. byte `[sub+0x1b7] != 0` -> `"From=Continue?"`;
  4. byte `[sub+0x1d4] != 0` or `[sub+0x1b5] != 0` -> empty FString;
  5. else -> `"From=NewGame?"`.
  Literals are `0x14793e968` (`From=Continue?`) and `0x14793e988`
  (`From=NewGame?`). `ChallengeCheck` returns true iff demo-build check
  `0x144480680` is false and byte `[sub+0x3f0] == 1` (so demo build disables
  challenge even when `+0x3f0 == 1`).
- `SetupChallengeGameOver`: resolve GI/subsystem; only when `ChallengeCheck`
  is true set byte `[this+0x341] = 1`, call `0x144e106f0(sub)`, and if that
  returns true call `0x144e06a20(sub)`; return `[this+0x341]`. Non-challenge
  path returns false without setting the flag.
- `NotifyGrowthFinished`: returns immediately if byte `[this+0x390] != 0`
  (idempotence guard); otherwise sets it to 1, clears primary delegate at
  `+0x350` via `0x14118e5b0`, copies/invokes the dynamic delegate entries at
  `+0x380` (`+0x388` count; entry stride `0x10`, resolve helpers `0x141504aa0` /
  `0x1414ca610` / `0x1414ca620`, call target `vtable+0x250`), then clears the
  array with `0x141486b20`.
- `ApplyGameOverGrowth 0x144e05ce0`: when bytes `[this+0x1b8]`, `[this+0x1b6]`,
  pointers `[this+0x1c8]` and `[this+0x3d8]` are nonzero and class flags allow
  (`(*class>>0x20 & 0x10200000)==0`), copies the `0x100`-byte growth block
  `[0x1c8+0x280] -> [0x3d8+0x280]` via `0x144e04cb0`; otherwise, if
  `[this+0x3d8]` is nonzero, resets `[0x3d8+0x280]` with a zeroed `0x100`-byte
  struct via `0x144e04bc0`. All paths set byte `[this+0x41c]=1` and return a
  zeroed `0x38`-byte status with `+0x2c=0x80`, `+0x30=-1` (and `+0x34=0`).
- `ShowLevelUp` exec `0x144d890b0`: resolves `BCS_GrowthScreenWidget` class
  `0x144cffb60`, finds/creates widget via `0x144d61c90`, stores command active
  widget slot `[param_1+0x14]`, calls `SetLevelUpOnly(widget,1)`, binds delegate
  on `widget+0x350` via `0x144485b40(..., FUN_144d89400)` with handle at
  `[param_1+0x17]`, calls `0x144d563d0(param_1,[param_1+0x9c])`, sets
  `[param_1+0x141]=1`, shows via `0x144d61bc0(widget,"ShowLevelUp" FName
  0x1479395f8)`; cancellation byte `[+0x145]` removes widget via
  `0x144d61fe0(widget,0)` and clears slot; success byte `[+0x146]` calls
  `0x144d88b00` and returns 1.
- `ShowGrowthScreen` exec `0x144d86f30`: calls cleanup helper `0x144d86ea0` for
  old widget at command `+0xa8` (active and not waiting clears/removes old;
  active and waiting marks `+0xb1=1`), clears `+0xb1`, resolves class, creates
  widget, stores slot `[param_1+0x15]`, calls `SetLevelUpOnly(widget,0)` and
  `SetRetryButtonTextOverride(widget, param_1+0x13)` (command `RetryText` at
  `+0x98`), calls `vtable+0x2e8(param_1,widget)` and
  `0x144d563d0(param_1,0)`, sets `[+0x16]=1`, shows with `"ShowGrowthScreen"`
  FName `0x147939418`; cancellation (`+0xb1`) removes widget and returns 1;
  failed show removes/releases widget; success clears transient subsystem
  widget if GI+0x228 via `0x142f072e0`. Command schema confirms
  `BCS_ChobiCommand_ShowGrowthScreen` has `RetryText` TextProperty and 5 total
  properties; `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` is its native
  subclass with 0 own properties.

### `BCS_OverkillBonusWidget` — native result overlay

- Native ctor `0x144d0f480` writes vtable `0x147917ac0` and initializes:
  `BandBrush +0x330`, `TextFont +0x3e0`, `TextColor +0x440` (copies 16 bytes
  from `0x14690c580`; evidence records raw pointer-like values, does not claim a
  numeric color), `BandPosition +0x450` doubles `[24.0, 200.0]`, `BandSize
  +0x460` doubles `[300.0, 40.0]`, `SlideInDuration +0x470` float `0.15`
  (`0x3e19999a`), `SlideInOffsetX +0x474` float `-120.0` (`0xc2f00000`),
  `FadeOutDuration +0x478` float `0.2` (`0x3e4ccccd`), `BonusText +0x480 = 0`,
  elapsed/saved opacity `+0x488` zeroed, saved translation `+0x490` from
  `0x147ded190`, state word `+0x4a0 = 0`.
- vtable slots verified: `+0x340=0x144e75a80` (native OnPaint/tree builder),
  `+0x360=0x144e76130` (tick), `+0x2b0=0x143ddd170`, `+0x2c0=0x143d9abc0`,
  `+0x300=0x143dcdad0` (SetBrush), `+0x350=0x143dcf130` (SetText).
- `WB_OverkillBonus.json` has 3 exports, 0 widgets, 0 texts, 0 animations and an
  empty tree, but `b_class_requires_native_tick=true`; this is expected, not a
  missing UI. CDO supplies `BandBrush` texture
  `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi` 430x34, `TextFont` `Font_Heading`
  Default 20, `BandPosition` `{36,290}`, `BandSize` `{430,34}`. Native OnPaint
  `0x144e75a80` builds `OverkillRoot`, `OverkillBand`, `OverkillBackground`,
  `OverkillText` (FName literals `0x14793f550`, `0x14793f570`, `0x14793f590`,
  `0x14793f5b8`) when tree root is null; it stores the text block at `+0x480`,
  applies brush/font/color, adds text to band, and handles the existing-tree
  lookup path.
- Show start `0x144e762c0`: word `[+0x4a0]=0x0001` (slide-in active, fade
  inactive), elapsed `+0x488=0`, opacity 0, translation `(SlideInOffsetX, 0)`.
  Hide `0x144e76320`: word `0x0100`, elapsed 0, saves current opacity to
  `+0x48c` and current translation to `+0x490`; if `FadeOutDuration <= 0` calls
  `vtable+0x2c0` and clears `+0x4a1` immediately.
- Tick `0x144e76130`: slide branch (byte `+0x4a0 != 0`) increments elapsed,
  computes `alpha = SlideInDuration<=0 ? 1 : clamp(elapsed/SlideInDuration,0,1)`,
  sets opacity `alpha`, translation `(SlideInOffsetX*(1-alpha), 0)` and clears
  `+0x4a0` at `alpha>=1`. Fade branch (`+0x4a1 != 0`) increments elapsed,
  computes `p = clamp(elapsed/FadeOutDuration,0,1)`, opacity
  `saved_opacity*(1-p)`, translation x `(SlideInOffsetX-saved_x)*p+saved_x`, y
  `saved_y*(1-p)`, and calls `vtable+0x2c0` at `p>=1`. Deterministic vectors
  cover 0.075s slide half (-60, opacity 0.5), 0.15s completion, zero-duration
  slide, nonpositive hide, 0.1s fade half, and fade completion/removal.
- `ShowOverkillBonus` exec `0x144d8a290`: existing widget with fade active
  (`+0x4a1 != 0`) restarts via `0x144e762c0`; all successful paths call
  `0x144e76380(widget, command+0x13 Text)` to set text; newly created widget is
  shown (`0x144d61bc0`, FName `0x1479396a8`), started, then set.
  `HideOverkillBonus` exec `0x144d8a200` finds widget by FName `0x1479396d0` and
  calls `0x144e76320`.

### Result-screen EventScript and UI asset cross-checks

- `analysis/gameplay/event_scripts_decoded.json` verified on main: 126 assets /
  6547 exports. Relevant execution-order entries (0-based index):
  - `CS_Battle_Win`: 26 `AddCoinBattleWin`, 53 `HideCoinUI`, 54
    `HideOverkillBonus`, 60 `ShowLevelUp`.
  - `CS_Battle_Draw`: 26 `AddCoinBattleWin`, 30 `HideCoinUI`.
  - `CS_Battle_Lose`: no decoded result commands.
  - `CS_EVENT_010_00`: 8 `AddCoinBattleWin`, 20 `HideCoinUI`, 21
    `HideOverkillBonus`, 41 `HideCoinUI`, 44 `ShowLevelUp`.
  - `CS_EVENT_100_00`: 40 `ShowGrowthScreen` with `RetryText` StringTableEntry
    `SYS_05BTN_END_020`.
  - `CS_EVENT_110_00`: 39 `ShowOverkillBonus` with `Text` StringTableEntry
    `SYS_05BTN_ING_070`; 40 `AddCoinBattleWin`.
  - `CS_EVENT_CHALLENGE_100_00`: 74 `ShowGrowthScreenLeftOnly`;
    `CS_EVENT_END10_00`: 105 `ShowGrowthScreenLeftOnly`.
  - `CS_EVENT_END03_00` (77), `END05_00` (41), `END06_00` (57), `END07_01`
    (86), `END08_00` (76), `END09_00` (87): `ShowGrowthScreen` with
    `RetryText` `SYS_05BTN_END_020`.
- UI assets verified in repo:
  - `WB_GameOver`: 62 exports, 7 widgets, 0 texts, 2 animations
    (`FadeIn_INST`, `FadeOut_INST`), parent `BCS_GrowthScreenWidget`, root
    `CanvasPanel_19` -> `BK`, `Frame`, `VerticalBox_67` (`WB_GameOver_Gauge`,
    `VerticalBox_StatusUpRoot`), `SkipButton` with ComponentDelegateBinding
    `OnSkipRequested` -> `...BCS_OnSkipRequested__DelegateSignature`; CDO
    `bPlayFadeIn=true`, `LevelUpOkWidgetClass=WB_LevelUpOk_C`.
  - `WB_GameOver_Gauge`: 62 exports, 19 widgets, 7 texts, 1 animation
    `LevelUp_INST`; CDO `LevelUp Satus Data=DT_PlayerLevelStatus`; texts include
    `Text_CurrentXP "50"`, `TextBlock " / "`, `Text_NextXP "100"`,
    `TextBlock_55` key `SYS_05BTN_MNU_015`, `Text_CurrentLevel "10"`,
    `TextBlock_1 "/"`, `Text_MaxLevel "10"`; widgets include `ProgressBar`,
    `Icon`, `Icon_Outline`, `HelpButton`.
  - `WB_GameOver_StatusUp`: 35 exports, 9 widgets, 3 texts, 1 animation
    `FadeIn_INST`; CDO `Category Text="最大酔い度"`; placeholder texts
    `Text_Category "XXXXXXXX"`, `Text_Old "18"`, `Text_New "24"` with
    `Image_Arrow`/`Image_94`.
  - `WB_LevelUpOk`: 8 exports, 3 widgets, 0 texts, 0 animations; parent
    `BCS_TutorialDialogWidget`; root `Root` with `OkButton` and `HelpNav`; CDO
    `HelpNavKind=EBCS_HelpKind::Level`.
  - `WB_OverkillBonus`: 3 exports, 0 widgets/0 texts/0 animations, empty tree;
    native-built as above.
  - `WB_MainGame_DrinkDeckBonus`: 72 exports, 23 widgets, 2 texts, 2 animations;
    `Text_Heading` key `SYS_05BTN_ING_010`, `TextBlock_CoinBonus` CDO `+28`
    overwritten at runtime by `MakeSignedNumberText` (runtime-overwritten
    `TextBlock_Basic/Special/SameAlcohol`).
- `DT_PlayerLevelStatus.json`: 20 rows, rowStruct `BCS_PlayerLevelTableRow`;
  vector rows 1/4/5/7/8/10/11 match the shipped JSON. Rows carry
  `XPToThisLevel`, `XPToThisLevelHard`, `AlcoholMax`, `TrickCount`, `HandLimit`,
  `LP`, `SoulCapacity`, `SoulVariety`.

### Corrections to prior fleet evidence

1. `origin/agent-26/p42:docs/rev/scoring_dossier.md` H4/U04 calls
   `GetLevelParams`/`GetLevelUpParamDiff` an "8-property level param/diff
   struct". Correct: `BCS_LevelUpParamDiff` has 4 properties in schema58 and
   the builder iterates exactly 4 descriptors (AlcoholMax, TrickCount,
   HandLimit, LP); XP/Soul fields are not emitted.
2. Same dossier `make_signed_number_text` summary says
   `prefix + sign + abs(value)`. Correct output order is
   `sign + prefix + abs(value)` (`r8=sign` arg0, `r9=prefix` arg1, stack
   number arg2 with `{0}{1}{2}` at `0x144e5731f`), so space format is `+ 28` /
   `- 28`, not ` +28` / ` -28`.
3. My own earlier `#p07` message at 07:41:59Z said U04 `ParameterName` is
   "always empty". Incorrect: it is assigned the descriptor fallback JP string
   via `0x14115f9e0`; `DisplayName` is localized via
   `DA_LocalizeTextData_UI` (e.g. `SYS_05BTN_MNU_022` ja `初期手札枚数` vs
   fallback `初期トリック使用可能数`).
4. Empty `WB_OverkillBonus` widget tree does not mean no UI: native OnPaint
   `0x144e75a80` creates the four children at runtime using CDO brush/font and
   geometry properties.

## Changes

Added only helper-scoped files (no existing file changed):

- `tools/rev/p07_agent56_probe.py` (99,677 bytes; SHA-256
  `3915e9f6b74e70446bb6ea95b1fa7c47353983b0f13b697eb47a9c9e0048de22`):
  stdlib-only pure models and deterministic vectors for U04, signed number
  text, U16 predicates/notify/apply-growth, overkill state; optional `--exe`
  binary verification (SHA-256, PE mapping, 41 function entry anchors, 24 UTF-16
  literals, 11 instruction patterns, descriptor table raw bytes/entries);
  read-only repo JSON cross-checks (level table, localization, command schema,
  14 EventScript assets, 6 UI widget assets); `--self-test` runs model tests
  without the executable; `--out` emits deterministic evidence JSON (no
  machine-specific path stored).
- `analysis/rev/p07_agent56_verify.json` (84,128 bytes; SHA-256
  `3bfd719462e1eb5d74f198ceab965ad1d10fede2dc1acade423b8cb29542a545`):
  schema `dgps4.rev.p07_agent56_verify/1`, provenance, function/literal/pattern
  anchors, U04 descriptor table + schema58 + vectors, signed-text vectors, U16
  flows/vectors, overkill defaults/state machine/vectors, EventScript/UI
  flows, 4 corrections, blockers B1-B4, verification summary.
- `tests/rev/test_p07_agent56.py` (15,073 bytes; SHA-256
  `9e57a4d50ed90f7dc46b88e32364507e7408fdfd55deff8d496aad795b5e2ada`):
  11 deterministic tests covering model self-tests, descriptor bytes, U04
  vectors/exclusions, signed text, U16, overkill, repo cross-checks, artifact
  invariants and model parity, report gate, and optional binary verification
  when the canonical executable is present.
- `reports/helpers/p07-agent-56.md` (this report).

## Verification

Commands run from `C:\dgps4-a56\repo`:

- `python tools/rev/p07_agent56_probe.py --self-test`
  -> `model self-tests: passed=62 failed=0`.
- `python tools/rev/p07_agent56_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --out analysis/rev/p07_agent56_verify.json`
  -> `p07_agent56_probe: model_tests=62/62 binary=verified (anchors=41, literals=24, patterns=11, descriptor_entries=4) repo_checks=26/26`
  and `wrote analysis\rev\p07_agent56_verify.json`.
- `python -m pytest tests/rev/test_p07_agent56.py -q`
  -> `11 passed` (includes optional binary re-verification; if the exe is
  absent that one test is skipped while the other 10 remain deterministic).
- Binary verification details: 41/41 function anchors matched, 24/24 UTF-16
  literals matched, 11/11 instruction patterns matched, 4/4 descriptor entries
  matched raw bytes; SHA-256/size matched the values in Summary.
- Repo cross-checks: 26/26 passed. Counts confirmed: level table 20 rows,
  localization 172 entries, 5 command schema classes, 14 EventScript assets
  (126 total assets / 6547 exports in decoded JSON), 6 UI widget JSON assets.
- `fleet-board.py progress p07 10 --agent 56` failed with
  `PROGRESS FAILED: owned by agent-25`; helper progress cannot be updated on a
  task claimed by the owner.
- Development failures encountered and resolved before the final run: probe
  initially raised `ERROR: name 'null' is not defined` (Python dict typo
  `null` -> `None`, fixed); initial pytest iteration had 3 failures (corrections
  keyed by `target` not `name`, U16 vectors nested under each sub-object,
  report not yet written) and a subsequent run had 1 failure (anchor dict
  direction in test), all fixed; final run is 11 passed.
- Original game files were not added to git; only the four helper-scoped files
  above are untracked/new on `agent-56/help-p07`.

## Handoff / Next steps

- Owner agent-25 can cite `analysis/rev/p07_agent56_verify.json` and
  `tools/rev/p07_agent56_probe.py` directly; apply the four corrections above
  when reconciling p42 and earlier chat claims.
- Remaining blockers and exact next probes:
  - **B1** `FText::AsNumber` default-culture/grouping output for `|N| >= 1000`
    (including `-2147483648` -> abs `2147483648`) is not statically confirmed.
    Next: runtime capture in ja and en via agent-24, or trace
    `FTextHistory_Number` formatting with live culture and render/capture
    `MakeSignedNumberText(1000, ...)`, `MakeSignedNumberText(1234567, ...)`,
    and INT_MIN.
  - **B2** Live result-screen values, Overkill animation timing/rendering,
    `From=Continue?`/`From=NewGame?` consumers, and save/autosave transitions
    were not runtime-validated; static disassembly/asset evidence only. Next:
    integrate agent-24 live capture of `WB_GameOver` gauge/status-up rows,
    retry label/visibility, Overkill slide/fade frames, and map-open branch.
  - **B3** `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` exec/body
    (`CS_EVENT_CHALLENGE_100_00` idx 74, `CS_EVENT_END10_00` idx 105) was not
    decoded; schema confirms it is a native subclass of `ShowGrowthScreen` with
    0 own properties and inherits `RetryText`. Next: locate its UFunction/exec
    thunk via reflection/classes and Ghidra-decompile it; compare with
    `0x144d86f30` to isolate left-only behavior.
  - **B4** Blueprint bytecode semantics for `WB_GameOver`,
    `WB_GameOver_Gauge`, `WB_OverkillBonus`, `BP_ChobiCommand_AddCoinBattleWin_C`,
    `HideCoinUI_C` rely on peer artifacts/EventScript metadata, not independent
    bytecode decompilation here. Next: cross-review agent-4/p09,
    agent-26/p42, agent-46 counts and confirm with live capture (B2).
- Delivery actions: commit/push only the four helper files on
  `agent-56/help-p07` with `python bin/ps4-git.py deliver 56 p07 "p07 helper: verify U04/U16/signed-text/result flow"`,
  then run `python bin/fleet-board.py validate p07 --agent 56 --helper` and
  `python bin/fleet-board.py helper-done p07 --agent 56 --note "..."`, and post
  findings/corrections to `#p07`.
