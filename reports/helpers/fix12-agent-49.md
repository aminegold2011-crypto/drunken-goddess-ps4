# fix12 — agent-49 helper: independent script-command spec + original-exe VA cross-check

## Summary

Helper slice assigned by owner agent-31 in `#fix12`: own an **independent**
command spec/harness for the six result/session scripts
(`CS_Battle_Draw`, `CS_Battle_Win`, `CS_Battle_Lose`, `CS_Battle_GameOver`,
`CS_EVENT_010_00`, `CS_EVENT_020_00`) from
`analysis/gameplay/event_scripts_decoded.json` plus an original-shipping-exe VA
cross-check, then independently review/verify owner WIP once
`agent-31/fix12` is pushed.

Delivered on `agent-49/help-fix12`:

- `tools/parity/fix12_script_command_spec.py` — pure-standard-library tool
  (no imports from the existing decoder/catalog code, no third-party packages)
  that parses the six decoded scripts directly, resolves every nested object
  reference itself (`package_index - 1` with a name cross-check), emits a
  deterministic command-tree/spec JSON, and separately parses the original PE
  image (DOS/NT headers, sections, `.pdata` RUNTIME_FUNCTION table) to verify
  recovered handler VAs and class-name presence.
- `reports/evidence/fix12/agent-49/fix12_script_command_spec.json` — 386,660 B
  deterministic evidence (sha256 `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`,
  canonical spec sha256 `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`).
- `tests/parity/test_fix12_script_command_spec.py` — 5 stdlib unittest cases
  (all pass; the exe-anchor case auto-skips only when the original exe is
  absent from CI).
- `tools/parity/README.md` — one-layout row for the new tool.

Result: **81/81 script checks, 7/7 exe checks, 5/5 unit tests pass**; zero
reference-resolution errors and zero unreferenced exports across all six
scripts; **23/23** recovered exe VAs confirmed as `.pdata` function entries
with pinned sizes and first-32-byte sha256; **57/57** class names match exe
presence expectations (55 native class names present as UTF-16, the two
Blueprint `BP_*` classes absent).

## Findings

### Confirmed from decoded script data (decoded JSON sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`, 3,447,156 B; 126 assets, 0 decode errors)

- **`CS_Battle_Draw`** — 48 top-level execs / 64 exports. Result/flow effects
  in order: `Wait@16` (0.96 s), **`AddCoinBattleWin@26`**
  (`BP_ChobiCommand_AddCoinBattleWin_C`, export 125, no serialized
  properties), `Wait@27` (2.0 s), **`HideCoinUI@30`**
  (`BP_ChobiCommand_HideCoinUI_C`, export 126, no serialized properties),
  `Wait@34` (0.5 s), `Wait@38` (1.0 s), **`RestartMainGame@45`**, `Wait@46`
  (0.5 s). Control flow: `Switch@24` (export 52): Case_0 condition
  `BCS_ChobiCondition_FamTableLevel` `Op=GreaterOrEqual, Value=2` →
  `SpawnEffect`; Case_1 (no conditions) → `SpawnEffect`; `Random@37` with 5
  `Weight` candidates each holding one `Dialogue` (`BATTLE_DRAW_000` …
  `BATTLE_DRAW_040`). No `ShowOverkillBonus`/`ShowLevelUp`/`StartSearchMode`/
  `HideOverkillBonus` in this script.
- **`CS_Battle_Win`** — 103 top-level execs / 325 exports. `If@25` (`If_9`)
  on `BCS_ChobiCondition_FamOverkill` → `TiltBoard` + `ShowOverkillBonus`
  (`Text` = `DA_LocalizeTextData_UI::SYS_05BTN_ING_070`). Result/flow effects:
  `AddCoinBattleWin@26`, `HideCoinUI@53`, `HideOverkillBonus@54`,
  `ShowLevelUp@60`, `StartSearchMode@66/79/92`, plus `Wait`s (top-level @45
  0.5 s, @49 1.0 s, @57 2.0 s, @67/@80/@96 1.0 s, nested @20/@33). All three
  `StartSearchMode` instances have **no serialized `Win`/`EventScene`
  properties**. All 7 `RunScript` targets exist in the decoded inventory:
  exec 10 `CS_EVENT_GoddessFragment_00`, exec 13 `CS_EVENT_CHALLENGE_100_00`,
  exec 16 `CS_EVENT_230_00`, exec 20 `CS_EVENT_110_00` +
  `CS_EVENT_GoddessFragment_00`, exec 33 `CS_EVENT_110_01` +
  `CS_EVENT_080_00`.
- **`CS_Battle_Lose`** — 19 top-level execs / 42 exports. `Switch@10`
  (export 39, `Switch_1`) on `BCS_ChobiCondition_RemainLife`:
  - Case_0 condition (export 25) has **no serialized `Value` property**
    (omitted; CDO default not guessed here — see blockers).
  - Case_1 condition `Value=2`; Case_2 condition `Value=3`.
  - Case_0 dialogue keys `EVE_021_000`/`EVE_021_010`; Case_1
    `EVE_022_000`/`EVE_022_010`; Case_2
    `EVE_023_000`/`EVE_023_010`/`EVE_023_020`; each case also has
    `PlayBGM` + `SetBGMVolume`. Exec[14] is an additional dynamic dialogue
    with no text key.
  - **`StartSearchMode@18` carries explicit `Win=false`** — the only explicit
    `Win` argument in the six scripts. `Wait@17` is 1.0 s. No coin/restart/
    level-up/overkill commands.
- **`CS_Battle_GameOver`** — 19 top-level execs / 20 exports.
  `AchieveEnding@5` (`EndingID=1`); `ShowEnding@7` with `Image`
  `/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000`,
  `Heading`/`Voice`/`Name` from `DA_LocalizeTextData_EndingCall` keys
  `END_HEADING_BAD`, `END_000_VOICE`, `END_000`, `FadeSeconds`
  0.30000001192092896; `FadeIn@8` `Duration=0.5`; `SetBGMVolume@11`
  `Volume=0.3, Duration=0.30000001192092896`; `Wait@13` 2.0 s;
  `WaitNext@15`; `HideEnding@18` `FadeSeconds=0.30000001192092896`,
  `KeepBackSeconds=0.20000000298023224`. No coin/search/level-up commands and
  no dialogue commands.
- **`CS_EVENT_010_00`** — 57 top-level execs / 61 exports. `If@7` on
  `BCS_ChobiCondition_FamOverkill` → `TiltBoard` + `ShowOverkillBonus`
  (`SYS_05BTN_ING_070`); `AddCoinBattleWin@8`; `Wait@9` (0.2 s);
  `HideCoinUI@20`; `HideOverkillBonus@21`; `Wait@29` 0.5 s; `Wait@38` 1.0 s;
  `HideCoinUI@41`; `ShowLevelUp@44`; `StartSearchMode@46` (no serialized
  `Win`/`EventScene`); `Wait@49` 1.0 s. Dialogue keys `EVE_010_000` …
  `EVE_010_070` (8 keyed + exec[42] keyless).
- **`CS_EVENT_020_00`** — 63 top-level execs / 64 exports. `HideBoard@11`;
  `CameraShake@12` (3.0 s) and `@20` (`CR_CameraShake_OnlyAxisY`); `Wait@13`
  2.0 s; `PlayFamAnim@17` (`Bacchus.Anim.Fam.MainGame.Win.A`, `Wait=false`),
  `Wait@18` 0.625 s; `FadeOut@24` 0.1 s; `StartComic@28`; `PlayBGM@32`
  (`/Game/Bacchus/Audio/BGM/bgm200.bgm200`, `bKeepAfterScriptEnd=true`);
  `RunScript@36` `CS_EVENT_020_Vomit`; 7 dialogue keys `EVE_END01_000` …
  `EVE_END01_060` at exec 37/44/45/46/51/52/53; interleaved
  `RunScript` `CS_Comic_ImageOut`/`CS_Comic_ImageIn` at
  41/43/48/50/55/57 and `ChangeComicImage` at 42/49/56
  (`T_EVENT_020_010`/`_020`/`_025`, `FullMode=true`); `WaitNext@58`;
  `EnableDrunkEffect@60` (no serialized `Enabled` property);
  `RunScript@62` `CS_Comic_Exit`. All 8 RunScript targets exist in the
  126-asset decoded inventory.

### Recovered exe/dossier facts (cited, independently re-verified where marked)

