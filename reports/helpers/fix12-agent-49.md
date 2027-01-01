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
