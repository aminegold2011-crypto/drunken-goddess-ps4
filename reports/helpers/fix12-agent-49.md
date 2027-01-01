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