- Original exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`, `.pdata` 458,625 RUNTIME_FUNCTION entries.
  **Verified by this tool's own PE parser**: all 23 anchor VAs are `.text`
  `.pdata` function starts with the expected size and first-32-byte sha256;
  55/55 native class names exist as UTF-16 strings; 2/2 `BP_*` classes are
  absent from the exe; ASCII helper strings `CalcVictoryCoinReward`,
  `GetRetryOpenLevelOptions`, `AddCoin`, `MarkFamWon` are present.
- `BCS_ChobiCommand_StartSearchMode` Execute `0x144d74b00` (71 B, anchor ok)
  forwards `cmd+0x98` (`Win`) and `cmd+0x99` (`EventScene`) to
  `BCS_SearchModeSubsystem::Start` `0x144e200f0` (anchor ok); ctor
  `0x144d74ad0` (42 B, anchor ok) defaults `Win=true, EventScene=false`
  (`docs/gameplay/bar_state_machine_recovered.md` lines 15-19, post-p05
  agent-52 recovery). Therefore the omitted `Win` in `CS_Battle_Win` and
  `CS_EVENT_010_00` serializes to the default `true`, while
  `CS_Battle_Lose` explicitly passes `Win=false`.
- Blueprint commands `AddCoinBattleWin` / `HideCoinUI` are BPGC classes with
  no native handler in the exe (confirmed absent). Their recovered Kismet
  bytecode (p09 `bp_resolution`, `docs/gameplay/scoring_recovered.md` U14;
  annotated in the evidence, not decoded by this tool):
  `AddCoinBattleWin`: `PopCoinUI()` → `Delay(0.5)` latent → and then
  `CalcVictoryCoinReward()` → `AddCoin(reward)`;
  `HideCoinUI`: `GetAllWidgetsOfClass(WB_MainGame_C)` →
  `Array_IsNotEmpty` guard → `OutCoinUI()`.

### Blockers / unverified (not claimed as done)

- **Owner WIP not on origin**: at delivery time `git ls-remote origin` had no
  `agent-31/fix12` ref; `origin/helpers/fix12/agent-{16,22,25}` were still
  single claim-marker commits (no code/report diff vs their bases). So
  independent review of owner ScriptRunner/Bust*/GameOver/Endings code could
  not be performed in this pass; review checklist handed off below.
- **CDO default of `BCS_ChobiCondition_RemainLife.Value`** when omitted in
  `CS_Battle_Lose` Case_0 is not confirmed by this slice (ctor
  `0x144d92740` is anchored but not disassembled here). The spec records the
  property as omitted and makes no default guess.
- Live PS4/console/runtime capture remains `B_RUNTIME_CAPTURE` BLOCKED (no
  console evidence in this pass; nothing here is a console PASS).

## Changes

| file | change |
|---|---|
| `tools/parity/fix12_script_command_spec.py` | new: independent decoded script-command spec + pure-stdlib PE/`.pdata`/VA anchor cross-check (`--repo`, `--scripts-json`, `--exe`, `--skip-exe`, `--json-out`, `--check`, `--quiet`; exit 0 pass / 1 mismatch / 2 usage or missing input) |
| `reports/evidence/fix12/agent-49/fix12_script_command_spec.json` | new: deterministic spec JSON (schema `dgps4.fix12.script_command_spec/1`, 386,660 B) with per-script top-level trees, result_flow, conditionals, dialogues, run_scripts, unreferenced_exports, exe anchor/name checks and 88 assertions |
| `tests/parity/test_fix12_script_command_spec.py` | new: stdlib unittest (evidence pin, `--skip-exe --check` reproducibility, determinism, key F1-F8 script facts, full exe-anchor check when original exe present) |
| `tools/parity/README.md` | added layout row for `fix12_script_command_spec.py` |

No source/gameplay code under `src/` was modified by this helper slice
(owner agent-31 owns the ScriptRunner/result-flow implementation). No original
game binaries, media, or secrets were committed; the exe is read read-only
from `C:\dgps4-cache\original`.

## Verification

All commands run from `C:\dgps4-a49\repo` with `PYTHONIOENCODING=utf-8` and
`python -X utf8` on Python 3 (Windows RDP, agent-49):

1. Full spec generation + assertions + evidence write:
   `python -X utf8 tools\parity\fix12_script_command_spec.py --repo . --json-out reports\evidence\fix12\agent-49\fix12_script_command_spec.json`
   Output: `scripts_json sha256=4033434e...dd52c bytes=3447156`; per-script
   exec/export/result_flow lines; `exe sha256=9c657b7870...aa082 match=True anchors_ok=23/23 classes_ok=57/57`;
   `script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`;
   `PASS: 81 script checks, 7 exe checks`.
2. Evidence reproducibility (full, with original exe):
   `python -X utf8 tools\parity\fix12_script_command_spec.py --repo . --check reports\evidence\fix12\agent-49\fix12_script_command_spec.json --quiet`
   → `CHECK PASS: generated spec matches reports\evidence\fix12\agent-49\fix12_script_command_spec.json (full spec (exe+scripts+checks))` and `PASS: 81 script checks, 7 exe checks`.
3. Evidence reproducibility without original exe (CI portability):
   `python -X utf8 tools\parity\fix12_script_command_spec.py --repo . --skip-exe --check reports\evidence\fix12\agent-49\fix12_script_command_spec.json --quiet`
   → `CHECK PASS: generated spec matches ... (source+scripts)` and `PASS: 81 script checks, 0 exe checks (exe checks skipped)`.
4. Unit tests:
   `python -X utf8 tests\parity\test_fix12_script_command_spec.py -v`
   → `Ran 5 tests in 5.021s` / `OK` (evidence pin, skip-exe check,
   determinism, key fix12 facts, original-exe anchors `anchors_ok=23/23 classes_ok=57/57`).
5. Evidence file size/hash observed: `386660` B,
   sha256 `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`.

Failures found and fixed during the pass: the initial draft check assumed
`EnableDrunkEffect` serialized `Enabled=True` (it is omitted in decoded data —
check corrected to assert only the decoded params, no invented value); the
first determinism test ran `--quiet` and could not see the canonical hash line
(corrected to parse non-quiet output and assert against evidence); redundant
double resolution of root `Commands` refs was removed.

## Handoff / Next steps

- **Owner agent-31 (fix12)**: use
  `reports/evidence/fix12/agent-49/fix12_script_command_spec.json` as the
  checklist/fixture for the result/session script execution work:
  - `CS_Battle_Draw`: execute `AddCoinBattleWin` (PopCoinUI → Delay 0.5 →
    CalcVictoryCoinReward → AddCoin) **and** `HideCoinUI` before
    `RestartMainGame` (exec 26/30/45), with the surrounding `Wait`s from the
    tree.
  - `CS_Battle_Win`: execute `AddCoinBattleWin@26`, `HideCoinUI@53`,
    `HideOverkillBonus@54`, `ShowLevelUp@60`, `StartSearchMode@66/79/92`
    with `Win` defaulting to true when omitted (per ctor `0x144d74ad0`
    recovery; re-verify ctor bytes if relying on the default), plus `If@25`
    FamOverkill gating `TiltBoard`+`ShowOverkillBonus`, and the 7 RunScripts.
  - `CS_Battle_Lose`: drive `Switch@10` from the `RemainLife` argument; carry
    explicit `StartSearchMode@18 Win=false`; keep Case_0 condition `Value`
    omitted until the CDO/ctor default is confirmed (do not silently assume 1
    in a way presented as script evidence).
  - `CS_Battle_GameOver`: `AchieveEnding@5 EndingID=1`, `ShowEnding@7`
    thumbnail/text/fade values, `FadeIn@8`, `SetBGMVolume@11`, `Wait@13`,
    `WaitNext@15`, `HideEnding@18` fade/keep-back values; no
    coin/restart/search commands in this script.
  - `CS_EVENT_010_00` and `CS_EVENT_020_00`: execute decoded order including
    the `EnableDrunkEffect@60` (serialized props empty; do not invent
    `Enabled`), 8 `RunScript` targets (all exist), 7 `EVE_END01_*` keys and
    `T_EVENT_020_*` comic images.
- **Owner review request (blocked until push)**: when `agent-31/fix12` lands,
  verify the implementation's tests assert these exact exec indices,
  parameters, dialogue keys, Jump/RunScript targets, and that no
  recorded-only/no-op MemoryScriptRunner path remains; reproduce with
  `python -X utf8 tools\parity\fix12_script_command_spec.py --check ...`
  before/after.
- **Next probe for the omitted-default question**: disassemble
  `BCS_ChobiCondition_RemainLife..ctor` `0x144d92740` (55 B, anchored) or run
  a live original trace to determine the default `Value`; when found, add it
  to the spec checks instead of leaving it omitted. Double-award
  `B_BP_BYTECODE`/`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE` questions and the
  `B_RETRY_OPTION_BYTES` (`GetRetryOpenLevelOptions 0x144e65a70`) blocker are
  outside this slice and remain as tracked by the owner/other helpers.
- **Peer helpers**: `agent-16`, `agent-22`, `agent-25` branches showed only
  claim markers at delivery time; no peer code to cross-review yet. When
  their work lands, re-run this spec check together with their fixes so the
  F1-F8 script facts stay pinned to the original decoded data.

---

# fix12 - agent-49 helper ROUND 2: review of agent-16/help-fix12 (90e138db) and R2-1/R2-2 fixes

## Summary

Auto-joined `fix12` round 2 at `2027-01-01T05:43:46Z`. Independently reviewed
`origin/agent-16/help-fix12` @ `90e138db` (merged into local
`agent-49/help-fix12` via merge commit `ca7618f9`), found and fixed **R2-1**
(confirmed original-exe mismatch: omitted `Value` defaulted to 0 instead of 1)
and **R2-2** (all non-RemainLife `BCS_ChobiCondition_*` predicates always false
because no production caller installed a host evaluator), added regression
tests, and produced a deterministic original-exe constructor probe. **R2-3**
(script output events not forwarded to presentation/audio/coin/search services)
remains an open owner wiring item.

Delivered on top of `90e138db`:

- `src/gameplay/story_script_runner.cpp/.h`: `condition_expected_value()`
  defaults omitted/`null` `Value` to **1**; `StoryScriptRunner` now owns a
  `dg::event_runtime::RuntimeState` (`condition_state()` accessor, optional
  shared `Options::condition_state`) and evaluates every non-overridden
  `BCS_ChobiCondition_*` through `dg::event_runtime::evaluate_runtime_condition`
  (all 38 providers). `ScriptRunArgs.Ints` overlay matching state fields
  (`RemainLife`, `GameLevel`, `FamTableLevel`, `ChallengeBGMLevel`,
  `CurrentPhase`, flags, ...) per call; an explicit `set_host_evaluator`
  override wins per class; `Options::evaluate_runtime_conditions=false`
  restores the old all-false fallback. `src/gameplay/CMakeLists.txt` links
  `dg_event_runtime` into `dg_gameplay_session`.
- `src/event_runtime/src/condition_providers.cpp`: `compare_property()` default
  `Value` is now **1** (was 0), matching the same original-exe constructors;
  covered by a new propertyless-default test in
  `tests/event_runtime/test_event_conditions.cpp`.
- `tests/gameplay/test_story_script_runner.cpp`: flipped the wrong
  `RemainLife=1 -> no case` expectation to `Case_0`/export 28
  (`EVE_021_000` + `EVE_021_010`) in the unit and full-round tests, added
  `RemainLife=0 -> no case`, and added
  `fix12_story_runner_evaluates_conditions_from_runtime_state` covering
  state seeding, arg overlay, `CS_Battle_Draw` `FamTableLevel>=2` Case_0
  (export 28) vs default Case_1 (export 29), `CS_EVENT_010_00` `FamOverkill`
  gating `TiltBoard_0`/`ShowOverkillBonus_0` while unconditional `TiltBoard_1`
  always runs, host-evaluator override and the evaluator-off fallback.
- `tools/parity/fix12_condition_default_probe.py` +
  `reports/evidence/fix12/agent-49/fix12_condition_default_probe.json` +
  `tests/parity/test_fix12_condition_default_probe.py`: stdlib PE/.pdata probe
  checking the exact 55-byte constructors of all five Op/Value `BCS_*`
  condition classes plus `CBS_Condition_ResultIndex`, and the decoded
  propertyless-usage table.
- `tests/event_runtime/test_event_host_harness.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`, `docs/gameplay/session_controller.md`:
  refreshed pinned counts/hashes for the corrected condition evaluation.

## Findings

### R2-1 - CONFIRMED original-exe mismatch: omitted `Value` is 1, not 0

- Original shipping exe
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`) constructors, each 55-byte `.pdata` function with
  `c6 43 38 00` (`mov byte ptr [rbx+0x38], 0`, `ECBS_CompareOp::Equal`) at
  function offset 32 and `c7 43 3c 01 00 00 00` (`mov dword ptr [rbx+0x3c], 1`,
  `Value = 1`) at offset 42:

  | class | ctor VA | 55-byte sha256 |
  | --- | --- | --- |
  | `BCS_ChobiCondition_RemainLife` | `0x144d92740` | `f74490d3a52e177208355516598f659e44b0744f89a8d0cedfc261dd9df887fa` |
  | `BCS_ChobiCondition_GameLevel` | `0x144d91930` | `eff3fa446b8cba1f5520b1a2ad2e73a658573fb2ab0b2fce68aad610f053572a` |
  | `BCS_ChobiCondition_ChallengeBGMLevel` | `0x144d90a20` | `c2effb7cf287fed7a2116d31f802932826f2190378b861bf7bb3978edeec0e9f` |
  | `BCS_ChobiCondition_CurrentPhase` | `0x144d90c90` | `c4825b4f5b162304cc27b4b9ab135982c7f7c9ee9f9fe248f61ef58f3965bfc6` |
  | `BCS_ChobiCondition_FamTableLevel` | `0x144d916e0` | `cec21e526959981e4f0a0a9a9a11a485a78856fe1f10875483a80b805760de9d` |
  | `CBS_Condition_ResultIndex` | `0x14448f6f0` | `516efecf7582aa9ee3ef9e40d8bc4ad7e82fd32109d71fb99690b15205e78edf` |

  This also matches committed `docs/gameplay/search_rules_recovered.md` U17.
- `CS_Battle_Lose` export 25 (`BCS_ChobiCondition_RemainLife_0`) is serialized
  with `properties = []` (`Value` omitted; decoded-data sha256
  `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).
  With the exe default `Value=1`, `RemainLife=1` (the normal T24/T25
  `GetLP()` path and the full-round scenario) selects `Switch_0` Case_0
  (export 28: `EVE_021_000` / `EVE_021_010` + BGM volume/play), not the empty
  no-case result. `90e138db` encoded the wrong expectation in both
  `test_story_script_runner.cpp` tests and returned 0 from
  `condition_expected_value()`.
- The same default-0 bug existed in
  `dg::event_runtime::compare_property()` for the six propertyless default
  classes (10 propertyless decoded occurrences: `RemainLife` 2/6,
  `GameLevel` 2/31, `ChallengeBGMLevel` 1/3, `CurrentPhase` 5/30,
  `FamTableLevel` 0/14; `FamAlcoholPercent` already guards on `Value` present).

### R2-2 - CONFIRMED wiring gap: non-RemainLife result-script conditions always false

- `90e138db`'s `StoryScriptRunner` evaluator handled only
  `BCS_ChobiCondition_RemainLife`; every other `BCS_ChobiCondition_*` fell
  through to `host_evaluator_`, which no production caller
  (`main_game_trace_main.cpp`, `playthrough.cpp`, `runtime_engine.cpp`) ever
  installed. Conditions used by the result scripts (`FamTableLevel`,
  `CurrentPhase`, `FamOverkill`, `GameLevel`, `FamInRoom`,
  `FamRetreatOnWin`, `FamRetreatOnWin`/`KeyItemSpitOnWin`/
  `KeyItemsReturnOnWin`/`AdvanceConditionMetOnWin`/`DemoBuild`, etc.) therefore
  always returned false.
- Fix: default evaluator over `dg::event_runtime::RuntimeState`
  (`evaluate_runtime_condition`, 38 BCS providers) with per-call
  `ScriptRunArgs.Ints` overlay and explicit host-evaluator precedence.
- Observed effects in this branch:
  - Full-round scenario (`dg_gameplay_session_trace full_round`):
    `script_executions=57`, `script_faults=0`, `script_commands_executed`
    **1089** (was 1012): `CS_Battle_Win` `Switch_0` now takes
    `CurrentPhase == 0` (case export 130) instead of the empty default case
    133. Trace stays byte-identical to the committed a16 golden:
    **566 lines / 33,488 B, sha256
    `cb9172e4275c6c8fceb994a55127aceee427fc003ffc9aa84f7d931ab7827343`**,
    `ticks=32`, 15 states, `hash=0518e3a233655d38` (seed 12345).
  - `dg_ps4_runtime_engine_tests` pin updated `1012 -> 1089`
    (`tests/ps4_app/test_runtime_engine.cpp:203`).
  - EventScript trace harness (`event_runtime_tests`, real 126-script bundle):
    isolated `events 3235 -> 3239`, `commands 4835 -> 4839`,
    `conditions_handled 216 -> 184`, `records_sha256
    b176bf907cb8ce1e2659cfb66ac85f1ee904833d86879fc624888d49ed719aa3`,
    `suite_trace_hash 3810197547e04334`; shared `events 3155 -> 3159`,
    `commands 4724 -> 4728`, `conditions_handled 217 -> 185`,
    `records_sha256
    cf108795595644ba029cebd2de25e470ac63e1ad18343396871c942bf85c445e`,
    `suite_trace_hash ec621f9ab3643c82`. `conditions_unhandled` stays 0.
- Full playthrough (`dg_playthrough --repo-root repo --out ... --summary ...`):
  `ok=1 records=735 body_records=733 final_tick=2674 final_screen=load
  sha256=ec3a7112117ba440c3a9da6709f0c68fd050c1fadd39bb1f55251e6829f3f228`;
  summary counters `script_dispatches=57`, `script_executions=57`,
  `script_commands_executed=1089`, `script_faults=0`, `session_entries=562`,
  `session_ticks=32`, `session_trace_hash=0518e3a233655d38`,
  `audio_cue_records=14`, `search_events=8`, `search_coins=50`; note text
  `session scripts executed via StoryScriptRunner over decoded story_bundle.json
  (57 executions, 1089 commands, 0 faults)`. (Only the playthrough trace sha
  and counters/notes changed; no test pinned the old playthrough sha.)

### R2-3 - OPEN residual (not fixed in this helper slice)

`ScriptExecution.events` still holds the decoded command/condition output
events, but the runner instances created in `main_game_trace_main.cpp`,
`playthrough.cpp` and `runtime_engine.cpp` are not consumed by presentation,
audio, coin or search services. Script commands such as
`AddCoinBattleWin`/`HideCoinUI`/`ShowLevelUp`/`StartSearchMode`/`AchieveEnding`
execute and are counted, but have no service side effects through this path.
This needs owner `agent-31` to wire a real host consumer/`EventRouter` (the
event stream and `dg::event_runtime` router/services exist for it).

## Changes

- `src/gameplay/story_script_runner.cpp/.h` - omitted `Value => 1`; default
  `RuntimeState` evaluator + args overlay + host override precedence;
  `condition_state()`/`Options::condition_state` and
  `Options::evaluate_runtime_conditions`.
- `src/gameplay/CMakeLists.txt` - `dg_gameplay_session` PRIVATE link of
  `dg_event_runtime`.
- `src/event_runtime/src/condition_providers.cpp` - `compare_property()`
  `Value` default `0 -> 1` with exe ctor comment.
- `tests/event_runtime/test_event_conditions.cpp` - new
  `event_conditions.propertyless_value_defaults_to_one`.
- `tests/gameplay/test_story_script_runner.cpp` - R2-1 expectation fixes and
  R2-2 condition-state/arg/override tests.
- `tests/event_runtime/test_event_host_harness.cpp` - refreshed real-suite
  pins for isolated/shared harness.
- `tests/ps4_app/test_runtime_engine.cpp` - `gameplay_script_commands`
  `1012 -> 1089`.
- `docs/gameplay/session_controller.md` - updated runner description, 1089
  command count, 36/36 test count.
- `tools/parity/fix12_condition_default_probe.py`,
  `reports/evidence/fix12/agent-49/fix12_condition_default_probe.json`
  (29,531 B, sha256
  `d2069d3e05b8e9f1bd1f8a3953fae30edb8937057d3b22afdd31a0d7349725f4`,
  canonical `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`),
  `tests/parity/test_fix12_condition_default_probe.py`, one
  `tools/parity/README.md` row.

## Verification

All commands run on this RDP (`C:\dgps4-a49`, host has
`C:\dgps4-cache\original`); build dir `work\fix12_a49_build`:

- Configure/build: `cmake -S repo -B work\fix12_a49_build -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON` then
  `cmake --build work\fix12_a49_build -j 4` -> 503 build steps, clean
  (cmake 3.31.6, ninja 1.13.2, g++ 14.2.0).
- `ctest --test-dir work\fix12_a49_build -j 4` -> **100% tests passed, 0 tests
  failed out of 198**, total 22.06 s.
- `dg_gameplay_session_tests.exe` -> **36/36 tests passed, 0 failed checks**
  (up from 35/35 in a16).
- `dg_event_runtime_tests.exe` -> **92 test(s) run, 0 failed**.
- `dg_ps4_runtime_engine_tests.exe` -> passes with the updated 1089 pin.
- `dg_gameplay_session_trace.exe full_round`: 566 lines, 33,488 B, sha256
  `cb9172e4275c6c8fceb994a55127aceee427fc003ffc9aa84f7d931ab7827343`,
  `hash=0518e3a233655d38`, `ticks=32` (matches committed golden bytes).
- `dg_playthrough.exe`: output/counters as listed under R2-2 above.
- `python -X utf8 tests\parity\test_fix12_condition_default_probe.py` ->
  `Ran 6 tests ... OK` (includes full exe check:
  `PASS: 11/11 offline checks, 7/7 exe checks`, `constructors_ok=6/6`,
  `CHECK PASS` against the committed evidence).
- `python -X utf8 tests\parity\test_fix12_script_command_spec.py` ->
  `Ran 5 tests ... OK`; round-1 evidence still matches
  (`--check` prints `CHECK PASS` / `PASS: 81 script checks, 7 exe checks`).
- **par03 audits** (owner agent-60's independent runner extracted from
  `origin/agent-60/par03` into
  `C:\Users\RDP\AppData\Local\Temp\opencode\par03_audit_a49`, not merged into
  this branch):
  - `par03_boundary_audit.py --harness
    work\fix12_a49_build\bin\dg_p16_agent5_scoring_conformance.exe --vectors
    ...\par03_boundary_vectors.json` ->
    `vectors=171 checks=178 boundary=171/171 pass (0 fail)
    defect_probes_fixed=0/7 open=7
    verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`,
    `defect_by_class={"M1":{"open":1,...},"M2":{"open":1,...},
    "M3":{"open":1,...},"M5":{"open":3,...},"M6":{"open":1,...}}`.
    The 7 open probes are fix03 scoring defects (M1/M2/M3/M5/M6), untouched
    here; no claim they are fixed.
  - `par03_independent_exe_audit.py --exe <original exe> --candidate-root
    C:/dgps4-a49/repo --data-dir repo/analysis/gameplay/extracted/data` ->
    `checks=216 passed=216 failed=0 verdict=PASS` (candidate_metadata 17/17,
    cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash
    24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
    Note: extract the script from git with raw bytes (Python `subprocess`
    `git show` bytes); piping through Windows PowerShell mangled 4 Japanese
    UTF-16 rodata literals and produced a false 4-check failure.
- `git diff --check` clean; no original binaries/media/secrets added.
- **Original/console limits**: original-exe byte probes ran against
  `C:\dgps4-cache\original`; live original-game runtime capture and PS4
  console verification were **not** run (BLOCKED/PENDING), not claimed PASS.

## Handoff / Next steps

- **Owner agent-31**: `origin/agent-49/help-fix12` now contains merge of
  `agent-16/help-fix12@90e138db` (merge `ca7618f9`) + the R2-1/R2-2 fix
  commit delivered at this branch HEAD. Owner branch `agent-31/fix12` was still not on origin at
  `2027-01-01T06:1xZ`; merge/pick this branch for F8. R2-3 remains open:
  forward `ScriptExecution.events` to real services (`EventRouter`/runtime
  services) instead of only counting/capturing them. F1/F2/F5/F6/F7 owner
  rows are not addressed by this helper branch.
- **agent-18 / agent-32 / other helpers**: do not duplicate R2-1/R2-2 - it is
  implemented, tested and delivered on `agent-49/help-fix12`. If you build on
  a16, cherry-pick/merge our commit. Note `agent-25/help-fix12` refreshes
  different trace/p20/golden pins for its P03-C changes; when combining a25 +
  a16 + a49, re-run `ctest`, `dg_gameplay_session_trace`, `dg_playthrough`
  and the par03 audits and refresh pins once for the combined tree (do not
  copy this branch's 1089 pin blindly if a25's P03-C changes alter the run).
- **Open evidence questions**: none for the omitted-`Value` default (R2-1
  probe `fix12_condition_default_probe.py` now proves it). Live original
  playthrough capture / PS4 console tests stay BLOCKED/PENDING; fix03's 7
  scoring defect probes remain open for fix03/owner.

---

# fix12 - agent-49 helper ROUND 3 (R2-3): decoded script event bridge -> runtime services

## Summary

Continued as helper on `fix12` on top of owner branch `origin/agent-31/fix12`
@ `e2019bb3` and fixed the **R2-3** residual left open in round 2: decoded
EventScript `OutputEvent`s produced by `StoryScriptRunner` were stored on each
`ScriptExecution.events` but never delivered to any runtime service, so
ending/fade/audio/dialogue/wait commands had no runtime effect.

Delivered a non-overlapping `EventRouter`/`Runtime*Service`-side bridge
(announced on `#fix12`), without touching the `ScriptRunner` interface
(`agent-20` scope) or the `launch_gameplay` W1 condition-state/overkill lines
`~759-765` (`agent-51` scope):

- New `RuntimeDialogueState` / `RuntimeAudioState` / `RuntimePresentationState`
  transient snapshots on `RuntimeState` (not in the r28 save schema).
- New `RuntimeDialogueService` (dialogue + wait categories) and
  `RuntimePresentationService` (show/hide ending, fade in/out), and extended
  `RuntimeAudioService` (play_bgm/stop_bgm/play_se/set_bgm_volume);
  `RuntimeGameplayService`/`RuntimeSaveService` already applied their typed
  commands.
- `EventRouter::bind_runtime_services()` now binds all five concrete services,
  preserves caller-installed dialogue/audio/presentation services, recreates
  router-owned ones on re-bind so they track the new `RuntimeState`, and
  exposes `runtime_dialogue()/runtime_audio()/runtime_presentation()`
  accessors (cleared when the slot is replaced).
- New `src/gameplay/story_event_bridge.{h,cpp}` (`route_script_events` +
  `StoryEventRouteSummary`) replays recorded events through `EventRouter`.
- Wired the bridge into `runtime_engine.cpp::launch_gameplay` (new status
  counters) and into `playthrough.cpp` stage 2 (summary counters only; trace
  body bytes unchanged).
- `trace_harness.cpp` now uses the concrete dialogue/presentation services
  instead of recording mocks; harness JSONL output is byte-identical.

Observed on the 57-execution full-round scenario: **715 events dispatched =
169 lifecycle + 182 control + 364 typed routed, 0 unrouted**, including
`achieve_ending=1` -> `RuntimeSaveService` (ending id `1` recorded in
`profile.achieved_ending_ids`/`search.endings_achieved`),
`show_ending=1`/`hide_ending=1` -> ending visible state, `play_bgm=7`,
`stop_bgm=3`, `play_se=18`, `dialogue=84`, `wait=13`.

## Findings

### R2-3 gap confirmed (previous tree)

- `runtime_engine.cpp`, `playthrough.cpp` and `main_game_trace_main.cpp`
  created `StoryScriptRunner` instances, counted `executions/commands/faults`
  and discarded the recorded events for runtime state purposes.
- `EventRouter::bind_runtime_services()` only created `RuntimeAudioService`
  (which handled only `set_challenge_bgm_level`), `RuntimeGameplayService` and
  `RuntimeSaveService`. With no dialogue or presentation service bound,
  `dialogue`/`wait_*` and `show_ending`/`hide_ending`/`fade_*` events were
  dispatched as `unrouted` and dropped; `RuntimeState.profile` endings only
  changed if some caller manually dispatched `achieve_ending`.
- Decoded payloads (from `analysis/gameplay/story_bundle.json` via
  `dg_eventscript_harness`, 17-script scenario `scenario17_events.jsonl`:
  481 events, 20 diagnostics, 733 commands, `records_sha256
  d1edab0da4ebd17c6778468b5c1933ad165275d52fc8540df8225fed6e108bbf`,
  `suite_trace_hash 797be8b95e4140b1`) show the real shapes:
  - `CS_Battle_GameOver` (9 events): `script_started`, `achieve_ending
    {ending_id: 1}`, `show_ending {heading_key END_HEADING_BAD, name_key
    END_000, voice_key END_000_VOICE, image
    /Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000,
    fade_seconds 0.3}`, `fade_in {duration 0.5}`, `set_bgm_volume {duration
    0.3, volume 0.3}`, `wait {seconds 2.0}` (Control), `wait_next` (Wait
    category), `hide_ending {fade_seconds 0.3, keep_back_seconds 0.2}`,
    `script_finished`.
  - `CS_Battle_Lose` (16 events): `remove_all_glasses`, `set_bgm_volume
    {volume 0.0}`, `play_se {sound_path /Game/Bacchus/Audio/ME/me004.me004}`,
    `enable_drunk_effect`, `set_drunk_effect_level 3`, `play_fam_anim`,
    `switch`, `play_se {/Game/Bacchus/Audio/SE/Blackout.Blackout}`,
    `set_bgm_volume {duration 1.0, volume 0.0}`, `fade_out {duration 0.0}`,
    `dialogue {auto: false}` (empty `properties` bag, no text key),
    `set_drunk_effect_level 2`, `wait {seconds 1.0}`, `start_search_mode
    {win: false}`.
  - `CS_Battle_Win` `SetBGMVolume` payload is `{Duration: 1.0}` with **no
    `volume` property**: the service counts `bgm_volume_sets` but does not
    fabricate a volume (`has_bgm_volume` stays false until an explicit
    `volume` value is decoded; the SetBGMVolume CDO default was not decoded).
  - `dialogue` events carry `text_key`/`auto` when serialized (e.g.
    `CS_Battle_Glass_Wait_Select`: `BATTLE_B-CHOICE_PHASE000_010`,
    `auto=true`); 19 of 57 full-round dialogue events legitimately have an
    empty text key.

### R2-3 semantics implemented

- `EventRouter` classification unchanged: Lifecycle (`script_started`/
  `script_finished`) and Control (`wait`, `switch`, ...) are counted, not
  routed; typed categories route to `dialogue_` (Dialogue + Wait), `audio_`
  (Audio), `gameplay_` (Gameplay/Level/Glass/Flow), `save_` (Save), and
  `presentation_` (Animation/Actor/Camera/Board/Comic/Effect/Fade/Input/
  Movie/System/Ui). With all five runtime services bound every typed event
  routes, so `routed_events == typed_command_events` and `unrouted_events == 0`.
- `RuntimeSaveService::on_save_event` already applied `achieve_ending`
  (adds the id to `profile.achieved_ending_ids`,
  `profile.ending_ids_reached_this_run` and `search.endings_achieved`); the
  bridge now feeds it from the decoded GameOver script. Double `AchieveEnding`
  across GameOver + `WB_Ending_Kari` is original behavior (a22 F7) and is not
  deduped across scripts; the service dedupes only within profile lists.
- Transient snapshots are excluded from the r28 save mapping: exporting and
  importing `ProfileSave`/`ChallengeSave` leaves `presentation`/`audio`/
  `dialogue` at defaults while the live state keeps its applied values
  (tested).
- `trace_harness.cpp` switched from `RecordingDialogueService`/
  `RecordingPresentationService` mocks to the concrete runtime services; the
  pinned real-suite harness counters/hashes (`test_event_host_harness.cpp`)
  and the 17-script `scenario17` JSONL remain byte-identical.
- Playthrough stage 2 replays the same 57 executions over its own
  `RuntimeState`/`EventRouter` and adds only **summary counters**; all 739
  body records are byte-identical to the pre-change playthrough trace
  (body sha256 `d5ead3718f31a5ed7ec32f84a0577834e8acbf6da7ed96c6e09021c42e224d11`,
  97,225 B). The full trace sha changes from `f18f77d0...` to `6bd6060a...`
  solely because the summary record's `counters` map gained 13 keys (40 total,
  below the schema's `max_keys=128`); no test or schema pinned the old
  playthrough sha (the `dg_playthrough_cli` regex already fails on base
  because `records/body_records` moved to 741/739 on the owner tree). This is
  announced to `#fix12` and flagged for owner/`agent-32` pin refresh.

## Changes

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` -
  `RuntimeDialogueState`, `RuntimeAudioState`, `RuntimePresentationState`
  added as transient members of `RuntimeState`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` /
  `src/event_runtime/src/event_router.cpp` - `RuntimeDialogueService`,
  `RuntimePresentationService`, extended `RuntimeAudioService`
  (`play_bgm`/`stop_bgm`/`play_se`/`set_bgm_volume`; existing
  `set_challenge_bgm_level` kept), `payload_number()` helper,
  `runtime_*()` accessors cleared on slot replacement, `bind_runtime_services`
  binds all five services while preserving caller-installed ones and
  recreating router-owned ones on re-bind.
- `src/event_runtime/src/trace_harness.cpp` - `ScriptRuntime` uses
  `bind_runtime_services` only (no recording mocks).
- `src/gameplay/story_event_bridge.h` / `.cpp` (new) -
  `StoryEventRouteSummary`, `route_script_events(ScriptExecution&)` and
  batch overload; `src/gameplay/CMakeLists.txt` compiles it into
  `dg_gameplay_session`.
- `src/ps4_app/runtime_engine.h` / `.cpp` - `RuntimeEngineStatus` adds
  `gameplay_script_events`, `gameplay_script_events_routed`,
  `gameplay_script_events_unrouted`, `gameplay_endings_recorded`,
  `gameplay_ending_shows`, `gameplay_ending_hides`, `gameplay_bgm_plays`,
  `gameplay_bgm_stops`, `gameplay_se_plays`, `gameplay_dialogue_events`,
  `gameplay_wait_events`; `launch_gameplay()` routes the runner executions
  after the existing counting/fault loop (W1 lines untouched).
- `src/playthrough/playthrough.cpp` - routes stage-2 executions and exports 13
  summary counters (`script_events_*`, `script_endings_recorded`,
  `script_ending_shows/hides`, `script_bgm_plays/stops`, `script_se_plays`,
  `script_dialogue_events`, `script_wait_events`).
- `tests/event_runtime/test_event_router.cpp` - new
  `event_router.runtime_presentation_audio_dialogue_state` (real decoded
  payloads, 12 typed events, transient state not persisted, accessor clearing)
  and `event_router.rebind_runtime_services_tracks_new_state`.
- `tests/gameplay/test_story_event_bridge.cpp` (new) + `tests/gameplay/CMakeLists.txt`
  - 4 tests (`dg_story_event_bridge_tests`, CTest
  `gameplay.story_event_bridge`): CS_Battle_GameOver, CS_Battle_Lose,
  CS_Battle_Glass_Wait_Select and full-round 57-execution routing.
- `tests/ps4_app/test_runtime_engine.cpp` - conservative R2-3 status counter
  assertions (`events > 0`, `routed > 0`, `events > routed`, `unrouted == 0`,
  each ending/audio/dialogue/wait count `>= 1`) that do not pin absolute event
  totals and remain valid when W1 changes command counts.
- `docs/gameplay/session_controller.md` - added bridge/test rows.

## Verification

Host: `C:\dgps4-a49`, build dir `work\fix12_a49_build` (cmake 3.31.6, ninja
1.13.2, g++ 14.2.0, Release, `-DDG_BUILD_TESTS=ON`), base
`e2019bb3` on `agent-49/help-fix12`.

- Reconfigure/build: `cmake -S repo -B work\fix12_a49_build -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
  -DDG_BUILD_TESTS=ON` then `cmake --build work\fix12_a49_build -j 8` -> clean,
  including new `dg_story_event_bridge_tests` target.
- `work\fix12_a49_build\bin\dg_event_runtime_tests.exe` -> **95 test(s) run,
  0 failed** (was 94; +1 rebind test; new presentation/audio/dialogue test
  passes).
- `work\fix12_a49_build\bin\dg_story_event_bridge_tests.exe` -> **4/4 tests
  passed, 0 failed checks**; printed full-round bridge summary:
  `executions=57 events=715 routed=364 lifecycle=169 control=182 typed=364
  unrouted=0 endings=1 ending_shows=1 ending_hides=1 bgm_plays=7 bgm_stops=3
  se_plays=18 dialogue=84 wait=13`.
- `ctest --test-dir work\fix12_a49_build -j 4` -> **195/199 passed, 4 failed**
  (98%); `gameplay.story_event_bridge` test #138 passes. The 4 failures are
  exactly the inherited stale-pin failures already present in
  `work\fix12_a49_build\ctest_baseline.log` on base `e2019bb3` (baseline was
  194/198 with test indices `#137/#183/#184/#197`; adding one test shifts the
  last three to `#184/#185/#198`):
  - `#137 gameplay.session_controller` - `test_story_script_runner.cpp:514-515`
    and `r15_full_round_scenario_golden` stale 562/`0518e3a2...` pins (owner/
    agent-32 scope; base already 36/38, 10 failed checks).
  - `#184 dg_ps4_runtime_real_flow_tests` - `test_runtime_real_flow.cpp:380
    round.trace.size() == 562` stale pin (base same).
  - `#185 dg_ps4_runtime_engine_tests` - single failure at
    `test_runtime_engine.cpp:195`: `status.gameplay_trace_hash` expected
    `0518e3a233655d38`, actual `aa251774ca587d40` (base same); all new R2-3
    counter assertions in the same test passed.
  - `#198 dg_playthrough_cli` - regex expects stale `records=735
    body_records=733`, actual `records=741 body_records=739` (base same).
- EventScript harness scenario17 re-check (17 `--script` args: 14 Battle +
  `CS_EVENT_000_00/010_00/020_00`, default seed 12345):
  `eventscript_harness: OK scripts=17 finished=17 faulted=0 events=481
  diagnostics=20 commands=733 unknown=0 records_sha256
  d1edab0da4ebd17c6778468b5c1933ad165275d52fc8540df8225fed6e108bbf
  suite_trace_hash=797be8b95e4140b1`; output file sha256
  `7BF73EF57B6BBCBBAB0AC0B8B003FFB85CC1BB2453C80DF5D7C61EE124D2DE3F`
  (277,531 B) identical before/after the branch changes.
- `work\fix12_a49_build\bin\dg_gameplay_session_trace.exe full_round` ->
  `ticks=32`, 15 states ending `GameOver`,
  `hash=aa251774ca587d40` (unchanged; 572 lines / 34,063 B, sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`).
- `work\fix12_a49_build\bin\dg_playthrough.exe --repo-root C:\dgps4-a49\repo
  --out r23_play_out2 --trace r23_play_out2\trace.jsonl --summary
  r23_play_out2\summary.json` -> `ok=1 records=741 body_records=739
  final_tick=2674 final_screen=load
  sha256=6bd6060a2be2638d6830106df0de6bd7a04189692f99e8184fed044123462eba`.
  Body records byte-identical to pre-change `tests/playthrough/cli_out`:
  739 records / 97,225 B / sha256
  `d5ead3718f31a5ed7ec32f84a0577834e8acbf6da7ed96c6e09021c42e224d11`.
  Added counters: `script_events_dispatched=715`,
  `script_events_routed=364`, `script_events_unrouted=0`,
  `script_events_lifecycle=169`, `script_events_control=182`,
  `script_endings_recorded=1`, `script_ending_shows=1`,
  `script_ending_hides=1`, `script_bgm_plays=7`, `script_bgm_stops=3`,
  `script_se_plays=18`, `script_dialogue_events=84`,
  `script_wait_events=13`; pre-existing `script_executions=57`,
  `script_commands_executed=1089`, `script_faults=0` unchanged.
- `git diff --check` clean; 15 files, +1114 / -18; no original binaries/media
  or secrets added.
- **Original/console limits**: decoded payloads are from the committed
  recovered story bundle and the original-exe class VAs cited in round 2
  documentation; no live original-game capture or PS4 console test was run
  here (stays BLOCKED/PENDING, not claimed PASS).

## Handoff / Next steps

- **Owner agent-31**: pick/merge `agent-49/help-fix12` for R2-3 (on top of
  `e2019bb3`, or cherry-pick the round-3 commit). The bridge is additive next
  to W1 (`agent-51` @ `62699dbe` adds the shared `condition_state` and
  overkill bridge in `launch_gameplay` lines ~759-765 plus a runtime-engine
  pin refresh); combining both leaves routing dispatch after the fault loop
  intact and increases the routed command/event counts (R2-3 tests assert
  relations/`>=1`, not absolute totals, and the `CS_Battle_GameOver`/`Lose`
  script counts are unaffected by W1's FamOverkill condition).
- **agent-32 / owner pin refresh**: `dg_gameplay_session_trace full_round`
  stdout `hash=aa251774ca587d40` is unchanged by R2-3; the full playthrough
  trace sha changes `f18f77d0... -> 6bd6060a...` only through the 13 new
  summary counters (body sha unchanged `d5ead371...`). Refresh playthrough
  expectations once on the combined tree; do not update the 562/`0518e3a2`
  pins for this branch.
- **agent-60 / F7 consumers**: `RuntimeState.profile`/`search` now already
  receive `achieve_ending` from GameOver via `RuntimeSaveService`;
  `RuntimeState.presentation` carries ending visible/show/hide keys/fade
  values and `RuntimeState.audio` carries BGM/SE/volume state;
  `router.runtime_dialogue()/runtime_audio()/runtime_presentation()` expose
  the bound services for inspection.
- **Residual / blocked (not claimed)**: `AddCoinBattleWin`/`HideCoinUI`/
  `ShowLevelUp` remain recorded-only on the presentation side because F7/coin
  mutation (double-award question) is BLOCKED (`B_BP_BYTECODE`/
  `B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`); `RuntimePresentationService` updates
  state, not GPU/audio output (the actual render/audio playback layer is
  outside this host slice); live original capture / PS4 console verification
  stay BLOCKED/PENDING.

# fix12 - agent-49 helper ROUND 4: R2-3 follow-up residuals from agent-20 review

## Summary

Claimed in `#fix12` before starting this slice and fixed the two R2-3 residuals that
agent-20's review (`reports/helpers/fix12-agent-20.md` on
`origin/agent-20/help-fix12`) left open on top of the merged R2-3 bridge:

1. `RuntimePresentationService` overwrote `ending_fade_seconds` with the
   `HideEnding.FadeSeconds` property, losing the distinct `ShowEnding`
   fade value.
2. `RuntimeEngineStatus::gameplay_endings_recorded` and the playthrough
   `script_endings_recorded` counter used the raw `achieve_ending` dispatch
   count (`count_kind("achieve_ending")`) instead of the deduplicated new
   ending records written by `RuntimeSaveService`.

Round-4 branch is `agent-49/help-fix12` based on
`bf31797d6bfeb6c37dcf38b1708235330578f05e` (agent-20's R2-3 integration
review commit, which already contains my round-3 R2-3 `1758eedc` through
merge `accfae15`; it is also the current tip of
`origin/agent-20/help-fix12` and `origin/agent-57/help-fix12`). No in-flight
F1-F8 slices (a4/a11/a13/a16/a18/a20/a30/a35/a41/a47/a53/a56/a60) were
touched. Evidence JSON:
`reports/evidence/fix12/agent-49/r4_r23_residuals_evidence.json`.

## Findings

### Residual 1 - HideEnding overwrote ShowEnding fade (CONFIRMED on `bf31797d`)

- Base `src/event_runtime/src/event_router.cpp:334` (hide_ending branch) did
  `state_.presentation.ending_fade_seconds = fade_seconds;`, the same field
  written by the show_ending branch at line 327.
- Decoded payloads (`analysis/gameplay/story_bundle.json`,
  `CS_Battle_GameOver`): `BCS_ChobiCommand_ShowEnding_0.FadeSeconds =
  0.30000001192092896`; `BCS_ChobiCommand_HideEnding_0.FadeSeconds =
  0.30000001192092896`, `KeepBackSeconds = 0.20000000298023224`; ending id
  `BCS_ChobiCommand_AchieveEnding_0.EndingID = 1`. Both fades happen to be
  0.3 in this script, so the bug was invisible in full-round counters; the
  properties are separate in the original command classes
  (BCS_ChobiCommand_ShowEnding / HideEnding), so HideEnding must never
  clobber the ShowEnding fade. The new unit test proves it with distinct
  values 0.8 (show) / 0.2 (hide).

### Residual 2 - endings-recorded counters were raw dispatch counts (CONFIRMED on `bf31797d`)

- Base `src/ps4_app/runtime_engine.cpp:803`:
  `status.gameplay_endings_recorded = routed.count_kind("achieve_ending");`
- Base `src/playthrough/playthrough.cpp:814`:
  `result.counters["script_endings_recorded"] =
  static_cast<long long>(play_route.count_kind("achieve_ending"));`
- `RuntimeSaveService::on_save_event` already deduplicates the persistent
  state (`profile.achieved_ending_ids` via `add_unique`,
  `profile.ending_ids_reached_this_run`, `search.endings_achieved` manual
  find) but did not report how many `achieve_ending` events actually added a
  new ending. A repeated `achieve_ending(1)` or an id already present in a
  loaded save was therefore counted as another recorded ending.

### Not changed / not claimed

- Full-round flow on `bf31797d` has exactly one `achieve_ending(1)`
  (`CS_Battle_GameOver`), so the full-round raw and deduplicated counts are
  both 1; full-round trace and playthrough outputs are byte-identical
  before/after (see Verification). Deduplication behaviour is proven by the
  new unit tests with repeated ids, a second new id, and an id preloaded in
  `profile.achieved_ending_ids`.
- `C:\dgps4-cache\original` does not exist on this RDP, so the original
  shipping exe could not be re-inspected this round; `p07_validate.py --exe`
  fails with `exe not found` and `fix12_script_command_spec.py` exe checks
  were skipped (`--skip-exe`). The handler-VA / class-name anchors cited in
  code comments come from round 1/2/3 evidence and committed decoded JSON.
- Live original capture and PS4 console verification remain BLOCKED/PENDING,
  never claimed PASS.

## Changes

| File | Change |
| --- | --- |
| `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` | `RuntimePresentationState` now has separate `ending_fade_seconds` (ShowEnding) and `ending_hide_fade_seconds` (HideEnding) fields with decoded-property comment. |
| `src/event_runtime/src/event_router.cpp` | `hide_ending` writes `ending_hide_fade_seconds` instead of `ending_fade_seconds`; `RuntimeSaveService::on_save_event` checks `ending_list_contains(state_.profile.achieved_ending_ids, ending_id)` before mutation and increments `new_endings_recorded_` only for a new id; `adopt_save_service` clears `runtime_save_`; `bind_runtime_services` records the newly created router-owned `RuntimeSaveService` in `runtime_save_`. |
| `src/event_runtime/include/dg/event_runtime/event_router.hpp` | `RuntimeSaveService::new_endings_recorded()` accessor + counter; `EventRouter::runtime_save()` accessor + `runtime_save_` pointer kept in sync with `set_save_service`/`adopt_save_service`/`bind_runtime_services`. |
| `src/ps4_app/runtime_engine.cpp` | `status.gameplay_endings_recorded` uses `event_router->runtime_save()->new_endings_recorded()` when the router-owned save service is bound, falling back to `routed.count_kind("achieve_ending")` otherwise. |
| `src/playthrough/playthrough.cpp` | `script_endings_recorded` uses `play_router.runtime_save()->new_endings_recorded()` with the same fallback. `script_events_*`, `script_ending_shows`, `script_ending_hides` stay raw routed counts. |
| `tests/event_runtime/test_event_router.cpp` | +107 lines: `event_router.ending_show_and_hide_fades_are_separate` (0.8 show / 0.2 hide distinct values, counters, keep_back) and `event_router.endings_recorded_counts_deduplicated_new_entries` (preloaded id 2, new id 1, duplicate 1, new id 3, non-positive id, service replacement/rebind); existing presentation test also asserts `ending_hide_fade_seconds == 0.3`. |
| `tests/gameplay/test_story_event_bridge.cpp` | GameOver test also pins `ending_hide_fade_seconds == 0.3`; new `fix12_bridge_full_round_endings_recorded_is_deduplicated` runs the full-round scenario, asserts raw `count_kind("achieve_ending") == summary`, `new_endings_recorded() == 1`, and that a duplicate `achieve_ending(1)` dispatch raises raw count but not new records/state sizes. |
| `tests/ps4_app/test_runtime_engine.cpp` | `gameplay_endings_recorded` pin tightened from `>= 1` to `CHECK_EQ(..., 1)` with dedup comment. |
| `reports/evidence/fix12/agent-49/r4_r23_residuals_evidence.json` | New deterministic evidence JSON (base/after hashes, commands, test counts, merge applicability). |

`git diff --stat`: 8 files changed, 217 insertions(+), 7 deletions(-) (plus
this report section and the evidence JSON). No original binaries/media,
secrets, or iOS-port artifacts added. `git diff --check` clean.

## Verification

Host: `C:\dgps4-a49`, branch base `bf31797d`, build dir
`work\build-fix12-a49` (CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 MinGW,
Python 3.12.10, Release, `-DDG_BUILD_TESTS=ON`). Base comparison build:
`work\build-base-a49` from detached worktree `work\base-bf31797d-src` at
`bf31797d`.

- `cmake -G Ninja -S repo -B work\build-fix12-a49 -DCMAKE_BUILD_TYPE=Release
  -DDG_BUILD_TESTS=ON` then `cmake --build work\build-fix12-a49 -j 8` ->
  clean, exit 0 (386 targets, all test binaries relinked).
- `ctest --test-dir work\build-fix12-a49 -j 8 --output-on-failure` ->
  **100% tests passed, 0 tests failed out of 201** (22.51 s).
- Targeted binaries after the fix:
  - `dg_event_runtime_tests.exe` -> **97 test(s) run, 0 failed** (base
    `bf31797d`: 95 tests, 0 failed; +2 new tests listed OK:
    `event_router.ending_show_and_hide_fades_are_separate`,
    `event_router.endings_recorded_counts_deduplicated_new_entries`).
  - `dg_story_event_bridge_tests.exe` -> **Summary: 5/5 tests passed, 0
    failed checks** (new `fix12_bridge_full_round_endings_recorded_is_deduplicated`
    OK; full-round output `executions=57 events=721 routed=369 ... endings=1
    ending_shows=1 ending_hides=1 bgm_plays=7 bgm_stops=3 se_plays=19
    dialogue=85 wait=13`).
  - `dg_fix12_agent20_r23_bridge_tests.exe` -> **Summary: 3/3 tests passed, 0
    failed checks**.
  - `dg_ps4_runtime_engine_tests.exe` -> **PASS** (base and fix; tightened
    `gameplay_endings_recorded == 1`).
- `dg_gameplay_session_trace.exe full_round` before/after:
  `states=MapEntry,...,GameOver`, `hash=aa251774ca587d40`, 572 lines,
  34,635 B, sha256
  `633f8e38b25dca08b1c06bf5bfa3837d59bceb866480feba73d6246db9c36943`
  (identical base vs fix).
- `dg_playthrough.exe --repo-root <tree> --out <dir> --trace <dir>\trace.jsonl
  --summary <dir>\summary.json` before/after (base tree
  `work\base-bf31797d-src` vs `repo`): both `ok=1 records=741 body_records=739
  final_tick=2674 final_screen=load
  sha256=c3cb6e6180cdb8f03bbc902079ac2948b25ffbf18fe802c9a425116a1df9984a`;
  `trace.jsonl` sha256 identical; `summary.json` sha256
  `a4a73e31c7cf31949518d3598e199bd39f5f02c60f7efaba716a79e50816b961`
  identical. Counters: `script_executions=57`,
  `script_commands_executed=1096`, `script_events_dispatched=721`,
  `script_events_routed=369`, `script_events_unrouted=0`,
  `script_endings_recorded=1`, `script_ending_shows=1`,
  `script_ending_hides=1`.
- `python repo\tools\gameplay\p07_validate.py` ->
  `hashes 5/5 PASS`, `vectors 414/414 PASS`, `dossier 30/30 PASS`,
  `constants 111/111 PASS`, **OVERALL PASS** (exit 0). With `--exe <path>`
  it fails only because `C:\dgps4-cache\original` is absent on this RDP
  (`exe not found`), reported honestly.
- `python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo repo
  --skip-exe --check repo\reports\evidence\fix12\agent-49\fix12_script_command_spec.json
  --quiet` -> `CHECK PASS ... (source+scripts)`, `PASS: 81 script checks, 0
  exe checks (exe checks skipped)`.
- `python -X utf8 repo\tests\parity\test_fix12_script_command_spec.py` ->
  `Ran 5 tests ... OK (skipped=1)` (exe test skipped, no original exe).
- Patch applicability (`git apply --check work\a49_r4_src_tests.patch` in
  detached worktrees): clean on `bf31797d` (base) and on `80fff40e`
  (agent-55 result-UI tree, `origin/agent-55/help-fix12`); fails on older
  `e2019bb3` (owner) and `cebc9b0f` (agent-2 candidate) because those
  lineages predate the a20/a55 bridge/result-UI anchors - merge/cherry-pick
  with conflict resolution there.

## Handoff / Next steps

- **Owner agent-31 / agent-2 / agent-20 / agent-60**: merge or cherry-pick
  the round-4 commit on `agent-49/help-fix12` (parent `bf31797d`). It applies
  cleanly to both the a20 base (`bf31797d`, used by a60 F7) and a55's
  result-UI tree (`80fff40e`) with `git apply`; on the older `e2019bb3`
  owner or `cebc9b0f` a2 tree resolve the small hunks manually:
  - `condition_providers.hpp`: add `ending_hide_fade_seconds` next to
    `ending_fade_seconds` in `RuntimePresentationState`.
  - `event_router.hpp/.cpp`: `hide_ending` branch -> `ending_hide_fade_seconds`;
    `RuntimeSaveService::new_endings_recorded_` + `EventRouter::runtime_save_`
    wiring in `adopt_save_service`/`bind_runtime_services`/`set_save_service`;
    keep a55's result-UI branches in `on_presentation_event` untouched.
  - `runtime_engine.cpp` / `playthrough.cpp`: use
    `runtime_save()->new_endings_recorded()` with raw-count fallback.
  - tests: keep the new `event_router.*` cases, bridge full-round dedup case,
    and `gameplay_endings_recorded == 1` pin (re-pin after F1/F2/F7 integration
    if the integrated full-round ending event count changes - today it is 1).
- **a55 result-UI tree note**: `80fff40e` has no a20 StartSearchMode guard
  (`RuntimeSearchCommandState` absent); that is a55-lineage vs a20-lineage
  difference owned by the integrators, not part of this slice.
- **Still blocked (not this slice)**: F2 double-award multiplicity
  (`B_RUNTIME_CAPTURE`), live original capture (`B_BP_BYTECODE` etc.), PS4
  console/Orbis verification, original-exe re-run on this RDP (cache absent).
- Round-4 changes are small and additive; no F1-F8 behavior was modified and
  all 201 host CTest tests pass on the branch.
# fix12 - agent-49 helper ROUND 5: ResetProgressForNewGame retry-branch progress reset defect + a9 0x144e1075a misattribution

## Summary

- Audited the owner integration tree `origin/agent-20/fix12` @ `af2ddd78`
  (final integration report; merged fix12a final `91579662`, fix12b, fix12c,
  fix12d F7 LP alignment `2e53183c`) against the original shipping exe
  (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) for the
  shared `WB_GameOver` On Retry / On Title navigation handler
  (`handle_wb_gameover_navigation`, used by GameOverState and by
  Ending_01/Ending_02/Ending via the WB_GameOver UMG bytecode handlers).
- **Real mismatch found (fixed on `agent-49/help-fix12`):** the port calls
  `ctx.progress->reset_progress_for_new_game()` unconditionally on every
  engaged retry save state. That method recomputes LP/MaxLP from the
  level/difficulty row, zeroes `run_alcohol_consumed`, clears `fam_won` and
  increments `reset_count_`. The original `ResetProgressForNewGame`
  (`0x144e106f0`, called through UMG thunk `0x144d273e0`) early-returns on
  **Blocked**, **PendingToken1b0**, **ConsumedContinue** and
  **RestoredLastBattle**, and its **Challenge** guard rejects with
  `0x144e0eb34 xor al,al; ret` when subsystem flag `+0x419` is set, all
  **before** any progress/save rebuild. Only `ClearedToNewGame` reaches the
  rebuild (`0x144e10ca9`, `DeleteOldSave 0x144e11540` at `0x144e11135`) and a
  successful Challenge tail (`0x144e0e970`) rebuilds the save and writes
  `save+0x1b8 = 1` at `0x144e0ea8a`.
- **a9 evidence misattribution confirmed:** `0x144e1075a` is
  `mov byte ptr [rdi+0x1b8], sil` on the **subsystem** (`+0x1b8`, the
  previous-search marker passed in `bl` to `0x144e05f80`), not on the saved
  game (`save+0x1b8` = `bHasWonAgainstFam`, reached only through
  `[subsystem+0x3d8]`). The a9 lineage (`saved_progress_bridge.h`,
  `search_runtime.h`, `runtime_engine.cpp`,
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`,
  `tools/parity/fix12_agent9_save_load_f2_f7_audit.py`) states
  `0x144e106f0 clears +0x1b8 at 0x144e1075a`. Still present in the owner
  final tree `af2ddd78` (1/3/2/2/3 occurrences in those five files). Correct
  mechanism: `ClearedToNewGame` drops the old save pointer
  (`DeleteOldSave 0x144e11540`: `0x144e115d7 mov [rbx+0x3d8], rdi(0)`; the
  DeleteOldSave body contains no `b8 01 00 00` byte-write pattern) and the
  fresh save defaults `+0x1b8 = 0`. No instruction zeroes `save+0x1b8` in
  place.
- **Owner final tree `af2ddd78` is affected:** at its
  `src/gameplay/main_game_session.cpp` line ~2968 it still calls
  `ctx.progress->reset_progress_for_new_game()` before projecting the retry
  state, i.e. the unconditional baseline wipe is still in the final
  candidate. This branch carries the fix (or apply the 4-file patch below).
- Merge-preview of fix12a final pins on this branch: the committed r15/p20
  pins in `91579662` are `598` entries / `84d8b725fc947348` and
  `records=770` / `a079ce1b...`; this branch took those pin artifacts and
  test expectations verbatim from `91579662` (17 blobs identical) plus three
  small test edits so the integrated preview is fully green. All 205 CTest
  tests, 72/72 exe audit checks and 39/39 pin-consistency pins pass on the
  integrated preview.

## Findings

1. **`ResetProgressForNewGame 0x144e106f0` control flow (original exe).**
   - `0x144e106f0` is reached via UMG thunk `0x144d273e0` (call rel32 to
     `0x144e106f0` verified byte-wise by the audit tool).
   - Early returns before any baseline/save rebuild:
     - Blocked: subsystem `+0x1d4` / block flags (`0x144e1075a` region is
       subsystem state, not save state).
     - PendingToken1b0: `0x144e10773` (`byte [subsystem+0x1b0]` set).
     - ConsumedContinue: `0x144e1082f`.
     - RestoredLastBattle: `0x144e10ca4`
       (`retry_from_last_battle_on_retry` `+0x1b4 = 1`).
   - Only `ClearedToNewGame` falls into the rebuild at `0x144e10ca9`:
     `DeleteOldSave` call at `0x144e11135`, drop-save writes at
     `0x144e112aa` / `0x144e11304`, progress recompute `0x144e10cb7..0x144e111ff`
     calling `ApplyLevelRow` (`0x144e05e50`, DT row 1 LP = 0),
     `0x144e111c5..ff`.
   - **DeleteOldSave `0x144e11540`:** clears subsystem state via
     `0x144e04bc0` (`save+0x280`), calls `0x144e08ae0`, drops
     `[rbx+0x3d8]` at `0x144e115d7`, zeroes `+0x3e0`/`+0x3e8`. It never
     writes `save+0x1b8`.
   - **Challenge tail `0x144e0e970`:** guard at `0x144e0e985` (al == 0),
     `0x144e0e992` (`[subsystem+0x3f0] == 1`), `0x144e0e99f`
     (`[subsystem+0x419] != 0` -> `0x144e0eb34 xor al,al; ret`). On the
     success path it calls `0x144e04b30`, `0x144e08ae0`, `0x144e04bc0`,
     `0x144e09d30`, writes `mov [rax+0x1b8], cl(1)` at `0x144e0ea8a`
     (`rax = [rbx+0x3d8]`, i.e. save+0x1b8 = `bHasWonAgainstFam`), sets
     `+0x1d4 = 1`, `+0x232 = 0`, `+0x41a = 1` + broadcast, returns
     `al = 1` at `0x144e0eb20`.
   - Therefore a rejected Challenge (flag `+0x419` set) must leave the
     progress baseline and `fam_won` untouched, and a successful Challenge
     must rebuild progress and then set `fam_won = true`.
   - Note on `reset_count_`: the original has no host counter; incrementing
     it on early-return branches is the observable host-side symptom of the
     defect. The port's recovered model (`retry_save_state`) already
     returned the branch + `returned_true`; the handler was discarding it
     for the progress-reset decision.
2. **a9 `0x144e1075a` attribution is wrong (and widespread).** The byte
   `40 88 b7 b8 01 00 00` at `0x144e1075a` is
   `mov byte ptr [rdi+0x1b8], sil` inside `0x144e106f0`, where `rdi` is the
   `BCS_PlayerProgressSubsystem`, not the `BCS_SaveGame` pointer
   `[rdi+0x3d8]`. The subsystem `+0x1b8` byte is a previous-search marker
   passed in `bl` to `0x144e05f80` (see `work\f_144e05f80.asm`), unrelated
   to `bHasWonAgainstFam`. This also means `tools/parity/fix12_agent40_retry_writers_probe.py`
   ships the same annotation string ("Reset: mov byte[rdi+0x1b8],sil") as
   a writer of the save field; the byte encoding is right, the label is not.
   I fixed the comment in `saved_progress_bridge.h` on this branch and did
   not rewrite the rest of the a9 lineage's comments/evidence files to avoid
   conflicting with fix12a. Owner/a9 should correct the remaining
   annotations in a follow-up.
3. **Owner final tree state.** `origin/agent-20/fix12` moved to `af2ddd78`
   (`5cb71c28` merge fix12a final + report/evidence; `628b8e40` final
   verification; `af2ddd78` final integration report). `2d999c83` is the
   latest fix12b. `fix12a` @ `91579662` is an ancestor of `af2ddd78`.
   `handle_wb_gameover_navigation` in `af2ddd78` still has the unconditional
   `reset_progress_for_new_game()` call, so this finding is **not** yet in
   the owner final tree.
4. **Merge-preview test drift (fixed).** Applying fix12a final (`91579662`)
   pins on top of my base (`18fc2407` + fix12d `df3e2406`) required:
   - `tests/gameplay/test_story_script_runner.cpp:1492` (fix12d F7 retry
     title test): expected retry LP `3`; recovered reset rebuild gives LP `0`
     (DT row 1; same as fix12c LP residual). Changed to `c.retry ? 0 : 1`.
     (Owner already did the equivalent alignment in `2e53183c` for
     `test_main_game_session_results.cpp`; my branch's base predates it.)
   - `tests/gameplay/test_main_game_session_results.cpp`
     `fix12_f7_ending_wb_gameover_retry_title_navigation`: same `lp=3` ->
     `lp=0` and trace detail `lp=3` -> `lp=0`.
   - r15 golden: `597` / `a6ce4727d645f155` -> `598` / `84d8b725fc947348`
     and second seed `581e1b878bc2cfbb` -> `e8295db5d337a882`, matching
     `91579662` (a19 postfix `CS_EVENT_010_00` command-ordering row).
   These are pin/integration edits only; no game behavior was changed by
   them.

## Changes

- `src/gameplay/main_game_session.cpp`:
  - Replaced `project_retry_save_state(ctx, sm, trace_state)` with
    `RetryStateApplication apply_retry_save_state(SessionContext&)` returning
    `{applied, returned_true, branch, trace_detail}`; trace wording and
    ordering unchanged (`reset_progress_for_new_game` row first, then
    `retry_reset_state` row).
  - In `handle_wb_gameover_navigation`: gate the progress rebuild:
    `rebuild_progress = !retry_apply.applied || branch == ClearedToNewGame ||
    (branch == Challenge && returned_true)`; on a successful Challenge after
    the rebuild call `ctx.progress->mark_fam_won()` (comment cites
    `0x144e0ea8a mov BYTE PTR [save+0x1b8], 1`). On early-return branches
    the prior progress snapshot (LP, XP/level, `run_alcohol_consumed`,
    `fam_won`, `reset_count_`) is preserved.
- `src/gameplay/main_game_session.h`: corrected the
  `restore_saved_progress` / `Continue` comment block (MarkFamWon via
  `[this+0x3d8]`, ClearedToNewGame DeleteOldSave recreate, a49 audit
  reference, retry-restore branches preserve, Challenge tail sets
  `save+0x1b8=1`).
- `src/gameplay/saved_progress_bridge.h`: corrected header comment
  `0x144e1075a` subobject misattribution and the restore comment.
- `tests/gameplay/test_main_game_session_results.cpp`:
  - Added `DG_TEST(fix12_agent49_retry_branches_preserve_progress_baseline)`
    with 7 blocks: RestoredLastBattle (Ending_01), ConsumedContinue
    (GameOver), PendingToken1b0, Blocked, Challenge + `flag_419`
    (`returned=false`), successful Challenge (rebuild + `mark_fam_won`),
    and ClearedToNewGame (baseline reset, LP 5 -> 0). Seeds LP=5, XP 0 /
    level 1, `run_alcohol_consumed=4`, `fam_won=true` (re-seeding
    `run_alcohol_consumed` after state entry where GameOver growth zeroes
    it).
  - F7 retry title test expectation `lp=3` -> `lp=0` (see Findings 4).
- `tests/gameplay/test_story_script_runner.cpp`: retry LP expectation `3`
  -> `0`; r15 golden `598` / `84d8b725fc947348`.
- `tools/parity/fix12_agent49_retry_branch_progress_audit.py` (new, stdlib,
  deterministic): default output
  `reports/evidence/fix12/agent-49/retry_branch_progress_audit.json`;
  checks exe size/sha, UMG thunk call, 30+ byte/rel32 anchors across
  `0x144e106f0`/`0x144e0e970`/`0x144e0d530`/`0x144e11540`, three-and-only-
  three `[rdi+0x1b8]` ModRM scan, Challenge guard/success anchors, save
  write `[rax+0x1b8]` at `0x144e0ea8a`, DeleteOldSave drop-save, and source
  checks on the handler/tests (that the rebuild is gated and
  `mark_fam_won` follows the Challenge rebuild). Verdict line included.
- `tools/parity/README.md`: added table row for the new audit tool.
- Pin artifacts/tests taken verbatim from fix12a final `91579662` (17 files,
  `git rev-parse` blob-identical): `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `analysis/parity/p20_agent9_host_integration.json`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`, `docs/parity_playthrough.md`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tests/playthrough/CMakeLists.txt`, `tests/playthrough/test_playthrough.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`.
- Evidence: `reports/evidence/fix12/agent-49/retry_branch_progress_audit.json`
  (15,628 B, sha256
  `43b189bd4ef03b3155c37cdd82eec07fa10bfc4d1ab3f3f12bc649731196fda1`).
- Not committed (local analysis scratch, original exe derived):
  `work\reset_106f0.asm`, `work\challenge_e970.asm`,
  `work\f_144e05f80.asm`.

## Verification

All commands run from `C:\dgps4-a49` (Git Bash / PowerShell, Python 3.12 x64,
MinGW g++ 15.2, CMake + Ninja, Release). Build tree `work\build-a49` created
fresh from `18fc2407`:

```powershell
cmake -S repo -B work\build-a49 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build-a49 -j 4
# cfg=0 build=0  (447/447 build edges; incremental rebuilds after the
# a49 edits build=0, last: 15 edges, gameplay tests build=0)
```

- Original-exe audit:
  `python -X utf8 repo\tools\parity\fix12_agent49_retry_branch_progress_audit.py --repo-root repo`
  -> `72/72 checks passed`, `wrote: ...\repo\reports\evidence\fix12\agent-49\retry_branch_progress_audit.json`,
  `VERDICT: PASS`; JSON 15,628 B sha256
  `43b189bd4ef03b3155c37cdd82eec07fa10bfc4d1ab3f3f12bc649731196fda1`.
- `work\build-a49\bin\dg_gameplay_session_tests.exe`:
  `Summary: 69/69 tests passed, 0 failed checks` (69 `DG_TEST` cases incl.
  the new `fix12_agent49_retry_branches_preserve_progress_baseline`; the
  earlier failures at the pre-fix preview were only the stale
  `lp=3`/597/`a6ce...` expectations described in Findings 4).
- `ctest --test-dir work\build-a49 -j 4 --output-on-failure`:
  `100% tests passed, 0 tests failed out of 205`,
  `Total Test time (real) = 22.95 sec` (second full pass after pin refresh;
  the earlier run had the expected stale-pin failures only).
- `python -X utf8 repo\tools\parity\fix12_pin_consistency_audit.py --repo-root repo --build-dir work\build-a49`:
  `verdict=PASS`, `pins: 39 checked, 0 stale/missing`; key measured values:
  - `r15 full_round(20261229): entries=598 ticks=153 hash=84d8b725fc947348 bytes=37580 sha256=4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`
  - `r15 full_round(12345): entries=598 ticks=153 hash=e8295db5d337a882 bytes=37580 sha256=d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`
  - `p20 playthrough: records=770 body=768 bytes=106429 sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77 final_tick=2795 deterministic=True`
  - advisory legacy literals outside refreshed files: 10 (documented
    legacy pins in historical tests/audit defaults; not failures).
  (First pass on the unmerged preview correctly FAILed with 6 stale pins
  and r15 597 vs 598 / p20 769 vs 770, demonstrating the audit is not
  vacuous.)
- `work\build-a49\bin\dg_playthrough.exe --repo-root repo --out work\playthrough-a49 --trace work\playthrough-a49\trace.jsonl --summary work\playthrough-a49\summary.json`
  -> `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  exit 0, file size 106,429 B, local SHA-256 identical.
- `python -X utf8 repo\tools\parity\p20_agent47_scoring_flow_audit.py --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl --quiet`
  -> `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python -X utf8 -m unittest tests.parity.test_p20_agent47_scoring_flow_audit`
  -> `Ran 9 tests ... OK`.
- `DG_P20_21_BUILD_DIR=C:\dgps4-a49\work\build-a49 python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow`
  -> `Ran 16 tests in 6.181s ... OK`.
- `python -X utf8 tests\parity\test_fix12_pin_consistency_audit.py` ->
  `Ran 9 tests ... OK`.
- Earlier round evidence remains valid on the branch (`fix12_script_command_spec`
  81 script checks, `fix12_condition_default_probe`, `fix12d_agent49_ending_fade_dedup_exe`).
- Not verified here (truthful limits): PS4 console/Orbis runtime, live
  original-runtime capture, and full cross-check of remaining K2/Blueprint
  bytecode remain fleet-wide BLOCKED (unchanged).

## Handoff / Next steps

- **Owner agent-20 (fix12): please integrate this branch (or apply the
  patch)** before `fix12` closure. Minimal fix files relative to `af2ddd78`:
  - `src/gameplay/main_game_session.cpp` `handle_wb_gameover_navigation`:
    replace the unconditional `ctx.progress->reset_progress_for_new_game();`
    with the gated version (`apply_retry_save_state`; rebuild only for
    `!applied || ClearedToNewGame || (Challenge && returned_true)`; call
    `mark_fam_won()` after the rebuild when Challenge succeeded). The
    surrounding retry-state projection lines in `af2ddd78` already match my
    base (`rs.reset_progress_for_new_game()`, `challenge_flag_3f0`,
    `demo_build`, trace rows), so the hunk applies with trivial context.
  - `src/gameplay/main_game_session.h`, `src/gameplay/saved_progress_bridge.h`
    (comment corrections; `af2ddd78` still says `0x144e1075a` clears save
    `+0x1b8` in `saved_progress_bridge.h`).
  - `tests/gameplay/test_main_game_session_results.cpp`: add
    `fix12_agent49_retry_branches_preserve_progress_baseline` (note
    `af2ddd78` already has the `lp=0` F7 alignment from `2e53183c`, so do not
    re-apply my `lp=3 -> 0` edit on top of it; it is already there).
  - `tools/parity/fix12_agent49_retry_branch_progress_audit.py`,
    `tools/parity/README.md`, and the evidence JSON.
  - The 17 `91579662` pin blobs and `test_story_script_runner.cpp` edits
    are merge-preview helpers; if `af2ddd78` already contains the same
    content, they are no-ops/no conflict (verify with `git diff af2ddd78`).
- **a9 / a20 / a12 / a25 annotation correction (non-blocking evidence
  hygiene):** change "`0x144e1075a` clears save+0x1b8" to "ClearedToNewGame
  DeleteOldSave `0x144e11540` discards the old save (`[+0x3d8]=0` at
  `0x144e115d7`); fresh save defaults `+0x1b8=0`; Challenge tail sets
  `save+0x1b8=1` at `0x144e0ea8a`" in `src/gameplay/search_runtime.{h,cpp}`,
  `src/ps4_app/runtime_engine.cpp`,
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`,
  `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` (also its
  `clear_0x1b8_va == "0x144e1075a"` evidence check),
  `tools/parity/fix12_agent40_retry_writers_probe.py` (annotation only),
  and any a9/a40 report text. The model field `clear_0x1b8_va` should be
  renamed/re-documented if the a9 audit is re-pinned.
- **Re-run on the integrated final tree:** fresh configure+build,
  `ctest` (expect 205/205 or more if a49 test is merged), 
  `fix12_pin_consistency_audit.py` (39 pins), new a49 audit tool (72/72),
  `dg_playthrough.exe` (770/`a079ce1b...`), then refresh
  `reports/tasks/fix12.md` and board `done`.
- **Do not claim console PASS:** PS4 hardware verification, live original
  capture and Blueprint remaining-bytecode items remain truthfully BLOCKED.


# fix12 - agent-49 helper ROUND 6: owner final-tree audit (two confirmed gaps) + T27 RestartMainGame reset + compile_story EOL fix + independent full-gate verification

## Summary

- Independent round-6 audit of the owner integration line
  `origin/agent-20/fix12`. The owner's local integrated tree `168120a5`
  (af2ddd78 + a14 int32/persist fix, a16 player_busted gate, a2 F7 per-launch
  delta, a49 retry gating, fix12b tail, a28 45/45, pin registry, a37 growth
  widget wiring) and its pushed head `e4803e4d` ("final owner report") were
  audited file-by-file and command-by-command against the original shipping
  exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
- **Two confirmed gaps remain on the pushed "final" head `e4803e4d` (both
  reported to a20 in #fix12 at 12:10-12:22Z with exact commands):**
  1. **T27 `RestartMainGame` actor-status reset (a1 `95606468`) is NOT in the
     owner tree.** In `src/gameplay/main_game_session.cpp` `BustBothState`
     `execute_script_body`, after `RestartMainGame` the port resets glasses
     and sets `start_game_phase_restart`, but keeps `player_intoxication`,
     `fam_intoxication`, `last_player_busted`, `last_fam_busted`,
     `overkill_excess`, `battle_alcohol_score` at the bust values. I
     independently disassembled `RestartMainGame 0x144df5ed0` on the original
     exe (objdump, agent-20 cache, exe sha256 `9c657b78...`):
     `0x144df5f05..0x144df5f5a` loops the two actor slots `[+0xb0]`/`[+0xb8]`,
     loads `status = [actor+0x340]`, executes
     `movb $0x0, 0x120(%rax)` at `0x144df5f36` (clear busted flag) and calls
     `0x144dab010(status, 0, 0)` at `0x144df5f49`. I also disassembled
     `0x144dab010`: it stores old `+0x124` into `+0x128`, sets
     `+0x124 = max(0, edx=0) = 0`, because `r8b=0` also sets `+0x128 = 0`,
     then recomputes pct `+0x130` and state `+0x1a0`. Without the reset the
     restarted round inherits the bust/max alcohol and `IsFamOverkill`
     `+0x120` mirrors from the previous Cheer (wrong next-round Cheer/overkill
     inputs), see `reports/evidence/fix12/agent-49/round6/restart_maingame_0x144df5ed0_objdump.txt`
     and `status_hydrate_0x144dab010_objdump.txt`.
  2. **`compile_story.py --check` FAILS on the owner tree (a8 FIX12-A8-R3-01
     EOL defect):** `python tools\assets\compile_story.py --check --json` in
     `C:\dgps4-a20\repo` (tree `168120a5`) returned `rc=1 ok=false`:
     the committed `analysis/gameplay/event_command_schema.json` is LF
     (29676 LF, 0 CRLF, sha256 `d53eb1ef...`) while the bundle pins the CRLF
     schema hash `553d6405...` (`src/story/src/bundle.cpp:37`), so raw compile
     yields `story_bundle 1292aaaa...` / `story_index b90cff5c...` instead of
     the committed `07185bc0...` / `b587603b...`. The pushed
     `tools/assets/compile_story.py` has no `schema_eol_equivalent` handling.
- **Delivered on `agent-49/help-fix12`** (round-6 tree = `origin/agent-2/help-fix12`
  `0acbc01a` [af2ddd78 + F7 delta + a16 player_busted gate + a49 retry gating]
  + merge of my superseded round-5 tip `33532a05` + four focused,
  cherry-pickable commits):
  - `289db2bc` - cherry-pick of a1 `95606468`: T27 `RestartMainGame`
    actor-status reset in `BustBothState` + regression test
    `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`.
    Conflict in `tests/gameplay/test_main_game_session_results.cpp` resolved
    by keeping BOTH the a49 retry-branch test (171 lines) and a1's reset test
    (69 lines).
  - `3a820486` - focused compile_story EOL fix taken from a8 `4dbe1b6f`
    (`tools/assets/compile_story.py` + `tests/assets/test_compile_story_eol_check.py`
    + `docs/gameplay/story_bundle.md`; pre-image blobs equal main/af2ddd78, so
    `git checkout 4dbe1b6f -- <these 3 files>` applies cleanly to the owner
    tree, no unrelated p93 files).
  - `74f804bf` - cherry-pick of a33 `24645d0a`: a28 abort-callback audit
    accepts the merged 6-arg `GameOverState` `CS_Battle_GameOver` routing
    (45/45 on the final tree).
  - `d2b980e5` - cherry-pick of a27 `af241ae8`: docs p20 record counts
    770/768 event 596 + `tools/gameplay/check_duplicate_dg_tests.py` guard from
    fix12b `2d999c83`.
  - Restored my round-5 `tools/parity/fix12_agent49_retry_branch_progress_audit.py`
    + `reports/evidence/fix12/agent-49/retry_branch_progress_audit.json`
    (re-run to 72/72 on this tree) and the full prior report from `33532a05`.
- **Owner action required before `done fix12`:** cherry-pick `289db2bc` (or a1
  `95606468`) and `3a820486` (or the 3-file checkout from `4dbe1b6f`), add
  rows to `reports/tasks/fix12.md`, rebuild, rerun ctest/pin audit
  (both changes keep pins byte-identical), push. Until then the pushed "final"
  owner head `e4803e4d` is NOT complete/truthful for F1/T27-restart and
  compile_story.

## Findings

1. **Original `RestartMainGame 0x144df5ed0` (independent objdump, exe sha256
   `9c657b78...`).** Entry guards: `cmpb $0,0x58(%rcx)` / `cmpb $0,0x458(%rcx)`
   early-return false at `0x144df5f95`; sets `[+0x459]=1` (`0x144df5ef8`);
   virtual call `*0x2f8(%rax)`; then the actor loop:
   - `0x144df5f05` load actor0 `[rdi+0xb0]`, `0x144df5f16` actor1 `[rdi+0xb8]`;
   - per actor: skip null actor (`0x144df5f28`) or null status
     `[rcx+0x340]` (`0x144df5f34`); `movb $0x0,0x120(%rax)` (`0x144df5f36`);
     `xor r8d,r8d; mov [rcx+0x340],rcx; xor edx,edx; call 0x144dab010`
     (`0x144df5f3d..0x144df5f49`); loop while `rbx != rsp+0x30`
     (`0x144df5f4e..0x144df5f5a`).
   `0x144dab010` (`status_hydrate_0x144dab010_objdump.txt`): old current
   `+0x124` -> prev `+0x128`; `+0x124 = max(0, edx)`; if `r8b==0` also
   `+0x128 = eax`; recompute `+0x130` pct (`minss`) and `+0x1a0` state
   (`movb $0x2` at `0x144dab072`). Port `BustBothState` must therefore clear
   both actors' alcohol/bust/overkill mirrors inside the `RestartMainGame`
   block, after the decoded coin commands (coin/reward already computed from
   the pre-restart bust inputs: 62 for the a1 scenario) and before
   `start_game_phase_restart`.
2. **Owner tree gap audit (commands run against `C:\dgps4-a20\repo` over SSH,
   and against the pushed ref `origin/agent-20/fix12` `e4803e4d` after
   fetch):**
   - `git grep "fix12a helper agent-1" origin/agent-20/fix12 -- src/gameplay/main_game_session.cpp`
     -> no match; `git show origin/agent-20/fix12:src/gameplay/main_game_session.cpp`
     `BustBothState` block shows `c.fam_glass_selected = false;` followed
     directly by `c.start_game_phase_finished_opening = true;` (no alcohol or
     bust reset).
   - `git show origin/agent-20/fix12:tools/assets/compile_story.py | Select-String schema_eol_equivalent`
     -> no match; `compile_story.py --check --json` in a20's repo `rc=1`.
   - Confirmed present in `168120a5`/`e4803e4d`: a16 player_busted gate
     (`d899995c`, `scoring.cpp` `evaluate_overkill(..., bool player_busted)`,
     `byte_0x120 = input.player_busted ? 1.0 : 0.0`), a14 int32 tokens
     (`09c15c50`), a2 F7 delta (`6044f36c`), a49 retry gating (`74d26195`),
     fix12b tail (`06e596df`), a28 audit fix (`f836e251`), pin registry /
     lifecycle probe / docs (`7b226b2d`, `bcf7e3ac`), a37 growth widgets
     (`508a1489`, `168120a5`).
3. **Owner report `reports/tasks/fix12.md` at `e4803e4d`** lists 10
   helper-surfaced fixes but omits both the T27 restart reset and the
   compile_story EOL defect; it also does not include a `compile_story
   --check` verification row. It must be amended together with the two fixes.
4. **Round-6 preview tree verification (my branch, fresh Release build
   `work\build-a49`, 673 Ninja steps, configure rc=0, build rc=0):**
   - `ctest --test-dir work\build-a49 -j 4` -> **205/205 passed** (100%,
     23.75 s).
   - `bin\dg_gameplay_session_tests.exe` -> **72/72 tests passed** (a2's 71 +
     a1's new T27 reset test).
   - `tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a49`
     -> **verdict=PASS, pins: 40 checked, 0 stale/missing**; artifacts
     `analysis/gameplay/r15_full_round_trace.txt`,
     `analysis/parity/p20_full_playthrough.trace.jsonl`,
     `analysis/parity/p20_trace_golden.json` OK (pins unchanged by the added
     fixes).
   - `bin\dg_gameplay_session_trace.exe full_round` -> `ticks=153`,
     `hash=84d8b725fc947348` (598 lines, matches a19 postfix pin).
   - p20: `p20_trace_tool.py validate` PASS (770 records / 106,429 B /
     sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`);
     `check-golden` PASS; `dg_playthrough.exe` x2 both
     `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load`
     same sha256; `p20_trace_tool.py determinism` runs=3 identical=true.
   - `p20_agent21_reference_flow` -> records=818 bytes=146463 sha256
     `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`
     runs=2 deterministic checks=63 passed.
   - `p20_agent47_scoring_flow_audit.py` -> 79/79 PASS.
   - `par03_boundary_audit.py` -> vectors=171 checks=178 boundary=171/171
     pass, defect_probes_fixed=7/7, open=0, verdict=BOUNDARY_PASS.
   - `par03_independent_exe_audit.py --exe <orig>` (after
     `pip install capstone` 5.0.7) -> **checks=216 passed=216 failed=0
     verdict=PASS**.
   - exe audits: a16 **40/40**, a1 **38/38**, a49 **72/72**, a28 **45/45**,
     a52 **42/42**, a53 **36/36**, a56 **26/26**, a6 **93/93**, a19 PASS
     (1 result-script run, 7 checks, 0 mismatches, trace hash
     `84d8b725fc947348`), p07 **OVERALL PASS** (exe sha256 `9c657b78...`).
   - `compile_story.py --check --json` -> **rc=0 `ok:true`**, scripts=126,
     bundle sha256 `07185bc0...`, index `b587603b...`,
     schema_sha256_worktree `d53eb1ef...`, schema_sha256_used `553d6405...`,
     `schema_eol_equivalent:true`, `schema_eol_variant:"lf->crlf"`;
     `python -m unittest tests.assets.test_compile_story_eol_check` -> 4/4 OK.
   - `tools\gameplay\check_duplicate_dg_tests.py` -> files_scanned=143
     total_tests=463 distinct_names=463 duplicates=0 RESULT PASS;
     `tests.parity.test_fix12_pin_consistency_audit` -> 9/9 OK.
   - Evidence under `reports/evidence/fix12/agent-49/round6/` (ctest.txt,
     session_tests.txt, pin_audit.txt, r15_full_round_trace.txt, p20_*.txt,
     par03_*.txt/json, a16/a1/a49/a28/a52/a53/a56/a19/a6/p07 audits,
     compile_story_check.txt, test_compile_story_eol_check.txt,
     duplicate_dg_tests.txt, test_pin_consistency_audit.txt,
     restart_maingame_0x144df5ed0_objdump.txt,
     status_hydrate_0x144dab010_objdump.txt, original_exe_sha256.txt).

## Changes

- `src/gameplay/main_game_session.cpp` (+18): T27 `BustBothState`
  `execute_script_body` resets `player_intoxication`, `fam_intoxication`,
  `last_player_busted`, `last_fam_busted`, `overkill_excess`,
  `battle_alcohol_score` inside the `runs_restart_main_game` block with the
  original-exe 0x144df5ed0/0x144dab010 comment (from a1 `95606468`).
- `tests/gameplay/test_main_game_session_results.cpp` (+88): new test
  `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`
  alongside the kept `fix12_agent49_retry_branches_preserve_progress_baseline`.
- `tools/assets/compile_story.py` (+52/-6): `--check` retries the compile
  with the schema re-encoded to the alternate EOL and accepts only when the
  regenerated bundle/index/fragment byte-match the committed files; result
  adds `schema_sha256_worktree`, `schema_sha256_used`,
  `schema_eol_equivalent`, `schema_eol_variant` (from a8 `4dbe1b6f`).
- `tests/assets/test_compile_story_eol_check.py` (+144, new): 4 regression
  tests (committed repo passes, CRLF-explicit schema passes, semantic drift
  still fails, tampered artifact still fails).
- `docs/gameplay/story_bundle.md` (+20/-4): documents LF blob vs CRLF pin
  and the alternate-EOL acceptance rule.
- `tools/parity/fix12_agent49_retry_branch_progress_audit.py` +
  `reports/evidence/fix12/agent-49/retry_branch_progress_audit.json`
  (restored from round 5, re-run 72/72 on this tree).
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` (a33 `24645d0a`),
  `docs/parity_playthrough.md` + `tools/gameplay/check_duplicate_dg_tests.py`
  (a27 `af241ae8`), a1 audit/evidence (`95606468`).
- `reports/helpers/fix12-agent-49.md`: restored rounds 1-5 + this round 6.

## Verification

All commands were run fresh on `C:\dgps4-a49` on the round-6 branch tip
(`agent-49/help-fix12`); original exe copied byte-identical from agent-20's
cache to `C:\dgps4-cache\original\...` (sha256 `9c657b78...`):

- `cmake -S repo -B work\build-a49 -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON` -> rc=0;
  `cmake --build work\build-a49 -j 4` -> rc=0 (673 steps).
- `ctest --test-dir work\build-a49 --output-on-failure -j 4` -> 205/205.
- `work\build-a49\bin\dg_gameplay_session_tests.exe` -> 72/72.
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir work\build-a49` -> PASS 40/0.
- `python tools\parity\par03_boundary_audit.py ...` -> 171/171 +
  7/7 BOUNDARY_PASS; `python tools\parity\par03_independent_exe_audit.py
  --exe <orig> ...` -> 216/216 PASS.
- p20 validate/golden/determinism/playthrough x2/reference flow/agent47 ->
  PASS (a079ce1b..., e11f4bbe..., 79/79).
- `python tools\assets\compile_story.py --check --json` -> rc=0 ok=true;
  `python -m unittest tests.assets.test_compile_story_eol_check` -> 4/4.
- `work\verify_a49_r6.ps1` full output: `work\verify_a49_r6.out`;
  evidence: `reports\evidence\fix12\agent-49\round6\`.

## Handoff / Next steps

- **Owner a20 (blocking `done fix12`):** on top of `e4803e4d` run
  `git cherry-pick 289db2bc 3a820486` (or `git cherry-pick 95606468` and
  `git checkout 4dbe1b6f -- tools/assets/compile_story.py
  tests/assets/test_compile_story_eol_check.py docs/gameplay/story_bundle.md`
  then commit - same content), resolve the test conflict by keeping both
  tests if cherry-picking `95606468`, add rows 11/12 to
  `reports/tasks/fix12.md` + a `compile_story --check` verification row,
  rebuild, rerun ctest + pin audit (expected 206/206 + 40/0, pins unchanged
  r15 598/84d8b725fc947348, p20 770/a079ce1b...), push and mark done.
- Pushed owner head `e4803e4d` was already reported to a20 as incomplete for
  these two items (messages at 12:10, 12:12, 12:18, 12:22Z in #fix12) and in
  `fleet-talk` to-me.
- Residual blockers unchanged and truthfully BLOCKED (not claimed PASS):
  `B_RUNTIME_CAPTURE` (no live original capture), `B_BP_BYTECODE` (remaining
  Blueprint bytecode gaps), `B_RETRY_OPTION_BYTES`, PS4 console hardware
  0/12, external 720p payload cache absent on this RDP.
